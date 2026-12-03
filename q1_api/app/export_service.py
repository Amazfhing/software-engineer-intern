import csv
import io
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from app.models import CaseStatus
from app.onboarding_client import OnboardingClient, OnboardingError, generate_idempotency_key


async def create_export(batch_id: str, db: AsyncIOMotorDatabase) -> tuple[str, bytes, list[str]]:
    cursor = db.cases.find({
        "batch_id": batch_id,
        "status": CaseStatus.STAGE2_APPROVED.value,
    })
    cases = await cursor.to_list(length=None)

    if not cases:
        return None, None, []

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "case_ref",
        "applicant_name",
        "id_number",
        "dob",
        "issue_date",
        "image_ref",
    ])

    case_ids = []
    for case in cases:
        ocr_data = case.get("ocr_data", {})

        writer.writerow([
            case["case_ref"],
            ocr_data.get("full_name", case["applicant_name"]),
            ocr_data.get("id_number", case["id_number"]),
            ocr_data.get("dob", case["dob"]),
            ocr_data.get("issue_date", case["issue_date"]),
            case["image_ref"],
        ])

        case_ids.append(str(case["_id"]))

    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"EXPORT_{batch_id[:8]}_{timestamp}.csv"

    csv_bytes = output.getvalue().encode("utf-8")

    return filename, csv_bytes, case_ids


async def deliver_export(
    batch_id: str,
    filename: str,
    csv_data: bytes,
    case_ids: list[str],
    onboarding_client: OnboardingClient,
    db: AsyncIOMotorDatabase,
) -> dict:
    export_id = f"{batch_id}_{filename}"
    idempotency_key = generate_idempotency_key(export_id)
    max_retries = 3
    last_error = None

    for attempt in range(max_retries):
        try:
            receipt = await onboarding_client.ingest_export(
                csv_data,
                idempotency_key,
                filename,
            )

            export_doc = {
                "batch_id": batch_id,
                "filename": filename,
                "idempotency_key": idempotency_key,
                "delivery_id": receipt["delivery_id"],
                "sha256": receipt["sha256"],
                "ingested_at": receipt["ingested_at"],
                "attempts": receipt.get("attempts", 1),
                "deduplicated": receipt.get("deduplicated", False),
            }

            await db.exports.insert_one(export_doc)

            await db.cases.update_many(
                {"_id": {"$in": [ObjectId(cid) for cid in case_ids]}},
                {"$set": {"status": CaseStatus.EXPORTED.value}}
            )

            return receipt

        except OnboardingError as e:
            last_error = e
            if "500" in str(e) or "timeout" in str(e).lower():
                if attempt < max_retries - 1:
                    continue
            raise

    raise OnboardingError(f"Delivery failed after {max_retries} attempts: {last_error}")
