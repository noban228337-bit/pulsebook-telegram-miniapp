import { useEffect, useMemo, useState } from "react";
import { ALL_SLOTS, FALLBACK_ADDONS, FALLBACK_SERVICES } from "./data";
import type { AddonItem, ServiceItem } from "./data";
import { getTelegramWebApp, haptic } from "./telegram";

interface BookingResult {
  booking_id: number;
  service_title: string;
  booking_date: string;
  time_slot: string;
  total_price_rub: number;
  duration_min: number;
  webhook_payload: Record<string, unknown>;
  mode: "api" | "demo";
}

function getNextDays(count: number): { iso: string; label: string }[] {
  const out: { iso: string; label: string }[] = [];
  const fmt = new Intl.DateTimeFormat("ru-RU", { weekday: "short", day: "numeric", month: "short" });
  const base = new Date();
  for (let i = 0; i < count; i++) {
    const d = new Date(base);
    d.setDate(base.getDate() + i);
    const iso = d.toISOString().slice(0, 10);
    out.push({ iso, label: i === 0 ? "Сегодня" : fmt.format(d) });
  }
  return out;
}

export function App() {
  const days = useMemo(() => getNextDays(5), []);
  const [services, setServices] = useState<ServiceItem[]>(FALLBACK_SERVICES);
  const [addons, setAddons] = useState<AddonItem[]>(FALLBACK_ADDONS);
  const [selectedServiceId, setSelectedServiceId] = useState<string>(FALLBACK_SERVICES[0].id);
  const [selectedAddons, setSelectedAddons] = useState<string[]>(["antigrain"]);
  const [selectedDate, setSelectedDate] = useState<string>(days[0].iso);
  const [selectedSlot, setSelectedSlot] = useState<string>("14:00");
  const [bookedSlots, setBookedSlots] = useState<string[]>(["12:00"]);
  const [customerName, setCustomerName] = useState<string>("");
  const [customerPhone, setCustomerPhone] = useState<string>("");
  const [comment, setComment] = useState<string>("");
  const [theme, setTheme] = useState<"light" | "dark">("light");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<BookingResult | null>(null);
  const [inTelegram, setInTelegram] = useState(false);

  useEffect(() => {
    const tg = getTelegramWebApp();
    if (tg && tg.initData) {
      setInTelegram(true);
      tg.ready();
      tg.expand();
      if (tg.colorScheme === "dark") setTheme("dark");
      if (tg.initDataUnsafe?.user?.first_name) {
        setCustomerName(tg.initDataUnsafe.user.first_name);
      }
    }
    fetch("/api/catalog")
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.services?.length) setServices(data.services);
        if (data?.addons?.length) setAddons(data.addons);
      })
      .catch(() => {
        // Standalone GitHub Pages preview mode
      });
  }, []);

  useEffect(() => {
    fetch(`/api/slots/${selectedDate}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data?.slots) {
          const busy = data.slots
            .filter((s: { time: string; available: boolean }) => !s.available)
            .map((s: { time: string }) => s.time);
          setBookedSlots(busy);
        }
      })
      .catch(() => {
        // Keep demo busy slot in preview mode
      });
  }, [selectedDate]);

  const activeService = useMemo(
    () => services.find((s) => s.id === selectedServiceId) ?? services[0],
    [services, selectedServiceId]
  );

  const totals = useMemo(() => {
    const addonObjs = addons.filter((a) => selectedAddons.includes(a.id));
    return {
      price: activeService.price_rub + addonObjs.reduce((acc, a) => acc + a.price_rub, 0),
      duration: activeService.duration_min + addonObjs.reduce((acc, a) => acc + a.duration_min, 0),
      addonTitles: addonObjs.map((a) => a.title),
    };
  }, [activeService, addons, selectedAddons]);

  const toggleAddon = (id: string) => {
    haptic("light");
    setSelectedAddons((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (customerName.trim().length < 2 || customerPhone.trim().length < 6) {
      setErrorMsg("Укажите имя (от 2 букв) и номер телефона.");
      return;
    }
    setSubmitting(true);
    haptic("medium");

    const reqBody = {
      service_id: activeService.id,
      addon_ids: selectedAddons,
      booking_date: selectedDate,
      time_slot: selectedSlot,
      customer_name: customerName.trim(),
      customer_phone: customerPhone.trim(),
      comment: comment.trim(),
    };

    try {
      const tg = getTelegramWebApp();
      const resp = await fetch("/api/bookings", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(tg?.initData ? { "X-Telegram-Init-Data": tg.initData } : {}),
        },
        body: JSON.stringify(reqBody),
      });
      if (resp.status === 409) {
        setErrorMsg("Этот слот уже занят. Выберите другое время.");
        setBookedSlots((prev) => [...new Set([...prev, selectedSlot])]);
        return;
      }
      if (!resp.ok) throw new Error("API unavailable");
      const data = await resp.json();
      setBookedSlots((prev) => [...new Set([...prev, selectedSlot])]);
      setResult({
        booking_id: data.booking.id,
        service_title: data.booking.service_title,
        booking_date: data.booking.booking_date,
        time_slot: data.booking.time_slot,
        total_price_rub: data.booking.total_price_rub,
        duration_min: data.booking.duration_min,
        webhook_payload: data.webhook_payload,
        mode: "api",
      });
    } catch {
      const demoPayload = {
        event: "booking.created",
        source: "telegram_mini_app",
        booking_id: Math.floor(1000 + Math.random() * 9000),
        service: {
          id: activeService.id,
          title: activeService.title,
          addons: totals.addonTitles,
          duration_min: totals.duration,
          total_price_rub: totals.price,
        },
        schedule: { date: selectedDate, time_slot: selectedSlot },
        customer: {
          name: customerName.trim(),
          phone: customerPhone.trim(),
          comment: comment.trim(),
        },
      };
      setBookedSlots((prev) => [...new Set([...prev, selectedSlot])]);
      setResult({
        booking_id: demoPayload.booking_id,
        service_title: activeService.title,
        booking_date: selectedDate,
        time_slot: selectedSlot,
        total_price_rub: totals.price,
        duration_min: totals.duration,
        webhook_payload: demoPayload,
        mode: "demo",
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className={`shell ${theme}`}>
      <header className="topbar">
        <div>
          <span className="eyebrow">
            {inTelegram ? "TELEGRAM WEBAPP · LIVE" : "TELEGRAM MINI APP · INTERACTIVE DEMO"}
          </span>
          <h1>PulseBook</h1>
        </div>
        <button
          type="button"
          className="theme-btn"
          onClick={() => setTheme((t) => (t === "light" ? "dark" : "light"))}
        >
          {theme === "light" ? "Тёмная тема" : "Светлая тема"}
        </button>
      </header>

      <main className="content">
        <section className="card">
          <div className="section-head">
            <span className="step">01</span>
            <h2>Выберите услугу</h2>
          </div>
          <div className="service-grid">
            {services.map((srv) => {
              const active = srv.id === activeService.id;
              return (
                <button
                  type="button"
                  key={srv.id}
                  className={`service-item ${active ? "active" : ""}`}
                  onClick={() => {
                    haptic("light");
                    setSelectedServiceId(srv.id);
                  }}
                >
                  <div className="service-top">
                    <span className="pill">{srv.category}</span>
                    <span className="price">{srv.price_rub.toLocaleString("ru-RU")} ₽</span>
                  </div>
                  <strong>{srv.title}</strong>
                  <p>{srv.summary}</p>
                  <span className="meta">~{srv.duration_min} мин</span>
                </button>
              );
            })}
          </div>
        </section>

        <section className="card">
          <div className="section-head">
            <span className="step">02</span>
            <h2>Дополнительные опции</h2>
          </div>
          <div className="addon-list">
            {addons.map((addon) => {
              const checked = selectedAddons.includes(addon.id);
              return (
                <label key={addon.id} className={`addon-row ${checked ? "checked" : ""}`}>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleAddon(addon.id)}
                  />
                  <span>{addon.title}</span>
                  <strong>+{addon.price_rub.toLocaleString("ru-RU")} ₽</strong>
                </label>
              );
            })}
          </div>
        </section>

        <section className="card">
          <div className="section-head">
            <span className="step">03</span>
            <h2>Дата и свободный слот</h2>
          </div>
          <div className="date-row">
            {days.map((d) => (
              <button
                type="button"
                key={d.iso}
                className={`chip ${selectedDate === d.iso ? "active" : ""}`}
                onClick={() => {
                  haptic("light");
                  setSelectedDate(d.iso);
                }}
              >
                {d.label}
              </button>
            ))}
          </div>
          <div className="slot-grid">
            {ALL_SLOTS.map((slot) => {
              const busy = bookedSlots.includes(slot);
              const active = selectedSlot === slot && !busy;
              return (
                <button
                  type="button"
                  key={slot}
                  disabled={busy}
                  className={`slot-btn ${active ? "active" : ""} ${busy ? "busy" : ""}`}
                  onClick={() => {
                    haptic("light");
                    setSelectedSlot(slot);
                  }}
                >
                  {slot} {busy ? "· занят" : ""}
                </button>
              );
            })}
          </div>
        </section>

        <form className="card" onSubmit={handleSubmit}>
          <div className="section-head">
            <span className="step">04</span>
            <h2>Подтверждение записи</h2>
          </div>
          <div className="form-grid">
            <input
              type="text"
              placeholder="Ваше имя"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              required
            />
            <input
              type="tel"
              placeholder="+7 (999) 123-45-67"
              value={customerPhone}
              onChange={(e) => setCustomerPhone(e.target.value)}
              required
            />
          </div>
          <input
            type="text"
            className="full-input"
            placeholder="Комментарий (марка авто, пожелания)"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />

          {errorMsg && <div className="error-box">{errorMsg}</div>}

          <div className="summary-bar">
            <div>
              <span className="meta">
                Итого · {Math.floor(totals.duration / 60)} ч {totals.duration % 60} мин
              </span>
              <div className="total-price">{totals.price.toLocaleString("ru-RU")} ₽</div>
            </div>
            <button type="submit" className="submit-btn" disabled={submitting}>
              {submitting ? "Отправка..." : "Записаться"}
            </button>
          </div>
        </form>

        {result && (
          <section className="card result-card">
            <div className="section-head">
              <span className="step">OK</span>
              <h2>Запись #{result.booking_id} подтверждена</h2>
            </div>
            <p className="result-meta">
              {result.service_title} · {result.booking_date} в {result.time_slot} ·{" "}
              <strong>{result.total_price_rub.toLocaleString("ru-RU")} ₽</strong> (
              {result.mode === "api" ? "FastAPI + SQLite" : "Demo preview"})
            </p>
            <div className="payload-label">CRM / n8n Webhook JSON Payload:</div>
            <pre className="payload-box">{JSON.stringify(result.webhook_payload, null, 2)}</pre>
          </section>
        )}
      </main>
    </div>
  );
}
