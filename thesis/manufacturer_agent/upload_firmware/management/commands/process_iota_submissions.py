import json
import os
import signal
import time

from django.core.management.base import BaseCommand
from django.db import connection

from upload_firmware.models import SubmitBlockRecord
from upload_firmware.views import (
    SUBMISSION_FAILED_PREFIX,
    SUBMISSION_PENDING_PREFIX,
    upload_to_blockchain,
)


class Command(BaseCommand):
    help = "Submit accepted firmware metadata to IOTA in the background."

    def handle(self, *args, **options):
        self.stopping = False
        signal.signal(signal.SIGTERM, self._request_stop)
        signal.signal(signal.SIGINT, self._request_stop)
        poll_interval = max(1, int(os.environ.get("IOTA_WORKER_POLL_SECONDS", "2")))
        self.stdout.write("IOTA submission worker started")

        while not self.stopping:
            self.process_pending()
            time.sleep(poll_interval)

    def _request_stop(self, signum, frame):
        self.stopping = True

    def process_pending(self):
        pending_ids = SubmitBlockRecord.objects.filter(
            object_id__startswith=SUBMISSION_PENDING_PREFIX,
        ).order_by("metadata_id_id").values_list("object_id", flat=True)[:20]

        for pending_id in pending_ids:
            self._process_submission(pending_id)

    def _process_submission(self, pending_id):
        metadata_id = pending_id.removeprefix(SUBMISSION_PENDING_PREFIX)
        lock_name = f"manufacturer-iota-{metadata_id}"

        with connection.cursor() as cursor:
            cursor.execute("SELECT GET_LOCK(%s, 0)", [lock_name])
            acquired = cursor.fetchone()[0] == 1
        if not acquired:
            return

        try:
            record = (
                SubmitBlockRecord.objects
                .select_related("metadata_id")
                .filter(pk=pending_id)
                .first()
            )
            if record is None or self._state(record) != "accepted":
                return

            started_at = time.monotonic()
            try:
                object_id, result = upload_to_blockchain(record.metadata_id)
                updated = SubmitBlockRecord.objects.filter(pk=pending_id).update(
                    object_id=object_id,
                    submit_block_result=result,
                )
                if updated != 1:
                    raise RuntimeError("Pending IOTA submission row disappeared")
                self.stdout.write(
                    f"IOTA submission succeeded: metadata_id={metadata_id}, "
                    f"duration_seconds={time.monotonic() - started_at:.3f}, object_id={object_id}"
                )
            except Exception as exc:
                SubmitBlockRecord.objects.filter(pk=pending_id).update(
                    object_id=f"{SUBMISSION_FAILED_PREFIX}{metadata_id}",
                    submit_block_result=json.dumps({
                        "status": "failed",
                        "message": str(exc)[:1000],
                    })
                )
                self.stderr.write(
                    f"IOTA submission failed: metadata_id={metadata_id}, "
                    f"duration_seconds={time.monotonic() - started_at:.3f}, error={exc}"
                )
        finally:
            with connection.cursor() as cursor:
                cursor.execute("SELECT RELEASE_LOCK(%s)", [lock_name])

    @staticmethod
    def _state(record):
        try:
            return json.loads(record.submit_block_result).get("status", "accepted")
        except (TypeError, ValueError):
            return "accepted"