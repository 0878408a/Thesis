# Design

## Context

- Manufacturer Frontend 已完成，採用 React 19 + TypeScript + Vite + Vitest + React Testing Library + 純 CSS，無 CSS 框架、無 API service 層，`fetch` 直接寫在 component 內。
- Customer Agent 目前只有 ESP32 / Telegram 使用的端點，沒有給人類前端使用的 query API。
- 本 change 只建立前端骨架與 UI，所有資料來源皆為 mock fetch；未來 Backend Query API 實作後，只需替換 mock 的 URL 與 response mapping。

## Goals / Non-Goals

**Goals:**
- 建立 `thesis/frontend/customer/` 專案，結構與 Manufacturer Frontend 對稱。
- 實作 Dashboard、Device List、Firmware List、Update Status 四個 panel。
- Firmware List 展示 Customer Agent 已知的**所有** firmware versions（不只最新），並區分 `Current`、`Latest`，且 `object_id` 以 IOTA Testnet Explorer 超連結呈現。
- 定義 mock contract，讓 TDD 可以在無後端環境下進行。
- 測試完全使用 mock，不連接到真實 Customer Agent、IOTA、ESP32、DB。

**Non-Goals:**
- 不實作任何 Customer Agent 端點。
- 不修改 `customer_agent/`、`manufacturer_agent/`、`manufacturer_client/`。
- 不修改 DB schema、mTLS 憑證、Nginx 配置。
- 不建立 Login / Authentication / Authorization / Customer switching / URL parameter 機制。第一階段以固定 `customer_id` 進入；這些功能若未來需要，視為獨立 change。
- 不支援多 customer 切換（目前假設單一 customer 視角）。
- 不新增 dedicated update status API。

## Decisions

### 架構原則：DB schema 與 API contract 分離

- **DB schema 是 Backend implementation detail**：`customer_device`、`firmwaremetadata`、`manufacturer` 等 table 結構屬於後端實作，不直接等同於 Frontend 需要的資料。
- **API contract 是 Frontend 需要的最小資料集合**：只把 UI / business logic 實際用到的欄位放進 mock contract，不為了與 DB 1:1 對齊而多放欄位。
- 因此 `ip_address`、`mac_address` 等 DB 欄位若 UI 未使用，**不放進 contract**。
- `manufacturer_name` 保留在 contract 中：由未來 Backend JOIN `manufacturer` table 後一併回傳，**Frontend 不自行由 `manufacturer_id` 推導**。
- 更新狀態（Latest 標記、非 Current versions 數）由 Frontend 依 `firmware.release_date` 排序與 `device.current_firmware_version` 比對自行推導，**不依賴 `is_latest` 欄位、不依 `firmware_version` 名稱解析或比較、不使用 dedicated API**。`Latest` 只依 `release_date` 最大者判定，僅為視覺提示，不代表只有 Latest 可選。

### 1. 專案結構仿 Manufacturer Frontend

- 新增 `thesis/frontend/customer/`，目錄結構：
  ```
  thesis/frontend/customer/
    package.json
    vite.config.ts
    vitest.config.ts
    tsconfig.json
    tsconfig.app.json
    tsconfig.node.json
    src/
      main.tsx
      App.tsx
      App.css
      index.css
      test-setup.ts
      components/
        Dashboard.test.tsx
        Dashboard.tsx
        DeviceList.test.tsx
        DeviceList.tsx
        FirmwareList.test.tsx
        FirmwareList.tsx
        UpdateStatus.test.tsx
        UpdateStatus.tsx
      lib/
        firmware.ts          # Latest / Current 判定純函式（findLatestByReleaseDate / isCurrent / countNonCurrent）
        firmware.test.ts    # 上述純函式的單元測試
      mock/
        devices.ts
        firmware.ts
      iota.ts               # IOTA_TESTNET_EXPLORER_BASE 常數與 buildIotaObjectUrl(objectId)
    public/
      favicon.svg
  ```

**Reason:** 與 Manufacturer Frontend 完全對稱，方便 review 與未來維護；避免引入新的工程模式。

### 2. Mock 策略：以 `vi.mock` 攔截 `global.fetch`

- 每個 component 測試中，以 `vi.mock` 替換 `global.fetch`，模擬 200 / 404 / 500 三種回傳。
- 不建立獨立 mock service worker（如 MSW），因為 Manufacturer Frontend 未使用，保持工程一致性。

**Reason:** 與 Manufacturer Frontend 的 `FirmwareHistory.test.tsx`、`App.test.tsx` 測試模式完全一致，降低學習成本。

### 3. Customer ID 以固定值寫入

- 本階段以固定 `customer_id` 寫入 component（例如 `3e01e6a7-1c25-4a5e-97c5-92ec5abfd10c`），模擬單一顧客視角。
- **不**加入 Login、Authentication、Authorization、Customer switching 或 URL parameter。
- 這些功能若未來需要，視為獨立 change，不在本 change 範圍。

**Reason:** 明確切割 scope；本 change 專注於 UI 與 mock contract，認證機制獨立規劃。

### 4. Firmware versions 多版本呈現，Current / Available / Latest 分層

- Customer Agent 的原始設計是：Manufacturer 發布 firmware → Customer Agent 從 DLT / metadata 得知新 firmware → 若該 version 尚不存在於 Customer 端已知 firmware DB / metadata → 觸發推送 / 更新處理。
- 因此 Customer Frontend **不是**「只能更新最新版」的 UI。Frontend 只展示 Customer Agent 已知的多筆 firmware versions。
- 前端呈現的標籤：
  - `Current`：與裝置 `current_firmware_version` 相等的 version。
  - `Available`：所有已知 versions 都可呈現；**沒有**「只有 Latest 可選」的限定。
  - `Latest`：依 `release_date` 最大者標記，僅為視覺提示（不依 `firmware_version` 名稱判斷）。
- 不實作選擇 / 觸發更新 action；更新觸發仍是 Backend 負責。
- 不新增 dedicated mock endpoint 顯示更新狀態。
- `lib/firmware.ts` 只含 `findLatestByReleaseDate` / `isCurrent` / `countNonCurrent` 純函式，**不含** `parseVersion` / `compareVersions`。

**Reason:** 與 Customer Agent 原有 DLT 偵測與推送流程一致；避免把 Backend 決策邏輯搬到 Frontend。

### 5. 不依版本名稱推斷新舊；Latest 只依 release_date

- Frontend **不實作** `parseVersion` / `compareVersions` 等版本解析或比較函式，也**不**假設不同廠商 firmware version 命名有一致格式或可排序性。
- `firmware_version` 僅以原文顯示；Frontend 不對其做大小、先後、格式合法性判斷。
- `Latest` 的唯一判定依據是「同 `device_type` 中 `release_date` 最大者」。
- 由於上鏈時間延遲等因素，同 `device_type` 中 `release_date` 重複的機率近乎為零，因此**不需要**版本名稱比較、numeric components 解析或平手排序機制。
- `Latest` 只為視覺標記，**不**代表其他非 Current 版本不可選；其他已知版本仍可列為 Available。

**Reason:** 避免跨廠商 version 命名不一致造成的排序錯誤；新舊判定完全交給 `release_date`，與 Customer Agent 上鏈時間戳記一致，邏輯最簡且可測試。

### 6. IOTA Testnet Explorer 超連結

- 每筆 firmware 的 `object_id` 以 `<a>` 超連結呈現，導向 IOTA Testnet Explorer 的 Object 頁面。
- Base URL 集中管理（例如 `src/iota.ts` 的 `IOTA_TESTNET_EXPLORER_BASE`），component 不直接硬編 host。
- URL 組合方式：`{base}/object/{object_id}`。
- 必須 `target="_blank"` 與 `rel="noopener noreferrer"`。
- 測試**不需要**實際連線 IOTA；只驗證 `<a>` element 的 `href`、`target`、`rel`。
- 必須指向 Testnet（`api.testnet.iota.cafe` 使用的 Testnet），不可指向 Mainnet。

**Reason:** 讓 customer 可追溯 firmware 上鏈紀錄；集中管理 base URL 避免散落在多個 component。

### 7. NTP 時間格式化沿用 Manufacturer 模式

- `firmware_size` 以 bytes 顯示；`release_date` 以 NTP timestamp 轉換為 Asia/Taipei 字串。
- 複製 Manufacturer Frontend 的 `formatReleaseDate` 邏輯到 Customer Frontend。

**Reason:** 兩邊後端皆使用 NTP timestamp，格式化邏輯應一致。

## Risks / Trade-offs

- [Mock contract 與未來後端不一致] → 在 spec 中明確定義 mock response shape，未來後端 `customer-query-api` change 必須對齊此 contract；若後端實作時有調整，需同步更新 mock。
- [固定 customer_id 無法展示多顧客] → 本階段明確標記為限制；Login / Authentication / Authorization / Customer switching 若未來需要，視為獨立 change 處理。
- [前端推導 update status 可能與後端實際狀態不同步] → 目前推導邏輯與 `query.py` 一致，風險可接受；若未來需要精確狀態，再另開 change 加入 dedicated endpoint。
- [DB schema 被誤當作 API contract] → 在 spec 與 design 中明確定義「DB schema ≠ API contract」原則，mock contract 只含 UI 實際使用的欄位，避免未來後端實作者直接照 DB 欄位 dump。
- [跨廠商 version 命名不一致造成排序錯誤] → 本 change **不實作**版本名稱解析 / 比較；`Latest` 與所有新舊判定只依 `release_date`，`firmware_version` 僅以原文顯示，邏輯最簡且不受命名格式影響。
- [IOTA 超連結硬編散落在 component] → 以 `src/iota.ts` 集中管理 `IOTA_TESTNET_EXPLORER_BASE` 與 `buildIotaObjectUrl`，component 只 import 使用，未來換 host 只需改一處。

## Migration Plan

- 純新增目錄，無既有 code 需要 migrate。
- Rollback：刪除 `thesis/frontend/customer/` 即可。

## Open Questions

- 未來 Customer Agent 的 query API 是否會走 5001 public 端？（不影響本 change，但影響未來 proxy 設定。）
- IOTA Testnet Explorer 的確切 host 是哪一個？（`https://explorer.iota.cafe` 或其他？需與後端確認；本 change 以 `src/iota.ts` 集中管理 base URL，host 確認後只改一處。）
