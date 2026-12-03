-- Migration: add customer_device.notified_firmware_version
--
-- 用途:
--   - 追蹤「客戶已收到的韌體版本」，與 customer_device.firmware_version
--     (裝置實際安裝版本) 區分。
--   - 為 NULL 或與目標版本不同 → 視為「待通知 / 通知未完成」，輪詢時
--     會補發 Telegram。
--   - 送 Telegram 成功後才寫入該欄位 (mark_notified)。
--   - 本欄位只寫不讀於 device 同步流程，純粹是通知狀態。
--
-- 可重入: 重複執行不會失敗 (IF NOT EXISTS 於 MariaDB 10.3+ / MySQL 8.0 之前
-- 不支援 IF NOT EXISTS; 本專案目標 MariaDB 11 支援)。

USE `customer_database`;

ALTER TABLE `customer_device`
  ADD COLUMN IF NOT EXISTS `notified_firmware_version` varchar(50) NULL DEFAULT NULL
  AFTER `mac_address`;

-- 索引: 方便按 (manufacturer_id, device_type, notified_firmware_version)
-- 過濾「尚未通知」的 customer_device 列。
CREATE INDEX IF NOT EXISTS `idx_cd_notified_lookup`
  ON `customer_device` (`manufacturer_id`, `device_type`, `notified_firmware_version`);
