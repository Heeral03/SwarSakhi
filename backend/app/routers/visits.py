"""Visit routes. Extraction is stateless; saving a visit comes later."""

import logging
import math

from fastapi import APIRouter, Depends, HTTPException

from app.schemas import ExtractionResult, ExtractRequest
from app.services.extraction import extract
from app.services.llm_client import ExtractionClient, ExtractionError, RateLimited, get_llm_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/visits", tags=["visits"])


# A plain `def`: the client blocks while it waits, so FastAPI runs this in a worker thread.
@router.post("/extract", response_model=ExtractionResult)
def extract_visit(
    request: ExtractRequest, client: ExtractionClient = Depends(get_llm_client)
) -> ExtractionResult:
    try:
        return extract(request.recap_text, request.visit_day, client)
    except RateLimited as exc:
        wait = max(1, math.ceil(exc.wait_seconds))
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit reached. Please wait {wait} seconds.",
            headers={"Retry-After": str(wait)},
        ) from None
    except ExtractionError as exc:
        logger.error("extraction failed: %s", exc)  # these messages hold no recap text
        raise HTTPException(
            status_code=502, detail="Could not read the recap. Please try again."
        ) from None
