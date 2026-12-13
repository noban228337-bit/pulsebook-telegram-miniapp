"""FastAPI application for PulseBook Telegram Mini App."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.db import BookingStore, SlotConflictError
from app.telegram_auth import TelegramAuthError, verify_init_data
from app.webhook import build_crm_webhook_payload, dispatch_webhook

SERVICES: list[dict[str, Any]] = [
    {
        "id": "detailing-express",
        "title": "Экспресс-детейлинг кузова",
        "category": "Кузов",
        "price_rub": 4900,
        "duration_min": 90,
        "summary": "Двухфазная мойка, очистка дисков, кварцевый консервант и уборка салона.",
    },
    {
        "id": "ceramic-pro",
        "title": "Полировка + керамика 9H",
        "category": "Защита",
        "price_rub": 18500,
        "duration_min": 240,
        "summary": "Восстановительная полировка кузова и 2 слоя гидрофобного покрытия.",
    },
    {
        "id": "interior-deep",
        "title": "Глубокая химчистка салона",
        "category": "Салон",
        "price_rub": 8900,
        "duration_min": 180,
        "summary": "Деликатная чистка кожи/текстиля, озонирование и кондиционер кожи.",
    },
    {
        "id": "noise-isolation",
        "title": "Шумоизоляция арок и дверей",
        "category": "Комфорт",
        "price_rub": 14200,
        "duration_min": 210,
        "summary": "Трёхслойная вибро- и шумоизоляция с фотоотчётом каждого этапа.",
    },
]

ADDONS: list[dict[str, Any]] = [
    {"id": "antigrain", "title": "Антидождь всех стёкол", "price_rub": 1800, "duration_min": 25},
    {"id": "engine-bay", "title": "Деликатная мойка мотора", "price_rub": 2200, "duration_min": 35},
    {"id": "leather-care", "title": "Защитный крем для кожи", "price_rub": 1500, "duration_min": 20},
    {"id": "ozone", "title": "Озонирование салона", "price_rub": 1200, "duration_min": 20},
]

ALL_TIME_SLOTS = ["10:00", "12:00", "14:00", "16:00", "18:00", "20:00"]


class BookingCreateRequest(BaseModel):
    service_id: str = Field(min_length=2, max_length=64)
    addon_ids: list[str] = Field(default_factory=list)
    booking_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    time_slot: str = Field(pattern=r"^\d{2}:\d{2}$")
    customer_name: str = Field(min_length=2, max_length=80)
    customer_phone: str = Field(min_length=6, max_length=32)
    comment: str = Field(default="", max_length=300)


def create_app(
    *,
    db_path: Path | None = None,
    bot_token: str | None = None,
    webhook_url: str | None = None,
) -> FastAPI:
    eff_db = db_path or Path(os.getenv("PULSEBOOK_DB_PATH", "data/pulsebook.db"))
    eff_token = bot_token if bot_token is not None else os.getenv("TELEGRAM_BOT_TOKEN", "")
    eff_webhook = webhook_url if webhook_url is not None else os.getenv("CRM_WEBHOOK_URL", "")
    store = BookingStore(eff_db)

    app = FastAPI(title="PulseBook Telegram Mini App API", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "service": "pulsebook-api"}

    @app.get("/api/catalog")
    def catalog() -> dict[str, Any]:
        return {"services": SERVICES, "addons": ADDONS, "time_slots": ALL_TIME_SLOTS}

    @app.get("/api/slots/{booking_date}")
    def get_slots(booking_date: str) -> dict[str, Any]:
        booked = set(store.get_booked_slots(booking_date))
        return {
            "date": booking_date,
            "slots": [
                {"time": slot, "available": slot not in booked} for slot in ALL_TIME_SLOTS
            ],
        }

    @app.post("/api/bookings", status_code=201)
    async def create_booking(
        req: BookingCreateRequest,
        x_telegram_init_data: str | None = Header(default=None),
    ) -> dict[str, Any]:
        service = next((s for s in SERVICES if s["id"] == req.service_id), None)
        if service is None:
            raise HTTPException(status_code=400, detail="Unknown service_id")
        if req.time_slot not in ALL_TIME_SLOTS:
            raise HTTPException(status_code=400, detail="Unsupported time_slot")

        selected_addons = [a for a in ADDONS if a["id"] in set(req.addon_ids)]
        total_price = int(service["price_rub"]) + sum(int(a["price_rub"]) for a in selected_addons)
        total_duration = int(service["duration_min"]) + sum(
            int(a["duration_min"]) for a in selected_addons
        )

        tg_user_id: int | None = None
        if eff_token:
            try:
                user = verify_init_data(x_telegram_init_data or "", eff_token)
                tg_user_id = int(user["id"]) if "id" in user else None
            except TelegramAuthError as exc:
                raise HTTPException(status_code=401, detail=str(exc)) from exc

        try:
            booking = store.create_booking(
                {
                    "service_id": service["id"],
                    "service_title": service["title"],
                    "addons_json": json.dumps(
                        [a["title"] for a in selected_addons], ensure_ascii=False
                    ),
                    "booking_date": req.booking_date,
                    "time_slot": req.time_slot,
                    "customer_name": req.customer_name.strip(),
                    "customer_phone": req.customer_phone.strip(),
                    "telegram_user_id": tg_user_id,
                    "total_price_rub": total_price,
                    "duration_min": total_duration,
                    "comment": req.comment.strip(),
                }
            )
        except SlotConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

        webhook_sent = await dispatch_webhook(eff_webhook, booking)
        return {
            "booking": booking,
            "webhook_sent": webhook_sent,
            "webhook_payload": build_crm_webhook_payload(booking),
        }

    @app.get("/api/bookings")
    def list_bookings() -> dict[str, Any]:
        return {"items": store.list_bookings()}

    return app


app = create_app()
