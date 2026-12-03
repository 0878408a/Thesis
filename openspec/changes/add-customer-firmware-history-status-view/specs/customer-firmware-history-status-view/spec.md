# Spec Delta

## Purpose

定義 Customer Frontend 的 Firmware History 顯示行為：獨立於 Devices API、依 `release_date DESC` 排序、以 `Latest` / `Available` status 呈現每筆 firmware（**唯一判定依據是 `release_date`，不得透過 `firmware_version` 判斷**）。

## 與既有 change 的關係

- 本 change 不改 `add-customer-firmware-get-api` 已定義的 API contract（`GET /api/customer/{id}/firmware` 回傳 shape 維持）。
- 本 change 不改 `fix-customer-firmware-load-error` 已定義的分離載入與 error 隔離行為。
- 本 change **不實作** Devices / Update API；**不修改**後端、DB、IOTA、Move、ESP32、mTLS、Nginx、Manufacturer 程式。

## ADDED Requirements

### Requirement: Firmware History 區塊獨立於 Devices API 顯示

Customer Frontend SHALL 在 Dashboard 中顯示一個 **Firmware History** 區塊，呈現從 `GET /api/customer/{customer_id}/firmware` 取得的**全部** firmware records（不依 device_type 過濾），且該區塊**不**因 Devices API 失敗、devices 空清單而消失。

- 每筆 firmware 至少顯示：`firmware_version`、`Status`、`device_type`、`manufacturer_name`、`firmware_size`、`release_date`、`object_id`、IOTA Explorer link。
- `firmwares.length === 0` → 顯示 `No firmware history found.`（不造假 firmware）。

#### Scenario: 無 devices、firmware 有 9 筆
- **WHEN** `devices = []`、`firmwares` 有 9 筆
- **THEN** Dashboard 顯示 `Known Firmware 9` 與 9 筆 Firmware History；Devices 區顯示 `No devices found.`

#### Scenario: Devices API 失敗、Firmware 正常
- **WHEN** devices fetch reject（端點未實作）、firmware fetch 成功回 9 筆
- **THEN** Firmware History 正常顯示 9 筆；**不**進 Load Error

### Requirement: Latest / Available 判定唯一依據是 release_date

Customer Frontend SHALL 依 `release_date` 數值判定每筆 firmware 的 `Status`：

- 先以 `[...firmwares].sort((a, b) => b.release_date - a.release_date)` 排序（不修改原始 array）。
- 排序後 `release_date` 最大者 → `Latest`；其餘 → `Available`。
- **絕對不得**透過 `firmware_version` 字串比較、numeric 轉換、semantic version parsing 或任何 version 大小假設判定新舊。

#### Scenario: 版本號順序與 release_date 不一致（反直覺）
- **WHEN** 輸入 `[{version:"999", release_date:1000}, {version:"123", release_date:3000}, {version:"456", release_date:2000}]`
- **THEN** `123` 顯示 `Latest`（release_date 3000 最大）；`456`、`999` 顯示 `Available`

#### Scenario: 相同 version 不同 release_date
- **WHEN** 輸入 `[{version:"v1.0", release_date:1000}, {version:"v1.0", release_date:2000}]`
- **THEN** `release_date=2000` 那筆 → `Latest`；`release_date=1000` 那筆 → `Available`（不以 version 相同判定）

#### Scenario: 排序結果依 release_date DESC
- **WHEN** 輸入依任意順序的 3 筆 firmware
- **THEN** UI 顯示順序為 `release_date DESC`，與 API 回傳的原始順序無關

### Requirement: IOTA Explorer Link 固定格式

Firmware History 中每筆 `object_id` SHALL 呈現為 `<a>` 超連結，`href` 固定為 `https://explorer.iota.org/object/{object_id}?network=testnet`，且同時具有 `target="_blank"` 與 `rel="noopener noreferrer"`。不修改 `object_id` 內容。

#### Scenario: object_id 渲染為 IOTA Testnet 連結
- **WHEN** 渲染任一笔含 `object_id = "0xabc"` 的 firmware
- **THEN** `<a>` 的 `href` 為 `https://explorer.iota.org/object/0xabc?network=testnet`，`target="_blank"`、`rel="noopener noreferrer"`

### Requirement: Release Date 轉為 Readable 顯示、排序仍以數值

UI SHALL 將 `release_date`（Unix timestamp）轉為 readable 日期時間顯示；**排序與 Latest/Available 判定仍使用原始 `release_date` 數值**，不使用顯示字串。

#### Scenario: release_date 顯示為 readable 字串
- **WHEN** 渲染 `release_date = 3998805834` 的 firmware
- **THEN** 該欄顯示為 readable 日期時間字串（非原始數字），且排序仍以數值為準

### Requirement: Firmware API 失敗仍進 Load Error

Customer Frontend SHALL 在 firmware API 回 500、`fetch()` reject（network error）、或 `response.json()` reject（invalid JSON）時，維持 `Load Error` state；**不**產生假 firmware 資料。

#### Scenario: Firmware API 回 500
- **WHEN** `GET /api/customer/{id}/firmware` 回 500
- **THEN** Dashboard 顯示 Load Error（含錯誤訊息），Firmware History 不顯示

#### Scenario: Network error
- **WHEN** `fetch()` 對 firmware 端點 reject
- **THEN** Dashboard 顯示 Load Error

#### Scenario: Invalid JSON
- **WHEN** firmware 端點回 200 但 body 無法 parse 為 JSON
- **THEN** Dashboard 顯示 Load Error，不偽裝成功
