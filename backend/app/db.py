"""SQLite WAL storage with atomic double-booking protection."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class SlotConflictError(Exception):
    """Raised when the requested date + time slot is already booked."""


class BookingStore:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    service_id TEXT NOT NULL,
                    service_title TEXT NOT NULL,
                    addons_json TEXT NOT NULL DEFAULT '[]',
                    booking_date TEXT NOT NULL,
                    time_slot TEXT NOT NULL,
                    customer_name TEXT NOT NULL,
                    customer_phone TEXT NOT NULL,
                    telegram_user_id INTEGER,
                    total_price_rub INTEGER NOT NULL,
                    duration_min INTEGER NOT NULL,
                    comment TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'confirmed',
                    created_at TEXT NOT NULL,
                    UNIQUE(booking_date, time_slot)
                );
                """
            )

    def get_booked_slots(self, booking_date: str) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT time_slot FROM bookings "
                "WHERE booking_date = ? AND status != 'cancelled' ORDER BY time_slot",
                (booking_date,),
            ).fetchall()
        return [str(r["time_slot"]) for r in rows]

    def create_booking(self, payload: dict[str, Any]) -> dict[str, Any]:
        created_at = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            with self._connect() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO bookings (
                        service_id, service_title, addons_json, booking_date, time_slot,
                        customer_name, customer_phone, telegram_user_id,
                        total_price_rub, duration_min, comment, status, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'confirmed', ?)
                    """,
                    (
                        payload["service_id"],
                        payload["service_title"],
                        payload["addons_json"],
                        payload["booking_date"],
                        payload["time_slot"],
                        payload["customer_name"],
                        payload["customer_phone"],
                        payload.get("telegram_user_id"),
                        payload["total_price_rub"],
                        payload["duration_min"],
                        payload.get("comment", ""),
                        created_at,
                    ),
                )
                booking_id = int(cur.lastrowid or 0)
                row = conn.execute(
                    "SELECT * FROM bookings WHERE id = ?", (booking_id,)
                ).fetchone()
        except sqlite3.IntegrityError as exc:
            raise SlotConflictError(
                f"Slot {payload['booking_date']} {payload['time_slot']} is already booked"
            ) from exc
        return dict(row)

    def list_bookings(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM bookings ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]
