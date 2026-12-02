from datetime import datetime
from typing import Optional


def validate_csv_row(row: dict, row_num: int) -> tuple[Optional[dict], Optional[str]]:
    required_fields = ["case_ref", "applicant_name", "id_number", "dob", "issue_date", "image_ref"]
    for field in required_fields:
        if field not in row:
            return None, f"Missing field: {field}"

    if not row["applicant_name"] or not row["applicant_name"].strip():
        return None, "Missing applicant name"

    dob = row["dob"]
    if not _is_valid_date(dob):
        return None, f"Invalid date of birth: {dob}"

    issue_date = row["issue_date"]
    if not _is_valid_date(issue_date):
        return None, f"Invalid issue date: {issue_date}"

    parsed = {
        "case_ref": row["case_ref"],
        "applicant_name": row["applicant_name"].strip(),
        "id_number": row["id_number"],
        "dob": dob,
        "issue_date": issue_date,
        "image_ref": row["image_ref"],
    }

    return parsed, None


def _is_valid_date(date_str: str) -> bool:
    try:
        datetime.strptime(date_str, "%Y-%m-%d")
        return True
    except ValueError:
        return False
