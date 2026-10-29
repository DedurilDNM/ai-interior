"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";

import { VERSIONS } from "./content";
import "./all-versions.css";

const FRAME_W = 1440;
const FRAME_H = 900;

/** Живые превью первых экранов всех версий в одном окне. */
export default function AllVersions() {
  const gridRef = useRef<HTMLOListElement>(null);

  useEffect(() => {
    const grid = gridRef.current;
    if (!grid) return;
    // Считаем масштаб сразу, а не только по событию: наблюдатель размера
    // срабатывает не в каждом окружении.
    const fit = () => {
      grid.querySelectorAll<HTMLElement>(".lab-all-frame").forEach((el) => {
        el.style.setProperty("--s", String(el.clientWidth / FRAME_W));
      });
    };
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(grid);
    window.addEventListener("resize", fit);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", fit);
    };
  }, []);

  return (
    <main className="lab-all">
      <h1 className="lab-all-title">Five directions, one product</h1>
      <p className="lab-all-lead">
        Same promise, same buttons, same assembly sequence. Open one, or press 1–5 anywhere. Versions 3 and 5 also
        have a Russian cut — the <kbd>L</kbd> key switches the language inside them.
      </p>
      <ol className="lab-all-grid" ref={gridRef}>
        {VERSIONS.map((v) => (
          <li key={v.n} className="lab-all-card">
            <Link href={v.href} className="lab-all-link" aria-label={`Version ${v.n}: ${v.name}`}>
              <div className="lab-all-frame" style={{ aspectRatio: `${FRAME_W} / ${FRAME_H}` }}>
                <iframe
                  src={v.href}
                  title={`Version ${v.n}: ${v.name}`}
                  width={FRAME_W}
                  height={FRAME_H}
                  loading="lazy"
                  tabIndex={-1}
                  aria-hidden="true"
                />
              </div>
            </Link>
            <div className="lab-all-meta">
              <Link href={v.href} className="lab-all-title-link">
                <span className="lab-all-n">{v.n}</span>
                <span className="lab-all-name">{v.name}</span>
              </Link>
              <span className="lab-all-ref">after {v.reference}</span>
              {"ru" in v && (
                <Link href={v.ru} className="lab-all-ru" hrefLang="ru" lang="ru">
                  рус
                </Link>
              )}
            </div>
          </li>
        ))}
      </ol>
    </main>
  );
}
