"""Follow-up routes (next visit, referral). Empty stub: endpoints are added in the build phase."""

from fastapi import APIRouter, Depends

from app.routers.deps import current_asha

# No routes yet. Any added here needs a session, and must check who owns the household.
router = APIRouter(prefix="/api/followups", tags=["followups"], dependencies=[Depends(current_asha)])
