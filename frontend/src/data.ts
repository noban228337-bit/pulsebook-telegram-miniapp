export interface ServiceItem {
  id: string;
  title: string;
  category: string;
  price_rub: number;
  duration_min: number;
  summary: string;
}

export interface AddonItem {
  id: string;
  title: string;
  price_rub: number;
  duration_min: number;
}

export const FALLBACK_SERVICES: ServiceItem[] = [
  {
    id: "detailing-express",
    title: "Экспресс-детейлинг кузова",
    category: "Кузов",
    price_rub: 4900,
    duration_min: 90,
    summary: "Двухфазная мойка, очистка дисков, кварцевый консервант и уборка салона.",
  },
  {
    id: "ceramic-pro",
    title: "Полировка + керамика 9H",
    category: "Защита",
    price_rub: 18500,
    duration_min: 240,
    summary: "Восстановительная полировка кузова и 2 слоя гидрофобного покрытия.",
  },
  {
    id: "interior-deep",
    title: "Глубокая химчистка салона",
    category: "Салон",
    price_rub: 8900,
    duration_min: 180,
    summary: "Деликатная чистка кожи/текстиля, озонирование и кондиционер кожи.",
  },
  {
    id: "noise-isolation",
    title: "Шумоизоляция арок и дверей",
    category: "Комфорт",
    price_rub: 14200,
    duration_min: 210,
    summary: "Трёхслойная вибро- и шумоизоляция с фотоотчётом каждого этапа.",
  },
];

export const FALLBACK_ADDONS: AddonItem[] = [
  { id: "antigrain", title: "Антидождь всех стёкол", price_rub: 1800, duration_min: 25 },
  { id: "engine-bay", title: "Деликатная мойка мотора", price_rub: 2200, duration_min: 35 },
  { id: "leather-care", title: "Защитный крем для кожи", price_rub: 1500, duration_min: 20 },
  { id: "ozone", title: "Озонирование салона", price_rub: 1200, duration_min: 20 },
];

export const ALL_SLOTS = ["10:00", "12:00", "14:00", "16:00", "18:00", "20:00"];
