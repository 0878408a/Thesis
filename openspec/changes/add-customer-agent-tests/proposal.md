# Proposal

## Why

Customer Agent Backend（`thesis/customer_agent/`，Flask + PyMySQL）目前**沒有任何自動化測試**，只有手動、需連線真實 MariaDB / IOTA / ESP32 / Telegram 的 `test.py` 與 `if __name__ == "__main__"` 手動腳本。這帶來三個風險：

- **回歸風險**：任何对 `webhook.py`、`query.py`、`db.py`、`verify.py`、`apply.py` 的改動都無法在不連接外部服務的情況下驗證，改動後只能靠人工 curl 與真實裝置確認，成本高且慢。
- **外部耦合**：`db.py` 每次呼叫都開一條真實 `pymysql` 連線；`query.py` 直連 IOTA Testnet；`telegram_notify.py` 真發 Telegram；`apply.py` 用 `serial` / `requests` 觸發 ESP32。這些外部 dependency 讓 production code 無法被隔离测试。
- **未記錄的行為**：4 個 Flask endpoint（`/register_device`、`/report_update`、`/download_firmware`、`/webhook`）的 status code 與 response shape 散落在 code 中，沒有任何測試把它們**固化為 characterization test**，未來不小心改了行為也不會被發現。

此 change 以 **SDD + TDD** 方式，為 Customer Agent Backend 建立一整套**不依賴任何真實外部服務**的測試：純 function unit tests、Flask test-client API tests、DB 層 mock tests、與外部服務（IOTA / Telegram / ESP32 / serial）的隔离 mock。

## What Changes

- 新增 `thesis/customer_agent/tests/` 測試目錄，含 `conftest.py` 與依端點 / 依 module 拆分的測試檔。
- 新增 `thesis/customer_agent/pytest.ini`（或等價設定）讓 `pytest` 可從 `thesis/customer_agent/` 直接執行、且正確 `sys.path` 載入被測 module。
- 在 `thesis/requirements.txt` 補上 `pytest-cov`（`pytest` 已存在 `8.3.5`）。
- 所有測試以 `unittest.mock` / `monkeypatch` 隔離以下 dependency，**絕不**在測試中真的連線：
  - MariaDB（mock `db` module 的每個 function）
  - IOTA Testnet（mock `requests.post` / `requests.get`）
  - Telegram（mock `telegram_notify.send_telegram_message`）
  - ESP32 OTA（mock `requests`、`serial`）
  - 簽章驗證（使用**臨時生成**的 ECDSA / RSA 憑證與簽章，不讀取正式 .pem）
- 採用 **characterization test** 原則：測試「目前 production code 的實際行為」（status code、JSON shape、error message），**不改動**任何 API response、status code、DB schema 或 business logic。
- 只有當 production code 存在「無法合理測試」的結構問題時，才做**最小幅度** refactor，且須先說明原因與影響。

## Capabilities

### New Capabilities

- `customer-agent-tests`: Customer Agent Backend 的 unit / API / DB / 外部依賴 mock 測試架構與 characterization 測試集。

### Modified Capabilities

- 無。本 change 不修改任何現有 spec（`customer-frontend` 不受影響）。

## Impact

- 影響範圍：`thesis/customer_agent/`（新增 `tests/` 目錄與測試設定檔；可能最小幅度 refactor production code；`requirements.txt` 補 `pytest-cov`）。
- 不影響：任何 API endpoint 的 response / status code、DB schema、mTLS 憑證、IOTA 架構、Nginx、`customer_agent_db/*.sql`、Customer Frontend、Manufacturer Frontend、Manufacturer Agent、`query.py` 的 IOTA 查詢邏輯、`verify.py` 驗章邏輯、ESP32 firmware。
- 測試在**無網路、無 DB、無裝置**環境即可完整執行並全數通過。
