import os, tempfile, unittest, io, json
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import runtime
from fastapi.testclient import TestClient
from sqlalchemy import select
from backend.app import app
from backend.models import (
    DB,
    User,
    Result,
    Session,
    Draft,
    Notification,
    Assignment,
    Outbox,
    Rule,
)
from backend.security import attempts


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = TestClient(app)
        cls.c.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.c.__exit__(None, None, None)

    def setUp(self):
        attempts.clear()
        self.c.cookies.clear()
        self.c.headers.pop("X-CSRF-Token", None)

    def login(self, name="doctor"):
        r = self.c.post(
            "/api/login",
            json={"username": name, "password": os.environ["DEMO_PASSWORD"]},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.c.headers["X-CSRF-Token"] = r.json()["csrf"]
        return r.json()

    def create(self, patient="patient", value=6.9, test="potassium", context="any"):
        self.login("lab")
        data = dict(
            patient=patient,
            test=test,
            value=value,
            unit="mEq/L" if test == "potassium" else "mg/dL",
            collected=datetime.now(timezone.utc).isoformat(),
            specimen="plasma",
            context=context,
        )
        r = self.c.post("/api/results", json={"items": [data]})
        self.assertEqual(r.status_code, 201, r.text)
        return r.json()["results"][0], data

    def test_end_to_end_and_exports(self):
        rid, _ = self.create()
        self.login("patient")
        self.assertEqual(self.c.get("/api/results/" + rid).status_code, 404)
        self.assertEqual(self.c.get("/api/results/" + rid + "/pdf").status_code, 404)
        self.login()
        self.assertEqual(self.c.get("/api/results/" + rid).json()["flag"], "critical")
        did = self.c.post(
            f"/api/results/{rid}/drafts", json={"body": "PRIVATE_PENDING_TEXT"}
        ).json()["id"]
        self.c.post(f"/api/results/{rid}/release")
        self.login("patient")
        self.assertEqual(self.c.get("/api/results/" + rid).json()["drafts"], [])
        self.assertNotIn(
            "PRIVATE_PENDING_TEXT", self.c.get(f"/api/results/{rid}/fhir").text
        )
        from pypdf import PdfReader

        pdf = self.c.get(f"/api/results/{rid}/pdf")
        self.assertEqual(pdf.status_code, 200)
        text = " ".join(
            p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages
        )
        self.assertNotIn("PRIVATE_PENDING_TEXT", text)
        self.login()
        for _ in range(2):
            self.assertEqual(
                self.c.post(
                    f"/api/results/{rid}/drafts/{did}/decision",
                    json={"decision": "approve"},
                ).status_code,
                200,
            )
        self.c.post(
            f"/api/results/{rid}/drafts",
            json={"body": "PRIVATE_NEW_VERSION", "previous": did},
        )
        self.login("patient")
        payload = self.c.get("/api/results/" + rid).json()
        self.assertEqual(
            [d["body"] for d in payload["drafts"]], ["PRIVATE_PENDING_TEXT"]
        )
        self.assertNotIn(
            "PRIVATE_NEW_VERSION", self.c.get(f"/api/results/{rid}/fhir").text
        )
        events = [
            n for n in self.c.get("/api/notifications").json() if n["result"] == rid
        ]
        self.assertEqual(len(events), 2)

    def test_approval_before_release(self):
        rid, _ = self.create(value=4.2)
        self.login()
        did = self.c.post(
            f"/api/results/{rid}/drafts", json={"body": "Approved before release"}
        ).json()["id"]
        self.c.post(
            f"/api/results/{rid}/drafts/{did}/decision", json={"decision": "approve"}
        )
        self.login("patient")
        self.assertEqual(self.c.get(f"/api/results/{rid}").status_code, 404)
        self.login()
        for _ in range(2):
            self.c.post(f"/api/results/{rid}/release")
        self.login("patient")
        events = [
            n for n in self.c.get("/api/notifications").json() if n["result"] == rid
        ]
        self.assertEqual({n["event"] for n in events}, {"released", "explanation"})

    def test_assignment_boundaries(self):
        rid, _ = self.create(patient="patient4")
        self.login()
        for suffix in ("", "/pdf", "/fhir", "/advisory"):
            self.assertEqual(
                self.c.get("/api/results/" + rid + suffix).status_code, 404
            )
        self.assertEqual(
            self.c.post("/api/results/" + rid + "/release").status_code, 404
        )
        self.assertEqual(self.c.get("/api/messages/patient4").status_code, 404)
        self.assertFalse(
            any(n["result"] == rid for n in self.c.get("/api/notifications").json())
        )
        self.login("patient")
        self.assertEqual(self.c.get("/api/results/" + rid).status_code, 404)
        self.login("lab")
        self.assertEqual(self.c.get("/api/results").status_code, 403)

    def test_revocation_and_csrf(self):
        self.login()
        token = self.c.cookies.get("mc_session")
        self.c.headers["X-CSRF-Token"] = "wrong"
        self.assertEqual(self.c.post("/api/logout").status_code, 403)
        self.login()
        token = self.c.cookies.get("mc_session")
        self.assertEqual(self.c.post("/api/logout").status_code, 200)
        self.c.cookies.set("mc_session", token)
        self.assertEqual(self.c.get("/api/me").status_code, 401)

    def test_csv_invalid_rows_and_idempotency(self):
        self.login("lab")
        when = datetime.now(timezone.utc).isoformat()
        csv = f"patient,test,value,unit,collected,specimen,context\npatient,potassium,4.7,mEq/L,{when},plasma,any\npatient,potassium,abc,mEq/L,{when},plasma,any\npatient,potassium,4.7,wrong,{when},plasma,any\n"
        r = self.c.post(
            "/api/import/csv", files={"file": ("test.csv", csv, "text/csv")}
        )
        self.assertEqual(r.status_code, 200, r.text)
        p = r.json()
        self.assertEqual(p["valid_count"], 1)
        self.assertEqual([r["row"] for r in p["rows"] if not r["valid"]], [3, 4])
        self.assertEqual(
            self.c.post(
                "/api/import/confirm", json={"preview_id": p["preview_id"]}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.c.post(
                "/api/import/confirm", json={"preview_id": p["preview_id"]}
            ).status_code,
            409,
        )

    def test_validation_duplicate_and_snapshot(self):
        rid, data = self.create(value=4.25)
        self.assertEqual(
            self.c.post("/api/results", json={"items": [data]}).status_code, 422
        )
        self.assertEqual(
            self.c.post(
                "/api/results", json={"items": [{**data, "unit": "wrong"}]}
            ).status_code,
            422,
        )
        self.login()
        r = self.c.get("/api/results/" + rid).json()
        self.assertEqual(r["rule"]["low"], 3.5)
        with DB.begin() as db:
            rule = db.get(Rule, r["rule"]["id"])
            old = rule.low
            rule.low = 3.7
        self.assertEqual(self.c.get("/api/results/" + rid).json()["rule"]["low"], 3.5)
        with DB.begin() as db:
            db.get(Rule, r["rule"]["id"]).low = old

    def test_unclassified_context_and_demographics(self):
        rid, _ = self.create(value=120, test="glucose", context="fasting")
        self.login()
        self.assertEqual(
            self.c.get("/api/results/" + rid).json()["flag"], "unclassified"
        )

    def test_template_and_draft_immutability(self):
        rid, _ = self.create()
        self.login()
        p = self.c.post(
            f"/api/results/{rid}/ai-draft",
            json={"language": "tr", "use_provider": False},
        ).json()
        self.assertEqual(p["source"], "template")
        did = p["id"]
        self.c.post(
            f"/api/results/{rid}/drafts/{did}/decision", json={"decision": "reject"}
        )
        self.assertEqual(
            self.c.post(
                f"/api/results/{rid}/drafts/{did}/decision",
                json={"decision": "approve"},
            ).status_code,
            409,
        )

    def test_messages_appointments_and_language(self):
        self.login("patient")
        self.assertEqual(
            self.c.post(
                "/api/messages",
                json={"patient": "patient", "body": "How can I discuss this?"},
            ).status_code,
            200,
        )
        r = self.c.post(
            "/api/appointments",
            json={
                "requested": (
                    datetime.now(timezone.utc) + timedelta(days=7)
                ).isoformat(),
                "reason": "Review my results",
            },
        )
        self.assertEqual(r.status_code, 200)
        aid = r.json()["id"]
        self.assertEqual(
            self.c.patch("/api/me/language", json={"language": "tr"}).status_code, 200
        )
        self.login()
        self.assertTrue(self.c.get("/api/messages/patient").json())
        self.assertEqual(
            self.c.post(
                f"/api/appointments/{aid}/decision", json={"status": "accepted"}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.c.post(
                f"/api/appointments/{aid}/decision", json={"status": "declined"}
            ).status_code,
            409,
        )
        self.login("patient")
        self.assertEqual(self.c.get("/api/me").json()["language"], "tr")

    def test_admin_registration_and_audit(self):
        self.login("lab")
        self.assertEqual(self.c.get("/api/admin/overview").status_code, 403)
        self.assertEqual(
            self.c.post(
                "/api/users",
                json={
                    "username": "badadmin",
                    "name": "Admin",
                    "role": "admin",
                    "password": "Long-password-12!",
                },
            ).status_code,
            403,
        )
        self.login("admin")
        self.assertEqual(self.c.get("/api/admin/overview").status_code, 200)
        self.assertEqual(
            self.c.patch(
                "/api/users/admin/access", json={"role": "patient", "active": False}
            ).status_code,
            409,
        )

    def test_pdf_extract_preview(self):
        from reportlab.pdfgen import canvas

        stream = io.BytesIO()
        c = canvas.Canvas(stream)
        c.drawString(40, 700, "Potassium 4.2 mEq/L")
        c.drawString(40, 670, "Glucose 100 mg/dL")
        c.save()
        self.login("lab")
        r = self.c.post(
            "/api/import/pdf",
            files={"file": ("report.pdf", stream.getvalue(), "application/pdf")},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(len(r.json()["rows"]), 2)
        self.assertEqual(r.json()["rows"][0]["value"], "4.2")

    def test_sensitive_data_encrypted(self):
        rid, _ = self.create()
        from backend.models import engine

        with engine.connect() as c:
            row = c.exec_driver_sql(
                "SELECT value FROM mc_results WHERE id=?", (rid,)
            ).first()
            self.assertTrue(row[0].startswith("gAAAA"))

    def test_login_throttle(self):
        for i in range(10):
            self.assertEqual(
                self.c.post(
                    "/api/login", json={"username": "nobody", "password": "bad"}
                ).status_code,
                401,
            )
        self.assertEqual(
            self.c.post(
                "/api/login", json={"username": "nobody", "password": "bad"}
            ).status_code,
            429,
        )

    def test_reassignment_removes_prior_doctor_access(self):
        rid, _ = self.create(patient="patient3")
        self.login("lab")
        self.assertEqual(
            self.c.put(
                "/api/assignments", json={"patient": "patient3", "doctor": "doctor2"}
            ).status_code,
            200,
        )
        self.login()
        self.assertEqual(self.c.get("/api/results/" + rid).status_code, 404)
        self.assertFalse(
            any(n["result"] == rid for n in self.c.get("/api/notifications").json())
        )
        self.login("doctor2")
        self.assertEqual(self.c.get("/api/results/" + rid).status_code, 200)
        self.login("lab")
        self.c.put("/api/assignments", json={"patient": "patient3", "doctor": "doctor"})

    def test_atomic_batch_and_stale_preview(self):
        rid, data = self.create(value=4.6)
        self.login("lab")
        valid = {
            **data,
            "collected": datetime.now(timezone.utc).isoformat(),
            "value": 4.63,
        }
        invalid = {**valid, "patient": "missing"}
        self.assertEqual(
            self.c.post("/api/results", json={"items": [valid, invalid]}).status_code,
            422,
        )
        p = self.c.post("/api/import/preview", json={"rows": [valid]}).json()
        self.assertEqual(p["valid_count"], 1)
        self.assertEqual(
            self.c.post("/api/results", json={"items": [valid]}).status_code, 201
        )
        self.assertEqual(
            self.c.post(
                "/api/import/confirm", json={"preview_id": p["preview_id"]}
            ).status_code,
            409,
        )

    def test_concurrent_release_enqueues_once(self):
        from concurrent.futures import ThreadPoolExecutor

        rid, _ = self.create()
        self.login()
        cookie = self.c.cookies.get("mc_session")
        csrf = self.c.headers["X-CSRF-Token"]

        def release(_):
            with TestClient(app) as client:
                client.cookies.set("mc_session", cookie)
                return client.post(
                    "/api/results/" + rid + "/release", headers={"X-CSRF-Token": csrf}
                ).status_code

        with ThreadPoolExecutor(max_workers=6) as pool:
            codes = list(pool.map(release, range(6)))
        self.assertEqual(codes, [200] * 6)
        with DB() as db:
            self.assertEqual(
                len(
                    list(
                        db.scalars(
                            select(Notification).where(
                                Notification.result == rid,
                                Notification.event == "released",
                            )
                        )
                    )
                ),
                1,
            )

    def test_report_export_only_released_observations(self):
        self.login("lab")
        common = dict(
            patient="patient",
            collected=datetime.now(timezone.utc).isoformat(),
            specimen="plasma",
        )
        r = self.c.post(
            "/api/results",
            json={
                "items": [
                    {
                        **common,
                        "test": "potassium",
                        "value": 4.21,
                        "unit": "mEq/L",
                        "context": "any",
                    },
                    {
                        **common,
                        "test": "glucose",
                        "value": 123.456,
                        "unit": "mg/dL",
                        "context": "random",
                    },
                ]
            },
        ).json()
        self.login()
        self.c.post("/api/results/" + r["results"][0] + "/release")
        self.login("patient")
        pdf = self.c.get("/api/reports/" + r["reports"][0] + "/pdf")
        from pypdf import PdfReader

        text = " ".join(
            p.extract_text() for p in PdfReader(io.BytesIO(pdf.content)).pages
        )
        self.assertIn("4.21", text)
        self.assertNotIn("123.456", text)

    def test_llm_failure_uses_pending_template(self):
        rid, _ = self.create()
        self.login()
        import httpx

        with patch.dict(os.environ, {"LLM_API_KEY": "test-only"}), patch(
            "backend.app.httpx.Client"
        ) as external:
            external.return_value.__enter__.return_value.post.side_effect = (
                httpx.ReadTimeout("timeout")
            )
            r = self.c.post(f"/api/results/{rid}/ai-draft", json={"use_provider": True})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["source"], "template_after_provider_failure")
        self.assertEqual(
            self.c.get("/api/results/" + rid).json()["drafts"][-1]["status"], "pending"
        )

    def test_mail_failure_does_not_roll_back_result(self):
        from backend.mail_worker import deliver_once

        rid, _ = self.create()
        self.login()
        self.c.post("/api/results/" + rid + "/release")
        with patch.dict(
            os.environ,
            {
                "SMTP_HOST": "smtp.invalid",
                "SMTP_FROM": "portal@example.invalid",
                "PUBLIC_ORIGIN": "https://portal.invalid",
            },
        ), patch("smtplib.SMTP", side_effect=TimeoutError):
            deliver_once()
        self.assertTrue(self.c.get("/api/results/" + rid).json()["released"])
        with DB() as db:
            self.assertTrue(
                any(m.status == "failed" for m in db.scalars(select(Outbox)))
            )

    def test_origin_and_advisory_boundaries(self):
        self.login()
        self.assertEqual(
            self.c.post(
                "/api/logout", headers={"Origin": "https://attacker.invalid"}
            ).status_code,
            403,
        )
        rid = self.c.get("/api/results").json()[0]["id"]
        r = self.c.get("/api/results/" + rid + "/advisory")
        self.assertEqual(r.status_code, 200)
        self.login("patient")
        self.assertEqual(
            self.c.get("/api/results/" + rid + "/advisory").status_code, 403
        )
