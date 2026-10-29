export type Lang = "ru" | "en";

export const STYLE_SLUGS = ["scandi", "loft", "minimalism"] as const;
export type StyleSlug = (typeof STYLE_SLUGS)[number];

export const copy = {
  ru: {
    nav: { how: "Как это работает", styles: "Стили", pricing: "Тарифы" },
    signIn: "Войти",
    heroTitle: "Покупатель не читает чертёж. Покажите ему квартиру.",
    heroSub:
      "AXON собирает 3D-тур из обычной планировки. Загрузите план — получите ссылку, которую можно отправить клиенту.",
    heroCta: "Попробовать на своём плане",
    heroSecondary: "Посмотреть пример",
    captions: [
      "Всё начинается с плоской планировки",
      "Стены, окна и двери встают на места",
      "Квартира обставлена и готова к показу",
    ],
    stylesTitle: "Одна планировка, три интерьера",
    stylesLead:
      "Планировка та же, ракурс тот же — меняется только отделка. Клиент смотрит квартиру в том стиле, который ему ближе.",
    styleNames: {
      scandi: "Скандинавский",
      loft: "Лофт",
      minimalism: "Минимализм",
    } as Record<StyleSlug, string>,
    howTitle: "Три шага до готового тура",
    steps: [
      {
        h: "Загрузите план",
        p: "PDF, JPG или PNG. Подойдёт и маркетинговая планировка застройщика, и технический чертёж из проекта.",
      },
      {
        h: "Проверьте разметку",
        p: "AXON находит стены, двери и окна и показывает, что нашёл. Если где-то ошибся — поправьте прямо на плане. Обычно это минута работы.",
      },
      {
        h: "Отправьте ссылку",
        p: "Тур открывается в браузере на телефоне и на компьютере. Клиенту не нужно ничего скачивать и устанавливать.",
      },
    ],
    getTitle: "Что получает ваш покупатель",
    getItems: [
      {
        h: "Ссылку, а не файл",
        p: "Открывается сразу в браузере. Можно отправить в мессенджере вместе с ценой.",
      },
      {
        h: "Тур с телефона",
        p: "Квартиру можно рассмотреть со всех сторон пальцем, прямо в переписке с менеджером.",
      },
      {
        h: "Прогулку по комнатам",
        p: "Вид от первого лица: пройти из кухни в спальню и понять реальные расстояния.",
      },
      {
        h: "Выбор отделки",
        p: "Три стиля интерьера в одной планировке — покупатель примеряет квартиру на себя.",
      },
    ],
    pricingTitle: "Сначала попробуйте",
    plans: [
      {
        name: "Пробный",
        price: "0 ₽",
        note: "один план",
        featured: false,
        items: [
          "Полное качество, без ограничений по картинке",
          "Тур с вращением и осмотром сверху",
          "Три стиля отделки",
        ],
        cta: "Загрузить план",
      },
      {
        name: "Подписка",
        price: "4 900 ₽",
        note: "в месяц",
        featured: true,
        items: [
          "Планы без ограничений по количеству",
          "Прогулка по квартире от первого лица",
          "Ссылки для клиентов и статистика переходов",
          "Без логотипа AXON в туре",
        ],
        cta: "Начать с пробного плана",
      },
    ],
    footerTitle: "Работаете с потоком планировок?",
    footerLead:
      "Если у вас десятки квартир в корпусе, мы соберём туры на весь дом и подключим их к вашему сайту. Напишите, обсудим объём.",
    footerNote: "Пока показываем демо. Запуск — весной.",
  },

  en: {
    nav: { how: "How it works", styles: "Styles", pricing: "Pricing" },
    signIn: "Sign in",
    heroTitle: "Buyers can't read floor plans. Show them the apartment.",
    heroSub:
      "AXON builds a 3D tour from an ordinary floor plan. Upload the plan, get a link you can send to a client.",
    heroCta: "Try it on your plan",
    heroSecondary: "See an example",
    captions: [
      "It starts as a flat drawing",
      "Walls, windows and doors fall into place",
      "The apartment is furnished and ready to show",
    ],
    stylesTitle: "One layout, three interiors",
    stylesLead:
      "Same layout, same viewpoint — only the finish changes. Buyers see the apartment in the style that suits them.",
    styleNames: {
      scandi: "Scandinavian",
      loft: "Loft",
      minimalism: "Minimalism",
    } as Record<StyleSlug, string>,
    howTitle: "Three steps to a finished tour",
    steps: [
      {
        h: "Upload the plan",
        p: "PDF, JPG or PNG. Works with both a developer's sales layout and a technical drawing from the project files.",
      },
      {
        h: "Check the detection",
        p: "AXON finds walls, doors and windows, and shows you what it found. Fix anything it got wrong right on the plan — it usually takes a minute.",
      },
      {
        h: "Send the link",
        p: "The tour opens in a browser on phones and desktops. Nothing to download, nothing to install.",
      },
    ],
    getTitle: "What your buyer gets",
    getItems: [
      {
        h: "A link, not a file",
        p: "Opens straight in the browser. Send it in a chat along with the price.",
      },
      {
        h: "A tour on their phone",
        p: "They can turn the apartment around with a finger while messaging your sales team.",
      },
      {
        h: "A walk through the rooms",
        p: "First-person view: walk from the kitchen to the bedroom and feel the real distances.",
      },
      {
        h: "A choice of finish",
        p: "Three interior styles in one layout, so buyers can picture themselves living there.",
      },
    ],
    pricingTitle: "Start by trying it",
    plans: [
      {
        name: "Trial",
        price: "Free",
        note: "one plan",
        featured: false,
        items: [
          "Full render quality, nothing held back",
          "Orbit and overhead view",
          "All three interior styles",
        ],
        cta: "Upload a plan",
      },
      {
        name: "Subscription",
        price: "€59",
        note: "per month",
        featured: true,
        items: [
          "Unlimited plans",
          "First-person walkthrough",
          "Client links with visit stats",
          "No AXON badge in the tour",
        ],
        cta: "Start with a trial plan",
      },
    ],
    footerTitle: "Handling plans at volume?",
    footerLead:
      "If you have dozens of apartments in a building, we'll build tours for the whole block and wire them into your site. Write to us and tell us the volume.",
    footerNote: "Showing a demo for now. Launching in the spring.",
  },
} as const;

export type Copy = (typeof copy)[Lang];
