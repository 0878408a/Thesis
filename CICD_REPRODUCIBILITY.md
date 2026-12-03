# CI/CD Pipeline — Architecture & Reproducibility

> This document describes the CI/CD pipeline, automated vs. manual boundaries,
> and the exact steps required to reproduce the full test + deployment pipeline.
> Intended readers: thesis committee and development team.

> **定位註記（Task 4 cross-ref）**：本文件為 **CI/CD 重現指南**（唯一），與 `INTEGRATION_REPORT.md`（整合階段產出物）互補；不重複。CI/CD 部署細節另見 `docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §2–§5。

## 1. Pipeline Overview

```
Push / PR
   │
   ├── GitHub Actions: test.yml
   │     ├── customer-agent-tests          (pytest, 118 tests)
   │     ├── manufacturer-client-tests     (pytest, 25 tests)
   │     ├── manufacturer-agent-tests      (pytest, 46 tests)
   │     ├── customer-frontend             (vitest, 82 tests)
   │     ├── manufacturer-frontend         (vitest, 53 tests)
   │     ├── nginx-validate                (docker run nginx:1.27-alpine nginx -t)
   │     ├── docker-build-push             (buildx, 5 images, GHCR push on main)
   │     └── k8s-manifest-validate         (kubectl apply --dry-run=client)
   │
   ├── GitHub Actions: performance.yml
   │     └── k6-performance (k6 v2.2.0, 10 VU smoke + 50 VU load, 60s each)
   │
   └── GitHub Actions: docker-e2e.yml
         └── docker compose up + E2E integration script (mTLS, upload→history→download)
```

## 2. Automated vs. Manual Boundary

| Stage | Automated (GitHub Actions) | Manual (Local) |
|---|---|---|
| Unit tests | ✅ pytest + vitest | — |
| Nginx syntax check | ✅ `docker run nginx:1.27-alpine nginx -t` | — |
| Docker image build | ✅ buildx, 5 services | — |
| GHCR push | ✅ on `main` push only | — |
| K8s manifest validation | ✅ `kubectl apply --dry-run=client` | — |
| K6 smoke + load (10/50 VU) | ✅ `performance.yml` | — |
| K6 stress (100/200 VU) + soak | ❌ | ✅ `thesis/load_tests/load-test.js` |
| Local K8s deploy | ❌ | ✅ `kubectl apply -f k8s/...` |
| mTLS cert generation | ❌ | ✅ `nginx/certs/generate_mtls_certs.sh` |
| DB seed job | ❌ | ✅ `kubectl create -f k8s/jobs/` |
| Full E2E with IOTA testnet | ❌ (unreliable in CI) | ✅ `docker/initdb/` + `run_manufacturer_agent.py` |

**Remote Kubernetes Deployment: NOT CONFIGURED**
Reason: the current cluster is local Docker Desktop Kubernetes. GitHub-hosted
runners cannot reach `docker-desktop` K8s. To enable remote CD, a cloud K8s
cluster with `kubectl` and `ghcr.io` pull access must be provisioned and added
as a GitHub Actions secret / environment.

## 3. Docker Images

| Service | Dockerfile | GHCR image (short-sha + latest) |
|---|---|---|
| customer-agent | `Dockerfile.customer-agent` | `ghcr.io/<owner>/thesis-customer-agent` |
| manufacturer-agent | `Dockerfile.manufacturer-agent` | `ghcr.io/<owner>/thesis-manufacturer-agent` |
| manufacturer-client | `Dockerfile.manufacturer-client` | `ghcr.io/<owner>/thesis-manufacturer-client` |
| customer-frontend | `thesis/customer_agent/frontend/customer/Dockerfile` | `ghcr.io/<owner>/thesis-customer-frontend` |
| manufacturer-frontend | `thesis/manufacturer_client/frontend/manufacturer/Dockerfile` | `ghcr.io/<owner>/thesis-manufacturer-frontend` |

All images: `python:3.10-slim` or `node:20-alpine` base; `.env` files are never
baked into images (DB password and IOTA keys injected at runtime via K8s Secret
or Docker Compose env).

## 4. Reproducing the Full Pipeline Locally

### 4.1 Prerequisites

```
docker desktop (K8s enabled, ≥ 8 GB RAM)
kubectl
python 3.10+
node 20+
k6 v2.2.0   (optional, for local load tests)
```

### 4.2 Build and push images locally

```bash
# From repo root
docker build -f Dockerfile.customer-agent       -t thesis/customer-agent .
docker build -f Dockerfile.manufacturer-agent   -t thesis/manufacturer-agent .
docker build -f Dockerfile.manufacturer-client  -t thesis/manufacturer-client .
```

### 4.3 Deploy to local K8s

```bash
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/pvc/
kubectl apply -f k8s/configmaps/
kubectl apply -f k8s/deployments/
kubectl apply -f k8s/jobs/
```

Verify:

```bash
kubectl get pods -n thesis -w
# All 5 deployments should reach 1/1 Running
```

### 4.4 Generate mTLS certs (one-time)

```bash
bash nginx/certs/generate_mtls_certs.sh
bash nginx/certs/assemble_certs.sh
# Certs land in nginx/certs/alias/ (gitignored)
kubectl create secret thesis-nginx-certs \
  --from-file=nginx/certs/alias/ -n thesis
```

### 4.5 Run integration checks

```bash
# port-forward for external access
kubectl port-forward -n thesis svc/nginx 1443:443 18443:8443 &

# Customer API
curl -sk https://localhost:1443/api/customer/3e01e6a7-1c25-4a5e-97c5-92ec5abfd10c/devices

# mTLS (Python, since Windows curl cannot read PEM certs)
python -c "
import ssl, socket
ctx = ssl.create_default_context(cafile='mtls_client_ca.pem')
ctx.load_cert_chain(certfile='mtls_client_cert.pem', keyfile='mtls_client_key.pem')
s = ctx.wrap_socket(socket.socket(), server_hostname='localhost')
s.connect(('localhost', 18443))
print('mTLS handshake OK')
s.close()
"
```

### 4.6 Run load tests

```bash
cd thesis/load_tests
k6 run load-test.js --vus 10 --duration 60s --summary-export k6_v10.json
k6 run load-test.js --vus 50 --duration 60s --summary-export k6_v50.json
k6 run load-test.js --vus 200 --duration 60s --summary-export k6_v200.json
# Soak (30 min):
k6 run load-test.js --vus 50 --duration 30m --summary-export k6_soak30.json
```

## 5. Observability

**Status: NOT CONFIGURED.** No Prometheus, Grafana, OpenTelemetry, or
`/metrics` endpoint is present in this repository. This is by design for the
thesis prototype — resource monitoring is done via `kubectl top` and
`docker stats` at the operator level.

## 6. Test Baseline Counts (as of 2026-09-29)

| Suite | File / Location | Count |
|---|---|---|
| Customer Agent | `thesis/customer_agent/tests/` (pytest) | 118 |
| Manufacturer Client | `thesis/manufacturer_client/tests/` (pytest) | 25 |
| Manufacturer Agent | `thesis/manufacturer_agent/` (pytest) | 46 |
| Customer Frontend | `thesis/customer_agent/frontend/` (vitest) | 82 |
| Manufacturer Frontend | `thesis/manufacturer_client/frontend/` (vitest) | 53 |

All suites pass on a clean checkout with the K8s seed data loaded.
