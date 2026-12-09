# CI/CD, Artifact Publication, and Security

## Continuous Integration (`.github/workflows/ci.yml`)
1. **Lint & Typecheck (`lint`)**: Runs `ruff check .` and `mypy app file_service tests`.
2. **Unit Tests (`unit-tests`, depends on `lint`)**: Runs unit tests (`pytest -v --ignore=tests/test_workflows.py`).
3. **Integration Tests (`integration-tests`, depends on `unit-tests`)**: Spins up `postgres:16-alpine`, executes `alembic upgrade head`, and runs end-to-end workflow tests (`pytest -v tests/test_workflows.py`).
4. **Security & SBOM (`security-and-sbom`, depends on `lint`)**:
   - Scans repository dependencies and secrets with Trivy (`scanners: vuln,secret`).
   - Generates a Python CycloneDX SBOM (`sbom-cyclonedx.json`) via `cyclonedx-py` and uploads it as a workflow artifact.

## Release, Versioning, and Signing (`.github/workflows/release.yml`)
1. Builds the container image and tags it with both the short/full git SHA (`sha-<short>`, `<full-sha>`) and `latest`.
2. Scans the built image with Trivy (`CRITICAL,HIGH`, failing on fixable vulnerabilities).
3. Generates a CycloneDX container SBOM (`image-sbom-cyclonedx.json`) and uploads it as an artifact.
4. Pushes the versioned image to GitHub Container Registry (`ghcr.io/<owner>/<repo>`).
5. Signs the immutable image digest with Cosign using Sigstore keyless OIDC (`cosign sign --yes`).

### Verifying Signed Images
```bash
cosign verify \
  --certificate-identity-regexp="https://github.com/<owner>/<repo>/.*" \
  --certificate-oidc-issuer="https://token.actions.githubusercontent.com" \
  ghcr.io/<owner>/<repo>@sha256:<digest>
```
