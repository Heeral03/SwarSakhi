"""P3 C0: a value copied from a bullet list must not start with the list marker."""

import pytest

from app.services.extraction import extract
from app.services.sentences import split_sentences
from app.services.snapping import strip_list_marker

LIST = "Aaj maine dekha:\n- Naal sookhi hai.\n- Doodh pee raha hai.\n- vajan 3.4 kg hai"


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        ("- Naal sookhi hai.", "Naal sookhi hai."),
        ("• Naal sookhi hai.", "Naal sookhi hai."),
        ("* Naal sookhi hai.", "Naal sookhi hai."),
        ("– Naal sookhi hai.", "Naal sookhi hai."),
        ("   -   Naal sookhi hai.  ", "Naal sookhi hai."),
        ("- - Naal sookhi hai.", "Naal sookhi hai."),
        ("Pehla.\n- Dusra.\n• Teesra.", "Pehla.\nDusra.\nTeesra."),
        ("खाने-पीने का ध्यान", "खाने-पीने का ध्यान"),
        ("- खाने-पीने का ध्यान", "खाने-पीने का ध्यान"),
        ("-2 din se", "-2 din se"),
        ("vajan - 3 kilo", "vajan - 3 kilo"),
        ("5 * 2 baar", "5 * 2 baar"),
        ("-", "-"),
    ],
)
def test_strip_list_marker(text, shown) -> None:
    assert strip_list_marker(text) == shown


def one(fake_client, rules, key, quote, recap):
    result = extract(recap, 14, fake_client({key: quote}), rules)
    return next(f for f in result.fields if f.id == key)


@pytest.mark.parametrize("quote", ["Naal sookhi hai", "- Naal sookhi hai."])
def test_value_display_and_sentence_have_no_marker_but_the_quote_is_untouched(fake_client, rules, quote) -> None:
    field = one(fake_client, rules, "cord", quote, LIST)
    assert (field.value, field.display_text, field.sentence_text) == ("Naal sookhi hai.",) * 3
    assert field.quote == quote
    assert field.status == "verified_exact"


def test_a_quote_over_two_list_lines_loses_both_markers(fake_client, rules) -> None:
    field = one(fake_client, rules, "cord", "sookhi hai. - Doodh", LIST)
    assert field.value == "Naal sookhi hai.\nDoodh pee raha hai."
    assert field.sentence_text == field.value


def test_a_number_field_shows_no_marker(fake_client, rules) -> None:
    field = one(fake_client, rules, "baby_weight", "- vajan 3.4 kg", LIST)
    assert (field.value, field.display_text, field.sentence_text) == ("3.4", "vajan 3.4 kg hai", "vajan 3.4 kg hai")


def test_an_unsplittable_recap_is_stripped_too(fake_client, rules) -> None:
    recap = "- naal sookhi hai " + "aur theek " * 20
    field = one(fake_client, rules, "cord", "- naal sookhi hai", recap)
    assert "not_snapped" in field.warnings
    assert (field.value, field.display_text, field.sentence_text) == ("naal sookhi hai",) * 3
    assert field.quote == "- naal sookhi hai"


def test_the_sentence_count_is_unchanged() -> None:
    assert len(split_sentences(LIST)) == 4
