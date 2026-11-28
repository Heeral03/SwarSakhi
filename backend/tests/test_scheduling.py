from datetime import date, timedelta

import pytest

from app.services.scheduling import due_visits, next_visit, next_visit_after, visit_days, visit_due_date

TODAY = date(2026, 3, 20)


def born(days_ago: int) -> date:
    return TODAY - timedelta(days=days_ago)


def states(visits) -> dict[int, str]:
    return {v.visit_day: v.state for v in visits}


def test_institutional_born_10_days_ago_nothing_done(rules) -> None:
    result = due_visits("institutional", born(10), [], TODAY, rules)
    assert states(result) == {3: "overdue", 7: "overdue", 14: "upcoming", 21: "upcoming"}
    assert result[0].due_date == born(10) + timedelta(days=3)


def test_home_delivery_includes_day_1(rules) -> None:
    assert visit_days("home", rules)[0] == 1
    assert 1 not in visit_days("institutional", rules)
    assert due_visits("home", born(0), [], TODAY, rules)[0].visit_day == 1


def test_visit_days_returns_a_copy(rules) -> None:
    visit_days("home", rules).append(99)
    assert 99 not in visit_days("home", rules)


def test_today_equals_due_date(rules) -> None:
    assert states(due_visits("institutional", born(7), [], TODAY, rules))[7] == "due_today"


def test_done_days_are_marked_done(rules) -> None:
    result = due_visits("institutional", born(10), [3, 14], TODAY, rules)
    assert states(result) == {3: "done", 7: "overdue", 14: "done", 21: "upcoming"}


def test_next_visit_is_first_not_done(rules) -> None:
    visit = next_visit("institutional", born(10), [3], TODAY, rules)
    assert (visit.visit_day, visit.state) == (7, "overdue")


def test_next_visit_none_when_all_done(rules) -> None:
    assert next_visit("institutional", born(30), [3, 7, 14, 21], TODAY, rules) is None


def test_unrelated_completed_days_are_ignored(rules) -> None:
    plain = due_visits("institutional", born(10), [], TODAY, rules)
    assert due_visits("institutional", born(10), [1, 5, 99], TODAY, rules) == plain


def test_day_offset_shifts_due_date(rules) -> None:
    rules["day_offset"] = 2
    assert visit_due_date(date(2026, 3, 1), 3, rules) == date(2026, 3, 6)


@pytest.mark.parametrize("func", [due_visits, next_visit])
def test_future_birth_date_raises(rules, func) -> None:
    with pytest.raises(ValueError):
        func("institutional", TODAY + timedelta(days=1), [], TODAY, rules)


def test_unknown_delivery_type_raises(rules) -> None:
    with pytest.raises(ValueError):
        visit_days("caesarean", rules)
    with pytest.raises(ValueError):
        due_visits("caesarean", born(3), [], TODAY, rules)


def test_uses_real_rules_when_none_given() -> None:
    assert visit_days("home")


# --- P6: the visit after the one just saved ---


def test_next_after_skips_an_earlier_missed_visit(rules) -> None:
    visit = next_visit_after("institutional", born(10), 7, [7], TODAY, rules)
    assert (visit.visit_day, visit.state, visit.due_date) == (14, "upcoming", born(10) + timedelta(days=14))


def test_next_after_can_be_in_the_past(rules) -> None:
    visit = next_visit_after("institutional", born(30), 3, [3], TODAY, rules)
    assert (visit.visit_day, visit.state) == (7, "overdue")


def test_next_after_skips_later_visits_already_saved(rules) -> None:
    assert next_visit_after("institutional", born(10), 3, [3, 7], TODAY, rules).visit_day == 14


def test_next_after_the_last_day_is_none_even_with_missed_visits(rules) -> None:
    assert next_visit_after("institutional", born(30), 21, [21], TODAY, rules) is None


def test_next_after_checks_its_input(rules) -> None:
    with pytest.raises(ValueError):
        next_visit_after("caesarean", born(3), 3, [], TODAY, rules)
    with pytest.raises(ValueError):
        next_visit_after("home", TODAY + timedelta(days=1), 3, [], TODAY, rules)
