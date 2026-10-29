import type { Lang } from "@/components/lab/content";
import { glue } from "@/components/lab/typography";

export type V3Copy = {
  meta: { title: string; description: string };
  top: { how: string; signIn: string };
  hero: {
    words: [string, string, string, string];
    line: string;
    upload: { label: string; a: string; b: string };
    send: { label: string; a: string; b: string };
  };
  assembly: {
    alt: string;
    steps: Array<{ label: string; line: string }>;
    frame: string;
    unit: { label: string; text: string };
  };
  problem: {
    giant: [string, string, string];
    left: { label: string; text: string };
    center: string;
    right: { label: string; text: string };
  };
  how: {
    head: [string, string, string, string];
    steps: Array<{ label: string; title: string; text: string }>;
  };
  finish: {
    section: string;
    group: string;
    alt: (name: string) => string;
    left: { label: string; text: string };
    right: { label: string; text: string };
  };
  gets: {
    heading: string;
    items: string[];
    left: { label: string; text: string };
    center: string;
    right: { label: string; text: string };
  };
  close: {
    title: string;
    left: { label: string; text: string };
    right: { label: string };
  };
  lang: { to: string; other: Lang; label: string };
};

const en: V3Copy = {
  meta: {
    title: "AXON — Poster",
    description: "AXON turns the floor plan you already have into a 3D apartment your buyer can walk through.",
  },
  top: { how: "How it works", signIn: "Sign in" },
  hero: {
    words: ["Plan", "in.", "Rooms", "out."],
    line: "Floor plans become 3D apartments your buyer can walk through.",
    upload: { label: "Upload", a: "PDF, JPG or PNG", b: "First plan free" },
    send: { label: "Send", a: "A link that opens", b: "on a phone" },
  },
  assembly: {
    alt: "A floor plan assembling into a furnished 3D apartment as you scroll",
    steps: [
      { label: "Plan", line: "A flat plan comes in." },
      { label: "Walls", line: "Walls, doors and windows take their places." },
      { label: "Rooms", line: "An apartment comes out. Furnished." },
    ],
    frame: "Frame",
    unit: { label: "Sample unit", text: "One apartment, 78 frames" },
  },
  problem: {
    giant: ["Your buyer", "can’t read", "a floor plan."],
    left: { label: "The problem", text: "Lines and arcs don’t sell apartments" },
    center: "Show them the rooms.",
    right: { label: "The fix", text: "AXON builds them from your plan" },
  },
  how: {
    head: ["Three", "steps.", "Zero", "modellers."],
    steps: [
      { label: "Upload", title: "Drop the plan", text: "PDF, JPG or PNG. Sales layout or technical drawing." },
      {
        label: "Check",
        title: "Confirm the walls",
        text: "AXON marks walls, doors and windows. You fix a miss in about a minute.",
      },
      { label: "Send", title: "Share the link", text: "It opens on a phone or a laptop. Nothing to install." },
    ],
  },
  finish: {
    section: "Finishes",
    group: "Choose a finish",
    alt: (name) => `The sample apartment in the ${name} finish`,
    left: { label: "Same plan", text: "Same camera, same walls" },
    right: { label: "Buyer picks", text: "The one they would move into" },
  },
  gets: {
    heading: "What your buyer gets",
    items: ["A link, not a file.", "A walk through every room.", "Three finishes, one layout.", "Opens on a phone."],
    left: { label: "For developers", text: "Send it with the price" },
    center: "Bought off-plan? See it before the keys.",
    right: { label: "For buyers", text: "Upload the plan from your contract" },
  },
  close: {
    title: "Send an apartment, not a PDF.",
    left: { label: "AXON", text: "Plan in, rooms out" },
    right: { label: "Account" },
  },
  // Код языка латиницей: в Archivo нет кириллицы, и слово «Рус» подменилось бы
  // системным шрифтом прямо в шапке плаката.
  lang: { to: "/v3/ru", other: "ru", label: "RU" },
};

const g = glue.ru;

const ru: V3Copy = {
  meta: {
    title: "AXON — Плакат",
    description: "AXON превращает обычную планировку в квартиру, по которой покупатель может пройти.",
  },
  top: { how: "Как это работает", signIn: "Войти" },
  hero: {
    words: ["Был", "план.", "Стала", "квартира."],
    line: g("Планировка становится квартирой, по которой можно пройти."),
    upload: { label: "Загрузка", a: "PDF, JPG или PNG", b: "Первый план бесплатно" },
    send: { label: "Отправка", a: "Ссылка, которая", b: "откроется на телефоне" },
  },
  assembly: {
    alt: "Плоская планировка собирается в обставленную 3D-квартиру по мере прокрутки",
    steps: [
      { label: "План", line: g("Заходит плоский план.") },
      { label: "Стены", line: g("Стены, двери и окна встают по местам.") },
      { label: "Комнаты", line: g("Выходит квартира. С мебелью.") },
    ],
    frame: "Кадр",
    unit: { label: "Образец", text: g("Одна квартира, 78 кадров") },
  },
  problem: {
    giant: ["Покупатель", "не читает", "чертёж."],
    left: { label: "Проблема", text: g("Линии и дуги не продают квартиры") },
    center: "Покажите комнаты.",
    right: { label: "Решение", text: g("AXON строит их из вашего плана") },
  },
  how: {
    head: ["Три", "шага.", "Ноль", "моделлеров."],
    steps: [
      {
        label: "Загрузка",
        title: "Отдайте план",
        text: g("PDF, JPG или PNG. Продажная планировка или технический чертёж."),
      },
      {
        label: "Проверка",
        title: "Подтвердите стены",
        text: g("AXON размечает стены, двери и окна. Поправить промах — около минуты."),
      },
      {
        label: "Отправка",
        title: "Дайте ссылку",
        text: g("Откроется на телефоне и на ноутбуке. Ставить нечего."),
      },
    ],
  },
  finish: {
    section: "Отделки",
    group: "Выберите отделку",
    alt: (name) => `Демо-квартира в отделке «${name}»`,
    left: { label: "Тот же план", text: g("Та же камера, те же стены") },
    right: { label: "Выбор покупателя", text: g("Тот, в который он бы въехал") },
  },
  gets: {
    heading: "Что получает покупатель",
    items: [
      "Ссылка, а не файл.",
      "Проход по всем комнатам.",
      "Три отделки, одна планировка.",
      "Открывается на телефоне.",
    ].map(g),
    left: { label: "Застройщику", text: g("Отправьте вместе с ценой") },
    center: g("Купили на котловане? Посмотрите до ключей."),
    right: { label: "Покупателю", text: g("Загрузите план из договора") },
  },
  close: {
    title: g("Отправьте квартиру, а не PDF."),
    left: { label: "AXON", text: g("Был план — стала квартира") },
    right: { label: "Аккаунт" },
  },
  lang: { to: "/v3", other: "en", label: "EN" },
};

export const COPY: Record<Lang, V3Copy> = { en, ru };
