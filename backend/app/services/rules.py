"""Loads rules/hbnc.yaml once. Callers must treat the returned dict as read-only."""

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

RULES_PATH = Path(__file__).resolve().parents[1] / "rules" / "hbnc.yaml"

Rules = dict[str, Any]


@lru_cache
def load_rules() -> Rules:
    with RULES_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)
