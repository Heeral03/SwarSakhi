"""Demo login: PIN hashing, a limit on wrong tries, and signed session tokens.

This is not a design for real patient data. See docs/known_limits.md. The PIN and the
token are never logged.
"""

import hashlib
import hmac
import secrets
import threading
import time
from collections.abc import Callable
from functools import lru_cache

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

from app.config import get_settings

SESSION_SECONDS = 12 * 60 * 60  # one working day
MAX_TRIES = 5
WINDOW_SECONDS = LOCK_SECONDS = 10 * 60
# Demo accounts are shared by judges, and anyone can lock one, so the wait is short.
DEMO_LOCK_SECONDS = 60
_PLACEHOLDER_PREFIX = "replace-with"
_MIN_SECRET = 32

_hasher = PasswordHasher()


def hash_pin(pin: str) -> str:
    return _hasher.hash(pin)


@lru_cache
def _no_such_user_hash() -> str:
    return hash_pin(secrets.token_hex(8))


def pin_matches(pin_hash: str | None, pin: str) -> bool:
    """None (no such user) takes as long as a wrong PIN, so timing does not tell them apart."""
    try:
        _hasher.verify(pin_hash or _no_such_user_hash(), pin)
    except (Argon2Error, InvalidHashError):
        return False
    return pin_hash is not None


class LoginLimiter:
    """After MAX_TRIES wrong tries for one user within WINDOW, refuse that user for a while
    (LOCK_SECONDS, or what the caller passes).

    Kept in memory: a restart clears it, and it works for one server process only.
    A try is counted when it starts, so many sent at once cannot slip past the limit.
    """

    _PRUNE_AT = 1000

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._tries: dict[int, list[float]] = {}
        self._locked: dict[int, float] = {}
        self._guard = threading.Lock()

    def __len__(self) -> int:
        return len(self._tries.keys() | self._locked.keys())

    def start(self, key: int, lock_seconds: int = LOCK_SECONDS) -> int:
        """0 if this try may go ahead, else the seconds still to wait."""
        with self._guard:
            now = self._clock()
            if len(self._tries) + len(self._locked) >= self._PRUNE_AT:
                self._prune(now)
            if (until := self._locked.get(key, 0)) > now:
                return int(until - now + 0.999)
            self._locked.pop(key, None)
            recent = [t for t in self._tries.get(key, []) if now - t < WINDOW_SECONDS] + [now]
            if len(recent) >= MAX_TRIES:
                self._locked[key] = now + lock_seconds
                recent = []
            self._tries[key] = recent
            return 0

    def succeeded(self, key: int) -> None:
        with self._guard:
            self._tries.pop(key, None)
            self._locked.pop(key, None)

    def _prune(self, now: float) -> None:
        self._locked = {k: until for k, until in self._locked.items() if until > now}
        self._tries = {
            k: times for k, times in self._tries.items() if times and now - times[-1] < WINDOW_SECONDS
        }


limiter = LoginLimiter()


def check_secret() -> bytes:
    """The signing key. Raises RuntimeError if SESSION_SECRET is missing, short or the example."""
    secret = get_settings().SESSION_SECRET.strip()
    if len(secret) < _MIN_SECRET or secret.startswith(_PLACEHOLDER_PREFIX):
        raise RuntimeError(
            "SESSION_SECRET is missing or too weak. Put at least 32 random characters in .env. "
            'Make one with: python3 -c "import secrets; print(secrets.token_hex(32))"'
        )
    return secret.encode("utf-8")


def _signature(body: str) -> str:
    return hmac.new(check_secret(), body.encode("utf-8"), hashlib.sha256).hexdigest()


def make_token(asha_id: int) -> str:
    body = f"{asha_id}.{int(time.time()) + SESSION_SECONDS}.{secrets.token_hex(16)}"
    return f"{body}.{_signature(body)}"


def read_token(token: str) -> tuple[int, int, str] | None:
    """(asha_id, expires_at, token_id) for a token we signed that has not expired."""
    body, _, signature = token.rpartition(".")
    if not body or not hmac.compare_digest(signature.encode("utf-8"), _signature(body).encode("utf-8")):
        return None
    asha_id, expires, token_id = body.split(".")  # safe: only our own bodies are signed
    if int(expires) <= time.time():
        return None
    return int(asha_id), int(expires), token_id
