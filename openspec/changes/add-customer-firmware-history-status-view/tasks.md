# Tasks

## 1. 純函式：release_date 排序 + Latest/Available 判定（lib/firmware.ts）

- [x] 1.1 新增 TDD 測試（RED）：`sortFirmwareByReleaseDateDesc` — (a) 依 `release_date DESC` 排序、不修改原 array；(b) 輸入未排序時輸出依 `release_date DESC`；(c) **version 順序與 release_date 不一致時，仍依 release_date 排序**（T2/T3 反直覺）。
- [x] 1.2 新增 TDD 測試（RED）：`computeFirmwareStatus(firmwares, target)` — (a) `release_date` 最大者 → `'Latest'`；(b) 其餘 → `'Available'`；(c) **相同 version 不同 release_date 仍以 release_date 判定**（T4）；(d) 絕不讀 `firmware_version`。
- [x] 1.3 實作 `lib/firmware.ts`：新增 `sortFirmwareByReleaseDateDesc`、`computeFirmwareStatus`（不修改原 array、不看 version）。跑 `npx vitest run src/lib/firmware.test.ts` 轉 GREEN。

## 2. FirmwareHistory 元件（components/FirmwareHistory.tsx + 測試）

- [x] 2.1 新增 TDD 測試（RED）：`FirmwareHistory` — (a) 渲染全部 records（T5/T6/T7：version、manufacturer_name、device_type、firmware_size 顯示正確）；(b) `release_date` 顯示為 readable 字串（T8）；(c) `object_id` 顯示 + IOTA link `href`/`target`/`rel` 正確（T9/T10）；(d) `Latest`/`Available` 依 `release_date` 顯示（T2/T3/T4）；(e) `firmwares=[]` → `No firmware history found.`（T11）。
- [x] 2.2 實作 `components/FirmwareHistory.tsx`：接收 `firmwares: FirmwareRecord[]`，用 `sortFirmwareByReleaseDateDesc` 排序、`computeFirmwareStatus` 標 `Latest`/`Available`、重用 `formatReleaseDate` 與 `buildIotaObjectUrl`。跑 `npx vitest run src/components/FirmwareHistory.test.tsx` 轉 GREEN。

## 3. Dashboard 整合（components/Dashboard.tsx + 測試）

- [x] 3.1 新增 TDD 測試（RED）：`Dashboard` — (a) `devices=[]` 且 `firmwares` 有 9 筆時，`Known Firmware 9` 與 Firmware History 仍顯示（T1）；(b) Devices API 失敗情境下 Firmware History 不消失（T15）。
- [x] 3.2 修改 `Dashboard.tsx`：在既有 device-specific `FirmwareList` 區塊**旁**加入 `<FirmwareHistory firmwares={firmwares} />`（不取代 `FirmwareList`）。跑 `npx vitest run src/components/Dashboard.test.tsx` 轉 GREEN。

## 4. App 整合測試（T12/T13/T14/T15）

- [x] 4.1 新增/更新 `App.firmwareHistory.test.tsx` 測試：firmware 500 → Load Error（T12）；firmware network reject → Load Error（T13）；firmware invalid JSON → Load Error（T14）；devices fail + firmware success → Firmware History 仍顯示（T15）。確認 RED 後依 `fix-customer-firmware-load-error` 已實作的分離載入邏輯，這些應已綠（若未綠僅補 UI 斷言，不改 App.tsx 載入邏輯）。
- [x] 4.2 跑 `npx vitest run src/App.test.tsx` 全綠。

## 5. 最終驗證

- [x] 5.1 `npx openspec validate add-customer-firmware-history-status-view --strict` 通過。
- [x] 5.2 `npx vitest run --pool=threads` 全綠（既有 + 新增）。
- [x] 5.3 `npm run build`（`tsc -b && vite build`）成功、無 TypeScript 錯誤。

## 6. UI Integration 手動驗證

- [x] 6.1 `npm run dev` 啟動，確認 Dashboard 顯示 `Known Firmware 9` + Firmware History 依 `release_date DESC` 排序（首筆 `Latest`、其餘 `Available`）、IOTA link 正確；_devices 區顯示 `No devices found.` 但 Firmware History 正常_。
