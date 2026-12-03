"""
Task 14：/healthz/ endpoint 單元測試

驗證事項：
- GET /healthz/ 回傳 HTTP 200
- Content-Type 為 application/json
- Response body 為 {"status": "ok"}
- 不洩漏敏感資訊（無 DB、憑證、環境變數洩露）
"""

from django.test import SimpleTestCase


class HealthzEndpointTest(SimpleTestCase):
    """SimpleTestCase 不需 database，適合純 HTTP 端點測試。"""

    def test_healthz_returns_200(self):
        resp = self.client.get("/healthz/")
        self.assertEqual(resp.status_code, 200)

    def test_healthz_content_type_json(self):
        resp = self.client.get("/healthz/")
        self.assertEqual(resp.headers["Content-Type"], "application/json")

    def test_healthz_body_is_status_ok(self):
        resp = self.client.get("/healthz/")
        self.assertEqual(resp.json(), {"status": "ok"})

    def test_healthz_no_sensitive_leak(self):
        resp = self.client.get("/healthz/")
        body = resp.content.decode("utf-8")
        # 確認 response 不含常見敏感關鍵字
        for keyword in ("SECRET", "PASSWORD", "PRIVATE_KEY", "CIPHER"):
            self.assertNotIn(keyword, body.upper())
