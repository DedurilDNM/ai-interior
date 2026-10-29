"use client";

import { useState } from "react";

import { FINISHES, type FinishSlug, finishSrc, finishSrcSet } from "@/components/lab/content";

const SPEC: Record<FinishSlug, string> = {
  scandi: "oak / white / linen",
  loft: "brick / dark timber / leather",
  minimalism: "stone / sage / white",
};

/** Каталог отделок: крупный просмотр и ряд образцов под ним. */
export default function Finishes() {
  const [active, setActive] = useState<FinishSlug>("scandi");
  const current = FINISHES.find((f) => f.slug === active)!;

  return (
    <div className="v4-catalogue">
      <figure className="v4-preview">
        <img
          src={finishSrc(active)}
          srcSet={finishSrcSet(active)}
          sizes="(max-width: 900px) 100vw, 70vw"
          alt={`The sample apartment in the ${current.name} finish`}
        />
        <figcaption>
          <span>{current.name.toLowerCase()}</span>
          <span>{current.note.toLowerCase()}</span>
        </figcaption>
      </figure>
      <div className="v4-swatches" role="group" aria-label="Choose a finish">
        {FINISHES.map((f) => (
          <button key={f.slug} type="button" className="v4-swatch" aria-pressed={active === f.slug} onClick={() => setActive(f.slug)}>
            <span className="v4-swatch-img">
              <img src={finishSrc(f.slug)} srcSet={finishSrcSet(f.slug)} sizes="240px" alt="" loading="lazy" />
            </span>
            <span className="v4-swatch-name">{f.name.toLowerCase()}</span>
            <span className="v4-swatch-spec">{SPEC[f.slug]}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
