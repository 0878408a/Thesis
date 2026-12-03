"""
core/test_runner.py — Round 10.8-F-C: GuardedTestRunner.

Custom Django test runner used by `manage.py test` (via
core/test_settings.py TEST_RUNNER). Responsibilities:

  1. Let Django create (or reuse with --keepdb) the dedicated test DB
     `thesis_manufacturer_test` and run managed-app migrations.
  2. Apply test_schema.sql DDL (managed=False domain tables) AFTER DB
     creation — DDL is guarded: only executed when the live connection
     has been verified to be the dedicated test DB.
  3. Re-verify the live connection (SELECT DATABASE()) and abort if the
     actual database is not `thesis_manufacturer_test`.

No writes ever target `mydatabase` or `v2_concurrency_test_db` through
this runner.
"""

from django.test.runner import DiscoverRunner

from .test_db_guard import (
    DbGuardError,
    ensure_test_schema,
    validate_live_connection,
)


class GuardedTestRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        # Step 0: settings-level MIRROR check BEFORE super().setup_databases().
        # Django's clone_test_databases() fills TEST[MIRROR]=None as a
        # default, so the check must run on the pre-clone settings state.
        # A value of None (unset) is allowed; a non-None value is not.
        from django.conf import settings as django_settings
        test_cfg = (django_settings.DATABASES.get("default") or {}).get("TEST") or {}
        if "MIRROR" in test_cfg and test_cfg["MIRROR"] is not None:
            raise DbGuardError(
                "DB safety guard: TEST.MIRROR="
                f"{test_cfg['MIRROR']!r} is set — the test runner would "
                "write to a shared database. Aborting."
            )

        # Step 1: standard setup — creates test DB (or reuses with
        # keepdb=True) and runs migrations for managed apps
        # (django.contrib.auth, contenttypes, sessions, ...).
        databases = super().setup_databases(**kwargs)

        # Step 2: schema init for managed=False domain tables + live
        # connection guard. ensure_test_schema() calls
        # validate_live_connection() first and aborts (raises
        # DbGuardError) if the actual database is not the dedicated
        # test DB.
        ensure_test_schema()
        db_name = validate_live_connection()

        if kwargs.get("verbosity", 1) >= 1:
            print(f"[test_db_guard] live test DB confirmed: {db_name}")

        return databases
