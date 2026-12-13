"""CRM / n8n Webhook payload builder and async dispatcher."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


def build_crm_webhook_payload(booking: dict[str, Any]) -> dict[str, Any]:
    """Build a normalized JSON webhook payload for n8n, Make, amoCRM, or Bitrix24."""
    return {
        "event": "booking.created",
        "source": "telegram_mini_app",
        "booking_id": booking["id"],
        "service": {
            "id": booking["service_id"],
            "title": booking["service_title"],
            "duration_min": booking["duration_min"],
            "total_price_rub": booking["total_price_rub"],
        },
        "schedule": {
            "date": booking["booking_date"],
            "time_slot": booking["time_slot"],
        },
        "customer": {
            "name": booking["customer_name"],
            "phone": booking["customer_phone"],
            "telegram_user_id": booking.get("telegram_user_id"),
            "comment": booking.get("comment", ""),
        },
        "created_at": booking["created_at"],
    }


async def dispatch_webhook(webhook_url: str | None, booking: dict[str, Any]) -> bool:
    """Send booking event to external n8n/CRM webhook if configured."""
    if not webhook_url:
        return False
    payload = build_crm_webhook_payload(booking)
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(webhook_url, json=payload)
            return 200 <= resp.status_code < 300
    except httpx.HTTPError as exc:
        logger.warning("Webhook delivery failed: %s", exc)
        return False
