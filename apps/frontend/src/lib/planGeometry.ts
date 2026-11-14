// Геометрия редактора плана. Модель та же, что на сервере (app/parsing/plan_render.py):
// стена = осевой отрезок + толщина, концы стен сведены в узлы; проём = точка на
// оси стены + ширина. Здесь только то, что нужно для отклика под курсором —
// тела стен, комнаты и вырезы считает сервер (предпросмотр), чтобы редактор
// показывал ровно то, что уйдёт в 3D.

export type Pt = { x: number; y: number };

export interface Wall {
  id: string;
  start: number[];
  end: number[];
  thickness: number;
}

export interface Opening {
  id: string;
  position: number[];
  width: number;
  is_horizontal?: boolean;
  snapped?: boolean;
  source?: string;
}

export interface Room {
  id: string;
  type: string;
  label: string;
  polygon: number[][];
  area_sqm?: number;
}

export interface PlanState {
  walls: Wall[];
  doors: Opening[];
  windows: Opening[];
}

export const NODE_TOL = 1.5; // px: концы ближе этого — один узел

export const dist = (a: Pt, b: Pt) => Math.hypot(a.x - b.x, a.y - b.y);
export const pt = (a: number[]): Pt => ({ x: a[0], y: a[1] });
export const round2 = (v: number) => Math.round(v * 100) / 100;

export function wallLength(w: Wall) {
  return Math.hypot(w.end[0] - w.start[0], w.end[1] - w.start[1]);
}

// Проекция точки на отрезок: параметр вдоль (px от start), точка, расстояние
export function projectOnWall(p: Pt, w: Wall) {
  const L = wallLength(w);
  if (L === 0) return { t: 0, point: pt(w.start), dist: dist(p, pt(w.start)), L };
  const ux = (w.end[0] - w.start[0]) / L;
  const uy = (w.end[1] - w.start[1]) / L;
  const t = Math.max(0, Math.min(L, (p.x - w.start[0]) * ux + (p.y - w.start[1]) * uy));
  const point = { x: w.start[0] + ux * t, y: w.start[1] + uy * t };
  return { t, point, dist: dist(p, point), L };
}

export function nearestWall(p: Pt, walls: Wall[], maxDist = Infinity) {
  let best: { wall: Wall; t: number; point: Pt; dist: number; L: number } | null = null;
  for (const w of walls) {
    const pr = projectOnWall(p, w);
    if (pr.dist <= maxDist && (!best || pr.dist < best.dist)) best = { wall: w, ...pr };
  }
  return best;
}

// Привязка точки: сначала к концам стен (узлам), потом к осевым линиям.
// skip — концы, которые сейчас сами двигаются (к себе не привязываемся).
export function snapPoint(
  p: Pt,
  walls: Wall[],
  tol: number,
  skip: (wallId: string, end: "start" | "end") => boolean = () => false,
): { p: Pt; kind: "node" | "line" | null } {
  let best: Pt | null = null;
  let bd = tol;
  for (const w of walls) {
    for (const end of ["start", "end"] as const) {
      if (skip(w.id, end)) continue;
      const q = pt(w[end]);
      const d = dist(p, q);
      if (d < bd) { bd = d; best = q; }
    }
  }
  if (best) return { p: best, kind: "node" };
  for (const w of walls) {
    if (skip(w.id, "start") || skip(w.id, "end")) continue;
    const pr = projectOnWall(p, w);
    if (pr.dist < bd) { bd = pr.dist; best = pr.point; }
  }
  return best ? { p: best, kind: "line" } : { p, kind: null };
}

// Держать стену ровной: если отрезок from→to почти горизонтален/вертикален — выровнять
export function orthoLock(from: Pt, to: Pt, degrees = 7): Pt {
  const dx = to.x - from.x;
  const dy = to.y - from.y;
  const ang = (Math.atan2(Math.abs(dy), Math.abs(dx)) * 180) / Math.PI;
  if (ang < degrees) return { x: to.x, y: from.y };
  if (ang > 90 - degrees) return { x: from.x, y: to.y };
  return to;
}

// Привязка + ровность вместе. Если отрезок from→p почти ровный, он остаётся строго
// горизонтальным/вертикальным, а привязка даёт только координату вдоль него: конец
// встаёт на осевую соседней стены, но стена не становится наклонной из-за пары
// пикселей (замечено на первой же нарисованной перегородке).
export function snapWithLock(
  from: Pt | null,
  p: Pt,
  walls: Wall[],
  tol: number,
  skip: (wallId: string, end: "start" | "end") => boolean = () => false,
): { p: Pt; snapped: boolean } {
  const s = snapPoint(p, walls, tol, skip);
  if (!from) return { p: s.p, snapped: !!s.kind };
  const locked = orthoLock(from, p);
  const horizontal = locked.y === from.y && locked !== p;
  const vertical = locked.x === from.x && locked !== p;
  if (!horizontal && !vertical) return { p: s.p, snapped: !!s.kind };
  if (!s.kind) return { p: locked, snapped: false };
  return { p: horizontal ? { x: s.p.x, y: from.y } : { x: from.x, y: s.p.y }, snapped: true };
}

// Концы стен, лежащие в данной точке (один узел)
export function endsAt(p: Pt, walls: Wall[], tol = NODE_TOL) {
  const out: { id: string; end: "start" | "end" }[] = [];
  for (const w of walls) {
    for (const end of ["start", "end"] as const) {
      if (dist(p, pt(w[end])) <= tol) out.push({ id: w.id, end });
    }
  }
  return out;
}

// Концы других стен, упёртые в тело стены w (Т-стыки): их тоже надо вести за стеной
export function endsOnWall(w: Wall, walls: Wall[], tol = NODE_TOL) {
  const out: { id: string; end: "start" | "end" }[] = [];
  for (const o of walls) {
    if (o.id === w.id) continue;
    for (const end of ["start", "end"] as const) {
      const pr = projectOnWall(pt(o[end]), w);
      if (pr.dist <= tol && pr.t > tol && pr.t < pr.L - tol) out.push({ id: o.id, end });
    }
  }
  return out;
}

// Проём всегда сидит на стене: проекция на ближайшую, с отступом от её концов
export function seatOpening(o: Opening, walls: Wall[], maxDist = 60): Opening | null {
  const near = nearestWall(pt(o.position), walls, maxDist);
  if (!near) return null;
  const half = Math.min(o.width / 2, near.L / 2);
  const t = Math.max(half, Math.min(near.L - half, near.t));
  const w = near.wall;
  const ux = (w.end[0] - w.start[0]) / (near.L || 1);
  const uy = (w.end[1] - w.start[1]) / (near.L || 1);
  return {
    ...o,
    position: [round2(w.start[0] + ux * t), round2(w.start[1] + uy * t)],
    is_horizontal: Math.abs(ux) >= Math.abs(uy),
  };
}

// Отрезок проёма вдоль своей стены — для рисования и попадания курсором
export function openingSegment(o: Opening, walls: Wall[]) {
  const near = nearestWall(pt(o.position), walls, 80);
  let ux = o.is_horizontal === false ? 0 : 1;
  let uy = o.is_horizontal === false ? 1 : 0;
  let thickness = 10;
  if (near && near.L > 0) {
    ux = (near.wall.end[0] - near.wall.start[0]) / near.L;
    uy = (near.wall.end[1] - near.wall.start[1]) / near.L;
    thickness = near.wall.thickness;
  }
  const h = o.width / 2;
  return {
    a: { x: o.position[0] - ux * h, y: o.position[1] - uy * h },
    b: { x: o.position[0] + ux * h, y: o.position[1] + uy * h },
    thickness,
  };
}

// Типичная тонкая стена плана — толщина для новых стен
export function defaultThickness(walls: Wall[]) {
  const ts = walls.map((w) => w.thickness).filter((t) => t > 0).sort((a, b) => a - b);
  if (!ts.length) return 8;
  return ts[Math.floor(ts.length * 0.25)];
}

export function median(values: number[], fallback: number) {
  const s = values.filter((v) => v > 0).sort((a, b) => a - b);
  return s.length ? s[Math.floor(s.length / 2)] : fallback;
}

// SVG-путь полигона с дырами (fill-rule evenodd)
export function polygonPath(polygon: number[][], holes: number[][][] = []) {
  const ring = (r: number[][]) => "M" + r.map((p) => `${p[0]},${p[1]}`).join("L") + "Z";
  return ring(polygon) + holes.map(ring).join("");
}

export function newId(prefix: string) {
  return `${prefix}_${Date.now().toString(36)}${Math.floor(Math.random() * 1e4).toString(36)}`;
}
