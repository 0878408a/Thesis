# K6 Load Tests Consolidated Evidence

Source root: `thesis/load_tests/`
Generated: 2026-10-25 (initial) · Phase 5 consolidation: 2026-11-06

## 0. Directory Structure (post-Phase-5)

```
thesis/load_tests/
├── K6_LOAD_TESTS_CONSOLIDATED_REPORT.md   # 本報告
├── SHA256_MANIFEST.json                   # 歷史基準（67 檔，2026-11-06 清理前）
├── SHA256_MANIFEST_CURRENT.json           # 目前目錄（61 筆，排除自身；目錄共 62 檔）
├── CLEANUP_RECORD.md / .json              # 11 筆移除紀錄
├── README.md
├── load-test.js
├── manufacturer-history-test.js           # 權威版（git 追蹤；scripts/ 複製亦為 git 追蹤，保留待 git 決策）
├── k6-summary.json                        # 自訂摘要（retest 成功輪）
├── v2_k6_soak30.json                      # k6 原生（FAILED 輪）
├── baseline_soak30.out                    # 保留：Werkzeug-era 大檔
├── retest_soak30.out                      # 保留：retest 成功輪
├── soak_monitor.py / soak_log.csv         # 監控腳本與數據（未追蹤）
├── scripts/
│   ├── manufacturer-history-test.js       # 保留並標記（與 root 版 SHA256 相同；兩者皆 git 追蹤）
│   ├── manufacturer-soak-test.js          # 保留
│   └── manufacturer-upload-test.js        # 保留
└── results/
    ├── v1/  (7 k6 native JSON)
    ├── v2/  (19：7 JSON + 4 .md + 10 .out；archive/ 已移除)
    └── latest/ (COMPARISON.md + hpa/ + short/ + soak/)
```

> **Phase 5 結果**：移除 10 組經 SHA256 確認、且為 git **未追蹤**的 1:1 複製副本（`results/archive/**` 的 10 個 .out）。另 1 組 JS 複製（`manufacturer-history-test.js` ↔ `scripts/manufacturer-history-test.js`）因**兩份皆 git 追蹤**，本階段禁止 git 寫入，故保留兩份並標記為重複，待 git 層級決策。大型 .out 與三份不同輪次 Soak 全數保留原檔，未複製、未合併。明細見 §8 與 `CLEANUP_RECORD.md`。

## 1. Test Version & Phase Summary

All results are from **in-cluster K8s** execution (manufacturer-k6 pod → Nginx `https://nginx:8443` mTLS), not port-forward.

### Experiment Phases

| Phase | Description | Key File(s) |
|---|---|---|
| V1 (Sept 2025) | Initial baseline, port-forward + single-worker Werkzeug | `results/v1/k6_*.json` |
| V2 Gunicorn Fix | Gunicorn multi-worker + Nginx plain-HTTP (Customer Agent) | `results/v2/k6_*.json`, `gunicorn-fix-report.md` |
| Before / Phase 1 / Phase 2 | Manufacturer Agent: Werkzeug single-worker → Gunicorn 2-worker → Async IOTA worker | `results/v2/manufacturer-*.out`（權威工作層；`results/archive/` 複製副本已於 Phase 5 移除，見 §8） |
| V2 Next Phase Baseline | 250m CPU limit baseline + 350m experiment + re-run (Oct 2026) | `results/v2/v2-next-phase-*.out`, `v2-next-phase-baseline.md` |
| V2 Soak (30-min, 50 VU) | Canonical 30-min soak, 0% failures, HPA 4 replicas | `results/latest/soak/soak-50vu-30m.txt`, `v2_k6_soak30.json` |
| HPA 1→3 Demo | Profile B HPA rescale demo | `results/latest/hpa/*` |

## 2. K6 JSON Raw Results (independent, not merged)

### V1 — Customer Agent, port-forward (Sept 2025) — k6 原生 JSON（top keys `metrics`/`root_group`）

所有 V1 檔案同為 k6 原生 schema。VU 取自 `metrics.vus_max.value`（非檔名推定）。
`http_req_failed` 於此 schema 中為「HTTP 請求失敗」率：`value` 與 `passes/(passes+fails)` 完全吻合，
故可直接讀取 `value`；`thresholds` 只掛在 `*_api_errors` 與分 endpoint 的 `http_req_failed{endpoint:...}` 上，與 HTTP 失敗語義不同。

| File | VU (`vus_max.value`) | `http_reqs.count` | RPS (`rate`) | `http_req_duration` avg/med/p95/max (ms) | p99 | `http_req_failed` passes/fails → rate (`value`) |
|---|---|---|---|---|---|---|
| `results/v1/k6_v10.json` | 10 | 960 | 15.88 | 54.43 / 46.06 / 107.55 / 350.84 | 未提供 | 0/960 → **0.00%** |
| `results/v1/k6_v30.json` | 30 | 960 | 15.27 | 57.34 / 45.20 / 132.68 / 531.66 | 未提供 | 0/960 → **0.00%** |
| `results/v1/k6_v50.json` | 50 | 834 | 13.29 | 64.81 / 49.66 / 161.65 / 436.50 | 未提供 | 0/834 → **0.00%** |
| `results/v1/k6_v100.json` | 100 | 1186 | 14.84 | 42.66 / 34.28 / 129.04 / 573.33 | 未提供 | 431/755 → **36.34%** |
| `results/v1/k6_v200.json` | 200 | 1858 | 23.23 | 28.74 / 30.63 / 74.48 / 226.38 | 未提供 | 713/1145 → **38.37%** |
| `results/v1/k6_nginx_50.json` | 50 | 1200 | 18.94 | 2478.12 / 2492.65 / 3510.19 / 4419.62 | 未提供 | 0/1200 → **0.00%** |
| `results/v1/k6_soak30.json` | 50 | 17934 | 9.95 | 5009.48 / 4952.19 / 7723.10 / 10328.31 | 未提供 | 160/17774 → **0.89%** |

> **k6 指標語義對照（本專案 schema）**：
> - **HTTP request failure**：`metrics.http_req_failed.value`（= `passes/(passes+fails)`，`passes` 為 HTTP 失敗樣本數）。v10/v30/v50/nginx_50 為 0%，v100 36.34%、v200 38.37%、soak30 0.89%。
> - **API check failure**：`root_group.checks`（如 `firmware status 200` 的 passes/fails），屬業務 asserts 結果，與 HTTP 失敗是兩回事，本節不混列。
> - **Threshold**：`*_api_errors`（`count==0`）與 `http_req_failed{endpoint:...}`（`rate<0.05`）的 `thresholds` 旗標，僅在該指標有 threshold 時存在。以 `results/v1/k6_v10.json` 為例，其 `devices_api_errors`/`firmware_api_errors`（`count==0`）與兩端點 `http_req_failed{endpoint:...}`（`rate<0.05`）皆為 `false`；**語義對照：該端點 `http_req_failed.value=0` 實際上滿足 `rate<0.05`**，即 threshold 應判定為「通過」，但 JSON 中此 threshold 結果卻記為 `false`，屬 **k6 版本/格式怪異，標記 NEEDS REVIEW，不作詮釋**。
> - **p99**：本專案所有原生 k6 JSON 的 `http_req_duration` 只提供 avg/min/med/p(90)/p(95)/max，**未提供 p(99)** → 一律標「未提供」，不補造。
> - **測試 duration**：原生 k6 JSON **無** execution time / duration 欄 → 「JSON 未提供」；`k6_soak30.json` 的 30-min 僅依檔名與 V2 手寫摘要（`duration:"30m"`）推斷，屬**推測**而非 JSON 內建欄位。

### V2 — Customer Agent, Gunicorn fixed (Sept 2025) — 原生 JSON 與手寫摘要混存

| File | VU | 型別 / 說明 |
|---|---|---|
| `results/v2/k6_v10.json` | 10 (`vus_max`) | 原生 k6 JSON，in-cluster mTLS |
| `results/v2/k6_v30.json` | 30 | 原生 k6 JSON，in-cluster mTLS |
| `results/v2/k6_v50.json` | 50 | 原生 k6 JSON，in-cluster mTLS |
| `results/v2/k6_v100.json` | 100 (`vus_max`) | 原生 k6 JSON，in-cluster mTLS |
| `results/v2/k6_v200.json` | 200 | 原生 k6 JSON，in-cluster mTLS |
| `results/v2/k6_nginx_50.json` | 50 | 原生 k6 JSON，Nginx upstream test |
| `results/v2/k6_soak30.json` | 50（`vus` 欄） | **手寫摘要 JSON**（非 k6 原生；top keys `version`/`test`/`vus`/`duration`/`overall`…），結果 **FAILED**，`overall.overall_fail_rate`="21.1%"、`firmware_api.fail_rate`="20.6%"、`devices_api.fail_rate`="21.6%"、`rps`=9.02。不可描述為 truncated，除非另找直接證據。 |

### Root-level V2 Soak JSON（三份獨立紀錄，**不可合併為同一輪**）

| 檔案 | 型別 | 輪次 / 用途 | 關鍵欄位 |
|---|---|---|---|
| `v2_k6_soak30.json` (6,332B) | **k6 原生 JSON**（`metrics`/`root_group`） | V2 soak 50 VU（`vus_max`=50）—— **FAILED 輪** | `http_req_failed` 3467/12945 → value=0.2112（**21.1%**）；`http_reqs` count=16412 / rate=9.02；`checks["firmware status 200"]` 1691/8206=**20.61%**、`["devices status 200"]` 1776/8206=**21.64%** |
| `k6-summary.json` (908B) | **自訂摘要 JSON**（`target`/`per_api`/`global`） | V2 soak **另一輪成功測試** | `global.total_non_2xx`=0、`global.rps`=18.68、`global.p50_ms`≈2270.4、`per_api` customer_firmware/customer_devices 各 `errors`=0 |

**輪次判定（可追溯）：**
- `results/v2/k6_soak30.json`（手寫 FAILED 摘要）與 `v2_k6_soak30.json`（原生 FAILED 檔）為**同一 FAILED 輪**：兩者 total_http_requests=16412、total_failed=3467、RPS≈9.02、firmware 20.6%/devices 21.6% 完全吻合。
- `k6-summary.json` 與上述 FAILED 輪**不同**：其 0 non-2xx、18.68 RPS 與 `retest_soak30.out` 尾部摘要（requests=16847/endpoint、RPS 18.68、0% 錯、p50≈2270ms）吻合，且 `retest_soak30.out` 內含時間戳 2026-10-06T01:06:25→01:36:30（+08:00）；故 `k6-summary.json` 對應 **retest 成功輪**，**非** FAILED 輪。
- **不可合併**：FAILED 輪（A+B）與 retest 成功輪（C）是不同測試輪次；原報告 §2 將 `v2_k6_soak30.json` 與 `k6-summary.json` 併稱「Complete 30-min soak / 0% errors」為誤導，已修正。

## 3. Manufacturer Agent K6 Output Files

### Before (Werkzeug single-worker, 10/50/100 VU)
| File | VU | Duration |
|---|---|---|
| `results/v2/manufacturer-before-vu10.out` | 10 | 2m |
| `results/v2/manufacturer-before-vu50.out` | 50 | 2m |
| `results/v2/manufacturer-before-vu100.out` | 100 | 2m |

> Phase 5：原 `results/archive/before/` 1:1 複製副本已移除；`results/v2/` 為唯一權威來源。

### Phase 1 (Gunicorn 2-worker, 10/50/100 VU)
| File | VU | Duration |
|---|---|---|
| `results/v2/manufacturer-after-phase1-vu10.out` | 10 | 2m |
| `results/v2/manufacturer-after-phase1-vu50.out` | 50 | 2m |
| `results/v2/manufacturer-after-phase1-vu100.out` | 100 | 2m |

> Phase 5：原 `results/archive/phase1/` 1:1 複製副本已移除；`results/v2/` 為唯一權威來源。

### Phase 2 (Async IOTA worker + 30-min soak failure baseline)
| File | VU | Duration | Notes |
|---|---|---|---|
| `results/v2/manufacturer-after-phase2-vu10.out` | 10 | 2m | |
| `results/v2/manufacturer-after-phase2-vu50.out` | 50 | 2m | |
| `results/v2/manufacturer-after-phase2-vu100.out` | 100 | 2m | |
| `results/v2/manufacturer-after-phase2-soak30.out` | 50 | 30m | 0.33% failure (10× HTTP 500, 92 timeouts) |

> Phase 5：原 `results/archive/phase2/` 1:1 複製副本已移除；`results/v2/` 為唯一權威來源。

### V2 Next Phase Baseline (Oct 2026, in-cluster mTLS, 100 VU / 2m)
| File | VU | Description |
|---|---|---|
| `results/v2/v2-next-phase-baseline-vu100.out` | 100 | 250m CPU limit baseline: 1,744 req, 13.20 RPS, 1.26% fail, p95 18,116ms |
| `results/v2/v2-next-phase-limit350-vu100.out` | 100 | 350m CPU limit experiment: 1,535 req, 12.18 RPS, 8.01% fail (worse — reverted) |
| `results/v2/v2-next-phase-throttle-vu100.out` | 100 | CPU throttling measurement run |

## 4. Latest Short Tests (Oct 2026)

### Upload Path (fake ECDSA signature → 400 by design, measures DB write throughput)
| File | VU | Duration |
|---|---|---|
| `results/latest/short/upload-10vu-2m.txt` | 10 | 2m |
| `results/latest/short/upload-50vu-2m.txt` | 50 | 2m |
| `results/latest/short/upload-100vu-2m.txt` | 100 | 2m |

### History Path (read, in-cluster mTLS)
| File | VU | Duration | Result |
|---|---|---|---|
| `results/latest/short/history-100vu-2m.txt` | 100 | 2m | 3,385 req, 27.02 RPS, 0% fail, p95 7,525ms |

### Quick Smoke
| File | VU | Result |
|---|---|---|
| `results/latest/short/manufacturer-latest-vu10.out` | 10 | 3,022 req, 25.16 RPS, 0% fail, p50 296ms |
| `results/latest/short/manufacturer-latest-vu50.out` | 50 | (324B — summary only, truncated) |

## 5. V2 Soak (30-min, 50 VU) — Canonical Final Output

- **File**: `results/latest/soak/soak-50vu-30m.txt` (213,153B, complete)
- **Config**: 50 VU, 30-min, manufacturer-history-test.js, in-cluster mTLS
- **Results**: 45,664 req, 25.33 RPS, 0% failure, p50 1,555ms, p95 5,266ms, p99 8,913ms, max 14,138ms
- **Compared to Phase 2 soak** (`results/v2/manufacturer-after-phase2-soak30.out`): Phase 2 had 0.33% failure (10× HTTP 500, 92 timeouts); V2 soak: 0%
- **HPA**: Profile A maintained 4 replicas throughout

## 6. HPA Demo (Profile B: 1→2→3, Oct 2026)

- **File**: `results/latest/hpa/hpa-profile-b-summary.md` + supporting `.txt` files
- **Config**: min=1/max=3, CPU target 50%, k6 50 VU / 3min history load
- **Result**: 1→2 at +5m18s, 2→3 at +3m16s; all 3 pods 1/1 Running; 2,420 req, 0% fail, p50 3,299ms
- **Note**: `metrics-server` had intermittent `FailedGetResourceMetric` warnings (pre-existing issue, not V2 regression)

## 7. Baseline / Retest Soak (不同輪次，保留原檔)

- **`baseline_soak30.out`** (159,960,488B ≈ 152.6MB) — Werkzeug-era 30-min soak 完整 k6 progress + summary（Gunicorn 修復前 baseline）。
- **`retest_soak30.out`** (278,860B) — 30-min soak retest（**成功輪**）；與 `k6-summary.json` 同源（見 §2 輪次判定），含時間戳 2026-10-06T01:06:25→01:36:30(+08:00)。
- **`results/latest/soak/soak-50vu-30m.txt`** (213,153B) — §5 的 V2 正規最終 30-min soak（0% failure）。

> 三者雖皆為 30 分鐘 Soak，但屬**不同測試目標/輪次**，依規則保留原檔、未複製、未合併。

## 8. Duplicate File Groups (Phase 5 清理結果)

清理前盤點出 **11 組 SHA256 完全相同**的 1:1 副本。其中 **10 組 OUT**（`results/archive/**`）為 git **未追蹤**複製，依「保留 git 追蹤且被引用的權威來源，移除未追蹤複製」原則移除；**1 組 JS**（root ↔ scripts）因兩份**皆 git 追蹤**，本階段禁止 git 寫入，保留兩份並標記，留待 git 層級決策。所有被移除的 10 組 OUT 移除前皆驗證「移除路徑 SHA256 == 保留路徑 SHA256」。

### 已移除（10 筆 OUT，git 未追蹤複製）

| # | 保留權威來源 | 移除副本（已不存在） |
|---|---|---|
| 1 | `results/v2/manufacturer-before-vu10.out` | `results/archive/before/manufacturer-before-vu10.out` |
| 2 | `results/v2/manufacturer-before-vu50.out` | `results/archive/before/manufacturer-before-vu50.out` |
| 3 | `results/v2/manufacturer-before-vu100.out` | `results/archive/before/manufacturer-before-vu100.out` |
| 4 | `results/v2/manufacturer-after-phase1-vu10.out` | `results/archive/phase1/manufacturer-after-phase1-vu10.out` |
| 5 | `results/v2/manufacturer-after-phase1-vu50.out` | `results/archive/phase1/manufacturer-after-phase1-vu50.out` |
| 6 | `results/v2/manufacturer-after-phase1-vu100.out` | `results/archive/phase1/manufacturer-after-phase1-vu100.out` |
| 7 | `results/v2/manufacturer-after-phase2-vu10.out` | `results/archive/phase2/manufacturer-after-phase2-vu10.out` |
| 8 | `results/v2/manufacturer-after-phase2-vu50.out` | `results/archive/phase2/manufacturer-after-phase2-vu50.out` |
| 9 | `results/v2/manufacturer-after-phase2-vu100.out` | `results/archive/phase2/manufacturer-after-phase2-vu100.out` |
| 10 | `results/v2/manufacturer-after-phase2-soak30.out` | `results/archive/phase2/manufacturer-after-phase2-soak30.out` |

### 保留並標記（1 組 JS，git 已追蹤，留待 git 決策）

| 保留兩份 | 說明 |
|---|---|
| `manufacturer-history-test.js`（root）↔ `scripts/manufacturer-history-test.js` | SHA256 相同之 1:1 複製；兩者皆 git 追蹤。root 版被 `README.md` 與調查報告引用（傾向主要）。本階段禁止 git 寫入，故不單邊 `rm`，保留兩份並標記。 |

> 授權依據：`results/archive/` 原為「歷史保存層」、`results/v2/` 為「工作層」（本報告 §3 原注記）；`results/latest/COMPARISON.md` 等分析文件引用 `../v2/`。移除後 `results/archive/` 全空，故該空目錄樹一併 `rmdir`。完整 64-bit SHA256 與原因見 `CLEANUP_RECORD.md` / `CLEANUP_RECORD.json`。

## 9. K6 Scripts

| Script | Purpose |
|---|---|
| `load-test.js` | Customer Agent k6 test (firmware GET + devices GET, multi-VU) |
| `manufacturer-history-test.js`（root，權威版） | Manufacturer History API mTLS load test (read path isolation)。`scripts/manufacturer-history-test.js` 為 SHA256 相同的 1:1 複製，因兩份皆 git 追蹤，Phase 5 保留並標記，未單邊移除。 |
| `scripts/manufacturer-upload-test.js` | Manufacturer Upload API mTLS load test (fake signature → 400, measures DB write) |
| `scripts/manufacturer-soak-test.js` | 30-min soak test (50 VU, History API) |

## 10. Soak Monitoring

- `soak_monitor.py` — Python monitoring script (pod resources, CPU throttling, HPA state)
- `soak_log.csv` — Monitoring data output from `soak_monitor.py`

## 11. Markdown Reports

| File | Content |
|---|---|
| `results/v2/gunicorn-fix-report.md` | Customer Agent gunicorn fix: root cause, file changes, before/after metrics |
| `results/v2/manufacturer-agent-investigation.md` | Manufacturer Agent pre-fix investigation (Werkzeug single-worker confirmed, IOTA sync blocking identified) |
| `results/v2/manufacturer-agent-v2-final-report.md` | Manufacturer Agent complete fix report: Gunicorn + async IOTA worker, mTLS, DB, API contract |
| `results/v2/v2-next-phase-baseline.md` | V2 next-phase baseline: CPU 250m vs 350m experiment, throttling data, DB TCP probes |
| `results/latest/COMPARISON.md` | V2 k6 comparison table (all phases + latest short/soak/HPA) |
| `results/latest/hpa/hpa-profile-b-summary.md` | HPA 1→3 demo results |
| `README.md` | Load test directory structure and execution guide |

## 12. SHA256 Manifest

- **`SHA256_MANIFEST.json`** — 歷史基準：清理前 67 筆（path/size/SHA256/type）。**保留不改**，作為 Phase 5 前之基準。
- **`SHA256_MANIFEST_CURRENT.json`** — 目前目錄：共 62 個檔案，CURRENT Manifest 收錄 **61 筆**（排除自身 `SHA256_MANIFEST_CURRENT.json`，避免自我雜湊問題；其餘檔案全數納入，含 `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md`、`CLEANUP_RECORD.md`、`CLEANUP_RECORD.json`、`SHA256_MANIFEST.json` 及原始測試輸出與程式碼）。
- **`CLEANUP_RECORD.md` / `.json`** — 清理紀錄：10 筆 OUT 移除（原始路徑、原始 SHA256、保留權威路徑、原因）＋ 1 組 JS 保留並標記（git 已追蹤，留待 git 決策）。

> 歷史基準與目前目錄狀態以此兩份 manifest 明確區分；兩份差異即 §8 的 10 筆 OUT 移除（JS 副本因 git 已追蹤而未移除，仍存於兩份 manifest）。

## 13. 文字輸出整合狀態（Phase 5）

- **未新建任何整合檔**。所有大型 `.out`／`.txt`（`baseline_soak30.out`、`retest_soak30.out`、`soak-50vu-30m.txt`、`manufacturer-*`）均為**不同測試目標或輪次**，依規則保留原檔，未複製、未合併，以維持每個來源段落可追溯。
- 三份 30-min Soak（§7）明確區分輪次：`baseline_soak30.out`（Werkzeug 前）、`retest_soak30.out`（retest 成功輪）、`soak-50vu-30m.txt`（V2 正規最終 0% failure）。
- 重複清除以「移除 git 未追蹤的 1:1 SHA256 副本」實現（`results/archive/**` 10 個 .out），非以文字合併實現；JS 副本因 git 已追蹤而保留並標記。故無「來源段落 → 新檔」對應需列出。
