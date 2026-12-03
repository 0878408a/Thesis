# Markdown 章節級重複內容精簡提案（唯讀）

**任務**：Task 3 — 章節級重複內容精簡提案
**日期**：2026-10-07
**分支**：`v2-engineering`（HEAD `72127b6`）
**前置**：第一階段（文件清單 + 群組 + 風險）已完成；第二階段（章節級重複定位 + 精簡目標）已完成。本階段產出**章節級精簡提案 + 完整 Markdown 清單**，不執行任何文件修改。

> **校正記錄（Task 4 校正階段，2026-10-07）**：經重新盤點與證據核對，本提案初稿有以下事實錯誤已修正，並新增 2 條待人工確認項（G-1、G-2，見 §10）：
> 1. §1.1 原列「root `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md`（`M`）」一列 —— 實查 repo **無 root 版本**，僅存在 `thesis/load_tests/K6_LOAD_TESTS_CONSOLIDATED_REPORT.md`（243L, `??`）。已移除錯誤行。
> 2. §5 流水號 030「`docs/V2_IMPLEMENTATION_PLAN.md`（若存在）」 —— 實查該檔案**不存在**，已於 §5 標記為「已確認不存在」。
> 3. §7.2 第 2 輪結果檔原寫「`results/archive/retest_soak30.out`」 —— 實查該檔實際位於 `thesis/load_tests/retest_soak30.out`（`.gitignore:32` 顯式 ignore，未納入 Git，與 `results/archive/` 無關）。已更正路徑與 git-ignore 依據。
> 4. 新增 §3.2 校正：HPA YAML manifests（`k8s_v2/hpa/hpa.yaml`、`k8s_v2/hpa/hpa-demo-profile-b.yaml`）為 HPA 參數**唯一權威來源**；且 `hpa.yaml` 檔首註記「Docker Desktop 通常只有 2 CPU + 1.5GB RAM」與較新 in-cluster 精確證據（`v2-next-phase-baseline.md` kubectl：4 allocatable CPU cores / ~7.62 GiB）不一致 —— 屬 `hpa.yaml` 註記過時，**但 §3.3 禁止修改 YAML**，故僅於 Markdown 側校正引用措辭，YAML 註記本身的更正列入「待人工確認」。
> 5. **Git 狀態校正（Task 6 確認）**：`docs/` 下四份文件之實際 Git 狀態為：
>    - `docs/V2_ARCHITECTURE.md`：`??`（untracked）
>    - `docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md`：`??`（untracked）
>    - `docs/MARKDOWN_CHAPTER_REFINEMENT_PROPOSAL.md`：`??`（untracked）
>    - `docs/V2_NEXT_PHASE_REPORT.md`：`M`（tracked, modified）
>    本提案 §1.2 與 §5 中原有記錄（V2_ARCHITECTURE 331L、K8S_GUIDE 772L、V2_NEXT_PHASE 250L）行數為 Task 3 產出時快照；Task 6 已更新各文件內容，行數以此前快照為準（不重新計數）。

---

## 0. 範圍與約束

- 所有路徑先經 `find` 或 `git status --short` 驗證後使用。
- AI 工具設定目錄（`.claude/`、`.gemini/`、`.cline/`、`.continue/`、`.hermes/`、`.opencode/`、`.qwen/`、`.agents/`、`.github/agents/`、`.github/prompts/`、`.github/skills/`、`.clinerules/`）與 `openspec/` 工作流產出**一律不處理**。
- 本文件**僅產出提案**，不修改任何 `.md` 檔案。
- 每項精簡提案附：檔案路徑、章節標題、重複內容、建議保留位置、建議替代文字、風險、信心等級。
- 信心等級：`高` / `中` / `低`。
- 執行計畫分三階段：
  - 第一階段：低風險引用整理（加 cross-reference，不刪內容）
  - 第二階段：重複文字精簡（將重複段落替換為 cross-reference）
  - 第三階段：需進一步確認的文件整合（合併、歸併、或標記為過時）

---

## 1. 既有文件與既有證據索引

### 1.1 既有整合報告

| 檔案 | 行數 | Git 狀態 | 說明 |
|---|---:|---|---|
| `v2/V2_CONSOLIDATED_REPORT.md` | 473 | `??`（untracked） | V2 整合報告；§12 路徑對應表 |
| `PERFORMANCE_REPORT.md`（root） | 225 | `??`（untracked） | V1 效能報告 |
| `FINAL_ENGINEERING_REPORT.md`（root） | 278 | `??`（untracked） | V1 最終工程報告 |
| `INTEGRATION_REPORT.md`（root） | 175 | tracked | CI/CD 整合報告 |
| `CICD_REPRODUCIBILITY.md`（root） | 162 | tracked | CI/CD 可重現性 |
| `INTERVIEW_PROJECT_DEEP_DIVE.md`（root） | 972 | tracked | 面試深度分析 |
| `DOCUMENT_JSON_DOCKERFILE_AUDIT.md`（root） | 1069 | `M`（modified） | 文件/JSON/Dockerfile 稽核 |
| `thesis/load_tests/K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` | 243 | `??`（untracked） | k6 整合報告（V1 + V2，load_tests 目錄**唯一**版本） |
| `thesis/load_tests/results/latest/COMPARISON.md` | 86 | tracked | V2 各階段 k6 比較表 |
| `thesis/load_tests/results/latest/soak/soak-50vu-30m.txt` | 344 | tracked | **正式 30-min soak（45,664 req / 0% fail）** |
| `thesis/load_tests/results/latest/hpa/hpa-profile-b-summary.md` | 47 | tracked | HPA 1→2→3 demo |

### 1.2 效能 / HPA 相關檔案（本階段重點）

| 檔案 | 行數 | Git 狀態 | 重點 |
|---|---:|---|---|
| `docs/V2_ARCHITECTURE.md` | 331 | `??`（untracked） | §11 k6 表（350m 結論）、§13 limitations、§14 HPA Profile B |
| `docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md` | 772 | `??`（untracked） | §5 HPA 原理、§6 時間軸、§8 HPA vs CA、§10 負載測試與 HPA 驗證、§11 排錯 |
| `docs/V2_NEXT_PHASE_REPORT.md` | 250 | tracked | 14 步驟 PASS/FAIL、§12 HPA demo、§13 soak、§14 歷史比較 |
| `k8s/README.md` | 168 | `??`（untracked） | V1 K8s 指南（5 secret steps + 8-step deploy） |
| `thesis/load_tests/results/v2/gunicorn-fix-report.md` | 94 | tracked | V2 gunicorn 修復 + before/after + HPA 3→4 |
| `thesis/load_tests/results/v2/manufacturer-agent-v2-final-report.md` | 119 | tracked | V2 manufacturer 修復 + 30-min soak 0.33% fail |
| `thesis/load_tests/results/v2/manufacturer-agent-investigation.md` | 191 | tracked | Manufacturer 調查（**已由 final-report 取代**） |
| `thesis/load_tests/results/v2/v2-next-phase-baseline.md` | 92 | tracked | Baseline + 350m 實驗（**已由 final-report 取代**） |
| `V2_IMPLEMENTATION_REPORT.md`（root） | 385 | `M`（modified） | V2 實施報告（k6 §9、HPA §12、follow-ups §15） |
| `V2_FINALIZATION_REPORT.md`（root） | 166 | `M`（modified） | V2 驗證報告（k6 §8、follow-ups §9） |
| `PERFORMANCE_REPORT.md`（root） | 225 | `??`（untracked） | V1 效能報告 |
| `FINAL_ENGINEERING_REPORT.md`（root） | 278 | `??`（untracked） | V1 最終工程報告（效能 §F 重複） |
| `LOAD_TEST_INVENTORY.md`（root） | 148 | `??`（untracked） | k6 腳本 / 配置 / 結果檔案清單 |
| `thesis/load_tests/CLEANUP_RECORD.md` | 52 | `??`（untracked） | 檔案清理記錄 |

---

## 2. 效能資料重複定位（§3 要求）

### 2.1 V1 原始資料（必須保留於單一權威源）

**V1 權威源 = `PERFORMANCE_REPORT.md`（root, 225L, `??`）**

| 資料點 | 數值 | 出現位置 |
|---|---|---|
| v100 (100 VU / 60s) | 1,186 req / 36.34% fail | `PERFORMANCE_REPORT.md` §4; `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2.2; `FINAL_ENGINEERING_REPORT.md` §F; `V2_IMPLEMENTATION_REPORT.md` §9.1; `V2_FINALIZATION_REPORT.md` §8-A |
| v200 (200 VU / 60s) | 1,858 req / 38.37% fail | 同上 5 個位置 |
| 30-min soak V1 | 17,934 req / 0.89% fail / p50=4,952ms | `PERFORMANCE_REPORT.md` §9; `FINAL_ENGINEERING_REPORT.md` §F; `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2.2; `V2_IMPLEMENTATION_REPORT.md` §9.3; `V2_FINALIZATION_REPORT.md` §8-C; `INTERVIEW_PROJECT_DEEP_DIVE.md` §482/§517 |
| Nginx 50 VU | 1,200 req / p50=2,493ms | `PERFORMANCE_REPORT.md` §5; `FINAL_ENGINEERING_REPORT.md` §F; `V2_IMPLEMENTATION_REPORT.md` §9.2; `V2_FINALIZATION_REPORT.md` §8-B; `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2.2 |

### 2.2 V2 三次 30-min soak（三輪不同實驗，不得合併）

| # | 輪次 | 結果檔 | 數值 | 說明 |
|---|---|---|---|---|
| 1 | **V2 初始 soak（FAILED 輪）** | `thesis/load_tests/v2_k6_soak30.json`（6,332B, tracked）/ `results/v2/k6_soak30.json`（手寫 FAILED 摘要, tracked） | 16,412 req / **21.1% fail** / RPS=9.02 / p50=67ms | 兩檔為**同一 FAILED 輪**；Werkzeug 單 thread 時期；k6 直連 port-forward 5001（無效預設 URL → 部分連線 refused） |
| 2 | **gunicorn 修復後 retest（SUCCESS 輪）** | `thesis/load_tests/retest_soak30.out`（**未納入 Git**，`.gitignore:32` 顯式 ignore；本機 only） | 33,694 req / **0% fail** / RPS=18.68 / p50=2,270ms / p95=5,890ms | `gunicorn-fix-report.md` §3 引用；`CLEANUP_RECORD.md` 記載 retest 取代 prior soak；**原始 .out 檔未上 Git** |
| 3 | **正式 in-cluster mTLS soak（canonical）** | `results/latest/soak/soak-50vu-30m.txt`（344L, tracked） | **45,664 req / 0% fail** / RPS=25.33 / p50=1,555ms / p95=5,266ms / p99=8,913ms | `docs/V2_NEXT_PHASE_REPORT.md` §14 標記為「本次為正式結果」；`COMPARISON.md` §Soak 亦引用 |

**不得合併的依據：**
- 第 1 輪與第 2 輪使用不同後端架構（Werkzeug vs gunicorn），k6 路徑不同（直連 port-forward vs in-cluster）
- 第 2 輪與第 3 輪雖皆 0% fail，但 k6 路徑不同（port-forward 18443 vs in-cluster mTLS via nginx:8443），RPS 不同（18.68 vs 25.33），p50 不同（2,270ms vs 1,555ms）
- `docs/V2_NEXT_PHASE_REPORT.md` 明確標註：「本次為正式結果，**未重新執行**（遵守 constraint：最新 soak 為 45,664 / 0% / p50=1555ms）」

### 2.3 效能資料重複出現檔案總覽

| 檔案 | 含 V1 36.34/38.37/0.89 | 含 V2 21.1% | 含 V2 45,664 | 含 V2 33,694 | 含 V2 16,412 | 含 350m 實驗 |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| `PERFORMANCE_REPORT.md` | ✅ | — | — | — | — | — |
| `FINAL_ENGINEERING_REPORT.md` §F | ✅ | — | — | — | — | — |
| `V2_IMPLEMENTATION_REPORT.md` §9 | ✅ | ✅ | — | — | ✅ | — |
| `V2_FINALIZATION_REPORT.md` §8 | ✅ | ✅ | — | — | ✅ | — |
| `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2/§3 | ✅ | ✅ | ✅ | — | ✅ | — |
| `thesis/load_tests/results/latest/COMPARISON.md` | ✅ | — | ✅ | — | — | ✅ |
| `docs/V2_ARCHITECTURE.md` §11 | — | — | — | — | — | ✅ |
| `docs/V2_NEXT_PHASE_REPORT.md` §13/§14 | — | — | ✅ | — | — | — |
| `thesis/load_tests/results/v2/gunicorn-fix-report.md` §3 | — | ✅ | — | ✅ | — | — |
| `thesis/load_tests/results/v2/manufacturer-agent-v2-final-report.md` §30-min soak | — | — | — | — | — | — |
| `thesis/load_tests/results/v2/v2-next-phase-baseline.md` §Phase 2 | — | — | — | — | — | ✅ |
| `INTERVIEW_PROJECT_DEEP_DIVE.md` §517/§743/§854 | ✅ | ✅ | ✅ | — | — | — |
| `docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §10 | ✅ | — | — | — | — | — |
| `v2/V2_CONSOLIDATED_REPORT.md` §HPA round 1/2 | — | — | — | — | — | — |

---

## 3. K8s / HPA / 部署文件重複定位（§4 要求）

### 3.1 涉及的 10 個檔案

| # | 檔案 | 行數 | Git 狀態 | 重點 |
|---|---|---:|---|---|
| 1 | `docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md` | 772 | `??` | §1 總覽、§2 14 步驟部署、§5 HPA 原理、§6 時間軸、§8 HPA vs CA、§10 負載測試與 HPA 驗證、§11 排錯 |
| 2 | `docs/V2_ARCHITECTURE.md` | 331 | `??` | §1 V1/V2 表、§3 K8s 佈局、§6.6 IOTA worker flow、§11 k6 表（350m）、§13 limitations、§14 HPA Profile A/B |
| 3 | `docs/V2_NEXT_PHASE_REPORT.md` | 250 | tracked | §12 HPA demo、§13 soak 45,664、§14 歷史比較 |
| 4 | `k8s/README.md` | 168 | `??` | V1 K8s 指南（5 secret steps + 8-step deploy + port-forward） |
| 5 | `V2_IMPLEMENTATION_REPORT.md` §4/§7/§12/§14 | 385 | `M` | k8s_v2/ 目錄結構、Pod 狀態表、HPA sizing rationale、validation status |
| 6 | `V2_FINALIZATION_REPORT.md` §3 | 166 | `M` | K8s state confirmation 表 |
| 7 | `thesis/load_tests/results/latest/hpa/hpa-profile-b-summary.md` | 47 | tracked | HPA 1→2→3 demo（min=1/max=3/CPU 50%） |
| 8 | `thesis/load_tests/results/v2/gunicorn-fix-report.md` §5 | 94 | tracked | HPA 3→4 實際觸發 |
| 9 | `thesis/load_tests/results/v2/manufacturer-agent-v2-final-report.md` §HPA | 119 | tracked | HPA scale-up 3→4（soak 期間） |
| 10 | `v2/V2_CONSOLIDATED_REPORT.md` §HPA round 1/2 | 473 | `??` | HPA round 1 FAILED → round 2 mechanism PASS |

### 3.2 重複內容定位

> **HPA 參數唯一權威來源（Task 4 校正）**：HPA `minReplicas` / `maxReplicas` / CPU `averageUtilization` 的**唯一權威來源為實際 K8s YAML manifests**——`k8s_v2/hpa/hpa.yaml`（Profile A：min=3/max=4/CPU 75%，含 3 支 HPA）與 `k8s_v2/hpa/hpa-demo-profile-b.yaml`（Profile B：min=1/max=3/CPU 50%）。`v2/raw_evidence/configs/hpa_before.yaml` 為 before-evidence（同 Profile A 數值）。所有 Markdown 文件引用的 HPA 參數值皆應以 YAML 為準，不得反向以文件為依據。
> **環境資源描述不一致（Task 4 校正）**：`k8s_v2/hpa/hpa.yaml` 檔首註記寫「本地 Docker Desktop K8s 通常只有 2 CPU + 1.5GB RAM」（且該檔為 Modified 狀態），但較新 in-cluster 精確證據 `thesis/load_tests/results/v2/v2-next-phase-baseline.md` 以 kubectl 實測「4 allocatable CPU cores, 7,992,588 Ki memory（約 7.62 GiB）」，`docs/V2_ARCHITECTURE.md` §13、`thesis/load_tests/results/latest/COMPARISON.md` 亦寫「4 CPU / ~7.7 GB RAM」。→ 結論：**YAML 註記的「2 CPU + 1.5GB」為過時**，應以 4 CPU / ~7.6–7.7 GiB 為準；但 §3.3 禁止修改 YAML，故本提案僅於 Markdown 側將環境引用統一指向精確證據，YAML 註記的更正列入 §10 G-1 待人工確認。

| 重複主題 | 出現檔案 | 建議保留位置 |
|---|---|---|
| **HPA Profile A（min=3/max=4/CPU 75%）參數表** | `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §2 步驟 13 + §5; `V2_ARCHITECTURE.md` §14; `V2_IMPLEMENTATION_REPORT.md` §12; `V2_FINALIZATION_REPORT.md` §3; `docs/V2_NEXT_PHASE_REPORT.md` §12 | **保留於 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §5.1**（最完整：min/max/CPU 字段說明 + 公式 + 優先序）；其餘 4 處改為 cross-reference |
| **HPA Profile B demo（min=1/max=3/CPU 50%）** | `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §2 步驟 14 + §5; `V2_ARCHITECTURE.md` §14; `docs/V2_NEXT_PHASE_REPORT.md` §12; `hpa-profile-b-summary.md`（結果檔） | **保留於 `hpa-profile-b-summary.md`**（實際 rescale 事件 + 還原程序）；其餘 3 處改為 cross-reference |
| **Docker Desktop 4CPU/~7.7GB RAM / ~91% CPU 飽和說明** | `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §3.7/§5; `V2_ARCHITECTURE.md` §13; `docs/V2_NEXT_PHASE_REPORT.md` §Appendix B; `v2/V2_CONSOLIDATED_REPORT.md` §HPA round 1 | **保留於 `V2_ARCHITECTURE.md` §13**（簡潔、定位明確）；其餘 3 處加 cross-reference |
| **Nginx 作為 sidecar / 流量路由** | `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §4; `V2_ARCHITECTURE.md` §3; `k8s/README.md` §deploy | **保留於 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §4**（含 mermaid 圖 + 端口表）；其餘 2 處加 cross-reference |
| **Secret 建立 5 步驟（DB/IOTA/CA/OTEL/TOKEN）** | `k8s/README.md` §secret; `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §2 步驟 6; `V2_ARCHITECTURE.md` §3 | **保留於 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §2 步驟 6**（最完整 [R]/[W] 標記）；`k8s/README.md` 加 cross-reference |
| **雙 MariaDB PVC（manufacturer + customer）** | `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §2 步驟 4; `V2_ARCHITECTURE.md` §3; `V2_IMPLEMENTATION_REPORT.md` §4; `V2_FINALIZATION_REPORT.md` §3 | **保留於 `V2_ARCHITECTURE.md` §3`（含部署時序圖引用）；其餘 3 處加 cross-reference |
| **IOTA Worker async flow（pending:{fm.id} sentinel + worker 排程）** | `V2_ARCHITECTURE.md` §6.6; `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §3.3/§4; `docs/V2_NEXT_PHASE_REPORT.md` §14 | **保留於 `V2_ARCHITECTURE.md` §6.6**（最完整：sentinel 值 + worker 命令 + 排程策略）；其餘 2 處加 cross-reference |
| **HPA 實驗結果（round 1 FAILED + round 2 mechanism PASS + demo 1→2→3）** | `v2/V2_CONSOLIDATED_REPORT.md` §HPA; `docs/V2_NEXT_PHASE_REPORT.md` §12; `hpa-profile-b-summary.md`; `gunicorn-fix-report.md` §5 | **各保留於各自的結果檔**（不可合併：round 1 = FAILED 輪；round 2 = mechanism PASS 輪；demo = Profile B 短 load；gunicorn §5 = soak 期間 3→4 觸發）；`v2/V2_CONSOLIDATED_REPORT.md` 與 `docs/V2_NEXT_PHASE_REPORT.md` 可互相引用 |

### 3.3 過時 / 已取代標記

| 檔案 | 現有取代標記 | 建議 |
|---|---|---|
| `thesis/load_tests/results/v2/manufacturer-agent-investigation.md` | 檔首標註「已由 final-report 取代」 | **第一階段**：加 `> ⚠️ 本文件已由 `manufacturer-agent-v2-final-report.md` 取代，僅供歷史對照。` |
| `thesis/load_tests/results/v2/v2-next-phase-baseline.md` | 檔首標註「已由 final-report 取代」 | **第一階段**：同上 |
| `k8s/README.md` | 無明確取代標記；為 V1 指南 | **第三階段**：確認是否需要保留 V1 指南；若保留，加「V1 指南，V2 請見 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md`」 |
| `docs/V2_ARCHITECTURE.md` §11 最後一行「30-min soak (50 VU) → (running)」 | **過時**（canonical soak 已存在於 `results/latest/soak/soak-50vu-30m.txt`） | **第二階段**：改為「30-min soak (50 VU) → 已完成：45,664 req / 0% fail / p50=1,555ms（詳見 `results/latest/soak/soak-50vu-30m.txt`）」 |

---

## 4. 其他工程文件重複定位（§5 要求）

### 4.1 `INTEGRATION_REPORT.md`（root, 175L, tracked）

- 內容：CI/CD 整合報告（GitHub Actions workflow、Docker build、K8s manifest validation）
- 重複點：
  - K8s manifest validation 步驟與 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §2 步驟 8–12 重疊
  - CI/CD 流程與 `CICD_REPRODUCIBILITY.md` 重疊
- 建議：
  - **第一階段**：加 cross-reference 至 `CICD_REPRODUCIBILITY.md`（CI/CD 可重現性）與 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md`（K8s 部署步驟）
  - 不需精簡正文（兩份文件各有獨立視角：INTEGRATION 偏整合結果，CICD 偏可重現性方法論）

### 4.2 `CICD_REPRODUCIBILITY.md`（root, 162L, tracked）

- 內容：CI/CD 可重現性（dependency pinning、build matrix、cache 策略）
- 重複點：
  - 與 `INTEGRATION_REPORT.md` 的 CI/CD 描述有重疊
  - 與 `DOCUMENT_JSON_DOCKERFILE_AUDIT.md` §Dockerfile 稽核有重疊（Dockerfile 相關）
- 建議：
  - **第一階段**：加 cross-reference 至 `INTEGRATION_REPORT.md`（整合結果）與 `DOCUMENT_JSON_DOCKERFILE_AUDIT.md` §J（Dockerfile 稽核）

### 4.3 `LOAD_TEST_INVENTORY.md`（root, 148L, `??`）

- 內容：k6 腳本 / 配置 / 結果檔案清單
- 重複點：
  - 與 `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §檔案清單 重疊
  - 與 `thesis/load_tests/README.md`（36L, tracked）重疊
- 建議：
  - **第三階段**：確認 `LOAD_TEST_INVENTORY.md`（root）與 `thesis/load_tests/README.md` 是否有必要兩份；若皆保留，加互引

### 4.4 `INTERVIEW_PROJECT_DEEP_DIVE.md`（root, 972L, tracked）

- 內容：面試深度分析（架構決策、效能、安全、擴展性）
- 重複點：
  - §效能段落（36.34/38.37/0.89/21.1/45,664）與上述效能文件重疊
  - §K8s 段落與 K8s 文件重疊
- 建議：
  - **第一階段**：效能段落加 cross-reference 至 `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md`（V1 權威源）與 `docs/V2_NEXT_PHASE_REPORT.md`（V2 正式 soak）
  - 面試深度分析本身有獨立價值（面筋決策脈絡、問答示例），**不需精簡**

### 4.5 `DOCUMENT_JSON_DOCKERFILE_AUDIT.md`（root, 1069L, `M`）

- 內容：文件 / JSON / Dockerfile 稽核
- 重複點：
  - §效能數據（17,934 / 33,694）與效能文件重疊
  - §Dockerfile 稽核與 `CICD_REPRODUCIBILITY.md` 重疊
- 建議：
  - **第一階段**：效能數據段落加 cross-reference；Dockerfile 段落加 cross-reference 至 `CICD_REPRODUCIBILITY.md`
  - 稽核報告本身有獨立價值（逐行稽核結果），**不需精簡**

### 4.6 `thesis/manufacturer_client/frontend/manufacturer/TEST_README.md`（204L, tracked）

- 內容：前端測試說明
- 重複點：與 `thesis/manufacturer_client/frontend/manufacturer/README.md`（32L, tracked）有部分重疊
- 建議：
  - **第一階段**：加 cross-reference 至 `README.md`（基本說明）
  - 不需精簡（測試說明有獨立價值）

### 4.7 `thesis/customer_agent/README.md`（37L, `??`）

- 內容：Customer Agent 基本說明
- 重複點：與 `INTEGRATION_REPORT.md` 的 component 描述重疊
- 建議：
  - **第一階段**：加 cross-reference 至 `INTEGRATION_REPORT.md`

### 4.8 `thesis/load_tests/README.md`（36L, tracked）

- 內容：load_tests 目錄說明
- 重複點：與 `LOAD_TEST_INVENTORY.md`（root）重疊
- 建議：
  - **第三階段**：確認是否需要兩份；若皆保留，加互引

---

## 5. 完整 Markdown 檔案清單（§6 要求）

> 以下列出專案中所有**有意義的** `.md` 檔案（排除 AI 工具設定、node_modules、`.git`、`openspec/`、`docs/` 中非核心文件）。
> 行數為 `wc -l` 結果；Git 狀態：`tracked` = 已追蹤（含 modified）、`??` = untracked、`new` = 本階段新增。

| 流水號 | 完整相對路徑 | 行數 | Git 狀態 | 文件定位 | 重複群組 | 建議 |
|:---:|---|---:|---|---|---|---|
| 001 | `PERFORMANCE_REPORT.md` | 225 | `??` | V1 效能報告（k6 10/30/50/100/200 VU + Nginx + mTLS + MariaDB thread + soak） | G1: V1 效能數據權威源 | 保留（權威源） |
| 002 | `FINAL_ENGINEERING_REPORT.md` | 278 | `??` | V1 最終工程報告（整合了 CI/CD、K8s、測試、效能、安全債務） | G1: 效能 §F 重複 V1 數據 | 保留；效能 §F 加 cross-ref 至 PERFORMANCE_REPORT.md |
| 003 | `INTEGRATION_REPORT.md` | 175 | tracked | CI/CD 整合報告（GitHub Actions、Docker build、K8s validation） | G2: CI/CD 重複 | 保留；加 cross-ref 至 CICD_REPRODUCIBILITY.md |
| 004 | `CICD_REPRODUCIBILITY.md` | 162 | tracked | CI/CD 可重現性（dependency pinning、build matrix、cache） | G2: CI/CD 重複 | 保留；加 cross-ref 至 INTEGRATION_REPORT.md |
| 005 | `LOAD_TEST_INVENTORY.md` | 148 | `??` | k6 腳本 / 配置 / 結果檔案清單 | G3: load_tests 清單重複 | 第三階段確認 |
| 006 | `INTERVIEW_PROJECT_DEEP_DIVE.md` | 972 | tracked | 面試深度分析（架構決策、效能、安全、擴展性） | G1+G4: 效能+K8s 段落重複 | 保留；效能/K8s 段落加 cross-ref |
| 007 | `DOCUMENT_JSON_DOCKERFILE_AUDIT.md` | 1069 | `M` | 文件/JSON/Dockerfile 稽核 | G1+G2: 效能+Dockerfile 段落重複 | 保留；效能/Dockerfile 段落加 cross-ref |
| 008 | `README.md` | 208 | tracked | 專案主 README（架構圖、組件、Docker Compose 部署） | G5: 架構描述 | 保留 |
| 009 | `v2/V2_CONSOLIDATED_REPORT.md` | 473 | `??` | V2 整合報告（HPA round 1/2、機制驗證、路徑對應） | G6: HPA 實驗結果 | 保留；加 cross-ref 至 docs/V2_NEXT_PHASE_REPORT.md |
| 010 | `docs/V2_ARCHITECTURE.md` | 331 | `??` | V2 架構文件（K8s 佈局、IOTA worker、k6 表、HPA Profile B、limitations） | G4: K8s/HPA 重複；G1: 350m 實驗結論 | 保留（架構權威源）；§11 過時行更新 |
| 011 | `docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md` | 772 | `??` | K8s 部署 + HPA 原理 + 實戰（14 步驟、HPA 原理、排錯） | G4: HPA/K8s 重複權威源 | 保留（K8s/HPA 權威源） |
| 012 | `docs/V2_NEXT_PHASE_REPORT.md` | 250 | tracked | V2 下一階段報告（14 步驟 PASS/FAIL、HPA demo、soak、歷史比較） | G4: HPA/K8s 重複；G1: 效能數據 | 保留；加 cross-ref |
| 013 | `k8s/README.md` | 168 | `??` | V1 K8s 指南（5 secret steps + 8-step deploy + port-forward） | G4: K8s 部署重複（V1 版） | 第三階段確認是否保留 |
| 014 | `V2_IMPLEMENTATION_REPORT.md` | 385 | `M` | V2 實施報告（架構變更、K8s manifests、k6、HPA sizing、follow-ups） | G4: HPA/K8s 重複；G1: k6 數據重複 | 保留；k6/HPA 段落加 cross-ref |
| 015 | `V2_FINALIZATION_REPORT.md` | 166 | `M` | V2 驗證報告（concurrency test、K8s state、k6 比較、follow-ups） | G4: HPA/K8s 重複；G1: k6 數據重複 | 保留；k6/K8s 段落加 cross-ref |
| 016 | `thesis/load_tests/README.md` | 36 | tracked | load_tests 目錄說明 | G3: 與 LOAD_TEST_INVENTORY 重複 | 第三階段確認 |
| 017 | `thesis/load_tests/K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` | 243 | `??` | k6 整合報告（V1+V2 全量數據表） | G1: 效能數據權威源（load_tests 版） | 保留（效能數據權威源之一） |
| 018 | `thesis/load_tests/CLEANUP_RECORD.md` | 52 | `??` | 檔案清理記錄（retest 取代 prior soak 等） | — | 保留（清理記錄） |
| 019 | `thesis/load_tests/results/latest/COMPARISON.md` | 86 | tracked | V2 各階段 k6 比較表（Before/Phase1/Phase2/baseline/350m/re-run） | G1: 效能數據 | 保留（比較表） |
| 020 | `thesis/load_tests/results/latest/soak/soak-50vu-30m.txt` | 344 | tracked | **正式 30-min soak**（45,664 req / 0% fail） | G1: V2 canonical soak | 保留（權威結果檔） |
| 021 | `thesis/load_tests/results/latest/hpa/hpa-profile-b-summary.md` | 47 | tracked | HPA 1→2→3 demo（min=1/max=3/CPU 50%） | G4: HPA 實驗 | 保留（HPA Profile B 結果） |
| 022 | `thesis/load_tests/results/v2/gunicorn-fix-report.md` | 94 | tracked | V2 gunicorn 修復 + before/after + HPA 3→4 | G1+G4 | 保留（gunicorn 修復報告） |
| 023 | `thesis/load_tests/results/v2/manufacturer-agent-v2-final-report.md` | 119 | tracked | V2 manufacturer 修復 + 30-min soak 0.33% fail | G1+G4 | 保留（取代 investigation.md） |
| 024 | `thesis/load_tests/results/v2/manufacturer-agent-investigation.md` | 191 | tracked | Manufacturer 調查（**已由 final-report 取代**） | G1+G4 | 第一階段加過時標記 |
| 025 | `thesis/load_tests/results/v2/v2-next-phase-baseline.md` | 92 | tracked | Baseline + 350m 實驗（**已由 final-report 取代**） | G1+G4 | 第一階段加過時標記 |
| 026 | `thesis/manufacturer_client/frontend/manufacturer/README.md` | 32 | tracked | 前端 README（基本說明） | G7: 前端文件 | 保留 |
| 027 | `thesis/manufacturer_client/frontend/manufacturer/TEST_README.md` | 204 | tracked | 前端測試說明 | G7: 前端文件 | 保留；加 cross-ref 至 README.md |
| 028 | `thesis/customer_agent/README.md` | 37 | `??` | Customer Agent 基本說明 | G8: 組件說明 | 保留；加 cross-ref 至 INTEGRATION_REPORT.md |
| 029 | `thesis/manufacturer_agent/ROUND_10_8_F_MANUFACTURER_AGENT_CONSOLIDATED_REPORT.md` | 396 | `??` | Manufacturer Agent Round 10.8.F 整合報告 | G9: 歷史報告 | 第三階段確認（可能是歷史版本，已由 V2_FINALIZATION 取代） |

> **校正（Task 4）**：原流水號 030「`docs/V2_IMPLEMENTATION_PLAN.md`（若存在）」經實查**該檔案不存在**，已移除。本清單最終確認為 **29 個**有意義的 `.md` 檔案。

**實際數量：29 個有意義的 `.md` 檔案**（排除 AI 工具設定、node_modules、`openspec/`、`.git`；校正後移除不存在的 V2_IMPLEMENTATION_PLAN.md）。

> 若加入 `thesis/load_tests/results/` 目錄下其他 `.md` 子檔案（如 `soak/` 目錄下的其他文件、`hpa/` 目錄下的其他文件），數量會增加。上述 29 個為**主要有意義的文件**。

## 6. 精簡提案（§7 要求）

### 6.1 分類標準

- **A（高信心精簡）**：重複內容明確、建議替代文字具體、風險低、可直接執行
- **B（保留 + 加 cross-ref）**：文件各有獨立價值，不需精簡正文，但加互相引用
- **C（暫不處理）**：需要進一步確認（如檔案是否過時、是否需要合併）

### 6.2 A 類：高信心精簡

#### A-1: `V2_IMPLEMENTATION_REPORT.md` §9 k6 數據 → 加 cross-ref 至權威源

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `V2_IMPLEMENTATION_REPORT.md` |
| 章節標題 | §9 k6 V2 Load Test Results |
| 重複內容 | §9.1 表格含 V1 36.34%/38.37% fail 數據、§9.3 含 V1 0.89% + V2 21.1% soak 數據 |
| 建議保留位置 | `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2（V1 權威源）+ `docs/V2_NEXT_PHASE_REPORT.md` §13（V2 canonical soak） |
| 建議替代文字 | 在 §9.1 表格前加：「> 完整 V1 k6 數據詳見 `thesis/load_tests/K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2。V2 canonical soak（45,664 req / 0% fail）詳見 `docs/V2_NEXT_PHASE_REPORT.md` §13。」 |
| 風險 | 低（加註不刪內容） |
| 信心等級 | 高 |

#### A-2: `V2_FINALIZATION_REPORT.md` §8 k6 比較表 → 加 cross-ref

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `V2_FINALIZATION_REPORT.md` |
| 章節標題 | §8 V1 vs V2 Load-Test Comparison |
| 重複內容 | §8-A/§8-B/§8-C 表格含 V1 36.34%/38.37%/0.89% + V2 21.1% 數據 |
| 建議保留位置 | 同上（A-1 的權威源） |
| 建議替代文字 | 在 §8 開頭加：「> 本表為 V1↔V2 比較摘要。完整 V1 k6 數據：`K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2。V2 canonical soak：`docs/V2_NEXT_PHASE_REPORT.md` §13（45,664 req / 0% fail）。注意：本報告 §8-C 的 V2 21.1% fail 為 **FAILED 輪**（`v2_k6_soak30.json`），非正式結果；正式 0% fail 結果見上述引用。」 |
| 風險 | 低 |
| 信心等級 | 高 |

#### A-3: `docs/V2_ARCHITECTURE.md` §11 過時「30-min soak (running)」→ 更新

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `docs/V2_ARCHITECTURE.md` |
| 章節標題 | §11 k6 Performance Testing |
| 重複內容 | 最後一行「30-min soak (50 VU) | — | — | — | — | (running)」已過時（canonical soak 已完成） |
| 建議保留位置 | 就地更新 |
| 建議替代文字 | 將「(running)」改為「✅ 已完成：45,664 req / 0% fail / p50=1,555ms（詳見 `thesis/load_tests/results/latest/soak/soak-50vu-30m.txt`）」 |
| 風險 | 低（事實性更新） |
| 信心等級 | 高 |

#### A-4: `thesis/load_tests/results/v2/manufacturer-agent-investigation.md` → 加過時標記

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `thesis/load_tests/results/v2/manufacturer-agent-investigation.md` |
| 章節標題 | 檔首 |
| 重複內容 | 整個文件已被 `manufacturer-agent-v2-final-report.md` 取代 |
| 建議保留位置 | 原地保留（歷史價值） |
| 建議替代文字 | 在檔首加：「> ⚠️ **本文件已由 `manufacturer-agent-v2-final-report.md` 取代，僅供歷史對照。** 最新結果請參閱 `manufacturer-agent-v2-final-report.md`。」 |
| 風險 | 低 |
| 信心等級 | 高 |

#### A-5: `thesis/load_tests/results/v2/v2-next-phase-baseline.md` → 加過時標記

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `thesis/load_tests/results/v2/v2-next-phase-baseline.md` |
| 章節標題 | 檔首 |
| 重複內容 | 整個文件已被 `manufacturer-agent-v2-final-report.md` 取代 |
| 建議保留位置 | 原地保留（歷史價值） |
| 建議替代文字 | 在檔首加：「> ⚠️ **本文件已由 `manufacturer-agent-v2-final-report.md` 取代，僅供歷史對照。** 350m 實驗結論請參閱 `docs/V2_ARCHITECTURE.md` §11。」 |
| 風險 | 低 |
| 信心等級 | 高 |

### 6.3 B 類：保留 + 加 cross-ref

#### B-1: `k8s/README.md`（V1 K8s 指南）→ 加 cross-ref 至 V2 指南

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `k8s/README.md` |
| 章節標題 | 檔首 |
| 重複內容 | §secret 建立 5 步驟與 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §2 步驟 6 重疊 |
| 建議保留位置 | 原地保留（V1 指南有獨立價值） |
| 建議替代文字 | 在檔首加：「> **V2 部署請見 `docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md`（含 14 步驟、HPA 原理、排錯）。本文件為 V1 指南。**」 |
| 風險 | 低 |
| 信心等級 | 高 |

#### B-2: `INTEGRATION_REPORT.md` → 加 cross-ref 至 CICD_REPRODUCIBILITY.md

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `INTEGRATION_REPORT.md` |
| 章節標題 | 全文 |
| 重複內容 | CI/CD 流程描述與 `CICD_REPRODUCIBILITY.md` 重疊 |
| 建議替代文字 | 在 CI/CD 段落加：「> 可重現性方法論（dependency pinning、build matrix、cache 策略）詳見 `CICD_REPRODUCIBILITY.md`。」 |
| 風險 | 低 |
| 信心等級 | 高 |

#### B-3: `INTERVIEW_PROJECT_DEEP_DIVE.md` 效能段落 → 加 cross-ref

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `INTERVIEW_PROJECT_DEEP_DIVE.md` |
| 章節標題 | §效能（~line 482-530） |
| 重複內容 | V1 36.34/38.37/0.89 + V2 21.1/45,664 數據 |
| 建議替代文字 | 在效能段落開頭加：「> 完整效能數據：V1 見 `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2；V2 canonical soak 見 `docs/V2_NEXT_PHASE_REPORT.md` §13。」 |
| 風險 | 低 |
| 信心等級 | 高 |

#### B-4: `DOCUMENT_JSON_DOCKERFILE_AUDIT.md` 效能段落 → 加 cross-ref

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `DOCUMENT_JSON_DOCKERFILE_AUDIT.md` |
| 章節標題 | §效能數據（~line 936） |
| 重複內容 | 17,934 / 33,694 效能數據 |
| 建議替代文字 | 加：「> 完整效能數據：V1 見 `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2；V2 見 `docs/V2_NEXT_PHASE_REPORT.md` §13。」 |
| 風險 | 低 |
| 信心等級 | 高 |

#### B-5: `thesis/manufacturer_client/frontend/manufacturer/README.md` ↔ `TEST_README.md` → 互相 cross-ref

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `thesis/manufacturer_client/frontend/manufacturer/README.md` + `TEST_README.md` |
| 章節標題 | 各檔首 |
| 建議替代文字 | README.md 加：「> 測試說明詳見 `TEST_README.md`」；TEST_README.md 加：「> 基本說明詳見 `README.md`」 |
| 風險 | 低 |
| 信心等級 | 高 |

### 6.4 C 類：暫不處理（需進一步確認）

#### C-1: `LOAD_TEST_INVENTORY.md`（root）vs `thesis/load_tests/README.md` → 確認是否需合併

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `LOAD_TEST_INVENTORY.md`（root, 148L, `??`）+ `thesis/load_tests/README.md`（36L, tracked） |
| 問題 | 兩者皆描述 load_tests 目錄結構；是否需要兩份？root 版是否為過時？ |
| 建議 | 確認 `LOAD_TEST_INVENTORY.md` 是否已被 `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` 取代；若是，可標記為歷史 |
| 信心等級 | 低（需確認） |

#### C-2: `thesis/manufacturer_agent/ROUND_10_8_F_MANUFACTURER_AGENT_CONSOLIDATED_REPORT.md`（396L, `??`）→ 確認是否過時

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `thesis/manufacturer_agent/ROUND_10_8_F_MANUFACTURER_AGENT_CONSOLIDATED_REPORT.md` |
| 問題 | 此為 Round 10.8.F 整合報告；是否已被 `V2_FINALIZATION_REPORT.md` + `manufacturer-agent-v2-final-report.md` 取代？ |
| 建議 | 確認後加過時標記或標記為歷史版本 |
| 信心等級 | 低（需確認） |

#### C-3: `k8s/README.md`（V1 指南）→ 確認是否需要保留

| 項目 | 內容 |
|---|---|
| 檔案路徑 | `k8s/README.md`（168L, `??`） |
| 問題 | V2 已有 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md`（772L）；V1 指南是否有保留價值？ |
| 建議 | 若保留，加 V1 標記 + cross-ref 至 V2 指南；若不需保留，可移至 `results/archive/` |
| 信心等級 | 低（需確認） |

### 6.5 執行計畫（三階段）

#### 第一階段：低風險引用整理（A 類 + B 類全部）

> 目標：加 cross-reference 與過時標記，**不刪改任何正文**。
> 預估時間：30–45 分鐘
> 風險：極低（純新增註記）

| 序 | 項目 | 檔案 | 動作 |
|---:|---|---|---|
| 1 | A-1 | `V2_IMPLEMENTATION_REPORT.md` | §9 加 cross-ref |
| 2 | A-2 | `V2_FINALIZATION_REPORT.md` | §8 加 cross-ref + 21.1% FAILED 輪註記 |
| 3 | A-3 | `docs/V2_ARCHITECTURE.md` | §11 過時行更新 |
| 4 | A-4 | `thesis/load_tests/results/v2/manufacturer-agent-investigation.md` | 檔首加過時標記 |
| 5 | A-5 | `thesis/load_tests/results/v2/v2-next-phase-baseline.md` | 檔首加過時標記 |
| 6 | B-1 | `k8s/README.md` | 檔首加 V1 標記 + cross-ref |
| 7 | B-2 | `INTEGRATION_REPORT.md` | CI/CD 段落加 cross-ref |
| 8 | B-3 | `INTERVIEW_PROJECT_DEEP_DIVE.md` | 效能段落加 cross-ref |
| 9 | B-4 | `DOCUMENT_JSON_DOCKERFILE_AUDIT.md` | 效能段落加 cross-ref |
| 10 | B-5 | `thesis/manufacturer_client/frontend/manufacturer/README.md` + `TEST_README.md` | 互相 cross-ref |

#### 第二階段：重複文字精簡

> 目標：將重複段落替換為 cross-reference（**需確認後執行**）
> 預估時間：60–90 分鐘
> 風險：中（需逐段確認）

| 序 | 項目 | 檔案 | 動作 |
|---:|---|---|---|
| 1 | HPA Profile A 參數表 | `V2_ARCHITECTURE.md` §14 / `V2_IMPLEMENTATION_REPORT.md` §12 / `V2_FINALIZATION_REPORT.md` §3 | 將重複參數表替換為「HPA Profile A 參數詳見 `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §5.1」 |
| 2 | HPA Profile B demo | `V2_ARCHITECTURE.md` §14 / `docs/V2_NEXT_PHASE_REPORT.md` §12 | 將重複 demo 描述替換為「HPA Profile B demo 結果詳見 `thesis/load_tests/results/latest/hpa/hpa-profile-b-summary.md`」 |
| 3 | Docker Desktop 環境限制 | `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §5 / `docs/V2_NEXT_PHASE_REPORT.md` §Appendix B / `v2/V2_CONSOLIDATED_REPORT.md` §HPA | 將重複「4CPU/~7.7GB/~91% CPU」描述替換為「環境限制詳見 `V2_ARCHITECTURE.md` §13」 |
| 4 | V1 效能數據（36.34/38.37/0.89） | `FINAL_ENGINEERING_REPORT.md` §F / `V2_IMPLEMENTATION_REPORT.md` §9 / `V2_FINALIZATION_REPORT.md` §8 / `INTERVIEW_PROJECT_DEEP_DIVE.md` / `K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §10 | 將重複數據替換為「V1 效能數據詳見 `PERFORMANCE_REPORT.md` §4/§9」 |

> **注意**：第二階段需逐段確認，不宜一次性執行。建議先執行第一階段（全部 A+B），確認無問題後再逐項執行第二階段。

#### 第三階段：需進一步確認的文件整合

> 目標：合併、歸併、或標記為過時（**需人工確認後執行**）
> 預估時間：依確認結果而定

| 序 | 項目 | 檔案 | 問題 |
|---:|---|---|---|
| 1 | C-1 | `LOAD_TEST_INVENTORY.md` vs `thesis/load_tests/README.md` | 是否需要兩份？root 版是否過時？ |
| 2 | C-2 | `thesis/manufacturer_agent/ROUND_10_8_F_*.md` | 是否已被 V2 報告取代？是否可標記為歷史？ |
| 3 | C-3 | `k8s/README.md`（V1） | 是否需要保留？是否可移至 `results/archive/`？ |

---

## 7. 效能數據對照表（精簡後應維持的唯一數據）

### 7.1 V1 權威數據（保留於 `PERFORMANCE_REPORT.md` + `K6_LOAD_TESTS_CONSOLIDATED_REPORT.md` §2）

| 場景 | 數值 | 失敗率 |
|---|---|---|
| 100 VU / 60s | 1,186 req | **36.34%** |
| 200 VU / 60s | 1,858 req | **38.37%** |
| 30-min soak 50 VU | 17,934 req | **0.89%**（threshold crossed → FAILED） |
| Nginx 50 VU / 60s | 1,200 req | p50=2,493ms |

### 7.2 V2 三次 30-min soak（**三輪不同實驗，不得合併**）

| # | 輪次 | 結果檔 | 數值 | 失敗率 |
|---|---|---|---|---|
| 1 | V2 初始（Werkzeug 時期） | `v2_k6_soak30.json` / `results/v2/k6_soak30.json` | 16,412 req / RPS=9.02 | **21.1%（FAILED 輪）** |
| 2 | gunicorn 修復後 retest | `thesis/load_tests/retest_soak30.out`（**未納入 Git**，`.gitignore:32` 顯式 ignore；本機 only） | 33,694 req / RPS=18.68 / p50=2,270ms | **0%（SUCCESS 輪）** |
| 3 | 正式 in-cluster mTLS | `results/latest/soak/soak-50vu-30m.txt`（tracked） | 45,664 req / RPS=25.33 / p50=1,555ms / p95=5,266ms | **0%（canonical）** |

### 7.3 V2 其他效能數據（保留於各結果檔）

| 數據 | 結果檔 | 數值 |
|---|---|---|
| 350m CPU 實驗（變差） | `v2-next-phase-baseline.md` / `V2_ARCHITECTURE.md` §11 | 1.26%→8.01% fail / p95 +1,980ms |
| gunicorn before/after | `gunicorn-fix-report.md` §3 | v100: 10.38→225.84 RPS；soak: 21.1%→0% fail |
| HPA Profile B demo | `hpa-profile-b-summary.md` | 2,420 req / 0% fail / p50=3,299ms |
| HPA 3→4 觸發 | `gunicorn-fix-report.md` §5 | customer-agent 3→4（soak 期間） |
| Manufacturer 30-min soak | `manufacturer-agent-v2-final-report.md` | 30,705 req / 0.33% fail / node CPU ~92-93% |

---

## 8. 風險總覽

| 風險 | 影響 | 緩解 |
|---|---|---|
| 精簡後讀者找不到數據 | 中 | 每個精簡段落保留 cross-reference 至權威源 |
| 過時標記誤標（誤刪有效文件） | 高 | 第一階段僅加標記不刪；C 類暫不處理 |
| cross-reference 路徑錯誤 | 中 | 每個路徑先經 `find` 驗證後再寫入 |
| 三輪 soak 被誤合併 | 高 | §7.2 明確標記三輪不同實驗，不得合併 |
| Git 狀態變化 | 低 | 每階段執行前確認 `git status` |

---

## 9. 後續步驟

1. **第一階段**（A+B 類）：依 §6.5 執行計畫逐項加 cross-reference 與過時標記（10 項，30–45 min）
2. **確認第一階段結果**：檢查所有 cross-reference 路徑正確性
3. **第二階段**（重複文字精簡）：依 §6.5 第二階段逐項執行（4 項，60–90 min）
4. **第三階段**（C 類）：依確認結果處理（3 項，時間不定）
5. **最終驗證**：`git status` 確認無未預期變更；全文搜索確認 cross-reference 路徑正確

---

## 10. 待人工確認項（Task 4 新增）

> 以下各項因涉及「YAML 內容修改」或「跨實驗輪次合併」等高風險動作，**未在本次執行**，列出供人工決策。

| 編號 | 項目 | 證據 | 建議動作（人工） |
|---|---|---|---|
| G-1 | `k8s_v2/hpa/hpa.yaml` 檔首註記「本地 Docker Desktop K8s 通常只有 2 CPU + 1.5GB RAM」與 in-cluster kubectl 精確證據（4 cores / 7.62 GiB，見 `thesis/load_tests/results/v2/v2-next-phase-baseline.md` 第 14 行）不一致 | YAML 註記過時；§3.3 禁止修改 YAML；`docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md` §8.2 第 514 行「~2 CPU + 1.5GB RAM 量級，見 `hpa.yaml` 註記」亦引用此過時說法 | 人工確認後：(a) 將 `hpa.yaml` 檔首註記改為「4 CPU / ~7.6–7.7 GiB（見 `v2-next-phase-baseline.md` kubectl 證據）」；(b) 同步校正 `docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md` 第 184、514 行的環境描述 |
| G-2 | 三輪 V2 30-min soak（FAILED 21.1% / gunicorn retest 0% 33,694 req / in-cluster canonical 0% 45,664 req）是否合併為「三輪完整歷史」的單一 summary 表格 | 三輪實驗時期不同（Werkzeug→gunicorn→in-cluster mTLS），且第 2 輪 `thesis/load_tests/retest_soak30.out` 未納入 Git（`.gitignore:32` 顯式 ignore，本機 only） | 人工確認：(a) 維持現狀（三輪各自保留於結果檔，不建 summary）；(b) 建 summary 表格但明確標記三輪時期與 k6 路徑差異；(c) 將 `retest_soak30.out` 解除 gitignore 併入 repo（可能含敏感數據，需安全評估） |
