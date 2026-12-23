"""Persistent entities with encrypted clinical fields."""

import os, secrets
from pathlib import Path
from datetime import datetime, timezone
from sqlalchemy import create_engine, String, Text, Integer, Float, Boolean, event
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.types import TypeDecorator
from cryptography.fernet import Fernet

DATA = Path(os.getenv("MEDICHECK_DATA", "./data")).resolve()
DATA.mkdir(parents=True, exist_ok=True)
PRODUCTION = os.getenv("APP_ENV") == "production"
DEMO = os.getenv("DEMO_MODE", "0") == "1"
if PRODUCTION and DEMO:
    raise RuntimeError("Disable DEMO_MODE for production.")


def key(name, factory):
    configured = os.getenv(name)
    if configured:
        return configured
    if PRODUCTION:
        raise RuntimeError(f"{name} must be configured for production.")
    path = DATA / name.lower()
    if not path.exists():
        try:
            with path.open("x") as stream:
                stream.write(factory())
            path.chmod(0o600)
        except FileExistsError:
            pass
    return path.read_text().strip()


JWT_KEY = key("JWT_SECRET", lambda: secrets.token_hex(48))
FERNET = Fernet(key("DATA_KEY", lambda: Fernet.generate_key().decode()).encode())


def utc():
    return datetime.now(timezone.utc).isoformat()


def identifier():
    return secrets.token_hex(16)


class Encrypted(TypeDecorator):
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        return None if value is None else FERNET.encrypt(str(value).encode()).decode()

    def process_result_value(self, value, dialect):
        return None if value is None else FERNET.decrypt(value.encode()).decode()


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "mc_users"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    username: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(Encrypted)
    email: Mapped[str] = mapped_column(Encrypted, default="")
    dob: Mapped[str] = mapped_column(Encrypted, default="")
    sex: Mapped[str] = mapped_column(String(20), default="unknown")
    role: Mapped[str] = mapped_column(String(20))
    password: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    language: Mapped[str] = mapped_column(String(2), default="en")


class Assignment(Base):
    __tablename__ = "mc_assignments"
    patient: Mapped[str] = mapped_column(String(64), primary_key=True)
    doctor: Mapped[str] = mapped_column(String(64))


class Session(Base):
    __tablename__ = "mc_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    user: Mapped[str] = mapped_column(String(64), index=True)
    csrf: Mapped[str] = mapped_column(String(80))
    expires: Mapped[int] = mapped_column(Integer)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class Test(Base):
    __tablename__ = "mc_tests"
    code: Mapped[str] = mapped_column(String(40), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    name_tr: Mapped[str] = mapped_column(String(120))
    unit: Mapped[str] = mapped_column(String(40))
    loinc: Mapped[str] = mapped_column(String(30), default="")
    specimen: Mapped[str] = mapped_column(String(40), default="plasma")
    context: Mapped[str] = mapped_column(String(40), default="any")


class Rule(Base):
    __tablename__ = "mc_rules"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    test: Mapped[str] = mapped_column(String(40), index=True)
    unit: Mapped[str] = mapped_column(String(40))
    min_years: Mapped[int] = mapped_column(Integer, default=18)
    max_years: Mapped[int] = mapped_column(Integer, default=150)
    sex: Mapped[str] = mapped_column(String(20), default="any")
    low: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    critical_low: Mapped[float] = mapped_column(Float)
    critical_high: Mapped[float] = mapped_column(Float)
    inclusive: Mapped[bool] = mapped_column(Boolean, default=False)
    source: Mapped[str] = mapped_column(Text)
    version: Mapped[str] = mapped_column(String(80))
    approved: Mapped[bool] = mapped_column(Boolean, default=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class Report(Base):
    __tablename__ = "mc_reports"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    patient: Mapped[str] = mapped_column(String(64), index=True)
    created: Mapped[str] = mapped_column(String(40), default=utc)
    actor: Mapped[str] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(20))


class Result(Base):
    __tablename__ = "mc_results"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    report: Mapped[str] = mapped_column(String(64), index=True)
    patient: Mapped[str] = mapped_column(String(64), index=True)
    test: Mapped[str] = mapped_column(String(40))
    value: Mapped[str] = mapped_column(Encrypted)
    unit: Mapped[str] = mapped_column(String(40))
    collected: Mapped[str] = mapped_column(String(40), index=True)
    specimen: Mapped[str] = mapped_column(String(40))
    context: Mapped[str] = mapped_column(String(40))
    flag: Mapped[str] = mapped_column(String(20), index=True)
    rule_snapshot: Mapped[str] = mapped_column(Encrypted)
    released: Mapped[bool] = mapped_column(Boolean, default=False)
    released_at: Mapped[str] = mapped_column(String(40), default="")
    released_by: Mapped[str] = mapped_column(String(64), default="")
    revision_of: Mapped[str] = mapped_column(String(64), default="")
    fingerprint: Mapped[str] = mapped_column(String(64), unique=True)


class Draft(Base):
    __tablename__ = "mc_drafts"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    result: Mapped[str] = mapped_column(String(64), index=True)
    body: Mapped[str] = mapped_column(Encrypted)
    language: Mapped[str] = mapped_column(String(2))
    source: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    previous: Mapped[str] = mapped_column(String(64), default="")
    actor: Mapped[str] = mapped_column(String(64))
    created: Mapped[str] = mapped_column(String(40), default=utc)
    decided_at: Mapped[str] = mapped_column(String(40), default="")
    decided_by: Mapped[str] = mapped_column(String(64), default="")


class Notification(Base):
    __tablename__ = "mc_notifications"
    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    user: Mapped[str] = mapped_column(String(64), index=True)
    patient: Mapped[str] = mapped_column(String(64))
    result: Mapped[str] = mapped_column(String(64))
    event: Mapped[str] = mapped_column(String(30))
    created: Mapped[str] = mapped_column(String(40), default=utc)
    seen: Mapped[bool] = mapped_column(Boolean, default=False)


class Outbox(Base):
    __tablename__ = "mc_outbox"
    id: Mapped[str] = mapped_column(String(200), primary_key=True)
    user: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str] = mapped_column(String(120), default="")
    next_attempt: Mapped[int] = mapped_column(Integer, default=0)


class Audit(Base):
    __tablename__ = "mc_audit"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    actor: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(80))
    target: Mapped[str] = mapped_column(String(200))
    created: Mapped[str] = mapped_column(String(40), default=utc)


class Preview(Base):
    __tablename__ = "mc_previews"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    actor: Mapped[str] = mapped_column(String(64))
    data: Mapped[str] = mapped_column(Encrypted)
    source: Mapped[str] = mapped_column(String(20))
    expires: Mapped[int] = mapped_column(Integer)
    consumed: Mapped[bool] = mapped_column(Boolean, default=False)


class Message(Base):
    __tablename__ = "mc_messages"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    patient: Mapped[str] = mapped_column(String(64), index=True)
    doctor: Mapped[str] = mapped_column(String(64), index=True)
    sender: Mapped[str] = mapped_column(String(64))
    body: Mapped[str] = mapped_column(Encrypted)
    created: Mapped[str] = mapped_column(String(40), default=utc)


class Appointment(Base):
    __tablename__ = "mc_appointments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=identifier)
    patient: Mapped[str] = mapped_column(String(64))
    doctor: Mapped[str] = mapped_column(String(64))
    requested: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(Encrypted)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created: Mapped[str] = mapped_column(String(40), default=utc)


URL = os.getenv("DATABASE_URL", f"sqlite:///{DATA}/medicheck-v1.sqlite")
engine = create_engine(
    URL,
    pool_pre_ping=True,
    connect_args=(
        {"check_same_thread": False, "timeout": 30} if URL.startswith("sqlite") else {}
    ),
)
if URL.startswith("sqlite"):

    @event.listens_for(engine, "connect")
    def pragmas(connection, _):
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("PRAGMA foreign_keys=ON")


DB = sessionmaker(engine, expire_on_commit=False)


def database():
    with DB.begin() as db:
        yield db
