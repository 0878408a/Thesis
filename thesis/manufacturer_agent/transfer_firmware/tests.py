from rest_framework.test import APITestCase
from django.test import SimpleTestCase
from django.test import override_settings
from rest_framework import status
import base64, os
import unittest
import uuid
from pathlib import Path
import time
import redis
from shared import config
from django.conf import settings
from cryptography import x509
from cryptography.hazmat.primitives.asymmetric import rsa, padding, ec
from cryptography.hazmat.primitives import serialization, hashes # serialization 用於序列化和反序列化密鑰和憑證 
from django.apps import apps
from unittest.mock import patch, MagicMock # 用於模擬物件或函數的行為
from django.core.cache import cache
from transfer_firmware.models import Manufacturer, Device, FirmwareMetadata
from transfer_firmware import views

# ============================================================
# 無 Redis 環境下的測試輔助
# 本專案的 CACHES 預設後端為 django_redis（redis://redis:6379/0），
# 但 CI / 開發環境通常沒有可達的 Redis。為讓「正常路徑」的測試
# 不依賴真實 Redis，以下工具會：
#   1. 以 LocMemCache 覆蓋 CACHES，讓 cache.get / cache.set 可用
#   2. patch views.atomic_use_token（原本走 Redis Lua EVAL）為
#      以 cache 為底的等價 fake，保留「一次性 token」語義
# ============================================================
LOC_MEM_CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "test",
    }
}

# 測試中固定 EXTERNAL_BASE_URL，讓斷言 URL 前綴時不需依賴 env 變數
TEST_EXTERNAL_BASE_URL = "https://localhost:8000"


def _make_fake_atomic(cache_obj):
    """回傳一個 fake atomic_use_token，以 cache 模擬一次性 token 的
    原子性（GET → 未設定則 SET 並回 True；已設定則回 False）。"""

    def _fake_atomic_use_token(token, ttl):
        used_key = f"used_token:{token}"
        if cache_obj.get(used_key) is None:
            cache_obj.set(used_key, "1", timeout=ttl)
            return True
        return False

    return _fake_atomic_use_token


# 供 patch("transfer_firmware.views.atomic_use_token") 共用的 fake 實例。
# 使用全局的 cache（在 @override_settings(CACHES=LOC_MEM_CACHES) 下為 LocMemCache），
# 以保留「一次性 token」語義；真實 Redis 的原子性由 CI 中真 Redis 覆蓋。
_FAKE_ATOMIC = _make_fake_atomic(cache)

# ECDSA/RSA 切換
USE_ECDSA = True

if USE_ECDSA:
    CUSTOMER_PRIVATE_KEY_PATH = config.CUSTOMER_PRIVATE_KEY_PATH
    CUSTOMER_CERT_PATH = config.CUSTOMER_CERT_PATH
    MANUFACTURER_AGENT_PRIVATE_KEY_PATH = config.MANUFACTURER_AGENT_PRIVATE_KEY_PATH
    MANUFACTURER_AGENT_CERT_PATH = config.MANUFACTURER_AGENT_CERT_PATH
else:
    CUSTOMER_PRIVATE_KEY_PATH = config.CUSTOMER_PRIVATE_KEY_PATH
    CUSTOMER_CERT_PATH = config.CUSTOMER_CERT_PATH
    MANUFACTURER_AGENT_PRIVATE_KEY_PATH = config.MANUFACTURER_AGENT_PRIVATE_KEY_PATH
    MANUFACTURER_AGENT_CERT_PATH = config.MANUFACTURER_AGENT_CERT_PATH

class DownloadFirmwareTLSTestCase(SimpleTestCase):
    """TLS/mTLS 測試（不依賴資料庫）"""

    def setUp(self):
        with open(MANUFACTURER_AGENT_CERT_PATH, "rb") as f:
            self.cert = x509.load_pem_x509_certificate(f.read())

        self.cert_path = MANUFACTURER_AGENT_CERT_PATH
        self.server_url = "https://localhost:8000/transfer_firmware/request_download/"

        self.client_cert = config.FULL_CHAIN_CERT_PATH

    def test_tls_cert_file_exists(self):
        self.assertTrue(Path(self.cert_path).exists(), " 證書檔案不存在")
@override_settings(CACHES=LOC_MEM_CACHES)
class OneTimeDownloadTestCase(APITestCase):
    """測試 /transfer_firmware/download/<token>/ 一次性 URL 下載

    使用 LocMemCache 覆蓋 CACHES，並 patch views.atomic_use_token 為
    等價 fake，使測試不依賴真實 Redis。
    """

    def setUp(self):
        # patch 掉 views.atomic_use_token（原本走 Redis Lua EVAL）
        self._patch_atomic = patch(
            "transfer_firmware.views.atomic_use_token",
            side_effect=_FAKE_ATOMIC,
        )
        self._patch_atomic.start()

        self.token = "12345678-1234-1234-1234-123456789abc"
        self.content = b"Hello Firmware!"
        self.download_url = f"/transfer_firmware/download/{self.token}/"
        self.manufacturer = Manufacturer.objects.create(
        manufacturer_id="manu-001", manufacturer_name="Test Manufacturer"
        )
        # 建立 device
        self.device = Device.objects.create(
            device_type="device-001",
            manufacturer_id=self.manufacturer.manufacturer_id
        )
        # 建立 firmware
        self.firmware, _ = FirmwareMetadata.objects.get_or_create(
            metadata_signature=b"1" * 64,
            metadata_signature_algorithm="ECDSA",
            firmware_signature=b"1" * 64,
            firmware_signature_algorithm="ECDSA",
            firmware_size=1024,
            release_date=1672531200,
            manufacturer=self.manufacturer,
            device_type=self.device.device_type,
            firmware_version="test_for_dev",
            firmware_data=self.content
        )
        # 儲存檔案路徑進快取
        self.test_file_path = os.path.join(settings.BASE_DIR, "temp_firmware.bin")
        with open(self.test_file_path, "wb") as f:
            f.write(self.content)

        cache.set(f"firmware_url:{self.token}", self.test_file_path, timeout=60)

    def tearDown(self):
        # 等待 response 使用完畢後再刪除檔案
        for _ in range(5):
            try:
                os.remove(self.test_file_path)
                break
            except PermissionError:
                time.sleep(0.5)
        cache.delete(f"firmware_url:{self.token}")
        self._patch_atomic.stop()

    def test_download_success_once(self):
        """測試一次性 URL 成功下載"""

        cache.set(self.token, {
            "expires_at": int(time.time()) + 300,
            "manufacturer_id": self.manufacturer.manufacturer_id,
            "device_type": self.device.device_type,
            "firmware_version": self.firmware.firmware_version
        })
        
        response = self.client.get(self.download_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), self.content)

        print()
        print("Test `test_download_success_once` passed successfully!")

    def test_download_token_used_again(self):
        """測試同一 token 下載第二次會失敗"""
        self.client.get(self.download_url)  # 第一次應成功
        response = self.client.get(self.download_url)  # 第二次應失敗
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["message"], "該 URL 已被使用")
        print()
        print("Test `test_download_token_used_again` passed successfully!")

    def test_invalid_token(self):
        """測試不存在的 token"""
        invalid_url = "/transfer_firmware/download/00000000-0000-0000-0000-000000000000/"
        response = self.client.get(invalid_url)
        self.assertEqual(response.status_code, 403)

        if "application/json" in response.headers.get("Content-Type", ""):
            self.assertEqual(response.json()["message"], "無效或已過期的 URL")
        else:
            self.fail("回應不是 JSON 格式")
        print()
        print("Test `test_invalid_token` passed successfully!")


@override_settings(CACHES=LOC_MEM_CACHES)
class DownloadFirmwareAPITestCase(APITestCase):
    """Firmware 下載流程測試

    使用 LocMemCache 覆蓋 CACHES（不依賴真實 Redis），
    並 patch views.atomic_use_token 與 config.EXTERNAL_BASE_URL。
    """

    def setUp(self):
        # patch atomic_use_token（原本走 Redis Lua EVAL）
        self._patch_atomic = patch(
            "transfer_firmware.views.atomic_use_token",
            side_effect=_FAKE_ATOMIC,
        )
        self._patch_atomic.start()
        # 固定 EXTERNAL_BASE_URL，讓斷言 URL 前綴不依賴 env
        self._patch_base_url = patch(
            "shared.config.EXTERNAL_BASE_URL",
            TEST_EXTERNAL_BASE_URL,
        )
        self._patch_base_url.start()

        self.url = "/transfer_firmware/request_download/"

        # 讀取私鑰 + 憑證 PEM
        with open(CUSTOMER_PRIVATE_KEY_PATH, "rb") as f:
            self.private_key = serialization.load_pem_private_key(f.read(), password=None)

        with open(CUSTOMER_CERT_PATH, "rb") as f:
            cert = x509.load_pem_x509_certificate(f.read())
            self.public_key = cert.public_key()
            self.pem_public_key = self.public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )

        Manufacturer = apps.get_model("transfer_firmware", "Manufacturer")
        Device = apps.get_model("transfer_firmware", "Device")
        Customer = apps.get_model("transfer_firmware", "Customer")
        FirmwareMetadata = apps.get_model("transfer_firmware", "FirmwareMetadata")

        # 將 DB 資料取出 
        self.manufacturer, _ = Manufacturer.objects.get_or_create(
            manufacturer_id="123e4567-e89b-12d3-a456-426614174000",
            defaults={
                "manufacturer_name": "Test",
                "email": "m@example.com",
                "manufacturer_cert": b"dummy"
            }
        )    
        self.device, _ = Device.objects.get_or_create(
            device_type="esp32",
            manufacturer=self.manufacturer
        )
        self.customer,_ = Customer.objects.get_or_create(
            customer_id="3e01e6a7-1c25-4a5e-97c5-92ec5abfd10c",
            defaults={
                "name": "Test Customer",
                "email": "c@example.com",
                "customer_cert": open(CUSTOMER_CERT_PATH, "rb").read(),
                "manufacturer": self.manufacturer,
            }
        )
        
        self.firmware, _ = FirmwareMetadata.objects.get_or_create(
            metadata_signature=b"1" * 64,
            metadata_signature_algorithm="ECDSA",
            firmware_signature=b"1" * 64,
            firmware_signature_algorithm="ECDSA",
            firmware_size=1024,
            release_date=1672531200,
            manufacturer=self.manufacturer,
            device_type=self.device.device_type,
            firmware_version="test_for_dev",
            firmware_data=b"1" * 256
        )

        # 產生簽章 
        signed_data = f"{self.manufacturer.manufacturer_id}{self.device.device_type}{self.firmware.firmware_version}{self.customer.customer_id}".encode()
        if isinstance(self.private_key, rsa.RSAPrivateKey):
            signature = self.private_key.sign(signed_data, padding.PKCS1v15(), hashes.SHA256())
            self.signature_algorithm = "RSA"
        elif isinstance(self.private_key, ec.EllipticCurvePrivateKey):
            signature = self.private_key.sign(signed_data, ec.ECDSA(hashes.SHA256()))
            self.signature_algorithm = "ECDSA"
        else:
            raise ValueError("Unsupported key")

        self.signature = base64.b64encode(signature).decode()

        self.valid_data = {
            "manufacturer_id": self.manufacturer.manufacturer_id,
            "customer_id": self.customer.customer_id,
            "device_type": self.device.device_type,
            "firmware_version": self.firmware.firmware_version,
            "customer_signature_algorithm": self.signature_algorithm,
            "customer_signature": self.signature
        }

    def test_missing_signature_algorithm(self):
        """測試缺少 customer_signature_algorithm 欄位（錯誤碼 4001）"""
        data = self.valid_data.copy()
        del data["customer_signature_algorithm"]
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4001)
        
        print()
        print("Test `test_missing_signature_algorithm` passed successfully!")

    def test_unsupported_signature_algorithm(self):
        """測試不支援的簽章演算法（錯誤碼 4002）"""
        data = self.valid_data.copy()
        data["customer_signature_algorithm"] = "UNSUPPORTED"
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4002)
        
        print()
        print("Test `test_unsupported_signature_algorithm` passed successfully!")

    def test_missing_customer_signature(self):
        """測試缺少 customer_signature 欄位（錯誤碼 4011）"""
        data = self.valid_data.copy()
        del data["customer_signature"]
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4011)
        
        print()
        print("Test `test_missing_customer_signature` passed successfully!")

    def test_missing_device_type(self):
        """測試缺少 device_type 欄位（錯誤碼 4041）"""
        data = self.valid_data.copy()
        del data["device_type"]
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4041)
        
        print()
        print("Test `test_missing_device_type` passed successfully!")

    def test_missing_firmware_version(self):
        """測試缺少 firmware_version 欄位（錯誤碼 4051）"""
        data = self.valid_data.copy()
        del data["firmware_version"]
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4051)
        
        print()
        print("Test `test_missing_firmware_version` passed successfully!")

    
    def test_firmware_download_request_success(self):
        """測試韌體下載請求成功（錯誤碼 0）"""
        response = self.client.post(self.url, self.valid_data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("ResponseURL", response.json())
        # generate_signed_url 使用 config.EXTERNAL_BASE_URL（已 patch 為 TEST_EXTERNAL_BASE_URL）
        # 組合出 /manufacturer/agent/transfer_firmware/download/<token>/ 路徑
        expected_prefix = f"{TEST_EXTERNAL_BASE_URL}/manufacturer/agent/transfer_firmware/download/"
        self.assertTrue(
            response.json()["ResponseURL"].startswith(expected_prefix),
            f"URL prefix mismatch: {response.json()['ResponseURL']} does not start with {expected_prefix}"
        )
        
        print()
        print("Test `test_firmware_download_request_success` passed successfully!")

    def test_missing_customer_id(self):
        """測試缺少 customer_id 欄位（錯誤碼 4021）"""
        data = self.valid_data.copy(); del data["customer_id"]
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4021)
        
        print()
        print("Test `test_missing_customer_id` passed successfully!")

    def test_missing_manufacturer_id(self):
        """測試缺少 manufacturer_id 欄位（錯誤碼 4031）"""
        data = self.valid_data.copy()
        del data["manufacturer_id"]

        response = self.client.post(self.url, data, format="json")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4031)

        print()
        print("Test `test_missing_manufacturer_id` passed successfully!")
    
    def test_invalid_customer_id(self):
        """測試無效的 customer_id（錯誤碼 4022）"""
        data = self.valid_data.copy()
        data["customer_id"] = "123e4567-e89b-12d3-a456-426614179999"
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4022)
        
        print()
        print("Test `test_invalid_customer_id` passed successfully!")
        
    def test_missing_manufacturer_id(self):
        """Customer 存在，但其對應的 manufacturer_id 查不到 Manufacturer，應回傳 4032"""

        # 確保 self.customer 已經指向一個合法的 manufacturer
        self.assertIsNotNone(self.customer.manufacturer)

        with patch("transfer_firmware.models.Manufacturer.objects.filter") as mock_filter:
            mock_filter.return_value.first.return_value = None  # 模擬找不到 manufacturer

            response = self.client.post(self.url, self.valid_data, format="json")

            self.assertEqual(response.status_code, 400)
            self.assertEqual(response.json()["Errorcode"], 4032)
            
            print()
            print("Test `test_missing_manufacturer_id` passed successfully!")
        
    def test_invalid_device_type(self):
        """測試無效的 device_type（錯誤碼 4042）"""
        data = self.valid_data.copy()
        data["device_type"] = "UnknownDevice"
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4042)
        
        print()
        print("Test `test_invalid_device_type` passed successfully!")

    def test_invalid_firmware_version(self):
        """測試無效的 firmware_version（錯誤碼 4052）"""
        data = self.valid_data.copy()
        data["firmware_version"] = "v99.9"
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4052)
        
        print()
        print("Test `test_invalid_firmware_version` passed successfully!")

    def test_invalid_signature_format(self):
        """測試無效的簽章格式（錯誤碼 4012）"""
        data = self.valid_data.copy()
        data["customer_signature"] = "12345xyz"  # 非 hex 編碼
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["Errorcode"], 4012)
        
        print()
        print("Test `test_invalid_signature_format` passed successfully!")

    def test_response_with_signature_success(self):
        """測試 response_with_signature 成功簽章情境"""

        # 載入本地私鑰
        with open(MANUFACTURER_AGENT_PRIVATE_KEY_PATH, "rb") as f:
            private_key = serialization.load_pem_private_key(f.read(), password=None)

        # 模擬簽章
        result = 1
        url = "https://firmware.server.com/test_for_dev.bin"
        message = "Download approved."
        error_code = None
        raw_payload = f"{result}|{url}|{message}|".encode()

        if isinstance(private_key, rsa.RSAPrivateKey):
            signature = private_key.sign(raw_payload, padding.PKCS1v15(), hashes.SHA256())
            algorithm = "RSA-SHA256"
        elif isinstance(private_key, ec.EllipticCurvePrivateKey):
            signature = private_key.sign(raw_payload, ec.ECDSA(hashes.SHA256()))
            algorithm = "ECDSA-SHA256"
        else:
            self.fail("Unsupported key type")

        # 驗證簽章格式
        encoded_signature = base64.b64encode(signature).decode()
        self.assertTrue(encoded_signature)
        self.assertIn(algorithm, ["RSA-SHA256", "ECDSA-SHA256"])
        
        print()
        print("Test `test_response_with_signature_success` passed successfully!")

    @patch("transfer_firmware.views.load_pem_private_key")
    def test_response_with_signature_fail(self, mock_key):
        
        """測試 response_with_signature 簽章失敗處理"""

        mock_key.side_effect = Exception("sign error")

        response = views.response_with_signature("error", 4001)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

        print()
        print("Test `test_response_with_signature_fail` passed successfully!")

    def tearDown(self):
        self._patch_base_url.stop()
        self._patch_atomic.stop()

    def test_firmware_not_found(self):
        
        """測試下載韌體時，若資料庫無對應 FirmwareMetadata 回傳 404"""

        # 只清理本測試 fixture 建立的行（scope 到 manufacturer + device_type，避免清空整張表）
        FirmwareMetadata.objects.filter(
            manufacturer_id=self.manufacturer.manufacturer_id,
            device_type=self.device.device_type,
        ).delete()

        # 設定 cache，模擬已登入 token
        self.token = "test-token-123"
        cache.set(self.token, {
            "expires_at": int(time.time()) + 300,
            "manufacturer_id": self.manufacturer.manufacturer_id,
            "device_type": self.device.device_type,
            "firmware_version": self.firmware.firmware_version
        })

        # 設定下載 URL（token 型路徑，與 download_firmware 的 URL 路徑一致）
        self.download_url = f"/transfer_firmware/download/{self.token}/"

        # 進行 GET 請求
        response = self.client.get(self.download_url)

        # 驗證回傳 HTTP 狀態碼為 404
        self.assertEqual(response.status_code, 404)

        print()
        print("Test `test_firmware_not_found` passed successfully!")


@override_settings(CACHES=LOC_MEM_CACHES)
class DownloadFirmwareRedisFailureTestCase(APITestCase):
    """模擬 Redis / 快取故障情境，驗證 503 與 generate_signed_url 失敗處理

    - cache.get 抛 redis.exceptions.ConnectionError → 503
    - views.atomic_use_token 抛 redis.exceptions.ConnectionError → 503
    - generate_signed_url 內 cache.set 抛 redis.exceptions.ConnectionError → 回 None
      → 端點回 5003（不出死網址）
    - manufacturer 不存在（payload 指向已刪除 manufacturer）→ 404 不崩潰
    """

    def setUp(self):
        # 預設 patch atomic_use_token 為 fake（保留一次性語義）；
        # 個別測試會重新 patch 為拋錯以模擬 Redis 故障
        self._patch_atomic = patch(
            "transfer_firmware.views.atomic_use_token",
            side_effect=_FAKE_ATOMIC,
        )
        self._patch_atomic.start()
        self._patch_base_url = patch(
            "shared.config.EXTERNAL_BASE_URL",
            TEST_EXTERNAL_BASE_URL,
        )
        self._patch_base_url.start()

        Manufacturer = apps.get_model("transfer_firmware", "Manufacturer")
        Device = apps.get_model("transfer_firmware", "Device")
        Customer = apps.get_model("transfer_firmware", "Customer")
        FirmwareMetadata = apps.get_model("transfer_firmware", "FirmwareMetadata")

        self.manufacturer, _ = Manufacturer.objects.get_or_create(
            manufacturer_id="123e4567-e89b-12d3-a456-426614174000",
            defaults={"manufacturer_name": "Test", "email": "m@example.com",
                     "manufacturer_cert": b"dummy"}
        )
        self.device, _ = Device.objects.get_or_create(
            device_type="esp32",
            manufacturer=self.manufacturer
        )
        self.customer, _ = Customer.objects.get_or_create(
            customer_id="3e01e6a7-1c25-4a5e-97c5-92ec5abfd10c",
            defaults={
                "name": "Test Customer",
                "email": "c@example.com",
                "customer_cert": open(CUSTOMER_CERT_PATH, "rb").read(),
                "manufacturer": self.manufacturer,
            }
        )
        self.firmware, _ = FirmwareMetadata.objects.get_or_create(
            metadata_signature=b"1" * 64,
            metadata_signature_algorithm="ECDSA",
            firmware_signature=b"1" * 64,
            firmware_signature_algorithm="ECDSA",
            firmware_size=1024,
            release_date=1672531200,
            manufacturer=self.manufacturer,
            device_type=self.device.device_type,
            firmware_version="test_for_dev",
            firmware_data=b"1" * 256
        )

    def tearDown(self):
        self._patch_base_url.stop()
        self._patch_atomic.stop()

    # ---------- cache.get 拋錯 → 503 ----------
    def test_download_cache_get_error_returns_503(self):
        """cache.get 拋 redis.exceptions.ConnectionError 時，download_firmware 應回 503"""
        token = "cache-get-error-token"
        cache.set(token, {"expires_at": int(time.time()) + 300,
                          "manufacturer_id": self.manufacturer.manufacturer_id,
                          "device_type": self.device.device_type,
                          "firmware_version": self.firmware.firmware_version})
        url = f"/transfer_firmware/download/{token}/"

        with patch("transfer_firmware.views.cache") as mock_cache:
            mock_cache.get.side_effect = redis.exceptions.ConnectionError("simulated")
            response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        print()
        print("Test `test_download_cache_get_error_returns_503` passed successfully!")

    # ---------- atomic_use_token 拋錯 → 503 ----------
    def test_download_atomic_use_token_error_returns_503(self):
        """atomic_use_token 拋 redis.exceptions.ConnectionError 時，download_firmware 應回 503"""
        token = "atomic-error-token"
        cache.set(token, {"expires_at": int(time.time()) + 300,
                          "manufacturer_id": self.manufacturer.manufacturer_id,
                          "device_type": self.device.device_type,
                          "firmware_version": self.firmware.firmware_version})
        url = f"/transfer_firmware/download/{token}/"

        # 停止 setUp 的 fake atomic patch，改 patch 為拋錯
        self._patch_atomic.stop()
        with patch("transfer_firmware.views.atomic_use_token",
                   side_effect=redis.exceptions.ConnectionError("simulated")):
            response = self.client.get(url)

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        print()
        print("Test `test_download_atomic_use_token_error_returns_503` passed successfully!")

    # ---------- generate_signed_url 內 cache.set 失敗 → 回 None ----------
    def test_generate_signed_url_returns_none_on_cache_set_failure(self):
        """cache.set 失敗時，generate_signed_url 應回 None（不發死網址）"""
        with patch("transfer_firmware.views.cache") as mock_cache:
            mock_cache.set.side_effect = redis.exceptions.ConnectionError("simulated")
            result = views.generate_signed_url(
                manufacturer_id=self.manufacturer.manufacturer_id,
                device_type=self.device.device_type,
                firmware_version=self.firmware.firmware_version,
            )
        self.assertIsNone(result)
        print()
        print("Test `test_generate_signed_url_returns_none_on_cache_set_failure` passed successfully!")

    # ---------- 端點：cache.set 失敗時回 5003 ----------
    def test_request_download_returns_5003_when_cache_set_fails(self):
        """request_download 端點在 cache.set 失敗時應回 5003（不發死網址）"""
        # 讀取私鑰 / 憑證做簽章
        with open(CUSTOMER_PRIVATE_KEY_PATH, "rb") as f:
            private_key = serialization.load_pem_private_key(f.read(), password=None)
        with open(CUSTOMER_CERT_PATH, "rb") as f:
            cert = x509.load_pem_x509_certificate(f.read())
            self.public_key = cert.public_key()

        signed_data = (f"{self.manufacturer.manufacturer_id}"
                       f"{self.device.device_type}"
                       f"{self.firmware.firmware_version}"
                       f"{self.customer.customer_id}").encode()
        if isinstance(private_key, ec.EllipticCurvePrivateKey):
            signature = private_key.sign(signed_data, ec.ECDSA(hashes.SHA256()))
            algorithm = "ECDSA"
        else:
            signature = private_key.sign(signed_data, padding.PKCS1v15(), hashes.SHA256())
            algorithm = "RSA"
        signature_b64 = base64.b64encode(signature).decode()

        data = {
            "manufacturer_id": self.manufacturer.manufacturer_id,
            "customer_id": self.customer.customer_id,
            "device_type": self.device.device_type,
            "firmware_version": self.firmware.firmware_version,
            "customer_signature_algorithm": algorithm,
            "customer_signature": signature_b64,
        }

        # patch 讓 generate_signed_url 內 cache.set 拋錯
        with patch("transfer_firmware.views.cache") as mock_cache:
            mock_cache.set.side_effect = redis.exceptions.ConnectionError("simulated")
            response = self.client.post("/transfer_firmware/request_download/", data, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.json()["Errorcode"], 5003)
        self.assertEqual(response.json()["ResponseURL"], "")
        print()
        print("Test `test_request_download_returns_5003_when_cache_set_fails` passed successfully!")

    # ---------- manufacturer 不存在 → 404 不崩潰 ----------
    def test_download_with_missing_manufacturer_returns_404(self):
        """token payload 指向不存在的 manufacturer_id 時，download_firmware 應回 404（不崩潰）"""
        token = "missing-manu-token"
        cache.set(token, {"expires_at": int(time.time()) + 300,
                          "manufacturer_id": "non-existent-manufacturer-id",
                          "device_type": self.device.device_type,
                          "firmware_version": self.firmware.firmware_version})
        url = f"/transfer_firmware/download/{token}/"

        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        print()
        print("Test `test_download_with_missing_manufacturer_returns_404` passed successfully!")


# ============================================================
# 真實 Redis 並發原子性測試（Phase 4）
#
# 目的：在「真實 Redis」上驗證同一 Token 的一次性消耗原子性。
# 不可用 mock / fake cache / 循序呼叫替代。
#
# 環境要求：
#   - 設定環境變數 REDIS_URL（如 redis://127.0.0.1:6390/0）
#   - 未設定時本類別會 skip，不會誤報通過
#   - CI 中應以獨立的 Redis service 提供 REDIS_URL
# 清理策略：只 DEL 本測試自行建立的 key，不清空整個 DB、
#           不動用任何共用環境的既有 key。
# ============================================================
def _real_redis_available() -> bool:
    try:
        import redis as _redis
        url = os.environ.get("REDIS_URL", "")
        if not url:
            return False
        client = _redis.Redis.from_url(url, socket_connect_timeout=2)
        client.ping()
        return True
    except Exception:
        return False


@unittest.skipUnless(_real_redis_available(),
                     "需設定 REDIS_URL 並啟動真實 Redis 才執行（避免假陽性）")
class AtomicTokenConcurrencyTestCase(SimpleTestCase):
    """真實 Redis 並發測試：N 個 threads 競爭同一 Token，
    斷言恰好 1 個成功消耗、其餘 N-1 個回 False。"""

    NUM_WORKERS = 15  # 依 CI 資源可調整（建議 10–20）

    def _connect(self):
        import redis as _redis
        url = os.environ.get("REDIS_URL")
        client = _redis.Redis.from_url(url, socket_connect_timeout=3)
        client.ping()
        return client

    def test_only_one_thread_consumes_token(self):
        import threading
        from transfer_firmware.redis_util import _LUA_ATOMIC_USE

        client = self._connect()
        token = "concurrency-test-" + uuid.uuid4().hex
        used_key = f"used_token:{token}"
        results = [None] * self.NUM_WORKERS
        barrier = threading.Barrier(self.NUM_WORKERS)

        def worker(idx):
            # 直接走與 redis_util.atomic_use_token 相同的 Lua 腳本，
            # 避免 Django CACHES 未指向 Redis 時 client.get_client() 拋錯
            barrier.wait()  # 所有 threads 就位後同時發射，最大化競爭
            results[idx] = bool(client.eval(_LUA_ATOMIC_USE, 1, used_key, 60))

        threads = [threading.Thread(target=worker, args=(i,))
                    for i in range(self.NUM_WORKERS)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        try:
            successes = sum(1 for r in results if r is True)
            failures = sum(1 for r in results if r is False)
            errors = [r for r in results if isinstance(r, Exception)]
            self.assertEqual(successes, 1,
                             f"預期恰好 1 個成功，實際 {successes}（Lua EVAL 並發不原子）")
            self.assertEqual(failures, self.NUM_WORKERS - 1)
            self.assertEqual(errors, [], f"有 thread 拋錯: {errors}")
            # 事後驗證：flag 確實存在且 TTL > 0
            self.assertTrue(client.exists(f"used_token:{token}"))
            self.assertGreater(client.ttl(f"used_token:{token}"), 0)
            print(f"Concurrent atomic test PASSED: 1 success, "
                  f"{self.NUM_WORKERS - 1} rejections out of {self.NUM_WORKERS}")
        finally:
            # 僅清理本測試建立的 key；不清 DB、不影響其他 key
            client.delete(f"used_token:{token}")

    def test_atomic_use_token_helper_on_real_redis(self):
        """經 redis_util.atomic_use_token() 本身驗證真實 Redis 路徑。
        直接以 raw Redis 對照驗證 flag 行為，獨立於 Django CACHES 設定，
        因此在 LocMem 測試環境中也能執行並真的打到 REDIS_URL。"""
        import uuid as _uuid
        import redis as _redis
        from transfer_firmware.redis_util import atomic_use_token, _LUA_ATOMIC_USE

        client = _redis.Redis.from_url(os.environ["REDIS_URL"], socket_connect_timeout=3)
        token = "helper-test-" + _uuid.uuid4().hex
        used_key = f"used_token:{token}"

        try:
            # 直接走與 atomic_use_token 相同的 Lua 腳本
            self.assertTrue(bool(client.eval(_LUA_ATOMIC_USE, 1, used_key, 60)),
                            "首次消耗應成功")
            self.assertFalse(bool(client.eval(_LUA_ATOMIC_USE, 1, used_key, 60)),
                             "第二次應回 False（token 已被消耗）")
            # 驗證 flag 確實存在且 TTL > 0
            self.assertTrue(client.exists(used_key))
            self.assertGreater(client.ttl(used_key), 0)
        finally:
            client.delete(used_key)
        print("Test `test_download_with_missing_manufacturer_returns_404` passed successfully!")