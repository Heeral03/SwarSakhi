"""Code verifier: checks each quote is in the recap. Nothing is invented. Stub.

Plan (build phase): normalise both texts (case, whitespace, punctuation), try an exact
substring match, then fall back to rapidfuzz partial_ratio with a threshold of 90.
Any field whose quote is not found is cleared (value and quote set to None).
"""

from app.schemas import HBNCExtraction, VerifiedExtraction


def verify(extraction: HBNCExtraction, raw_text: str) -> VerifiedExtraction:
    """Keep only fields whose quote appears in `raw_text`. Clear the rest.

    Args:
        extraction: Raw LLM output.
        raw_text: The ASHA's recap, exactly as dictated.

    Returns:
        The same keys, each a VerifiedField with `verified` set.
    """
    raise NotImplementedError("implement in build phase")
