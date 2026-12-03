"""Tests for customer_agent.config.

Focused on the EXTERNAL_BASE_URL setting:
- default value when the env var is unset
- env override when the env var is set
- the symbol that customer_request.py imports from config is present

These tests intentionally do NOT import customer_request (its top level has
heavy side effects: sys.exit on missing argv, key loading, DB + network calls).
The root cause of the historical ImportError is that customer_request does
``from config import EXTERNAL_BASE_URL``; verifying that attribute exists on
the local ``config`` module is sufficient and safe.

Isolation: each test loads a FRESH copy of config.py via
``importlib.util.spec_from_file_location`` (distinct module name, not
registered in sys.modules) so the module-level ``os.getenv()`` re-runs under a
controlled EXTERNAL_BASE_URL. This avoids false results from the sys.modules
cache and never mutates the real config module other tests rely on.
"""

import importlib.util
from pathlib import Path

import pytest

# Absolute path to the local config.py (tests/ -> customer_agent/ -> config.py).
_CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.py"


@pytest.fixture
def fresh_config_loader(monkeypatch):
    """Return a helper that loads a NEW, isolated config module instance.

    Loading from the file path under a controlled EXTERNAL_BASE_URL re-runs the
    module-level ``os.getenv()`` each call, so the tests are independent of the
    ``sys.modules`` cache and never mutate the real ``config`` module that
    other tests / production code rely on.
    """

    def _load(value):
        if value is None:
            monkeypatch.delenv("EXTERNAL_BASE_URL", raising=False)
        else:
            monkeypatch.setenv("EXTERNAL_BASE_URL", value)
        # Distinct module name + not registered in sys.modules -> no global state.
        spec = importlib.util.spec_from_file_location("_config_under_test", str(_CONFIG_PATH))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    return _load


def test_external_base_url_default(fresh_config_loader):
    cfg = fresh_config_loader(None)
    assert cfg.EXTERNAL_BASE_URL == "https://nginx:8443"


def test_external_base_url_env_override(fresh_config_loader):
    cfg = fresh_config_loader("https://example:9443")
    assert cfg.EXTERNAL_BASE_URL == "https://example:9443"


def test_customer_request_required_symbol_importable_from_config(fresh_config_loader):
    """customer_request.py does ``from config import EXTERNAL_BASE_URL``.

    Guard that the exact symbol it imports is present and usable on the local
    config module, without executing customer_request's top-level side effects
    (sys.exit on missing argv, key loading, DB + network calls).
    """
    cfg = fresh_config_loader(None)
    assert hasattr(cfg, "EXTERNAL_BASE_URL")
    value = getattr(cfg, "EXTERNAL_BASE_URL")
    assert isinstance(value, str) and value
