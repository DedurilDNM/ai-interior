import { Anton, Courier_Prime, EB_Garamond } from "next/font/google";

export const anton = Anton({ subsets: ["latin"], weight: "400", variable: "--v1-display", display: "swap" });

export const garamond = EB_Garamond({
  subsets: ["latin"],
  style: ["normal", "italic"],
  variable: "--v1-serif",
  display: "swap",
});

export const courier = Courier_Prime({
  subsets: ["latin"],
  weight: ["400", "700"],
  variable: "--v1-type",
  display: "swap",
});
