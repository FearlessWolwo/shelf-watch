# AI Usage & Verification Disclosure

AI coding assistance (Antigravity / Gemini) was used throughout development as a pair-programming tool under human review and direction:

## Where AI Assisted
- **Scaffolding & implementation:** Generating initial SQLAlchemy models, Alembic migrations, FastAPI routes, Jinja2 templates, the file microservice, unit/integration tests, and Docker/Helm/OpenTofu/Ansible/Argo CD/GitHub Actions configurations.
- **Debugging & refinement:** Identifying and fixing runtime dependency gaps (`httpx` in `requirements.txt`), Compose PostgreSQL `pg_isready` startup races, GitHub Actions Node.js 24 & Trivy tag compatibility, lowercase GHCR repository naming, Grafana dashboard grid layout/auto-provisioning, Ansible reserved variables and k3d cluster startup checks, and alert recipient filtering.
- **Documentation:** Structuring user workflows, observability/SLI-SLO docs, recovery runbooks, and architecture decision tables.

## Human Oversight & Verification
- All requirements, domain rules, and architectural choices were defined by the author in `scraps/` (not tracked) and reviewed step by step.
- Automated checks (`ruff`, `mypy`, `pytest`, `alembic`) and live infrastructure validations (Docker Compose, Grafana, GitHub Actions/GHCR/Trivy/Cosign, Ansible + k3d, OpenTofu, Argo CD, and database backup/recovery) were executed and verified directly by the author.

## How AI Suggestions Were Verified, Corrected, or Rejected
| Area | AI Proposal | Verification Performed | Outcome (Accepted / Corrected / Rejected) |
| --- | --- | --- | --- |
| **ORM & Migrations** | Initial SQLAlchemy 2.0 models, Alembic setup, and `sqlalchemy.ext.mypy.plugin` in `pyproject.toml` | `ruff check .`, `mypy app tests`, `pytest -v`, `alembic upgrade/downgrade` | **Corrected:** Removed obsolete `sqlalchemy.ext.mypy` plugin for SQLAlchemy 2.1, updated `Depends` to `Annotated` and `Enum` to `StrEnum`. |
| **Container Runtime & Compose** | Initial `Dockerfile` and `compose.yaml` with `httpx` in `requirements-dev.txt` | `docker compose up --build` | **Corrected:** Caught `ModuleNotFoundError: No module named 'httpx'` at runtime and tightened `pg_isready` (`-h 127.0.0.1 -d ...`) for first-boot `initdb` safety. |
| **CI/CD & Security Workflows** | Initial GitHub Actions using `@v4`/`@v5` and `trivy-action@0.29.0` | Live GitHub Actions execution | **Corrected:** Rejected old action versions after Node.js 20 deprecation warnings and `trivy-action@0.29.0` resolution failure; upgraded to `@v7`/`@v0.36.0` and lowercased GHCR `IMAGE_NAME`. |
| **Image Vulnerability Scan** | `python:3.12-slim` without OS package upgrades | Trivy image scan in GHCR workflow | **Corrected:** Added `apt-get upgrade -y` in `Dockerfile` to patch 9 HIGH CVEs in `glibc`, `zstd`, and `openssl`. |
| **Observability (Grafana)** | Initial dashboard JSON without `gridPos` or provisioning files | Live Grafana inspection in Compose | **Corrected:** Added explicit `gridPos`/units/datasource UIDs and Grafana auto-provisioning mounts. |
| **Ansible, OpenTofu, & Helm** | Separate `kubernetes_namespace` resource in Tofu, `namespace` var in Ansible, no Helm `initContainer` | Live `ansible-playbook`, `tofu apply`, and Helm audit | **Corrected:** Renamed Ansible `namespace` → `target_namespace`, added `k3d cluster start` + node readiness wait, switched Tofu to `create_namespace = true`, added Helm `initContainer` migrations & Postgres `readinessProbe`. |
| **Domain Alert Rules** | Unfiltered `/alerts` list | Audit against `scraps/1_domain.MD` | **Corrected:** Added recipient filtering (`CRITICAL_LOW` for product creator, `RECENTLY_RESTOCKED` for non-restockers) with regression test. |
