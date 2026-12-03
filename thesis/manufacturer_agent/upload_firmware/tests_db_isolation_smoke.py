"""
tests_db_isolation_smoke.py — Round 10.8-F-C: minimal DB isolation smoke test.

Purpose
-------
This is NOT a functional test. It is the MINIMAL evidence required to
prove that `manage.py test` (with core/test_settings.py +
GuardedTestRunner) writes only to the dedicated test database
`thesis_manufacturer_test` and does not touch `mydatabase`.

Run (from thesis/manufacturer_agent/):
    python init_test_db.py   # one-time / idempotent schema init
    python manage.py test upload_firmware.tests_db_isolation_smoke --keepdb --verbosity=2

After the run, verify externally (outside the test process):
    - thesis_manufacturer_test row counts return to 0 (TestCase rollback)
    - mydatabase row counts / AUTO_INCREMENT unchanged (compare to
      pre-test baseline: mfr=1, device=1, fm=1, sbc=1, customer=0,
      fm_ai=5727)
"""

from django.apps import apps
from django.test import TestCase, TransactionTestCase


class DBIsolationSmokeTest(TestCase):
    """Write one manufacturer row and confirm it is visible in the same
    transaction (proves the test DB is writable and reachable via the
    Django ORM under core.test_settings + GuardedTestRunner).

    TestCase automatically rolls back the row after the test, so no
    cleanup code is needed. The row is NOT visible across test methods
    within the same TestCase — Django's atomically() in TestCase.run()
    isolates each test's writes from each other.
    """

    MFR_ID = "00000000-0000-0000-0000-000000000001"

    def test_smoke_write_visible_in_test_db(self):
        Manufacturer = apps.get_model("upload_firmware", "Manufacturer")

        mfr = Manufacturer.objects.create(
            manufacturer_id=self.MFR_ID,
            manufacturer_name="SmokeTest",
            email="smoke@test.example",
            manufacturer_cert=b"smoke-cert-pem-placeholder",
        )

        # Row must be visible within this same transaction.
        self.assertEqual(
            Manufacturer.objects.filter(pk=self.MFR_ID).count(),
            1,
            "smoke row not visible — DB connection may not be the test DB",
        )
        # The guard already confirmed thesis_manufacturer_test is the
        # active DB; this assertion additionally proves the write
        # actually happened (not a no-op).


class DBIsolationRollbackCheck(TransactionTestCase):
    """TransactionTestCase flushes all tables after each test (no
    atomically rollback). This class confirms the DB is clean AFTER
    the smoke test runs — i.e., no residue leaked into the test DB
    from DBIsolationSmokeTest.

    NOTE: TransactionTestCase does NOT use atomically(), so it sees
    the committed state of the DB. Because TestCase rolls back its own
    writes, this class should see zero rows for the smoke MFR_ID.
    """

    MFR_ID = "00000000-0000-0000-0000-000000000001"

    def test_smoke_no_residue_after_rollback(self):
        Manufacturer = apps.get_model("upload_firmware", "Manufacturer")
        count = Manufacturer.objects.filter(pk=self.MFR_ID).count()
        self.assertEqual(
            count,
            0,
            f"smoke row {self.MFR_ID} leaked past TestCase rollback — "
            "test DB is not isolated correctly",
        )
