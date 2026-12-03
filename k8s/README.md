# K8s 本地部署 (Docker Desktop Kubernetes)

> **⚠️ 版本定位（Task 4）**：本文件為 **V1 部署指南**（`k8s/` manifests 與 `docker-compose.yml` 附加部署方案）。V2 部署（含 HPA 自動擴縮容、mTLS 路由、HPA Profile A/B、in-cluster k6 驗證、排錯決策樹）**請改看** [`../docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md`](../docs/K8S_DEPLOYMENT_AND_HPA_GUIDE.md)。兩份指南各有獨立視角：本檔著重「Composable 附加部署 + 本地 port-forward」，V2 指南著重「HPA 原理 + 全 14 步驟 + 實證」。

本目錄提供本地 Docker Desktop K8s cluster 的部署 manifest，作為 Compose 的**附加**（additive）部署方案。
Docker Compose 保持原樣可繼續運作，不受本目錄影響。

## 目錄結構

```
k8s/
  namespace.yaml              # Namespace: thesis
  pvc/mariadb-pvc.yaml        # PVC: thesis-mariadb-data (MariaDB 持久化, RWO 100Mi)
  configmaps/
    nginx-conf.yaml           # ConfigMap: thesis-nginx-conf (nginx.conf / customer.conf / manufacturer.conf)
    mariadb-initdb.yaml       # ConfigMap: thesis-mariadb-initdb (01_schemas.sql)
    db-seed-scripts.yaml      # ConfigMap: thesis-db-seed-scripts (run_all.py)
    db-sql-files.yaml         # ConfigMap: thesis-db-sql-files (10 個 seed .sql)
  deployments/
    mariadb.yaml              # Deployment+Service: mariadb
    customer-agent.yaml       # Deployment+Service: customer-agent (port 5001/5000)
    manufacturer-agent.yaml   # Deployment+Service: manufacturer-agent (port 8000)
    manufacturer-client.yaml  # Deployment+Service: manufacturer-client (port 5002)
    nginx.yaml                # Deployment+Service: nginx (80/443/8443), 含兩支 frontend sidecar
  jobs/
    db-seed.yaml              # Job: thesis-db-seed (initContainer wait-for-db + seed container)
  secrets/
    db-creds.example.yaml         # 範例 Secret: thesis-db-creds (MYSQL_ROOT_PASSWORD 等)
    customer-agent-certs.example.yaml   # 範例 Secret: thesis-customer-agent-certs (5 PEMs)
    manufacturer-agent-certs.example.yaml # 範例 Secret: thesis-manufacturer-agent-certs (3 PEMs) + secrets
    manufacturer-client-certs.example.yaml # 範例 Secret: thesis-manufacturer-client-certs (3 PEMs)
    nginx-certs.example.yaml      # 範例 Secret: thesis-nginx-certs (5 PEMs)
```

## 前置條件

1. **Docker Desktop Kubernetes 已啟動**，node `docker-desktop` 為 Ready。
2. **本地 image 已建置**（與 compose 使用相同 Dockerfile，加 `:local` tag）：
   ```bash
   # 在 repo root 執行 (build context 為 repo root)
   docker build -f Dockerfile.customer-agent     -t thesis/customer-agent:local     .
   docker build -f Dockerfile.manufacturer-agent -t thesis/manufacturer-agent:local .
   docker build -f Dockerfile.manufacturer-client -t thesis/manufacturer-client:local .

   # frontend images (multi-stage, build context 為 frontend 目錄本身)
   docker build -f thesis/customer_agent/frontend/customer/Dockerfile \
     -t thesis/customer-frontend:local \
     thesis/customer_agent/frontend/customer
   docker build -f thesis/manufacturer_client/frontend/manufacturer/Dockerfile \
     -t thesis/manufacturer-frontend:local \
     thesis/manufacturer_client/frontend/manufacturer
   ```
3. **mTLS 憑證**已產生於 `nginx/certs/alias/`（與 compose 共用，不需另建）。

## 建立 K8s Secrets（imperative，不入 tracked YAML）

依序在 repo root 執行：

```bash
# 1. DB credentials
kubectl create secret generic thesis-db-creds \
  --namespace thesis \
  --from-literal MYSQL_ROOT_PASSWORD='<your-password>' \
  --from-literal DB_INIT_PASSWORD='<your-password>' \
  --from-literal DB_PASSWORD='<your-password>'

# 2. Nginx mTLS certs (5 PEMs 從 nginx/certs/alias/)
kubectl create secret generic thesis-nginx-certs \
  --namespace thesis \
  --from-file nginx/certs/alias/customer_server_cert.pem \
  --from-file nginx/certs/alias/customer_server_key.pem \
  --from-file nginx/certs/alias/server_cert.pem \
  --from-file nginx/certs/alias/server_key.pem \
  --from-file nginx/certs/alias/client_ca.pem

# 3. customer-agent certs (5 PEMs 同 nginx 端)
kubectl create secret generic thesis-customer-agent-certs \
  --namespace thesis \
  --from-file nginx/certs/alias/customer_server_cert.pem \
  --from-file nginx/certs/alias/customer_server_key.pem \
  --from-file nginx/certs/alias/client_ca.pem \
  --from-file nginx/certs/alias/ecdsa_ca.pem \
  --from-file nginx/certs/alias/manufacturer_client_cert.pem

# 4. manufacturer-agent certs (3 PEMs) + Django/IOTA secrets
kubectl create secret generic thesis-manufacturer-agent-certs \
  --namespace thesis \
  --from-file nginx/certs/alias/server_cert.pem \
  --from-file nginx/certs/alias/server_key.pem \
  --from-file nginx/certs/alias/client_ca.pem

kubectl create secret generic thesis-manufacturer-agent-secrets \
  --namespace thesis \
  --from-literal DJANGO_SECRET_KEY='<generate-a-long-random-key>' \
  --from-literal IOTA_PRIVATE_KEY_BASE64='<base64-encoded-key-or-empty>'

# 5. manufacturer-client certs (3 PEMs)
kubectl create secret generic thesis-manufacturer-client-certs \
  --namespace thesis \
  --from-file nginx/certs/alias/manufacturer_client_cert.pem \
  --from-file nginx/certs/alias/manufacturer_client_key.pem \
  --from-file nginx/certs/alias/client_ca.pem
```

> 各 Secret 的 key 名稱與 `k8s/secrets/*.example.yaml` 所列完全一致，可直接參考範例檔填值。

## 部署順序

```bash
# 1. Namespace
kubectl apply -f k8s/namespace.yaml

# 2. PVC (需先建立, Deployment 依赖它)
kubectl apply -f k8s/pvc/mariadb-pvc.yaml

# 3. ConfigMaps
kubectl apply -f k8s/configmaps/

# 4. Secrets (先依「建立 K8s Secrets」節執行 kubectl create secret)

# 5. MariaDB (等待 Running + Ready)
kubectl apply -f k8s/deployments/mariadb.yaml
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=mariadb -n thesis --timeout=120s

# 6. DB seed Job (等待完成)
kubectl apply -f k8s/jobs/db-seed.yaml
kubectl wait --for=condition=complete job/thesis-db-seed -n thesis --timeout=120s

# 7. 各 microservice (可並行)
kubectl apply -f k8s/deployments/customer-agent.yaml
kubectl apply -f k8s/deployments/manufacturer-agent.yaml
kubectl apply -f k8s/deployments/manufacturer-client.yaml

# 8. Nginx (需 frontend images 已建置; 等待 frontend sidecar copy 完成後 nginx 才 ready)
kubectl apply -f k8s/deployments/nginx.yaml
kubectl wait --for=condition=ready pod -l app.kubernetes.io/name=nginx -n thesis --timeout=60s
```

## 驗證

```bash
# 所有 pod 已 Ready
kubectl get pods -n thesis -o wide

# 各 service 已建立
kubectl get svc -n thesis

# 確認 Job 成功
kubectl get jobs -n thesis

# 本地 port-forward 外部存取（Docker Desktop 無 node host port mapping，不建議 NodePort）
kubectl port-forward svc/nginx 443:443 8443:8443 -n thesis &
# customer frontend  -> https://localhost:443/customer/
# manufacturer mTLS  -> https://localhost:8443/manufacturer/agent/upload_firmware/upload/
```

## 重要注意

- **Docker Desktop K8s 無真实 NodePort host mapping**：建議以 `kubectl port-forward` 作為本地存取入口；若需固定 host port，可改用 Service type `LoadBalancer`（Docker Desktop 提供 mock LB）或 `NodePort`，但實際 port 由 cluster 分配，需 `kubectl get svc` 確認。
- **image pull policy**：全部使用 `IfNotPresent`，本地 image 不需 registry。
- **MariaDB PVC**：ReadWriteOnce，單 node 即可；若 re-create pod 且 PVC 被刪除，資料會遺失。
- **db-seed Job**：成功後 pod 保持 Completed 狀態；重跑前請 `kubectl delete job thesis-db-seed -n thesis`。
- **nginx frontend sidecar**：兩支 sidecar 各自執行 `cp -r` 把 image-baked dist 複製到共享 emptyDir，之後 `sleep infinity` 維持 alive；nginx 直接從 emptyDir 讀取靜態檔，不需 HTTP sidecar。
- **mTLS 不被削弱**：nginx 的 `ssl_verify_client on` 與 conf.d 路由與 compose 完全一致，憑證由 Secret 注入，不 bake 進 image。

## 與 Compose 的關係

- 本目錄為獨立 K8s manifest，**不影響** `docker-compose.yml` 的運作。
- 兩套部署各自使用不同資料庫容器/PVC，不會衝突。
- 若要切換回 Compose，直接 `kubectl delete ns thesis` 即可清理。
