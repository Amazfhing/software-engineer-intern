import asyncio
from typing import Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

from app.ocr_client import OCRClient, OCRError
from app.models import CaseStatus


class BackgroundProcessor:

    def __init__(self, ocr_client: OCRClient, db: AsyncIOMotorDatabase):
        self.ocr_client = ocr_client
        self.db = db
        self._tasks = {}

    def start_batch_processing(self, batch_id: str) -> asyncio.Task:
        task = asyncio.create_task(self._process_batch(batch_id))
        self._tasks[batch_id] = task
        return task
    async def _process_batch(self, batch_id: str):
        cursor = self.db.cases.find({
            "batch_id": batch_id,
            "status": CaseStatus.PENDING.value,
        })

        cases = await cursor.to_list(length=None)

        tasks = [self._process_case(case) for case in cases]
        await asyncio.gather(*tasks, return_exceptions=True)

        self._tasks.pop(batch_id, None)

    async def _process_case(self, case: dict):
        case_id = str(case["_id"])
        image_ref = case["image_ref"]

        try:
            result = await self.ocr_client.parse_identity(case_id, image_ref)

            await self.db.cases.update_one(
                {"_id": ObjectId(case_id)},
                {
                    "$set": {
                        "status": CaseStatus.OCR_DONE.value,
                        "ocr_data": {
                            "id_number": result["id_number"],
                            "full_name": result["full_name"],
                            "dob": result["dob"],
                            "issue_date": result["issue_date"],
                            "confidence": result.get("confidence", 0.0),
                        },
                    }
                }
            )

        except OCRError as e:
            await self.db.cases.update_one(
                {"_id": ObjectId(case_id)},
                {
                    "$set": {
                        "status": CaseStatus.OCR_FAILED.value,
                        "ocr_error": e.message,
                    }
                }
            )

        except Exception as e:
            await self.db.cases.update_one(
                {"_id": ObjectId(case_id)},
                {
                    "$set": {
                        "status": CaseStatus.OCR_FAILED.value,
                        "ocr_error": f"Unexpected error: {str(e)}",
                    }
                }
            )

    def get_task(self, batch_id: str) -> Optional[asyncio.Task]:
        return self._tasks.get(batch_id)
