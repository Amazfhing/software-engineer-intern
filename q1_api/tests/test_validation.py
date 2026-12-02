"""Tests for CSV validation."""
import pytest
from app.validation import validate_csv_row


def test_valid_row():
    """Valid row passes validation."""
    row = {
        "case_ref": "APPL-2026-0001",
        "applicant_name": "Test Applicant",
        "id_number": "TEST-ID-000001",
        "dob": "1990-01-01",
        "issue_date": "2020-01-01",
        "image_ref": "id_scan_0001.jpg",
    }
    parsed, error = validate_csv_row(row, 2)

    assert error is None
    assert parsed is not None
    assert parsed["case_ref"] == "APPL-2026-0001"
    assert parsed["applicant_name"] == "Test Applicant"


def test_invalid_dob_month_out_of_range():
    """Invalid date of birth: month 13."""
    row = {
        "case_ref": "APPL-2026-0005",
        "applicant_name": "Test Applicant 005",
        "id_number": "TEST-ID-000005",
        "dob": "1975-13-12",
        "issue_date": "2025-06-06",
        "image_ref": "id_scan_0005.jpg",
    }
    parsed, error = validate_csv_row(row, 6)

    assert parsed is None
    assert error is not None
    assert "Invalid date of birth: 1975-13-12" in error


def test_invalid_dob_format():
    """Invalid date format: DD/MM/YYYY instead of YYYY-MM-DD."""
    row = {
        "case_ref": "APPL-2026-0018",
        "applicant_name": "Test Applicant 018",
        "id_number": "TEST-ID-000018",
        "dob": "32/01/1980",
        "issue_date": "2020-07-19",
        "image_ref": "id_scan_0018.jpg",
    }
    parsed, error = validate_csv_row(row, 19)

    assert parsed is None
    assert error is not None
    assert "Invalid date of birth: 32/01/1980" in error


def test_missing_applicant_name():
    """Empty applicant name rejected."""
    row = {
        "case_ref": "APPL-2026-0012",
        "applicant_name": "",
        "id_number": "TEST-ID-000012",
        "dob": "1972-01-13",
        "issue_date": "2020-01-13",
        "image_ref": "id_scan_0012.jpg",
    }
    parsed, error = validate_csv_row(row, 13)

    assert parsed is None
    assert error is not None
    assert "Missing applicant name" in error


def test_missing_field():
    """Missing required field rejected."""
    row = {
        "case_ref": "APPL-2026-0001",
        "applicant_name": "Test Applicant",
        "id_number": "TEST-ID-000001",
        # Missing dob
        "issue_date": "2020-01-01",
        "image_ref": "id_scan_0001.jpg",
    }
    parsed, error = validate_csv_row(row, 2)

    assert parsed is None
    assert error is not None
    assert "Missing field: dob" in error
