"""Gap rules: flag fields the ASHA should look at. Only flags, never fills or changes a field."""

from app.schemas import FIELD_KEYS, Gap, GapKind, VerifiedExtraction
from app.services.rules import Rules, load_rules

_CHECK_WARNING = "number_not_in_quote"


def find_gaps(verified: VerifiedExtraction, visit_day: int, rules: Rules | None = None) -> list[Gap]:
    """Return at most one Gap per field.

    "missing": a required field (always, or on this visit day) has no value.
    "needs_check": a field has a number_not_in_quote warning, whether or not it is required.

    Order: `required_fields`, then `required_by_visit_day`, both in rules-file order,
    then any other warned fields in form-schema order.

    Args:
        verified: Output of verifier.verify_extraction. Not modified.
        visit_day: The HBNC visit day, used to pick the extra required fields.
        rules: Rules dict; rules/hbnc.yaml is loaded when None.
    """
    rules = load_rules() if rules is None else rules
    always = rules.get("required_fields") or []
    by_day = rules.get("required_by_visit_day") or {}
    required = set(always) | {key for key, days in by_day.items() if visit_day in days}

    gaps = []
    # dict.fromkeys removes repeats and keeps first-seen order.
    for key in dict.fromkeys([*always, *by_day, *FIELD_KEYS]):
        field = getattr(verified, key)  # a misspelled key in the rules file fails loudly here
        kind: GapKind
        if key in required and field.value is None:
            kind = "missing"
        elif _CHECK_WARNING in field.warnings:
            kind = "needs_check"
        else:
            continue
        gaps.append(Gap(field_key=key, kind=kind, message_key=f"gap.{kind}"))
    return gaps
