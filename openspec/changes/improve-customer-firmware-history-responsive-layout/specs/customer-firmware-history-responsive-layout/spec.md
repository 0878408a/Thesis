# Spec Delta

## Purpose

定義 Customer Frontend 的 Firmware History UI **呈現與 responsive 布局**行為：每筆 firmware 為獨立視覺區塊、欄位以 label 清楚分隔、長 `object_id` 不撐爆版面、IOTA link 使用短文案、Empty state 正常。本 spec 僅約束 UI 呈現層，不改變資料來源、排序、`Latest`/`Available` 判定或 API contract。

## 與既有 change 的關係

- 不改變 `add-customer-firmware-history-status-view` 已定義的行為：全部 records 顯示、`release_date DESC` 排序、`Latest`/`Available` 唯一依 `release_date` 判定、IOTA link `href` / `target` / `rel`、Empty state 訊息。
- 不修改 `GET /api/customer/{customer_id}/firmware` API contract、不修改 `sortFirmwareByReleaseDateDesc` / `computeFirmwareStatus` 行為、不修改後端 / DB / IOTA / Move / ESP32 / mTLS / Nginx / Manufacturer 程式、不實作 Devices / Update API。

## ADDED Requirements

### Requirement: 每筆 firmware 是獨立視覺區塊

Customer Frontend 的 Firmware History SHALL 將**每筆** firmware 呈現為獨立的視覺區塊（card / 分隔區塊），區塊之間 SHALL 有清楚的 spacing；同一筆 firmware 的全部欄位（Version、Status、Device Type、Manufacturer、Size、Release Date、Object ID、IOTA Explorer）SHALL 位於該筆自己的區塊內。每筆區塊 SHALL 可用測試定位（例如 `data-testid="firmware-record"`），其數量 SHALL 等於 `firmwares.length`。

- 禁止：8 個欄位無 label、無間隔地黏成一整行（例如 `456Latestesp32isu1,247,776 bytes2096-09-180x...`）。
- 禁止：不同筆 firmware 的欄位混在同一個視覺區塊。

#### Scenario: 多筆 firmware 各有獨立區塊
- **WHEN** 渲染 3 筆 firmware
- **THEN** 存在 3 個 record 區塊；每筆的 Version、Status、Device Type、Manufacturer、Size、Release Date、Object ID、IOTA Explorer 都在該筆自己的區塊內

#### Scenario: 兩筆以上 firmware 不互相黏連
- **WHEN** 渲染 ≥ 2 筆 firmware
- **THEN** 每筆區塊內可同時找到自己的 Version 值與自己的 Object ID 值；兩個不同筆的 Object ID 不會出現在同一個區塊

### Requirement: 欄位以 Label 清楚呈現

Firmware History 每個 record 區塊 SHALL 對以下欄位呈現**可辨識的 label**（label 與 value 分開，不因 CSS 缺漏而黏連）：

- `Version`、`Status`、`Device Type`、`Manufacturer`、`Size`、`Release Date`、`Object ID`、`IOTA Explorer`

- `Version` 值 SHALL 為 `firmware_version` **原始值**（例：`456`、`123`、`v0.0.2`）；不得加入 version parsing / sorting / comparison。
- `Status` 值 SHALL 為既有 `computeFirmwareStatus` 結果（`Latest` / `Available`），判定依 `release_date` 最大值，不依 `firmware_version`。
- `Size` 值 SHALL 為 `firmware_size` 的可讀顯示（bytes 或 KB/MB，純顯示層）。
- `Release Date` 值 SHALL 為 readable 日期（沿用既有 `formatReadableReleaseDate`），排序仍以原始 `release_date` 數值。

#### Scenario: 各欄位 label 存在
- **WHEN** 渲染 ≥ 1 筆 firmware
- **THEN** DOM 中可找到 `Version`、`Status`、`Device Type`、`Manufacturer`、`Size`、`Release Date`、`Object ID`、`IOTA Explorer` 等 label（或以對應 testid / class 定位的欄位）

#### Scenario: Version 原始值不改
- **WHEN** `firmware_version` 為 `456` 或 `v0.0.2`
- **THEN** `Version` 欄顯示 `456` 或 `v0.0.2`（原值），未做 parse / 比對

### Requirement: Responsive Layout 不固定寬度、不整頁水平溢出

Firmware History 容器 SHALL 使用 responsive 布局（`width: 100%`、`grid` / `flex-wrap` 等），**不得**使用會造成窄視窗水平溢出的固定寬度（如 `width: 1000px;`、`min-width: 1000px;`）。在 desktop、tablet、mobile 寬度下，欄位 SHALL 自然換行、版面 SHALL 可讀取。

#### Scenario: 窄視窗不固定寬
- **WHEN** 檢視 Firmware History 容器與 record 區塊的樣式
- **THEN** 無 `width: <大於一般手機寬度>px;` 或 `min-width: <大於一般手機寬度>px;` 的固定寬寫法；容器依 `width: 100%` / `max-width` / `grid-template-columns` 等 responsive 寫法呈現

### Requirement: 長 Object ID 不撐爆版面

`object_id` 為超長字串（例：`0x14124049c5f96cb42ea512f0bae19bd725cfdca3cf5c4ae6eec5075c56883c80`）。UI SHALL 完整顯示 `object_id` 值（**不截斷資料本身**），並使用 CSS 長字串換行處理（例如 `overflow-wrap: anywhere; word-break: break-word;` 於該 value 的 class），使版面不因 object_id 產生水平溢出。

- record 區塊 / 欄位容器 SHALL 可縮合（例如 `min-width: 0`）以避免 grid / flex 撐爆。

#### Scenario: 完整長 object_id 顯示且有換行 class
- **WHEN** 渲染含 `0x14124049c5f96cb42ea512f0bae19bd725cfdca3cf5c4ae6eec5075c56883c80` 的 firmware
- **THEN** 該完整 `object_id` 值存在於 DOM（未截斷）；Object ID value 元素具有長字串換行 class（例如 `overflow-wrap` / `word-break` 對應 class），IOTA `href` 為 `https://explorer.iota.org/object/0x14124049c5f96cb42ea512f0bae19bd725cfdca3cf5c4ae6eec5075c56883c80?network=testnet`

### Requirement: IOTA Explorer Link 短文案、URL contract 不變

IOTA Explorer 欄位 SHALL 以**短文案**（例如 `View on IOTA Explorer`）作為 link 的主要顯示文字，**不得**以完整 `object_id` 或完整 URL 作為主要顯示文字。link SHALL 維持：

- `href = https://explorer.iota.org/object/{objectId}?network=testnet`
- `target="_blank"`
- `rel="noopener noreferrer"`

#### Scenario: link 短文案 + 正確 href
- **WHEN** 渲染含 `object_id = "0xabc"` 的 firmware
- **THEN** 存在文案為 `View on IOTA Explorer` 的 link；其 `href` 為 `https://explorer.iota.org/object/0xabc?network=testnet`、`target="_blank"`、`rel="noopener noreferrer"`

#### Scenario: 長 object_id 不以 URL 當顯示文字
- **WHEN** 渲染含 66 字元 `object_id` 的 firmware
- **THEN** IOTA link 的**顯示文字**為短文案（非完整 URL / 非以完整 object_id 作為 link 文字）；`object_id` 的值仍顯示於 `Object ID` 欄

### Requirement: Empty state 版面正常

Customer Frontend 的 Firmware History SHALL 在 `firmwares = []` 時顯示 `No firmware history found.`，且 SHALL NOT 渲染任何 firmware record card（無空 card、無空 `<li>`）。

#### Scenario: 空清單
- **WHEN** 渲染 `firmwares = []`
- **THEN** 顯示 `No firmware history found.`；不存在 `firmware-record` card
