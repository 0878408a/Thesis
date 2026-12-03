"""
conftest.py — Round 10.8-F-C-Audit-2: unified pytest safety bootstrap.

This repository has no pytest-django. The official entry point for
Manufacturer Agent tests is the Django test runner::

    python manage.py test --keepdb ...

This file exists for two safety reasons:

1. Block the unsafe path: running Django TestCase files with plain pytest
   under production settings (``DJANGO_SETTINGS_MODULE=core.settings``)
   would write directly to the shared ``mydatabase``. Any pytest
   invocation inside ``thesis/manufacturer_agent`` is forced to
   ``core.test_settings`` (dedicated DB ``thesis_manufacturer_test``,
   settings-level guard at import) and must pass the live-connection
   guard before any test is collected.

2. Suppress the ``TestDbGuardError``-style collection warning by
   ignoring the guard module from test collection.

If ``thesis_manufacturer_test`` does not exist yet, run::

    python init_test_db.py
"""
import os
import sys
from pathlib import Path

# Ignore the guard module so its error class is never treated as a test
# class by pytest's collection machinery.
collect_ignore = ["core/test_db_guard.py"]

_AGENT_ROOT = Path(__file__).resolve().parent

# The dedicated test settings module hard-codes the test DB name and runs
# the settings-level DB guard at import. Force it for any pytest run in
# this project, regardless of what the environment says.
os.environ["DJANGO_SETTINGS_MODULE"] = "core.test_settings"

# Make 'thesis/' importable so that 'shared' resolves, mirroring the
# behavior of upload_firmware/tests_concurrency.py.
sys.path.insert(0, str(_AGENT_ROOT.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(_AGENT_ROOT / ".env")

import django  # noqa: E402

django.setup()

from core.test_db_guard import (  # noqa: E402
    DbGuardError,
    ensure_test_schema,
    validate_live_connection,
)

try:
    _confirmed_db = validate_live_connection()
    ensure_test_schema()
    print(f"[test_db_guard] pytest: live test DB confirmed: {_confirmed_db}")
except DbGuardError as _guard_err:
    print(f"\nDB SAFETY GUARD ABORTED PYTEST RUN:\n{_guard_err}\n")
    raise
