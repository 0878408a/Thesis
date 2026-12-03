"""
core/test_db_guard.py — Round 10.8-F-C: DB Safety Guard.

Every Django test run and pytest run must verify the ACTUAL database
connection target before executing any test. The guard:

  * never reads os.environ as the source of truth (env vars are only
    inputs to settings; the guard validates the *effective* settings and
    the *live connection*),
  * never prints DB passwords or secrets,
  * aborts with RuntimeError (not a silent skip) on any violation.

Abort conditions:
  - effective DB NAME is one of the forbidden shared DBs
    (mydatabase, v2_concurrency_test_db, test_v2_concurrency_test_db,
     customer_database),
  - effective DB NAME is not the dedicated test DB name,
  - HOST / PORT are not the authorized local test service
    (127.0.0.1:3306),
  - TEST.MIRROR is still present in the effective settings,
  - the live connection's database (SELECT DATABASE()) cannot be
    confirmed to be the dedicated test DB.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Dict, List

# The single allowed test database name (Round 10.8-F-C spec).
ALLOWED_TEST_DB_NAME = "thesis_manufacturer_test"

# Databases that MUST be refused (shared / production / legacy).
FORBIDDEN_DB_NAMES = {
    "mydatabase",
    "v2_concurrency_test_db",
    "test_v2_concurrency_test_db",
    "customer_database",
}

# Authorized test DB service endpoint (local MariaDB, read+write allowed
# ONLY for the dedicated test DB name above).
ALLOWED_TEST_HOST = "127.0.0.1"
ALLOWED_TEST_PORT = "3306"

# Domain tables that must exist in the dedicated test DB (managed=False →
# Django migrate will NOT create these; see test_schema.sql).
REQUIRED_DOMAIN_TABLES = [
    "manufacturer",
    "device",
    "customer",
    "firmwaremetadata",
    "submit_block_record",
]

_SCHEMA_SQL_PATH = Path(__file__).resolve().parent.parent / "test_schema.sql"


class DbGuardError(RuntimeError):
    """Raised when a forbidden database target is detected. Never caught
    silently — the test process must abort."""


# ---------------------------------------------------------------------------
# Settings-level guard (no live connection required)
# ---------------------------------------------------------------------------

def validate_test_settings(databases: Dict) -> None:
    """Validate the effective DATABASES dict BEFORE any connection.

    Called from core/test_settings.py at import time, so any violation
    aborts the process before test collection begins.
    """
    errors: List[str] = []

    if "default" not in databases:
        raise DbGuardError(
            "DB safety guard: DATABASES['default'] is missing; aborting."
        )
    cfg = databases["default"]
    name = cfg.get("NAME")
    host = cfg.get("HOST")
    port = cfg.get("PORT")

    if name in FORBIDDEN_DB_NAMES:
        errors.append(
            f"DB NAME '{name}' is a forbidden shared database "
            f"(forbidden: {sorted(FORBIDDEN_DB_NAMES)})"
        )
    if name != ALLOWED_TEST_DB_NAME:
        errors.append(
            f"DB NAME '{name}' does not match the dedicated test DB "
            f"name '{ALLOWED_TEST_DB_NAME}'"
        )
    if host != ALLOWED_TEST_HOST:
        errors.append(
            f"DB HOST '{host}' is not the authorized test service "
            f"'{ALLOWED_TEST_HOST}'"
        )
    if str(port) != ALLOWED_TEST_PORT:
        errors.append(
            f"DB PORT '{port}' is not the authorized test port "
            f"'{ALLOWED_TEST_PORT}'"
        )
    test_cfg = cfg.get("TEST") or {}
    if test_cfg.get("MIRROR") is not None:
        errors.append(
            f"TEST.MIRROR={test_cfg['MIRROR']!r} is set — the "
            "test runner would write to a shared database"
        )
    if test_cfg.get("NAME") not in (None, ALLOWED_TEST_DB_NAME):
        errors.append(
            f"TEST.NAME '{test_cfg.get('NAME')}' points at a database "
            f"other than '{ALLOWED_TEST_DB_NAME}'"
        )

    if errors:
        raise DbGuardError(
            "DB safety guard (settings-level) — aborting test run:\n  - "
            + "\n  - ".join(errors)
        )


# ---------------------------------------------------------------------------
# Connection-level guard (requires a live Django connection)
# ---------------------------------------------------------------------------

def validate_live_connection(connection=None) -> str:
    """Verify the ACTUAL connected database using SELECT DATABASE().

    This must be run AFTER django.setup() with the test settings active.
    Returns the confirmed database name on success; raises
    DbGuardError on any violation. No password/secret is ever
    included in the error message.
    """
    if connection is None:
        from django.db import connection as _default_connection
        connection = _default_connection

    # settings_dict reflects what Django actually uses for this alias.
    settings_dict = connection.settings_dict
    name = settings_dict.get("NAME")
    host = settings_dict.get("HOST")
    port = settings_dict.get("PORT")

    if name in FORBIDDEN_DB_NAMES:
        raise DbGuardError(
            f"DB safety guard: connection settings_dict NAME is the "
            f"forbidden shared database '{name}'. Aborting."
        )
    if name != ALLOWED_TEST_DB_NAME:
        raise DbGuardError(
            f"DB safety guard: connection settings_dict NAME '{name}' is "
            f"not the dedicated test DB '{ALLOWED_TEST_DB_NAME}'. Aborting."
        )
    if host != ALLOWED_TEST_HOST or str(port) != ALLOWED_TEST_PORT:
        raise DbGuardError(
            f"DB safety guard: connection target {host}:{port} is not the "
            f"authorized test service {ALLOWED_TEST_HOST}:{ALLOWED_TEST_PORT}. "
            "Aborting."
        )

    # Live confirmation: ask the server which database this connection is
    # actually attached to.
    with connection.cursor() as cursor:
        cursor.execute("SELECT DATABASE()")
        row = cursor.fetchone()
    live_db = row[0] if row else None

    if live_db != ALLOWED_TEST_DB_NAME:
        raise DbGuardError(
            f"DB safety guard: live connection reports database "
            f"'{live_db}', expected '{ALLOWED_TEST_DB_NAME}'. Aborting."
        )
    return live_db


# ---------------------------------------------------------------------------
# Schema initialization (DDL against the validated dedicated test DB only)
# ---------------------------------------------------------------------------

def ensure_test_schema(connection=None) -> List[str]:
    """Apply test_schema.sql (CREATE TABLE IF NOT EXISTS ...) to the
    dedicated test DB.

    Precondition: the connection target is validated by the guard FIRST.
    If validation fails, no DDL is executed.
    Returns the list of tables confirmed to exist.
    Raises DbGuardError if any required table is missing after DDL.
    """
    validate_live_connection(connection)  # validates AND returns live DB

    if _SCHEMA_SQL_PATH.exists():
        sql = _SCHEMA_SQL_PATH.read_text(encoding="utf-8")
        conn = connection if connection is not None else _default_db_connection()
        with conn.cursor() as cursor:
            _execute_sql_script(cursor, sql)
    else:
        raise DbGuardError(
            "DB safety guard: test_schema.sql not found at "
            f"'{_SCHEMA_SQL_PATH}'. Aborting."
        )

    # Verify required domain tables exist.
    conn = connection if connection is not None else _default_db_connection()
    missing: List[str] = []
    with conn.cursor() as cursor:
        for table in REQUIRED_DOMAIN_TABLES:
            cursor.execute(
                "SELECT COUNT(*) FROM information_schema.TABLES "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s",
                [ALLOWED_TEST_DB_NAME, table],
            )
            row = cursor.fetchone()
            if not row or int(row[0]) == 0:
                missing.append(table)
    if missing:
        raise DbGuardError(
            "DB safety guard: required test-domain table(s) missing from "
            f"'{ALLOWED_TEST_DB_NAME}': {missing}. Schema initialization "
            "failed — aborting."
        )
    return REQUIRED_DOMAIN_TABLES


def _default_db_connection():
    from django.db import connection
    return connection


# ---------------------------------------------------------------------------
# Guard demonstration helpers (used by Phase 5 verification; read-only,
# no DB connection required)
# ---------------------------------------------------------------------------

def _execute_sql_script(cursor, sql_text: str) -> None:
    """Execute a semicolon-delimited SQL script with comment handling.

    Uses a mysql-style script splitter: strips full-line comments, splits
    on ';' only at top level (no parentheses contain ';' in our DDL).
    """
    # Remove full-line comments (lines starting with --).
    lines = [
        line for line in sql_text.splitlines()
        if not line.strip().startswith("--")
    ]
    cleaned = "\n".join(lines)
    statements = [s.strip() for s in cleaned.split(";") if s.strip()]
    for statement in statements:
        cursor.execute(statement)


def demonstrate_guard_blocks(db_name: str) -> str:
    """Build a fake DATABASES dict pointing at `db_name` and confirm the
    settings-level guard blocks it. Returns the guard's error message.

    Raises AssertionError if the guard unexpectedly passes.
    """
    fake_databases = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": db_name,
            "USER": "root",
            "PASSWORD": None,
            "HOST": ALLOWED_TEST_HOST,
            "PORT": ALLOWED_TEST_PORT,
            "OPTIONS": {},
            "TEST": {},
        }
    }
    try:
        validate_test_settings(fake_databases)
    except DbGuardError as exc:
        return str(exc)
    raise AssertionError(
        f"DB safety guard FAILED to block '{db_name}' — this must never "
        "happen."
    )
