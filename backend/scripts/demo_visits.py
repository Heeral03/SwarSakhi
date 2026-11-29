"""Invented visits for the demo seeds. Each passes the same confirm checks and save as a real
one, writes the same audit rows and is marked mock. No model is called."""

from datetime import date, datetime, time

from sqlmodel import Session

from app.models import Household
from app.routers.form import form_fields
from app.schemas import AiOriginal, ConfirmField, ConfirmRequest, ExtractedField, FormField
from app.services.clock import app_zone, now_utc
from app.services.confirm import check_confirmation
from app.services.extraction import check_answers
from app.services.rules import Rules
from app.services.visits import save_visit

_READINGS = {
    "cord": ("नाल सूखी है", None),
    "baby_weight": ("बच्चे का वज़न 2.9 किलो है", None),
    "baby_temperature": ("बच्चे का तापमान 98.4 है", None),
    "mother_bleeding": ("माँ को ज़्यादा ब्लीडिंग नहीं है", "absent"),
}
_FEEDS_WELL = {"feeding": ("बच्चा दूध अच्छे से पी रहा है", None)}
_NO_SIGN = {"baby_danger_signs": ("कोई खतरे का निशान नहीं है", "absent")}


def _recap(answers: dict) -> str:
    return "".join(f"{quote}। " for quote, _ in answers.values() if quote).strip()


# Three kinds of invented visit: complete, one with a danger sign, one with no temperature.
FULL = _FEEDS_WELL | _READINGS | _NO_SIGN
SIGN = {
    "feeding": ("बच्चा दूध नहीं पी रहा है", None),
    "baby_danger_signs": ("बच्चा दूध नहीं पी रहा है", "present"),
} | _READINGS
NO_TEMPERATURE = {k: v for k, v in FULL.items() if k != "baby_temperature"}


def _resolved(recap: str, day: int, answers: dict, rules: Rules) -> ConfirmRequest:
    """The request the Review screen would send, with each flag dealt with as she might."""
    full = {f.id: {"quote": None, "polarity": None} for f in form_fields(rules, day)}
    for key, (quote, polarity) in answers.items():
        full[key] = {"quote": quote, "polarity": polarity}
    result = check_answers(recap, day, full, rules)
    forms: dict[str, FormField] = {f.id: f for f in form_fields(rules, day)}
    flagged = {gap.field_key for gap in result.gaps}

    def sent(found: ExtractedField) -> ConfirmField:
        form = forms[found.id]
        number = found.value if form.kind == "number" else None
        value, polarity, source = found.value, found.polarity, "ai_verified"
        if found.id in flagged or found.status == "cleared":
            if value is None and polarity is None and form.required:
                source = "skipped"
            elif form.yes_no and polarity:
                source = "typed_edit"  # a tap on the answer
            else:
                source = "accepted_flagged"
        return ConfirmField(
            id=found.id, value=value, number=number, polarity=polarity, source=source,
            ai=AiOriginal(**found.model_dump(include=set(AiOriginal.model_fields))),
        )

    fields = [sent(found) for found in result.fields]
    return ConfirmRequest(
        household_id=0, visit_day=day, recap_text=recap, fields=fields,
        skipped=[f.id for f in fields if f.source == "skipped"], ai_source="mock",
    )


def visit_time(day: date) -> datetime:
    """Noon on that day in the app's time zone. For today, not later than the present moment."""
    noon = datetime.combine(day, time(12), tzinfo=app_zone())
    now = now_utc().astimezone(app_zone())
    return min(noon, now) if day == now.date() else noon


def save_demo_visit(
    session: Session, home: Household, day: int, answers: dict, on: date, today: date, rules: Rules
) -> None:
    """Save one invented visit, dated `on`. A refusal means the invented recap no longer fits
    the rules: fix the recap, never skip the check."""
    request = _resolved(_recap(answers), day, answers, rules)
    request.household_id = home.id
    rebuilt, problems = check_confirmation(request, rules)
    if problems:
        raise RuntimeError(f"demo visit refused by the confirm checks: {problems}")
    save_visit(session, home, request, rebuilt, today, rules, visited_at=visit_time(on))
