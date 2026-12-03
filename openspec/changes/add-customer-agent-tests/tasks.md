# Tasks

## 0. 讀取與盤點（不寫 code）

- [ ] 0.1 完整閱讀 `thesis/customer_agent/` 全部 module（`webhook.py`、`query.py`、`db.py`、`verify.py`、`apply.py`、`telegram_notify.py`、`customer_request.py`、`config.py`、`run_customer_agent.py`），確認 4 個 endpoint、純 function、DB function 的**實際**行為
- [ ] 0.2 確認 `db.py` import 時是否真連 DB（結論：不連，連線在各 function 內）、`customer_request.py` import 時是否跑 CLI 副作用（結論：是，讀 `sys.argv` 與憑證）
- [ ] 0.3 確認現有 `requirements.txt` 有 `pytest==8.3.5`、缺 `pytest-cov`

## 1. 測試基建

- [ ] 1.1 建立 `thesis/customer_agent/tests/` 與 `thesis/customer_agent/pytest.ini`（`testpaths = tests`）
- [ ] 1.2 建立 `thesis/customer_agent/tests/conftest.py`：把 `thesis/customer_agent` 加入 `sys.path`；提供 `client`（Flask test client）、sample data fixtures
- [ ] 1.3 在 `thesis/requirements.txt` 補 `pytest-cov`；`pip install pytest-cov` 成功
- [ ] 1.4 從 `thesis/customer_agent/` 執行 `pytest` 能收集到測試（empty 也 OK，確认可跑）

## 2. TDD：webhook 純 function

- [ ] 2.1 寫 `tests/test_parse_callback.py`：`parse_callback_data("install_fw:<cid>:<ver>")` 回 `(cid, ver)`；其他格式回 `(None, None)`；確認 fail 後 import `webhook.parse_callback_data` 通過

## 3. TDD：endpoint — `/register_device`

- [ ] 3.1 寫 `tests/test_register_device.py`（先 fail）：缺 `mac_address` → 400 + `{"error":"missing mac_address"}`；正常 → 200 + `{"status":"ok"}` 且 `webhook.update_device_ip_by_mac` 被呼叫 `(mac.lower(), remote_addr)`；DB 拋 exception → 500 + `{"error":"register failed"}`
- [x] 3.2 以 `monkeypatch` patch `webhook.update_device_ip_by_mac`，執行 `pytest tests/test_register_device.py` 全數通過
- [x] 3.3 回歸：`pytest` 全綠

## 4. TDD：endpoint — `/report_update`

- [ ] 4.1 寫 `tests/test_report_update.py`（先 fail）：缺 `version` → 400；device 不存在（`get_device_by_ip` 回 None）→ 404 + `{"error":"device not found"}`；正常 → 200 + `{"status":"ok"}` 且 `mark_device_updated` 被呼叫；DB 拋 exception → 500 + `{"error":"failed"}`
- [x] 4.2 patch `webhook.get_device_by_ip`、`webhook.mark_device_updated`，執行全數通過
- [x] 4.3 回歸全綠

## 5. TDD：endpoint — `/download_firmware`

- [ ] 5.1 寫 `tests/test_download_firmware.py`（先 fail）：version 查無（`get_firmware_by_version` 回 None）→ 404 body `not found`；查到 → 200、`mimetype=application/octet-stream`、`Content-Disposition: attachment; filename=fw_<version>.bin`、body = firmware_data
- [x] 5.2 patch `webhook.get_firmware_by_version`，執行全數通過
- [x] 5.3 回歸全綠

## 6. TDD：endpoint — `/webhook`（Telegram）

- [ ] 6.1 寫 `tests/test_webhook.py`（先 fail）：無 `callback_query` → 200 + `{"ok":true}`；callback 格式錯誤 → 400 + `callback_data 格式錯誤`；找不到用戶（`get_customer_chat_info` 回 None）→ 404 + `找不到對應用戶`；正常 → `trigger_download_and_apply` 回 200 時 `send_telegram_message` 被呼叫；`trigger_download_and_apply` 回非 200 時 `handle_error` 被呼叫；exception → 500 + `webhook 發生例外錯誤`
- [x] 6.2 patch `webhook.get_customer_chat_info`、`webhook.trigger_download_and_apply`、`webhook.send_telegram_message`、`webhook.handle_error`，執行全數通過
- [x] 6.3 專門測 `trigger_download_and_apply`：patch `subprocess.run`，成功回 `(200, 文字)`、`CalledProcessError` 回 `(500, stderr)`，全程**不**真的跑 `customer_request.py`
- [x] 6.4 回歸全綠

## 7. TDD：`query.py` 純 function

- [ ] 7.1 寫 `tests/test_query_pure.py`：`vector_u8_to_hex_string([0x00,0x08,...])` 回 `"0x" + 小寫 hex`；`vector_u8_to_string([118,49])` 回 `"v1"`；非法 byte 回 `"<invalid utf-8>"`
- [x] 7.2 （Open Question 決定後）視需要測 `run_query_pipeline` 全 mock（`query.query_events` / `query.query_object_by_id` / `db.get_all_devices` / `db.firmware_exists` / `db.get_manufacturer_cert` / `verify.verify_signature` / `db.insert_firmware_metadata` / `telegram_notify.notify_customers`）：無匹配事件、驗章成功寫入並通知、驗章失敗不寫入
- [x] 7.3 回歸全綠

## 8. TDD：`db.py`（DB 全 mock）

- [x] 8.1 寫 `tests/test_db.py`：patch `db.get_db_connection` 回 fake conn/cursor；驗證 `get_device_by_ip`、`get_firmware_by_version`（fetchone 回 dict / None）、`firmware_exists`（`fetchone() is not None`）、`get_latest_firmware_version_for_device`（回 `["firmware_version"]` 或 None）、`update_device_ip_by_mac`（rowcount 0 時印 WARNING，行為以「commit 被呼叫」斷言，不綁定 print）、`mark_device_updated`（commit 被呼叫）
- [x] 8.2 回归全綠

## 9. TDD：`verify.py`（臨時憑證）

- [ ] 9.1 寫 `tests/test_verify.py`：以 `cryptography` 臨時生成 ECDSA P-256 憑證 + 私鑰；`verify_signature` 對 `metadata_signature` 正確簽章 → True；錯誤簽章 → False；不支援 algo → False
- [ ] 9.2 `verify_response_signature`：base64 簽章 + 臨時 RSA/ECDSA 憑證 → True；錯誤 → False
- [ ] 9.3 回归全綠

## 10. TDD：`telegram_notify.py`（外部隔離）

- [ ] 10.1 寫 `tests/test_telegram_notify.py`：patch `telegram_notify.requests.post`；驗證 `send_telegram_message` 的 payload（`chat_id`、`text`、有 `customer_id`+`firmware_version` 時 `reply_markup` 的 `callback_data`、`parse_mode` 只在傳入時加入）
- [ ] 10.2 `notify_customers`：patch `get_customers_by_firmware` / `get_manufacturer_name_by_id` / `send_telegram_message`；無客戶→不通知、name 找不到→fallback、NTP 轉 Asia/Taipei、每客戶 call 一次
- [ ] 10.3 回归全綠

## 11. TDD：`apply.py`（ESP32 隔離）

- [ ] 11.1 寫 `tests/test_apply.py`：`update_device` dispatch（https/serial/不支援）；`update_https` patch `apply.requests.post`（200→True、非200→False、exception→False）；`update_serial` patch `apply.serial.Serial`（含 `b"OK"`→True 否則 False、exception→False）；`deploy_to_devices` patch db + `update_device`（無裝置→False、有裝置→True 且逐個 call）
- [ ] 11.2 回归全綠

## 12. TDD：mTLS / cert 讀取（`run_customer_agent.py`）

- [ ] 12.1 寫 `tests/test_mtls_config.py`：以 `tmp_path` 生成 CA + server cert/key，patch `run_customer_agent.CUSTOMER_CERT_PATH` 等；`create_public_context()` 成功建立 ssl context；`create_mtls_context()` 成功；缺 cert 檔案 → 拋 exception。全程**不**bind port、**不** `serve_forever`
- [ ] 12.2 回归全綠

## 13. 最終驗證與報告

- [x] 13.1 `pytest` 全數通過
- [x] 13.2 `pytest --cov=. --cov-report=term-missing` 產生 coverage；分析主要 module / branch 覆蓋，標明刻意未測的外部綁定分支
- [x] 13.3 `python -m compileall .`（於 `thesis/customer_agent/`）通過
- [x] 13.4 `npx openspec validate add-customer-agent-tests --strict` 通過
- [x] 13.5 產出最終報告（SDD / TDD / Test Result / Coverage / Production Changes / Final Validation），完成後停止
