"""Loads rules/hbnc.yaml once. Callers must treat the returned dict as read-only."""

from functools import lru_cache
from pathlib import Path
from typing import Any, NamedTuple

import yaml

RULES_PATH = Path(__file__).resolve().parents[1] / "rules" / "hbnc.yaml"

Rules = dict[str, Any]


@lru_cache
def load_rules() -> Rules:
    with RULES_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


FIELD_KINDS = ("text", "number")


class FieldSpec(NamedTuple):
    id: str
    label: str
    kind: str  # one of FIELD_KINDS
    unit: str = ""  # shown with the label and the number


def field_specs(rules: Rules) -> list[FieldSpec]:
    """The form fields from `rules["fields"]`, in order. Raises ValueError on a bad list."""
    entries = rules["fields"]
    if not entries:
        raise ValueError("rules `fields` is empty")
    specs = [FieldSpec(**entry) for entry in entries]
    for spec in specs:
        if not (isinstance(spec.id, str) and spec.id.isidentifier() and not spec.id.startswith("_")):
            raise ValueError(f"bad field id: {spec.id!r}")
        if not (isinstance(spec.label, str) and spec.label.strip()):
            raise ValueError(f"field {spec.id} needs a label")
        if not isinstance(spec.unit, str):
            raise ValueError(f"field {spec.id}: unit must be text")
        if spec.kind not in FIELD_KINDS:
            raise ValueError(f"field {spec.id} has unknown kind {spec.kind!r}")
    if len({spec.id for spec in specs}) != len(specs):
        raise ValueError("rules `fields` has a repeated id")
    return specs
