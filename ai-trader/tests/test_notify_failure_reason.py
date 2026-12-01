"""Backlog 88 step 1: notify.send prints why a channel refused an alert, and never a secret."""

import contextlib
import io
import os
import unittest
from unittest import mock

from aitrader import notify

TOPIC = "sekret-topic-xyz"
TOKEN = "987654:AAtokenSECRETvalue"
CHAT = "5550001234"
TITLE = "Title-not-to-leak"
BODY = "Body-not-to-leak"
NTFY = {"AITRADER_NTFY_TOPIC": TOPIC}
TELEGRAM = {"AITRADER_TELEGRAM_TOKEN": TOKEN, "AITRADER_TELEGRAM_CHAT": CHAT}


class _Reply:
    def __init__(self, status, payload=None, ok=False):
        self.status_code, self.ok, self._payload = status, ok, payload

    def json(self):
        if self._payload is None:
            raise ValueError("not JSON")
        return self._payload


def _send(env, reply):
    """(return value, captured stdout) of one forced send with only env's channels configured and no network."""
    clean = {k: v for k, v in os.environ.items() if not k.startswith("AITRADER_")}
    out = io.StringIO()
    with mock.patch.dict(os.environ, {**clean, **env}, clear=True), \
            mock.patch.object(notify.requests, "post", return_value=reply), \
            contextlib.redirect_stdout(out):
        sent = notify.send(TITLE, BODY, {}, force=True)
    return sent, out.getvalue()


def _failures(text):
    return [ln for ln in text.splitlines() if "failed" in ln]


class NotifyFailureReason(unittest.TestCase):
    def test_ntfy_429_prints_status_code_and_clipped_error(self):
        long_error = "limit reached:\n too many\x07 requests " + "x" * 300
        sent, text = _send(NTFY, _Reply(429, {"code": 42901, "http": 429, "error": long_error}))
        self.assertEqual(sent, [])
        (line,) = _failures(text)
        self.assertTrue(line.startswith("[notify] ntfy failed: HTTP 429 code 42901 - limit reached: too many requests x"))
        self.assertEqual(len(line.split(" - ", 1)[1]), notify.REASON_MAX_CHARS)
        self.assertNotIn("\x07", text)

    def test_non_json_500_prints_only_the_status(self):
        sent, text = _send(NTFY, _Reply(500))
        self.assertEqual(sent, [])
        self.assertEqual(_failures(text), ["[notify] ntfy failed: HTTP 500"])

    def test_json_body_that_is_not_an_object_prints_only_the_status(self):
        sent, text = _send(NTFY, _Reply(502, ["bad gateway"]))
        self.assertEqual(sent, [])
        self.assertEqual(_failures(text), ["[notify] ntfy failed: HTTP 502"])

    def test_telegram_400_prints_status_and_description(self):
        reply = _Reply(400, {"ok": False, "error_code": 400, "description": "Bad Request: chat not found"})
        sent, text = _send(TELEGRAM, reply)
        self.assertEqual(sent, [])
        self.assertEqual(_failures(text), ["[notify] telegram failed: HTTP 400 - Bad Request: chat not found"])

    def test_secrets_never_reach_stdout(self):
        cases = ((NTFY, {"code": 40001, "error": f"topic {TOPIC} refused"}),  # a reply that echoes what it was sent
                 (TELEGRAM, {"description": f"token {TOKEN} chat {CHAT} refused"}))
        for env, payload in cases:
            _, text = _send(env, _Reply(400, payload))
            (line,) = _failures(text)
            for secret in (TOPIC, TOKEN, CHAT):
                self.assertNotIn(secret, text)
            for private in (TITLE, BODY, "api.telegram.org", "ntfy.sh"):
                self.assertNotIn(private, line)

    def test_ok_reply_prints_no_failure_line(self):
        sent, text = _send(NTFY, _Reply(200, {"id": "abc"}, ok=True))
        self.assertEqual(sent, ["ntfy"])
        self.assertEqual(_failures(text), [])


if __name__ == "__main__":
    unittest.main()
