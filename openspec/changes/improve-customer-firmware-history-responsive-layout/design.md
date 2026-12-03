# Design

## Context

- `add-customer-firmware-history-status-view` 已建立 `FirmwareHistory` 元件：`<ul>` 內每筆 `<li class="firmware-row">` 含 8 個無 label 的 `<span>`（`fw-version`、`fw-status`、`fw-device-type`、`fw-manufacturer`、`fw-size`、`fw-release-date`、`fw-object-id`、`fw-iota-link`），目前 CSS 無對應規則，因此文字全部黏成一行。
- 專案樣式採**全域 CSS**（`src/App.css` + `src/index.css`），無 CSS Modules、無 Tailwind；既有元件如 `DeviceList` / `FirmwareList` 使用 `.panel` 等 class，`table` 已有 `overflow-wrap: anywhere; word-break: break-word;` 處理長字串。
- 既有規則 `sortFirmwareByReleaseDateDesc`、`computeFirmwareStatus`（`src/lib/firmware.ts`）與 `buildIotaObjectUrl`（`src/iota.ts`）不得修改行為。

## Goals

- 每筆 firmware 為**獨立視覺區塊**，欄位有 label + value 清楚分隔，區塊間有 spacing。
- Responsive：desktop / tablet / mobile 皆無整頁水平溢出；不固定整區寬度。
- 長 `object_id`（如 66 字元 hex 字串）不撐爆版面。
- IOTA link 主要文案為短文字，`href` contract 不變。
- 不改 `Latest`/`Available` 判定、不改 version 顯示值、不改資料來源。
- Empty state 正常、不產生空 card。

## Non-Goals

- 不修改後端、DB、`GET /api/customer/{id}/firmware` API contract、IOTA、Move、ESP32、mTLS、Nginx、Manufacturer 程式。
- 不實作 Devices API / Update API / Update Button。
- 不引入新的 CSS framework（Tailwind 等）；沿用既有全域 CSS 風格。
- 不重寫 `lib/firmware.ts`、`iota.ts`、`types.ts`。

## Decisions

### D1: 每筆 firmware 改為 Card + Definition List 結構

- 每筆 `<li>` 改為卡片區塊（例如 `<article data-testid="firmware-record">` 包在 `<li>` 內，或直接把 `<li>` 當 card），內部用 `<dl>` / 明確 label 對：
  - `Version` → `firmware_version`（原值）
  - `Status` → `Latest` / `Available`（沿用 `computeFirmwareStatus`）
  - `Device Type` → `device_type`
  - `Manufacturer` → `manufacturer_name`
  - `Size` → `firmware_size`（可維持 `toLocaleString()` bytes 或 KB/MB 顯示，屬純顯示層）
  - `Release Date` → readable（沿用既有 `formatReadableReleaseDate`）
  - `Object ID` → `object_id`（完整值，加長字串換行 class）
  - `IOTA Explorer` → 短文案 link（`View on IOTA Explorer`），`href` 依 `buildIotaObjectUrl`
- **Reason:** 满足「每筆獨立區塊 + 欄位 label 清楚 + 不黏連」且最符合現有元件語意（每筆 = 一個 listitem 的 card）。
- **Alternative considered:** 用 `<table>` 呈現全部 records → 但欄位固定 8 列、mobile 會需水平捲動且一筆一行較難與「每筆獨立區塊」視覺區隔；card + dl 較直覺。

### D2: Responsive 布局

- 列表容器：`width: 100%`（不固定 px 寬），`display: grid; gap: 16px;` 桌面可 `grid-template-columns: repeat(auto-fit, minmax(320px, 1fr))` 或單欄皆可；tablet / mobile 單欄，欄位行 `display: flex; flex-wrap: wrap; justify-content: space-between; gap: ...` 或 `<dl>` 預設 block 排法皆可。
- 重點：**不**使用 `width: 1000px;` / `min-width: 1000px;` 等固定寬；**不**讓任何欄位 nowrap 撐寬。
- **Reason:** 滿足 desktop / tablet / mobile 三寬度。

### D3: 長 Object ID 換行

- Object ID value 加 dedicated class（例如 `.fw-object-id-value`），CSS 使用 `overflow-wrap: anywhere; word-break: break-word;`（與專案既有 `th, td` 長字串處理一致）；container 維持 `min-width: 0` / `width: 100%` 避免 grid 撐爆。
- 測試面：可用 class 存在性 + 該 value 完整 `object_id` 文字仍在 DOM（不截斷）來驗證。
- **Reason:** 長 hex 字串無空白，`word-break` 單獨不一定在所有瀏覽器生效，`overflow-wrap: anywhere` 為較強保證；兩者一起使用。

### D4: IOTA link 短文案

- `<a>` 文字改為固定短文案 `View on IOTA Explorer`（不再以完整 `object_id` 或完整 URL 當顯示文字）。
- `href` = `buildIotaObjectUrl(firmware.object_id)`（不變）；`target="_blank"`、`rel="noopener noreferrer"` 維持。
- **Reason:** 不把超長 URL / object_id 當主要顯示文字；contract 不變。

### D5: 不改既有判定 / 排序 / 資料來源

- `sortFirmwareByReleaseDateDesc(firmwares)` 排序、`computeFirmwareStatus(sorted, firmware)` 判定維持原樣；version 顯示維持原值（`456`、`123`、`v0.0.2`...）不做 parse / compare。
- **Reason:** 本 change 為純 UI 呈現層修正。

### D6: Empty state

- `firmwares.length === 0`：維持顯示 `No firmware history found.`（`data-testid="firmware-history-empty"`），**不**渲染任何 record card / 空 `<li>`。
- **Reason:** 與既有行為一致，避免版面產生空 card。

## Test Strategy

- 更新 `FirmwareHistory.test.tsx` 新增 / 調整 T1–T7：
  - T1：至少 2 筆 firmware，每筆有自己 record/container（例如 `data-testid="firmware-record"` 數量 = records 數）。
  - T2：DOM 中存在各 label（Version / Status / Device Type / Manufacturer / Size / Release Date / Object ID / IOTA Explorer）。
  - T3：完整長 `object_id`（66 字元）value 完整存在於 DOM（不截斷）、IOTA `href` 正確；長字串處理 class 存在。
  - T4：link 文案為 `View on IOTA Explorer`、`href` / `target` / `rel` 正確。
  - T5：`release_date` 最大者顯示 `Latest`、其餘 `Available`（reuse 既有斷言）。
  - T6：`firmwares = []` → `No firmware history found.`，且無 `firmware-record` card。
  - T7：responsive / class 結構：record 容器 class 存在、object_id 長字串 class 存在、link 文案非超長 URL。
- 既有 `Dashboard.test.tsx`、`App.firmwareHistory.test.tsx` 不需改（它們以 `firmware-history` testid + listitem 斷言；T1–T7 調整集中在 `FirmwareHistory.test.tsx`，若把 `<li>` 改為 `<article data-testid="firmware-record">` 包在 `<li>` 內，既有 listitem 斷言仍成立）。
