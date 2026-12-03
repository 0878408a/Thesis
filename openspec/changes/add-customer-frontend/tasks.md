# Tasks

## 1. 專案初始化

- [ ] 1.1 建立 `thesis/frontend/customer/` 目錄，建立 `package.json`、`vite.config.ts`、`vitest.config.ts`、`tsconfig.json`、`tsconfig.app.json`、`tsconfig.node.json`（內容仿 Manufacturer Frontend，改 name 為 `customer`）；執行 `npm install` 成功且 `npm run dev` 可啟動空白頁面
- [ ] 1.2 建立 `src/main.tsx`、`src/index.css`、`src/test-setup.ts`（內容仿 Manufacturer Frontend）；執行 `npx vitest run` 通過

## 2. Mock 資料與 Contract

- [ ] 2.1 建立 `src/mock/devices.ts` 與 `src/mock/firmware.ts`，依 spec 中 Mock Contract 定義 mock response shape（`devices` 含 `manufacturer_id`、`manufacturer_name`、`device_type`、`current_firmware_version`、`update_method`；`firmware` 含 `object_id`、`manufacturer_id`、`manufacturer_name`、`device_type`、`firmware_version`、`firmware_size`、`release_date`，**不含** `is_latest`、`mac_address`、`ip_address`）；以 `node -e` 載入驗證欄位完整
- [ ] 2.2 建立共用的 API 常數與 type（例如 `src/api.ts` 或放在各 mock 檔中），定義 `CUSTOMER_ID` 固定值與 fetch URL helper（`getDevicesUrl`、`getFirmwareUrl`）；以 TypeScript 編譯（`npx tsc --noEmit`）通過

## 3. TDD：Device List

- [ ] 3.1 先寫 `src/components/DeviceList.test.tsx`：測試「顯示裝置資料（device_type、manufacturer_name、current_firmware_version、update_method）」「空清單顯示 No devices found」「fetch 失敗顯示錯誤」三個場景，執行測試確認 fail
- [ ] 3.2 實作 `src/components/DeviceList.tsx`（fetch mock URL、渲染表格、loading / error / empty 狀態），執行 `npx vitest run DeviceList` 全部通過
- [ ] 3.3 Refactor `DeviceList.tsx`：抽出 loading / error 顯示的共用样式（沿用 `panel` / `panel-header` CSS class），重跑測試維持通過

## 4. TDD：Firmware 判定純函式（lib/firmware.ts）

- [ ] 4.1 先寫 `src/lib/firmware.test.ts`：測試 `findLatestByReleaseDate`（同 device_type 依 `release_date` 最大者為準）、`isCurrent`（`firmware_version` 等於裝置 current）、`countNonCurrent`（已知中非 current 的筆數）；**不**測試任何 `parseVersion` / `compareVersions`，執行測試確認 fail
- [ ] 4.2 實作 `src/lib/firmware.ts`（`findLatestByReleaseDate`、`isCurrent`、`countNonCurrent`；**不含**版本名稱解析或比較函式），執行測試全部通過
- [ ] 4.3 Refactor：確認純函式無 side effect、型別安全，`Latest` 判定只依 `release_date`，重跑測試維持通過

## 5. TDD：IOTA 超連結（src/iota.ts）

- [ ] 5.1 先寫 `src/iota.test.ts`：測試 `buildIotaObjectUrl("0xabc")` 回傳 `IOTA_TESTNET_EXPLORER_BASE + "/object/0xabc"`，確認 base URL 來自集中常數，執行測試確認 fail
- [ ] 5.2 實作 `src/iota.ts`（`IOTA_TESTNET_EXPLORER_BASE` 常數與 `buildIotaObjectUrl` 純函式），執行測試全部通過
- [ ] 5.3 確認 Testnet host 已與後端 / 產品確認（若未確認，標記為 Open Question，不阻塞本 change）

## 6. TDD：Firmware List（含多版本呈現與 IOTA 連結）

- [ ] 6.1 先寫 `src/components/FirmwareList.test.tsx`：測試
  - 「顯示多筆 firmware versions（v1.12、v1.11、v1.10）全數呈現，不只有 Latest」
  - 「`Current` 標記（等於裝置 current_firmware_version 的 version）」
  - 「`Latest` 標記（同 device_type 依 release_date 最大者）」
  - 「無紀錄顯示 No firmware records found」
  - 「NTP 時間格式化為 Asia/Taipei」
  - 「`object_id` 是 `<a>` element，`href` 指向 `buildIotaObjectUrl(object_id)` 回傳的 IOTA Testnet URL」
  - 「`<a>` 同時具有 `target="_blank"` 與 `rel="noopener noreferrer"`」
  執行測試確認 fail
- [ ] 6.2 實作 `src/components/FirmwareList.tsx`（fetch mock URL、`formatReleaseDate`、表格渲染、import `lib/firmware` 與 `iota` 推導 Current / Latest / 超連結），執行 `npx vitest run FirmwareList` 全部通過
- [ ] 6.3 Refactor `FirmwareList.tsx`：確認 `formatReleaseDate`、Current / Latest 推導、IOTA 超連結邏輯與 Manufacturer Frontend 一致，重跑測試維持通過

## 7. TDD：Update Status（多版本語義）

- [ ] 7.1 先寫 `src/components/UpdateStatus.test.tsx`：測試
  - 「顯示該裝置 `current_firmware_version`」
  - 「同 device_type 依 release_date 最大者顯示 `Latest` 標記」
  - 「顯示 `Known versions 數` 與 `非 Current versions 數`（非 Current = 已知中 firmware_version 不等於 current 的筆數，不包含『只有 Latest 可選』限制）」
  - 「無對應 device_type 紀錄時顯示 No firmware records」
  執行測試確認 fail
- [ ] 7.2 實作 `src/components/UpdateStatus.tsx`（接收 devices 與 firmware props，import `lib/firmware` 推導 Current / Latest / 數量），執行 `npx vitest run UpdateStatus` 全部通過
- [ ] 7.3 Refactor `UpdateStatus.tsx`：確認推導邏輯集中在 `lib/firmware` 純函式，Latest 判定只依 release_date，重跑測試維持通過

## 8. TDD：Dashboard

- [ ] 8.1 先寫 `src/components/Dashboard.test.tsx`：測試「顯示裝置總數 / 已知 firmware 數 / 每個裝置 current / 依 release_date 最大的 Latest 標記」「載入失敗顯示錯誤」，執行測試確認 fail
- [ ] 8.2 實作 `src/components/Dashboard.tsx`（組合 DeviceList + FirmwareList + UpdateStatus 的總覽數字，import `lib/firmware` 與 `iota`），執行 `npx vitest run Dashboard` 全部通過
- [ ] 8.3 Refactor `Dashboard.tsx`：確認數字推導邏輯集中於 `lib/firmware` 純函式（Latest 只依 release_date），重跑測試維持通過

## 9. App 整合

- [ ] 9.1 建立 `src/App.tsx`（仿 Manufacturer `App.tsx` 的 `dashboard-shell` + `topbar` + `content` 結構，固定 `CUSTOMER_ID`，渲染 Dashboard），執行 `npm run dev` 確認頁面渲染
- [ ] 9.2 建立 `src/App.css`（仿 Manufacturer `App.css`，調整 eyebrow 文字為 Customer Portal），執行 `npm run build` 成功
- [ ] 9.3 建立 `src/App.test.tsx`：測試 App 渲染後顯示 Dashboard，並 mock 掉子 component（仿 Manufacturer `App.test.tsx` 的 `vi.mock` 模式），執行 `npx vitest run App` 通過

## 10. 最終驗證

- [ ] 10.1 執行 `npm test`（全部 Vitest 測試，包含 `lib/firmware` 的 `findLatestByReleaseDate` / `isCurrent` / `countNonCurrent`、`iota` 的 `buildIotaObjectUrl`、`FirmwareList` 的 IOTA 超連結 5 項斷言；確認**無**任何 `parseVersion` / `compareVersions` 測試）與 `npm run build`，確認全部通過、無 TypeScript 錯誤
- [ ] 10.2 確認 `thesis/frontend/manufacturer/`、`thesis/customer_agent/`、`thesis/manufacturer_agent/`、Nginx、DB schema、mTLS 憑證未被修改（`git status` 無這些路徑的改動）
