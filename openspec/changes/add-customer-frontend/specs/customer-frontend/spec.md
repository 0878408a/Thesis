# Spec Delta

## Purpose

定義 Customer Portal 第一階段的 UI 行為、資料展示規則與 mock API contract，讓前端可在無真實後端的情況下完成 TDD 開發。

## 目前實際存在的 Customer Agent 端點（A 類，僅供參考，不在此 change 中修改）

以下端點存在於 `thesis/customer_agent/webhook.py`，本 change 不改變它們，且**不**把 `/download_firmware` 當作一般瀏覽器 Frontend API 使用：

| Endpoint | Method | 用途 | 本 change 是否使用 |
|---|---|---|---|
| `/register_device` | POST | ESP32 上線回報 IP，目前手動寫入 DB | 否（不在前端功能中） |
| `/report_update` | POST | ESP32 OTA 完成後回報版本 | 否（未來 query API 的資料來源之一） |
| `/download_firmware` | GET | 依 version 回傳 firmware binary，供 ESP32 OTA 使用 | 否（不作為瀏覽器 API） |
| `/webhook` | POST | Telegram Bot callback，觸發韌體下載與部署 | 否 |

## Frontend 未來需要的 Query API（B 類，僅定義資料需求，不實作）

以下 API 目前**不存在**於 Customer Agent，本 change 只在 mock contract 中定義 shape，作為未來 `customer-query-api` change 的對齊依據：

- `GET /api/customer/{customer_id}/devices` — 列出該 customer 的裝置清單
- `GET /api/customer/{customer_id}/firmware` — 列出該 customer 可用的 firmware 版本與歷史

### 架構原則：DB schema 與 API contract 分離

- DB schema（`customer_device`、`firmwaremetadata`、`manufacturer` 等 table）是 **Backend implementation detail**。
- API contract 是 **Frontend 實際需要的最小資料集合**。
- 不把 DB 所有欄位都暴露給 Frontend。
- 若某欄位 UI 未使用（例如 `ip_address`、`mac_address`），不放進 contract。
- Frontend 不自行由 `manufacturer_id` 推導 `manufacturer_name`；由 Backend JOIN `manufacturer` table 後一併回傳。
- Customer Agent 的「偵測新 Firmware 並推送 / 更新」是 **Backend 負責**（從 DLT / metadata 得知新 version，若 customer 端已知 firmware DB 中不存在該 version 即觸發更新處理）。**Frontend 不承接此推論、不實作更新 action**，Frontend 只展示 Backend 回傳的已知 firmware versions。
- Frontend 端顯示 Current / Available / Latest 三種標籤：
  - `Current`：等於裝置 `current_firmware_version` 的那筆。
  - `Available`：所有已知 firmware versions 都可被呈現（包括 Latest），**沒有只有 Latest 可選的限制**。
  - `Latest`：依 `release_date` 最大者標記，僅為視覺提示。
- **不**依 firmware 版本名稱推斷新舊。Frontend 不假設不同廠商 version 命名有一致格式或可排序性，也**不**實作版本解析或比較函式（無 `parseVersion` / `compareVersions`）；所有新舊 / 排序判定完全以 `release_date` 為準。
- `object_id` 必須保留在 firmware contract 中，並以 IOTA Testnet Explorer 的 Object 頁面超連結方式呈現。

## Mock API Contract（C 類）

### 裝置清單 Mock Response

前端以 `GET /mock/customer/{customer_id}/devices` 模擬：

```json
{
  "customer_id": "3e01e6a7-1c25-4a5e-97c5-92ec5abfd10c",
  "devices": [
    {
      "manufacturer_id": "123e4567-e89b-12d3-a456-426614174000",
      "manufacturer_name": "Acme Inc",
      "device_type": "esp32",
      "current_firmware_version": "v1.11",
      "update_method": "https"
    }
  ]
}
```

### 韌體清單 Mock Response

前端以 `GET /mock/customer/{customer_id}/firmware` 模擬：

```json
{
  "customer_id": "3e01e6a7-1c25-4a5e-97c5-92ec5abfd10c",
  "firmware": [
    {
      "object_id": "0xabc123...",
      "manufacturer_id": "123e4567-e89b-12d3-a456-426614174000",
      "manufacturer_name": "Acme Inc",
      "device_type": "esp32",
      "firmware_version": "v1.12",
      "firmware_size": 40960,
      "release_date": 3820540800
    },
    {
      "object_id": "0xdef456...",
      "manufacturer_id": "123e4567-e89b-12d3-a456-426614174000",
      "manufacturer_name": "Acme Inc",
      "device_type": "esp32",
      "firmware_version": "v1.11",
      "firmware_size": 40960,
      "release_date": 3820454400
    },
    {
      "object_id": "0x789...",
      "manufacturer_id": "123e4567-e89b-12d3-a456-426614174000",
      "manufacturer_name": "Acme Inc",
      "device_type": "esp32",
      "firmware_version": "v1.10",
      "firmware_size": 40000,
      "release_date": 3820368000
    }
  ]
}
```

### Latest 標記規則（無 dedicated mock endpoint）

- 依 `release_date` 最大者標記為 `Latest`。
- 由於上鏈時間延遲等因素，同 `device_type` 中 `release_date` 相同的重複情況機率近乎為零，因此**不需要**設計版本名稱比較、numeric components 解析或平手排序機制。
- `Latest` 只是視覺提示，**不代表**其他 versions 不可選；其他非 Current 的已知版本仍可列為 Available。
- Frontend **不實作**選擇 / 觸發更新的 action；更新觸發仍由 Customer Agent Backend 負責（偵測新 firmware 不在已知 DB 時推送 / 更新）。

### 版本呈現規則

每筆 firmware 在 UI 中同時可顯示：

- `Current`：若 `firmware_version` 等於該 device 的 `current_firmware_version`。
- `Latest`：若該筆 firmware 的 `release_date` 為同 device_type 中最大。
- 兩者皆無：該筆 firmware 仍呈現於清單中（屬於 Available），**不**被隱藏。

### IOTA Object 超連結規則

- 每筆 firmware 的 `object_id` 必須在 UI 中以 `<a>` 超連結呈現。
- 超連結 URL 由 Frontend 組合成 IOTA **Testnet** Explorer 的 Object 頁面：
  - 必須使用集中管理的 base URL（例如 `src/iota.ts` 的 `IOTA_TESTNET_EXPLORER_BASE` 常數）。
  - 組合成 `{base}/object/{object_id}`。
  - Base URL 在實作階段由後端 / 產品確認具體 Testnet Explorer host（例如 `https://explorer.iota.cafe` 或本專案所使用的 Testnet explorer），**spec 固定 URL 組合方式**，不固定 host。
- 必須使用 `target="_blank"` 與 `rel="noopener noreferrer"`。
- 測試**不需要**實際連線 IOTA。

### 錯誤格式

Mock 失敗時回傳：

```json
{ "error": "message" }
```

HTTP status 為 404 或 500。

## ADDED Requirements

### Requirement: Customer Dashboard 顯示總覽

Customer Dashboard SHALL 顯示：
- 裝置總數
- 已知 firmware 版本數
- 每個裝置的 `current_firmware_version`
- 該 device_type 中依 `release_date` 最大的 firmware version（標示為 Latest）

#### Scenario: 載入成功
- **WHEN** mock 回傳 1 個裝置與 3 個同 device_type 的 firmware versions
- **THEN** Dashboard 顯示「裝置總數 1」「已知 firmware 3」「裝置 current vX」與「Latest vY」

#### Scenario: 載入失敗
- **WHEN** mock 回傳 500
- **THEN** Dashboard 顯示錯誤訊息，且不渲染裝置與韌體數字

### Requirement: Device List 顯示裝置清單

Device List SHALL 以表格顯示每筆裝置：
- device_type
- manufacturer_name（若有）
- current_firmware_version
- update_method

#### Scenario: 顯示裝置資料
- **WHEN** mock 回傳 1 個裝置
- **THEN** 表格顯示該裝置的 device_type、manufacturer_name、current_firmware_version、update_method

#### Scenario: 空清單
- **WHEN** mock 回傳空 devices 陣列
- **THEN** 顯示「No devices found」

### Requirement: Firmware List 顯示已知韌體版本

Firmware List SHALL 以表格顯示 Customer Agent 已知的**每筆** firmware version（不只最新版）：
- device_type
- firmware_version
- firmware_size（以 bytes 呈現）
- release_date（轉換為 Asia/Taipei 時區的字串）
- 標記：
  - `Current`（若該 `firmware_version` 等於任一裝置的 `current_firmware_version`）
  - `Latest`（若該筆 `release_date` 為同 device_type 中最大）
- `object_id` 以 IOTA Testnet Explorer Object 頁面超連結呈現（`target="_blank"`、`rel="noopener noreferrer"`）

#### Scenario: 顯示多筆韌體版本
- **WHEN** mock 回傳同 device_type 的 3 個 firmware versions（v1.12、v1.11、v1.10），其中裝置 current 為 v1.10，v1.12 的 release_date 最大
- **THEN** 表格顯示 3 列；v1.10 顯示 `Current`；v1.12 顯示 `Latest`；v1.11 無標記但仍顯示

#### Scenario: object_id 是 IOTA Testnet 超連結
- **WHEN** Firmware List 渲染任一筆 firmware
- **THEN** `object_id` 是 `<a>` element，`href` 指向 IOTA Testnet Explorer 的 Object 頁面（由集中管理的 base URL 組成 `{base}/object/{object_id}`），且同時具有 `target="_blank"` 與 `rel="noopener noreferrer"`

#### Scenario: 無韌體紀錄
- **WHEN** mock 回傳空 firmware 陣列
- **THEN** 顯示「No firmware records found」

### Requirement: Firmware Update Status 顯示狀態

Firmware Update Status SHALL 對每個裝置顯示：
- 該裝置的 `current_firmware_version`
- 同 device_type 依 `release_date` 最大的 firmware version 標記為 `Latest`
- 「已知 versions 數」與「非 Current versions 數」（非 Current = 已知 firmware 中 `firmware_version` 不等於該裝置 current 的筆數，**不包含**只有 Latest 才可選的限定）

#### Scenario: 多版本已知
- **WHEN** 裝置 current 為 v1.10，同 device_type 已知 v1.10、v1.11、v1.12，其中 v1.12 依 `release_date` 最大
- **THEN** 該裝置顯示 `current = v1.10`、`Latest = v1.12`、`Known versions = 3`、`非 Current versions = 2`（v1.11 與 v1.12）

#### Scenario: 無對應資訊
- **WHEN** 裝置 device_type 在 firmware 中無紀錄
- **THEN** 該裝置顯示 "No firmware records"

### Requirement: 固定 customer_id，無 auth 機制

Customer Frontend 在本 change 中 SHALL 以固定 `customer_id` 進入，不實作 Login、Authentication、Authorization、Customer switching 或 URL parameter。

#### Scenario: 以固定 customer_id 載入資料
- **WHEN** 前端 render 任一 panel
- **THEN** fetch URL 使用固定 `customer_id`，且無 session、token、cookie 或 URL parameter 參與

### Requirement: 所有資料來源為 mock

Customer Frontend 在本 change 中 SHALL 僅以 mock fetch 取得資料，不得呼叫真實 Customer Agent、IOTA、ESP32 或 DB。

#### Scenario: 測試中使用 mock fetch
- **WHEN** Vitest 測試中 render Dashboard
- **THEN** 所有 fetch 呼叫被 `vi.mock` 的 `global.fetch` 攔截，且不發生真實網路請求

### Requirement: 不依版本名稱推斷新舊

Customer Frontend SHALL 不實作 firmware 版本名稱的解析或比較函式，不假設不同廠商 version 命名有一致格式或可排序性。

- 所有新舊 / 排序 / Latest 判定以 `release_date` 為準。
- `firmware_version` 僅以原文顯示，Frontend 不對其做大小、先後、格式合法性判斷。

#### Scenario: Latest 依 release_date 判定
- **WHEN** 同 device_type 的 firmware 中有一筆 `release_date` 最大
- **THEN** 該筆標記為 `Latest`，判定過程不解析或比較任何 `firmware_version` 字串

#### Scenario: 版本名稱不一致仍可呈現
- **WHEN** 同 device_type 存在 `firmware_version` 格式不一致的多筆紀錄（例如 `v1.12` 與 `build-7`）
- **THEN** 兩筆皆正常呈現，`Latest` 仍以 `release_date` 最大者為準，不因格式差異而拋除或排序錯誤
