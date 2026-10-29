import type { ReactNode } from "react";

/* Детали листа чертежа: растровые горы, рамка с засечками,
   карточка-замечание и стрелка в отдельной ячейке. */

function rng(seed: number) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function ridge(seed: number, base: number, amp: number, steps = 26) {
  const rand = rng(seed);
  const pts: string[] = ["M0 400"];
  let y = base;
  for (let i = 0; i <= steps; i++) {
    const x = (i / steps) * 1000;
    y = Math.max(40, Math.min(360, y + (rand() - 0.5) * amp));
    pts.push(`L${Math.round(x)} ${Math.round(y)}`);
  }
  pts.push("L1000 400 Z");
  return pts.join(" ");
}

/** Горы полутоновым растром — фон чертёжного листа. */
export function Terrain({ className = "" }: { className?: string }) {
  return (
    <svg className={`v5-terrain ${className}`} viewBox="0 0 1000 400" preserveAspectRatio="none" aria-hidden="true">
      <defs>
        {[
          { id: "v5-dots-far", r: 1.1, gap: 7, o: 0.5 },
          { id: "v5-dots-mid", r: 1.7, gap: 8, o: 0.72 },
          { id: "v5-dots-near", r: 2.5, gap: 9, o: 0.9 },
        ].map((p) => (
          <pattern key={p.id} id={p.id} width={p.gap} height={p.gap} patternUnits="userSpaceOnUse">
            <circle cx={p.gap / 2} cy={p.gap / 2} r={p.r} fill="#47443d" opacity={p.o} />
          </pattern>
        ))}
      </defs>
      <path d={ridge(7, 210, 90)} fill="url(#v5-dots-far)" />
      <path d={ridge(21, 270, 110)} fill="url(#v5-dots-mid)" />
      <path d={ridge(34, 330, 90)} fill="url(#v5-dots-near)" />
    </svg>
  );
}

/** Рамка листа с засечками по краям. */
export function SheetFrame({ children, className = "" }: { children?: ReactNode; className?: string }) {
  return (
    <div className={`v5-sheet ${className}`}>
      <span className="v5-ticks v5-ticks-top" aria-hidden="true" />
      <span className="v5-ticks v5-ticks-bottom" aria-hidden="true" />
      <span className="v5-ticks v5-ticks-left" aria-hidden="true" />
      <span className="v5-ticks v5-ticks-right" aria-hidden="true" />
      {children}
    </div>
  );
}

/** Замечание на чертеже: код, заголовок, пояснение. */
export function Callout({ code, title, children }: { code: string; title: string; children: ReactNode }) {
  return (
    <aside className="v5-callout">
      <p className="v5-callout-code">{code}</p>
      <p className="v5-callout-title">{title}</p>
      <p className="v5-callout-text">{children}</p>
    </aside>
  );
}

export function Arrow() {
  return (
    <svg className="v5-arrow" viewBox="0 0 24 12" aria-hidden="true">
      <path d="M0 6 H21 M15.5 1 L21 6 L15.5 11" />
    </svg>
  );
}

/** Крестик совмещения, как на печатном листе. */
export function RegMark({ className = "" }: { className?: string }) {
  return (
    <svg className={`v5-reg ${className}`} viewBox="0 0 16 16" aria-hidden="true">
      <path d="M8 0 V16 M0 8 H16" />
      <circle cx="8" cy="8" r="4.2" />
    </svg>
  );
}
