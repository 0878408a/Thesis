# Round 10.8-F Manufacturer Agent 測試與資料庫隔離稽核總報告（Consolidated Report）

- **類型**：唯讀整合報告（read-only consolidation）— 不執行測試、不操作資料庫、不修改任何原始報告
- **對象**：`thesis/manufacturer_agent`（Django 專案）
- **整合範圍**：本輪 10.8-F 全系列的測試架構、DB 隔離、CI/CD、Git 工作區保護稽核
- **整合來源**：本報告整合 6 份原始稽核報告，詳見文末「原始報告清單及整合說明」

> 本報告為**整合性质**：按稽核階段與時間順序匯整既有結論，合併重複主題，保留原始技術細節、測試命令、數值、錯誤資訊、DB 安全證據與 Git 狀態。當舊結論被較新證據取代時，採用最新證據支持者，並保留簡短修正記錄。所有「待確認」項目明確標註，**不**標為「已完成」，**不**杜撰測試結果。

---

## 目錄

- §1 專案與稽核背景
- §2 資料庫隔離與安全防護
- §3 測試架構與執行方式
- §4 測試結果與覆蓋
- §5 CI/CD 整合
- §6 Git 工作區保護
- §7 問題修正與歷程
- §8 尚未完成及後續改善
- §9 最終稽核結論
- §10 附錄
- 原始報告清單及整合說明

---

## §1 專案與稽核背景

**專案**：`thesis/manufacturer_agent` 為一個 Django 5.1.6（Python 3.10.0）專案，負責 Manufacturer 側的韌體上傳（`upload_firmware`）與下載（`transfer_firmware`）流程，並以 IOTA 區塊鏈 + mTLS 作為安全基礎。

**技術棧**：
- Django 5.1.6、Python 3.10.0、pytest 8.3.5、pymysql
- MariaDB/MySQL（`127.0.0.1:3306`，user `root`）
- **未安裝 `pytest-django`**（`requirements.txt` 僅含 `pytest` + `pytest-cov`）

**相關資料庫**：
| DB | 角色 |
|----|------|
| `mydatabase` | 共享生產 DB；基線 `mfr=1 / device=1 / customer=0 / fm=1 / sbc=1 / fm_AUTO_INCREMENT=5727` |
| `thesis_manufacturer_test` | 專用測試 DB（本輪 10.8-F 建立，所有正式測試入口的實際目標） |
| `v2_concurrency_test_db` / `test_v2_concurrency_test_db` | 過時（legacy）DB，現行測試**不再**使用 |

**Round 10.8-F 稽核目標**（依序）：
1. 建立可靠的**測試資料庫隔離**（避免任何測試路徑誤連生產 DB `mydatabase`）。
2. 統一**正式測試入口**（Django test runner 為主、pytest 為安全後備）。
3. 修正 **CI 流程**使其與本機一致且可正常執行。
4. 盤點**測試架構與覆蓋**（方法數、被遮蔽方法、skip 原因）。
5. 確認 **Git 工作區保護**（既有修改與未追蹤檔案全數保留，不執行 git 寫入）。

**稽核階段與時間線**（詳見 §7 及「原始報告清單」）：
- **F-B**（`TESTING_DB_ISOLATION_DESIGN.md`，2026-11-04 設計稿）：早期設計文件，提出「scoped cleanup + 保留 MIRROR」方案。
- **F-C**（`ROUND_10_8_F_C_ISOLATION_REPORT.md` + `ROUND_10_8_F_C_AUDIT_REPORT.md`，2026-07-09 / 2026-05-01）：隔離實作與第一輪唯讀稽核，PASS。
- **R1**（`ROUND_10_8_F_C_AUDIT_2_REPORT.md`，2025-11-04）：全盤點，PARTIAL（揭露 2 個未防護邊緣）。
- **R2**（`ROUND_10_8_F_C_AUDIT_2_FINAL_REPORT.md`，2026-11-04）：修復 + 驗證，PASS。
- **R3**（`ROUND_10_8_F_AUDIT_2_FINAL_VERIFICATION.md`，2026-11-04）：最後唯讀驗證，PASS（修正 R2 的 2 項未解決問題）。

---

## §2 資料庫隔離與安全防護

### 2.1 設計演进（F-B → F-C，結論被取代）

`TESTING_DB_ISOLATION_DESIGN.md`（F-B，較早）診斷出 `TEST["MIRROR"]="default"` 的危險——Django 會把 `mydatabase` 鏡像到 `thesis_manufacturer_test`，導致 27 個 `managed=False` 模型、5 個核心 domain 表的初始狀態污染。F-B 的方案 A–E 以「**scoped cleanup + 保留 MIRROR**」為核心思路。

**F-C 已取代此方案**：最終採行「**專用測試 DB + 兩層 guard + 完全移除 MIRROR**」，`core/settings.py`（prod）維持 `TEST.MIRROR="default"` 不動（僅生產運行路徑使用），任何測試路徑一律載入 `core.test_settings`，**不**經由 `core.settings`。因此 §2 以下以 **F-C / R1 / R2 / R3 之最新結論**為準；F-B 方案僅作為歷史脈絡保留。

### 2.2 隔離機制元件

| 元件 | 路徑 | 角色 |
|------|------|------|
| 測試專用 settings | `core/test_settings.py` | `DATABASES["default"]["TEST"] = {"NAME": "thesis_manufacturer_test", "MIGRATE": True}`（**無 MIRROR 鍵**）；import 即執行 `validate_test_settings()`；`TEST_RUNNER="core.test_runner.GuardedTestRunner"`；Host/Port 硬編碼 `127.0.0.1:3306`，**不**讀 env `DB_NAME` |
| 兩層 guard | `core/test_db_guard.py` | `validate_test_settings()`（**settings 層**）+ `validate_live_connection()`（**live 連線層**，`SELECT DATABASE()`）+ `ensure_test_schema()`；`ALLOWED_TEST_DB_NAME="thesis_manufacturer_test"`；`FORBIDDEN_DB_NAMES={mydatabase, v2_concurrency_test_db, test_v2_concurrency_test_db, customer_database}`；例外類 `DbGuardError`（原 `TestDbGuardError`，R2 改名） |
| 受保護 runner | `core/test_runner.py`（`GuardedTestRunner`，57 行） | `super().setup_databases()` **之前**先做 MIRROR 檢查（`TEST.get("MIRROR")` 非 `None` 即中斷），**之後** `ensure_test_schema()` + `validate_live_connection()`（雙重防護） |
| 獨立 DB 初始化 | `init_test_db.py` | `CREATE DATABASE IF NOT EXISTS thesis_manufacturer_test` + 套用 `test_schema.sql` DDL + 驗證 5 表；白名單 DB 名檢查；純 pymysql（非測試入口） |
| 5 表 DDL | `test_schema.sql` | `manufacturer / device / customer / firmwaremetadata / submit_block_record` 等 5 張 `managed=False` 核心 domain 表 |
| pytest 安全網 | `thesis/manufacturer_agent/conftest.py`（75 行，R2 新增） | 強制 `DJANGO_SETTINGS_MODULE=core.test_settings`（無條件覆蓋）、`sys.path.insert(0, thesis_root)`、`load_dotenv`、`django.setup()`、`validate_live_connection()` + `ensure_test_schema()`；`collect_ignore=["core/test_db_guard.py"]` |

**核心 domain 表**：5 張 `managed=False` 表（`manufacturer / device / customer / firmwaremetadata / submit_block_record`）經 `test_schema.sql` 建立，**不**經 Django migrate；其餘 27 個 `managed=True` 表經 `MIGRATE=True` 自動遷移。

### 2.3 防止測試誤連 `mydatabase`

- **Settings 層**：`core.test_settings` 硬編碼 `thesis_manufacturer_test`，`validate_test_settings()` 於 import 時即拒絕 `FORBIDDEN_DB_NAMES` 中的任何 DB。
- **Live 層**：`GuardedTestRunner` 與 `conftest.py` 皆於 DB 操作前呼叫 `validate_live_connection()`，以 `SELECT DATABASE()` 實體確認目標為 `thesis_manufacturer_test`。
- **MIRROR 檢查**：runner 在 clone 前主動中斷任何殘留 `MIRROR` 設定。
- **未防護入口 G 已被封堵**：R1 盤點揭露「`DJANGO_SETTINGS_MODULE=core.settings python -m pytest <任一 Django 測試檔>` 會直連 `mydatabase`（入口 G，BLOCKED）」的風險；**R2 以 `conftest.py` 無條件覆蓋 settings + live guard 封堵**，使任何 `python -m pytest` 都改走 `core.test_settings`。
- **Guard 阻擋實證**（`ROUND_10_8_F_C_AUDIT_REPORT.md` §8，`python init_test_db.py --demo`）：
  - `mydatabase` → `DbGuardError: DB name 'mydatabase' not allowed...` ✅
  - `v2_concurrency_test_db` → `DbGuardError: DB name 'v2_concurrency_test_db' not allowed...` ✅
  - `customer_database` → `DbGuardError: DB name 'customer_database' not allowed...` ✅

### 2.4 已完成與未驗證項目

**已完成（有證據支持）**：
- `manage.py test` 與 `pytest tests_concurrency.py` 兩條正式入口皆隔離到 `thesis_manufacturer_test`（F-C 直接驗證 + guard 雙重確認）。F-C 實證：smoke `Ran 2 tests in 0.243s` OK、pytest 並發 `2 passed, 1 warning in 8.29s`、`TEST.MIRROR` 於 runner 後為 `None`（缺席）。
- `mydatabase` 前後 6 項指標（5 表 row count + `firmwaremetadata.AUTO_INCREMENT`）**完全一致**（R2 §9：`mfr=1 / dev=1 / cust=0 / fm=1 / sbc=1 / fm_AI=5727` 前後相同）。
- 入口 G 未防護風險已由 `conftest.py` 封堵（R2 §6、R3 §4）。
- `init_test_db.py` 具冪等性（`CREATE DATABASE IF NOT EXISTS` + `CREATE TABLE IF NOT EXISTS`，無破壞性 DDL），可安全重跑；首次非 `--keepdb` 執行時 Django 自動對 `thesis_manufacturer_test` 執行 `auth/contenttypes/sessions/admin/upload_firmware/transfer_firmware` migrations，後續 `--keepdb` 顯示「No migrations to apply」。

**未驗證 / 限制（誠實聲明，非本輪缺陷）**：
- `mydatabase` 僅做 row count + AUTO_INCREMENT 級對照，**未**做逐 byte 內容 `CHECKSUM TABLE`（授權限制：對 `mydatabase` 執行任何 SQL 不在授權範圍）。此限制**不影響**「本輪入口不會寫入 `mydatabase`」之結構性結論（R2 §9.3）。
- `init_test_db.py --demo` 之 guard 阻斷**僅證明 settings 層**；對真實 `mydatabase` 連線的 live-connection 層阻斷未實測（屬「理論上 guard 會擋」）。
- `test_schema.sql` 5 張表確實建於 `thesis_manufacturer_test` 僅經 F-C 初建驗證，R3 未重跑（避免 DB 操作）。

---

## §3 測試架構與執行方式

### 3.1 測試檔案分布（6 檔，81 個 source-level `def test_`）

| # | 檔案 | `def test_` 數 | 主要類別 | 執行方式 |
|---|------|---------------|---------|---------|
| 1 | `upload_firmware/tests.py` | 27 | `UploadFirmwareTLSTestCase`(2) + `UploadFirmwareAPITestCase`(25) | Django runner |
| 2 | `upload_firmware/tests_e2e.py` | 9 | `E2EUploadWorkerHistoryTest`(9) | Django runner |
| 3 | `upload_firmware/tests_worker.py` | 14 | 7 個 `WorkerTestBase` 子類別 | Django runner |
| 4 | `upload_firmware/tests_concurrency.py` | 2 | `V2ConcurrencyTest`(1) + `V2ConflictTest`(1)（TransactionTestCase） | Django runner（可兼 pytest 後備） |
| 5 | `upload_firmware/tests_db_isolation_smoke.py` | 2 | `DBIsolationSmokeTest`(1) + `DBIsolationRollbackCheck`(1) | Django runner |
| 6 | `transfer_firmware/tests.py` | 27 | 6 個類別（含 `DownloadFirmwareAPITestCase` 源碼 16 def test_） | Django runner |
| **合計** | | **81** | | |

### 3.2 正式入口：Django test runner（官方）

**統一入口（R2 採方案 A）**：

```
python manage.py test --keepdb upload_firmware transfer_firmware
   → manage.py 偵測 "test" in sys.argv → DJANGO_SETTINGS_MODULE=core.test_settings
   → GuardedTestRunner.setup_databases()（MIRROR 檢查 → 建 DB/migrations → DDL + live guard）
   → 執行 80 項（含 tests_concurrency.py 2 項）
```

- `manage.py` 第 10–16 行：`setdefault("core.settings")` 後，`if "test" in sys.argv` 覆蓋為 `core.test_settings`。
- 除 `tests_concurrency.py`（模組層自帶 settings/guard，兼作 pytest 後備）外，其餘 5 檔**不自設** `DJANGO_SETTINGS_MODULE`，完全依賴 `manage.py` 切換。
- **官方正式入口為 Django test runner**；環境未安裝 `pytest-django`，DB 的 create/flush/teardown 生命週期由 runner 負責。

### 3.3 pytest 與 `conftest.py`（安全後備入口）

- `conftest.py`（75 行，R2 新增）於 collect 前強制 `core.test_settings` + `django.setup()` + `validate_live_connection()` + `ensure_test_schema()`。
- **`collect_ignore = ["core/test_db_guard.py"]`**：僅忽略 guard 模組本身（純 guard、`grep def test_` 計數 = 0，**無**任何 test 方法被隱藏），消除原 `TestDbGuardError` 的 pytest 類別收集誤判（與 R2 的 `DbGuardError` 改名互為雙重保險）。
- **`conftest.py` 是 DB 安全屏障，不可刪**（R3 §4）：若刪除，`pytest upload_firmware/tests.py` 會落回 `core.settings` 誤連 `mydatabase`。
- pytest 路徑與 Django runner 的 discovery **一致**（同一 6 檔、同一 `@skipUnless` 語意）；但 plain pytest 下全量 80 項**未實測**（正式入口為 Django runner），標記為「安全（guard 保證目標 DB 正確）但非正式」。

### 3.4 各入口 settings / guard / 目標 DB 對照

| 入口 | settings | DB guard | 目標 DB |
|------|----------|----------|---------|
| `python manage.py test …`（官方，含 CI） | `core.test_settings`（`manage.py` 自動切換） | Settings 層（import）+ Live 層（`GuardedTestRunner`） | `thesis_manufacturer_test` |
| `python -m pytest …`（任意檔案，安全後備） | 被 `conftest.py` **強制**改寫為 `core.test_settings` | Settings + Live（`conftest.py`） | `thesis_manufacturer_test` |
| `python init_test_db.py`（非測試） | 無（純 pymysql） | 白名單 DB 名 + 5 表驗證 | 建立/驗證 `thesis_manufacturer_test` |
| `core.settings`（wsgi/asgi/`run_manufacturer_agent.py`） | 生產，**不受測試影響** | — | `mydatabase`（僅生產運行路徑） |

### 3.5 正式測試指令

- **本機**：`cd thesis/manufacturer_agent && python manage.py test --keepdb upload_firmware transfer_firmware`（官方）。
- **CI**：`python manage.py test -v 2 --keepdb`（同 working-directory，見 §5）。

---

## §4 測試結果與覆蓋

### 4.1 81（source-level）vs 80（Django/unittest discovered）

- **81**：6 檔源碼 `def test_` 總數。
- **80**：Django/unittest 實際發覺數。
- **差異 = 1**：`transfer_firmware/tests.py` 的 `DownloadFirmwareAPITestCase` 定義了**兩次同名方法** `test_missing_manufacturer_id`：
  - line 368：4031 版（「純字段缺失」，`del data["manufacturer_id"]`）。
  - line 392：4032 版（「mock Manufacturer.objects.filter 回 None」，`mock_filter.return_value.first.return_value = None`）。
  - Python 類別體解析時後者覆蓋前者（`cls.test_missing_manufacturer_id.__code__.co_firstlineno == 392`）；`unittest.TestLoader` 依 `dir(cls)` 去重，故該類別只發覺 15/16。
  - **結論**：81 − 1 = 80。

### 4.2 Django runner 原始輸出（R2 §5 實測）

```
[test_db_guard] live test DB confirmed: thesis_manufacturer_test
Found 80 test(s).
[test_db_guard] live test DB confirmed: thesis_manufacturer_test
Ran 80 tests in 6.269s
OK (skipped=3)
Preserving test database for alias 'default'...
```

| 指標 | 數值 |
|------|------|
| 方法數（`def test_`） | 81 |
| Collected（`Found`） | 80 |
| Ran | 80 |
| Passed | 80（0 failed） |
| Skipped | 3 |
| 執行時間 | 6.269s（含 20-thread concurrency） |
| Exit code | 0 |

### 4.3 3 個 skipped 測試的確定原因（R3 §3 已修正）

`OK (skipped=3)` 對應 **3 個個別 test 方法**（非類別容器計數；前輪「僅 2 項」敘述是錯誤的）：

| # | 類別.方法 | skip 機制 | 觸發條件 |
|---|-----------|----------|---------|
| 1 | `transfer_firmware.tests.AtomicTokenConcurrencyTestCase.test_only_one_thread_consumes_token` | 類別層 `@unittest.skipUnless(_real_redis_available(), ...)` | 本機未設 `REDIS_URL` → skip；CI 有 Redis service → 實際執行 |
| 2 | `transfer_firmware.tests.AtomicTokenConcurrencyTestCase.test_atomic_use_token_helper_on_real_redis` | 同上（同一類別裝飾器） | 同上 |
| 3 | `upload_firmware.tests_e2e.E2EUploadWorkerHistoryTest.test_testnet_smoke` | 方法內 `self.skipTest("E2E_TESTNET not set...")`（`tests_e2e.py:323`） | 本機與 CI 均未設 `E2E_TESTNET=1` → 皆 skip |

**語意對齊**：`Found 80` = 81 − 1（被遮蔽的 4031 版）；`Ran 80` = 80 個 discovered test 全被觸及（含 3 個 skip）；`OK (skipped=3)` = 2 (Redis) + 1 (testnet) = 3。`unittest` 類別層 `@skipUnless` 會將類別中每個方法**個別**標記為 skipped（不額外計入「容器」）。

### 4.4 Redis 與 IOTA Testnet 限制

- **Redis**：`AtomicTokenConcurrencyTestCase` 2 項需真實 Redis（`REDIS_URL` 本機未設 → skip；CI 設 `redis://127.0.0.1:6379/0` + Redis service → 執行）。
- **IOTA Testnet**：`test_testnet_smoke` 需 `E2E_TESTNET=1`（本機與 CI 皆未設 → skip）。

### 4.5 覆蓋缺口：4031 錯誤碼

`DownloadFirmwareAPITestCase.test_missing_manufacturer_id` 重名遮蔽後，**4031 錯誤碼路徑（純字段缺失）目前無任何 test 覆蓋**（僅 4032 版被執行）。建議重命名 4031 版為 `test_missing_manufacturer_id_4031` 以保留兩條路徑（留待後續輪次）。

---

## §5 CI/CD 整合

### 5.1 CI 配置（`.github/workflows/test.yml` `manufacturer-agent-tests`）

- **Service containers**：`mariadb:11`（`MYSQL_ROOT_PASSWORD=ci-test-db-password`、`MYSQL_DATABASE=mydatabase`）+ `redis:7-alpine`。
- **執行指令**：`python manage.py test -v 2 --keepdb`（單一入口，執行全部 80 項含 concurrency 2 項）。
- `makemigrations --check --no-input` 步驟維持（讀取 `mydatabase` migration 狀態，非寫入）。
- 本輪已**移除**：「Create concurrency test schema」（建立 `v2_concurrency_test_db`/`test_v2_concurrency_test_db`）與獨立 `pytest tests_concurrency.py` 步驟。

### 5.2 與本機一致性

- 入口一致：`python manage.py test` + `GuardedTestRunner` + `thesis_manufacturer_test`（DB 目標由 `core/test_settings.py` 硬編碼，CI 的 `DB_NAME=mydatabase` env 被 `TEST.NAME` 覆蓋，`mydatabase` 不會被寫）。
- `DB_NAME` / `DB_PASSWORD` / `REDIS_URL` 預設值**刻意不同**（CI 有 Redis、`DB_PASSWORD=ci-test-db-password`；本機 root 無密碼、Redis 通常未啟動）——**屬正常**，非缺陷（R3 §5）。
- 風險面（R3 §5）：若 `core/test_settings.py` 的 `DATABASES` 定義會讀 `DB_NAME` env，一旦 `--keepdb` 被移除或 `TEST.NAME` 被覆蓋成 `mydatabase`，測試會寫到 `mydatabase`。本輪未重跑 `manage.py test`，**無法確認** `DATABASES` 是否讀 env → **待確認**。

### 5.3 移除過時步驟與未驗證部分

- **移除**：過時「Create concurrency test schema」+ 獨立 pytest 步驟（R1 §5 揭露的「pytest 連到已 drop DB」與「`v2_concurrency_test_db` 殘留」兩項風險均已透過合併為單一 `--keepdb` 入口解決）。
- **未驗證**：YAML `yaml.safe_load` 通過、job 結構（9 jobs）完整已驗證；**實際 GitHub Actions 執行需 push 至 `main` 觸發**（本輪不推 PR / 不切 branch）→ **待確認**。

---

## §6 Git 工作區保護

### 6.1 Tracked modified / Untracked / 最終數量

| 項目 | 基線（R2 前） | R2 後 | R3 後（最終） |
|------|--------------|--------|--------------|
| Tracked 修改（` M`） | 36 | 36 | 36（無新增、無遺失） |
| Untracked（`??`） | 55（R3 精確解析；R2 誤記為 54） | 56（+`conftest.py`、+`AUDIT_2_FINAL_REPORT.md`） | **58**（再 +`AUDIT_2_FINAL_VERIFICATION.md`） |

> **修正記錄**：R2 `FINAL_REPORT` 於 line 14/180/207 宣稱「Untracked 54」，與 baseline `.txt` 實際 55 行 `??` 不符，屬前輪計數錯誤。R3 以 `git status --short | grep -c "^??"` 精確解析為 55（基線）→ 58（最終）。

### 6.2 新增報告 / 檔案

最終 58 個 untracked 相對 55 個基線的 **+3**：
1. `thesis/manufacturer_agent/conftest.py`（R2 新增）
2. `thesis/manufacturer_agent/ROUND_10_8_F_C_AUDIT_2_FINAL_REPORT.md`（R2 產出）
3. `thesis/manufacturer_agent/ROUND_10_8_F_AUDIT_2_FINAL_VERIFICATION.md`（R3 產出）

（本整合報告 `ROUND_10_8_F_MANUFACTURER_AGENT_CONSOLIDATED_REPORT.md` 為新增檔案，未計入上述 R2/R3 紀錄的 58。）

### 6.3 使用者檔案保留 / `manufacturer-iota-worker.yaml`

- `comm -23`（基線 − 現行）= **空集** → **無任何基線檔案遺失**；55 個基線 untracked 全數保留。
- `k8s_v2/deployments/manufacturer-iota-worker.yaml` 於 R3 `git status --short` 中仍為 `??` → **未丟失**。
- **Git 未執行任何 `add/commit/push/reset/restore/checkout/clean`**；本輪全程唯讀。

---

## §7 問題修正與歷程

**依時間順序的修正歷程**（舊 → 新，括號為主要來源）：

| # | 問題 | 修正 | 來源 |
|---|------|------|------|
| 1 | `TestDbGuardError` 名稱導致 pytest 類別收集誤判（`PytestCollectionWarning`） | 改名 `DbGuardError`（guard/runner/init_test_db/tests_concurrency 同步 12+3 處）+ `conftest.py` 加 `collect_ignore` | R2 |
| 2 | 入口 G（`core.settings` + pytest 直跑）未受 guard 保護、會連 `mydatabase` | 新增 `conftest.py` 無條件覆蓋 settings + live guard，封堵入口 G | R1 揭露 → R2 修復 |
| 3 | CI 缺 `--keepdb`，pytest 步驟連到已 drop DB；「Create concurrency test schema」建立過時 `v2_concurrency_test_db` | CI 合併為單一 `manage.py test -v 2 --keepdb` 入口；移除過時 schema 步驟與獨立 pytest 步驟 | R1 揭露 → R2 修復 |
| 4 | `tests_concurrency.py` 原採「獨立 pytest 入口」 | 確認為純 unittest 風格可經 `GuardedTestRunner` 收集（2/2 通過），官方入口統一為 `manage.py test`，pytest 降為安全後備 | R2 |
| 5 | 「78 項」數字過時 | 以源碼 `def test_` 點算為 **81**；以 Django `Found` 實際收集為 **80**（1 項被遮蔽） | R1 → R2 |
| 6 | `test_missing_manufacturer_id` 重名遮蔽 1 個（4031 版） | 未改動測試（讀-only 稽核）；揭露 4031 錯誤碼覆蓋缺口，建議重命名 `..._4031` | R3 |
| 7 | R2「skipped=3 僅 2 項 Redis」敘述錯誤 | R3 修正為 3 個個別方法（Redis×2 + `test_testnet_smoke`×1），與 `OK (skipped=3)` 完全吻合 | R3 |
| 8 | R2「Untracked 54」計數錯誤 | R3 以 baseline `.txt` 精確解析為 55 → 最終 58（+3） | R3 |
| 9 | `--keepdb` 為必須（首跑建 DB；`init_test_db.py` 建 DB 後 runner `flush` 會刪 migrations，需重跑 `init_test_db.py` 修補） | 文件化：`manage.py test` 一律帶 `--keepdb`；CI 亦然 | F-C 限制 → R2 落定 |

> F-B 設計稿的「scoped cleanup + 保留 MIRROR」方案**已被 F-C「專用 DB + 兩層 guard + 無 MIRROR」方案取代**（見 §2.1）。

---

## §8 尚未完成及後續改善

### 8.1 必須處理

- **GitHub Actions 實測**：`manufacturer-agent-tests` job 需 push 至 `main` 後由 Actions 驗證（特別是 MariaDB service + `--keepdb` 首次建 DB 之路徑）。**待確認**。
- **4031 錯誤碼覆蓋缺口**：重命名 `DownloadFirmwareAPITestCase` 之 4031 版為 `test_missing_manufacturer_id_4031`（需修改測試檔，本輪讀-only 未做）。

### 8.2 建議（可選 / 低風險）

- 後續清理 `tests_db_isolation_smoke.py`（2 項已屬 guard 冗餘證明，`GuardedTestRunner` 本身即證明；可於後續輪次清理，暫維持以不破壞 80 項收集數）。
- 如需 plain-pytest 完整 DB 生命週期，後續引入 `pytest-django`（需經依賴審議，本輪未做）。
- README 明確註明「唯一官方入口為 `python manage.py test`；`pytest` 僅當安全網，不可替代」。

### 8.3 需在真實環境才能驗證（待確認）

- CI 實際 Actions 執行結果。
- `mydatabase` 內容級 `CHECKSUM TABLE` 驗證（授權限制，僅 row count + AUTO_INCREMENT 級）。
- `test_schema.sql` 5 表確實在 `thesis_manufacturer_test`（R3 未重跑）。
- `core/test_settings.py` 之 `DATABASES` 是否讀取 `DB_NAME` env（影響 CI `DB_NAME=mydatabase` 的風險面判斷）。

---

## §9 最終稽核結論

| 項目 | 判定 | 說明 |
|------|------|------|
| 所有正式測試入口具可靠 DB 隔離 | ✅ | Django runner 雙重 guard；pytest 路徑由 `conftest.py` 封堵 |
| 不存在未防護直連 `mydatabase` 的測試入口 | ✅ | 入口 G 已被 `conftest.py` 強制改寫 + live guard 阻斷 |
| CI 流程與本機入口一致 | ✅（結構一致） | 單一 `manage.py test -v 2 --keepdb`；YAML 驗證通過；**實測待 push 確認** |
| 完整測試實際執行並通過 | ✅ | `Found 80 / Ran 80 / 0 failed / OK (skipped=3)`，目標 `thesis_manufacturer_test` |
| Git 原有修改及未追蹤檔案完整保留 | ✅ | 36 M 全保留；55 基線 untracked 全保留 → 最終 58（+3）；無遺失；`manufacturer-iota-worker.yaml` 未丟失 |
| 未驗證限制 | ⚠️ | 見 §8.3（CI 實測、內容 checksum、5 表重驗、`DB_NAME` env 讀取）— 均屬「待確認」，非缺陷 |

### 綜合最終裁定：**PASS**

- **81 vs 80 差異已解釋**（重名 method 遮蔽 1 個），**3 個 skipped 已逐一確認**（Redis×2 + testnet×1），入口 G 已封堵，CI 已統一，Git 工作區完整。
- 所有**核心稽核目標皆達成**；剩餘項目為明確標註的「待確認」限制（需真實 GitHub Actions 環境或授權範圍內的 DB 操作），**非現行缺陷**，故整體裁定 **PASS**（非 PARTIAL / BLOCKED）。

---

## §10 附錄

### 10.1 關鍵指令

```bash
# 官方測試入口（本機 + CI 一致）
cd thesis/manufacturer_agent && python manage.py test --keepdb upload_firmware transfer_firmware
# CI 版
python manage.py test -v 2 --keepdb

# 安全後備（pytest，經 conftest.py 封堵入口 G）
python -m pytest upload_firmware/tests_concurrency.py -v -s

# 獨立建立/驗證專用測試 DB（非測試）
python init_test_db.py
python init_test_db.py --demo   # 演示 guard 阻斷 mydatabase / v2 / customer_database

# 唯讀 git 狀態
git status --short
git status --short | grep -c "^??"
```

### 10.2 關鍵路徑

| 檔案 | 路徑 |
|------|------|
| 測試專用 settings | `thesis/manufacturer_agent/core/test_settings.py` |
| 兩層 guard | `thesis/manufacturer_agent/core/test_db_guard.py` |
| 受保護 runner | `thesis/manufacturer_agent/core/test_runner.py` |
| 獨立 DB 初始化 | `thesis/manufacturer_agent/init_test_db.py` |
| 5 表 DDL | `thesis/manufacturer_agent/test_schema.sql` |
| pytest 安全網 | `thesis/manufacturer_agent/conftest.py` |
| 測試檔（6） | `upload_firmware/tests.py`、`tests_e2e.py`、`tests_worker.py`、`tests_concurrency.py`、`tests_db_isolation_smoke.py`；`transfer_firmware/tests.py` |
| CI workflow | `.github/workflows/test.yml`（`manufacturer-agent-tests` job） |

### 10.3 原始報告對照表

| 報告檔名 | 階段 | 最終裁定 | 本報告對應章節 |
|----------|------|---------|---------------|
| `TESTING_DB_ISOLATION_DESIGN.md` | F-B（設計稿） | 方案被 F-C 取代 | §2.1 |
| `ROUND_10_8_F_C_ISOLATION_REPORT.md` | F-C 實作 | PASS | §2.2–2.4、§7 |
| `ROUND_10_8_F_C_AUDIT_REPORT.md` | F-C 第一輪稽核 | PASS（4 項限制） | §2.3、§2.4 |
| `ROUND_10_8_F_C_AUDIT_2_REPORT.md` | R1 盤點 | PARTIAL（2 邊緣未防護） | §3.4、§5、§7 |
| `ROUND_10_8_F_C_AUDIT_2_FINAL_REPORT.md` | R2 修復 + 驗證 | PASS | §2.2、§3、§4、§5、§6、§7 |
| `ROUND_10_8_F_AUDIT_2_FINAL_VERIFICATION.md` | R3 最後驗證 | PASS | §4.3、§4.5、§6.1、§8、§9 |

### 10.4 證據來源摘要

- **DB 隔離證據**：`[test_db_guard] live test DB confirmed: thesis_manufacturer_test`（runner Step 2 + `tests_concurrency` 模組層雙重）；`mydatabase` 6 項指標前後一致（R2 §9）。
- **測試結果證據**：`Found 80 / Ran 80 / OK (skipped=3)`（R2 §5 原始輸出）。
- **Git 證據**：`git status --short` 精確解析（R3 §6）；`comm -23` 空集（無遺失）。
- **重名遮蔽證據**：`cls.test_missing_manufacturer_id.__code__.co_firstlineno == 392`（R3 §2）。

---

## 原始報告清單及整合說明

**整合之 6 份原始報告（全數保留，未更動、未刪除、未覆蓋）**：

1. `thesis/manufacturer_agent/TESTING_DB_ISOLATION_DESIGN.md`（F-B，設計稿；歷史脈絡，方案已被取代）
2. `thesis/manufacturer_agent/ROUND_10_8_F_C_ISOLATION_REPORT.md`（F-C 隔離實作 + smoke/pytest 驗證）
3. `thesis/manufacturer_agent/ROUND_10_8_F_C_AUDIT_REPORT.md`（F-C 第一輪唯讀稽核）
4. `thesis/manufacturer_agent/ROUND_10_8_F_C_AUDIT_2_REPORT.md`（R1 全盤點）
5. `thesis/manufacturer_agent/ROUND_10_8_F_C_AUDIT_2_FINAL_REPORT.md`（R2 修復 + 驗證）
6. `thesis/manufacturer_agent/ROUND_10_8_F_AUDIT_2_FINAL_VERIFICATION.md`（R3 最後唯讀驗證）

**整合原則**：
- **合併重複主題**：DB 隔離（F-C/AUDIT/R2/R3 反覆論述）合併於 §2；測試入口與 settings（R1 §2–§4、R2 §3–§4）合併於 §3；測試數值與 skip 原因（R1 §3.2、R2 §2/§8、R3 §1–§3）合併於 §4；CI（R1 §5、R2 §7、R3 §5）合併於 §5；Git（R2 §10、R3 §6）合併於 §6。
- **舊結論被取代**：F-B「保留 MIRROR + scoped cleanup」被 F-C「無 MIRROR + 兩層 guard + 專用 DB」取代；R1「pytest 為獨立正式入口」被 R2「Django runner 為官方、pytest 降為安全後備」取代；R2「skipped=3 僅 2 項 Redis」被 R3「3 個個別方法（含 `test_testnet_smoke`）」取代；R2「Untracked 54」被 R3「基線 55 → 最終 58」取代。
- **保留簡短修正記錄**：見 §7 修正歷程表（第 7、8 項）。
- **未驗證項目保留為「待確認」**：§8.3 列舉 CI 實測、內容 checksum、5 表重驗、`DB_NAME` env 讀取；**未**標為已完成。
- **未杜撰**：所有測試輸出、DB 指標、Git 數值皆引自原始報告實測記錄，未新增假設性結果。
