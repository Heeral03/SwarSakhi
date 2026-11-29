"""P13 part E: tidying text for print, in code only. Never a change of words."""

import pytest

from app.services.cleanup import clean_text


@pytest.mark.parametrize("typed, printed", [
    ("  घर पर सब ठीक  ", "घर पर सब ठीक"),
    ("घर   पर\t\tसब\n\nठीक", "घर पर सब ठीक"),
    ("- नाल सूखी है", "नाल सूखी है"),
    ("• नाल सूखी है", "नाल सूखी है"),
    ("•नाल सूखी है", "नाल सूखी है"),
    ("* नाल सूखी है", "नाल सूखी है"),
    ("– पहली बात\n- दूसरी बात\n• तीसरी", "पहली बात दूसरी बात तीसरी"),
    ("- • * बात", "बात"),
    ("ठीक है।।", "ठीक है।"),
    ("ठीक है..", "ठीक है."),
    ("ठीक है...", "ठीक है."),
    ("ठीक है। .", "ठीक है।"),
    ("क्या हुआ?!", "क्या हुआ?"),
    ("ठीक है,,", "ठीक है,"),
    ("", ""),
    ("   \n ", ""),
])
def test_it_trims_collapses_and_drops_markers_and_doubled_punctuation(typed, printed) -> None:
    assert clean_text(typed) == printed


@pytest.mark.parametrize("kept", [
    "-5 डिग्री", "2.5 किलो", "तापमान 99.1", "बुखार नहीं है।", "दो-तीन बार", "3 * 2", "..क्या", "Dr. आए थे.",
])
def test_words_numbers_and_inside_punctuation_are_left_alone(kept) -> None:
    assert clean_text(kept) == kept


def test_it_never_adds_reorders_or_translates_a_word() -> None:
    typed = "- bachcha doodh pee raha hai..\n• माँ ठीक है ।"
    words = clean_text(typed).replace(".", " ").replace("।", " ").split()
    assert words == "bachcha doodh pee raha hai माँ ठीक है".split()


def test_cleaning_twice_changes_nothing_more() -> None:
    once = clean_text("  -  • ठीक   है ।। ")
    assert clean_text(once) == once
