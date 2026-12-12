#!/usr/bin/env bash
set -euo pipefail

BACKUP_FILE="${1:?Usage: restore_db.sh <backup-file.dump>}"
PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
PGUSER="${PGUSER:-shelfwatch}"
PGDATABASE="${PGDATABASE:-shelfwatch}"

pg_restore -h "${PGHOST}" -p "${PGPORT}" -U "${PGUSER}" -d "${PGDATABASE}" --clean --if-exists "${BACKUP_FILE}"
echo "Database restored from ${BACKUP_FILE}"
