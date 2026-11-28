"""Why was a model quote not found in the recap? Diagnosis only: matching is not changed.

Categories:
  "chandrabindu or nukta": it matches if ँ is read as ं and/or the nukta ़ is ignored.
  "script": a word in another script was left out, or written in a different script.
  "other": anything else.
"""

import unicodedata

from app.services.verifier import normalize

_CHANDRABINDU, _ANUSVARA, _NUKTA = "\u0901", "\u0902", "\u093c"


def _fold(text: str, *, bindu: bool, nukta: bool) -> list[str]:
    folded = normalize(text)  # NFKC splits letters like ज़ into letter + nukta
    if bindu:
        folded = folded.replace(_CHANDRABINDU, _ANUSVARA)
    if nukta:
        folded = folded.replace(_NUKTA, "")
    return folded.split()


def _contains(words: list[str], part: list[str]) -> bool:
    return bool(part) and any(words[i : i + len(part)] == part for i in range(len(words) - len(part) + 1))


def _scripts(word: str) -> set[str]:
    """For example {"LATIN"} or {"ARABIC"}. Digits have no script."""
    return {unicodedata.name(char, "?").split()[0] for char in word if unicodedata.category(char)[0] == "L"}


def explain_missing_quote(quote: str, recap_text: str) -> tuple[str, str]:
    """(category, detail) for a quote the verifier could not find."""
    plain_quote, plain_recap = normalize(quote).split(), normalize(recap_text).split()

    for bindu, nukta, what in (
        (True, False, "ँ/ं"),
        (False, True, "nukta"),
        (True, True, "ँ/ं and nukta"),
    ):
        if _contains(_fold(recap_text, bindu=bindu, nukta=nukta), _fold(quote, bindu=bindu, nukta=nukta)):
            return "chandrabindu or nukta", f"matches when {what} is ignored"

    quote_scripts = set().union(*map(_scripts, plain_quote)) if plain_quote else set()
    # 1. The recap has a word in a script the quote never uses, and the quote skips it.
    foreign = [w for w in plain_recap if _scripts(w) and not _scripts(w) & quote_scripts]
    if foreign and _contains([w for w in plain_recap if w not in foreign], plain_quote):
        return "script", f"matches when this other-script word is left out of the recap: {', '.join(foreign)}"

    # 2. Same number of words, and every difference is a change of script.
    size = len(plain_quote)
    windows = [plain_recap[i : i + size] for i in range(len(plain_recap) - size + 1)]
    best = max(windows, key=lambda w: sum(a == b for a, b in zip(w, plain_quote)), default=None)
    if best is not None:
        changed = [(a, b) for a, b in zip(best, plain_quote) if a != b]
        same = size - len(changed)
        if changed and same * 2 >= size and all(
            _scripts(a) and _scripts(b) and not _scripts(a) & _scripts(b) for a, b in changed
        ):
            pairs = ", ".join(f"recap '{a}' quoted as '{b}'" for a, b in changed)
            return "script", pairs
        if same:
            return "other", f"closest words in the recap: {' '.join(best)}"
    return "other", "no similar run of words in the recap"
