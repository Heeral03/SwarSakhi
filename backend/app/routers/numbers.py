"""Reads numbers from text the ASHA dictates as a fix. Plain code, no LLM."""

from fastapi import APIRouter

from app.schemas import ParsedNumbers, ParseNumberRequest
from app.services.numbers import distinct_numbers, read_numbers

router = APIRouter(prefix="/api/numbers", tags=["numbers"])


@router.post("/parse", response_model=ParsedNumbers)
def parse_numbers(request: ParseNumberRequest) -> ParsedNumbers:
    return ParsedNumbers(numbers=distinct_numbers(read_numbers(request.text)))
