"""Visit scheduling. Plain code only: the AI never decides dates. Stubs.

Visit days and day_offset come from rules/hbnc.yaml. Due date = birth_date + (visit_day + day_offset).
"""

from datetime import date


def due_visits(delivery_type: str, birth_date: date, today: date) -> list[tuple[int, date]]:
    """Return (visit_day, due_date) pairs that are due today or already overdue.

    The caller removes visits that are already saved.

    Args:
        delivery_type: "institutional" or "home". Home adds visit day 1.
        birth_date: The baby's birth date.
        today: The date to compare against.
    """
    raise NotImplementedError("implement in build phase")


def next_visit_date(delivery_type: str, birth_date: date, after_visit_day: int) -> date | None:
    """Return the due date of the first HBNC visit after `after_visit_day`.

    Returns None when there are no later visit days.

    Args:
        delivery_type: "institutional" or "home".
        birth_date: The baby's birth date.
        after_visit_day: The visit day just completed.
    """
    raise NotImplementedError("implement in build phase")
