# Argo CD GitOps Release & Rollback Guide

## GitOps Flow
```
Code modified -> GitHub Actions (CI + Release) -> GHCR (sha-<short> image) -> values-dev.yaml updated -> Argo CD sync
```

- **Project**: [deployment/argocd/project.yaml](../deployment/argocd/project.yaml) (`shelfwatch`)
- **Dev Application**: [deployment/argocd/application-dev.yaml](../deployment/argocd/application-dev.yaml) — automated sync (`prune: true`, `selfHeal: true`) deploying `values-dev.yaml` into `shelfwatch-dev`.
- **Prod Application**: [deployment/argocd/application-prod.yaml](../deployment/argocd/application-prod.yaml) — manual sync gate deploying `values-prod.yaml` into `shelfwatch-prod`.

## Installing & Bootstrapping Argo CD (Local k3d / Kubernetes)
1. Install Argo CD and wait for its CRDs and server to become ready:
   ```bash
   kubectl create namespace argocd
   kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
   kubectl wait --for=condition=Established crd/applications.argoproj.io crd/appprojects.argoproj.io --timeout=120s
   kubectl -n argocd rollout status deployment/argocd-server --timeout=180s
   ```
2. Apply the project and application manifests:
   ```bash
   kubectl apply -f deployment/argocd/project.yaml
   kubectl apply -f deployment/argocd/application-dev.yaml
   kubectl apply -f deployment/argocd/application-prod.yaml
   ```
3. Log in with the `argocd` CLI (port-forward in another terminal, or use `--core` with kubeconfig):
   ```bash
   # Option 1: Port-forward + login
   kubectl -n argocd port-forward svc/argocd-server 8080:443
   argocd admin initial-password -n argocd
   argocd login localhost:8080 --insecure --username admin --password <initial-password>

   # Option 2: Kubeconfig core mode (no port-forward required)
   export ARGOCD_OPTS="--core"
   kubectl config set-context --current --namespace=argocd
   ```

## Release Promotion Test
1. Push a change to `main`.
2. `.github/workflows/release.yml` builds, scans, pushes, and signs `ghcr.io/fearlesswolwo/shelf-watch:sha-<short>`, then updates `image.tag` in `deployment/helm/shelfwatch/values-dev.yaml`.
3. Argo CD detects the Git diff and syncs `shelfwatch-dev`:
   ```bash
   argocd app get shelfwatch-dev
   kubectl -n shelfwatch-dev rollout status deployment/shelfwatch-dev-api
   ```
4. Promote to production by updating `image.tag` in `deployment/helm/shelfwatch/values-prod.yaml` and syncing:
   ```bash
   argocd app sync shelfwatch-prod
   ```

## Rollback Testing Procedure
### Option A: GitOps Rollback via Git Revert (Recommended for automated-sync apps)
```bash
git revert <gitops-bump-commit-sha>
git push origin main
argocd app sync shelfwatch-dev
```
Verify the Deployment rolls back to the previous `sha-<short>` image and `/ready` returns `200 OK`:
```bash
kubectl -n shelfwatch-dev get deployment shelfwatch-dev-api -o jsonpath='{.spec.template.spec.containers[0].image}'
```

### Option B: Direct Argo CD History Rollback (Manual-sync apps such as `shelfwatch-prod`)
```bash
argocd app history shelfwatch-prod
argocd app rollback shelfwatch-prod <revision-id>
kubectl -n shelfwatch-prod rollout status deployment/shelfwatch-prod-api
```
