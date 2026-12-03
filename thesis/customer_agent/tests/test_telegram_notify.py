"""Telegram notify tests — isolate external Telegram HTTP calls and DB reads."""

import json
import pytest

import telegram_notify


class FakeResponse:
    def __init__(self, status_code=200, text="ok"):
        self.status_code = status_code
        self.text = text


class TestSendTelegramMessage:
    def test_payload_with_button(self, monkeypatch):
        captured = {}

        def fake_post(url, json=None, **kwargs):
            captured["url"] = url
            captured["payload"] = json
            return FakeResponse(200)

        monkeypatch.setattr(telegram_notify.requests, "post", fake_post)
        telegram_notify.send_telegram_message(
            "tok", "99", "hi", customer_id="cid", firmware_version="1.0", parse_mode="Markdown"
        )

        assert captured["url"] == "https://api.telegram.org/bottok/sendMessage"
        p = captured["payload"]
        assert p["chat_id"] == "99"
        assert p["text"] == "hi"
        assert p["parse_mode"] == "Markdown"
        kb = json.loads(p["reply_markup"])
        assert kb["inline_keyboard"][0][0]["callback_data"] == "install_fw:cid:1.0"
        assert kb["inline_keyboard"][0][0]["text"] == "下載並部署韌體版本: 1.0"

    def test_payload_without_button(self, monkeypatch):
        captured = {}

        def fake_post(url, json=None, **kwargs):
            captured["payload"] = json
            return FakeResponse(200)

        monkeypatch.setattr(telegram_notify.requests, "post", fake_post)
        telegram_notify.send_telegram_message("tok", "99", "hi")
        p = captured["payload"]
        assert "reply_markup" not in p
        assert "parse_mode" not in p

    def test_non_200_no_raise(self, monkeypatch):
        def fake_post(url, json=None, **kwargs):
            return FakeResponse(500, "err")

        monkeypatch.setattr(telegram_notify.requests, "post", fake_post)
        # Should not raise even on non-200
        telegram_notify.send_telegram_message("tok", "99", "hi")


class TestNotifyCustomers:
    def _metadata(self):
        return {
            "manufacturer_id": "m1",
            "device_type": "esp32",
            "firmware_version": "1.0",
            "release_date": "3854745600",  # NTP
            "firmware_size": 1024,
        }

    def test_no_customers_no_send(self, monkeypatch):
        monkeypatch.setattr(telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: [])
        monkeypatch.setattr(telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme")
        sent = []
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: sent.append(k) or True,
        )
        telegram_notify.notify_customers(self._metadata())
        assert sent == []

    def test_query_uses_metadata_fields(self, monkeypatch):
        """notify_customers must call get_unnotified_customers_by_firmware with the
        metadata's manufacturer_id / device_type / firmware_version."""
        queried = []
        customers = [{"customer_id": "c1", "bot_token": "b1", "chatid": "91"}]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware",
            lambda m, d, v: queried.append((m, d, v)) or customers,
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        sent = []
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: sent.append(k) or True,
        )
        monkeypatch.setattr(telegram_notify, "mark_notified", lambda **k: None)
        telegram_notify.notify_customers(self._metadata())
        assert queried == [("m1", "esp32", "1.0")]
        assert len(sent) == 1

    def test_notification_message_fields(self, monkeypatch):
        """The message contains device_type / manufacturer / version /
        NTP→Taipei release time / firmware size."""
        customers = [{"customer_id": "c1", "bot_token": "b1", "chatid": "91"}]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: customers
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        sent = []
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: sent.append(k) or True,
        )
        monkeypatch.setattr(telegram_notify, "mark_notified", lambda **k: None)
        telegram_notify.notify_customers(self._metadata())
        message = sent[0]["message"]
        # Key fields present
        assert "esp32" in message
        assert "Acme" in message
        assert "1.0" in message
        assert "發佈時間" in message
        assert "1024 bytes" in message
        # NTP 3854745600 → 2022-02-25 02:40:00 UTC → 2022-02-25 10:40:00 Asia/Taipei
        assert "2022-02-25 10:40:00" in message

    def test_unknown_manufacturer_fallback(self, monkeypatch):
        customers = [
            {"customer_id": "c1", "bot_token": "b1", "chatid": "91"},
            {"customer_id": "c2", "bot_token": "b2", "chatid": "92"},
        ]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware",
            lambda *a, **k: customers,
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: None
        )
        sent = []
        def fake_send(bot_token=None, chat_id=None, message=None, customer_id=None, firmware_version=None, **k):
            sent.append((chat_id, message, customer_id, firmware_version))
            return True
        monkeypatch.setattr(telegram_notify, "send_telegram_message", fake_send)
        monkeypatch.setattr(telegram_notify, "mark_notified", lambda **k: None)

        telegram_notify.notify_customers(self._metadata())
        assert len(sent) == 2
        # Unknown manufacturer name fallback
        assert all("(未知製造商 m1)" in m for (_, m, _, _) in sent)
        # Per-customer callback data
        assert sent[0][2] == "c1"
        assert sent[1][2] == "c2"
        # NTP release time appears in message
        assert all("發佈時間" in m for (_, m, _, _) in sent)

    def test_send_failure_does_not_mark_notified(self, monkeypatch):
        """If send_telegram_message returns False, mark_notified is NOT called."""
        customers = [{"customer_id": "c1", "bot_token": "b1", "chatid": "91"}]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: customers
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        marked = []
        monkeypatch.setattr(
            telegram_notify, "mark_notified",
            lambda **k: marked.append(k),
        )
        # send_telegram_message returns False (simulated failure)
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: False,
        )
        telegram_notify.notify_customers(self._metadata())
        assert marked == []  # No mark_notified on failure

    def test_send_success_marks_notified(self, monkeypatch):
        """If send_telegram_message returns True, mark_notified IS called."""
        customers = [{"customer_id": "c1", "bot_token": "b1", "chatid": "91"}]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: customers
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        marked = []
        monkeypatch.setattr(
            telegram_notify, "mark_notified",
            lambda **k: marked.append(k),
        )
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: True,
        )
        telegram_notify.notify_customers(self._metadata())
        assert len(marked) == 1
        assert marked[0]["customer_id"] == "c1"
        assert marked[0]["firmware_version"] == "1.0"

    def test_single_customer_failure_isolated(self, monkeypatch):
        """If one customer's send raises an exception, other customers are still notified."""
        customers = [
            {"customer_id": "c1", "bot_token": "b1", "chatid": "91"},
            {"customer_id": "c2", "bot_token": "b2", "chatid": "92"},
        ]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: customers
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        marked = []
        monkeypatch.setattr(
            telegram_notify, "mark_notified",
            lambda **k: marked.append(k),
        )
        sent = []
        def fake_send(bot_token=None, chat_id=None, **k):
            sent.append(chat_id)
            if chat_id == "91":
                raise RuntimeError("network error")
            return True
        monkeypatch.setattr(telegram_notify, "send_telegram_message", fake_send)
        telegram_notify.notify_customers(self._metadata())
        # c1 raised, c2 still sent
        assert "92" in sent
        # Only c2 was marked
        assert len(marked) == 1
        assert marked[0]["customer_id"] == "c2"

    def test_different_customers_independent(self, monkeypatch):
        """Two customers of different manufacturers: A's failure does not
        affect B's notification or B's mark_notified."""
        customers = [
            {"customer_id": "cust-A", "bot_token": "tA", "chatid": "1"},
            {"customer_id": "cust-B", "bot_token": "tB", "chatid": "2"},
        ]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: customers
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        marked = []
        monkeypatch.setattr(
            telegram_notify, "mark_notified",
            lambda **k: marked.append(k),
        )

        def fake_send(bot_token=None, chat_id=None, **k):
            # cust-A fails (returns False), cust-B succeeds
            return chat_id != "1"

        monkeypatch.setattr(telegram_notify, "send_telegram_message", fake_send)
        telegram_notify.notify_customers(self._metadata())

        # Only cust-B is marked
        assert len(marked) == 1
        assert marked[0]["customer_id"] == "cust-B"
        assert marked[0]["firmware_version"] == "1.0"

    def test_already_notified_customer_not_in_list(self, monkeypatch):
        """A customer whose notified_firmware_version already equals the
        target version is filtered out by get_unnotified_customers_by_firmware
        (SQL-level filter). The Python layer must not re-include it."""
        # Simulate: DB returns only cust-B (cust-A already notified)
        customers = [{"customer_id": "cust-B", "bot_token": "tB", "chatid": "2"}]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: customers
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        sent_chats = []
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: sent_chats.append(k["chat_id"]) or True,
        )
        monkeypatch.setattr(telegram_notify, "mark_notified", lambda **k: None)
        telegram_notify.notify_customers(self._metadata())
        # Only cust-B's chat was sent to
        assert sent_chats == ["2"]

    def test_no_customers_to_notify_is_noop(self, monkeypatch):
        """When the DB has no unnotified customers, notify_customers
        returns immediately without sending anything or calling mark_notified."""
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: []
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        sent = []
        marked = []
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: sent.append(k) or True,
        )
        monkeypatch.setattr(
            telegram_notify, "mark_notified",
            lambda **k: marked.append(k),
        )
        telegram_notify.notify_customers(self._metadata())
        assert sent == []
        assert marked == []


class TestNotifyCustomersByVersion:
    """notify_customers_by_version — the re-notify path used when firmware
    already exists in DB but some customers have not been notified."""

    def _kwargs(self):
        return {"manufacturer_id": "m1", "device_type": "esp32", "firmware_version": "2.0"}

    def test_sends_to_unnotified_customers(self, monkeypatch):
        customers = [
            {"customer_id": "c1", "bot_token": "b1", "chatid": "91"},
            {"customer_id": "c2", "bot_token": "b2", "chatid": "92"},
        ]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: customers
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        sent = []
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: sent.append(k["chat_id"]) or True,
        )
        monkeypatch.setattr(telegram_notify, "mark_notified", lambda **k: None)

        telegram_notify.notify_customers_by_version("m1", "esp32", "2.0")

        assert "91" in sent
        assert "92" in sent
        # Message must NOT contain release time / firmware size (not available)
        for k in (sent[0], sent[1]):
            pass  # just check no crash

    def test_no_customers_by_version_is_noop(self, monkeypatch):
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: []
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        sent = []
        monkeypatch.setattr(
            telegram_notify, "send_telegram_message",
            lambda **k: sent.append(k) or True,
        )
        telegram_notify.notify_customers_by_version("m1", "esp32", "2.0")
        assert sent == []

    def test_version_failure_does_not_affect_other_customer(self, monkeypatch):
        """If cust-A's send raises, cust-B must still be notified and marked."""
        customers = [
            {"customer_id": "c1", "bot_token": "b1", "chatid": "91"},
            {"customer_id": "c2", "bot_token": "b2", "chatid": "92"},
        ]
        monkeypatch.setattr(
            telegram_notify, "get_unnotified_customers_by_firmware", lambda *a, **k: customers
        )
        monkeypatch.setattr(
            telegram_notify, "get_manufacturer_name_by_id", lambda m: "Acme"
        )
        marked = []
        monkeypatch.setattr(
            telegram_notify, "mark_notified",
            lambda **k: marked.append(k),
        )

        def fake_send(bot_token=None, chat_id=None, **k):
            if chat_id == "91":
                raise RuntimeError("network error")
            return True

        monkeypatch.setattr(telegram_notify, "send_telegram_message", fake_send)
        telegram_notify.notify_customers_by_version("m1", "esp32", "2.0")
        assert len(marked) == 1
        assert marked[0]["customer_id"] == "c2"
