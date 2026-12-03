# Load Test Inventory & Performance Baseline

> This document catalogs the endpoints under load test consideration, known performance
> concerns discovered during code review, and the CI/nightly test stratification strategy.
> Intended readers: thesis committee (methodology appendix) and development team.

> **定位註記（Task 4 cross-ref）**：本文件為 **load test 端點清單與 methodological 分級策略**（非效能結果文件）。k6 效能結果文件索引另見 `thesis/load_tests/K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §3（V2 三輪 30-min soak 證據路徑）與 `thesis/load_tests/README.md`；V1 權威源為 `PERFORMANCE_REPORT.md`。

## 1. Load Test Targets by Service

### 1.1 Customer Agent (Flask, port 5001)

| Endpoint | Method | DB Query Pattern | Notes |
|---|---|---|---|
| `/api/customer/<id>/firmware` | GET | `customer_exists` + `get_firmware_records_by_customer_id` (3-table JOIN) | 2 round trips; no DB pooling |
| `/api/customer/<id>/devices` | GET | `customer_exists` + `get_devices_by_customer_id` | 2 round trips |
| `/register_device` | POST | `update_device_ip_by_mac` (single UPDATE) | High frequency under device registration storm |
| `/report_update` | POST | `get_device_by_ip` + `mark_device_updated` | 2 round trips; called on every OTA completion |
| `/download_firmware` | GET | `get_firmware_by_version` (LFS binary) | I/O-bound; large BLOB transfer |
| `/webhook` | POST | Telegram notify + `get_customer_chat_info` | External Telegram API dependency |

**Baseline assumption:** `get_db_connection()` creates a new PyMySQL connection per call.
Under concurrent load, connection creation/teardown will dominate latency. Target RPS for
initial load test: **50 concurrent VU (virtual users), 2 min duration** — measure p50/p95/p99
latency and error rate before adding DB connection pooling.

### 1.2 Manufacturer Agent (Django, port 8000)

| Endpoint | Method | Notes |
|---|---|---|
| `/upload_firmware/upload/` | POST | Submits to IOTA testnet via `npx tsx` subprocess; inherently slow (~2–5 s) |
| `/upload_firmware/history/` | GET | `select_related('metadata_id')` already avoids N+1; paginated |
| `/transfer_firmware/request_download/` | POST | `generate_signed_url` writes to LocMemCache; asymmetric crypto verify |
| `/transfer_firmware/download_firmware/` | GET | FileResponse of LFS binary; token from cache |

**Baseline assumption:** `npx tsx` subprocess for IOTA calls is the dominant latency source.
Load test should **mock IOTA** (see §3) to isolate HTTP-layer performance from network latency.

### 1.3 Manufacturer Client (Flask, port 5001)

| Endpoint | Method | Notes |
|---|---|---|
| `/internal/manufacturer/upload` | POST | Proxies to Django agent; signs with ECDSA private key |
| `/internal/manufacturer/history/` | GET | Proxies to Django agent |

These are internal; not direct load targets.

## 2. Known Performance Concerns (from code review)

### 2.1 No DB Connection Pooling (Customer Agent)
`thesis/customer_agent/db.py` → `get_db_connection()` opens a fresh `pymysql.connect()` per
function call. Under load this causes:
- TCP handshake + TLS (if enabled) overhead per query
- No connection reuse; `max_connections` on MariaDB will be exhausted quickly
- **Recommended fix:** `DBUtils.PooledDB` or `mysqlconnector.pooling`

### 2.2 Double-Query Pattern in Customer Routes
`customer_firmware()` and `customer_devices()` first call `customer_exists(customer_id)`
(1 query) then call the main query (1 query). Under high concurrency this doubles DB
pressure. **Fix:** inline the existence check as a LEFT JOIN or pre-check in the same
connection.

### 2.3 IOTA Subprocess Latency
`submit_firmware.ts` runs `npx tsx` in a subprocess. The Node.js cold start (~300–800 ms)
plus testnet API round-trip dominates. For load testing, mock at the subprocess boundary.

### 2.4 LocMemCache (Single-Process)
`settings.py` uses `django.core.cache.backends.locmem.LocMemCache`. This is per-process;
if Gunicorn with multiple workers is used, each worker has its own cache. For the thesis
prototype this is acceptable; for multi-worker deployment, replace with Redis.

### 2.5 MariaDB Index Verification Needed
`docker/initdb/01_schemas.sql` only creates the database and user; the actual table schemas
are created by Django migrations (`call_command("migrate")`) at container startup.
Key indexes to verify:
- `customer_device(customer_id, manufacturer_id, device_type)` — composite FK
- `firmwaremetadata(manufacturer_id, device_type, firmware_version)` — unique constraint?
- `customer(customer_id)` — PK

Run `SHOW INDEX` in the MariaDB container before load test to confirm.

## 3. CI vs Nightly Test Stratification

| Layer | Trigger | Tools | Scope |
|---|---|---|---|
| **Unit tests** | Every PR | `pytest` (customer_agent, manufacturer_client, manufacturer_agent) + `vitest` (frontends) | Fast (< 5 min); mock IOTA, mock DB (in-memory MariaDB service) |
| **Integration** | Nightly / manual | `docker compose up` + E2E script (mTLS handshake, upload → history → download) | Real MariaDB, real nginx; IOTA mocked |
| **Load test** | Nightly / manual | `k6` (preferred) or `locust` | Targets §1.1–§1.3; baseline p50/p95/p99; mock IOTA subprocess |
| **IOTA testnet** | Nightly only | Real `npx tsx` calls to `api.testnet.iota.cafe` | Verify on-chain event creation; not part of PR gate |

**Rationale:** IOTA testnet availability is not guaranteed on GitHub Actions. Keeping real
testnet calls out of the PR gate avoids flaky CI. The nightly job can retry or skip with a
log entry when testnet is unreachable.

## 4. Recommended k6 Script Skeleton

```js
// load-test.js (to be committed under thesis/load_tests/)
import http from 'k6/http';
import { check, group } from 'k6';

export const options = {
  vus: 50,
  duration: '2m',
  thresholds: {
    http_req_duration: ['p(95)<800'],   // < 800 ms at p95
    http_req_failed: ['rate<0.02'],     // < 2% error rate
  },
};

const BASE_CUSTOMER = 'https://localhost:443/api'; // via nginx
const BASE_AGENT    = 'http://localhost:8000';     // direct (no mTLS in Docker mode)

export default function () {
  group('customer_agent', () => {
    const r1 = http.get(`${BASE_CUSTOMER}/firmware`, {
      // customer_id placeholder; use real seeded value
    });
    check(r1, { 'customer firmware 200': (r) => r.status === 200 });
  });

  group('manufacturer_agent', () => {
    const r2 = http.get(`${BASE_AGENT}/upload_firmware/history/`);
    check(r2, { 'history 200': (r) => r.status === 200 });
  });
}
```

> **Note:** `customer_id` should come from a seeded fixture. The k6 script must run inside
> the Docker network (or on the host with port-mapped ports) to reach nginx:443 and
> agent:8000.

## 5. Acceptance Criteria (Baseline)

| Metric | Target |
|---|---|
| p50 latency (customer routes, no IOTA) | < 100 ms |
| p95 latency (customer routes, no IOTA) | < 300 ms |
| p99 latency (history/upload, no IOTA) | < 500 ms |
| Error rate (4xx/5xx) | < 1 % |
| MariaDB connections | < 50 at peak |
| k6 script (50 VU, 2 min) | No OOM, no MariaDB `max_connections` exhaustion |

## 6. Follow-up Actions (not in current CI)

1. Add `DBUtils.PooledDB` to `customer_agent/db.py` → re-run load test to measure improvement.
2. Inline `customer_exists` into the main query to remove the double round-trip.
3. Verify MariaDB indexes with `EXPLAIN` on the 3-table JOIN in `get_firmware_records_by_customer_id`.
4. Add `k6` script under `thesis/load_tests/` and wire into `.github/workflows/load-test.yml`.
5. For the thesis, record before/after numbers for the pooling and double-query fixes.
