# Proposal

## Why

Customer 端目前沒有任何給人類使用者使用的網頁界面。Customer Agent 僅提供 ESP32 與 Telegram Bot 使用的端點，客戶無法透過瀏覽器直接查看自己的裝置、韌體版本與更新狀態。此變更要建立 Customer Frontend 的第一階段 UI，讓客戶端有與 Manufacturer Portal 對稱的可視化入口，且開發過程完全以 TDD 與 mock API 進行，不依賴真實 Backend、IOTA、ESP32 或資料庫。

## What Changes

- 新增 `thesis/frontend/customer/` 專案，沿用 Manufacturer Frontend 的 React 19 + TypeScript + Vite + Vitest + React Testing Library + 純 CSS 技術棧。
- 建立 Customer Portal 第一階段 UI：
  - Dashboard（顧客端總覽）
  - Device List / Device Status（顯示顧客名下的裝置清單與狀態）
  - Firmware Information / History（顯示 Customer Agent 已知的**多個** firmware versions，區分 Current / Available / Latest；Latest 只依 `release_date` 最大者標記，不限定只有 Latest 可選）
  - Firmware Update Status（顯示裝置目前的 firmware、已知 versions 數、非 Current 的 versions 數、Latest 標記）
- 定義 **Mock Contract**：所有資料來源皆為前端內的 mock fetch，模擬未來 Backend Query API 的 response shape。Mock contract 只包含 UI 實際需要的欄位，不與 DB schema 1:1 對齊。Firmware mock 必須包含 `object_id`，UI 將其顯示為 IOTA Testnet Explorer 的 Object 頁面超連結（`<a>`、`target="_blank"`、`rel="noopener noreferrer"`，base URL 集中管理）。
- **不實作** Customer Agent Query API。所有「未來需要的 API」只在 OpenSpec 中定義 contract，不在本 change 中建立後端。
- 第一階段以固定 `customer_id` 進入，不加入 Login / Authentication / Authorization / Customer switching / URL parameter。這些功能若未來需要，視為獨立 change。
- Firmware List 顯示 Customer Agent 已知的**多個** Firmware Version，並區分 Current / Available / Latest；`Latest` 只依 `release_date` 最大者標記，**不**代表其他版本不可選。
- 每筆 Firmware 的 `object_id` 在 UI 中必須以 `<a>` 超連結指向 IOTA Testnet Explorer 的 Object 頁面（`target="_blank"`、`rel="noopener noreferrer"`，base URL 集中管理）。
- **不實作**版本名稱解析或前後比較（無 `parseVersion` / `compareVersions`）。Frontend 不假設不同廠商 firmware version 命名有一致格式或可排序性，也不依版本名稱推斷新舊；新舊判定完全以 `release_date` 為準。
- 不修改 `customer_agent/`、`manufacturer_agent/`、`manufacturer_client/`、DB schema、mTLS 憑證、Nginx 配置。
- 測試使用 Vitest + `@testing-library/react` + `vi.mock` mock `global.fetch`，與 Manufacturer Frontend 測試模式一致。

## Capabilities

### New Capabilities

- `customer-frontend`: Customer Portal 的 UI、資料展示、mock API contract、TDD 測試架構。

### Modified Capabilities

- 無。本 change 不修改任何現有 spec。

## Impact

- 影響範圍：`thesis/frontend/customer/`（新增目錄）。
- 不影響：`thesis/customer_agent/`、`thesis/manufacturer_agent/`、`thesis/manufacturer_client/`、`thesis/frontend/manufacturer/`、DB schema、mTLS、Nginx。
- 未來後端 `customer-query-api` change 實作時，本 change 的 mock contract 即為對齊依據。
