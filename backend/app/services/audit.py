"""Audit log writer. Records raw text, every edit and every flag. Stub."""

from typing import Any


def log(visit_id: int | None, event: str, payload: dict[str, Any]) -> None:
    """Append one row to the AuditLog table.

    Args:
        visit_id: The visit this event belongs to, or None for household-level events.
        event: Short event name, for example "recap_received", "field_edited", "flag_raised".
        payload: JSON-serialisable details. Stored as payload_json.
    """
    raise NotImplementedError("implement in build phase")
