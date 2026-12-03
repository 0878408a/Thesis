import requests
import json
from db import get_unnotified_customers_by_firmware, get_manufacturer_name_by_id, mark_notified
from datetime import datetime, timedelta, timezone
import zoneinfo

# Telegram API 請求 timeout（秒）。避免單一卡住的通知阻塞整個輪詢批次。
TELEGRAM_TIMEOUT = 15


def send_telegram_message(bot_token, chat_id, message, customer_id=None, firmware_version=None, parse_mode=None):
    """
    使用指定的 Telegram Bot Token 傳送訊息到 chat_id

    回傳 True 代表 HTTP 200（送達），False 代表失敗（非 200 / 網路錯誤 / 例外）。
    呼叫端依回傳值決定是否更新通知狀態；本函式不做重試。
    """
    # bot_token: Telegram 分配給某個 Bot 的唯一身份憑證
    # chat_id: Telegram 聊天室 ID，可以是個人或群組的 ID
    # message: 要傳送的訊息內容
    
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
    }
    
    # 可選 parse_mode
    if parse_mode:
        payload["parse_mode"] = parse_mode
    
    # 如果有指定按鈕資訊，加入 inline keyboard
    if customer_id and firmware_version:
        payload["reply_markup"] = json.dumps({
            "inline_keyboard": [[
                {
                    "text": f"下載並部署韌體版本: {firmware_version}",
                    "callback_data": f"install_fw:{customer_id}:{firmware_version}"
                }
            ]]
        })

    #print("[DEBUG] payload =")
    #print(json.dumps(payload, indent=2))
    
    try:
        response = requests.post(url, json=payload, timeout=TELEGRAM_TIMEOUT)
    except requests.RequestException as e:
        print(f"傳送失敗 chat_id={chat_id}：{e}")
        return False
    
    #print("[DEBUG] status =", response.status_code)
    #print("[DEBUG] response =", response.text)
    
    if response.status_code == 200:
        print(f"成功通知 chat_id={chat_id}")
        return True
    else:
        print(f"傳送失敗 chat_id={chat_id}：{response.text}")
        return False

def notify_customers(metadata):
    """
    傳送 metadata 通知韌體更新給所有「尚未收到此版本通知」的 customer。

    依 customer_device.notified_firmware_version 決定待通知清單（與裝置實際
    安裝版本 customer_device.firmware_version 獨立），避免重複通知；
    單一 customer 送達失敗不影響其他 customer，且只有送達成功才 mark_notified。
    """
    manufacturer_id = metadata["manufacturer_id"]
    device_type = metadata["device_type"]
    firmware_version = metadata["firmware_version"]

    # 取得 manufacturer_name
    manufacturer_name = get_manufacturer_name_by_id(manufacturer_id)
    if not manufacturer_name:
        print(f"找不到對應的 manufacturer_name: {manufacturer_id}")
        manufacturer_name = f"(未知製造商 {manufacturer_id})"
    
    # 查詢「尚未收到此版本通知」的客戶（依 notified_firmware_version 過濾）。
    # 如下:
    '''
        {
            "customer_id": "abc-123",
            "bot_token": "123456:ABC-DEF...",
            "chatid": "987654321"
        }
    '''
    customers = get_unnotified_customers_by_firmware(manufacturer_id, device_type, firmware_version)
    if not customers:
        print(" 無對應客戶可通知")
        return

    # NTP timestamp 轉換為 datetime（NTP epoch 是 1900-01-01）
    def ntp_to_datetime(ntp_timestamp):
        ntp_epoch = datetime(1900, 1, 1, tzinfo=timezone.utc)
        utc_time = ntp_epoch + timedelta(seconds=int(ntp_timestamp))
        return utc_time.astimezone(zoneinfo.ZoneInfo("Asia/Taipei"))
        
    message = (
        f" 韌體更新通知\n\n"
        f" 裝置型號: {device_type}\n"
        f" 製造商:   {manufacturer_name}\n"
        f" 韌體版本: {firmware_version}\n"
        f" 發佈時間: {ntp_to_datetime(metadata['release_date']).strftime('%Y-%m-%d %H:%M:%S')}\n"
        f" 大小: {metadata['firmware_size']} bytes"
    )
    # 對每一個符合條件的 customer：
    # 呼叫 send_telegram_message() 傳送通知，並傳入 bot_token、chat_id 和訊息內容。
    # 單一 customer 送達失敗時不中斷後續；只有送達成功才更新通知狀態，
    # 讓下一輪輪詢可依 notified_firmware_version 重新補發。
    for customer in customers:
        try:
            ok = send_telegram_message(
                bot_token=customer["bot_token"],
                chat_id=customer["chatid"],
                message=message,
                customer_id=customer["customer_id"],             
                firmware_version=firmware_version
            )
            if ok:
                mark_notified(
                    customer_id=customer["customer_id"],
                    manufacturer_id=manufacturer_id,
                    device_type=device_type,
                    firmware_version=firmware_version,
                )
        except Exception as e:
            # 單一 customer 的例外不得阻擋其他 customer 收到通知
            print(f"[notify_customers] 通知 customer={customer.get('customer_id')} 發生例外: {e}")
            continue


def notify_customers_by_version(manufacturer_id, device_type, firmware_version):
    """僅依 (manufacturer_id, device_type, firmware_version) 觸發補發通知。

    用途：當 firmwaremetadata 已存在於 DB（例如多 Pod 同時輪詢、重複事件）
    時，仍要依 notified_firmware_version 補發「尚未通知到」的客戶。

    本函式不需要 release_date / firmware_size，message 僅含必要欄位；
    與 notify_customers() 共用同一支 get_unnotified_customers_by_firmware +
    mark_notified 邏輯。
    """
    manufacturer_name = get_manufacturer_name_by_id(manufacturer_id)
    if not manufacturer_name:
        manufacturer_name = f"(未知製造商 {manufacturer_id})"

    customers = get_unnotified_customers_by_firmware(
        manufacturer_id, device_type, firmware_version
    )
    if not customers:
        print(f"[notify_customers_by_version] {manufacturer_id}/{device_type}/v{firmware_version} 無待通知客戶")
        return

    message = (
        f" 韌體更新通知\n\n"
        f" 裝置型號: {device_type}\n"
        f" 製造商:   {manufacturer_name}\n"
        f" 韌體版本: {firmware_version}\n"
    )

    for customer in customers:
        try:
            ok = send_telegram_message(
                bot_token=customer["bot_token"],
                chat_id=customer["chatid"],
                message=message,
                customer_id=customer["customer_id"],
                firmware_version=firmware_version,
            )
            if ok:
                mark_notified(
                    customer_id=customer["customer_id"],
                    manufacturer_id=manufacturer_id,
                    device_type=device_type,
                    firmware_version=firmware_version,
                )
        except Exception as e:
            print(f"[notify_customers_by_version] 通知 customer={customer.get('customer_id')} 發生例外: {e}")
            continue


# 測試用

if __name__ == "__main__":
    dummy_metadata = {
        "manufacturer_id": "123e4567-e89b-12d3-a456-426614174000",
        "device_type": "esp32",
        "firmware_version": "v1.1",
        "release_date": "3854745600",
        "firmware_size": 1024000
    }
    notify_customers(dummy_metadata)
