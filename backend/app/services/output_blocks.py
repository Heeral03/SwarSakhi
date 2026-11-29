"""Copy blocks for the government form, and the follow-up list. Plain code, no AI.

Every line is a label from the rules and what was saved. Nothing is added, advised or judged.
"""

import json
from collections.abc import Mapping
from typing import Literal

from app.models import VisitField
from app.schemas import Block, FollowUpItem, VisitStatus
from app.services.rules import FieldSpec, Rules, field_specs
from app.services.verifier import negation_words, normalize

Lang = Literal["en", "hi"]
EMPTY = "-"


def _label(spec: FieldSpec, lang: Lang) -> str:
    return spec.label_hi if lang == "hi" else spec.label


def _tidy(words: str | None) -> str:
    """One line, without closing punctuation."""
    return " ".join((words or "").split()).rstrip(" .।!,")


def words_agree(row: VisitField, rules: Rules) -> bool:
    """May her words be shown beside the yes/no answer? Not when they say the opposite."""
    said = _tidy(row.value)
    found_by_ai = row.polarity == "present" and row.value == row.ai_sign_words
    negated = bool(negation_words(rules).intersection(normalize(said).split()))
    return bool(said) and (found_by_ai or negated == (row.polarity == "absent"))


def _yes_no_line(row: VisitField, rules: Rules, words: dict) -> str:
    """The yes/no word, with her own words in brackets so amounts like "zyada" are not lost.

    If her words say the opposite of the answer (or there are none), the answer is one she
    chose herself, and the line says so instead of printing words that contradict it.

    A danger sign is often said with a "no" word ("doodh nahi pee raha"). So when the AI also
    answered "present" from these words, they are kept. After the line come the signs the
    ASHA added herself, each marked.
    """
    said = _tidy(row.value)
    line = f"{words[row.polarity]} ({said if words_agree(row, rules) else words['chosen']})"
    for sign in json.loads(row.added_signs or "[]"):
        line += f"; {_tidy(sign)} ({words['added']})"
    return line


def line_value(row: VisitField | None, spec: FieldSpec, rules: Rules, lang: Lang) -> str:
    """What goes after the label for one saved field."""
    words = rules["output_words"][lang]
    if row is None:
        return EMPTY
    if row.source == "skipped":
        return words["not_taken"]
    if spec.id in rules["polarity_fields"] and row.polarity:
        return _yes_no_line(row, rules, words)
    if spec.kind == "number":
        # Only the number is written. Her other words stay in the saved record.
        return f"{row.number} {spec.unit}".strip() if row.number else EMPTY
    return " ".join((row.value or "").split()) or EMPTY  # always one line


def build_blocks(rows: Mapping[str, VisitField], rules: Rules, lang: Lang = "en") -> list[Block]:
    """The copy blocks in the order of `copy_blocks`.

    Args:
        rows: Saved fields by field id.
        rules: The rules. Every form field must be in exactly one copy block.
        lang: Which labels and words to use.
    """
    specs = {spec.id: spec for spec in field_specs(rules)}
    listed = [key for block in rules["copy_blocks"] for key in block["fields"]]
    if sorted(listed) != sorted(specs):
        raise ValueError("copy_blocks must list every form field exactly once")

    blocks = []
    for block in rules["copy_blocks"]:
        lines = [
            f"{_label(specs[key], lang)}: {line_value(rows.get(key), specs[key], rules, lang)}"
            for key in block["fields"]
        ]
        title = block["label_hi"] if lang == "hi" else block["label"]
        blocks.append(Block(title=title, lines=lines, text="\n".join(lines)))
    return blocks


def build_follow_ups(
    rows: Mapping[str, VisitField],
    coming: VisitStatus | None,
    rules: Rules,
    lang: Lang = "en",
) -> list[FollowUpItem]:
    """The next visit, then fields marked "nahi liya", then flags accepted with "Sahi hai"."""
    items = []
    if coming:
        items.append(
            FollowUpItem(
                kind="next_visit", visit_day=coming.visit_day, due_date=coming.due_date,
                state=coming.state,
            )
        )
    order = [key for block in rules["copy_blocks"] for key in block["fields"]]
    specs = {spec.id: spec for spec in field_specs(rules)}

    def item(kind: str, key: str) -> FollowUpItem:
        return FollowUpItem(
            kind=kind, field_id=key, label=_label(specs[key], lang),
            value=line_value(rows[key], specs[key], rules, lang),
        )

    items += [item("not_taken", k) for k in order if k in rows and rows[k].source == "skipped"]
    items += [item("accepted_flag", k) for k in order if k in rows and rows[k].accepted_flag]
    return items
