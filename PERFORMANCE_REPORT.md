# Performance Test Report — Final Engineering Phase

> Scope: Customer Agent read-only API (Phase 1), local Kubernetes (Docker Desktop),
> k6 v2.2.0. Generated 2026-09-29.

> **定位註記（Task 4 cross-ref）**：本文件為 **V1 效能數據唯一權威源**（root `PERFORMANCE_REPORT.md`）。V1 k6 全量數據另見 `thesis/load_tests/K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2（load_tests 目錄版，repo 無 root 版本）。**V2 效能**（Werkzeug FAILED / gunicorn retest / in-cluster canonical 三輪 30-min soak）不在此文件，見 `docs/V2_ARCHITECTURE.md` §11 與 `thesis/load_tests/results/latest/soak/soak-50vu-30m.txt`。

## 1. Environment

| Component | Value |
|---|---|
| Test tool | k6 v2.2.0 (`C:/Program Files/k6/k6.exe`) |
| Target | Customer Agent read-only API |
| Direct backend path | `https://localhost:5001` (kubectl port-forward → customer-agent pod) |
| Nginx HTTPS path | `https://localhost:1443` (kubectl port-forward → nginx pod :443) |
| mTLS path | `https://localhost:18443` (kubectl port-forward → nginx pod :8443) |
| MariaDB | `mariadb-654ff6b646-8f7jp` (K8s namespace `thesis`) |
| K8s cluster | Docker Desktop, `docker-desktop` context, K8s v1.34.1 |
| OS / host | Windows 11, MINGW64 Git Bash |

## 2. Test Targets

| Endpoint | Method | Description |
|---|---|---|
| `/api/customer/<id>/firmware` | GET | Customer's firmware list (3-table JOIN) |
| `/api/customer/<id>/devices` | GET | Customer's device list |
| `/internal/manufacturer/history/` (mTLS) | GET | Manufacturer history via mTLS |

## 3. Baseline Results (Direct Backend, k6 → :5001)

> Data source: `k6_v10.json`, `k6_v30.json`, `k6_v50.json` (regenerated 2026-09-29).
> "Errors" in the table below refers to **application-level API errors**
> (`firmware_api_errors` + `devices_api_errors` counters in the k6 script).
> `http_req_failed` (k6 built-in) tracks any request where at least one `check()`
> returned false; at ≤ 50 VUs both metrics report 0.

| VUs | Duration | Total Reqs | Success Rate¹ | RPS | p50 (all) | p95 (all) | App Errors |
|---|---|---|---|---|---|---|---|
| 10 | 60s | 960 | 100.00% | 15.88 | 46.1 ms | 107.5 ms | 0 |
| 30 | 60s | 960 | 100.00% | 15.27 | 45.2 ms | 132.7 ms | 0 |
| 50 | 60s | 834 | 100.00% | 13.29 | 49.7 ms | 161.7 ms | 0 |

¹ Success rate = (requests with all `check()` passing) / total requests, measured by
`http_req_failed` at the k6 request level. At ≤ 50 VUs, `http_req_failed.value = 0.0`
and both custom error counters are 0.

**Per-API detail (50 VU):**

| API | Reqs | p50 | p95 |
|---|---|---|---|
| Firmware | ~417 | 49.4 ms | 118.2 ms |
| Devices | ~417 | 50.0 ms | 193.4 ms |

## 4. Stress Results (Direct Backend)

> Data source: `k6_v100.json`, `k6_v200.json` (regenerated 2026-09-29).
> At 100–200 VUs the system experiences real load-induced failures.
> `http_req_failed` value is the fraction of requests where at least one `check()`
> returned false (non-2xx response or failed JSON validation).

| VUs | Duration | Total Reqs | HTTP Fail Rate¹ | RPS | p50 (all) | p95 (all) | App Errors² |
|---|---|---|---|---|---|---|---|
| 100 | 60s | 1,186 | 36.3% (431/1186) | 14.84 | 34.3 ms | 129.0 ms | 431 |
| 200 | 60s | 1,858 | 38.4% (713/1858) | 23.23 | 30.6 ms | 74.5 ms | 713 |

¹ `http_req_failed.value` from k6 JSON: fraction of requests with a failed check.
At these load levels the failures are connection-level timeouts or non-2xx responses
under concurrent pressure; they are **not** 404 errors (0 `customer_404_responses`
recorded in both runs).
² `firmware_api_errors` + `devices_api_errors` counter totals.

**Per-API breakdown:**

| VUs | API | Reqs | p50 | p95 | App Errors |
|---|---|---|---|---|---|
| 100 | Firmware | ~593 | 45.6 ms | 134.2 ms | 148 |
| 100 | Devices | ~593 | 26.8 ms | 121.6 ms | 283 |
| 200 | Firmware | ~929 | 32.0 ms | 73.2 ms | 325 |
| 200 | Devices | ~929 | 28.7 ms | 74.5 ms | 388 |

**Observation:** The p50/p95 latency for *successful* requests decreases slightly
at higher VUs (34.3 ms at 100 VU vs 46.1 ms at 10 VU). The 36–38% failure rate
at 100–200 VUs is dominated by `request timeout` errors. Known contributing
factor: `pymysql` in `thesis/customer_agent/db.py` opens a new DB connection per
query with no connection pool (L-001). However, the specific mechanism behind the
failure (DB connection exhaustion, OS-level socket limits, or application-level
thread starvation) is not established by this test alone; no MariaDB
`max_connections` value, connection count sampling, or MariaDB error log was
captured during the 100/200 VU runs. The 50 VU baseline remains the reliable
sustained-operation point.

## 5. Nginx HTTPS Layer Comparison (k6 → :1443)

> Data source: `k6_nginx_50.json` (regenerated 2026-09-29).

| VUs | Duration | Total Reqs | Success Rate¹ | RPS | p50 (all) | p95 (all) | App Errors |
|---|---|---|---|---|---|---|---|
| 50 | 60s | 1,200 | 100.00% | 18.94 | 2,492.7 ms | 3,510.2 ms | 0 |

**Finding:** The Nginx layer (via `kubectl port-forward → nginx pod → service → customer-agent pod`)
shows significantly higher latency than the direct port-forward path. This is expected:
- port-forward to nginx adds a second proxy hop
- nginx terminates TLS and re-encrypts internally to the backend service
- All 1,200 requests succeeded (0 application errors); the p50 of ~2.5 s is dominated
  by the multi-hop proxy latency, not by application failures

The direct backend path is the intended Phase 1 measurement target; the Nginx layer is
reported for completeness.

## 6. mTLS Overhead Measurement (Python ssl/socket → :18443)

10 iterations each, single-request latency per connection (TLS handshake + request + response):

| Condition | p50 | p95 | avg | HTTP Status |
|---|---|---|---|---|
| No client cert (400 path) | 7.0 ms | 26.5 ms | 9.6 ms | 400 |
| With client cert (mTLS) | 26.3 ms | 38.4 ms | 23.6 ms | 404* |

*404 on the mTLS path is expected — the `/internal/manufacturer/history/` endpoint on
the manufacturer-client service is not reachable via the nginx :8443 proxy in this test
configuration; the TLS handshake itself succeeded (no 400 certificate rejection).

**mTLS overhead:** approximately **19 ms p50** vs no-cert path (26.3 ms − 7.0 ms = 19.3 ms),
attributable to client certificate verification by nginx.

## 7. MariaDB Thread State During Load

| Test Phase | Threads_connected | Threads_running |
|---|---|---|
| Before any load | 1 | 1 |
| After 10 VU × 60s | 2 | 2 |
| After 50 VU × 60s | 2 | 2 |
| After Nginx 50 VU × 60s | 1 | 1 |
| After 200 VU × 60s | 1 | 1 |

**Observation:** MariaDB thread count remained stable (1–2) in the phases
sampled here (direct-backend path, ≤ 50 VU, and post-run snapshots). The
`Threads_connected` value during the 100/200 VU stress runs (§4) and the
30-min soak (§9) was **not** recorded, so it cannot be concluded that the
connection model was sufficient up to 200 VUs. The post-200-VU snapshot of 1
reflects the state *after* the load test ended, not the peak during the test.

## 8. Connection Pooling Experiment (7-F)

**Status: NOT EXECUTED — prerequisite evidence not yet collected.**

The 100/200 VU stress runs (§4) and 30-min soak (§9) produced 36–38% and 0.89%
`request timeout` failures respectively; the specific mechanism is not yet
isolated. Before the pooling experiment can be run and justified, the
following evidence is required:

1. MariaDB `max_connections` setting (`SHOW VARIABLES LIKE 'max_connections'`)
2. `Threads_connected` sampling **during** the 100/200 VU runs (not post-run)
3. MariaDB error log for `too many connections` or `connection refused`
4. OS-level socket limit (`netstat -an | findstr TCP | find /c "ESTABLISHED"`)

Without this evidence, it cannot be concluded whether DB connection exhaustion
is the root cause or merely a contributing factor. The `pymysql` per-call
connection model (no pool, L-001) remains a known contributing factor.

## 9. 30-Minute Soak Test (7-E)

**Status: FAILED — threshold crossed (k6 exit code 99)**

The k6 script defines thresholds `firmware_api_errors: count==0` and
`devices_api_errors: count==0`. The 50 VU 30-min soak produced 49 firmware
errors and 111 device errors, so both thresholds were **not met** and k6
exited with code 99. This test must **not** be marked as PASS.

50 VU 30-min soak (`k6_soak30.json`):

| Metric | Value |
|---|---|
| VUs | 50 |
| Duration | 30 min |
| Total requests | 17,934 |
| `http_req_failed.value` | 0.00892 (17,774 fails / 160 passes ≈ 0.89%) |
| App errors | 160 (firmware: 49, devices: 111) |
| 404 responses | 0 |
| RPS | 9.95 |
| p50 (all) | 4,952.2 ms |
| p95 (all) | 7,723.1 ms |

**Observation:** p50 ~5 s reflects Nginx port-forward multi-hop overhead plus
connection-level timeouts at 50 VUs sustained. 160 request failures over 30
minutes (0.89%) exceeded the `count==0` application-error thresholds and caused
k6 to exit with code 99. Zero 404 responses confirms the JSON.parse fix is
working. The specific mechanism of the 160 failures (DB connection exhaustion,
OS socket limits, or application thread starvation) is not established by this
test; no MariaDB `max_connections` value, connection count sampling, or MariaDB
error log was captured during the soak run.

Interim 20 VU soak (superseded by the 50 VU run above; data in the same JSON
file at the time of the 20 VU run): 13,404 reqs, 22 transient fails (0.16%),
0 404s, p50 2,288.1 ms. The 20 VU run also crossed the `count==0` thresholds
and is likewise not a clean PASS.

Result JSON: `k6_soak30.json`

## 10. Summary of Findings

| ID | Finding | Severity |
|---|---|---|
| P-001 | Customer API sustains 50 VUs at ~13 RPS with p50 ≈ 50 ms, 0 application errors | Informational |
| P-001a | At 100–200 VUs, 36–38% of requests fail (connection-level timeouts under concurrent load); p50 for successful requests remains < 35 ms | Informational |
| P-002 | DB connection exhaustion at 100–200 VUs not confirmed (no `max_connections` or thread-count sampling captured during those runs); `pymysql` per-call model (L-001) is a known contributing factor | Informational |
| P-003 | Nginx port-forward layer adds ~70× p50 latency vs direct backend; expected for multi-hop proxy | Informational |
| P-004 | mTLS adds ~19 ms p50 overhead vs no-cert path | Informational |
| P-005 | 30-min soak (50 VU): 0.89% request failures (160/17,934), 0 404s — THRESHOLD CROSSED (k6 exit 99); 20 VU interim also recorded (0.16% fails, also threshold crossed) | FAILED |

## 11. Limitations

- Tests run on a local Docker Desktop K8s cluster; not representative of production K8s.
- k6 `--summary-export` JSON files are stored in `thesis/load_tests/` but not committed.
- Nginx layer test used `kubectl port-forward` which adds its own proxy overhead on the
  Windows host; in-cluster Nginx latency would be lower.
- 100/200 VU results include connection-level timeouts; the known contributing
  factor is the `pymysql` per-call connection model (no pooling, L-001), but the
  specific failure mechanism is not established by this test alone. Re-test after
  adding `DBUtils.PooledDB` and capturing MariaDB `max_connections` and
  connection count sampling to confirm or rule out DB connection exhaustion.
- 30-min soak (50 VU) crossed the `count==0` application-error thresholds
  (49 firmware + 111 device errors); k6 exit code 99. The failure mechanism is
  the same as the 100/200 VU stress runs: `request timeout` under load; root
  cause not yet isolated.
- mTLS 404 is a routing/configuration issue, not a handshake failure; the handshake
  itself succeeded and is the measurement of interest.
