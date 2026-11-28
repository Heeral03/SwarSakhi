"""Extractive LLM extraction. The model selects spans; code writes every value.

recap -> model returns a quote (and polarity) per field -> code derives values ->
verifier -> number warnings and clause snapping -> gap rules. Nothing is saved here.
"""

from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel

from app.config import get_settings
from app.schemas import (
    ExtractedField,
    ExtractionResult,
    HBNCExtraction,
    VerifiedExtraction,
    VerifiedField,
    build_llm_output_model,
)
from app.services import llm_cache
from app.services.gaps import find_gaps
from app.services.llm_client import ExtractionClient
from app.services.number_checks import number_warnings
from app.services.numbers import distinct_numbers, read_numbers
from app.services.rules import Rules, danger_sign_hints, field_specs, load_rules
from app.services.snapping import (
    can_snap,
    distinct_text,
    full_sentences,
    quote_passages,
    snap_text_field,
    strip_list_marker,
)
from app.services.verifier import verify_extraction

PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "hbnc_extraction.md"
_PLACEHOLDER = "{{FIELDS}}"
DANGER_SIGN_FIELD = "baby_danger_signs"
_DANGER_SIGN_RULE = (
    "Danger signs are the signs in this list. Use the field when the ASHA says the baby has one "
    "of them (quote that sentence, polarity present) or says there are none (quote that sentence, "
    "polarity absent). The list gives examples. Do not decide that something is a danger sign when "
    "it is not in the list. If unsure, return null. Do not diagnose and do not advise."
)


def _danger_sign_section(rules: Rules) -> str:
    """Indented lines that go under the danger-sign field's line."""
    lines = [_DANGER_SIGN_RULE]
    for hint in danger_sign_hints(rules):
        said = "; ".join(f'"{form}"' for form in hint.spoken)
        lines.append(f"- {hint.label} (said like: {said})")
    return "".join(f"\n  {line}" for line in lines)


def build_system_prompt(rules: Rules) -> str:
    """The prompt file with {{FIELDS}} filled from the rules."""
    template = PROMPT_PATH.read_text(encoding="utf-8")
    if _PLACEHOLDER not in template:
        raise ValueError(f"the prompt file has no {_PLACEHOLDER} placeholder")
    yes_no = set(rules["polarity_fields"])
    lines = (
        f"- {spec.id} ({'yes/no' if spec.id in yes_no else spec.kind}): {spec.label}"
        + (_danger_sign_section(rules) if spec.id == DANGER_SIGN_FIELD else "")
        for spec in field_specs(rules)
    )
    return template.replace(_PLACEHOLDER, "\n".join(lines))


def build_user_message(recap_text: str) -> str:
    # Angle brackets are removed so the recap cannot close its own tags. The verifier
    # ignores punctuation, so this does not affect quote matching.
    safe = recap_text.replace("<", " ").replace(">", " ")
    return f"<recap>\n{safe}\n</recap>"


def _from_llm(answer: BaseModel, kind: str, is_polarity: bool) -> tuple[ExtractedField, str | None]:
    """The verifier input for one field, plus a number warning to add if the quote survives."""
    quote = answer.quote if answer.quote and answer.quote.strip() else None
    value, warning = quote, None
    if quote and kind == "number":
        numbers = read_numbers(quote)
        if not numbers:
            # The quote stands in as the value so the verifier can check it. It is removed after.
            warning = "number_not_found"
        else:
            value = numbers[-1]  # a correction comes last; the ASHA confirms it
            if len(distinct_numbers(numbers)) > 1:
                warning = "multiple_numbers"
    polarity = answer.polarity if is_polarity else None
    return ExtractedField(value=value, quote=quote, polarity=polarity), warning


def _ask_model(
    recap_text: str, visit_day: int, client: ExtractionClient, rules: Rules
) -> tuple[BaseModel, bool]:
    """The model's reply, and whether it came from the cache."""
    prompt = build_system_prompt(rules)
    output_model = build_llm_output_model(rules)
    use_cache = get_settings().LLM_CACHE
    if use_cache:
        key = llm_cache.cache_key(
            model=client.model,
            prompt=prompt,
            rules=rules,
            recap_text=recap_text,
            visit_day=visit_day,
            reasoning_effort=client.reasoning_effort,
        )
        if (cached := llm_cache.read(key, output_model)) is not None:
            return cached, True
    output = client.complete(prompt, build_user_message(recap_text), output_model)
    if use_cache:
        llm_cache.write(key, output)
    return output, False


def _display_text(field: VerifiedField, kind: str, recap_text: str, rules: Rules) -> str:
    """The clause to show. For a number field the value stays the number."""
    if not can_snap(recap_text):
        return strip_list_marker(field.quote)
    if kind == "text":
        return field.value  # already the clause
    return distinct_text(quote_passages(field.quote, recap_text, rules))


def _sentence_text(field: VerifiedField, shown: str, recap_text: str) -> str:
    """The full sentence(s), or the shown clause when sentences cannot be told apart."""
    if not can_snap(recap_text):
        return shown
    return full_sentences(field.quote, recap_text) or shown


def extract(
    recap_text: str,
    visit_day: int,
    client: ExtractionClient,
    rules: Rules | None = None,
    *,
    observer: Callable[[BaseModel, bool], None] | None = None,
) -> ExtractionResult:
    """Fill the form from the recap, verify every quote, and list the gaps.

    Args:
        recap_text: The dictated recap, exactly as typed by Wispr Flow.
        visit_day: The HBNC visit day. Used for the gap rules.
        client: Anything with `.model` and `.complete()`.
        rules: Rules dict; rules/hbnc.yaml is loaded when None.
        observer: Called with the model's reply and whether it was cached. For the eval.

    Raises:
        ExtractionError, RateLimited: from the client. No partial result is returned.
    """
    rules = load_rules() if rules is None else rules
    llm_output, cached = _ask_model(recap_text, visit_day, client, rules)
    if observer:
        observer(llm_output, cached)
    return _check_output(recap_text, visit_day, llm_output, rules)


def check_answers(recap_text: str, visit_day: int, answers: dict, rules: Rules) -> ExtractionResult:
    """Run the checks again on known quotes ({field id: {quote, polarity}}). No LLM call."""
    output = build_llm_output_model(rules).model_validate(answers)
    return _check_output(recap_text, visit_day, output, rules)


def _check_output(
    recap_text: str, visit_day: int, llm_output: BaseModel, rules: Rules
) -> ExtractionResult:
    """Everything after the model's reply: values, verifier, snapping and gaps."""
    specs = field_specs(rules)
    polarity_fields = set(rules["polarity_fields"])

    candidates: dict[str, ExtractedField] = {}
    number_notes: dict[str, str] = {}
    for spec in specs:
        candidates[spec.id], warning = _from_llm(
            getattr(llm_output, spec.id), spec.kind, spec.id in polarity_fields
        )
        if warning:
            number_notes[spec.id] = warning

    verified: VerifiedExtraction = verify_extraction(HBNCExtraction(**candidates), recap_text, rules)

    updates = {}
    for spec in specs:
        field = getattr(verified, spec.id)
        if spec.kind != "number" or field.status != "verified_exact":
            continue
        warnings = list(field.warnings)
        value = field.value
        if note := number_notes.get(spec.id):
            warnings.append(note)
            if note == "number_not_found":
                value = None  # a number field never holds words
        warnings += number_warnings(spec, field.quote, value)
        updates[spec.id] = field.model_copy(update={"value": value, "warnings": warnings})
    verified = verified.model_copy(update=updates)

    snapped = {
        spec.id: snap_text_field(
            getattr(verified, spec.id),
            candidates[spec.id].polarity,
            spec.id in polarity_fields,
            recap_text,
            rules,
        )
        for spec in specs
        if spec.kind == "text"
    }
    verified = verified.model_copy(update=snapped)

    fields = []
    for spec in specs:
        checked = getattr(verified, spec.id)
        survived = checked.status == "verified_exact"
        shown = _display_text(checked, spec.kind, recap_text, rules) if survived else None
        fields.append(
            ExtractedField(
                id=spec.id,
                # A cleared or empty field carries nothing the model claimed.
                polarity=candidates[spec.id].polarity if survived else None,
                display_text=shown,
                sentence_text=_sentence_text(checked, shown, recap_text) if survived else None,
                **checked.model_dump(),
            )
        )
    return ExtractionResult(
        visit_day=visit_day, fields=fields, gaps=find_gaps(verified, visit_day, rules)
    )
