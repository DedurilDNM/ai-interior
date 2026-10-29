"use client";

import type { Lang } from "@/components/lab/content";
import ScrollAssembly from "@/components/lab/ScrollAssembly";

import { COPY } from "./copy";

export default function Assembly({ lang }: { lang: Lang }) {
  const t = COPY[lang].assembly;

  return (
    <ScrollAssembly
      label={t.alt}
      className="v5-assembly"
      pinClassName="v5-assembly-pin"
      stageClassName="v5-assembly-stage"
      fill={0.82}
    >
      {(step) => (
        <>
          <div className="v5-assembly-guides" aria-hidden="true">
            <i />
            <i />
            <i />
          </div>
          <div className="v5-assembly-coords" aria-hidden="true">
            <span className="v5-c-tl">[0,0]</span>
            <span className="v5-c-tr">[1440,0]</span>
            <span className="v5-c-bl">
              [t <span data-progress>0</span>%]
            </span>
            <span className="v5-c-br">
              [{lang === "ru" ? "кадр" : "frame"} <span data-frame>001</span>/078]
            </span>
          </div>
          <ol className="v5-assembly-notes" aria-live="polite">
            {t.notes.map((note, i) => (
              <li key={note.n} data-on={i === step}>
                <span className="v5-note-n">[{note.n}]</span>
                <span>{note.text}</span>
              </li>
            ))}
          </ol>
        </>
      )}
    </ScrollAssembly>
  );
}
