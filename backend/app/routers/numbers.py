"""Reads numbers from text the ASHA dictates as a fix. Plain code, no LLM."""

from fastapi import APIRouter, Depends, HTTPException

from app.routers.deps import current_asha
from app.schemas import ParsedNumbers, ParseNumberRequest
from app.services.number_checks import number_warnings
from app.services.numbers import distinct_numbers, read_numbers
from app.services.rules import field_specs, load_rules

router = APIRouter(prefix="/api/numbers", tags=["numbers"], dependencies=[Depends(current_asha)])


@router.post("/parse", response_model=ParsedNumbers)
def parse_numbers(request: ParseNumberRequest) -> ParsedNumbers:
    spec = None
    if request.field_id is not None:
        spec = next((s for s in field_specs(load_rules()) if s.id == request.field_id), None)
        if spec is None:
            raise HTTPException(status_code=422, detail="Unknown field.")
    numbers = distinct_numbers(read_numbers(request.text))
    checks = {n: number_warnings(spec, request.text, n) if spec else [] for n in numbers}
    return ParsedNumbers(numbers=numbers, checks=checks)
