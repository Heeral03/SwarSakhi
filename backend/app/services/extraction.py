"""LLM extraction: one call turns the ASHA's recap into an HBNCExtraction. Stub."""

from app.schemas import HBNCExtraction


def extract_hbnc(raw_text: str, visit_day: int) -> HBNCExtraction:
    """Ask the LLM to fill the HBNC form from `raw_text`.

    Every value needs a quote copied from `raw_text`. Missing values come back as null.
    The AI never decides dates.

    Args:
        raw_text: The dictated recap, as typed by Wispr Flow.
        visit_day: The HBNC visit day (for example 3 or 7). Used only for the prompt.

    Returns:
        The unverified extraction. Pass it through verifier.verify_extraction before use.
    """
    raise NotImplementedError("implement in build phase")
