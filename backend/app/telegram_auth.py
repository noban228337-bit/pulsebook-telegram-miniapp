"""Telegram WebApp initData HMAC-SHA256 verification."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import parse_qsl


class TelegramAuthError(ValueError):
    """Raised when Telegram WebApp initData signature or freshness check fails."""


def build_init_data(
    user: dict[str, Any],
    bot_token: str,
    *,
    auth_date: int | None = None,
    query_id: str = "AAHdF6IQAAAAAN0XohDhrOrc",
) -> str:
    """Helper that builds a validly signed Telegram WebApp initData string (for tests/dev)."""
    ts = int(time.time()) if auth_date is None else auth_date
    params = {
        "auth_date": str(ts),
        "query_id": query_id,
        "user": json.dumps(user, separators=(",", ":"), ensure_ascii=False),
    }
    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(params.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    sig = hmac.new(secret_key, data_check_string.encode("utf-8"), hashlib.sha256).hexdigest()
    from urllib.parse import urlencode

    return urlencode({**params, "hash": sig})


def verify_init_data(
    init_data: str,
    bot_token: str,
    *,
    max_age_seconds: int = 86400,
    now_ts: int | None = None,
) -> dict[str, Any]:
    """Verify Telegram WebApp initData HMAC-SHA256 signature and return parsed user payload."""
    if not init_data or not bot_token:
        raise TelegramAuthError("Missing initData or bot token")

    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise TelegramAuthError("Missing hash in initData")

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected_hash = hmac.new(
        secret_key, data_check_string.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    if not hmac.compare_digest(expected_hash, received_hash):
        raise TelegramAuthError("Invalid Telegram initData signature")

    auth_date_raw = pairs.get("auth_date")
    if auth_date_raw is None or not auth_date_raw.isdigit():
        raise TelegramAuthError("Invalid auth_date in initData")

    current = int(time.time()) if now_ts is None else now_ts
    if current - int(auth_date_raw) > max_age_seconds:
        raise TelegramAuthError("Expired Telegram initData")

    raw_user = pairs.get("user")
    if not raw_user:
        return {"id": 0, "first_name": "Guest"}

    try:
        user_obj = json.loads(raw_user)
    except json.JSONDecodeError as exc:
        raise TelegramAuthError("Malformed user JSON in initData") from exc

    if not isinstance(user_obj, dict):
        raise TelegramAuthError("User payload must be a JSON object")
    return user_obj
