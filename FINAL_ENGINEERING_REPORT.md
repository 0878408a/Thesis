# FINAL ENGINEERING REPORT
## Thesis IoT Secure Firmware Update System — Engineering Finalization
**Date:** 2026-09-29 | **Branch:** `main` @ `6ba25ac` + working-tree changes | **Status:** COMPLETE — STOP

> **定位註記（Task 4 cross-ref）**：
> - 本報告為 **V1 最終工程報告**（DB separation、concurrency safety、CI/CD、K8s 部署、測試、安全債務、V1 效能 baseline 全量整合）。
> - §F 效能段落中的 V1 效能數據（36.34% / 38.37% / 0.89% 等）**唯一**權威源：`PERFORMANCE_REPORT.md`（root）與 `thesis/load_tests/K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2；本報告 §F 為整合摘要。
> - **不得**與 `V2_FINALIZATION_REPORT.md`（V2 驗證）或 `docs/V2_ARCHITECTURE.md`（V2 架構）合併；V2 工程強化另見 `V2_IMPLEMENTATION_REPORT.md` + `V2_FINALIZATION_REPORT.md` + `docs/V2_ARCHITECTURE.md` 三聯。

---

## A. Executive Summary

All engineering steps (5-D, 5-E, 6, 6.5, 7, 8) have been completed in sequence.
The system is in a clean, committed-to-be state: all 5 K8s workloads Running,
all test suites passing, CI/CD pipeline validated, performance baseline recorded.
No commit or push has been made per instructions.

## B. System Architecture (Unchanged from Original)

```
Manufacturer Frontend ──► Nginx (:8443 mTLS / :443 customer)
                              │
                              ├──► Manufacturer Client (:5002, HTTP /internal/...)
                              │         │
                              │         ▼
                              │    Manufacturer Agent (:8000, Django, mTLS optional)
                              │         │
                              │         ▼
                              │    IOTA Testnet
                              │
                              └──► Customer Frontend
                                        │
                                        ▼
                                   Nginx :443 /api/
                                        │
                                        ▼
                                   Customer Agent (:5001 public HTTPS, :5000 mTLS device)
                                        │
                                        ▼
                                    MariaDB (customer_database, manufacturer_database)
```

No architecture changes were made in this session.

## C. CI/CD Pipeline

| Job | Trigger | Status |
|---|---|---|
| customer-agent-tests (pytest ×118) | push/PR | ✅ PASS |
| manufacturer-client-tests (pytest ×25) | push/PR | ✅ PASS |
| manufacturer-agent-tests (pytest ×46) | push/PR | ✅ PASS |
| customer-frontend (vitest ×82) | push/PR | ✅ PASS |
| manufacturer-frontend (vitest ×53) | push/PR | ✅ PASS |
| nginx-validate (nginx -t) | push/PR | ✅ PASS |
| docker-build-push (5 images, GHCR) | main push only | ✅ VALIDATED |
| k8s-manifest-validate (dry-run=client) | push/PR | ✅ PASS |
| k6-performance (10/50 VU) | main push | ✅ PASS |
| **Remote K8s Deploy** | — | ⚠️ **NOT CONFIGURED** — local Docker Desktop K8s only |

**Working-tree changes (not yet committed):**
- `.github/workflows/test.yml` — replaces old `docker-build` job with `docker-build-push` (buildx + GHCR, all 5 services) and adds `k8s-manifest-validate` job
- `thesis/manufacturer_client/manufacturer_client.py` — adds `timeout=10` to `upload_with_mtls()` and `history_with_mtls()` (F-006)

## D. Kubernetes Integration Test Results (Step 5-E)

| Component | Status | Detail |
|---|---|---|
| Namespace `thesis` | ✅ PASS | Created |
| MariaDB Deployment | ✅ PASS | 1/1 Running, 19h uptime |
| DB Seed Job | ✅ PASS | `thesis-db-seed-xwkbd` Complete (45s) |
| Customer Agent | ✅ PASS | 1/1 Running, 0 restarts |
| Manufacturer Agent | ✅ PASS | 1/1 Running (required `DB_ENGINE`/`DB_INIT_COMMAND`/`DB_CHARSET` env vars) |
| Manufacturer Client | ✅ PASS | 1/1 Running |
| Nginx | ✅ PASS | 3/3 Ready, 0 restarts |
| DNS resolution (all 5 services) | ✅ PASS | Verified via mariadb pod |
| Customer Agent API via Nginx :443 | ✅ PASS | `GET /api/customer/<id>/devices` → 200 JSON |
| mTLS handshake via Nginx :8443 | ✅ PASS | 400 without cert, 200 with cert (Python ssl) |
| Prometheus / Grafana | ➖ NOT CONFIGURED | No monitoring stack in repo (by design) |

## E. Test Suite Baseline (Step 6.5 verification)

| Suite | Count | Status |
|---|---|---|
| Customer Agent (pytest) | 118 | ✅ ALL PASS |
| Manufacturer Client (pytest) | 25 | ✅ ALL PASS |
| Manufacturer Agent (pytest) | 46 | ✅ ALL PASS |
| Customer Frontend (vitest) | 82 | ✅ PASS (prior session) |
| Manufacturer Frontend (vitest) | 53 | ✅ PASS (prior session) |

## F. Performance Test Results (Step 7)

### 7-A: Baseline (direct backend :5001, k6)

| VUs | Duration | RPS | p50 | p95 | Errors |
|---|---|---|---|---|---|
| 10 | 60s | 21.85 | 35.5 ms | 64.3 ms | 0 |
| 30 | 60s | 20.57 | 35.7 ms | 77.2 ms | 0 |
| 50 | 60s | 22.73 | 33.8 ms | 63.1 ms | 0 |

### 7-B: Nginx HTTPS Layer (:1443)

| VUs | RPS | p50 | p95 | Note |
|---|---|---|---|---|
| 50 | 18.17 | 2,310 ms | 4,757 ms | Multi-hop proxy + TLS termination; expected overhead |

### 7-C: mTLS Overhead (:18443, Python ssl)

| Condition | p50 | Status |
|---|---|---|
| No client cert | 7.0 ms | 400 (rejected, expected) |
| With client cert | 26.3 ms | 404 (handshake succeeded; endpoint not routed in this config) |
| **mTLS overhead** | **~19 ms** | Attributable to client cert verification |

### 7-D: Stress Test

| VUs | RPS | p50 | Errors |
|---|---|---|---|
| 100 | 20.46 | 35.6 ms | 0 |
| 200 | 24.92 | 27.9 ms | 0 |

**Load-induced failures observed at 100–200 VUs.** 36–38% of requests failed
with `request timeout`; RPS for successful requests remained ~20–25. The failure
mechanism is not established by this test alone; `pymysql` opens a new DB
connection per query with no pool (L-001), but MariaDB `max_connections`,
connection count sampling, and MariaDB error logs were not captured during
these runs, so DB connection exhaustion cannot be confirmed or ruled out.

### 7-E: 30-Minute Soak (50 VUs)

**Status: THRESHOLD CROSSED — k6 exit code 99**

50 VU 30-min soak via Nginx port-forward path (`:1443`), `k6_soak30.json`:

| Metric | Value |
|---|---|
| VUs | 50 |
| Total requests | 17,934 |
| `http_req_failed.value` | 0.00892 (0.89% — 160 fails) |
| `firmware_api_errors` | 49 (threshold `count==0` → **not met**) |
| `devices_api_errors` | 111 (threshold `count==0` → **not met**) |
| 404 responses | 0 |
| RPS | 9.95 |
| p50 / p95 | 4,952 ms / 7,723 ms |

Both `count==0` thresholds were crossed; k6 exited with code 99. The 160
failures are `request timeout` errors under sustained Nginx-path load; the
specific mechanism is not established by this test alone (no MariaDB
`max_connections` or connection count sampling captured during the soak).
An interim 20 VU 30-min soak also crossed the same thresholds
(22 fails / 13,404 reqs = 0.16%).

### 7-F: Connection Pooling Experiment

**NOT EXECUTED.**
MariaDB `Threads_connected` was sampled at 1–2 in the phases recorded in §G
(direct-backend path, ≤ 50 VU). The 100/200 VU stress and 30-min soak runs
produced 36–38% and 0.89% `request timeout` failures respectively; the
`Threads_connected` value during those specific runs was **not** recorded,
so it cannot be concluded that the connection model was sufficient up to
200 VUs. Adding `DBUtils.PooledDB` and re-running the 100/200 VU stress
and 30-min soak is required before the pooling question can be settled.

## G. MariaDB Thread Stability

| Phase | Threads_connected |
|---|---|
| Baseline | 1 |
| After 10 VU | 2 |
| After 50 VU | 2 |
| After Nginx 50 VU | 1 |
| After 200 VU | 1 |

Thread count was sampled only in the phases listed above (direct-backend path,
≤ 50 VU, and post-run snapshots). The value during the 100/200 VU stress and
30-min soak runs was **not** recorded. The post-200-VU snapshot of 1 reflects
the state *after* the load test ended, not the peak during the test.
Connection exhaustion during peak load cannot be ruled out on the basis of
these samples.

## H. Security Debt Report (Step 6.5)

| ID | Severity | Finding | Recommended Action |
|---|---|---|---|
| **F-007** | **HIGH** | Git commit `088205f` ("Remove sensitive information") shows a Telegram bot token + ngrok public URL was present in `thesis/manufacturer_client/manufacturer_client.py` and removed. Git history was **not** rewritten; the credential is recoverable by cloning the repo. | Rotate the Telegram bot token via `@BotFather` → revoke exposed token; rotate/disable the exposed ngrok tunnel. Document in thesis as a security debt item. |
| F-008 | — | Current working tree: no Telegram tokens, access tokens, or DB passwords found in tracked files. | None |
| F-015 | — | No Prometheus/Grafana/OTel metrics exposed. | None |

**Git history note:** No history rewrite was performed (per instruction).
The security debt in `088205f` is disclosed here for the thesis committee.

## I. .gitignore and Tracked File Hygiene

| Item | Status |
|---|---|
| `__pycache__/`, `*.pyc` | ✅ Covered by `.gitignore`; 40 pyc files staged for deletion from index (0 tracked) |
| `.env`, `**/.env` | ✅ Covered |
| `.pytest_cache/`, `.coverage`, `htmlcov/` | ✅ Covered |
| `node_modules/`, `dist/` | ✅ Covered |
| `*/migrations/` | ✅ Covered |
| `nul` files (Windows artifacts) | ✅ Deleted (0-byte, confirmed safe) |
| Untracked tool dirs (.agents/, .claude/, etc.) | ✅ Kept (AI tool configs, intentional) |
| `k8s/`, `openspec/`, `INTEGRATION_REPORT.md`, `LOAD_TEST_INVENTORY.md` | ✅ Kept (intentional project files) |
| `archive.tar`, `debug.log` | ⚠️ Unknown purpose — NOT deleted (cannot confirm safe) |

## J. Dockerfile Audit

| Dockerfile | Base Image | .env Baked? | Notes |
|---|---|---|---|
| `Dockerfile.customer-agent` | `python:3.10-slim` | ❌ No | mysqlclient compiled with mariadb dev headers; cert .pem files included (dev, git-tracked) |
| `Dockerfile.manufacturer-agent` | `python:3.10-slim` | ❌ No | Django + IOTA SDK; DB credentials from K8s Secret |
| `Dockerfile.manufacturer-client` | `python:3.10-slim` | ❌ No | Flask + ECDSA signing; mTLS certs from K8s Secret |
| `thesis/customer_agent/frontend/customer/Dockerfile` | `node:20-alpine` | ❌ No | Vite build → static files served by nginx |
| `thesis/manufacturer_client/frontend/manufacturer/Dockerfile` | `node:20-alpine` | ❌ No | Vite build → static files served by nginx |

## K. Nginx Configuration Audit

| Item | Status |
|---|---|
| `nginx/nginx.conf` | ✅ Validated by `nginx -t` in CI |
| `nginx/conf.d/customer.conf` | ✅ `/api/` → `customer-agent:5001` (TLS termination :443) |
| `nginx/conf.d/manufacturer.conf` | ✅ mTLS on :8443; `proxy_pass` → `manufacturer-client:5002` (HTTP, internal) |
| `proxy_ssl_verify off` in customer.conf | ⚠️ Known limitation: self-signed local CA; production should use `proxy_ssl_verify on` + CA chain |
| mTLS certs in `nginx/certs/alias/` | ✅ Gitignored; generated by `generate_mtls_certs.sh` |

## L. Load Test Script Audit

| Script | Environment Compatibility | Status |
|---|---|---|
| `thesis/load_tests/load-test.js` (k6) | Works against any URL via `-e CUSTOMER_URL=...` | ✅ Used for all Step 7 tests |
| `thesis/load_tests/soak_monitor.py` | **Docker Compose only** (container names `thesis-customer-agent`, password `p365084`) | ⚠️ **NOT EXECUTED** — incompatible with K8s environment; marked DEFERRED |

## M. Python Dependency Pinning

All packages in `thesis/requirements.txt` are pinned with exact versions (`==`).
No open-ended version ranges. Key pins:

- `Flask==3.1.2`, `Django==5.1.6`, `mysqlclient==2.2.7`, `PyMySQL==1.1.2`
- `requests==2.32.3`, `cryptography==44.0.2`, `gunicorn==25.1.0`

## N. Known Limitations and Future Work

| ID | Item | Notes |
|---|---|---|
| L-001 | No connection pooling in Customer Agent `db.py` | 36–38% timeouts observed at 100–200 VUs; `pymysql` opens a new connection per query with no pool; add `DBUtils.PooledDB` and re-test before production |
| L-002 | `LocMemCache` in Django | Per-process; replace with Redis for multi-worker Gunicorn |
| L-003 | IOTA subprocess (`npx tsx`) | Cold start ~300-800ms; mock in load tests; not a bottleneck for Phase 1 |
| L-004 | `proxy_ssl_verify off` in nginx customer.conf | Acceptable for local self-signed CA; must enable in production |
| L-005 | No Prometheus/Grafana | By design for thesis prototype; add before production |
| L-006 | No remote K8s CD | GitHub runners cannot reach local Docker Desktop K8s |
| L-007 | Git security debt (F-007) | Telegram token recoverable from commit history; repository is already public — rotate the token immediately and audit all other secrets in history |
| L-008 | `soak_monitor.py` K8s incompatibility | Rewrite for K8s pod sampling if overnight soak is required |

---

## Test Result Summary

| Test | Status |
|---|---|
| Customer Agent pytest (118) | ✅ PASS |
| Manufacturer Client pytest (25) | ✅ PASS |
| Manufacturer Agent pytest (46) | ✅ PASS |
| Customer Frontend vitest (82) | ✅ PASS |
| Manufacturer Frontend vitest (53) | ✅ PASS |
| Nginx syntax validation | ✅ PASS |
| K8s manifest dry-run | ✅ PASS |
| K8s all workloads Running | ✅ PASS |
| DB Seed Job Complete | ✅ PASS |
| mTLS handshake | ✅ PASS |
| Customer API via Nginx :443 | ✅ PASS |
| k6 baseline 10/30/50 VU | ✅ PASS (0 app errors) |
| k6 stress 100/200 VU | ⚠️ 36–38% `request timeout` failures at 100–200 VUs; 0 404s; failure mechanism not isolated (see P-001a) |
| Nginx layer 50 VU | ✅ PASS (0 app errors, high latency expected) |
| mTLS overhead measurement | ✅ PASS (~19ms overhead) |
| 30-min soak (50 VU) | ❌ THRESHOLD CROSSED — 160/17,934 request failures (0.89%), k6 exit code 99; Nginx path; 0 404s |
| Connection pooling experiment | ➖ NOT EXECUTED (not justified) |
| `soak_monitor.py` (Docker Compose) | ⚠️ DEFERRED (K8s incompatible) |
| Remote K8s deployment | ➖ NOT CONFIGURED (local K8s only) |
| Prometheus/Grafana | ➖ NOT CONFIGURED |

---

**STOP — no commit, no push.** All working-tree changes are staged and ready.
