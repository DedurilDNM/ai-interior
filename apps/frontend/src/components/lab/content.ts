export type Lang = "en" | "ru";

export const VERSIONS = [
  { n: 1, href: "/v1", name: "Case File", reference: "Mosby's Files" },
  { n: 2, href: "/v2", name: "Brochure", reference: "HousePlan" },
  { n: 3, href: "/v3", name: "Poster", reference: "Nine to Five Studio", ru: "/v3/ru" },
  { n: 4, href: "/v4", name: "Workshop", reference: "pur natur" },
  { n: 5, href: "/v5", name: "Drawing Set", reference: "Heron", ru: "/v5/ru" },
] as const;

export const CTA = { label: "Build the interior", href: "/projects/new" } as const;
export const SIGN_IN = { label: "Sign in", href: "/projects" } as const;

/** Кнопка и вход на двух языках. Русское название кнопки — не перевод,
 *  а та же мысль тем же числом слов: «создать интерьер». */
export const CTA_BY_LANG: Record<Lang, { label: string; href: string }> = {
  en: CTA,
  ru: { label: "Создать интерьер", href: CTA.href },
};

export const SIGN_IN_BY_LANG: Record<Lang, { label: string; href: string }> = {
  en: SIGN_IN,
  ru: { label: "Войти", href: SIGN_IN.href },
};

export const FINISHES = [
  { slug: "scandi", name: "Scandinavian", note: "Pale oak, white walls, linen and a green rug." },
  { slug: "loft", name: "Loft", note: "Brick, dark timber floors, cognac leather." },
  { slug: "minimalism", name: "Minimalism", note: "Stone floor, sage accents, nothing extra." },
] as const;

export type FinishSlug = (typeof FINISHES)[number]["slug"];

const FINISHES_RU: Array<{ slug: FinishSlug; name: string; note: string }> = [
  { slug: "scandi", name: "Скандинавский", note: "Светлый дуб, белые стены, лён и зелёный ковёр." },
  { slug: "loft", name: "Лофт", note: "Кирпич, тёмное дерево, кожа цвета коньяка." },
  { slug: "minimalism", name: "Минимализм", note: "Каменный пол, шалфейные акценты, ничего лишнего." },
];

/** Три отделки на нужном языке — порядок и slug общие, слова разные. */
export const finishes = (lang: Lang): ReadonlyArray<{ slug: FinishSlug; name: string; note: string }> =>
  lang === "ru" ? FINISHES_RU : FINISHES;

export const finishSrc = (slug: FinishSlug) => `/hero/styles/${slug}_w1920.webp`;
export const finishSrcSet = (slug: FinishSlug) =>
  `/hero/styles/${slug}_w1100.webp 1100w, /hero/styles/${slug}_w1920.webp 1920w`;

// Кадр собранной квартиры: тот же, что последний кадр сборки.
export const ASSEMBLED = "scandi" as const;
