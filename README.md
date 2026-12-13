<p align="center">
  <img src="assets/header.svg" alt="PulseBook Telegram Mini App" width="100%" />
</p>

<p align="center">
  <a href="https://noban228337-bit.github.io/pulsebook-telegram-miniapp/"><strong>Открыть интерактивное демо →</strong></a>
</p>

---

## О проекте

**PulseBook** — коммерческий шаблон **Telegram Mini App** (веб-приложение внутри Telegram) для онлайн-записи клиентов и динамического расчёта стоимости услуг с готовым бэкендом, CRM-вебхуком и production-деплоем в Docker.

### Ключевые возможности

* **Нативный интерфейс Telegram WebApp (React 19 + TypeScript + Vite):** синхронизация светлой/тёмной темы Telegram, `HapticFeedback`, адаптивная вёрстка под мобильные экраны + автономный режим демо-превью в обычном браузере.
* **Безопасность `initData` (HMAC-SHA256):** серверная проверка подписи и срока действия данных пользователя Telegram (`backend/app/telegram_auth.py`).
* **Атомарная защита от двойной записи:** `SQLite WAL` с ограничением `UNIQUE(booking_date, time_slot)` и возвратом `HTTP 409 Conflict` при гонке запросов.
* **Интеграция с CRM / n8n / Make:** нормализованный JSON-вебхук `booking.created` (`backend/app/webhook.py`) для мгновенной передачи заявок в amoCRM, Битрикс24, n8n или Telegram-канал менеджеров.
* **Готовый VPS-деплой:** `deploy/Dockerfile`, `deploy/docker-compose.yml` и `deploy/nginx.conf` (reverse proxy `/api/` + раздача SPA + healthcheck).

---

## Архитектура

```mermaid
flowchart LR
  TG["Telegram Mini App (React + TS)"] -->|HTTPS + X-Telegram-Init-Data| NGX["Nginx Reverse Proxy"]
  NGX -->|Static SPA| SPA["frontend/dist"]
  NGX -->|/api/*| API["FastAPI Backend"]
  API -->|HMAC-SHA256 Verify| AUTH["telegram_auth.py"]
  API -->|UNIQUE Slot Lock| DB[("SQLite WAL")]
  API -->|booking.created JSON| CRM["n8n / amoCRM / Bitrix24"]
```

---

## Быстрый старт

### Локальный запуск бэкенда и тестов

```bash
cd backend
pip install -r requirements.txt
pytest -v
uvicorn app.main:app --reload --port 8000
```

### Сборка фронтенда

```bash
cd frontend
npm install
npm run build
```

### Production-деплой на VPS (Docker Compose)

```bash
cp .env.example .env
cd deploy
docker compose up -d --build
```
