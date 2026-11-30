"""A daily limit on real LLM calls, so a shared demo cannot use up the API quota."""

import threading
from datetime import date

from sqlmodel import Session

from app.config import get_settings
from app.models import ExtractUsage
from app.services.llm_client import ExtractionClient

# One server process: two requests cannot both take the last call.
_counting = threading.Lock()


class DailyCapReached(Exception):
    pass


def _take_one(session: Session, today: date) -> None:
    with _counting:
        row = session.get(ExtractUsage, today.isoformat(), populate_existing=True)
        row = row or ExtractUsage(day=today.isoformat())
        if row.calls >= get_settings().EXTRACT_DAILY_CAP:
            raise DailyCapReached
        row.calls += 1
        session.add(row)
        session.commit()


class CappedClient:
    """The LLM client, counting each real call before it is made. Failed calls count too.

    One call here is one recap; the client's own retries are not counted separately.
    """

    def __init__(self, client: ExtractionClient, session: Session, today: date) -> None:
        self._client, self._session, self._today = client, session, today

    def __getattr__(self, name: str):
        return getattr(self._client, name)  # model, reasoning_effort: part of the cache key

    def complete(self, system_prompt, user_message, output_model):
        if getattr(self._client, "configured", True):  # with no key no call is made
            _take_one(self._session, self._today)
        return self._client.complete(system_prompt, user_message, output_model)
