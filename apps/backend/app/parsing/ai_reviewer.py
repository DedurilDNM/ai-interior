"""
ИИ-судья детекции (Этап 1, режим A: только вердикты).

Почему так (три прошлые попытки провалились, см. ai_wall_corrector.py):
* VLM хорош в СЕМАНТИКЕ («это стена или размерная линия?») и плох в ТОЧНОЙ
  ГЕОМЕТРИИ. Поэтому модель не рисует и не двигает стены — она выносит вердикты
  по уже найденным элементам: keep / remove / retype.
* Set-of-Marks: каждый элемент рисуется НА СВОЁМ НАСТОЯЩЕМ МЕСТЕ с крупным ID
  (W1/D1/O1) + сетка в нашей явно заданной системе 0–1000. Прошлый корректор
  рисовал стены со сдвигом (думал, что координаты нормализованы) — модель
  видела одно, а правила другое.
* Каждый вердикт ПРОВЕРЯЕТСЯ по изображению (CV). Правка, которую картинка не
  подтверждает, отклоняется. Прошлый корректор применял всё вслепую.
* Пропуски (missing) модель называет примерно — в режиме A это только
  ПРЕДЛОЖЕНИЯ в аудите, геометрию не трогаем. Доверие к ним — по калибровке:
  модель называет центры двух известных элементов, мы меряем её ошибку.
* Аудит `ai_review` в данных: что предложено, что применено, что отклонено и
  почему + исходные удалённые элементы (можно откатить на Confirm). Это же —
  размеченные данные для дообучения YOLO.
* Кеш ответа модели по md5(картинка + детекция + модель + версия промпта):
  один и тот же план перепарсивают десятки раз, платить каждый раз незачем.
  CV-проверка при попадании в кеш пересчитывается (она дешёвая и детерминирована).

Все координаты на входе/выходе — пиксели ОРИГИНАЛА (см. coords.py). Вызывается
до детекции комнат, чтобы комнаты строились по исправленным стенам.
"""

import copy
import hashlib
import json
import logging
import math
import os
import time

import cv2
import numpy as np

from app.parsing.vlm_client import VLMUnavailable

logger = logging.getLogger(__name__)

PROMPT_VERSION = 3
GRID = 1000              # модель видит координаты 0..1000 по каждой оси
RENDER_MAX_SIDE = 1600   # картинка для модели: крупно, но без лишних токенов

# CV-пороги — те же, что у _refine_openings_from_image (одна физика картинки)
DARK_VAL = 120           # пиксель темнее этого = чернила
STRIP_DARK_FRAC = 0.45   # поперечная полоса «тёмная», если чернил ≥ 45%
WALL_PRESENT_FRAC = 0.5  # стена ЕСТЬ на картинке, если похожа на стену ≥ 50% длины
WALL_ABSENT_FRAC = 0.25  # стены НЕТ — только если похожа < 25% длины (между — неясно)
OPENING_LIGHT_FRAC = 0.5 # проём ЕСТЬ, если в его окрестности ≥ 50% «светлых» полос

# Калибровка: ошибка модели в единицах сетки (4% кадра). Больше → её примерным
# координатам (пропуски) не верим.
CALIB_MAX_ERR = 40.0

COLORS = {  # BGR
    "wall": (200, 0, 200),
    "door": (0, 170, 0),
    "window": (220, 120, 0),
}
PREFIX = {"wall": "W", "door": "D", "window": "O"}


# ───────────────────────── геометрия и CV ─────────────────────────

def _wall_axis(wall):
    (ax, ay), (bx, by) = wall["start"], wall["end"]
    return float(ax), float(ay), float(bx), float(by)


def _cross_ink(gray, x, y, nx, ny, ts):
    """
    Тушь в точках x,y + t·(nx,ny). Точки ЗА КАДРОМ отбрасываются, а не
    прижимаются к краю: иначе тёмная крайняя строка (рамка листа) размножалась
    и давала ложную «заливку» и тушь «с обеих сторон» — рамку на плане 22896745
    CV признавал стеной (wall_frac 1.0).
    """
    H, W = gray.shape
    xs = np.round(x + nx * ts).astype(int)
    ys = np.round(y + ny * ts).astype(int)
    inside = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
    return gray[ys[inside], xs[inside]] < DARK_VAL


def _strip_dark(gray, x, y, nx, ny, half):
    """Доля чернил в поперечной полосе (нормаль nx,ny, полуширина half) в точке x,y."""
    ink = _cross_ink(gray, x, y, nx, ny, np.arange(-half, half + 1))
    return float(np.mean(ink)) if ink.size else 0.0


def _band_bounded(gray, x, y, nx, ny, limit):
    """
    Тёмное в точке x,y — ПОЛОСА, а не край большого тёмного пятна: идя от
    центра в обе стороны, светлое находится не дальше limit. За кадром — бумага.
    """
    H, W = gray.shape
    for sign in (1, -1):
        for t in range(limit + 1):
            px, py = int(round(x + sign * nx * t)), int(round(y + sign * ny * t))
            if not (0 <= px < W and 0 <= py < H) or gray[py, px] >= DARK_VAL:
                break
        else:
            return False
    return True


def _strip_wall_like(gray, x, y, nx, ny, thickness):
    """
    Похоже ли сечение в точке x,y на стену. Две улики:
    * заливка — поперечная полоса в основном тёмная (стены залиты тушью/серым)
      И ограничена светлым с обеих сторон на ширине ≤ 3 толщин. Без второго
      условия край залитой мебели (диван) проходил как стена: замер на 19
      планах — модель верно назвала края дивана «мебелью», CV отклонил;
    * контур — тушь есть ПО ОБЕ стороны от осевой (стены нарисованы двумя
      тонкими линиями, внутри белое — технические чертежи, замерено на плане
      22896745: под осью YOLO-стен там фон 254).
    Размерная линия, рамка листа, край мебели — одна линия: ни заливки, ни
    туши с двух сторон. Центр ±1 px не смотрим — там может лежать сама линия.
    """
    if (_strip_dark(gray, x, y, nx, ny, int(max(thickness / 2.0 + 2, 4))) >= STRIP_DARK_FRAC
            and _band_bounded(gray, x, y, nx, ny, int(max(3 * thickness, 12)))):
        return True
    reach = int(max(thickness, 6))  # толщина YOLO неточная — контур ищем с запасом
    return (bool(np.any(_cross_ink(gray, x, y, nx, ny, np.arange(-reach, -1))))
            and bool(np.any(_cross_ink(gray, x, y, nx, ny, np.arange(2, reach + 1)))))


def segment_wall_fraction(gray, a, b, thickness, step=2.0):
    """
    Доля длины отрезка a→b, на которой сечение похоже на стену (заливка или
    двойной контур). Настоящая стена ≈ 1.0, размерная линия/текст/пустота ≈ 0.
    """
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay)
    if length < 1:
        return 0.0
    ux, uy = (bx - ax) / length, (by - ay) / length
    nx, ny = -uy, ux
    n = max(int(length / step), 1)
    hits = 0
    for i in range(n + 1):
        t = i / n
        if _strip_wall_like(gray, ax + (bx - ax) * t, ay + (by - ay) * t, nx, ny, thickness):
            hits += 1
    return hits / (n + 1)


def segment_line_px(gray, a, b, reach):
    """
    Толщина самой толстой линии туши поперёк отрезка (75-й перцентиль по длине), px.
    Размерные линии и рамка листа — 1-2 px, перегородка одной линией — 3-8 px
    (замерено на 4 планах). Перегородку CV «стеной» не признаёт (ни заливки, ни
    двойного контура), поэтому без этой меры её удаление прошло бы как ложной.
    """
    ax, ay = a
    bx, by = b
    length = math.hypot(bx - ax, by - ay)
    if length < 1:
        return 0
    ux, uy = (bx - ax) / length, (by - ay) / length
    ts = np.arange(-reach, reach + 1)
    runs = []
    for t in np.linspace(0.05, 0.95, 40):
        x, y = ax + (bx - ax) * t, ay + (by - ay) * t
        best = cur = 0
        for dark in _cross_ink(gray, x, y, -uy, ux, ts):
            cur = cur + 1 if dark else 0
            best = max(best, cur)
        runs.append(best)
    return float(np.percentile(runs, 75))


def _nearest_wall(pos, walls):
    best = None
    for w in walls:
        ax, ay, bx, by = _wall_axis(w)
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy
        if l2 == 0:
            continue
        t = max(0.0, min(1.0, ((pos[0] - ax) * dx + (pos[1] - ay) * dy) / l2))
        px, py = ax + t * dx, ay + t * dy
        d = math.hypot(pos[0] - px, pos[1] - py)
        if best is None or d < best[0]:
            best = (d, w, px, py)
    return best


def opening_evidence(gray, op, walls):
    """
    Есть ли на картинке проём в месте детекции: (on_wall, light_frac).
    on_wall — детекция лежит на какой-то стене; light_frac — доля «светлых»
    поперечных полос вдоль стены в окрестности проёма (разрыв/остекление).
    """
    pos = op.get("position")
    if not pos:
        return False, 0.0
    H, W = gray.shape
    near = _nearest_wall(pos, walls)
    if near is None:
        return False, 0.0
    dist, w, px, py = near
    thick = max(float(w.get("thickness", 10)), 6.0)
    # дальше ~3 толщин или 3% кадра от любой стены — проём ни в какой стене
    if dist > max(3 * thick, 0.03 * min(H, W)):
        return False, 0.0
    ax, ay, bx, by = _wall_axis(w)
    length = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / length, (by - ay) / length
    nx, ny = -uy, ux
    half = int(thick / 2 + 2)
    span = max(min(float(op.get("width", 20)) * 0.25, 15.0), 3.0)
    ts = np.arange(-span, span + 1, 1.0)
    light = [_strip_dark(gray, px + ux * t, py + uy * t, nx, ny, half) < STRIP_DARK_FRAC for t in ts]
    return True, float(np.mean(light))


# ───────────────────────── Set-of-Marks ─────────────────────────

class Frame:
    """Перевод пикселей оригинала ↔ сетка 0..1000 (по каждой оси отдельно)."""

    def __init__(self, width, height):
        self.w, self.h = float(width), float(height)

    def to_grid(self, x, y):
        return [int(round(x / self.w * GRID)), int(round(y / self.h * GRID))]

    def to_px(self, gx, gy):
        return [gx / GRID * self.w, gy / GRID * self.h]


def build_marks(walls, doors, windows):
    """Стабильные ID для модели: W1.., D1.., O1.. → (тип, индекс в списке)."""
    marks = {}
    for typ, items in (("wall", walls), ("door", doors), ("window", windows)):
        for i, _ in enumerate(items):
            marks[f"{PREFIX[typ]}{i + 1}"] = (typ, i)
    return marks


def _put_label(img, text, x, y, color, scale, thick, placed):
    """
    Подпись у точки (x, y), не налезающая на уже поставленные (placed — их
    прямоугольники). Замерено: подпись дубля закрывала подпись оригинала, и
    модель «находила» калибровочный элемент на чужом месте (ошибка 304/1000).
    Сдвинутая подпись соединяется с точкой тонкой линией.
    """
    font = cv2.FONT_HERSHEY_SIMPLEX
    (tw, th), base = cv2.getTextSize(text, font, scale, thick)
    bw, bh = tw + 4, th + base + 3
    H, W = img.shape[:2]

    def rect_at(cx, cy):
        x0 = int(max(2, min(W - bw - 2, cx - bw / 2)))
        y0 = int(max(2, min(H - bh - 2, cy - bh / 2)))
        return x0, y0, x0 + bw, y0 + bh

    def free(r):
        return all(r[2] <= q[0] or r[0] >= q[2] or r[3] <= q[1] or r[1] >= q[3] for q in placed)

    rect = rect_at(x, y)
    if not free(rect):
        step = bh + 2
        offsets = [(dx * (bw + 2) * ring / 1.0, dy * step * ring)
                   for ring in range(1, 6)
                   for dx, dy in ((0, -1), (0, 1), (1, 0), (-1, 0), (1, -1), (-1, -1), (1, 1), (-1, 1))]
        for dx, dy in offsets:
            r = rect_at(x + dx, y + dy)
            if free(r):
                rect = r
                break
    x0, y0, x1, y1 = rect
    if not (x0 <= x <= x1 and y0 <= y <= y1):
        cx = min(max(x, x0), x1)
        cy = min(max(y, y0), y1)
        cv2.line(img, (int(x), int(y)), (int(cx), int(cy)), color, 1, cv2.LINE_AA)
    cv2.rectangle(img, (x0, y0), (x1, y1), (255, 255, 255), -1)
    cv2.rectangle(img, (x0, y0), (x1, y1), color, 1)
    cv2.putText(img, text, (x0 + 2, y1 - base - 1), font, scale, color, thick, cv2.LINE_AA)
    placed.append(rect)


def render_marks(img_bgr, walls, doors, windows):
    """
    Картинка для модели: оригинал (уменьшенный) + сетка 0..1000 + элементы на
    СВОИХ местах с ID. Возвращает PNG-байты. Масштаб единый по осям, поэтому
    сетка в долях кадра совпадает с Frame независимо от уменьшения.
    """
    H, W = img_bgr.shape[:2]
    k = min(1.0, RENDER_MAX_SIDE / max(H, W))
    img = cv2.resize(img_bgr, (int(round(W * k)), int(round(H * k))), interpolation=cv2.INTER_AREA) if k < 1 else img_bgr.copy()
    h, w = img.shape[:2]
    # чертёж приглушаем, чтобы метки читались поверх
    img = cv2.addWeighted(img, 0.75, np.full_like(img, 255), 0.25, 0)

    scale = max(0.45, min(h, w) / 1400.0)
    lw = max(2, int(round(min(h, w) / 400)))
    grid_c = (150, 150, 150)
    for g in range(0, GRID + 1, 100):
        x = int(round(g / GRID * (w - 1)))
        y = int(round(g / GRID * (h - 1)))
        cv2.line(img, (x, 0), (x, h - 1), grid_c, 1)
        cv2.line(img, (0, y), (w - 1, y), grid_c, 1)
        if 0 < g < GRID:
            cv2.putText(img, str(g), (x + 2, int(14 * scale + 6)), cv2.FONT_HERSHEY_SIMPLEX, scale * 0.6, (90, 90, 90), 1, cv2.LINE_AA)
            cv2.putText(img, str(g), (2, y - 3), cv2.FONT_HERSHEY_SIMPLEX, scale * 0.6, (90, 90, 90), 1, cv2.LINE_AA)

    def p(pt):
        return int(round(pt[0] * k)), int(round(pt[1] * k))

    for i, wl in enumerate(walls):
        a, b = p(wl["start"]), p(wl["end"])
        cv2.line(img, a, b, COLORS["wall"], lw)
    for typ, items in (("door", doors), ("window", windows)):
        for op in items:
            if op.get("position"):
                r = max(int(float(op.get("width", 20)) * k / 2), 6)
                cv2.circle(img, p(op["position"]), r, COLORS[typ], lw)
    # подписи — последним слоем, чтобы линии их не перекрывали
    placed = []
    for i, wl in enumerate(walls):
        a, b = p(wl["start"]), p(wl["end"])
        _put_label(img, f"W{i + 1}", (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, COLORS["wall"], scale, 2, placed)
    for typ, items in (("door", doors), ("window", windows)):
        for i, op in enumerate(items):
            if op.get("position"):
                x, y = p(op["position"])
                _put_label(img, f"{PREFIX[typ]}{i + 1}", x, y, COLORS[typ], scale, 2, placed)

    ok, buf = cv2.imencode(".png", img)
    if not ok:
        raise RuntimeError("PNG encode failed")
    return buf.tobytes()


def _center(typ, item):
    if typ == "wall":
        (ax, ay), (bx, by) = item["start"], item["end"]
        return [(ax + bx) / 2.0, (ay + by) / 2.0]
    return list(item["position"])


def pick_calibration(walls, doors, windows):
    """Два известных элемента для замера ошибки модели: длинная стена + далёкий от неё."""
    cands = []
    for typ, items in (("wall", walls), ("door", doors), ("window", windows)):
        for i, it in enumerate(items):
            if typ != "wall" and not it.get("position"):
                continue
            cands.append((f"{PREFIX[typ]}{i + 1}", _center(typ, it), typ, it))
    if len(cands) < 2:
        return [c[0] for c in cands]
    walls_c = [c for c in cands if c[2] == "wall"]
    first = max(walls_c or cands, key=lambda c: math.hypot(
        c[3]["end"][0] - c[3]["start"][0], c[3]["end"][1] - c[3]["start"][1]) if c[2] == "wall" else 0)
    second = max((c for c in cands if c[0] != first[0]),
                 key=lambda c: math.hypot(c[1][0] - first[1][0], c[1][1] - first[1][1]))
    return [first[0], second[0]]


def build_prompt(frame, walls, doors, windows, calib_ids):
    # Координаты калибровочных элементов в промпт НЕ пишем: иначе модель просто
    # пересчитает их из текста (первый живой прогон: ошибка 0.0 на всех планах —
    # калибровка ничего не мерила). Она должна найти их на картинке.
    hidden = "position not given, locate it by its label on the image"
    lines = []
    for i, wl in enumerate(walls):
        a, b = frame.to_grid(*wl["start"]), frame.to_grid(*wl["end"])
        mid = f"W{i + 1}"
        lines.append(f"{mid}: wall ({hidden})" if mid in calib_ids
                     else f"{mid}: wall ({a[0]},{a[1]})-({b[0]},{b[1]})")
    for typ, items in (("door", doors), ("window", windows)):
        for i, op in enumerate(items):
            if op.get("position"):
                c = frame.to_grid(*op["position"])
                mid = f"{PREFIX[typ]}{i + 1}"
                lines.append(f"{mid}: {typ} ({hidden})" if mid in calib_ids
                             else f"{mid}: {typ} at ({c[0]},{c[1]})")
    elements = "\n".join(lines)
    calib = ", ".join(calib_ids)
    return f"""You are verifying an automatic floor-plan detection.

The image is an apartment floor plan with the detected elements drawn on top:
- magenta lines labelled W# = detected walls
- green circles labelled D# = detected doors (door openings in walls)
- blue circles labelled O# = detected windows
A grey coordinate grid is drawn: x goes from 0 (left edge) to 1000 (right edge),
y goes from 0 (top edge) to 1000 (bottom edge), grid lines every 100.

Detected elements (grid coordinates):
{elements}

Tasks:
1. Check EVERY wall W# one by one and give each a verdict "keep" or "remove".
   A real wall is a thick band of the plan drawing: filled (dark/grey/hatched) or
   drawn as two parallel lines. Verdict "remove" if the magenta line lies on:
   a dimension line (thin line with ticks/arrows and numbers), the sheet border
   or frame, a table/legend/title block, furniture or fixtures (sofa, bed, kitchen
   counter, bathtub, wardrobe), text, or anything outside the apartment outline;
   or if it duplicates another wall. Every wrong removal is caught later by an
   independent check of the image, so do not hold back on doubtful walls.
2. For doors D# and windows O#, list only the wrong ones:
   - "remove": not an opening in a wall (furniture, text, duplicate of another one);
   - "retype": a real opening of the other type (door that is a window or vice
     versa), set "new_type" to "door" or "window".
3. List clearly MISSING walls, doors, windows that are drawn on the plan but not detected.
4. Calibration: find {calib} on the image and report the grid coordinates of the
   centre of each (wall: middle of its magenta line; door/window: centre of its circle).

Answer with ONLY a JSON object, no other text:
{{"calibration": [{{"id": "W1", "center": [x, y]}}],
 "verdicts": [{{"id": "W1", "verdict": "keep"}},
              {{"id": "W2", "verdict": "remove", "reason": "dimension line"}},
              ...one entry for every wall...,
              {{"id": "D2", "verdict": "retype", "new_type": "window", "reason": "..."}}],
 "missing": [{{"type": "wall", "from": [x, y], "to": [x, y], "reason": "..."}},
             {{"type": "door", "at": [x, y], "reason": "..."}}]}}
Use [] for empty lists. Coordinates are grid units 0..1000."""


# ───────────────────────── разбор и проверка ответа ─────────────────────────

def _items(reply, key):
    """Список из ответа модели: всё, что не список словарей, отбрасываем."""
    v = reply.get(key)
    return [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def _pt(v):
    """[x, y] из ответа модели или None (модель может прислать что угодно)."""
    if isinstance(v, (list, tuple)) and len(v) == 2:
        try:
            x, y = float(v[0]), float(v[1])
        except (TypeError, ValueError):
            return None
        if -50 <= x <= GRID + 50 and -50 <= y <= GRID + 50:
            return [x, y]
    return None


def measure_calibration(reply, frame, marks, walls, doors, windows, calib_ids):
    lists = {"wall": walls, "door": doors, "window": windows}
    errs = []
    for c in _items(reply, "calibration"):
        if not isinstance(c.get("id"), str) or c["id"] not in calib_ids or c["id"] not in marks:
            continue
        got = _pt(c.get("center"))
        if got is None:
            continue
        typ, idx = marks[c["id"]]
        true = frame.to_grid(*_center(typ, lists[typ][idx]))
        errs.append(math.hypot(got[0] - true[0], got[1] - true[1]))
    err = max(errs) if errs else None
    return {"ids": calib_ids, "answered": len(errs), "max_err_grid": None if err is None else round(err, 1),
            "trusted": err is not None and len(errs) == len(calib_ids) and err <= CALIB_MAX_ERR}


def _opening_twin(key, item, lists, removed):
    """
    Другой (не удалённый) проём на том же месте — значит, item дубль. YOLO
    дедуплицирует по сетке 30 px и пропускает пары (замерено: O1/O7, O2/O6,
    O3/O5 на одном плане). Картинка дубль не опровергает — проём там есть, —
    поэтому дубль подтверждаем геометрией, а не изображением.
    """
    for typ in ("door", "window"):
        for j, other in enumerate(lists[typ]):
            if (typ, j) == key or (typ, j) in removed or not other.get("position"):
                continue
            d = math.hypot(item["position"][0] - other["position"][0],
                           item["position"][1] - other["position"][1])
            if d <= max(0.5 * max(float(item.get("width", 20)), float(other.get("width", 20))), 10.0):
                return f"{PREFIX[typ]}{j + 1}"
    return None


def _wall_twin(key, item, walls, removed, cover=0.8):
    """Другая (не удалённая) стена, лежащая на той же линии и покрывающая ≥80% item."""
    ax, ay, bx, by = _wall_axis(item)
    length = math.hypot(bx - ax, by - ay)
    if length < 1:
        return None
    ux, uy = (bx - ax) / length, (by - ay) / length
    for j, other in enumerate(walls):
        if ("wall", j) == key or ("wall", j) in removed:
            continue
        cx, cy, dx, dy = _wall_axis(other)
        tol = max(float(item.get("thickness", 10)), float(other.get("thickness", 10)))
        # оба конца other близко к линии item → параллельны и на одной оси
        if max(abs((cx - ax) * uy - (cy - ay) * ux), abs((dx - ax) * uy - (dy - ay) * ux)) > tol:
            continue
        t1, t2 = sorted(((cx - ax) * ux + (cy - ay) * uy, (dx - ax) * ux + (dy - ay) * uy))
        if (min(t2, length) - max(t1, 0.0)) / length >= cover:
            return f"W{j + 1}"
    return None


def walls_checkable(gray, walls):
    """
    Можно ли на этом чертеже проверять стены по изображению. Если большинство
    стен YOLO не похожи на стену ни заливкой, ни контуром (сдвиг, редкий стиль) — CV
    «не подтвердит» любую стену, и удаление применялось бы вслепую.
    """
    if not walls:
        return False, 0.0
    dark = [segment_wall_fraction(gray, w["start"], w["end"], float(w.get("thickness", 10))) >= WALL_PRESENT_FRAC
            for w in walls]
    share = float(np.mean(dark))
    return share >= 0.5, share


def verify_verdicts(reply, gray, marks, walls, doors, windows):
    """Вердикты модели → решения по каждому с CV-доказательством. Ничего не меняет."""
    lists = {"wall": walls, "door": doors, "window": windows}
    decisions, seen, removed = [], set(), set()
    checkable = None  # считаем лениво: только если модель тронула стены
    for v in _items(reply, "verdicts"):
        mid, verdict = v.get("id"), v.get("verdict")
        if not isinstance(mid, str) or mid not in marks or mid in seen or verdict not in ("remove", "retype"):
            continue
        seen.add(mid)
        typ, idx = marks[mid]
        item = lists[typ][idx]
        new_type = v.get("new_type")
        if verdict == "retype" and new_type == "wall" and typ != "wall":
            verdict = "remove"  # «это не проём, а стена» = убрать ложный проём
        d = {"id": mid, "element_id": item.get("id"), "type": typ, "verdict": verdict,
             "reason": str(v.get("reason") or "")[:200]}
        if verdict == "retype":
            d["new_type"] = new_type

        if typ == "wall":
            frac = segment_wall_fraction(gray, item["start"], item["end"], float(item.get("thickness", 10)))
            if checkable is None:
                checkable = walls_checkable(gray, walls)
            d["cv"] = {"wall_frac": round(frac, 2), "style_wall_share": round(checkable[1], 2)}
            twin = _wall_twin((typ, idx), item, walls, removed) if verdict == "remove" else None
            if verdict == "retype":
                d["status"], d["why"] = "suggested", "смена типа стены — только предложение (режим A)"
            elif verdict == "remove" and math.dist(item["start"], item["end"]) < 1:
                d["status"], d["why"] = "applied", "стена нулевой длины"
            elif twin:
                d["status"], d["why"] = "applied", f"дубль: на той же линии {twin}"
            elif not checkable[0]:
                d["status"], d["why"] = "suggested", "стиль чертежа не даёт проверить стены по изображению"
            elif frac >= WALL_PRESENT_FRAC:
                d["status"], d["why"] = "rejected_cv", "изображение подтверждает стену (заливка или двойной контур)"
            else:
                H, W = gray.shape
                line_px = segment_line_px(gray, item["start"], item["end"],
                                          int(max(float(item.get("thickness", 10)), 6)))
                thick_line = max(3, round(0.004 * min(H, W)))  # толще аннотаций
                d["cv"]["line_px"] = line_px
                if frac < WALL_ABSENT_FRAC and line_px < thick_line:
                    d["status"], d["why"] = "applied", "изображение не подтверждает стену"
                elif line_px >= thick_line:
                    d["status"], d["why"] = "suggested", f"под линией толстая линия ({line_px:.0f} px) — может быть перегородка"
                else:
                    d["status"], d["why"] = "suggested", "изображение не даёт уверенности"
        else:
            on_wall, light = opening_evidence(gray, item, walls)
            d["cv"] = {"on_wall": on_wall, "light_frac": round(light, 2)}
            present = on_wall and light >= OPENING_LIGHT_FRAC
            if verdict == "remove":
                twin = _opening_twin((typ, idx), item, lists, removed) if present else None
                if twin:
                    d["status"], d["why"] = "applied", f"дубль: на том же месте {twin}"
                elif present:
                    d["status"], d["why"] = "rejected_cv", "на изображении в стене есть разрыв/остекление"
                else:
                    d["status"], d["why"] = "applied", ("не лежит ни на одной стене" if not on_wall
                                                        else "на изображении здесь сплошная стена")
            elif new_type in ("door", "window") and new_type != typ:
                # тип проёма по картинке не различить надёжно — верим семантике модели,
                # но только если проём на изображении вообще есть
                if present:
                    d["status"], d["why"] = "applied", "проём подтверждён изображением, тип — по модели"
                else:
                    d["status"], d["why"] = "rejected_cv", "проёма на изображении нет"
            else:
                d["status"], d["why"] = "rejected_invalid", f"неверный new_type: {new_type!r}"
        if d["status"] == "applied":
            removed.add((typ, idx))  # у пары дублей должен остаться хотя бы один
        decisions.append(d)
    return decisions


def collect_suggestions(reply, gray, frame, calibration):
    """Пропуски от модели → предложения (режим A не применяет). Для стен — CV-опора."""
    out = []
    for m in _items(reply, "missing"):
        if m.get("type") not in ("wall", "door", "window"):
            continue
        s = {"type": m["type"], "reason": str(m.get("reason") or "")[:200]}
        if m["type"] == "wall":
            a, b = _pt(m.get("from")), _pt(m.get("to"))
            if a is None or b is None:
                continue
            pa, pb = frame.to_px(*a), frame.to_px(*b)
            s.update({"start": [round(c, 1) for c in pa], "end": [round(c, 1) for c in pb],
                      "cv": {"wall_frac": round(segment_wall_fraction(gray, pa, pb, 10.0), 2)}})
        else:
            at = _pt(m.get("at"))
            if at is None:
                continue
            s["position"] = [round(c, 1) for c in frame.to_px(*at)]
        s["status"] = "suggested" if calibration["trusted"] else "untrusted_calibration"
        out.append(s)
    return out


def apply_decisions(decisions, marks, walls, doors, windows):
    """Применить вердикты со status=applied. Возвращает новые списки (входные не трогаем)."""
    lists = {"wall": walls, "door": doors, "window": windows}
    drop = {"wall": set(), "door": set(), "window": set()}
    moved = {"door": [], "window": []}
    for d in decisions:
        if d["status"] != "applied":
            continue
        typ, idx = marks[d["id"]]
        d["original"] = copy.deepcopy(lists[typ][idx])
        drop[typ].add(idx)
        if d["verdict"] == "retype":
            moved[d["new_type"]].append((d, copy.deepcopy(lists[typ][idx])))
    new = {t: [it for i, it in enumerate(lists[t]) if i not in drop[t]] for t in lists}
    for t, items in moved.items():
        for d, it in items:
            it["id"] = f"{'door' if t == 'door' else 'win'}_ai_{len(new[t]) + 1}"
            it["ai_retyped"] = True
            d["new_id"] = it["id"]  # чтобы на Confirm смену типа можно было откатить
            new[t].append(it)
    return new["wall"], new["door"], new["window"]


# ───────────────────────── точка входа ─────────────────────────

class AIReviewer:
    def __init__(self, client, cache_dir=None):
        self.client = client
        self.cache_dir = cache_dir

    def _cache_key(self, image_png, walls, doors, windows):
        h = hashlib.md5()
        h.update(image_png)
        h.update(json.dumps([walls, doors, windows], sort_keys=True, default=str).encode())
        h.update(f"{self.client.model}|v{PROMPT_VERSION}".encode())
        return h.hexdigest()

    def _cache_get(self, key):
        if not self.cache_dir:
            return None
        path = os.path.join(self.cache_dir, key + ".json")
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def _cache_put(self, key, entry):
        if not self.cache_dir:
            return
        try:
            os.makedirs(self.cache_dir, exist_ok=True)
            tmp = os.path.join(self.cache_dir, key + ".tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(entry, f, ensure_ascii=False)
            os.replace(tmp, os.path.join(self.cache_dir, key + ".json"))
        except OSError as e:
            logger.warning(f"ai_review cache write failed: {e}")

    def review(self, img_bgr, walls, doors, windows):
        """
        → (walls, doors, windows, audit). При любой недоступности ИИ возвращает
        вход без изменений и audit со status="skipped"/"error".
        """
        audit = {"model": self.client.model, "prompt_version": PROMPT_VERSION,
                 "space": "original_px", "status": "skipped"}
        if img_bgr is None or not (walls or doors or windows):
            audit["reason"] = "нет изображения или детекций"
            return walls, doors, windows, audit
        if not self.client.is_configured():
            audit["reason"] = "AI не настроен"
            return walls, doors, windows, audit

        t0 = time.time()
        H, W = img_bgr.shape[:2]
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        frame = Frame(W, H)
        marks = build_marks(walls, doors, windows)
        calib_ids = pick_calibration(walls, doors, windows)
        image_png = render_marks(img_bgr, walls, doors, windows)
        key = self._cache_key(image_png, walls, doors, windows)

        cached = self._cache_get(key)
        if cached is not None:
            reply, meta = cached["reply"], cached.get("meta") or {}
            audit["cached"] = True
        else:
            prompt = build_prompt(frame, walls, doors, windows, calib_ids)
            try:
                reply, meta = self.client.ask_json(prompt, image_png)
            except VLMUnavailable as e:
                audit["reason"] = str(e)
                logger.warning(f"AI review skipped: {e}")
                return walls, doors, windows, audit
            self._cache_put(key, {"reply": reply, "meta": meta})
            audit["cached"] = False

        try:
            calibration = measure_calibration(reply, frame, marks, walls, doors, windows, calib_ids)
            decisions = verify_verdicts(reply, gray, marks, walls, doors, windows)
            suggestions = collect_suggestions(reply, gray, frame, calibration)
            new_walls, new_doors, new_windows = apply_decisions(decisions, marks, walls, doors, windows)
        except Exception as e:  # кривой ответ модели не должен ронять парсинг
            logger.exception("AI review: failed to process reply")
            audit.update(status="error", reason=f"разбор ответа: {type(e).__name__}: {e}")
            return walls, doors, windows, audit

        audit.update(status="ok", cache_key=key, meta=meta, calibration=calibration,
                     decisions=decisions, suggestions=suggestions,
                     image_size=[W, H], elapsed_s=round(time.time() - t0, 1),
                     summary={s: sum(1 for d in decisions if d["status"] == s)
                              for s in ("applied", "rejected_cv", "rejected_invalid", "suggested")},
                     # сколько стен модель реально разобрала (промпт требует все):
                     # мало → она отписалась, а не проверила
                     walls_checked=len({v["id"] for v in _items(reply, "verdicts")
                                        if isinstance(v.get("id"), str) and v["id"] in marks
                                        and marks[v["id"]][0] == "wall"}))
        logger.info(f"AI review: {audit['summary']}, missing={len(suggestions)}, "
                    f"calib={calibration['max_err_grid']} trusted={calibration['trusted']}")
        return new_walls, new_doors, new_windows, audit


_reviewer = None


def get_ai_reviewer():
    """Судья из настроек, один на процесс (кеш — в storage/ai_review_cache)."""
    global _reviewer
    if _reviewer is None:
        from app.core.config import settings
        from app.parsing.vlm_client import get_client
        _reviewer = AIReviewer(get_client(), os.path.join(settings.STORAGE_PATH, "ai_review_cache"))
    return _reviewer


def transform_audit(audit, tx, sc):
    """Геометрию аудита — в то же пространство, что итоговые данные (после _normalize)."""
    if audit.get("status") != "ok":
        return audit

    def fix(item):
        if not isinstance(item, dict):
            return
        for k in ("start", "end", "position"):
            if item.get(k):
                item[k] = list(tx(*item[k]))
        # как в _normalize: ширина проёма масштабируется, толщина стены — нет
        if item.get("width") is not None and "position" in item:
            item["width"] = max(int(item["width"] * sc), 10)

    for d in audit.get("decisions") or []:
        fix(d.get("original"))
    for s in audit.get("suggestions") or []:
        fix(s)
    audit["space"] = "normalized_px"
    return audit
