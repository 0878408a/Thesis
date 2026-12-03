# Tasks

## 1. 後端資料存取層（db.py）

- [x] 1.1 在 `db.py` 新增 TDD 測試：`get_firmware_records_by_customer_id(customer_id)` 回傳該 customer 可用的 firmware 記錄清單（monkeypatch `get_db_connection`，假 cursor 回 fake rows；驗證回傳 dict 清單與欄位）。以 `python -m pytest thesis/customer_agent/tests/test_db.py -k firmware_records -q` 跑紅再跑綠。
- [x] 1.2 實作 `db.py` 的 `get_firmware_records_by_customer_id(customer_id)`：JOIN `customer_device` ⋈ `firmwaremetadata` ⋈ `manufacturer`，回傳 `object_id`、`manufacturer_id`、`manufacturer_name`、`device_type`、`firmware_version`、`firmware_size`、`release_date`（DictCursor 行 list）。以 `python -m pytest thesis/customer_agent/tests/test_db.py -k firmware_records -q` 驗證綠。

## 2. 後端 GET 端點（webhook.py）

- [x] 2.1 新增 TDD 測試：`GET /api/customer/<customer_id>/firmware` — (a) 有效 customer 回 200 + JSON 含 `firmwares` 清單與 `manufacturer_name`；(b) 無 firmware 回 200 + 空清單；(c) 未知 customer 回 404 + JSON；(d) `Content-Type` 為 `application/json`。以 Flask test client + monkeypatch `db.get_firmware_records_by_customer_id` 與「customer 是否存在」判斷。以 `python -m pytest thesis/customer_agent/tests/test_webhook.py -k firmware -q` 跑紅再跑綠。
- [x] 2.2 實作 `webhook.py` 的 `GET /api/customer/<customer_id>/firmware` route：先判斷 customer 是否存在（不存在→404 JSON），否則呼叫 `get_firmware_records_by_customer_id` 組 `FirmwareResponse`（`customer_id`、`device_type`、`firmwares`）回 `jsonify`。以 `python -m pytest thesis/customer_agent/tests/test_webhook.py -k firmware -q` 驗證綠。
- [x] 2.3 全量後端測試與語法檢查：`python -m pytest thesis/customer_agent/tests -q`、`python -m compileall -q thesis/customer_agent`。

## 3. Frontend 接線（api.ts + vite.config.ts）

- [x] 3.1 更新 `api.ts`：`getFirmwareUrl()` 由 `/mock/customer/{CUSTOMER_ID}/firmware` 改為 `/api/customer/{CUSTOMER_ID}/firmware`；`getDevicesUrl()` 依 design Non-Goal 暫維持 mock（或標註待 devices 端點 change）。以 `npx vitest run` 跑前端測試。
- [x] 3.2 `vite.config.ts` 補 `server.proxy`：`/api` → `http://localhost:5001`（public server，附註 5000 為 mTLS、5001 為 public）。以 `npm run build` 驗證無 type error、`npm run dev` 可啟動。
- [x] 3.3 更新前端 Vitest 反映真實 URL 與 fetch 行為（`App.test.tsx`、相關 component test 中對 firmware URL 的斷言），以 `npx vitest run` 全綠。

## 4. 最終驗證

- [x] 4.1 `npx openspec validate add-customer-firmware-get-api --strict` 通過；`python -m pytest thesis/customer_agent/tests -q` 全綠；`npm run build` 成功。
