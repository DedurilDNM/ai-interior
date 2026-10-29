import type { Lang } from "@/components/lab/content";
import { glue } from "@/components/lab/typography";

export type V5Copy = {
  meta: { title: string; description: string };
  sheet: { no: string; signIn: string };
  hero: {
    title: string;
    lead: string;
    note: string;
    planTitle: string;
    caption: { d: string; dText: string; w: string; wText: string };
  };
  assembly: { alt: string; notes: Array<{ n: string; text: string }> };
  problem: {
    title: string;
    text: string;
    gets: Array<[string, string]>;
  };
  how: {
    title: string;
    tabsLabel: string;
    steps: Array<{ n: string; tab: string; title: string; text: string }>;
    callout: { code: string; title: string; text: string };
    sheetNo: (i: number) => string;
  };
  finish: {
    title: string;
    caption: string;
    head: [string, string, string];
    code: (n: number) => string;
    same: string;
    alt: (name: string) => string;
  };
  buyers: { title: string; text: string };
  close: { title: string };
  footer: { sheet: string };
  lang: { to: string; other: Lang; label: string };
};

const en: V5Copy = {
  meta: {
    title: "AXON — Drawing Set",
    description: "AXON turns the floor plan you already have into a 3D apartment your buyer can walk through.",
  },
  sheet: { no: "sheet a-001 / plan to interior", signIn: "Sign in" },
  hero: {
    title: "Your buyer can’t read this drawing",
    lead: "AXON reads it instead: walls, doors and windows off your own plan, built into an apartment they can walk through. You send a link.",
    note: "PDF, JPG or PNG. First plan free.",
    planTitle: "The sample apartment, read by AXON",
    caption: { d: "D2", dText: " door found on the hall wall — ", w: "W3", wText: " window found in bedroom 1" },
  },
  assembly: {
    alt: "A floor plan assembling into a furnished 3D apartment as you scroll",
    notes: [
      { n: "01", text: "Flat plan in" },
      { n: "02", text: "Walls, doors, windows placed" },
      { n: "03", text: "Rooms furnished" },
    ],
  },
  problem: {
    title: "A drawing is precise. It is not persuasive.",
    text: "You read a plan in seconds because you were trained to. Your buyer counts doors, guesses at square metres and waits for a show apartment. The drawing is not the problem — the translation is, and AXON does it from the file you already have.",
    gets: [
      ["A link", "sent like a price, opened in a browser"],
      ["Orbit and top-down", "the whole unit in one view"],
      ["A first-person walk", "kitchen to bedroom at eye level"],
      ["Three finishes", "one layout, three ways to live in it"],
    ],
  },
  how: {
    title: "Three steps on one sheet",
    tabsLabel: "How it works",
    steps: [
      {
        n: "01",
        tab: "Upload the plan",
        title: "Upload the plan you already have",
        text: "PDF, JPG or PNG. A sales layout or a technical sheet from the project set. Nothing to redraw, nothing to model.",
      },
      {
        n: "02",
        tab: "Check the reading",
        title: "Check what AXON read",
        text: "Every wall, door and window is marked on your own drawing. Correct a miss where you see it. This is the one step that needs a human, and it takes about a minute.",
      },
      {
        n: "03",
        tab: "Send the link",
        title: "Send the apartment as a link",
        text: "The tour opens in a browser on a phone or a laptop: orbit, look down from above, or walk the rooms from eye level.",
      },
    ],
    callout: {
      code: "D2 / W3",
      title: "Two openings to confirm",
      text: "AXON found a door on the hall wall and a window in bedroom 1. Confirm or move them on the drawing.",
    },
    sheetNo: (i) => `sheet a-00${i} / sample unit`,
  },
  finish: {
    title: "Finish schedule",
    caption: "Finish schedule",
    head: ["code", "finish", "materials"],
    code: (n) => `F-0${n}`,
    same: "same plan, same camera",
    alt: (name) => `The sample apartment in the ${name} finish`,
  },
  buyers: {
    title: "Bought off-plan? Walk it early.",
    text: "Upload the plan from your contract. Stand in the kitchen, look down the hall, try a finish, see where the sofa goes — months before the walls are up.",
  },
  close: { title: "Send an apartment, not a drawing." },
  footer: { sheet: "sheet a-001" },
  // Коды языков латиницей: в Schibsted Grotesk нет кириллицы, а в штампе
  // чертежа коды и так пишут латиницей.
  lang: { to: "/v5/ru", other: "ru", label: "ru" },
};

const g = glue.ru;

const ru: V5Copy = {
  meta: {
    title: "AXON — Чертёжный лист",
    description: "AXON превращает обычную планировку в квартиру, по которой покупатель может пройти.",
  },
  sheet: { no: "лист а-001 / план в интерьер", signIn: "Войти" },
  hero: {
    title: "Покупатель не прочтёт этот чертёж",
    lead: g(
      "AXON читает его вместо него: стены, двери и окна снимаются с вашего же плана и собираются в квартиру, по которой можно пройти. Вы отправляете ссылку.",
    ),
    note: "PDF, JPG или PNG. Первый план бесплатно.",
    planTitle: "Демо-квартира, прочитанная AXON",
    caption: { d: "Д2", dText: " дверь найдена в стене холла — ", w: "ОК3", wText: " окно найдено в спальне 1" },
  },
  assembly: {
    alt: "Плоская планировка собирается в обставленную 3D-квартиру по мере прокрутки",
    notes: [
      { n: "01", text: "Плоский план" },
      { n: "02", text: "Стены, двери, окна на местах" },
      { n: "03", text: "Комнаты обставлены" },
    ],
  },
  problem: {
    title: "Чертёж точен. Но он не убеждает.",
    text: g(
      "Вы читаете план за секунды, потому что вас этому учили. Покупатель считает двери, прикидывает метры и ждёт шоурум. Дело не в чертеже, а в переводе — и этот перевод AXON делает из файла, который у вас уже есть.",
    ),
    gets: [
      ["Ссылка", g("отправляется как цена, открывается в браузере")],
      ["Облёт и вид сверху", g("вся квартира одним взглядом")],
      ["Проход от первого лица", g("из кухни в спальню на уровне глаз")],
      ["Три отделки", g("одна планировка, три способа в ней жить")],
    ],
  },
  how: {
    title: "Три шага на одном листе",
    tabsLabel: "Как это работает",
    steps: [
      {
        n: "01",
        tab: "Загрузить план",
        title: "Загрузите план, который уже есть",
        text: g(
          "PDF, JPG или PNG. Продажная планировка или лист из проекта. Перечерчивать нечего, моделировать нечего.",
        ),
      },
      {
        n: "02",
        tab: "Проверить чтение",
        title: "Проверьте, что прочитал AXON",
        text: g(
          "Каждая стена, дверь и окно отмечены на вашем же чертеже. Промах поправляется там, где вы его увидели. Это единственный шаг, где нужен человек, и он занимает около минуты.",
        ),
      },
      {
        n: "03",
        tab: "Отправить ссылку",
        title: "Отправьте квартиру ссылкой",
        text: g(
          "Тур открывается в браузере на телефоне или ноутбуке: облёт, взгляд сверху или проход по комнатам с уровня глаз.",
        ),
      },
    ],
    callout: {
      code: "Д2 / ОК3",
      title: "Два проёма на подтверждение",
      text: g("AXON нашёл дверь в стене холла и окно в спальне 1. Подтвердите или сдвиньте их прямо на чертеже."),
    },
    sheetNo: (i) => `лист а-00${i} / демо-квартира`,
  },
  finish: {
    title: "Ведомость отделки",
    caption: "Ведомость отделки",
    head: ["код", "отделка", "материалы"],
    code: (n) => `ОТД-0${n}`,
    same: "тот же план, та же камера",
    alt: (name) => `Демо-квартира в отделке «${name}»`,
  },
  buyers: {
    title: "Купили на котловане? Пройдите заранее.",
    text: g(
      "Загрузите план из договора. Встаньте на кухне, посмотрите вдоль холла, примерьте отделку, поймите, куда встанет диван, — за месяцы до того, как поднимут стены.",
    ),
  },
  close: { title: g("Отправьте квартиру, а не чертёж.") },
  footer: { sheet: "лист а-001" },
  lang: { to: "/v5", other: "en", label: "en" },
};

export const COPY: Record<Lang, V5Copy> = { en, ru };
