import type { Metadata } from "next";
import { Golos_Text, Unbounded } from "next/font/google";
import "./globals.css";

const display = Unbounded({
  subsets: ["latin", "cyrillic"],
  variable: "--font-display",
  display: "swap",
});

const text = Golos_Text({
  subsets: ["latin", "cyrillic"],
  variable: "--font-text",
  display: "swap",
});

export const metadata: Metadata = {
  title: "AXON — планировка становится 3D-туром",
  description:
    "Загрузите план квартиры и получите ссылку на 3D-тур, которую можно отправить покупателю.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="ru" className={`${display.variable} ${text.variable}`}>
      <body>{children}</body>
    </html>
  );
}
