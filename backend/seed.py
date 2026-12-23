import os, json
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from .models import *
from .rules import SOURCES
from .security import hash_password
from .schemas import Entry
from .services import insert_entries, enqueue


def seed(db):
    if not db.get(Test, "potassium"):
        db.add_all(
            [
                Test(
                    code="potassium",
                    name="Potassium",
                    name_tr="Potasyum",
                    unit="mEq/L",
                    specimen="plasma",
                    context="any",
                ),
                Test(
                    code="glucose",
                    name="Glucose, random",
                    name_tr="Glukoz, rastgele",
                    unit="mg/dL",
                    specimen="plasma",
                    context="random",
                ),
            ]
        )
        db.flush()
        for code, unit, low, high, cl, ch in [
            ("potassium", "mEq/L", 3.5, 5, 2.8, 6.2),
            ("glucose", "mg/dL", 65, 139, 50, 450),
        ]:
            db.add(
                Rule(
                    test=code,
                    unit=unit,
                    min_years=18,
                    max_years=150,
                    low=low,
                    high=high,
                    critical_low=cl,
                    critical_high=ch,
                    source=SOURCES[code],
                    version="UIowa adult research 2026-12-23",
                    approved=False,
                )
            )
    if not DEMO:
        password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD")
        if password and not db.scalar(select(User.id).where(User.role == "admin")):
            if len(password) < 12:
                raise RuntimeError(
                    "Bootstrap password must have at least 12 characters."
                )
            db.add(
                User(
                    username="admin",
                    name="Administrator",
                    role="admin",
                    password=hash_password(password),
                )
            )
        return
    if db.scalar(select(User.id).where(User.username == "doctor")):
        return
    password = os.getenv("DEMO_PASSWORD")
    if not password or len(password) < 12:
        raise RuntimeError("Set DEMO_PASSWORD with at least 12 characters.")
    accounts = [
        ("admin", "Morgan Ellis", "admin", "", "unknown"),
        ("lab", "Alex Morgan", "lab", "", "unknown"),
        ("doctor", "Dr. Deniz Kaya", "doctor", "", "unknown"),
        ("doctor2", "Dr. Sam Avery", "doctor", "", "unknown"),
        ("patient", "Jamie Taylor", "patient", "1989-04-12", "female"),
        ("patient2", "Emre Aydın", "patient", "1978-08-21", "male"),
        ("patient3", "Robin Hayes", "patient", "1995-02-09", "unknown"),
        ("patient4", "Ada Yılmaz", "patient", "1985-11-03", "female"),
    ]
    for uid, name, role, dob, sex in accounts:
        db.add(
            User(
                id=uid,
                username=uid,
                name=name,
                role=role,
                dob=dob,
                sex=sex,
                password=hash_password(password),
                email=f"{uid}@example.invalid",
            )
        )
    db.flush()
    for pid in ("patient", "patient2", "patient3"):
        db.add(Assignment(patient=pid, doctor="doctor"))
    db.add(Assignment(patient="patient4", doctor="doctor2"))
    db.flush()
    now = datetime.now(timezone.utc)
    for index, pid in enumerate(("patient", "patient2", "patient3", "patient4")):
        for days, value in [
            (90, 4.1),
            (60, 4.3),
            (30, 4.6),
            (1, [6.7, 3.1, 4.4, 5.3][index]),
        ]:
            entries = [
                Entry(
                    patient=pid,
                    test="potassium",
                    value=value,
                    unit="mEq/L",
                    collected=now - timedelta(days=days, hours=index),
                    specimen="plasma",
                    context="any",
                ),
                Entry(
                    patient=pid,
                    test="glucose",
                    value=92 + index * 25 + (10 if days == 1 else 0),
                    unit="mg/dL",
                    collected=now - timedelta(days=days, hours=index),
                    specimen="plasma",
                    context="random",
                ),
            ]
            saved = insert_entries(db, {"id": "lab"}, entries, "synthetic")
            if days > 1:
                for rid in saved["results"]:
                    r = db.get(Result, rid)
                    r.released = True
                    r.released_at = r.collected
                    r.released_by = "doctor2" if pid == "patient4" else "doctor"
    r = db.scalar(
        select(Result).where(Result.patient == "patient", Result.released == True)
    )
    db.add(
        Draft(
            result=r.id,
            body="This result was reviewed alongside your earlier measurements. We can discuss the trend at your next visit.",
            language="en",
            source="manual",
            status="approved",
            actor="doctor",
            decided_by="doctor",
            decided_at=utc(),
        )
    )
