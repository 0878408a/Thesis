# Spec Delta

## Purpose

讓 Customer Agent 提供給瀏覽器 Frontend 使用的 GET 端點，回傳指定 customer 名下所有裝置可用的 firmware metadata / history（JSON），使 Customer Frontend 能取代前端 mock fetch、以真實後端資料呈現裝置與韌體清單。

## ADDED Requirements

### Requirement: Customer 可查詢名下裝置可用的 firmware 清單
Customer Agent SHALL 提供一個 GET 端點，依 `customer_id` 回傳該 customer 名下所有裝置可用的 firmware 記錄，資料來源為 `firmwaremetadata` 表（Customer Agent 已從 IOTA 偵測並寫入 DB 的已知 firmware versions），且 JOIN `manufacturer` 表取得 `manufacturer_name`。回應必須為 JSON（`Content-Type: application/json`），每筆記錄包含 `object_id`、`manufacturer_id`、`manufacturer_name`、`device_type`、`firmware_version`、`firmware_size`、`release_date`。

#### Scenario: customer 有可用 firmware 時回傳 JSON 清單
- **WHEN** 前端以有效 `customer_id` 呼叫 GET 端點，且該 customer 的 `customer_device` 對應的 `firmwaremetadata` 有多筆記錄
- **THEN** 端點回傳 HTTP 200 與 JSON body，其中包含該 customer 可用的 firmware 記錄清單（每筆含上述欄位），不省略 `manufacturer_name`

#### Scenario: customer 無可用 firmware 時回傳空清單
- **WHEN** 前端以有效 `customer_id` 呼叫 GET 端點，但該 customer 沒有對應的 `firmwaremetadata` 記錄
- **THEN** 端點回傳 HTTP 200 與 JSON body，其中 firmware 清單為空陣列（不視為錯誤）

### Requirement: 端點資料來源為既有 DB，不重實作偵測邏輯
GET 端點 SHALL 僅從既有資料庫（`firmwaremetadata`、`customer_device`、`manufacturer`）讀取資料，MUST NOT 重新實作 IOTA 事件查詢、簽章驗證、firmware 偵測或版本比較邏輯；新舊 / 排序判定由前端依 `release_date` 為準。

#### Scenario: 端點不觸發 IOTA 查詢
- **WHEN** 前端呼叫 GET 端點
- **THEN** 端點只執行資料庫查詢，不發送 IOTA JSON-RPC 請求，也不進行簽章驗證

### Requirement: 未知 customer_id 回傳 404
當 `customer_id` 在 `customer` 表中不存在時，端點 SHALL 回傳 HTTP 404 與 JSON 錯誤體，MUST NOT 回傳 200 或 HTML。

#### Scenario: customer_id 不存在
- **WHEN** 前端以不存在的 `customer_id` 呼叫 GET 端點
- **THEN** 端點回傳 HTTP 404 與 JSON 錯誤訊息
