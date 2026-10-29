"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { VERSIONS } from "./content";
import "./version-bar.css";

/** Служебная панель сравнения версий. Клавиши 1–5 переключают версии. */
export default function VersionBar() {
  const pathname = usePathname();
  const router = useRouter();
  const [framed, setFramed] = useState(false);
  // Если открыта русская версия, цифры ведут в русские версии там, где они есть.
  const inRu = pathname.endsWith("/ru");
  const target = (v: (typeof VERSIONS)[number]) => ("ru" in v && inRu ? v.ru : v.href);

  useEffect(() => {
    // Внутри превью на странице All 5 панель и клавиши не нужны.
    if (window.self !== window.top) {
      setFramed(true);
      return;
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.metaKey || e.ctrlKey || e.altKey || e.isComposing) return;
      // Событие может прийти от окна, а не от элемента — тогда closest нет.
      const el = e.target instanceof Element ? e.target : null;
      if (el?.closest("input, textarea, select, [contenteditable='true']")) return;
      const n = Number(e.key);
      const version = VERSIONS.find((v) => v.n === n);
      if (version) router.push("ru" in version && inRu ? version.ru : version.href);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [router, inRu]);

  if (framed) return null;

  return (
    <nav className="lab-bar" aria-label="Design versions">
      <ol className="lab-bar-list">
        {VERSIONS.map((v) => (
          <li key={v.n}>
            <Link
              href={target(v)}
              className="lab-bar-item"
              aria-current={pathname === target(v) ? "page" : undefined}
              title={`Reference: ${v.reference}`}
            >
              <span className="lab-bar-n">{v.n}</span>
              <span className="lab-bar-name">{v.name}</span>
            </Link>
          </li>
        ))}
      </ol>
      <div className="lab-bar-end">
        <Link href="/all" className="lab-bar-all" aria-current={pathname === "/all" ? "page" : undefined}>
          All 5
        </Link>
        <span className="lab-bar-keys">keys 1–5</span>
      </div>
    </nav>
  );
}
