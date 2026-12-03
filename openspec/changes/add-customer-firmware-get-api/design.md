# Design

## Context

Customer Agent 的 Flask `app` 定義在 `thesis/customer_agent/webhook.py`（`app = Flask(__name__)`），目前 4 條 route：`/register_device`（POST，ESP32 上線）、`/report_update`（POST，OTA 完成回報）、`/download_firmware`（GET，依 version 回 binary）、`/webhook`（POST/Telegram）。這些端點服务对象是 ESP32 與 Telegram Bot，**沒有**給瀏覽器 Frontend 查 firmware 清單的端點。

Customer Frontend（`thesis/customer_agent/frontend/customer/`）的 `App.tsx` 以 `fetch` 呼叫 `api.ts` 提供的 `getDevicesUrl()`（`/mock/customer/{customer_id}/devices`）與 `getFirmwareUrl()`（`/mock/customer/{customer_id}/firmware`），這兩個路徑無對應後端，Vite dev server 回 `index.html`，導致 `fetch().json()` 拋 `Unexpected token '<'`。

DB 資料來源：`firmwaremetadata`（含 `object_id`、`manufacturer_id`、`device_type`、`firmware_version`、`firmware_size`、`release_date`、`firmware_data` 等）、`customer_device`（`customer_id` + `manufacturer_id` + `device_type` + `firmware_version` + `update_method`）、`manufacturer`（`manufacturer_id` + `manufacturer_name` + `manufacturer_cert`）。

既有 `db.py` 已有多個 data-access 函式（`get_firmware_metadata_by_customer_id`、`get_devices_by_customer_and_version`、`get_firmware_by_version`、`get_latest_firmware_version_for_device` 等），都以 `get_db_connection()` 取得連線、DictCursor 回 dict。新端點复用同一模式。

## Goals / Non-Goals

**Goals:**
- 在 `webhook.py` 的既有 Flask `app` 新增一個 GET 端點，回傳指定 `customer_id` 名下所有裝置可用的 firmware metadata / history（JSON）。
- 在 `db.py` 新增一個 data-access 函式，JOIN `customer_device`、`firmwaremetadata`、`manufacturer` 三表，回傳該 customer 可用的 firmware 記錄。
- 讓 Customer Frontend 的 `api.ts` 由 mock URL 改為指向真實 GET API，並在 `vite.config.ts` 補 dev proxy，讓 `/api/customer/...` 轉發到 Customer Agent 後端（port 5000）。
- 端點回應必須 `Content-Type: application/json`，欄位與 `add-customer-frontend` 的 mock contract（`FirmwareRecord`）對齊。

**Non-Goals:**
- 不重實作 IOTA 查詢、簽章驗證、firmware 偵測或版本比較邏輯。
- 不加入 Login / Authentication / Authorization / customer switching / URL parameter（維持固定 `customer_id`）。
- 不修改 DB schema、mTLS、Nginx、IOTA Move package、Docker、ESP32 韌體、Telegram notification、`/download_firmware`。
- 不加入 `GET /devices` 端點（本 change 聚焦 firmware metadata / history；devices 端點若未來需要視為獨立 change）。
- 不在前端加入 mock fallback 或版本解析 / 比較函式。

## Decisions

### D1: 端點放在既有 `webhook.py` 的 Flask `app` 上，不另起新 Flask 專案
- **Reasoning**: `webhook.py` 已有 `app = Flask(__name__)`，且 `run_customer_agent.py` 已把 `webhook_app` 掛在 port 5000（mTLS）與 5001（public）。把 GET 端點加在同一 `app` 上最自然，不需新啟動流程、不需改 `run_customer_agent.py`。
- **Alternative considered**: 另建獨立 Flask 模組 / 專案。棄用原因：多一套啟動與 port 管理，且與既有 `run_customer_agent.py` 的多執行緒 server 架構衝突。

### D2: 端點 path 採 `GET /api/customer/<customer_id>/firmware`
- **Reasoning**: 與 `add-customer-frontend` spec 中定義的 B 類 contract（`GET /api/customer/{customer_id}/firmware`）對齊，且與 `api.ts` 目前的 mock URL 結構一致，前端改動最小（只把 `/mock` 前綴換掉）。`customer_id` 以 path 參數形式進入，維持第一階段「固定 customer_id」的做法。
- **Alternative considered**: 以 query 參數 `?customer_id=...`。棄用原因：與既有 mock contract 的 path 結構不一致，需改前端 URL 形狀。

### D3: 資料來源用單一 JOIN SQL（customer_device ⋈ firmwaremetadata ⋈ manufacturer）
- **Reasoning**: `customer_device` 記錄 customer 名下「目前」的裝置（manufacturer_id + device_type + firmware_version），`firmwaremetadata` 記錄所有已知 firmware versions。JOIN 條件：`customer_device.manufacturer_id = firmwaremetadata.manufacturer_id AND customer_device.device_type = firmwaremetadata.device_type`，並 JOIN `manufacturer` 取得 `manufacturer_name`。回傳「該 customer 的裝置所屬 (manufacturer_id, device_type) 組合」下的所有 firmwaremetadata 記錄，即「該 customer 可用的 firmware 清單」（多筆、多 version）。這正符合 `add-customer-frontend` 的展示需求（Current / Available / Latest，Latest 依 `release_date`）。
- **Alternative considered**: 分兩段查詢（先 `customer_device` 再逐筆查 `firmwaremetadata`）。棄用原因：多次 DB 往返、N+1。

### D4: 回應 shape 對齊 `FirmwareResponse` / `FirmwareRecord`（snake_case）
- **Reasoning**: 前端 `types.ts` 已定義 `FirmwareResponse = { customer_id, device_type, firmwares: FirmwareRecord[] }`，`FirmwareRecord = { object_id, manufacturer_id, manufacturer_name, device_type, firmware_version, firmware_size, release_date }`。端點回此 shape，前端只需把 `api.ts` 的 URL 改掉、不需改 mapping。`FirmwareRecord` 不含 `firmware_data`（binary），端點也不回 binary（binary 由既有 `/download_firmware` 負責）。
- **Note**: `firmwaremetadata.device_type` 同義於 `customer_device.device_type`；回傳時以 `firmwaremetadata` 的 `device_type` 為準。`FirmwareResponse.device_type` 取該 customer 第一筆 device 的 `device_type`（與 mock contract 一致）。

### D5: 未知 customer_id 回 404（JSON）；已知 customer 但無 firmware 回 200 + 空清單
- **Reasoning**: 區分「customer 不存在」（404，前端應顯示錯誤）與「customer 存在但無可用 firmware」（200 + `firmwares: []`，前端顯示空清單）。兩者皆回 JSON，不讓前端收到 HTML。

### D6: Frontend 接線 — `api.ts` 改真實 URL、`vite.config.ts` 補 proxy
- **Reasoning**: `api.ts` 的 `getFirmwareUrl()` 由 `/mock/customer/{CUSTOMER_ID}/firmware` 改為 `/api/customer/{CUSTOMER_ID}/firmware`；`getDevicesUrl()` 在本 change 暫維持（devices 端點不在本 change 範圍，見 Non-Goals）。`vite.config.ts` 補 `server.proxy`：把 `/api` 前綴轉發到 `http://localhost:5000`（Customer Agent port 5000）。这样 dev 環境下瀏覽器打 `/api/...` 會轉到後端、不再落回 `index.html`。
- **Alternative considered**: 前端直接打 `http://localhost:5000/api/...`（絕對 URL）。棄用原因：跨域（CORS）成本、且 dev/prod 不一致；proxy 是 Vite 標準做法。
- **Note**: Customer Agent 在 port 5000 是 mTLS（`run_device_server`）、5001 是 public（`run_public_server`）。瀏覽器 dev proxy 轉發到 5001（public、不需 mTLS）較合適；`run_public_server` 也掛同一 `webhook_app`，因此新 GET 端點在 5001 也可用。proxy target 設為 `http://localhost:5001`。

### D7: TDD 測試層級
- **Reasoning**: 依 user 要求，先寫測試再實作。測試針對：(a) `db.py` 新函式（monkeypatch `get_db_connection` 或 `pymysql.connect`，回 fake cursor rows）；(b) `webhook.py` 新 route（Flask test client + monkeypatch db 函式）。Frontend 側：更新 `App.test.tsx` / 相關 Vitest，反映 `api.ts` 的真實 URL 與 fetch 行為；`vite.config.ts` 的 proxy 不需專測（Vite 內建）。

## Risks / Trade-offs

- [port 5000 vs 5001 混淆] → proxy target 明確指向 5001（public server），並在 `vite.config.ts` 註解說明 5000 是 mTLS、5001 是 public。
- [`FirmwareResponse.device_type` 需單一值] → 取該 customer 第一筆 device 的 `device_type`；若 customer 無 device，`device_type` 為 `null` 且 `firmwares` 為空。前端依 `firmware.device_type` 分組，不因 top-level `device_type` 缺值而壞。
- [JOIN 在多 (manufacturer_id, device_type) 組合時回傳重複 device_type] → 前端已依 `firmware.device_type` 分組（`Dashboard.tsx`），重複由前端處理，端點不需去重。
- [既有 `db.py` 部分函式用 `get_db_connection()`（import-safe，lazy）] → 新函式沿用同模式，測試時 monkeypatch 同一入口，與既有測試一致。
- [`customer_device` 只存「目前」version 但 `firmwaremetadata` 存多 version] → 端點回傳的是「該 customer 裝置所屬 (manufacturer_id, device_type) 下的所有 firmwaremetadata」，即包含比目前 version 更新 / 較舊的 versions，符合「可用 firmware 清單」定義。

## Open Questions

- `getDevicesUrl()` 的 `/api/customer/{customer_id}/devices` 端點是否在本 change 一併補上？目前列為 Non-Goal（獨立 change）。若 user 希望本次一併補上，需擴增 D2 / D3 與 spec。
