"use client";

/*
 * Холст редактора плана.
 *
 * Что редактируется: стены (осевой отрезок + толщина), двери и окна (точка на
 * стене + ширина). Комнаты, тела стен и вырезы проёмов не редактируются — их
 * считает сервер из стен (предпросмотр) и редактор рисует их как есть: на
 * экране ровно то, что уйдёт в 3D.
 *
 * Под планом лежит исходная картинка (geometry.norm — как она совмещена с
 * координатами плана), поэтому ошибку распознавания видно сразу и правится она
 * перетаскиванием.
 *
 * Жесты: перетащить узел — двигаются все стены, сходящиеся в нём; перетащить
 * стену — она едет поперёк себя вместе с узлами и упёртыми в неё стенами;
 * перетащить проём — он скользит по стенам. Пустое место — панорама, колесо —
 * масштаб. Привязка к узлам и осевым, почти ровная стена выравнивается.
 */

import { useEffect, useMemo, useRef, useState } from "react";
import {
  Opening, PlanState, Pt, Room, Wall, defaultThickness, dist, endsAt, endsOnWall, median, nearestWall,
  newId, openingSegment, polygonPath, projectOnWall, pt, round2, seatOpening, snapPoint, snapWithLock, wallLength,
} from "@/lib/planGeometry";
import type { AiGhost } from "@/components/AiReviewPanel";

export type Tool = "select" | "wall" | "door" | "window" | "erase";
export type Selection = { kind: "wall" | "door" | "window"; id: string } | null;

export interface PlanPreview {
  render_walls: { id: string; polygon: number[][]; holes?: number[][][] }[];
  openings: { polygon: number[][]; type: string }[];
}

interface Props {
  plan: PlanState;
  rooms: Room[];
  preview: PlanPreview | null;
  previewFresh: boolean;
  geometry?: { norm?: { scale: number; dx: number; dy: number }; image_size?: number[] } | null;
  imageUrl?: string;
  showImage: boolean;
  imageOpacity: number;
  tool: Tool;
  onToolChange: (t: Tool) => void;
  selection: Selection;
  onSelect: (s: Selection) => void;
  ghost?: AiGhost | null;
  onBegin: () => void;                 // перед изменением: снимок для «Отменить»
  onChange: (next: PlanState) => void; // само изменение
  pixelsPerMeter?: number | null;
  fitSignal: number;                   // увеличить, чтобы вписать план в окно
}

const ROOM_COLORS: Record<string, string> = {
  living_room: "#DBEAFE", bedroom: "#E0E7FF", kitchen: "#FEF3C7", bathroom: "#D1FAE5",
  corridor: "#F3F4F6", balcony: "#FEE2E2", storage: "#E5E7EB",
};
const DOOR = "#16A34A";
const WINDOW = "#2563EB";

type View = { x: number; y: number; w: number; h: number };
type WallEnd = { id: string; end: "start" | "end" };

type Drag =
  | { type: "pan"; x: number; y: number; vx: number; vy: number }
  | { type: "node"; ends: WallEnd[]; follow: (WallEnd & { mode: "x" | "y" })[]; anchor: Pt | null; began: boolean; origin: Pt }
  | { type: "wall"; id: string; origin: Pt; base: PlanState; ends: { id: string; end: "start" | "end" }[]; began: boolean }
  | { type: "opening"; kind: "door" | "window"; id: string; origin: Pt; began: boolean };

export default function PlanEditor(props: Props) {
  const { plan, rooms, preview, previewFresh, geometry, imageUrl, tool, selection, onSelect, onBegin, onChange } = props;
  const svgRef = useRef<SVGSVGElement>(null);
  const drag = useRef<Drag | null>(null);
  const [ownView, setOwnView] = useState<View | null>(null);
  const [cursor, setCursor] = useState<Pt | null>(null);
  const [drawStartRaw, setDrawStart] = useState<Pt | null>(null);
  const drawStart = tool === "wall" ? drawStartRaw : null;
  const [hover, setHover] = useState<Selection>(null);
  const [size, setSize] = useState({ w: 800, h: 600 });
  const [panning, setPanning] = useState(false);

  // ── вписанный вид: считается из габарита плана, пока пользователь сам не сдвинул/не увеличил
  const fitView = useMemo(() => {
    const xs: number[] = [], ys: number[] = [];
    plan.walls.forEach((w) => { xs.push(w.start[0], w.end[0]); ys.push(w.start[1], w.end[1]); });
    const nn = geometry?.norm, img = geometry?.image_size;
    if (props.showImage && nn && img) { xs.push(nn.dx, nn.dx + img[0] * nn.scale); ys.push(nn.dy, nn.dy + img[1] * nn.scale); }
    if (!xs.length) return { x: 0, y: 0, w: 1000, h: 800 };
    const pad = 40;
    let x = Math.min(...xs) - pad, y = Math.min(...ys) - pad;
    let w = Math.max(...xs) - Math.min(...xs) + 2 * pad, h = Math.max(...ys) - Math.min(...ys) + 2 * pad;
    const ratio = size.h > 0 ? size.w / size.h : 4 / 3;
    if (w / h > ratio) { const nh = w / ratio; y -= (nh - h) / 2; h = nh; } else { const nw = h * ratio; x -= (nw - w) / 2; w = nw; }
    return { x, y, w, h };
  }, [plan.walls, geometry, props.showImage, size]);

  // «Вписать»: сбросить свой вид (сброс состояния по изменению пропса — при рендере)
  const [seenFit, setSeenFit] = useState(props.fitSignal);
  if (seenFit !== props.fitSignal) { setSeenFit(props.fitSignal); setOwnView(null); }
  const view = ownView ?? fitView;
  const setView = (f: (v: View) => View) => setOwnView((prev) => f(prev ?? fitViewRef.current));
  const fitViewRef = useRef(fitView);
  useEffect(() => { fitViewRef.current = fitView; }, [fitView]);

  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setSize({ w: el.clientWidth, h: el.clientHeight }));
    ro.observe(el);
    setSize({ w: el.clientWidth, h: el.clientHeight });
    return () => ro.disconnect();
  }, []);

  const unit = view.w / Math.max(size.w, 1);   // единиц плана в одном экранном пикселе
  const tol = 9 * unit;                        // радиус попадания и привязки

  const toPlan = (e: { clientX: number; clientY: number }): Pt => {
    const r = svgRef.current!.getBoundingClientRect();
    return { x: view.x + ((e.clientX - r.left) / r.width) * view.w, y: view.y + ((e.clientY - r.top) / r.height) * view.h };
  };

  // ── колесо: масштаб вокруг курсора (нужен не-passive слушатель)
  useEffect(() => {
    const el = svgRef.current;
    if (!el) return;
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const r = el.getBoundingClientRect();
      const fx = (e.clientX - r.left) / r.width, fy = (e.clientY - r.top) / r.height;
      setView((v) => {
        const k = Math.exp(e.deltaY * 0.0015);
        const w = Math.max(60, Math.min(20000, v.w * k)), h = w * (v.h / v.w);
        return { x: v.x + fx * (v.w - w), y: v.y + fy * (v.h - h), w, h };
      });
    };
    el.addEventListener("wheel", onWheel, { passive: false });
    return () => el.removeEventListener("wheel", onWheel);
  }, []);

  // ── что под курсором
  const hit = (p: Pt): { sel: Selection; node?: Pt } => {
    // в общем узле сходится несколько стен: тянуть должны ту, что выбрана
    const chosen = selection?.kind === "wall" ? plan.walls.find((w) => w.id === selection.id) : null;
    for (const w of chosen ? [chosen, ...plan.walls] : plan.walls) {
      for (const end of ["start", "end"] as const) {
        if (dist(p, pt(w[end])) <= tol) return { sel: { kind: "wall", id: w.id }, node: pt(w[end]) };
      }
    }
    for (const [kind, list] of [["door", plan.doors], ["window", plan.windows]] as const) {
      for (const o of list) {
        const seg = openingSegment(o, plan.walls);
        const pr = projectOnWall(p, { id: "", start: [seg.a.x, seg.a.y], end: [seg.b.x, seg.b.y], thickness: 0 });
        if (pr.dist <= Math.max(seg.thickness / 2, tol)) return { sel: { kind, id: o.id } };
      }
    }
    const near = nearestWall(p, plan.walls);
    if (near && near.dist <= Math.max(near.wall.thickness / 2, tol)) return { sel: { kind: "wall", id: near.wall.id } };
    return { sel: null };
  };

  const reseat = (walls: Wall[], list: Opening[]) => list.map((o) => seatOpening(o, walls) || o);

  const addOpening = (kind: "door" | "window", p: Pt) => {
    const near = nearestWall(p, plan.walls, tol * 5);
    if (!near) return;
    const same = kind === "door" ? plan.doors : plan.windows;
    const ppm = props.pixelsPerMeter || 0;
    const width = Math.min(median(same.map((o) => o.width), ppm ? (kind === "door" ? 0.85 : 1.4) * ppm : 60), near.L * 0.9);
    const o = seatOpening({ id: newId(kind === "door" ? "door" : "win"), position: [near.point.x, near.point.y], width, snapped: true },
      plan.walls);
    if (!o) return;
    onBegin();
    onChange({ ...plan, [kind === "door" ? "doors" : "windows"]: [...same, o] });
    onSelect({ kind, id: o.id });
  };

  const remove = (s: Selection) => {
    if (!s) return;
    onBegin();
    if (s.kind === "wall") {
      const walls = plan.walls.filter((w) => w.id !== s.id);
      // проёмы удалённой стены уходят вместе с ней
      const keep = (o: Opening) => { const n = nearestWall(pt(o.position), walls, 3); return !!n; };
      onChange({ walls, doors: plan.doors.filter(keep), windows: plan.windows.filter(keep) });
    } else if (s.kind === "door") onChange({ ...plan, doors: plan.doors.filter((o) => o.id !== s.id) });
    else onChange({ ...plan, windows: plan.windows.filter((o) => o.id !== s.id) });
    onSelect(null);
  };

  // ── указатель
  const onPointerDown = (e: React.PointerEvent) => {
    const p = toPlan(e);
    // захват — чтобы перетаскивание не обрывалось за краем холста; на части устройств
    // (и в автотестах) указатель захватить нельзя — это не повод ронять жест
    try { (e.currentTarget as Element).setPointerCapture(e.pointerId); } catch { /* без захвата */ }
    if (e.button === 1 || e.button === 2) {
      drag.current = { type: "pan", x: e.clientX, y: e.clientY, vx: view.x, vy: view.y };
      setPanning(true);
      return;
    }
    if (tool === "wall") {
      if (!drawStart) { setDrawStart(snapPoint(p, plan.walls, tol).p); return; }
      const end = snapWithLock(drawStart, p, plan.walls, tol).p;
      if (dist(drawStart, end) > 4 * unit) {
        onBegin();
        const w: Wall = { id: newId("wall"), start: [round2(drawStart.x), round2(drawStart.y)],
          end: [round2(end.x), round2(end.y)], thickness: defaultThickness(plan.walls) };
        onChange({ ...plan, walls: [...plan.walls, w] });
        setDrawStart(end);          // следующая стена продолжает цепочку
      }
      return;
    }
    if (drawStartRaw) setDrawStart(null);      // цепочка стен брошена — другой инструмент
    if (tool === "door" || tool === "window") { addOpening(tool, p); return; }
    const h = hit(p);
    if (tool === "erase") { remove(h.sel); return; }
    onSelect(h.sel);
    if (!h.sel) { drag.current = { type: "pan", x: e.clientX, y: e.clientY, vx: view.x, vy: view.y }; setPanning(true); return; }
    if (h.node) {
      const ends = endsAt(h.node, plan.walls);
      const primary = plan.walls.find((w) => w.id === h.sel!.id)!;
      const which = dist(h.node, pt(primary.start)) <= dist(h.node, pt(primary.end)) ? "start" : "end";
      // Свободный конец одной стены: якорь — её второй конец (стена остаётся ровной,
      // пока её не увели заметно в сторону). Общий угол нескольких стен: ровные
      // стены остаются ровными — их вторые концы едут следом по одной координате,
      // как при изменении размера комнаты. Alt — свободное перемещение узла.
      const follow: (WallEnd & { mode: "x" | "y" })[] = [];
      if (ends.length >= 2 && !e.altKey) {
        for (const en of ends) {
          const w = plan.walls.find((x) => x.id === en.id)!;
          const horiz = Math.abs(w.start[1] - w.end[1]) < 0.01, vert = Math.abs(w.start[0] - w.end[0]) < 0.01;
          if (!horiz && !vert) continue;
          for (const f of endsAt(pt(w[en.end === "start" ? "end" : "start"]), plan.walls)) {
            if (!ends.some((x) => x.id === f.id && x.end === f.end)) follow.push({ ...f, mode: horiz ? "y" : "x" });
          }
        }
      }
      const anchor = ends.length === 1 ? pt(primary[which === "start" ? "end" : "start"]) : null;
      drag.current = { type: "node", ends, follow, anchor, began: false, origin: p };
    } else if (h.sel.kind === "wall") {
      const w = plan.walls.find((x) => x.id === h.sel!.id)!;
      const ends = [...endsAt(pt(w.start), plan.walls), ...endsAt(pt(w.end), plan.walls), ...endsOnWall(w, plan.walls)];
      drag.current = { type: "wall", id: w.id, origin: p, base: plan, ends, began: false };
    } else {
      drag.current = { type: "opening", kind: h.sel.kind, id: h.sel.id, origin: p, began: false };
    }
  };

  const onPointerMove = (e: React.PointerEvent) => {
    const p = toPlan(e);
    setCursor(p);
    const d = drag.current;
    if (!d) {
      if (tool === "select" || tool === "erase") setHover(hit(p).sel);
      return;
    }
    if (d.type === "pan") {
      const r = svgRef.current!.getBoundingClientRect();
      setView((v) => ({ ...v, x: d.vx - ((e.clientX - d.x) / r.width) * v.w, y: d.vy - ((e.clientY - d.y) / r.height) * v.h }));
      return;
    }
    if (!d.began) {
      if (dist(p, d.origin) < 3 * unit) return;   // дрожание руки — ещё не перетаскивание
      d.began = true;
      onBegin();
    }
    if (d.type === "node") {
      const moving = (id: string, end: "start" | "end") => d.ends.some((x) => x.id === id && x.end === end);
      const tied = (id: string, end: "start" | "end") => moving(id, end) || d.follow.some((x) => x.id === id && x.end === end);
      const q = snapWithLock(d.anchor, p, plan.walls, tol, tied).p;
      const walls = plan.walls.map((w) => {
        let nw = w;
        for (const end of ["start", "end"] as const) {
          if (moving(w.id, end)) { nw = { ...nw, [end]: [round2(q.x), round2(q.y)] }; continue; }
          for (const f of d.follow) {
            if (f.id !== w.id || f.end !== end) continue;
            nw = { ...nw, [end]: f.mode === "y" ? [nw[end][0], round2(q.y)] : [round2(q.x), nw[end][1]] };
          }
        }
        return nw;
      });
      onChange({ walls, doors: reseat(walls, plan.doors), windows: reseat(walls, plan.windows) });
    } else if (d.type === "wall") {
      const w0 = d.base.walls.find((x) => x.id === d.id)!;
      const L = wallLength(w0) || 1;
      const nx = -(w0.end[1] - w0.start[1]) / L, ny = (w0.end[0] - w0.start[0]) / L;
      const k = (p.x - d.origin.x) * nx + (p.y - d.origin.y) * ny;   // сдвиг только поперёк стены
      const dx = nx * k, dy = ny * k;
      const moving = (id: string, end: "start" | "end") => d.ends.some((x) => x.id === id && x.end === end);
      const walls = d.base.walls.map((w) => {
        let nw = w;
        for (const end of ["start", "end"] as const) {
          if (moving(w.id, end)) nw = { ...nw, [end]: [round2(w[end][0] + dx), round2(w[end][1] + dy)] };
        }
        return nw;
      });
      // проёмы этой стены едут вместе с ней, остальные остаются на своих стенах
      const carry = (o: Opening) => {
        const on = projectOnWall(pt(o.position), w0);
        const moved = on.dist <= 3 ? { ...o, position: [o.position[0] + dx, o.position[1] + dy] } : o;
        return seatOpening(moved, walls) || moved;
      };
      onChange({ walls, doors: d.base.doors.map(carry), windows: d.base.windows.map(carry) });
    } else {
      const key = d.kind === "door" ? "doors" : "windows";
      const list = plan[key].map((o) => {
        if (o.id !== d.id) return o;
        return seatOpening({ ...o, position: [p.x, p.y] }, plan.walls, tol * 6) || o;
      });
      onChange({ ...plan, [key]: list });
    }
  };

  const onPointerUp = () => {
    const d = drag.current;
    drag.current = null;
    setPanning(false);
    if (d && d.type !== "pan" && d.began) {
      // стена, схлопнутая в точку, исчезает
      const walls = plan.walls.filter((w) => wallLength(w) > 2 * unit);
      if (walls.length !== plan.walls.length) onChange({ ...plan, walls });
    }
  };

  // Esc обрывает рисование стены; начало цепочки живёт только пока выбран инструмент «Стена»
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") setDrawStart(null); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const drawEnd = useMemo(() => {
    if (!drawStart || !cursor) return null;
    return snapWithLock(drawStart, cursor, plan.walls, tol).p;
  }, [drawStart, cursor, plan.walls, tol]);

  const snapMark = useMemo(() => {
    if (tool !== "wall" || !cursor) return null;
    const s = snapPoint(cursor, plan.walls, tol);
    return s.kind ? s.p : null;
  }, [tool, cursor, plan.walls, tol]);

  const n = geometry?.norm, im = geometry?.image_size;
  const selWall = selection?.kind === "wall" ? plan.walls.find((w) => w.id === selection.id) : null;
  const isSel = (kind: string, id: string) => selection?.kind === kind && selection.id === id;
  const isHover = (kind: string, id: string) => hover?.kind === kind && hover.id === id;
  const cursorClass = tool === "select" ? (panning ? "cursor-grabbing" : "cursor-default")
    : tool === "erase" ? "cursor-pointer" : "cursor-crosshair";
  const fresh = previewFresh && !!preview;

  return (
    <svg
      ref={svgRef}
      viewBox={`${view.x} ${view.y} ${view.w} ${view.h}`}
      className={`w-full h-full bg-white select-none touch-none ${cursorClass}`}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerLeave={() => setCursor(null)}
      onDoubleClick={() => setDrawStart(null)}
      onContextMenu={(e) => { e.preventDefault(); setDrawStart(null); }}
    >
      {/* исходная картинка плана — подложка */}
      {props.showImage && imageUrl && n && im && (
        <image href={imageUrl} x={n.dx} y={n.dy} width={im[0] * n.scale} height={im[1] * n.scale}
          opacity={props.imageOpacity} preserveAspectRatio="none" style={{ pointerEvents: "none" }} />
      )}

      {/* комнаты (считает сервер из стен) */}
      {rooms.map((r) => {
        if (!r.polygon || r.polygon.length < 3) return null;
        const cx = r.polygon.reduce((a, p) => a + p[0], 0) / r.polygon.length;
        const cy = r.polygon.reduce((a, p) => a + p[1], 0) / r.polygon.length;
        return (
          <g key={`room_${r.id}`} style={{ pointerEvents: "none" }}>
            <path d={polygonPath(r.polygon)} fill={ROOM_COLORS[r.type] || "#F3F4F6"} fillOpacity={props.showImage ? 0.45 : 0.8} />
            <text x={cx} y={cy - 2 * unit} textAnchor="middle" fontSize={13 * unit} fontWeight={600} fill="#1F2937">{r.label}</text>
            {!!r.area_sqm && (
              <text x={cx} y={cy + 14 * unit} textAnchor="middle" fontSize={11 * unit} fill="#4B5563">{r.area_sqm} м²</text>
            )}
          </g>
        );
      })}

      {/* тела стен: точные с сервера, а пока он считает — по осевым с толщиной */}
      <g style={{ pointerEvents: "none" }}>
        {fresh
          ? preview!.render_walls.map((rw) => (
            <path key={rw.id} d={polygonPath(rw.polygon, rw.holes || [])} fillRule="evenodd"
              fill="#374151" fillOpacity={props.showImage ? 0.72 : 1} />
          ))
          : plan.walls.map((w) => (
            <line key={`body_${w.id}`} x1={w.start[0]} y1={w.start[1]} x2={w.end[0]} y2={w.end[1]}
              stroke="#374151" strokeOpacity={props.showImage ? 0.6 : 0.9} strokeWidth={Math.max(w.thickness, 1)} strokeLinecap="square" />
          ))}
        {fresh && preview!.openings.map((o, i) => (
          <path key={`op_${i}`} d={polygonPath(o.polygon)} fill={o.type === "door" ? DOOR : WINDOW} fillOpacity={0.55} />
        ))}
      </g>

      {/* осевые: подсветка наведения и выбора */}
      {plan.walls.map((w) => {
        const sel = isSel("wall", w.id), hov = isHover("wall", w.id);
        if (!sel && !hov) return null;
        return (
          <line key={`axis_${w.id}`} x1={w.start[0]} y1={w.start[1]} x2={w.end[0]} y2={w.end[1]}
            stroke={tool === "erase" ? "#DC2626" : "#2563EB"} strokeWidth={(sel ? 3 : 2) * unit}
            strokeOpacity={sel ? 1 : 0.6} style={{ pointerEvents: "none" }} />
        );
      })}

      {/* проёмы: отрезок на стене + засечки ширины */}
      {([["door", plan.doors, DOOR], ["window", plan.windows, WINDOW]] as const).map(([kind, list, color]) =>
        list.map((o) => {
          const seg = openingSegment(o, plan.walls);
          const sel = isSel(kind, o.id), hov = isHover(kind, o.id);
          const L = dist(seg.a, seg.b) || 1;
          const nx = (-(seg.b.y - seg.a.y) / L) * (seg.thickness / 2 + 3 * unit), ny = ((seg.b.x - seg.a.x) / L) * (seg.thickness / 2 + 3 * unit);
          const c = tool === "erase" && hov ? "#DC2626" : color;
          return (
            <g key={`${kind}_${o.id}`} style={{ pointerEvents: "none" }}>
              <line x1={seg.a.x} y1={seg.a.y} x2={seg.b.x} y2={seg.b.y} stroke={c}
                strokeWidth={(sel ? 5 : hov ? 4 : 2.5) * unit} strokeOpacity={fresh && !sel && !hov ? 0.9 : 1} />
              {[seg.a, seg.b].map((q, i) => (
                <line key={i} x1={q.x - nx} y1={q.y - ny} x2={q.x + nx} y2={q.y + ny} stroke={c} strokeWidth={2 * unit} />
              ))}
              {sel && <circle cx={o.position[0]} cy={o.position[1]} r={5 * unit} fill="white" stroke={c} strokeWidth={2 * unit} />}
            </g>
          );
        }))}

      {/* узлы выбранной стены */}
      {selWall && [selWall.start, selWall.end].map((q, i) => (
        <circle key={`node_${i}`} cx={q[0]} cy={q[1]} r={6 * unit} fill="white" stroke="#2563EB" strokeWidth={2 * unit}
          style={{ pointerEvents: "none" }} />
      ))}

      {/* рисование новой стены */}
      {snapMark && <circle cx={snapMark.x} cy={snapMark.y} r={6 * unit} fill="none" stroke="#F59E0B" strokeWidth={2 * unit} />}
      {drawStart && drawEnd && (
        <g style={{ pointerEvents: "none" }}>
          <line x1={drawStart.x} y1={drawStart.y} x2={drawEnd.x} y2={drawEnd.y} stroke="#2563EB"
            strokeOpacity={0.5} strokeWidth={Math.max(defaultThickness(plan.walls), 1)} />
          <line x1={drawStart.x} y1={drawStart.y} x2={drawEnd.x} y2={drawEnd.y} stroke="#2563EB" strokeWidth={2 * unit}
            strokeDasharray={`${6 * unit},${4 * unit}`} />
          {props.pixelsPerMeter ? (
            <text x={(drawStart.x + drawEnd.x) / 2} y={(drawStart.y + drawEnd.y) / 2 - 8 * unit} textAnchor="middle"
              fontSize={12 * unit} fill="#1D4ED8">{(dist(drawStart, drawEnd) / props.pixelsPerMeter).toFixed(2)} м</text>
          ) : null}
        </g>
      )}

      {/* подсветка пункта из «Правок ИИ» */}
      {props.ghost && (() => {
        const g = props.ghost!;
        const color = g.tone === "removed" ? "#DC2626" : "#059669";
        return g.kind === "line" ? (
          <line x1={g.start[0]} y1={g.start[1]} x2={g.end[0]} y2={g.end[1]} stroke={color} strokeWidth={8 * unit}
            strokeOpacity={0.7} strokeDasharray={`${10 * unit},${6 * unit}`} strokeLinecap="round" style={{ pointerEvents: "none" }} />
        ) : (
          <circle cx={g.position[0]} cy={g.position[1]} r={Math.max(g.width / 2, 10 * unit)} fill={color} fillOpacity={0.15}
            stroke={color} strokeWidth={3 * unit} strokeDasharray={`${6 * unit},${4 * unit}`} style={{ pointerEvents: "none" }} />
        );
      })()}
    </svg>
  );
}
