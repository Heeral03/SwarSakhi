import pytest

from app.services.sentences import count_boundaries, split_sentences
from app.services.verifier import normalize, tokenize_recap


def texts(recap: str) -> list[str]:
    return [recap[start:end].strip() for start, end in split_sentences(recap)]


@pytest.mark.parametrize(
    ("recap", "expected"),
    [
        ("Naal sookhi hai. Doodh pee raha hai.", ["Naal sookhi hai.", "Doodh pee raha hai."]),
        ("bukhar hai? nahi! theek", ["bukhar hai?", "nahi!", "theek"]),
        ("naal sookhi\ndoodh theek", ["naal sookhi", "doodh theek"]),
        ("नाल सूखी है। बुखार नहीं है।", ["नाल सूखी है।", "बुखार नहीं है।"]),
        ("vajan 2.8 kilo, temp 98.6 hai. theek", ["vajan 2.8 kilo, temp 98.6 hai.", "theek"]),
        ("वजन २.८ किलो है। ठीक", ["वजन २.८ किलो है।", "ठीक"]),
        ("temp 98.6. theek", ["temp 98.6.", "theek"]),
        ("ruko... \n\n  theek", ["ruko...", "theek"]),
        ("...", []),
        ("", []),
    ],
)
def test_split_sentences(recap, expected) -> None:
    assert texts(recap) == expected


@pytest.mark.parametrize(
    ("recap", "count"),
    [("no punctuation here", 0), ("one. two", 1), ("one. two.", 2), ("one...\n\ntwo", 1), ("2.8 and 98.6", 0)],
)
def test_count_boundaries(recap, count) -> None:
    assert count_boundaries(recap) == count


@pytest.mark.parametrize(
    "recap",
    ["Naal sookhi. 2.8 nahi 3.2? हाँ। ९८.६\nok!!", "a.b 9..8 .5 7. Dr.x", "ﬁne １２．５ hai…ok"],
)
def test_sentence_tokens_equal_the_whole_recap_tokens(recap) -> None:
    assert tokenize_recap(recap).tokens == normalize(recap).split()
