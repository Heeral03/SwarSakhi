"""Pydantic schemas for LLM output, verified output, gaps, visit states and copy blocks."""

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field


class ExtractedField(BaseModel):
    """What the LLM says the ASHA said. `quote` must be copied from her recap."""

    value: Optional[str] = None
    quote: Optional[str] = None
    # Set only for the polarity fields in the rules file: is the thing there or not?
    polarity: Optional[Literal["present", "absent"]] = None


class HBNCExtraction(BaseModel):
    """Raw LLM output for one HBNC visit. Every field starts empty (null)."""

    # baby
    baby_weight: ExtractedField = Field(default_factory=ExtractedField)
    baby_temperature: ExtractedField = Field(default_factory=ExtractedField)
    feeding: ExtractedField = Field(default_factory=ExtractedField)  # breastfeeding and attachment
    cord: ExtractedField = Field(default_factory=ExtractedField)
    eyes: ExtractedField = Field(default_factory=ExtractedField)
    activity: ExtractedField = Field(default_factory=ExtractedField)  # body tone and cry
    baby_danger_signs: ExtractedField = Field(default_factory=ExtractedField)
    # mother
    mother_bleeding: ExtractedField = Field(default_factory=ExtractedField)
    mother_temperature: ExtractedField = Field(default_factory=ExtractedField)
    mother_general: ExtractedField = Field(default_factory=ExtractedField)
    # visit
    advice_given: ExtractedField = Field(default_factory=ExtractedField)
    referral_noted: ExtractedField = Field(default_factory=ExtractedField)


FIELD_KEYS: tuple[str, ...] = tuple(HBNCExtraction.model_fields.keys())


VerifyStatus = Literal["empty", "verified_exact", "cleared"]
ClearReason = Literal["no_quote", "quote_too_short", "quote_not_found"]


class VerifiedField(BaseModel):
    """A field after the verifier ran. A cleared field has no value or quote, only a reason."""

    value: Optional[str] = None
    quote: Optional[str] = None
    status: VerifyStatus = "empty"
    reason: Optional[ClearReason] = None
    warnings: list[str] = Field(default_factory=list)


class VerifiedExtraction(BaseModel):
    """Same keys as HBNCExtraction, each a VerifiedField. Unverified fields are cleared."""

    baby_weight: VerifiedField = Field(default_factory=VerifiedField)
    baby_temperature: VerifiedField = Field(default_factory=VerifiedField)
    feeding: VerifiedField = Field(default_factory=VerifiedField)
    cord: VerifiedField = Field(default_factory=VerifiedField)
    eyes: VerifiedField = Field(default_factory=VerifiedField)
    activity: VerifiedField = Field(default_factory=VerifiedField)
    baby_danger_signs: VerifiedField = Field(default_factory=VerifiedField)
    mother_bleeding: VerifiedField = Field(default_factory=VerifiedField)
    mother_temperature: VerifiedField = Field(default_factory=VerifiedField)
    mother_general: VerifiedField = Field(default_factory=VerifiedField)
    advice_given: VerifiedField = Field(default_factory=VerifiedField)
    referral_noted: VerifiedField = Field(default_factory=VerifiedField)


GapKind = Literal["missing", "needs_check"]


class Gap(BaseModel):
    """A field the ASHA should look at. The app flags it; it never fills it."""

    field_key: str
    kind: GapKind
    message_key: str  # i18n key, for example "gap.missing"


class Block(BaseModel):
    """One copy block, in the order of the government form."""

    label: str
    field_keys: list[str]
    lines: list[str] = Field(default_factory=list)


VisitState = Literal["done", "due_today", "overdue", "upcoming"]


class VisitStatus(BaseModel):
    """One scheduled HBNC visit, computed by plain code."""

    visit_day: int
    due_date: date
    state: VisitState


class HealthResponse(BaseModel):
    status: str
