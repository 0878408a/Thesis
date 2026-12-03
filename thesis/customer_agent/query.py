import requests
import json
from db import get_all_devices, firmware_exists, insert_firmware_metadata, get_manufacturer_cert
from verify import verify_signature
from telegram_notify import notify_customers, notify_customers_by_version

# IOTA JSON-RPC 請求 timeout（秒）。避免單一慢請求卡住整個 3s 背景輪詢批次。
IOTA_REQUEST_TIMEOUT = 30

# 函式定義: def vector_u8_to_hex_string(): 將 vector<u8> 轉換為十六進位表示的字串，用於顯示 object_id
def vector_u8_to_hex_string(vector_u8):
    return "0x" + ''.join(f'{byte:02x}' for byte in vector_u8)

# 函式定義: def vector_u8_to_string(): 將 vector<u8> 轉為可讀的 UTF-8 字串
def vector_u8_to_string(vector_u8):
    """將 vector<u8> 轉換為 UTF-8 字串"""
    try:
        return bytes(vector_u8).decode('utf-8')
    except:
        return "<invalid utf-8>"

# 發送 JSON-RPC 請求查詢 FirmwareEvent 事件資料
def query_events():
    """查詢事件並回傳解析過的事件與 object_id"""
    url = "https://api.testnet.iota.cafe:443"
    payload = {
        "jsonrpc": "2.0",               # JSON-RPC 版本
        "id": 1,                        # 請求 ID ，如果同時發出多個請求（非同步），可以根據 id 判斷回應是對應哪一筆請求                             
        "method": "iotax_queryEvents",  # "method": "iotax_queryEvents" 是用於查詢事件的 JSON-RPC 方法
        "params": [                     # 查詢參數
            {   
                # package	Move Package ID（部署後的上鏈 package 位址）#######
                # module	Move 模組名稱
                # type	完整事件結構的型別（必須 fully qualified）
                
                "MoveModule": {                                 
                    "package": "0x08e70252b9d1ecd72456899d02450fd2f76cba1993b6d291d7c7094681a96933",
                    "module": "firmware_module",
                    "type": "0x08e70252b9d1ecd72456899d02450fd2f76cba1993b6d291d7c7094681a96933::firmware_module::FirmwareEvent"
                }
            },
            None,       # [1] 分頁用的 cursor(游標): None 表示從最新事件開始查詢，代表你上次查到哪。API 會從「游標之後」開始查。
                        #     optional cursor: null | EventId(string) : 
                        #     Unique ID of an IOTA Event, the ID is a combination of tx seq number and event seq number
            3,          # [2] limit: 最多 query 幾筆事件
            True        # [3] ascending: True 表示從最新往前查
        ]
    }
    headers = {
        "Content-Type": "application/json"
    }
    # 發出 POST 請求
    response = requests.post(url, headers=headers, json=payload, timeout=IOTA_REQUEST_TIMEOUT)
    # 把 HTTP 回應的 json 物件解析成 Python dict
    data = response.json()
    
    # 除錯用，印出回傳資料（避免 KeyError）
    if "result" not in data:
        print("[JSON-RPC 錯誤回應]")
        print(json.dumps(data, indent=2))
        return []
    
    # 解析 JSON-RPC 回應的欄位內容
    results = [] # 建立一個空的 list，用來儲存解析後的欄位內容
    for event in data["result"]["data"]:
        '''
        迴圈從回傳結果中取出每一筆事件
        JSON-RPC 的標準回傳格式為：
        
            {
                "result": {
                    "data": [ {...}, {...}, ... ]
                }
            }
        '''
        parsed = event["parsedJson"]                            # parsedJson 是把 Move struct 解析成 JSON 的欄位
        object_id_vec = parsed["object_id"]                     # object_id 是 Move struct 的欄位，這裡是 vector<u8> 型別    
        object_id_hex = vector_u8_to_hex_string(object_id_vec)  # 將 object_id 轉換為十六進位表示的字串
        results.append({    # 將解析後的欄位內容加入 results list，每個欄位的 vector<u8> 都透過 vector_u8_to_string() 函式解碼成 UTF-8 字串 
            "object_id": object_id_hex,
            "manufacturer_id": vector_u8_to_string(parsed["manufacturer_id"]),
            "device_type": vector_u8_to_string(parsed["device_type"]),
            "firmware_version": vector_u8_to_string(parsed["firmware_version"]),
        })
    return results

def query_object_by_id(object_id_hex):
    """根據 object_id 查詢 FirmwareMetadata 並將欄位解碼"""
    url = "https://api.testnet.iota.cafe:443"
    payload = {
        "jsonrpc": "2.0",              # JSON-RPC 版本
        "id": 2,                       # 請求 ID ，如果同時發出多個請求（非同步），可以根據 id 判斷回應是對應哪一筆請求
        "method": "iota_getObject",    # 查詢物件的 JSON-RPC 方法
        "params": [
            object_id_hex,             # object_id 物件 ID，這裡是從 FirmwareEvent 中取得的 object_id
            {"showType": True, "showContent": True}
        ]   
        # "showType" 若為 True，會回傳 object 的型別（如 firmware_module::FirmwareMetadata）
        # "showContent" 若為 True，會回傳 object 的內容欄位（fields）
    }
    headers = {
        "Content-Type": "application/json"
    }
    response = requests.post(url, headers=headers, json=payload, timeout=IOTA_REQUEST_TIMEOUT)
    # 把 HTTP 回應的 json 物件解析成 Python dict
    obj_data = response.json()

    # 防止物件查詢失敗時 KeyError
    if "result" not in obj_data or "data" not in obj_data["result"]:
        print("無法查詢到上鏈物件資料：", object_id_hex)
        print(json.dumps(obj_data, indent=2))   # 把整個回傳的 JSON 結構格式化印出（縮排為 2）
        return {}

    fields = obj_data["result"]["data"]["content"]["fields"]
    
    '''
        完整結構:
        
        {
        "result": {
            "data": {
            "content": {
                "fields": {
                    "firmware_version": [118, 49, 46, 49],
                    ...
                        }
                    }
                }
            }
        }
    '''
    decoded = {
        "firmware_version": vector_u8_to_string(fields["firmware_version"]), # vector<u8> 轉 UTF-8
        "device_type": vector_u8_to_string(fields["device_type"]),
        "manufacturer_id": vector_u8_to_string(fields["manufacturer_id"]),
        "metadata_signature_algorithm": vector_u8_to_string(fields["metadata_signature_algorithm"]),
        "firmware_signature_algorithm": vector_u8_to_string(fields["firmware_signature_algorithm"]),
        "metadata_signature": bytes(fields["metadata_signature"]), 
        "firmware_signature": bytes(fields["firmware_signature"]),
        "firmware_size": fields["firmware_size"],   
        "release_date": fields["release_date"],
    }
    return decoded

def _process_event(event):
    """處理單一上鏈事件：查 metadata、驗章、寫 DB、通知。

    行為修正（相對舊版）：
    - 依 object_id 冪等去重（同批次內同一 object 只處理一次）
    - 驗章成功後，先尝试 insert_firmware_metadata；
      若該版本「已存在」(firmware_exists=True) 亦仍觸發通知補發，
      因為 notification 狀態由 notified_firmware_version 獨立追蹤
    - 單一事件的例外不外洩，避免中斷整批輪詢（由呼叫端 try/except 包裹）

    回傳 True 代表「已寫入或已存在且通知已觸發」，False 代表「驗章失敗 / 無憑證」。
    """
    mfr = event["manufacturer_id"]
    dev = event["device_type"]
    ver = event["firmware_version"]

    # 查上鏈物件 metadata
    metadata = query_object_by_id(event["object_id"])
    if not metadata:
        print(f"[{event['object_id']}] 查無上鏈 metadata，跳過")
        return False

    # 查憑證（缺憑證會 raise ValueError；由呼叫端捕獲並跳過該事件）
    cert = get_manufacturer_cert(mfr)

    # 驗章
    if not verify_signature(metadata, cert, "metadata_signature", metadata["metadata_signature"]):
        print(f"驗章失敗:韌體版本 {ver} (object_id={event['object_id']})")
        return False

    # 寫入 DB（已存在 / 業務鍵衝突時回傳 False，但不影響通知）
    inserted = insert_firmware_metadata(event["object_id"], metadata)
    if inserted:
        print(f"成功寫入 DB: {ver}")
    else:
        print(f"[{ver}] 已存在於 DB，跳過寫入（不覆寫既有存證）")

    # 一律觸發通知補發（由 notified_firmware_version 過濾，避免重複）
    notify_customers(metadata)
    return True


def run_query_pipeline():
    # 從 db 取得所有已註冊的 devices
    devices = get_all_devices()
    print(f"比對事件中...")

    # 抓一次 IOTA 事件清單（同批次去重 object_id 避免重複處理）
    all_events = query_events()

    # 對每個 (manufacturer, device_type) 比對上鏈事件中「尚未見過」的版本
    processed_object_ids = set()
    for device in devices:
        mfr = device["manufacturer_id"]
        dev = device["device_type"]
        print(f"\n檢查裝置: {mfr} / {dev}")

        matching_events = [
            ev for ev in all_events
            if ev["manufacturer_id"] == mfr and
               ev["device_type"] == dev and
               ev["object_id"] not in processed_object_ids
        ]
        if not matching_events:
            print("無待處理事件，略過")
            continue

        for event in matching_events:
            # 依 object_id 去重，同一批次內只處理一次
            processed_object_ids.add(event["object_id"])
            # 依 (mfr, dev, version) 判斷是否需要「寫入」DB
            already_in_db = firmware_exists(mfr, dev, event["firmware_version"])
            if already_in_db:
                print(
                    f"[{mfr}/{dev}/v{event['firmware_version']}] "
                    f"已存在於 DB，跳過寫入；通知補發仍依 notified_firmware_version 判定"
                )
                # 已存在時仍需觸發通知補發（由 notified_firmware_version 過濾）；
                # 不能直接 continue，否則失敗通知將永遠沒有機會重試。
                # 注意: 此分支不驗章 / 不查憑證（已驗過一次），直接通知。
                try:
                    notify_customers_by_version(mfr, dev, event["firmware_version"])
                except Exception as e:
                    print(f"[{event['object_id']}] 通知補發失敗，跳過: {e}")
                continue
            print(f"發現新版本: {event['firmware_version']}，查詢 metadata...")
            # 單事件獨立 try/except：該筆失敗不中斷其餘事件
            try:
                _process_event(event)
            except ValueError as e:
                # get_manufacturer_cert 缺憑證時
                print(f"[{event['object_id']}] 無對應 manufacturer 憑證，跳過: {e}")
            except Exception as e:
                print(f"[{event['object_id']}] 事件處理失敗，跳過: {e}")

    print("批次處理完成")


# 主流程：直接 python query.py 也走同一支 run_query_pipeline()
if __name__ == "__main__":
    # 保持所有入口（background 3s thread / script / manual test）共用同一段邏輯
    run_query_pipeline()

    event_results = query_events()
    for event in event_results:
        print(f"\n Firmware Event:")
        print(f"- Object ID: {event['object_id']}")
        print(f"- Manufacturer ID: {event['manufacturer_id']}")
        print(f"- Device Type: {event['device_type']}")
        print(f"- Firmware Version: {event['firmware_version']}")
        print(f"")
        print("查詢鏈上 FirmwareMetadata 資料：")
        # 使用 object_id 再鏈上查詢 FirmwareMetadata 物件
        metadata = query_object_by_id(event["object_id"])
        # 走訪 metadata 字典的每一個鍵值對
        # k 是欄位名稱（如 "firmware_version"），v 是對應的值（如 "v1.1"）
        for k, v in metadata.items():
            print(f"  {k}: {v}")