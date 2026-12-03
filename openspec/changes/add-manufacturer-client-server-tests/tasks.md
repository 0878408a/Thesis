# Tasks

## 0. 讀取與盤點（不寫 code）

- [ ] 0.1 完整閱讀 `thesis/manufacturer_client/service.py`，確認 2 個 endpoint 的實際行為、validation 順序、upstream function 呼叫方式
- [ ] 0.2 閱讀 `thesis/manufacturer_client/manufacturer_client.py`，確認 `build_upload_payload` / `upload_with_mtls` / `history_with_mtls` 的 import 時副作用（結論：import 時不連線、不讀 .pem；route 內的呼叫才觸發 mTLS）
- [ ] 0.3 確認 `thesis/requirements.txt` 是否含 `pytest` / `pytest-cov`；缺什麼才補什麼
- [ ] 0.4 確認既有測試慣例（`thesis/customer_agent/tests/` + `pytest.ini`），沿用其結構

## 1. 測試基建

- [ ] 1.1 建立 `thesis/manufacturer_client/pytest.ini`（`testpaths = tests`）
- [ ] 1.2 建立 `thesis/manufacturer_client/tests/conftest.py`：將 `thesis/manufacturer_client` 加入 `sys.path`；提供 `client` fixture（`service.app.test_client()`）、fake upstream response fixture
- [ ] 1.3 從 `thesis/manufacturer_client/` 執行 `pytest` 能收集到測試（empty 也 OK，確认可跑）

## 2. TDD：POST `/internal/manufacturer/upload` — Request validation

- [ ] 2.1 寫 `tests/test_server.py` 的 upload validation test（先 fail）：缺 `firmware_file` → 400 `{"error":"firmware_file is required"}`；空檔名 → 400 同；缺 `firmware_version` → 400 `{"error":"firmware_version is required"}`；空白 `firmware_version` → 400 同；缺 `device_type` → 400 `{"error":"device_type is required"}`；空白 `device_type` → 400 同
- [ ] 2.2 以 `monkeypatch` patch `service.build_upload_payload`、`service.upload_with_mtls`，確保 validation 分支不會觸發上游 call；執行全數通過
- [ ] 2.3 回歸：`pytest` 全綠

## 3. TDD：POST `/internal/manufacturer/upload` — 正常上傳 flow

- [ ] 3.1 寫正常上傳 test（先 fail）：`build_upload_payload` 收到 `(firmware_bytes, firmware_version, device_type)`；其回傳值傳給 `upload_with_mtls(payload)`；upstream JSON 被 `jsonify` 並轉交 upstream status code
- [ ] 3.2 寫 upstream `.json()` 拋 `ValueError` → 用 `.text` 的 test；確認 Flask response JSON 為 `{"text": <upstream text>}`
- [ ] 3.3 patch `service.build_upload_payload`、`service.upload_with_mtls`，執行全數通過
- [ ] 3.4 回歸全綠

## 4. TDD：POST `/internal/manufacturer/upload` — Exception handling

- [ ] 4.1 寫 `build_upload_payload` 拋 exception → 500 `{"error":"Manufacturer Client internal error"}` 的 test
- [ ] 4.2 寫 `upload_with_mtls` 拋 exception → 500 同 error JSON 的 test
- [ ] 4.3 回归全綠

## 5. TDD：GET `/internal/manufacturer/history/` — 正常流程

- [ ] 5.1 寫 page 傳遞 test（先 fail）：缺省 `page` → `history_with_mtls("1")`；`?page=2` → `history_with_mtls("2")`；`?page=<任意>` 直接轉交該字串
- [ ] 5.2 寫 upstream response JSON / text 轉交 test
- [ ] 5.3 patch `service.history_with_mtls`，執行全數通過
- [ ] 5.4 回归全綠

## 6. TDD：GET `/internal/manufacturer/history/` — Exception handling

- [ ] 6.1 寫 `history_with_mtls` 拋 exception → 500 `{"error":"Manufacturer Client internal error"}` 的 test
- [ ] 6.2 回归全綠

## 7. 最終驗證與報告

- [ ] 7.1 `pytest` 全數通過
- [ ] 7.2 `pytest --cov=. --cov-report=term-missing` 產生 coverage；標明刻意未測的項目（`app.run`、`manufacturer_client.py` 內的 mTLS / 簽章）
- [ ] 7.3 `python -m compileall .`（於 `thesis/manufacturer_client/`）通過
- [ ] 7.4 `npx openspec validate add-manufacturer-client-server-tests --strict` 通過
- [ ] 7.5 產出最終報告（SDD / TDD / Test Result / Coverage / Production Changes / Final Validation），完成後停止
