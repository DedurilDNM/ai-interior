"use client";

import { useState } from "react";

import { FINISHES, type FinishSlug, finishSrc, finishSrcSet } from "@/components/lab/content";

import { Paperclip } from "./parts";

const TILT: Record<number, number> = { 0: -2, 1: 7, 2: -9 };

/** Три полароида с отделками: выбранный ложится сверху и крупно. */
export default function FinishWall() {
  const [active, setActive] = useState<FinishSlug>("scandi");
  const order = [active, ...FINISHES.map((f) => f.slug).filter((s) => s !== active)];

  return (
    <div className="v1-wall">
      <div className="v1-wall-stack">
        {FINISHES.map((f) => {
          const place = order.indexOf(f.slug);
          return (
            <button
              key={f.slug}
              type="button"
              className="v1-polaroid"
              data-place={place}
              style={{ ["--tilt" as string]: `${TILT[place]}deg` }}
              aria-pressed={active === f.slug}
              aria-label={`Show the ${f.name} finish`}
              onClick={() => setActive(f.slug)}
            >
              {place === 0 && <Paperclip className="v1-polaroid-clip" />}
              <span className="v1-polaroid-photo">
                <img src={finishSrc(f.slug)} srcSet={finishSrcSet(f.slug)} sizes="(max-width: 760px) 80vw, 34vw" alt="" loading="lazy" />
              </span>
              <span className="v1-polaroid-caption">{f.name}</span>
            </button>
          );
        })}
      </div>
      <p className="v1-wall-note" aria-live="polite">
        {FINISHES.find((f) => f.slug === active)?.note}
      </p>
    </div>
  );
}
