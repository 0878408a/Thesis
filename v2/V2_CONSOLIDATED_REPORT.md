# V2 HPA 實驗資料總報告（V2 HPA Consolidated Report）

> 本報告整合 V2 工程強化中 HPA 動態縮放實驗的所有資料：Round 1（Flask 直接路徑 50 VU）、
> Round 2（Nginx 路徑 100/200 VU）、mechanism_1to3（未執行）。
> 所有原始證據已集中保留於 `v2/raw_evidence/`（見 §12 映射表；部分原始快照已於整合時併入 4 份整合檔，原始路徑目前不存在，详见 §12.4）。
>
> **誠實聲明**：
> - HPA 3→4 scale-up 在**所有**實驗中**均未驗證**，如實記載，不寫成成功。
> - CPU request 保持 250m 未修改；metrics-server（v0.7.2）未修復，持續不穩定。
> - mechanism_1to3 因 blocker 全數未執行。
> - 所有數據均來自原始 k6 JSON / kubectl 快照，未做美化。

> **定位註記（Task 4 cross-ref）**：
> - 本報告為 **HPA 實驗 round 1（FAILED）與 round 2（mechanism PASS）** 的原始結果整合；HPA 參數唯一權威來源為 `k8s_v2/hpa/hpa.yaml`（Profile A：min=3/max=4/CPU 75%）與 `k8s_v2/hpa/hpa-demo-profile-b.yaml`（Profile B：min=1/max=3/CPU 50%）。
> - 本報告中「HPA 3→4 未驗證」屬 **round 1 / round 2 時期**；Customer Agent 端 **gunicorn 修復後**的正式 3→4 觸發記錄見 `thesis/load_tests/results/v2/gunicorn-fix-report.md` §5（**不同實驗時期**，不可與本報告 round 1/2 合併）。
> - 正式 in-cluster canonical 結果（Customer 端 45,664 req / 0% fail）見 `thesis/load_tests/results/latest/soak/soak-50vu-30m.txt` 與 `docs/V2_ARCHITECTURE.md` §11。

---

## §1 實驗目的與環境

### 1.1 實驗目的

驗證 Kubernetes HPA 在實際負載下能否觸發 3→4 scale-up，並確認 Nginx 路徑在實驗期間可用。

### 1.2 專案與版本

| 項目 | 值 | 原始證據 |
|------|-----|----------|
| 分支 | `v2-engineering` | `KUBECTL_TIMELINE.txt` 段 `[11]`（舊路徑 `preflight_baseline_state_1218.txt`，見 §12.4） |
| Commit | `6721994328306923d595e5bd25f884cd4f0281fc` | 同上 |
| k8s 版本 | v1.34.1（Docker Desktop） | `KUBECTL_TIMELINE.txt` 段 `[01]`（舊路徑 `baseline_3pods.txt`） |
| HPA 建立時間 | 2026-09-29 19:03:12（customer-agent） | `KUBECTL_TIMELINE.txt` 段 `[08]`（舊路徑 `hpa_describe_0529.txt`） |
| k6 腳本 | `thesis/load_tests/load-test.js`（倉庫既有，未修改） | — |
| customer_id | `3e01e6a7-1c25-4a5e-97c5-92ec5abfd10c` | `raw_evidence/k6_json/k6_scale_up_50vu.json`（target；舊路徑 `round1_k6/`，見 §12.4） |

### 1.3 實驗環境

- **節點**：單一節點 `docker-desktop`（Docker Desktop K8s），~4000m CPU / ~7.6Gi RAM
- **命名空間**：`thesis`
- **metrics-server**：v0.7.2（kube-system），實驗期間**不穩定**（見 §6）
- **Nginx**：ClusterIP `10.97.36.184`，ports 80/443/8443；Pod endpoint `10.1.0.103`（3 容器：nginx + customer-frontend + manufacturer-frontend）；以 `kubectl port-forward` 暴露至本地

---

## §2 K8s Deployment / HPA 設定

### 2.1 HPA 參數（實驗期間全程未修改）

| 參數 | customer-agent | manufacturer-agent | manufacturer-client |
|------|----------------|---------------------|---------------------|
| minReplicas | 3 | 3 | 3 |
| maxReplicas | 4 | 4 | 4 |
| CPU target | 75%（avgUtilization） | 75% | 75% |
| stabilizationWindow（up/down） | 300s | 300s | 300s |

### 2.2 Pod 資源設定

| 資源 | requests | limits |
|------|----------|--------|
| CPU | 250m | 250m |
| Memory | 128Mi | 256Mi |

> HPA 觸發門檻 = 75% × 250m = **188m/pod**。

### 2.3 實驗前快照證據

- customer-agent YAML：`raw_evidence/configs/customer_agent_before.yaml`（舊路徑 `mechanism_1to3/`；replicas=3，resources 如 §2.2）
- HPA YAML：`raw_evidence/configs/hpa_before.yaml`（舊路徑 `mechanism_1to3/`）
- HPA describe：`KUBECTL_TIMELINE.txt` 段 `[18]`（舊路徑 `mechanism_1to3/hpa_before_describe.txt`，已整合）
- Pods 狀態：`KUBECTL_TIMELINE.txt` 段 `[15]`（舊路徑 `mechanism_1to3/pods_before.txt`，已整合）

---

## §3 實驗輪次總覽

| 輪次 | 路徑 | VU | 端點 | 時間（2026-10-01） | 結果 |
|------|------|----|------|--------------------|------|
| Round 1 | Flask 直接（port-forward :5001） | 50 | `http://localhost:5001` | 02:06:22 開始 | scale-up 未驗證 |
| Round 2-100 | Nginx（port-forward :443） | 100 | `https://localhost:443` | 12:19:04 開始 | scale-up 未驗證 |
| Round 2-200 | Nginx（port-forward :443） | 200 | `https://localhost:443` | 12:29:49 開始 | scale-up 未驗證 |
| mechanism_1to3 | — | — | — | 13:12 preflight | **全數 blocked，未執行** |

---

## §4 各輪次 k6 測試結果

### 4.1 Round 1 — 50 VU（原始路徑 `raw_evidence/round1_k6/`，現位於 `k6_json/`，見 §12.4）

| 指標 | 值 |
|------|-----|
| 端點 | `http://localhost:5001`（Flask 直接） |
| VU / 持續 | 50 VU / 實際 121.33s（2m + graceful） |
| 總請求 | 5,596 |
| HTTP 非 2xx | 0 |
| RPS | 46.12 |
| p50 / p95 | 1015.36 ms / 1608.75 ms |
| p99 | n/a（k6 未計算） |

**分端點**：

| 端點 | 請求數 | 錯誤 | p50 (ms) | p95 (ms) |
|------|--------|------|----------|----------|
| GET /api/customer/{id}/firmware | 2,798 | 0 | 1014.59 | 1614.12 |
| GET /api/customer/{id}/devices | 2,798 | 0 | 1015.58 | 1600.05 |

k6 exit code = 99（threshold crossing：`http_req_failed`、`firmware_api_errors`、`devices_api_errors` 指標存在，但實際錯誤數為 0 —— threshold 定義為 `> 0` 即觸發檢查，stdout 尾部顯示 crossed）。

### 4.2 Round 2 — 100 VU（原始路徑 `raw_evidence/round2_k6/`，現位於 `k6_json/`，見 §12.4）

| 指標 | 值 |
|------|-----|
| 端點 | `https://localhost:443`（Nginx 路徑） |
| VU / 持續 | 100 VU / 實際 135.00s |
| 總請求 | 1,514（完成迭代 757） |
| HTTP 非 2xx | 0 |
| RPS | 11.21 |
| p50 / p95 | 7,271.12 ms / 10,009.49 ms |

**分端點**：

| 端點 | 請求數 | 錯誤 | RPS | p50 (ms) | p95 (ms) |
|------|--------|------|-----|----------|----------|
| firmware | 757 | 0 | 5.61 | 6,987.33 | 10,005.25 |
| devices | 757 | 0 | 5.61 | 7,565.38 | 10,015.17 |

> 100 VU 總請求（1,514）遠低於 50 VU（5,596）：Nginx 路徑 p50 ≈ 7.2s，每 VU 單位時間完成迭代大幅減少。p95 ≈ 10s 表示部分請求撞至客戶端 timeout 上限。

### 4.3 Round 2 — 200 VU（原始路徑 `raw_evidence/round2_k6/`，現位於 `k6_json/`，見 §12.4）

| 指標 | 值 |
|------|-----|
| 端點 | `https://localhost:443` |
| VU / 持續 | 200 VU / 實際 139.57s |
| 總請求 | 2,428（完成迭代 1,214） |
| HTTP 非 2xx | 0 |
| RPS | 17.40 |
| p50 / p95 | 2,977.38 ms / 10,018.37 ms |

**分端點**：

| 端點 | 請求數 | 錯誤 | RPS | p50 (ms) | p95 (ms) |
|------|--------|------|-----|----------|----------|
| firmware | 1,214 | 0 | 8.70 | 784.91 | 11,156.61 |
| devices | 1,214 | 0 | 8.70 | 3,847.98 | 10,000.17 |

### 4.4 各輪次 HPA 觸發結果

| 輪次 | 高峰 CPU（pod） | 對 250m request 佔比 | 對 75% 門檻（188m） | 3→4 觸發 |
|------|-----------------|----------------------|---------------------|----------|
| R1 50VU | ~41m | ~16% | 未達 | 否 |
| R2 100VU | ~48m | ~19% | 未達 | 否 |
| R2 200VU | ~52m | ~21% | 未達 | 否（`scale_up_3_to_4.txt` 記載 "NOT VERIFIED"） |

**scale-down 4→3：NOT APPLICABLE**（scale-up 從未發生，無第 4 個 Pod）。

---

## §5 CPU / Memory / Pod 數 / HPA TARGETS 變化

> Pod 建立/Ready/終止時間：**不適用**（scale-up 從未發生，無 4th pod，無縮放事件可記錄）。

### 5.1 customer-agent Pod CPU/Memory 時點值

| 時點（2026-10-01） | 事件 | 3 pod CPU | 3 pod MEM | 證據 |
|--------------------|------|-----------|-----------|------|
| 01:39:16 | R1 baseline | 42m/43m/41m | 31Mi×3 | `KUBECTL_TIMELINE.txt` 段 `[04]`（舊路徑 `top_pods_baseline.txt`） |
| 02:01:44 | R1 pre-scale | 47m/44m/48m | 31Mi×3 | `KUBECTL_TIMELINE.txt` 段 `[05]`（舊路徑 `pre_scale_baseline.txt`） |
| 05:04:10 | R2 pre-scale | 41m/39m/45m | 32Mi×3 | `KUBECTL_TIMELINE.txt` 段 `[06]`（舊路徑 `round2_pre_scale_baseline_0504.txt`） |
| 05:09:44 | R2 baseline_state | 40m/34m/35m | 32Mi×3 | `KUBECTL_TIMELINE.txt` 段 `[07]`（舊路徑 `baseline_state.txt`） |
| 12:18:29 | R2 preflight（正式實驗前） | 37m/38m/36m | 40/38/46Mi | `KUBECTL_TIMELINE.txt` 段 `[11]`（舊路徑 `preflight_baseline_state_1218.txt`） |
| 12:25:56 | R2 100VU 後 | `<unknown>`（metrics 中斷） | — | `KUBECTL_TIMELINE.txt` 段 `[13]`（舊路徑 `post_100vu_state.txt`） |
| 12:35:09 | R2 實驗後 | `<unknown>` | — | `KUBECTL_TIMELINE.txt` 段 `[14]`（舊路徑 `post_experiment_state.txt`） |
| 13:12:26 | mech_1to3 preflight | 0m 級（低載） | — | `KUBECTL_TIMELINE.txt` 段 `[17]`（舊路徑 `mechanism_1to3/top_pods.txt`） |

### 5.2 節點 CPU/Memory

| 時點 | 節點 CPU | CPU% | MEM | 證據 |
|------|---------|------|-----|------|
| 01:38:59（R1 baseline） | 3023m | 75% | 2124Mi (27%) | `baseline_3pods.txt` |
| 01:39:14（R1 top_nodes） | 2928m | 73% | 2122Mi (27%) | `top_nodes_baseline.txt` |
| 02:01:44（R1 pre-scale） | 3161m | 79% | 2117Mi (27%) | `pre_scale_baseline.txt` |
| 05:04:10（R2 pre-scale） | 3225m | 80% | 2137Mi (27%) | `round2_pre_scale_baseline_0504.txt` |
| 05:09:44（R2 baseline_state） | 3171m | 79% | 2117Mi (27%) | `baseline_state.txt` |
| 12:18:29（R2 preflight） | 3102m | 77% | 1935Mi (24%) | `preflight_baseline_state_1218.txt` |
| 13:12:26（mech_1to3） | 3236m | 80% | 2124Mi (27%) | `KUBECTL_TIMELINE.txt` 段 `[16]`（舊路徑 `mechanism_1to3/top_nodes.txt`） |

> 節點背景負載 73–80%（Docker Desktop 桌面環境），實驗增量極小。

### 5.3 HPA TARGETS 變化時間線

| 時點 | customer-agent | 其他 2 HPA | 證據 |
|------|----------------|------------|------|
| 01:38:59（R1 baseline） | cpu: 16%/75% | 0%/75% | `baseline_3pods.txt` |
| 01:39:08（R1 實驗中） | 16%/75%（事件：FailedGetResourceMetric） | 0%/75% | `hpa_3pods.txt` |
| 02:01:44（R1 pre-scale） | 18%/75% | 0%/75% | `pre_scale_baseline.txt` |
| 05:04:10（R2 pre-scale） | 17%/75% | 0%/75% | `round2_pre_scale_baseline_0504.txt` |
| 05:09:44（R2 baseline_state） | 14%/75% | 15%/75%、1%/75% | `baseline_state.txt` |
| 05:29:56（R2 preflight） | 11%/75%（29m） | 0%/75%（1m）、0%/75%（0m） | `hpa_describe_0529.txt` |
| 12:15:23（R2 實驗前） | 8%/75% | 0%/75% | `metrics_server_status.txt` |
| 12:25:56（R2 100VU 後） | **`<unknown>`/75%** | **`<unknown>`/75%** | `post_100vu_state.txt` |
| 12:34:27（R2 scale_up 記錄） | **`<unknown>`/75%** | **`<unknown>`/75%** | `scale_up_3_to_4.txt` |
| 12:34:48（R2 scale_down 記錄） | **`<unknown>`/75%** | **`<unknown>`/75%** | `scale_down_4_to_3.txt` |
| 12:35:09（R2 實驗後） | **`<unknown>`/75%** | **`<unknown>`/75%** | `post_experiment_state.txt` |
| 13:12:26（mech_1to3 preflight） | 0%/75%（2m） | 0%/75%（1m）、0%/75%（2m） | `KUBECTL_TIMELINE.txt` 段 `[18]`（舊路徑 `hpa_before_describe.txt`） |

### 5.4 Pod 數量

- 全程 3/3/3（customer-agent / manufacturer-agent / manufacturer-client），**從未變為 4**。
- Pod RESTARTS 變化：12:18 preflight 快照中 customer-agent 各 1 次、manufacturer-agent 各 2 次、mariadb 各 3 次（`preflight_baseline_state_1218.txt`）——反映實驗當日集群整體不穩定，與 metrics-server 重啟循環同期。

---

## §6 metrics-server 狀態與錯誤

### 6.1 狀態時點值

| 時點 | 狀態 | 證據 |
|------|------|------|
| 05:29:56（R2 preflight） | 1/1 Running（5h13m） | `hpa_describe_0529.txt`（METRICS-SERVER DEPLOYMENT 段） |
| 12:15:23（R2 實驗前） | **0/1 Error**（11h），APIService `v1beta1.metrics.k8s.io` = **False (FailedDiscoveryCheck)** | `metrics_server_status.txt` |

### 6.2 關鍵錯誤（`KUBECTL_TIMELINE.txt` 段 `[10]`，舊路徑 `metrics_server_status.txt`）

```
metrics-server-86d88c44bc-x2lzt   0/1   Error   0   11h
APIService v1beta1.metrics.k8s.io:  False (FailedDiscoveryCheck)
Events: Pod sandbox changed → 重啟循環（SandboxChanged / Created / Started 反覆）
```

### 6.3 Round 1 HPA 事件（`KUBECTL_TIMELINE.txt` 段 `[02]`，舊路徑 `hpa_3pods.txt`，01:39:08）

```
Warning  FailedGetResourceMetric       no metrics returned from resource metrics API
Warning  FailedComputeMetricsReplicas  invalid metrics (1 invalid out of 1),
                                       did not receive metrics for targeted pods (pods might be unready)
```

### 6.4 影響鏈

metrics-server 重啟循環 → APIService FailedDiscoveryCheck → HPA 讀不到 CPU → TARGETS=`<unknown>` → 無法計算期望副本數 → **即使 CPU 達標也无法觸發 scale**。此為與「CPU 未達 188m」並行的獨立阻塞因素。

---

## §7 基準 / Preflight / 實驗後結果

### 7.1 Round 1 Preflight（01:38–02:01）

| 檢查 | 結果 | 證據 |
|------|------|------|
| 節點 | Ready，v1.34.1，3d3h | `baseline_3pods.txt` |
| Deployments | 全部 3/3 | 同上 |
| HPA | 3 replicas，TARGETS 正常（16%/75%） | 同上、`hpa_3pods.txt` |
| 節點 CPU | 3023m(75%) → 3161m(79%) | `baseline_3pods.txt`、`pre_scale_baseline.txt` |

### 7.2 Round 2 Preflight（05:04–05:30 早段 + 12:15–12:20 正式前）

| 檢查 | 結果 | 證據 |
|------|------|------|
| 節點 | Ready，3d6h | `round2_pre_scale_baseline_0504.txt` |
| Deployments | 全部 3/3 | 同上 |
| HPA（05:29） | 3 replicas，TARGETS 11%/75%，Events `<none>` | `hpa_describe_0529.txt` |
| Nginx Service | ClusterIP 10.97.36.184，80/443/8443，endpoint 10.1.0.52→10.1.0.103 | `nginx_svc.txt`、`connectivity_test.txt` |
| 443 連通性 | HTTP/1.1 200 OK（customer API JSON 回傳） | `connectivity_test.txt`（12:20:49） |
| 8443 root | 400（正常：root 無 route） | 同上 |
| port-forward PID | 720 | 同上 |
| metrics-server（12:15） | 0/1 Error（實驗前已壞） | `metrics_server_status.txt` |
| Git status（12:18） | 36 modified / 大量 untracked（與基準一致） | `preflight_baseline_state_1218.txt` |

### 7.3 Round 2 實驗後（12:35:09 / 12:36:36）

| 檢查 | 結果 | 證據 |
|------|------|------|
| HPA TARGETS | 全部 `<unknown>/75%`，replicas=3 | `post_experiment_state.txt` |
| Pod 狀態 | 全部 3/3 Running；customer-agent RESTARTS=1、manufacturer-agent=2 | `post_experiment_state.txt`、`scale_down_4_to_3.txt` |
| 最終確認（12:36:36） | 同 baseline git status | `final_check.txt`（原始檔未獨立保留；KUBECTL_TIMELINE.txt 段 [14] 以 `post_experiment_state.txt` 收錄該時點，段內 timestamp 為 12:35:09，12:36:36 之 final_check 內容無法逐字比對，只能確認語意相同；見 §12.4） |

### 7.4 mechanism_1to3 Preflight（13:12–13:50）

| 檢查 | 結果 | 證據 |
|------|------|------|
| 節點 CPU | 3236m（80%） | `KUBECTL_TIMELINE.txt` 段 `[16]`（舊路徑 `top_nodes.txt`） |
| Pods | 全部 3/3 | `KUBECTL_TIMELINE.txt` 段 `[15]`（舊路徑 `pods_before.txt`） |
| HPA（13:12） | customer-agent 0%/75%（2m），ScalingLimited=TooFewReplicas | `KUBECTL_TIMELINE.txt` 段 `[18]`（舊路徑 `hpa_before_describe.txt`） |
| 4min 穩定性監控 | metrics 持續抖動 | `MECHANISM_EXECUTION_LOGS.txt` 段 `[01]`（舊路徑 `stability_watch.log`） |
| 10min 閘門 | 執行至 13:50:56，未放行 | `MECHANISM_EXECUTION_LOGS.txt` 段 `[02]`（舊路徑 `final_10min_stability_watch.log`） |
| 最終決定 | **實驗未開始** | `MECHANISM_BLOCKERS.txt` 段 `[03]`（舊路徑 `experiment_not_started_blocker.txt`，13:32:31） |

---

## §8 mechanism_1to3 驗證結果與 Blocker

### 8.1 預定內容（`docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §8）

1. 驗證 HPA scale-up 觸發條件
2. 驗證 scale-down 穩定性窗口
3. 驗證 Nginx 動態路由在 scale 期間可用性

### 8.2 Blocker 時間線（證據現位於 `MECHANISM_BLOCKERS.txt` / `KUBECTL_TIMELINE.txt` / `MECHANISM_EXECUTION_LOGS.txt`，原始路徑 `raw_evidence/mechanism_1to3/`，見 §12.4）

| 時點（2026-10-01） | 事件 | 檔案 | 現行對應整合檔段落 |
|--------------------|------|------|--------------------|
| 13:12:26 | preflight 快照（nodes/pods/hpa/YAML） | `top_nodes.txt`、`top_pods.txt`、`pods_before.txt`、`hpa_before_describe.txt`、`customer_agent_before.yaml`、`hpa_before.yaml` | `KUBECTL_TIMELINE.txt` 段 `[15]`–`[18]`；`configs/*.yaml` |
| 13:22:35 | 4min 穩定性監控開始 | `stability_watch.log` | `MECHANISM_EXECUTION_LOGS.txt` 段 `[01]` |
| 13:28:38 | metrics-server 不穩定 blocker | `metrics_unstable_blocker.txt` | `MECHANISM_BLOCKERS.txt` 段 `[01]` |
| 13:28:57 | metrics 穩定性驗證未通過 blocker | `metrics_stability_blocker.txt` | `MECHANISM_BLOCKERS.txt` 段 `[02]` |
| 13:32:31 | **實驗未開始 blocker（最終決定）** | `experiment_not_started_blocker.txt` | `MECHANISM_BLOCKERS.txt` 段 `[03]` |
| 13:50:56 | 10min 閘門監控 | `final_10min_stability_watch.log` | `MECHANISM_EXECUTION_LOGS.txt` 段 `[02]` |

### 8.3 結論

**mechanism_1to3 全數未執行。** 三個機制（scale-up 觸發條件、scale-down 穩定性、Nginx scale 期間可用性）均未驗證。
原因：metrics-server 持續不穩定（§6），無法提供穩定 CPU metrics 供 HPA 決策。

---

## §9 監控腳本與實驗執行流程

### 9.1 保留於 `raw_evidence/scripts/`（舊路徑 `monitor_scripts/`，見 §12.4）的重現腳本

| 腳本 | 用途 |
|------|------|
| `monitor_hpa.sh` | Round 1：每 5s 記錄 HPA/Deployment/Pods/top 至輸出檔 |
| `monitor_hpa_round2.sh` | Round 2：同 Round 1，Nginx 路徑版 |
| `run_monitor.ps1` | PowerShell 包裝：啟動 round2 監控 |
| `stability_watch.sh` | mechanism_1to3：每 5s 記錄 metrics-server 穩定性 |
| `run_10min_gate.sh` | mechanism_1to3：10 分鐘穩定性閘門 |

### 9.2 Round 1 執行流程

```
01:38:59  baseline_3pods.txt（nodes/deploy/pods/hpa/top）
01:39:08  hpa_3pods.txt（HPA + describe，含 FailedGetResourceMetric 事件）
01:39:14  top_nodes_baseline.txt；01:39:16 top_pods_baseline.txt
          啟動 monitor_hpa.sh（背景）
          port-forward customer-agent svc → localhost:5001
02:06:22  k6 run load-test.js --vus 50 --duration 2m → k6_scale_up_50vu.json（121.33s）
02:01:44  pre_scale_baseline.txt（注意：時間戳早於 k6 開始，為 pre-scale 快照）
```

### 9.3 Round 2 執行流程

```
05:04:10  baseline.txt（R2 pre-scale 快照）
05:09:44  baseline_state.txt（HPA 狀態）
05:29:56  hpa_describe.txt（HPA describe + metrics-server 1/1）
          port-forward nginx svc 443/8443 → localhost（PID 720）
12:15:23  metrics_server_status.txt（metrics-server 0/1 Error）
12:18:29  preflight/baseline_state.txt（正式 preflight）
12:19:04  k6 100 VU（135.0s）→ k6_100vu.json
12:20:49  preflight/connectivity_test.txt（連通性 PASS）
12:25:56  post_100vu_state.txt（TARGETS=<unknown>）
12:29:49  k6 200 VU（139.57s）→ k6_200vu.json
12:34:27  scale_up_3_to_4.txt（"NOT VERIFIED"）
12:34:48  scale_down_4_to_3.txt（"NOT APPLICABLE"）
12:35:09  post_experiment_state.txt
12:36:36  final_check.txt（原始檔未獨立保留，內容語意同 post_experiment_state.txt 尾段；見 §12.4）
```

### 9.4 mechanism_1to3 流程（未執行）

見 §7.4 與 §8.2；腳本為 `stability_watch.sh`（4min）與 `run_10min_gate.sh`（10min 閘門）。

---

## §10 問題分析、根本原因假設與未來改善

### 10.1 HPA 未觸發（兩層原因）

| # | 原因 | 證據 | 性質 |
|---|------|------|------|
| 1 | **CPU 未達門檻**：200 VU 峰值仅 ~52m（21% of 250m），低於 188m 門檻 | §4.4、§5.1 | Flask I/O-bound（MariaDB 查詢為主），CPU 非瓶頸 |
| 2 | **metrics-server 不穩定**：APIService FailedDiscoveryCheck + Pod 重啟循環 → TARGETS=`<unknown>` | §6 | 即使 CPU 達標，HPA 也無法取得 metrics |

### 10.2 根本原因假設（**未驗證**，僅假設）

| 假設 | 說明 | 狀態 |
|------|------|------|
| CPU request=250m 對 I/O-bound Flask 過高 | 降至 ~50m 可讓 75% 門檻（38m）可達 | **未實驗驗證** |
| metrics-server v0.7.2 在此 Docker Desktop 環境重啟循環 | 可能與 kubelet 端點/發現檢查相關 | **未修復、未驗證** |
| Nginx 路徑高延遲（p50 2.9–7.3s） | 限制總 RPS（11–17），進一步壓低 CPU | 觀察結果 |

### 10.3 未來改善方向（**均未執行**）

1. 修復/重新部署 metrics-server 後重測（不得在報告中寫成已驗證）
2. 調整 CPU request（如 50m）或小幅度降低 HPA 門檻後重測
3. 提高 VU（500+）確認 CPU 能否達標
4. 對 100 VU vs 200 VU 的 p50 反差（7271ms vs 2977ms）做 Nginx/worker 配置排查

---

## §11 限制與未竟事項

- HPA 3→4、4→3 均未驗證；mechanism_1to3 未執行。
- 無 Pod 建立/Ready/終止時間（因無縮放事件）。
- metrics-server 不穩定原因未定位（僅記錄現象）。
- 100 VU 總請求偏低之 Nginx 路徑延遲未做 worker/keepalive 調優。
- Round 1 與 Round 2 間隔約 10h，集群狀態（pod restarts、node 負載）不完全對齊，跨輪比較僅供參考。
- 實驗全程**未修改**任何 HPA/Deployment/資源配置（已於 §2、§7 快照相互印證）。

---

## §12 原始檔案映射與證據索引

### 12.1 `raw_evidence/` 目錄結構（整合後）

```
v2/raw_evidence/
├── KUBECTL_TIMELINE.txt         # 18 個 kubectl 快照整合檔（§5/§6/§7 數據源，含 timestamp 表頭）
├── MECHANISM_BLOCKERS.txt       # 3 個 blocker txt 整合檔（未執行正式記錄）
├── MECHANISM_EXECUTION_LOGS.txt # 2 個 stability-watch log 整合檔
├── K6_TEST_OUTPUTS.txt          # 3 個 k6 stdout 整合檔（重複 warning 已收合，附標記）
├── k6_json/                     # k6 JSON 原始檔（§4 表格唯一數據源）
│   ├── k6_scale_up_50vu.json
│   ├── k6_100vu.json
│   └── k6_200vu.json
├── scripts/                     # 實驗重現腳本
│   ├── monitor_hpa.sh / monitor_hpa_round2.sh / run_monitor.ps1
│   └── stability_watch.sh / run_10min_gate.sh
├── configs/                     # mechanism_1to3 快照用 YAML 配置
│   ├── customer_agent_before.yaml
│   └── hpa_before.yaml
└── sha256_before.txt            # SHA256 驗證 manifest（整合前後全部 hash）
```

> 上表為「整合後」結構。原 `kubectl_snapshots/`、`mechanism_1to3/`、`round1_k6/`、`round2_k6/`、`monitor_scripts/` 等子目錄目前皆不存在，對應檔案已整合或改名至上表項目；舊路徑對照見 §12.4。

### 12.2 證據用途說明

- **k6 JSON**（`k6_json/`）：完整 per-api/global 統計（請求數、RPS、p50/p95、非 2xx 數），為 §4 表格唯一數據源。
- **K6_TEST_OUTPUTS.txt**：k6 執行序與 threshold 結果；重複 single-line warning 已收合並附收合標記，完整數據見 `k6_json/`。
- **KUBECTL_TIMELINE.txt**：§5/§6/§7 所有時點值的唯一數據源；每段含來源檔名 + timestamp + 所屬 Round，可追溯。
- **MECHANISM_BLOCKERS.txt**：未執行 mechanism_1to3 實驗的正式記錄（不可刪）。
- **MECHANISM_EXECUTION_LOGS.txt**：stability-watch 觀察 log（Phase 5 驗證用）。
- **scripts/**：實驗重現工具（非數據），保留以支持重跑。
- **configs/**：mechanism_1to3 快照前的 YAML 狀態記錄（可重現 preflight 情境）。

### 12.3 整合記錄

原 36 個分散檔案已於整合時逐字保留於 4 個整合檔中（SHA256 驗證通過），原檔隨整合完成而移除：

| 整合檔 | 來源檔案數 | 原路徑 |
|--------|-----------|--------|
| `KUBECTL_TIMELINE.txt` | 18 個 | `kubectl_snapshots/*.txt` × 14 + `mechanism_1to3/{pods_before,top_nodes,top_pods,hpa_before_describe}.txt` × 4 |
| `MECHANISM_BLOCKERS.txt` | 3 個 | `mechanism_1to3/{metrics_unstable_blocker,metrics_stability_blocker,experiment_not_started_blocker}.txt` |
| `MECHANISM_EXECUTION_LOGS.txt` | 2 個 | `mechanism_1to3/{stability_watch.log,final_10min_stability_watch.log}` |
| `K6_TEST_OUTPUTS.txt` | 3 個 | `round1_k6/k6_scale_up_stdout.txt` + `round2_k6/{k6_100vu_stdout,k6_200vu_stdout}.txt`（重複 warning 收合，附標記） |

- `k6_json/`、`scripts/`、`configs/`：10 個檔案僅移動路徑、未修改內容（SHA256 已驗證與原路徑 hash 一致）。
- 所有移除的原始檔案數據均可由對應整合檔 + `k6_json/` 還原。

> **§12.3 補充說明**：上表「逐字保留」成立的前提是各 SOURCE 段內內容完整；但 `K6_TEST_OUTPUTS.txt` 中重複 single-line warning 已收合（附收合標記，完整數據保留於 `k6_json/`）。另 `final_check.txt` 未列入 36 檔整合明細，其原始檔未獨立保留，見 §12.4。

### 12.4 舊路徑 → 現行位置對照表（本次追查新增）

> 以下對照表用於釐清「報告內引用的原始路徑」與「目前 `v2/raw_evidence/` 實際存在的檔案／整合檔段落」。原始路徑（`kubectl_snapshots/`、`mechanism_1to3/`、`round1_k6/`、`round2_k6/`、`monitor_scripts/`）目前皆不存在，對應證據已整合或改名如下。

| 原始路徑（報告曾引用） | 現行位置 | 狀態判定 |
|------------------------|----------|----------|
| `kubectl_snapshots/*.txt`（14 檔） | `KUBECTL_TIMELINE.txt` 段 `[01]`–`[14]` | 完整內容已整合（SOURCE 段逐字保留，sha256_before 記錄原 hash） |
| `mechanism_1to3/{pods_before,top_nodes,top_pods,hpa_before_describe}.txt` | `KUBECTL_TIMELINE.txt` 段 `[15]`–`[18]` | 完整內容已整合 |
| `mechanism_1to3/{metrics_unstable,metrics_stability,experiment_not_started}_blocker.txt` | `MECHANISM_BLOCKERS.txt` 段 `[01]`–`[03]` | 完整內容已整合 |
| `mechanism_1to3/{stability_watch.log,final_10min_stability_watch.log}` | `MECHANISM_EXECUTION_LOGS.txt` 段 `[01]`–`[02]` | 完整內容已整合 |
| `round1_k6/k6_scale_up_stdout.txt`、`round2_k6/{k6_100vu,k6_200vu}_stdout.txt` | `K6_TEST_OUTPUTS.txt` 段 `[01]`–`[03]` | 部分整合（重複 warning 收合，附標記；數據保留於 `k6_json/`） |
| `mechanism_1to3/customer_agent_before.yaml` | `configs/customer_agent_before.yaml` | 存在（改名移目錄，SHA256 `cc16d890…` 一致） |
| `mechanism_1to3/hpa_before.yaml` | `configs/hpa_before.yaml` | 存在（改名移目錄，SHA256 `5c7d675d…` 一致） |
| `round1_k6/k6_scale_up_50vu.json` | `k6_json/k6_scale_up_50vu.json` | 存在（改名移目錄，SHA256 `9466101f…` 一致） |
| `round2_k6/k6_100vu.json` | `k6_json/k6_100vu.json` | 存在（改名移目錄，SHA256 `f5a4ccc2…` 一致） |
| `round2_k6/k6_200vu.json` | `k6_json/k6_200vu.json` | 存在（改名移目錄，SHA256 `6e762e8a…` 一致） |
| `monitor_scripts/{monitor_hpa.sh,monitor_hpa_round2.sh,run_monitor.ps1,stability_watch.sh,run_10min_gate.sh}` | `scripts/`（5 檔，SHA256 各異且與原路徑一致） | 存在（改名移目錄） |
| `final_check.txt` | **無對應檔案**；內容語意同 `KUBECTL_TIMELINE.txt` 段 `[14]`（`post_experiment_state.txt`，timestamp 12:35:09） | **無法確認**（原始檔未獨立保留，僅能確認語意相同；不能證明逐字等同） |

**Git 歷史結論**：在本次檢查的 Git 歷史（所有可達分支、HEAD `72127b6`、commit `6721994`）及指定 commit tree 中，**未找到** `v2/raw_evidence/` 的追蹤紀錄；`final_check.txt` 亦未見於任何 commit。此結果不代表該等檔案「從未存在」，僅表示其未提交至 Git 追蹤（`v2/raw_evidence/` 目前為工作區未追蹤狀態，整目錄 `??`）。

---

*報告產出時間：2026-11-05（資料日誌日期 2026-10-01）。此報告為 `v2/` 下唯一正式整合文件。*
*§12.4 及 `final_check.txt` 限制說明於 2026-11-07 補入。*
