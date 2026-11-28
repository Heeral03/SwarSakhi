"""P3 part B: the scoring, on results made by hand. No network, no AI."""

from dataclasses import asdict

import pytest

from app.schemas import ExtractedField, ExtractionResult, Gap
from eval.labels import Label
from eval.metrics import CallRecord, evaluate, score_case, summarize_calls, totals
from eval.report import sorted_lines, total_rows

# Uses the test rules from conftest. baby_weight and baby_temperature are number fields;
# mother_bleeding and baby_danger_signs are yes/no fields.
TEXT = (
    "Naal sookhi hai. Maa ko zyada bleeding nahi hai. Vajan 2.8 nahi 3.2 kilo hai. "
    "Doodh pee raha hai, par achhe se nahi. Temperature 98.6 hai."
)
BLEEDING = "Maa ko zyada bleeding nahi hai."
WEIGHT = "Vajan 2.8 nahi 3.2 kilo hai."
FEEDING = "Doodh pee raha hai, par achhe se nahi."


def label(expected: dict, gaps: list[str] | None = None) -> Label:
    return Label(id="r01", setting="hinglish", visit_day=3, text=TEXT, expected=expected, expected_gaps=gaps or [])


def filled(key, value, quote=None, *, display=None, polarity=None, warnings=()) -> ExtractedField:
    quote = value if quote is None else quote
    return ExtractedField(
        id=key, value=value, quote=quote, display_text=display or value, polarity=polarity,
        status="verified_exact", warnings=list(warnings),
    )


def blank(key, status="empty", **extra) -> ExtractedField:
    return ExtractedField(id=key, status=status, **extra)


def result(*fields, gaps=()) -> ExtractionResult:
    return ExtractionResult(
        visit_day=3, fields=list(fields),
        gaps=[Gap(field_key=k, kind=kind, message_key=f"gap.{kind}") for k, kind in gaps],
    )


def names(findings) -> list[str]:
    return [f.field for f in findings]


@pytest.fixture
def score(rules):
    rules["fields"] += [
        {"id": "eyes", "label": "Test eyes", "kind": "text"},
        {"id": "activity", "label": "Test activity", "kind": "text"},
    ]
    return lambda lab, res: score_case(lab, res, rules)


CORD = {"cord": {"sentence": "Naal sookhi hai."}}
BLEED = {"mother_bleeding": {"sentence": BLEEDING, "polarity": "absent"}}


def test_a_perfect_result(score) -> None:
    got = score(
        label(CORD | BLEED | {"baby_weight": {"sentence": WEIGHT, "number": "3.2"}}, gaps=["feeding"]),
        result(
            filled("cord", "Naal sookhi hai."),
            filled("mother_bleeding", BLEEDING, polarity="absent"),
            filled("baby_weight", "3.2", "Vajan 2.8 nahi 3.2", display=WEIGHT),
            blank("feeding"),
            gaps=[("feeding", "missing")],
        ),
    )
    assert [(f.field, f.correct) for f in got.fields] == [
        ("cord", True), ("mother_bleeding", True), ("baby_weight", True)]
    assert (got.gaps_expected, got.gaps_caught) == (["feeding"], ["feeding"])
    assert got.invented == got.silent_wrong == got.silent_missed == got.false_flags == []


# --- 1: invented values ---


@pytest.mark.parametrize(
    ("field", "reason"),
    [
        (filled("cord", "naal bilkul theek hai"), "text is not in the recap"),
        (filled("baby_weight", "3.5", "Vajan 2.8", display=WEIGHT), "number is not in the recap"),
        (blank("mother_bleeding", polarity="absent"), "yes/no answer with no quote"),
        (filled("mother_bleeding", BLEEDING, quote="", polarity="absent"), "yes/no answer with no quote"),
    ],
)
def test_invented_values_are_listed(score, field, reason) -> None:
    got = score(label({}), result(field))
    assert [(f.field, f.detail) for f in got.invented] == [(field.id, reason)]


def test_warnings_do_not_excuse_an_invented_value(score) -> None:
    got = score(label({}), result(filled("cord", "kuch aur hi", warnings=["not_snapped"])))
    assert names(got.invented) == ["cord"] and got.silent_wrong == []


@pytest.mark.parametrize(
    "field",
    [
        filled("cord", "naal, SOOKHI hai"),
        filled("baby_weight", "3.20", "3.2 kilo", display=WEIGHT),
        blank("cord", "cleared"),
        blank("cord"),
    ],
)
def test_these_are_not_invented(score, field) -> None:
    assert score(label({}), result(field)).invented == []


def test_two_real_sentences_joined_by_the_app_are_not_invented(score) -> None:
    value = f"Naal sookhi hai. {WEIGHT}"
    both = filled("cord", value, "hai", warnings=["quote_in_multiple_sentences"])
    assert score(label({}), result(both)).invented == []
    fake = filled("cord", "Naal sookhi hai. bukhar hai.", "hai", warnings=["quote_in_multiple_sentences"])
    assert names(score(label({}), result(fake)).invented) == ["cord"]


# --- 2: fields correct ---


@pytest.mark.parametrize(
    ("expected", "field", "why"),
    [
        (CORD, blank("cord"), "not filled (empty)"),
        (CORD, blank("cord", "cleared"), "not filled (cleared)"),
        (CORD, filled("cord", "Temperature 98.6 hai."), "a different part of the recap"),
        ({"baby_weight": {"sentence": WEIGHT, "number": "3.2"}},
         filled("baby_weight", "2.8", "Vajan 2.8", display=WEIGHT), "number 2.8, label 3.2"),
        ({"baby_weight": {"sentence": WEIGHT, "number": "3.2"}},
         ExtractedField(id="baby_weight", value=None, quote="Vajan", display_text=WEIGHT, status="verified_exact"),
         "number none, label 3.2"),
        ({"baby_temperature": {"sentence": "Temperature 98.6 hai."}},
         filled("baby_temperature", "98.6", "98.6 hai", display="Temperature 98.6 hai."), "number 98.6, label none"),
        (BLEED, filled("mother_bleeding", BLEEDING, polarity="present"), "answer present, label absent"),
    ],
)
def test_wrong_fields_say_why(score, expected, field, why) -> None:
    (outcome,) = score(label(expected), result(field)).fields
    assert (outcome.correct, why in outcome.reasons) == (False, True), outcome.reasons


def test_a_clause_inside_the_labeled_sentence_overlaps(score) -> None:
    got = score(label(BLEED), result(filled("mother_bleeding", "bleeding nahi hai", polarity="absent")))
    assert got.fields[0].correct


def test_a_correct_value_with_a_warning_is_correct_and_a_false_flag(score) -> None:
    got = score(
        label(CORD),
        result(filled("cord", "Naal sookhi hai.", warnings=["negation_next_to_quote"]),
               gaps=[("cord", "needs_check")]),
    )
    assert got.fields[0].correct
    assert [(f.field, f.detail) for f in got.false_flags] == [("cord", "negation_next_to_quote; gap needs_check")]
    assert got.silent_wrong == []


# --- 3: gaps ---


def test_a_missed_gap(score) -> None:
    got = score(label({}, gaps=["feeding", "cord"]),
                result(blank("feeding"), blank("cord"), gaps=[("cord", "missing")]))
    assert (got.gaps_expected, got.gaps_caught) == (["feeding", "cord"], ["cord"])


def test_a_needs_check_gap_is_not_a_caught_missing_gap(score) -> None:
    got = score(label({}, gaps=["cord"]),
                result(filled("cord", "Naal sookhi hai."), gaps=[("cord", "needs_check")]))
    assert got.gaps_caught == []


# --- 4: silent wrong answers ---


def test_wrong_polarity_without_a_warning_is_silent(score) -> None:
    got = score(label(BLEED), result(filled("mother_bleeding", BLEEDING, polarity="present")))
    (found,) = got.silent_wrong
    assert (found.recap_id, found.field, found.quote) == ("r01", "mother_bleeding", BLEEDING)
    assert "answer present, label absent" in found.detail and BLEEDING in found.label


@pytest.mark.parametrize(
    "extra",
    [{"warnings": ["polarity_present_with_negation"]}, {}],
    ids=["warning", "gap"],
)
def test_wrong_polarity_with_a_warning_or_gap_is_not_silent(score, extra) -> None:
    gaps = [] if extra else [("mother_bleeding", "needs_check")]
    got = score(label(BLEED), result(filled("mother_bleeding", BLEEDING, polarity="present", **extra), gaps=gaps))
    assert got.silent_wrong == [] and not got.fields[0].correct


@pytest.mark.parametrize(
    ("expected", "value", "cut"),
    [
        (BLEED, "bleeding nahi hai", "zyada"),
        ({"feeding": {"sentence": FEEDING}}, "Doodh pee raha hai", "nahi"),
    ],
)
def test_a_cut_that_changes_meaning_is_silent_even_when_it_overlaps(score, expected, value, cut) -> None:
    key = next(iter(expected))
    got = score(label(expected), result(filled(key, value, polarity="absent" if key == "mother_bleeding" else None)))
    assert got.fields[0].correct  # metric 2 only asks for overlap, number and yes/no
    (found,) = got.silent_wrong
    assert "cut words change the meaning" in found.detail and cut in found.detail


def test_a_harmless_cut_is_not_wrong(score) -> None:
    got = score(label(CORD), result(filled("cord", "sookhi hai")))
    assert got.silent_wrong == []


def test_words_that_went_into_another_box_are_not_a_cut(rules) -> None:
    text = "Naal sookhi hai aur temperature kam nahi hai."
    lab = Label(id="r09", setting="hinglish", visit_day=3, text=text, expected_gaps=[],
                expected={"cord": {"sentence": text}, "feeding": {"sentence": text}})
    got = score_case(lab, result(filled("cord", "Naal sookhi hai"),
                                 filled("feeding", "temperature kam nahi hai")), rules)
    cord = [f for f in got.silent_wrong if f.field == "cord"]
    assert cord == []


def test_a_cut_with_a_warning_is_not_silent_and_is_not_a_false_flag(score) -> None:
    got = score(label(BLEED), result(
        filled("mother_bleeding", "bleeding nahi hai", polarity="absent", warnings=["negation_next_to_quote"])))
    assert got.silent_wrong == [] and got.false_flags == []


def test_a_field_filled_but_never_said_is_silent_wrong(score) -> None:
    got = score(label({}), result(filled("cord", "Naal sookhi hai.")))
    assert [(f.field, f.detail, f.label) for f in got.silent_wrong] == [
        ("cord", "filled, but the label says it was not said", "not said")]


def test_a_said_field_left_empty_with_no_flag_is_a_silent_miss(score) -> None:
    got = score(label(CORD), result(blank("cord")))
    assert names(got.silent_missed) == ["cord"] and got.silent_wrong == []


def test_a_cleared_field_counts_as_flagged(score) -> None:
    got = score(label(CORD), result(blank("cord", "cleared")))
    assert got.silent_missed == [] and got.silent_wrong == []


# --- 5: false flags ---


def test_a_missing_gap_for_a_said_field_is_a_false_flag_once(score) -> None:
    got = score(label(CORD), result(blank("cord"), gaps=[("cord", "missing")]))
    assert [(f.field, f.detail) for f in got.false_flags] == [("cord", "said, but flagged as missing")]


def test_flags_on_wrong_or_unsaid_fields_are_not_false(score) -> None:
    got = score(label(BLEED, gaps=["cord"]), result(
        filled("mother_bleeding", BLEEDING, polarity="present", warnings=["polarity_present_with_negation"]),
        blank("cord"), gaps=[("mother_bleeding", "needs_check"), ("cord", "missing")]))
    assert got.false_flags == []


# --- totals and call numbers ---


def test_totals(score) -> None:
    first = score(label(CORD | BLEED, gaps=["feeding"]), result(
        filled("cord", "Naal sookhi hai."), filled("mother_bleeding", BLEEDING, polarity="present"),
        blank("feeding"), gaps=[("feeding", "missing")]))
    second = score(label(CORD, gaps=["feeding"]), result(blank("cord"), blank("feeding")))
    second.recap_id, second.setting = "r02", "hindi"
    summary = totals([first, second])
    assert (summary["recaps"], summary["invented"]) == (2, 0)
    assert summary["fields"] == {"correct": 1, "expected": 3, "percent": 33.3}
    assert summary["per_field"] == {
        "cord": {"correct": 1, "expected": 2, "percent": 50.0},
        "mother_bleeding": {"correct": 0, "expected": 1, "percent": 0.0},
    }
    assert summary["by_setting"]["hindi"] == {"correct": 0, "expected": 1, "percent": 0.0}
    assert summary["gaps"] == {"caught": 1, "expected": 2, "percent": 50.0}
    assert (summary["silent_wrong"], summary["silent_missed"], summary["false_flags"]) == (1, 1, 0)
    assert summary["false_flags_per_recap"] == {"r01": 0, "r02": 0}


def test_totals_with_nothing_to_count() -> None:
    summary = totals([])
    assert summary["fields"] == {"correct": 0, "expected": 0, "percent": None}
    assert summary["gaps"]["percent"] is None


def test_call_numbers_leave_cache_hits_out() -> None:
    records = [
        CallRecord(tokens=2600, seconds=2.0, rate_limit_waits=0, cached=False),
        CallRecord(tokens=2800, seconds=5.0, rate_limit_waits=2, cached=False),
        CallRecord(tokens=None, seconds=0.01, rate_limit_waits=0, cached=True),
    ]
    assert summarize_calls(records) == {
        "calls": 2, "cache_hits": 1, "mean_tokens": 2700, "mean_seconds": 3.5,
        "max_seconds": 5.0, "rate_limit_waits": 2,
    }
    assert summarize_calls([])["mean_tokens"] is None


def test_evaluate_runs_the_same_extract_as_the_endpoint(rules, fake_client) -> None:
    client = fake_client({"cord": "Naal sookhi hai", "feeding": "ye kabhi nahi bola gaya"})
    got = evaluate(label(CORD, gaps=["feeding"]), client, rules)
    assert len(client.calls) == 1
    assert got.fields[0].correct and got.gaps_caught == ["feeding"] and got.invented == []


# --- span labels ---

TWO = "Naal sookhi hai, aankhen saaf hain."


def spans_label(**fields) -> Label:
    text = f"{TWO} Doodh pee raha hai. Raat ko bhi pilati hai. Vajan 3.2 kilo hai. Temperature 98.6 hai."
    return Label(id="s1", setting="hinglish", visit_day=14, text=text, expected=fields, expected_gaps=[])


TWO_FACTS = dict(
    cord={"sentence": TWO, "span": "Naal sookhi hai"},
    eyes={"sentence": TWO, "span": "aankhen saaf hain"},
)


def line(got, key):
    return next(x for x in got.lines if x.field == key)


def test_a_value_that_holds_the_span_is_correct(score) -> None:
    got = score(spans_label(**TWO_FACTS), result(filled("cord", "Naal sookhi hai"), filled("eyes", "aankhen saaf hain")))
    assert [(f.field, f.correct) for f in got.fields] == [("cord", True), ("eyes", True)]
    assert got.silent_wrong == []


def test_part_of_a_span_is_not_enough(score) -> None:
    got = score(spans_label(cord=TWO_FACTS["cord"]), result(filled("cord", "Naal sookhi")))
    assert not got.fields[0].correct


def test_the_wrong_part_of_a_shared_sentence_is_silent_wrong(score) -> None:
    got = score(spans_label(**TWO_FACTS), result(filled("cord", "aankhen saaf hain"), filled("eyes", "aankhen saaf hain")))
    cord = next(f for f in got.fields if f.field == "cord")
    assert not cord.correct and "holds the part labeled for eyes" in cord.reasons
    assert names(got.silent_wrong) == ["cord"]
    assert line(got, "cord").verdict == "silent wrong"


def test_the_wrong_part_with_a_warning_is_wrong_but_not_silent(score) -> None:
    got = score(spans_label(**TWO_FACTS), result(
        filled("cord", "aankhen saaf hain", warnings=["negation_next_to_quote"]), filled("eyes", "aankhen saaf hain")))
    assert got.silent_wrong == [] and line(got, "cord").verdict == "wrong"


def test_both_facts_in_one_box_stay_correct_but_are_noted(score) -> None:
    got = score(spans_label(**TWO_FACTS), result(filled("cord", TWO), filled("eyes", "aankhen saaf hain")))
    assert next(f for f in got.fields if f.field == "cord").correct
    assert line(got, "cord").note == "also holds the part of: eyes"


@pytest.mark.parametrize("value", ["Doodh pee raha hai.", "Raat ko bhi pilati hai."])
def test_any_span_in_a_list_counts_even_in_another_sentence(score, value) -> None:
    lab = spans_label(feeding={"sentence": "Doodh pee raha hai.", "span": ["Doodh pee raha hai", "raat ko bhi pilati hai"]})
    assert score(lab, result(filled("feeding", value))).fields[0].correct


def test_without_a_span_the_old_overlap_rule_still_applies(score) -> None:
    got = score(spans_label(cord={"sentence": TWO}), result(filled("cord", "aankhen saaf hain")))
    assert got.fields[0].correct


def test_a_yes_no_field_with_a_span_list_still_needs_the_right_answer(score) -> None:
    lab = spans_label(baby_danger_signs={"sentence": TWO, "span": ["Naal sookhi", "pilati hai"], "polarity": "present"})
    both = "Naal sookhi hai, aankhen saaf hain. Raat ko bhi pilati hai."  # every listed span
    good = score(lab, result(filled("baby_danger_signs", both, polarity="present")))
    bad = score(lab, result(filled("baby_danger_signs", both, polarity="absent")))
    assert good.fields[0].correct and not bad.fields[0].correct


@pytest.mark.parametrize(
    ("number", "display", "correct"),
    [("3.2", "Vajan 3.2 kilo hai.", True), ("9.9", "Vajan 3.2 kilo hai.", False), ("3.2", "Doodh pee raha hai.", False)],
)
def test_number_fields_with_a_span_keep_the_number_rule(score, number, display, correct) -> None:
    lab = spans_label(baby_weight={"sentence": "Vajan 3.2 kilo hai.", "span": "Vajan 3.2 kilo", "number": "3.2"})
    got = score(lab, result(filled("baby_weight", number, "3.2 kilo", display=display)))
    assert got.fields[0].correct is correct


def test_every_labeled_field_gets_one_line_with_a_verdict(score) -> None:
    lab = spans_label(**TWO_FACTS, feeding={"sentence": "Doodh pee raha hai."},
                      baby_weight={"sentence": "Vajan 3.2 kilo hai.", "number": "3.2"})
    got = score(lab, result(
        filled("cord", "Naal sookhi hai"), blank("eyes"), blank("feeding", "cleared", reason="quote_not_found"),
        filled("baby_weight", "3.2", display="Vajan 3.2 kilo hai."), filled("activity", "Doodh pee raha hai.")))
    assert {(x.field, x.verdict) for x in got.lines} == {
        ("cord", "correct"), ("eyes", "silent missed"), ("feeding", "missed"),
        ("baby_weight", "correct"), ("activity", "silent wrong")}
    assert line(got, "cord").label == "span: Naal sookhi hai"
    assert line(got, "activity").label == "not said"
    assert line(got, "baby_weight").label == "sentence: Vajan 3.2 kilo hai. [number 3.2]"


# --- P3D: the cut check looks only at the clause of the span ---

R09_BLEEDING = "माँ को bleeding नहीं है, माँ को बुखार नहीं है।"


def one_label(text, **expected) -> Label:
    return Label(id="r09", setting="hindi", visit_day=3, text=text, expected=expected, expected_gaps=[])


def cuts(got) -> list[str]:
    return [r for line in got.lines for r in line.reasons if r.startswith("cut words")]


def bleeding(text, span, value):
    lab = one_label(text, mother_bleeding={"sentence": text, "span": span, "polarity": "absent"})
    return lambda score: score(lab, result(filled("mother_bleeding", value, polarity="absent")))


def test_a_no_word_in_another_clause_is_not_a_cut(score) -> None:
    got = bleeding(R09_BLEEDING, "माँ को bleeding नहीं है", "माँ को bleeding नहीं है")(score)
    assert cuts(got) == [] and got.silent_wrong == [] and got.lines[0].verdict == "correct"


@pytest.mark.parametrize("joiner", [" aur ", " lekin ", ", "])
def test_every_clause_break_limits_the_cut_check(score, joiner) -> None:
    text = f"Maa ko bleeding nahi hai{joiner}bukhar bilkul nahi hai."
    assert cuts(bleeding(text, "Maa ko bleeding nahi hai", "Maa ko bleeding nahi hai")(score)) == []


def test_a_cut_in_the_clause_of_the_span_still_counts(score) -> None:
    text = "Maa ko zyada bleeding nahi hai, bukhar bilkul nahi hai."
    got = bleeding(text, "bleeding", "bleeding")(score)
    assert cuts(got) == ["cut words change the meaning: zyada, nahi"]  # not "bilkul"
    assert [f.field for f in got.silent_wrong] == ["mother_bleeding"]


def test_a_span_over_two_clauses_checks_both(score) -> None:
    text = "Maa ko zyada bleeding hai aur dard bhi kam hai, bukhar nahi hai."
    got = bleeding(text, "bleeding hai aur dard", "bleeding hai aur dard")(score)
    assert cuts(got) == ["cut words change the meaning: zyada, kam"]


def test_with_a_list_of_spans_only_the_one_the_value_holds_counts(score) -> None:
    text = "Raat ko bhi pilati hai. Kam doodh pilati hai, naal sookhi nahi hai."
    lab = one_label(text, feeding={"sentence": "Raat ko bhi pilati hai.",
                                   "span": ["Raat ko bhi pilati hai", "doodh pilati hai"]})
    got = score(lab, result(filled("feeding", "doodh pilati hai")))
    assert cuts(got) == ["cut words change the meaning: kam"]


def test_the_comma_rule_does_not_apply_without_a_span(score) -> None:
    got = score(label({"feeding": {"sentence": FEEDING}}), result(filled("feeding", "Doodh pee raha hai")))
    assert cuts(got) == ["cut words change the meaning: nahi"]


# --- P3E: several danger signs must all be in the box, or the verdict is "partial" ---

SIGNS = ["Saans tez chal rahi hai", "doodh nahi pee raha hai", "sust sa hai"]
SIGN_TEXT = "Baccha doodh nahi pee raha hai. Saans tez chal rahi hai. Baccha sust sa hai."


def signs_label(span=SIGNS) -> Label:
    expected = {"sentence": "Saans tez chal rahi hai.", "span": span, "polarity": "present"}
    return one_label(SIGN_TEXT, baby_danger_signs=expected)


def danger(value, *, polarity="present", **extra):
    return result(filled("baby_danger_signs", value, polarity=polarity, **extra))


def test_all_the_signs_make_it_correct(score) -> None:
    got = score(signs_label(), danger(SIGN_TEXT))
    assert (got.lines[0].verdict, got.fields[0].correct) == ("correct", True)


@pytest.mark.parametrize("warnings", [[], ["polarity_present_with_negation"]])
@pytest.mark.parametrize(
    ("value", "held"),
    [("Baccha doodh nahi pee raha hai.", 1), ("Baccha doodh nahi pee raha hai. Saans tez chal rahi hai.", 2)],
)
def test_some_of_the_signs_are_partial_and_never_correct(score, value, held, warnings) -> None:
    got = score(signs_label(), danger(value, warnings=warnings))
    (only,) = got.lines
    assert only.verdict == "partial" and not got.fields[0].correct
    (reason,) = only.reasons
    assert f"holds {held} of 3 labeled signs" in reason and "sust sa hai" in reason
    assert totals([got])["fields"]["correct"] == 0
    # Its own row: not counted as silent wrong, and a warning on it is not a false flag.
    assert got.silent_wrong == got.silent_missed == got.false_flags == []


def test_none_of_the_signs_is_wrong_not_partial(score) -> None:
    got = score(signs_label(["Saans tez chal rahi hai", "sust sa hai"]), danger("Baccha doodh nahi pee raha hai."))
    assert got.lines[0].verdict == "silent wrong" and names(got.silent_wrong) == ["baby_danger_signs"]


def test_a_partial_answer_with_another_error_is_wrong(score) -> None:
    got = score(signs_label(), danger("Saans tez chal rahi hai.", polarity="absent"))
    assert got.lines[0].verdict == "silent wrong"
    assert any("answer absent" in r for r in got.lines[0].reasons)
    assert names(got.silent_wrong) == ["baby_danger_signs"]


def test_one_sign_in_a_list_cannot_be_partial(score) -> None:
    got = score(signs_label(["sust sa hai"]), danger("Baccha sust sa hai."))
    assert got.lines[0].verdict == "correct"


def test_only_the_danger_sign_field_needs_every_span(score) -> None:
    lab = one_label(SIGN_TEXT, feeding={"sentence": "Saans tez chal rahi hai.", "span": SIGNS})
    got = score(lab, result(filled("feeding", "Baccha sust sa hai.")))
    assert got.lines[0].verdict == "correct"


def test_the_totals_table_counts_partial_in_its_own_rows(score) -> None:
    flagged = score(signs_label(), danger("Saans tez chal rahi hai.", warnings=["not_snapped"]))
    silent = score(signs_label(), danger("Saans tez chal rahi hai."))
    run = {
        "totals": totals([flagged, silent]), "failed": [], "calls": summarize_calls([]),
        "lines": [asdict(x) for s in (flagged, silent) for x in s.lines],
    }
    rows = dict(total_rows(run))
    assert rows["Partial (some labeled danger signs left out)"] == "2"
    assert rows["... of those, with no flag"] == "1"
    assert rows["Fields correct (metric 2)"] == "0/2 (0.0%)"
    assert rows["Lines with verdict 'correct'"] == "0"
    assert [x["verdict"] for x in sorted_lines(run["lines"])] == ["partial", "partial"]
