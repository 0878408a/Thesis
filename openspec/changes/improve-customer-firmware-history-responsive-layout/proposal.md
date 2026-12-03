# Proposal

## Why

`add-customer-firmware-history-status-view` 已讓 Customer Frontend 顯示 device-independent 的 **Firmware History** 區塊，且 `Latest` / `Available` 判定、`release_date DESC` 排序、IOTA link contract 均正確。

但 UI 呈現有版面跑版問題：每筆 firmware 的 8 個欄位（`firmware_version`、`Status`、`device_type`、`manufacturer_name`、`firmware_size`、`release_date`、`object_id`、IOTA link）全部無間隔、無 label 地黏成一行，例如：

```
456Latestesp32isu1,247,776 bytes2096-09-180x14124049c5f96...
```

超長 `object_id` 會把版面撐寬，mobile / tablet 寬度下整頁可能產生水平溢出。

本 change **只處理 UI 呈現與 responsive layout**，不改資料取得、不改變 `Latest`/`Available` 判定邏輯。

## What Changes

- `FirmwareHistory` 每筆 firmware 改為**獨立視覺區塊**（card / definition-list 風格）：
  - 每個欄位都有清楚的 **label**（Version / Status / Device Type / Manufacturer / Size / Release Date / Object ID / IOTA Explorer）與 value 分離。
  - 區塊之間有清楚的 spacing，不再文字黏連。
- **Responsive**：不固定整個 Firmware History 寬度；桌面、tablet、mobile 均可讀取，欄位在窄視窗自然換行。
- **Long Object ID**：`object_id` 使用 `overflow-wrap` / `word-break` 處理，即使沒有空白也不會造成水平溢出；不截斷資料本身。
- **IOTA Explorer link**：主要顯示文字改為短文案（如 `View on IOTA Explorer`），不把完整超長 URL / object_id 當主要顯示文字；`href` 維持 `https://explorer.iota.org/object/{objectId}?network=testnet`，`target="_blank"`、`rel="noopener noreferrer"` 不變。
- **Firmware Version**：維持原值顯示（`456`、`123`、`v0.0.2`...），不加入 version parsing / sorting / comparison。
- **Latest / Available**：沿用既有 `computeFirmwareStatus`（唯一依據 `release_date`），不重寫、不改變行為。
- **Empty state**：`firmwares = []` 仍顯示 `No firmware history found.`，版面正常、不產生空 card。
- 不修改後端、DB、API contract、IOTA、Move、ESP32、mTLS、Nginx、Manufacturer Agent/Client；不實作 Devices / Update API。

## New Capabilities

- `customer-firmware-history-responsive-layout`：Customer Frontend 的 Firmware History UI 以「每筆獨立區塊 + 欄位 label 清楚分隔 + responsive + 長 object_id 不撐爆版面 + 短文案 IOTA link」呈現。

## Modified Capabilities

- 無（純 UI 呈現層修正，`customer-firmware-history-status-view` 的 API contract、Latest/Available 判定、排序規則維持不變）。

## Impact

- `thesis/customer_agent/frontend/customer/src/components/FirmwareHistory.tsx`（DOM 結構改為 card / definition list + 新增 label 與 responsive class）
- `thesis/customer_agent/frontend/customer/src/App.css` 或該 component 對應樣式（responsive 區塊、spacing、`overflow-wrap` 處理）
- `thesis/customer_agent/frontend/customer/src/components/FirmwareHistory.test.tsx`（新增 T1–T7 UI layout 測試）
- 不影響：`Dashboard.tsx` 的 props、`lib/firmware.ts`、`iota.ts`、`types.ts`、後端、API contract。
