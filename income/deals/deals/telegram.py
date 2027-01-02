"""The only network code of the tool: one Bot API call, sendMessage, to api.telegram.org.

The bot token is part of the request address, so no address and no library error text ever
leaves this module: every failure is re-raised as a TelegramError with words written here."""
import json
import urllib.error
import urllib.request

API = "https://api.telegram.org"
TIMEOUT_SECONDS = 30


class TelegramError(Exception):
    """The message did not go. The text never holds the token or the request address."""


class RateLimited(TelegramError):
    """HTTP 429: Telegram asks to wait `retry_after` seconds."""

    def __init__(self, retry_after: int):
        super().__init__(f"טלגרם ביקש להמתין {retry_after} שניות")
        self.retry_after = retry_after


def _body(raw: bytes) -> dict:
    try:
        body = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        body = None
    return body if isinstance(body, dict) else {}


def send_message(token: str, chat: str, text: str, silent: bool, preview: bool) -> int:
    """Posts one plain-text message to the chat and returns its message id."""
    payload = {
        "chat_id": chat,
        "text": text,
        "disable_notification": silent,
        "link_preview_options": {"is_disabled": not preview},
    }
    request = urllib.request.Request(
        f"{API}/bot{token}/sendMessage",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            body = _body(response.read())
    except urllib.error.HTTPError as error:
        body = _body(error.read() or b"")
        if error.code == 429:
            wait = (body.get("parameters") or {}).get("retry_after")
            raise RateLimited(wait if isinstance(wait, int) and wait > 0 else 1) from None
        # The description is Telegram's own text about the request; the token is cut out anyway.
        reason = str(body.get("description") or "").replace(token, "***")[:200]
        raise TelegramError(f"טלגרם ענה {error.code}: {reason}".rstrip(": ")) from None
    except Exception as error:
        raise TelegramError(f"אין תשובה מטלגרם ({type(error).__name__})") from None
    message_id = (body.get("result") or {}).get("message_id") if body.get("ok") else None
    if not isinstance(message_id, int):
        raise TelegramError("טלגרם ענה בלי מספר הודעה")
    return message_id
