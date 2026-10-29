import { Fragment_Mono, Golos_Text, PT_Mono, Schibsted_Grotesk } from "next/font/google";

/* У Schibsted Grotesk и Fragment Mono нет кириллицы. Русский лист набран
   парой, сделанной для русского технического текста: Golos Text для
   заголовков и Ф-ПТ Моно для отметок, координат и ведомости — это тот самый
   моноширинный шрифт, которым набирают чертёжные штампы и формы. */

export const grotesk = Schibsted_Grotesk({ subsets: ["latin"], variable: "--v5-sans", display: "swap" });

export const fragment = Fragment_Mono({ subsets: ["latin"], weight: "400", variable: "--v5-mono", display: "swap" });

export const golos = Golos_Text({ subsets: ["cyrillic", "latin"], variable: "--v5-sans", display: "swap" });

export const ptMono = PT_Mono({ subsets: ["cyrillic", "latin"], weight: "400", variable: "--v5-mono", display: "swap" });

export const V5_FONT = {
  en: [grotesk, fragment],
  ru: [golos, ptMono],
} as const;

export const v5FontClass = (lang: "en" | "ru") => V5_FONT[lang].map((f) => f.variable).join(" ");
