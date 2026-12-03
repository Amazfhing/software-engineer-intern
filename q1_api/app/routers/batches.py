from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.database import get_db
from app.models import BatchResponse, CaseListResponse, CaseResponse
from app.batch_service import import_batch, get_batch, get_batch_cases
from app.onboarding_client import OnboardingError
from app.export_service import create_export, deliver_export

router = APIRouter(prefix="/api/batches", tags=["batches"])


@router.post("", response_model=BatchResponse)
async def create_batch(
    file: UploadFile = File(...),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    content = await file.read()
    csv_content = content.decode("utf-8")

    result = await import_batch(csv_content, db)
    return result


@router.get("/{batch_id}", response_model=BatchResponse)
async def get_batch_details(
    batch_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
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


@router.post("/{batch_id}/process")
async def process_batch(
    batch_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    batch = await get_batch(batch_id, db)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    from app.main import get_background_processor

    processor = get_background_processor()

    existing_task = processor.get_task(batch_id)
    if existing_task and not existing_task.done():
        return {
            "batch_id": batch_id,
            "status": "processing",
            "message": "Batch is already being processed"
        }

    processor.start_batch_processing(batch_id)

    return {
        "batch_id": batch_id,
        "status": "processing",
        "message": "OCR processing started"
    }


@router.post("/{batch_id}/export")
async def export_batch(
    batch_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    batch = await get_batch(batch_id, db)
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")

    filename, csv_data, case_ids = await create_export(batch_id, db)

    if not filename:
        return {
            "batch_id": batch_id,
            "exported": 0,
            "message": "No cases ready for export"
        }

    from app.main import get_onboarding_client

    onboarding_client = get_onboarding_client()

    try:
        receipt = await deliver_export(
            batch_id,
            filename,
            csv_data,
            case_ids,
            onboarding_client,
            db,
        )

        return {
            "batch_id": batch_id,
            "exported": len(case_ids),
            "filename": filename,
            "delivery_id": receipt["delivery_id"],
            "sha256": receipt["sha256"],
            "deduplicated": receipt.get("deduplicated", False),
        }

    except OnboardingError as e:
        raise HTTPException(status_code=500, detail=f"Delivery failed: {str(e)}")
