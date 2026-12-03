# Design

## Context

- Firmware GET API 已由 `add-customer-firmware-get-api` 實作：`GET /api/customer/{customer_id}/firmware` 回傳 `{ customer_id, device_type, firmwares: FirmwareRecord[] }`，`FirmwareRecord` 含 `object_id`、`manufacturer_id`、`manufacturer_name`、`device_type`、`firmware_version`、`firmware_size`、`release_date`。
- `fix-customer-firmware-load-error` 已讓 `App.tsx` 分離載入 firmware / devices，firmware 成功時不進 Load Error；devices 失敗以 `devicesUnavailable` 標記、不阻止 firmware。
- 目前 `Dashboard.tsx` 只在有 devices 時、依 `device_type` 渲染 `FirmwareList`；Devices 空時不會顯示任何 firmware history 區塊。

## Goals

- Firmware History 區塊獨立於 devices 顯示：`firmwares.length > 0` 即顯示；`firmwares.length === 0` 顯示 `No firmware history found.`。
- 每筆 firmware 呈現 `Latest` 或 `Available` status，依 `release_date DESC`：`release_date` 最大 = `Latest`；其餘 = `Available`。
- 排序與 status 判定**完全以 `release_date` 數值為唯一依據**，禁止：
  - 比較 / 排序 `firmware_version` 字串
  - 對 `firmware_version` 做 numeric / semantic 解析
  - 假設 version 越大 = 最新
- 即使 API 回傳資料看起來已排序，frontend 仍必須自己 `[...firmwares].sort((a,b) => b.release_date - a.release_date)`。
- IOTA link 固定 `https://explorer.iota.org/object/{objectId}?network=testnet`（`src/iota.ts` 現行邏輯，不改）。
- 與 Devices API 隔離：devices 失敗 / 空清單不影響 Firmware History。
- API error（500 / network / invalid JSON）仍由 `App.tsx` 進 Load Error（維持 `fix-customer-firmware-load-error` 行為）。

## Non-Goals

- 不實作 Devices / Update API；不新增後端端點。
- 不修改 `App.tsx` 分離載入邏輯。
- 不修改 IOTA、Move、ESP32、mTLS、Nginx、Manufacturer 程式、DB schema。
- 不在 UI 上建議 / 觸發 firmware 更新（不畫 Update Button、不判斷「是否該更新」）。
- 不重新推導「裝置目前 version」或更新策略。

## Decisions

### D1: 新增 `FirmwareHistory` 元件，獨立於 `FirmwareList`（device-specific）

- `FirmwareHistory` 接收 `firmwares: FirmwareRecord[]`，顯示**全部** records（不依 device_type 過濾），依 `release_date DESC` 排序。
- 每行呈現：`firmware_version`、`Status`（Latest/Available）、`device_type`、`manufacturer_name`、`firmware_size`、`release_date`（readable）、`object_id`（IOTA link）。
- 與既有 `FirmwareList`（依 device_type 過濾 + 顯示 Current 標記）**並列**，不取代 `FirmwareList`（避免影響既有 device-specific 顯示）。
- **Reason:** 符合「與 devices 隔離」與「不重新設計整個 frontend」要求；最小新增，重用既有 `buildIotaObjectUrl` 與 `formatReleaseDate`。
- **Alternative considered:** 把 Firmware History 直接放進 `FirmwareList` → 但 `FirmwareList` 已有 `currentVersion` 邏輯與 device_type 過濾，語意不同；獨立元件更清晰。

### D2: 純函式 `computeFirmwareStatus` + `sortFirmwareByReleaseDateDesc`（lib/firmware.ts）

- 新增兩個純函式：
  - `sortFirmwareByReleaseDateDesc(firmwares: FirmwareRecord[]): FirmwareRecord[]` — 回傳不修改原陣列的排序結果（`[...firmwares].sort((a,b) => b.release_date - a.release_date)`）。
  - `computeFirmwareStatus(firmwares: FirmwareRecord[], firmware: FirmwareRecord): 'Latest' | 'Available'` — 以「`release_date` 是否等於全數最大 `release_date`」判定 `Latest`，否則 `Available`。**不看 `firmware_version`**。
- **Reason:** 讓 UI 元件保持薄；純函式可獨立 TDD（T2/T3/T4 直接測這兩函式 + 元件 render）。
- **Alternative considered:** 在元件內 inline 計算 → 可測性較差；純函式符合既有 `lib/firmware.ts` 模式。

### D3: Firmware History 元件內顯示 readable release_date

- 重用 `FirmwareList` 內部的 `formatReleaseDate`（NTP → 台灣時間），抽到 `lib/firmware.ts` 或共用模組，讓 `FirmwareHistory` 也能用。
- **Reason:** 與既有 UI 風格一致（Asia/Taipei 時間）。

### D4: Empty 顯示

- `firmwares.length === 0` → 顯示 `No firmware history found.`；overview `Known Firmware` 顯示 `0`。
- **Reason:** 不造假 firmware。

### D5: API error 維持 Load Error

- `App.tsx` 已有行為（`fix-customer-firmware-load-error`）：firmware 500 / network / invalid JSON → `error` state → `Dashboard` 顯示 `Load Error`。本 change 不改這層。
- **Reason:** 保持錯誤不被吃掉。

### D6: TDD 測試層級

- `lib/firmware` 純函式測試：T2（version 順序不影響）、T3（`"999"` release_date 小 = Available；`"123"` release_date 大 = Latest）、T4（同 version 不同 release_date）。
- `FirmwareHistory` 元件測試：T5（version 顯示）、T6（manufacturer / device_type）、T7（size）、T8（release_date readable）、T9（object_id 顯示）、T10（IOTA link href / target / rel）、T11（empty → `No firmware history found.`）。
- `App` 整合測試：T1（9 筆 firmware success）、T12（500 → Load Error）、T13（network reject → Load Error）、T14（invalid JSON → Load Error）、T15（devices fail + firmware success → Firmware History 仍顯示）。

## Risks / Trade-offs

- [`FirmwareHistory` 與 `FirmwareList` 並列，可能 UI 重疊] → 可接受：`FirmwareList` 依 device_type 顯示（現有 devices-driven 行為），`FirmwareHistory` 顯示全部 records；若 devices API 實作後要移除 device-specific `FirmwareList`，屬獨立 change。
- [NTP vs Unix timestamp] → 現行 `formatReleaseDate` 用 NTP epoch（減 2,208,988,800 秒）；本 change 維持現行行為，不改變 timestamp 語意（spec 第 8 節只要求「轉成 readable」，格式沿用專案現行 NTP 風格）。

## Migration Plan

純前端新增；無需 migration。dev 環境啟動後，Firmware History 區塊即顯示。

## Open Questions

- 是否要移除既有 device-specific `FirmwareList`（等 devices API 獨立 change 後決定）？本 change 暫保留。
- `firmware_size` 顯示格式：本 change 採用 bytes（沿用既有 `FirmwareList` 的 `toLocaleString()`），不轉 MB（避免引入新的 format 工具）。
