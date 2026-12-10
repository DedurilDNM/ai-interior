"""
Сборка геометрии плана из стен по изображению (image_walls) и детекций YOLO.

Проём — это РАЗРЫВ стены на чертеже. Его положение и ширину берём с картинки
(между торцами двух стен), а от YOLO — только тип (дверь/окно). Раньше ширина
шла из бокса YOLO (в него попадает дуга двери, +100%), а положение — из центра
бокса; потом это лечилось тремя «стандартными» ширинами и доводкой по картинке.

Шаги:
1. Разрыв между двумя соосными стенами → кандидат в проём. Тип: детекция YOLO в
   разрыве; если её нет — по символу на картинке (линии остекления вдоль стены
   → окно; пусто и ширина как у двери → дверной проём; иначе это не проём).
2. Детекция YOLO у торца стены перед поперечной стеной (дверь в углу) → проём
   от торца до грани этой стены.
3. Остальные детекции YOLO → проём в сплошной стене (контурные чертежи, где
   канал стены не прерывается на окне): позиция по проекции, ширина из бокса.
4. Стены сшиваются через проёмы в одну (в ней потом режется отверстие), концы
   сводятся в узлы — точки пересечения осевых.

Все координаты — пиксели ОРИГИНАЛА.
"""

import logging
import math

import cv2
import numpy as np

logger = logging.getLogger(__name__)

COLLINEAR_ANGLE = math.radians(3.0)
SOLID = "solid"               # ответ classify: разрыв — не проём, стена здесь сплошная
DOOR_GAP_THIN = (3.5, 16.0)   # дверной проём без детекции: ширина в толщинах тонкой стены
MAX_GAP_FRAC = 0.45           # разрыв длиннее этой доли габарита плана проёмом не считаем


# ───────────────────────── мелкая геометрия ─────────────────────────

def _vec(w):
    (ax, ay), (bx, by) = w["start"], w["end"]
    L = math.hypot(bx - ax, by - ay)
    return ((bx - ax) / L, (by - ay) / L, L) if L > 0 else (1.0, 0.0, 0.0)


def _along(w, p):
    """Координата точки p вдоль оси стены (0 в start) и смещение поперёк."""
    ux, uy, _ = _vec(w)
    dx, dy = p[0] - w["start"][0], p[1] - w["start"][1]
    return dx * ux + dy * uy, -dx * uy + dy * ux


def _point(w, t):
    ux, uy, _ = _vec(w)
    return [w["start"][0] + ux * t, w["start"][1] + uy * t]


def _is_axis(w):
    return w["start"][0] == w["end"][0] or w["start"][1] == w["end"][1]


def _box_center(b):
    return [(b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0]


# ───────────────────────── символ в разрыве ─────────────────────────

def _gap_symbol(gray, a_pt, b_pt, thickness, floor):
    """
    Что нарисовано в разрыве между торцами a_pt и b_pt: доля длины разрыва,
    покрытая линиями ВДОЛЬ стены (остекление окна). Дверной проём пуст или
    содержит створку поперёк — таких линий там нет.
    """
    h, w = gray.shape
    L = math.hypot(b_pt[0] - a_pt[0], b_pt[1] - a_pt[1])
    if L < 4:
        return 0.0
    ux, uy = (b_pt[0] - a_pt[0]) / L, (b_pt[1] - a_pt[1]) / L
    nx, ny = -uy, ux
    half = max(thickness / 2.0, 2.0)
    n_al = max(int(L), 4)
    best = 0.0
    thr = floor - 35
    for off in np.arange(-half, half + 0.5, 1.0):
        xs = np.round(a_pt[0] + ux * np.linspace(1, L - 1, n_al) + nx * off).astype(int)
        ys = np.round(a_pt[1] + uy * np.linspace(1, L - 1, n_al) + ny * off).astype(int)
        ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
        if ok.sum() < 0.8 * n_al:
            continue
        best = max(best, float(np.mean(gray[ys[ok], xs[ok]] < thr)))
    return best


# ───────────────────────── проёмы из разрывов ─────────────────────────

def _collinear_gaps(walls, extent):
    """Пары (i, j, gap): торец стены i смотрит на торец соосной стены j через разрыв."""
    out = []
    for i, a in enumerate(walls):
        ux, uy, La = _vec(a)
        if La == 0:
            continue
        best = None
        for j, b in enumerate(walls):
            if i == j:
                continue
            vx, vy, Lb = _vec(b)
            if Lb == 0 or abs(ux * vy - uy * vx) > math.sin(COLLINEAR_ANGLE):
                continue
            if max(a["thickness"], b["thickness"]) > 1.7 * min(a["thickness"], b["thickness"]):
                continue
            s0, d0 = _along(a, b["start"])
            s1, d1 = _along(a, b["end"])
            if max(abs(d0), abs(d1)) > max(0.45 * min(a["thickness"], b["thickness"]), 2.5):
                continue
            near = min(s0, s1)
            gap = near - La
            if gap <= 0.5 or gap > MAX_GAP_FRAC * extent:
                continue
            if best is None or gap < best[2]:
                best = (i, j, gap)
        if best:
            out.append(best)
    # разрыв не должен пересекаться телом третьей стены (иначе это не разрыв, а узел)
    clean = []
    for i, j, gap in out:
        a = walls[i]
        ux, uy, La = _vec(a)
        blocked = False
        for k, c in enumerate(walls):
            if k in (i, j):
                continue
            for f in (0.25, 0.5, 0.75):
                p = _point(a, La + gap * f)
                s, d = _along(c, p)
                if -1 <= s <= _vec(c)[2] + 1 and abs(d) <= c["thickness"] / 2.0:
                    blocked = True
        if not blocked:
            clean.append((i, j, gap))
    return clean


def _dets_in_gap(dets, used, pa, pb, thickness):
    """Индексы свободных детекций YOLO, центр которых лежит в разрыве pa→pb."""
    gap = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    seg = {"start": pa, "end": pb}
    out = []
    for k, d in enumerate(dets):
        if k in used:
            continue
        al, pe = _along(seg, _box_center(d["box"]))
        reach = max(d["box"][2] - d["box"][0], d["box"][3] - d["box"][1]) / 2.0
        # бокс двери захватывает дугу створки и потому смещён от оси стены примерно
        # на полразмера; окно сидит на оси
        lim = 1.25 * reach if d["type"] == "door" else max(thickness, 0.65 * reach)
        if -0.15 * gap - 2 <= al <= 1.15 * gap + 2 and abs(pe) <= max(lim, thickness):
            out.append(k)
    return out


class _Footprint:
    """
    Силуэт квартиры: стены, закрытые по проёмам, плюс всё, что внутри. Нужен,
    чтобы отличать наружную стену от внутренней. Лучом это не сделать: луч из
    середины квартиры уходит наружу через окно напротив (замерено — межкомнатные
    двери объявлялись «окнами в наружной стене»).
    """

    def __init__(self, walls, extent):
        xs = [c for w in walls for c in (w["start"][0], w["end"][0])]
        ys = [c for w in walls for c in (w["start"][1], w["end"][1])]
        self.k = min(1.0, 500.0 / max(extent, 1.0))
        k = int(MAX_GAP_FRAC * extent * self.k * 0.6) | 1
        # поле шире ядра закрытия: иначе раздутый силуэт упирается в край холста
        # и заливка «снаружи» затапливает саму квартиру (замерено — все разрывы
        # объявлялись наружными)
        self.pad = k + 5
        self.x0, self.y0 = min(xs), min(ys)
        wpx = int((max(xs) - self.x0) * self.k) + 2 * self.pad + 1
        hpx = int((max(ys) - self.y0) * self.k) + 2 * self.pad + 1
        m = np.zeros((hpx, wpx), np.uint8)
        for w in walls:
            ux, uy, L = _vec(w)
            if L == 0:
                continue
            h = w["thickness"] / 2.0
            pts = [(w["start"][0] - uy * h, w["start"][1] + ux * h), (w["end"][0] - uy * h, w["end"][1] + ux * h),
                   (w["end"][0] + uy * h, w["end"][1] - ux * h), (w["start"][0] + uy * h, w["start"][1] - ux * h)]
            cv2.fillPoly(m, [np.array([self._px(p) for p in pts], np.int32)], 255)
        closed = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k)))
        flood = closed.copy()
        cv2.floodFill(flood, None, (0, 0), 128)
        self.inside = flood != 128

    def _px(self, p):
        return (int(round((p[0] - self.x0) * self.k)) + self.pad, int(round((p[1] - self.y0) * self.k)) + self.pad)

    def contains(self, p):
        x, y = self._px(p)
        h, w = self.inside.shape
        return 0 <= x < w and 0 <= y < h and bool(self.inside[y, x])


def _gap_coverage(dets, idxs, pa, pb):
    """Какую долю разрыва pa→pb закрывают боксы детекций (объединение их проекций на ось)."""
    gap = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    if gap <= 0:
        return 0.0
    ux, uy = (pb[0] - pa[0]) / gap, (pb[1] - pa[1]) / gap
    spans = []
    for k in idxs:
        b = dets[k]["box"]
        ts = [(x - pa[0]) * ux + (y - pa[1]) * uy for x in (b[0], b[2]) for y in (b[1], b[3])]
        lo, hi = max(0.0, min(ts)), min(gap, max(ts))
        if hi > lo:
            spans.append((lo, hi))
    spans.sort()
    covered, end = 0.0, 0.0
    for lo, hi in spans:
        lo = max(lo, end)
        if hi > lo:
            covered += hi - lo
            end = hi
    return covered / gap


def _is_exterior(footprint, mid, nx, ny, thickness, extent):
    """Разрыв в наружной стене: точка за одной из граней стены лежит вне силуэта квартиры."""
    off = thickness / 2.0 + 0.03 * extent
    return (not footprint.contains((mid[0] + nx * off, mid[1] + ny * off))
            or not footprint.contains((mid[0] - nx * off, mid[1] - ny * off)))


def _split_gap(dets, idxs, pa, pb, thin):
    """
    Разрыв с дверью И окном (балконный блок): дверь занимает свой участок по
    проекции бокса, остаток — окно. Возвращает [(type, a, b)].
    """
    gap = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
    ux, uy = (pb[0] - pa[0]) / gap, (pb[1] - pa[1]) / gap
    seg = {"start": pa, "end": pb}
    doors = [dets[k] for k in idxs if dets[k]["type"] == "door"]
    d = max(doors, key=lambda q: q["conf"])
    c = _along(seg, _box_center(d["box"]))[0]
    w = abs((d["box"][2] - d["box"][0]) * ux) + abs((d["box"][3] - d["box"][1]) * uy)
    lo, hi = max(0.0, c - w / 2.0), min(gap, c + w / 2.0)
    if lo <= 0.25 * w:
        lo = 0.0                                           # дверь вплотную к торцу стены
    if gap - hi <= 0.25 * w:
        hi = gap

    def pt(t):
        return [pa[0] + ux * t, pa[1] + uy * t]

    parts = [("door", pt(lo), pt(hi))]
    for a, b in ((0.0, lo), (hi, gap)):
        if b - a >= max(2.5 * thin, 0.25 * w):
            parts.append(("window", pt(a), pt(b)))
    return parts


def _end_in_other(walls, wi, e, half):
    """Торец толстой стены, упёртый в тонкую, выступает за её ось на полтолщины —
    по обычной проверке он «свободный». Тут допуск — с учётом своей толщины."""
    for oi, o in enumerate(walls):
        if oi == wi:
            continue
        s, dd = _along(o, e)
        if -half <= s <= _vec(o)[2] + half and abs(dd) <= o["thickness"] / 2.0 + half + 2.0:
            return True
    return False


def _parallel_nearby(walls, skip, a, b, t):
    """Есть ли стена вдоль отрезка a→b (в пределах толщины) — тогда проём не нужен."""
    seg = {"start": a, "end": b}
    ux, uy, L = _vec(seg)
    if L == 0:
        return False
    for oi, o in enumerate(walls):
        if oi in skip:
            continue
        vx, vy, Lo = _vec(o)
        if Lo == 0 or abs(ux * vy - uy * vx) > 0.2:
            continue
        hits = 0
        for f in (0.25, 0.5, 0.75):
            s, dd = _along(o, _point(seg, L * f))
            if 0 <= s <= Lo and abs(dd) <= o["thickness"] / 2.0 + t:
                hits += 1
        if hits >= 2:
            return True
    return False


def _jog_doors(merged, dets, used, openings, touches, max_reach, thin):
    """
    Дверь «в уступе»: свободный торец стены, а проём идёт ПОПЕРЁК неё — до
    параллельной стены, сдвинутой на ширину двери (вход в комнату из коридора
    между концом перегородки и соседней стеной). Стены вдоль проёма на чертеже
    нет вовсе, поэтому ни разрыв между соосными стенами, ни угол её не находят:
    комната сливалась с коридором (замерено на 22896745). Условия как у двери в
    узле: свободная детекция двери, проём идёт по краю её бокса и совпадает с
    ним по длине. Добавляет стену-перемычку с дверью во всю её длину.
    """
    if not dets:
        return
    for wi in range(len(merged)):
        w = merged[wi]
        ux, uy, L = _vec(w)
        if L == 0 or not _is_axis(w):
            continue
        for end, inward in (("start", 1.0), ("end", -1.0)):
            e = list(w[end])
            if touches(wi, e) or _end_in_other(merged, wi, e, w["thickness"] / 2.0):
                continue                                   # торец в узле — не свободный
            for sign in (1.0, -1.0):
                nx, ny = -uy * sign, ux * sign
                t_w = w["thickness"]
                c0 = [e[0] + ux * inward * t_w / 2.0, e[1] + uy * inward * t_w / 2.0]
                p0 = [c0[0] + nx * t_w / 2.0, c0[1] + ny * t_w / 2.0]
                hit = other = None
                for step in np.arange(1.0, max_reach, 1.0):
                    p = [p0[0] + nx * step, p0[1] + ny * step]
                    for oi, o in enumerate(merged):
                        if oi == wi:
                            continue
                        s, dd = _along(o, p)
                        if 0 <= s <= _vec(o)[2] and abs(dd) <= o["thickness"] / 2.0:
                            hit, other = float(step), o
                            break
                    if hit:
                        break
                if not hit or hit < DOOR_GAP_THIN[0] * thin:
                    continue
                vx, vy, _ = _vec(other)
                if abs(ux * vy - uy * vx) > 0.2:
                    continue                               # упёрлись не в параллельную стену
                far = [p0[0] + nx * hit, p0[1] + ny * hit]
                idxs = [k for k in _dets_in_gap(dets, used, p0, far, t_w) if dets[k]["type"] == "door"]
                if not idxs or _gap_coverage(dets, idxs, p0, far) < 0.5:
                    continue
                seg = {"start": p0, "end": far}
                ok = False
                for k in idxs:
                    b = dets[k]["box"]
                    size = max(b[2] - b[0], b[3] - b[1])
                    pe = abs(_along(seg, _box_center(b))[1])
                    if 0.25 * size <= pe <= 0.8 * size and 0.6 * size <= hit <= 1.35 * size:
                        ok = True
                if not ok:
                    continue
                t = min(t_w, other["thickness"])
                if _parallel_nearby(merged, (wi, merged.index(other)), p0, far, t):
                    continue                               # вдоль проёма уже идёт стена — это не уступ
                used.update(idxs)
                c1 = [far[0] + nx * other["thickness"] / 2.0, far[1] + ny * other["thickness"] / 2.0]
                merged.append({"start": c0, "end": c1, "thickness": t, "slanted": False, "in_prior": 1.0,
                               "axis": "h" if abs(nx) >= abs(ny) else "v", "source": "jog"})
                openings.append({"type": "door", "a": p0, "b": far, "thickness": t, "source": "jog+yolo"})
                break


def build_openings(walls, yolo_doors, yolo_windows, gray, info):
    """
    → (walls, doors, windows). Стены сшиты через проёмы; у проёмов position —
    центр разрыва на оси стены, width — ширина разрыва, snapped=True.
    """
    if not walls:
        return walls, [], []
    xs = [c for w in walls for c in (w["start"][0], w["end"][0])]
    ys = [c for w in walls for c in (w["start"][1], w["end"][1])]
    extent = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    thin = info["thin"] / info["scale"]
    floor = info["floor"]

    footprint = _Footprint(walls, extent)
    dets = ([dict(d, type="door") for d in yolo_doors] + [dict(d, type="window") for d in yolo_windows])
    used = set()
    openings = []          # {type, a, b (точки торцов), thickness, source}
    parent = list(range(len(walls)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def classify(pa, pb, t, need_det):
        """Разрыв pa→pb → [(type, a, b, source)]; пусто — это не проём."""
        gap = math.hypot(pb[0] - pa[0], pb[1] - pa[1])
        idxs = _dets_in_gap(dets, used, pa, pb, t)
        # Детекция должна ЗАКРЫВАТЬ разрыв, а не просто попадать в него: два
        # несвязанных куска стены на одной линии с дверью где-то между ними
        # давали «дверь» во всю длину разрыва (замерено: 194 px при боксе 71 px).
        if idxs and _gap_coverage(dets, idxs, pa, pb) < 0.5:
            idxs = []
        if idxs:
            used.update(idxs)                              # всё в одном разрыве — одна дверь/окно
            types = {dets[k]["type"] for k in idxs}
            if types == {"door", "window"} and gap >= 5.0 * thin:
                return [(typ, a, b, "gap+yolo") for typ, a, b in _split_gap(dets, idxs, pa, pb, thin)]
            return [(types.pop() if len(types) == 1 else "door", pa, pb, "gap+yolo")]
        if need_det:
            return []
        if _gap_symbol(gray, pa, pb, t, floor) >= 0.7:
            # Через разрыв идут линии вдоль стены. На залитом плане это остекление —
            # окно. На контурном/штрихованном это сам контур стены: маска там просто
            # порвалась, стена сплошная (замерено: 13-19 ложных «окон» на 0a9e291c).
            return [("window", pa, pb, "gap+symbol")] if info.get("filled") else SOLID
        if gap < DOOR_GAP_THIN[0] * thin:
            return []
        ux, uy = (pb[0] - pa[0]) / gap, (pb[1] - pa[1]) / gap
        mid = [(pa[0] + pb[0]) / 2.0, (pa[1] + pb[1]) / 2.0]
        if _is_exterior(footprint, mid, -uy, ux, t, extent):
            return [("window", pa, pb, "gap+exterior")]    # в наружной стене без детекции — окно
        if gap <= DOOR_GAP_THIN[1] * thin:
            return [("door", pa, pb, "gap")]
        return []

    seen = set()
    for i, j, gap in _collinear_gaps(walls, extent):
        key = (min(i, j), max(i, j))
        if key in seen:
            continue
        seen.add(key)
        a = walls[i]
        ux, uy, La = _vec(a)
        pa, pb = _point(a, La), _point(a, La + gap)
        t = (a["thickness"] + walls[j]["thickness"]) / 2.0
        parts = classify(pa, pb, t, False)
        if parts is SOLID or (not parts and gap <= 1.5 * thin):   # стена сплошная: сшиваем без проёма
            parent[find(i)] = find(j)
            continue
        if not parts:
            continue
        for typ, qa, qb, source in parts:
            openings.append({"type": typ, "a": qa, "b": qb, "thickness": t, "source": source})
        parent[find(i)] = find(j)

    # сшить стены через проёмы (и шумовые щели) в одну
    groups = {}
    for i in range(len(walls)):
        groups.setdefault(find(i), []).append(i)
    merged = []
    for idxs in groups.values():
        if len(idxs) == 1:
            merged.append(dict(walls[idxs[0]]))
            continue
        base = walls[max(idxs, key=lambda q: _vec(walls[q])[2])]
        ts = [_along(base, walls[q][e])[0] for q in idxs for e in ("start", "end")]
        lens = [_vec(walls[q])[2] for q in idxs]
        w = dict(base)
        w["start"], w["end"] = _point(base, min(ts)), _point(base, max(ts))
        w["thickness"] = float(np.average([walls[q]["thickness"] for q in idxs], weights=lens))
        w["in_prior"] = float(np.average([walls[q].get("in_prior", 1.0) for q in idxs], weights=lens))
        merged.append(w)

    # (2) дверь/окно в углу: СВОБОДНЫЙ торец стены, дальше по оси — другая стена,
    # а в разрыве между ними есть детекция YOLO. Торец, уже упёртый в стену
    # (узел), свободным не считается — иначе стена «продлевалась» через коридор.
    def touches(wi, e):
        for oi, o in enumerate(merged):
            if oi == wi:
                continue
            s, dd = _along(o, e)
            if -2 <= s <= _vec(o)[2] + 2 and abs(dd) <= o["thickness"] / 2.0 + 2.5:
                return True
        return False

    max_reach = max((max(d["box"][2] - d["box"][0], d["box"][3] - d["box"][1]) for d in dets), default=0.0) * 2.6
    # Дверь «в уступе» — до угловых: иначе её детекцию забирает угловой проход и
    # тянет торец соседней стены через всю комнату (22896745).
    _jog_doors(merged, dets, used, openings, touches, max_reach, thin)
    # Два прохода: сначала свободные торцы, потом торцы в узлах. Дверь бывает и
    # между УГЛОМ (узлом двух стен) и стеной напротив — у такого торца продолжения
    # нет, но и свободным он не выглядит. Для узлов условия строже: проём должен
    # идти по КРАЮ бокса двери (дуга створки по одну сторону), а не сквозь него,
    # и совпадать с ним по длине — иначе стена «продлевалась» через коридор.
    for strict in (False, True):
      for wi, w in enumerate(merged):
        ux, uy, L = _vec(w)
        if L == 0:
            continue
        for end, sign in (("end", 1.0), ("start", -1.0)):
            e = list(w[end])
            if touches(wi, e) != strict:
                continue
            hit = None
            for step in np.arange(1.0, max_reach, 1.0):
                p = [e[0] + ux * step * sign, e[1] + uy * step * sign]
                for oi, o in enumerate(merged):
                    if oi == wi:
                        continue
                    s, dd = _along(o, p)
                    if -o["thickness"] / 2 <= s <= _vec(o)[2] + o["thickness"] / 2 and abs(dd) <= o["thickness"] / 2.0:
                        hit = float(step)
                        break
                if hit:
                    break
            if not hit or hit < DOOR_GAP_THIN[0] * thin:
                continue
            far = [e[0] + ux * hit * sign, e[1] + uy * hit * sign]
            idxs = _dets_in_gap(dets, used, e, far, w["thickness"])
            span = sum(abs((dets[k]["box"][2] - dets[k]["box"][0]) * ux) + abs((dets[k]["box"][3] - dets[k]["box"][1]) * uy)
                       for k in idxs)
            if not idxs and not strict:
                # Детекции нет, но между торцом и стеной напротив НАРИСОВАНА полоса
                # остекления во всю длину, и это наружная стена — окно: на планах
                # застройщиков его рисуют светлой полосой в продолжение стены
                # (замерено на 42f73182 — без этого комната не замыкалась).
                mid = [(e[0] + far[0]) / 2.0, (e[1] + far[1]) / 2.0]
                if (hit <= MAX_GAP_FRAC * extent and _gap_symbol(gray, e, far, w["thickness"], floor) >= 0.7
                        and _is_exterior(footprint, mid, -uy, ux, w["thickness"], extent)):
                    openings.append({"type": "window", "a": e, "b": far, "thickness": w["thickness"],
                                     "source": "corner+symbol"})
                    w[end] = far
                continue
            if not idxs or hit > 1.35 * span:
                continue                                   # детекции не закрывают разрыв — стена просто кончается
            if strict:
                seg = {"start": e, "end": far}
                ok = False
                for k in idxs:
                    b = dets[k]["box"]
                    size = max(b[2] - b[0], b[3] - b[1])
                    pe = abs(_along(seg, _box_center(b))[1])
                    if dets[k]["type"] == "door" and 0.25 * size <= pe <= 0.8 * size and hit >= 0.6 * size:
                        ok = True
                if not ok:
                    continue
            for typ, qa, qb, source in classify(e, far, w["thickness"], True):
                openings.append({"type": typ, "a": qa, "b": qb, "thickness": w["thickness"], "source": "corner+yolo"})
            w[end] = far                                   # стена дотянута до поперечной

    doors, windows = [], []
    for o in openings:
        pos = [(o["a"][0] + o["b"][0]) / 2.0, (o["a"][1] + o["b"][1]) / 2.0]
        width = math.hypot(o["b"][0] - o["a"][0], o["b"][1] - o["a"][1])
        rec = {"position": [round(float(pos[0]), 2), round(float(pos[1]), 2)], "width": round(float(width), 2),
               "snapped": True, "source": o["source"],
               "is_horizontal": bool(abs(o["b"][0] - o["a"][0]) >= abs(o["b"][1] - o["a"][1]))}
        (doors if o["type"] == "door" else windows).append(rec)

    # (3) остальные детекции — проём в сплошной стене: дедуп по месту, позиция —
    # проекция на ближайшую стену, ширина из бокса (уточняется позже по картинке)
    solid = sorted(({"type": d["type"], "center": _box_center(d["box"]), "conf": d["conf"],
                     "size": float(max(d["box"][2] - d["box"][0], d["box"][3] - d["box"][1]))}
                    for k, d in enumerate(dets) if k not in used), key=lambda o: -o["conf"])
    kept = []
    for o in solid:
        if any(math.hypot(o["center"][0] - k["center"][0], o["center"][1] - k["center"][1])
               <= 0.5 * max(o["size"], k["size"]) for k in kept):
            continue
        kept.append(o)
    for o in kept:
        if o["type"] == "door" and info.get("filled"):
            continue      # на залитом чертеже дверь — всегда разрыв стены; без разрыва это ложная детекция
        near = None
        for w in merged:
            s, dd = _along(w, o["center"])
            L = _vec(w)[2]
            if -0.1 * o["size"] <= s <= L + 0.1 * o["size"]:
                if near is None or abs(dd) < near[0]:
                    near = (abs(dd), w, max(0.0, min(L, s)))
        if near is None or near[0] > max(2.0 * near[1]["thickness"], 0.7 * o["size"]):
            continue                                       # ни в какой стене — ложная детекция
        w = near[1]
        pos = _point(w, near[2])
        if any(math.hypot(pos[0] - r["position"][0], pos[1] - r["position"][1]) <= 0.5 * (o["size"] + r["width"]) / 2.0
               for r in doors + windows):
            continue                                       # уже есть проём на этом месте
        rec = {"position": [round(float(pos[0]), 2), round(float(pos[1]), 2)], "width": round(float(o["size"]), 2),
               "snapped": False, "source": "yolo",
               "is_horizontal": bool(abs(w["end"][0] - w["start"][0]) >= abs(w["end"][1] - w["start"][1]))}
        (doors if o["type"] == "door" else windows).append(rec)

    for i, d in enumerate(doors):
        d["id"] = f"door_{i + 1}"
    for i, d in enumerate(windows):
        d["id"] = f"win_{i + 1}"
    return merged, doors, windows


# ───────────────────────── узлы ─────────────────────────

def _close_corners(walls, snapped, tol):
    """
    Угол со щелью: торцы двух непараллельных стен почти сходятся, но ни один не
    лежит в теле другой (типично у скошенной стены эркера: её торец не доходит до
    вертикали на ~толщину). Щель в угол шириной в толщину стены — и в 3D видна,
    и комната через неё «вытекает» на улицу (замерено на 0d608379: гостиная
    пропадала). Оба торца переносим в точку пересечения осевых, если она близко
    к обоим. Дверной проём в углу шире двух толщин и сюда не попадает.
    """
    ends = [(i, e) for i in range(len(walls)) for e in ("start", "end")
            if (i, e) not in snapped and _vec(walls[i])[2] > 0]
    cands = []
    for p in range(len(ends)):
        i, ea = ends[p]
        a = walls[i]
        ux, uy, La = _vec(a)
        for q in range(p + 1, len(ends)):
            j, eb = ends[q]
            if j == i:
                continue
            b = walls[j]
            vx, vy, Lb = _vec(b)
            cross = ux * vy - uy * vx
            if abs(cross) < 0.2:
                continue
            pa, pb = a[ea], b[eb]
            lim = a["thickness"] + b["thickness"] + tol
            if math.hypot(pb[0] - pa[0], pb[1] - pa[1]) > lim:
                continue
            bx, by = b["start"][0] - pa[0], b["start"][1] - pa[1]
            t = (bx * vy - by * vx) / cross
            x = [pa[0] + ux * t, pa[1] + uy * t]
            da, db = abs(t), math.hypot(x[0] - pb[0], x[1] - pb[1])
            if da > lim or db > lim:
                continue
            # точка пересечения не должна съедать стену: внутрь торец уходит не
            # дальше чем на толщину
            sa, sb = _along(a, x)[0], _along(b, x)[0]
            in_a = (La - sa) if ea == "end" else sa
            in_b = (Lb - sb) if eb == "end" else sb
            if in_a > a["thickness"] or in_b > b["thickness"]:
                continue
            cands.append((da + db, i, ea, j, eb, x))
    used = set()
    for _, i, ea, j, eb, x in sorted(cands, key=lambda c: c[0]):
        if (i, ea) in used or (j, eb) in used:
            continue
        used.update({(i, ea), (j, eb)})
        walls[i][ea] = list(x)
        walls[j][eb] = list(x)


def snap_junctions(walls, tol=2.0):
    """
    Свести концы стен в узлы: если торец лежит в теле другой стены (или у её
    грани), он переносится в точку пересечения двух осевых. После этого стены
    образуют граф по осевым — такой же, какой рисует редактор, — а толщина узла
    достраивается при рендере (см. plan_render).
    """
    out = [dict(w, start=list(w["start"]), end=list(w["end"])) for w in walls]
    snapped = set()
    for i, a in enumerate(out):
        ux, uy, La = _vec(a)
        if La == 0:
            continue
        for end in ("start", "end"):
            e = a[end]
            best = None
            for j, b in enumerate(walls):
                if i == j:
                    continue
                vx, vy, Lb = _vec(b)
                cross = ux * vy - uy * vx
                if Lb == 0 or abs(cross) < 0.2:           # почти параллельны — узла нет
                    continue
                s, d = _along(b, e)
                reach = b["thickness"] / 2.0 + tol
                if not (-reach <= s <= Lb + reach and abs(d) <= reach + a["thickness"] * 0.25):
                    continue
                # пересечение осевых: e + u*t = b.start + v*r
                bx, by = b["start"][0] - e[0], b["start"][1] - e[1]
                t = (bx * vy - by * vx) / cross
                # на пологом изломе осевые пересекаются далеко от торца — допуск по углу
                if abs(t) > (b["thickness"] + a["thickness"]) / max(abs(cross), 0.15) + tol:
                    continue
                if best is None or abs(t) < abs(best):
                    best = t
            if best is not None:
                a[end] = [e[0] + ux * best, e[1] + uy * best]
                snapped.add((i, end))
    _close_corners(out, snapped, tol)
    res = []
    for w in out:
        if _vec(w)[2] >= 1.0:
            w["start"] = [round(w["start"][0], 2), round(w["start"][1], 2)]
            w["end"] = [round(w["end"][0], 2), round(w["end"][1], 2)]
            # ровные стены остаются строго по оси
            if w.get("axis") == "h" and not w.get("slanted"):
                w["end"][1] = w["start"][1]
            elif w.get("axis") == "v" and not w.get("slanted"):
                w["end"][0] = w["start"][0]
            res.append(w)
    return res


# ───────────────────────── план или нет ─────────────────────────

MIN_ORTHO_SHARE = 0.5


def ortho_share(walls):
    """
    Доля длины стен, идущих в двух взаимно перпендикулярных направлениях (с
    допуском ±7.5°). У плана квартиры стены образуют прямоугольную сетку, даже
    если чертёж повёрнут или есть эркер: замерено 0.81–1.0 на 33 планах. У
    случайной картинки, в которой YOLO «нашёл стены», направления размазаны
    (шина — 0.15).
    """
    bins = [0.0] * 18                                  # направление по модулю 90°, шаг 5°
    for w in walls:
        dx, dy = w["end"][0] - w["start"][0], w["end"][1] - w["start"][1]
        L = math.hypot(dx, dy)
        if L > 0:
            bins[int((math.degrees(math.atan2(dy, dx)) % 90.0) // 5) % 18] += L
    total = sum(bins)
    if total == 0:
        return 0.0
    k = max(range(18), key=lambda i: bins[i])
    return (bins[k] + bins[(k - 1) % 18] + bins[(k + 1) % 18]) / total


def looks_like_plan(walls):
    return len(walls) >= 3 and ortho_share(walls) >= MIN_ORTHO_SHARE


# ───────────────────────── сборка ─────────────────────────

MIN_COVERAGE = 0.6   # стены по изображению должны покрывать хотя бы столько длины стен YOLO


def _covered(wall, others, n=11):
    """Доля длины стены, лежащая внутри тел других стен."""
    ux, uy, L = _vec(wall)
    if L == 0:
        return 1.0
    hit = 0
    for f in np.linspace(0.05, 0.95, n):
        p = _point(wall, L * f)
        for o in others:
            s, d = _along(o, p)
            if -3 <= s <= _vec(o)[2] + 3 and abs(d) <= o["thickness"] / 2.0 + 3:
                hit += 1
                break
    return hit / n


def assemble(img_bgr, raw, yolo_walls):
    """
    Геометрия плана по изображению: → ({walls, doors, windows}, info) или
    (None, info), если чертёж не поддался (info["reason"]) — тогда пайплайн
    идёт прежним путём по стенам YOLO.
    raw — сырые детекции YOLO ({walls: [{poly, box, conf}], doors, windows: [{box, conf}]}),
    yolo_walls — стены YOLO после его собственной постобработки (для сверки покрытия).
    """
    from app.parsing.ai_reviewer import segment_wall_fraction
    from app.parsing.image_walls import detect_image_walls

    walls, info = detect_image_walls(img_bgr, raw["walls"])
    if not walls:
        return None, dict(info, reason=info.get("reason", "стены по изображению не найдены"))
    len_img = sum(_vec(w)[2] for w in walls)
    len_yolo = sum(_vec(w)[2] for w in yolo_walls)
    info["coverage"] = round(len_img / len_yolo, 2) if len_yolo else None
    if len(walls) < 3 or (len_yolo and len_img < MIN_COVERAGE * len_yolo):
        return None, dict(info, reason="изображение подтверждает слишком мало стен YOLO")

    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    if not info["filled"]:
        # контурные/штрихованные чертежи: часть стен рисуется так, что канал не
        # выделить (штриховка, незамкнутый контур). Стену YOLO, которую картинка
        # не покрыла, оставляем как есть — с типичной тонкой толщиной.
        thin = info["thin"] / info["scale"]
        extra = []
        for yw in yolo_walls:
            if _vec(yw)[2] < 3 * thin or _covered(yw, walls) >= 0.35:
                continue
            # размерные линии и рамку листа YOLO тоже принимает за стены: берём
            # только то, где на картинке двойной контур или заливка
            if segment_wall_fraction(gray, yw["start"], yw["end"], float(thin)) < 0.5:
                continue
            if True:
                horiz = abs(yw["end"][0] - yw["start"][0]) >= abs(yw["end"][1] - yw["start"][1])
                extra.append({"start": [float(c) for c in yw["start"]], "end": [float(c) for c in yw["end"]],
                              "thickness": float(thin), "slanted": False, "in_prior": 1.0,
                              "axis": "h" if horiz else "v", "source": "yolo"})
        info["yolo_walls_added"] = len(extra)
        walls = walls + extra

    walls, doors, windows = build_openings(walls, raw["doors"], raw["windows"], gray, info)
    walls = snap_junctions(walls)
    out_walls = []
    for i, w in enumerate(walls):
        out_walls.append({"id": f"wall_{i + 1}", "start": [float(c) for c in w["start"]],
                          "end": [float(c) for c in w["end"]], "thickness": round(float(w["thickness"]), 2)})
    info.update(walls=len(out_walls), doors=len(doors), windows=len(windows))
    return {"walls": out_walls, "doors": doors, "windows": windows}, info
