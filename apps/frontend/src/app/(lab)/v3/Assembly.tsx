"use client";

import type { Lang } from "@/components/lab/content";
import ScrollAssembly from "@/components/lab/ScrollAssembly";

import { COPY } from "./copy";
import { Paren } from "./parts";

export default function Assembly({ lang }: { lang: Lang }) {
  const t = COPY[lang].assembly;

  return (
    <ScrollAssembly
      label={t.alt}
      className="v3-assembly"
      pinClassName="v3-assembly-pin"
      stageClassName="v3-assembly-stage"
      from="#244a53"
      to="#6e1a08"
      fill={0.8}
    >
      {(step) => (
        <>
          <ol className="v3-steps">
            {t.steps.map((s, i) => (
              <li key={s.label} data-on={i === step} aria-current={i === step ? "step" : undefined}>
                <span className="v3-steps-n">( {i + 1} )</span>
                <span className="v3-steps-label">{s.label}</span>
              </li>
            ))}
          </ol>
          <p className="v3-step-line" aria-live="polite">
            {t.steps[step].line}
          </p>
          <div className="v3-poster-foot v3-assembly-foot">
            <Paren label={t.frame}>
              <span data-frame>001</span> / 078
            </Paren>
            <Paren label={t.unit.label}>{t.unit.text}</Paren>
          </div>
        </>
      )}
    </ScrollAssembly>
  );
}
