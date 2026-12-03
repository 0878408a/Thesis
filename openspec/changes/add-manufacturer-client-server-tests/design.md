# Design

## Goals

- 為 `thesis/manufacturer_client/service.py`（Manufacturer Client Flask Server）建立完整、可 regression 的 unit test 集，**不**佔用 port、**不**建立真實 mTLS / HTTPS / 外部連線。
- 以 **characterization test** 固化目前 production behavior：status code、response JSON shape、error 訊息、validation 順序。

## Non-Goals

- 不測試 `app.run()` 的真實 server startup（port bind / serve_forever）。
- 不測試 `manufacturer_client.py` 內的 mTLS 憑證讀取、簽章（`sign`）、`requests.post` / `requests.get` 等上游邏輯。
- 不新增 / 不修改任何 API endpoint、response contract、production code。
- 不為追求 100% coverage 而觸碰真實外部依賴。

## Decisions

### 1. 被測 target 與 mock 策略

- Flask Server 用 `from ... import ...` 匯入 `build_upload_payload` / `upload_with_mtls` / `history_with_mtls`。
- patch target 一律為 **`service` module 內綁定的名稱**：
  - `service.build_upload_payload`
  - `service.upload_with_mtls`
  - `service.history_with_mtls`
- 不 patch `manufacturer_client.manufacturer_client.*`，因為 route handler 持有的是 server module 內的 reference。
- `service` 匯入成功時，route 內的 `build_upload_payload` 是 bound 到 `manufacturer_client.manufacturer_client` 的 function；mock 後 route 內的 reference 會指向 mock，故能完全避免真的建立 mTLS 連線。

### 2. 測試檔案與目錄結構

- 沿用 Customer Agent 慣例：
  - `thesis/manufacturer_client/pytest.ini`：`[pytest]\ntestpaths = tests`
  - `thesis/manufacturer_client/tests/conftest.py`：將 `thesis/manufacturer_client` 加入 `sys.path`（確保能 `import service` / `import manufacturer_client` 等 top-level module），並提供 `client` fixture（Flask test client）。
  - `thesis/manufacturer_client/tests/test_server.py`：全部 endpoint 測試。

### 3. Flask test client 與 fixtures

- `client`：`service.app.test_client()`。
- upload 測試：以 `BytesIO` / `io.BytesIO` + `multipart/form-data` POST，`data={"firmware_version": ..., "device_type": ..., "firmware_file": (BytesIO(b"..."), "fw.bin")}`。
- history 測試：`client.get("/internal/manufacturer/history/", query_string={"page": "2"})`。

### 4. Upstream response 的 mock shape

- `upload_with_mtls` / `history_with_mtls` 回傳型別為 `requests.Response`。Mock 時用一個輕量 fake：
  - `status_code`：int
  - `json()`：method，可 `raise ValueError` 以模擬 text 分支
  - `text`：str
- 以 `SimpleNamespace` 或 small class 實作，**不要** import `requests.models.Response` 構造實際 instance。

### 5. `app.run()` 不測

- `service.py` 尾端 `if __name__ == "__main__"` 區塊不進入測試（`import service` 時 `__name__` 為 `"service"` 而非 `"__main__"`，不會執行）。
- 任何 `pytest --cov` 顯示 `app.run` 未覆蓋屬**刻意**。

### 6. 外部 dependency 隔離原則

- 測試中**禁止**真的：
  - 建立 mTLS / HTTPS 連線（`requests.post` / `requests.get` 的 `cert` / `verify` 參數）
  - 佔用 port（`app.run`）
  - 讀取 `.pem` 憑證檔案
  - 呼叫 Manufacturer Agent
- 一律以 `monkeypatch.setattr(service, "<name>", fake)` 替換 server module 內的 function reference。

### 7. 不改動 production code

- 目前 `service.py` 邏輯可直接測試（匯入時不會建立 mTLS 連線，只有 call route 才會觸發 `upload_with_mtls` / `history_with_mtls`）。
- 若測試發現 production code 有無法合理測試的結構問題（例如匯入時即建立連線），才做**最小幅度** refactor，且須先說明。

## Risks / Trade-offs

- **匯入 `service` 時會 `sys.path.insert` 與 conditional `importlib.util.spec_from_file_location`**：在 pytest 環境下 `manufacturer_client` 是已存在 package（有 `__init__.py`），import 會走正常 `import manufacturer_client.manufacturer_client`；若 environment 中 `manufacturer_client` 未正確安裝，會走 fallback 路徑，兩者皆可，測試不依賴哪一條。
- **`service` module import 時可能 import `shared.config`**：僅讀 PATH 常數，不連線；若 environment 缺某些環境變數，import 仍應成功（與 Customer Agent 的 `db` / `config` import-safe 行為一致）。
- **不 patch `manufacturer_client.manufacturer_client.requests`**：因為 server 不直接呼叫 `requests`；只透過 `upload_with_mtls` / `history_with_mtls` 的 mock 即可隔離。

## Migration / Rollout

- 純新增測試檔案，無 migration。
- Rollback：刪除 `thesis/manufacturer_client/tests/` 與 `thesis/manufacturer_client/pytest.ini` 即可。
