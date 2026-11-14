"use client";

/*
 * Проверка и правка распознанного плана.
 *
 * Пользователь правит только стены и проёмы; комнаты, тела стен и вырезы
 * пересчитывает сервер (предпросмотр) — на холсте то же, что будет в 3D.
 * Каждое действие отменяется (Ctrl+Z). Холст — components/PlanEditor.
 */

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  apiErrorText, getParsedPlan, getUploadFileUrl, getUploads, previewParsedPlan, saveParsedPlan,
} from "@/lib/api";
import AiReviewPanel, { AiGhost, AiReview } from "@/components/AiReviewPanel";
import PlanEditor, { PlanPreview, Selection, Tool } from "@/components/PlanEditor";
import { Opening, PlanState, Room, Wall, seatOpening, wallLength } from "@/lib/planGeometry";

const ROOM_TYPES = [
  { value: "living_room", label: "Гостиная" },
  { value: "bedroom", label: "Спальня" },
  { value: "kitchen", label: "Кухня" },
  { value: "bathroom", label: "Санузел" },
  { value: "corridor", label: "Коридор" },
  { value: "balcony", label: "Балкон" },
  { value: "storage", label: "Кладовая" },
];
const ROOM_LABEL: Record<string, string> = Object.fromEntries(ROOM_TYPES.map((t) => [t.value, t.label]));
// имена, которые ставит распознавание, — их можно заменить русским названием типа
const AUTO_LABELS = new Set(["Living Room", "Bedroom", "Kitchen", "Bathroom", "Corridor", "Balcony", "Storage"]);

const TOOLS: { id: Tool; label: string; key: string; hint: string }[] = [
  { id: "select", label: "Выбор", key: "V", hint: "Тяните узел или стену. Пустое место — сдвиг плана, колесо — масштаб." },
  { id: "wall", label: "Стена", key: "W", hint: "Клик — начало, клик — конец; стены идут цепочкой. Esc или двойной клик — закончить." },
  { id: "door", label: "Дверь", key: "D", hint: "Клик по стене ставит дверь." },
  { id: "window", label: "Окно", key: "O", hint: "Клик по стене ставит окно." },
  { id: "erase", label: "Удалить", key: "E", hint: "Клик по стене, двери или окну удаляет их." },
];

const EMPTY: PlanState = { walls: [], doors: [], windows: [] };

type Scale = {
  pixels_per_meter?: number; unit?: string; estimated?: boolean;
  from_area?: boolean; scale_method?: string; area_m2?: number;
};
type Geometry = { source?: string; norm?: { scale: number; dx: number; dy: number }; image_size?: number[] };
type ParsedPlan = {
  data?: {
    walls?: Wall[]; doors?: Opening[]; windows?: Opening[]; rooms?: Room[];
    scale?: Scale | null; ai_review?: AiReview | null; geometry?: Geometry | null;
  } | null;
};
type Upload = { id: string; file_type?: string };

export default function ConfirmPlanPage() {
  const params = useParams();
  const router = useRouter();
  const projectId = params.id as string;

  const [loaded, setLoaded] = useState<ParsedPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const [plan, setPlan] = useState<PlanState>(EMPTY);
  const [rooms, setRooms] = useState<Room[]>([]);
  const [preview, setPreview] = useState<PlanPreview | null>(null);
  const [previewVersion, setPreviewVersion] = useState(-1);
  const [version, setVersion] = useState(0);            // растёт с каждой правкой плана
  const [scale, setScale] = useState<Scale | null>(null);
  const [aiReview, setAiReview] = useState<AiReview | null>(null);
  const [aiGhost, setAiGhost] = useState<AiGhost | null>(null);
  const [upload, setUpload] = useState<Upload | null>(null);
  const [areaM2, setAreaM2] = useState("");
  const [tool, setTool] = useState<Tool>("select");
  const [selection, setSelection] = useState<Selection>(null);
  const [showImage, setShowImage] = useState(true);
  const [imageOpacity, setImageOpacity] = useState(0.55);
  const [fitSignal, setFitSignal] = useState(0);
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState<{ text: string; error?: boolean } | null>(null);
  const [dirty, setDirty] = useState(false);

  // ── история правок
  const past = useRef<PlanState[]>([]);
  const future = useRef<PlanState[]>([]);
  const planRef = useRef(plan);
  planRef.current = plan;
  const [, bump] = useState(0);

  const change = useCallback((next: PlanState) => {
    setPlan(next);
    setVersion((v) => v + 1);
    setDirty(true);
  }, []);
  const begin = useCallback(() => {
    past.current.push(planRef.current);
    if (past.current.length > 200) past.current.shift();
    future.current = [];
    bump((n) => n + 1);
  }, []);
  const undo = useCallback(() => {
    const prev = past.current.pop();
    if (!prev) return;
    future.current.push(planRef.current);
    change(prev);
    setSelection(null);
  }, [change]);
  const redo = useCallback(() => {
    const next = future.current.pop();
    if (!next) return;
    past.current.push(planRef.current);
    change(next);
    setSelection(null);
  }, [change]);

  // ── загрузка
  useEffect(() => {
    (async () => {
      try {
        const [parsed, uploads] = await Promise.all([getParsedPlan(projectId), getUploads(projectId)]);
        setLoaded(parsed);
        const d = parsed.data || {};
        setPlan({ walls: d.walls || [], doors: d.doors || [], windows: d.windows || [] });
        setRooms(d.rooms || []);
        setScale(d.scale || null);
        setAiReview(d.ai_review || null);
        if (d.scale?.area_m2) setAreaM2(String(d.scale.area_m2));
        if (uploads.items.length > 0) setUpload(uploads.items[0]);
        setVersion(1);
        setFitSignal(1);
      } catch (err) {
        setLoadError(apiErrorText(err, "Не удалось загрузить распознанный план."));
      } finally {
        setLoading(false);
      }
    })();
  }, [projectId]);

  const area = areaM2 ? parseFloat(areaM2.replace(",", ".")) : NaN;
  const areaOk = !isNaN(area) && area > 0;

  const payload = useCallback(() => ({
    rooms, walls: plan.walls, doors: plan.doors, windows: plan.windows,
    labels: [],
    scale: scale || { pixels_per_meter: 100, unit: "m", estimated: true },
    ...(aiReview ? { ai_review: aiReview } : {}),
  }), [rooms, plan, scale, aiReview]);
  const payloadRef = useRef(payload);
  payloadRef.current = payload;

  // ── живой предпросмотр: сервер считает комнаты и тела стен из текущих стен
  useEffect(() => {
    if (!version) return;
    const ctrl = new AbortController();
    const v = version;
    const timer = setTimeout(async () => {
      try {
        const res = await previewParsedPlan(projectId, payloadRef.current(), areaOk ? area : null, ctrl.signal);
        setPreview({ render_walls: res.render_walls || [], openings: res.openings || [] });
        setRooms(res.rooms || []);
        if (res.scale) setScale(res.scale);
        setPreviewVersion(v);
      } catch {
        /* отменён новой правкой или сервер недоступен — остаётся локальная отрисовка */
      }
    }, 220);
    return () => { clearTimeout(timer); ctrl.abort(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [version, projectId, areaOk ? area : 0]);

  // ── правки выбранного элемента
  const selWall = selection?.kind === "wall" ? plan.walls.find((w) => w.id === selection.id) : null;
  const selOpening = selection && selection.kind !== "wall"
    ? (selection.kind === "door" ? plan.doors : plan.windows).find((o) => o.id === selection.id) : null;
  const ppm: number | null = scale?.pixels_per_meter || null;

  const patchWall = (id: string, patch: Partial<Wall>) => {
    begin();
    change({ ...plan, walls: plan.walls.map((w) => (w.id === id ? { ...w, ...patch } : w)) });
  };
  const patchOpening = (kind: "door" | "window", id: string, patch: Partial<Opening>) => {
    begin();
    const key = kind === "door" ? "doors" : "windows";
    const list = plan[key].map((o) => (o.id === id ? (seatOpening({ ...o, ...patch, snapped: true }, plan.walls) || { ...o, ...patch }) : o));
    change({ ...plan, [key]: list });
  };
  const switchOpeningType = (kind: "door" | "window", id: string) => {
    const from = kind === "door" ? plan.doors : plan.windows;
    const o = from.find((x) => x.id === id);
    if (!o) return;
    begin();
    const other = kind === "door" ? "window" : "door";
    change({
      ...plan,
      doors: kind === "door" ? plan.doors.filter((x) => x.id !== id) : [...plan.doors, o],
      windows: kind === "window" ? plan.windows.filter((x) => x.id !== id) : [...plan.windows, o],
    });
    setSelection({ kind: other, id });
  };
  const removeSelected = useCallback(() => {
    const s = selection;
    if (!s) return;
    begin();
    const p = planRef.current;
    if (s.kind === "wall") {
      const walls = p.walls.filter((w) => w.id !== s.id);
      const onWall = (o: Opening) => !!seatOpening(o, walls, 3);
      change({ walls, doors: p.doors.filter(onWall), windows: p.windows.filter(onWall) });
    } else if (s.kind === "door") change({ ...p, doors: p.doors.filter((o) => o.id !== s.id) });
    else change({ ...p, windows: p.windows.filter((o) => o.id !== s.id) });
    setSelection(null);
  }, [selection, begin, change]);

  // ── клавиатура
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el && (el.tagName === "INPUT" || el.tagName === "SELECT" || el.tagName === "TEXTAREA")) return;
      const mod = e.ctrlKey || e.metaKey;
      if (mod && e.code === "KeyZ") { e.preventDefault(); if (e.shiftKey) redo(); else undo(); return; }
      if (mod && e.code === "KeyY") { e.preventDefault(); redo(); return; }
      if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); removeSelected(); return; }
      if (e.key === "Escape") { setTool("select"); setSelection(null); return; }
      if (mod) return;
      const t = TOOLS.find((x) => `Key${x.key}` === e.code);
      if (t) setTool(t.id);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [undo, redo, removeSelected]);

  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => { if (dirty) e.preventDefault(); };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  // ── комнаты
  const patchRoom = (id: string, patch: Partial<Room>) => {
    setRooms((prev) => prev.map((r) => (r.id === id ? { ...r, ...patch } : r)));
    setDirty(true);
  };
  const setRoomType = (r: Room, type: string) => {
    const auto = !r.label || AUTO_LABELS.has(r.label) || Object.values(ROOM_LABEL).includes(r.label);
    patchRoom(r.id, { type, ...(auto ? { label: ROOM_LABEL[type] || r.label } : {}) });
  };

  // ── сохранение
  const save = async (confirm: boolean, then?: "viewer") => {
    setSaving(true);
    setNotice(null);
    try {
      const res = await saveParsedPlan(projectId, payload(), confirm, areaOk ? area : null);
      const d = res.data || {};
      setRooms(d.rooms || []);
      setScale(d.scale || null);
      setDirty(false);
      if (then === "viewer") { router.push(`/projects/${projectId}/viewer`); return; }
      setNotice({ text: confirm ? "План подтверждён." : "Сохранено." });
    } catch (err) {
      setNotice({ text: apiErrorText(err, "Не удалось сохранить."), error: true });
    } finally {
      setSaving(false);
    }
  };

  const totalArea = useMemo(() => rooms.reduce((a, r) => a + (r.area_sqm || 0), 0), [rooms]);
  const scaleNote = scale?.from_area ? "по введённой площади"
    : scale?.scale_method === "doors" ? "оценка по ширине дверей" : "грубая оценка";

  if (loading) return <p className="text-gray-500 p-8">Загрузка…</p>;
  if (loadError || !loaded) return <p className="text-red-600 p-8">{loadError || "Распознанного плана нет — сначала запустите распознавание."}</p>;

  const geometry = loaded.data?.geometry || null;
  const imageUrl = upload && upload.file_type !== "pdf" ? getUploadFileUrl(projectId, upload.id) : undefined;
  const hasUnderlay = !!(imageUrl && geometry?.norm && geometry?.image_size);
  const activeTool = TOOLS.find((t) => t.id === tool)!;
  const cm = (px: number) => (ppm ? Math.round((px / ppm) * 100) : null);

  return (
    <div>
      {/* шапка */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <div>
          <button onClick={() => router.push(`/projects/${projectId}`)} className="text-sm text-blue-600 hover:underline">
            ← К проекту
          </button>
          <h1 className="text-2xl font-bold">Проверка плана</h1>
        </div>
        <div className="flex items-center gap-2">
          {notice && (
            <span className={`text-sm ${notice.error ? "text-red-600" : "text-green-700"}`}>{notice.text}</span>
          )}
          {dirty && !notice && <span className="text-sm text-amber-700">Есть несохранённые правки</span>}
          <button onClick={() => save(false)} disabled={saving}
            className="border px-4 py-2 rounded-lg hover:bg-gray-50 disabled:opacity-50">
            Сохранить
          </button>
          <button onClick={() => save(true, "viewer")} disabled={saving}
            className="bg-green-600 text-white px-5 py-2 rounded-lg hover:bg-green-700 disabled:opacity-50">
            {saving ? "Сохраняю…" : "Подтвердить и открыть 3D"}
          </button>
        </div>
      </div>

      {/* инструменты */}
      <div className="flex flex-wrap items-center gap-2 mb-3 p-2 bg-gray-100 rounded-lg">
        {TOOLS.map((t) => (
          <button key={t.id} onClick={() => setTool(t.id)} title={`${t.label} (${t.key})`}
            className={`px-3 py-1.5 rounded-md text-sm font-medium ${
              tool === t.id ? (t.id === "erase" ? "bg-red-600 text-white" : "bg-gray-800 text-white") : "bg-white border hover:bg-gray-50"}`}>
            {t.label} <span className="opacity-50 text-xs">{t.key}</span>
          </button>
        ))}
        <span className="w-px h-6 bg-gray-300 mx-1" />
        <button onClick={undo} disabled={!past.current.length} title="Отменить (Ctrl+Z)"
          className="px-3 py-1.5 rounded-md text-sm bg-white border hover:bg-gray-50 disabled:opacity-40">↶ Отменить</button>
        <button onClick={redo} disabled={!future.current.length} title="Вернуть (Ctrl+Shift+Z)"
          className="px-3 py-1.5 rounded-md text-sm bg-white border hover:bg-gray-50 disabled:opacity-40">↷ Вернуть</button>
        <button onClick={() => setFitSignal((n) => n + 1)}
          className="px-3 py-1.5 rounded-md text-sm bg-white border hover:bg-gray-50">Вписать</button>
        {hasUnderlay && (
          <label className="flex items-center gap-2 text-sm text-gray-700 ml-1">
            <input type="checkbox" checked={showImage} onChange={(e) => setShowImage(e.target.checked)} />
            Исходный план
            <input type="range" min={0.15} max={1} step={0.05} value={imageOpacity} disabled={!showImage}
              onChange={(e) => setImageOpacity(parseFloat(e.target.value))} className="w-24" aria-label="Прозрачность исходного плана" />
          </label>
        )}
        <span className="ml-auto text-xs text-gray-500 max-w-md text-right">{activeTool.hint}</span>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_340px] gap-4">
        {/* холст */}
        <div className="border rounded-lg overflow-hidden bg-white" style={{ height: "max(560px, calc(100vh - 250px))" }}>
          <PlanEditor
            plan={plan} rooms={rooms} preview={preview} previewFresh={previewVersion === version}
            geometry={geometry} imageUrl={imageUrl} showImage={showImage && hasUnderlay} imageOpacity={imageOpacity}
            tool={tool} onToolChange={setTool} selection={selection} onSelect={setSelection}
            ghost={aiGhost} onBegin={begin} onChange={change} pixelsPerMeter={ppm} fitSignal={fitSignal}
          />
        </div>

        {/* боковая панель */}
        <div className="border rounded-lg p-4 bg-white overflow-y-auto" style={{ maxHeight: "max(560px, calc(100vh - 250px))" }}>
          {/* выбранный элемент */}
          {selWall && (
            <div className="mb-4 p-3 border border-blue-200 bg-blue-50/50 rounded-lg">
              <h2 className="font-semibold text-sm mb-2">Стена</h2>
              <p className="text-xs text-gray-600 mb-2">
                Длина: {ppm ? `${(wallLength(selWall) / ppm).toFixed(2)} м` : `${Math.round(wallLength(selWall))} px`}
              </p>
              <label className="block text-xs text-gray-700 mb-1">Толщина{ppm ? ", см" : ", px"}</label>
              <input type="number" min={1} step={1}
                value={ppm ? cm(selWall.thickness)! : Math.round(selWall.thickness)}
                onChange={(e) => {
                  const v = parseFloat(e.target.value);
                  if (v > 0) patchWall(selWall.id, { thickness: ppm ? (v / 100) * ppm : v });
                }}
                className="w-full border rounded px-2 py-1 text-sm mb-2" />
              <button onClick={removeSelected} className="text-xs px-2 py-1 rounded border border-red-300 text-red-700 hover:bg-red-50">
                Удалить стену
              </button>
            </div>
          )}
          {selOpening && selection && selection.kind !== "wall" && (
            <div className="mb-4 p-3 border border-blue-200 bg-blue-50/50 rounded-lg">
              <h2 className="font-semibold text-sm mb-2">{selection.kind === "door" ? "Дверь" : "Окно"}</h2>
              <label className="block text-xs text-gray-700 mb-1">Ширина{ppm ? ", см" : ", px"}</label>
              <input type="number" min={1} step={1}
                value={ppm ? cm(selOpening.width)! : Math.round(selOpening.width)}
                onChange={(e) => {
                  const v = parseFloat(e.target.value);
                  if (v > 0) patchOpening(selection.kind as "door" | "window", selOpening.id, { width: ppm ? (v / 100) * ppm : v });
                }}
                className="w-full border rounded px-2 py-1 text-sm mb-2" />
              <div className="flex gap-2">
                <button onClick={() => switchOpeningType(selection.kind as "door" | "window", selOpening.id)}
                  className="text-xs px-2 py-1 rounded border hover:bg-gray-50">
                  Сделать {selection.kind === "door" ? "окном" : "дверью"}
                </button>
                <button onClick={removeSelected} className="text-xs px-2 py-1 rounded border border-red-300 text-red-700 hover:bg-red-50">
                  Удалить
                </button>
              </div>
            </div>
          )}

          {aiReview && (
            <AiReviewPanel
              review={aiReview}
              onReviewChange={(r) => { setAiReview(r); setDirty(true); }}
              walls={plan.walls} doors={plan.doors} windows={plan.windows}
              setWalls={(f) => { begin(); change({ ...planRef.current, walls: typeof f === "function" ? f(planRef.current.walls) : f }); }}
              setDoors={(f) => { begin(); change({ ...planRef.current, doors: typeof f === "function" ? f(planRef.current.doors) : f }); }}
              setWindows={(f) => { begin(); change({ ...planRef.current, windows: typeof f === "function" ? f(planRef.current.windows) : f }); }}
              onHover={setAiGhost}
            />
          )}

          {/* масштаб */}
          <div className="mb-4 p-3 bg-amber-50 border border-amber-200 rounded-lg">
            <label className="block text-sm font-semibold text-amber-900 mb-1">Площадь квартиры, м²</label>
            <input type="text" inputMode="decimal" value={areaM2} onChange={(e) => { setAreaM2(e.target.value); setDirty(true); }}
              placeholder="например, 37.8"
              className="w-full border border-amber-300 rounded px-2 py-1.5 text-sm focus:border-amber-500 focus:outline-none" />
            <p className="text-xs text-amber-800 mt-1.5">
              {totalArea > 0
                ? <>Сейчас по плану: <b>{totalArea.toFixed(1)} м²</b> ({scaleNote}).</>
                : "Комнаты не замкнуты — площадь не посчитать."}
              {!scale?.from_area && " Введите площадь с чертежа — масштаб станет точным."}
            </p>
          </div>

          {/* комнаты */}
          <h2 className="font-semibold text-sm mb-1">Комнаты ({rooms.length})</h2>
          <p className="text-xs text-gray-500 mb-2">Считаются из стен сами. Здесь — только название и тип.</p>
          <div className="space-y-2 mb-4">
            {rooms.map((r) => (
              <div key={r.id} className="border rounded-lg p-2">
                <input type="text" value={r.label} onChange={(e) => patchRoom(r.id, { label: e.target.value })}
                  className="w-full font-medium text-sm border-b border-transparent hover:border-gray-300 focus:border-blue-500 focus:outline-none bg-transparent" />
                <div className="flex items-center gap-2 mt-1">
                  <select value={r.type} onChange={(e) => setRoomType(r, e.target.value)} className="border rounded px-2 py-1 text-xs flex-1">
                    {ROOM_TYPES.map((t) => <option key={t.value} value={t.value}>{t.label}</option>)}
                  </select>
                  {!!r.area_sqm && <span className="text-xs text-gray-500 whitespace-nowrap">{r.area_sqm} м²</span>}
                </div>
              </div>
            ))}
            {rooms.length === 0 && (
              <p className="text-xs text-gray-500">Нет замкнутых комнат. Дорисуйте стены так, чтобы контур замкнулся.</p>
            )}
          </div>

          <div className="grid grid-cols-3 gap-2 text-center mb-3">
            {([["Стены", plan.walls.length], ["Двери", plan.doors.length], ["Окна", plan.windows.length]] as [string, number][])
              .map(([label, count]) => (
                <div key={label} className="bg-gray-50 p-2 rounded">
                  <p className="text-lg font-bold">{count}</p>
                  <p className="text-xs text-gray-500">{label}</p>
                </div>
              ))}
          </div>
          {!geometry?.source && (
            <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">
              Этот план распознан прежней версией: стены одной толщины, исходная картинка под план не подкладывается.
              Запустите распознавание заново на странице проекта — стены, проёмы и комнаты снимутся с чертежа точнее.
            </p>
          )}
          {geometry?.source === "yolo" && (
            <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">
              Стены этого чертежа не удалось снять с изображения — показано грубое распознавание. Скорее всего, понадобится больше правок.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
