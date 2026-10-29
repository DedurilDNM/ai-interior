import type { CSSProperties, ReactNode } from "react";

/* Бумажный реквизит архива, нарисованный кодом: рваные края, вкладки папок,
   скрепки, скотч, резиновый штамп. Случайность — с фиксированным зерном,
   чтобы сервер и браузер рисовали одно и то же. */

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

const r1 = (v: number) => Math.round(v * 10) / 10;

/** Контур листа с рваными краями в координатах w×h. */
export function tornPath(w: number, h: number, seed: number, amp = 3.2, step = 7) {
  const rand = rng(seed);
  const pts: string[] = [];
  for (let x = 0; x <= w; x += step) pts.push(`${r1(x)} ${r1(rand() * amp)}`);
  for (let y = step; y <= h; y += step) pts.push(`${r1(w - rand() * amp)} ${r1(y)}`);
  for (let x = w - step; x >= 0; x -= step) pts.push(`${r1(x)} ${r1(h - rand() * amp)}`);
  for (let y = h - step; y > 0; y -= step) pts.push(`${r1(rand() * amp)} ${r1(y)}`);
  return `M${pts.join(" L")} Z`;
}

/** Общий фильтр бумажного зерна; вставляется на страницу один раз. */
export function GrainDefs() {
  return (
    <svg width="0" height="0" style={{ position: "absolute" }} aria-hidden="true">
      <defs>
        <filter id="v1-grain" x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="3" seed="3" result="n" />
          <feColorMatrix in="n" type="matrix" values="0 0 0 0 0.33  0 0 0 0 0.27  0 0 0 0 0.18  0 0 0 0.3 0" result="c" />
          <feComposite in="c" in2="SourceAlpha" operator="in" />
        </filter>
      </defs>
    </svg>
  );
}

type TornProps = {
  w: number;
  h: number;
  seed: number;
  className?: string;
  style?: CSSProperties;
  children?: ReactNode;
  amp?: number;
};

/** Лист бумаги с рваными краями; содержимое рисуется поверх внутри того же SVG. */
export function TornSheet({ w, h, seed, className = "", style, children, amp }: TornProps) {
  return (
    <svg className={`v1-torn ${className}`} viewBox={`0 0 ${w} ${h}`} style={style} aria-hidden="true">
      <path className="v1-torn-paper" d={tornPath(w, h, seed, amp)} />
      <path className="v1-torn-grain" d={tornPath(w, h, seed, amp)} />
      {children}
    </svg>
  );
}

type TabProps = {
  children: ReactNode;
  className?: string;
  as?: "span" | "a";
  href?: string;
};

/** Вкладка папки с плавными «ушками». Цвет — --tab-c, текст — --tab-ink. */
export function Tab({ children, className = "", as = "span", href }: TabProps) {
  if (as === "a") {
    return (
      <a className={`v1-tab ${className}`} href={href}>
        <span className="v1-tab-label">{children}</span>
      </a>
    );
  }
  return (
    <span className={`v1-tab ${className}`}>
      <span className="v1-tab-label">{children}</span>
    </span>
  );
}

export function Paperclip({ className = "" }: { className?: string }) {
  return (
    <svg className={`v1-clip ${className}`} viewBox="0 0 24 70" aria-hidden="true">
      <path d="M7 60 V14 a5 5 0 0 1 10 0 V54 a8.5 8.5 0 0 1 -17 0 V20" />
    </svg>
  );
}

export function Tape({ className = "", seed = 3 }: { className?: string; seed?: number }) {
  return <TornSheet w={110} h={30} seed={seed} amp={2.4} className={`v1-tape ${className}`} />;
}

/** Резиновый штамп: двойное кольцо, текст по кругу, зерно краски. */
export function Stamp({ ring, center, sub, className = "", id }: { ring: string; center: string; sub?: string; className?: string; id: string }) {
  return (
    <svg className={`v1-stamp ${className}`} viewBox="0 0 200 200" aria-hidden="true">
      <defs>
        <path id={`${id}-circle`} d="M100 100 m-72 0 a72 72 0 1 1 144 0 a72 72 0 1 1 -144 0" />
        <filter id={`${id}-ink`} x="0" y="0" width="100%" height="100%">
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="7" result="n" />
          <feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.7 1.5" result="holes" />
          <feComposite in="SourceGraphic" in2="holes" operator="in" />
        </filter>
      </defs>
      <g filter={`url(#${id}-ink)`}>
        <circle cx="100" cy="100" r="92" className="v1-stamp-ring" strokeWidth="7" />
        <circle cx="100" cy="100" r="54" className="v1-stamp-ring" strokeWidth="3" />
        <text className="v1-stamp-ringtext">
          <textPath href={`#${id}-circle`} startOffset="0">
            {ring}
          </textPath>
        </text>
        <text x="100" y={sub ? 104 : 112} textAnchor="middle" className="v1-stamp-center">
          {center}
        </text>
        {sub && (
          <text x="100" y="128" textAnchor="middle" className="v1-stamp-sub">
            {sub}
          </text>
        )}
      </g>
    </svg>
  );
}

/** Контур телефона со ссылкой — для карточки «отправьте ссылку». */
export function PhoneLink() {
  return (
    <svg className="v1-phone" viewBox="0 0 120 150" aria-hidden="true">
      <rect x="34" y="6" width="52" height="104" rx="7" />
      <path d="M52 14 h16" />
      <rect x="40" y="24" width="40" height="30" />
      <path d="M44 48 l8 -10 l6 6 l6 -9 l12 13" />
      <path d="M40 64 h40 M40 72 h28 M40 80 h34" />
      <path d="M8 132 h104" />
      <text x="60" y="146" textAnchor="middle">tour link, sent</text>
    </svg>
  );
}
