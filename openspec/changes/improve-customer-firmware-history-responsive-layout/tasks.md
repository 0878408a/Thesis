# Tasks

## 1. TDD RED：新增 / 調整 UI layout 測試（FirmwareHistory.test.tsx）

- [x] 1.1 新增 T1：≥ 2 筆 firmware 各有獨立 record 區塊（`data-testid="firmware-record"` 數量 = records 數；每筆欄位在自己區塊內）→ 確認目前 UI 因無 record 區塊而 RED。
- [x] 1.2 新增 T2：各欄位 label（Version / Status / Device Type / Manufacturer / Size / Release Date / Object ID / IOTA Explorer）存在於 DOM；`firmware_version` 原值顯示（不 parse）→ 確認目前無 label 而 RED。
- [x] 1.3 新增 T3：完整長 `object_id`（`0x14124049c5f96cb42ea512f0bae19bd725cfdca3cf5c4ae6eec5075c56883c80`）完整存在於 DOM（不截斷）+ 長字串換行 class 存在 + IOTA `href` 正確 → 確認 RED。
- [x] 1.4 新增 T4：IOTA link 文案為 `View on IOTA Explorer`、`href` / `target` / `rel` 正確 → 確認目前以完整 object_id 當 link 文字而 RED。
- [x] 1.5 T5：reuse 既有 `Latest` / `Available` 斷言（max `release_date` → `Latest`、其餘 → `Available`），不重寫判定。
- [x] 1.6 新增 T6：`firmwares = []` → `No firmware history found.` 且無 `firmware-record` card。
- [x] 1.7 新增 T7：responsive / 結構 class 存在（record 區塊 container class、object_id 長字串 class、link 短文案）；不引入大型 UI testing framework。

## 2. TDD GREEN：最小 UI 修改使測試通過

- [x] 2.1 修改 `FirmwareHistory.tsx`：每筆 firmware 改為獨立 record 區塊（card / `<dl>` label-value 對），欄位加 label；`data-testid="firmware-record"`；IOTA link 短文案 `View on IOTA Explorer`；`object_id` 值加長字串換行 class；維持 `sortFirmwareByReleaseDateDesc` + `computeFirmwareStatus` 既有行為；empty state 維持 `No firmware history found.`。
- [x] 2.2 修改 CSS（`src/App.css` 或既有樣式）：record 區塊 / 欄位的 spacing、label-value 排版、responsive（`width: 100%` / `grid` / `flex-wrap`，不固定大寬度）、`object_id` 值 `overflow-wrap: anywhere; word-break: break-word;` + container `min-width: 0`。
- [x] 2.3 跑 `npx vitest run --pool=threads src/components/FirmwareHistory.test.tsx` 轉 GREEN。

## 3. REFACTOR：整理 CSS / component structure

- [x] 3.1 class 命名一致（沿用既有 `fw-*` / panel 風格）、去除重複 markup；不改變功能、不改變 `Latest`/`Available` 判定、不改 version 顯示。
- [x] 3.2 確認 `Dashboard.test.tsx`、`App.firmwareHistory.test.tsx` 既有測試仍全綠（它們依 `firmware-history` testid 與 listitem 斷言；若 `<li>` 結構保留則不需改）。

## 4. 最終驗證

- [x] 4.1 `npx vitest run --pool=threads` 全綠（既有 + 新增）。
- [x] 4.2 `npm run build` 成功、無 TypeScript 錯誤。
- [x] 4.3 `npx openspec validate improve-customer-firmware-history-responsive-layout --strict` 通過。

## 5. UI 手動驗證（npm run dev）

- [ ] 5.1 Desktop 寬度：Firmware cards / rows 欄位（Version、Status、Device Type、Manufacturer、Size、Release Date、Object ID、Explorer）清楚分隔、無黏連。
- [ ] 5.2 Narrow viewport / Mobile：無整頁水平溢出；`object_id` 不撐爆 layout；欄位自然換行；Explorer link 不撐爆 layout；cards 仍易讀。
- [ ] 5.3 Empty state（若可模擬）：`No firmware history found.` 版面正常、無空 card。

## 6. 範圍確認

- [x] 6.1 確認未修改：Customer Agent backend、DB、`/api/customer/{customer_id}/firmware` API contract、IOTA、Move、ESP32、mTLS、Nginx、Manufacturer Agent / Client；未實作 Devices / Update API；未改 `sortFirmwareByReleaseDateDesc` / `computeFirmwareStatus` 行為；未做 version parsing / sorting / comparison。
- [x] 6.2 不 `git commit`、不 `git push`。
