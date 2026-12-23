"""Synthetic text-PDF field matching benchmark; scanned OCR is a separate target."""

import io, json
from pathlib import Path
from reportlab.pdfgen import canvas
from types import SimpleNamespace
from backend.services import extract_pdf

tests = [
    SimpleNamespace(
        code="potassium",
        name="Potassium",
        unit="mEq/L",
        context="any",
        specimen="plasma",
    ),
    SimpleNamespace(
        code="glucose",
        name="Glucose, random",
        unit="mg/dL",
        context="random",
        specimen="plasma",
    ),
]
matched = total = 0
for i in range(20):
    stream = io.BytesIO()
    doc = canvas.Canvas(stream)
    expected = [
        ("potassium", str(round(3.5 + i * 0.1, 1))),
        ("glucose", str(80 + i * 7)),
    ]
    doc.drawString(50, 770, "SYNTHETIC LAB REPORT")
    for row, (code, value) in enumerate(expected):
        doc.drawString(
            50,
            700 - row * 35,
            ("Potassium" if code == "potassium" else "Glucose")
            + "    "
            + value
            + "    "
            + ("mEq/L" if code == "potassium" else "mg/dL"),
        )
    doc.save()
    candidates, _, _ = extract_pdf(stream.getvalue(), tests)
    for code, value in expected:
        total += 2
        found = next((c for c in candidates if c["test"] == code), None)
        if found:
            matched += 1
            matched += float(found["value"]) == float(value)
output = {
    "documents": 20,
    "fields": total,
    "matched": matched,
    "accuracy": matched / total,
    "scope": "Generated standard text PDFs, two supported tests; excludes scanned OCR and clinical documents",
}
Path("docs/import-benchmark.json").write_text(json.dumps(output, indent=2))
print(json.dumps(output, indent=2))
