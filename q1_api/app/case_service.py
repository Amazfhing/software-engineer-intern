"""Case review and management."""
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from fastapi import HTTPException

from app.models import CaseStatus, CaseResponse
from app.state_machine import can_transition, next_status


async def get_case(case_id: str, db: AsyncIOMotorDatabase) -> dict | None:
    """Get case by ID."""
    case = await db.cases.find_one({"_id": ObjectId(case_id)})
    if case:
        case["_id"] = str(case["_id"])
    return case


async def review_case(
    case_id: str,
    stage: int,
    decision: str,
    db: AsyncIOMotorDatabase,
) -> CaseResponse:
    """
    Review case and transition status.

    Raises HTTPException 404 if case not found.
    Raises HTTPException 409 if transition invalid.
    """
    # Get case
    case = await db.cases.find_one({"_id": ObjectId(case_id)})
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")

    current_status = CaseStatus(case["status"])

    # Check transition
    allowed, error_reason = can_transition(current_status, stage, decision)
    if not allowed:
        raise HTTPException(status_code=409, detail=error_reason)

    # Update status
    new_status = next_status(stage, decision)
    await db.cases.update_one(
        {"_id": ObjectId(case_id)},
        {"$set": {"status": new_status.value}}
    )

    # Return updated case
    case["status"] = new_status.value
    case["_id"] = str(case["_id"])

    return CaseResponse(**case)
