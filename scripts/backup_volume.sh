#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
VOLUME_NAME="${VOLUME_NAME:-memorymesh_memorymesh_data}"
STAMP="$(date -u +%Y%m%d_%H%M%S)"
OUT_FILE="${BACKUP_DIR}/memorymesh_data_${STAMP}.tar.gz"

mkdir -p "${BACKUP_DIR}"

# Safely snapshot SQLite DB with sqlite3 .backup if running in container, else archive named volume cleanly
if docker ps --format '{{.Names}}' | grep -qx 'memorymesh-api'; then
  docker exec memorymesh-api python -c \
    "import sqlite3; src=sqlite3.connect('/app/data/memorymesh.db'); dst=sqlite3.connect('/app/data/memorymesh.backup.db'); src.backup(dst); dst.close(); src.close()"
fi

docker run --rm \
  -v "${VOLUME_NAME}:/data:ro" \
  -v "$(pwd)/${BACKUP_DIR}:/backups" \
  alpine:3.20 \
  tar -czf "/backups/memorymesh_data_${STAMP}.tar.gz" -C /data .

if docker ps --format '{{.Names}}' | grep -qx 'memorymesh-api'; then
  docker exec memorymesh-api rm -f /app/data/memorymesh.backup.db
fi

echo "Backup written: ${OUT_FILE}"
