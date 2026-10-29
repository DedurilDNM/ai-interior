import { Bodoni_Moda, Jost } from "next/font/google";

export const bodoni = Bodoni_Moda({
  subsets: ["latin"],
  axes: ["opsz"],
  style: ["normal"],
  variable: "--v2-didone",
  display: "swap",
});

export const jost = Jost({ subsets: ["latin"], variable: "--v2-sans", display: "swap" });
