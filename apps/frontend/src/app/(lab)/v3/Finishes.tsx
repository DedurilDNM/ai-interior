"use client";

import { useState } from "react";

import { type FinishSlug, finishes, finishSrc, finishSrcSet, type Lang } from "@/components/lab/content";

import { COPY } from "./copy";
import { Paren } from "./parts";

/** Три отделки: выбор словами по ширине, смена картинки — резкой склейкой. */
export default function Finishes({ lang }: { lang: Lang }) {
  const [active, setActive] = useState<FinishSlug>("scandi");
  const list = finishes(lang);
  const t = COPY[lang].finish;
  const current = list.find((f) => f.slug === active)!;

  return (
    <>
      <div className="v3-poster-head v3-finish-head" role="group" aria-label={t.group}>
        {list.map((f) => (
          <button
            key={f.slug}
            type="button"
            className="v3-word-btn"
            aria-pressed={active === f.slug}
            onClick={() => setActive(f.slug)}
          >
            {f.name}
          </button>
        ))}
      </div>
      <div className="v3-finish-stage">
        {list.map((f) => (
          <img
            key={f.slug}
            src={finishSrc(f.slug)}
            srcSet={finishSrcSet(f.slug)}
            sizes="100vw"
            alt={t.alt(f.name)}
            hidden={active !== f.slug}
            loading={f.slug === "scandi" ? "eager" : "lazy"}
          />
        ))}
      </div>
      <div className="v3-poster-foot">
        <Paren label={t.left.label}>{t.left.text}</Paren>
        <p className="v3-foot-center" aria-live="polite">
          {current.note}
        </p>
        <Paren label={t.right.label}>{t.right.text}</Paren>
      </div>
    </>
  );
}
