"""SQLModel tables. Status fields are plain strings; allowed values are listed in each docstring."""

from datetime import date, datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Asha(SQLModel, table=True):
    """A health worker who can log in. Demo accounts only in this version."""

    __tablename__ = "ashas"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    village_or_ward: str
    pin_hash: str  # argon2id; the PIN itself is never stored
    created_at: datetime = Field(default_factory=utcnow)
    is_demo: bool = False  # listed with its PIN on the login screen
    # Added in P13: the same name and village in each script, only as typed or seeded.
    name_hi: Optional[str] = None
    name_en: Optional[str] = None
    village_hi: Optional[str] = None
    village_en: Optional[str] = None


class RevokedSession(SQLModel, table=True):
    """A session that was logged out before it expired."""

    token_id: str = Field(primary_key=True)
    expires_at: int  # unix time; the row is useless after this


class ExtractUsage(SQLModel, table=True):
    """How many real LLM extraction calls were made on one day."""

    day: str = Field(primary_key=True)  # YYYY-MM-DD, the server's date
    calls: int = 0


class Mother(SQLModel, table=True):
    """One woman's profile. Her pregnancies and babies hang from it: one continuous record."""

    id: Optional[int] = Field(default=None, primary_key=True)
    asha_id: int = Field(foreign_key="ashas.id", index=True)
    name: str
    village: str
    note: str = ""
    created_at: datetime = Field(default_factory=utcnow)
    # Added in P13: the same name and village in each script, only as typed or seeded.
    name_hi: Optional[str] = None
    name_en: Optional[str] = None
    village_hi: Optional[str] = None
    village_en: Optional[str] = None


class Pregnancy(SQLModel, table=True):
    """Pregnant until a delivery date is recorded. Dates are what the ASHA enters, never worked out."""

    id: Optional[int] = Field(default=None, primary_key=True)
    asha_id: int = Field(index=True)
    mother_id: int = Field(foreign_key="mother.id", index=True)
    registered_on: date
    edd: Optional[date] = None  # expected delivery date, as entered
    delivery_date: Optional[date] = None
    delivery_place: Optional[str] = None  # "home" | "institution"


class CareEntry(SQLModel, table=True):
    """One dated note she recorded. No schedule, due date or judgement comes from it.

    kind: "anc" and "pnc" belong to a mother; "hbyc", "weight" and "immunisation" to a baby.
    """

    id: Optional[int] = Field(default=None, primary_key=True)
    asha_id: int = Field(index=True)
    mother_id: Optional[int] = Field(default=None, index=True)
    household_id: Optional[int] = Field(default=None, index=True)
    pregnancy_id: Optional[int] = None  # ANC: the open one. PNC: the last delivered one.
    kind: str
    entry_date: date
    value: Optional[str] = None  # weight in kg, or the vaccine as she wrote it
    note: str = ""
    created_at: datetime = Field(default_factory=utcnow)


class Household(SQLModel, table=True):
    """One mother and baby. Fictional data only in version 1."""

    id: Optional[int] = Field(default=None, primary_key=True)
    mother_name: str
    baby_name: str
    village: str
    delivery_type: str  # "institutional" | "home"
    birth_date: date
    # Added in P8. Nullable, so older databases keep their rows. No owner = shown to nobody.
    asha_id: Optional[int] = Field(default=None, foreign_key="ashas.id", index=True)
    # Set by registration. Seeded and older rows have none of these.
    baby_sex: Optional[str] = None  # "girl" | "boy" | "not_told"
    family_note: Optional[str] = None
    created_at: Optional[datetime] = None  # when registered; starts the 24-hour correction window
    corrected_at: Optional[datetime] = None  # birth date or delivery place was corrected (once)
    hbnc_closed: Optional[bool] = None  # registered too old for any HBNC visit
    twin_order: Optional[int] = None  # 1 or 2 for twins, so they can be told apart
    mother_id: Optional[int] = Field(default=None, index=True)  # her profile
    # Added in P13: the baby's name (not the mother's) and the village in each script. The
    # mother's pair is on her profile.
    name_hi: Optional[str] = None
    name_en: Optional[str] = None
    village_hi: Optional[str] = None
    village_en: Optional[str] = None


class Visit(SQLModel, table=True):
    """One HBNC visit. visit_day is the day count from the rules file (1, 3, 7, ...)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    visit_day: int
    status: str = "draft"  # "draft" | "saved"
    raw_text: str = ""
    asha_id: Optional[int] = Field(default=None, index=True)  # who saved it (P8)
    is_mock: Optional[bool] = None  # P7: from a canned result (sample or demo data). Empty = older.
    created_at: datetime = Field(default_factory=utcnow)
    saved_at: Optional[datetime] = None
    # Added in P13: form questions the ASHA answered herself, a JSON list of
    # {key, value, by: "asha", time}. Never AI-extracted; see services/form_answers.py.
    form_answers: Optional[str] = None


class VisitField(SQLModel, table=True):
    """One form field on a visit, with the quote it was copied from."""

    id: Optional[int] = Field(default=None, primary_key=True)
    visit_id: int = Field(foreign_key="visit.id", index=True)
    field_key: str
    value: Optional[str] = None
    quote: Optional[str] = None
    status: str = "missing"  # "confirmed" | "flagged" | "missing" | "edited"
    # Added in P5. Nullable, so older databases can gain them without losing rows.
    number: Optional[str] = None  # number fields, read by code
    polarity: Optional[str] = None  # yes/no fields: "present" | "absent"
    source: Optional[str] = None  # ai_verified, accepted_flagged, typed_edit, dictated_fix, skipped
    # Added in P6: she pressed "Sahi hai" while the card was flagged.
    accepted_flag: Optional[bool] = None
    # Added in P3F, danger-sign field only: a JSON list of signs in the ASHA's own words.
    added_signs: Optional[str] = None
    # Danger-sign field only: the recap words shown when the AI's own answer was "present".
    ai_sign_words: Optional[str] = None
    # Added in P7: she had to deal with this field before saving. Empty on older rows.
    needed_review: Optional[bool] = None


class FollowUp(SQLModel, table=True):
    """A next step for the household, such as the next visit date."""

    id: Optional[int] = Field(default=None, primary_key=True)
    household_id: int = Field(foreign_key="household.id", index=True)
    due_date: date
    kind: str  # e.g. "next_visit" | "referral"
    note: str = ""
    done: bool = False


class AuditLog(SQLModel, table=True):
    """Append-only record of raw text, edits and flags. payload_json holds a JSON string."""

    id: Optional[int] = Field(default=None, primary_key=True)
    visit_id: Optional[int] = Field(default=None, foreign_key="visit.id", index=True)
    event: str
    payload_json: str = "{}"
    created_at: datetime = Field(default_factory=utcnow)
    # Added in P8: who did it and for which baby. Empty on rows written before that.
    asha_id: Optional[int] = None
    household_id: Optional[int] = None
