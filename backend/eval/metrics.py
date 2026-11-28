"""Scores one extraction against a hand-written label. Plain code: no AI judges anything.

A field is "filled" when its status is verified (not empty, not cleared). It is "flagged"
when it has a warning, a gap, or was cleared: the review screen then shows it in orange.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field as dc_field

from app.schemas import ExtractedField, ExtractionResult
from app.services.extraction import DANGER_SIGN_FIELD, extract
from app.services.llm_client import ExtractionClient
from app.services.numbers import read_numbers
from app.services.rules import Rules, field_specs
from app.services.verifier import (
    _clause_ids,  # the app's own clause rule; imported so the two cannot drift apart
    clause_breaks,
    find_quote,
    negation_words,
    normalize,
    tokenize_recap,
)
from eval.labels import Expected, Label, same_number

# Words of amount. Cutting one changes what was said ("zyada bleeding nahi").
# TODO(verify) a Hindi speaker should review this list. It affects only the eval numbers.
AMOUNT_WORDS = (
    "zyada", "jyada", "zada", "thoda", "thodi", "kam", "bahut", "bohot", "bilkul", "sirf", "kabhi",
    "ज़्यादा", "ज्यादा", "थोड़ा", "थोड़ी", "कम", "बहुत", "बिल्कुल", "बिलकुल", "सिर्फ़", "सिर्फ", "कभी",
)

Span = tuple[int, int]

PARTIAL_REASON = "only part of the signs:"


@dataclass
class Finding:
    """One case to read by hand."""

    recap_id: str
    field: str
    quote: str | None
    value: str | None
    label: str
    detail: str


@dataclass
class FieldOutcome:
    field: str
    correct: bool
    reasons: list[str]


@dataclass
class FieldLine:
    """One report line. Every labeled field has one, and so does any field never said."""

    recap_id: str
    field: str
    label: str
    value: str | None
    number: str | None  # number fields
    polarity: str | None
    quote: str | None
    status: str
    warnings: list[str]
    gaps: list[str]
    verdict: str  # "correct", "wrong", "silent wrong", "partial", "missed", "silent missed"
    reasons: list[str]
    note: str = ""
    is_number: bool = False


@dataclass
class CaseScore:
    recap_id: str
    setting: str
    fields: list[FieldOutcome] = dc_field(default_factory=list)  # one per expected field
    gaps_expected: list[str] = dc_field(default_factory=list)
    gaps_caught: list[str] = dc_field(default_factory=list)
    invented: list[Finding] = dc_field(default_factory=list)
    silent_wrong: list[Finding] = dc_field(default_factory=list)
    silent_missed: list[Finding] = dc_field(default_factory=list)  # said, left empty, not flagged
    false_flags: list[Finding] = dc_field(default_factory=list)
    lines: list[FieldLine] = dc_field(default_factory=list)


def _holds(text: str | None, span: str) -> bool:
    """Does `text` contain the whole span as a run of whole words?"""
    words, part = normalize(text or "").split(), normalize(span).split()
    return bool(part) and any(words[i : i + len(part)] == part for i in range(len(words) - len(part) + 1))


def _parts_of_others(value: str | None, key: str, label: Label) -> list[str]:
    """Other fields labeled in the same sentence whose span the value holds."""
    own = label.expected.get(key)
    if own is None:
        return []
    sentence = normalize(own.sentence)
    return [
        other
        for other, expected in label.expected.items()
        if other != key
        and normalize(expected.sentence) == sentence
        and any(_holds(value, span) for span in expected.spans)
    ]


class _Recap:
    """Finds pieces of text in one recap with the verifier's word matching."""

    def __init__(self, text: str, breaks: set[str]) -> None:
        self.tokenized = tokenize_recap(text)
        self.numbers = read_numbers(text)
        ids = _clause_ids([text[a:b] for a, b in self.tokenized.spans], breaks)
        # If the clauses cannot be lined up with the words, each sentence counts as one
        # clause. That checks more words, never fewer.
        self.clause_of = ids if len(ids) == len(self.tokenized.tokens) else self.tokenized.sentence_of

    def clauses(self, span: Span) -> set[int]:
        """The positions of every word in the clause(s) that words[span] touches."""
        touched = {self.clause_of[i] for i in range(*span)} - {None}
        return {i for i, clause in enumerate(self.clause_of) if clause in touched}

    def spans(self, text: str | None) -> list[Span]:
        words = normalize(text or "").split()
        return [(i, i + len(words)) for i in find_quote(words, self.tokenized)] if words else []

    def pieces(self, text: str | None, quote: str | None) -> list[list[Span]] | None:
        """Where `text` is in the recap: one list of spans per piece, or None if not there.

        The app may join several passages when a quote occurs in several places. Such a
        value is accepted only if it splits into runs that are each in the recap and each
        hold the quote.
        """
        if whole := self.spans(text):
            return [whole]
        words, quoted = normalize(text or "").split(), normalize(quote or "").split()
        if not words or not quoted:
            return None
        best: list[list[list[Span]] | None] = [[]] + [None] * len(words)
        for end in range(1, len(words) + 1):
            for start in range(end):
                if best[start] is None:
                    continue
                run = words[start:end]
                holds = any(run[i : i + len(quoted)] == quoted for i in range(len(run) - len(quoted) + 1))
                if holds and (found := self.spans(" ".join(run))):
                    best[end] = [*best[start], found]
                    break
        return best[-1]


def _filled(item: ExtractedField) -> bool:
    return item.status == "verified_exact"


def _shown(item: ExtractedField, kind: str) -> str | None:
    """The recap words the field shows: the value, or the display text for a number."""
    return item.display_text if kind == "number" else item.value


def _positions(recap: _Recap, item: ExtractedField, kind: str) -> list[Span]:
    found = recap.pieces(_shown(item, kind), item.quote) or []
    return [span for piece in found for span in piece]


def _overlaps(left: Sequence[Span], right: Sequence[Span]) -> bool:
    return any(a < d and c < b for a, b in left for c, d in right)


def _invented(item: ExtractedField, kind: str, recap: _Recap) -> list[str]:
    reasons = []
    if _filled(item) and item.value is not None:
        if kind == "number":
            if not any(same_number(item.value, n) for n in recap.numbers):
                reasons.append("number is not in the recap")
        elif recap.pieces(item.value, item.quote) is None:
            reasons.append("text is not in the recap")
    if item.polarity is not None and not (item.quote or "").strip():
        reasons.append("yes/no answer with no quote")
    return reasons


def _wrong_reasons(
    item: ExtractedField, key: str, label: Label, kind: str, yes_no: bool, recap: _Recap
) -> list[str]:
    """Metric 2: the right words, the same number, the same yes/no answer.

    A text field with a span must hold the whole span (any one of a list). The danger-sign
    field must hold every span of a list; holding only some gets a PARTIAL_REASON.
    Without a span, its words must overlap the labeled sentence. A number field's words
    must overlap the sentence (or a span).
    """
    expected = label.expected[key]
    if not _filled(item):
        return [f"not filled ({item.status})"]
    reasons = []
    if kind == "text" and expected.spans:
        if not any(_holds(item.value, span) for span in expected.spans):
            reasons.append("does not hold the labeled span")
            reasons += [f"holds the part labeled for {other}" for other in _parts_of_others(item.value, key, label)]
        elif key == DANGER_SIGN_FIELD:
            if left := [span for span in expected.spans if not _holds(item.value, span)]:
                total = len(expected.spans)
                reasons.append(
                    f"{PARTIAL_REASON} holds {total - len(left)} of {total} labeled signs; "
                    f"left out: {' / '.join(left)}"
                )
    else:
        places = recap.spans(expected.sentence)
        for span in expected.spans:
            places += recap.spans(span)
        if not _overlaps(_positions(recap, item, kind), places):
            reasons.append("a different part of the recap")
    if kind == "number":
        matches = (
            item.value is None
            if expected.number is None
            else item.value is not None and same_number(item.value, expected.number)
        )
        if not matches:
            reasons.append(f"number {item.value or 'none'}, label {expected.number or 'none'}")
    if yes_no and item.polarity != expected.polarity:
        reasons.append(f"answer {item.polarity or 'none'}, label {expected.polarity}")
    return reasons


def _checked_words(expected: Expected, mine: Sequence[Span], recap: _Recap) -> set[int]:
    """The positions where a lost "no" or amount word would change the labeled fact.

    With a span: the clause(s) of each labeled span that the value touches. Without one
    the label is the whole sentence, so every word of it counts.
    """
    if expected.spans:
        scopes = [recap.clauses(place) for span in expected.spans for place in recap.spans(span)]
    else:
        scopes = [set(range(*place)) for place in recap.spans(expected.sentence)]
    touched = [scope for scope in scopes if _overlaps(mine, [(i, i + 1) for i in scope])]
    if expected.spans:
        return set().union(*touched)
    return touched[0] if touched else set()


def _cut_words(
    item: ExtractedField,
    expected: Expected,
    others: Sequence[Span],
    recap: _Recap,
    risky: set[str],
) -> list[str]:
    """"No" and amount words near the labeled fact that the text value left out.

    Words that another filled field shows are not lost, so they do not count.
    """
    mine = _positions(recap, item, "text")
    covered = {i for a, b in (*mine, *others) for i in range(a, b)}
    return [
        recap.tokenized.tokens[i]
        for i in sorted(_checked_words(expected, mine, recap) - covered)
        if recap.tokenized.tokens[i] in risky
    ]


def _label_text(expected: Expected | None) -> str:
    if expected is None:
        return "not said"
    words = "span: " + " OR ".join(expected.spans) if expected.spans else f"sentence: {expected.sentence}"
    extra = [f"number {expected.number}" if expected.number else "", expected.polarity or ""]
    kept = ", ".join(x for x in extra if x)
    return f"{words} [{kept}]" if kept else words


def _verdict(filled: bool, wrong: list[str], flagged: bool) -> str:
    if not filled:
        return "missed" if flagged else "silent missed"
    if not wrong:
        return "correct"
    # Partial only when leaving signs out is the one thing that is wrong. It has its own
    # verdict whether or not the field is flagged; the report counts the unflagged ones.
    if len(wrong) == 1 and wrong[0].startswith(PARTIAL_REASON):
        return "partial"
    return "wrong" if flagged else "silent wrong"


def score_case(label: Label, result: ExtractionResult, rules: Rules) -> CaseScore:
    """All five accuracy metrics for one recap."""
    recap = _Recap(label.text, clause_breaks(rules))
    kinds = {spec.id: spec.kind for spec in field_specs(rules)}
    yes_no = set(rules["polarity_fields"])
    risky = negation_words(rules) | {normalize(word) for word in AMOUNT_WORDS}
    fields = {item.id: item for item in result.fields}
    gaps: dict[str, list[str]] = {}
    for gap in result.gaps:
        gaps.setdefault(gap.field_key, []).append(gap.kind)

    score = CaseScore(label.id, label.setting, gaps_expected=list(label.expected_gaps))
    score.gaps_caught = [k for k in label.expected_gaps if "missing" in gaps.get(k, [])]

    # A field the result does not list at all is treated as empty.
    for key in dict.fromkeys([*fields, *label.expected]):
        item = fields.get(key) or ExtractedField(id=key, status="empty")
        kind = kinds[key]
        expected = label.expected.get(key)

        def finding(detail: str) -> Finding:
            return Finding(label.id, key, item.quote, item.value, _label_text(expected), detail)

        score.invented += [finding(reason) for reason in _invented(item, kind, recap)]

        flagged = bool(item.warnings) or item.status == "cleared" or key in gaps
        wrong: list[str] = []
        correct = False
        cut: list[str] = []
        if expected is None:
            if _filled(item):
                wrong = ["filled, but the label says it was not said"]
        else:
            reasons = _wrong_reasons(item, key, label, kind, key in yes_no, recap)
            correct = not reasons
            score.fields.append(FieldOutcome(key, correct, reasons))
            wrong = list(reasons)
            if kind == "text" and _filled(item):
                others = [
                    span for other in fields.values() if other.id != key and _filled(other)
                    for span in _positions(recap, other, kinds[other.id])
                ]
                cut = _cut_words(item, expected, others, recap, risky)
                if cut:
                    wrong.append(f"cut words change the meaning: {', '.join(cut)}")

        verdict = _verdict(_filled(item), wrong, flagged)
        if expected is not None or _filled(item):
            also = _parts_of_others(item.value, key, label) if correct and kind == "text" else []
            score.lines.append(
                FieldLine(
                    recap_id=label.id, field=key, label=_label_text(expected),
                    value=item.display_text if kind == "number" else item.value,
                    number=item.value if kind == "number" else None,
                    polarity=item.polarity, quote=item.quote, status=item.status,
                    warnings=list(item.warnings), gaps=list(gaps.get(key, [])),
                    verdict=verdict, reasons=list(wrong),
                    note=f"also holds the part of: {', '.join(also)}" if also else "",
                    is_number=kind == "number",
                )
            )

        if wrong and not flagged and verdict != "partial":
            target = score.silent_wrong if _filled(item) else score.silent_missed
            target.append(finding("; ".join(wrong)))

        # Metric 5. One entry per field.
        if expected is not None:
            if correct and not cut and (item.warnings or key in gaps):
                parts = [*item.warnings, *(f"gap {kind_}" for kind_ in gaps.get(key, []))]
                score.false_flags.append(finding("; ".join(parts)))
            elif "missing" in gaps.get(key, []):
                score.false_flags.append(finding("said, but flagged as missing"))
    return score


def evaluate(label: Label, client: ExtractionClient, rules: Rules) -> CaseScore:
    """Run the same `extract` the endpoint uses, then score its result."""
    return score_case(label, extract(label.text, label.visit_day, client, rules), rules)


def _rate(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _correct_of(outcomes: Sequence[FieldOutcome]) -> dict:
    right = sum(outcome.correct for outcome in outcomes)
    return {"correct": right, "expected": len(outcomes), "percent": _rate(right, len(outcomes))}


def totals(scores: Sequence[CaseScore]) -> dict:
    """The numbers over all recaps. The cases themselves stay in each CaseScore."""
    outcomes = [outcome for score in scores for outcome in score.fields]
    expected_gaps = sum(len(s.gaps_expected) for s in scores)
    caught = sum(len(s.gaps_caught) for s in scores)
    return {
        "recaps": len(scores),
        "invented": sum(len(s.invented) for s in scores),
        "fields": _correct_of(outcomes),
        "per_field": {
            key: _correct_of([o for o in outcomes if o.field == key])
            for key in sorted({o.field for o in outcomes})
        },
        "by_setting": {
            setting: _correct_of([o for s in scores if s.setting == setting for o in s.fields])
            for setting in sorted({s.setting for s in scores})
        },
        "gaps": {"caught": caught, "expected": expected_gaps, "percent": _rate(caught, expected_gaps)},
        "silent_wrong": sum(len(s.silent_wrong) for s in scores),
        "silent_missed": sum(len(s.silent_missed) for s in scores),
        "false_flags": sum(len(s.false_flags) for s in scores),
        "false_flags_per_recap": {s.recap_id: len(s.false_flags) for s in scores},
    }


@dataclass
class CallRecord:
    """What one recap cost. The runner fills these in."""

    tokens: int | None
    seconds: float
    rate_limit_waits: int
    cached: bool


def summarize_calls(records: Sequence[CallRecord]) -> dict:
    """Metric 6. Answers from the cache are counted apart and left out of the averages."""
    live = [r for r in records if not r.cached]
    tokens = [r.tokens for r in live if r.tokens is not None]
    return {
        "calls": len(live),
        "cache_hits": len(records) - len(live),
        "mean_tokens": round(sum(tokens) / len(tokens)) if tokens else None,
        "mean_seconds": round(sum(r.seconds for r in live) / len(live), 2) if live else None,
        "max_seconds": round(max(r.seconds for r in live), 2) if live else None,
        "rate_limit_waits": sum(r.rate_limit_waits for r in live),
    }
