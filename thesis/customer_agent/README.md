# Testing
## 環境安裝

```
pip install -r ../requirements.txt
```

pytest 與 pytest-cov 已列於 `thesis/requirements.txt`。

## 執行測試

```
cd thesis/customer_agent
python -m pytest -q
```

- 使用 pytest；Flask API 以 Flask test client 測試
- mock / monkeypatch 隔離外部 dependency
- MariaDB：不使用 production database
- IOTA：不建立真實網路連線
- Telegram：不發送真實通知
- ESP32：不建立真實連線
- HTTPS / mTLS：不建立真實 TLS connection

## 執行 coverage

```
python -m pytest --cov=. --cov-report=term-missing -q
```

## 刻意未測（避免包進單元測試）

- 真實 IOTA network
- server startup / serve_forever
- 真實 mTLS connection
- CLI import side effect
- 真實 serial connection
