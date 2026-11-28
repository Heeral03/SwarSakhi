"""Comparing names. Nothing here changes what is stored."""

import unicodedata


def same_name(name: str) -> str:
    """For finding the same name twice. Dictation may add a full stop."""
    folded = " ".join(unicodedata.normalize("NFC", name).casefold().split())
    return folded.rstrip(" .।!,?")
