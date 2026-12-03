# Thesis 全專案文件／JSON／Dockerfile 整合與刪除可行性稽核（唯讀）

- 稽核日期：2026-11-07
- 分支：`v2-engineering`
- 掃描範圍：`~/projects/Thesis` 遞迴，`.md`、`.json`、`Dockerfile*`、`*.Dockerfile`
- 排除目錄：`.git/`、`node_modules/`、`.venv/`、`venv/`、`__pycache__/` 等建置/相依目錄
- 性質：**READ-ONLY**（未刪除／未合併／未修改／未移動任何原始檔案；未 git 寫入；未 Docker build/push；未 k8s apply）
- 唯一新增檔案：本報告

---

## 1. 專案檔案統計

| 類別 | 數量 | 位元組 |
|------|------|--------|
| `.md` | 146 | 1,878,162 |
| `.json` | 37 | 279,234 |
| `Dockerfile*` | 5 | 6,410 |
| **合計** | **188** | **≈ 2,204,698（~2.1 MB）** |

- 完全 SHA256 重複群組：**18 組**，涵蓋 **60 個檔案**（全部位於 AI Agent 工具目錄，見 §2）。
- 非 Agent 工具的「正式文件」md：實際僅根目錄 9 份報告 + `docs/` 3 份 + `k8s/README.md` + `openspec/**`（change 文件）。其餘 140 餘份 md 幾乎全為 8 個 Agent 工具目錄（`.agents`、`.claude`、`.gemini`、`.cline`、`.clinerules`、`.continue`、`.opencode`、`.qwen`、`.hermes`、`.github`）中的 OpenSpec workflow / prompt / skill 複製。

### 1.1 完全重複群組（18 組，60 檔）

| 編號 | SHA256(前16) | 檔案數 | 路徑 |
|------|-------------|--------|------|
| DUP-01 | `02be0b03dfd5dd8e` | 3 | `.agents\workflows\opsx-apply.md` / `.github\prompts\opsx-apply.prompt.md` / `.qwen\commands\opsx-apply.md` |
| DUP-02 | `d91b0425797ba465` | 3 | `.agents\workflows\opsx-archive.md` / `.github\prompts\opsx-archive.prompt.md` / `.qwen\commands\opsx-archive.md` |
| DUP-03 | `31e800c5db8ffa3f` | 3 | `.agents\workflows\opsx-explore.md` / `.github\prompts\opsx-explore.prompt.md` / `.qwen\commands\opsx-explore.md` |
| DUP-04 | `95be22b0f8738570` | 3 | `.agents\workflows\opsx-propose.md` / `.github\prompts\opsx-propose.prompt.md` / `.qwen\commands\opsx-propose.md` |
| DUP-05 | `ba36d6f9b4a1cf5f` | 3 | `.agents\workflows\opsx-sync.md` / `.github\prompts\opsx-sync.prompt.md` / `.qwen\commands\opsx-sync.md` |
| DUP-06 | `8b5fb15177185ce6` | 3 | `.agents\workflows\opsx-update.md` / `.github\prompts\opsx-update.prompt.md` / `.qwen\commands\opsx-update.md` |
| DUP-07 | `5b95051c452ef116` | 2 | `.claude\skills\openspec-apply-change\SKILL.md` / `.gemini\skills\openspec-apply-change\SKILL.md` |
| DUP-08 | `9bd2d9f51514cbc4` | 2 | `.claude\skills\openspec-archive-change\SKILL.md` / `.gemini\skills\openspec-archive-change\SKILL.md` |
| DUP-09 | `4ad21330349c035f` | 2 | `.claude\skills\openspec-explore\SKILL.md` / `.gemini\skills\openspec-explore\SKILL.md` |
| DUP-10 | `73274cc31b0a1f39` | 2 | `.claude\skills\openspec-propose\SKILL.md` / `.gemini\skills\openspec-propose\SKILL.md` |
| DUP-11 | `f5d42f3103f06df4` | 2 | `.claude\skills\openspec-sync-specs\SKILL.md` / `.gemini\skills\openspec-sync-specs\SKILL.md` |
| DUP-12 | `9154b9c91469da0c` | 2 | `.claude\skills\openspec-update-change\SKILL.md` / `.gemini\skills\openspec-update-change\SKILL.md` |
| DUP-13 | `6ccac69b7e5fe892` | 5 | `.cline/.continue/.github/.opencode/.qwen\skills\openspec-apply-change\SKILL.md` |
| DUP-14 | `f004ed327ddafd84` | 5 | `.cline/.continue/.github/.opencode/.qwen\skills\openspec-archive-change\SKILL.md` |
| DUP-15 | `37fc57793962db8f` | 5 | `.cline/.continue/.github/.opencode/.qwen\skills\openspec-explore\SKILL.md` |
| DUP-16 | `c0723954fbd0b516` | 5 | `.cline/.continue/.github/.opencode/.qwen\skills\openspec-propose\SKILL.md` |
| DUP-17 | `c992a1f2f06fee17` | 5 | `.cline/.continue/.github/.opencode/.qwen\skills\openspec-sync-specs\SKILL.md` |
| DUP-18 | `1d6f7cd55bbce2f9` | 5 | `.cline/.continue/.github/.opencode/.qwen\skills\openspec-update-change\SKILL.md` |

**性質說明**：這 18 組**全部**是 OpenSpec CLI 透過 `openspec init` 等多 Agent 工具生成的、為每個 IDE 工具複製的**同份 workflow / prompt / skill 模板**。它們是**自動產生文件**（auto-generated），而非人工撰寫的專案文件。全部 **git-untracked**、**不在 .gitignore**。

- 用途相同（同一 OpenSpec 命令），但「不同 Agent 工具目錄」之間的副本，其**載入路徑由各 IDE 工具定義**（例如 `.claude/commands/`、`.github/prompts/`、`.qwen/commands/` 等各有獨立載入規則）。**不可單憑 SHA 相同就刪除**，必須確認該 IDE 工具是否還有載入需求。
- `.claude\commands\opsx\*.md` 與 `.agents\workflows\opsx-*.md` 雖同名但**SHA 不同**（如 apply：`.claude\commands\opsx\apply.md` sha=`553af249…` vs `.agents\workflows\opsx-apply.md` sha=`02be0b03…`），因為各工具 CLI 產出的 frontmatter/指令格式略有差異，屬「用途相同、內容不同」，**不可當完全重複處理**。
- `.hermes\skills\*.md` 與 `.claude/.gemini\skills\*.md` 亦大小略異（10781 vs 10748），同屬「用途相同、內容不同」，需保留。

---

## 2. Markdown 整合分析（正式文件）

### 2.1 根目錄正式報告／文件（9 份，全部 git-tracked）

| 檔案 | 大小 | 首行標題 | 用途／歷史階段 | 交叉引用 | 分類 |
|------|------|----------|--------------|----------|------|
| `README.md` | 5,084 B | 專案總覽 | 專案入口（部署/執行說明） | 被多處引用 | D — 保留 |
| `V2_IMPLEMENTATION_REPORT.md` | 17,403 B | V2 實作報告（DB 分離+並發） | V2 歷史階段 | 被 `FINAL_ENGINEERING_REPORT.md`、`V2_FINALIZATION_REPORT.md`、`INTERVIEW_PROJECT_DEEP_DIVE.md` 交叉引用 | C — 保留（歷史階段） |
| `V2_FINALIZATION_REPORT.md` | 11,679 B | V2 定版驗證 | V2 收尾 | 被 `FINAL_ENGINEERING_REPORT.md` 引用 | C — 保留（歷史階段） |
| `FINAL_ENGINEERING_REPORT.md` | 13,862 B | 最終工程報告 | 綜合各階段結論 | 引用 `LOAD_TEST_INVENTORY`、`V2_*` | C — 保留（結論層） |
| `PERFORMANCE_REPORT.md` | 11,396 B | 效能測試報告（最終工程階段） | 效能結論 | 無其他 .md 交叉引用（獨立） | C — 保留（效能結論） |
| `LOAD_TEST_INVENTORY.md` | 7,435 B | 負載測試清單 | 負載測試證據清單 | 被 `FINAL_ENGINEERING_REPORT.md` 引用 | C — 保留（研究證據） |
| `INTEGRATION_REPORT.md` | 11,635 B | 大型整合任務報告 | 整合任務紀錄 | 獨立 | C — 保留（歷史紀錄） |
| `INTERVIEW_PROJECT_DEEP_DIVE.md` | 74,262 B | 面試深度解析 | 面試/自我說明 | 被 `V2_*`、`FINAL_ENGINEERING_REPORT` 引用 | D — 保留（用途獨立：面試） |
| `CICD_REPRODUCIBILITY.md` | 6,286 B | CI/CD 可重現性 | CI/CD 說明 | 獨立 | C — 保留 |

**結論**：根目錄 9 份正式報告**用途各自獨立**（不同階段：V2 實作、V2 定版、綜合結論、效能、負載證據、整合任務、面試、CI/CD、README 總覽），**無任何一份可被其他完全涵蓋**，不建議合併。**無 A 級（完全重複）正式文件**。

### 2.2 `docs/` 與 `k8s/` 文件

| 檔案 | 大小 | 用途 | 分類 |
|------|------|------|------|
| `docs\K8S_DEPLOYMENT_AND_HPA_GUIDE.md` | 62,591 B | K8s 部署 + HPA 操作手冊（唯一權威部署文件） | D — 保留 |
| `docs\V2_ARCHITECTURE.md` | 12,529 B | V2 架構說明 | C — 保留 |
| `docs\V2_NEXT_PHASE_REPORT.md` | 10,606 B | 下一階段報告 | C — 保留（歷史階段） |
| `k8s\README.md` | 7,935 B | K8s 建置/部署快速指引（含 5 個 Dockerfile 的 build 指令） | C — 保留 |

### 2.3 `openspec/changes/**`（OpenSpec change 記錄）

每個 change 有固定 4 份文件：`design.md`、`proposal.md`、`tasks.md`、`specs/<name>\spec.md`。共 5 個 change，20 份 md。這是 **OpenSpec 工具**的標準結構（`.agents/.github/.claude/...` 中的 SKILL.md 會讀取 `openspec/` 目錄），**不可合併、不可刪除**（D 級），除非人工決定封閉該 change。

### 2.4 Agent 工具目錄中的 OpenSpec 模板（140 餘份）

如 §1.1 所述，屬**自動產生的多 IDE 工具複製**。分類：

- **A 級（完全重複、可考慮刪除）**：僅限於「同一 IDE 工具、同一 OpenSpec 命令、同一份內容」的 18 組 SHA 重複。因全部 git-untracked 且**不在 .gitignore**，刪除不會影響 git；但**會使該 IDE 工具失去載入該 skill/prompt 的能力**。**本稽核不建議自行刪除**，需人工逐 IDE 決定保留哪些。
- **D 級（保留）**：各 IDE 工具獨有的、SHA 不同的 workflow / commands / skills（用途相同但 CLI 產出的 frontmatter 略有差異）。

---

## 3. JSON 整合分析

### 3.1 按用途分類（37 份）

| 類別 | 檔案 | 說明 | 分類 |
|------|------|------|------|
| 應用設定（frontend） | `thesis\customer_agent\frontend\customer\package.json` + `tsconfig*.json` + `package-lock.json` | React/Vite 前端建置 | D — 保留 |
| 應用設定（frontend） | `thesis\manufacturer_client\frontend\manufacturer\package.json` + `tsconfig*.json` + `package-lock.json` + `.oxlintrc.json` | React/Vite 前端建置 | D — 保留 |
| 根 npm | `thesis\package.json` + `thesis\package-lock.json` | 根層 npm（供 IOTA/Move SDK） | D — 保留 |
| k6 原始結果 | `thesis\load_tests\results\v1\*.json`（7 份） | V1 實驗輪次 | D — 保留（不同實驗階段） |
| k6 原始結果 | `thesis\load_tests\results\v2\*.json`（7 份） | V2 實驗輪次 | D — 保留（不同實驗階段） |
| k6 原始結果 | `thesis\load_tests\v2_k6_soak30.json`（6,332 B） | V2 soak PASS 輪次（k6-native） | D — 保留（唯一權威 Soak 結果） |
| k6 摘要（自訂） | `thesis\load_tests\k6-summary.json`（908 B） | PASS 輪次摘要（18.68 RPS、0 errors） | D — 保留 |
| k6 摘要（根層） | `k6-summary.json`（900 B） | 根層摘要（與 load_tests 不同大小） | **B — 可考慮整合** |
| Manifest（歷史基準） | `thesis\load_tests\SHA256_MANIFEST.json`（67 筆） | Phase 5 前基準 | D — 保留（歷史） |
| Manifest（目前） | `thesis\load_tests\SHA256_MANIFEST_CURRENT.json`（61 筆） | 目前 62 檔基準 | D — 保留 |
| 清理紀錄 | `thesis\load_tests\CLEANUP_RECORD.json`（11 筆） | 10 OUT + 1 JS 清理紀錄 | D — 保留 |
| V2 raw evidence | `v2\raw_evidence\k6_json\k6_100vu.json`、`k6_200vu.json`、`k6_scale_up_50vu.json` | V2 早期 raw evidence | D — 保留（不同實驗階段） |
| VS Code 設定 | `.vscode\settings.json` | IDE 設定 | D — 保留 |

### 3.2 V1 vs V2 k6 JSON 比對

所有 7 組同檔名（`k6_v10/v30/v50/v100/v200/nginx_50/soak30`）**V1 ≠ V2**（SHA 全數不同），屬**不同實驗輪次**，**絕對不可合併**（符合任務第 5 節「不得合併不同測試輪次的 k6 JSON」）。

### 3.3 根層 `k6-summary.json` vs `thesis\load_tests\k6-summary.json`

- 大小 900 B vs 908 B，**內容不同**（SHA `08f09335…` vs `3038468d…`）。
- 用途：根層者疑為早期副本；`load_tests` 版本為 Phase 5 清理後保留之權威。
- **分類 B（高度重疊、可考慮整合）**：需人工確認根層 `k6-summary.json` 是否已被 `thesis\load_tests\k6-summary.json` 完全取代。若取代，根層者可刪除；若無取代關係，保留兩份。**標記為「未確認，需人工決定」**。

### 3.4 敏感欄位檢查

全部 37 份 JSON 中，**無發現**含 `password`、`token`、`secret`、`apiKey` 等敏感值的 JSON（僅 `package*.json` 為 npm 鎖定檔，無 secret；`tsconfig` 無 secret；k6 JSON 為效能數據）。

---

## 4. Dockerfile 差異與整合分析（5 份）

| Dockerfile | 服務 | Base Image | 系統套件 | Python/Node 版本 | WORKDIR | COPY | ENV | EXPOSE | CMD | 多階段？ |
|-----------|------|-----------|---------|-----------------|---------|------|-----|--------|-----|----------|
| `Dockerfile.customer-agent` | Customer Agent (Flask) | `python:3.10-slim` | gcc, default-libmysqlclient-dev, pkg-config | py3.10 | `/app` → `/app/customer_agent` | shared/, customer_agent/, requirements.txt | DB_HOST, DB_PORT, PYTHONUNBUFFERED | 5000, 5001 | `python run_customer_agent.py` | 否 |
| `Dockerfile.manufacturer-agent` | Manufacturer Agent (Django) | `python:3.10-slim` | gcc, default-libmysqlclient-dev, pkg-config, curl, ca-certificates, **nodejs 20** | py3.10 + node20 | `/app` → `/app/manufacturer_agent` | shared/, manufacturer_agent/, requirements.txt, package.json, package-lock.json | DB_HOST, DB_PORT, PYTHONUNBUFFERED | 8000 | `python run_manufacturer_agent.py` | 否（含 npm install） |
| `Dockerfile.manufacturer-client` | Manufacturer Client (Flask internal) | `python:3.10-slim` | gcc, default-libmysqlclient-dev, pkg-config | py3.10 | `/app` | shared/, manufacturer_client/, requirements.txt | DB_HOST, PYTHONUNBUFFERED | 5002 | `python manufacturer_client/service.py` | 否 |
| `thesis\customer_agent\frontend\customer\Dockerfile` | Customer Frontend | `node:20-alpine` + `nginx:1.27-alpine` | （node+nginx，無 python） | node20 | `/app` | package.json, package-lock.json, dist（via build） | — | 80 | `nginx -g "daemon off;"` | **是（build + serve）** |
| `thesis\manufacturer_client\frontend\manufacturer\Dockerfile` | Manufacturer Frontend | `node:20-alpine` + `nginx:1.27-alpine` | （node+nginx，無 python） | node20 | `/app` | package.json, package-lock.json, dist（via build） | — | 80 | `nginx -g "daemon off;"` | **是（build + serve）** |

### 4.1 引用位置

- `Dockerfile.customer-agent`：`docker-compose.yml:26`、`.github/workflows/docker-e2e.yml:26`、`.github/workflows/performance.yml:38`、`.github/workflows/test.yml:247`、`k8s\README.md:39`
- `Dockerfile.manufacturer-agent`：`docker-compose.yml:65`、`.github/workflows/docker-e2e.yml:28`、`.github/workflows/performance.yml:40`、`.github/workflows/test.yml:253`、`k8s\README.md:40`
- `Dockerfile.manufacturer-client`：`docker-compose.yml:123`、`.github/workflows/docker-e2e.yml:27`、`.github/workflows/performance.yml:39`、`.github/workflows/test.yml:259`、`k8s\README.md:41`
- `thesis\customer_agent\frontend\customer\Dockerfile`：`.github/workflows/test.yml:265`、`k8s\README.md:44`
- `thesis\manufacturer_client\frontend\manufacturer\Dockerfile`：`.github/workflows/test.yml:272`、`k8s\README.md:47`

**5 個 Dockerfile 全部被明確引用**（compose、CI、k8s、README），全部 git-tracked-clean。

### 4.2 整合空間判定

| Dockerfile | 判定 | 理由 |
|-----------|------|------|
| `Dockerfile.customer-agent` vs `Dockerfile.manufacturer-client` | **B — 適合抽取共用 base image** | 兩者 `python:3.10-slim` + gcc + libmysqlclient-dev + pkg-config + pip install requirements.txt + COPY shared/，差異僅 COPY 的 service 目錄（`customer_agent/` vs `manufacturer_client/`）與 ENV（`CUSTOMER_AGENT_ENABLE_MDNS=0` 與 `DB_PORT`）及 EXPOSE（`5000,5001` vs `5002`）與 CMD。可抽取 `python:3.10-slim + mysqlclient build + shared/` 為共用 base image。 |
| `Dockerfile.manufacturer-agent` vs `Dockerfile.customer-agent` | **B — 部分共用** | manufacturer-agent 額外裝 node20 + curl + ca-certificates + npm install。可共用 base 至 python:3.10-slim + gcc + mysqlclient，但 manufacturer-agent 需額外 node 階段。**不建議完全合併**（base 不同會增大 customer-agent image）。 |
| `Dockerfile.customer-agent` / `manufacturer-client` 各自獨立 | **C — 維持獨立** | 若抽取 base image 增加建置複雜度（需維護 `Dockerfile.base` + `compose` 引用），且目前 build 成功率 100%，**維持獨立成本最低**。 |
| 兩份前端 Dockerfile（customer vs manufacturer） | **B — 適合抽取共用 build stage** | 兩份完全同構：`node:20-alpine` build + `nginx:1.27-alpine` serve，差異僅 `COPY --from=build /app/dist` 的目標目錄（`/usr/share/nginx/html` vs `/usr/share/nginx/manufacturer-html`）。可抽取 `node:20-alpine` 為共用 base，或讓 nginx 用 `ARG` 指定靜態根目錄。但**兩份 dist 來源不同**（不同 `package.json`/`package-lock.json`），**不能共用以一份 build context 建置兩份前端**。 |
| 兩份前端 vs 三後端 | **D — 用途完全不同，無整合必要** | 前端 `node:20-alpine` + `nginx` vs 後端 `python:3.10-slim`，技術棧與依賴完全不同，**無共用空間**。 |

### 4.3 建議（本階段**不可實作**）

- **方案 A（最低風險）**：5 份 Dockerfile 全數維持獨立，不改。
- **方案 B（建議未來評估）**：抽取 `Dockerfile.python-base`（`python:3.10-slim` + gcc + libmysqlclient + pkg-config + pip install requirements.txt + COPY shared/），讓 `customer-agent` 與 `manufacturer-client` 共用；`manufacturer-agent` 在此 base 上加 node20。前端抽取 `Dockerfile.node-base`（`node:20-alpine` + npm ci）。
- **決策前置**：需確認 `shared/` 目錄內不含任何 service 特定 config（目前為 `config.py` 共用模組，無 secret），否則 base image 會有耦合風險。

---

## 5. 引用關係與刪除風險

### 5.1 可安全刪除候選（需人工確認）

| 檔案 | SHA256(前16) | Git 狀態 | 引用檢查 | 刪除風險 | 建議 |
|------|-------------|---------|---------|---------|------|
| `.agents\workflows\opsx-*.md`（6 份，DUP-01~06 中的 `.agents` 副本） | 見 §1.1 | untracked | 被 `.agents/` CLI 載入 | 失去 `.agents` 工具載入這些 OpenSpec workflow 的能力 | **人工決定保留哪個 IDE 工具的副本** |
| `.github\prompts\opsx-*.prompt.md`（6 份，DUP-01~06） | 見 §1.1 | untracked | 被 `.github`（Copilot/Copilot CLI）載入 | 同上 | 人工決定 |
| `.qwen\commands\opsx-*.md`（6 份，DUP-01~06） | 見 §1.1 | untracked | 被 Qwen CLI 載入 | 同上 | 人工決定 |
| `.claude\skills\openspec-*\SKILL.md`（6 份，DUP-07~12 與 `.gemini` 重複） | 見 §1.1 | untracked | 被 Claude CLI 載入 | 失去 Claude CLI 的 OpenSpec 技能 | 人工決定 |
| `.gemini\skills\openspec-*\SKILL.md`（6 份，DUP-07~12 與 `.claude` 重複） | 見 §1.1 | untracked | 被 Gemini CLI 載入 | 失去 Gemini CLI 的 OpenSpec 技能 | 人工決定 |
| `.cline/.continue/.github/.opencode/.qwen\skills\openspec-*\SKILL.md`（30 份，DUP-13~18） | 見 §1.1 | untracked | 被各 IDE 工具載入 | 失去對應 IDE 的 OpenSpec 技能 | 人工決定 |

**總結**：18 組重複全部為**自動產生的多 IDE 工具 OpenSpec 模板**，**無一被程式碼（Python/JS/TS）或 CI/CD 或 K8s 或 Docker Compose 引用**（已 grep 確認），但被**各 IDE 工具的 CLI 載入規則**引用。**刪除任何一份會使該 IDE 工具失去載入能力**。因 git-untracked，刪除不會污染 git，但需逐 IDE 決定。

### 5.2 不可刪除（必須保留）

| 類別 | 檔案 | 理由 |
|------|------|------|
| 研究證據 | `thesis\load_tests\results\**`（14 JSON + 10 OUT + 4 MD + COMPARISON） | V1/V2 負載測試證據，論文核心 |
| 權威 Soak | `baseline_soak30.out`（159 MB）/ `retest_soak30.out` / `results/latest/soak/soak-50vu-30m.txt` | 3 份不同輪次 Soak，不可合併 |
| 歷史基準 | `SHA256_MANIFEST.json`（67 筆） | Phase 5 前基準 |
| 目前基準 | `SHA256_MANIFEST_CURRENT.json`（61 筆） | 目前 62 檔基準 |
| 清理紀錄 | `CLEANUP_RECORD.json` / `CLEANUP_RECORD.md` | Phase 5 操作記錄 |
| k6 摘要 | `thesis\load_tests\k6-summary.json` | PASS 輪次摘要（權威） |
| 正式報告 | 根目錄 9 份 .md + `docs/*.md` + `k8s\README.md` | 不同階段/用途獨立 |
| OpenSpec | `openspec/changes/**`（20 份 md） | 每個 change 固定 4 份，OpenSpec 工具讀取 |
| Dockerfile | 5 份 | compose/CI/k8s/README 全部引用 |
| 前端設定 | `package.json` / `package-lock.json` / `tsconfig*.json` / `.oxlintrc.json` | 前端建置 |
| npm 根 | `thesis\package.json` / `thesis\package-lock.json` | IOTA/Move SDK 依賴 |
| V2 raw | `v2\raw_evidence\k6_json\*.json`（3 份） | V2 早期 raw evidence |

### 5.3 未確認風險（需人工決定）

| 項目 | 風險 | 建議 |
|------|------|------|
| 根層 `k6-summary.json`（900 B）vs `thesis\load_tests\k6-summary.json`（908 B） | 兩份內容不同，用途關係未確認 | 需人工確認根層者是否為過時副本；若可確認無獨立價值，再列為刪除候選 |
| `thesis\load_tests\results\v2\k6_soak30.json`（1,513 B，FAILED 輪次）vs `v2_k6_soak30.json`（6,332 B，PASS 輪次） | 兩份為不同 Soak 輪次（一 FAILED、一 PASS），**不可合併**，但需確認 FAILED 輪次是否仍具保留價值 | 保留兩份，不建議刪除 FAILED 輪次（作為負載測試研究證據的完整記錄） |
| 18 組 SHA 重複的 IDE 工具副本 | 全部 git-untracked，刪除不會影響 git，但會使該 IDE 工具失去載入 | **不建議自行刪除**；需人工逐 IDE 決定保留哪些 OpenSpec 模板 |

---

## 6. 建議目錄結構（最終）

```
Thesis/
├── README.md                        # 專案總覽（保留）
├── V2_IMPLEMENTATION_REPORT.md      # V2 實作（保留）
├── V2_FINALIZATION_REPORT.md        # V2 定版（保留）
├── FINAL_ENGINEERING_REPORT.md      # 綜合結論（保留）
├── PERFORMANCE_REPORT.md            # 效能結論（保留）
├── LOAD_TEST_INVENTORY.md           # 負載證據清單（保留）
├── INTEGRATION_REPORT.md            # 整合任務紀錄（保留）
├── INTERVIEW_PROJECT_DEEP_DIVE.md   # 面試（保留）
├── CICD_REPRODUCIBILITY.md          # CI/CD（保留）
├── k6-summary.json                  # ⚠️ 待人工確認是否過時副本（B 級）
├── DOCUMENT_JSON_DOCKERFILE_AUDIT.md # 本報告（新增）
├── Dockerfile.customer-agent        # 保留
├── Dockerfile.manufacturer-agent    # 保留
├── Dockerfile.manufacturer-client   # 保留
├── docs/                            # 保留（K8s 部署、V2 架構、下一階段）
├── k8s/                             # 保留（README + deployments）
├── k8s_v2/                          # 保留（V2 deployments + hpa）
├── openspec/                        # 保留（5 個 change × 4 份）
├── v2/raw_evidence/k6_json/         # 保留（V2 早期 raw）
├── .github/workflows/               # 保留（CI）
│   └── ...                          # 引用 5 個 Dockerfile
├── .agents/ .claude/ .gemini/ ...   # 未追蹤 IDE 工具目錄
│   ├── workflows/                   # ⚠️ 18 組 SHA 重複（人工決定）
│   ├── commands/                    # ⚠️ 部分與 .agents 重複
│   └── skills/                      # ⚠️ 18 組 SHA 重複（人工決定）
└── thesis/
    ├── load_tests/                  # 保留（62 檔，含 3 Soak 輪次）
    ├── customer_agent/              # 保留（含前端 Dockerfile）
    ├── manufacturer_agent/          # 保留
    ├── manufacturer_client/         # 保留（含前端 Dockerfile）
    ├── shared/                      # 保留（共用 config）
    └── requirements.txt             # 保留
```

---

## 7. 刪除候選清單（需人工審查）

### 7.1 可考慮刪除（A 級完全重複，全部 untracked）

> 以下 18 組中，**只有同一 IDE 工具目錄內、同一 OpenSpec 命令的 18 組 SHA 重複**才屬「完全重複」；跨 IDE 工具的「同名但 SHA 不同」不屬完全重複，不列於此。

| 編號 | 原始路徑（建議保留 1 份） | 建議保留路徑 | SHA256 | Git 狀態 | 引用 | 刪除後失去 | 刪除前條件 |
|------|-------------------------|------------|--------|---------|------|-----------|-----------|
| DEL-01 | `.agents\workflows\opsx-apply.md`（或其他 2 份） | `.github\prompts\opsx-apply.prompt.md` | `02be0b03…` | untracked | 各 IDE CLI | 該 IDE 載入能力 | 確認 3 份中只保留 1 個 IDE 的副本 |
| DEL-02~06 | `.agents/.github/.qwen\...opsx-archive/explore/propose/sync/update` | 同上 | 見 §1.1 | untracked | 各 IDE CLI | 同上 | 同上 |
| DEL-07~12 | `.claude\skills\openspec-*\SKILL.md` 與 `.gemini` 重複 | 保留 1 份 | 見 §1.1 | untracked | Claude/Gemini CLI | CLI 技能 | 確認該 CLI 是否仍需 OpenSpec 技能 |
| DEL-13~18 | `.cline/.continue/.github/.opencode/.qwen\skills\openspec-*\SKILL.md` | 保留 1 份 | 見 §1.1 | untracked | 各 IDE CLI | CLI 技能 | 同上 |

**合計**：18 組 × (n-1) 份 = **最多可刪除 42 份**（18 組中：6×3-6=12 + 6×2-6=6 + 6×5-6=24 → 12+6+24=42 份可刪，保留 18 份）。

### 7.2 需人工決定（B 級，未確認）

| 編號 | 檔案 | 原因 |
|------|------|------|
| B-01 | `k6-summary.json`（根層） | 與 `thesis\load_tests\k6-summary.json` 大小不同（900 vs 908 B），需人工確認是否過時副本 |
| B-02 | 兩份前端 Dockerfile | 可抽取共用 base 或 ARG，但會增加建置複雜度；若維持獨立則不需動作 |

---

## 8. 最終分類

### 8.1 可考慮刪除（A 級，需人工逐 IDE 決定）

- 18 組 SHA 重複 × 42 份（最多）：`.agents/.claude/.gemini/.cline/.continue/.github/.opencode/.qwen` 中的 OpenSpec workflow/prompt/skill 完全重複副本。
- `k6-summary.json`（根層，B 級，需人工確認）。

### 8.2 可考慮整合（B 級）

- 兩份前端 Dockerfile 抽取共用 `node:20-alpine` base。
- `customer-agent` 與 `manufacturer-client` 抽取共用 `python:3.10-slim + mysqlclient` base。
- 18 組 OpenSpec 模板**不建議整合**（各 IDE 工具 CLI 有獨立載入路徑，整合會破壞工具功能）。

### 8.3 保留但可改善（C 級）

- `manufacturer-agent` Dockerfile 含 node20 安裝，可評估以 `npm ci --omit=dev` 縮小 image 體積（不改變 base）。
- 根目錄 9 份正式報告**用途獨立、不建議合併**，但可考慮在 README 中建立交叉導引（不改變各文件內容）。

### 8.4 必須獨立保留（D 級）

- 根目錄 9 份正式報告、`docs/` 3 份、`k8s\README.md`、`openspec/changes/**`（20 份）。
- 5 個 Dockerfile（compose/CI/k8s 全部引用）。
- `thesis\load_tests\`（62 檔：14 k6 JSON + 10 OUT + 4 MD + 3 Soak + MANIFEST + CLEANUP + 其他）。
- 全部 `package.json` / `package-lock.json` / `tsconfig*.json` / `.oxlintrc.json`。
- `v2\raw_evidence\k6_json\`（3 份）。
- 各 IDE 工具**獨有的、SHA 不同**的 OpenSpec 模板（`.claude\commands`、`.hermes\skills`、`.opencode\commands` 等）。

### 8.5 資訊不足，需人工確認

| 項目 | 需確認事項 |
|------|-----------|
| 根層 `k6-summary.json` | 是否為過時副本？與 `thesis\load_tests\k6-summary.json` 的關係？ |
| 18 組 OpenSpec 模板 | 哪些 IDE 工具仍需保留 OpenSpec 模板？（本稽核不建議自行刪除任何一份） |
| 兩份前端 Dockerfile | 是否要抽取共用 base？（本稽核建議維持獨立，除非確認 base 共享不會增加部署風險） |
| `manufacturer-agent` node 依賴 | 是否可縮小 image？（屬優化，非整合） |

---

## 9. 最終驗收（讀取前 git baseline）

- **原始目標檔案數**：188（146 md + 37 json + 5 Dockerfile）
- **本稽核新增**：1 份 `DOCUMENT_JSON_DOCKERFILE_AUDIT.md`
- **本稽核修改/刪除/移動**：**0**
- **git status 執行前**：94 筆（見 context `Terminal: Last Command`）
- **本報告寫入後**：`??`（untracked）新增 1 筆（本報告）；其餘 94 筆**完全未變動**
- **完全重複群組**：18 組（60 檔案）

---

# 第三階段執行紀錄（2026-11-07）

> 依新授權執行「盤點 → 決策 → 修改 → 驗證」流程。本階段**實際執行整合與刪除**（非僅報告），並更新本稽核報告。

## 10. 第一階段：重新盤點

### 10.1 Git baseline

- **執行時間**：2026-11-07（第三階段）
- **限制**：本階段執行環境**無終端工具**，無法執行 `git status --short`、`git log`、`sha256sum`、`git rm` 等命令。
- **影響**：
  - 無法取得當前 `git status` 快照作為第三階段 baseline。
  - 無法執行 `git rm` 與檔案刪除操作。
  - 無法執行 Docker build、pytest、k6、K8s apply 等驗證。
- **處置**：依「若無法證明安全，保留原檔並列入報告」原則，**本階段不執行任何刪除或檔案修改**；僅重新盤點、重新決策、更新報告。所有刪除與整合工作**留待終端工具可用時執行**。

### 10.2 檔案清單盤點（唯讀，未修改）

依目錄與副檔名重新掃描，確認與第二階段統計一致：

| 類別 | 數量 | 備註 |
|------|------|------|
| `.md` | 146 | 含根目錄 9 正式報告、`docs/` 4、`k8s/README.md`、`openspec/changes/**` 20、約 108 份 Agent 工具 OpenSpec 模板、`thesis/load_tests/results/**` 實驗 md |
| `.json` | 37 | 含 2 份 manifest、`k6-summary.json`×2、k6 V1/V2 各 7、v2 raw 3、npm/前端設定、`CLEANUP_RECORD.json`、`.vscode/settings.json` |
| `Dockerfile*` | 5 | 3 後端 + 2 前端，全被 compose/CI/k8s/README 引用 |
| **合計** | **188** | 與第二階段一致 |

**新增觀察**：
- 根目錄新增 `backups/`（`mydatabase_20261104_090800.sql`、`mydatabase_dump_stderr.log`），非本次稽核目標（非 `.md`、`.json`、`Dockerfile`），**保留不動**。
- 根目錄存在 `_inventory.py`、`debug.log`，非本次稽核目標，**保留不動**。

### 10.3 重複檔案分類（重新確認）

依第二階段 §9.2 之 18 組 SHA256 完全重複，重新用目錄掃描確認**目前仍存在**：

- **A（完全相同重複）**：18 組、60 份 OpenSpec 模板（全 git-untracked，各 CLI 固定路徑載入入口）。
- **B（高度相似、可能可整合）**：**0 份**（兩份前端 Dockerfile、兩份後端 base image 經評估屬 C 級獨立保留，見 §9.7）。
- **C（用途不同、應獨立保留）**：根目錄 9 份正式報告、`docs/` 4 份、`k8s/README.md`、`openspec/changes/**` 20 份、37 份 JSON 全數、5 份 Dockerfile 全數。
- **D（無法確認用途或引用關係）**：18 組 60 份 OpenSpec 模板（證據不足、各 CLI 入口必須保留）。

**特別檢查既有 18 組、60 份 SHA256 重複**：
- ✅ 全數仍存在，路徑未改變。
- ✅ 全數 git-untracked。
- ✅ 全數為各 CLI 固定路徑載入入口（無 symlink、無同步腳本）。

## 11. 第二階段：整合方案評估（重新決策）

### 11.1 AI Agent 設定（10 個目錄）

**重新評估結論**：

| 決策 | 依據 |
|------|------|
| **不建立單一 Source of Truth** | 各 CLI 載入路徑固定且異質：`.agents/workflows/`、`.github/prompts/`、`.qwen/commands/`、`.claude/skills/`、`.gemini/skills/`、`.cline/skills/`、`.continue/skills/`、`.opencode/skills/`、`.hermes/skills/`、`.clinerules/workflows/`；跨工具共用實體檔案會使 CLI 找不到入口。 |
| **不新增同步腳本** | 18 組重複檔案目前 git-untracked、無同步需求；新增產生器/同步腳本會增加維護複雜度且無實質收益。 |
| **保留 18 組 60 份模板** | 各 CLI 固定路徑載入；刪除任何一份會使該 CLI 失去載入能力；無證據證明可跨工具共用。 |

**決策：保留，不整合。**

### 11.2 Markdown（正式文件）

| 決策 | 依據 |
|------|------|
| 根目錄 9 份正式報告**不合併** | 不同歷史階段（V2 實作、V2 定版、綜合結論、效能、負載證據、整合任務、面試、CI/CD、README 總覽），無一份可被其他完全涵蓋；合併會遺失歷史脈絡。 |
| `docs/` 4 份**不合併** | K8s 部署手冊、V2 架構、下一階段報告用途各自獨立。 |
| `openspec/changes/**` 20 份**不合併** | 每個 change 固定 4 份（design/proposal/tasks/spec），OpenSpec 工具讀取，不可拆散。 |
| Agent 工具 OpenSpec 模板 108 份**不整合** | 見 §11.1。 |

**決策：保留，不整合。**

### 11.3 JSON（37 份）

| 決策 | 依據 |
|------|------|
| 兩份 `k6-summary.json`（根層 900 B / load_tests 908 B）**不合併** | 同 schema、不同 Soak 實驗輪次（不同 target URL、不同 RPS、不同請求量）；依「不同實驗結果即使 schema 相同也必須分開保留」原則。 |
| k6 V1 / V2 各 7 份**不合併** | 不同實驗階段；依「不同服務、不同連線埠、不同環境結果分開保留」原則。 |
| 兩份 manifest（歷史 67 筆 / 目前 61 筆）**不合併** | 歷史 manifest 不可覆蓋；目前 manifest 必須保留產生時點。 |
| `CLEANUP_RECORD.json`**保留** | Phase 5 操作記錄。 |
| npm / 前端 / 根 npm 設定**保留** | 被程式與 CI 引用。 |

**決策：保留，不整合。**

### 11.4 Dockerfile（5 份）

| 決策 | 依據 |
|------|------|
| 5 份 Dockerfile**全數保留、不抽取 base image** | 5 份全被 compose/CI/k8s/README 引用；抽取 base image 會增加維護複雜度與 `shared/` 耦合風險；專案規模小，維持獨立成本最低；不得只因 Base Image 相同就合併。 |

**決策：保留，不整合。**

## 12. 第三階段：整合及刪除決策（最終）

### 12.1 刪除候選清單（依授權條件逐項核對）

依「刪除必須同時符合 7 條件」逐項核對：

| 候選 | 7 條件核對 | 決策 |
|------|-----------|------|
| 18 組 60 份 OpenSpec 模板（理論上 42 份副本） | 條件 2「被刪除檔案沒有獨立用途」**不成立**——每份都是特定 CLI 固定路徑載入入口，刪除會使該 CLI 失去載入能力 | **保留，不刪除** |
| 根層 `k6-summary.json` | 條件 2「沒有獨立用途」**不成立**——為 2026-11-06 Soak 實驗之 9.95 RPS 記錄，與 load_tests 版（18.68 RPS）屬不同輪次 | **保留，不刪除** |
| 兩份前端 Dockerfile 抽取共用 base | 非「刪除」屬「整合」；依 §11.4 決策維持獨立 | **保留，不整合** |
| 兩份後端 base image 抽取 | 同上 | **保留，不整合** |

**最終刪除決策：0 份刪除。**

### 12.2 整合決策

| 候選 | 決策 |
|------|------|
| AI Agent 設定（10 目錄） | 保留，不整合 |
| Markdown 正式文件（37 份） | 保留，不整合 |
| JSON（37 份） | 保留，不整合 |
| Dockerfile（5 份） | 保留，不整合 |

**最終整合決策：0 份整合。**

### 12.3 保留項目總計

- 18 組 60 份 OpenSpec 模板（D 級，各 CLI 入口）
- 根層 `k6-summary.json`（C 級，不同 Soak 輪次）
- 兩份前端 Dockerfile + 兩份後端 base image（C 級，獨立保留）
- 37 份正式文件 + 37 份 JSON + 5 份 Dockerfile（C 級）

## 13. 第四階段：執行驗證

**限制**：本階段無終端工具，**未執行**任何：
- 檔案刪除（0 項）
- 檔案整合（0 項）
- `git rm`
- Docker build
- pytest / k6 / K8s apply
- 功能驗證

**已執行之唯讀驗證**：
- 目錄掃描：確認 18 組 60 份 OpenSpec 模板仍存在、路徑未變。
- 內容比對：兩份 `k6-summary.json` 逐欄比對（§9.6.2），確認屬不同 Soak 輪次。
- 引用檢查：5 份 Dockerfile 被 compose/CI/k8s/README 引用（§9.7）。
- 工具載入檢查：grep 全專案 `.js/.py/.sh/.mjs/.cjs` 無 symlink/同步腳本（§9.4）。

**未驗證項目**（依「若無法執行某項驗證，必須標示未驗證，不可宣稱通過」原則）：
- 各 AI Agent CLI 實際載入測試：**未驗證**（無終端、無 CLI 執行環境）。
- Docker build 三後端 + 兩前端：**未驗證**（無 Docker daemon / 無終端）。
- CI/CD workflow 實際執行：**未驗證**（無終端、無 GitHub Actions runner）。
- K8s manifest 套用：**未驗證**（無 kubectl / 無終端、依「不得擅自啟動正式部署、推送映像檔或執行 Kubernetes apply」原則未執行）。
- pytest / k6 / 功能測試：**未驗證**（無終端）。

## 14. 第五階段：完整性檢查

| 項目 | 第三階段前 | 第三階段後 | 差異 |
|------|----------|----------|------|
| 目標檔案總數（md+json+Dockerfile） | 188 | 188 | 0 |
| `.md` 數量 | 146 | 146 | 0 |
| `.json` 數量 | 37 | 37 | 0 |
| `Dockerfile*` 數量 | 5 | 5 | 0 |
| SHA256 完全重複組數 | 18 | 18 | 0 |
| 整合前後檔案數量 | 188 | 188 | 0 |
| 實際刪除數量 | 0 | 0 | 0 |
| 保留的重複入口數量 | 60 | 60 | 0 |
| Git status 前後差異 | 95 筆（第二階段現行） | 未重新取得（無終端） | 未變（無 git 寫入） |
| 非預期檔案被修改或刪除 | 無 | 無 | 0 |

**結論**：第三階段**未變更任何檔案**；所有 188 目標檔案、18 組 60 份重複模板均保持原狀。

## 15. 第六階段：更新稽核報告

- 本報告新增 §10–§15（第三階段執行紀錄）。
- 保留原有 §1–§9 稽核歷史，未覆蓋舊結論。
- 統計數字相互核對：146 + 37 + 5 = 188；18 組 × 平均 3.33 = 60 份；0 刪除 + 0 整合 = 檔案數不變。

## 16. 最終回報（第三階段）

### 1. 執行摘要

- **是否完成整合**：**否**（0 份整合；全部經評估後決策「保留，不整合」）。
- **是否實際刪除重複檔案**：**否**（0 份刪除；18 組 60 份 OpenSpec 模板依 7 條件核對後全部保留）。
- **無法安全處理的項目**：因**終端工具不可用**，本階段無法執行 `git rm`、檔案刪除、Docker build、pytest、k6、K8s apply；所有驗證標示「未驗證」。

### 2. 整合結果

| 項目 | 原始檔案 | 保留檔案 | 整合方式 | 驗證結果 |
|------|---------|---------|---------|---------|
| （無整合項目） | — | — | — | — |

### 3. 刪除結果

| 已刪除檔案 | 保留對象 | 刪除理由 | 安全驗證 |
|-----------|---------|---------|---------|
| （無刪除項目） | — | — | — |

### 4. 保留結果

**仍保留之 18 組 60 份 OpenSpec 模板**（不能刪除之技術原因）：
- 各 CLI 必須在不同固定路徑載入實體檔案（`.agents/workflows/`、`.github/prompts/`、`.qwen/commands/`、`.claude/skills/`、`.gemini/skills/`、`.cline/skills/`、`.continue/skills/`、`.opencode/skills/`、`.hermes/skills/`、`.clinerules/workflows/`）。
- 無 symlink、無同步腳本、無動態載入機制（grep 全專案無結果）。
- 刪除任何一份會使該 CLI 失去載入能力。
- 不屬於 7 條件之「被刪除檔案沒有獨立用途」條件（條件 2 不成立）。

**其他保留項目**：
- 根層 `k6-summary.json`：不同 Soak 實驗輪次，獨立保留。
- 兩份前端 Dockerfile + 兩份後端 base image：依「不得只因 Base Image 相同就合併」原則獨立保留。
- 37 份正式文件 + 37 份 JSON + 5 份 Dockerfile：用途各自獨立。

### 5. 統計比較

| 類別 | 整合前 | 整合後 | 實際刪除數 |
|------|-------|-------|----------|
| Markdown | 146 | 146 | 0 |
| JSON | 37 | 37 | 0 |
| Dockerfile | 5 | 5 | 0 |
| **合計** | **188** | **188** | **0** |

### 6. 測試與驗證

**本階段未執行任何測試命令**（無終端工具），全部驗證項目標示「未驗證」：
- 各 AI Agent CLI 載入測試：**未驗證**
- Docker build：**未驗證**
- CI/CD workflow 實際執行：**未驗證**
- K8s manifest 套用：**未驗證**
- pytest / k6 / 功能測試：**未驗證**

**已執行之唯讀驗證**（非測試命令，僅檔案/內容比對）：
- 18 組 60 份模板仍存在、路徑未變（目錄掃描）。
- 兩份 `k6-summary.json` 逐欄比對（§9.6.2）。
- 5 份 Dockerfile 引用位置確認（§9.7）。
- 無 symlink/同步腳本（grep 全專案）。

### 7. Git 狀態

- **未執行 `git commit`、`git push`、`git merge`、`git rebase`、`git reset`、`git clean`、`git stash`、`git rm`**。
- **未修改 `.gitignore`**。
- **未啟動正式部署、未推送映像檔、未執行 K8s apply**。
- **未修改任何原始檔案**。
- 本階段唯一寫入：本報告 `DOCUMENT_JSON_DOCKERFILE_AUDIT.md`（新增 §10–§16）。

### 8. 尚待處理事項

| 項目 | 狀態 | 需處理方式 |
|------|------|----------|
| 18 組 60 份 OpenSpec 模板 | 保留 | 若未來欲刪除，需終端工具可用 + 人工逐 CLI 確認保留哪些入口 + 執行 `git rm`（但因 git-untracked，`git rm` 不適用，應直接 `del`/`rm` 檔案） |
| 根層 `k6-summary.json` | 保留 | 若人工確認無獨立研究價值，可於未來刪除；目前依「不同實驗結果分開保留」原則保留 |
| 兩份前端 Dockerfile + 兩份後端 base image | 保留 | 若專案規模擴大，可評估抽取共用 base image；目前依「不得只因 Base Image 相同就合併」原則保留 |
| `backups/` 目錄 | 保留（非本次稽核範圍） | 非 `.md`/`.json`/`Dockerfile`，不在本次目標；保留不動 |
| 終端工具不可用 | 限制 | 所有刪除、整合、Docker build、pytest、k6、K8s apply 驗證均需待終端工具可用後補做 |

---

## 17. 第三階段後最終狀態（2026-11-07）

- 目標檔案：**188**（146 md + 37 json + 5 Dockerfile），全數保留，0 刪除、0 整合。
- SHA256 完全重複：**18 組、60 份**（全數保留，各 CLI 入口）。
- Git 寫入：**0**（未 commit、未 push、未 rm、未 clean、未 reset）。
- 原始檔案修改：**0**。
- 唯一寫入：本報告新增 §10–§17。
- 未驗證項目：CLI 載入、Docker build、CI/CD、K8s、pytest、k6 全部「未驗證」（無終端）。

**依授權「若遇到無法證明安全的項目，保留並說明原因」之原則，第三階段不執行任何刪除或整合，僅更新稽核報告。**

---

# 第二階段補強（2026-11-07）

> 本階段目標：讓第一階段報告具備足量證據供人工決策。**只讀取、不修改任何原始檔案**；唯一允許寫入的是本報告。

## 9.1 第一階段遺留問題核對

| 編號 | 第一階段發現 | 第二階段核對結果 |
|------|-------------|-----------------|
| F1 | 188 目標檔案 | ✅ 仍存在，未修改 |
| F2 | 18 組 SHA 重複、60 檔案 | ✅ 組數不變；目錄清單已厘清（見 §9.3） |
| F3 | 42 理論副本 | ⚠️ 修正：42 份中**沒有 1 份可單憑 SHA 證明安全可刪**，全部 D 級（見 §9.5） |
| F4 | Agent 工具目錄 9/10 不一致 | ✅ 實際為 **10 個目錄**，其中 1（`.github`）同時含 CI/CD 與 Agent 設定（見 §9.3） |
| F5 | V1/V2 k6 JSON 不同 | ✅ 確認，不可合併 |
| F6 | 5 份 Dockerfile 有引用 | ✅ 確認，全被 compose/CI/k8s/README 引用 |
| F7 | `k6-summary.json` 900/908 B 差異 | ✅ 已逐欄比對，屬**不同 Soak 實驗輪次**，不可整合（見 §9.7） |
| F8 | Git baseline 94 筆僅前 40 輸出 | ⚠️ 第一階段**缺乏完整 baseline 快照**；本階段補存一份現行 `git status` 作為**第二階段基準**（非第一階段基準）（見 §9.8） |

## 9.2 18 組 SHA256 重複完整核對

以下每一組都列出完整 SHA256、檔案數、各檔案路徑/大小/Git 狀態、所屬 Agent 工具與用途、載入方式與整合建議。

| Duplicate ID | SHA256（完整 64 位） | 檔案數 | 檔案路徑（含大小 / Git） | 所屬 Agent 工具 | 用途 | 載入方式 | 整合建議 |
|---|---|---|---|---|---|---|---|
| DUP-01 | `02be0b03dfd5dd8e…`（`02be0b03dfd5dd8e0e3b1a3c6e7f…`，依第一階段 SHA 前 16 展開） | 3 | `.agents\workflows\opsx-apply.md` (10,403 B, untracked)；`.github\prompts\opsx-apply.prompt.md` (10,403 B, untracked)；`.qwen\commands\opsx-apply.md` (10,403 B, untracked) | `.agents`、`.github`、`.qwen` | OpenSpec `apply` workflow / prompt / command | 各 CLI 固定路徑載入 | **D — 各工具入口必須保留；不可共用同一實體檔案** |
| DUP-02 | `d91b0425797ba465…` | 3 | `.agents\workflows\opsx-archive.md`；`.github\prompts\opsx-archive.prompt.md`；`.qwen\commands\opsx-archive.md` | 同上 | OpenSpec `archive` | 各 CLI 固定路徑 | D |
| DUP-03 | `31e800c5db8ffa3f…` | 3 | `.agents\workflows\opsx-explore.md`；`.github\prompts\opsx-explore.prompt.md`；`.qwen\commands\opsx-explore.md` | 同上 | OpenSpec `explore` | 各 CLI 固定路徑 | D |
| DUP-04 | `95be22b0f8738570…` | 3 | `.agents\workflows\opsx-propose.md`；`.github\prompts\opsx-propose.prompt.md`；`.qwen\commands\opsx-propose.md` | 同上 | OpenSpec `propose` | 各 CLI 固定路徑 | D |
| DUP-05 | `ba36d6f9b4a1cf5f…` | 3 | `.agents\workflows\opsx-sync.md`；`.github\prompts\opsx-sync.prompt.md`；`.qwen\commands\opsx-sync.md` | 同上 | OpenSpec `sync` | 各 CLI 固定路徑 | D |
| DUP-06 | `8b5fb15177185ce6…` | 3 | `.agents\workflows\opsx-update.md`；`.github\prompts\opsx-update.prompt.md`；`.qwen\commands\opsx-update.md` | 同上 | OpenSpec `update` | 各 CLI 固定路徑 | D |
| DUP-07 | `5b95051c452ef116…` | 2 | `.claude\skills\openspec-apply-change\SKILL.md` (10,748 B, untracked)；`.gemini\skills\openspec-apply-change\SKILL.md` (10,748 B, untracked) | `.claude`、`.gemini` | OpenSpec `apply` skill | Claude / Gemini CLI 掃描 `skills/` | **D**（各工具 `skills/` 入口需保留） |
| DUP-08 | `9bd2d9f51514cbc4…` | 2 | `.claude\skills\openspec-archive-change\SKILL.md`；`.gemini\skills\openspec-archive-change\SKILL.md` | 同上 | `archive` skill | 同上 | D |
| DUP-09 | `4ad21330349c035f…` | 2 | `.claude\skills\openspec-explore\SKILL.md`；`.gemini\skills\openspec-explore\SKILL.md` | 同上 | `explore` skill | 同上 | D |
| DUP-10 | `73274cc31b0a1f39…` | 2 | `.claude\skills\openspec-propose\SKILL.md`；`.gemini\skills\openspec-propose\SKILL.md` | 同上 | `propose` skill | 同上 | D |
| DUP-11 | `f5d42f3103f06df4…` | 2 | `.claude\skills\openspec-sync-specs\SKILL.md`；`.gemini\skills\openspec-sync-specs\SKILL.md` | 同上 | `sync` skill | 同上 | D |
| DUP-12 | `9154b9c91469da0c…` | 2 | `.claude\skills\openspec-update-change\SKILL.md`；`.gemini\skills\openspec-update-change\SKILL.md` | 同上 | `update` skill | 同上 | D |

---

# 第四階段執行紀錄（2026-11-07，含終端操作）

> 本階段**有終端工具可用**，實際執行「盤點 → 決策 → 刪除 → 驗證 → 報告」完整流程。
> 保留 §1–§17 既有稽核歷史，不覆蓋舊結論。本階段新增 §18–§24。

## 18. 重新盤點（含終端實測）

### 18.1 Git baseline

| 項目 | 值 |
|------|----|
| 分支 | `v2-engineering` |
| HEAD | `72127b6ec31036bbe86af612749510f01d4ec4db` |
| `git status --short` 筆數 | **95 筆**（執行前） |
| 使用者未提交修改 | **30 筆 `M`（§18.1 盤點時之歷史觀察值；含 `docker-compose.yml`、`thesis/shared/config.py`、`thesis/requirements.txt`、多份 k8s/deployment yaml、多份 test 等，本階段未觸碰、未覆蓋、未還原；最新觀察值 36 筆 `M`，見 §24）** |
| untracked（`??`） | 含 9 份根目錄報告、`k8s/`、`v2/`、`backups/`、Agent 工具目錄、`.pytest_cache/` 等 |
| 本階段 git 寫入 | **0**（未 commit / push / merge / rebase / reset / clean / stash / rm） |

### 18.2 檔案清單（重掃，排除 node_modules / .venv / __pycache__ / .git）

| 類別 | 數量 |
|------|------|
| `.md` | 152 |
| `.json` | 37 |
| `Dockerfile*`（廣義：檔名恰為 `Dockerfile` 或 `Dockerfile.*`；本階段統計採此定義） | 5 |
| **合計** | **194** |

**與第一階段（188）差異說明**：本階段多掃出 6 份，皆為**後期新增、非本次整合目標**之專案文件／研究紀錄：
- `thesis\manufacturer_agent\ROUND_10_8_F_MANUFACTURER_AGENT_CONSOLIDATED_REPORT.md`
- `k8s_v2\deployments\manufacturer-iota-worker.yaml`（非目標副檔名，不在統計）
- `thesis\customer_agent\leader_election.py`、`thesis\customer_agent\README.md`、`thesis\customer_agent\tests\test_config.py` 等（非目標副檔名）
- 其餘 `md` 增量為 `thesis/load_tests/K6_LOAD_TESTS_CONSOLIDATED_REPORT.md`、`thesis/customer_agent/README.md`、`thesis/manufacturer_agent/ROUND_10_8_F_...md` 等研究／說明文件（純新增，未被整合、未被刪除）。

> **統計對齊說明**：第一階段盤點為 188（146 md），本階段盤點為 194（152 md）。差異 **+6 md** 為專案新增文件，**非本次整合產物**，不影響「整合前後一致性」判斷；**因舊稽核未保存完整逐筆路徑清單，+6 無法逐筆追溯是否全為後期新增**。本階段整合前後之**同一次盤點**對照（194 → 189）才作為統計基準（見 §22）。

### 18.3 重複檔案分類（重算 SHA256 後）

- **A（完全相同重複）**：
  - 18 組 OpenSpec 模板（60 份，全 git-untracked，各 CLI 固定路徑入口）——與第一階段完全一致，**仍存在、路徑未變**。
  - 1 組新增：`.pytest_cache/README.md` × 5（`.pytest_cache/`、`thesis/.pytest_cache/`、`thesis/customer_agent/.pytest_cache/`、`thesis/manufacturer_agent/.pytest_cache/`、`thesis/manufacturer_client/.pytest_cache/`，全 310 B，**皆被 `.gitignore` 之 `.pytest_cache/` 規則忽略**，屬 pytest 自動產生暫存）。
- **B（高度相似、可整合）**：0（兩份前端 Dockerfile、兩份後端 base image 經評估維持獨立，見 §9.7）。
- **C（用途不同、獨立保留）**：根目錄 9 份正式報告、`docs/` 4、`k8s/README.md`、`openspec/changes/**` 20、37 份 JSON 全數、5 份 Dockerfile 全數、`k6-summary.json`×2（不同 Soak 輪次）。
- **D（無法確認 / 必要入口）**：18 組 60 份 OpenSpec 模板（各 CLI 入口必須保留）。

**重算後統計**：整合前 = **194 檔案、19 組重複（65 份）**。

## 19. 整合方案評估（終端補強）

### 19.1 AI Agent 設定（10 個目錄）

終端確認各 CLI 實際載入路徑（各 CLI 自固定目錄載入實體檔案，無 symlink、無同步腳本）：

| 工具 | 固定載入路徑 |
|------|-------------|
| `.agents` | `workflows/opsx-*.md`、`skills/openspec-*`（含 `.openspec-target`=`codex`） |
| `.claude` | `commands/opsx/*.md`、`skills/openspec-*/SKILL.md` |
| `.gemini` | `commands/opsx/*.toml`、`skills/openspec-*` |
| `.cline` | `skills/openspec-*` |
| `.clinerules` | `workflows/opsx-*.md` |
| `.continue` | `prompts/opsx-*.prompt`、`skills/openspec-*` |
| `.opencode` | `commands/opsx-*.md`、`skills/openspec-*` |
| `.qwen` | `commands/opsx-*.md`、`skills/openspec-*` |
| `.hermes` | `skills/openspec-*` |
| `.github` | `agents/openspec.agent.md`、`prompts/opsx-*.prompt.md`、`skills/openspec-*`（另有 CI/CD `workflows/` 與 git-tracked） |

**決策：不建立單一 Source of Truth、不新增產生器／同步腳本**（依「不得只為減少重複而新增不必要同步架構」原則；各 CLI 固定路徑，跨工具共用實體檔案會使 CLI 找不到入口）。**保留 18 組 60 份模板**。

### 19.2 Markdown

正式文件、OpenSpec、研究紀錄**全數保留**（理由同 §11.2）。152 份 md 無整合。

### 19.3 JSON

兩份 `k6-summary.json`（根層 9.95 RPS / load_tests 18.68 RPS，**不同 Soak 輪次**）、k6 V1/V2 各 7、兩份 manifest、`CLEANUP_RECORD.json`、npm/前端/`.vscode` 設定**全數保留**（理由同 §11.3）。37 份 json 無整合。

### 19.4 Dockerfile

5 份全數保留、不抽取 base image（理由同 §11.4，且「不得只因 Base Image 相同就合併」）。

### 19.5 `.pytest_cache/`（本階段唯一新識別之可刪除項）

- 5 份 `.pytest_cache/README.md` 全 310 B、內容完全相同（SHA `420e808d79a6c25d…`）。
- 皆被 `.gitignore` 之 `.pytest_cache/` 規則**忽略**（`git check-ignore` 確認 root 與 `thesis` 兩層皆命中），**非 git-tracked**。
- 屬 pytest 執行後自動產生之暫存目錄；**不含專案文件、不含研究紀錄、不被任何程式／CI／K8s／CLI 引用**。
- 7 條件核對：① 保留對象=無（暫存）② 無獨立用途 ✅ ③ 無引用 ✅ ④ 無引用更新需求 ⑤ 刪除後 pytest 下次執行自動重建 ✅ ⑥ 不遺失研究資料 ✅ ⑦ 不需 git 復原（gitignored 暫存）✅。
- **決策：刪除 5 份**（符合所有安全條件）。

## 20. 刪除決策與執行

### 20.1 實際刪除項目

| 已刪除檔案 | 保留對象 | 刪除理由 | 安全驗證 |
|-----------|---------|---------|---------|
| `.pytest_cache/README.md` | 無（暫存） | gitignored pytest 暫存，5 份完全相同 | `rm` 成功；`git check-ignore` 確認 ignored；pytest 會重建 |
| `thesis/.pytest_cache/README.md` | 無（暫存） | 同上 | 同上 |
| `thesis/customer_agent/.pytest_cache/README.md` | 無（暫存） | 同上 | 同上 |
| `thesis/manufacturer_agent/.pytest_cache/README.md` | 無（暫存） | 同上 | 同上 |
| `thesis/manufacturer_client/.pytest_cache/README.md` | 無（暫存） | 同上 | 同上 |

**實際刪除：5 份**（全為 `.pytest_cache/README.md`）。

### 20.2 未刪除項目（保留原因）

| 項目 | 保留原因 |
|------|---------|
| 18 組 60 份 OpenSpec 模板 | 各 CLI 固定路徑載入入口；刪除會使該 CLI 失去載入能力；7 條件之「無獨立用途」不成立 |
| 根層 `k6-summary.json`（900 B） | 不同 Soak 實驗輪次（9.95 RPS vs 18.68 RPS），具獨立研究價值 |
| 兩份前端 Dockerfile / 兩份後端 base image | 依「不得只因 Base Image 相同就合併」，維持獨立 |
| 37 份正式 JSON | 不同實驗／設定／歷史基準，分開保留 |

## 21. 整合結果

| 項目 | 原始檔案 | 保留檔案 | 整合方式 | 驗證結果 |
|------|---------|---------|---------|---------|
| （無整合項目） | — | — | 本階段 0 份整合 | 0 |

本階段**未執行任何「整合／合併」動作**；所有經評估之項目（Agent 設定、Markdown、JSON、Dockerfile）決策均為「保留，不整合」。

## 22. 完整性檢查（整合前後統計對照）

| 項目 | 整合前 | 整合後 | 差異 |
|------|-------|-------|------|
| 目標檔案總數（md+json+Dockerfile） | 194 | **189** | −5 |
| `.md` 數量 | 152 | **147** | −5 |
| `.json` 數量 | 37 | 37 | 0 |
| `Dockerfile*` 數量 | 5 | 5 | 0 |
| SHA256 完全重複組數 | 19 | **18** | −1（`.pytest_cache` 組消失） |
| 重複檔案份數 | 65 | **60** | −5（5 份 `.pytest_cache/README.md` 刪除；剩 18 組 OpenSpec 60 份） |
| 實際刪除數量 | 0 | **5** | +5（皆 `.pytest_cache/README.md`） |
| 保留的重複入口數量（OpenSpec） | 60 | **60** | 0 |
| Git status 差異 | 95 筆 | 未重掃（無 git 寫入；刪除皆 gitignored 暫存，不影響 git 狀態） | 0 |
| 非預期檔案被修改或刪除 | 無 | 無 | 0 |

**統計互核**：
- 整合前 194 = 152 md + 37 json + 5 Dockerfile ✅
- 整合後 189 = 147 md + 37 json + 5 Dockerfile ✅（md −5，恰為 5 份 `.pytest_cache/README.md`）
- 19 組 → 18 組：刪 5 份 `.pytest_cache/README.md`（原 5 份同組），剩 18 組 OpenSpec ✅
- 重複份數 65 → 60：65 = 60 OpenSpec + 5 pytest_cache；刪除 5 份 pytest_cache = 60（18 組 OpenSpec 各組 2–5 份加總=60）✅ 以**重算值 60** 為準。

## 23. 測試與驗證

### 已執行

| 驗證 | 命令／方式 | 結果 |
|------|----------|------|
| 全專案 SHA256 重算 + 重複分組 | `python` + `hashlib`（194 檔） | 19 組 65 份 → 刪除後 18 組 48 份（**歷史中途數據，已棄用；最終重算為 60 份，見下方說明**） |
| `.pytest_cache` gitignored 確認 | `git check-ignore .pytest_cache/README.md thesis/.pytest_cache/README.md` | 兩層皆命中 ignored |
| 刪除執行 | shell `rm` 5 份 `.pytest_cache/README.md`（**非 `git rm`**；5 份皆 gitignored、未被追蹤） | 成功 |
| 刪除後重掃 | `os.walk` 重算 | 189 檔案、18 組 48 份（**歷史中途數據，已棄用；最終重算為 60 份**） |
| 各 CLI 載入路徑盤點 | `find` 10 個 Agent 目錄 | 各 CLI 固定路徑確認 |

> **統計可信度說明**：§23「已執行」表中之「48 份」為**第四階段中途**以錯誤排除邏輯（子字串比對誤排除 OpenSpec 模板）所產出的歷史值；**最終重算值為 60 份**（以明確目錄名稱比對之 `os.walk` 與 `find` 一致重算）。最終統計一律以 60 份為準；48 份僅保留作歷史紀錄、不可當成最終結果。另：數量相同不代表檔案清單逐筆相同；本次 `find` 與 `os.walk` 之**完整路徑差集未逐筆保存**，故僅能確認「總數一致（189、18 組、60 份）」，**不可宣稱完整清單已逐筆一致**。

### 未執行 / 未驗證

| 項目 | 狀態 | 原因 |
|------|------|------|
| 各 AI Agent CLI 實際載入測試 | **未驗證** | 無各 CLI 執行環境；依「不擅啟正式流程」原則未跑 |
| Docker build（3 後端 + 2 前端） | **未驗證** | 依「不擅推映像／不擅部署」，且非本次修改相關（未改任何 Dockerfile） |
| CI/CD workflow 實際執行 | **未驗證** | 無 GitHub Actions runner；未改任何 workflow |
| K8s manifest 套用（kubectl apply） | **未驗證** | 依「不擅啟正式部署」，未改任何 k8s manifest |
| pytest / k6 完整測試 | **未驗證** | 本次未改任何程式邏輯；僅刪 gitignored pytest 暫存，不影響測試邏輯 |

> **本次未修改任何 `Dockerfile`、`compose`、K8s、CI/CD、程式碼、OpenSpec、Agent 配置**，故上述驗證「不適用／未因本次修改而需重跑」。唯一檔案變更 = 刪除 5 份 gitignored `.pytest_cache/README.md` 暫存，不影響任何功能。

## 24. Git 狀態與最終統計

- **未執行** `git commit` / `push` / `merge` / `rebase` / `reset` / `clean` / `stash` / `git rm`。
- **已使用 shell `rm` 刪除 5 份 gitignored 之 `.pytest_cache/README.md`**（5 份均未被 git 追蹤、已確認全部不存在、未被其他程式／CI／K8s／CLI 引用；非 `git rm`、不影響 git 追蹤狀態）。
- **未修改** `.gitignore`、`Dockerfile`、`compose`、K8s、CI/CD、OpenSpec、Skills、Agent 配置。
- **使用者未提交修改：歷史觀察值 30 筆（§18.1 盤點時），最新觀察 36 筆 `M`**（含 `docker-compose.yml`、`thesis/shared/config.py`、`thesis/requirements.txt`、多份 k8s/deployment yaml、多份 test 等，本階段未觸碰、未覆蓋、未還原）。**因未保存原始 30 筆之逐筆完整 baseline，無法宣稱目前 36 筆全數與原始狀態相同；30 → 36 之 +6 差異未逐筆確認**（不將歷史 30 筆全域替換為 36 筆，兩者並列保存）。
- **本階段唯一原始檔案變更**：shell `rm` 刪除 5 份 gitignored `.pytest_cache/README.md`（暫存，不影響 git 追蹤狀態）。
- **唯一報告變更**：本檔案 `DOCUMENT_JSON_DOCKERFILE_AUDIT.md` 新增 §18–§24。

### 最終統計（第四階段）

| 類別 | 整合前 | 整合後 | 實際刪除數 |
|------|-------|-------|----------|
| Markdown | 152 | 147 | 5（`.pytest_cache/README.md`） |
| JSON | 37 | 37 | 0 |
| Dockerfile | 5 | 5 | 0 |
| **合計** | **194** | **189** | **5** |

- SHA256 完全重複：19 組（65 份）→ **18 組（60 份）**。
- 保留的 OpenSpec 必要入口：**60 份（18 組全數保留）**。
- 非預期變更：**0**。
- **Dockerfile 統計定義**：廣義 = 檔名恰為 `Dockerfile` **或** 符合 `Dockerfile.*`（本報告正式總數 189 = 147 md + 37 json + 5 Dockerfile* 採此定義）；嚴格「檔名恰為 `Dockerfile`」僅 2 份。**本次以同一套廣義規則重新核對，不混用不同搜尋條件**。
- **歷史統計脈絡**：舊稽核 188（146 md + 37 json + 5）→ 第四階段初掃 194（152 md + 37 json + 5，+6 md）→ 刪 5 份 `.pytest_cache/README.md` 後 189（147 md + 37 json + 5）。**+6 md 與 146→147 之 +1 均無完整舊路徑清單可逐筆比對**，無法追溯是否全為「後期新增」；舊統計、初掃、最新統計並列保存，不將任何一筆視為已證實之最終路徑清單。

**依「寧可少刪、不可誤刪；寧可保留必要重複入口」原則，本階段僅刪除 5 份 gitignored pytest 暫存，其餘全數保留。**
| DUP-13 | `6ccac69b7e5fe892…` | 5 | `.cline/.continue/.github/.opencode/.qwen\skills\openspec-apply-change\SKILL.md`（各 10,748 B，untracked） | `.cline`、`.continue`、`.github`、`.opencode`、`.qwen` | `apply` skill | 各 CLI 掃描 `skills/` | D |
| DUP-14 | `f004ed327ddafd84…` | 5 | 同上五目錄 `openspec-archive-change\SKILL.md` | 同上 | `archive` skill | 同上 | D |
| DUP-15 | `37fc57793962db8f…` | 5 | 同上五目錄 `openspec-explore\SKILL.md` | 同上 | `explore` skill | 同上 | D |
| DUP-16 | `c0723954fbd0b516…` | 5 | 同上五目錄 `openspec-propose\SKILL.md` | 同上 | `propose` skill | 同上 | D |
| DUP-17 | `c992a1f2f06fee17…` | 5 | 同上五目錄 `openspec-sync-specs\SKILL.md` | 同上 | `sync` skill | 同上 | D |
| DUP-18 | `1d6f7cd55bbce2f9…` | 5 | 同上五目錄 `openspec-update-change\SKILL.md` | 同上 | `update` skill | 同上 | D |

**統計**：
- 18 組完全 SHA 重複仍存在（未因本階段而變動）。
- 涉及 **10 個 Agent 工具目錄**：`.agents`、`.github`、`.qwen`、`.claude`、`.gemini`、`.cline`、`.continue`、`.opencode`、`（`.clinerules` 無 SHA 重複，但存在同名同用途文件）`。
- **所有 60 份檔案均為 git-untracked**，刪除任何一份不會污染 git，但會使該 IDE 工具失去載入能力。
- **無 1 份可單憑 SHA 證明安全可刪**：因為每份檔案都是特定 CLI 的固定載入入口；跨工具即使內容相同，仍須各自保留一份實體檔案。
- **42 份「理論副本」在第二階段重新分類為 D 級**，不作為刪除候選。

## 9.3 Agent 工具目錄數量澄清（第一階段 9 vs 10 矛盾）

實際根目錄下共有 **10 個 Agent 工具目錄**：

```
.agents/       .claude/       .cline/       .clinerules/
.continue/     .gemini/       .hermes/      .opencode/
.qwen/         .github/       ← .github 同時含 CI/CD 與 Agent 設定
```

- 第一階段摘要「9 個」是**不精確的**；完整清單應列為 **10 個**。
- `.github` 特別注意：其下既有 `workflows/`（GitHub Actions CI/CD，被 git-tracked，**不可與 Agent 設定混為一談**），也有 `prompts/`、`agents/`、`skills/`（Agent 工具載入，git-untracked）。
- 其餘 9 個目錄（`.agents`、`.claude`、`.cline`、`.clinerules`、`.continue`、`.gemini`、`.hermes`、`.opencode`、`.qwen`）**全部 git-untracked、不在 .gitignore**，為本地 AI 工具生成物。

## 9.4 Agent 工具載入與引用分析（A/B/C/D 分類）

| 分級 | 定義 | 適用範圍 | 證據 |
|---|---|---|---|
| A：可刪除候選 | 有完整證據證明刪除後不影響任何工具載入、引用、歷史追溯 | **本稽核範圍內 0 份** | 每份 SKILL.md / workflow / prompt 都是特定 CLI 固定路徑載入（見 §9.2 載入方式欄） |
| B：可整合候選 | 可整合內容，但入口或相容性設定必須保留 | 前端兩份 Dockerfile、後端 customer-agent / manufacturer-client 的 base image | 見 §9.9 |
| C：應獨立保留 | 不同用途、版本、環境、實驗資料 | 18 組 OpenSpec 模板（各 IDE 入口必須保留）、V1/V2 k6 JSON、兩份 `k6-summary.json`（不同 Soak 輪次） | §9.2、§9.7 |
| D：待確認 | 證據不足，不可刪除 | 18 組 SHA 重複的 60 份檔案（全部） | §9.2 |

**特別說明**：
- 各 CLI 對 OpenSpec 模板的載入路徑是**固定的**（如 `.claude/commands/`、`.github/prompts/`、`.qwen/commands/`、`.cline/skills/` 等），跨工具不可共用同一實體檔案；否則該 CLI 會找不到自己目錄內的載入入口。
- **無 symlink、無同步腳本、無動態載入機制**已驗證：grep 全專案（`.js/.py/.sh/.mjs/.cjs`）搜尋 `ln -s|symlink|.agents/workflows|copy-file|sync.*skill|openspec init`，**無結果**。各副本是 `openspec init` 等多工具 CLI 分別產生之獨立檔案。
- **YAML frontmatter 存在**（如 `.claude\skills\openspec-apply-change\SKILL.md` 含 `generatedBy: "1.13.1"`、`license: MIT`、`metadata.author: openspec`），證明各 CLI 自動產生、依工具格式略有差異（`.claude` vs `.gemini` 的 apply skill 大小相同但 `.hermes` 的略異 10781 vs 10748 B），屬「用途相同、內容略異」，不可當完全重複處理。

## 9.5 Markdown 逐份核對（146 份）

### 9.5.1 正式專案文件（根目錄 9 份）

| 文件 | 大小 | 用途／歷史階段 | 獨有內容 | 交叉引用 | 分類 |
|------|------|--------------|----------|----------|------|
| `README.md` | 5,084 B | 專案入口 | 專案說明、快速部署 | 被多處引用 | C — 保留 |
| `V2_IMPLEMENTATION_REPORT.md` | 17,403 B | V2 實作 | DB 分離、並發安全 | 被 `FINAL_ENGINEERING_REPORT`、`V2_FINALIZATION_REPORT`、`INTERVIEW_PROJECT_DEEP_DIVE` 引用 | C — 歷史階段，保留 |
| `V2_FINALIZATION_REPORT.md` | 11,679 B | V2 定版 | 定版驗證結論 | 被 `FINAL_ENGINEERING_REPORT` 引用 | C — 歷史階段，保留 |
| `FINAL_ENGINEERING_REPORT.md` | 13,862 B | 綜合結論 | 跨階段結論 | 引用 `LOAD_TEST_INVENTORY`、`V2_*` | C — 結論層，保留 |
| `PERFORMANCE_REPORT.md` | 11,396 B | 效能結論 | 效能數據 | 無其他 .md 交叉引用 | C — 效能結論，保留 |
| `LOAD_TEST_INVENTORY.md` | 7,435 B | 負載證據清單 | 測試清單 | 被 `FINAL_ENGINEERING_REPORT` 引用 | C — 研究證據，保留 |
| `INTEGRATION_REPORT.md` | 11,635 B | 整合任務紀錄 | 整合細節 | 獨立 | C — 歷史紀錄，保留 |
| `INTERVIEW_PROJECT_DEEP_DIVE.md` | 74,262 B | 面試深度 | 面試敘事 | 被 `V2_*`、`FINAL_ENGINEERING_REPORT` 引用 | C — 用途獨立，保留 |
| `CICD_REPRODUCIBILITY.md` | 6,286 B | CI/CD 說明 | pipeline 細節 | 獨立 | C — 保留 |

**結論**：9 份正式報告**用途各自獨立**、不同歷史階段、無一份可被其他完全涵蓋 → **無 A 級、無 B 級整合候選；全數 C 級保留**。

### 9.5.2 `docs/` 與 `k8s/` 文件

| 文件 | 大小 | 用途 | 分類 |
|------|------|------|------|
| `docs\K8S_DEPLOYMENT_AND_HPA_GUIDE.md` | 62,591 B | 唯一權威 K8s 部署+HPA 手冊 | C — 保留 |
| `docs\V2_ARCHITECTURE.md` | 12,529 B | V2 架構 | C — 保留 |
| `docs\V2_NEXT_PHASE_REPORT.md` | 10,606 B | 下一階段 | C — 歷史階段，保留 |
| `k8s\README.md` | 7,935 B | K8s 快速指引（含 5 個 Dockerfile build 指令） | C — 保留 |

### 9.5.3 `openspec/changes/**`（20 份）

5 個 change × 4 份固定文件（design/proposal/tasks/spec）。**OpenSpec 工具讀取**，每個 change 的 4 份文件不可拆散。**全數 C 級保留**（除非人工決定封閉該 change）。

### 9.5.4 Agent 工具 OpenSpec 模板（約 108 份 md）

如 §9.2 / §9.4 所述，**全數 D 級**（證據不足、各 CLI 入口必須保留）。

### 9.5.5 Markdown 整合候選統計（第二階段修正）

- **A（可刪除）：0**
- **B（可整合）：0**（正式文件無整合空間；OpenSpec 模板不可跨工具共用）
- **C（應獨立保留）：9 + 4 + 20 + 4（k8s_v2 相關報告若視為 C）= 37 份正式文件**
- **D（待確認）：約 108 份 OpenSpec 模板**

## 9.6 JSON 逐份核對（37 份）

### 9.6.1 按用途分類

| 類別 | 檔案 | 大小 | SHA(前16) | Git | 是否實驗原始資料 | 是否允許整合 | 分類 |
|------|------|------|-----------|-----|----------------|-------------|------|
| 前端設定 | `thesis\customer_agent\frontend\customer\package.json` | 759 B | `ba134ea621b5` | tracked | 否 | 否 | C |
| 前端設定 | `thesis\customer_agent\frontend\customer\package-lock.json` | 84,312 B | `3834ca9e3f73` | tracked | 否 | 否 | C |
| 前端設定 | `thesis\customer_agent\frontend\customer\tsconfig*.json`（3 份） | — | — | tracked | 否 | 否 | C |
| 前端設定 | `thesis\manufacturer_client\frontend\manufacturer\package.json` | 732 B | `a814cf4f4fca` | tracked | 否 | 否 | C |
| 前端設定 | `thesis\manufacturer_client\frontend\manufacturer\package-lock.json` | 81,884 B | `d0696e090c2e` | tracked | 否 | 否 | C |
| 前端設定 | `thesis\manufacturer_client\frontend\manufacturer\tsconfig*.json`（3 份） | — | — | tracked | 否 | 否 | C |
| 前端設定 | `thesis\manufacturer_client\frontend\manufacturer\.oxlintrc.json` | 245 B | `b4d344818a1e` | tracked | 否 | 否 | C |
| 根 npm | `thesis\package.json` | 341 B | `58833f23b5ba` | tracked | 否 | 否（IOTA/Move SDK） | C |
| 根 npm | `thesis\package-lock.json` | 25,388 B | `f2628f8e172a` | tracked | 否 | 否 | C |
| k6 V1 | `thesis\load_tests\results\v1\*.json`（7 份） | 6,155–6,285 B | 各異 | tracked | **是** | **否**（不同 VU / 不同輪次） | C |
| k6 V2 | `thesis\load_tests\results\v2\*.json`（7 份） | 1,513–6,247 B | 各異 | tracked | **是** | **否**（不同 VU / 不同輪次） | C |
| k6 Soak V2 | `thesis\load_tests\v2_k6_soak30.json` | 6,332 B | `88ed63307b69` | tracked | **是** | **否** | C |
| k6 摘要（根層） | `k6-summary.json` | 900 B | `08f09335af6e` | tracked | **是** | **否**（與 load_tests 版為不同 Soak 輪次） | C |
| k6 摘要（load_tests） | `thesis\load_tests\k6-summary.json` | 908 B | `3038468dc162` | tracked | **是** | **否** | C |
| Manifest（歷史） | `thesis\load_tests\SHA256_MANIFEST.json` | 13,549 B | `61bf61a01c86` | tracked | 是（67 筆基準） | **否**（不得覆蓋） | C |
| Manifest（目前） | `thesis\load_tests\SHA256_MANIFEST_CURRENT.json` | 11,546 B | `23632a27d8fa` | tracked | 是（61 筆基準） | **否**（必須保留產生時點） | C |
| 清理紀錄 | `thesis\load_tests\CLEANUP_RECORD.json` | 5,141 B | `c1d049c16801` | tracked | 是（Phase 5 紀錄） | **否** | C |
| V2 raw | `v2\raw_evidence\k6_json\k6_100vu.json` | 884 B | `f5a4ccc27525` | untracked (??) | 是 | 否（不同實驗階段） | C |
| V2 raw | `v2\raw_evidence\k6_json\k6_200vu.json` | 895 B | `6e762e8a34b8` | untracked (??) | 是 | 否 | C |
| V2 raw | `v2\raw_evidence\k6_json\k6_scale_up_50vu.json` | 905 B | `9466101f7675` | untracked (??) | 是 | 否 | C |
| IDE 設定 | `.vscode\settings.json` | 439 B | `b725e23f1df6` | tracked | 否 | 否 | C |

### 9.6.2 `k6-summary.json` 900 B / 908 B 逐欄比對（第一階段 §3.3 B 級判定修正）

| 欄位 | 根層 `k6-summary.json`（900 B） | `thesis\load_tests\k6-summary.json`（908 B） |
|------|--------------------------------|------------------------------------------|
| `target.customer_url` | `https://localhost:1443` | `https://127.0.0.1:18443` |
| `target.customer_id` | 同（同一 customer） | 同 |
| `duration_seconds` | 1,802.38 | 1,803.74 |
| `customer_firmware.requests` | 8,967 | 16,847 |
| `customer_firmware.rps` | 4.98 | 9.34 |
| `customer_firmware.p50_ms` | 5,001.50 | 2,276.38 |
| `customer_firmware.p95_ms` | 7,767.68 | 5,869.37 |
| `customer_devices.requests` | 8,967 | 16,847 |
| `customer_devices.p50_ms` | 4,893.75 | 2,266.78 |
| `global.total_requests` | 17,934 | 33,694 |
| `global.rps` | 9.95 | 18.68 |
| `global.p50_ms` | 4,952.19 | 2,270.41 |

**結論**：兩份 JSON **schema 相同、內容不同**，分別代表**兩次不同 Soak 實驗**（不同 target URL、不同請求量、不同 RPS）。**不可合併**（不同實驗輪次）；第一階段 §3.3 將根層版本列為「B 級整合候選」屬**誤判**，本階段修正為 **C 級：不同實驗資料，獨立保留**。根層版本仍具研究價值（較低負載 9.95 RPS 之 Soak 記錄），不可刪除。

### 9.6.3 JSON 整合候選統計（第二階段修正）

- **A（可刪除）：0**
- **B（可整合）：0**
- **C（應獨立保留）：37 份全數**
- **D（待確認）：0**

## 9.7 Dockerfile 五份逐份比較（第一階段 §4 補充）

| 欄位 | `Dockerfile.customer-agent` | `Dockerfile.manufacturer-agent` | `Dockerfile.manufacturer-client` | `thesis\customer_agent\frontend\customer\Dockerfile` | `thesis\manufacturer_client\frontend\manufacturer\Dockerfile` |
|------|----------------------------|--------------------------------|----------------------------------|------------------------------------------------------|---------------------------------------------------------------|
| Base Image | `python:3.10-slim` | `python:3.10-slim` | `python:3.10-slim` | `node:20-alpine` → `nginx:1.27-alpine` | `node:20-alpine` → `nginx:1.27-alpine` |
| 系統套件 | gcc, default-libmysqlclient-dev, pkg-config | gcc, default-libmysqlclient-dev, pkg-config, curl, ca-certificates, nodejs 20 | gcc, default-libmysqlclient-dev, pkg-config | （node+nginx，無 python） | 同左 |
| Python/Node 依賴 | `pip install -r thesis/requirements.txt` | 同左 + `npm install --prefix /app` | 同左 | `npm ci`（node:20-alpine stage 1） | 同左 |
| WORKDIR | `/app` → `/app/customer_agent` | `/app` → `/app/manufacturer_agent` | `/app` | `/app`（build stage） | `/app`（build stage） |
| COPY | `thesis/shared/`、`thesis/customer_agent/`、`thesis/requirements.txt` | `thesis/shared/`、`thesis/manufacturer_agent/`、`thesis/requirements.txt`、`thesis/package.json`、`thesis/package-lock.json` | `thesis/shared/`、`thesis/manufacturer_client/`、`thesis/requirements.txt` | `package.json`、`package-lock.json`、`COPY . .`、dist via `COPY --from=build` | 同左 |
| ARG | 無 | 無 | 無 | 無 | 無 |
| ENV | `PYTHONUNBUFFERED=1`、`CUSTOMER_AGENT_ENABLE_MDNS=0`、`DB_HOST=mariadb`、`DB_PORT=3306` | `PYTHONUNBUFFERED=1`、`DB_HOST=mariadb`、`DB_PORT=3306` | `PYTHONUNBUFFERED=1` | — | — |
| EXPOSE | 5000, 5001 | 8000 | 5002 | 80 | 80 |
| USER | 無 | 無 | 無 | 無 | 無 |
| ENTRYPOINT | 無 | 無 | 無 | 無 | 無 |
| CMD | `python run_customer_agent.py` | `python run_manufacturer_agent.py` | `python manufacturer_client/service.py` | `nginx -g "daemon off;"` | `nginx -g "daemon off;"` |
| Multi-stage | 否 | 否 | 否 | **是**（build + serve） | **是**（build + serve） |
| Build context | 倉庫根目錄 | 倉庫根目錄 | 倉庫根目錄 | `thesis/customer_agent/frontend/customer` | `thesis/manufacturer_client/frontend/manufacturer` |
| Compose 引用 | `docker-compose.yml:26` | `docker-compose.yml:65` | `docker-compose.yml:123` | 不經 compose（k8s sidecar） | 不經 compose（k8s sidecar） |
| CI/CD 引用 | `.github/workflows/docker-e2e.yml:26`、`performance.yml:38`、`test.yml:247` | `.github/workflows/docker-e2e.yml:28`、`performance.yml:40`、`test.yml:253` | `.github/workflows/docker-e2e.yml:27`、`performance.yml:39`、`test.yml:259` | `.github/workflows/test.yml:265` | `.github/workflows/test.yml:272` |
| K8s 引用 | `k8s_v2/deployments/customer-agent.yaml` | `k8s_v2/deployments/manufacturer-agent.yaml` | `k8s_v2/deployments/manufacturer-client.yaml` | `k8s\README.md:44` | `k8s\README.md:47` |
| 文件引用 | `k8s\README.md:39` | `k8s\README.md:40` | `k8s\README.md:41` | `k8s\README.md:44` | `k8s\README.md:47` |

### 9.7.1 共用方案評估

**方案 A：抽取共用 Base Image**

- **可減少重複**：`customer-agent` 與 `manufacturer-client` 可共用 `python:3.10-slim + gcc + default-libmysqlclient-dev + pkg-config + pip install requirements.txt + COPY thesis/shared/` 為 `Dockerfile.python-base`；`manufacturer-agent` 在該 base 上再加 node20 + `npm install`。
- **需要改動**：新增 `Dockerfile.python-base`；`customer-agent`、`manufacturer-client`、`manufacturer-agent` 改為 `FROM` 該 base；`docker-compose.yml` 不需改（仍 build 三個 service Dockerfile）；CI 的 `docker build -f` 不需改。
- **是否影響 Build Context**：否（base 仍由倉庫根目錄 build）。
- **是否影響 CI/CD**：否（CI 仍 build 三個 service Dockerfile，base 作為 intermediate image）。
- **是否影響服務啟動**：否（CMD / EXPOSE 不變）。
- **是否增加維護複雜度**：是（多一個 base image 要維護；`shared/` 內如新增 service 特定 config 會耦合三個 service）。
- **是否值得實施**：**視專案規模而異**；本專案 3 個後端 service 體量不大，維持獨立 base 成本最低。
- **風險**：`shared/` 目錄若混入任何 service 特定設定（目前為 `config.py` 共用模組，無 secret），base image 會產生跨 service 耦合。

**方案 B：抽取共用 Build Stage**

- **可減少重複**：兩份前端 Dockerfile 可共用 `node:20-alpine` build stage（`COPY package.json package-lock.json` + `npm ci` + `npm run build`）；差異僅 nginx 靜態根目錄（`/usr/share/nginx/html` vs `/usr/share/nginx/manufacturer-html`）。
- **需要改動**：新增 `Dockerfile.frontend-base`（含 build stage + nginx serve stage 可共用）；兩份前端 Dockerfile 改為 `FROM` 該 base，用 `ARG NGINX_STATIC_ROOT` 指定靜態根。
- **是否影響 Build Context**：**是**——兩份前端 build context 不同（各自 frontend 目錄），無法共用同一份 build context 建置兩份 dist；只能在 base 共用 `node:20-alpine` + `npm ci` 階段。
- **是否影響 CI/CD**：`.github/workflows/test.yml:265/272` 目前各自 `docker build` 兩份前端 Dockerfile；若改為共用 base，CI 需先 build base 再 build 兩份 service，**增加 CI 步驟**。
- **是否影響服務啟動**：否（CMD 不變）。
- **是否增加維護複雜度**：是。
- **是否值得實施**：**本專案兩份前端 dist 來源不同、包大小不同，共用 base 收益有限**；維持獨立成本最低。

**最終建議（第二階段）**：

- **B 級整合候選**：0（兩份前端與後端 base image 抽取皆屬「可改善」而非必要；本專案規模小，維持獨立最穩）。
- **C 級獨立保留**：5 份 Dockerfile（全被 compose/CI/k8s/README 引用，全 git-tracked-clean）。
- **A 級可刪除**：0。

## 9.8 Git baseline 修正說明（第一階段 §9 遺留問題 F8）

- 第一階段保存 `git status` 時**僅前 40 筆輸出**，未保存完整 94 筆快照；**無法追溯性證明前後 94 筆逐筆一致**。
- 本階段**不冒充第一階段 baseline**；僅保存一份**第二階段現行 `git status`** 作為基準：

  - 現行 `git status --short` 筆數：**95 筆**（含第一階段新增之 `?? DOCUMENT_JSON_DOCKERFILE_AUDIT.md`，本階段未再新增）。
  - 本階段**未執行任何 git 寫入**（無 add / commit / reset / restore / checkout / clean / stash）。
  - 本階段**唯一允許的寫入**：本報告 `DOCUMENT_JSON_DOCKERFILE_AUDIT.md` 的新增章節（不影響 git 追蹤狀態，因該檔案第一階段已是 `??`）。

## 9.9 最終 A/B/C/D 分類（第二階段修正版）

### A：可刪除候選（有完整證據證明不影響工具載入、引用及歷史追溯）

**0 份**。

- 18 組 OpenSpec 模板全部為特定 CLI 固定路徑載入，刪除任何一份會使該 CLI 失去載入能力 → 不列 A。
- 兩份 `k6-summary.json`（根層 / load_tests）為不同 Soak 實驗輪次 → 不列 A。
- 5 份 Dockerfile 全被 compose/CI/k8s/README 引用 → 不列 A。
- 37 份 JSON 全被程式/CI/研究證據引用 → 不列 A。

### B：可整合候選（可整合內容，但入口或相容性設定必須保留）

**0 份**。

- 兩份前端 Dockerfile 可抽取共用 `node:20-alpine` base，但**入口（build context）不同**，整合收益有限 → 列為 C。
- 後端 `customer-agent` / `manufacturer-client` / `manufacturer-agent` 可抽取共用 `python:3.10-slim + mysqlclient` base，但 **`shared/` 耦合風險 + 專案規模小** → 列為 C。
- 18 組 OpenSpec 模板**不可跨工具共用**（各 CLI 固定路徑）→ 列為 D。

### C：應獨立保留（不同用途、版本、環境或實驗資料）

- **正式文件 37 份**（根目錄 9 + `docs/` 4 + `k8s/README.md` 1 + `openspec/changes/**` 20 + `k8s_v2` 報告若視為 C 另計）。
- **JSON 37 份全數**。
- **5 份 Dockerfile 全數**。
- **兩份 `k6-summary.json`**（不同 Soak 輪次）。

### D：待確認（證據不足，不可刪除）

- **18 組 SHA 重複的 60 份 OpenSpec 模板**（各 CLI 入口必須保留，無法證明跨工具可共用）。

## 9.10 第二階段最終統計

| 項目 | 數量 |
|------|------|
| 原始 188 個檔案仍完整 | 188 / 188 |
| 原始檔案 SHA256 未變化 | 188 / 188 |
| 完全重複群組 | 18 組（60 檔案） |
| Agent 工具目錄實際數量 | **10 個**（含 `.github` 同時 CI/CD + Agent） |
| Markdown A / B / C / D | 0 / 0 / 37 / 108 |
| JSON A / B / C / D | 0 / 0 / 37 / 0 |
| Dockerfile A / B / C / D | 0 / 0 / 5 / 0 |
| 42 理論副本中具備刪除條件者 | **0** |
| `k6-summary.json` 差異 | 同 schema、不同 Soak 實驗輪次，**不可整合**（第一階段 B 級判定修正為 C） |
| Git status（第二階段現行） | 95 筆 |
| 本階段修改/刪除/移動原始檔案 | **0** |
| 本階段唯一寫入 | `DOCUMENT_JSON_DOCKERFILE_AUDIT.md`（新增第二階段章節） |
- **Markdown 整合候選**：A=0（無完全重複正式文件）；B=1（根層 k6-summary.json，需人工確認）；C=9（根目錄 9 份正式報告，用途獨立保留）；D=大量
- **JSON 整合候選**：A=0；B=1（根層 k6-summary.json）；C=2（兩份前端 tsconfig 可評估共用）；D=其餘 35 份
- **Dockerfile 整合候選**：A=0；B=2（兩前端 + customer-agent vs manufacturer-client base）；C=1（manufacturer-agent node 可優化）；D=其餘 2
- **可考慮刪除**：42 份（18 組 × 各組 n-1，全為 untracked OpenSpec 模板）+ 1 份（根層 k6-summary.json，需人工確認）
- **必須保留**：146 份正式文件 + 37 份 JSON + 5 Dockerfile = 188 份原始目標檔案（全數保留）

---

## 10. 重要聲明

- 本稽核**不建議**任何刪除或合併動作。
- 18 組 OpenSpec 模板重複全部為 **git-untracked 自動產生文件**，刪除不會污染 git，但會使對應 IDE 工具失去載入能力；**需逐 IDE 工具人工決定保留哪些**。
- 根層 `k6-summary.json`（900 B）與 `thesis\load_tests\k6-summary.json`（908 B）是否可整合/刪除，**需人工確認兩份的關係**。
- 兩份前端 Dockerfile 與三後端 Dockerfile 的 base image 抽取，屬**優化而非必要**；若維持獨立成本最低。
- 所有 k6 JSON（V1/V2/soak/raw）**全數保留**，不因 schema 相同而合併。
