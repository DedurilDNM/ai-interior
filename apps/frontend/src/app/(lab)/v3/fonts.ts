import { Archivo, Science_Gothic } from "next/font/google";

/** Английский плакат набран Archivo: ось ширины даёт узкие громкие заголовки
 *  и широкие подписи. У Archivo нет кириллицы, поэтому русский плакат набран
 *  Science Gothic — той же породы гротеск с осью ширины 50–200 и настоящей
 *  кириллицей, так что вся механика ширин сохраняется. */
export const archivo = Archivo({
  subsets: ["latin"],
  axes: ["wdth"],
  variable: "--v3-sans",
  display: "swap",
});

export const scienceGothic = Science_Gothic({
  subsets: ["cyrillic", "latin"],
  axes: ["wdth"],
  variable: "--v3-sans",
  display: "swap",
});

export const V3_FONT = { en: archivo, ru: scienceGothic } as const;
