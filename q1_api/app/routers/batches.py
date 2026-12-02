"""Batch endpoints."""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database import get_db
from app.models import BatchResponse, CaseListResponse, CaseResponse
from app.batch_service import import_batch, get_batch, get_batch_cases

router = APIRouter(prefix="/api/batches", tags=["batches"])


@router.post("", response_model=BatchResponse)
async def create_batch(
    file: UploadFile = File(...),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Import CSV batch."""
    content = await file.read()
    csv_content = content.decode("utf-8")

    result = await import_batch(csv_content, db)
    return result


@router.get("/{batch_id}", response_model=BatchResponse)
async def get_batch_details(
    batch_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Get batch details with status counts."""
    batch = await get_batch(batch_id, db)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    return BatchResponse(**batch)


@router.get("/{batch_id}/cases", response_model=CaseListResponse)
async def list_batch_cases(
    batch_id: str,
    status: str | None = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """List cases in batch with filtering and pagination."""
    if page < 1:
        raise HTTPException(status_code=400, detail="Page must be >= 1")
    if page_size < 1 or page_size > 100:
        raise HTTPException(status_code=400, detail="Page size must be 1-100")

    cases, total = await get_batch_cases(batch_id, status, page, page_size, db)

    return CaseListResponse(
        cases=[CaseResponse(**c) for c in cases],
        total=total,
        page=page,
        page_size=page_size,
    )
