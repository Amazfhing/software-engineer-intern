"""Batch import and management."""
import csv
from io import StringIO
from typing import List
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from app.models import BatchResponse, RejectedRow, CaseStatus
from app.validation import validate_csv_row


async def import_batch(csv_content: str, db: AsyncIOMotorDatabase) -> BatchResponse:
    """
    Import CSV batch and validate rows.

    Returns batch details with accepted/rejected counts.
    """
    reader = csv.DictReader(StringIO(csv_content))

    valid_cases = []
    rejected_rows: List[RejectedRow] = []
    seen_case_refs = set()

    for row_num, row in enumerate(reader, start=2):  # Start at 2 (header is row 1)
        # Check for duplicate case_ref
        case_ref = row.get("case_ref", "")
        if case_ref in seen_case_refs:
            rejected_rows.append(RejectedRow(
                row=row_num,
                reason=f"Duplicate case_ref: {case_ref}"
            ))
            continue

        # Validate row
        parsed, error = validate_csv_row(row, row_num)

        if error:
            rejected_rows.append(RejectedRow(row=row_num, reason=error))
        else:
            seen_case_refs.add(case_ref)
            valid_cases.append(parsed)

    # Create batch document
    batch_doc = {
        "accepted": len(valid_cases),
        "rejected": len(rejected_rows),
        "rejected_rows": [r.model_dump() for r in rejected_rows],
    }

    batch_result = await db.batches.insert_one(batch_doc)
    batch_id = str(batch_result.inserted_id)

    # Insert valid cases
    if valid_cases:
        case_docs = [
            {
                **case,
                "batch_id": batch_id,
                "status": CaseStatus.PENDING.value,
            }
            for case in valid_cases
        ]
        await db.cases.insert_many(case_docs)

    # Return response
    return BatchResponse(
        _id=batch_id,
        accepted=len(valid_cases),
        rejected=len(rejected_rows),
        rejected_rows=rejected_rows,
        status_counts={CaseStatus.PENDING.value: len(valid_cases)},
    )


async def get_batch(batch_id: str, db: AsyncIOMotorDatabase) -> dict:
    """Get batch with status counts."""
    # Get batch document
    batch = await db.batches.find_one({"_id": ObjectId(batch_id)})
    if not batch:
        return None

    # Count cases by status
    pipeline = [
        {"$match": {"batch_id": batch_id}},
        {"$group": {"_id": "$status", "count": {"$sum": 1}}},
    ]

    status_counts = {}
    async for result in db.cases.aggregate(pipeline):
        status_counts[result["_id"]] = result["count"]

    return {
        **batch,
        "_id": batch_id,
        "status_counts": status_counts,
    }


async def get_batch_cases(
    batch_id: str,
    status: str | None,
    page: int,
    page_size: int,
    db: AsyncIOMotorDatabase,
) -> tuple[List[dict], int]:
    """
    Get paginated cases for a batch.

    Returns (cases, total_count).
    """
    query = {"batch_id": batch_id}
    if status:
        query["status"] = status

    total = await db.cases.count_documents(query)

    skip = (page - 1) * page_size
    cursor = db.cases.find(query).skip(skip).limit(page_size)

    cases = []
    async for case in cursor:
        case["_id"] = str(case["_id"])
        cases.append(case)

    return cases, total
