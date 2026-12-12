# Database Failure, Recovery, and Backup Restoration

## 1. Database Outage & Recovery Procedure (Kubernetes / Compose)

1. **Stop PostgreSQL pod** (simulate failure):
   ```bash
   kubectl -n shelfwatch-dev scale deployment/shelfwatch-postgres --replicas=0
   ```
2. **Attempt stock modification & check readiness**:
   - `GET /ready` returns `503 Service Unavailable`.
   - `POST /products/{id}/stock` catches `SQLAlchemyError` in the FastAPI exception handler ([app/main.py](../app/main.py)) and returns `503 Service Unavailable` (`"Database is temporarily unavailable. Please try again later."`).
3. **Restart PostgreSQL**:
   ```bash
   kubectl -n shelfwatch-dev scale deployment/shelfwatch-postgres --replicas=1
   kubectl -n shelfwatch-dev rollout status deployment/shelfwatch-postgres
   ```
4. **Verify restoration & retry stock modification**:
   - `GET /ready` returns `200 OK` (`{"status": "ready", "database": "ok"}`).
   - Re-submitting `POST /products/{id}/stock` succeeds (`303 See Other`) and updates `available_count`.

## 2. Backup & Restoration Procedure (`pg_dump` / `pg_restore`)

Helper scripts are provided in [scripts/backup_db.sh](../scripts/backup_db.sh) and [scripts/restore_db.sh](../scripts/restore_db.sh).

1. **Dump database**:
   ```bash
   PGHOST=localhost PGUSER=shelfwatch PGDATABASE=shelfwatch ./scripts/backup_db.sh shelfwatch_backup.dump
   ```
   *(In Kubernetes, `kubectl -n shelfwatch-dev exec deploy/shelfwatch-postgres -- pg_dump -U shelfwatch -Fc shelfwatch > shelfwatch_backup.dump`.)*
2. **Modify data** (e.g., change stock levels or delete a product).
3. **Restore database**:
   ```bash
   PGHOST=localhost PGUSER=shelfwatch PGDATABASE=shelfwatch ./scripts/restore_db.sh shelfwatch_backup.dump
   ```
   *(In Kubernetes, `kubectl -n shelfwatch-dev exec -i deploy/shelfwatch-postgres -- pg_restore -U shelfwatch -d shelfwatch --clean --if-exists < shelfwatch_backup.dump`.)*
4. **Verify restored state**: Query `/products` and confirm stock counts and movements match the pre-modification snapshot.

## 3. Automated Verification Evidence
[tests/test_recovery.py](../tests/test_recovery.py) automates both scenarios:
- `test_database_outage_and_recovery_during_stock_update`: verifies `503` on `/ready` and `POST /products/{id}/stock` during a simulated database outage, followed by `200` on `/ready` and `303` + updated `available_count` after recovery.
- `test_backup_and_restore_preserves_original_state`: snapshots a database, mutates `available_count` and adds a `StockMovement`, restores from the snapshot, and verifies the original count and movement log are restored.
