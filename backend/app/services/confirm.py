"""Checks a confirmed visit before it is saved. Plain code, no LLM.

The flags and AI values sent by the browser are not trusted. The AI result is built again
from the recap and the AI quotes with the same pipeline as extraction, and every field is
checked against that.
"""

from typing import NamedTuple

from app.routers.form import form_fields
from app.schemas import (
    MAX_SIGN_CHARS,
    ConfirmField,
    ConfirmRequest,
    ExtractedField,
    ExtractionResult,
    FormField,
    SignEvent,
)
from app.services.extraction import DANGER_SIGN_FIELD, check_answers
from app.services.number_checks import number_warnings
from app.services.numbers import read_numbers
from app.services.rules import FieldSpec, Rules, field_specs


# A yes/no answer with any of these may be backwards, so "Sahi hai" is not enough:
# she has to tap the answer. The review screen has the same list (lib/review.ts).
TAP_ONLY_WARNINGS = frozenset(
    {
        "polarity_absent_without_negation",
        "polarity_present_with_negation",
        "polarity_missing",
        "negation_next_to_quote",
        "negation_in_other_clause",
        "negation_in_next_sentence",
    }
)


class Problem(NamedTuple):
    field: str | None
    problem: str


class Answer(NamedTuple):
    value: str | None
    number: str | None
    polarity: str | None


def ai_answer(checked: ExtractedField, form: FormField) -> Answer:
    return Answer(checked.value, checked.value if form.kind == "number" else None, checked.polarity)


def _has_answer(answer: Answer, form: FormField) -> bool:
    if form.kind == "number":
        return answer.number is not None
    return bool(answer.value) or (form.yes_no and answer.polarity is not None)


def _rebuild(request: ConfirmRequest, sent: dict[str, ConfirmField], rules: Rules) -> ExtractionResult:
    answers = {}
    for key, field in sent.items():
        quoted = field.ai.status == "verified_exact"
        answers[key] = {
            "quote": field.ai.quote if quoted else None,
            "polarity": field.ai.polarity if quoted else None,
        }
    return check_answers(request.recap_text, request.visit_day, answers, rules)


def _matches(sent: ConfirmField, rebuilt: ExtractedField) -> bool:
    original = sent.ai
    if original.status == "verified_exact":
        return (rebuilt.status, rebuilt.value, rebuilt.quote, rebuilt.polarity) == (
            "verified_exact", original.value, original.quote, original.polarity)
    # An empty or cleared field carries nothing.
    return original.value is None and original.quote is None and original.polarity is None


def fix_warnings(sent: ConfirmField, spec: FieldSpec) -> list[str]:
    """Unit and range warnings raised by a number she changed, checked on her own words."""
    if sent.source not in ("typed_edit", "dictated_fix") or sent.number is None:
        return []
    return number_warnings(spec, sent.value or "", sent.number)


def is_flagged(sent: ConfirmField, rebuilt: ExtractionResult) -> bool:
    return sent.ai.status == "cleared" or any(gap.field_key == sent.id for gap in rebuilt.gaps)


def accepted_while_flagged(sent: ConfirmField, rebuilt: ExtractionResult, spec: FieldSpec) -> bool:
    """Did she press "Sahi hai" on a flagged card?"""
    if sent.source == "accepted_flagged":
        return is_flagged(sent, rebuilt)
    return sent.acknowledged and bool(fix_warnings(sent, spec))


def clean_sign(text: str) -> str:
    """One line, no outer spaces. The Review screen does the same."""
    return " ".join(text.split())


def added_signs(sent: ConfirmField) -> list[str]:
    return [clean_sign(sign) for sign in sent.added_signs or []]


def _replay(events: list[SignEvent]) -> list[str] | None:
    """The list the events lead to, or None if they cannot have happened."""
    signs: list[str] = []
    for event in events:
        said = clean_sign(event.text)
        if event.action == "added" and event.index == len(signs):
            signs.append(said)
        elif event.action == "removed" and 0 <= event.index < len(signs) and signs[event.index] == said:
            del signs[event.index]
        else:
            return None
    return signs


def _check_signs(sent: ConfirmField) -> list[str]:
    """Her added danger signs. They are not compared with the recap, and nothing is read from them."""
    if sent.id != DANGER_SIGN_FIELD:
        used = sent.added_signs is not None or sent.sign_events is not None
        return ["added_signs_not_allowed"] if used else []
    signs, found = added_signs(sent), []
    history = [clean_sign(event.text) for event in sent.sign_events or []]
    if not all(0 < len(said) <= MAX_SIGN_CHARS for said in [*signs, *history]):
        found.append("added_sign_invalid")
    if sent.sign_events is not None and _replay(sent.sign_events) != signs:
        found.append("sign_history_does_not_match")
    if signs:
        if sent.polarity == "absent":
            found.append("added_signs_conflict_with_absent")
        elif sent.polarity != "present" or sent.source not in ("typed_edit", "dictated_fix"):
            # Adding a sign takes the answer back, so it must come from a new tap.
            found.append("added_signs_need_a_yes_tap")
    return found


def _check_field(
    sent: ConfirmField, original: Answer, form: FormField, spec: FieldSpec, flagged: bool
) -> list[str]:
    final = Answer(sent.value, sent.number, sent.polarity)
    found = []
    if sent.source in ("ai_verified", "accepted_flagged"):
        if sent.source == "ai_verified" and flagged:
            found.append("unresolved_flag")
        if final != original:
            found.append("changed_without_a_fix")
    elif sent.source == "skipped":
        if not form.required or _has_answer(original, form) or final != Answer(None, None, None):
            found.append("cannot_skip")
        return found
    else:  # typed_edit, dictated_fix
        if (form.kind != "number" and final.number is not None) or (
            not form.yes_no and final.polarity is not None
        ):
            found.append("answer_does_not_fit_field")
        if form.kind == "number" and (
            final.number is None or final.number not in read_numbers(final.value or "")
        ):
            found.append("number_not_in_dictated_text")
        if form.yes_no and final.polarity is None:
            found.append("yes_no_unanswered")
        if fix_warnings(sent, spec) and not sent.acknowledged:
            found.append("number_needs_check")
    if form.required and not _has_answer(final, form):
        found.append("required_missing")
    return found


def check_confirmation(
    request: ConfirmRequest, rules: Rules
) -> tuple[ExtractionResult | None, list[Problem]]:
    """The rebuilt AI result, and every reason the request cannot be saved (empty when it can)."""
    forms = {form.id: form for form in form_fields(rules, request.visit_day)}
    sent = {field.id: field for field in request.fields}
    if len(sent) != len(request.fields) or set(sent) != set(forms):
        return None, [Problem(None, "fields_do_not_match_the_form")]

    rebuilt = _rebuild(request, sent, rules)
    checked = {field.id: field for field in rebuilt.fields}
    problems = [
        Problem(key, "ai_output_does_not_match_recap")
        for key, field in sent.items()
        if not _matches(field, checked[key])
    ]
    if problems:
        return rebuilt, problems

    specs = {spec.id: spec for spec in field_specs(rules)}
    for key, field in sent.items():
        found = _check_field(
            field, ai_answer(checked[key], forms[key]), forms[key], specs[key], is_flagged(field, rebuilt)
        )
        if (
            field.source == "accepted_flagged"
            and forms[key].yes_no
            and TAP_ONLY_WARNINGS.intersection(checked[key].warnings)  # the rebuilt warnings
        ):
            found.append("needs_yes_no_tap")
        found += _check_signs(field)
        problems += [Problem(key, problem) for problem in found]

    skipped = {key for key, field in sent.items() if field.source == "skipped"}
    if sorted(request.skipped) != sorted(skipped):
        problems.append(Problem(None, "skipped_list_does_not_match"))
    return rebuilt, problems
