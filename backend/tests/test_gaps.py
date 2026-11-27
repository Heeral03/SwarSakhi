import pytest

from app.schemas import Gap, VerifiedExtraction, VerifiedField
from app.services.gaps import find_gaps


def ok(value: str = "said", *warnings: str) -> VerifiedField:
    return VerifiedField(value=value, quote=value, status="verified_exact", warnings=list(warnings))


def summary(gaps: list[Gap]) -> list[tuple[str, str]]:
    return [(g.field_key, g.kind) for g in gaps]


def test_required_field_missing(rules) -> None:
    gaps = find_gaps(VerifiedExtraction(cord=ok()), 14, rules)
    assert gaps == [Gap(field_key="feeding", kind="missing", message_key="gap.missing")]


def test_cleared_required_field_is_missing(rules) -> None:
    cleared = VerifiedField(status="cleared", reason="quote_not_found")
    gaps = find_gaps(VerifiedExtraction(feeding=cleared, cord=ok()), 14, rules)
    assert summary(gaps) == [("feeding", "missing")]


def test_required_fields_present_give_no_gap(rules) -> None:
    assert find_gaps(VerifiedExtraction(feeding=ok(), cord=ok()), 14, rules) == []


@pytest.mark.parametrize(("day", "expected"), [(3, [("baby_weight", "missing")]), (14, [])])
def test_visit_day_rule(rules, day, expected) -> None:
    verified = VerifiedExtraction(feeding=ok(), cord=ok())
    assert summary(find_gaps(verified, day, rules)) == expected


def test_number_warning_gives_needs_check(rules) -> None:
    verified = VerifiedExtraction(feeding=ok(), cord=ok("2", "number_not_in_quote"))
    gaps = find_gaps(verified, 14, rules)
    assert gaps == [Gap(field_key="cord", kind="needs_check", message_key="gap.needs_check")]


@pytest.mark.parametrize(
    "warning",
    ["negation_next_to_quote", "polarity_absent_without_negation", "polarity_present_with_negation"],
)
def test_verifier_warnings_give_needs_check(rules, warning) -> None:
    verified = VerifiedExtraction(feeding=ok(), cord=ok("said", warning))
    assert summary(find_gaps(verified, 14, rules)) == [("cord", "needs_check")]


def test_two_warnings_on_one_field_give_one_gap(rules) -> None:
    cord = ok("2", "number_not_in_quote", "negation_next_to_quote")
    assert summary(find_gaps(VerifiedExtraction(feeding=ok(), cord=cord), 14, rules)) == [("cord", "needs_check")]


def test_warning_on_a_field_not_in_the_rules_is_still_flagged(rules) -> None:
    verified = VerifiedExtraction(feeding=ok(), cord=ok(), eyes=ok("2", "number_not_in_quote"))
    assert summary(find_gaps(verified, 14, rules)) == [("eyes", "needs_check")]


def test_no_duplicates(rules) -> None:
    rules["required_fields"] = ["feeding", "baby_weight", "feeding"]
    keys = [g.field_key for g in find_gaps(VerifiedExtraction(), 3, rules)]
    assert keys == ["feeding", "baby_weight"]


def test_order_follows_rules_and_is_stable(rules) -> None:
    # Rules order (cord before feeding) differs from schema order on purpose.
    rules["required_fields"] = ["cord", "feeding"]
    verified = VerifiedExtraction(
        eyes=ok("2", "number_not_in_quote"),
        feeding=ok("2", "number_not_in_quote"),
    )
    first = find_gaps(verified, 3, rules)
    assert summary(first) == [
        ("cord", "missing"),
        ("feeding", "needs_check"),
        ("baby_weight", "missing"),
        ("eyes", "needs_check"),
    ]
    assert find_gaps(verified, 3, rules) == first


def test_visit_day_field_with_warning_is_flagged_on_other_days(rules) -> None:
    verified = VerifiedExtraction(feeding=ok(), cord=ok(), baby_weight=ok("2", "number_not_in_quote"))
    assert summary(find_gaps(verified, 14, rules)) == [("baby_weight", "needs_check")]


def test_empty_rules_give_no_gaps() -> None:
    assert find_gaps(VerifiedExtraction(), 3, {}) == []


def test_input_is_not_mutated(rules) -> None:
    verified = VerifiedExtraction(cord=ok("2", "number_not_in_quote"))
    before = verified.model_copy(deep=True)
    find_gaps(verified, 3, rules)
    assert verified == before


def test_uses_real_rules_when_none_given() -> None:
    assert isinstance(find_gaps(VerifiedExtraction(), 3), list)
