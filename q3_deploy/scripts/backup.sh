#!/bin/bash
set -e

BACKUP_DIR="./backups"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="${BACKUP_DIR}/backup_${TIMESTAMP}.gz"

mkdir -p "$BACKUP_DIR"

echo "Creating backup: $BACKUP_FILE"
docker exec q3_deploy-mongo-1 mongodump --archive --gzip > "$BACKUP_FILE"

echo "Backup created: $BACKUP_FILE"

cd "$BACKUP_DIR"
BACKUP_COUNT=$(ls -1 backup_*.gz 2>/dev/null | wc -l)

if [ "$BACKUP_COUNT" -gt 7 ]; then
    echo "Removing old backups (keeping 7 most recent)..."
    ls -1t backup_*.gz | tail -n +8 | xargs rm -f
fi

echo "Current backups:"
ls -lth backup_*.gz 2>/dev/null || echo "No backups found"
