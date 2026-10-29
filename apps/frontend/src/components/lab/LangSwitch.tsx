"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";

import type { Lang } from "./content";

type Props = {
  /** Куда ведёт переключатель: адрес второй языковой версии. */
  to: string;
  /** Язык, на который переключаем. */
  lang: Lang;
  className?: string;
  children: ReactNode;
};

const TITLE: Record<Lang, string> = {
  en: "Switch to English — key L",
  ru: "Перейти на русский — клавиша L",
};

/** Переключатель языка страницы. Вид задаёт сама версия, поведение общее:
 *  ссылка плюс клавиша L. Клавишу ловим по физической кнопке, чтобы она
 *  работала и на русской раскладке, где на ней «д». */
export default function LangSwitch({ to, lang, className = "", children }: Props) {
  const router = useRouter();

  useEffect(() => {
    // В превью на странице All 5 клавиши перехватывать не нужно.
    if (window.self !== window.top) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.code !== "KeyL" || e.metaKey || e.ctrlKey || e.altKey || e.isComposing) return;
      const target = e.target instanceof Element ? e.target : null;
      if (target?.closest("input, textarea, select, [contenteditable='true']")) return;
      router.push(to);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [router, to]);

  return (
    <Link href={to} hrefLang={lang} lang={lang} className={className} title={TITLE[lang]}>
      {children}
    </Link>
  );
}
