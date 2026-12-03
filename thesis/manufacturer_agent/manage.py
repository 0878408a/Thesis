#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(BASE_DIR))

def main():
    """Run administrative tasks."""
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
    # Round 10.8-F-C: isolate Django test database.
    # When the command is `test`, force the dedicated test settings module so
    # that manage.py test NEVER uses the shared production DB (mydatabase).
    # core/test_settings.py hard-codes the dedicated test DB name and
    # removes TEST.MIRROR, so this switch cannot silently fall back.
    if "test" in sys.argv:
        os.environ["DJANGO_SETTINGS_MODULE"] = "core.test_settings"
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable? Did you "
            "forget to activate a virtual environment?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
