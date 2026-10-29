"use client";

import { useState } from "react";

import { type FinishSlug, finishes, finishSrc, finishSrcSet, type Lang } from "@/components/lab/content";

import { COPY } from "./copy";

const NUMBER: Record<FinishSlug, number> = { scandi: 1, loft: 2, minimalism: 3 };

/** Ведомость отделок: строка выбирается, лист справа перерисовывается. */
export default function Schedule({ lang }: { lang: Lang }) {
  const [active, setActive] = useState<FinishSlug>("scandi");
  const t = COPY[lang].finish;
  const list = finishes(lang);
  const current = list.find((f) => f.slug === active)!;

  return (
    <div className="v5-schedule">
      <table className="v5-table">
        <caption className="v5-sr">{t.caption}</caption>
        <thead>
          <tr>
            {t.head.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {list.map((f) => (
            <tr key={f.slug} data-on={active === f.slug}>
              <td>{t.code(NUMBER[f.slug])}</td>
              <td>
                <button type="button" aria-pressed={active === f.slug} onClick={() => setActive(f.slug)}>
                  {f.name}
                </button>
              </td>
              <td>{f.note}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <figure className="v5-schedule-sheet">
        <img
          src={finishSrc(active)}
          srcSet={finishSrcSet(active)}
          sizes="(max-width: 900px) 100vw, 58vw"
          alt={t.alt(current.name)}
        />
        <figcaption>
          <span>{t.code(NUMBER[active])}</span>
          <span>{t.same}</span>
        </figcaption>
      </figure>
    </div>
  );
}
