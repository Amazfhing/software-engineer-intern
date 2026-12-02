"""Tests for review state machine."""
import pytest
from app.models import CaseStatus
from app.state_machine import can_transition, next_status


def test_stage1_approve_from_ocr_done():
    """Stage 1 approval from ocr_done is valid."""
    allowed, error = can_transition(CaseStatus.OCR_DONE, 1, "approve")
    assert allowed is True
    assert error == ""


def test_stage1_reject_from_ocr_done():
    """Stage 1 rejection from ocr_done is valid."""
    allowed, error = can_transition(CaseStatus.OCR_DONE, 1, "reject")
    assert allowed is True
    assert error == ""


def test_stage2_approve_from_stage1_approved():
    """Stage 2 approval from stage1_approved is valid."""
    allowed, error = can_transition(CaseStatus.STAGE1_APPROVED, 2, "approve")
    assert allowed is True
    assert error == ""


def test_stage2_before_stage1_approval():
    """Stage 2 review before stage 1 approval is invalid (HTTP 409)."""
    allowed, error = can_transition(CaseStatus.OCR_DONE, 2, "approve")
    assert allowed is False
    assert "Stage 1 approval required" in error


def test_review_ocr_failed_case():
    """Review of OCR failed case is invalid (HTTP 409)."""
    allowed, error = can_transition(CaseStatus.OCR_FAILED, 1, "approve")
    assert allowed is False
    assert "Cannot review OCR failed case" in error

    allowed, error = can_transition(CaseStatus.OCR_FAILED, 2, "approve")
    assert allowed is False
    assert "Cannot review OCR failed case" in error


def test_repeat_stage1_approval():
    """Repeating stage 1 approval is invalid (HTTP 409)."""
    allowed, error = can_transition(CaseStatus.STAGE1_APPROVED, 1, "approve")
    assert allowed is False
    assert "already approved at stage 1" in error


def test_stage1_review_before_ocr():
    """Stage 1 review before OCR completion is invalid."""
    allowed, error = can_transition(CaseStatus.PENDING, 1, "approve")
    assert allowed is False
    assert "OCR processing not complete" in error


def test_review_rejected_case():
    """Review of rejected case is invalid (HTTP 409)."""
    allowed, error = can_transition(CaseStatus.STAGE1_REJECTED, 2, "approve")
    assert allowed is False
    assert "Cannot review rejected case" in error


def test_next_status_calculation():
    """Next status calculated correctly."""
    assert next_status(1, "approve") == CaseStatus.STAGE1_APPROVED
    assert next_status(1, "reject") == CaseStatus.STAGE1_REJECTED
    assert next_status(2, "approve") == CaseStatus.STAGE2_APPROVED
    assert next_status(2, "reject") == CaseStatus.STAGE1_REJECTED


def test_stage2_from_pending():
    """Stage 2 review from pending is invalid."""
    allowed, error = can_transition(CaseStatus.PENDING, 2, "approve")
    assert allowed is False
    assert "OCR processing and stage 1 approval required" in error
