import type { CSSProperties, ReactNode } from "react";

/** Подпись в скобках, как на плакате: «( UPLOAD )» и под ней текст. */
export function Paren({ label, children, className = "" }: { label: string; children?: ReactNode; className?: string }) {
  return (
    <div className={`v3-paren ${className}`}>
      <span className="v3-paren-label">( {label} )</span>
      {children && <span className="v3-paren-text">{children}</span>}
    </div>
  );
}

const BARS: Array<{ x: number; y: number; w: number; h: number; d: number }> = [
  { x: 0, y: 0, w: 40, h: 240, d: 0 },
  { x: 200, y: 0, w: 40, h: 240, d: 1 },
  { x: 50, y: 0, w: 48, h: 40, d: 2 },
  { x: 142, y: 0, w: 48, h: 40, d: 3 },
  { x: 50, y: 200, w: 140, h: 40, d: 4 },
  { x: 100, y: 110, w: 40, h: 80, d: 5 },
];

const DOTS: Array<{ cx: number; cy: number; d: number }> = [
  { cx: 120, cy: 20, d: 6 },
  { cx: 120, cy: 72, d: 7 },
];

/** Монограмма AXON: план комнаты из брусков-стен и точек-проёмов. */
export function Monogram({ className = "", title }: { className?: string; title?: string }) {
  return (
    <svg
      className={`v3-mono ${className}`}
      viewBox="0 0 240 240"
      {...(title ? { role: "img", "aria-label": title } : { "aria-hidden": true })}
    >
      {BARS.map((b) => (
        <rect
          key={`${b.x}-${b.y}`}
          x={b.x}
          y={b.y}
          width={b.w}
          height={b.h}
          className="v3-mono-bar"
          style={{ ["--d" as string]: b.d, transformOrigin: b.h > b.w ? `${b.x + b.w / 2}px ${b.y + b.h}px` : `${b.x}px ${b.y + b.h / 2}px` } as CSSProperties}
          data-axis={b.h > b.w ? "y" : "x"}
        />
      ))}
      {DOTS.map((d) => (
        <circle
          key={d.cy}
          cx={d.cx}
          cy={d.cy}
          r={20}
          className="v3-mono-dot"
          style={{ ["--d" as string]: d.d, transformOrigin: `${d.cx}px ${d.cy}px` } as CSSProperties}
        />
      ))}
    </svg>
  );
}

const RIVET_ROWS = [0, 1, 2, 3];

/** Стеновые панели в небе — квартира посреди сборки, в языке плаката. */
export function SkyShapes({ className = "" }: { className?: string }) {
  const rivets: Array<[number, number]> = [];
  for (const row of RIVET_ROWS) {
    for (let i = 0; i < 9; i++) {
      const t = i / 8;
      const x = 1080 + t * 480 + row * 34;
      const y = 330 + t * 140 + row * 92;
      if (x < 1590 && y < 990) rivets.push([Math.round(x), Math.round(y)]);
    }
  }
  return (
    <svg className={`v3-shapes ${className}`} viewBox="0 0 1600 1000" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      {/* левая стена с оконным проёмом, в косом ракурсе */}
      <path className="v3-steel-dark" d="M-60 520 L610 150 L660 128 L-10 498 Z" />
      <path
        className="v3-steel"
        fillRule="evenodd"
        d="M-60 1010 L-60 520 L610 150 L610 640 Z M241 672 L409 580 L409 384 L241 476 Z"
      />
      <path className="v3-steel-dark" d="M241 672 L241 476 L262 466 L262 662 Z" />
      {/* летящая стеновая панель с дверным проёмом */}
      <g transform="translate(610 70) rotate(21)">
        <path className="v3-steel-dark" d="M0 0 L150 0 L166 -12 L16 -12 Z" />
        <path className="v3-steel-bright" fillRule="evenodd" d="M0 0 H150 V250 H0 Z M48 250 V112 H102 V250 Z" />
      </g>
      {/* правая плита перекрытия с заклёпками */}
      <path className="v3-steel-bright" d="M930 230 L1620 430 L1620 1010 L1330 1010 Z" />
      <path className="v3-steel-dark" d="M930 230 L1004 300 L1404 1010 L1330 1010 Z" />
      <g className="v3-rivets">
        {rivets.map(([x, y]) => (
          <circle key={`${x}-${y}`} cx={x} cy={y} r={5.5} />
        ))}
      </g>
    </svg>
  );
}
