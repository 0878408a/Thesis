import requests
import base64
import os
from urllib.parse import urlparse
from verify import verify_signature, verify_response_signature
import sys
import json
from config import (
    USE_ECDSA,
    SIGN_ALGORITHM,
    CUSTOMER_KEY_PATH,
    CUSTOMER_CERT_PATH,
    MANUFACTURER_AGENT_CERT_PATH,
    CA_CERT_PATH,
    EXTERNAL_BASE_URL,
)
from db import get_firmware_metadata_by_customer_id, save_firmware_binary, get_firmware_signature_metadata, get_manufacturer_cert
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding
from cryptography.hazmat.primitives.serialization import load_pem_private_key

# CLI 參數處理
# sys.argv[0]	執行的檔名 → customer_request.py
# sys.argv[1]	第一個參數 → customer_id
# sys.argv[2]	第二個參數 → firmware_version
if len(sys.argv) >= 3:
    customer_id = sys.argv[1]
    firmware_version = sys.argv[2]
else:
    print("請提供 customer_id 和 firmware_version")
    sys.exit(1)

# 憑證及私鑰路徑(用於 mTLS)
# 使用 config.py 中統一設定的演算法
SIGN_ALGO = SIGN_ALGORITHM

# HTTP timeout（秒）：mTLS 端點經 Nginx 反代，避免製造端無回應時永久掛起。
# 單一常數供 POST/GET 共用，避免重複散落。
# 環境變數 REQUEST_TIMEOUT 未設定或為空時用預設 30 秒；
# 非數字 / 零 / 負數會在啟動時即明確失敗（fail-fast），避免留下難以診斷的執行期問題。
def _resolve_request_timeout():
    raw = os.getenv("REQUEST_TIMEOUT")
    if raw is None or raw.strip() == "":
        return 30
    try:
        value = int(raw)
    except (TypeError, ValueError):
        print(f"[ERROR] REQUEST_TIMEOUT 必須為正整數秒數，收到: {raw!r}", file=sys.stderr)
        sys.exit(1)
    if value <= 0:
        print(f"[ERROR] REQUEST_TIMEOUT 必須為正整數秒數，收到: {value}", file=sys.stderr)
        sys.exit(1)
    return value

REQUEST_TIMEOUT = _resolve_request_timeout()

# ============================================================================
# ResponseURL 目的地信任規則（A 項目）
# ----------------------------------------------------------------------------
# Manufacturer 回傳的 ResponseURL 由 Manufacturer 簽章涵蓋（url 即為簽名輸入），
# 且其目的地與本端 EXTERNAL_BASE_URL 同源（{EXTERNAL_BASE_URL}/manufacturer/agent/
# transfer_firmware/download/{token}/）。為避免不受信回應導致任意主機請求 /
# SSRF / 不安全跳轉，下載前強制：
#   1. ResponseURL 必須是字串且去空白後非空；
#   2. scheme 必須為 https；
#   3. host（含 port）必須與 EXTERNAL_BASE_URL 的 host 完全一致（同源，不硬編碼
#      主機名稱，避免與可被 env 覆蓋的 EXTERNAL_BASE_URL 脫節）；
#   4. GET 一律關閉重新導向（allow_redirects=False），防止 302 跳轉到外部主機
#      繞過上述主機限制。
# 任何一條件不滿足都視同失敗：不發 GET、不儲存、不套用，以非零狀態結束。
# ============================================================================
_ALLOWED_HOST = urlparse(EXTERNAL_BASE_URL).netloc


def _validate_response_url(response_url):
    """回傳 (ok: bool, reason: str)。ok 為 True 時 reason 為空字串。"""
    if not isinstance(response_url, str) or not response_url.strip():
        return False, "ResponseURL 必須為非空字串"
    parsed = urlparse(response_url.strip())
    if parsed.scheme != "https":
        return False, "ResponseURL 必須為 HTTPS"
    if parsed.netloc != _ALLOWED_HOST:
        return False, f"ResponseURL 主機不受允許（僅可指向 EXTERNAL_BASE_URL 主機 {_ALLOWED_HOST}）"
    return True, ""


# 載入 Customer 私鑰（供 request payload 簽章使用）
private_key = load_pem_private_key(
    CUSTOMER_KEY_PATH.read_bytes(),
    password=None
)

# 查詢 Metadata 
# get_firmware_metadata_by_customer_id 函式會透過 customer_id 查 customer_device 的資料表，
# 找出同樣 manufacturer + device_type 並且和 query 下來的 firmware_version 不同的所有 firmwaremetadata
firmware = get_firmware_metadata_by_customer_id(customer_id)
if not firmware:
    raise ValueError("找不到對應的 firmware metadata")

manufacturer_id = firmware["manufacturer_id"]
device_type = firmware["device_type"]

# 組合簽章內容，用於對 request payload 簽章，供 manufacturer_agent 驗證
request_raw = f"{manufacturer_id}{device_type}{firmware_version}{customer_id}".encode()

def sign(data):
    if USE_ECDSA:
        return base64.b64encode(private_key.sign(data, ec.ECDSA(hashes.SHA256()))).decode()
    else:
        return base64.b64encode(private_key.sign(data, padding.PKCS1v15(), hashes.SHA256())).decode()

# 傳送 Payload
payload = {
    "customer_id": customer_id,
    "manufacturer_id": manufacturer_id,
    "device_type": device_type,
    "firmware_version": firmware_version,
    "customer_signature_algorithm": SIGN_ALGO,
    "customer_signature": sign(request_raw),
}

# manufacturer_agent API 的 URL，回傳的 payload 中的 ResponseURL 欄位會在 URL 最後面帶一串 uuid
# 作為一次性 url
url = f"{EXTERNAL_BASE_URL}/manufacturer/agent/transfer_firmware/request_download/"

print(f"已開始下載韌體版本: {firmware_version}")

# 發送 POST 請求（使用 mTLS）
try:
    response = requests.post(
        url,
        json=payload,
        cert=(str(CUSTOMER_CERT_PATH), str(CUSTOMER_KEY_PATH)),
        verify=str(CA_CERT_PATH),
        timeout=REQUEST_TIMEOUT,
    )
except requests.exceptions.RequestException as exc:
    # 含 Timeout / ConnectionError / 其他 HTTP 層錯誤 → 明確失敗
    print(f"[ERROR] POST request_download 失敗: {type(exc).__name__}", file=sys.stderr)
    sys.exit(1)
# print(" mTLS 成功連線")
print(f"[DEBUG] 狀態碼: {response.status_code}")
print(f"[DEBUG] 回應內容: {response.text}")

# 驗證回傳 payload 的 ManufacturerAgentSignature
if response.status_code in [200, 201]:
    # B 項目：成功狀態但 JSON 無效 / 不符合預期（非 dict）→ 明確失敗，不下載
    try:
        response_json = json.loads(response.text)
    except (ValueError, json.JSONDecodeError):
        print("[ERROR] 成功狀態但回應非有效 JSON，無法解析", file=sys.stderr)
        sys.exit(1)
    if not isinstance(response_json, dict):
        print("[ERROR] 成功狀態但回應 JSON 非物件，無法解析", file=sys.stderr)
        sys.exit(1)
    response_url = response_json.get("ResponseURL", "")
    message = response_json.get("Message", "")
    signature_b64 = response_json.get("ManufacturerAgentSignature", "")
    signature_algo = response_json.get("ManufacturerAgentSignatureAlgorithm", "")
    error_code = response_json.get("Errorcode", "")
    upload_result = response_json.get("ResponseResult", 0)

    cert_bytes = MANUFACTURER_AGENT_CERT_PATH.read_bytes()

    # 防護（A 項目）：ResponseURL 必須通過目的地信任驗證（HTTPS + 同源主機），
    # 否則不發 GET、不儲存，走失敗路徑。
    url_ok, url_reason = _validate_response_url(response_url)
    if not url_ok:
        print(f"[ERROR] {url_reason}，無法下載韌體", file=sys.stderr)
        sys.exit(1)

    # 呼叫驗章函式
    if verify_response_signature(
        url=response_url,
        message=message,
        signature_b64=signature_b64,
        cert_bytes=cert_bytes,
        algorithm=signature_algo,
        error_code=error_code,
        upload_result=upload_result,
    ):
        # 發送 firmware_data 下載請求
        # allow_redirects=False：A 項目，避免重導向繞過主機限制。
        try:
            firmware_response = requests.get(
                response_url,
                cert=(str(CUSTOMER_CERT_PATH), str(CUSTOMER_KEY_PATH)),
                verify=str(CA_CERT_PATH),
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False,
            )
        except requests.exceptions.RequestException as exc:
            # 含 Timeout / 連線錯誤 → 明確失敗，不儲存
            print(f"[ERROR] GET 下載韌體失敗: {type(exc).__name__}", file=sys.stderr)
            sys.exit(1)
        if firmware_response.status_code == 200:
            firmware_binary = firmware_response.content

            # 取得該版本 metadata 資料，使用 firmware_signature 驗證下載來的 firmware_data
            metadata = get_firmware_signature_metadata(manufacturer_id, device_type, firmware_version)
            if not metadata:
                print("查無該版本 firmware metadata，無法驗章")
                sys.exit(1)

            # 解析 signature（BLOB 為 bytes）
            firmware_signature = metadata["firmware_signature"]
            # 取得該 manufacturer 的憑證
            cert_bytes = get_manufacturer_cert(manufacturer_id)

            # 驗章
            if verify_signature(metadata, cert_bytes, "firmware_signature", firmware_signature, firmware_binary):
                # 驗證成功後存入 db
                save_firmware_binary(manufacturer_id, device_type, firmware_version, firmware_binary)
                print(f"已成功下載並儲存韌體版本: {firmware_version}")
            else:
                print("韌體簽章驗證失敗，不儲存")
                sys.exit(1)
        else:
            print(f"韌體下載失敗: {firmware_response.status_code}", file=sys.stderr)
            sys.exit(1)
    else:
        # 回應簽章驗證失敗 → 明確失敗，不下載、不儲存
        print("[ERROR] ManufacturerAgentSignature 驗證失敗，不下載韌體", file=sys.stderr)
        sys.exit(1)
else:
    # 錯誤時印出錯誤訊息並結束
    try:
        resp_json = response.json()
        print(f"[ERROR] 錯誤代碼: {resp_json.get('Errorcode')}", file=sys.stderr)
        print(f"[ERROR] 錯誤訊息: {resp_json.get('Message')}", file=sys.stderr)
    except Exception:
        print("[ERROR] 無法解析 JSON 錯誤內容", file=sys.stderr)
    sys.exit(1)
