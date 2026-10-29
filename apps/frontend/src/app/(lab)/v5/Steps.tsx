"use client";

import { useState } from "react";

import type { Lang } from "@/components/lab/content";
import PlanDrawing from "@/components/lab/PlanDrawing";

import { COPY } from "./copy";
import { Callout } from "./parts";

export default function Steps({ lang }: { lang: Lang }) {
  const [active, setActive] = useState(0);
  const t = COPY[lang].how;
  const step = t.steps[active];

  return (
    <div className="v5-steps">
      <div className="v5-tabs" role="tablist" aria-label={t.tabsLabel}>
        {t.steps.map((s, i) => (
          <button
            key={s.n}
            type="button"
            role="tab"
            id={`v5-tab-${s.n}`}
            aria-selected={i === active}
            aria-controls={`v5-panel-${s.n}`}
            tabIndex={i === active ? 0 : -1}
            className="v5-tab"
            onClick={() => setActive(i)}
            onKeyDown={(e) => {
              if (e.key === "ArrowRight") setActive((a) => (a + 1) % t.steps.length);
              if (e.key === "ArrowLeft") setActive((a) => (a - 1 + t.steps.length) % t.steps.length);
            }}
          >
            <span className="v5-tab-n">[{s.n}]</span>
            <span className="v5-tab-label">{s.tab}</span>
          </button>
        ))}
      </div>
      <div className="v5-panel" role="tabpanel" id={`v5-panel-${step.n}`} aria-labelledby={`v5-tab-${step.n}`}>
        <div className="v5-panel-copy">
          <h3>{step.title}</h3>
          <p>{step.text}</p>
          {active === 1 && (
            <Callout code={t.callout.code} title={t.callout.title}>
              {t.callout.text}
            </Callout>
          )}
        </div>
        <figure className="v5-panel-art">
          <PlanDrawing
            className="v5-plan"
            lang={lang}
            furniture={active > 0}
            detect={active === 1}
            route={active === 2}
            labels={active === 2}
            title={`${step.n}: ${step.title}`}
          />
          <figcaption>{t.sheetNo(active + 1)}</figcaption>
        </figure>
      </div>
    </div>
  );
}
