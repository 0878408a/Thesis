# Proposal

## Why

Manufacturer Client Flask Server（`thesis/manufacturer_client/service.py`）是一個輕量 internal proxy，提供兩個 endpoint（`POST /internal/manufacturer/upload` 與 `GET /internal/manufacturer/history/`）給 Manufacturer Frontend 使用，轉接至 Manufacturer Client（mTLS）的 `build_upload_payload` / `upload_with_mtls` / `history_with_mtls`。目前**沒有任何自動化測試**，三個上游 function 直接綁定到 `manufacturer_client.py` 內的 mTLS 憑證、`requests.post` / `requests.get`，使得任何改動都只能靠真實 HTTPS / mTLS 連線驗證，成本高且無法 regression。

本 change 以 **SDD + TDD** 方式，為 Manufacturer Client Flask Server 建立一整套**不依賴任何真實外部服務**的測試：request validation、upstream function 參數傳遞、upstream response JSON / text 處理、HTTP status 轉交、exception handling。

## What Changes

- 新增 `thesis/manufacturer_client/tests/` 測試目錄，含 `conftest.py` 與 `test_server.py`。
- 新增 `thesis/manufacturer_client/pytest.ini`，讓 `pytest` 可從該目錄直接執行、且正確 `sys.path` 載入 `service` 與 `manufacturer_client` module。
- 在 `thesis/requirements.txt` 補上必要測試 dependency（若 `pytest` / `pytest-cov` 尚未列入，才補；已有則不動）。
- 所有測試以 `monkeypatch.setattr` 在 **server module 內的名稱**上 mock `build_upload_payload`、`upload_with_mtls`、`history_with_mtls`，**絕不**真的建立 mTLS 連線、不呼叫 Manufacturer Agent、不佔用 port。
- 採用 **characterization test** 原則：固化目前 production 的 status code / response JSON shape / error message；**不改動**任何 API endpoint、response contract、request validation 順序、production code。

## Capabilities

### New Capabilities

- `manufacturer-client-server-tests`：Manufacturer Client Flask Server 的 unit / API tests，以 mock / monkeypatch 隔離上游 mTLS function 與 Manufacturer Agent。

### Modified Capabilities

- 無。本 change 不修改任何現有 spec。

## Impact

- 影響範圍：`thesis/manufacturer_client/`（新增 `tests/` 與 `pytest.ini`；可能補 `thesis/requirements.txt` 的 `pytest-cov`）。
- 不影響：Manufacturer Agent、Manufacturer Frontend、Customer Agent、Customer Frontend、Nginx、Docker、MariaDB schema、IOTA 架構、mTLS / certificate 架構、ESP32 firmware、任何 endpoint 的 response / status code、request contract、production code。
- 測試在**無網路、無 mTLS 連線、無 port 佔用**的環境即可完整執行並全數通過。
