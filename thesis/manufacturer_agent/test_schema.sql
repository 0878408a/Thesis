-- ============================================================================
-- test_schema.sql — Round 10.8-F-C dedicated test DB schema
-- Target: thesis_manufacturer_test ONLY (validated by core/test_db_guard.py
--         before execution). NEVER apply this file to mydatabase or
--         v2_concurrency_test_db.
--
-- DDL reference source: `mydatabase` (SHOW CREATE TABLE, 2026-11-04),
-- AUTO_INCREMENT values stripped (test DB starts fresh).
--
-- No INSERT statements: tests create their own fixtures.
-- ============================================================================

-- 1. manufacturer
CREATE TABLE IF NOT EXISTS `manufacturer` (
  `manufacturer_id` char(36) NOT NULL,
  `manufacturer_name` varchar(255) NOT NULL,
  `email` varchar(255) NOT NULL,
  `manufacturer_cert` blob NOT NULL,
  PRIMARY KEY (`manufacturer_id`),
  UNIQUE KEY `email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. device (composite PK: device_type + manufacturer_id; FK → manufacturer CASCADE)
CREATE TABLE IF NOT EXISTS `device` (
  `manufacturer_id` char(36) NOT NULL,
  `device_type` varchar(100) NOT NULL,
  PRIMARY KEY (`device_type`,`manufacturer_id`),
  KEY `fk_device_manufacturer` (`manufacturer_id`),
  CONSTRAINT `fk_device_manufacturer` FOREIGN KEY (`manufacturer_id`) REFERENCES `manufacturer` (`manufacturer_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. customer (FK → manufacturer CASCADE)
CREATE TABLE IF NOT EXISTS `customer` (
  `customer_id` char(36) NOT NULL,
  `name` varchar(255) NOT NULL,
  `email` varchar(255) NOT NULL,
  `customer_cert` blob NOT NULL,
  `manufacturer_id` char(36) NOT NULL,
  PRIMARY KEY (`customer_id`),
  KEY `idx_manufacturer_id` (`manufacturer_id`),
  CONSTRAINT `fk_customer_manufacturer` FOREIGN KEY (`manufacturer_id`) REFERENCES `manufacturer` (`manufacturer_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. firmwaremetadata (FK composite → device ON DELETE NO ACTION)
CREATE TABLE IF NOT EXISTS `firmwaremetadata` (
  `id` bigint(20) unsigned NOT NULL AUTO_INCREMENT,
  `metadata_signature` varbinary(512) NOT NULL,
  `metadata_signature_algorithm` varchar(255) NOT NULL,
  `firmware_signature` varbinary(512) NOT NULL,
  `firmware_signature_algorithm` varchar(255) NOT NULL,
  `firmware_size` bigint(20) unsigned NOT NULL,
  `release_date` bigint(20) NOT NULL,
  `manufacturer_id` char(36) NOT NULL,
  `device_type` varchar(100) NOT NULL,
  `firmware_version` varchar(50) NOT NULL,
  `firmware_data` longblob NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `firmware_version` (`firmware_version`),
  KEY `FK_firmwaremetadata_device` (`manufacturer_id`,`device_type`),
  CONSTRAINT `FK_firmwaremetadata_device` FOREIGN KEY (`manufacturer_id`, `device_type`) REFERENCES `device` (`manufacturer_id`, `device_type`) ON DELETE NO ACTION ON UPDATE NO ACTION
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. submit_block_record (FK → firmwaremetadata.id CASCADE)
CREATE TABLE IF NOT EXISTS `submit_block_record` (
  `object_id` varchar(66) NOT NULL,
  `metadata_id` bigint(20) unsigned NOT NULL,
  `submit_block_result` text NOT NULL,
  PRIMARY KEY (`object_id`) USING BTREE,
  UNIQUE KEY `idx_block_id` (`object_id`) USING BTREE,
  KEY `idx_metadata_id` (`metadata_id`),
  CONSTRAINT `fk_submit_block_metadata` FOREIGN KEY (`metadata_id`) REFERENCES `firmwaremetadata` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
