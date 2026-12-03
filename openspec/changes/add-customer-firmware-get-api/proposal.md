# Proposal

## Why

Customer Frontend (`thesis/customer_agent/frontend/customer/`) 目前完全依賴前端內建 mock fetch 取得裝置與韌體資料，`api.ts` 指向 `/mock/customer/{customer_id}/devices` 與 `/mock/customer/{customer_id}/firmware`，這些路徑沒有對應的後端，Vite dev server 會回傳 `index.html`（`<!doctype html>`），導致 `fetch().json()` 拋出 `Unexpected token '<'`。Customer Agent 的 Flask `app`（`webhook.py`）目前沒有任何供瀏覽器 Frontend 使用的 GET 端點來查詢 firmware metadata / history，因此前端無法取得真實資料。此變更要補上這個缺失，讓 Customer Frontend 能透過 Vite proxy 連到 Customer Agent 的真實 GET API。

## What Changes

- 在 `thesis/customer_agent/webhook.py` 的既有 Flask `app` 上新增一個 GET 端點，回傳指定 `customer_id` 名下所有裝置可用的 firmware metadata / history（含 `object_id`、`manufacturer_id`、`manufacturer_name`、`device_type`、`firmware_version`、`firmware_size`、`release_date`），回應為 `Content-Type: application/json`。
- 在 `thesis/customer_agent/db.py` 新增一個 data-access 函式，JOIN `customer_device`、`firmwaremetadata`、`manufacturer` 三表，回傳該 customer 可用的 firmware 記錄（多筆）。
- 端點資料來源為 `firmwaremetadata` 表（Customer Agent 已從 IOTA 偵測並寫入 DB 的已知 firmware versions），**不**重新實作 IOTA 查詢、簽章驗證或偵測邏輯。
- 將 Customer Frontend 的 `api.ts` 由 mock URL 改為指向 Customer Agent 的真實 GET API，並在 `vite.config.ts` 補上 dev proxy，讓 `/api/customer/...` 轉發到 Customer Agent 後端。
- Frontend 端不加入版本解析 / 比較、不加 mock fallback（保留現狀），資料展示規則（Current / Available / Latest 以 `release_date` 判定）維持不變。

## Capabilities

### New Capabilities

- `customer-firmware-query-api`: Customer Agent 提供給瀏覽器 Frontend 的 GET 端點，回傳指定 customer 可用的 firmware metadata / history（JSON），與 `add-customer-frontend` 中定義的 mock contract 對齊。

### Modified Capabilities

- 無。本 change 不修改任何現有 spec；Frontend 的資料展示規則與 mock contract 仍由 `customer-frontend` 定義，本 change 僅補上後端端點與 proxy 接線。

## Impact

- 影響範圍：
  - `thesis/customer_agent/webhook.py`（新增 GET route）
  - `thesis/customer_agent/db.py`（新增 data-access 函式）
  - `thesis/customer_agent/tests/`（新增 / 擴充 TDD 測試）
  - `thesis/customer_agent/frontend/customer/src/api.ts`（改為真實 API URL）
  - `thesis/customer_agent/frontend/customer/vite.config.ts`（補 dev proxy）
  - `thesis/customer_agent/frontend/customer/src/**`（前端測試更新以反映真實 URL）
- 不影響：`manufacturer_agent/`、`manufacturer_client/`、Manufacturer Frontend、Nginx、IOTA Move package、Docker、mTLS、DB schema、ESP32 韌體、Telegram notification、既有 update/apply 行為、`/download_firmware` 端點。
- 端點以固定 `customer_id` 進入（與 `add-customer-frontend` 第一階段一致），不加入 Login / Authorization / customer switching。
