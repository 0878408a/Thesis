# Proposal

## Why

Customer Frontend 目前 `Dashboard` 只在 `devices` 有資料時，依 `device_type` 渲染個別 `FirmwareList`。Devices API 尚未實作（見 `fix-customer-firmware-load-error`），所以「沒有 devices → 沒有 firmware history 區塊」，導致只顯示 firmware overview 數字，無法呈現完整的 **Firmware History**。

本 change 目標：
- 讓 Customer Frontend 顯示 **Firmware History**（所有 firmware records 一併呈現，獨立於 devices）。
- 每筆 firmware 呈現 `Latest` / `Available` status：
  - 依 `release_date DESC` 排序。
  - `release_date` 最大 → `Latest`；其餘 → `Available`。
  - **絕對不用 `firmware_version` 判斷新舊**（不比較字串、不 parse、不 semantic version）。
- 與 Devices API 隔離：Devices 失敗 / 空清單不影響 Firmware History 顯示。
- Empty / API error 維持既有行為（`Known Firmware 0` + `No firmware history found.`；500 / network / invalid JSON → Load Error，不造假資料）。

## What Changes

- 新增（或重用現有）一個 component 負責 **Firmware History** 區塊，獨立於 devices：
  - 顯示：`firmware_version`、`Status`（Latest/Available）、`device_type`、`manufacturer_name`、`firmware_size`、`release_date`、`object_id`、IOTA Explorer link。
  - 依 `release_date DESC` 排序；`[0]` 標 `Latest`，其餘標 `Available`。
- 修改 `Dashboard`：在原有 device-specific `FirmwareList` 區塊旁/上，加入 Firmware History 區塊（即使 `devices === []` 也顯示）。
- **不**改 IOTA link 產生邏輯（`src/iota.ts` 保留 `https://explorer.iota.org/object/{objectId}?network=testnet`）。
- **不**改 `App.tsx` 的分離載入邏輯（由 `fix-customer-firmware-load-error` 完成）。
- **不**改後端（`webhook.py`、`db.py`）、DB schema、IOTA、Move、ESP32、mTLS、Nginx、Manufacturer Agent/Client。
- **不**實作 Devices / Update API。

## New Capabilities

- `customer-firmware-history-status-view`: 一個獨立於 devices 的 Firmware History UI 元件，呈現 `Latest` / `Available` status，依 `release_date DESC` 排序，不透過 `firmware_version` 判斷。

## Modified Capabilities

無。本 change 不修改既有 `customer-firmware-query-api`、`customer-frontend`、`customer-agent-tests` 等 spec。

## Impact

影響範圍：
- `thesis/customer_agent/frontend/customer/src/components/` — 新增/調整 Firmware History 元件與 `Dashboard.tsx`
- `thesis/customer_agent/frontend/customer/src/lib/` — 可能新增「依 release_date 排序 + Latest/Available 標記」的純函式（重用或擴充 `findLatestByReleaseDate`）
- 對應測試檔

不影響：
- `thesis/customer_agent/`（Python 後端）
- `thesis/manufacturer_agent/`、`thesis/manufacturer_client/`
- IOTA Move、ESP32、mTLS、Nginx、DB schema
