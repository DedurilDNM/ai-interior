"use client";

/*
 * «Правки ИИ» на экране Confirm.
 *
 * ИИ-судья (backend: app/parsing/ai_reviewer.py) при парсинге уже применил
 * вердикты, подтверждённые изображением, и записал след в data.ai_review.
 * Здесь пользователь видит каждую правку и может:
 *   - вернуть применённую (удалённый элемент возвращается, смена типа откатывается);
 *   - принять спорное удаление стены (ИИ уверен, картинка — нет);
 *   - добавить пропущенный элемент, который нашёл ИИ, или отклонить предложение.
 * Каждое решение пишется в user_action и уходит на сервер при сохранении —
 * это размеченные данные для дообучения YOLO.
 *
 * Координаты в ai_review — те же нормализованные пиксели, что у стен/проёмов
 * (space = "normalized_px"); для старых данных геометрические действия скрыты.
 */

import { useState, type Dispatch, type SetStateAction } from "react";

export type ElemType = "wall" | "door" | "window";
export type UserAction = "reverted" | "accepted" | "added" | "dismissed";

export interface AiDecision {
  id: string;
  element_id?: string;
  type: ElemType;
  verdict: "remove" | "retype";
  new_type?: "door" | "window";
  new_id?: string;
  reason: string;
  why: string;
  status: "applied" | "rejected_cv" | "rejected_invalid" | "suggested";
  original?: PlanElement;
  user_action?: UserAction;
}

export interface AiSuggestion {
  type: ElemType;
  reason: string;
  status: "suggested" | "untrusted_calibration";
  start?: number[];
  end?: number[];
  position?: number[];
  added_id?: string;
  user_action?: UserAction;
}

export interface AiReview {
  status: "ok" | "skipped" | "error";
  reason?: string;
  model?: string;
  space?: string;
  decisions?: AiDecision[];
  suggestions?: AiSuggestion[];
}

// Что подсветить на плане при наведении на пункт списка
export type AiGhost =
  | { kind: "line"; start: number[]; end: number[]; tone: "removed" | "proposed" }
  | { kind: "opening"; position: number[]; width: number; tone: "removed" | "proposed" };

// Элементы плана — как на странице Confirm (WallData/DoorData/WindowData + поля бэкенда)
type Item = { id: string; position: number[]; width: number; is_horizontal?: boolean };
type Wall = { id: string; start: number[]; end: number[]; thickness: number };
// Элемент в следе ИИ: стена (start/end) или проём (position/width)
export type PlanElement = {
  id: string;
  start?: number[];
  end?: number[];
  thickness?: number;
  position?: number[];
  width?: number;
  is_horizontal?: boolean;
  ai_retyped?: boolean;  // тип сменил ИИ
  ai_added?: boolean;    // добавлен по предложению ИИ
};

interface Props {
  review: AiReview;
  onReviewChange: (r: AiReview) => void;
  walls: Wall[];
  setWalls: Dispatch<SetStateAction<Wall[]>>;
  setDoors: Dispatch<SetStateAction<Item[]>>;
  setWindows: Dispatch<SetStateAction<Item[]>>;
  doors: Item[];
  windows: Item[];
  onHover: (g: AiGhost | null) => void;
}

const NAME: Record<ElemType, string> = { wall: "стена", door: "дверь", window: "окно" };
const NAME_ACC: Record<ElemType, string> = { wall: "стену", door: "дверь", window: "окно" };
// род: «удалена стена», но «удалено окно»
const ENDING: Record<ElemType, string> = { wall: "а", door: "а", window: "о" };

function median(xs: number[], fallback: number) {
  if (!xs.length) return fallback;
  const s = [...xs].sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
}

function ghostOf(geom: PlanElement | AiSuggestion | undefined, tone: "removed" | "proposed"): AiGhost | null {
  if (!geom) return null;
  if (geom.start && geom.end) return { kind: "line", start: geom.start, end: geom.end, tone };
  if (geom.position) return { kind: "opening", position: geom.position, width: ("width" in geom && geom.width) || 30, tone };
  return null;
}

// Ориентация проёма — по ближайшей стене (как в бэкенде: флаг YOLO врёт)
function nearestIsHorizontal(p: number[], walls: Wall[]): boolean {
  let best = Infinity;
  let isH = true;
  for (const w of walls) {
    const [x1, y1] = w.start;
    const [x2, y2] = w.end;
    const dx = x2 - x1, dy = y2 - y1;
    const l2 = dx * dx + dy * dy;
    if (!l2) continue;
    const t = Math.max(0, Math.min(1, ((p[0] - x1) * dx + (p[1] - y1) * dy) / l2));
    const d = Math.hypot(p[0] - (x1 + t * dx), p[1] - (y1 + t * dy));
    if (d < best) { best = d; isH = Math.abs(dx) >= Math.abs(dy); }
  }
  return isH;
}

export default function AiReviewPanel(props: Props) {
  const { review, onReviewChange, walls, doors, windows, setWalls, setDoors, setWindows, onHover } = props;
  const [showRejected, setShowRejected] = useState(false);

  if (review.status !== "ok") {
    return (
      <div className="mb-4 p-3 bg-gray-50 border rounded-lg text-xs text-gray-600">
        <p className="font-semibold text-gray-700 mb-0.5">Проверка ИИ не выполнялась</p>
        <p>{review.reason || "причина неизвестна"} — план распознан без неё.</p>
      </div>
    );
  }

  const geometric = review.space === "normalized_px";
  const decisions = review.decisions || [];
  const suggestions = review.suggestions || [];

  const patchDecision = (i: number, patch: Partial<AiDecision>) => {
    const next = decisions.map((d, j) => (j === i ? { ...d, ...patch } : d));
    onReviewChange({ ...review, decisions: next });
  };
  const patchSuggestion = (i: number, patch: Partial<AiSuggestion>) => {
    const next = suggestions.map((s, j) => (j === i ? { ...s, ...patch } : s));
    onReviewChange({ ...review, suggestions: next });
  };

  const addItem = (type: ElemType, item: PlanElement) => {
    if (type === "wall") {
      setWalls((prev) => (prev.some((x) => x.id === item.id) ? prev : [...prev, item as Wall]));
    } else {
      (type === "door" ? setDoors : setWindows)((prev) =>
        prev.some((x) => x.id === item.id) ? prev : [...prev, item as Item]);
    }
  };
  const removeItem = (type: ElemType, id: string) => {
    if (type === "wall") setWalls((prev) => prev.filter((x) => x.id !== id));
    else (type === "door" ? setDoors : setWindows)((prev) => prev.filter((x) => x.id !== id));
  };

  // ── применённые: вернуть / отменить возврат
  const toggleRevert = (i: number) => {
    const d = decisions[i];
    if (!d.original) return;
    const reverting = d.user_action !== "reverted";
    if (d.verdict === "retype" && d.new_type && d.new_id) {
      if (reverting) { removeItem(d.new_type, d.new_id); addItem(d.type, d.original); }
      else {
        removeItem(d.type, d.original.id);
        addItem(d.new_type, { ...d.original, id: d.new_id, ai_retyped: true });
      }
    } else {
      if (reverting) addItem(d.type, d.original);
      else removeItem(d.type, d.original.id);
    }
    patchDecision(i, { user_action: reverting ? "reverted" : undefined });
  };

  // ── спорные удаления стен: удалить / отменить
  const toggleAccept = (i: number) => {
    const d = decisions[i];
    const id = d.element_id;
    if (!id) return;
    if (d.user_action !== "accepted") {
      const current = walls.find((w) => w.id === id);
      if (!current) return;
      removeItem("wall", id);
      patchDecision(i, { user_action: "accepted", original: current });
    } else {
      if (d.original) addItem("wall", d.original);
      patchDecision(i, { user_action: undefined });
    }
  };

  // ── пропуски: добавить / отменить
  const toggleAdd = (i: number) => {
    const s = suggestions[i];
    if (s.user_action === "added" && s.added_id) {
      removeItem(s.type, s.added_id);
      patchSuggestion(i, { user_action: undefined, added_id: undefined });
      return;
    }
    const id = `${s.type === "window" ? "win" : s.type}_ai_add_${i + 1}`;
    if (s.type === "wall" && s.start && s.end) {
      const thickness = median(walls.map((w) => w.thickness || 0).filter(Boolean), 10);
      addItem("wall", { id, start: s.start.map(Math.round), end: s.end.map(Math.round), thickness, ai_added: true });
    } else if (s.position) {
      const same = s.type === "door" ? doors : windows;
      const width = median(same.map((x) => x.width || 0).filter(Boolean), s.type === "door" ? 30 : 40);
      const position = s.position.map(Math.round);
      addItem(s.type, { id, position, width, is_horizontal: nearestIsHorizontal(position, walls), ai_added: true });
    } else return;
    patchSuggestion(i, { user_action: "added", added_id: id });
  };

  const toggleDismiss = (kind: "d" | "s", i: number) => {
    if (kind === "d") patchDecision(i, { user_action: decisions[i].user_action === "dismissed" ? undefined : "dismissed" });
    else patchSuggestion(i, { user_action: suggestions[i].user_action === "dismissed" ? undefined : "dismissed" });
  };

  const applied = decisions.map((d, i) => [d, i] as const).filter(([d]) => d.status === "applied");
  const disputed = decisions.map((d, i) => [d, i] as const)
    .filter(([d]) => d.status === "suggested" && d.verdict === "remove" && d.type === "wall");
  const rejected = decisions.filter((d) => d.status === "rejected_cv" || d.status === "rejected_invalid");
  const missing = suggestions.map((s, i) => [s, i] as const).filter(([s]) => s.status === "suggested");
  const untrusted = suggestions.filter((s) => s.status === "untrusted_calibration").length;

  const total = applied.length + disputed.length + missing.length;

  const btn = "text-xs px-2 py-0.5 rounded border whitespace-nowrap";
  const row = "flex items-start justify-between gap-2 p-1.5 rounded text-xs hover:bg-violet-50";

  const reasonLine = (d: { reason: string; why?: string }) => (
    <span className="block text-[11px] text-gray-500 leading-snug">
      {d.why ? `${d.why}. ` : ""}{d.reason ? <span className="italic">ИИ: {d.reason}</span> : null}
    </span>
  );

  return (
    <div className="mb-4 p-3 border border-violet-200 bg-violet-50/40 rounded-lg">
      <h2 className="font-semibold text-sm text-violet-900 mb-1 flex items-center justify-between">
        <span>Правки ИИ ({total})</span>
        {review.model && <span className="text-[10px] font-normal text-violet-500">{review.model}</span>}
      </h2>
      {total === 0 && (
        <p className="text-xs text-gray-600">ИИ проверил план и ничего не исправил.</p>
      )}
      {!geometric && total > 0 && (
        <p className="text-xs text-amber-700 mb-1">Старый формат данных — откат недоступен, перепарсите план.</p>
      )}

      {applied.length > 0 && (
        <div className="mb-2">
          <p className="text-[11px] uppercase tracking-wide text-violet-700 mt-1 mb-0.5">Исправлено автоматически</p>
          {applied.map(([d, i]) => {
            const done = d.user_action === "reverted";
            const title = d.verdict === "retype" && d.new_type
              ? `${d.id}: ${NAME[d.type]} → ${NAME[d.new_type]}`
              : `${d.id}: удален${ENDING[d.type]} ${NAME[d.type]}`;
            return (
              <div key={`a${i}`} className={row}
                onMouseEnter={() => onHover(ghostOf(d.original, "removed"))}
                onMouseLeave={() => onHover(null)}>
                <span className={done ? "line-through text-gray-400" : "text-gray-800"}>
                  {title}{reasonLine(d)}
                </span>
                {geometric && d.original && (
                  <button onClick={() => toggleRevert(i)}
                    className={`${btn} ${done ? "bg-white text-gray-600" : "bg-white text-violet-700 border-violet-300 hover:bg-violet-100"}`}>
                    {done ? "Отменить" : "Вернуть"}
                  </button>
                )}
              </div>
            );
          })}
        </div>
      )}

      {disputed.length > 0 && (
        <div className="mb-2">
          <p className="text-[11px] uppercase tracking-wide text-amber-700 mt-1 mb-0.5">ИИ считает лишним — решите сами</p>
          {disputed.map(([d, i]) => {
            const wall = walls.find((w) => w.id === d.element_id);
            const accepted = d.user_action === "accepted";
            const dismissed = d.user_action === "dismissed";
            return (
              <div key={`q${i}`} className={row}
                onMouseEnter={() => onHover(ghostOf(accepted ? d.original : wall, "proposed"))}
                onMouseLeave={() => onHover(null)}>
                <span className={dismissed ? "text-gray-400" : "text-gray-800"}>
                  {d.id}: {NAME[d.type]}{accepted ? ` — удален${ENDING[d.type]}` : dismissed ? ` — оставлен${ENDING[d.type]}` : ""}
                  {reasonLine(d)}
                </span>
                {geometric && (
                  <span className="flex gap-1">
                    {!dismissed && (wall || accepted) && (
                      <button onClick={() => toggleAccept(i)}
                        className={`${btn} bg-white ${accepted ? "text-gray-600" : "text-red-700 border-red-300 hover:bg-red-50"}`}>
                        {accepted ? "Отменить" : "Удалить"}
                      </button>
                    )}
                    {!accepted && (
                      <button onClick={() => toggleDismiss("d", i)} className={`${btn} bg-white text-gray-600`}>
                        {dismissed ? "Отменить" : "Оставить"}
                      </button>
                    )}
                  </span>
                )}
              </div>
            );
          })}
        </div>
      )}

      {missing.length > 0 && (
        <div className="mb-2">
          <p className="text-[11px] uppercase tracking-wide text-emerald-700 mt-1 mb-0.5">ИИ нашёл пропущенное</p>
          {missing.map(([s, i]) => {
            const added = s.user_action === "added";
            const dismissed = s.user_action === "dismissed";
            return (
              <div key={`m${i}`} className={row}
                onMouseEnter={() => onHover(ghostOf(s, "proposed"))}
                onMouseLeave={() => onHover(null)}>
                <span className={dismissed ? "text-gray-400" : "text-gray-800"}>
                  {added ? `Добавлен${ENDING[s.type]} ${NAME[s.type]}` : dismissed ? `Отклонено: ${NAME[s.type]}` : `Добавить ${NAME_ACC[s.type]}?`}
                  {reasonLine(s)}
                </span>
                {geometric && (
                  <span className="flex gap-1">
                    {!dismissed && (
                      <button onClick={() => toggleAdd(i)}
                        className={`${btn} bg-white ${added ? "text-gray-600" : "text-emerald-700 border-emerald-300 hover:bg-emerald-50"}`}>
                        {added ? "Отменить" : "Добавить"}
                      </button>
                    )}
                    {!added && (
                      <button onClick={() => toggleDismiss("s", i)} className={`${btn} bg-white text-gray-600`}>
                        {dismissed ? "Отменить" : "Нет"}
                      </button>
                    )}
                  </span>
                )}
              </div>
            );
          })}
        </div>
      )}

      {(rejected.length > 0 || untrusted > 0) && (
        <div className="mt-1 border-t border-violet-100 pt-1">
          <button onClick={() => setShowRejected((v) => !v)} className="text-[11px] text-gray-500 hover:text-gray-700">
            {showRejected ? "▾" : "▸"} Не применено: {rejected.length} отклонено проверкой по изображению
            {untrusted > 0 ? `, ${untrusted} неточных предложений скрыто` : ""}
          </button>
          {showRejected && rejected.map((d, i) => (
            <div key={`r${i}`} className="p-1.5 text-xs text-gray-500"
              onMouseEnter={() => {
                const cur = d.type === "wall" ? walls.find((w) => w.id === d.element_id)
                  : (d.type === "door" ? doors : windows).find((x) => x.id === d.element_id);
                onHover(ghostOf(cur, "proposed"));
              }}
              onMouseLeave={() => onHover(null)}>
              {d.id}: {d.verdict === "retype" ? `${NAME[d.type]} → ${d.new_type ? NAME[d.new_type] : "?"}` : `удалить ${NAME_ACC[d.type]}`}
              {reasonLine(d)}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
