# Design

## Context

- `thesis/customer_agent/` 是純 Python module 群（無 package），`webhook.py`、`query.py`、`apply.py`、`customer_request.py`、`telegram_notify.py`、`db.py`、`verify.py` 都以 top-level module 互相 `import`（非相對 import）。
- 執行時以 `python run_customer_agent.py` 啟動，程式以 `sys.path` 找到同目錄的 module。因此測試必須讓 `thesis/customer_agent/` 在 `sys.path` 上，才能 `import webhook`、`import db`、`import verify` 等。
- `db.py` 在 module import 時**不**開 DB（`load_dotenv()` + 定義 `DB_CONFIG` 只是讀環境變數；真正連線發生在每個 function 呼叫 `get_db_connection()` 時）。故 import `db` 是安全的，只要測試時不真連 DB。
- `customer_request.py` 在 **module import 時**就做 `if len(sys.argv) >= 3:` 讀 `sys.argv` 並 `load_pem_private_key(CUSTOMER_KEY_PATH)`、以及呼叫 `get_firmware_metadata_by_customer_id`。它**不是**被 `webhook.py` import 的 function，而是被 `webhook.trigger_download_and_apply` 以 `subprocess` 執行。因此測試**不應**直接 `import customer_request`（會跑 CLI 邏輯並讀憑證），而應以 subprocess 回傳結果的 mock 方式測試 `trigger_download_and_apply`。
- `apply.py` 在 import 時是安全的（無 CLI 副作用於 import，`sys.exit` 只在 `__main__`）。但 `deploy_to_devices` 依賴 `db` 與 `requests` / `serial`，需 mock。

## Goals / Non-Goals

**Goals:**
- 建立 `tests/` 與 `conftest.py`，讓 `pytest` 從 `thesis/customer_agent/` 即可執行、正確載入被測 module。
- 以 characterization test 固化 4 個 endpoint 與所有可獨立測試的純 function 的**現有**行為。
- 所有外部 dependency（MariaDB / IOTA / Telegram / ESP32 / serial / mTLS 連線）全 mock。
- 可產生 coverage 報告（`pytest --cov`）。

**Non-Goals:**
- 不改 production API / status code / DB schema。
- 不建 isolated 真實 test database（第一優先是 unit test，不讓測試變 integration test）。
- 不測會真的 `serve_forever` / bind port 的 server 主循環、不測 mDNS 廣播。
- 不為 100% coverage 寫無價值測試。

## Decisions

### 1. 目錄與 import 策略

```
thesis/customer_agent/
  webhook.py  db.py  query.py  verify.py  apply.py
  telegram_notify.py  customer_request.py  config.py  ...
  tests/
    __init__.py            # 讓 tests 成為 package（可選，主要靠 rootdir + conftest）
    conftest.py            # 設定 sys.path + 共用 fixtures
    test_parse_callback.py # webhook 純 function
    test_register_device.py
    test_report_update.py
    test_download_firmware.py
    test_webhook.py
    test_query_pure.py     # vector_u8_to_hex_string / vector_u8_to_string
    test_db.py             # db layer（mock connection）
    test_verify.py         # 簽章驗證（臨時憑證）
    test_telegram_notify.py
    test_apply.py
    test_mtls_config.py    # create_public_context / create_mtls_context（tmp cert）
```

- `conftest.py` 首行把 `thesis/customer_agent` 加進 `sys.path`（以 `Path(__file__).resolve().parent.parent` 取得），讓 `import webhook`、`import db` 等成功。
- 不建 `__init__.py` 於 `customer_agent` 根（維持現有非 package 結構），避免動到 production layout。

### 2. Flask test client

- `conftest` 提供 `client` fixture：`from webhook import app; yield app.test_client()`。
- 每個 request 前，依 scenario `monkeypatch` 被測 route 會呼叫的 `db` function（`webhook.update_device_ip_by_mac` 等，因為 `webhook` 是以 `from db import ...` 具名 import，所以要 patch `webhook.<name>`，不是 `db.<name>`）。

### 3. DB mock 策略

- 對 `test_db.py`：patch `db.get_db_connection` 回傳 fake `conn`/`cursor`（`contextlib` 相容），用 `cursor.execute` / `fetchone` / `rowcount` 的預期值驗證各 function 的回傳 shape。
- 對 endpoint 測試：直接 patch 具名 import 進 `webhook` 的 function（`webhook.get_firmware_by_version`、`webhook.get_device_by_ip`、`webhook.mark_device_updated`、`webhook.update_device_ip_by_mac`、`webhook.get_customer_chat_info`），讓 endpoint 測試完全不受 DB 影響。

### 4. 外部服務隔離

- `telegram_notify`：patch `telegram_notify.requests.post`（驗證 payload / status）。`notify_customers` 再 patch `telegram_notify.get_customers_by_firmware`、`get_manufacturer_name_by_id`、`send_telegram_message`。
- `apply`：patch `apply.requests.post`、`apply.serial.Serial`、`apply.get_devices_by_customer_and_version`、`apply.update_device`、`apply.mark_device_updated`。
- `query` 純 function：不依賴外部，直接測；`run_query_pipeline` 因依賴 IOTA + db + telegram，可選測（mock `query.query_events` / `query.query_object_by_id` / `db` / `verify` / `telegram_notify`），非必填。
- mTLS cert：用 `tmp_path` 以 `cryptography` 生成 CA / server / client 暫存憑證寫成 `.pem`，patch `run_customer_agent` 用到的 config path，驗證 context 建立成功與缺失時 exception。

### 5. 簽章驗證測試

- 用 `cryptography` 臨時生成 ECDSA P-256（與 config 預設 `USE_ECDSA=True` 對齊）與 RSA 各一組。
- 組出 `metadata_json`（`firmware_size`、`release_date`、`manufacturer_id`、`device_type`、`firmware_version`、`metadata_signature_algorithm`），依 `verify_signature` 的 raw_data 規則簽章 → 驗證 True；用錯誤簽章 / 不支援 algo → False。
- `verify_response_signature` 用 base64 簽章 + 臨時 cert。

### 6. pytest 設定

- `pytest.ini`（於 `thesis/customer_agent/`）：
  ```
  [pytest]
  testpaths = tests
  ```
- 從 `thesis/customer_agent/` 執行 `pytest`；coverage 用 `pytest-cov`（需補進 `requirements.txt`）。

### 7. Refactor 原則（最小幅度）

- 首選**不改 production**。多數 function 已可 mock 測試。
- 若發現某 function 因「把邏輯直接寫在 module import 時 / 綁定 `sys.argv`」而無法測試（例如 `customer_request.py`），**不**強拆它；改以 subprocess mock 策略測試其上游 `trigger_download_and_apply`。
- 若 endpoint 因 `from db import X` 具名 import 導致 patch 目標是 `webhook.X`，這是 pytest 正常用法，**不需**改 production 成 `import db` 形式。

## Risks / Mitigations

- `db.py` 若環境缺 `DB_USER` 等變數，import 仍安全（`os.getenv` 回 None）；但真正 `pymysql.connect` 會失敗 → 所有會觸發 `get_db_connection` 的 path 都用 mock，不真連。
- `customer_request.py` import 時讀 `sys.argv` → 不 import 它，只透過 `subprocess` mock 測 `trigger_download_and_apply`。
- 憑證讀取 → 一律用臨時生成憑證，不讀正式 `.pem`。

## Open Questions

- 是否要把 `run_query_pipeline` 完整 pipeline 測入範圍（需同時 mock IOTA + db + verify + telegram）。**建議：加入**，因為它是「新 firmware 偵測與寫入」的核心 business logic，可用全 mock 隔離。若 mock 層數過高導致維護成本大，可只測其純 helper（`vector_u8_to_*`）並把 pipeline 標記為非目標。
