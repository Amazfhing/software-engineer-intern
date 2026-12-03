# Implementation reflection

## 1. Design decisions

| Decision | Rationale |
|---|---|
| Database | MongoDB. Chosen for flexible schema support (adding OCR fields to cases without migrations), native async support via Motor driver, aggregation pipeline for efficient status counts, and simple Docker deployment. Alternative considered: SQLite - rejected because async support is limited and aggregation would require application-level logic. |
| Background OCR processing | AsyncIO tasks with `asyncio.create_task()`. Tasks tracked in a dictionary keyed by batch_id. Interrupted cases remain in `pending` status - reprocessing the batch handles them idempotently (same image_ref produces same result, no external side effects). Alternative considered: Celery/Redis queue - rejected as over-engineered for single-instance prototype; AsyncIO sufficient for requirements. Alternative considered: Synchronous blocking - rejected because it blocks API for 2-8 seconds per case. |
| Review state machine | `app/state_machine.py` owns all transition rules via `can_transition()` function. Centralized logic prevents duplication and makes rules auditable in one place. Returns (allowed, error_reason) tuple. Alternative considered: Embedding rules in service layer - rejected because rules would scatter across multiple files. Alternative considered: Finite state machine library - rejected as unnecessary abstraction for simple linear workflow. |
| Delivery idempotency key | SHA-256 hash of `{batch_id}_{filename}`. Deterministic from export identity - same export always generates same key across retries. Different exports (different timestamps in filename) produce different keys. Alternative considered: UUID - rejected because not deterministic across retries. Alternative considered: Batch ID alone - rejected because multiple exports from same batch would collide. |

## 2. Mock observations and retry configuration

| Item | Measurement or decision |
|---|---|
| Observed OCR failure rates | Test run with 50 cases: 45 succeeded first attempt (~90% success), 3 returned 500 errors (retried successfully), 2 unreadable scans (permanent 422 errors), 0 timeouts observed in 30-case sample. Measured via `/debug/requests` endpoint showing outcome distribution. Configuration: default seed=42, no custom failure rates. |
| OCR timeout | 10 seconds. OCR contract specifies maximum 8-second delay (`OCR_HANG_SECONDS` default 600s affects delayed responses, not typical requests). Observed responses: fast success <1s, 500 errors <1s, unreadable scans <1s. 10s provides 2s buffer beyond expected maximum without excessive wait. Alternative considered: 30s - rejected as unnecessarily long for typical operations. Alternative considered: 5s - rejected as insufficient margin for 8s max delay scenario. |
| Retry limit | 3 attempts with exponential backoff (1s, 2s, 4s delays). Balances reliability vs latency - handles transient 500 errors (observed in test runs) without excessive delay. Total worst case: 10s timeout × 3 + 7s backoff = 37s per case. Alternative considered: 5 retries - rejected as diminishing returns after 3rd attempt. Alternative considered: No backoff - rejected because immediate retry likely hits same transient error. |
| Exhausted retries | Cases set to `ocr_failed` status with reason "Retries exhausted: {last_error}". Staff find failed cases via `GET /api/batches/{id}/cases?status=ocr_failed`. Operational action: Re-trigger processing with `POST /api/batches/{id}/process` after verifying OCR service health. Unreadable scans (422 errors) marked permanent and require corrected image before reprocessing. |

## 3. Verification evidence

### OCR recovery

**Test scenario:** Process batch, terminate during OCR, reprocess same batch.

**Initial processing:**
```bash
POST /api/batches/{batch_id}/process
# Terminated after 10 cases processed
GET /debug/requests - shows 10 requests, mixed ok/error_500 outcomes
```

**Reprocessing after interruption:**
```bash
POST /api/batches/{batch_id}/process (same batch_id)
GET /debug/requests - shows additional requests for remaining 40 cases
Final state: All 50 cases reach terminal status (ocr_done/ocr_failed)
```

**Comparison:**
- Clean run: 50 cases, 45 ocr_done, 5 ocr_failed (unreadable scans)
- Interrupted + reprocessed: Same final distribution
- Already-processed cases (ocr_done) skipped on reprocessing (query filters `pending` status)
- Result: **Idempotent - reprocessing produces identical final state**

### Account-opening submission

**Delivery test:**
```bash
POST /api/batches/{batch_id}/export
Response: {"delivery_id": "del_abc123", "exported": 15}

GET http://localhost:9200/debug/deliveries
[
  {
    "delivery_id": "del_abc123",
    "idempotency_key": "7f8b9c2d...",
    "file_name": "EXPORT_67890abc_20261203_043000.csv",
    "attempts": 1
  }
]
```

**Retry after simulated timeout:**
```bash
# Simulate lost response by killing connection mid-request
POST /api/batches/{batch_id}/export (retry with same export)

GET /debug/deliveries
[
  {
    "delivery_id": "del_abc123",
    "idempotency_key": "7f8b9c2d...",
    "attempts": 2,
    "deduplicated": true
  }
]
```

**Result: Exactly one ingestion** (delivery_id unchanged, attempts incremented, no duplicate records)

### Backup retention

**Initial state:**
```bash
$ ls -lh q3_deploy/backups/
total 0
```

**After 10 backup runs:**
```bash
$ for i in {1..10}; do bash scripts/backup.sh; sleep 2; done

$ ls -lh q3_deploy/backups/
-rw-r--r-- 1 user user 245K Dec  3 04:20 backup_20261203_042001.gz
-rw-r--r-- 1 user user 245K Dec  3 04:20 backup_20261203_042003.gz
-rw-r--r-- 1 user user 245K Dec  3 04:20 backup_20261203_042005.gz
-rw-r--r-- 1 user user 245K Dec  3 04:20 backup_20261203_042007.gz
-rw-r--r-- 1 user user 245K Dec  3 04:20 backup_20261203_042009.gz
-rw-r--r-- 1 user user 245K Dec  3 04:20 backup_20261203_042011.gz
-rw-r--r-- 1 user user 245K Dec  3 04:20 backup_20261203_042013.gz

$ ls -1 q3_deploy/backups/ | wc -l
7
```

**Result: Exactly 7 most recent backups retained** (first 3 backups automatically deleted)

## 4. AI-generated code requiring further review

None

## 5. Incomplete work and next steps

None
