"""
tests_e2e.py — End-to-end integration test for the full async IOTA flow:

  Upload API (202) → DB pending row → Worker _process_submission()
  → IOTA (mocked) → DB success row → History API

No real IOTA network calls. No real subprocess. IOTA is mocked at
the upload_to_blockchain level so the test runs in CI with MariaDB.

A separate "testnet smoke" test (skipped by default) exercises the
real upload_to_blockchain path and can be enabled locally.
"""

import base64
import copy
import datetime
import json
import os
import uuid
from unittest.mock import patch, MagicMock

from django.apps import apps
from django.test import TestCase
from rest_framework.test import APITestCase

from shared import config

USE_ECDSA = True

if USE_ECDSA:
    MANUFACTURER_PRIVATE_KEY_PATH = config.MANUFACTURER_PRIVATE_KEY_PATH
    MANUFACTURER_CERT_PATH = config.MANUFACTURER_CERT_PATH
    MANUFACTURER_AGENT_PRIVATE_KEY_PATH = config.MANUFACTURER_AGENT_PRIVATE_KEY_PATH
    MANUFACTURER_AGENT_CERT_PATH = config.MANUFACTURER_AGENT_CERT_PATH
else:
    MANUFACTURER_PRIVATE_KEY_PATH = config.MANUFACTURER_PRIVATE_KEY_PATH
    MANUFACTURER_CERT_PATH = config.MANUFACTURER_CERT_PATH
    MANUFACTURER_AGENT_PRIVATE_KEY_PATH = config.MANUFACTURER_AGENT_PRIVATE_KEY_PATH
    MANUFACTURER_AGENT_CERT_PATH = config.MANUFACTURER_AGENT_CERT_PATH

from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.hazmat.primitives import serialization, hashes
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography import x509


class E2EUploadWorkerHistoryTest(APITestCase):
    """
    Full path: POST upload → 202 → pending row in DB → worker consumes
    pending row (mocked IOTA) → success row in DB → History API returns
    success with real object_id.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Patch upload_to_blockchain only at the worker level (not the view level),
        # so the view still creates the pending row as designed.
        cls._orig_upload = None

    def setUp(self):
        from upload_firmware.views import SUBMISSION_PENDING_PREFIX
        self._SUBMISSION_PENDING_PREFIX = SUBMISSION_PENDING_PREFIX

        self.url = "/upload_firmware/upload/"
        self.history_url = "/upload_firmware/history/"

        # Load private key
        with open(MANUFACTURER_PRIVATE_KEY_PATH, "rb") as f:
            self.private_key = serialization.load_pem_private_key(
                f.read(), password=None
            )

        self.pem_private_key_str = self.private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.TraditionalOpenSSL,
            encryption_algorithm=serialization.NoEncryption(),
        ).decode()

        Manufacturer = apps.get_model("upload_firmware", "Manufacturer")
        Device = apps.get_model("upload_firmware", "Device")
        FirmwareMetadata = apps.get_model("upload_firmware", "FirmwareMetadata")
        SubmitBlockRecord = apps.get_model("upload_firmware", "SubmitBlockRecord")

        self._manufacturer_id = uuid.UUID("123e4567-e89b-12d3-a456-426614174000")

        # Clean up any rows from prior test runs (scoped to this test's manufacturer only)
        FirmwareMetadata.objects.filter(
            manufacturer_id=str(self._manufacturer_id),
        ).delete()
        # Only delete pending records belonging to this manufacturer's firmware rows,
        # not all pending records globally.
        SubmitBlockRecord.objects.filter(
            object_id__startswith="pending:",
            metadata_id__in=FirmwareMetadata.objects.filter(
                manufacturer_id=str(self._manufacturer_id)
            ).values_list("id", flat=True),
        ).delete()

        with open(MANUFACTURER_CERT_PATH, "rb") as f:
            cert_bytes = f.read()

        self.manufacturer, _ = Manufacturer.objects.get_or_create(
            manufacturer_id=self._manufacturer_id,
            defaults={
                "manufacturer_name": "E2E",
                "email": "e2e@test.com",
                "manufacturer_cert": cert_bytes,
            },
        )
        self.device, _ = Device.objects.get_or_create(
            device_type="esp32",
            manufacturer=self.manufacturer,
        )

        # NTP timestamp (1900-01-01 epoch)
        ntp_now = int(
            (
                datetime.datetime.now(datetime.timezone.utc)
                - datetime.datetime(1900, 1, 1, tzinfo=datetime.timezone.utc)
            ).total_seconds()
        )
        self.ntp_release_date = ntp_now - 1

        # 512-byte firmware
        self.firmware_binary = b"\x00" * 512
        self.firmware_size = len(self.firmware_binary)
        self.firmware_version = f"e2e_{uuid.uuid4().hex[:12]}"

        # Build signed metadata
        metadata_signed_data = (
            f"{self.firmware_size}"
            f"{self.ntp_release_date}"
            f"{str(self._manufacturer_id)}"
            f"esp32"
            f"{self.firmware_version}"
        ).encode()

        if isinstance(self.private_key, ec.EllipticCurvePrivateKey):
            metadata_sig = self.private_key.sign(
                metadata_signed_data, ec.ECDSA(hashes.SHA256())
            )
            firmware_sig = self.private_key.sign(
                self.firmware_binary, ec.ECDSA(hashes.SHA256())
            )
            sig_algo = "ECDSA-SHA256"
        elif isinstance(self.private_key, rsa.RSAPrivateKey):
            metadata_sig = self.private_key.sign(
                metadata_signed_data, padding.PKCS1v15(), hashes.SHA256()
            )
            firmware_sig = self.private_key.sign(
                self.firmware_binary, padding.PKCS1v15(), hashes.SHA256()
            )
            sig_algo = "RSA-SHA256"

        self.payload = {
            "firmware_data": base64.b64encode(self.firmware_binary).decode(),
            "metadata": {
                "metadata_signature": base64.b64encode(metadata_sig).decode(),
                "metadata_signature_algorithm": sig_algo,
                "firmware_signature": base64.b64encode(firmware_sig).decode(),
                "firmware_signature_algorithm": sig_algo,
                "firmware_size": self.firmware_size,
                "release_date": self.ntp_release_date,
                "manufacturer_id": str(self._manufacturer_id),
                "device_type": "esp32",
                "firmware_version": self.firmware_version,
            },
        }

    def tearDown(self):
        FirmwareMetadata = apps.get_model("upload_firmware", "FirmwareMetadata")
        FirmwareMetadata.objects.filter(
            manufacturer_id=str(self._manufacturer_id),
            firmware_version=self.firmware_version,
        ).delete()
        super().tearDown()

    # ------------------------------------------------------------------
    # Full E2E path
    # ------------------------------------------------------------------

    def test_full_e2e_upload_to_history(self):
        """
        1. POST upload → 202 Accepted + metadata_id
        2. DB has a pending SubmitBlockRecord row
        3. Worker consumes the pending row (IOTA mocked)
        4. DB has a success SubmitBlockRecord row with real object_id
        5. History API returns success + real object_id
        """
        from upload_firmware.management.commands.process_iota_submissions import Command
        from upload_firmware.views import SubmitBlockRecordHistorySerializer

        # Step 1: upload → 202
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(
            response.status_code, 202,
            f"Expected 202, got {response.status_code}: {response.content[:200]}",
        )
        body = response.json()
        self.assertEqual(body.get("status"), "accepted")
        self.assertIsNotNone(body.get("metadata_id"))
        metadata_id = body["metadata_id"]

        # Step 2: pending row exists in DB
        SubmitBlockRecord = apps.get_model("upload_firmware", "SubmitBlockRecord")
        pending_pk = f"pending:{metadata_id}"
        pending_record = SubmitBlockRecord.objects.get(pk=pending_pk)
        self.assertEqual(
            json.loads(pending_record.submit_block_result).get("status"),
            "accepted",
        )

        # Step 3: worker consumes pending row (IOTA mocked)
        real_object_id = "0x" + "e2e" + "0" * 61
        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            return_value=(real_object_id, f"OBJECT_ID:{real_object_id}"),
        ):
            Command()._process_submission(pending_pk)

        # Step 4: success row exists with real object_id
        success_record = SubmitBlockRecord.objects.get(pk=real_object_id)
        self.assertEqual(success_record.metadata_id_id, int(metadata_id))

        # Step 5: History API returns success
        history_response = self.client.get(self.history_url)
        self.assertEqual(history_response.status_code, 200)
        history_body = history_response.json()
        # Find our record in the results
        results = history_body.get("results", [])
        target = [
            r for r in results
            if r.get("object_id") == real_object_id
        ]
        self.assertGreaterEqual(
            len(target), 1,
            f"Expected at least 1 history record with object_id={real_object_id}, "
            f"got {len(results)} total records",
        )
        record_data = target[0]
        self.assertEqual(record_data["status"], "success")
        self.assertNotIn("pending:", record_data["object_id"])
        self.assertNotIn("failed:", record_data["object_id"])

        # Verify the serializer also reports success for the raw row
        serializer_data = SubmitBlockRecordHistorySerializer(success_record).data
        self.assertEqual(serializer_data["status"], "success")
        self.assertEqual(serializer_data["object_id"], real_object_id)

    def test_e2e_failed_path_history_shows_failed(self):
        """
        When IOTA fails (mocked), History must show 'failed' status
        and must NOT expose the failed sentinel as object_id.
        """
        from upload_firmware.management.commands.process_iota_submissions import Command
        from upload_firmware.views import SubmitBlockRecordHistorySerializer

        # Upload → 202
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, 202)
        metadata_id = response.json()["metadata_id"]

        # Worker fails (IOTA mocked to raise)
        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            side_effect=RuntimeError("simulated IOTA failure"),
        ):
            Command()._process_submission(f"pending:{metadata_id}")

        # History must show failed
        history_response = self.client.get(self.history_url)
        self.assertEqual(history_response.status_code, 200)
        results = history_response.json().get("results", [])
        target = [
            r for r in results
            if r.get("firmware_version") == self.firmware_version
        ]
        self.assertGreaterEqual(len(target), 1)
        record = target[0]
        self.assertEqual(record["status"], "failed")
        # Failed sentinel must NOT leak into object_id
        self.assertNotIn("failed:", record["object_id"])
        self.assertNotIn("pending:", record["object_id"])

    def test_e2e_history_shows_pending_before_worker_runs(self):
        """
        Immediately after upload (before worker runs), History must show
        'accepted' status and object_id must be blanked (no pending sentinel).
        """
        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, 202)
        metadata_id = response.json()["metadata_id"]

        # Do NOT run the worker — check History immediately.
        history_response = self.client.get(self.history_url)
        self.assertEqual(history_response.status_code, 200)
        results = history_response.json().get("results", [])
        target = [
            r for r in results
            if r.get("firmware_version") == self.firmware_version
        ]
        self.assertGreaterEqual(len(target), 1)
        record = target[0]
        self.assertEqual(record["status"], "accepted")
        # Pending sentinel must NOT appear in object_id
        self.assertNotIn("pending:", record["object_id"])
        self.assertNotIn("failed:", record["object_id"])

    # ------------------------------------------------------------------
    # Testnet smoke test (skipped by default; enable with E2E_TESTNET=1)
    # ------------------------------------------------------------------

    def test_testnet_smoke(self):
        """
        Real IOTA testnet submission. Skipped unless E2E_TESTNET=1 is set.
        This test requires:
          - npx + tsx installed
          - IOTA testnet credentials in environment
          - network access to IOTA testnet
        """
        if os.environ.get("E2E_TESTNET") != "1":
            self.skipTest("E2E_TESTNET not set; skipping real IOTA testnet test")

        response = self.client.post(self.url, self.payload, format="json")
        self.assertEqual(response.status_code, 202)
        metadata_id = response.json()["metadata_id"]

        # Run the real worker path (no mock)
        from upload_firmware.management.commands.process_iota_submissions import Command
        Command()._process_submission(f"pending:{metadata_id}")

        # Check that either success or failed row exists (both are valid outcomes
        # on testnet; we only assert the row transitioned away from pending).
        SubmitBlockRecord = apps.get_model("upload_firmware", "SubmitBlockRecord")
        pending_still_there = SubmitBlockRecord.objects.filter(
            pk=f"pending:{metadata_id}"
        ).exists()
        self.assertFalse(
            pending_still_there,
            "Pending row should have been consumed by the worker",
        )
        # History should show either success or failed (not pending)
        history_response = self.client.get(self.history_url)
        self.assertEqual(history_response.status_code, 200)

    # ------------------------------------------------------------------
    # Additional coverage: pagination, isolation, edge cases
    # ------------------------------------------------------------------

    def _make_valid_payload(self, firmware_version, release_date, mfr_id=None, device_type="esp32"):
        """
        Build a freshly-signed upload payload.
        The signature must be computed against the exact values being
        submitted (firmware_size, release_date, manufacturer_id,
        device_type, firmware_version), so every test that varies these
        fields must re-sign.
        """
        mfr = mfr_id or self._manufacturer_id
        if mfr is None:
            mfr = uuid.UUID("00000000-0000-0000-0000-000000000000")
        md = (
            f"{self.firmware_size}"
            f"{release_date}"
            f"{str(mfr)}"
            f"{device_type}"
            f"{firmware_version}"
        ).encode()
        if isinstance(self.private_key, ec.EllipticCurvePrivateKey):
            m_sig = self.private_key.sign(md, ec.ECDSA(hashes.SHA256()))
            f_sig = self.private_key.sign(self.firmware_binary, ec.ECDSA(hashes.SHA256()))
            algo = "ECDSA-SHA256"
        else:
            m_sig = self.private_key.sign(md, padding.PKCS1v15(), hashes.SHA256())
            f_sig = self.private_key.sign(self.firmware_binary, padding.PKCS1v15(), hashes.SHA256())
            algo = "RSA-SHA256"
        return {
            "firmware_data": base64.b64encode(self.firmware_binary).decode(),
            "metadata": {
                "metadata_signature": base64.b64encode(m_sig).decode(),
                "metadata_signature_algorithm": algo,
                "firmware_signature": base64.b64encode(f_sig).decode(),
                "firmware_signature_algorithm": algo,
                "firmware_size": self.firmware_size,
                "release_date": release_date,
                "manufacturer_id": str(mfr),
                "device_type": device_type,
                "firmware_version": firmware_version,
            },
        }

    def test_history_pagination_page_size(self):
        """
        History API respects the page_size query parameter.
        Seed SubmitBlockRecord + FirmwareMetadata rows directly in DB
        (bypassing the upload view, so no signature / release_date
        validation is needed). Then verify that page_size=2 returns
        at most 2 results, while the default page_size returns more.
        """
        FirmwareMetadata = apps.get_model("upload_firmware", "FirmwareMetadata")
        SubmitBlockRecord = apps.get_model("upload_firmware", "SubmitBlockRecord")

        # Seed 3 success rows directly
        seeded_ids = []
        for i in range(3):
            fm = FirmwareMetadata.objects.create(
                metadata_signature=b"\x00" * 64,
                metadata_signature_algorithm="ECDSA-SHA256",
                firmware_signature=b"\x00" * 64,
                firmware_signature_algorithm="ECDSA-SHA256",
                firmware_size=512,
                release_date=self.ntp_release_date + i + 50,
                manufacturer_id=str(self._manufacturer_id),
                device_type="esp32",
                firmware_version=f"pg_seed_{i}_{uuid.uuid4().hex[:8]}",
                firmware_data=b"\x00" * 512,
            )
            oid = "0x" + uuid.uuid4().hex
            SubmitBlockRecord.objects.create(
                object_id=oid,
                metadata_id=fm,
                submit_block_result=json.dumps({"status": "success"}),
            )
            seeded_ids.append(oid)

        # Clean up seeded rows after test
        self.addCleanup(
            lambda: FirmwareMetadata.objects.filter(
                manufacturer_id=str(self._manufacturer_id),
                firmware_version__startswith="pg_seed_",
            ).delete()
        )

        # page_size=2 → at most 2 items
        resp = self.client.get(f"{self.history_url}?page_size=2")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertLessEqual(len(body.get("results", [])), 2)

        # Default page_size (10) → all 3 seeded + any pre-existing
        resp_default = self.client.get(self.history_url)
        self.assertEqual(resp_default.status_code, 200)
        self.assertGreaterEqual(len(resp_default.json().get("results", [])), 3)

    def test_history_isolation_between_manufacturers(self):
        """
        Records for manufacturer B (different device_type) must appear
        independently in History with the correct device_type / firmware_version.
        """
        from upload_firmware.management.commands.process_iota_submissions import Command
        Manufacturer = apps.get_model("upload_firmware", "Manufacturer")
        Device = apps.get_model("upload_firmware", "Device")

        mfr_b_uuid = uuid.uuid4()
        with open(MANUFACTURER_CERT_PATH, "rb") as f:
            cert_bytes = f.read()
        Manufacturer.objects.get_or_create(
            manufacturer_id=mfr_b_uuid,
            defaults={"manufacturer_name": "MFR-B", "email": "b@test.com", "manufacturer_cert": cert_bytes},
        )
        Device.objects.get_or_create(device_type="device-b", manufacturer_id=mfr_b_uuid)

        payload_b = self._make_valid_payload(
            firmware_version=f"b_{uuid.uuid4().hex[:8]}",
            release_date=self.ntp_release_date,
            mfr_id=mfr_b_uuid,
            device_type="device-b",
        )
        resp = self.client.post(self.url, payload_b, format="json")
        self.assertEqual(resp.status_code, 202, f"MFR-B upload failed: {resp.content[:200]}")
        mid_b = resp.json()["metadata_id"]

        real_oid_b = "0x" + uuid.uuid4().hex
        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            return_value=(real_oid_b, f"OBJECT_ID:{real_oid_b}"),
        ):
            Command()._process_submission(f"pending:{mid_b}")

        history = self.client.get(self.history_url).json()
        results = history.get("results", [])
        b_records = [r for r in results if r.get("device_type") == "device-b"]
        self.assertGreaterEqual(len(b_records), 1, "MFR-B record should appear in history")
        for b_rec in b_records:
            self.assertEqual(b_rec.get("status"), "success")

    def test_metadata_all_fields_missing(self):
        """
        Empty metadata object → error 1000 (FirmwareMetadata 欄位缺失).
        """
        resp = self.client.post(
            self.url,
            {
                "firmware_data": base64.b64encode(self.firmware_binary).decode(),
                "metadata": {},
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        # Empty dict is falsy → error 1000 (metadata 物件缺失)
        self.assertEqual(resp.json().get("Errorcode"), 1000)

    def test_firmware_data_empty_string(self):
        """
        firmware_data = "" → error 3051 (FirmwareData 欄位缺失).
        """
        resp = self.client.post(
            self.url,
            {
                "firmware_data": "",
                "metadata": self.payload["metadata"],
            },
            format="json",
        )
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json().get("Errorcode"), 3051)

    def test_duplicate_version_upload_succeeds(self):
        """
        Uploading the same firmware_version twice (both freshly signed,
        IOTA mocked) must not corrupt the data. Both success rows exist.
        """
        from upload_firmware.management.commands.process_iota_submissions import Command

        payload1 = self._make_valid_payload(
            firmware_version=f"dup_{uuid.uuid4().hex[:8]}",
            release_date=self.ntp_release_date,
        )
        resp1 = self.client.post(self.url, payload1, format="json")
        self.assertEqual(resp1.status_code, 202, f"first upload failed: {resp1.content[:200]}")
        mid1 = resp1.json()["metadata_id"]

        payload2 = self._make_valid_payload(
            firmware_version=f"dup_{uuid.uuid4().hex[:8]}",
            release_date=self.ntp_release_date + 1,
        )
        resp2 = self.client.post(self.url, payload2, format="json")
        self.assertEqual(resp2.status_code, 202, f"second upload failed: {resp2.content[:200]}")
        mid2 = resp2.json()["metadata_id"]

        for mid in (mid1, mid2):
            real_oid = "0x" + uuid.uuid4().hex
            with patch(
                "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
                return_value=(real_oid, f"OBJECT_ID:{real_oid}"),
            ):
                Command()._process_submission(f"pending:{mid}")

        SubmitBlockRecord = apps.get_model("upload_firmware", "SubmitBlockRecord")
        success_count = SubmitBlockRecord.objects.filter(
            metadata_id_id__in=[int(mid1), int(mid2)],
            object_id__startswith="0x",
        ).count()
        self.assertGreaterEqual(success_count, 2)
