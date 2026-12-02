from app.models import CaseStatus


def can_transition(current_status: CaseStatus, stage: int, decision: str) -> tuple[bool, str]:
    if stage == 1:
        if decision == "approve":
            if current_status == CaseStatus.OCR_DONE:
                return True, ""
            if current_status == CaseStatus.STAGE1_APPROVED:
                return False, "Case already approved at stage 1"
            if current_status == CaseStatus.OCR_FAILED:
                return False, "Cannot review OCR failed case"
            if current_status == CaseStatus.STAGE1_REJECTED:
                return False, "Case already rejected at stage 1"
            if current_status == CaseStatus.PENDING:
                return False, "OCR processing not complete"
            return False, f"Invalid state for stage 1 approval: {current_status}"

        elif decision == "reject":
            if current_status == CaseStatus.OCR_DONE:
                return True, ""
            if current_status == CaseStatus.STAGE1_REJECTED:
                return False, "Case already rejected at stage 1"
            if current_status == CaseStatus.STAGE1_APPROVED:
                return False, "Case already approved at stage 1"
            if current_status == CaseStatus.OCR_FAILED:
                return False, "Cannot review OCR failed case"
            if current_status == CaseStatus.PENDING:
                return False, "OCR processing not complete"
            return False, f"Invalid state for stage 1 rejection: {current_status}"

    elif stage == 2:
        if decision == "approve":
            if current_status == CaseStatus.STAGE1_APPROVED:
                return True, ""
            if current_status == CaseStatus.STAGE2_APPROVED:
                return False, "Case already approved at stage 2"
            if current_status == CaseStatus.OCR_DONE:
                return False, "Stage 1 approval required before stage 2 review"
            if current_status == CaseStatus.PENDING:
                return False, "OCR processing and stage 1 approval required"
            if current_status == CaseStatus.STAGE1_REJECTED:
                return False, "Cannot review rejected case"
            if current_status == CaseStatus.OCR_FAILED:
                return False, "Cannot review OCR failed case"
            return False, f"Invalid state for stage 2 approval: {current_status}"

        elif decision == "reject":
            if current_status == CaseStatus.STAGE1_APPROVED:
                return True, ""
            if current_status == CaseStatus.OCR_DONE:
                return False, "Stage 1 approval required before stage 2 review"
            if current_status == CaseStatus.PENDING:
                return False, "OCR processing and stage 1 approval required"
            if current_status == CaseStatus.STAGE1_REJECTED:
                return False, "Cannot review rejected case"
            if current_status == CaseStatus.OCR_FAILED:
                return False, "Cannot review OCR failed case"
            return False, f"Invalid state for stage 2 rejection: {current_status}"

    return False, f"Invalid stage: {stage}"


def next_status(stage: int, decision: str) -> CaseStatus:
    if stage == 1:
        return CaseStatus.STAGE1_APPROVED if decision == "approve" else CaseStatus.STAGE1_REJECTED
    elif stage == 2:
        return CaseStatus.STAGE2_APPROVED if decision == "approve" else CaseStatus.STAGE1_REJECTED
    raise ValueError(f"Invalid stage: {stage}")
