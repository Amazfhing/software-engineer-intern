import os
from fastapi import FastAPI
from app.routers import batches, cases
from app.database import check_database_health, close_mongo_connection
from app.ocr_client import OCRClient
from app.onboarding_client import OnboardingClient
from app.background import BackgroundProcessor
from app.database import get_database

app = FastAPI(title="Securities Account Identity Verification")

app.include_router(batches.router)
app.include_router(cases.router)

_ocr_client = None
_onboarding_client = None
_background_processor = None


def get_ocr_client() -> OCRClient:
    global _ocr_client
    if _ocr_client is None:
        ocr_url = os.environ.get("OCR_SERVICE_URL", "http://localhost:9100")
        _ocr_client = OCRClient(ocr_url, timeout=10.0, max_retries=3)
    return _ocr_client


def get_onboarding_client() -> OnboardingClient:
    global _onboarding_client
    if _onboarding_client is None:
        onboarding_url = os.environ.get("ONBOARDING_SERVICE_URL", "http://localhost:9200")
        _onboarding_client = OnboardingClient(onboarding_url, timeout=30.0)
    return _onboarding_client


def get_background_processor() -> BackgroundProcessor:
    global _background_processor
    if _background_processor is None:
        ocr_client = get_ocr_client()
        db = get_database()
        _background_processor = BackgroundProcessor(ocr_client, db)
    return _background_processor


@app.get("/api/health")
async def health():
    db_healthy = await check_database_health()

    if db_healthy:
        return {"status": "ok", "database": "connected"}
    else:
        return {"status": "degraded", "database": "disconnected"}


@app.on_event("shutdown")
async def shutdown_event():
    await close_mongo_connection()
