"""
core/test_settings.py — Round 10.8-F-C: dedicated Django test database settings.

Purpose
-------
Isolate ALL Django tests (`manage.py test`) from the shared production
database `mydatabase` and from the legacy `v2_concurrency_test_db`.

Design rules (per Round 10.8-F-C spec):
  1. TEST.MIRROR is REMOVED — Django test runner will NOT mirror writes to
     the production DB.
  2. Production settings (`core.settings`) and test settings are separate
     modules. `core/settings.py` is untouched.
  3. The test database uses an explicit dedicated name:
     `thesis_manufacturer_test`.
  4. `mydatabase` is NEVER referenced here.
  5. `v2_concurrency_test_db` is NEVER referenced here.
  6. No os.environ mutation AFTER Django settings are cached — the DB name
     is hard-coded in this module, so late env changes cannot affect it.
  7. No fallback to the shared DB: if the dedicated test DB name is wrong
     or forbidden, the settings-level guard below raises immediately and
     the test process aborts.

DB initialization note (managed=False):
  Because all domain models are `managed = False`, Django's `migrate` will
  NOT create the 5 core domain tables (manufacturer, device, customer,
  firmwaremetadata, submit_block_record). The schema is applied by:
    - core/test_runner.py (manage.py test path) after Django creates the
      test database, and
    - core/test_db_guard.ensure_test_schema() (pytest / TransactionTestCase
      path) before tests run.
  Both paths only touch the validated dedicated test DB.
"""

# ---------------------------------------------------------------------------
# 1. Import everything from the production settings module.
#    This also triggers load_dotenv() in core.settings — but the DB name
#    override below makes the .env DB_NAME value irrelevant for tests.
# ---------------------------------------------------------------------------
from .settings import *  # noqa: F401,F403
from .settings import DATABASES as _PROD_DATABASES

# ---------------------------------------------------------------------------
# 2. Dedicated test database (hard-coded; NOT read from env).
# ---------------------------------------------------------------------------
TEST_DB_NAME = "thesis_manufacturer_test"
TEST_DB_HOST = "127.0.0.1"
TEST_DB_PORT = "3306"

_FORBIDDEN_DB_NAMES = {
    "mydatabase",              # shared production-ish DB (Round 10.8-F-B loss source)
    "v2_concurrency_test_db",  # legacy standalone-pytest DB
    "test_v2_concurrency_test_db",
    "customer_database",
}

_test_default = {
    "ENGINE": _PROD_DATABASES["default"]["ENGINE"],
    "NAME": TEST_DB_NAME,
    "USER": _PROD_DATABASES["default"]["USER"],
    "PASSWORD": _PROD_DATABASES["default"]["PASSWORD"],
    "HOST": TEST_DB_HOST,
    "PORT": TEST_DB_PORT,
    "OPTIONS": dict(_PROD_DATABASES["default"].get("OPTIONS") or {}),
    # KEY: "TEST" dict has NO "MIRROR" key.
    # Explicit "NAME" in TEST => Django test runner uses this exact name
    # (no "test_" prefix) and will NOT mirror to the source DB.
    "TEST": {
        "NAME": TEST_DB_NAME,
        "MIGRATE": True,
    },
}

DATABASES = {"default": _test_default}

# ---------------------------------------------------------------------------
# 3. Settings-level DB safety guard (raised at import time — before any
#    test collection or DB connection).
# ---------------------------------------------------------------------------
from .test_db_guard import validate_test_settings  # noqa: E402

validate_test_settings(DATABASES)

# ---------------------------------------------------------------------------
# 4. Test runner: guard-verified connection + schema initialization.
# ---------------------------------------------------------------------------
TEST_RUNNER = "core.test_runner.GuardedTestRunner"

# ---------------------------------------------------------------------------
# 5. Test-environment cache: no Redis dependency for tests.
#    (transfer_firmware tests already @override_settings LocMemCache; this
#    makes the default safe too.)
# ---------------------------------------------------------------------------
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "test",
    }
}

# ---------------------------------------------------------------------------
# 6. ALLOWED_HOSTS for the Django test client (HTTP_HOST: testserver).
#    Without this, every test-client request raises DisallowedHost.
# ---------------------------------------------------------------------------
ALLOWED_HOSTS = ["*", "testserver", "localhost", "127.0.0.1"]
