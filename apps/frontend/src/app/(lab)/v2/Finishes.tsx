"use client";

import { useState } from "react";

import { FINISHES, type FinishSlug, finishSrc, finishSrcSet } from "@/components/lab/content";

export default function Finishes() {
  const [active, setActive] = useState<FinishSlug>("scandi");
  const index = FINISHES.findIndex((f) => f.slug === active);

  return (
    <div className="v2-finishes">
      <div className="v2-finish-list" role="group" aria-label="Choose a finish">
        {FINISHES.map((f, i) => (
          <button
            key={f.slug}
            type="button"
            className="v2-finish-btn"
            aria-pressed={active === f.slug}
            onClick={() => setActive(f.slug)}
          >
            <span className="v2-finish-num">{["I", "II", "III"][i]}</span>
            <span className="v2-finish-name">{f.name}</span>
          </button>
        ))}
        <p className="v2-finish-note" aria-live="polite">
          <span className="v2-square" aria-hidden="true" />
          {FINISHES[index].note}
        </p>
      </div>
      <figure className="v2-finish-plate" data-rules>
        <span className="v2-corner v2-corner-tl">Finish {["I", "II", "III"][index]}</span>
        <span className="v2-corner v2-corner-tr">Same plan, same camera</span>
        {FINISHES.map((f) => (
          <img
            key={f.slug}
            src={finishSrc(f.slug)}
            srcSet={finishSrcSet(f.slug)}
            sizes="(max-width: 900px) 100vw, 60vw"
            alt={`The sample apartment in the ${f.name} finish`}
            data-on={active === f.slug}
            loading={f.slug === "scandi" ? "eager" : "lazy"}
          />
        ))}
        <i className="v2-rule v2-rule-h v2-plate-top" />
        <i className="v2-rule v2-rule-v v2-plate-left" />
      </figure>
    </div>
  );
}
