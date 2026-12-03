# Spec Delta

## Purpose

定義 Customer Frontend 資料載入的錯誤隔離行為：Firmware 與 Devices 分離載入，Devices API 未實作時不阻止 Firmware Dashboard 顯示，同時維持真實後端錯誤可見（不用 mock fallback 偽造成功）。

## 與既有 change 的關係

- 本 change **不改** `add-customer-frontend` 已定義的 mock API contract 與 UI 展示規則（Device List、Firmware List、Update Status、IOTA link、版本標記）。
- 本 change **不實作** Devices Backend API（`/api/customer/{id}/devices`）— 該端點屬獨立 change；本 change 只讓前端在 devices 端點缺失時仍能顯示 firmware。

## ADDED Requirements

### Requirement: Firmware 與 Devices 分離載入

Customer Frontend SHALL 分別請求 firmware 與 devices 端點，且 devices 請求失敗**不**阻止 firmware 顯示：

- Firmware 請求成功、Devices 請求失敗（404、端點不存在）時，Dashboard **仍**正常顯示 firmware records，**不**進入 Load Error state。
- Firmware 請求成功、Devices 請求成功時，Dashboard 同時顯示 devices 與 firmware。
- 兩個請求**不**以 `Promise.all` 綁定為整體成功/失敗；firmware 失敗獨立進 error state。

#### Scenario: Devices API 未實作、Firmware 正常載入
- **WHEN** firmware 端點回 200 + JSON，devices 端點回 404（端點不存在）
- **THEN** Dashboard 顯示 firmware records（非 Load Error），firmware 表格有資料

#### Scenario: 兩者皆正常載入
- **WHEN** firmware 與 devices 端點皆回 200 + JSON
- **THEN** Dashboard 顯示 devices 與 firmware 資料，無 Load Error

### Requirement: Devices 請求失敗不偽造成功

Customer Frontend SHALL **不**在 devices 請求失敗時偽造 devices 假成功：

- Devices 請求失敗時，**不**用 `devices = []` 宣稱「devices API 成功回傳空清單」。
- **不**建立 mock fallback 端點或假 JSON/HTML 回應來藏住真實端點缺失。
- 以 `devicesUnavailable` 狀態表達「端點未實作 / 不可用」，與「真的沒有裝置」區分。

#### Scenario: Devices 端點回 404
- **WHEN** devices 端點回 404，firmware 端點正常
- **THEN** state 中 `devicesUnavailable` 為 true（或等效標記），firmware 正常顯示，**不**顯示 Load Error

### Requirement: Firmware 請求失敗仍進 Load Error state

Customer Frontend SHALL 在 firmware 請求真正失敗時進入 Load Error state，**不**偽裝成功：

- Firmware API 回 500、`fetch()` reject（network error）、或 `response.json()` reject（invalid JSON）時，Dashboard 顯示 Load Error，且 firmware 資料**不**顯示。
- **不**在 firmware 失敗時用 mock 資料填充。

#### Scenario: Firmware API 回 500
- **WHEN** firmware 端點回 500
- **THEN** Dashboard 顯示 Load Error（含錯誤訊息），不顯示 firmware records

#### Scenario: Firmware fetch 拋 network error
- **WHEN** `fetch()` 對 firmware 端點 reject
- **THEN** Dashboard 顯示 Load Error，不顯示 firmware records

#### Scenario: Firmware invalid JSON
- **WHEN** firmware 端點回 200 但 `response.json()` reject（body 為 HTML 或無效 JSON）
- **THEN** Dashboard 顯示 Load Error，**不**偽裝成功
