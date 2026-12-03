# Thesis 專案：Kubernetes 全流程部署、服務流量路由、HPA 自動擴縮容與驗證實戰

> **文件性質**：本文件為「K8s 部署流程 + HPA 原理 + 專案實證」的教學筆記，依專案**現有證據**撰寫。
> **撰寫原則**：
> - 「**專案現況**」= 已於 repo 檔案（`k8s_v2/`、`docker-compose.yml`、`nginx/`、`thesis/load_tests/`）中實際存在並有字段證據的配置。
> - 「**K8s 通用原理**」= Kubernetes 標準概念，與本專案特定參數無關的通用說明。
> - 「**教學假設**」= 僅為說明公式/原理而使用的**非專案實際值**的數字範例，會明確標註。
> - 「**未確認 / 尚未驗證**」= 專案中**沒有**檔案證據或**沒有**實際測量結果，僅標示存在的可能性，絕不表述為「已完成／已啟用」。
> - 文中所有 `kubectl` 讀取類命令皆為**唯讀**；會改變 cluster 狀態的命令會明確標註「**需執行／變異**」。
> - 敏感值（密碼、金鑰、憑證內容）一律以 `<placeholder>` 或 Secret 名稱指代，**不內嵌實際內容**。

> **版本定位註記（Task 4 cross-ref）**：
> - 本文件為 **V2 部署 + HPA 全實戰**權威指南；**V1 部署指南**為 `k8s/README.md`（Composable 附加部署 + 本地 port-forward，著重 5-step secrets + 8-step deploy）。
> - HPA 參數（min/max/CPU 目標）**唯一**權威來源為 `k8s_v2/hpa/hpa.yaml`（Profile A）與 `k8s_v2/hpa/hpa-demo-profile-b.yaml`（Profile B）；本文件 §5.1 為其最完整的字段說明 + 公式 + 優先序教學。
> - 文中引用的效能數據與 HPA 實驗結果皆指向獨立結果檔；本文件不重複原始數據，僅作「原理 + 教學 + 排錯」用途。

---

## 目錄（TOC）

- [1. 專案 Kubernetes 架構總覽](#1-專案-kubernetes-架構總覽)
- [2. Kubernetes 部署全流程（由程式碼到可運行 Pod）](#2-kubernetes-部署全流程由程式碼到可運行-pod)
- [3. Kubernetes 資源的角色與關係](#3-kubernetes-資源的角色與關係)
- [4. 服務流量如何抵達 Pod（完整路徑）](#4-服務流量如何抵達-pod完整路徑)
- [5. HPA 自動擴縮容完整原理](#5-hpa-自動擴縮容完整原理)
- [6. HPA 擴容（Scale-up）時間軸](#6-hpa-擴容scale-up時間軸)
- [7. 流程圖（Mermaid）](#7-流程圖mermaid)
- [8. HPA 與 Cluster Autoscaler 差異](#8-hpa-與-cluster-autoscaler-差異)
- [9. 實際驗證命令與觀察方式](#9-實際驗證命令與觀察方式)
- [10. 負載測試與 HPA 驗證](#10-負載測試與-hpa-驗證)
- [11. 常見問題與排錯決策樹](#11-常見問題與排錯決策樹)
- [12. 面試重點與口頭回答](#12-面試重點與口頭回答)
- [附錄 A：主要設定檔清單](#附錄-a主要設定檔清單)
- [附錄 B：未確認項目清單](#附錄-b未確認項目清單)
- [附錄 C：圖表與 Mermaid 區塊統計](#附錄-c圖表與-mermaid-區塊統計)

---

## 1. 專案 Kubernetes 架構總覽

### 1.1 專案現況：本專案採用的編排環境（非假設）

| 項目 | 專案現況 | 證據 |
|---|---|---|
| Kubernetes 環境 | **Docker Desktop 內的 Kubernetes**（單節點），K8s 版本約 v1.34.1 | `k8s_v2/metrics-server/metrics-server.yaml` 頭部註記 |
| Namespace | `thesis`（單一命名空間，Manufacturer 與 Customer 兩側 workload 都位於此 ns） | `k8s_v2/namespace.yaml` |
| 映像來源 | 本地建置的 `thesis/<name>:local` 映像（`imagePullPolicy: IfNotPresent`），**非**外部 Registry | `k8s_v2/deployments/*.yaml` |
| 資料庫 | 兩個獨立 MariaDB Deployment（`customer-mariadb`、`manufacturer-mariadb`），各自綁定獨立 PVC | `k8s_v2/deployments/customer-mariadb.yaml`、`k8s_v2/deployments/manufacturer-mariadb.yaml`、`k8s_v2/pvc/*.yaml` |
| 對外入口 | Nginx Deployment（3 容器：nginx + customer-frontend + manufacturer-frontend），Service `ClusterIP`，port `80/443/8443`；本機存取以 `kubectl port-forward` 為主要方式 | `k8s_v2/deployments/nginx.yaml`、`k8s/README.md` |
| 自動擴縮 | 3 支 `HorizontalPodAutoscaler`（`autoscaling/v2`），目標 CPU `averageUtilization: 75`，`minReplicas: 3`、`maxReplicas: 4` | `k8s_v2/hpa/hpa.yaml` |
| 指標來源 | `metrics-server`（v0.7.2）部署於 `kube-system`，供 HPA 讀取 Pod CPU | `k8s_v2/metrics-server/metrics-server.yaml` |

> **重要澄清（非 Cluster Autoscaler）**：本專案**未**導入 Cluster Autoscaler（CA）或任何自動節點擴展機制；單節點 Docker Desktop K8s 環境下，HPA 只能在此單節點上調整 Pod 數量，**不會**增加實體節點數。相關說明見 §8。

### 1.2 服務架構表（K8s 側，依 `k8s_v2/deployments/*.yaml` 實際字段）

| 服務（Deployment / Service 名） | 容器鏡像 | Container Port | Service Port | 副本（YAML 內 `spec.replicas`） | 主要角色 |
|---|---|---|---|---|---|
| `customer-agent` | `thesis/customer-agent:local` | 5001（public HTTP）、5000（mTLS device） | 5001、5000 | 2 | Customer backend（Flask，gunicorn 多 worker） |
| `manufacturer-agent` | `thesis/manufacturer-agent:local` | 8000 | 8000 | 2 | Manufacturer backend（Django + gunicorn，mTLS 由 Nginx 終結） |
| `manufacturer-client` | `thesis/manufacturer-client:local` | 5002 | 5002 | 2 | 內部轉發層（Flask），經 Nginx `:8443` 回呼 Agent |
| `manufacturer-iota-worker` | `thesis/manufacturer-agent:local`（同映像，不同 command） | —（no HTTP port，跑 Django management command `process_iota_submissions`） | —（無獨立 Service） | 1 | IOTA 異步提交 Worker |
| `customer-mariadb` | `mariadb:11` | 3306 | 3306 | 1 | Customer DB（`customer_database`） |
| `manufacturer-mariadb` | `mariadb:11` | 3306 | 3306 | 1 | Manufacturer DB（`mydatabase`） |
| `nginx` | `nginx:1.27-alpine` + `thesis/customer-frontend:local` + `thesis/manufacturer-frontend:local`（同 Pod 側車） | 80、443、8443 | 80、443、8443 | 1 | 對外單一入口 + 靜態前端 + mTLS 終結 |

> **注意**：`manufacturer-iota-worker` 依 `k8s_v2/deployments/manufacturer-iota-worker.yaml` 僅有 Deployment（無 Service），它只讀寫 MariaDB、不承接 HTTP 流量。

### 1.3 與 Docker Compose 的關係（專案現況，非二擇一）

- `docker-compose.yml` 與 `k8s_v2/`（及舊版 `k8s/`）**並列存在**於同一 repo：
  - Compose 側：單一 `mariadb` service（一個 schema 同時服務兩側）、nginx `ports: 443/8443` 直接對 host、`depends_on` 表達啟動順序。
  - K8s V2 側：**拆成兩個獨立 MariaDB Pod**（`customer_database`、`mydatabase` 分開）、以 **Service DNS**（如 `customer-mariadb:3306`）取代 host 名、以 `initContainers` + `Job` 取代 `depends_on` 做就緒等待。
- `k8s/README.md` 明確說明：K8s 目錄是 Compose 的**附加**（additive）方案，Compose 保持可繼續運作，互不破壞。
- **CI 目前只跑 Compose 側的 E2E**：`.github/workflows/docker-e2e.yml` 用 `docker compose up -d` + smoke test（mTLS、customer API），**未**包含 `kubectl apply`、k8s 部署或 HPA 相關步驟（屬「**未確認**」：K8s 側是否已接入 CI 自動部署 pipeline，repo 中無證據）。

### 1.4 與 IOTA / 前端的邊界

- IOTA 上鏈採**異步**設計：Upload API 立即回 `202 accepted`，實際 submission 由 `manufacturer-iota-worker` 背景寫回 MariaDB（`SubmitBlockRecord` 等表的狀態欄位）。
- 前端以**側車**（sidecar）形式跑在 nginx Pod 內：`customer-frontend`、`manufacturer-frontend` 兩個容器把建置好的 `dist/` 複製到與 nginx 共享的 `emptyDir`（`customer-html`、`manufacturer-html`），nginx 以 filesystem 方式伺服靜態檔。
- ESP32 裝置端（device）經 `customer-agent:5000`（mTLS）回報 OTA 結果，本 K8s 文件**不涵蓋**裝置端韌體細節。

---

## 2. Kubernetes 部署全流程（由程式碼到可運行 Pod）

> 本節依「**程式碼 → 映像 → 資源物件 → Pod 就緒 → 流量入口**」的路徑拆成 14 步驟。
> 每個步驟標註：**角色／為何需要／對應專案檔與字段／如何驗證／常見失敗**。
> **命令標示慣例**：`[R]` = 唯讀命令（`kubectl get/describe/top/logs/exec`、`docker images` 等）；`[W]` = 會改變 cluster 狀態的命令（`kubectl apply/create/delete/scale/rollout restart/port-forward` 等），**只列出供教學說明，本文件不替使用者執行**。

### 步驟 1：準備本地 Kubernetes（Docker Desktop）
- **角色**：提供 Control Plane + 單 Worker Node。
- **為何需要**：所有 K8s 資源都需一個 running cluster 才能 `apply`。
- **專案現況**：Docker Desktop 內的 K8s，版本約 v1.34.1（見 `k8s_v2/metrics-server/metrics-server.yaml` 註記）。
- **驗證 [R]**：`kubectl get nodes` → 至少一筆 `docker-desktop`、`STATUS=Ready`。
- **常見失敗**：Docker Desktop 未開 K8s、或 node 長期 `NotReady`（資源不足／VM 記憶體上限太緊）。

### 步驟 2：確認本機映像已建置
- **角色**：K8s Deployment 的 `image` 欄位需要可拉取的映像。
- **專案現況**：全部 `imagePullPolicy: IfNotPresent`，本地映像命名為 `thesis/<name>:local`；前端映像 `thesis/customer-frontend:local`、`thesis/manufacturer-frontend:local` 亦需先建置。
- **建置命令 [W]（依 `k8s/README.md` §前置條件 2）**：
  ```bash
  docker build -f Dockerfile.customer-agent     -t thesis/customer-agent:local     .
  docker build -f Dockerfile.manufacturer-agent -t thesis/manufacturer-agent:local .
  docker build -f Dockerfile.manufacturer-client -t thesis/manufacturer-client:local .
  docker build -f thesis/customer_agent/frontend/customer/Dockerfile \
    -t thesis/customer-frontend:local thesis/customer_agent/frontend/customer
  docker build -f thesis/manufacturer_client/frontend/manufacturer/Dockerfile \
    -t thesis/manufacturer-frontend:local thesis/manufacturer_client/frontend/manufacturer
  ```
- **驗證 [R]**：`docker images | grep thesis` → 上述 5 支映像都存在。
- **常見失敗**：映像 tag 名稱與 YAML `image:` 欄位不一致 → Pod 落入 `ErrImagePull` / `ImagePullBackOff`。

### 步驟 3：建立 Namespace
- **角色**：邏輯隔離邊界。
- **專案檔**：`k8s_v2/namespace.yaml`（`metadata.name: thesis`，label `app.kubernetes.io/part-of: thesis`）。
- **命令 [W]**：`kubectl apply -f k8s_v2/namespace.yaml`
- **驗證 [R]**：`kubectl get ns thesis` → `Active`。

### 步驟 4：建立 PVC（持久化）
- **角色**：MariaDB 資料需在 Pod 重啟後仍存在。
- **專案檔**：`k8s_v2/pvc/customer-db-pvc.yaml`（`thesis-customer-mariadb-data`，`ReadWriteOnce`，`100Mi`）、`k8s_v2/pvc/manufacturer-db-pvc.yaml`（`thesis-manufacturer-mariadb-data`，`ReadWriteOnce`，`100Mi`）。
- **命令 [W]**：`kubectl apply -f k8s_v2/pvc/`
- **驗證 [R]**：`kubectl get pvc -n thesis` → `STATUS=Bound`。
- **常見失敗**：無對應 StorageClass／`Pending`（單節點本地通常用預設 `standard` StorageClass；若 `Pending`，查 `kubectl describe pvc` 看 `provisioner` 是否匹配）。

### 步驟 5：建立 ConfigMap
- **角色**：非機密設定／initdb 腳本／SQL seed 檔。
- **專案檔**：`k8s_v2/configmaps/v2-seed-scripts.yaml`（seed 腳本掛入 Job 的 `/seed` 與 `/sql/...`）。
- **命令 [W]**：`kubectl apply -f k8s_v2/configmaps/`
- **驗證 [R]**：`kubectl get cm -n thesis`。
- **常見失敗**：key 名稱與 Deployment/Job 內 `subPath`/`mountPath` 引用不一致 → 容器啟動時找不到檔。

### 步驟 6：建立 Secrets（機密）
- **角色**：DB 密碼、Django/IOTA 金鑰、mTLS 憑證。
- **專案現況**：Secret **不入 tracked YAML**（機密不進 Git）；`k8s/secrets/*.example.yaml` 為**範例**（`.example`），實際以 imperative 建立。依 `k8s/README.md` §「建立 K8s Secrets」，共 5 組：
  1. `thesis-db-creds`（`MYSQL_ROOT_PASSWORD`、`DB_INIT_PASSWORD`、`DB_PASSWORD`）
  2. `thesis-nginx-certs`（5 PEM，`nginx/certs/alias/`）
  3. `thesis-customer-agent-certs`（5 PEM）
  4. `thesis-manufacturer-agent-certs`（3 PEM）＋ `thesis-manufacturer-agent-secrets`（`DJANGO_SECRET_KEY`、`IOTA_PRIVATE_KEY_BASE64`）
  5. `thesis-manufacturer-client-certs`（3 PEM）
- **命令 [W]**：依 README 中 `kubectl create secret generic ... --from-literal / --from-file`。
- **驗證 [R]**：`kubectl get secret -n thesis`（只看名稱與 key 數，**不** `kubectl get secret ... -o yaml` 內嵌值）。
- **常見失敗**：Deployment 內 `secretKeyRef.name / key` 與實際 Secret 的 key 名稱不一致 → Pod `CreateContainerConfigError`。

### 步驟 7：部署 Metrics Server（HPA 前置）
- **角色**：為 HPA 的 `Resource/CPU` 指標提供資料。
- **專案檔**：`k8s_v2/metrics-server/metrics-server.yaml`（`kube-system`，image `registry.k8s.io/metrics-server/metrics-server:v0.7.2`；args `--kubelet-insecure-tls=true`、`--kubelet-preferred-address-types=InternalIP,Hostname`；Deployment + Service + RBAC + `APIService` 註冊）。
- **命令 [W]**：`kubectl apply -f k8s_v2/metrics-server/metrics-server.yaml`
- **驗證 [R]**：`kubectl get pods -n kube-system -l k8s-app=metrics-server` → `1/1 Running`；`kubectl top nodes` 能回傳數字（非報錯）。
- **常見失敗**：`FailedGetResourceMetric` 警告 → metrics-server 未 Ready，或後端 Pod 未設定 `resources.requests.cpu`（見 §11）。

### 步驟 8：部署 MariaDB（兩側各自獨立）
- **角色**：各側獨立 DB，避免共用實例的 schema 交織。
- **專案檔**：`k8s_v2/deployments/customer-mariadb.yaml`、`k8s_v2/deployments/manufacturer-mariadb.yaml`（各 `replicas: 1`、`strategy.type: Recreate`、綁定 PVC、`readinessProbe` 用 `exec: mariadb-admin ping`、`failureThreshold: 30`）。
- **命令 [W]**：`kubectl apply -f k8s_v2/deployments/customer-mariadb.yaml`（同 manufacturer-mariadb）；再 `kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=customer-mariadb -n thesis --timeout=120s`（[W] wait 本身唯讀阻塞，但不改狀態）。
- **驗證 [R]**：`kubectl get pods -n thesis -l app.kubernetes.io/name=customer-mariadb` → `1/1 Running`。
- **常見失敗**：第一次建立時需執行 initdb（掛入 ConfigMap 的 SQL）；若 PVC 已有舊資料，initdb **不會**重跑（MariaDB 官方映像只在空 data 目錄初始化）。

### 步驟 9：執行 DB Seed Job
- **角色**：將 seed 資料寫入兩個 DB。
- **專案檔**：`k8s_v2/jobs/v2-db-seed.yaml`（`initContainers` 依序 `wait-for-manufacturer-db`、`wait-for-customer-db`，均 `until mariadb-admin ping ...; do sleep 3; done`；主容器 `python:3.10-slim` 先 `pip install pymysql`，再分別以 `DB_HOST=manufacturer-mariadb` / `customer-mariadb` 執行 `run_manufacturer_seed.py`、`run_customer_seed.py`；`backoffLimit: 4`）。
- **命令 [W]**：`kubectl apply -f k8s_v2/jobs/v2-db-seed.yaml`；`kubectl wait --for=condition=complete job/thesis-v2-db-seed -n thesis --timeout=120s`。
- **驗證 [R]**：`kubectl get job -n thesis` → `COMPLETIONS=1/1`；`kubectl logs job/thesis-v2-db-seed` 看到 `ALL V2 SEEDS DONE`。
- **常見失敗**：DB 尚未 ready 即執行 → Job 重試至 `backoffLimit`；重跑前先 `kubectl delete job thesis-v2-db-seed -n thesis`（同 `k8s/README.md` 提醒）。

### 步驟 10：部署三個後端 Deployment
- **角色**：客戶端／製造端 API 服務。
- **專案檔**：`k8s_v2/deployments/customer-agent.yaml`、`manufacturer-agent.yaml`、`manufacturer-client.yaml`（各 `replicas: 2`；`resources.requests` cpu `250m`/mem `128Mi`、`limits` cpu `250m`/mem `256Mi`；各帶 `readinessProbe`/`livenessProbe`：`customer-agent`（port `5001`）、`manufacturer-client`（port `5002`）為 `tcpSocket`，`manufacturer-agent` 為 `httpGet /healthz/`（port `8000`、`scheme: HTTP`，詳見 §3.8）；mTLS 憑證以 Secret 掛至 `/certs`）。
- **命令 [W]**：`kubectl apply -f k8s_v2/deployments/customer-agent.yaml`（同另外兩支）。
- **驗證 [R]**：`kubectl rollout status deployment/customer-agent -n thesis`（[R] 唯讀追蹤）；`kubectl get pods -n thesis` → 各 `2/2` 容器 `Running`。
- **常見失敗**：`DB_HOST` 指向錯誤的 Service DNS、或 Secret key 缺失 → CrashLoopBackOff。

### 步驟 11：部署 IOTA Worker
- **角色**：IOTA 異步提交（Django management command）。
- **專案檔**：`k8s_v2/deployments/manufacturer-iota-worker.yaml`（`image: thesis/manufacturer-agent:local`，`command: ["python","manage.py","process_iota_submissions"]`，`replicas: 1`，`terminationGracePeriodSeconds: 400`）。
- **命令 [W]**：`kubectl apply -f k8s_v2/deployments/manufacturer-iota-worker.yaml`
- **驗證 [R]**：`kubectl logs -f -n thesis $(kubectl get pod -n thesis -l app.kubernetes.io/name=manufacturer-iota-worker -o name | head -1)` 看到 poll pending rows 的日誌。

### 步驟 12：部署 Nginx（對外入口 + 前端側車）
- **角色**：對外 HTTPS（`:443`）、mTLS（`:8443`）、靜態前端。
- **專案檔**：`k8s_v2/deployments/nginx.yaml`（3 容器：`nginx` + `customer-frontend` + `manufacturer-frontend`；共享 `emptyDir` 傳靜態檔；ConfigMap `thesis-nginx-conf` 掛 `nginx.conf`/`customer.conf`/`manufacturer.conf`；Secret `thesis-nginx-certs` 掛 `/etc/nginx/certs`）。
- **命令 [W]**：`kubectl apply -f k8s_v2/deployments/nginx.yaml`；`kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=nginx -n thesis --timeout=60s`。
- **驗證 [R]**：`kubectl get pods -n thesis` → nginx Pod `3/3 Running`。
- **常見失敗**：前端映像未建置 → sidecar `ErrImagePull`；憑證檔名與 `conf.d/*.conf` 引用路徑不一致 → nginx 啟動即掛。

### 步驟 13：部署 HPA（自動擴縮）
- **角色**：依 CPU 使用率自動調整後端副本數。
- **專案檔**：`k8s_v2/hpa/hpa.yaml`（3 支 HPA：`manufacturer-agent`、`customer-agent`、`manufacturer-client`，皆 `autoscaling/v2`，`minReplicas: 3`、`maxReplicas: 4`、CPU `averageUtilization: 75`；參數值以本 YAML 為唯一權威來源。檔首註記說明 HPA 數字源自 V1 k6 测量（100 VU→36% 失敗率→2 Pods 下限、200 VU→38% 失敗率→3–4 Pods 必要；註記中「~2 CPU + 1.5GB RAM」為早期粗略描述，本專案 in-cluster kubectl 精確證據為 4 allocatable cores / ~7.62 GiB，見 §8.2 校正）。
- **命令 [W]**：`kubectl apply -f k8s_v2/hpa/hpa.yaml`
- **驗證 [R]**：`kubectl get hpa -n thesis` → 3 支皆有 `MIN/MAX`、`REPLICAS`、`TARGETS`、`AGE` 欄位；`kubectl describe hpa -n thesis` 看 `events` 與 `conditions`。
- **注意（專案現況）**：`spec.replicas: 2`（Deployment YAML）與 HPA `minReplicas: 3` 不一致 → **一旦 HPA 生效，實際副本數以 HPA 為準（≥3）**；Deployment 的 `replicas: 2` 只會在 HPA 未套用（尚未 `kubectl apply` HPA）時才是初始值。

### 步驟 14：（選用）Demo HPA Profile B
- **角色**：展示 1→2→3 縮放序列（`k8s_v2/hpa/hpa-demo-profile-b.yaml`，`manufacturer-agent-demo`，`minReplicas: 1`、`maxReplicas: 3`、CPU `averageUtilization: 50`）。
- **專案現況**：`thesis/load_tests/results/latest/hpa/hpa-profile-b-summary.md` 記錄了一次非正式 demo 實際觸發 `1→2`、`2→3`。
- **注意**：Docker Desktop 單節點上「擴展 Pod」不等於「增加實體算力」，只是更多 Pod 分攤同一節點的 CPU。

**HPA Profile B 切換與還原操作**（依 `k8s_v2/hpa/hpa.yaml` 與 `k8s_v2/hpa/hpa-demo-profile-b.yaml` 實際內容）：

> Profile A（正式）：`k8s_v2/hpa/hpa.yaml` → 3 支 HPA（`manufacturer-agent`、`customer-agent`、`manufacturer-client`），`min=3 / max=4 / CPU 75%`。
> Profile B（Demo）：`k8s_v2/hpa/hpa-demo-profile-b.yaml` → 1 支 HPA（`manufacturer-agent-demo`），target 同一 `manufacturer-agent` Deployment，`min=1 / max=3 / CPU 50%`。
> 兩支 HPA 同時 target `manufacturer-agent` 會衝突，**不可同時存在**。

**切換至 Profile B [W]**：

| # | 步驟 | 命令 |
|---|---|---|
| 1 | 確認目前 Profile A HPA 存在 | `kubectl get hpa manufacturer-agent -n thesis` |
| 2 | 移除會與 Profile B 衝突的 HPA | `kubectl delete hpa manufacturer-agent -n thesis` |
| 3 | 確認 `manufacturer-agent` Deployment 存在且 Ready | `kubectl get deployment manufacturer-agent -n thesis` |
| 4 | 手動縮回 `manufacturer-agent` 到 1 replica（Profile B `min=1` 起點） | `kubectl scale deployment/manufacturer-agent -n thesis --replicas=1` |
| 5 | 套用 Profile B | `kubectl apply -f k8s_v2/hpa/hpa-demo-profile-b.yaml` |
| 6 | 確認 Profile B HPA 狀態 | `kubectl get hpa manufacturer-agent-demo -n thesis` → `MIN=1`、`MAX=3`、`TARGETS≈50%` |
| 7 | 確認 Pod 數與狀態 | `kubectl get pods -n thesis -l app.kubernetes.io/name=manufacturer-agent` → 1 個 Ready |

> **注意**：步驟 2 只刪除 `manufacturer-agent` 這一支 HPA；`customer-agent` 與 `manufacturer-client` 的 HPA 不受影響。Profile B 只 target `manufacturer-agent`。

**還原至 Profile A [W]**：

| # | 步驟 | 命令 |
|---|---|---|
| 1 | 移除 Profile B HPA | `kubectl delete hpa manufacturer-agent-demo -n thesis` |
| 2 | 確認 `manufacturer-agent` Deployment 仍在（Profile B 是 HPA 物件，非獨立 Deployment；不需清理） | `kubectl get deployment manufacturer-agent -n thesis` |
| 3 | 套用 Profile A（3 支 HPA） | `kubectl apply -f k8s_v2/hpa/hpa.yaml` |
| 4 | 確認 3 支 Profile A HPA 皆存在 | `kubectl get hpa -n thesis` → `manufacturer-agent`、`customer-agent`、`manufacturer-client` |
| 5 | 確認 `manufacturer-agent` replicas 被 HPA 拉回 `minReplicas=3` | `kubectl get deployment manufacturer-agent -n thesis` → `READY 3/3` |
| 6 | 驗證 Pod 狀態 | `kubectl get pods -n thesis` → 全部 Ready |

> 還原後 `manufacturer-agent-demo` HPA 已不存在；`manufacturer-agent` 由 Profile A 的 `manufacturer-agent` HPA 管理（`min=3 / max=4 / CPU 75%`）。

> **流程小結**：步驟 1–6 為**基礎設施**（cluster、映像、ns、pvc、cm、secret），步驟 7 為 **HPA 前置**，步驟 8–12 為**業務 workload**，步驟 13–14 為**彈性容量**。所有 `[W]` 命令本文件**不執行**，僅說明順序與驗證方式。

---

## 3. Kubernetes 資源的角色與關係

> 本節對每個概念依「**解決什麼問題／與其他資源關係／本專案如何使用／缺少會怎樣**」說明。
> 專案**未使用**或**未確認**的概念會明確標示「**K8s 概念補充**」或「**未確認**」。

### 3.1 Cluster / Control Plane / Worker Node
- **解決什麼**：Cluster 是 K8s 的執行單位；Control Plane 負責排程與狀態維護（API Server、Scheduler、etcd、Controller Manager）；Worker Node 實際跑 Pod。
- **關係**：Node 註冊到 Cluster；Pod 由 Scheduler 排到某 Node。
- **專案現況**：Docker Desktop K8s 為**單節點**，control-plane 與 worker 在同一節點（`node-role.kubernetes.io/control-plane` taint 存在，故 metrics-server 需 `tolerations` 才能排上去）。
- **缺少會怎樣**：無。

### 3.2 Pod / Container
- **解決什麼**：Pod 是 K8s 最小排程單位，可含多個共享 network/storage 的 Container。
- **專案現況**：大多數 Deployment 為**單容器 Pod**；唯獨 `nginx` 是**多容器 Pod**（nginx + customer-frontend + manufacturer-frontend，共享 `emptyDir`）。
- **缺少會怎樣**：N/A（Pod 是必須）。

### 3.3 Deployment / ReplicaSet
- **解決什麼**：Deployment 管理「期望副本數」與滾動更新；背後由 ReplicaSet 實際維持 Pod 數量。
- **專案現況**：所有 workload 都用 Deployment（`spec.replicas`）；DB 用 `strategy.type: Recreate`（先刪舊再建新，避免雙寫同 PVC）。
- **缺少會怎樣**：無 Deployment → 沒有「自動拉回期望副本數」的能力，Pod 被刪不會自動補。

### 3.4 Service / EndpointSlice
- **解決什麼**：Service 提供穩定 IP/DNS 名，背後動態對應到符合 `selector` 的 Pod；EndpointSlice 記錄「哪些 Pod 目前可被路由」。
- **專案現況**：所有後端皆有 ClusterIP Service；後端之間以 **Service DNS 名**互相呼叫（如 `DB_HOST: customer-mariadb`、`UPLOAD_URL: https://nginx:8443/...`）。
- **缺少會怎樣**：無 Service → 後端 Pod 改名／重啟後，呼叫方硬編的 Pod IP 失效；本專案依賴 DNS 名，缺 Service 即斷鏈。

### 3.5 Ingress
- **K8s 概念補充**：Ingress 是「按 host/path 路由到不同 Service」的 L7 邊界，需 Ingress Controller（如 ingress-nginx）實作。
- **專案現況**：**未使用 Ingress**。對外路由完全由 **Nginx（自己部署的 Pod）** 依 `server_name`/`location` 處理；Ingress Controller 在本專案**未確認是否安裝**（repo 無 Ingress 物件、無 IngressClass、無 Ingress Controller Deployment）。
- **缺少會怎樣**：無影響（本專案不走 Ingress 路徑）。

### 3.6 ConfigMap / Secret
- **解決什麼**：把「非機密」與「機密」設定從映像中解耦，可獨立更新不改映像。
- **專案現況**：ConfigMap（`k8s_v2/configmaps/v2-seed-scripts.yaml`、Nginx conf）；Secret（機密不入 Git，imperative 建立，見步驟 6）。
- **缺少會怎樣**：DB 密碼、mTLS 憑證缺失 → Pod 起不來或 mTLS 握手失敗。

### 3.7 Resource `requests` / `limits`
- **解決什麼**：`requests` 決定排程時「保證」給 Pod 的資源；`limits` 是硬上限（超了 CPU 被 throttle、Memory 被 OOMKilled）。
- **專案現況**：後端三服務 `requests` cpu `250m`/mem `128Mi`、`limits` cpu `250m`/mem `256Mi`（依 `k8s_v2/deployments/*.yaml`）。
- **與 HPA 的關係（關鍵）**：本專案 HPA 的 `averageUtilization`（百分比）**是相對於 `requests` 計算的**，不是相對於節點總量。換言之：`HPA 觀測到的 CPU% = Pod 實際用掉的 CPU / requests.cpu`。沒設定 `requests.cpu` → HPA 會報告 `<unknown>`、不觸發（見 §11、§10）。
- **缺少會怎樣**：無 `requests` → HPA 失效；無 `limits` → 單 Pod 可能吃滿整個節點，導致其他 Pod 被擠壓（本專案 250m limit 正是「一個 Pod 最多用 250m」以保護多副本分攤）。

### 3.8 Probes（Readiness / Liveness / Startup）
- **解決什麼**：Readiness 決定「此 Pod 是否可接收流量」；Liveness 決定「此 Pod 是否卡死需重啟」；Startup 保護慢啟動應用。
- **專案現況**：
  - **後端（manufacturer-agent）**：已改用 `httpGet: /healthz/` probe（readiness + liveness 均 `httpGet /healthz/ port 8000 HTTP`），見 Task 14 完成狀態。
  - **nginx**：仍用 `tcpSocket: port 80` probe（未改，超出本輪授權範圍）。
  - **MariaDB**：用 `exec: mariadb-admin ping`（`failureThreshold: 30` 容忍首次初始化慢）。
  - **未用** `startupProbe`（K8s 概念補充）。
- **缺少會怎樣**：無 Readiness → 流量可能打在尚未就緒的 Pod（DB 首次初始化期間）。

### 3.9 HPA（Horizontal Pod Autoscaler）
- 詳見 §5、§6。
- **專案現況**：3 支（`k8s_v2/hpa/hpa.yaml`）+ 1 支 Demo（`hpa-demo-profile-b.yaml`）。

### 3.10 Metrics Server
- **解決什麼**：實作 `metrics.k8s.io` API，向 kubelet 抓取 Pod/Node 的 CPU/Memory，供 `kubectl top` 與 HPA 使用。
- **專案現況**：`k8s_v2/metrics-server/metrics-server.yaml` 已提供（v0.7.2，`kube-system`）。
- **缺少會怎樣**：`kubectl top` 報「Metrics API not available」、HPA 無指標可用 → 完全不縮放。

### 3.11 Cluster Autoscaler（**未使用**）
- **K8s 概念補充**：CA 依「Pending Pod 缺資源」自動**增加節點**（不是 Pod）。
- **專案現況**：**未導入**；Docker Desktop 單節點環境本身也無多節點可擴。見 §8 差異說明。

---

## 4. 服務流量如何抵達 Pod（完整路徑）

> 依本專案**實際架構**（ClusterIP Service + Nginx 對外 + `port-forward` 為本機入口），非假設 LoadBalancer/Ingress。

### 4.1 Customer 側（HTTP/HTTPS）
```
Browser / 外部 client
   │  https://localhost:443   (本機: kubectl port-forward svc/nginx 443:443)
   ▼
Nginx Pod (:443, TLS termination: ssl_certificate)
   ── 路由 location /api/
   ── Nginx customer.conf: proxy_pass http://customer-agent:5001 (plain HTTP upstream; Task 9 修正)
   ▼
customer-agent Service (ClusterIP :5001 → targetPort 5001, TCP 轉發，無 TLS 處理)
   │ selector: app.kubernetes.io/name=customer-agent
   ▼
EndpointSlice（目前 3 個 ready Pod IP）
   │ round-robin / 預設 kube-proxy 轉發
   ▼
customer-agent Pod :5001 (gunicorn, plain HTTP)
```
- **各層說明**：
  - `Service` 是 ClusterIP，**不對 host 開 port**；本機唯一入口是 `port-forward`（或 Docker Desktop 的 mock `LoadBalancer`，依 `k8s/README.md` 可選）。
  - K8s Service 只做 TCP 轉發（`targetPort: 5001` → Pod `:5001`），**不會**將 HTTP 轉換為 HTTPS，也不會終結 TLS。
  - Gunicorn 啟動於 `:5001` 時無 `--keyfile` / `--certfile`（plain HTTP）；Nginx `customer.conf` 以 `proxy_pass http://customer-agent:5001` 連線（plain HTTP upstream）。**Task 9 已修正並完成整合測試**：原 `proxy_pass https://` 與 Gunicorn plain HTTP 存在協定不一致，已於 `nginx/conf.d/customer.conf` 改為 `http://`，並移除 `proxy_ssl_server_name` / `proxy_ssl_verify` 兩行（HTTPS upstream 專用參數，plain HTTP 下無效）。K8s ConfigMap `thesis-nginx-conf` 已確認與修正後檔案同步（`proxy_pass http://`，無 `proxy_ssl_*` 殘留）；重啟 nginx Deployment 後新 Pod 內配置完全一致，upstream 直測與 E2E HTTPS 路徑均回傳 HTTP 200。
  - **Customer `:443` 與 Manufacturer `:8443` 路徑區分（Task 12 補充）**：上述「upstream 直測與 E2E HTTPS 路徑均回傳 HTTP 200」特指 **Customer 側 `:443` 路徑**（`/api/` → `customer-agent:5001`）。Manufacturer 側 `:8443` mTLS 路徑（`/manufacturer/agent/`）以有效憑證請求時回傳 HTTP 404。**Task 13 已確認**：`log_format main` 新增 `upstream_addr` / `upstream_status` / `upstream_response_time` 欄位後，access log 直接記錄 `upstream_addr`（實測樣例值 `10.102.187.156:8000`，為該次測試時 `manufacturer-agent` Pod 的 Cluster IP，**Pod 重建後會變動**，非固定值）`upstream_status="404"`，證實 404 來自 Django upstream（`manufacturer-agent:8000`），非 Nginx 本身拒絕。無憑證請求則 `upstream_addr="-"`，由 Nginx mTLS 層直接回傳 400。兩路徑結果不可互相套用。
  - `EndpointSlice` 只收錄 **Readiness 通過**的 Pod；HPA 剛擴出的新 Pod 需先通過 `readinessProbe` 才會被加入 EndpointSlice，在此之前**不**收到流量。

### 4.2 Manufacturer 側（mTLS `:8443`）
```
持有 client cert/key 的 caller (ex. manufacturer-client 容器)
   │  https://nginx:8443/manufacturer/...  (in-cluster DNS; mTLS: ssl_verify_client on)
   ▼
Nginx Pod (:8443)  ── location /manufacturer/agent/  ──▶  manufacturer-agent Service :8000
                     ── location /manufacturer/client/ ──▶  manufacturer-client Service :5002
                                          ▼
                              對應 EndpointSlice → Pod :8000 / :5002
```
- **關鍵（專案現況）**：`manufacturer-client` 依 `UPLOAD_URL`/`HISTORY_URL`（`https://nginx:8443/manufacturer/agent/...`）**繞經 Nginx** 回呼 `manufacturer-agent`，而非直接連 Agent（這是 compose 與 k8s 共用的設計）。

### 4.3 內部後端 → DB
```
後端 Pod (DB_HOST=customer-mariadb / manufacturer-mariadb, :3306)
   ▼
mariadb Service (ClusterIP :3306) → EndpointSlice → 單個 MariaDB Pod :3306
```

### 4.4 本機對外可達性（Docker Desktop 限制，專案現況）
- Docker Desktop K8s **無真實 NodePort host mapping**；依 `k8s/README.md`：
  - 預設建議 `kubectl port-forward -n thesis svc/nginx 443:443 8443:8443`（本機）或 `... 18443:443`（壓測用，見 §10）。
  - 若需固定 host port，可把 Service 改為 `LoadBalancer`（Docker Desktop 提供 mock LB）或 `NodePort`，實際 port 需 `kubectl get svc -n thesis` 確認。
- **負載測試注意**（專案現況，來自 `gunicorn-fix-report.md` §1、§3）：透過 `port-forward` 跑高併發 k6 時，**port-forward 本身會飽和**，量到的 RPS/p95 受測速框架天花板影響，非系統真實極限；**正式數據**改用 in-cluster `manufacturer-k6` Pod 直連 `https://nginx:8443`（見 §10）。

---

## 5. HPA 自動擴縮容完整原理

### 5.1 HPA 物件各字段（依 `k8s_v2/hpa/hpa.yaml` 實際字段）

| 字段（`spec.` 下） | 本專案值 | 意義 |
|---|---|---|
| `scaleTargetRef.kind` | `Deployment` | 縮放目標是 Deployment（自動跟隨其 ReplicaSet） |
| `scaleTargetRef.name` | `manufacturer-agent` / `customer-agent` / `manufacturer-client` | 目標 Deployment 名 |
| `minReplicas` | `3` | HPA 縮到的**下限**（負載結束後回到 3） |
| `maxReplicas` | `4` | HPA 擴到的**上限** |
| `metrics[].type` | `Resource` | 用「資源用量」指標（非 external/pod/objects 指標） |
| `metrics[].resource.name` | `cpu` | 指標是 CPU |
| `metrics[].resource.target.type` | `Utilization` | 目標是「相對於 requests 的百分比」 |
| `metrics[].resource.target.averageUtilization` | `75` | 目標：所有目標 Pod 的**平均** CPU% = 75%（相對於各自 `requests.cpu`） |

> **HPA 覆蓋範圍**：`hpa.yaml` 只包含 `manufacturer-agent`、`customer-agent`、`manufacturer-client` 三支 HPA。
> `manufacturer-iota-worker` 為獨立 `replicas: 1` Deployment，**不在 HPA 自動擴縮範圍內**；
> 如需擴 Worker 須手動 `kubectl scale`（本專案未實作）。
>
> **HPA Profile A vs Profile B 使用情境**：
> - **Profile A**（`hpa.yaml`）：正式運作配置，`min=3 / max=4 / CPU 75%`，長期保持。
> - **Profile B**（`hpa-demo-profile-b.yaml`）：Demo 專用，`min=1 / max=3 / CPU 50%`，用於 1→2→3 擴縮展示。
> - 兩者**不可同時 target 同一 Deployment**；切換前需先 `kubectl delete hpa <name> -n thesis`。
> - Profile B 不影響其他兩支 HPA（`customer-agent` / `manufacturer-client`），只針對 `manufacturer-agent`。

### 5.2 `averageUtilization` 的關鍵前提（與 `requests` 的關係）
- `Utilization` 型 CPU 指標的分母是 **Pod 的 `requests.cpu`**，不是節點總量、也不是 `limits`。
- 本專案後端 `requests.cpu = 250m`。因此：
  - 「單 Pod 用 187m CPU」= 187/250 ≈ **75%**，接近 `averageUtilization: 75` 的觸發點。
  - 這解釋了 `gunicorn-fix-report.md` §5 的觀測：「3 個 customer-agent pods 各 ~170–188m cores（共 ~550m，接近 75% 閾值觸發點）」。
- **若未設定 `requests.cpu`** → 分母不存在 → HPA 回報 `<unknown>`、不觸發（§11 排錯）。

### 5.3 期望副本數公式（K8s 通用原理）
HPA 依以下公式計算「目標副本數」（再 clamp 到 `[minReplicas, maxReplicas]`）：

$$
\text{desired\_replicas} \;=\; \left\lceil \frac{\text{current\_replicas} \times \text{current\_avg\_cpu\%}}{\text{target\_cpu\%}} \right\rceil
$$

- `current_avg_cpu%` = 所有目標 Pod 實際 CPU%（相對各自 requests）的**平均值**。
- 本專案 `target_cpu% = 75`。

> **教學假設（非專案實測值）**：假設某服務 `current_replicas = 2`、`current_avg_cpu% = 90`、`target_cpu% = 60`：
> `desired = ceil(2 × 90 / 60) = ceil(3.0) = 3` → HPA 會把副本從 2 調到 3。
> 此範例數字**僅用於說明公式**，與本專案實際的 `3/4 @75%` 設定**無關**，勿誤讀為本專案設定值。

### 5.4 縮放週期與穩定化（K8s 通用原理）
- HPA controller **定期**（預設 ~15–20s 一次）重算 `desired_replicas`。
- **Scale-up** 預設較快（pre-1.21 無 stabilization；1.21+ 預設 scale-up 無穩定化窗口＝可立即加 Pod；scale-down 預設 300s stabilization 以防抖動）。
- **本專案未設定 `behavior` 欄位**（`k8s_v2/hpa/hpa.yaml` 沒有 `spec.behavior.scaleUp/scaleDown`、無 `stabilizationWindowSeconds`、無 `selectPolicy`/`policies`）→ 全部採用 **K8s 預設值**（K8s 通用原理；本專案未自訂）。
- 實際觀測到的「負載結束後回到 3（min）」即為 min/max 夾值＋預設縮容行為的結果（`gunicorn-fix-report.md` §5）。

### 5.5 本專案 HPA 與 Deployment `replicas` 的優先序（專案現況）
- Deployment YAML 寫 `spec.replicas: 2`，但 HPA `minReplicas: 3`：
  - **HPA 尚未 `apply` 時** → 副本數 = 2（Deployment 值）。
  - **HPA `apply` 後** → 副本數被 HPA 拉至 `minReplicas`（3），之後在 3↔4 間隨 CPU 調整。
  - 兩者是「同一個 Deployment、兩方寫 `spec.replicas`」，**最後寫入者短暫生效**，但 HPA 會下一個控制循環再校正回自己的值，故長期以 HPA 為準。

---

## 6. HPA 擴容（Scale-up）時間軸

> 以下 12 個階段是「**K8s 通用原理**」的完整事件鏈；**本專案有對應實證**的部分會標註證據檔。

| # | 階段 | 發生了什麼 | 本專案證據／說明 |
|---|---|---|---|
| 1 | 負載上升 | k6/真實流量打到 Nginx → 後端 Service → Pod；Pod CPU 爬升 | `gunicorn-fix-report.md` §5（soak 期間 customer-agent 3 pod 各 ~170–188m） |
| 2 | metrics-server 抓到新 CPU | kubelet 暴露 CPU，metrics-server 定期 scrape | `k8s_v2/metrics-server/metrics-server.yaml` |
| 3 | HPA 控制循環讀取指標 | HPA 經 `metrics.k8s.io` 取「平均 CPU%」 | `kubectl describe hpa` 的 `SuccessfulGetResourceMetric` event |
| 4 | 計算 desired replicas | 依 §5.3 公式 → 超越 `maxReplicas`？否→clamp；超 `min`？是 | 本專案：3→4 是上限（`maxReplicas: 4`） |
| 5 | 寫入 `spec.replicas` | HPA 更新目標 Deployment 的 `spec.replicas` | event：`SuccessfulRescale ... New size: 4; reason: cpu resource utilization (percentage of request) above target`（`gunicorn-fix-report.md` §5） |
| 6 | ReplicaSet 擴 Pod | RS 看到期望 4、現有 3 → 建立 1 個新 Pod | 新 Pod 狀態 `Pending`→`ContainerCreating` |
| 7 | 排程（Scheduler） | 把新 Pod 排到某 Node（單節點：唯一的 node） | 單節點環境下無「無 node 可排」問題（那是 CA 場域） |
| 8 | 拉映像／起容器 | `IfNotPresent`（本地映像已存在，拉取快） | `k8s_v2/deployments/*.yaml` 的 `imagePullPolicy` |
| 9 | Readiness Probe | 新 Pod 需通過 `tcpSocket` readiness 才入 EndpointSlice | 後端 `readinessProbe.tcpSocket`（依各自 YAML） |
| 10 | 加入 EndpointSlice | 新的 pod IP 被 K8s 加入對應 Service 的 EndpointSlice | 從此刻起該 Pod **才**開始收流量 |
| 11 | 流量分攤 | 總負載被分到 4 個 Pod，單一 Pod CPU% 下降 | 單 Pod CPU 回落至 < 75% → 停止再擴 |
| 12 | 穩定／回落 | 負載消失後 CPU% < 目標 → HPA 依 min/max 逐步縮回 `minReplicas`(3) | `gunicorn-fix-report.md` §5（負載後回到 3）；Demo 檔亦見 1→2→3 再還原 |

### 6.1 本節重要澄清（勿誤解）
1. **HPA 增加的是 Pod，不是 Node**：若節點資源不夠放新 Pod，新 Pod 會卡 `Pending`（無容量）。**HPA 無法自己擴節點**——那是 Cluster Autoscaler 的職責（本專案**未導入**，見 §8）。
2. **沒有「一定延遲保證」**：上表是事件順序，實際每步時長依環境而異；本專案 `metrics-server` 有間歇性 kubelet scrape 超時（見證據檔），可能延遲步驟 2→3。
3. **Pod 可能 Pending 的風險**：本專案單節點、多副本分攤 250m limit 的 CPU；若節點整體 CPU 已 ~90%+（證據檔多次提到 node CPU ~91–93%），新 Pod 排上去可能立即被 cgroup throttle，**不代表**「Pod 多＝總算力多」。
4. **Demo 1→2→3 是「非正式」**：`hpa-profile-b-summary.md` 明載為 3min 短負載 demo，非 30-min soak 重測。

---

## 7. 流程圖（Mermaid）

> 以下 5 張圖對應需求 A–E。圖中標註 `【專案現況】`/`【K8s 通用】`/`【選用/未確認】` 以與正文一致。

### 圖 A：由程式碼到 K8s 運行（含映像建置與資源套用順序）

```mermaid
flowchart TD
    A["Source code<br/>(thesis/*, nginx/, docker/)"] --> B["docker build -t thesis/<name>:local<br/>[W] 依 k8s/README.md §前置條件"]
    B --> B1{"imagePullPolicy: IfNotPresent<br/>本地映像已存在?"}
    B1 -- 否 --> B2["ErrImagePull / ImagePullBackOff"]
    B1 -- 是 --> C
    C["kubectl apply namespace / pvc / configmaps<br/>[W] k8s_v2/namespace.yaml, pvc/, configmaps/"]
    C --> D["kubectl create secret ...<br/>[W] DB creds + 4 組 mTLS 憑證 (imperative, 不入 Git)"]
    D --> E["kubectl apply -f k8s_v2/metrics-server/metrics-server.yaml<br/>[W] HPA 前置"]
    E --> F["Deployment: mariadb → wait ready"]
    F --> G["Job: thesis-v2-db-seed → complete"]
    G --> H["Deployment: customer-agent / manufacturer-agent / manufacturer-client<br/>+ manufacturer-iota-worker + nginx (sidecars)"]
    H --> I["kubectl apply -f k8s_v2/hpa/hpa.yaml<br/>[W] 3 支 HPA (min=3, max=4, CPU 75%)"]
    I --> J["kubectl get pods -n thesis → 全部 Ready<br/>[R] 部署完成"]
```

### 圖 B：服務架構與流量路徑（本專案實際：ClusterIP + Nginx + port-forward）

```mermaid
flowchart LR
    subgraph EXT["External"]
        BR["Browser / Client"]
        K6["k6 in-cluster Pod<br/>(load test)"]
    end
    subgraph NGX["nginx Pod (3 containers)"]
        NG["nginx :80/:443/:8443"]
        CF["customer-frontend (sidecar)"]
        MF["manufacturer-frontend (sidecar)"]
        NG -. "shared emptyDir 靜態檔" .- CF
        NG -. "shared emptyDir 靜態檔" .- MF
    end
    subgraph SVC["Services (ClusterIP)"]
        SCA["customer-agent:5001/5000"]
        SMA["manufacturer-agent:8000"]
        SMC["manufacturer-client:5002"]
        SCM["customer-mariadb:3306"]
        SMAM["manufacturer-mariadb:3306"]
    end
    subgraph PODS["Pods (EndpointSlice targets)"]
        PCA["customer-agent Pods x3-4 (HPA)"]
        PMA["manufacturer-agent Pods x3-4 (HPA)"]
        PMC["manufacturer-client Pods x3-4 (HPA)"]
        IW["manufacturer-iota-worker<br/>(replicas=1, 無 HPA)"]
    end
    BR -- "https://localhost:443<br/>kubectl port-forward svc/nginx" --> NG
    K6 -- "in-cluster: https://nginx:8443 (mTLS)" --> NG
    NG -- "location /api/ → HTTP<br/>proxy_pass http://customer-agent:5001<br/>(plain HTTP; Task 9 修正)" --> SCA --> PCA
    NG -- "location /manufacturer/agent/<br/>→ plain HTTP :8000<br/>(mTLS 已於 :8443 終結)" --> SMA --> PMA
    NG -- "location /manufacturer/client/<br/>→ plain HTTP :5002" --> SMC --> PMC
    PMA -- "DB_HOST=manufacturer-mariadb" --> SMAM
    PCA -- "DB_HOST=customer-mariadb" --> SCM
    PMA -. "Upload/History 經 Nginx mTLS" .-> NG
    PMA -- "INSERT pending:" --> IW
    IW -- "poll / IOTA 上鏈" --> PMA
```

> **圖 B 協定標籤說明**：
>
> **Customer API（`customer-agent:5001`）**：
> - Nginx `customer.conf` 設定 `proxy_pass http://customer-agent:5001`（plain HTTP upstream）。
> - **Task 9 修正並完成整合測試**：原設定為 `proxy_pass https://customer-agent:5001`（HTTPS upstream），與 Gunicorn plain HTTP 存在協定不一致。已改為 `http://`，並移除 `proxy_ssl_server_name` / `proxy_ssl_verify`（plain HTTP 下無效）。K8s ConfigMap `thesis-nginx-conf` 已同步；重啟 nginx Deployment 後新 Pod 配置完全一致，upstream 直測與 E2E HTTPS 路徑均回傳 HTTP 200。
> - Gunicorn 啟動於 `:5001` 時無 `--keyfile` / `--certfile`，實際為 plain HTTP，與 Nginx upstream 協定一致。
> - Browser → Nginx 仍為 HTTPS（`listen 443 ssl`），Nginx → Customer Agent 為 plain HTTP（upstream 層）；兩層互不影響。
>
> **Manufacturer 側（`manufacturer-agent:8000`、`manufacturer-client:5002`）**：
> - Nginx 以 plain HTTP 連到 upstream（mTLS 已在 `:8443` 入口終結，上游不需再加密）。
>
> **IOTA Worker（`manufacturer-iota-worker`）**：
> - 獨立 Deployment，`replicas: 1` 固定，**不在 HPA 自動擴縮範圍內**；與 `manufacturer-agent` 同 Pod image（`thesis/manufacturer-agent:local`），但以 `python manage.py process_iota_submissions` 執行。

### 圖 C：HPA Scale-up 與失敗分支（結合 §6 時間軸）

```mermaid
flowchart TD
    S0["負載上升<br/>Pod CPU% 爬升"] --> S1["metrics-server scrape kubelet"]
    S1 -->| scrape 超時/抖動 | F1["event: FailedGetResourceMetric<br/>HPA 暫無指標 → 本輪不縮放<br/>(見證據: 間歇性 warning)"]
    F1 --> S1
    S1 --> S2["HPA 取到 平均 CPU%"]
    S2 --> S3{"desired = ceil(cur × cur% / 75)<br/>介於 min(3) 與 max(4)?"}
    S3 -->| 否 (desired>4) | S4["clamp 到 maxReplicas=4"]
    S3 -->| 是 | S5["寫入 spec.replicas"]
    S4 --> S5
    S5 --> S6["ReplicaSet 新增 Pod"]
    S6 --> S7{"節點有容量?<br/>(單節點 Docker Desktop)"}
    S7 -->| 無 | F2["Pod Pending (無可排容量)<br/>需擴節點 → Cluster Autoscaler<br/>【選用/未確認: 本專案未導入 CA】"]
    S7 -->| 有 | S8["ContainerCreating (IfNotPresent)"]
    S8 --> S9["readinessProbe 通過"]
    S9 --> S10["加入 EndpointSlice → 開始收流量"]
    S10 --> S11["單 Pod CPU% 下降 → 停止再擴"]
```

### 圖 D：HPA Scale-down（負載結束後）

```mermaid
flowchart TD
    D0["負載消失<br/>Pod CPU% 回落到 < 75%"] --> D1["HPA 控制循環 (預設週期)"]
    D1 --> D2["Scale-down stabilization<br/>(預設 ~300s, 本專案未自訂 behavior → 用預設)"]
    D2 --> D3{"desired < 目前 副本數?"}
    D3 -->| 否 | D4["維持不變"]
    D3 -->| 是 | D5["逐步減 Pod 至 max(desired, minReplicas=3)"]
    D5 --> D6["舊 Pod 終止 (graceful) → 從 EndpointSlice 移除"]
    D6 --> D7["回到 min=3 (負載後實證: gunicorn-fix-report §5)"]
```

### 圖 E：HPA vs Cluster Autoscaler（選用／對比）

```mermaid
flowchart TD
    L["負載增加"] --> Q{"缺的是 算力 還是 節點?"}
    Q -->| 現行節點還有容量 | HPA["HPA: 增加 Pod (min→max)<br/>【專案現況: 已啟用, k8s_v2/hpa/hpa.yaml】"]
    HPA --> HPAR["新 Pod 排上現行節點"]
    Q -->| 現行節點放不下 | CA["Cluster Autoscaler: 增加 節點/VM<br/>【選用/未確認: 本專案未導入】"]
    CA --> CAR["新 node Ready 後, Pending Pod 才被排程"]
    HPAR --> NOTE1["單節點 Docker Desktop: HPA 只能分攤同一節點算力, 不增加實體資源"]
    CAR --> NOTE2["多節點/雲環境: CA 才能真正擴大總算力"]
```

> **圖表統計**：本節共 5 個 `mermaid` 區塊（A、B、C、D、E）。

---

## 8. HPA 與 Cluster Autoscaler 差異

> 核心一句話：**HPA 調整的是「Pod 數量」（水平方向，同一組 Node）；Cluster Autoscaler 調整的是「Node 數量」（垂直於 Pod，增加整體算力）。**

### 8.1 八維度對照表

| 維度 | HPA（本專案已用） | Cluster Autoscaler（本專案未用） |
|---|---|---|
| **縮放對象** | Pod 副本數（`spec.replicas`） | Node / VM 數量 |
| **觸發指標** | 本專案：CPU `Utilization`（相對 `requests`）；也可用 Memory/external/pod 指標 | 「有 Pending Pod 放不上去」（容量缺口） |
| **作用層級** | 同一組既有 Node 內分攤負載 | 跨 Node 增加整體算力 |
| **是否增加實體資源** | 否（Pod 多 ≠ 总算力多） | 是（新 Node 帶新 CPU/RAM） |
| **回應速度** | 秒～分鐘級（依賴 metrics + Pod 就緒） | 分鐘～更久（需開 VM、初始化、Ready） |
| **本專案狀態** | **已啟用**（`k8s_v2/hpa/hpa.yaml`，3 支 + Demo 1 支） | **未導入／未確認**（單節點 Docker Desktop 無多節點可擴） |
| **依賴** | Metrics Server + Pod `requests.cpu` | 雲 provider 的 NodePool / 節點組，K8s 內無原生 CA |
| **與本專案關係** | 決定「同一 workload 分攤到幾個 Pod」 | 與本專案無實作關聯（教學對比用） |

### 8.2 為什麼本專案「只有 HPA 沒有 CA」是合理的（專案現況）
- Docker Desktop K8s 是**單一節點**（`docker-desktop`），資源固定：in-cluster kubectl 精確證據為 **4 allocatable CPU cores / ~7.62 GiB RAM**（`thesis/load_tests/results/v2/v2-next-phase-baseline.md` 第 14 行：`4 allocatable CPU cores, 7,992,588 Ki memory (about 7.62 GiB)`）。`k8s_v2/hpa/hpa.yaml` 檔首註記「通常只有 2 CPU + 1.5GB RAM」屬早期粗略描述，**以 kubectl 精確值為準**（本文件 §1.1 與 `docs/V2_ARCHITECTURE.md` §13 亦採用 4 CPU / ~7.7 GiB）。
- HPA 把負載分攤到 **3–4 個 Pod**（各 250m CPU limit），是「**在同一節點內分攤**」，不會讓節點總算力變多。
- 當節點整體 CPU 逼近飽和（證據檔多次提到 node CPU ~91–93%）時，「加更多 Pod」**無法**解決，真正需要的是「加 Node」——那才是 CA 的場域，但本專案（本地 Docker Desktop）**沒有**導入 CA，也**沒有**多節點可擴。
- **結論（誠實陳述）**：本專案的「自動擴縮」僅指 **Pod 層級（HPA）**；**節點層級（CA）未導入**，單節點限制下，HPA 的上限效果受「節點總算力」約束。

---

## 9. 實際驗證命令與觀察方式

> 依命令性質分類：**唯讀**（不改狀態）／**測試叢集專用**（會改狀態，本文件不執行）。

### 9.1 唯讀命令（可随时安全執行）

| 目的 | 命令 | 期望字段 |
|---|---|---|
| 看節點就緒 | `kubectl get nodes` | `STATUS=Ready`、`VERSION=v1.34.x` |
| 看命名空間 | `kubectl get ns thesis` | `Active` |
| 看所有 Pod | `kubectl get pods -n thesis -o wide` | 各 Pod `READY`、`STATUS=Running`、`RESTARTS` 數 |
| 看副本數 | `kubectl get deploy -n thesis` | `READY` 欄（如 `3/3`） |
| 看 HPA 現值 | `kubectl get hpa -n thesis` | `MIN`、`MAX`、`REPLICAS`（現值）、`TARGETS`（如 `5%/75%`） |
| 看 HPA 事件/原因 | `kubectl describe hpa <name> -n thesis` | `events`（`SuccessfulRescale`/`FailedGetResourceMetric`）、`conditions`（`AbleToScale`、`ScalingLimited`） |
| 看 Pod CPU/Mem | `kubectl top pods -n thesis` | 各 Pod `CPU(%)`、`MEM`（需 metrics-server Ready） |
| 看節點 CPU/Mem | `kubectl top nodes` | node 的 `CPU%`、`MEMORY%` |
| 看 Pod 日誌 | `kubectl logs -n thesis <pod> -c <container>` | 啟動訊息（如 gunicorn 啟動行） |
| 看 Service | `kubectl get svc -n thesis` | `CLUSTER-IP`、`PORT(S)` |
| 看 EndpointSlice | `kubectl get endpointslice -n thesis` | 有哪些 ready Pod IP 被路由 |
| 看事件 | `kubectl get events -n thesis --sort-by=.metadata.creationTimestamp` | 近期 `Scheduled`、`FailedMount`、`FailedScheduling`、`SuccessfulRescale` 等 |
| 看 PVC | `kubectl get pvc -n thesis` | `STATUS=Bound` |
| 看 Job | `kubectl get job -n thesis` | `COMPLETIONS=1/1` |

### 9.2 觀察「HPA 是否真的觸發」的完整方法（唯讀組合拳）
1. `kubectl get hpa -n thesis` → 記下 `REPLICAS` 與 `TARGETS`。
2. 施加負載（k6／真實流量，見 §10）。
3. 持續 `watch kubectl get hpa -n thesis`（唯讀）看 `REPLICAS` 是否 3→4。
4. `kubectl top pods -n thesis` 看各 Pod CPU 是否爬過 75%（相對 250m requests）。
5. `kubectl describe hpa <name> -n thesis | grep -A8 Events` → 找 `SuccessfulRescale ... New size: 4; reason: cpu resource utilization above target`。
6. `kubectl get pods -n thesis -l app.kubernetes.io/name=<svc>` 確認新 Pod `Ready`。

### 9.3 測試叢集專用（**會改變狀態，本文件不替使用者執行**）
> 下列皆為 `[W]`，僅列出供教學，**不在本文件執行**。

| 用途 | 命令 |
|---|---|
| 套用 HPA | `kubectl apply -f k8s_v2/hpa/hpa.yaml` |
| 手動縮到 1（做 Demo 前） | `kubectl scale deployment/manufacturer-agent -n thesis --replicas=1` |
| 套用 Demo HPA | `kubectl apply -f k8s_v2/hpa/hpa-demo-profile-b.yaml` |
| 還原 Profile A | `kubectl delete hpa -n thesis manufacturer-agent-demo && kubectl apply -f k8s_v2/hpa/hpa.yaml` |
| 滾動重啟 | `kubectl rollout restart deployment/<name> -n thesis` |
| 本機存取入口 | `kubectl port-forward -n thesis svc/nginx 443:443 8443:8443` |
| 壓測入口（避佔 443） | `kubectl port-forward -n thesis svc/nginx 18443:443` |
| 重跑 Seed Job | `kubectl delete job thesis-v2-db-seed -n thesis && kubectl apply -f k8s_v2/jobs/v2-db-seed.yaml` |

---

## 10. 負載測試與 HPA 驗證

### 10.1 本專案的 k6 測試資產（專案現況）
- **腳本目錄**：`thesis/load_tests/scripts/`（`manufacturer-upload-test.js`、`manufacturer-history-test.js`、`manufacturer-soak-test.js`）與 `thesis/load_tests/load-test.js`（Customer 端）。
- **執行方式（兩條路徑，證據明確）**：
  1. **In-cluster（正式數據）**：`manufacturer-k6` Pod 內跑 k6，經 in-cluster DNS `https://nginx:8443`（mTLS），**無 port-forward、無 TLS skip**。例（依 `thesis/load_tests/README.md`）：
     `kubectl exec -n thesis manufacturer-k6 -- k6 run --vus 10 --duration 2m /scripts/manufacturer-history-test.js`
  2. **Port-forward（有天花板，誠實標註）**：`kubectl port-forward ... 18443:443` → `https://127.0.0.1:18443`（`insecureSkipTLSVerify`）；**高 VU 時 port-forward 會飽和**，RPS/p95 受測速框架限制，非系統真實極限（`gunicorn-fix-report.md` §1、§3）。
- **k6 參數（依腳本）**：Customer `load-test.js` 提供 10/30/50/100/200 VU × 各 60s 場景；Soak 為 50 VU × 30m；Manufacturer history/upload 同型。

### 10.2 已實證的 HPA 縮放（專案現況，非推測）
> 下列皆**有** evidence 檔，非「尚未驗證」：

| 情境 | 實際觀察 | 證據檔 |
|---|---|---|
| Customer-agent soak（gunicorn 修復後） | 3→4 scale-up（~25min 觸發 `SuccessfulRescale New size: 4`），負載後回 3 | `thesis/load_tests/results/v2/gunicorn-fix-report.md` §5 |
| HPA Demo 1→2→3（Profile B，CPU 50%） | 非正式 3min demo 觸發 1→2、2→3 | `thesis/load_tests/results/latest/hpa/hpa-profile-b-summary.md` |
| Manufacturer 高併發 | 100 VU 短測期間 node CPU ~92–93%、HPA 到 4 replicas | `thesis/load_tests/results/v2/manufacturer-agent-v2-final-report.md` §8 |
| Soak 30min（Phase2 baseline） | 0.33% 失敗（10×5xx DB TCP connect error、92 timeout）、node CPU ~92–93%、HPA 3→4 | `thesis/load_tests/results/v2/v2-next-phase-baseline.md` §54 |
| Canonical In-Cluster mTLS Soak Test（第三輪，正式結果） | 50 VU、約 30 分鐘（30m02s）in-cluster mTLS 路徑：45,664 requests、25.33 RPS、p50 1,555ms、0% HTTP failures | `thesis/load_tests/results/latest/soak/soak-50vu-30m.txt` |
| 無負載時 | CPU ~5%/75%、維持 min=3、無 scale-up（**不該**強求無負載觸發） | `thesis/load_tests/results/v2/manufacturer-agent-investigation.md` §8 |

### 10.3 尚未驗證／誠實標註（勿表述為「已達成」）

> **範圍說明**：§10.2 已記錄 HPA 實際縮放證據（含 Customer-agent gunicorn 修復後 soak、Manufacturer 100 VU 短測、Phase2 30min baseline）。另有 in-cluster mTLS soak 結果（`thesis/load_tests/results/latest/soak/soak-50vu-30m.txt`）：50 VU、約 30 分鐘、45,664 requests、25.33 RPS、0% HTTP 失敗。本節所列「尚未實測／未完全驗證」皆指**高於 50 VU 的負載極限測試**或 port-forward 天花板解除後的其他負載情境，非否定上述既有 in-cluster 測試數據。

- **Metrics-server 間歇性 `<unknown>`**：多份證據（`hpa-profile-b-summary.md`、`manufacturer-agent-investigation.md`、`v2-next-phase-baseline.md`）都提到 metrics-server 有 `FailedGetResourceMetric` / `no metrics returned from resource metrics API` 間歇警告；**HPA 在指標可讀時仍正確觸發**，但指標收集**非完全穩定**（屬「未完全驗證」的監控健壯性，非 HPA 機制失效）。
- **真實系統極限**：port-forward 天花板解除後的真實 RPS 極限**尚未實測**（`gunicorn-fix-report.md` 明確留待後續「改在 pod 內跑 k6」）。
- **更高 RPS 下 DB 連線池**：`db.py` 仍每 request 開新 pymysql 連線（無 pool），在 port-forward 限制解除後會成為下一層瓶頸（未實測、留待）。

### 10.4 如何用 k6 驗證 HPA（教學方法，需 `[W]`）
1. 先用 §9.2 唯讀組合記下 HPA `REPLICAS`。
2. `kubectl exec -n thesis manufacturer-k6 -- k6 run --vus 100 --duration 3m /scripts/manufacturer-history-test.js`（負載）。
3. 同步 `kubectl get hpa -w -n thesis` 看 `REPLICAS` 3→4。
4. 負載結束後觀察縮回 3。
5. `kubectl describe hpa` 抓 `SuccessfulRescale` event 作為「機制驗證通過」證據。

---

## 11. 常見問題與排錯決策樹

> 每題依「**現象 → 檢查命令（[R] 唯讀）→ 可能原因 → 處理方向**」。

### 11.1 `kubectl top` 報「Metrics API not available」
- **現象**：`kubectl top pods/nodes` 報錯、HPA `TARGETS` 顯示 `<unknown>`。
- **檢查 [R]**：`kubectl get pods -n kube-system -l k8s-app=metrics-server`；`kubectl get apiservice | grep metrics`。
- **可能原因**：metrics-server 未 `apply`／未 Ready／`APIService` 未註冊成功。
- **處理**：`kubectl apply -f k8s_v2/metrics-server/metrics-server.yaml`（`[W]`）→ 重試。

### 11.2 HPA `TARGETS` 顯示 `<unknown>` 但 metrics-server Ready
- **現象**：Pod 有 CPU，HPA 仍拿不到值。
- **檢查 [R]**：`kubectl describe hpa <name> -n thesis | grep -A5 FailedGetResourceMetric`；`kubectl get deploy <name> -n thesis -o jsonpath='{..resources}'`。
- **可能原因**：目標 Pod **未設定 `requests.cpu`**（分母不存在）→ HPA 無從計算百分比。
- **處理**：確認 Deployment `resources.requests.cpu`（本專案為 250m）；重啟 Pod 使 requests 生效（`[W]`）。

### 11.3 Pod `Pending`（HPA 已擴 Pod 但排不上）
- **現象**：新 Pod 一直 `Pending`。
- **檢查 [R]**：`kubectl describe pod <pod> -n thesis` → `Events` 看 `FailedScheduling`（節點無容量）或 `0/{n} nodes available`。
- **可能原因**：單節點 CPU/記憶體不足以再放一個 250m-limit Pod；**非 HPA 的問題**，是「節點容量」問題。
- **處理**：調降 Pod `requests`／提高 node 資源；若需多節點＝Cluster Autoscaler（本專案未導入，屬「選用/未確認」場域，見 §8）。

### 11.4 Pod `CrashLoopBackOff`
- **現象**：Pod 反覆重啟。
- **檢查 [R]**：`kubectl logs -n thesis <pod> -c <container> --previous`；`kubectl describe pod` 看 `Reason`。
- **可能原因**：DB_HOST 指向錯誤 Service DNS、Secret key 缺失、mTLS 憑證錯配、Django `DJANGO_SECRET_KEY` 未設定。
- **處理**：比對 Deployment `env`／`secretKeyRef` 與實際 Secret（`k8s/README.md` §Secrets）。

### 11.5 Pod `ImagePullBackOff`
- **現象**：映像拉不到。
- **檢查 [R]**：`kubectl describe pod` → `ErrImagePull`；`docker images | grep thesis`。
- **可能原因**：本地未先 `docker build` 或 tag 名稱與 YAML `image:` 不一致。
- **處理**：依步驟 2 建置 5 支本地映像；確認 tag 名一致。

### 11.6 Pod 卡在 `ContainerCreating`
- **現象**：映像 OK 但容器起不來。
- **檢查 [R]**：`kubectl describe pod` → `Events`（`FailedMount`、`FailedAttachVolume`、`CreateContainerConfigError`）。
- **可能原因**：PVC 未 `Bound`、Secret 名/key 錯誤、mount path 缺。
- **處理**：`kubectl get pvc -n thesis`、`kubectl get secret -n thesis` 比對。

### 11.7 MariaDB 首次初始化慢／Readiness 不到
- **現象**：mariadb Pod 長時間 `0/1`。
- **檢查 [R]**：`kubectl logs -n thesis <mariadb-pod>`；`kubectl describe pod` 看 readiness `failureThreshold: 30` 是否仍在試。
- **可能原因**：首次 initdb 執行 SQL seed 需時間；PVC 已有舊資料時 initdb 不重跑。
- **處理**：等待至 `1/1`；若空轉，確認 PVC 是否為全新。

### 11.8 DB seed Job 失敗（`BackoffLimitExceeded`）
- **現象**：Job 重試 4 次後失敗。
- **檢查 [R]**：`kubectl logs job/thesis-v2-db-seed -n thesis`；`kubectl get pod -n thesis -l job-name=thesis-v2-db-seed`。
- **可能原因**：DB 未 ready、`DB_INIT_PASSWORD`／`MYSQL_ROOT_PASSWORD` 錯誤、seed SQL 語法錯。
- **處理**：重跑前 `kubectl delete job thesis-v2-db-seed -n thesis`（`[W]`）。

### 11.9 Nginx mTLS `:8443` 回 400/SSL 錯誤
- **現象**：持 client cert 的呼叫方連不上。
- **檢查 [R]**：`kubectl exec -n thesis <nginx-pod> -- grep -n ssl_verify_client /etc/nginx/conf.d/manufacturer.conf`；確認 `/etc/nginx/certs` 有正確 PEM。
- **可能原因**：憑證 Secret 未掛入、client cert 不在 CA trust 中、`ssl_client_certificate` 指向錯檔。
- **處理**：核對 `thesis-nginx-certs` 的 key 與 `conf.d` 引用路徑（`k8s_v2/deployments/nginx.yaml` volumeMounts）。

### 11.10 前端頁面 404／空白
- **現象**：`https://localhost:443/` 無內容。
- **檢查 [R]**：`kubectl get pods -n thesis` 看 nginx Pod 是否 `3/3`（含兩支 frontend sidecar）；`kubectl exec <nginx-pod> -- ls /usr/share/nginx/html`。
- **可能原因**：前端映像未建置（sidecar `ErrImagePull`）或 `emptyDir` 未複製。
- **處理**：確認 `thesis/customer-frontend:local`、`thesis/manufacturer-frontend:local` 已 build。

### 11.11 後端能連 DB 但 HPA 仍 `<unknown>`（間歇性）
- **現象**：metrics-server Ready、Pod 健康，但 HPA 指標偶發 `<unknown>`。
- **檢查 [R]**：`kubectl describe hpa` 看是否 `no metrics returned from resource metrics API` warning 間歇。
- **可能原因**：**metrics-server 對 kubelet 的 scrape 間歇超時**（本專案證據多次出現，屬既有問題）。
- **處理**：非 HPA 機制錯誤，指標可讀時 HPA 仍會縮放；若需健壯性，屬「未來改善」（調 metrics-server 參數／升級），**目前未做**。

### 11.12 HPA 縮到 min 後負載再來卻「不夠快」
- **現象**：再次負載時 Pod 從 3 慢慢加，延遲明顯。
- **檢查 [R]**：`kubectl describe hpa` 看 scale-up 無自訂 `behavior`（本專案未設，用預設）。
- **可能原因**：預設 scale-up 週期＋新 Pod 需 Ready 才收流量；且單節點上「多 Pod」受總算力限制。
- **處理（未來改善，未實作）**：可自訂 `spec.behavior.scaleUp`（加 stabilization / policies）使擴容更快，但**本專案尚未設定**。

---

## 12. 面試重點與口頭回答

> 每題附「依本專案實際配置」的口頭回答；**已實作** vs **未來改善** 分清楚。

**Q1：HPA 是怎麼決定要加幾個 Pod 的？**
A：HPA controller 定期（預設 ~15–20s）讀取目標 Deployment 各 Pod 的「CPU% 相對 requests」平均值，用公式 `desired = ceil(current × current% / target%)` 算出目標副本數，再 clamp 到 `minReplicas..maxReplicas`。本專案 `target = 75%`、`min = 3`、`max = 4`、`requests.cpu = 250m`（`k8s_v2/hpa/hpa.yaml`、`k8s_v2/deployments/*.yaml`）。

**Q2：為什麼 HPA 需要 `resources.requests`？**
A：`Utilization` 型指標的分母是 `requests.cpu`，不是節點總量或 limits。沒 `requests` 就無分母，HPA 回報 `<unknown>`、不觸發。本專案每個後端 Pod 都设了 `requests.cpu: 250m`，所以「187m 用量 ≈ 75%」即接近觸發點（`gunicorn-fix-report.md` §5 實測）。

**Q3：HPA 和 Cluster Autoscaler 有什麼不同？**
A：HPA 調「Pod 數」（同一組 Node 內分攤，不增加實體算力）；CA 調「Node 數」（真正增加總算力、回應較慢）。本專案只用 HPA（Pod 層級，已啟用），**沒有** CA（節點層級，未導入），因為是單節點 Docker Desktop。

**Q4：你們專案 HPA 實際有沒有生效過？證據在哪？**
A：有。`gunicorn-fix-report.md` §5 記錄 30min soak 中 `customer-agent` 從 3→4（`SuccessfulRescale New size: 4`，負載後回 3）；`hpa-profile-b-summary.md` 記錄 Demo 1→2→3。都是「指標可讀時」的真實 event，非 YAML 設定值。

**Q5：Docker Desktop 單節點上「HPA 擴 Pod」有沒有效果？會不會是假的？**
A：有效果但不等於「成倍算力」。多 Pod 只是把同一節點的 CPU 分攤（每 Pod limit 250m），當節點整體 CPU ~91–93% 時，加 Pod 無法解決節點層飽和（`manufacturer-agent-v2-final-report.md` §8、`v2-next-phase-baseline.md` §54）。要真正擴大需多節點＋CA（本專案未做）。

**Q6：metrics-server 間歇 `<unknown>` 會導致 HPA 失效嗎？**
A：不會完全失效。證據顯示 metrics-server 有 `FailedGetResourceMetric` 間歇 warning，但**指標可讀時 HPA 仍正確縮放**（`hpa-profile-b-summary.md`、`gunicorn-fix-report.md` §5）。這是「健壯性」問題，非「HPA 機制」問題；屬未來可改善。

**Q7：新擴出的 Pod 怎麼「不被打到」到 Ready？**
A：新 Pod 先過 `readinessProbe`（本專案為 `tcpSocket`）才會被加進 `EndpointSlice`，在此之前 Service 不會把流量導給它。本專案各後端都有 `readinessProbe`（`k8s_v2/deployments/*.yaml`）。

**Q8：Deployment `replicas: 2` 但 HPA `minReplicas: 3`，實際是幾？**
A：HPA 未 `apply` 時是 2；`apply` 後 HPA 會把副本拉到 3（min），之後在 3↔4 間隨 CPU 調整。長期以 HPA 為準。

**Q9：本專案對外的流量入口是什麼？有 Ingress 嗎？**
A：沒有 Ingress（未使用）。對外單一入口是**自己部署的 Nginx Pod**（`:443` HTTPS、`:8443` mTLS），Service 為 `ClusterIP`；本機存取用 `kubectl port-forward`。Ingress Controller 在本專案未確認是否安裝（repo 無 Ingress 物件）。

**Q10：負載測試怎麼做才「不是假成功」？**
A：分兩條路：(a) 正式數據用 in-cluster `manufacturer-k6` 直連 `https://nginx:8443`（無 port-forward、無 TLS skip）；(b) port-forward 路徑會在 200 VU 飽和，只作低負載參考。`gunicorn-fix-report.md` 特別強調「k6 預設 URL 缺陷」與「port-forward 天花板」兩點，避免誤讀數據。

**Q11：HPA 縮容（scale-down）為什麼要「穩定化」？**
A：避免 CPU 短暫瞬間回落就立刻縮、隨即又擴，造成抖動。本專案**未自訂** `behavior`，用 K8s 預設（scale-down ~300s stabilization）；「負載後回到 min=3」即預設行為。

**Q12：DB 用兩個獨立 MariaDB 而不是共一個，原因？**
A：V2 把兩側拆成獨立 DB Pod（`customer_database`、`mydatabase`），避免共用實例的 schema 交織與連線競爭；各自綁獨立 PVC（ReadWriteOnce、100Mi）。V1 是單一 MariaDB 兩 schema。

**Q13：IOTA 上鏈怎麼跟 HPA 互動？會互相拖慢嗎？**
A：Upload API 採**異步**（回 202、立即寫 pending 行到 DB），真正上鏈由獨立 `manufacturer-iota-worker` 背景執行，避免 IOTA SDK ~52s 阻塞 Upload API。Worker 是獨立 Deployment（無 HPA，`replicas: 1`），與 API 側 HPA 分攤負載互不干擾。

**Q14：這個架構有什麼「已知但尚未處理」的瓶頸？**
A（誠實）：(1) DB 連線池缺失（`db.py` 每 request 開新連線，高 RPS 下會成下一層瓶頸）；(2) `run_periodic_query` 每 3s 打 IOTA 與 gunicorn worker 競爭 GIL；(3) 單節點 CPU 飽和（~91–93%）時加 Pod 無法解；(4) metrics-server 間歇 scrape 超時。以上皆為**未來改善**，本輪未處理（`gunicorn-fix-report.md` §6）。

---

## 附錄 A：主要設定檔清單

| 類別 | 路徑 | 說明 |
|---|---|---|
| Namespace | `k8s_v2/namespace.yaml` | `thesis` |
| PVC | `k8s_v2/pvc/customer-db-pvc.yaml`、`manufacturer-db-pvc.yaml` | 各 100Mi RWO |
| ConfigMap | `k8s_v2/configmaps/v2-seed-scripts.yaml` | seed 腳本 |
| Job | `k8s_v2/jobs/v2-db-seed.yaml` | DB seed（initContainers 等兩 DB） |
| Deployment | `k8s_v2/deployments/*.yaml`（7 檔） | 7 個 workload |
| HPA | `k8s_v2/hpa/hpa.yaml`、`hpa-demo-profile-b.yaml` | 3 + 1 支 |
| Metrics | `k8s_v2/metrics-server/metrics-server.yaml` | v0.7.2 |
| Secrets 範例 | `k8s/secrets/*.example.yaml` | 5 組（imperative 建立） |
| Compose | `docker-compose.yml` | 並列方案 |
| Nginx | `nginx/nginx.conf`、`nginx/conf.d/{customer,manufacturer}.conf`、`nginx/certs/` | 路由 + mTLS 憑證 |
| k6 腳本 | `thesis/load_tests/load-test.js`、`thesis/load_tests/scripts/*.js` | 負載測試 |
| 部署說明 | `k8s/README.md` | 建置／Secrets／部署順序 |
| 架構文 | `docs/V2_ARCHITECTURE.md` | 雙側架構 |
| HPA 證據 | `thesis/load_tests/results/**/hpa-*`、`gunicorn-fix-report.md`、`manufacturer-agent-*-report.md`、`v2-next-phase-baseline.md` | 實證 |

## 附錄 B：未確認項目清單

> 依「未確認 = 沒有專案證據表示已啟用/已達成」原則是，下列標明「**未確認／未導入／尚未驗證**」，避免被誤讀為已完成：

1. **Cluster Autoscaler**：未導入；單節點 Docker Desktop 無多節點可擴（教學對比用，見 §8）。
2. **Ingress / Ingress Controller**：repo 無 Ingress 物件、無 IngressClass、無 Controller Deployment；對外路由完全由自部署 Nginx 處理，**未確認**是否另裝 Ingress Controller。
3. **K8s 側 CI 自動部署**：`.github/workflows/docker-e2e.yml` 只跑 Compose E2E（`docker compose up`），**無** `kubectl apply`/k8s 部署/HPA 步驟；K8s 部署是否接入自動化 pipeline **未確認**。
4. **HPA `behavior` 自訂（stabilizationWindowSeconds / policies）**：`k8s_v2/hpa/hpa.yaml` **未設定** `spec.behavior`，全用 K8s 預設；「加快速度」屬**未來改善、未實作**。
5. **真實 RPS 極限（port-forward 天花板解除後）**：**尚未實測**（gunicorn 修復報告留待「改在 pod 內跑 k6」）。
6. **DB 連線池／GIL 競爭／節點 CPU 飽和**：已識別的瓶頸，**本輪未處理**（`gunicorn-fix-report.md` §6）。
7. **Metrics-server 健壯性**：間歇 `FailedGetResourceMetric`/`<unknown>` 為既有問題，**未根治**（非 HPA 機制失效）。
8. **Nginx `worker_connections`（1024）**：未在本輪調整（`gunicorn-fix-report.md` §6）。

## 附錄 C：圖表與 Mermaid 區塊統計

| 項目 | 數量／明細 |
|---|---|
| 章節 | 12 正章（§1–§12）＋ 3 附錄（A、B、C） |
| Mermaid 區塊 | **5 個**，全數位於 §7（§7.2 內：A 程式碼→K8s、B 服務架構與流量、C HPA scale-up、D scale-down、E HPA vs CA）；其餘章節（§1–§6、§8–§12、附錄）無 Mermaid |
| 表格 | 多篇（服務架構、HPA 字段、八維度對照、排錯、證照、未確認清單…） |
| 公式 | 1 個（§5.3 期望副本數公式，LaTeX 區塊） |
| 主要設定檔（被引用） | 見附錄 A（`k8s_v2/*`、`docker-compose.yml`、`nginx/*`、`thesis/load_tests/*`、`k8s/README.md`、`docs/V2_ARCHITECTURE.md`） |
| 未確認項目 | 見附錄 B（8 項） |

> **文件狀態**：本文件為**純新增筆記**，未修改任何既有 App 程式碼、Dockerfile、Docker Compose、K8s YAML、Nginx 設定或 CI；未執行任何 `kubectl apply`/`scale`/`delete`、未 commit/push。所有「已實證」結論均指向 repo 內實際存在的檔案與字段；所有「未導入／未確認／尚未驗證」項目均依附錄 B 誠實標註。
