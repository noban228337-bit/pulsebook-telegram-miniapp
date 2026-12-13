"""Unit and integration tests for PulseBook Telegram Mini App backend."""

from __future__ import annotations

import time
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.telegram_auth import TelegramAuthError, build_init_data, verify_init_data


def test_telegram_init_data_valid_and_invalid() -> None:
    token = "123456:TEST_BOT_TOKEN_SECRET"
    init_data = build_init_data({"id": 777001, "first_name": "Ilya"}, token, auth_date=1700000000)
    user = verify_init_data(init_data, token, now_ts=1700000100)
    assert user["id"] == 777001
    assert user["first_name"] == "Ilya"

    # Tampered hash must be rejected
    bad_data = init_data[:-4] + "0000"
    try:
        verify_init_data(bad_data, token, now_ts=1700000100)
        raise AssertionError("Expected TelegramAuthError for tampered signature")
    except TelegramAuthError:
        pass

    # Expired initData must be rejected
    try:
        verify_init_data(init_data, token, max_age_seconds=60, now_ts=1700000500)
        raise AssertionError("Expected TelegramAuthError for expired initData")
    except TelegramAuthError:
        pass


def test_catalog_slots_booking_and_double_booking_guard(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db", bot_token="", webhook_url="")
    client = TestClient(app)

    assert client.get("/api/health").json()["status"] == "ok"
    cat = client.get("/api/catalog").json()
    assert len(cat["services"]) == 4
    assert len(cat["addons"]) == 4

    payload = {
        "service_id": "detailing-express",
        "addon_ids": ["antigrain", "ozone"],
        "booking_date": "2026-12-20",
        "time_slot": "14:00",
        "customer_name": "Алексей",
        "customer_phone": "+7 999 123-45-67",
        "comment": "BMW X5",
    }
    r1 = client.post("/api/bookings", json=payload)
    assert r1.status_code == 201
    body = r1.json()
    assert body["booking"]["total_price_rub"] == 4900 + 1800 + 1200
    assert body["booking"]["duration_min"] == 90 + 25 + 20
    assert body["webhook_payload"]["event"] == "booking.created"

    # Slot is now unavailable
    slots = client.get("/api/slots/2026-12-20").json()["slots"]
    slot_14 = next(s for s in slots if s["time"] == "14:00")
    assert slot_14["available"] is False

    # Double booking returns 409 Conflict
    r2 = client.post("/api/bookings", json=payload)
    assert r2.status_code == 409


def test_booking_enforces_telegram_auth_when_token_set(tmp_path: Path) -> None:
    token = "999999:PROD_TOKEN"
    app = create_app(db_path=tmp_path / "auth.db", bot_token=token, webhook_url="")
    client = TestClient(app)

    payload = {
        "service_id": "interior-deep",
        "addon_ids": [],
        "booking_date": "2026-12-21",
        "time_slot": "12:00",
        "customer_name": "Мария",
        "customer_phone": "+7 900 111-22-33",
    }
    assert client.post("/api/bookings", json=payload).status_code == 401

    signed = build_init_data({"id": 424242, "first_name": "Maria"}, token, auth_date=int(time.time()))
    ok = client.post("/api/bookings", json=payload, headers={"X-Telegram-Init-Data": signed})
    assert ok.status_code == 201
    assert ok.json()["booking"]["telegram_user_id"] == 424242
