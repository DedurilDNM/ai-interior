import type { Lang } from "./content";
import "./plan.css";

/* Чертёж демонстрационной квартиры — той же, что собирается в кадрах:
   кухня-гостиная слева, санузел и холл посередине, две спальни справа.
   Координаты в условных единицах 0–400. Цвета задаёт CSS версии через
   --plan-wall, --plan-line, --plan-label, --plan-accent. */

type Rect = [number, number, number, number];

const WALLS: Rect[] = [
  // наружные стены с проёмами окон и входа
  [16, 16, 34, 8], [110, 16, 60, 8], [195, 16, 65, 8], [330, 16, 54, 8],
  [16, 376, 24, 8], [120, 376, 40, 8], [190, 376, 70, 8], [340, 376, 44, 8],
  [16, 16, 8, 224], [16, 320, 8, 64],
  [376, 16, 8, 368],
  // внутренние
  [147, 24, 6, 126],
  [212, 24, 6, 136], [212, 190, 6, 60], [212, 280, 6, 96],
  [150, 147, 15, 6], [195, 147, 17, 6],
  [150, 202, 30, 6],
  [218, 197, 158, 6],
];

// окна: пары тонких линий в проёме
const WINDOWS: Array<[number, number, number, number]> = [
  [50, 20, 110, 20], [170, 20, 195, 20], [260, 20, 330, 20],
  [40, 380, 120, 380], [260, 380, 340, 380],
  [20, 240, 20, 320],
];

const DOORS = [
  { leaf: "M165 150 L165 180", arc: "M195 150 A30 30 0 0 1 165 180" },
  { leaf: "M215 190 L245 190", arc: "M215 160 A30 30 0 0 1 245 190" },
  { leaf: "M215 280 L245 280", arc: "M215 250 A30 30 0 0 1 245 280" },
  { leaf: "M160 380 L160 350", arc: "M190 380 A30 30 0 0 0 160 350" },
];

const FURNITURE = [
  // кухня
  "M28 32 h22 v110 h-22 z",
  "M31 60 h16 v22 h-16 z",
  "M90 60 h26 v80 h-26 z",
  // обеденная группа — стол и стулья рисуются кругами ниже
  // гостиная
  "M180 236 h30 v110 h-30 z",
  "M184 240 h22 v102 h-22",
  "M136 270 h30 v46 h-30 z",
  "M28 250 h12 v60 h-12 z",
  // спальня 1
  "M280 48 h76 v92 h-76 z",
  "M286 54 h28 v14 h-28 z",
  "M322 54 h28 v14 h-28 z",
  "M258 48 h18 v18 h-18 z",
  // спальня 2
  "M236 250 h86 v100 h-86 z",
  "M242 256 h32 v14 h-32 z",
  "M284 256 h32 v14 h-32 z",
  "M236 215 h70 v18 h-70 z",
  "M352 215 h18 v150 h-18 z",
  "M352 265 h18 M352 315 h18",
  // санузел
  "M158 30 h50 v26 h-50 z",
  "M196 100 h14 v20 h-14 z",
];

const CIRCLES: Array<[number, number, number]> = [
  [70, 200, 24],
  [70, 166, 7], [70, 234, 7], [36, 200, 7], [104, 200, 7],
  [128, 75, 6], [128, 100, 6], [128, 125, 6],
  [39, 110, 4], [39, 125, 4],
  [170, 120, 10],
];

const LABELS: Record<Lang, Array<[string, number, number]>> = {
  en: [
    ["KITCHEN", 60, 155],
    ["LIVING", 100, 362],
    ["BATH", 180, 88],
    ["HALL", 183, 194],
    ["BEDROOM 1", 300, 172],
    ["BEDROOM 2", 280, 366],
  ],
  // Русские подписи короче английских, кроме спален, — размеры те же.
  ru: [
    ["КУХНЯ", 60, 155],
    ["ГОСТИНАЯ", 100, 362],
    ["С/У", 180, 88],
    ["ХОЛЛ", 183, 194],
    ["СПАЛЬНЯ 1", 300, 172],
    ["СПАЛЬНЯ 2", 280, 366],
  ],
};

type Detection = { id: string; kind: "door" | "window"; x: number; y: number };

/** Метки распознавания. В русском чертеже дверь — Д, окно — О. */
const DETECT_POINTS: Array<{ door?: number; window?: number; n: number; x: number; y: number }> = [
  { door: 1, n: 1, x: 180, y: 150 },
  { door: 2, n: 2, x: 215, y: 175 },
  { door: 3, n: 3, x: 215, y: 265 },
  { door: 4, n: 4, x: 175, y: 380 },
  { window: 1, n: 1, x: 80, y: 20 },
  { window: 2, n: 2, x: 182, y: 20 },
  { window: 3, n: 3, x: 295, y: 20 },
  { window: 4, n: 4, x: 80, y: 380 },
  { window: 5, n: 5, x: 300, y: 380 },
  { window: 6, n: 6, x: 20, y: 280 },
];

const PREFIX: Record<Lang, { door: string; window: string }> = {
  en: { door: "D", window: "W" },
  // «ОК» — оконный блок: одна буква О неотличима от нуля в чертёжном моно.
  ru: { door: "Д", window: "ОК" },
};

export const detections = (lang: Lang): Detection[] =>
  DETECT_POINTS.map((p) => {
    const kind = p.door ? "door" : "window";
    return { id: `${PREFIX[lang][kind]}${p.n}`, kind, x: p.x, y: p.y } as Detection;
  });

export const ROUTE = "M175 372 L120 330 L120 226 L192 226 L192 175 L245 175 L300 160";

type Props = {
  className?: string;
  lang?: Lang;
  title?: string;
  furniture?: boolean;
  labels?: boolean;
  route?: boolean;
  detect?: boolean;
  dims?: boolean;
};

export default function PlanDrawing({
  className = "",
  lang = "en",
  title = "Floor plan of the sample apartment",
  furniture = true,
  labels = false,
  route = false,
  detect = false,
  dims = false,
}: Props) {
  const pad = dims ? 34 : 4;
  return (
    <svg
      className={`lab-plan ${className}`}
      viewBox={`${-pad} ${-pad} ${400 + pad * 2} ${400 + pad * 2}`}
      {...(title ? { role: "img", "aria-label": title } : { "aria-hidden": true })}
    >
      {furniture && (
        <g className="lab-plan-line lab-plan-furniture">
          {FURNITURE.map((d) => (
            <path key={d} d={d} />
          ))}
          {CIRCLES.map(([cx, cy, r]) => (
            <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} />
          ))}
        </g>
      )}

      <g className="lab-plan-line lab-plan-glass">
        {WINDOWS.map(([x1, y1, x2, y2]) =>
          x1 === x2 ? (
            <g key={`${x1}-${y1}`}>
              <line x1={x1 - 2} y1={y1} x2={x2 - 2} y2={y2} />
              <line x1={x1 + 2} y1={y1} x2={x2 + 2} y2={y2} />
            </g>
          ) : (
            <g key={`${x1}-${y1}`}>
              <line x1={x1} y1={y1 - 2} x2={x2} y2={y2 - 2} />
              <line x1={x1} y1={y1 + 2} x2={x2} y2={y2 + 2} />
            </g>
          ),
        )}
      </g>

      <g className="lab-plan-line lab-plan-doors">
        {DOORS.map((d) => (
          <g key={d.leaf}>
            <path d={d.leaf} />
            <path d={d.arc} className="lab-plan-swing" />
          </g>
        ))}
      </g>

      <g className="lab-plan-wall">
        {WALLS.map(([x, y, w, h]) => (
          <rect key={`${x}-${y}-${w}`} x={x} y={y} width={w} height={h} />
        ))}
      </g>

      {labels && (
        <g className="lab-plan-label">
          {LABELS[lang].map(([t, x, y]) => (
            <text key={t} x={x} y={y} textAnchor="middle">
              {t}
            </text>
          ))}
        </g>
      )}

      {dims && (
        <g className="lab-plan-line lab-plan-dims">
          <path d="M16 -18 H384 M16 -24 V-12 M384 -24 V-12 M150 -22 V-14 M215 -22 V-14" />
          <path d="M-18 16 V384 M-24 16 H-12 M-24 384 H-12 M-22 200 H-14" />
          <text x="83" y="-23" textAnchor="middle">4 200</text>
          <text x="182" y="-23" textAnchor="middle">2 000</text>
          <text x="300" y="-23" textAnchor="middle">5 400</text>
          <text x="-23" y="200" textAnchor="middle" transform="rotate(-90 -23 200)">11 200</text>
        </g>
      )}

      {route && <path className="lab-plan-route" d={ROUTE} />}

      {detect && (
        <g className="lab-plan-detect">
          {detections(lang).map((m) => (
            <g key={m.id} transform={`translate(${m.x} ${m.y})`}>
              <rect x={-6} y={-6} width={12} height={12} />
              <text x={9} y={m.y < 40 ? 18 : -9}>
                {m.id}
              </text>
            </g>
          ))}
        </g>
      )}
    </svg>
  );
}
