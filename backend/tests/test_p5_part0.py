import pytest

from app.services.extraction import extract
from app.services.rules import load_rules


@pytest.fixture
def one(fake_client):
    def _one(key, quote, recap, rules):
        result = extract(recap, 14, fake_client({key: (quote, None)}), rules)
        return next(f for f in result.fields if f.id == key)

    return _one


@pytest.mark.parametrize(
    ("quote", "recap"),
    [("laali hai", "Naal par laali hai. Ok."), ("लाली है", "नाल पर लाली है। ठीक।")],
    ids=["roman", "devanagari"],
)
def test_par_meaning_on_does_not_cut(one, quote, recap) -> None:
    # A check of the real clause_breaks list, not of any medical content.
    field = one("cord", quote, recap, load_rules())
    assert field.value == recap.split(" Ok")[0].split(" ठीक")[0]


def test_sentence_text_keeps_the_words_cut_from_the_value(one, rules) -> None:
    field = one("cord", "doodh pee raha hai", "Pehla. doodh pee raha hai, par achhe se nahi. Ok.", rules)
    assert field.value == field.display_text == "doodh pee raha hai"
    assert field.sentence_text == "doodh pee raha hai, par achhe se nahi."


def test_sentence_text_for_a_number_field(one, rules) -> None:
    field = one("baby_weight", "vajan 3.2", "Sab dekha, vajan 3.2 hai, theek. Ok.", rules)
    assert (field.value, field.display_text) == ("3.2", "vajan 3.2 hai")
    assert field.sentence_text == "Sab dekha, vajan 3.2 hai, theek."


def test_sentence_text_across_sentences_and_in_two_places(one, rules) -> None:
    crossing = one("cord", "sookhi. Aankhen", "A b. Naal sookhi. Aankhen saaf. C d.", rules)
    assert crossing.sentence_text == "Naal sookhi. Aankhen saaf."
    twice = one("cord", "naal sookhi", "Kal naal sookhi thi, ok. Aaj naal sookhi hai, ok.", rules)
    assert twice.sentence_text == "Kal naal sookhi thi, ok. Aaj naal sookhi hai, ok."


def test_sentence_text_is_the_clause_when_sentences_are_unknown(one, rules) -> None:
    recap = "aaj ghar gayi thi " * 10 + "naal sookhi hai"
    field = one("cord", "naal sookhi", recap, rules)
    assert field.sentence_text == field.display_text == "naal sookhi"


def test_cleared_and_empty_fields_have_no_sentence_text(one, rules) -> None:
    assert one("cord", "never said this", "Naal sookhi. Ok.", rules).sentence_text is None
    assert one("cord", None, "Naal sookhi. Ok.", rules).sentence_text is None
