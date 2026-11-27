"""Copy blocks for the government form, in form order. Stub."""

from app.schemas import Block, VerifiedExtraction


def build_blocks(verified: VerifiedExtraction) -> list[Block]:
    """Build the copy blocks in the order given by rules/hbnc.yaml (`copy_blocks`).

    Only verified values are written. Empty fields are left out, not invented.

    Args:
        verified: Output of verifier.verify_extraction, after the ASHA has fixed her flags.

    Returns:
        One Block per configured copy block, in order.
    """
    raise NotImplementedError("implement in build phase")
