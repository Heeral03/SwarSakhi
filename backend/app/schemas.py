"""Pydantic schemas for LLM output, verified output, gaps, visit states and copy blocks."""

from datetime import date, datetime
from datetime import date as Day
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, create_model, field_validator

from app.services.rules import Rules, field_specs, load_rules


VerifyStatus = Literal["empty", "verified_exact", "cleared"]
ClearReason = Literal["no_quote", "quote_too_short", "quote_not_found"]
Polarity = Literal["present", "absent"]


class ExtractedField(BaseModel):
    """One form field. The verifier reads value, quote and polarity.

    In an API result (ExtractionResult) `id`, `status`, `reason` and `warnings` are filled too.
    """

    id: Optional[str] = None
    value: Optional[str] = None
    quote: Optional[str] = None
    # API result only: the recap clause or sentence to show. The quote when not snapped.
    display_text: Optional[str] = None
    # API result only: the full sentence(s) holding the quote, so cut words can be seen.
    sentence_text: Optional[str] = None
    # Set only for the polarity fields in the rules file: is the thing there or not?
    polarity: Optional[Polarity] = None
    status: Optional[VerifyStatus] = None
    reason: Optional[ClearReason] = None
    warnings: list[str] = Field(default_factory=list)


class VerifiedField(BaseModel):
    """A field after the verifier ran. A cleared field has no value or quote, only a reason."""

    value: Optional[str] = None
    quote: Optional[str] = None
    status: VerifyStatus = "empty"
    reason: Optional[ClearReason] = None
    warnings: list[str] = Field(default_factory=list)


# The field names come from `fields` in rules/hbnc.yaml and are typed nowhere else.
FIELD_KEYS: tuple[str, ...] = tuple(spec.id for spec in field_specs(load_rules()))


def _one_per_field(name: str, field_type: type[BaseModel], doc: str) -> type[BaseModel]:
    fields: dict[str, Any] = {
        key: (field_type, Field(default_factory=field_type)) for key in FIELD_KEYS
    }
    return create_model(name, __doc__=doc, **fields)


HBNCExtraction = _one_per_field(
    "HBNCExtraction", ExtractedField, "Verifier input: one ExtractedField per form field."
)
VerifiedExtraction = _one_per_field(
    "VerifiedExtraction", VerifiedField, "Verifier output. Unverified fields are cleared."
)


class LLMField(BaseModel):
    """All the model may return for a field. There is no `value`: the model selects, code writes."""

    # No defaults and no extra keys, as strict JSON schema requires.
    model_config = ConfigDict(extra="forbid")

    quote: Optional[str]
    polarity: Optional[Polarity]


def build_llm_output_model(rules: Rules) -> type[BaseModel]:
    """The LLMOutput model: one required LLMField per field in the rules."""
    ids = [spec.id for spec in field_specs(rules)]
    if unknown := set(ids) - set(FIELD_KEYS):
        raise ValueError(f"fields unknown to the form: {sorted(unknown)}")
    fields: dict[str, Any] = {key: (LLMField, ...) for key in ids}
    return create_model("LLMOutput", __config__=ConfigDict(extra="forbid"), **fields)


GapKind = Literal["missing", "needs_check"]


class Gap(BaseModel):
    """A field the ASHA should look at. The app flags it; it never fills it."""

    field_key: str
    kind: GapKind
    message_key: str  # i18n key, for example "gap.missing"


MAX_RECAP_CHARS = 5000  # a 60 second recap is far shorter; keeps within the token limit


class ExtractRequest(BaseModel):
    recap_text: str = Field(max_length=MAX_RECAP_CHARS)
    visit_day: int

    @field_validator("recap_text")
    @classmethod
    def _not_blank(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("recap_text is blank")
        return text

    @field_validator("visit_day")
    @classmethod
    def _scheduled_day(cls, day: int) -> int:
        # A wrong day would silently drop that day's required fields.
        known = {d for days in load_rules()["visit_days"].values() for d in days}
        if day not in known:
            raise ValueError(f"visit_day must be one of {sorted(known)}")
        return day


class ExtractionResult(BaseModel):
    """What POST /api/visits/extract returns. Nothing here is saved."""

    visit_day: int
    fields: list[ExtractedField]
    gaps: list["Gap"]


class Block(BaseModel):
    """One copy block, in the order of the government form."""

    title: str
    lines: list[str] = Field(default_factory=list)
    text: str = ""  # the lines joined, ready to copy


VisitState = Literal["done", "due_today", "overdue", "upcoming"]


class VisitStatus(BaseModel):
    """One scheduled HBNC visit, computed by plain code."""

    visit_day: int
    due_date: date
    state: VisitState
    done_on: Optional[date] = None  # the day it was saved
    days_late: Optional[int] = None  # only for an overdue visit


DueState = Literal["overdue", "due", "later"]


class HomeNames(BaseModel):
    """The names to show, in the language asked for. The other fields stay as stored."""

    display_name: str = ""  # the baby's given name; empty when none was given
    mother_display_name: str = ""
    display_village: str = ""


class PlaceNames(BaseModel):
    """The same for a woman or an ASHA."""

    display_name: str = ""
    display_village: str = ""


class HouseholdSummary(HomeNames):
    """One row of GET /api/households."""

    id: int
    mother_name: str
    baby_name: str
    twin_order: Optional[int] = None
    mother_id: Optional[int] = None
    baby_sex: Optional[str] = None
    village: str
    delivery_type: str
    age_days: int
    next_visit_day: int
    next_visit_due: date
    due_state: DueState


class TodayCard(HomeNames):
    """One baby on the Today page, with the one visit the card is about."""

    household_id: int
    mother_name: str
    baby_name: str
    twin_order: Optional[int]
    baby_sex: Optional[str]
    village: str
    age_days: int
    visit_day: int
    due_date: date
    days_late: int = 0
    visit_id: Optional[int] = None  # the record saved today


class TodayView(BaseModel):
    """GET /api/today. Each baby is in one list at most."""

    date: Day
    overdue: list[TodayCard]
    due_today: list[TodayCard]
    done_today: list[TodayCard]
    coming: list[TodayCard]


BabySex = Literal["girl", "boy", "not_told"]
DeliveryPlace = Literal["home", "institution"]


# `extra="forbid"` matters here: an ID number, phone number, caste or bank detail sent by
# mistake is refused, not silently accepted. Lengths are checked in services/registration.py.
class RegisterBaby(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mother_name: str
    baby_name: str = ""
    # The same names in the other script, if she types them. Nothing is transliterated.
    mother_name_other: str = ""
    baby_name_other: str = ""
    baby_sex: BabySex = "not_told"
    birth_date: date
    delivery_place: DeliveryPlace
    village: str = ""  # empty = the ASHA's village
    family_note: str = ""
    # A twin may share the mother and birth date of one other baby, and must say which it is.
    twin: StrictBool = False
    twin_order: Optional[Literal[1, 2]] = None
    # Link to this woman's profile; her name is then taken from it.
    mother_id: Optional[int] = Field(default=None, ge=1, le=2**31)
    # "A different woman with the same name": without it, a known name is asked about.
    new_mother: StrictBool = False


class EditBaby(BaseModel):
    """The only values that can be edited. Left out = unchanged."""

    model_config = ConfigDict(extra="forbid")

    baby_name: Optional[str] = None
    family_note: Optional[str] = None
    village: Optional[str] = None


class CorrectBaby(BaseModel):
    """Once, within 24 hours of registration."""

    model_config = ConfigDict(extra="forbid")

    birth_date: Optional[date] = None
    delivery_place: Optional[DeliveryPlace] = None


class BabyDetail(HomeNames):
    id: int
    mother_name: str
    baby_name: str  # may be empty; the screen then shows "<mother>'s baby"
    baby_sex: BabySex
    birth_date: date
    delivery_place: DeliveryPlace
    village: str
    family_note: str
    twin_order: Optional[int]
    mother_id: Optional[int] = None
    age_days: int
    hbnc_closed: bool
    can_correct: bool
    visits: list[VisitStatus]


RecordStatus = Literal["pending", "all_done", "over_42"]


class RecordRow(HomeNames):
    """One row of GET /api/households/records."""

    id: int
    mother_name: str
    baby_name: str
    twin_order: Optional[int]
    mother_id: Optional[int] = None
    baby_sex: Optional[str] = None
    birth_date: date
    age_days: int
    status: RecordStatus
    next_visit_day: Optional[int]
    next_visit_due: Optional[date]
    last_visit_day: Optional[int] = None  # the latest visit day saved
    last_visit_on: Optional[date] = None


class SavedVisitRow(BaseModel):
    """One row of GET /api/households/{id}/visits."""

    visit_id: int
    visit_day: int
    saved_on: date  # the server's local date
    reviews_resolved: Optional[int]  # None for visits saved before this was kept


class ReportVisit(HomeNames):
    """One row of GET /api/reports/visits."""

    visit_id: int
    household_id: int
    visit_day: int
    saved_on: date
    mother_name: str
    baby_name: str
    twin_order: Optional[int]


class MonthlySummary(BaseModel):
    """GET /api/reports/monthly"""

    month: str  # YYYY-MM
    as_of: date  # the day overdue_now was counted
    visits_done: int
    overdue_now: int
    babies_visited: int
    danger_sign_present: int
    with_not_taken: int


MotherStatus = Literal["pregnant", "mother"]


class RegisterPregnancy(BaseModel):
    """A pregnant woman: a new profile, or a new pregnancy on an existing one (mother_id)."""

    model_config = ConfigDict(extra="forbid")

    name: str = ""
    name_other: str = ""  # in the other script, if typed
    village: str = ""  # empty = the ASHA's village
    note: str = ""
    edd: Optional[date] = None  # only what is entered; never worked out
    mother_id: Optional[int] = Field(default=None, ge=1, le=2**31)
    new_mother: StrictBool = False


class RecordDelivery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    delivery_date: date
    delivery_place: DeliveryPlace


class _NewEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entry_date: date
    value: str = ""
    note: str = ""


class MotherEntry(_NewEntry):
    kind: Literal["anc", "pnc"]


class BabyEntry(_NewEntry):
    kind: Literal["hbyc", "weight", "immunisation"]


class CareEntryOut(BaseModel):
    id: int
    kind: str
    entry_date: date
    value: Optional[str]
    note: str


class MotherEntryOut(CareEntryOut):
    pregnancy_id: Optional[int]


class MotherRow(PlaceNames):
    id: int
    name: str
    village: str
    status: MotherStatus
    edd: Optional[date]  # of the current pregnancy
    baby_count: int


class PregnancyOut(BaseModel):
    id: int
    registered_on: date
    edd: Optional[date]
    delivery_date: Optional[date]
    delivery_place: Optional[str]


class MotherVisit(HomeNames):
    """A saved home visit for one of her babies."""

    visit_id: int
    household_id: int
    visit_day: int
    saved_on: date
    baby_name: str
    twin_order: Optional[int]


class MotherDetail(PlaceNames):
    id: int
    name: str
    village: str
    note: str
    status: MotherStatus
    pregnancies: list[PregnancyOut]  # newest first
    babies: list[RecordRow]
    entries: list[MotherEntryOut]  # ANC and PNC, newest first
    visits: list[MotherVisit]  # newest first


class FormField(BaseModel):
    """One row of GET /api/form."""

    id: str
    label: str
    kind: str  # "text" | "number"
    required: bool  # for the requested visit day
    unit: str = ""  # from the rules, for example "kg"
    label_hi: str = ""
    yes_no: bool = False  # a polarity field: answered "present" or "absent"


class ParseNumberRequest(BaseModel):
    text: str = Field(max_length=500)
    field_id: Optional[str] = None  # when given, each number is checked for this field


class ParsedNumbers(BaseModel):
    numbers: list[str]
    checks: dict[str, list[str]]  # warnings for each number


FixSource = Literal["ai_verified", "accepted_flagged", "typed_edit", "dictated_fix", "skipped"]


def _blank_to_none(text: Optional[str]) -> Optional[str]:
    return text if text and text.strip() else None


class AiOriginal(BaseModel):
    """The extraction result for a field, as the browser received it."""

    value: Optional[str] = None
    quote: Optional[str] = None
    polarity: Optional[Polarity] = None
    status: VerifyStatus
    reason: Optional[ClearReason] = None
    warnings: list[str] = Field(default_factory=list, max_length=20)


MAX_SIGN_CHARS = 120  # one added danger sign, after trimming
# Far more than a visit needs. They only stop an oversized request.
MAX_SIGNS = 50
MAX_SIGN_EVENTS = 500


class SignEvent(BaseModel):
    """One add or remove of a danger sign on the Review screen, as the phone saw it."""

    action: Literal["added", "removed"]
    text: str = Field(max_length=MAX_RECAP_CHARS)
    index: int  # its place in the list when it was added or removed
    time: datetime  # the phone's clock


class ConfirmField(BaseModel):
    id: str
    value: Optional[str] = Field(default=None, max_length=MAX_RECAP_CHARS)
    number: Optional[str] = Field(default=None, max_length=50)
    polarity: Optional[Polarity] = None
    source: FixSource
    # She pressed "Sahi hai" on warnings raised by her own fix (unit or range).
    acknowledged: bool = False
    ai: AiOriginal
    # Danger-sign field only: signs in the ASHA's own words, and how that list came about.
    added_signs: Optional[list[str]] = Field(default=None, max_length=MAX_SIGNS)
    sign_events: Optional[list[SignEvent]] = Field(default=None, max_length=MAX_SIGN_EVENTS)

    _blank = field_validator("value", "number")(_blank_to_none)


class ConfirmRequest(BaseModel):
    household_id: int
    visit_day: int
    recap_text: str = Field(max_length=MAX_RECAP_CHARS)  # stored exactly as sent
    fields: list[ConfirmField] = Field(max_length=100)
    skipped: list[str] = Field(default_factory=list, max_length=100)
    ai_source: Literal["llm", "mock"] = "llm"

    @field_validator("recap_text")
    @classmethod
    def _not_blank(cls, text: str) -> str:
        if not text.strip():
            raise ValueError("recap_text is blank")
        return text


class ConfirmResponse(BaseModel):
    visit_id: int
    next_visit_day: Optional[int]
    next_visit_date: Optional[date]
    next_visit_state: Optional[VisitState]


class SavedField(BaseModel):
    id: str
    label: str
    label_hi: str = ""
    kind: str
    unit: str
    yes_no: bool
    value: Optional[str]
    number: Optional[str]
    polarity: Optional[str]
    quote: Optional[str]
    source: Optional[str]
    status: str
    added_signs: list[str] = Field(default_factory=list)


class SavedVisit(HomeNames):
    """GET /api/visits/{id}"""

    id: int
    household_id: int
    mother_name: str
    baby_name: str
    twin_order: Optional[int] = None
    visit_day: int
    recap_text: str
    saved_at: Optional[datetime]
    next_visit_day: Optional[int]
    next_visit_date: Optional[date]
    next_visit_state: Optional[VisitState]
    fields: list[SavedField]


class FollowUpItem(BaseModel):
    kind: Literal["next_visit", "not_taken", "accepted_flag"]
    field_id: Optional[str] = None
    label: Optional[str] = None
    value: Optional[str] = None
    visit_day: Optional[int] = None
    due_date: Optional[date] = None
    state: Optional[VisitState] = None


class VisitOutput(HomeNames):
    """GET /api/visits/{id}/output"""

    visit_id: int
    household_id: int
    mother_name: str
    baby_name: str
    twin_order: Optional[int] = None
    visit_day: int
    blocks: list[Block]
    follow_ups: list[FollowUpItem]


class RecordLine(BaseModel):
    """One "label | value" line of a card."""

    label: str
    value: Optional[str] = None  # in the app's words
    words: Optional[str] = None  # her words, quoted; never translated
    words_caption: Optional[str] = None
    blank: bool = False  # nothing saved to show here; shown grey
    compare: Optional[list[str]] = None  # monthly: without and with this visit


class RecordSection(BaseModel):
    heading: Optional[str] = None
    columns: Optional[list[str]] = None  # headings over `compare`
    lines: list[RecordLine]


class RecordBlock(BaseModel):
    """One of the other records made from a saved visit."""

    key: Literal["diary_line", "history_entry", "next_visit", "monthly_effect"]
    title: str  # in the language asked for, like the note, text and source labels
    status: Literal["generated", "draft"]
    text: Optional[str]  # what is copied, made from `sections`
    sections: list[RecordSection] = Field(default_factory=list)
    sources: list[str]  # the saved field keys whose values are in the text
    source_labels: list[str]
    copyable: bool  # only when there is text
    note: Optional[str] = None  # what has not been checked, or what the text depends on
    link: Optional[str] = None  # an existing screen of the app


class SummaryCard(BaseModel):
    """What she said on this visit, as saved: at most 8 rows."""

    title: str
    lines: list[RecordLine]
    text: str  # what is copied: these rows
    more: int = 0  # saved values that did not fit; the history record has them all
    more_note: Optional[str] = None


AnswerType = Literal["number", "yes_no", "yes_no_na", "text"]


class StillToFill(BaseModel):
    """A form row the app does not hold and she has not answered."""

    key: str
    label: str
    type: AnswerType


class FormQuestion(StillToFill):
    """One question she can answer, with the answer she gave, if any."""

    group: str  # the form's heading over the row
    unit: Optional[str] = None  # the word after a number
    answer: Optional[str] = None  # as stored: yes, no, na, a number or text
    answer_words: Optional[str] = None  # the same in the chosen language


class FormAnswerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(max_length=40)
    value: Optional[str] = Field(default=None, max_length=1000)  # None or "": not asked


class FormAnswerSaved(BaseModel):
    key: str
    value: Optional[str]
    warnings: list[str] = Field(default_factory=list)


class VisitRecords(BaseModel):
    """GET /api/visits/{id}/records"""

    visit_id: int
    saved_on: Day
    summary: SummaryCard
    blocks: list[RecordBlock]
    still_to_fill: list[StillToFill]
    ask_now: list[str]  # the keys of the short list not yet answered
    questions: list[FormQuestion]  # every answerable row, in the same order
    extra_note: Optional[str] = None
    checks: list[str] = Field(default_factory=list)  # plain lines for her to look at


class LoginRequest(BaseModel):
    asha_id: int = Field(ge=1, le=2**31)
    # Not limited here on purpose: anything that is not the PIN is simply a wrong PIN.
    pin: str


class Me(PlaceNames):
    """The logged-in ASHA."""

    asha_id: int
    name: str
    village_or_ward: str
    # Both spellings, so the header can follow the language switch without asking again.
    name_hi: Optional[str] = None
    name_en: Optional[str] = None
    village_hi: Optional[str] = None
    village_en: Optional[str] = None


class DemoAccount(Me):
    """A demo login, with its PIN, for judges. Mock data only."""

    pin: str


class HealthResponse(BaseModel):
    status: str


ExtractionResult.model_rebuild()
