"""The form's fields for the review screen: order, labels and which are required. Read-only."""

from fastapi import APIRouter, Depends

from app.routers.deps import current_asha
from app.schemas import FormField
from app.services.rules import Rules, field_specs, load_rules

router = APIRouter(prefix="/api/form", tags=["form"], dependencies=[Depends(current_asha)])


def get_rules() -> Rules:
    return load_rules()


def form_fields(rules: Rules, visit_day: int) -> list[FormField]:
    """Fields in government-form order (`copy_blocks`). A field in no block goes last."""
    specs = {spec.id: spec for spec in field_specs(rules)}
    in_blocks = [key for block in rules.get("copy_blocks") or [] for key in block["fields"]]
    order = [key for key in dict.fromkeys([*in_blocks, *specs]) if key in specs]

    required = set(rules.get("required_fields") or [])
    by_day = rules.get("required_by_visit_day") or {}
    required |= {key for key, days in by_day.items() if visit_day in days}

    yes_no = set(rules["polarity_fields"])
    return [
        FormField(
            id=key,
            label=specs[key].label,
            label_hi=specs[key].label_hi,
            kind=specs[key].kind,
            required=key in required,
            unit=specs[key].unit,
            yes_no=key in yes_no,
        )
        for key in order
    ]


@router.get("", response_model=list[FormField])
def read_form(visit_day: int, rules: Rules = Depends(get_rules)) -> list[FormField]:
    return form_fields(rules, visit_day)
