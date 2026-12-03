# Proposal

## Why

Customer Frontend 啟動時 `App.tsx` 同時發兩個請求：

```ts
const [devicesPayload, firmwarePayload] = await Promise.all([
  fetchJson(getDevicesUrl()),   // /mock/customer/{id}/devices — 無真實後端
  fetchJson(getFirmwareUrl()),  // /api/customer/{id}/firmware  — 真實 API
])
```

`GET API` 端點（由 `add-customer-firmware-get-api` change 實作）已正常，回應 `Content-Type: application/json` 的 firmware records。

但 `/mock/customer/{id}/devices` 是 mock URL，**沒有對應真實後端**。在 dev 環境下 Vite 會把非 `/api` 前綴的請求 fallback 到 `index.html`，`fetchJson()` 對該 HTML 回應呼叫 `response.json()` 拋出：

```
Unexpected token '<', "<!doctype "... is not valid JSON
```

`Promise.all` 中任一 reject 即進入 `App.tsx` 的 `catch` 區塊，`state.error` 設值，`Dashboard` 顯示 `Load Error`。**整個 Dashboard（含正常取得的 firmware 資料）被隱藏**。

這是目前 Customer Frontend 無法顯示 Firmware Dashboard 的根因。

## What Changes

- **修改 `App.tsx` 資料載入邏輯**：Firmware 與 Devices 分離載入。Devices 請求失敗不再阻止 Firmware 顯示；Devices 狀態設為「不可用」而非偽造 `devices: []` 假成功。Firmware 請求失敗仍進 `error` state（Load Error），維持現有真實錯誤可見的意圖。
- **更新 `App.test.tsx`**：
  - 保留既有 3 個測試（Dashboard on mount、Customer Portal eyebrow、API fails no mock fallback）。
  - 新增 5 個測試，對應 design 中 5 個 Scenario。
- **不修改**：`api.ts`、`types.ts`、`Dashboard.tsx`、`FirmwareList.tsx`、`DeviceList.tsx`、`UpdateStatus.tsx`、`iota.ts`、`vite.config.ts`、後端 API、DB、IOTA、mTLS、ESP32、Manufacturer 程式。

## New Capabilities

- `customer-frontend-error-isolation`: Customer Frontend 的資料載入行為規範 — Devices 不可用時 Firmware Dashboard 仍正常顯示；Firmware API 失敗時進入 Load Error state；**不偽造** devices 假成功。

## Modified Capabilities

無。本 change 不修改任何現有 spec。

## Impact

影響範圍：
- `thesis/customer_agent/frontend/customer/src/App.tsx`
- `thesis/customer_agent/frontend/customer/src/App.test.tsx`

不影響：
- `thesis/customer_agent/`（後端 Python）
- `thesis/manufacturer_client/`、`thesis/manufacturer_agent/`、`thesis/frontend/manufacturer/`
- IOTA Move package、mTLS、DB schema、ESP32、Telegram
