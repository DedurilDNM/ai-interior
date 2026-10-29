"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";

import "./lab-base.css";

export const FRAME_COUNT = 78;

/* Границы содержимого кадра, замеренные по альфа-каналу исходников: в начале
   обломки занимают середину, к середине сборки разлетаются на весь кадр,
   в конце сходятся в макет. Камера ведёт по этим границам. */
type Box = { x0: number; x1: number; y0: number; y1: number };

const FRAMING: Array<[number, Box]> = [
  [0, { x0: 0.181, x1: 0.841, y0: 0.067, y1: 0.893 }],
  [0.45, { x0: 0.02, x1: 0.98, y0: 0, y1: 1 }],
  [1, { x0: 0.263, x1: 0.777, y0: 0.088, y1: 0.924 }],
];

// Разреженное начало пролетает быстрее, кульминация получает больше прокрутки.
const CURVE: Array<[number, number]> = [
  [0, 1],
  [0.14, 21],
  [0.82, 69],
  [1, FRAME_COUNT],
];

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v);
const easeInOut = (t: number) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2);

function frameAt(p: number) {
  for (let i = 1; i < CURVE.length; i++) {
    const [p1, f1] = CURVE[i];
    if (p <= p1) {
      const [p0, f0] = CURVE[i - 1];
      return Math.round(lerp(f0, f1, (p - p0) / (p1 - p0)));
    }
  }
  return FRAME_COUNT;
}

function framingAt(p: number): Box {
  for (let i = 1; i < FRAMING.length; i++) {
    const [p1, b1] = FRAMING[i];
    if (p <= p1) {
      const [p0, b0] = FRAMING[i - 1];
      const t = easeInOut((p - p0) / (p1 - p0));
      return {
        x0: lerp(b0.x0, b1.x0, t),
        x1: lerp(b0.x1, b1.x1, t),
        y0: lerp(b0.y0, b1.y0, t),
        y1: lerp(b0.y1, b1.y1, t),
      };
    }
  }
  return FRAMING[FRAMING.length - 1][1];
}

function rgb(hex: string) {
  const n = parseInt(hex.replace("#", ""), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

type Props = {
  /** Описание для скринридера: что показывает сцена. */
  label: string;
  /** Класс секции; высоту (длину прокрутки) задаёт CSS версии. */
  className?: string;
  pinClassName?: string;
  /** Класс коробки, которую заполняет холст. */
  stageClassName?: string;
  /** Цвет фона закреплённой сцены в начале и в конце сборки. */
  from?: string;
  to?: string;
  /** Какую долю коробки занимает содержимое кадра. */
  fill?: number;
  /** Границы прогресса, на которых меняется шаг (0 → 1 → 2). */
  steps?: readonly [number, number];
  /** Оверлей поверх сцены; получает номер шага. */
  children?: (step: number) => ReactNode;
};

/** Квартира, собирающаяся из обломков по мере прокрутки.
 *  Внутри сцены элементы с data-frame получают номер кадра («042»),
 *  с data-progress — процент; прогресс доступен в CSS как --p. */
export default function ScrollAssembly({
  label,
  className = "",
  pinClassName = "",
  stageClassName = "",
  from,
  to,
  fill = 0.9,
  steps = [0.3, 0.72],
  children,
}: Props) {
  const sectionRef = useRef<HTMLElement>(null);
  const pinRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [step, setStep] = useState(0);
  const stepsRef = useRef(steps);
  stepsRef.current = steps;

  useEffect(() => {
    const section = sectionRef.current;
    const pin = pinRef.current;
    const canvas = canvasRef.current;
    if (!section || !pin || !canvas) return;
    const ctx = canvas.getContext("2d", { alpha: true });
    if (!ctx) return;

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const tag = window.innerWidth <= 768 ? "w1100" : "w1920";
    const fromRgb = from ? rgb(from) : null;
    const toRgb = to ? rgb(to) : fromRgb;

    const images: HTMLImageElement[] = new Array(FRAME_COUNT);
    const ready: boolean[] = new Array(FRAME_COUNT).fill(false);
    let lastDrawn = -1;
    let lastText = -1;
    let raf = 0;
    let cancelled = false;

    const nearest = (idx: number) => {
      for (let d = 0; d < FRAME_COUNT; d++) {
        if (ready[idx - d]) return images[idx - d];
        if (ready[idx + d]) return images[idx + d];
      }
      return null;
    };

    const progress = () => {
      if (still) return 1;
      const rect = section.getBoundingClientRect();
      const travel = rect.height - window.innerHeight;
      return travel <= 0 ? 1 : clamp01(-rect.top / travel);
    };

    const paint = (p: number) => {
      const img = nearest(frameAt(p) - 1);
      if (!img || !img.naturalWidth) return false;
      const cw = canvas.width;
      const ch = canvas.height;
      const iw = img.naturalWidth;
      const ih = img.naturalHeight;
      const box = framingAt(p);
      const sx = (cw * fill) / ((box.x1 - box.x0) * iw);
      const sy = (ch * fill) / ((box.y1 - box.y0) * ih);
      // Пока обломки летят, края можно обрезать; собранную квартиру — нет.
      const crop = 1 - easeInOut(clamp01((p - 0.55) / 0.45));
      const contain = Math.min(sx, sy);
      const s = Math.min(lerp(contain, Math.max(sx, sy), crop), contain * 1.7);
      const dw = iw * s;
      const dh = ih * s;
      ctx.clearRect(0, 0, cw, ch);
      ctx.drawImage(img, cw / 2 - ((box.x0 + box.x1) / 2) * dw, ch / 2 - ((box.y0 + box.y1) / 2) * dh, dw, dh);
      return true;
    };

    const update = () => {
      const p = progress();
      const frame = frameAt(p);
      pin.style.setProperty("--p", p.toFixed(4));
      if (fromRgb && toRgb) {
        const e = easeInOut(p);
        pin.style.backgroundColor = `rgb(${fromRgb.map((v, i) => Math.round(lerp(v, toRgb[i], e))).join(" ")})`;
      }
      if (frame !== lastDrawn && paint(p)) lastDrawn = frame;
      if (frame !== lastText) {
        lastText = frame;
        const pct = String(Math.round(p * 100));
        pin.querySelectorAll<HTMLElement>("[data-frame]").forEach((el) => {
          el.textContent = String(frame).padStart(3, "0");
        });
        pin.querySelectorAll<HTMLElement>("[data-progress]").forEach((el) => {
          el.textContent = pct;
        });
      }
      const [a, b] = stepsRef.current;
      setStep(p < a ? 0 : p < b ? 1 : 2);
    };

    // Скролл копим через rAF, но первая отрисовка и догрузка кадров рисуют
    // сразу: в фоновой вкладке rAF не выполняется.
    const tick = () => {
      raf = 0;
      update();
    };
    const schedule = () => {
      if (!raf) raf = requestAnimationFrame(tick);
    };
    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const box = canvas.getBoundingClientRect();
      canvas.width = Math.max(1, Math.round(box.width * dpr));
      canvas.height = Math.max(1, Math.round(box.height * dpr));
      lastDrawn = -1;
      update();
    };

    const load = (i: number) =>
      new Promise<void>((resolve) => {
        const img = new Image();
        img.decoding = "async";
        img.src = `/hero/${tag}/${String(i + 1).padStart(4, "0")}.webp`;
        images[i] = img;
        img.onload = () => {
          ready[i] = true;
          if (!cancelled) {
            lastDrawn = -1;
            update();
          }
          resolve();
        };
        img.onerror = () => resolve();
      });

    // Сначала редкий проход по всей сборке, потом промежуточные кадры.
    const order: number[] = [];
    if (still) order.push(FRAME_COUNT - 1);
    for (let i = 0; i < FRAME_COUNT; i += 4) order.push(i);
    for (let i = 0; i < FRAME_COUNT; i++) if (i % 4) order.push(i);
    const queue = [...new Set(order)];
    Array.from({ length: 6 }, async () => {
      while (queue.length && !cancelled) await load(queue.shift()!);
    });

    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    resize();
    document.addEventListener("visibilitychange", update);
    if (!still) window.addEventListener("scroll", schedule, { passive: true });

    return () => {
      cancelled = true;
      cancelAnimationFrame(raf);
      raf = 0;
      observer.disconnect();
      document.removeEventListener("visibilitychange", update);
      window.removeEventListener("scroll", schedule);
    };
  }, [from, to, fill]);

  return (
    <section ref={sectionRef} className={`lab-assembly ${className}`}>
      <div ref={pinRef} className={`lab-assembly-pin ${pinClassName}`}>
        <div className={`lab-assembly-stage ${stageClassName}`}>
          <canvas ref={canvasRef} role="img" aria-label={label} />
        </div>
        {children?.(step)}
      </div>
    </section>
  );
}
