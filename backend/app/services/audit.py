"""Audit log writer. Append only: this module adds rows and nothing else in the app touches them.

The database also refuses to change or delete audit rows (see app/db.py).
"""

import json
from typing import Any

from sqlmodel import Session

from app.models import AuditLog


def log(
    session: Session,
    visit_id: int | None,
    event: str,
    payload: dict[str, Any],
    *,
    asha_id: int,
    household_id: int | None,
) -> None:
    """Add one row. The caller commits, so the row is saved together with what it records.

    Args:
        session: The caller's open session.
        visit_id: The visit this event belongs to, or None.
        event: Short event name, for example "visit_confirmed".
        payload: JSON-serialisable details. Stored as payload_json.
        asha_id: The logged-in ASHA who did it.
        household_id: The baby it is about, or None for a mother's own record.
    """
    session.add(
        AuditLog(
            visit_id=visit_id, event=event, payload_json=json.dumps(payload, ensure_ascii=False),
            asha_id=asha_id, household_id=household_id,
        )
    )
