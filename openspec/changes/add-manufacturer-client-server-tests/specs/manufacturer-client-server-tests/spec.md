# Spec Delta

## Purpose

定義 Manufacturer Client Flask Server（`thesis/manufacturer_client/service.py`）測試架構的 requirement：以 characterization test 固化目前 production behavior，所有上游 mTLS function 皆以 mock / monkeypatch 隔離，使 `pytest` 可在無網路、無 mTLS 連線、無 port 佔用的環境完整執行。

## 被測 production behavior（以實際 code 為準，不改動）

以下為本 change 要**固化**的行為。測試斷言的 status code / response shape / error 訊息皆來自目前 code，不隨測試改變。這些段落屬於 spec 說明，正式 delta 見下方「ADDED Requirements」。

### `POST /internal/manufacturer/upload`（`service.py::upload_firmware_internal`）

- request 為 `multipart/form-data`。
- validation 順序（依實際 code）：
  1. 缺 `firmware_file`（或檔名為 `""`）→ HTTP 400，`{"error": "firmware_file is required"}`。
  2. 缺 `firmware_version`（或 strip 後為空）→ HTTP 400，`{"error": "firmware_version is required"}`。
  3. 缺 `device_type`（或 strip 後為空）→ HTTP 400，`{"error": "device_type is required"}`。
- 正常：`firmware_file.read()` 取得 bytes → 呼叫 `build_upload_payload(firmware_bytes, firmware_version, device_type)` → 呼叫 `upload_with_mtls(payload)` 取得 upstream response → 嘗試 `response.json()`，若 `ValueError` 則用 `response.text` → 回傳 `jsonify(response_data)` 並轉交 upstream `status_code`。
- 任何 exception（含 `build_upload_payload` / `upload_with_mtls` 拋出）→ HTTP 500，`{"error": "Manufacturer Client internal error"}`。

### `GET /internal/manufacturer/history/`（`service.py::firmware_history_internal`）

- 由 query param 取 `page`，缺省 `"1"`：`request.args.get("page", "1")`。
- 呼叫 `history_with_mtls(page)` → 嘗試 `response.json()`，若 `ValueError` 則用 `response.text` → 回傳 `jsonify(response_data)` 並轉交 upstream `status_code`。
- 任何 exception → HTTP 500，`{"error": "Manufacturer Client internal error"}`。

## 外部 dependency 隔離原則

- 測試中**禁止**真的：
  - 建立 mTLS / HTTPS 連線（`requests.post` / `requests.get` 的 `cert` / `verify`）
  - 佔用 port（`app.run`）
  - 讀取 `.pem` 憑證檔案
  - 呼叫 Manufacturer Agent
- 一律以 `monkeypatch.setattr(service, "<name>", fake)` 替換 server module 內的 function reference：
  - `service.build_upload_payload`
  - `service.upload_with_mtls`
  - `service.history_with_mtls`

## 不要測試 implementation detail

- 測試以「輸入 → 行為 → 輸出」為主；不測「某 private 變數等於 X」；不綁定 print / 行號。

## ADDED Requirements

### Requirement: POST /internal/manufacturer/upload request validation

系統 SHALL 對 `POST /internal/manufacturer/upload` 建立 validation test，依目前 production 的順序與 JSON shape 固化每個 error 分支；所有上游 function 皆以 mock 隔離，不建立真實 mTLS 連線。

#### Scenario: 缺 firmware_file

- **WHEN** POST `/internal/manufacturer/upload` 的 form 不含 `firmware_file`
- **THEN** 回應 HTTP 400 且 JSON 為 `{"error": "firmware_file is required"}`

#### Scenario: 空檔名

- **WHEN** POST 上傳 `firmware_file` 的 filename 為 `""`
- **THEN** 回應 HTTP 400 且 JSON 為 `{"error": "firmware_file is required"}`

#### Scenario: 缺 firmware_version

- **WHEN** POST 含有效 `firmware_file`，但缺 `firmware_version`
- **THEN** 回應 HTTP 400 且 JSON 為 `{"error": "firmware_version is required"}`

#### Scenario: firmware_version 為空白

- **WHEN** POST 的 `firmware_version` 為 `""` 或 `"   "`
- **THEN** 回應 HTTP 400 且 JSON 為 `{"error": "firmware_version is required"}`

#### Scenario: 缺 device_type

- **WHEN** POST 含有效 `firmware_file` 與 `firmware_version`，但缺 `device_type`
- **THEN** 回應 HTTP 400 且 JSON 為 `{"error": "device_type is required"}`

#### Scenario: device_type 為空白

- **WHEN** POST 的 `device_type` 為 `""` 或 `"   "`
- **THEN** 回應 HTTP 400 且 JSON 為 `{"error": "device_type is required"}`

### Requirement: POST /internal/manufacturer/upload 正常上傳流程

系統 SHALL 對 `POST /internal/manufacturer/upload` 的正常上傳 flow 建立 test，以 mock 替換 `service.build_upload_payload` 與 `service.upload_with_mtls`，驗證參數傳遞與 response 轉交；測試中**不**真的呼叫 Manufacturer Agent、**不**建立 mTLS 連線。

#### Scenario: 參數傳遞正確

- **WHEN** POST 上傳有效 `firmware_file`（bytes = `b"..."`）、`firmware_version`、`device_type`
- **THEN** `build_upload_payload` 被呼叫且參數為 `(firmware_bytes, firmware_version, device_type)`；其回傳值 `payload` 被傳給 `upload_with_mtls(payload)`

#### Scenario: upstream response JSON 轉交

- **WHEN** mock 的 `upload_with_mtls` 回一個 `status_code` 為某值、`json()` 回 dict 的 fake response
- **THEN** Flask response 的 JSON 等於該 dict，且 status code 等於 upstream `status_code`

#### Scenario: upstream `.json()` 拋 ValueError 時用 `.text`

- **WHEN** mock 的 `upload_with_mtls` 回一個 `json()` 會拋 `ValueError`、`text` 為某 string 的 fake response
- **THEN** Flask response 的 JSON 為 `{"text": <upstream text 的值>}`（因程式碼 `jsonify(response_data)` 將 string 變成 dict 的 value），status code 等於 upstream `status_code`

### Requirement: POST /internal/manufacturer/upload exception handling

系統 SHALL 對 `POST /internal/manufacturer/upload` 的 exception 分支建立 test，以 mock 讓 `build_upload_payload` 或 `upload_with_mtls` 拋出 exception，驗證 500 回應。

#### Scenario: build_upload_payload 拋 exception

- **WHEN** mock 的 `build_upload_payload` 拋出 exception
- **THEN** 回應 HTTP 500 且 JSON 為 `{"error": "Manufacturer Client internal error"}`

#### Scenario: upload_with_mtls 拋 exception

- **WHEN** mock 的 `upload_with_mtls` 拋出 exception
- **THEN** 回應 HTTP 500 且 JSON 為 `{"error": "Manufacturer Client internal error"}`

### Requirement: GET /internal/manufacturer/history/ 正常流程

系統 SHALL 對 `GET /internal/manufacturer/history/` 建立 test，以 mock `service.history_with_mtls` 驗證 page 參數傳遞與 response 轉交；測試中**不**真的連線 Manufacturer Agent、**不**建立 mTLS 連線。

#### Scenario: 缺省 page 為 "1"

- **WHEN** GET `/internal/manufacturer/history/` 無 query param
- **THEN** `history_with_mtls` 被呼叫且參數為 `"1"`

#### Scenario: 顯式 page 傳遞

- **WHEN** GET `/internal/manufacturer/history/?page=2`
- **THEN** `history_with_mtls` 被呼叫且參數為 `"2"`

#### Scenario: 其他 page 值直接轉交

- **WHEN** GET `/internal/manufacturer/history/?page=<任意字串>`
- **THEN** `history_with_mtls` 被呼叫且參數等於該字串（server 不解析、不驗證 page）

#### Scenario: upstream response JSON 轉交

- **WHEN** mock 的 `history_with_mtls` 回一個 `json()` 回 dict、`status_code` 為某值的 fake response
- **THEN** Flask response 的 JSON 等於該 dict，且 status code 等於 upstream `status_code`

#### Scenario: upstream `.json()` 拋 ValueError 時用 `.text`

- **WHEN** mock 的 `history_with_mtls` 回一個 `json()` 拋 `ValueError`、`text` 為某 string 的 fake response
- **THEN** Flask response 的 JSON 為 `{"text": <upstream text>}`，status code 等於 upstream `status_code`

### Requirement: GET /internal/manufacturer/history/ exception handling

系統 SHALL 對 `GET /internal/manufacturer/history/` 的 exception 分支建立 test，以 mock 讓 `history_with_mtls` 拋出 exception，驗證 500 回應。

#### Scenario: history_with_mtls 拋 exception

- **WHEN** mock 的 `history_with_mtls` 拋出 exception
- **THEN** 回應 HTTP 500 且 JSON 為 `{"error": "Manufacturer Client internal error"}`

### Requirement: 外部 dependency 隔離原則

系統 SHALL 確保所有測試**不**建立真實 mTLS / HTTPS 連線、**不**佔用 port、**不**讀取 `.pem` 憑證檔案、**不**呼叫 Manufacturer Agent；一律以 `monkeypatch.setattr(service, "<name>", fake)` 替換 server module 內的 function reference。

#### Scenario: 測試全程無外部連線

- **WHEN** 執行 `pytest`（位於 `thesis/manufacturer_client/`）
- **THEN** 所有測試**不**建立真實 mTLS 連線、**不**佔用 port、**不**讀取 `.pem` 檔案、**不**呼叫 Manufacturer Agent；所有 test **passed**

### Requirement: 不測試 implementation detail 與 `app.run`

系統 SHALL 不為 `app.run()` 的真實 server startup（port bind / serve_forever）建立 test；`service.py` 尾端 `if __name__ == "__main__"` 區塊在 `import service` 時不會執行，不進入測試。

#### Scenario: app.run 不測

- **WHEN** 執行 `pytest`
- **THEN** 沒有任何 test 呼叫 `app.run()`，沒有 port 佔用
