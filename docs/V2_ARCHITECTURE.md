# V2 架構說明（V2 Architecture Documentation）

> 本文檔為 V2（Original Thesis Backend + Engineering Enhancement）的架構說明。
> 內容與目前**實際**的 k8s manifests 及本地 Kubernetes 狀態一致；未加入 Prometheus / Grafana 等監控元件。

## 0. V1 vs V2

| | V1（Original Thesis System） | V2（Engineering Enhancement） |
|---|---|---|
| Backend | 既有 thesis backend（Manufacturer Agent / Customer Agent） | 同 V1，不破壞核心功能 |
| 前端 | 無 | React Frontend（Customer / Manufacturer） |
| 網頁/邊界 | 直接呼叫 | Nginx（HTTPS + mTLS） |
| 安全 | TLS / mTLS 概念 | HTTPS + mTLS 端對端驗證 |
| 打包 | 原始執行 | Docker images |
| 編排 | 本地 / Compose | Docker Desktop Kubernetes |
| CI/CD | 無 | GitHub Actions + GHCR |
| 資料庫 | 既有 schema | MariaDB PVC / 初始化 / seed |
| 效能 | 無 | k6 Load / Soak Test |
| IOTA 上鏈 | 同步（Upload API 阻塞等待 IOTA SDK ~52s） | **異步**（Upload API 立即回 202，獨立 Worker 背景提交 IOTA） |
| 監控 | — | **未包含**（見 §13） |

- **V1** = Original Thesis System
- **V2** = Original Thesis System ＋ Engineering Enhancements

---

## 1. Logical Two-Cluster Architecture

本研究以「製造側（Manufacturer）」與「客戶側（Customer）」兩側 workload 模擬實際部署時的雙 Cluster 架構：

```
Manufacturer Cluster          Customer Cluster
   (Logical)                    (Logical)
        │                          │
        │   雙側以 mTLS 隔離       │
        │                          │
        └─────────────  IOTA / 安全邊界  ─┘
```

> 正確描述：本研究於本機 Docker Desktop Kubernetes 環境中，以單一 Kubernetes Cluster 建立
> Manufacturer 與 Customer 兩側的邏輯隔離架構，用以模擬實際部署時的雙 Cluster 架構。

---

## 2. Actual Local Kubernetes Architecture

實際只有**一個** Kubernetes Cluster（本機 Docker Desktop），兩側以 namespace `thesis` 內的
workload 呈現：

```
One Docker Desktop Kubernetes Cluster
├── Manufacturer-side workloads
│   ├── manufacturer-agent   (Django + IOTA SDK, port 8000)
│   ├── manufacturer-iota-worker (Django management worker)
│   ├── manufacturer-client  (Flask, port 5002)
│   └── manufacturer-frontend (nginx 內 sidecar)
└── Customer-side workloads
    ├── customer-agent       (Flask, port 5001 public / 5000 device)
    ├── customer-frontend    (nginx 內 sidecar)
    └── mariadb

共同邊界：
└── nginx (Deployment, 3 容器: nginx + customer-frontend + manufacturer-frontend)
    ├── :80   → 301 → :443
    ├── :443  Customer 對外 HTTPS（/ → static dist; /api/ → customer-agent:5001，Nginx `proxy_pass http://` plain HTTP upstream【Task 9 已修正】）
    └── :8443 Manufacturer 對外 mTLS（ssl_verify_client on）
        ├── /manufacturer/agent/  → manufacturer-agent:8000  (內部 plain HTTP)
        └── /manufacturer/client/ → manufacturer-client:5002/internal/ (內部 plain HTTP)
```

### 2a. Mermaid 系統架構圖

> 以本專案實際 k8s manifests 與 nginx 設定為準；箭頭方向代表資料流／請求方向。

```mermaid
flowchart LR
    subgraph Manufacturer["Manufacturer 側 (logical)"]
        direction TB
        MFR["Manufacturer Frontend<br/>(nginx sidecar, dist/)"]
        MC["Manufacturer Client<br/>(Flask, :5002/internal/)"]
        MA["Manufacturer Agent<br/>(Django, :8000)"]
        MWD["MariaDB<br/>(manufacturer)"]
        IW["IOTA Background Worker<br/>(Django mgmt cmd,<br/>replicas=1, 無 HPA)"]
        IOTA["IOTA Testnet<br/>(api.testnet.iota.cafe)"]
    end

    subgraph Customer["Customer 側 (logical)"]
        direction TB
        CFR["Customer Frontend<br/>(nginx sidecar, dist/)"]
        CAG["Customer Agent<br/>(public gunicorn :5001)"]
        CAD["Customer Agent<br/>(device mTLS :5000)"]
        CDW["MariaDB<br/>(customer)"]
        ESP["ESP32 OTA"]
        TGB["Telegram Webhook"]
    end

    subgraph Nginx["Nginx Pod (3 containers)"]
        NG["nginx<br/>:80 → 301 :443"]
        NG8443[":8443 mTLS<br/>(ssl_verify_client on)"]
    end

    MFR -- "static dist via emptyDir" --> NG8443
    MC -- "HTTP :5002/internal/" --> NG8443
    MA -- "HTTP :8000<br/>(plain, upstream)" --> NG8443
    MA -- "MySQL" --> MWD
    MWD -- "poll pending:" --> IW
    IW -- "npx tsx subprocess" --> IOTA
    IW -- "object_id / failed:" --> MWD

    CFR -- "static dist via emptyDir" --> NG
    TGB -- "HTTP → device mTLS :5000" --> CAD
    CAG -- "proxy_pass http://:5001<br/>(Gunicorn plain HTTP; Task 9 修正)" --> NG
    CAG -- "MySQL" --> CDW
    ESP -- "GET /download_firmware (mTLS :5000)" --> CAD
    CAD -- "POST /trigger_update (plain HTTP)" --> ESP
    ESP -- "POST /report_update (mTLS :5000)" --> CAD
```

> **讀法說明**：
> - Nginx 是**雙側共同邊界**：`:443` 對應 Customer（HTTPS），`:8443` 對應 Manufacturer（mTLS）。
> - `customer-agent:5001`：Nginx `customer.conf` 設 `proxy_pass http://customer-agent:5001`（plain HTTP upstream）。**Task 9 已修正**：原為 `https://`（與 Gunicorn plain HTTP 協定不一致），現改為 `http://`，並移除 `proxy_ssl_server_name` / `proxy_ssl_verify`。
> - `manufacturer-agent:8000` 與 `manufacturer-client:5002` 是 Nginx 內部 plain HTTP upstream（mTLS 在 `:8443` 終結）。
> - IOTA Worker 不在 HPA 自動擴縮範圍內（`replicas: 1` 固定）。

---

## 3. Manufacturer Side

邏輯元件：

```
Manufacturer Side
│
├── React Manufacturer Frontend   (nginx 內 sidecar 提供靜態 dist)
├── Nginx (:8443 mTLS 入口)
├── Manufacturer Client           (Flask, :5002/internal)
├── Manufacturer Agent            (Django + Gunicorn, :8000)
├── Manufacturer IOTA Worker      (Django management command)
│   └── IOTA SDK ──► IOTA Network
└── MariaDB
```

> IOTA submission 由獨立背景 worker 執行；接受狀態先寫入現有 MariaDB 欄位，再由 worker 送往 testnet。
> Upload API 回 HTTP 202 `status: accepted`；History API 將每筆 submission 顯示為 `accepted`、`success` 或 `failed`。`SubmitBlockRecord` schema 不新增欄位。
>
> **Worker 部署定位**：`manufacturer-iota-worker` 為獨立 Deployment（`replicas: 1`，無 HPA），
> 執行 `python manage.py process_iota_submissions`。資源：requests 100m/128Mi，limits 250m/256Mi。
> `terminationGracePeriodSeconds: 400` 確保在途上鏈可完成。詳見 §6.6a 技術參數。

---

## 4. Customer Side

邏輯元件：

```
Customer Side
│
├── React Customer Frontend       (nginx 內 sidecar 提供靜態 dist)
├── Nginx (:443 HTTPS 入口)
├── Customer Agent (Flask)
│   └── 負責 Customer API / Firmware & Device query /
│       Firmware download / ESP32 通訊 / OTA result 處理
└── MariaDB
```

**ESP32 回報 OTA 結果只回到同一個 Customer Agent**：

```
ESP32 ──(OTA / Update Result)──► Customer Agent ──► MariaDB
```

> 系統中只有**一個** Customer Agent 邏輯服務；不應該畫成兩個 Customer Agent。

### 4a. Customer Agent 雙伺服器模型

`run_customer_agent.py` 以兩條 thread 同時啟動兩個 server（**同一程式、兩端口**）：

| 端口 | 協議 | 服務器 | 用途 |
|---|---|---|---|
| `:5001`（`CUSTOMER_AGENT_PUBLIC_PORT`） | plain HTTP（Gunicorn `--bind 0.0.0.0:5001`，無 `--keyfile` / `--certfile`） | Gunicorn（`GUNICORN_WORKERS` 預設 4） | Nginx 反代使用；Nginx `:443` 端 TLS 終結（客戶端→Nginx 側） |
| `:5000`（`CUSTOMER_AGENT_DEVICE_PORT`） | mTLS（雙向驗證） | Werkzeug `make_server(ssl_context=create_mtls_context())`；`ssl.create_default_context(CLIENT_AUTH)` + `load_verify_locations(CA_CERT_PATH)` + `verify_mode=CERT_REQUIRED` | ESP32 主動連線；ESP32 作為 TLS Client 出示 device cert；Customer Agent 作為 TLS Server 端完成握手與憑證驗證 |

- Public 端（`:5001`）：Gunicorn 多 worker，`--timeout 60`，啟動命令中無 `--keyfile` / `--certfile`，實際為 plain HTTP。`run_customer_agent.py` 註解明文寫明「Nginx terminates HTTPS and proxies to this plain HTTP backend」。Nginx `customer.conf` 以 `proxy_pass http://customer-agent:5001`（plain HTTP upstream）連線。**Task 9 已修正**：原為 `proxy_pass https://customer-agent:5001`（與 Gunicorn plain HTTP 協定不一致），現改為 `http://`，並移除 `proxy_ssl_server_name` / `proxy_ssl_verify`（HTTPS upstream 專用參數，plain HTTP 下無效）。
- Device 端（`:5000`）：單 thread `make_server(ssl_context=create_mtls_context())`；`create_mtls_context()` 使用 `ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)` + `load_cert_chain(CUSTOMER_CERT_PATH, CUSTOMER_KEY_PATH)` + `load_verify_locations(CA_CERT_PATH)` + `load_verify_locations(MANUFACTURER_CERT_PATH)` + `verify_mode = CERT_REQUIRED`。ESP32（`blink.ino`）作為 TLS Client，`setCACert(root_ca)` + `setCertificate(device_cert)` + `setPrivateKey(device_key)`；TLS 握手在 Customer Agent `:5000` 端完成，Customer Agent 端依 `CA_CERT_PATH` 與 `MANUFACTURER_CERT_PATH` 驗證 ESP32 client certificate。
- 兩個 server 共享同一個 Flask `app`；DB 連線各自獨立（`pymysql`，無 pool）。

### 4b. Customer OTA 時序圖（Telegram 觸發）

> 依據 `webhook.py`、`customer_request.py`、`apply.py`、`ESP32` 實際程式碼畫製。

```mermaid
sequenceDiagram
    participant U as 使用者（Telegram）
    participant TG as Telegram Bot API
    participant CA as Customer Agent (Flask, :5001 public / :5000 mTLS)
    participant DB as MariaDB (customer)
    participant MA as Manufacturer Agent (Django, :8000)
    participant ESP as ESP32

    U->>TG: 點擊 "install_fw:{customer_id}:{version}"
    TG->>CA: POST /webhook（ngrok 轉發 → :5001 public）
    CA->>CA: parse_callback_data() → customer_id, version
    CA->>DB: get_customer_chat_info(customer_id)
    DB-->>CA: bot_token, chat_id
    CA->>CA: trigger_download_and_apply(customer_id, version)
    CA->>CA: subprocess: customer_request.py customer_id version
    CA->>DB: get_firmware_metadata_by_customer_id(customer_id)
    DB-->>CA: manufacturer_id, device_type, firmware_version
    CA->>CA: 簽章 payload（ECDSA/RSA, SHA-256）
    CA->>MA: POST /manufacturer/agent/transfer_firmware/request_download/<br/>(mTLS via Nginx :8443)
    MA-->>CA: 200 + ResponseURL + ManufacturerAgentSignature
    CA->>CA: verify_response_signature() + ResponseURL 同源驗證
    CA->>MA: GET {ResponseURL}（mTLS，allow_redirects=False）
    MA-->>CA: 韌體 binary（firmware_data）
    CA->>DB: get_firmware_signature_metadata() + get_manufacturer_cert()
    CA->>CA: verify_signature()（軟體層 ECDSA/RSA 韌體簽章驗證，非 mTLS）
    CA->>DB: save_firmware_binary()
    CA->>CA: subprocess: apply.py customer_id version
    CA->>ESP: POST http://{device_ip}:80/trigger_update（plain HTTP）
    ESP->>CA: GET https://customer-agent.local:5000/download_firmware（mTLS，ESP32 主動拉取）
    CA-->>ESP: firmware binary（application/octet-stream）
    ESP->>ESP: Update.begin/write/end（寫入 Flash）
    ESP->>CA: POST https://customer-agent.local:5000/report_update（mTLS）
    CA->>DB: mark_device_updated()
    CA->>TG: send_telegram_message()（DB 更新後，通知使用者安裝結果）
```

> **注意**：
> - ESP32 與 Customer Agent 的 mTLS 連線直接使用 `customer-agent.local:5000`（device 端），**不經 Nginx**。
> - Customer Agent 與 Manufacturer Agent 的 mTLS 連線經 Nginx `:8443`（`ssl_verify_client on`）。
> - `apply.py` 觸發裝置更新時以 plain HTTP（`http://{device_ip}:80/trigger_update`）通知 ESP32；ESP32 收到後再以 mTLS 主動向 Customer Agent `:5000` 拉取韌體。
> - `verify_signature()` 是軟體層的 ECDSA/RSA 數位簽章驗證（驗證韌體 binary 完整性與來源），與 mTLS / HTTPS 傳輸層加密是不同的安全機制。
> - `register_device` 是 ESP32 開機時獨立註冊流程（`blink.ino` `registerDevice()`），不屬於 OTA 更新結果回報；OTA 結果回報僅為 `report_update`。
> - Telegram 在本流程中同時扮演**觸發者**（使用者點擊 inline button）與**通知者**（`send_telegram_message` 回報安裝結果）。

---

## 5. Pod / Deployment / Service 關係（依 kubectl 實測）

### Logical Architecture
```
Manufacturer Cluster（邏輯）
Customer Cluster（邏輯）
```

### Actual Local Kubernetes Deployment
```
一個 Docker Desktop Kubernetes Cluster
├── Manufacturer-side workloads
└── Customer-side workloads
```

實測 `kubectl get pods/deployments/services -n thesis`：

| Deployment | READY | Pod 容器數 | 主要 role |
|---|---|---|---|
| customer-agent | 1/1 | 1 (Flask) | Customer backend，:5001 / :5000 |
| manufacturer-agent | 1/1 | 1 (Django) | Manufacturer backend，:8000 |
| manufacturer-iota-worker | 1/1 | 1 (Django mgmt cmd) | IOTA 異步提交 Worker，`process_iota_submissions` |
| manufacturer-client | 1/1 | 1 (Flask) | Manufacturer client，:5002 |
| mariadb | 1/1 | 1 | 資料庫，:3306 |
| nginx | 1/1 | **3** (nginx + customer-frontend + manufacturer-frontend) | :80 / :443 / :8443 |

Service（皆 ClusterIP）：

| Service | Port |
|---|---|
| customer-agent | 5001, 5000 |
| manufacturer-agent | 8000 |
| manufacturer-client | 5002 |
| mariadb | 3306 |
| nginx | 80, 443, 8443 |

> Pod 數量以實際 manifests / `kubectl` 為準，未憑架構圖臆測。
>
> **Deployment 初始 `replicas: 2` vs HPA `minReplicas: 3`**：
> 各後端 Deployment YAML 預設 `replicas: 2`；HPA Profile A apply 後會將副本數拉升至 `min=3`，
> 長期以 HPA 為準。未 apply HPA 時實際為 2 副本。

---

## 6. Communication Flow

### 6.1 Frontend → Nginx
```
Browser ──(HTTPS)──► Nginx
```

### 6.2 Nginx → Backend（內部）
```
Nginx ──(內部 plain HTTP)──► Backend Service
```
> 內部（manufacturer 側）upstream 為 plain HTTP；mTLS 在 Nginx `:8443` 終結。
> customer 側 `/api/` 為 Nginx→customer-agent 的 TLS upstream。

### 6.3 Manufacturer → Customer（跨側邊界）
```
Manufacturer Side
       │  HTTPS + mTLS
       ▼
Customer Nginx
       │  HTTP
       ▼
Customer Agent
```
> mTLS 是系統重要的安全邊界。

### 6.4 Customer Agent ↔ ESP32
```
Customer Agent (apply.py) ──(POST http://{device_ip}:80/trigger_update, plain HTTP)──► ESP32
ESP32 (TLS Client) ──(GET https://customer-agent.local:5000/download_firmware, mTLS)──► Customer Agent :5000 (TLS Server)
Customer Agent :5000 端完成 mTLS 握手與 client cert 驗證
ESP32 寫入 Flash（Update.begin/write/end）
ESP32 (TLS Client) ──(POST https://customer-agent.local:5000/report_update, mTLS)──► Customer Agent :5000 (TLS Server)
```

> mTLS 角色說明：ESP32 為 TLS Client（`WiFiClientSecure` + `setCertificate(device_cert)`），Customer Agent `:5000` 為 TLS Server（Werkzeug `make_server` + `ssl.create_default_context(CLIENT_AUTH)` + `verify_mode=CERT_REQUIRED`）；TLS 終止在 Customer Agent 端。韌體簽章驗證（`verify_signature()`，軟體層 ECDSA/RSA）與 mTLS（傳輸層雙向憑證驗證）是兩套獨立安全機制，不可混同。

### 6.5 Backend → MariaDB
```
Backend ──(MySQL protocol)──► MariaDB
```

### 6.6 Manufacturer IOTA Worker → IOTA
```
Manufacturer Agent ──(202 Accepted + pending: row)──► MariaDB
Manufacturer IOTA Worker ──(poll pending: rows, IOTA SDK)──► IOTA Network
Manufacturer IOTA Worker ──(object_id / failed: sentinel)──► MariaDB
```

#### 6.6a. IOTA 存證時序圖

> 依據 `views.py`（upload API）、`process_iota_submissions.py`（Worker）、`models.py` 實際程式碼畫製。

```mermaid
sequenceDiagram
    participant CLI as Manufacturer Client (Frontend / API)
    participant MA as Manufacturer Agent (Django, :8000)
    participant DB as MariaDB (manufacturer)
    participant IW as IOTA Worker (process_iota_submissions)
    participant IOTA as IOTA Testnet

    CLI->>MA: POST /upload_firmware/upload/<br/>(mTLS via Nginx :8443)
    MA->>MA: 驗證 payload / 簽章 / 唯一性
    alt 重複提交（IntegrityError）
        MA-->>CLI: 409 Conflict
    else 有效請求
        MA->>DB: INSERT FirmwareMetadata
        MA->>DB: INSERT SubmitBlockRecord<br/>(object_id="pending:{fm.id}")
        MA-->>CLI: 202 Accepted + metadata_id
    end

    Note over IW: poll loop（IOTA_WORKER_POLL_SECONDS，預設 2s）
    IW->>DB: SELECT ... WHERE object_id LIKE 'pending:%'<br/>ORDER BY ... LIMIT 20
    DB-->>IW: pending rows（batch size 20）
    IW->>IW: GET_LOCK('manufacturer-iota-{metadata_id}', 0)
    alt lock acquired
        IW->>IW: subprocess: npx tsx submit_firmware.ts<br/>(timeout: IOTA_SUBPROCESS_TIMEOUT，預設 120s)
        IW->>IOTA: IOTA SDK 上鏈
        alt 成功
            IW->>DB: UPDATE object_id = 真實 objectId
            IOTA-->>IW: objectId
        else 失敗（重試耗盡，預設 3 次）
            IW->>DB: UPDATE object_id = "failed:{metadata_id}"
        end
    else lock not acquired
        IW->>IW: skip（其他 Worker 處理中）
    end
```

> **V2 異步 IOTA 架構（技術參數）**：
> - Upload API 收到有效請求後立即寫入 `SubmitBlockRecord(object_id="pending:{fm.id}")` 並回 202；重複請求（unique constraint）回 409。
> - 獨立 `manufacturer-iota-worker` Deployment（Django management command `process_iota_submissions`）以 background polling 方式讀取 `pending:` 記錄。
> - **Worker 技術參數**（依 `process_iota_submissions.py` 與 `views.py`）：
>   - `IOTA_WORKER_POLL_SECONDS`：poll 間隔，預設 `2s`（env var）
>   - `batch size`：每輪最多處理 `20` 筆 pending 記錄
>   - `IOTA_SUBPROCESS_TIMEOUT`：subprocess 超時，預設 `120s`（env var）
>   - `IOTA_MAX_RETRIES`：上鏈重試次數，預設 `3`（env var）
>   - MySQL advisory lock：`GET_LOCK('manufacturer-iota-{metadata_id}', 0)`（非阻塞，防多 Pod 重複提交）
>   - `terminationGracePeriodSeconds: 400`（K8s Deployment；允許在途上鏈完成）
> - Worker 成功後寫入真實 `object_id`；失敗（重試耗盡）後寫入 `failed:{metadata_id}` sentinel。
> - History API 對 `pending:` 顯示 "Processing"，對 `failed:` 顯示 "failed"，對真實 `object_id` 顯示 "success"。
> - **Worker 不在 HPA 自動擴縮範圍內**：`manufacturer-iota-worker` 固定 `replicas: 1`，`hpa.yaml` 只覆蓋 3 支後端 Deployment。
> - Upload schema 不新增欄位；`SubmitBlockRecord.object_id` 欄位直接承載 sentinel prefix。

---

## 7. mTLS Boundary

- 入口：Nginx `:8443`，`ssl_verify_client on` + client CA 驗證。
- 憑證來源：`nginx/certs/alias/`（與 Compose 共用），以 Secret 掛載。
- 內部 upstream 一律 plain HTTP；mTLS 於 Nginx 終結。

---

## 8. CI/CD Flow（GitHub Actions）

```
GitHub
   │
   ▼
GitHub Actions
   │
   ├── Run Tests
   ├── Nginx Validation
   ├── Docker Build
   ├── Push Images → GHCR
   └── Kubernetes Manifest Validation
```

目前狀態：

```
K8s Manifest Validation   PASS
Remote Kubernetes CD      NOT CONFIGURED / BLOCKED
```

> Kubernetes 為 Docker Desktop 本地 cluster，GitHub-hosted runner 無法直接存取，
> 因此 Remote CD 目前未配置。

---

## 9. Container Registry

- Registry：GHCR（GitHub Container Registry）
- 由 GitHub Actions 建置後 push。

---

## 10. Kubernetes Deployment

- 以本地 Docker Desktop Kubernetes 部署（`k8s/` manifests，`:local` image）。
- 持久化：`thesis-mariadb-data` PVC（RWO）。
- 初始化 / seed：`thesis-db-seed` Job + ConfigMaps。

---

## 11. k6 Performance Testing

```
k6
 ├── Load Test
 └── Soak Test
```

依最新 k6 JSON / report 的正確結果（2026-10-06，in-cluster mTLS via `https://nginx:8443`）：

| 場景 | Requests | 失敗率 | p50 | p95 | 結果 |
|---|---|---|---|---|---|
| Upload 10 VU / 2min | 1,456 | 100% (400 by design) | 595ms | 1,578ms | ✓ checks passed |
| Upload 50 VU / 2min | 2,458 | 100% (400 by design) | 2,168ms | 5,218ms | ✓ checks passed |
| Upload 100 VU / 2min | 2,676 | 100% (400 by design) | 4,243ms | 7,934ms | ✓ checks passed |
| History 100 VU / 2min | 3,385 | 0% | 3,173ms | 7,525ms | ✓ PASS |
| 30-min Soak (50 VU) | 45,664 | 0% | 1,555ms | 5,266ms | ✓ 已完成（in-cluster mTLS canonical） |

> **Upload 測試說明**：k6 upload 腳本使用 fake ECDSA signature（`dGVzdA==`），端點回傳 400（簽名驗證失敗）為**預期行為**。此設計用於測量請求處理吞吐量與 DB 寫入瓶頸位置，而非真實 IOTA 上鏈成功率。`http_req_failed=100%` 代表所有請求回 4xx（400），非連線失敗。
>
> **History 測試**：真實唯讀 API，100 VU 0% 失敗，p95 7.5s（受 Docker Desktop 單節點 91% CPU 飽和影響）。
>
> **30-min Soak 三輪完整記錄（不可合併）**：
> - 第一輪（Werkzeug 時期、k6 直連 port-forward 5001，k6 無效預設 URL → 部分連線 refused）：16,412 req / **21.1% fail** / RPS=9.02 / p50=67ms。原始檔：`thesis/load_tests/v2_k6_soak30.json` 與 `thesis/load_tests/results/v2/k6_soak30.json`（兩檔同為 FAILED 輪，非不同實驗）。
> - 第二輪（gunicorn 多 worker 修復後、本機 port-forward）：33,694 req / 0% fail / RPS=18.68 / p50=2,270ms / p95=5,890ms。原始檔：`thesis/load_tests/retest_soak30.out`（`.gitignore` 顯式 ignore，本機 only）；摘要見 `gunicorn-fix-report.md` §3。
> - 第三輪（in-cluster mTLS canonical，本表列出的正式結果）：45,664 req / 0% fail / RPS=25.33 / p50=1,555ms / p95=5,266ms / p99=8,913ms。原始檔：`thesis/load_tests/results/latest/soak/soak-50vu-30m.txt`（**Git 追蹤**）。
> 三輪 k6 路徑與後端架構不同，**不得合併為單一數字**。
>
> **Git 追蹤狀態對照**：第一輪原始檔（`v2_k6_soak30.json`）屬早期實驗紀錄；第二輪 `retest_soak30.out` 為 `.gitignore` 顯式 ignore 的本機 only 檔案；第三輪 `soak-50vu-30m.txt` 為 Git 追蹤的 canonical 正式結果。引用效能數據時應標明來源輪次。
>
> **350m CPU 實驗結論**：將 Agent limit 提高至 350m 使效能**變差**（失敗率 1.26%→8.01%，p95 +1,980ms），確認瓶頸為 Docker Desktop 單節點 CPU 飽和（~91%），非 Pod cgroup quota。維持 250m。

---

## 12. 版本分岐（Git）

```
V1: Original Thesis System
V2: Original Thesis System + Engineering Enhancements
```

- 新 branch：`v2-engineering`（以 V1 為基準）。
- 不 rewrite history、不 `reset --hard`、不 `amend`、不 push（除非使用者明確要求）。

> Repository 已公開。先前外露的 credentials 若仍有效，應立即輪換（rotate）。

---

## 13. Current Limitations / 不含項目

- **不含** Prometheus / Grafana / Application Metrics / Monitoring Dashboard。
- Remote Kubernetes CD 未配置（本地 cluster，runner 無法存取）。
- Docker Desktop 單節點 4 CPU / ~7.7 GB RAM 為效能瓶頸（~91% CPU 飽和下 100 VU read 路徑 p95 ~7.5s）；
  非 MariaDB connection pool 或慢查詢問題，非 application bug，屬環境限制。
- metrics-server 偶發 `<unknown>`，HPA 指標採樣不完整；350m 實驗未能證明 Pod cgroup quota 為瓶頸。
- 30-min soak 50 VU read 路徑歷史結果（Phase 2 baseline）含 10 筆 HTTP 500（DB TCP connect error），
  正式 in-cluster mTLS re-run（第三輪）已完成：45,664 req / 0% fail / p50=1,555ms（見 §11；`thesis/load_tests/results/latest/soak/soak-50vu-30m.txt`）。

## 14. Future Extension

> Future extension：Prometheus / Grafana monitoring 與 application-level metrics。
> 屬未來延伸工作，非目前 V2 已完成內容。
>
> **V2 HPA Profile B**（`k8s_v2/hpa/hpa-demo-profile-b.yaml`）：
> min=1 / max=3 / CPU target 50%，專用於 1→2→3 擴縮 demonstration。
> 正式運作 HPA 仍使用 Profile A（min=3 / max=4 / CPU target 75%）。
> 兩者**不可同時** target 同一 Deployment；使用 Profile B 前需先 `kubectl delete hpa manufacturer-agent -n thesis`。


---

## 15. 最終結論

本 V2 架構並非目前已部署兩個獨立 Kubernetes Cluster，而是在本機 Docker Desktop Kubernetes 上，
以 Manufacturer 與 Customer 兩側的 Kubernetes workloads 模擬雙 Cluster 部署模型。此方式保留實際
系統的服務分區、網路通信與 mTLS 邊界，同時降低研究與開發階段所需的基礎設施成本。未來若需要進行
正式分散式部署，可再將兩側 workloads 分別部署至獨立 Kubernetes Cluster。
