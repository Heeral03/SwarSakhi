"""Gap rules: flag required fields that are missing. Only flags, never fills. Stub."""

from app.schemas import Gap, VerifiedExtraction


def find_gaps(verified: VerifiedExtraction, visit_day: int) -> list[Gap]:
    """Return a Gap for each required field that is empty or unverified.

    Required fields come from rules/hbnc.yaml (`required_fields`, plus
    `required_by_visit_day` for the given visit_day).

    Args:
        verified: Output of verifier.verify_extraction.
        visit_day: The HBNC visit day, used to pick the extra required fields.

    Returns:
        One Gap per flagged field. An empty list means nothing is flagged.
    """
    raise NotImplementedError("implement in build phase")
