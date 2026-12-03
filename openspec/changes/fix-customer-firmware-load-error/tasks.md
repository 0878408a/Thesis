# Tasks

## 1. 更新既有 App.test.tsx（配合分離載入）

- [x] 1.1 更新 `src/App.test.tsx` 既有 3 個測試：`renders Dashboard on mount when fetch succeeds`（mock 順序改為 firmware 先、devices 後）、`displays Customer Portal eyebrow text`、`shows error state when API fails (no mock fallback)`。以 `npx vitest run src/App.test.tsx` 確認全綠。

## 2. 新增 TDD 測試（RED → GREEN）

- [x] 2.1 新增測試 T1：firmware 200 + devices 200 → Dashboard 顯示 firmware records、無 Load Error。
- [x] 2.2 新增測試 T2：firmware 200 + devices 404 → Firmware Dashboard 仍正常顯示、無 Load Error（不進 error state）。
- [x] 2.3 新增測試 T3：firmware 500 → Load Error（不被吃掉）。
- [x] 2.4 新增測試 T4：firmware `fetch()` reject（network error）→ Load Error。
- [x] 2.5 新增測試 T5：firmware `response.json()` reject（invalid JSON）→ Load Error、不偽裝成功。
- [x] 2.6 先跑 `npx vitest run src/App.test.tsx` 確認新測試 RED（失敗），再實作後轉 GREEN。

## 3. 實作 App.tsx 分離載入（最小修改）

- [x] 3.1 修改 `src/App.tsx` `load()`：firmware 與 devices 分離 fetch；firmware 失敗 → `error` state；devices 失敗 → `devicesUnavailable = true`、不進 error；移除 `Promise.all` 綁定。
- [x] 3.2 `LoadState` 型別新增 `devicesUnavailable: boolean` 欄位（初始 `false`）。
- [x] 3.3 跑 `npx vitest run` 全綠（含既有 31 測試 + 新增 5 測試）。

## 4. 最終驗證

- [x] 4.1 `npx openspec validate fix-customer-firmware-load-error --strict` 通過。
- [x] 4.2 `npx vitest run` 全綠（既有 + 新增測試）。
- [x] 4.3 `npm run build`（`tsc -b && vite build`）成功、無 TypeScript 錯誤。
