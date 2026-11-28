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
    conflict_unit_words: list[str] | tuple = ()  # number fields: a sign of another unit
    plausible_range: list[float] | None = None  # number fields: [low, high]
    label_hi: str = ""  # Hindi label for the copy blocks


def _check_number_settings(spec: FieldSpec) -> None:
    words, limits = spec.conflict_unit_words, spec.plausible_range
    if spec.kind != "number" and (words or limits is not None):
        raise ValueError(f"field {spec.id}: unit words and ranges are for number fields only")
    if not isinstance(words, (list, tuple)) or not all(
        isinstance(word, str) and word.strip() for word in words
    ):
        raise ValueError(f"field {spec.id}: conflict_unit_words must be a list of words")
    if limits is not None and not (
        isinstance(limits, list)
        and len(limits) == 2
        and all(type(limit) in (int, float) for limit in limits)
        and limits[0] <= limits[1]
    ):
        raise ValueError(f"field {spec.id}: plausible_range must be [low, high]")


class DangerSignHint(NamedTuple):
    label: str
    spoken: list[str]


def _is_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip())


def danger_sign_hints(rules: Rules) -> list[DangerSignHint]:
    """`rules["danger_sign_hints"]`. Raises if it is missing or malformed."""
    if "danger_sign_hints" not in rules:
        raise KeyError("danger_sign_hints is missing from the rules")
    entries = rules["danger_sign_hints"]
    if not (
        isinstance(entries, list)
        and entries
        and all(
            isinstance(entry, dict)
            and set(entry) == {"label", "spoken"}
            and _is_text(entry["label"])
            and isinstance(entry["spoken"], list)
            and entry["spoken"]
            and all(map(_is_text, entry["spoken"]))
            for entry in entries
        )
    ):
        raise ValueError("danger_sign_hints must be a list of {label, spoken: [words]} entries")
    return [DangerSignHint(**entry) for entry in entries]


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
        _check_number_settings(spec)
        if spec.kind not in FIELD_KINDS:
            raise ValueError(f"field {spec.id} has unknown kind {spec.kind!r}")
    if len({spec.id for spec in specs}) != len(specs):
        raise ValueError("rules `fields` has a repeated id")
    return specs
