"""Portable local demonstration launcher. Python 3.11+ is required."""

import os, sys, subprocess, venv, webbrowser, threading
from pathlib import Path

root = Path(__file__).resolve().parent
os.chdir(root)
if sys.version_info < (3, 11):
    raise SystemExit("Install Python 3.11 or later.")
environment = root / ".venv"
python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if not python.exists():
    print("Creating a local Python environment…")
    venv.EnvBuilder(with_pip=True).create(environment)
check = subprocess.run(
    [
        str(python),
        "-c",
        "import fastapi,sqlalchemy,cryptography,pypdf,reportlab,multipart,jwt,psycopg",
    ],
    capture_output=True,
)
if check.returncode:
    subprocess.run(
        [str(python), "-m", "pip", "install", "-r", "requirements.txt"], check=True
    )
os.environ.setdefault("DEMO_MODE", "1")
os.environ.setdefault("DEMO_PASSWORD", "MediCheck-Demo-2026!")
os.environ.setdefault("MEDICHECK_DATA", str(root / "data"))
print("MediCheck demo at http://localhost:8000")
print("Accounts: doctor, patient, lab, admin")
print("Password: " + os.environ["DEMO_PASSWORD"])
threading.Timer(3, lambda: webbrowser.open("http://localhost:8000")).start()
try:
    subprocess.run(
        [
            str(python),
            "-m",
            "uvicorn",
            "backend.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ],
        check=True,
    )
except KeyboardInterrupt:
    pass
