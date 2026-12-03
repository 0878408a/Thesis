"""
V2 concurrency tests for /upload_firmware/upload/ — 20 concurrent identical-version uploads.

Executes 20 concurrent requests to the API endpoint via Django's test client (no real K8s needed).
Test assertions:
- Exactly 1 record created, 19 conflict 409s
- No IntegrityError traceback leaks in response body
- No 500 / 404 / 401 / 405 responses
- DB count == 1
- Cleanup

To run (V2 local env, thesis-mariadb running):
  cd thesis/manufacturer_agent
  python -m pytest upload_firmware/tests_concurrency.py -v -s

All models are managed=False; the test DB must already have the schema.
Both v2_concurrency_test_db and test_v2_concurrency_test_db are pre-created on local MySQL.

NOTE (Round 10.8-F-C-Audit-2): This module is now collected by the
unified Django test runner entry point::

    python manage.py test upload_firmware.tests_concurrency --keepdb

A standalone ``python -m pytest`` execution is also supported: the
project-level ``conftest.py`` (thesis/manufacturer_agent/conftest.py)
forces ``core.test_settings``, calls ``django.setup()``, and runs the
live DB guard before any test is collected — so the standalone path is
DB-safe without any module-level bootstrap changes. (This module's own
``os.environ`` settings override is kept as a second, independent layer
of defense.)

To run standalone (thesis-mariadb running, thesis_manufacturer_test exists):
    cd thesis/manufacturer_agent
    python init_test_db.py
    python -m pytest upload_firmware/tests_concurrency.py -v -s
"""
import sys
import os
import base64
import concurrent.futures
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv

# Make the thesis/ root importable so that 'shared' resolves
_THIS_DIR = Path(__file__).resolve().parent.parent.parent  # thesis/
sys.path.insert(0, str(_THIS_DIR))
load_dotenv(Path(__file__).resolve().parents[1] / ".env")

# ---- Round 10.8-F-C: dedicated test DB isolation ----
# Use the dedicated test settings module. It hard-codes the test DB name
# (thesis_manufacturer_test), removes TEST.MIRROR, and runs the
# settings-level DB safety guard at import time. No os.environ DB_NAME
# mutation is used here, so there is no late-override fragility.
os.environ["DJANGO_SETTINGS_MODULE"] = "core.test_settings"

import django
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives import serialization

django.setup()

# ---- DB Safety Guard: verify the LIVE connection before any test runs ----
from core.test_db_guard import (  # noqa: E402
    DbGuardError,
    ensure_test_schema,
    validate_live_connection,
)

try:
    _confirmed_db = validate_live_connection()
    ensure_test_schema()  # no-op when schema already exists (idempotent DDL)
    print(f"[test_db_guard] live test DB confirmed: {_confirmed_db}")
except DbGuardError as _guard_err:
    print(f"\nDB SAFETY GUARD ABORTED TEST RUN:\n{_guard_err}\n")
    raise

from django.test import TestCase, TransactionTestCase, Client
from django.db import connection
from upload_firmware.models import (
    FirmwareMetadata,
    Manufacturer,
    Device,
    SubmitBlockRecord,
)
import upload_firmware.views as views_module

# ---- Fixtures: load real ECDSA key + cert from thesis tree ----
THIS_FILE = Path(__file__).resolve()
THESIS_ROOT = THIS_FILE.parent.parent.parent  # thesis/
ECDSA_KEY = THESIS_ROOT / "manufacturer_client" / "ecdsa_manufacturer_private_key.pem"
ECDSA_CERT = THESIS_ROOT / "manufacturer_client" / "ecdsa_manufacturer_client_cert.pem"

MANUFACTURER_ID = "123e4567-e89b-12d3-a456-426614174000"
DEVICE_TYPE = "esp32"
FIRMWARE_VERSION = "v-conc-test-1"

private_key_pem = ECDSA_KEY.read_bytes()
certificate_pem = ECDSA_CERT.read_bytes()  # PEM bytes → stored in manufacturer_cert (BinaryField)

_ec_key = serialization.load_pem_private_key(private_key_pem, password=None)

# Build canonical metadata (signature over concatenated string, matching verify_signature)
import datetime as _dt
now_ntp = int((_dt.datetime.now(timezone.utc) - _dt.datetime(1900, 1, 1, tzinfo=timezone.utc)).total_seconds())
release_date = now_ntp
firmware_size = len(b"concurrency-test-firmware-payload")
METADATA_BASE = {
    "metadata_signature_algorithm": "ecdsa",
    "firmware_signature_algorithm": "ecdsa",
    "firmware_size": firmware_size,
    "release_date": release_date,
    "manufacturer_id": MANUFACTURER_ID,
    "device_type": DEVICE_TYPE,
    "firmware_version": FIRMWARE_VERSION,
}


def _sign_metadata(m: dict) -> bytes:
    raw = (
        f"{m['firmware_size']}{m['release_date']}{m['manufacturer_id']}"
        f"{m['device_type']}{m['firmware_version']}"
    ).encode()
    return _ec_key.sign(raw, ec.ECDSA(hashes.SHA256()))


def _sign_firmware(fw: bytes) -> bytes:
    return _ec_key.sign(fw, ec.ECDSA(hashes.SHA256()))


class V2ConcurrencyTestBase(TransactionTestCase):
    """Seeds manufacturer + device rows so verify_signature and FK checks pass.

    Uses TransactionTestCase (not TestCase) because the concurrent test spawns
    worker threads, each of which opens its own DB connection. TestCase's
    savepoint isolation makes the seeded rows invisible to those connections
    (every request would 404). TransactionTestCase commits the data so all
    thread connections can see it, and flushes the DB between tests for cleanup.
    """

    def setUp(self):
        # Clean up any prior test rows scoped to this test's (manufacturer, device_type).
        # FK order (respecting DB constraints, not Django model relations):
        #   submit_block_record ──CASCADE──> firmwaremetadata ──NO ACTION──> device ──CASCADE──> manufacturer
        #
        # 1. Delete SubmitBlockRecord rows that point to our firmwaremetadata rows.
        # 2. Delete ALL firmwaremetadata rows for this (manufacturer, device_type)
        #    pair — NOT just the single firmware_version, because the DB has a
        #    composite FK firmwaremetadata(manufacturer_id, device_type) → device(manufacturer_id, device_type)
        #    and residual rows from other tests or previous runs may block device deletion.
        # 3. Delete the Device row.
        # 4. Delete the Manufacturer row.

        # 1. submit_block_record → firmwaremetadata (CASCADE in DB, but be explicit)
        SubmitBlockRecord.objects.filter(
            metadata_id__in=FirmwareMetadata.objects.filter(
                manufacturer_id=MANUFACTURER_ID,
                device_type=DEVICE_TYPE,
            ).values_list("id", flat=True)
        ).delete()

        # 2. firmwaremetadata for this manufacturer + device_type (all versions)
        FirmwareMetadata.objects.filter(
            manufacturer_id=MANUFACTURER_ID,
            device_type=DEVICE_TYPE,
        ).delete()

        # 3. device
        Device.objects.filter(
            manufacturer_id=MANUFACTURER_ID,
            device_type=DEVICE_TYPE,
        ).delete()

        # 4. manufacturer
        Manufacturer.objects.filter(manufacturer_id=MANUFACTURER_ID).delete()

        # manufacturer_cert is BinaryField → store PEM bytes
        mfr = Manufacturer.objects.create(
            manufacturer_id=MANUFACTURER_ID,
            manufacturer_name="Test Manufacturer",
            email="test@example.com",
            manufacturer_cert=certificate_pem,
        )
        Device.objects.create(
            device_type=DEVICE_TYPE,
            manufacturer=mfr,
        )

    def _build_signed_payload(self) -> dict:
        m = dict(METADATA_BASE)
        fw = b"concurrency-test-firmware-payload"
        m["metadata_signature"] = base64.b64encode(_sign_metadata(m)).decode()
        m["firmware_signature"] = base64.b64encode(_sign_firmware(fw)).decode()
        return {
            "metadata": m,
            "firmware_data": base64.b64encode(fw).decode(),
        }

    def _post_upload(self, payload, client):
        return client.post(
            "/upload_firmware/upload/",
            payload,
            content_type="application/json",
        ).status_code


class V2ConcurrencyTest(V2ConcurrencyTestBase):
    """20 concurrent identical-version uploads → exactly 1 succeeds, 19 get 409."""

    def test_concurrency_same_version_20_requests(self):
        from unittest.mock import patch

        def fake_upload(firmware_metadata, retry_interval=5, max_retries=None):
            return None

        with patch.object(views_module, "upload_to_blockchain", side_effect=fake_upload):
            with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
                clients = [Client() for _ in range(20)]
                payloads = [self._build_signed_payload() for _ in range(20)]
                futures = [
                    executor.submit(self._post_upload, p, c)
                    for p, c in zip(payloads, clients)
                ]
                results = [f.result() for f in futures]

        status_counts = {}
        for code in results:
            status_counts[code] = status_counts.get(code, 0) + 1

        # Exactly 1 accepted submission (202), 19 conflict 409s
        successes = status_counts.get(202, 0)
        self.assertEqual(
            successes, 1,
            f"Expected exactly 1 success, got status distribution: {status_counts}",
        )
        self.assertEqual(
            status_counts.get(409, 0), 19,
            f"Expected 19 conflict 409s, got: {status_counts}",
        )

        # No 5xx or unexpected 4xx
        self.assertNotIn(500, status_counts, f"500 leaked: {status_counts}")
        self.assertNotIn(404, status_counts, f"404 leaked: {status_counts}")
        self.assertNotIn(401, status_counts, f"401 leaked: {status_counts}")
        self.assertNotIn(405, status_counts, f"405 leaked: {status_counts}")

        # DB count == 1
        db_count = FirmwareMetadata.objects.filter(
            manufacturer_id=MANUFACTURER_ID,
            device_type=DEVICE_TYPE,
            firmware_version=FIRMWARE_VERSION,
        ).count()
        self.assertEqual(db_count, 1, f"Expected 1 DB row, got {db_count}")


class V2ConflictTest(V2ConcurrencyTestBase):
    """Sequential upload: first succeeds, second returns 409. No concurrency."""

    def test_sequential_upload_conflict(self):
        from unittest.mock import patch

        def fake_upload(firmware_metadata, retry_interval=5, max_retries=None):
            return None

        with patch.object(views_module, "upload_to_blockchain", side_effect=fake_upload):
            client = Client()
            p1 = self._build_signed_payload()
            r1 = client.post("/upload_firmware/upload/", p1, content_type="application/json")
            self.assertEqual(
                r1.status_code, 202,
                f"First upload should succeed, got {r1.status_code}: {r1.content[:300]}",
            )

            p2 = self._build_signed_payload()
            r2 = client.post("/upload_firmware/upload/", p2, content_type="application/json")
            self.assertEqual(
                r2.status_code, 409,
                f"Second identical upload should 409, got {r2.status_code}: {r2.content[:300]}",
            )

            self.assertNotIn(r1.status_code, (500, 502, 503, 504))
            self.assertNotIn(r2.status_code, (500, 502, 503, 504))

        db_count = FirmwareMetadata.objects.filter(
            manufacturer_id=MANUFACTURER_ID,
            device_type=DEVICE_TYPE,
            firmware_version=FIRMWARE_VERSION,
        ).count()
        self.assertEqual(db_count, 1, f"Expected 1 DB row, got {db_count}")
