"""Hand-written eval labels: the format, its checks, and a converter for the old format.

Check a label file (run from backend/):  python -m eval.labels [path]
"""

import json
import re
import sys
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from app.services.numbers import distinct_numbers, read_numbers
from app.services.rules import Rules, field_specs, load_rules
from app.services.verifier import find_quote, normalize, tokenize_recap

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "data" / "eval_recaps.json"


class LabelError(Exception):
    """A label file that cannot be used. `problems` lists every reason found."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


class Expected(BaseModel):
    """What a person says the recap holds for one field."""

    model_config = ConfigDict(extra="forbid")

    sentence: str  # the exact sentence from the text that holds the fact
    number: Optional[str] = None  # number fields; leave out when no digits mean a value
    polarity: Optional[Literal["present", "absent"]] = None  # yes/no fields
    # The exact words for this one fact. With several, any one counts.
    span: Optional[str | list[str]] = None

    @property
    def spans(self) -> list[str]:
        if self.span is None:
            return []
        return [self.span] if isinstance(self.span, str) else list(self.span)

    @field_validator("number", mode="before")
    @classmethod
    def _as_text(cls, value: object) -> object:
        return str(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else value


class Label(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str
    setting: Literal["hinglish", "hindi"]
    visit_day: int
    text: str
    expected: dict[str, Expected]  # only fields that were said
    expected_gaps: list[str]  # required fields that were not said
    labeled: bool = True  # false: the answers are not written yet, so it is not scored


def required_fields(rules: Rules, visit_day: int) -> set[str]:
    by_day = rules.get("required_by_visit_day") or {}
    return set(rules.get("required_fields") or []) | {k for k, days in by_day.items() if visit_day in days}


def same_number(left: str, right: str) -> bool:
    return len(distinct_numbers([left, right])) == 1


def _check_header(label: Label, rules: Rules) -> list[str]:
    problems = []
    if not label.text.strip():
        problems.append("text is blank")
    if label.visit_day not in {d for days in rules["visit_days"].values() for d in days}:
        problems.append(f"visit_day {label.visit_day} is not a visit day")
    return problems


def _check(label: Label, rules: Rules) -> list[str]:
    specs = {spec.id: spec for spec in field_specs(rules)}
    yes_no = set(rules["polarity_fields"])
    problems: list[str] = []
    recap = tokenize_recap(label.text)
    for key, expected in label.expected.items():
        if key not in specs:
            problems.append(f"{key}: not a field in the rules")
            continue
        words = normalize(expected.sentence).split()
        if not words or not find_quote(words, recap):
            problems.append(f"{key}: sentence not found in the text: {expected.sentence!r}")
        if expected.span is not None and not expected.spans:
            problems.append(f"{key}: span is an empty list")
        for span in expected.spans:
            parts = normalize(span).split()
            if not parts or not find_quote(parts, recap):
                problems.append(f"{key}: span not found in the text: {span!r}")
        if expected.number is not None:
            said = read_numbers(expected.sentence)
            if specs[key].kind != "number":
                problems.append(f"{key}: only number fields take a number")
            elif said and not any(same_number(expected.number, n) for n in said):
                problems.append(f"{key}: number {expected.number} is not one of the numbers in the sentence")
        if key in yes_no and expected.polarity is None:
            problems.append(f"{key}: a yes/no field needs a polarity (present or absent)")
        if key not in yes_no and expected.polarity is not None:
            problems.append(f"{key}: only yes/no fields take a polarity")

    required = required_fields(rules, label.visit_day)
    for key in label.expected_gaps:
        if key not in specs:
            problems.append(f"{key}: not a form field in the rules (expected_gaps)")
            continue
        if key in label.expected:
            problems.append(f"{key}: is in both expected and expected_gaps")
        if key not in required:
            problems.append(f"{key}: is not required on visit day {label.visit_day} (expected_gaps)")
    # Every required field is either said or a gap. This also catches an unfilled stub.
    for key in sorted(required - set(label.expected) - set(label.expected_gaps)):
        problems.append(f"{key}: required on visit day {label.visit_day} but in neither expected nor expected_gaps")
    return problems


def split_labels(
    entries: object, rules: Rules | None = None
) -> tuple[list[Label], list[str], list[str]]:
    """Validate every entry.

    Returns the labels to score, the ids skipped because they are not labeled yet, and
    notes. Raises LabelError listing all problems, each with its recap id. An unlabeled
    entry only needs a valid id, setting, visit day and text.
    """
    rules = load_rules() if rules is None else rules
    if not isinstance(entries, list):
        raise LabelError(["the file must hold a JSON list of recaps"])
    labels, skipped, notes, problems, seen = [], [], [], [], set()
    for index, entry in enumerate(entries, start=1):
        name = (entry.get("id") if isinstance(entry, dict) else None) or f"entry {index}"
        try:
            label = Label.model_validate(entry)
        except ValidationError as error:
            problems += [
                f"{name}: {'.'.join(map(str, e['loc'])) or 'entry'}: {e['msg']}" for e in error.errors()
            ]
            continue
        if label.id in seen:
            problems.append(f"{label.id}: id is used more than once")
        seen.add(label.id)
        found = _check_header(label, rules)
        if label.labeled:
            found += _check(label, rules)
            labels.append(label)
        else:
            skipped.append(label.id)
            if label.expected or label.expected_gaps:
                notes.append(f'{label.id}: has answers but is still "labeled": false, so it is skipped')
        problems += [f"{label.id}: {problem}" for problem in found]
    if problems:
        raise LabelError(problems)
    return labels, skipped, notes


def parse_labels(entries: object, rules: Rules | None = None) -> list[Label]:
    """The labels to score. Unlabeled entries are left out. See split_labels."""
    return split_labels(entries, rules)[0]


def read_json(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise LabelError([f"label file not found: {path}"]) from None
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise LabelError([f"{path} is not valid JSON: {error}"]) from None


def load_labels(path: Path = DEFAULT_PATH, rules: Rules | None = None) -> list[Label]:
    return parse_labels(read_json(path), rules)


def guess_setting(text: str) -> str:
    """"hindi" when most letters are Devanagari."""
    devanagari = len(re.findall("[ऄ-ह]", text))
    latin = len(re.findall("[A-Za-z]", text))
    return "hindi" if devanagari > latin else "hinglish"


def convert_old(entry: dict, rules: Rules | None = None) -> tuple[dict, list[str]]:
    """Convert {fields_mentioned, numbers, expected_gaps} to the new format.

    Sentences and polarities are left empty for a person to add, so the result does not
    validate until they are filled. Returns the new entry and notes on what was not done.
    """
    rules = load_rules() if rules is None else rules
    specs = {spec.id: spec for spec in field_specs(rules)}
    name = entry.get("id", "?")
    notes: list[str] = []
    numbers = dict(entry.get("numbers") or {})
    expected = {}
    for key in entry.get("fields_mentioned") or []:
        if key not in specs:
            notes.append(f"{name}: fields_mentioned '{key}' is not a field in the rules and was not converted")
            continue
        item: dict = {"sentence": ""}
        notes.append(f"{name}: {key}: add the sentence")
        if key in numbers and specs[key].kind == "number":
            item["number"] = str(numbers.pop(key))
        if key in rules["polarity_fields"]:
            item["polarity"] = None
            notes.append(f"{name}: {key}: add the polarity (present or absent)")
        expected[key] = item
    notes += [f"{name}: numbers.{key} was not converted (not a number field in fields_mentioned)" for key in numbers]

    text = entry.get("text", "")
    new = {
        "id": entry.get("id"),
        "setting": entry.get("setting") or guess_setting(text),
        "visit_day": entry.get("visit_day"),
        "text": text,
        "expected": expected,
        "expected_gaps": list(entry.get("expected_gaps") or []),
    }
    if "setting" not in entry:
        notes.append(f"{name}: setting was guessed as {new['setting']}; check it")
    known = {*new, "fields_mentioned", "numbers"}
    notes += [f"{name}: '{key}' was not converted" for key in entry if key not in known]
    return new, notes


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PATH
    try:
        labels, skipped, notes = split_labels(read_json(path))
    except LabelError as error:
        print(f"{len(error.problems)} problem(s) in {path}:\n  " + "\n  ".join(error.problems), file=sys.stderr)
        return 1
    print(f"{len(labels)} labeled recap(s) in {path} are valid.")
    if skipped:
        print(f"{len(skipped)} unlabeled, skipped (not checked or scored): {', '.join(skipped)}")
        print('  To label one: fill "expected" and "expected_gaps", then set "labeled" to true.')
    for note in notes:
        print(f"Note: {note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
