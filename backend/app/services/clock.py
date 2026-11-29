"""The app's calendar: dates are India's (setting APP_TIMEZONE), not the server's."""

from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

from app.config import get_settings


def app_zone() -> ZoneInfo:
    return ZoneInfo(get_settings().APP_TIMEZONE)


def now_utc() -> datetime:
    """Its own function, so tests can fix the moment."""
    return datetime.now(timezone.utc)


def app_today() -> date:
    return now_utc().astimezone(app_zone()).date()
