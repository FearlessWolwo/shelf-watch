#!/usr/bin/env bash
set -euo pipefail

BACKUP_FILE="${1:-shelfwatch_backup.dump}"
PGHOST="${PGHOST:-localhost}"
PGPORT="${PGPORT:-5432}"
PGUSER="${PGUSER:-shelfwatch}"
PGDATABASE="${PGDATABASE:-shelfwatch}"

pg_dump -h "${PGHOST}" -p "${PGPORT}" -U "${PGUSER}" -Fc -f "${BACKUP_FILE}" "${PGDATABASE}"
echo "Backup written to ${BACKUP_FILE}"
