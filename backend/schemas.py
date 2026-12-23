from datetime import datetime, date, timezone, timedelta
from typing import Literal
from pydantic import BaseModel, Field, field_validator, model_validator, ConfigDict


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Login(Input):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=256)


class Account(Input):
    username: str = Field(pattern=r"^[a-zA-Z0-9._-]{3,80}$")
    name: str = Field(min_length=2, max_length=120)
    email: str = Field(default="", max_length=200)
    password: str = Field(min_length=12, max_length=256)
    dob: date | None = None
    sex: Literal["female", "male", "unknown"] = "unknown"
    role: Literal["patient", "doctor", "lab", "admin"]

    @field_validator("email")
    @classmethod
    def email_valid(cls, v):
        if v and ("@" not in v or "\n" in v or "\r" in v):
            raise ValueError("Invalid email.")
        return v

    @model_validator(mode="after")
    def birth_valid(self):
        if self.role == "patient" and not self.dob:
            raise ValueError("Patients require a date of birth.")
        if self.dob and (self.dob > date.today() or self.dob.year < 1870):
            raise ValueError("Invalid date of birth.")
        return self


class Access(Input):
    active: bool
    role: Literal["patient", "doctor", "lab", "admin"]


class Link(Input):
    patient: str
    doctor: str


class Entry(Input):
    patient: str = Field(min_length=1, max_length=64)
    test: str = Field(min_length=1, max_length=40)
    value: float = Field(allow_inf_nan=False)
    unit: str = Field(min_length=1, max_length=40)
    collected: datetime
    specimen: str = Field(default="plasma", max_length=40)
    context: Literal["random", "fasting", "any"] = "any"
    revision_of: str = Field(default="", max_length=64)

    @field_validator("collected")
    @classmethod
    def valid_date(cls, v):
        if v.tzinfo is None:
            raise ValueError("Collection date requires timezone.")
        if v > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("Collection date is in the future.")
        return v.astimezone(timezone.utc)


class Intake(Input):
    items: list[Entry] = Field(min_length=1, max_length=500)


class DraftInput(Input):
    body: str = Field(min_length=1, max_length=8000)
    language: Literal["en", "tr"] = "en"
    previous: str = ""


class AIInput(Input):
    language: Literal["en", "tr"] = "en"
    use_provider: bool = False


class ImportRows(Input):
    rows: list[dict] = Field(min_length=1, max_length=500)
    source: Literal["csv", "pdf"] = "csv"


class Confirm(Input):
    preview_id: str


class Decision(Input):
    decision: Literal["approve", "reject"]


class Language(Input):
    language: Literal["en", "tr"]


class MessageInput(Input):
    patient: str
    body: str = Field(min_length=1, max_length=4000)


class AppointmentInput(Input):
    requested: datetime
    reason: str = Field(min_length=2, max_length=1000)

    @field_validator("requested")
    @classmethod
    def future(cls, v):
        if v.tzinfo is None or v <= datetime.now(timezone.utc):
            raise ValueError("Choose a future date with timezone.")
        return v.astimezone(timezone.utc)


class AppointmentDecision(Input):
    status: Literal["accepted", "declined"]


class Catalogue(Input):
    code: str = Field(pattern=r"^[a-z0-9_]{2,40}$")
    name: str = Field(min_length=2, max_length=120)
    name_tr: str = Field(min_length=2, max_length=120)
    unit: str = Field(min_length=1, max_length=40)
    loinc: str = Field(default="", max_length=30)
    specimen: str = Field(default="plasma", max_length=40)
    context: Literal["any", "random", "fasting"] = "any"


class RuleInput(Input):
    test: str
    unit: str
    min_years: int = Field(default=18, ge=0, le=150)
    max_years: int = Field(default=150, ge=0, le=150)
    sex: Literal["any", "female", "male", "unknown"] = "any"
    low: float = Field(allow_inf_nan=False)
    high: float = Field(allow_inf_nan=False)
    critical_low: float = Field(allow_inf_nan=False)
    critical_high: float = Field(allow_inf_nan=False)
    inclusive: bool = False
    source: str = Field(min_length=8, max_length=1000)
    version: str = Field(min_length=1, max_length=80)
    approved: bool = False
    replace_id: str = ""

    @model_validator(mode="after")
    def order(self):
        if not self.source.startswith(("https://", "http://")):
            raise ValueError("Source must be an HTTP(S) URL.")
        if not self.critical_low < self.low < self.high < self.critical_high:
            raise ValueError("Require critical low < low < high < critical high.")
        if self.min_years > self.max_years:
            raise ValueError("Age range is reversed.")
        return self
