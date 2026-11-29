"""Saves a confirmed visit with its follow-up and audit row, and reads it back."""

import hashlib
import json
from datetime import date, datetime, timezone

from sqlmodel import Session, select

from app.config import get_settings
from app.models import FollowUp, Household, Visit, VisitField
from app.routers.form import form_fields
from app.schemas import (
    ConfirmField,
    ConfirmRequest,
    ConfirmResponse,
    ExtractionResult,
    SavedField,
    SavedVisit,
    VisitOutput,
    VisitStatus,
)
from app.services import audit
from app.services.confirm import (
    accepted_while_flagged,
    added_signs,
    ai_answer,
    clean_sign,
    fix_warnings,
    is_flagged,
)
from app.services.extraction import DANGER_SIGN_FIELD, build_system_prompt
from app.services.llm_cache import rules_hash
from app.services.names import household_names
from app.services.output_blocks import Lang, build_blocks, build_follow_ups
from app.services.rules import Rules, field_specs
from app.services.scheduling import next_visit_after

_FIELD_STATUS = {
    "ai_verified": "confirmed",
    "accepted_flagged": "confirmed",
    "typed_edit": "edited",
    "dictated_fix": "edited",
    "skipped": "missing",
}


def visit_after(
    session: Session, home: Household, visit_day: int, today: date, rules: Rules
) -> VisitStatus | None:
    """The next scheduled visit after `visit_day`. Home lists earlier missed ones separately."""
    done = {
        visit.visit_day
        for visit in session.exec(
            select(Visit).where(Visit.household_id == home.id, Visit.status == "saved")
        )
    }
    if home.hbnc_closed:
        return None
    return next_visit_after(home.delivery_type, home.birth_date, visit_day, done, today, rules)


def _audit_payload(
    request: ConfirmRequest, rebuilt: ExtractionResult, rules: Rules, now: datetime
) -> dict:
    forms = {form.id: form for form in form_fields(rules, request.visit_day)}
    sent = {field.id: field for field in request.fields}
    specs = {spec.id: spec for spec in field_specs(rules)}
    ai_output, edits = [], []
    for checked in rebuilt.fields:
        field = sent[checked.id]
        ai_output.append(
            {
                "id": checked.id,
                "status": field.ai.status,
                "reason": field.ai.reason,
                "quote": field.ai.quote,
                "value": field.ai.value,
                "polarity": field.ai.polarity,
                "warnings": checked.warnings,  # worked out again by the server
                "warnings_sent": field.ai.warnings,
            }
        )
        if field.source == "ai_verified":
            continue
        old = ai_answer(checked, forms[checked.id])
        edit = {
            "field": checked.id,
            "source": field.source,
            "old_value": old.value, "new_value": field.value,
            "old_number": old.number, "new_number": field.number,
            "old_polarity": old.polarity, "new_polarity": field.polarity,
        }
        if warnings := fix_warnings(field, specs[checked.id]):
            edit |= {"fix_warnings": warnings, "acknowledged": field.acknowledged}
        if signs := added_signs(field):
            edit["added_signs"] = signs
        edits.append(edit)
    mock = request.ai_source == "mock"
    return {
        "recap_text": request.recap_text,
        "visit_day": request.visit_day,
        "ai_output": ai_output,
        "flags": [gap.model_dump() for gap in rebuilt.gaps],
        "edits": edits,
        "ai_source": request.ai_source,
        # The server's settings at confirm time. A canned result came from no model.
        "model": None if mock else get_settings().LLM_MODEL,
        "prompt_version": hashlib.sha256(build_system_prompt(rules).encode("utf-8")).hexdigest(),
        "rules_hash": rules_hash(rules),
        "time": now.isoformat(),
    }


def _sign_rows(field: ConfirmField, now: datetime) -> list[tuple[str, dict]]:
    """One audit event per added or removed danger sign, in the order it happened.

    The time is the phone's, which the server cannot check. A request with signs but no
    history gets one "added" per sign, with the server's time.
    """
    if field.sign_events is None:
        changes = [("added", sign, now, "server") for sign in added_signs(field)]
    else:
        changes = [(e.action, clean_sign(e.text), e.time, "phone") for e in field.sign_events]
    return [
        (
            f"danger_sign_{action}",
            {"field": field.id, "text": said, "time": time.isoformat(), "time_from": source,
             "recorded_at": now.isoformat()},
        )
        for action, said, time, source in changes
    ]


def save_visit(
    session: Session,
    home: Household,
    request: ConfirmRequest,
    rebuilt: ExtractionResult,
    today: date,
    rules: Rules,
    *,
    visited_at: datetime | None = None,
) -> ConfirmResponse:
    """Write everything in one transaction. Call only after check_confirmation found no problems.

    `visited_at` dates a mock visit in the past, for demo data (scripts/seed_demo.py). No
    route passes it, and it is refused for anything but a mock result. The audit rows always
    carry the real time, and say what date was given.
    """
    mock = request.ai_source == "mock"
    if visited_at is not None and not mock:
        raise ValueError("only a mock visit can be given another date")
    now = datetime.now(timezone.utc)
    # SQLite drops the zone, so every stored time must already be UTC.
    saved_at = visited_at.astimezone(timezone.utc) if visited_at else now
    visit = Visit(
        household_id=home.id, visit_day=request.visit_day, status="saved",
        raw_text=request.recap_text, saved_at=saved_at, asha_id=home.asha_id, is_mock=mock,
    )
    session.add(visit)
    session.flush()  # gives visit.id, and fails here if this visit is already saved

    specs = {spec.id: spec for spec in field_specs(rules)}
    # From the server's rebuilt result, not from what the browser says the AI answered.
    sign_words = {
        checked.id: checked.value
        for checked in rebuilt.fields
        if checked.id == DANGER_SIGN_FIELD and checked.polarity == "present"
    }
    for field in request.fields:
        session.add(
            VisitField(
                visit_id=visit.id, field_key=field.id, value=field.value, quote=field.ai.quote,
                status=_FIELD_STATUS[field.source], number=field.number,
                polarity=field.polarity, source=field.source,
                accepted_flag=accepted_while_flagged(field, rebuilt, specs[field.id]),
                added_signs=json.dumps(signs, ensure_ascii=False) if (signs := added_signs(field)) else None,
                ai_sign_words=sign_words.get(field.id),
                # Flagged by the rebuilt result, or her own new number raised a warning. Confirm
                # refuses a flag left unresolved, so each of these was resolved.
                needed_review=is_flagged(field, rebuilt) or bool(fix_warnings(field, specs[field.id])),
            )
        )

    for old in session.exec(
        select(FollowUp).where(
            FollowUp.household_id == home.id, FollowUp.kind == "next_visit", FollowUp.done == False  # noqa: E712
        )
    ):
        old.done = True
        session.add(old)
    coming = visit_after(session, home, request.visit_day, today, rules)
    if coming:
        session.add(
            FollowUp(
                household_id=home.id, due_date=coming.due_date, kind="next_visit",
                note=f"visit day {coming.visit_day}",
            )
        )

    owner = {"asha_id": home.asha_id, "household_id": home.id}  # the caller checked she owns it
    payload = _audit_payload(request, rebuilt, rules, now)
    if visited_at is not None:
        payload["mock_visit_dated"] = saved_at.isoformat()
    audit.log(session, visit.id, "visit_confirmed", payload, **owner)
    for field in request.fields:
        for event, payload in _sign_rows(field, now):
            audit.log(session, visit.id, event, payload, **owner)
    visit_id = visit.id
    session.commit()
    return ConfirmResponse(
        visit_id=visit_id,
        next_visit_day=coming.visit_day if coming else None,
        next_visit_date=coming.due_date if coming else None,
        next_visit_state=coming.state if coming else None,
    )


def _saved_rows(session: Session, visit_id: int) -> dict[str, VisitField]:
    query = select(VisitField).where(VisitField.visit_id == visit_id)
    return {row.field_key: row for row in session.exec(query)}


def visit_output(
    session: Session, visit: Visit, home: Household, today: date, rules: Rules, lang: Lang
) -> VisitOutput:
    """The copy blocks and follow-ups for a saved visit. No AI."""
    rows = _saved_rows(session, visit.id)
    coming = visit_after(session, home, visit.visit_day, today, rules)
    return VisitOutput(
        visit_id=visit.id, household_id=home.id, mother_name=home.mother_name, baby_name=home.baby_name,
        twin_order=home.twin_order, visit_day=visit.visit_day, **household_names(session, home, lang),
        blocks=build_blocks(rows, rules, lang),
        follow_ups=build_follow_ups(rows, coming, rules, lang),
    )


def read_visit(
    session: Session, visit: Visit, home: Household, today: date, rules: Rules, lang: Lang = "hi"
) -> SavedVisit:
    rows = _saved_rows(session, visit.id)
    fields = [
        SavedField(
            id=form.id, label=form.label, label_hi=form.label_hi, kind=form.kind, unit=form.unit, yes_no=form.yes_no,
            value=row.value, number=row.number, polarity=row.polarity, quote=row.quote,
            source=row.source, status=row.status, added_signs=json.loads(row.added_signs or "[]"),
        )
        for form in form_fields(rules, visit.visit_day)
        if (row := rows.get(form.id))
    ]
    coming = visit_after(session, home, visit.visit_day, today, rules)
    return SavedVisit(
        id=visit.id, household_id=home.id, mother_name=home.mother_name, baby_name=home.baby_name,
        twin_order=home.twin_order, visit_day=visit.visit_day, recap_text=visit.raw_text, saved_at=visit.saved_at,
        **household_names(session, home, lang),
        next_visit_day=coming.visit_day if coming else None,
        next_visit_date=coming.due_date if coming else None,
        next_visit_state=coming.state if coming else None,
        fields=fields,
    )
