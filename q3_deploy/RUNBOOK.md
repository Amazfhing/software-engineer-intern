# Operations Runbook

## Start the system

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Start all services:
   ```bash
   docker compose up --build
   ```

3. Check readiness:
   ```bash
   curl http://localhost:8080/api/health
   ```
   Expected: `{"status":"ok","database":"connected"}`

4. Run smoke test in another terminal:
   ```bash
   bash scripts/smoke_test.sh
   ```
   Expected: Batch imported → OCR processed → Reviews → Export delivered → Receipt verified

## Read logs

View recent logs from all services:
```bash
docker compose logs --tail=100 api mock_ocr mock_onboarding nginx
```

Follow live logs:
```bash
docker compose logs -f api
```

MongoDB logs:
```bash
docker compose logs --tail=100 mongo
```

Trace a specific case by case_ref:
```bash
docker compose logs api | grep "APPL-2026-0001"
```

## Diagnose OCR failures

1. Check OCR service health:
   ```bash
   curl http://localhost:9100/online
   ```
   Expected: `{"online": true}`

2. Inspect failed cases:
   ```bash
   curl http://localhost:8080/api/batches/{batch_id}/cases?status=ocr_failed
   ```

3. Check OCR service debug endpoint:
   ```bash
   curl http://localhost:9100/debug/requests
   ```
   Shows: request sequence, outcomes (ok/error_500/hang/unreadable), timestamps

4. Recovery:
   - If OCR service unavailable: Restart with `docker compose restart mock_ocr`
   - For timeout/retry exhaustion: Re-trigger processing with `POST /api/batches/{batch_id}/process`
   - Unreadable scans (badscan): Cannot be recovered, require corrected image

## Restore a backup

1. Stop the API to prevent writes:
   ```bash
   docker compose stop api
   ```

2. List available backups:
   ```bash
   ls -lh ./backups/
   ```

3. Restore selected backup:
   ```bash
   BACKUP_FILE="./backups/backup_20261203_031500.gz"
   docker exec -i q3_deploy-mongo-1 mongorestore --archive --gzip --drop < "$BACKUP_FILE"
   ```

4. Restart API:
   ```bash
   docker compose start api
   ```

5. Verify restoration:
   ```bash
   curl http://localhost:8080/api/health
   curl http://localhost:8080/api/batches/{known_batch_id}
   ```
   Expected: Database connected, restored batch data present
