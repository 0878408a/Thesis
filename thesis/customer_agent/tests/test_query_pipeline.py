"""query.run_query_pipeline tests — orchestration with all externals mocked."""

import pytest

import query
import db
import telegram_notify
import verify


def _make_event(object_id_hex, manufacturer_id, device_type, version):
    return {
        "object_id": object_id_hex,
        "manufacturer_id": manufacturer_id,
        "device_type": device_type,
        "firmware_version": version,
    }


class TestRunQueryPipeline:
    def test_full_happy_path(self, monkeypatch):
        devices = [{"manufacturer_id": "m1", "device_type": "esp32"}]
        events = [
            {
                "object_id": "0x0001",
                "manufacturer_id": "m1",
                "device_type": "esp32",
                "firmware_version": "1.0",
            }
        ]
        metadata = {"manufacturer_id": "m1", "firmware_version": "1.0",
                    "metadata_signature": b"sig", "firmware_size": 1,
                    "release_date": "20240101", "device_type": "esp32"}

        inserted = []
        notified = []
        monkeypatch.setattr(query, "get_all_devices", lambda: devices)
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: False)
        monkeypatch.setattr(query, "query_object_by_id", lambda oid: metadata)
        monkeypatch.setattr(query, "get_manufacturer_cert", lambda m: b"cert")
        monkeypatch.setattr(query, "verify_signature", lambda *a, **k: True)
        monkeypatch.setattr(
            query, "insert_firmware_metadata",
            lambda oid, md, fw=b"": inserted.append((oid, md)),
        )
        monkeypatch.setattr(
            query, "notify_customers", lambda md: notified.append(md)
        )

        query.run_query_pipeline()

        assert inserted == [("0x0001", metadata)]
        assert notified == [metadata]

    def test_no_matching_events_skips(self, monkeypatch):
        devices = [{"manufacturer_id": "m1", "device_type": "esp32"}]
        monkeypatch.setattr(query, "get_all_devices", lambda: devices)
        monkeypatch.setattr(query, "query_events", lambda: [])
        monkeypatch.setattr(query, "firmware_exists", lambda *a: False)

        inserted = []
        monkeypatch.setattr(
            query, "insert_firmware_metadata",
            lambda oid, md, fw=b"": inserted.append(oid),
        )
        query.run_query_pipeline()
        assert inserted == []

    def test_existing_firmware_skips_insert_but_notifies(self, monkeypatch):
        """When firmware already exists in DB, insert is skipped but
        notify_customers_by_version is still called (retry path)."""
        devices = [{"manufacturer_id": "m1", "device_type": "esp32"}]
        events = [{"object_id": "0x1", "manufacturer_id": "m1",
                   "device_type": "esp32", "firmware_version": "1.0"}]
        monkeypatch.setattr(query, "get_all_devices", lambda: devices)
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: True)

        inserted = []
        monkeypatch.setattr(
            query, "insert_firmware_metadata",
            lambda oid, md, fw=b"": inserted.append(oid),
        )
        notified_by_version = []
        monkeypatch.setattr(
            query, "notify_customers_by_version",
            lambda mfr, dev, ver: notified_by_version.append((mfr, dev, ver)),
        )
        query.run_query_pipeline()
        # insert is skipped
        assert inserted == []
        # but notification retry is still triggered
        assert notified_by_version == [("m1", "esp32", "1.0")]

    def test_missing_cert_skips(self, monkeypatch):
        devices = [{"manufacturer_id": "m1", "device_type": "esp32"}]
        events = [{"object_id": "0x1", "manufacturer_id": "m1",
                   "device_type": "esp32", "firmware_version": "1.0"}]
        monkeypatch.setattr(query, "get_all_devices", lambda: devices)
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: False)
        monkeypatch.setattr(query, "query_object_by_id", lambda oid: {"manufacturer_id": "m1"})
        monkeypatch.setattr(query, "get_manufacturer_cert", lambda m: None)

        inserted = []
        monkeypatch.setattr(
            query, "insert_firmware_metadata",
            lambda oid, md, fw=b"": inserted.append(oid),
        )
        query.run_query_pipeline()
        assert inserted == []

    def test_failed_signature_skips(self, monkeypatch):
        devices = [{"manufacturer_id": "m1", "device_type": "esp32"}]
        events = [{"object_id": "0x1", "manufacturer_id": "m1",
                   "device_type": "esp32", "firmware_version": "1.0"}]
        metadata = {"manufacturer_id": "m1", "firmware_version": "1.0",
                    "metadata_signature": b"x", "firmware_size": 1,
                    "release_date": "20240101", "device_type": "esp32"}
        monkeypatch.setattr(query, "get_all_devices", lambda: devices)
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: False)
        monkeypatch.setattr(query, "query_object_by_id", lambda oid: metadata)
        monkeypatch.setattr(query, "get_manufacturer_cert", lambda m: b"cert")
        monkeypatch.setattr(query, "verify_signature", lambda *a, **k: False)

        inserted = []
        monkeypatch.setattr(
            query, "insert_firmware_metadata",
            lambda oid, md, fw=b"": inserted.append(oid),
        )
        query.run_query_pipeline()
        assert inserted == []

    def test_multi_device_filtering_processes_only_matching_events(self, monkeypatch):
        """Two matching events (m1) are processed; two non-matching events
        (m2) are filtered out before cert lookup / signature / insert."""
        monkeypatch.setattr(query, "get_all_devices", lambda: [
            {"manufacturer_id": "m1", "device_type": "esp32"},
            {"manufacturer_id": "m1", "device_type": "raspberry"},
        ])
        events = [
            {"object_id": "0x0001", "manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "1.0"},
            {"object_id": "0x0002", "manufacturer_id": "m1", "device_type": "raspberry", "firmware_version": "2.0"},
            {"object_id": "0x0003", "manufacturer_id": "m2", "device_type": "esp32", "firmware_version": "3.0"},
            {"object_id": "0x0004", "manufacturer_id": "m2", "device_type": "raspberry", "firmware_version": "4.0"},
        ]
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: False)

        metadata_map = {
            "0x0001": {"manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "1.0",
                       "metadata_signature_algorithm": "ecdsa", "firmware_signature_algorithm": "ecdsa",
                       "metadata_signature": b"sig1", "firmware_signature": b"f1",
                       "firmware_size": 10, "release_date": "20250101"},
            "0x0002": {"manufacturer_id": "m1", "device_type": "raspberry", "firmware_version": "2.0",
                       "metadata_signature_algorithm": "ecdsa", "firmware_signature_algorithm": "ecdsa",
                       "metadata_signature": b"sig2", "firmware_signature": b"f2",
                       "firmware_size": 20, "release_date": "20250101"},
        }
        monkeypatch.setattr(
            query, "query_object_by_id",
            lambda oid: metadata_map[oid],
        )
        monkeypatch.setattr(query, "get_manufacturer_cert", lambda m: b"m1-cert")
        monkeypatch.setattr(query, "verify_signature", lambda *a, **k: True)

        inserted = []
        monkeypatch.setattr(
            query, "insert_firmware_metadata",
            lambda oid, md, fw=b"": inserted.append(oid),
        )
        notified = []
        monkeypatch.setattr(
            query, "notify_customers",
            lambda md: notified.append(md["firmware_version"]),
        )

        query.run_query_pipeline()

        # Only m1 events should have been inserted + notified
        assert inserted == ["0x0001", "0x0002"]
        assert notified == ["1.0", "2.0"]


class TestQueryPipelineEdgeCases:
    """Round 10.8-C: edge cases not covered by TestRunQueryPipeline."""

    def _patch_device_ctx(self, monkeypatch):
        monkeypatch.setattr(query, "get_all_devices", lambda: [
            {"manufacturer_id": "m1", "device_type": "esp32"},
        ])

    def test_db_error_during_process_does_not_crash_pipeline(self, monkeypatch):
        """If _process_event raises a non-ValueError exception (DB error, etc.),
        the pipeline continues and does not crash the background thread."""
        self._patch_device_ctx(monkeypatch)
        events = [
            {"object_id": "0x0001", "manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "1.0"},
            {"object_id": "0x0002", "manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "2.0"},
        ]
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: False)

        metadata_map = {
            "0x0001": {"manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "1.0",
                       "metadata_signature_algorithm": "ecdsa", "firmware_signature_algorithm": "ecdsa",
                       "metadata_signature": b"sig", "firmware_signature": b"fw",
                       "firmware_size": 10, "release_date": "20250101"},
            "0x0002": {"manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "2.0",
                       "metadata_signature_algorithm": "ecdsa", "firmware_signature_algorithm": "ecdsa",
                       "metadata_signature": b"sig", "firmware_signature": b"fw",
                       "firmware_size": 10, "release_date": "20250101"},
        }
        monkeypatch.setattr(query, "query_object_by_id", lambda oid: metadata_map[oid])
        monkeypatch.setattr(query, "get_manufacturer_cert", lambda m: b"cert")
        monkeypatch.setattr(query, "verify_signature", lambda *a, **k: True)

        inserted = []
        def fake_insert(oid, md, fw=b""):
            if oid == "0x0001":
                raise RuntimeError("DB constraint violation")
            inserted.append(oid)
        monkeypatch.setattr(query, "insert_firmware_metadata", fake_insert)
        notified = []
        monkeypatch.setattr(query, "notify_customers", lambda md: notified.append(md["firmware_version"]))

        # Must not raise — event 0x0001's exception is caught per-event
        query.run_query_pipeline()
        # 0x0002 still processed even though 0x0001 failed
        assert "0x0002" in inserted
        assert "2.0" in notified

    def test_empty_devices_still_queries_events(self, monkeypatch):
        """When there are no registered devices, the pipeline still calls
        query_events() but inserts nothing (no device entries to iterate)."""
        monkeypatch.setattr(query, "get_all_devices", lambda: [])
        monkeypatch.setattr(query, "query_events", lambda: [])
        inserted = []
        monkeypatch.setattr(query, "insert_firmware_metadata", lambda *a, **k: inserted.append(1))
        notified = []
        monkeypatch.setattr(query, "notify_customers", lambda md: notified.append(1))

        query.run_query_pipeline()
        assert inserted == []
        assert notified == []

    def test_object_id_deduplication_within_batch(self, monkeypatch):
        """The same object_id appearing in two device entries must only be
        processed once (via processed_object_ids set)."""
        monkeypatch.setattr(query, "get_all_devices", lambda: [
            {"manufacturer_id": "m1", "device_type": "esp32"},
            {"manufacturer_id": "m1", "device_type": "esp32"},  # duplicate entry
        ])
        events = [{"object_id": "0x0001", "manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "1.0"}]
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: False)
        called = []
        monkeypatch.setattr(query, "query_object_by_id", lambda oid: called.append(oid) or {
            "manufacturer_id": "m1", "device_type": "esp32",
            "firmware_version": "1.0", "firmware_size": 1,
            "release_date": "20240101",
        })
        monkeypatch.setattr(query, "get_manufacturer_cert", lambda m: b"cert")
        monkeypatch.setattr(query, "verify_signature", lambda *a, **k: True)
        monkeypatch.setattr(query, "insert_firmware_metadata", lambda *a, **k: True)
        monkeypatch.setattr(query, "notify_customers", lambda md: None)

        query.run_query_pipeline()
        # query_object_by_id called exactly once (dedup)
        assert called.count("0x0001") == 1

    def test_existing_firmware_notification_failure_is_caught(self, monkeypatch):
        """When notify_customers_by_version raises (e.g. DB error), the pipeline
        catches it and continues processing remaining events without crashing."""
        self._patch_device_ctx(monkeypatch)
        events = [
            {"object_id": "0x0001", "manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "1.0"},
            {"object_id": "0x0002", "manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "2.0"},
        ]
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: True)
        notif_calls = []
        def fake_notify(mfr, dev, ver):
            notif_calls.append((mfr, dev, ver))
            if ver == "1.0":
                raise RuntimeError("DB write failed")
        monkeypatch.setattr(query, "notify_customers_by_version", fake_notify)
        monkeypatch.setattr(query, "insert_firmware_metadata", lambda *a, **k: False)

        # Must not raise
        query.run_query_pipeline()
        # Both versions were attempted (even though 1.0 failed)
        assert ("m1", "esp32", "1.0") in notif_calls
        assert ("m1", "esp32", "2.0") in notif_calls

    def test_event_with_missing_metadata_fields_still_processed(self, monkeypatch):
        """An event whose IOTA object has unexpected missing fields should not
        crash the pipeline (query_object_by_id returns {} on missing keys)."""
        self._patch_device_ctx(monkeypatch)
        events = [{"object_id": "0x0001", "manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "1.0"}]
        monkeypatch.setattr(query, "query_events", lambda: events)
        monkeypatch.setattr(query, "firmware_exists", lambda *a: False)
        # Return empty dict — _process_event sees empty metadata and skips
        monkeypatch.setattr(query, "query_object_by_id", lambda oid: {})
        inserted = []
        monkeypatch.setattr(query, "insert_firmware_metadata", lambda *a, **k: inserted.append(1))
        notified = []
        monkeypatch.setattr(query, "notify_customers", lambda md: notified.append(1))

        query.run_query_pipeline()
        assert inserted == []
        assert notified == []
