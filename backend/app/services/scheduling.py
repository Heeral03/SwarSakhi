"""Visit scheduling. Plain code only: the AI never decides dates.

Visit days and day_offset come from the rules file. Every function takes `rules`
as an optional argument and loads rules/hbnc.yaml when it is not given.
"""

from collections.abc import Collection
from datetime import date, timedelta

from app.schemas import VisitState, VisitStatus
from app.services.rules import Rules, load_rules


def visit_days(delivery_type: str, rules: Rules | None = None) -> list[int]:
    """Scheduled visit days for a delivery type. Raises ValueError for an unknown type."""
    rules = load_rules() if rules is None else rules
    schedules = rules["visit_days"]
    if delivery_type not in schedules:
        raise ValueError(f"unknown delivery type: {delivery_type!r}")
    return list(schedules[delivery_type])


def visit_due_date(birth_date: date, visit_day: int, rules: Rules | None = None) -> date:
    """birth_date + (visit_day + day_offset) days."""
    rules = load_rules() if rules is None else rules
    # TODO(verify): confirm whether visit days count from birth or from discharge.
    return birth_date + timedelta(days=visit_day + rules["day_offset"])


def due_visits(
    delivery_type: str,
    birth_date: date,
    completed_days: Collection[int],
    today: date,
    rules: Rules | None = None,
) -> list[VisitStatus]:
    """Every scheduled visit with its due date and state, in schedule order.

    Completed days that are not in the schedule are ignored.
    Raises ValueError for an unknown delivery type or a birth date after `today`.
    """
    rules = load_rules() if rules is None else rules
    days = visit_days(delivery_type, rules)
    if birth_date > today:
        raise ValueError("birth date is in the future")

    result = []
    for day in days:
        due = visit_due_date(birth_date, day, rules)
        state: VisitState
        if day in completed_days:
            state = "done"
        elif due == today:
            state = "due_today"
        elif due < today:
            state = "overdue"
        else:
            state = "upcoming"
        result.append(VisitStatus(visit_day=day, due_date=due, state=state))
    return result


def next_visit(
    delivery_type: str,
    birth_date: date,
    completed_days: Collection[int],
    today: date,
    rules: Rules | None = None,
) -> VisitStatus | None:
    """The first visit that is not done (it may be overdue), or None when all are done."""
    visits = due_visits(delivery_type, birth_date, completed_days, today, rules)
    return next((visit for visit in visits if visit.state != "done"), None)


def next_visit_after(
    delivery_type: str,
    birth_date: date,
    visit_day: int,
    completed_days: Collection[int],
    today: date,
    rules: Rules | None = None,
) -> VisitStatus | None:
    """The first visit scheduled after `visit_day` that is not done, or None.

    Earlier missed visits are not returned; next_visit still finds those. The result can be
    overdue.
    """
    visits = due_visits(delivery_type, birth_date, completed_days, today, rules)
    return next((v for v in visits if v.visit_day > visit_day and v.state != "done"), None)
