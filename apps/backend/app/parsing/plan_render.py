"""
Контур стен для 3D из стен-отрезков с РЕАЛЬНОЙ толщиной + вырез проёмов.

Модель: стена = осевой отрезок (start, end) и своя толщина; концы стен сведены
в узлы (точки пересечения осевых) — так их отдаёт plan_geometry.snap_junctions
и так же их рисует редактор. Тело стены в узле не доходит до наружной грани
партнёра на полтолщины партнёра, поэтому при рендере конец удлиняется ровно на
эту величину: угол из толстой наружной стены и тонкой перегородки получается
сплошным, без выемки и без выступа. Раньше толщина была одна на всех (буфер
сети осевых) — здесь у каждой стены своя.

Проём вырезается прямоугольником ВДОЛЬ оси своей стены (работает и для
скошенных стен), глубиной чуть больше её толщины. Геометрия проёма для 3D
(перемычка, подоконник) = тело стены ∩ вырез — грани совпадают по построению.

Чистые функции: списки стен/проёмов на входе, полигоны на выходе.
"""

import logging
import math

from shapely.geometry import MultiPolygon, Polygon
from shapely.ops import unary_union

logger = logging.getLogger(__name__)

NODE_TOL = 1.5        # px: конец стены считается лежащим на осевой партнёра
MAX_EXT_FACTOR = 3.0  # удлинение в узле не больше 3 полутолщин партнёра (острые углы)


def _dir(w):
    (ax, ay), (bx, by) = w["start"], w["end"]
    L = math.hypot(bx - ax, by - ay)
    return ((bx - ax) / L, (by - ay) / L, L) if L > 0 else (1.0, 0.0, 0.0)


def _dist_to_segment(p, w):
    ux, uy, L = _dir(w)
    dx, dy = p[0] - w["start"][0], p[1] - w["start"][1]
    t = max(0.0, min(L, dx * ux + dy * uy))
    return math.hypot(dx - ux * t, dy - uy * t)


def wall_extensions(walls, half_of):
    """
    Для каждой стены — (удлинение у start, удлинение у end).

    Удлинять нужно только в УГЛОВОМ узле, где конец стены встречается с концом
    другой: тела обеих не доходят до наружной вершины угла. Для стен с
    полутолщинами ha, hb и углом φ между ними (φ = 90° — прямой угол, 180° —
    одна прямая) до вершины не хватает (hb + ha·cos φ) / sin φ: при 90° это
    ровно hb, на пологом изломе — почти ноль (раньше стояло hb / sin φ, и на
    изломе в 13° стены торчали друг из друга на три полутолщины).
    Конец, упёртый в середину другой стены (Т-стык), уже лежит в её теле;
    свободный торец остаётся как нарисован.
    """
    out = []
    for i, a in enumerate(walls):
        ux, uy, La = _dir(a)
        ext = [0.0, 0.0]
        if La > 0:
            ha = half_of(a)
            for k, end in enumerate(("start", "end")):
                # направление от узла вглубь стены a
                ax, ay = (ux, uy) if end == "start" else (-ux, -uy)
                for j, b in enumerate(walls):
                    if i == j:
                        continue
                    vx, vy, Lb = _dir(b)
                    if Lb == 0:
                        continue
                    for bend in ("start", "end"):
                        if math.hypot(a[end][0] - b[bend][0], a[end][1] - b[bend][1]) > NODE_TOL:
                            continue
                        bx, by = (vx, vy) if bend == "start" else (-vx, -vy)
                        sin = abs(ax * by - ay * bx)
                        cos = ax * bx + ay * by
                        if sin < 0.05:
                            continue                          # одна прямая — стыкуются торцами
                        hb = half_of(b)
                        need = (hb + ha * cos) / sin
                        ext[k] = max(ext[k], min(max(need, 0.0), MAX_EXT_FACTOR * max(ha, hb)))
        out.append(tuple(ext))
    return out


def wall_polygons(walls, half_of):
    """Тела стен (с удлинением в узлах) как shapely-полигоны, по одному на стену (None для вырожденных)."""
    exts = wall_extensions(walls, half_of)
    polys = []
    for w, (es, ee) in zip(walls, exts):
        ux, uy, L = _dir(w)
        if L == 0:
            polys.append(None)
            continue
        h = half_of(w)
        ax, ay = w["start"][0] - ux * es, w["start"][1] - uy * es
        bx, by = w["end"][0] + ux * ee, w["end"][1] + uy * ee
        nx, ny = -uy * h, ux * h
        polys.append(Polygon([(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)]))
    return polys, exts


def _polys(geom):
    if geom is None or geom.is_empty:
        return []
    if isinstance(geom, Polygon):
        return [geom]
    if isinstance(geom, MultiPolygon):
        return list(geom.geoms)
    return [g for g in getattr(geom, "geoms", []) if isinstance(g, Polygon)]


def _ring(coords):
    return [[round(x, 2), round(y, 2)] for x, y in list(coords)[:-1]]


def cut_openings(band, walls, exts, doors, windows, half_of, width_for, heights, max_perp=70.0):
    """
    Вырезает проёмы из тела стен. → (band, openings[{polygon, holes, type, sill_h, head_h}]).
    width_for(type, opening) — ширина выреза в px; heights[type] = (sill_h, head_h) в метрах.
    """
    items = [("door", o) for o in (doors or [])] + [("window", o) for o in (windows or [])]
    records = []                                     # (cut polygon, type)
    for typ, op in items:
        pos = op.get("position")
        if not pos:
            continue
        best = None
        for wi, w in enumerate(walls):
            ux, uy, L = _dir(w)
            if L == 0:
                continue
            dx, dy = pos[0] - w["start"][0], pos[1] - w["start"][1]
            t = max(0.0, min(L, dx * ux + dy * uy))
            dist = math.hypot(dx - ux * t, dy - uy * t)
            centrality = min(t, L - t) / L
            score = dist + 30.0 * (1.0 - 2.0 * centrality)   # при равенстве — стена, где проём дальше от угла
            if best is None or score < best[0]:
                best = (score, dist, t, wi)
        if best is None or best[1] > max_perp:
            continue
        _, _, t, wi = best
        w = walls[wi]
        ux, uy, L = _dir(w)
        h = half_of(w)
        width = float(width_for(typ, op))
        # проём не залезает в узлы: отступ = удлинение партнёра + небольшой запас
        lo = max(t - width / 2.0, exts[wi][0] + 2.0)
        hi = min(t + width / 2.0, L - exts[wi][1] - 2.0)
        if hi - lo < 2.0:
            continue
        depth = h + 4.0                                      # полуглубина: гарантированно сквозь стену
        ax, ay = w["start"][0] + ux * lo, w["start"][1] + uy * lo
        bx, by = w["start"][0] + ux * hi, w["start"][1] + uy * hi
        nx, ny = -uy * depth, ux * depth
        records.append((Polygon([(ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)]), typ))

    # дубли одного типа: перекрытие больше половины меньшего → оставляем больший
    deduped = []
    for rec in records:
        dup = -1
        for k, ex in enumerate(deduped):
            if ex[1] != rec[1]:
                continue
            base = min(rec[0].area, ex[0].area)
            if base > 0 and rec[0].intersection(ex[0]).area / base > 0.5:
                dup = k
                break
        if dup >= 0:
            if rec[0].area > deduped[dup][0].area:
                deduped[dup] = rec
        else:
            deduped.append(rec)

    # дверь и окно в одном блоке: окно подрезается по двери (дверь остаётся в пол)
    door_cuts = [r[0] for r in deduped if r[1] == "door"]
    if door_cuts:
        doors_u = unary_union(door_cuts)
        trimmed = []
        for cut, typ in deduped:
            if typ != "window":
                trimmed.append((cut, typ))
                continue
            parts = [g for g in _polys(cut.difference(doors_u)) if g.area > 1.0]
            if not parts:
                continue
            trimmed.append((max(parts, key=lambda g: g.area), typ))
        deduped = trimmed
    if not deduped:
        return band, []

    result = band.difference(unary_union([r[0] for r in deduped]))
    openings = []
    for cut, typ in deduped:
        sill_h, head_h = heights[typ]
        for g in _polys(band.intersection(cut)):
            if g.area <= 1.0:
                continue
            openings.append({"polygon": _ring(g.exterior.coords),
                             "holes": [_ring(r.coords) for r in g.interiors if len(r.coords) > 3],
                             "type": typ, "sill_h": sill_h, "head_h": head_h})
    return result, openings


def build_render(walls, doors, windows, half_of, width_for, heights):
    """→ (render_walls[{id, polygon, holes}], openings). Пусто, если стен нет."""
    polys, exts = wall_polygons(walls, half_of)
    live = [(w, p, e) for w, p, e in zip(walls, polys, exts) if p is not None]
    if not live:
        return [], []
    walls_l = [x[0] for x in live]
    exts_l = [x[2] for x in live]
    try:
        band = unary_union([x[1] for x in live])
    except Exception as e:
        logger.warning(f"wall union failed: {e}")
        return [], []
    openings = []
    if doors or windows:
        try:
            band, openings = cut_openings(band, walls_l, exts_l, doors, windows, half_of, width_for, heights)
        except Exception as e:
            logger.warning(f"cut openings failed: {e}")

    halves = sorted(half_of(w) for w in walls_l)
    med = halves[len(halves) // 2]
    min_area = (2 * med) ** 2 * 1.5          # осколки резки у узлов: малы И по площади, И по длине
    min_long = 2 * med * 1.2
    render = []
    for g in _polys(band):
        minx, miny, maxx, maxy = g.bounds
        if g.area < min_area and max(maxx - minx, maxy - miny) < min_long:
            continue
        render.append({"id": f"render_wall_{len(render) + 1}", "polygon": _ring(g.exterior.coords),
                       "holes": [h for h in (_ring(r.coords) for r in g.interiors) if len(h) >= 3]})
    return render, openings


def free_space_rooms(walls, half_of, min_area, min_inradius=0.0, seal=0.0):
    """
    Комнаты = связные куски свободного места внутри стен (проёмы закрыты: стены
    здесь сплошные). Кусок, выходящий к краю, — улица. → [shapely Polygon].
    seal — щели между стенами уже 2*seal закрываются (морфологическое закрытие
    тела стен). Распознанные стены сходятся не везде: торец недотянут до
    соседней стены на 5-15 px или смещён на полтолщины, и через такую щель
    комната «вытекала» на улицу и пропадала целиком. Проёмы тут ни при чём —
    они уже закрыты, а щель шириной в дверь закрытием не зарастает.
    """
    polys, _ = wall_polygons(walls, half_of)
    polys = [p for p in polys if p is not None]
    if not polys:
        return []
    band = unary_union(polys)
    if seal > 0:
        band = band.buffer(seal, join_style=2).buffer(-seal, join_style=2)
    minx, miny, maxx, maxy = band.bounds
    pad = 10.0
    frame = Polygon([(minx - pad, miny - pad), (maxx + pad, miny - pad), (maxx + pad, maxy + pad), (minx - pad, maxy + pad)])
    rooms = []
    for g in _polys(frame.difference(band)):
        gx0, gy0, gx1, gy1 = g.bounds
        if gx0 <= minx - pad + 1e-6 or gy0 <= miny - pad + 1e-6 or gx1 >= maxx + pad - 1e-6 or gy1 >= maxy + pad - 1e-6:
            continue                                         # касается рамки — снаружи
        # щель между двойными стенами — не комната: «радиус» 2S/P меньше min_inradius
        if g.area >= min_area and 2.0 * g.area / max(g.length, 1.0) >= min_inradius:
            rooms.append(g)
    return rooms
