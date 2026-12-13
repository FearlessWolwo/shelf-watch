# AI Usage Documentation

AI coding assistance (Antigravity / Gemini) was used throughout development as a pair-programming tool under human review and direction:

## Where AI Assisted
- **Scaffolding & implementation:** Generating initial SQLAlchemy models, Alembic migrations, FastAPI routes, Jinja2 templates, the file microservice, unit/integration tests, and Docker/Helm/OpenTofu/Ansible/Argo CD/GitHub Actions configurations.
- **Debugging & refinement:** Identifying and fixing runtime dependency gaps (`httpx` in `requirements.txt`), Compose PostgreSQL `pg_isready` startup races, GitHub Actions Node.js 24 & Trivy tag compatibility, lowercase GHCR repository naming, Grafana dashboard grid layout/auto-provisioning, Ansible reserved variables and k3d cluster startup checks, and alert recipient filtering.
- **Documentation:** Structuring user workflows, observability/SLI-SLO docs, recovery runbooks, and architecture decision tables.

## Human Oversight & Verification
- All requirements, domain rules, and architectural choices were defined by the author in `scraps/` (not tracked) and reviewed step by step.
- Automated checks (`ruff`, `mypy`, `pytest`, `alembic`) and live infrastructure validations (Docker Compose, Grafana, GitHub Actions/GHCR/Trivy/Cosign, Ansible + k3d, OpenTofu, Argo CD, and database backup/recovery) were executed and verified directly by the author.
