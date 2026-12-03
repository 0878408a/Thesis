"""
tests_worker.py — IOTA Worker unit tests

Covers the process_iota_submissions management command:
  - empty queue (no pending job)
  - advisory lock mutual exclusion (concurrent worker safety)
  - duplicate worker cannot process the same record twice
  - IOTA subprocess timeout (subprocess.TimeoutExpired)
  - IOTA bad output (no OBJECT_ID: in stdout)
  - IOTA non-zero exit
  - DB update failure (row disappeared → RuntimeError)
  - retry exhausted (bounded retries in upload_to_blockchain)

These tests mock subprocess and DB operations; no real IOTA network calls.
"""

import json
import subprocess
import uuid
from unittest.mock import patch, MagicMock, call

from django.test import TestCase
from rest_framework.test import APITestCase

from upload_firmware.models import SubmitBlockRecord, FirmwareMetadata, Manufacturer, Device
from upload_firmware.views import (
    SUBMISSION_PENDING_PREFIX,
    SUBMISSION_FAILED_PREFIX,
    SubmitBlockRecordHistorySerializer,
)


class WorkerTestBase(APITestCase):
    """Shared setup: create a manufacturer + device + firmware, then create
    a pending SubmitBlockRecord for the worker to consume."""

    def _create_firmware_row(self):
        """Create a FirmwareMetadata row directly (bypasses signature checks)."""
        manufacturer_id = uuid.UUID("123e4567-e89b-12d3-a456-426614174000")
        Manufacturer.objects.get_or_create(
            manufacturer_id=manufacturer_id,
            defaults={"manufacturer_name": "WorkerTest", "email": "worker@test.com"},
        )
        # Device FK on manufacturer — use the manufacturer row's PK
        manufacturer = Manufacturer.objects.get(manufacturer_id=manufacturer_id)
        Device.objects.get_or_create(
            device_type="worker-test-dev",
            manufacturer=manufacturer,
        )
        fm = FirmwareMetadata.objects.create(
            metadata_signature=b"\x00" * 64,
            metadata_signature_algorithm="ECDSA-SHA256",
            firmware_signature=b"\x00" * 64,
            firmware_signature_algorithm="ECDSA-SHA256",
            firmware_size=64,
            release_date=3854745600,
            manufacturer_id=str(manufacturer_id),
            device_type="worker-test-dev",
            firmware_version=f"worker_{uuid.uuid4().hex[:8]}",
            firmware_data=b"\x00" * 64,
        )
        # Cleanup: remove the pending SBR (FK CASCADE → also cleans SBR row) and the FM row
        self.addCleanup(
            lambda: SubmitBlockRecord.objects.filter(
                object_id__startswith=f"{SUBMISSION_PENDING_PREFIX}{fm.id}"
            ).delete()
        )
        self.addCleanup(
            lambda: FirmwareMetadata.objects.filter(
                manufacturer_id=str(manufacturer_id),
                firmware_version=fm.firmware_version,
            ).delete()
        )
        return fm

    def _create_pending_record(self, metadata_id: int) -> str:
        """Create a pending SubmitBlockRecord and return its object_id (the pending sentinel)."""
        pending_id = f"{SUBMISSION_PENDING_PREFIX}{metadata_id}"
        fm = FirmwareMetadata.objects.get(pk=metadata_id)
        SubmitBlockRecord.objects.create(
            object_id=pending_id,
            metadata_id=fm,
            submit_block_result=json.dumps({"status": "accepted"}),
        )
        return pending_id

    def _get_command(self):
        from upload_firmware.management.commands.process_iota_submissions import Command
        return Command()


class TestWorkerEmptyQueue(WorkerTestBase):
    """When there are no pending records, process_pending() does nothing."""

    def setUp(self):
        super().setUp()
        # Clean up any pending SBR rows left over from other test classes
        # running against the shared DB (manage.py test + MIRROR="default").
        SubmitBlockRecord.objects.filter(
            object_id__startswith=SUBMISSION_PENDING_PREFIX,
        ).delete()

    def test_no_pending_records(self):
        cmd = self._get_command()
        # Count only pending records — other test classes may have left
        # success/failed rows in the shared test DB.
        pending_count = SubmitBlockRecord.objects.filter(
            object_id__startswith=SUBMISSION_PENDING_PREFIX
        ).count()
        self.assertEqual(pending_count, 0)
        # process_pending on an empty queue should complete without error.
        cmd.process_pending()
        # Still no pending records after the call.
        self.assertEqual(
            SubmitBlockRecord.objects.filter(
                object_id__startswith=SUBMISSION_PENDING_PREFIX
            ).count(),
            0,
        )


class TestWorkerSuccess(WorkerTestBase):
    """pending → success: IOTA call succeeds, real object_id written back."""

    def test_pending_to_success(self):
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        real_object_id = "0x" + "b" * 64
        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            return_value=(real_object_id, f"OBJECT_ID:{real_object_id}"),
        ):
            cmd._process_submission(pending_id)

        # Row should now be updated to the real object_id.
        completed = SubmitBlockRecord.objects.get(pk=real_object_id)
        self.assertEqual(completed.metadata_id_id, fm.pk)
        # History serializer should report success and expose the real object_id.
        data = SubmitBlockRecordHistorySerializer(completed).data
        self.assertEqual(data["status"], "success")
        self.assertEqual(data["object_id"], real_object_id)
        self.assertNotIn(SUBMISSION_PENDING_PREFIX, data["object_id"])


class TestWorkerFailed(WorkerTestBase):
    """pending → failed: IOTA call raises, failed sentinel written back."""

    def test_pending_to_failed_on_exception(self):
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            side_effect=RuntimeError("simulated IOTA error"),
        ):
            cmd._process_submission(pending_id)

        failed_id = f"{SUBMISSION_FAILED_PREFIX}{fm.pk}"
        failed_record = SubmitBlockRecord.objects.get(pk=failed_id)
        data = SubmitBlockRecordHistorySerializer(failed_record).data
        self.assertEqual(data["status"], "failed")
        # object_id should be blanked out for failed records in the serializer.
        self.assertEqual(data["object_id"], "")
        self.assertNotIn(SUBMISSION_FAILED_PREFIX, data["object_id"])

    def test_failed_sentinel_not_exposed_as_object_id(self):
        """History must not leak the 'failed:' sentinel as an object_id."""
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            side_effect=RuntimeError("x"),
        ):
            cmd._process_submission(pending_id)

        failed_id = f"{SUBMISSION_FAILED_PREFIX}{fm.pk}"
        record = SubmitBlockRecord.objects.get(pk=failed_id)
        data = SubmitBlockRecordHistorySerializer(record).data
        # The raw sentinel prefix must not appear in the serialized object_id.
        self.assertNotIn("failed:", data["object_id"])
        self.assertNotIn("pending:", data["object_id"])


class TestWorkerConcurrentSafety(WorkerTestBase):
    """Advisory lock prevents two workers from processing the same record."""

    def test_second_worker_blocked_by_lock(self):
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        real_object_id = "0x" + "c" * 64

        # Simulate the advisory lock being held by another worker.
        # GET_LOCK returns 0 when the lock is already held → worker returns early.
        with patch(
            "upload_firmware.management.commands.process_iota_submissions.connection"
        ) as mock_conn:
            mock_conn.cursor.return_value.__enter__.return_value.execute.return_value = 0
            # Simulate: lock NOT acquired (GET_LOCK returns 0)
            cursor_mock = MagicMock()
            cursor_mock.execute = MagicMock()
            cursor_mock.fetchone = MagicMock(return_value=[0])  # 0 = lock not acquired
            mock_conn.cursor.return_value.__enter__.return_value = cursor_mock
            mock_conn.cursor.return_value.__exit__ = MagicMock(return_value=False)

            with patch(
                "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
                return_value=(real_object_id, "OBJECT_ID:x"),
            ) as mock_upload:
                cmd._process_submission(pending_id)
                # upload_to_blockchain must NOT have been called because the lock was not acquired.
                mock_upload.assert_not_called()

    def test_duplicate_worker_cannot_double_process(self):
        """
        If a record is already consumed (no longer in 'accepted' state),
        a second worker pass must not re-process it.
        """
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        real_object_id = "0x" + "d" * 64

        # First pass: success → object_id becomes real_object_id, state is no longer 'accepted'.
        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            return_value=(real_object_id, f"OBJECT_ID:{real_object_id}"),
        ):
            cmd._process_submission(pending_id)

        # After success, the row pk is now real_object_id, not pending_id.
        # A second call with the old pending_id should find no row in 'accepted' state.
        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            return_value=(real_object_id, "OBJECT_ID:x"),
        ) as mock_upload:
            # The row with pk=pending_id no longer exists (it was renamed to real_object_id).
            # _process_submission will find record=None and return early.
            cmd._process_submission(pending_id)
            mock_upload.assert_not_called()


class TestWorkerIOTATimeout(WorkerTestBase):
    """IOTA subprocess timeout → exception → failed sentinel."""

    def test_iota_subprocess_timeout(self):
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        # upload_to_blockchain internally raises RuntimeError on timeout exhaustion.
        # Simulate: first call times out, second also times out, third also.
        # We patch at the upload_to_blockchain level to return the expected failure.
        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            side_effect=RuntimeError(
                f"IOTA submission failed (attempts=3). "
                f"DB record preserved for manual retry. "
                f"Last error: IOTA subprocess timed out after 120s"
            ),
        ):
            cmd._process_submission(pending_id)

        failed_id = f"{SUBMISSION_FAILED_PREFIX}{fm.pk}"
        record = SubmitBlockRecord.objects.get(pk=failed_id)
        data = SubmitBlockRecordHistorySerializer(record).data
        self.assertEqual(data["status"], "failed")
        # The error message should mention the timeout.
        parsed = json.loads(record.submit_block_result)
        self.assertIn("timed out", parsed.get("message", ""))


class TestWorkerIOTABadOutput(WorkerTestBase):
    """IOTA subprocess returns exit 0 but stdout lacks 'OBJECT_ID:' → exception."""

    def test_iota_bad_output_no_object_id(self):
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            side_effect=RuntimeError(
                "IOTA submission failed (attempts=3). "
                "Last error: 找不到 objectId，stdout: some garbage output"
            ),
        ):
            cmd._process_submission(pending_id)

        failed_id = f"{SUBMISSION_FAILED_PREFIX}{fm.pk}"
        record = SubmitBlockRecord.objects.get(pk=failed_id)
        data = SubmitBlockRecordHistorySerializer(record).data
        self.assertEqual(data["status"], "failed")
        parsed = json.loads(record.submit_block_result)
        self.assertIn("objectId", parsed.get("message", ""))


class TestWorkerIOTANonZeroExit(WorkerTestBase):
    """IOTA subprocess exits non-zero → exception → failed sentinel."""

    def test_iota_non_zero_exit(self):
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            side_effect=RuntimeError(
                "IOTA submission failed (attempts=3). "
                "Last error: 上鏈失敗: npx: command not found"
            ),
        ):
            cmd._process_submission(pending_id)

        failed_id = f"{SUBMISSION_FAILED_PREFIX}{fm.pk}"
        record = SubmitBlockRecord.objects.get(pk=failed_id)
        data = SubmitBlockRecordHistorySerializer(record).data
        self.assertEqual(data["status"], "failed")


class TestWorkerDBUpdateFailure(WorkerTestBase):
    """If the pending row disappears between IOTA success and DB update → RuntimeError."""

    def test_db_update_row_disappeared(self):
        """
        If update() returns 0 the worker raises RuntimeError inside the
        try-block, which the outer except-block catches and converts to the
        failed-sentinel path. Assert that the failed sentinel is written
        rather than expecting the exception to propagate.
        """
        fm = self._create_firmware_row()
        pending_id = self._create_pending_record(fm.pk)
        cmd = self._get_command()

        real_object_id = "0x" + "e" * 64

        with patch(
            "upload_firmware.management.commands.process_iota_submissions.upload_to_blockchain",
            return_value=(real_object_id, f"OBJECT_ID:{real_object_id}"),
        ):
            # Patch only the .filter().update() chain on SubmitBlockRecord.objects
            # to simulate the row disappearing between IOTA success and DB write.
            original_filter = SubmitBlockRecord.objects.filter
            update_calls = {"count": 0}

            def fake_filter(*args, **kwargs):
                qs = original_filter(*args, **kwargs)
                orig_update = qs.update
                def fake_update(*args, **kwargs):
                    update_calls["count"] += 1
                    if update_calls["count"] == 1:
                        return 0  # first update (the success path) → row disappeared
                    return orig_update(*args, **kwargs)
                qs.update = fake_update
                return qs

            with patch(
                "upload_firmware.management.commands.process_iota_submissions.SubmitBlockRecord.objects.filter",
                side_effect=fake_filter,
            ):
                cmd._process_submission(pending_id)

        # The outer except should have converted to the failed sentinel.
        failed_id = f"{SUBMISSION_FAILED_PREFIX}{fm.pk}"
        self.assertTrue(
            SubmitBlockRecord.objects.filter(pk=failed_id).exists(),
            "Expected failed sentinel record to exist after DB update failure",
        )


class TestWorkerRetryExhausted(WorkerTestBase):
    """
    Verify that upload_to_blockchain's bounded retry logic works correctly
    at the function level (mock subprocess to simulate 3 consecutive failures).
    """

    def test_retry_exhausted_raises_runtime_error(self):
        """
        Patch subprocess.run to always raise an exception 3 times,
        then verify that upload_to_blockchain raises RuntimeError after
        max_retries=3 attempts.
        """
        import upload_firmware.views as views_module
        import os

        fm = self._create_firmware_row()

        def fake_subprocess_run(*args, **kwargs):
            raise subprocess.TimeoutExpired(cmd="npx tsx", timeout=120)

        with patch("upload_firmware.views.subprocess.run", side_effect=fake_subprocess_run), \
             patch("upload_firmware.views.shutil.which", return_value="/usr/local/bin/npx"), \
             patch.dict(os.environ, {"IOTA_MAX_RETRIES": "3", "IOTA_SUBPROCESS_TIMEOUT": "120"}):
            with self.assertRaises(RuntimeError) as ctx:
                views_module.upload_to_blockchain(fm, retry_interval=0, max_retries=3)
            self.assertIn("attempts=3", str(ctx.exception))
            self.assertIn("timed out", str(ctx.exception))

    def test_retry_exhausted_with_bad_output(self):
        """
        subprocess.run returns exit code 0 but no OBJECT_ID in stdout →
        exception → retry → exhausted → RuntimeError.
        """
        import upload_firmware.views as views_module
        import os

        fm = self._create_firmware_row()

        bad_result = MagicMock()
        bad_result.returncode = 0
        bad_result.stdout = "some output without object id"
        bad_result.stderr = ""

        with patch("upload_firmware.views.subprocess.run", return_value=bad_result), \
             patch("upload_firmware.views.shutil.which", return_value="/usr/local/bin/npx"), \
             patch.dict(os.environ, {"IOTA_MAX_RETRIES": "3", "IOTA_SUBPROCESS_TIMEOUT": "120"}):
            with self.assertRaises(RuntimeError) as ctx:
                views_module.upload_to_blockchain(fm, retry_interval=0, max_retries=3)
            self.assertIn("attempts=3", str(ctx.exception))
            self.assertIn("objectId", str(ctx.exception))

    def test_retry_exhausted_non_zero_exit(self):
        """
        subprocess.run returns non-zero exit code → exception →
        retry → exhausted → RuntimeError.
        """
        import upload_firmware.views as views_module
        import os

        fm = self._create_firmware_row()

        fail_result = MagicMock()
        fail_result.returncode = 1
        fail_result.stdout = ""
        fail_result.stderr = "npx: tsx not found"

        with patch("upload_firmware.views.subprocess.run", return_value=fail_result), \
             patch("upload_firmware.views.shutil.which", return_value="/usr/local/bin/npx"), \
             patch.dict(os.environ, {"IOTA_MAX_RETRIES": "3", "IOTA_SUBPROCESS_TIMEOUT": "120"}):
            with self.assertRaises(RuntimeError) as ctx:
                views_module.upload_to_blockchain(fm, retry_interval=0, max_retries=3)
            self.assertIn("attempts=3", str(ctx.exception))
            self.assertIn("上鏈失敗", str(ctx.exception))

    def test_retry_succeeds_on_second_attempt(self):
        """
        First subprocess call fails (non-zero exit), second succeeds.
        upload_to_blockchain should return the object_id after 2 attempts.
        """
        import upload_firmware.views as views_module
        import os

        fm = self._create_firmware_row()
        real_object_id = "0x" + "f" * 64

        fail_result = MagicMock()
        fail_result.returncode = 1
        fail_result.stdout = ""
        fail_result.stderr = "transient error"

        success_result = MagicMock()
        success_result.returncode = 0
        success_result.stdout = f"OBJECT_ID:{real_object_id}"
        success_result.stderr = ""

        mock_run = MagicMock(side_effect=[fail_result, success_result])

        with patch("upload_firmware.views.subprocess.run", mock_run), \
             patch("upload_firmware.views.shutil.which", return_value="/usr/local/bin/npx"), \
             patch.dict(os.environ, {"IOTA_MAX_RETRIES": "3", "IOTA_SUBPROCESS_TIMEOUT": "120"}):
            result_object_id, result_stdout = views_module.upload_to_blockchain(
                fm, retry_interval=0, max_retries=3
            )
            self.assertEqual(result_object_id, real_object_id)
            # Should have been called exactly 2 times.
            self.assertEqual(mock_run.call_count, 2)
