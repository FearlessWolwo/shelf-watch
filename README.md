# ShelfWatch

A warehouse stock-management web application for furniture inventory tracking, stock movement logging, targeted alerting, and daily statistics export.

## Key Features
- **Authentication:** User registration, login, logout, salted `bcrypt` password hashing, and HMAC-SHA256 signed HTTP-only session cookies.
- **Product & Stock Management:** Create, search (case-insensitive name/code), filter (critical low stock), sort, and cascade-delete products; add or remove stock with immutable `StockMovement` logging.
- **Targeted Alerts & TTL Cleanup:** Enforces at most one active alert per product (`critical_low` sent to the product creator; `recently_restocked` sent to everyone except the restocker and automatically deactivated after 5 minutes).
- **Daily Statistics & File Microservice:** Rebuilds missing/stale daily `Statistics` and `StatisticsProduct` aggregations on demand and exports CSV spreadsheets via a dedicated FastAPI microservice (`file_service/`).
- **Observability & Reliability:** Structured JSON request logs, Prometheus `/metrics`, auto-provisioned Grafana dashboard, `/health` & `/ready` probes, graceful `503` DB outage handling, and `pg_dump`/`pg_restore` backup scripts.

---

## Clean-Environment Setup

### Option 1: Docker Compose (Recommended Quickstart)
Runs PostgreSQL 16, `shelfwatch-file-service`, `shelfwatch-api` (automatically applying Alembic migrations), Prometheus, and Grafana with an auto-provisioned dashboard:

```bash
cp .env.example .env
docker compose up --build -d
```

- **Web App:** `http://localhost:8000` (`/health`, `/ready`, `/metrics`)
- **File Service:** `http://localhost:8001/health`
- **Prometheus:** `http://localhost:9090`
- **Grafana:** `http://localhost:3000` (`admin` / `admin` → **Dashboards → ShelfWatch → ShelfWatch Observability**)

### Option 2: Local Python + PostgreSQL
Requires Python 3.12+ and a running PostgreSQL instance:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env
# Edit .env if your PostgreSQL host/user/password differ

alembic upgrade head
uvicorn file_service.main:app --port 8001 &
uvicorn app.main:app --port 8000
```

---

## Testing & Code Quality

```bash
ruff check .
mypy app file_service tests
pytest -v
```

---

## Deployment & Operations

- **Helm Chart:** `deployment/helm/shelfwatch/` (`values-dev.yaml`, `values-prod.yaml`)
- **Ansible + k3d:** `ansible-playbook -i deployment/ansible/inventory.ini deployment/ansible/playbook.yml`
- **OpenTofu:** `cd deployment/tofu && tofu init && tofu apply`
- **Argo CD GitOps:** `deployment/argocd/` (see [docs/gitops-argocd.md](docs/gitops-argocd.md))
- **CI/CD & Security:** `.github/workflows/ci.yml` and `.github/workflows/release.yml` (Ruff, Mypy, unit & PostgreSQL integration tests, Trivy vuln/secret/image scans, CycloneDX SBOMs, GHCR push, Cosign signing)
- **Database Backup & Restore:** `scripts/backup_db.sh` and `scripts/restore_db.sh`

---

## Documentation
- [Architecture, Technical Decisions & Alternatives](docs/architecture.md)
- [User & Error-Handling Workflows](docs/workflows.md)
- [Observability, Metrics & SLI/SLO](docs/observability.md)
- [CI/CD, Security Scanning & Image Signing](docs/security.md)
- [Argo CD Release & Rollback Guide](docs/gitops-argocd.md)
- [Database Recovery & Backup Restoration](docs/recovery.md)
- [AI Usage Disclosure](docs/ai-usage.md)
