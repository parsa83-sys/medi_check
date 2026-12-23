import os, json, hashlib, hmac, time, io, re, tempfile, subprocess
from pathlib import Path
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select, or_
from .models import *
from .rules import evaluate, age_on
from .schemas import Entry


def audit(db, user, action, target):
    db.add(
        Audit(
            actor=user["id"] if isinstance(user, dict) else user,
            action=action,
            target=str(target),
        )
    )


def is_assigned(db, doctor, patient):
    assignment = db.get(Assignment, patient)
    return bool(assignment and assignment.doctor == doctor)


def accessible(db, user, patient):
    if user["role"] == "patient":
        return user["id"] == patient
    return user["role"] == "doctor" and is_assigned(db, user["id"], patient)


def patient_ids(db, user):
    if user["role"] == "patient":
        return [user["id"]]
    if user["role"] == "doctor":
        return list(
            db.scalars(
                select(Assignment.patient).where(Assignment.doctor == user["id"])
            )
        )
    return []


def load_result(db, user, rid):
    r = db.get(Result, rid)
    if (
        not r
        or not accessible(db, user, r.patient)
        or (user["role"] == "patient" and not r.released)
    ):
        raise HTTPException(404, "Result unavailable.")
    return r


def drafts_for(db, user, r):
    query = select(Draft).where(Draft.result == r.id).order_by(Draft.created)
    if user["role"] == "patient":
        query = query.where(Draft.status == "approved")
    return [
        dict(
            id=d.id,
            body=d.body,
            status=d.status,
            language=d.language,
            source=d.source,
            previous=d.previous,
            actor=d.actor,
            created=d.created,
            decided_at=d.decided_at,
            decided_by=d.decided_by,
        )
        for d in db.scalars(query)
    ]


def serialize_result(db, user, r, detail=True):
    test = db.get(Test, r.test)
    patient = db.get(User, r.patient)
    data = {
        k: getattr(r, k)
        for k in (
            "id",
            "report",
            "patient",
            "test",
            "unit",
            "collected",
            "specimen",
            "context",
            "flag",
            "released",
            "released_at",
            "revision_of",
        )
    }
    data.update(
        value=float(r.value),
        patient_name=patient.name,
        test_name=test.name,
        test_name_tr=test.name_tr,
        loinc=test.loinc,
        rule=json.loads(r.rule_snapshot),
    )
    if detail:
        data["drafts"] = drafts_for(db, user, r)
    return data


def enqueue(db, uid, patient, rid, event, key):
    nid = f"{uid}:{event}:{key}"
    if db.get(Notification, nid):
        return
    values = dict(
        id=nid,
        user=uid,
        patient=patient,
        result=rid,
        event=event,
        created=utc(),
        seen=False,
    )
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    from sqlalchemy.dialects.postgresql import insert as pg_insert

    insert = sqlite_insert if db.bind.dialect.name == "sqlite" else pg_insert
    db.execute(
        insert(Notification)
        .values(**values)
        .on_conflict_do_nothing(index_elements=["id"])
    )
    db.execute(
        insert(Outbox)
        .values(
            id=nid, user=uid, status="pending", attempts=0, error="", next_attempt=0
        )
        .on_conflict_do_nothing(index_elements=["id"])
    )


def visible_explanation(db, r):
    if r.released and db.scalar(
        select(Draft.id).where(Draft.result == r.id, Draft.status == "approved")
    ):
        enqueue(db, r.patient, r.patient, r.id, "explanation", r.id)


def fingerprint(entry):
    canonical = json.dumps(entry.model_dump(mode="json"), sort_keys=True)
    return hmac.new(JWT_KEY.encode(), canonical.encode(), hashlib.sha256).hexdigest()


def validate_entry(db, e):
    p = db.get(User, e.patient)
    t = db.get(Test, e.test)
    if not p or p.role != "patient" or not p.active:
        raise ValueError("patient: choose an active registered patient.")
    if not t:
        raise ValueError("test: unknown test code.")
    if t.unit != e.unit:
        raise ValueError(f"unit: {e.test} requires {t.unit}.")
    if age_on(p.dob, e.collected.isoformat()) < 0:
        raise ValueError("collected: before the patient's birth.")
    if e.revision_of:
        original = db.get(Result, e.revision_of)
        if not original or original.patient != p.id or original.test != t.code:
            raise ValueError(
                "revision_of: original result must match patient and test."
            )
    if db.scalar(select(Result.id).where(Result.fingerprint == fingerprint(e))):
        raise ValueError("Duplicate measurement already exists.")
    return p, t


def insert_entries(db, user, entries, source):
    reports = {}
    saved = []
    for e in entries:
        patient, test = validate_entry(db, e)
        if patient.id not in reports:
            report = Report(patient=patient.id, actor=user["id"], source=source)
            db.add(report)
            db.flush()
            reports[patient.id] = report.id
        flag, rule = evaluate(db, patient, test, e)
        r = Result(
            report=reports[patient.id],
            patient=patient.id,
            test=e.test,
            value=str(e.value),
            unit=e.unit,
            collected=e.collected.isoformat(),
            specimen=e.specimen,
            context=e.context,
            flag=flag,
            rule_snapshot=json.dumps(rule),
            revision_of=e.revision_of,
            fingerprint=fingerprint(e),
        )
        db.add(r)
        db.flush()
        saved.append(r.id)
        audit(db, user, "result.created", r.id)
        a = db.get(Assignment, patient.id)
        if flag == "critical" and a:
            enqueue(db, a.doctor, patient.id, r.id, "critical", r.id)
    return {"results": saved, "reports": list(reports.values())}


def pdf_report(db, user, r):
    from reportlab.platypus import (
        SimpleDocTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from xml.sax.saxutils import escape

    font = Path(__file__).resolve().parent.parent / "assets/DejaVuSans.ttf"
    if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVu", str(font)))
    styles = getSampleStyleSheet()
    for style in styles.byName.values():
        style.fontName = "DejaVu"
    data = serialize_result(db, user, r)
    stream = io.BytesIO()
    doc = SimpleDocTemplate(stream, title="MediCheck released result")
    story = [Paragraph("MediCheck · Laboratory report", styles["Title"]), Spacer(1, 20)]
    for label, value in [
        ("Patient", data["patient_name"]),
        ("Test", data["test_name"]),
        ("Measurement", f'{data["value"]} {data["unit"]}'),
        ("Collected", data["collected"]),
        ("Classification", data["flag"]),
        ("Report ID", r.report),
    ]:
        story.append(Paragraph(escape(f"{label}: {value}"), styles["Normal"]))
        story.append(Spacer(1, 8))
    rule = data["rule"]
    if "low" in rule:
        story.append(
            Paragraph(
                escape(f'Reference interval: {rule["low"]}–{rule["high"]} {r.unit}'),
                styles["Normal"],
            )
        )
    for d in data["drafts"]:
        if d["status"] == "approved":
            story.extend(
                [
                    Spacer(1, 20),
                    Paragraph("Doctor-approved explanation", styles["Heading2"]),
                    Paragraph(
                        escape(d["body"]).replace("\n", "<br/>"), styles["Normal"]
                    ),
                ]
            )
    story.extend(
        [
            Spacer(1, 24),
            Paragraph(
                "Informational report. Medical decisions remain with your clinician.",
                styles["Normal"],
            ),
        ]
    )
    doc.build(story)
    return stream.getvalue()


def extract_pdf(content, tests):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    if reader.is_encrypted:
        raise ValueError("Password-protected PDF is unsupported.")
    if len(reader.pages) > 10:
        raise ValueError("Use a PDF of at most 10 pages.")
    raw = "\n".join((p.extract_text() or "") for p in reader.pages)
    method = "text"
    if len(raw.strip()) < 30:
        if os.getenv("ENABLE_OCR") != "1":
            return (
                [],
                "ocr_disabled",
                ["Scanned PDF detected. Enable OCR or enter values manually."],
            )
        with tempfile.TemporaryDirectory() as folder:
            p = Path(folder)
            (p / "in.pdf").write_bytes(content)
            subprocess.run(
                ["pdftoppm", "-r", "150", "-png", str(p / "in.pdf"), str(p / "page")],
                capture_output=True,
                check=True,
                timeout=60,
            )
            texts = []
            for image in sorted(p.glob("page-*.png")):
                run = subprocess.run(
                    ["tesseract", str(image), "stdout", "-l", "eng"],
                    capture_output=True,
                    check=True,
                    timeout=30,
                )
                texts.append(run.stdout.decode(errors="replace"))
            raw = "\n".join(texts)
            method = "ocr"
    candidates = []
    for line in raw.splitlines():
        for t in tests:
            if re.search(r"\b" + re.escape(t.name) + r"\b", line, re.I) or re.search(
                r"\b" + re.escape(t.code) + r"\b", line, re.I
            ):
                match = re.search(
                    r"\b(?:" + re.escape(t.name) + "|" + re.escape(t.code) + r")\b",
                    line,
                    re.I,
                )
                value_text = line[match.end() :] if match else line
                numbers = re.findall(r"(?<![A-Za-z])[-+]?\d+(?:[.,]\d+)?", value_text)
                candidates.append(
                    {
                        "test": t.code,
                        "value": numbers[0].replace(",", ".") if numbers else "",
                        "unit": t.unit if t.unit.lower() in line.lower() else "",
                        "context": t.context,
                        "specimen": t.specimen,
                        "source_line": line[:250],
                        "needs_review": True,
                    }
                )
    return (
        candidates,
        method,
        (
            []
            if candidates
            else ["No supported test rows recognized. Enter fields manually."]
        ),
    )


def template_text(r, language):
    snap = json.loads(r.rule_snapshot)
    value = float(r.value)
    if language == "tr":
        interval = (
            f'Kayıtlı referans aralığı {snap["low"]}–{snap["high"]} {r.unit}.'
            if "low" in snap
            else "Uygun bir referans aralığı bulunamadı."
        )
        return f"{r.test} ölçümünüz {value:g} {r.unit}. {interval} Bu açıklama doktor incelemesi içindir. Sonuç, belirtileriniz ve diğer bulgularınızla birlikte değerlendirilmelidir."
    interval = (
        f'The recorded reference interval is {snap["low"]}–{snap["high"]} {r.unit}.'
        if "low" in snap
        else "An applicable reference interval has not been configured."
    )
    return f"Your {r.test} measurement is {value:g} {r.unit}. {interval} This draft is for clinician review. The result should be interpreted alongside your symptoms and other findings."
