"""Case endpoints."""
from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database import get_db
from app.models import CaseResponse, ReviewRequest
from app.case_service import review_case

router = APIRouter(prefix="/api/cases", tags=["cases"])


@router.post("/{case_id}/review", response_model=CaseResponse)
async def review(
    case_id: str,
    request: ReviewRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Review case at stage 1 or 2."""
    result = await review_case(case_id, request.stage, request.decision, db)
    return result
