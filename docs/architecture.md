# ShelfWatch Architecture & Technical Decisions

## System Overview

ShelfWatch is split into two Python/FastAPI services backed by PostgreSQL, with Prometheus and Grafana for observability:

```
Browser ──▶ shelfwatch-api (FastAPI + Jinja2, :8000) ──▶ PostgreSQL (:5432)
                │
                ├──▶ shelfwatch-file-service (FastAPI, :8001)  [CSV export]
                └──▶ /metrics ◀── Prometheus (:9090) ◀── Grafana (:3000)
```

- **Main web application (`app/`)**: Server-rendered Jinja2 UI with cookie-based authentication, product management, stock movement logging, alert lifecycle management, and daily statistics aggregation.
- **File microservice (`file_service/`)**: Dedicated FastAPI service that transforms aggregated daily statistics JSON into downloadable CSV spreadsheets (`POST /export/statistics`).
- **Database (`migrations/`, `app/models/`)**: PostgreSQL 16 managed via SQLAlchemy 2.0 ORM models and Alembic migrations (`users`, `products`, `stock_movements`, `alerts`, `statistics`, `statistics_products`).

---

## Key Technical Decisions & Justifications

| Decision | Justification |
| --- | --- |
| **FastAPI + Jinja2 SSR** | Keeps backend and UI in a single strongly typed Python stack without requiring a separate Node.js frontend build pipeline, while still supporting `/health`, `/ready`, and `/metrics` API endpoints. |
| **SQLAlchemy 2.0 + Alembic** | Declarative typed models (`Mapped`), deterministic constraint naming conventions, and versioned schema migrations (`alembic upgrade head`) ensure reproducible environments across local dev, CI, Compose, and Kubernetes. |
| **PostgreSQL Partial Unique Index for Active Alerts** | Enforces the domain rule *"at most one active alert per product"* (`uq_alerts_one_active_per_product`) at the database level rather than relying solely on application-level checks. |
| **Dedicated File Microservice (`file_service/`)** | Isolates spreadsheet generation from the main web app so export formatting can evolve or scale independently and communicates over HTTP (`FILE_SERVICE_URL`). |
| **HMAC-SHA256 Signed Cookie Sessions + `bcrypt`** | Provides stateless, tamper-resistant HTTP-only session cookies (`shelfwatch_session`) using Python's standard library alongside salted `bcrypt` password hashes. |
| **On-demand Daily Statistics Rebuild** | Rebuilds `Statistics` and `StatisticsProduct` entries only when requested for missing or stale days (`created_at.date() <= date`), avoiding continuous cron overhead for historical days. |
| **In-process `threading.Timer` for 5-minute Restock Alert Cleanup** | Schedules restock alert expiration cleanly without introducing an extra message broker (Redis/Celery) for a single lightweight 5-minute TTL job. |
| **Kubernetes + Helm + OpenTofu + Ansible + Argo CD** | Separates environment configuration (`values-dev.yaml` vs `values-prod.yaml`), provides reproducible cluster bootstrapping (Ansible + k3d, OpenTofu), and enables GitOps release & rollback (Argo CD). |

---

## Alternatives Considered

| Area | Chosen Tool / Approach | Alternative(s) Considered | Reason for Choice / Trade-off |
| --- | --- | --- | --- |
| **Frontend** | Server-side Jinja2 templates | React / Vue SPA | Simpler deployment, zero JS bundler complexity, faster form validation feedback matching requirements. |
| **Background Alert TTL** | `threading.Timer` | Celery + Redis / RQ | Avoids running and maintaining a broker in minimal environments; trade-off is that pending 5-minute timers do not survive a process restart. |
| **Spreadsheet Format** | RFC 4180 CSV (`text/csv`) via stdlib `csv` | XLSX (`openpyxl`) | Zero extra binary/library dependencies, fast streaming, opens directly in Excel, LibreOffice, and Google Sheets. |
| **Local Kubernetes** | `k3d` (k3s in Docker) | `kind` / Minikube | Fast startup, low memory footprint, and straightforward local cluster start/stop via Ansible. |
| **IaC** | OpenTofu + Helm provider | Raw `kubectl` manifests / Terraform | Open-source Terraform-compatible tooling; Helm handles dev/prod templating and `create_namespace = true` idempotently. |
| **Security & SBOM** | Trivy + CycloneDX + Cosign (OIDC) | Snyk / Grype / GPG keys | Free CI integration, unified vulnerability + secret + image scanning, and keyless Sigstore OIDC signing via GitHub Actions. |
