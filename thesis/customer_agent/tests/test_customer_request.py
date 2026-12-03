"""Core request-flow unit tests for customer_request.py.

These tests exercise the four key behaviors without touching real DB, Redis,
Nginx, the Manufacturer Agent, or the network:

1. The happy path POSTs to the correct Manufacturer URL.
2. The happy path uses the ``ResponseURL`` from the response to download the
   firmware binary.
3. HTTP non-success, invalid JSON, and missing ``ResponseURL`` are all handled
   without unhandled exceptions.
4. When the firmware signature fails verification, ``save_firmware_binary``
   is NOT called.

``customer_request.py`` has heavy top-level side effects (reads ``sys.argv``,
loads a customer private key from disk, queries the DB, and makes two network
calls), so it must be loaded in a controlled environment with every external
dependency mocked BEFORE the module body executes.  The loader below does
exactly that using ``spec_from_file_location`` with a distinct module name and
a clean ``sys.modules`` cache so each test gets a fresh, isolated instance.

The tests intentionally never read or output any private key contents: the
key-load function is replaced with a mock that returns a dummy object, and the
key file path is stubbed so no real PEM bytes are read from disk.
"""

import importlib.util
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

# Absolute path to the module under test (tests/ -> customer_agent/ -> customer_request.py).
_MODULE_PATH = Path(__file__).resolve().parent.parent / "customer_request.py"


# ---------------------------------------------------------------------------
# Stubs / fakes
# ---------------------------------------------------------------------------

class _FakeResponse:
    """Minimal stand-in for a ``requests`` response object."""

    def __init__(self, status_code=200, text="", json_data=None, content=b""):
        self.status_code = status_code
        self.text = text
        self.content = content
        self._json_data = json_data

    def json(self):
        if self._json_data is None:
            # Emulate requests.Response.json() raising on invalid JSON.
            return json.loads(self.text)
        return self._json_data


def _dummy_key():
    """A fake private key object whose sign() returns a fixed digest."""
    key = MagicMock(name="dummy_private_key")
    key.sign.return_value = b"\x00sig"
    return key


# ---------------------------------------------------------------------------
# Isolated module loader
# ---------------------------------------------------------------------------

def _load_customer_request(monkeypatch, *, argv, get_metadata, save_binary,
                           get_sig_metadata, get_mfr_cert,
                           post_response=None, get_response=None,
                           post_calls=None, get_calls=None,
                           verify_response_result=True, verify_signature_result=True,
                           post_raise=None, get_raise=None,
                           external_base_url=None,
                           request_timeout_env=None):
    """Load a fresh, isolated customer_request module with every external dep mocked.

    Returns ``(module, post_calls, get_calls)`` where ``post_calls`` /
    ``get_calls`` are lists of ``(args, kwargs)`` captured from the mocked
    ``requests.post`` / ``requests.get``.
    """
    # --- isolate sys.argv so top-level argv parsing does not sys.exit ------
    monkeypatch.setattr(sys, "argv", argv)

    # --- isolate the customer private-key load (no real key read) ---------
    fake_key = _dummy_key()
    monkeypatch.setattr(
        "cryptography.hazmat.primitives.serialization.load_pem_private_key",
        lambda *a, **k: fake_key,
    )

    # --- isolate DB helpers used at module top level + later --------------
    monkeypatch.setattr(
        "db.get_firmware_metadata_by_customer_id", lambda cid: get_metadata(cid),
    )
    monkeypatch.setattr(
        "db.save_firmware_binary",
        lambda m, d, v, b: (save_binary.append((m, d, v, b)), True)[1],
    )
    monkeypatch.setattr(
        "db.get_firmware_signature_metadata",
        lambda m, d, v: get_sig_metadata(m, d, v),
    )
    monkeypatch.setattr(
        "db.get_manufacturer_cert", lambda m: get_mfr_cert(m),
    )

    # --- isolate the verify helpers ---------------------------------------
    monkeypatch.setattr(
        "verify.verify_response_signature",
        lambda **k: verify_response_result,
    )
    monkeypatch.setattr(
        "verify.verify_signature",
        lambda *a, **k: verify_signature_result,
    )

    # --- isolate the network layer ----------------------------------------
    def _fake_post(url, json=None, cert=None, verify=None, timeout=None, **kw):
        post_calls.append((url, json, cert, verify, timeout))
        if post_raise is not None:
            raise post_raise
        return post_response

    def _fake_get(url, cert=None, verify=None, timeout=None, **kw):
        get_calls.append((url, cert, verify, timeout))
        if get_raise is not None:
            raise get_raise
        return get_response

    monkeypatch.setattr("requests.post", _fake_post)
    monkeypatch.setattr("requests.get", _fake_get)

    # --- isolate EXTERNAL_BASE_URL (drives _ALLOWED_HOST) ------------------
    if external_base_url is not None:
        monkeypatch.setattr("config.EXTERNAL_BASE_URL", external_base_url)

    # --- isolate REQUEST_TIMEOUT env parsing (C item) ----------------------
    import os as _os
    if request_timeout_env is not None:
        monkeypatch.setenv("REQUEST_TIMEOUT", request_timeout_env)
    else:
        monkeypatch.delenv("REQUEST_TIMEOUT", raising=False)

    # --- load the module body under the controlled env --------------------
    spec = importlib.util.spec_from_file_location(
        "_customer_request_under_test", str(_MODULE_PATH),
    )
    module = importlib.util.module_from_spec(spec)
    # Register so internal `from db import ...` / `from verify import ...`
    # resolve to the (already-mocked) module-level names, not re-imported
    # fresh ones that would bypass our monkeypatching of db.* / verify.*.
    sys.modules["_customer_request_under_test"] = module
    try:
        spec.loader.exec_module(module)
    finally:
        sys.modules.pop("_customer_request_under_test", None)

    return module, post_calls, get_calls


# ---------------------------------------------------------------------------
# A shared, realistic "firmware metadata" row returned by the DB.
# ---------------------------------------------------------------------------

_FIRMWARE_ROW = {
    "manufacturer_id": "mfr-1",
    "device_type": "esp32",
    "firmware_version": "2.0.0",
}


def _base_load(monkeypatch, **overrides):
    defaults = dict(
        argv=["customer_request.py", "cid-1", "2.0.0"],
        get_metadata=lambda cid: dict(_FIRMWARE_ROW),
        save_binary=[],
        get_sig_metadata=lambda m, d, v: {
            "firmware_signature": b"sig-bytes",
            "firmware_signature_algorithm": "ecdsa",
        },
        get_mfr_cert=lambda m: b"mfr-cert-bytes",
        post_response=_FakeResponse(201, text="{}", content=b"{}"),
        get_response=_FakeResponse(200, text="", content=b"FW-BINARY"),
        post_calls=[],
        get_calls=[],
        verify_response_result=True,
        verify_signature_result=True,
        post_raise=None,
        get_raise=None,
        external_base_url=None,
        request_timeout_env=None,
    )
    defaults.update(overrides)
    return _load_customer_request(monkeypatch, **defaults)


# ---------------------------------------------------------------------------
# 1. Happy path -> correct Manufacturer URL
# ---------------------------------------------------------------------------

class TestHappyPathUrl:
    def test_posts_to_correct_manufacturer_url(self, monkeypatch):
        # Provide a usable ResponseURL so the flow proceeds past the B guard
        # (and completes without sys.exit) -- this test asserts on the POST.
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseURL": "https://nginx:8443/dl/tok-1/", "ResponseResult": 1}),
        )
        module, post_calls, _ = _base_load(monkeypatch, post_response=post_response)
        expected_url = f"{module.EXTERNAL_BASE_URL}/manufacturer/agent/transfer_firmware/request_download/"
        assert len(post_calls) == 1
        url, payload, cert, verify, timeout = post_calls[0]
        assert url == expected_url
        # Timeout must be set (C item).
        assert timeout == module.REQUEST_TIMEOUT
        # Payload carries the signed request the Manufacturer validates.
        assert payload["customer_id"] == "cid-1"
        assert payload["manufacturer_id"] == "mfr-1"
        assert payload["device_type"] == "esp32"
        assert payload["firmware_version"] == "2.0.0"
        # mTLS params use the config-provided cert/key/CA paths.
        assert cert == (str(module.CUSTOMER_CERT_PATH), str(module.CUSTOMER_KEY_PATH))
        assert verify == str(module.CA_CERT_PATH)


# ---------------------------------------------------------------------------
# 2. Happy path -> uses ResponseURL to download firmware
# ---------------------------------------------------------------------------

class TestHappyPathDownload:
    def test_downloads_from_response_url_and_saves(self, monkeypatch):
        response_url = "https://nginx:8443/manufacturer/agent/transfer_firmware/download/tok-1/"
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseURL": response_url, "ResponseResult": 1}),
        )
        get_calls = []
        save_binary = []
        module, _, _ = _base_load(
            monkeypatch,
            post_response=post_response,
            get_calls=get_calls,
            save_binary=save_binary,
        )
        # A GET must have been issued exactly to the ResponseURL.
        assert len(get_calls) == 1
        assert get_calls[0][0] == response_url
        # GET also carries the configured timeout.
        assert get_calls[0][3] == module.REQUEST_TIMEOUT
        # On success, the firmware binary is persisted via save_firmware_binary.
        assert len(save_binary) == 1
        assert save_binary[0] == ("mfr-1", "esp32", "2.0.0", b"FW-BINARY")


# ---------------------------------------------------------------------------
# 3. Error handling: non-success / invalid JSON / missing ResponseURL
# ---------------------------------------------------------------------------

class TestErrorHandling:
    def test_http_non_success_exits_1(self, monkeypatch):
        """Non-2xx response -> sys.exit(1), no GET issued, no save."""
        post_response = _FakeResponse(500, text=json.dumps({"Errorcode": "5001", "Message": "boom"}))
        get_calls = []
        save_binary = []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        assert get_calls == []
        assert save_binary == []

    def test_invalid_json_on_error_path_is_safe(self, monkeypatch):
        """Non-2xx + body that is not valid JSON -> handled, still exit(1)."""
        post_response = _FakeResponse(502, text="<html>bad gateway</html>")
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response)
        assert exc_info.value.code == 1

    def test_missing_response_url_is_safe(self, monkeypatch):
        """Success status but no ResponseURL key -> guard exits(1) BEFORE any
        GET is issued. No download, no save."""
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseResult": 1}),  # no ResponseURL
        )
        get_calls = []
        save_binary = []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        # B item: the ResponseURL guard short-circuits -> NO GET was attempted.
        assert get_calls == []
        assert save_binary == []

    def test_response_signature_fail_blocks_download(self, monkeypatch):
        """verify_response_signature returns False -> explicit exit(1), no GET,
        no save. The caller (webhook) sees the non-zero exit and reports
        failure instead of treating the run as a false success."""
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseURL": "https://nginx:8443/dl/", "ResponseResult": 1}),
        )
        get_calls = []
        save_binary = []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       verify_response_result=False,
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        assert get_calls == []
        assert save_binary == []


# ---------------------------------------------------------------------------
# 3b. Invalid ResponseURL guard (B item): whitespace / non-string values must
#     NOT trigger a GET at all.
# ---------------------------------------------------------------------------

class TestInvalidResponseUrlGuard:
    def _run_with_response_url(self, monkeypatch, value, get_calls, save_binary):
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseURL": value, "ResponseResult": 1}),
        )
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       get_calls=get_calls, save_binary=save_binary)
        return exc_info.value.code

    def test_whitespace_response_url_no_get(self, monkeypatch):
        """A whitespace-only ResponseURL is not a usable URL -> no GET."""
        get_calls, save_binary = [], []
        code = self._run_with_response_url(monkeypatch, "   ", get_calls, save_binary)
        assert code == 1
        assert get_calls == []
        assert save_binary == []

    def test_non_string_response_url_no_get(self, monkeypatch):
        """A non-string (e.g. numeric) ResponseURL is not a usable URL -> no GET."""
        get_calls, save_binary = [], []
        code = self._run_with_response_url(monkeypatch, 12345, get_calls, save_binary)
        assert code == 1
        assert get_calls == []
        assert save_binary == []


# ---------------------------------------------------------------------------
# 3c. Timeout (C item): both POST and GET carry the configured timeout, and a
#     RequestException (e.g. Timeout) on either is handled -> exit(1), no save.
# ---------------------------------------------------------------------------

import requests.exceptions

class TestRequestTimeout:
    def test_post_timeout_passed(self, monkeypatch):
        """The requests.post and .get calls carry timeout == REQUEST_TIMEOUT."""
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseURL": "https://nginx:8443/dl/tok-1/", "ResponseResult": 1}),
        )
        module, post_calls, get_calls = _base_load(monkeypatch, post_response=post_response)
        _url, _payload, _cert, _verify, timeout = post_calls[0]
        assert timeout == module.REQUEST_TIMEOUT
        assert get_calls[0][3] == module.REQUEST_TIMEOUT  # GET timeout too

    def test_post_timeout_exception_exits_1(self, monkeypatch):
        """A Timeout raised by POST is caught -> exit(1), no GET, no save."""
        get_calls, save_binary = [], []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch,
                      post_raise=requests.exceptions.Timeout("timed out"),
                      get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        assert get_calls == []
        assert save_binary == []

    def test_get_timeout_exception_exits_1(self, monkeypatch):
        """A Timeout raised by the GET download is caught -> exit(1), no save."""
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseURL": "https://nginx:8443/dl/tok-1/", "ResponseResult": 1}),
        )
        get_calls, save_binary = [], []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                      get_raise=requests.exceptions.Timeout("timed out"),
                      get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        # The GET was attempted but no binary was persisted.
        assert len(get_calls) == 1
        assert save_binary == []


# ---------------------------------------------------------------------------
# 4. Firmware signature verification failure -> save NOT called
# ---------------------------------------------------------------------------

class TestFirmwareSignatureFailure:
    def test_bad_firmware_signature_does_not_save(self, monkeypatch):
        """verify_signature returns False -> save_firmware_binary NOT called,
        but the download itself did happen (GET was issued)."""
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseURL": "https://nginx:8443/dl/", "ResponseResult": 1}),
        )
        get_calls = []
        save_binary = []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       verify_signature_result=False,
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        # The GET to download firmware DID occur...
        assert len(get_calls) == 1
        # ...but because the signature check failed, nothing was persisted.
        assert save_binary == []

    def test_missing_signature_metadata_exits_without_saving(self, monkeypatch):
        """get_firmware_signature_metadata returns None -> exit(1), no save."""
        post_response = _FakeResponse(
            201,
            text=json.dumps({"ResponseURL": "https://nginx:8443/dl/", "ResponseResult": 1}),
        )
        get_calls = []
        save_binary = []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(
                monkeypatch,
                post_response=post_response,
                get_sig_metadata=lambda m, d, v: None,
                get_calls=get_calls,
                save_binary=save_binary,
            )
        assert exc_info.value.code == 1
        assert save_binary == []


# ---------------------------------------------------------------------------
# 5. ResponseURL destination trust rules (A item): HTTPS-only, same-host as
#    EXTERNAL_BASE_URL, and no redirects. Each violation -> no GET, exit(1).
# ---------------------------------------------------------------------------

class TestResponseUrlDestination:
    def test_non_https_response_url_rejected(self, monkeypatch):
        """An http:// ResponseURL must be rejected -> no GET, exit(1)."""
        post_response = _FakeResponse(
            201,
            text=json.dumps(
                {"ResponseURL": "http://nginx:8443/manufacturer/agent/transfer_firmware/download/tok-1/", "ResponseResult": 1}
            ),
        )
        get_calls, save_binary = [], []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        assert get_calls == []
        assert save_binary == []

    def test_disallowed_host_response_url_rejected(self, monkeypatch):
        """A ResponseURL on a different host than EXTERNAL_BASE_URL is rejected
        (SSRF / arbitrary-host guard) -> no GET, exit(1)."""
        post_response = _FakeResponse(
            201,
            text=json.dumps(
                {"ResponseURL": "https://nginx:8443/manufacturer/agent/transfer_firmware/download/tok-1/", "ResponseResult": 1}
            ),
        )
        get_calls, save_binary = [], []
        # Point EXTERNAL_BASE_URL at a different host so the response URL's
        # host no longer matches the allowed destination.
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       external_base_url="https://trusted.example:8443",
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        assert get_calls == []
        assert save_binary == []

    def test_redirect_not_followed(self, monkeypatch):
        """GET with allow_redirects=False: a 3xx redirect is not followed, so
        the firmware download fails (non-200) and nothing is saved."""
        post_response = _FakeResponse(
            201,
            text=json.dumps(
                {"ResponseURL": "https://nginx:8443/manufacturer/agent/transfer_firmware/download/tok-1/", "ResponseResult": 1}
            ),
        )
        redirect_resp = _FakeResponse(302, text="", content=b"")
        get_calls, save_binary = [], []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       get_response=redirect_resp,
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        # The GET was attempted once; the 3xx is not followed -> no save.
        assert len(get_calls) == 1
        assert save_binary == []


# ---------------------------------------------------------------------------
# 6. Invalid / unexpected JSON on the success-status path (B item).
# ---------------------------------------------------------------------------

class TestSuccessStatusInvalidJson:
    def test_success_status_with_invalid_json_exits_1(self, monkeypatch):
        """A 2xx body that is not valid JSON -> handled, exit(1), no GET."""
        post_response = _FakeResponse(200, text="<html>not json</html>")
        get_calls, save_binary = [], []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        assert get_calls == []
        assert save_binary == []

    def test_success_status_with_non_object_json_exits_1(self, monkeypatch):
        """A 2xx body that is valid JSON but not an object -> exit(1), no GET."""
        post_response = _FakeResponse(200, text=json.dumps([1, 2, 3]))
        get_calls, save_binary = [], []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, post_response=post_response,
                       get_calls=get_calls, save_binary=save_binary)
        assert exc_info.value.code == 1
        assert get_calls == []
        assert save_binary == []


# ---------------------------------------------------------------------------
# 7. REQUEST_TIMEOUT env-var parsing (C item).
# ---------------------------------------------------------------------------

class TestRequestTimeoutParsing:
    def _ok_response(self):
        return _FakeResponse(
            201,
            text=json.dumps(
                {"ResponseURL": "https://nginx:8443/manufacturer/agent/transfer_firmware/download/tok-1/", "ResponseResult": 1}
            ),
        )

    def test_default_timeout_when_env_unset(self, monkeypatch):
        """No REQUEST_TIMEOUT env -> REQUEST_TIMEOUT defaults to 30."""
        module, _, _ = _base_load(monkeypatch, request_timeout_env=None,
                                  post_response=self._ok_response())
        assert module.REQUEST_TIMEOUT == 30

    def test_env_overrides_timeout(self, monkeypatch):
        """REQUEST_TIMEOUT=120 -> REQUEST_TIMEOUT is 120 and applied to POST/GET."""
        module, post_calls, get_calls = _base_load(monkeypatch, request_timeout_env="120",
                                                    post_response=self._ok_response())
        assert module.REQUEST_TIMEOUT == 120
        assert post_calls[0][4] == 120
        assert get_calls[0][3] == 120

    def test_empty_env_falls_back_to_default(self, monkeypatch):
        """Empty-string env -> treated as unset -> default 30."""
        module, _, _ = _base_load(monkeypatch, request_timeout_env="",
                                  post_response=self._ok_response())
        assert module.REQUEST_TIMEOUT == 30

    def test_non_numeric_env_exits_1(self, monkeypatch):
        """Non-numeric env -> fail-fast exit(1) at startup, before any POST."""
        post_calls, get_calls = [], []
        with pytest.raises(SystemExit) as exc_info:
            _base_load(monkeypatch, request_timeout_env="abc",
                       post_calls=post_calls, get_calls=get_calls)
        assert exc_info.value.code == 1
        # No network call was made because parsing failed first.
        assert post_calls == []
        assert get_calls == []

    def test_zero_or_negative_env_exits_1(self, monkeypatch):
        """Zero or negative env -> fail-fast exit(1) at startup."""
        for bad in ("0", "-5"):
            post_calls, get_calls = [], []
            with pytest.raises(SystemExit) as exc_info:
                _base_load(monkeypatch, request_timeout_env=bad,
                           post_calls=post_calls, get_calls=get_calls)
            assert exc_info.value.code == 1
            assert post_calls == []
            assert get_calls == []
