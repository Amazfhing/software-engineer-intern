from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field, ConfigDict


class CaseStatus(str, Enum):
    PENDING = "pending"
    OCR_DONE = "ocr_done"
    OCR_FAILED = "ocr_failed"
    STAGE1_APPROVED = "stage1_approved"
    STAGE1_REJECTED = "stage1_rejected"
    STAGE2_APPROVED = "stage2_approved"
    EXPORTED = "exported"


class RejectedRow(BaseModel):
    row: int
    reason: str


class BatchResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id")
    accepted: int
    rejected: int
    rejected_rows: List[RejectedRow]
    status_counts: dict[str, int] = Field(default_factory=dict)


class CaseResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str = Field(..., alias="_id")
    batch_id: str
    case_ref: str
    applicant_name: str
    id_number: str
    dob: str
    issue_date: str
    image_ref: str
    status: CaseStatus


class ReviewRequest(BaseModel):
    stage: int = Field(..., ge=1, le=2)
    decision: str = Field(..., pattern="^(approve|reject)$")


class CaseListResponse(BaseModel):
    cases: List[CaseResponse]
    total: int
    page: int
    page_size: int
