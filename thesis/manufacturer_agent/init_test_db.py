"""
init_test_db.py — Round 10.8-F-C: dedicated test DB initialization.

Creates the `thesis_manufacturer_test` database on the authorized local
MariaDB (127.0.0.1:3306) and applies test_schema.sql (DDL only, no data
rows). Safe to run repeatedly (CREATE DATABASE IF NOT EXISTS /
CREATE TABLE IF NOT EXISTS).

Usage (from thesis/manufacturer_agent/):
    python init_test_db.py

Safety:
  - This script ONLY ever creates/verifies `thesis_manufacturer_test`.
  - It refuses to run if the configured DB name is a forbidden shared DB.
  - It does NOT touch mydatabase or v2_concurrency_test_db.
  - It does NOT print DB passwords.
"""

import os
import sys
from pathlib import Path

# Make 'core' importable when run from thesis/manufacturer_agent/.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.test_db_guard import (  # noqa: E402
    ALLOWED_TEST_DB_NAME,
    ALLOWED_TEST_HOST,
    ALLOWED_TEST_PORT,
    FORBIDDEN_DB_NAMES,
    REQUIRED_DOMAIN_TABLES,
    DbGuardError,
    _execute_sql_script,
)
import pymysql  # noqa: E402

SCHEMA_SQL = Path(__file__).resolve().parent / "test_schema.sql"


def main() -> int:
    # Guard: the target name must be exactly the dedicated test DB.
    if ALLOWED_TEST_DB_NAME in FORBIDDEN_DB_NAMES:
        raise DbGuardError("Config bug: allowed name is in forbidden set.")

    password = os.environ.get("DB_PASSWORD", "")
    if not password:
        # Fall back to .env without printing its contents.
        from dotenv import load_dotenv
        load_dotenv(Path(__file__).resolve().parent / ".env")
        password = os.environ.get("DB_PASSWORD", "")
        if not password:
            print("ERROR: DB_PASSWORD not found in environment or .env.")
            return 1

    conn = pymysql.connect(
        host=ALLOWED_TEST_HOST,
        port=int(ALLOWED_TEST_PORT),
        user="root",
        password=password,
        autocommit=True,
    )

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{ALLOWED_TEST_DB_NAME}` "
                "DEFAULT CHARSET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(
                f"USE `{ALLOWED_TEST_DB_NAME}`"
            )
            cursor.execute("SELECT DATABASE()")
            live = cursor.fetchone()[0]
            if live != ALLOWED_TEST_DB_NAME:
                raise DbGuardError(
                    f"Guard: connected to unexpected database '{live}'."
                )

            sql_text = SCHEMA_SQL.read_text(encoding="utf-8")
            _execute_sql_script(cursor, sql_text)

            # Verify all 5 domain tables exist.
            from core.test_db_guard import REQUIRED_DOMAIN_TABLES
            for table in REQUIRED_DOMAIN_TABLES:
                cursor.execute(
                    "SELECT COUNT(*) FROM information_schema.TABLES "
                    "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s",
                    (ALLOWED_TEST_DB_NAME, table),
                )
                count = cursor.fetchone()[0]
                if count != 1:
                    raise DbGuardError(
                        f"Guard: table '{table}' missing in "
                        f"'{ALLOWED_TEST_DB_NAME}' after DDL."
                    )
            # Confirm it is empty of domain data (fresh schema only).
            for table in ("manufacturer", "device", "customer",
                          "firmwaremetadata", "submit_block_record"):
                cursor.execute(f"SELECT COUNT(*) FROM `{table}`")
                n = cursor.fetchone()[0]
                print(f"  {table}: {n} rows")

        print(f"OK: '{ALLOWED_TEST_DB_NAME}' schema ready.")
        return 0
    except DbGuardError as exc:
        print(f"GUARD ABORT: {exc}")
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
