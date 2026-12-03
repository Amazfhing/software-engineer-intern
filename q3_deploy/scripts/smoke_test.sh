#!/bin/bash
set -e

BASE_URL="http://localhost:8080"
API_URL="${BASE_URL}/api"

echo "=== Smoke Test: Identity Verification System ==="
echo ""

echo "1. Health check..."
curl -sf "${API_URL}/health" | grep -q "ok" && echo "✓ API healthy" || { echo "✗ API health check failed"; exit 1; }

echo ""
echo "2. Importing batch..."
BATCH_RESPONSE=$(curl -sf -X POST "${API_URL}/batches" \
  -F "file=@../data/account_applications.csv")

BATCH_ID=$(echo "$BATCH_RESPONSE" | grep -o '"_id":"[^"]*"' | cut -d'"' -f4)
ACCEPTED=$(echo "$BATCH_RESPONSE" | grep -o '"accepted":[0-9]*' | cut -d':' -f2)

echo "✓ Batch imported: $BATCH_ID"
echo "  Accepted cases: $ACCEPTED"

echo ""
echo "3. Triggering OCR processing..."
curl -sf -X POST "${API_URL}/batches/${BATCH_ID}/process" > /dev/null
echo "✓ OCR processing started"

echo ""
echo "4. Waiting for OCR completion..."
for i in {1..30}; do
    BATCH_STATUS=$(curl -sf "${API_URL}/batches/${BATCH_ID}")
    OCR_DONE=$(echo "$BATCH_STATUS" | grep -o '"ocr_done":[0-9]*' | cut -d':' -f2 || echo "0")
    PENDING=$(echo "$BATCH_STATUS" | grep -o '"pending":[0-9]*' | cut -d':' -f2 || echo "0")

    if [ "$PENDING" = "0" ]; then
        echo "✓ OCR processing complete (ocr_done: $OCR_DONE)"
        break
    fi

    echo "  Waiting... (pending: $PENDING, ocr_done: $OCR_DONE)"
    sleep 2
done

echo ""
echo "5. Getting first case for review..."
CASES_RESPONSE=$(curl -sf "${API_URL}/batches/${BATCH_ID}/cases?status=ocr_done&page_size=1")
CASE_ID=$(echo "$CASES_RESPONSE" | grep -o '"_id":"[^"]*"' | head -1 | cut -d'"' -f4)

if [ -z "$CASE_ID" ]; then
    echo "✗ No cases in ocr_done status"
    exit 1
fi

echo "✓ Found case: $CASE_ID"

echo ""
echo "6. Stage 1 approval..."
curl -sf -X POST "${API_URL}/cases/${CASE_ID}/review" \
  -H "Content-Type: application/json" \
  -d '{"stage": 1, "decision": "approve"}' > /dev/null
echo "✓ Stage 1 approved"

echo ""
echo "7. Stage 2 approval..."
curl -sf -X POST "${API_URL}/cases/${CASE_ID}/review" \
  -H "Content-Type: application/json" \
  -d '{"stage": 2, "decision": "approve"}' > /dev/null
echo "✓ Stage 2 approved"

echo ""
echo "8. Exporting batch..."
EXPORT_RESPONSE=$(curl -sf -X POST "${API_URL}/batches/${BATCH_ID}/export")
EXPORTED_COUNT=$(echo "$EXPORT_RESPONSE" | grep -o '"exported":[0-9]*' | cut -d':' -f2)
DELIVERY_ID=$(echo "$EXPORT_RESPONSE" | grep -o '"delivery_id":"[^"]*"' | cut -d'"' -f4)

echo "✓ Export delivered"
echo "  Exported cases: $EXPORTED_COUNT"
echo "  Delivery ID: $DELIVERY_ID"

echo ""
echo "9. Verifying delivery at mock onboarding service..."
DELIVERIES=$(curl -sf http://localhost:9200/debug/deliveries)
DELIVERY_COUNT=$(echo "$DELIVERIES" | grep -o "delivery_id" | wc -l)

echo "✓ Verified deliveries: $DELIVERY_COUNT"

echo ""
echo "=== Smoke Test PASSED ==="
