"""The home visit form's items and order, read from docs/formats/annexure9.md.

The file is the only source of the order. If it is missing or cannot be read in full, this
fails: there is no other order to fall back to.
"""

import re
from dataclasses import dataclass
from pathlib import Path

from app.services.rules import Rules, field_specs

FORMAT_PATH = Path(__file__).resolve().parents[3] / "docs" / "formats" / "annexure9.md"

# | number | item as on the form | item in Hindi | app field |
_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([a-z_]+|-)\s*\|\s*$")
# The form's heading for a row, read from how its English item starts.
_GROUPS = {"A.": "A", "B.": "B", "C.": "C", "D.": "D", "Follow-up:": "D", "Action": "D"}
# A row's own words, without the heading it sits under.
_PREFIXED = ("A.", "B.", "C.", "D.", "Follow-up:")
_EXTRAS = re.compile(r"^Not on the form, kept as app fields below the form lines:\s*(.+?)\.\s*$", re.M)
_APPROXIMATE = re.compile(r"^Mappings in rows ([\d, and]+?) are approximate", re.M)
_COLUMNS = re.compile(r"^Visit columns on the form:\s*Day ([\d, ]+?)\.", re.M)
_ONLY_DAYS = re.compile(r"\(day ([\d, ]+)\)")


class FormFormatError(Exception):
    """The format file is missing or not usable."""


@dataclass(frozen=True)
class FormRow:
    number: int
    item: str  # as written on the form
    item_hi: str  # the file's Hindi translation
    group: str  # "A", "B", "C" or "D"
    field: str | None  # the app field, or None: the app does not hold it
    days: frozenset[int] | None  # the visit days the form asks it on; None = every visit

    @property
    def is_action(self) -> bool:
        """The form's "Action by the ASHA" entry, which is a column on paper."""
        return self.item.startswith("Action by the ASHA")

    @property
    def label_en(self) -> str:
        return _short(self.item, self.item)

    @property
    def label_hi(self) -> str:
        return _short(self.item, self.item_hi)


def _short(english: str, item: str) -> str:
    """Without "A. Ask mother: " and the like, which the heading above the row already says."""
    return item.split(": ", 1)[1] if english.startswith(_PREFIXED) and ": " in item else item


@dataclass(frozen=True)
class Form:
    rows: tuple[FormRow, ...]
    columns: tuple[int, ...]  # the visit days the form has columns for
    extras: tuple[str, ...]  # app fields that are not on the form
    approximate: frozenset[int]  # row numbers whose mapping the file calls approximate
    checked: bool  # has a person compared the file with the source?


def _row(line: str, known: set[str]) -> FormRow:
    found = _ROW.match(line)
    if not found:
        raise FormFormatError(f"cannot read this table row: {line!r}")
    number, item, item_hi, field = found.groups()
    if field != "-" and field not in known:
        raise FormFormatError(f"row {number}: unknown app field {field!r}")
    group = next((name for start, name in _GROUPS.items() if item.startswith(start)), None)
    if group is None:
        raise FormFormatError(f"row {number}: cannot tell which heading it is under")
    days = _ONLY_DAYS.search(item)
    return FormRow(
        int(number), item, item_hi, group, None if field == "-" else field,
        frozenset(int(day) for day in re.findall(r"\d+", days[1])) if days else None,
    )


def load_form(rules: Rules) -> Form:
    try:
        text = FORMAT_PATH.read_text(encoding="utf-8")
    except OSError:
        raise FormFormatError(f"the format file is missing: {FORMAT_PATH}") from None

    order = [spec.id for spec in field_specs(rules)]
    rows = tuple(_row(line, set(order)) for line in text.splitlines() if re.match(r"^\|\s*\d", line))
    if not rows or [row.number for row in rows] != list(range(1, len(rows) + 1)):
        raise FormFormatError("the table must have rows numbered 1, 2, 3 and so on")

    columns = _COLUMNS.search(text)
    if not columns:
        raise FormFormatError('there is no "Visit columns on the form: Day ..." line')

    listed = _EXTRAS.search(text)
    extras = [key.strip() for key in listed[1].split(",")] if listed else []
    if unknown := set(extras) - set(order):
        raise FormFormatError(f"unknown app field below the form: {sorted(unknown)}")
    # A saved field the file forgot is kept below the form, so nothing she saved is lost.
    placed = {row.field for row in rows} | set(extras)
    extras += [key for key in order if key not in placed]

    approximate = _APPROXIMATE.search(text)
    checked = re.search(r"^Checked by:(.*)$", text, re.M)
    return Form(
        rows=rows,
        columns=tuple(int(day) for day in re.findall(r"\d+", columns[1])),
        extras=tuple(extras),
        approximate=frozenset(int(n) for n in re.findall(r"\d+", approximate[1])) if approximate else frozenset(),
        checked=bool(checked and checked[1].strip() and "NOT CHECKED" not in checked[1]),
    )
