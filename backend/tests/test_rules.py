"""Only checks that the real rules file loads. No assertions about its medical content."""

from app.services.rules import load_rules


def test_real_rules_file_loads_with_expected_top_level_keys() -> None:
    rules = load_rules()
    expected = {"visit_days", "day_offset", "required_fields", "required_by_visit_day", "copy_blocks"}
    assert expected <= set(rules)


def test_load_rules_is_cached() -> None:
    assert load_rules() is load_rules()
