"""Specimen-, context-, age- and sex-compatible rule selection."""

from datetime import date
import math
from sqlalchemy import select
from .models import Rule, DEMO

SOURCES = {
    "potassium": "https://www.healthcare.uiowa.edu/Path_Handbook/rhandbook/test1535.html",
    "glucose": "https://www.healthcare.uiowa.edu/path_handbook/handbook/test883.html",
}


def age_on(dob, collected):
    born = date.fromisoformat(dob)
    day = date.fromisoformat(collected[:10])
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def classify(value, rule):
    if not math.isfinite(value):
        raise ValueError("A finite value is required.")
    critical = (
        (value <= rule["critical_low"] or value >= rule["critical_high"])
        if rule["inclusive"]
        else (value < rule["critical_low"] or value > rule["critical_high"])
    )
    if critical:
        return "critical"
    if value < rule["low"]:
        return "low"
    if value > rule["high"]:
        return "high"
    return "normal"


def evaluate(db, patient, test, entry):
    missing = {"reason": "No applicable approved reference rule.", "research": DEMO}
    if (
        not patient.dob
        or entry.specimen != test.specimen
        or (test.context != "any" and entry.context != test.context)
    ):
        return "unclassified", missing
    age = age_on(patient.dob, entry.collected.isoformat())
    rules = db.scalars(
        select(Rule).where(
            Rule.test == test.code, Rule.unit == entry.unit, Rule.active == True
        )
    ).all()
    rules = [
        r
        for r in rules
        if r.min_years <= age <= r.max_years
        and r.sex in ("any", patient.sex)
        and (r.approved or DEMO)
    ]
    if not rules:
        return "unclassified", missing
    specific = [r for r in rules if r.sex == patient.sex]
    rules = specific or rules
    if len(rules) != 1:
        return "unclassified", {
            "reason": "Ambiguous reference configuration.",
            "research": DEMO,
        }
    r = rules[0]
    snapshot = {
        key: getattr(r, key)
        for key in (
            "id",
            "unit",
            "low",
            "high",
            "critical_low",
            "critical_high",
            "inclusive",
            "source",
            "version",
            "approved",
            "min_years",
            "max_years",
            "sex",
        )
    }
    snapshot.update(
        specimen=test.specimen, context=test.context, research=not r.approved
    )
    return classify(entry.value, snapshot), snapshot
