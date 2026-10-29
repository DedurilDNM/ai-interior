"use client";

import { useEffect, useRef, useState } from "react";

/* Каждый второй кадр исходной секвенции: сцена проходит примерно за 1300 px
   прокрутки, и 155 кадров экран всё равно не разрешает — колесо мыши за один
   щелчок проматывает несколько. Освободившийся вес ушёл в качество. */
const FRAME_COUNT = 78;

/* Границы содержимого кадра, замеренные по альфа-каналу исходников. В начале
   обломки занимают середину, к середине сборки разлетаются на весь кадр, в
   конце сходятся в макет. Камера ведёт по этим границам, поэтому сборка
   занимает сцену и на широком мониторе, и на вертикальном экране. */
type Box = { x0: number; x1: number; y0: number; y1: number };

const FRAMING: Array<[number, Box]> = [
  [0, { x0: 0.181, x1: 0.841, y0: 0.067, y1: 0.893 }],
  [0.45, { x0: 0.02, x1: 0.98, y0: 0, y1: 1 }],
  [1, { x0: 0.263, x1: 0.777, y0: 0.088, y1: 0.924 }],
];

/* Сборка идёт неравномерно: начало разрежённое, кульминация в середине.
   Раскладываем кадры по скроллу так, чтобы скучные участки пролетали быстрее. */
const CURVE: Array<[number, number]> = [
  [0, 1],
  [0.14, 21],
  [0.82, 69],
  [1, FRAME_COUNT],
];

const VELLUM = [230, 227, 219];
const PLINTH = [172, 170, 163];

const lerp = (a: number, b: number, t: number) => a + (b - a) * t;
const clamp01 = (v: number) => (v < 0 ? 0 : v > 1 ? 1 : v);
const easeInOut = (t: number) =>
  t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;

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

function mix(a: number[], b: number[], t: number) {
  return `rgb(${a.map((v, i) => Math.round(lerp(v, b[i], t))).join(" ")})`;
}

export default function AssemblyStage({ captions }: { captions: readonly string[] }) {
  const sectionRef = useRef<HTMLDivElement>(null);
  const pinRef = useRef<HTMLDivElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const images = useRef<HTMLImageElement[]>([]);
  const ready = useRef<boolean[]>([]);
  const raf = useRef(0);
  const lastDrawn = useRef(-1);
  const [caption, setCaption] = useState(0);

  useEffect(() => {
    const canvas = canvasRef.current;
    const pin = pinRef.current;
    const section = sectionRef.current;
    if (!canvas || !pin || !section) return;

    const ctx = canvas.getContext("2d", { alpha: true });
    if (!ctx) return;

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const tag = window.innerWidth <= 768 ? "w1100" : "w1920";

    images.current = new Array(FRAME_COUNT);
    ready.current = new Array(FRAME_COUNT).fill(false);

    const nearest = (idx: number) => {
      for (let d = 0; d < FRAME_COUNT; d++) {
        if (ready.current[idx - d]) return images.current[idx - d];
        if (ready.current[idx + d]) return images.current[idx + d];
      }
      return null;
    };

    const render = (p: number) => {
      pin.style.backgroundColor = mix(VELLUM, PLINTH, easeInOut(p));
      const idx = frameAt(p) - 1;
      const img = nearest(idx);
      if (!img || !img.naturalWidth) return false;

      const cw = canvas.width;
      const ch = canvas.height;
      const iw = img.naturalWidth;
      const ih = img.naturalHeight;

      const box = framingAt(p);
      const sx = (cw * 0.9) / ((box.x1 - box.x0) * iw);
      const sy = (ch * 0.9) / ((box.y1 - box.y0) * ih);

      /* Пока обломки летят, края можно обрезать — иначе на вертикальном экране
         широкий кадр сжимается в полоску. К концу сборки возвращаемся к
         полному вписыванию: собранную квартиру резать нельзя. */
      const crop = 1 - easeInOut(clamp01((p - 0.55) / 0.45));
      const contain = Math.min(sx, sy);
      const s = Math.min(lerp(contain, Math.max(sx, sy), crop), contain * 1.7);
      const dw = iw * s;
      const dh = ih * s;
      const fx = (box.x0 + box.x1) / 2;
      const fy = (box.y0 + box.y1) / 2;

      ctx.clearRect(0, 0, cw, ch);
      ctx.drawImage(img, cw / 2 - fx * dw, ch / 2 - fy * dh, dw, dh);
      return true;
    };

    const progress = () => {
      if (still) return 1;
      const rect = section.getBoundingClientRect();
      const travel = rect.height - window.innerHeight;
      return travel <= 0 ? 0 : clamp01(-rect.top / travel);
    };

    const update = () => {
      const p = progress();
      const idx = frameAt(p);
      // lastDrawn двигаем только после удачной отрисовки: пока кадр не
      // догрузился, следующий schedule должен попробовать снова.
      if (idx !== lastDrawn.current && render(p)) lastDrawn.current = idx;
      setCaption(p < 0.3 ? 0 : p < 0.72 ? 1 : 2);
    };

    /* Скролл копим через rAF, но первая отрисовка и догрузка кадров рисуют
       сразу: в скрытой вкладке rAF не выполняется, и страница осталась бы
       пустой до момента, когда на неё переключатся. */
    const tick = () => {
      raf.current = 0;
      update();
    };

    const schedule = () => {
      if (!raf.current) raf.current = requestAnimationFrame(tick);
    };

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const box = pin.getBoundingClientRect();
      canvas.width = Math.round(box.width * dpr);
      canvas.height = Math.round(box.height * dpr);
      lastDrawn.current = -1;
      update();
    };

    let cancelled = false;

    const load = (i: number) =>
      new Promise<void>((resolve) => {
        if (images.current[i]) return resolve();
        const img = new Image();
        img.decoding = "async";
        img.src = `/hero/${tag}/${String(i + 1).padStart(4, "0")}.webp`;
        images.current[i] = img;
        img.onload = () => {
          ready.current[i] = true;
          if (!cancelled) update();
          resolve();
        };
        img.onerror = () => resolve();
      });

    /* Сначала редкий проход по всей сборке — чтобы при быстром скролле
       уже было что показать, — потом добиваем промежуточные кадры. */
    const order: number[] = [];
    for (let i = 0; i < FRAME_COUNT; i += 4) order.push(i);
    for (let i = 0; i < FRAME_COUNT; i++) if (i % 4) order.push(i);

    (async () => {
      const queue = still ? [FRAME_COUNT - 1, ...order] : order;
      const workers = Array.from({ length: 8 }, async () => {
        while (queue.length && !cancelled) await load(queue.shift()!);
      });
      await Promise.all(workers);
    })();

    resize();
    window.addEventListener("resize", resize);
    document.addEventListener("visibilitychange", update);
    if (!still) window.addEventListener("scroll", schedule, { passive: true });

    return () => {
      cancelled = true;
      cancelAnimationFrame(raf.current);
      raf.current = 0;
      window.removeEventListener("resize", resize);
      document.removeEventListener("visibilitychange", update);
      window.removeEventListener("scroll", schedule);
    };
  }, []);

  return (
    <div className="ax-stage" ref={sectionRef}>
      <div className="ax-stage-pin" ref={pinRef}>
        <canvas ref={canvasRef} aria-hidden="true" />
        <div className="ax-stage-caption">
          <div className="ax-shell" style={{ position: "relative" }}>
            {captions.map((line, i) => (
              <p
                key={line}
                style={{
                  opacity: i === caption ? 1 : 0,
                  position: i === 0 ? "static" : "absolute",
                  top: 0,
                  left: "var(--gutter)",
                }}
              >
                {line}
              </p>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
