# Design

## Context

Customer Frontend（`thesis/customer_agent/frontend/customer/`）在 `App.tsx` 中用 `Promise.all` 同時請求 devices（mock URL）與 firmware（真實 API）。Devices mock URL 沒有真實後端，Vite fallback 回 HTML，`response.json()` 解析失敗，`Promise.all` reject，整個 Dashboard 進入 `error` state。Firmware API 本身正常（已由 `add-customer-firmware-get-api` change 實作並驗證，HTTPS port 5001 + Vite `/api` proxy 均 200 JSON）。

## Goals

- Customer Frontend 在 Devices API 尚未實作時，仍能正常取得並顯示 Firmware records。
- Devices 請求失敗**不**阻止 Firmware Dashboard 顯示。
- Firmware API 真正失敗（500、network error、invalid JSON）時，仍顯示 Load Error state。
- **不**偽造 devices 假成功（不用 `devices: []` 宣稱成功；不用 mock fallback 藏住真實後端錯誤）。
- 保留既有 31 個前端測試全綠；TypeScript build 無錯誤。

## Non-Goals

- **不**實作 Devices Backend API（`/api/customer/{id}/devices`）— 屬獨立 change。
- **不**修改 Customer Agent Backend（Python：`webhook.py`、`db.py`、`run_customer_agent.py`、`config.py`）。
- **不**修改 `api.ts`（`getDevicesUrl()` 仍回 mock URL，`getFirmwareUrl()` 維持真實 URL）。
- **不**修改 `types.ts`、`Dashboard.tsx`、`FirmwareList.tsx`、`DeviceList.tsx`、`UpdateStatus.tsx`、`iota.ts`。
- **不**修改 `vite.config.ts` 的 `/api` proxy 設定（已驗證 `https://localhost:5001` + `secure: false` 正常）。
- **不**修改 IOTA、Move、DB schema、mTLS、ESP32、OTA、Telegram、Manufacturer 相關程式。
- **不**在前端重新推導 firmware 最新版本或新增版本排序邏輯（維持 `release_date` 既有規則）。

## Decisions

### D1: 分離載入 — Firmware 與 Devices 獨立 fetch

`App.tsx` 的 `load()` 改為：

```tsx
async function load() {
  // Firmware API 為真實端點，失敗即進 error state（維持現有行為）
  let firmwares: FirmwareRecord[] = []
  try {
    const firmwarePayload = await fetchJson(getFirmwareUrl())
    firmwares = (firmwarePayload as { firmwares?: FirmwareRecord[] }).firmwares ?? []
  } catch (error) {
    setState({ devices: [], firmwares: [], loading: false, error: (error as Error).message })
    return
  }

  // Devices API 尚未實作；失敗時不阻止 Firmware 顯示，
  // 以 devicesUnavailable 狀態表達，而非偽造成功
  let devices: CustomerDevice[] = []
  let devicesUnavailable = false
  try {
    const devicesPayload = await fetchJson(getDevicesUrl())
    devices = (devicesPayload as { devices?: CustomerDevice[] }).devices ?? []
  } catch {
    devicesUnavailable = true
  }

  setState({ devices, firmwares, loading: false, error: null, devicesUnavailable })
}
```

- **Reason:** 核心要求 — Firmware 成功時，Devices 不可用不應讓整個 Dashboard 顯示 Load Error。Devices 請求與 Firmware 請求分離，Devices 失敗只影響 devices 資料（以 `devicesUnavailable` 標記），不觸發 `error` state。
- **Alternative considered:** 繼續用 `Promise.all` 但把 devices 包在 `Promise.allSettled` 內 — 被否決，因為 `Promise.allSettled` 會把兩種結果放同一個 `load()` 流程，語意不夠明確；分離 try/catch 可清楚表達「Firmware 失敗 = error；Devices 失敗 = 不可用」。

### D2: 不偽造 Devices 假成功

- **規則:** Devices fetch 失敗時，`devices` 維持 `[]`，但 `devicesUnavailable = true`。**不**把「devices 請求失敗」偽裝成「devices 回傳空清單」。
- **Reason:** 用戶要求 — 「不要用 `devices = []` 宣稱 Devices API 成功」。`devicesUnavailable` 區分「真的沒有裝置」與「端點未實作 / 不可用」，供 UI 未來呈現不同文案（本 change 只設 state，UI 呈現由後續 change 決定，不在此範圍）。
- **Alternative considered:** 直接 `devices = []` 且無 unavailable 標記 — 被否決，因為語意混淆（無法區分「無裝置」與「端點不可用」），且違反「不偽造假成功」要求。

### D3: Firmware 失敗仍進 error state（Load Error）

- **規則:** Firmware API 500、`fetch()` reject、`response.json()` reject（invalid JSON）一律進 `state.error`，Dashboard 顯示 Load Error。
- **Reason:** 維持「真實後端錯誤可見、不用 mock fallback 藏住」的既有設計（`add-customer-frontend` spec 明定 no mock fallback）。Test 3/4/5 要求 firmware 真正失敗時錯誤不被吃掉。

### D4: 不改 `api.ts` 的 devices URL

- **規則:** `getDevicesUrl()` 維持 `/mock/customer/{CUSTOMER_ID}/devices`；本 change **不**把它改成 `/api/...`。
- **Reason:** 真實 devices API 未實作，改成 `/api` 會直接 404；維持 mock URL + 前端「分離載入 + unavailable 標記」是當前 API 能力下最小正確解法。真實 devices API 由獨立 change 處理。

### D5: 測試策略（5 個新 Scenario）

| Test | Firmware 回應 | Devices 回應 | 預期 |
|---|---|---|---|
| T1 | 200 + 真實 JSON | 200 + mock JSON | Dashboard 顯示 firmware records，無 Load Error |
| T2 | 200 + 真實 JSON | **404**（端點不存在） | Firmware Dashboard 仍正常顯示，**無** Load Error |
| T3 | **500** | 200 | Load Error（firmware 真實失敗不被吃掉） |
| T4 | **fetch reject** | 200 | Load Error（network error） |
| T5 | 200 + `response.json()` reject | 200 | Load Error（invalid JSON 不偽裝成功） |

- 所有測試用 `vi.stubGlobal('fetch', mockFetch)` + `vi.mock('./components/Dashboard', ...)` 既有模式。
- T2 的 devices 回應模擬「端點尚未實作」：回 `Response('', { status: 404 })`（非 HTML），避免 `response.json()` 對 404 body 解析出意外 JSON；關鍵斷言是**firmware 仍顯示、無 Load Error**。

### D6: 最小 production code 修改

只改 `App.tsx`（load 邏輯 + `LoadState` 型別 + 新增 `devicesUnavailable` state 欄位）。其他檔案零修改。

## Risks / Trade-offs

- [`devicesUnavailable` 目前無 UI 呈現，仅設 state] → 可接受：本 change 範圍是「不阻止 Firmware 顯示 + 不偽造 devices 成功」，UI 文案呈現屬 devices API 獨立 change。state 欄位保留供後續 change 消費。
- [既有 `App.test.tsx` 成功測試用 `mockResolvedValueOnce` 依序回 devices 再 firmware] → 分離載入後順序改變（firmware 先、devices 後），**既有測試需同步更新** mock 順序與斷言，但保留 3 個測試語意（成功載入、eyebrow text、API fails no mock fallback）。

## Migration Plan

純前端修改，無需 migration。dev 環境啟動後，Firmware Dashboard 即正常顯示；devices 區顯示 unavailable 行為（state 已設，UI 後續 change 決定文案）。

## Open Questions

- Devices API 獨立 change 應何時建立、由哪個 change 處理（`add-customer-frontend` spec 已定義 contract）。
- `devicesUnavailable` 的 UI 文案（「Devices API not available」或類似）在 devices API change 中決定。
