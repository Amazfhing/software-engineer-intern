"""Tests for complete case lifecycle."""
import pytest
import io
from httpx import AsyncClient, ASGITransport
from motor.motor_asyncio import AsyncIOMotorClient

from app.main import app
from app.database import get_database


@pytest.fixture
async def test_db():
    """Create test database."""
    client = AsyncIOMotorClient("mongodb://localhost:27017")
    db = client["identity_verification_test"]

    # Clean collections
    await db.batches.delete_many({})
    await db.cases.delete_many({})

    yield db

    # Cleanup
    await db.batches.delete_many({})
    await db.cases.delete_many({})


@pytest.fixture
async def client(test_db):
    """Create test client with overridden database."""
    async def override_get_db():
        return test_db

    app.dependency_overrides = {get_database: override_get_db}

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_successful_lifecycle(client: AsyncClient):
    """
    Test complete successful lifecycle:
    pending -> ocr_done -> stage1_approved -> stage2_approved
    """
    # Create CSV content
    csv_content = """case_ref,applicant_name,id_number,dob,issue_date,image_ref
APPL-TEST-0001,Test User,TEST-ID-999999,1990-01-01,2020-01-01,id_scan_test.jpg"""

    csv_bytes = csv_content.encode("utf-8")
    files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

    # 1. Import batch
    response = await client.post("/api/batches", files=files)
    assert response.status_code == 200

    batch_data = response.json()
    batch_id = batch_data["_id"]
    assert batch_data["accepted"] == 1
    assert batch_data["rejected"] == 0

    # 2. Get cases
    response = await client.get(f"/api/batches/{batch_id}/cases")
    assert response.status_code == 200

    cases_data = response.json()
    assert cases_data["total"] == 1

    case_id = cases_data["cases"][0]["_id"]
    assert cases_data["cases"][0]["status"] == "pending"

    # 3. Simulate OCR completion (manually update to ocr_done)
    from app.database import get_database
    db = get_database()
    from bson import ObjectId
    await db.cases.update_one(
        {"_id": ObjectId(case_id)},
        {"$set": {"status": "ocr_done"}}
    )

    # 4. Stage 1 approval
    response = await client.post(
        f"/api/cases/{case_id}/review",
        json={"stage": 1, "decision": "approve"}
    )
    assert response.status_code == 200

    case_data = response.json()
    assert case_data["status"] == "stage1_approved"

    # 5. Stage 2 approval
    response = await client.post(
        f"/api/cases/{case_id}/review",
        json={"stage": 2, "decision": "approve"}
    )
    assert response.status_code == 200

    case_data = response.json()
    assert case_data["status"] == "stage2_approved"


@pytest.mark.asyncio
async def test_import_with_invalid_rows(client: AsyncClient):
    """Test CSV import with validation errors."""
    # CSV with multiple errors:
    # - Row 2: invalid date (month 13)
    # - Row 3: missing name
    # - Row 4: duplicate case_ref
    # - Row 5: invalid date format
    csv_content = """case_ref,applicant_name,id_number,dob,issue_date,image_ref
APPL-TEST-0001,Valid User,TEST-ID-000001,1990-01-01,2020-01-01,id_scan_001.jpg
APPL-TEST-0002,Bad Date User,TEST-ID-000002,1975-13-12,2020-01-01,id_scan_002.jpg
APPL-TEST-0003,,TEST-ID-000003,1990-01-01,2020-01-01,id_scan_003.jpg
APPL-TEST-0001,Duplicate Ref,TEST-ID-000004,1990-01-01,2020-01-01,id_scan_004.jpg
APPL-TEST-0005,Invalid Format,TEST-ID-000005,32/01/1980,2020-01-01,id_scan_005.jpg"""

    csv_bytes = csv_content.encode("utf-8")
    files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

    response = await client.post("/api/batches", files=files)
    assert response.status_code == 200

    batch_data = response.json()
    assert batch_data["accepted"] == 1  # Only first row valid
    assert batch_data["rejected"] == 4

    # Check rejection reasons
    rejected_rows = batch_data["rejected_rows"]
    assert len(rejected_rows) == 4

    # Find specific rejection reasons
    reasons = [r["reason"] for r in rejected_rows]

    # Check for month 13 error
    assert any("1975-13-12" in r for r in reasons)

    # Check for missing name error
    assert any("Missing applicant name" in r for r in reasons)

    # Check for duplicate case_ref
    assert any("Duplicate case_ref: APPL-TEST-0001" in r for r in reasons)

    # Check for invalid format
    assert any("32/01/1980" in r for r in reasons)


@pytest.mark.asyncio
async def test_invalid_transitions_return_409(client: AsyncClient):
    """Test that invalid state transitions return HTTP 409."""
    # Setup: create a case in ocr_done state
    csv_content = """case_ref,applicant_name,id_number,dob,issue_date,image_ref
APPL-TEST-0001,Test User,TEST-ID-999999,1990-01-01,2020-01-01,id_scan_test.jpg"""

    csv_bytes = csv_content.encode("utf-8")
    files = {"file": ("test.csv", io.BytesIO(csv_bytes), "text/csv")}

    response = await client.post("/api/batches", files=files)
    batch_id = response.json()["_id"]

    response = await client.get(f"/api/batches/{batch_id}/cases")
    case_id = response.json()["cases"][0]["_id"]

    # Set to ocr_done
    from app.database import get_database
    from bson import ObjectId
    db = get_database()
    await db.cases.update_one(
        {"_id": ObjectId(case_id)},
        {"$set": {"status": "ocr_done"}}
    )

    # Test 1: Stage 2 review before stage 1 approval (HTTP 409)
    response = await client.post(
        f"/api/cases/{case_id}/review",
        json={"stage": 2, "decision": "approve"}
    )
    assert response.status_code == 409
    assert "Stage 1 approval required" in response.json()["detail"]

    # Approve stage 1
    await client.post(
        f"/api/cases/{case_id}/review",
        json={"stage": 1, "decision": "approve"}
    )

    # Test 2: Repeat stage 1 approval (HTTP 409)
    response = await client.post(
        f"/api/cases/{case_id}/review",
        json={"stage": 1, "decision": "approve"}
    )
    assert response.status_code == 409
    assert "already approved at stage 1" in response.json()["detail"]

    # Create OCR failed case
    csv_content2 = """case_ref,applicant_name,id_number,dob,issue_date,image_ref
APPL-TEST-0002,Failed OCR,TEST-ID-999998,1990-01-01,2020-01-01,id_scan_bad.jpg"""

    csv_bytes2 = csv_content2.encode("utf-8")
    files2 = {"file": ("test2.csv", io.BytesIO(csv_bytes2), "text/csv")}

    response = await client.post("/api/batches", files=files2)
    batch_id2 = response.json()["_id"]

    response = await client.get(f"/api/batches/{batch_id2}/cases")
    case_id2 = response.json()["cases"][0]["_id"]

    # Set to ocr_failed
    await db.cases.update_one(
        {"_id": ObjectId(case_id2)},
        {"$set": {"status": "ocr_failed"}}
    )

    # Test 3: Review OCR failed case (HTTP 409)
    response = await client.post(
        f"/api/cases/{case_id2}/review",
        json={"stage": 1, "decision": "approve"}
    )
    assert response.status_code == 409
    assert "Cannot review OCR failed case" in response.json()["detail"]
