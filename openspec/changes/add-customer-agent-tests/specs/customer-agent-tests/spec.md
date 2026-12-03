# Spec Delta

## Purpose

定義 Customer Agent Backend（`thesis/customer_agent/`）測試架構的 requirement：以 characterization test 固化目前 production behavior，所有外部 dependency（MariaDB / IOTA / Telegram / ESP32 / serial）皆以 mock / monkeypatch 隔离，使 `pytest` 可在無網路、無 DB、無裝置的環境完整執行。

## 被測 production behavior（以實際 code 為準，不改動）

以下為本 change 要**固化**的行為。測試斷言的 status code / response shape / error 訊息皆來自目前 code，不隨測試改變。這些段落屬於 spec 說明，正式 delta 見下方「ADDED Requirements」。

### `/register_device`（POST，`webhook.py::register_device`）

- 必要欄位：body JSON 中的 `mac_address`。
- 缺 `mac_address` → HTTP 400，`{"error": "missing mac_address"}`。
- 正常（有 `mac_address`）→ 呼叫 `db.update_device_ip_by_mac(mac.lower(), request.remote_addr)` → HTTP 200，`{"status": "ok"}`。
- 任何 exception（含 DB 失敗）→ HTTP 500，`{"error": "register failed"}`。

### `/report_update`（POST，`webhook.py::report_update`）

- 必要欄位：body JSON 中的 `version`。
- 缺 `version` → HTTP 400，`{"error": "missing version"}`。
- 由 `request.remote_addr` 查 `db.get_device_by_ip()`：找不到 device → HTTP 404，`{"error": "device not found"}`；找到 → 呼叫 `db.mark_device_updated(customer_id, manufacturer_id, device_type, version)` → HTTP 200，`{"status": "ok"}`。
- 任何 exception → HTTP 500，`{"error": "failed"}`。

### `/download_firmware`（GET，`webhook.py::download_firmware`）

- query param `version` → 呼叫 `db.get_firmware_by_version(version)`。
- 查無 → HTTP 404，body 為 `"not found"`（純文字，非 JSON）。
- 查到 → HTTP 200，`Response(fw["firmware_data"], mimetype="application/octet-stream")`，header `Content-Disposition: attachment; filename=fw_{version}.bin`。

### `/webhook`（POST，`webhook.py::telegram_webhook`）

- body 為 Telegram update JSON。
- 若含 `callback_query`：以 `parse_callback_data(callback_query["data"])` 解析 `install_fw:<customer_id>:<firmware_version>`；解析失敗 → HTTP 400，`{"ok": false, "error": "callback_data 格式錯誤"}`；成功 → 由 `customer_id` 查 `db.get_customer_chat_info()`：找不到 → HTTP 404，`{"ok": false, "error": "找不到對應用戶"}`；找到 → 呼叫 `trigger_download_and_apply`，200 時通知、非 200 時 `handle_error`、exception → HTTP 500，`{"ok": false, "error": "webhook 發生例外錯誤"}`。
- 若 `update` 無 `callback_query` → 直接 HTTP 200，`{"ok": true}`。

### `webhook.py::parse_callback_data`（純 function）

- `install_fw:<cid>:<ver>` → `(cid, ver)`；其他（無前綴、欄位數不对）→ `(None, None)`。

### `query.py` 純 function

- `vector_u8_to_hex_string([...])` → `"0x" + 每 byte 兩碼小寫 hex`。
- `vector_u8_to_string([...])` → bytes UTF-8 解碼；失敗回傳 `"<invalid utf-8>"`。

### `db.py`（DB 全 mock）

- 每個 function 皆透過 `get_db_connection()` 開 `pymysql` 連線。測試不真連 DB：mock `db.get_db_connection` 回 fake conn/cursor。

### `verify.py`（簽章驗證，不讀正式憑證）

- `verify_signature(...)`：臨時生成 ECDSA/RSA 憑證 + 對應簽章 → True；不支援 algo 或簽章錯誤 → False。
- `verify_response_signature(...)`：base64 簽章 + 臨時憑證 → 正確 True、錯誤 False。

### `telegram_notify.py`（外部 service 隔離）

- `send_telegram_message(...)`：mock `requests.post`，驗證 payload（`chat_id`、`text`、`reply_markup` inline keyboard `callback_data = install_fw:<cid>:<ver>`、`parse_mode` 只在傳入時加入）。
- `notify_customers(metadata)`：mock `get_customers_by_firmware` / `get_manufacturer_name_by_id` / `send_telegram_message`，驗證無客戶不通知、name 找不到 fallback、NTP 轉 Asia/Taipei、逐客戶 call。

### `apply.py`（ESP32 部署，外部 service 隔離）

- `update_device` dispatch；`update_https` mock `requests.post`；`update_serial` mock `serial.Serial`；`deploy_to_devices` mock db + `update_device`。

### mTLS / cert 讀取（`run_customer_agent.py`）

- `create_public_context()` / `create_mtls_context()`：以臨時生成 cert/key/CA 驗證「正確被載入」與「缺失時 exception」；不建立真實 TLS 連線、不 bind port。

## 外部 dependency 隔離原則

- 測試中**禁止**真的連線 MariaDB、IOTA Testnet、Telegram、ESP32、serial、真實 HTTPS endpoint、正式 mTLS cert 連線。
- 一律以 `monkeypatch.setattr` / `mock.patch` / fake object 隔離。
- 簽章相關用臨時生成的憑證 / 私鑰（記憶體生成，不讀 `.pem`）。

## 不要測試 implementation detail

- 測試以「輸入 → 行為 → 輸出」為主；不測「某 private 變數等於 X」；不綁定 print / 變數命名 / 行號。

## ADDED Requirements

### Requirement: Flask endpoint characterization tests

系統 SHALL 以 Flask test client 對 4 個 endpoint 建立 characterization test，斷言與目前 production 完全一致的 status code 與 response shape，且所有被測 route 呼叫的 DB function 皆以 mock 隔離，測試中不連接真實 MariaDB。

#### Scenario: /register_device 正常與缺欄位

- **WHEN** POST `/register_device` 的 body 缺 `mac_address`
- **THEN** 回應 HTTP 400 且 JSON 為 `{"error": "missing mac_address"}`
- **WHEN** POST `/register_device` 的 body 有 `mac_address`
- **THEN** 回應 HTTP 200 且 JSON 為 `{"status": "ok"}`，且 `update_device_ip_by_mac` 以 `(mac 小寫, remote_addr)` 被呼叫

#### Scenario: /report_update 三種結果

- **WHEN** POST `/report_update` 缺 `version`
- **THEN** 回應 HTTP 400 且 JSON 為 `{"error": "missing version"}`
- **WHEN** 依 `remote_addr` 查 `get_device_by_ip` 回 None
- **THEN** 回應 HTTP 404 且 JSON 為 `{"error": "device not found"}`
- **WHEN** 查到 device
- **THEN** 回應 HTTP 200 且 `{"status": "ok"}`，且 `mark_device_updated` 被呼叫

#### Scenario: /download_firmware 查到與查無

- **WHEN** GET `/download_firmware?version=x` 且 `get_firmware_by_version("x")` 回 None
- **THEN** 回應 HTTP 404 且 body 為 `not found`
- **WHEN** `get_firmware_by_version` 回含 `firmware_data` 的 dict
- **THEN** 回應 HTTP 200、`Content-Type` 為 `application/octet-stream`、`Content-Disposition` 為 `attachment; filename=fw_x.bin`、body 等於 firmware_data

#### Scenario: /webhook callback 各分支

- **WHEN** POST `/webhook` 的 update 無 `callback_query`
- **THEN** 回應 HTTP 200 且 `{"ok": true}`
- **WHEN** `callback_query.data` 格式錯誤
- **THEN** 回應 HTTP 400 且 `{"ok": false, "error": "callback_data 格式錯誤"}`
- **WHEN** 解析成功但 `get_customer_chat_info` 回 None
- **THEN** 回應 HTTP 404 且 `{"ok": false, "error": "找不到對應用戶"}`
- **WHEN** 正常觸發且 `trigger_download_and_apply` 回 200
- **THEN** `send_telegram_message` 被呼叫且回應 HTTP 200 `{"ok": true}`

### Requirement: webhook pure function and subprocess isolation

系統 SHALL 對 `webhook.parse_callback_data` 建立純 function test，並對 `webhook.trigger_download_and_apply` 以 mock `subprocess.run` 測試，絕不真的執行 `customer_request.py` 或 `apply.py`。

#### Scenario: parse_callback_data 有效與無效

- **WHEN** 輸入 `"install_fw:cid:ver"`
- **THEN** 回傳 `("cid", "ver")`
- **WHEN** 輸入非 `install_fw:` 前綴或欄位數不对
- **THEN** 回傳 `(None, None)`

#### Scenario: trigger_download_and_apply subprocess mock

- **WHEN** `subprocess.run` 回傳 exit 0 且有 stdout
- **THEN** 回傳 `(200, stdout 文字)` 且 `apply.py` 的第二次 `subprocess.run` 也被執行
- **WHEN** `subprocess.run` 拋 `CalledProcessError`
- **THEN** 回傳 `(500, stderr 或預設訊息)`

### Requirement: query module pure functions

系統 SHALL 對 `query.vector_u8_to_hex_string` 與 `query.vector_u8_to_string` 建立純 function test，不需任何外部連線。

#### Scenario: vector_u8_to_hex_string 編碼

- **WHEN** 輸入 `[0x00, 0x08, 0xab]`
- **THEN** 回傳 `"0x0008ab"`

#### Scenario: vector_u8_to_string UTF-8 解碼與失敗

- **WHEN** 輸入 `[118, 49, 46, 49]`
- **THEN** 回傳 `"v1.1"`
- **WHEN** 輸入無法解碼為 UTF-8 的 byte 序列
- **THEN** 回傳 `"<invalid utf-8>"`

### Requirement: database layer mock tests

系統 SHALL 對 `db` 的各 function 建立 test，以 patch `db.get_db_connection` 回 fake connection / cursor 的方式驗證回傳 shape，測試中不連接真實 MariaDB。

#### Scenario: fetchone-based functions 回傳 shape

- **WHEN** `get_device_by_ip` 的 cursor `fetchone()` 回 dict
- **THEN** function 回該 dict
- **WHEN** cursor `fetchone()` 回 None
- **THEN** function 回 None

#### Scenario: firmware_exists 回 bool

- **WHEN** cursor `fetchone()` 回非 None
- **THEN** `firmware_exists` 回 `True`
- **WHEN** cursor `fetchone()` 回 None
- **THEN** `firmware_exists` 回 `False`

#### Scenario: get_latest_firmware_version_for_device

- **WHEN** `fetchone()` 回含 `firmware_version` 的 dict
- **THEN** function 回該 `firmware_version`
- **WHEN** `fetchone()` 回 None
- **THEN** function 回 None

### Requirement: signature verification tests with ephemeral certs

系統 SHALL 對 `verify.verify_signature` 與 `verify.verify_response_signature` 建立 test，以 `cryptography` 在記憶體中臨時生成憑證與簽章，不讀取正式 `.pem` 檔案。

#### Scenario: verify_signature 正確簽章

- **WHEN** 以臨時 ECDSA P-256 憑證對依 raw_data 規則組合的 metadata 簽章
- **THEN** `verify_signature(..., "metadata_signature", sig)` 回 `True`

#### Scenario: verify_signature 錯誤或不支援

- **WHEN** 簽章字串不正確或 `metadata_signature_algorithm` 不在支援清單
- **THEN** `verify_signature` 回 `False`（吞 exception，不拋出）

#### Scenario: verify_response_signature base64 驗章

- **WHEN** 以 base64 編碼的正確簽章與臨時憑證驗證 `raw_payload`
- **THEN** 回 `True`；簽章錯誤時回 `False`

### Requirement: telegram notify isolation

系統 SHALL 對 `telegram_notify.send_telegram_message` 與 `telegram_notify.notify_customers` 建立 test，以 mock `requests.post` 與 DB / 通知 function 隔離外部 Telegram 服務。

#### Scenario: send_telegram_message payload 組裝

- **WHEN** 呼叫 `send_telegram_message(bot_token, chat_id, msg, customer_id, firmware_version, parse_mode)`
- **THEN** `requests.post` 的 payload 含 `chat_id`、`text`、`reply_markup` 中 `callback_data == install_fw:<customer_id>:<firmware_version>`，且 `parse_mode` 被加入
- **WHEN** 不傳 `customer_id` / `firmware_version`
- **THEN** payload 不含 `reply_markup`

#### Scenario: notify_customers 客戶通知

- **WHEN** `get_customers_by_firmware` 回多筆客戶
- **THEN** 對每筆客戶呼叫一次 `send_telegram_message`，訊息含 NTP `release_date` 轉 Asia/Taipei 的時間
- **WHEN** `get_customers_by_firmware` 回空
- **THEN** 不呼叫 `send_telegram_message`
- **WHEN** `get_manufacturer_name_by_id` 回 None
- **THEN** 訊息中製造商 fallback 為 `(未知製造商 <manufacturer_id>)`

### Requirement: apply / ESP32 deployment isolation

系統 SHALL 對 `apply.update_device` / `update_https` / `update_serial` / `deploy_to_devices` 建立 test，以 mock `requests.post`、`serial.Serial` 與 DB function 隔離 ESP32 與網路。

#### Scenario: update_device dispatch

- **WHEN** `method == "https"`
- **THEN** 呼叫 `update_https`
- **WHEN** `method == "serial"`
- **THEN** 呼叫 `update_serial`
- **WHEN** 其他 method
- **THEN** 回 `False`

#### Scenario: update_https 依 status code 回傳

- **WHEN** mock 的 `requests.post` 回 status 200
- **THEN** `update_https` 回 `True`
- **WHEN** 回非 200 或拋 exception
- **THEN** `update_https` 回 `False`

#### Scenario: deploy_to_devices 裝置部署

- **WHEN** `get_devices_by_customer_and_version` 回空
- **THEN** `deploy_to_devices` 回 `False`
- **WHEN** 回多筆裝置
- **THEN** 對每筆裝置呼叫一次 `update_device` 且 function 回 `True`

### Requirement: mTLS context config tests without real connection

系統 SHALL 對 `run_customer_agent.create_public_context` 與 `create_mtls_context` 建立 test，以 `tmp_path` 生成臨時 CA / server cert / key 並 patch config path，驗證 context 成功建立與憑證缺失時拋 exception；測試全程不 bind port、不建立真實 TLS 連線、不執行 `serve_forever`。

#### Scenario: create_public_context 成功與失敗

- **WHEN** 提供有效的 server cert / key 檔案
- **THEN** `create_public_context()` 回傳 ssl context 且無例外
- **WHEN** cert 檔案不存在
- **THEN** `create_public_context()` 拋出 exception

#### Scenario: create_mtls_context 成功與失敗

- **WHEN** 提供 server cert / key、CA 與 manufacturer cert 全部存在
- **THEN** `create_mtls_context()` 回傳 `verify_mode == CERT_REQUIRED` 的 ssl context
- **WHEN** 任一憑證檔案缺失
- **THEN** 拋出 exception
