"""
Стены по ИЗОБРАЖЕНИЮ: YOLO отвечает только на вопрос «где стены», а геометрию
(положение, концы, толщину) снимаем с самого чертежа.

Почему. Прежняя схема сводила маску YOLO к прямоугольнику → осевой линии →
одной толщине на все стены (0.15 м). Терялось всё, что на чертеже нарисовано
точно: разная толщина наружных стен и перегородок, уступы, пилоны, скошенные
стены, точные концы. YOLO-маска размыта на несколько пикселей, сам чертёж — нет.

Как.
1. Приор — объединение сырых масок стен YOLO («здесь что-то стенное»).
2. Стиль чертежа по тону внутри приора:
   * ЗАЛИТЫЕ стены (планы застройщиков): стена = пиксели темнее порога между
     тоном стен и тоном пола;
   * КОНТУРНЫЕ (БТИ, технические): стена = линии + узкий белый канал между ними
     («цилиндр» по белому: то, что исчезает при открытии ядром шире стены).
3. Маска режется на полосы: пиксель относится к горизонтальной стене, если его
   горизонтальный пробег длиннее вертикального, и наоборот. Связная компонента
   одного класса = одна стена; по ней подгоняется ось (МНК) и толщина.
4. Концы дотягиваются сквозь узлы до наружной грани поперечной стены — углы и
   Т-стыки получаются сплошными без подгонки.

Всё в пикселях ОРИГИНАЛА (см. coords.py). Модуль чистый: картинка + полигоны
YOLO на входе, список стен на выходе; ничего не знает про БД и API.
"""

import logging
import math

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Рабочее разрешение: тонкая перегородка должна быть ≥ ~7 px, иначе морфология
# съедает её (замерено: на плане 814×510 перегородки 3-4 px рвались).
MIN_THIN_PX = 7.0
MAX_UPSCALE = 3

FILLED_MIN_SHARE = 0.30   # доля приора в тоне стен, с которой стиль считается «залитым»
SLANT_MIN_SLOPE = 0.035   # |наклон| оси больше ~2° → стена скошенная, не снапим к оси
CLASS_KEEP_PRIOR = 0.35   # стена должна лежать в приоре YOLO хотя бы на столько…
STRICT_PRIOR = 0.60       # …а ниже этого — проходить строгую проверку формы


# ───────────────────────── приор и стиль ─────────────────────────

def prior_mask(shape, wall_polys):
    """Объединение сырых масок стен YOLO. wall_polys: [{"poly": Nx2 | None, "box": [x1,y1,x2,y2]}]."""
    m = np.zeros(shape[:2], np.uint8)
    for w in wall_polys:
        poly = w.get("poly")
        if poly is not None and len(poly) >= 3:
            cv2.fillPoly(m, [np.round(np.asarray(poly)).astype(np.int32)], 255)
        elif w.get("box"):
            x1, y1, x2, y2 = [int(round(v)) for v in w["box"]]
            cv2.rectangle(m, (x1, y1), (x2, y2), 255, -1)
    return m


def _smooth_hist(values, k=9):
    h = np.bincount(values, minlength=256).astype(np.float64)
    return np.convolve(h, np.ones(k) / k, mode="same")


def analyse_style(gray, prior):
    """
    Тон стен = тон, которым приор YOLO обогащён сильнее всего относительно
    остальной картинки (пол и бумага есть и внутри приора, и снаружи — стена
    только внутри). Возвращает dict(tone, floor, share, filled).
    """
    inside = gray[prior > 0]
    outside = gray[prior == 0]
    if inside.size < 200 or outside.size < 200:
        return None
    p_in = _smooth_hist(inside) / inside.size
    p_out = _smooth_hist(outside) / outside.size
    tone = int(np.argmax(p_in - p_out))
    # пол/бумага — самый массовый тон СВЕТЛЕЕ стен рядом со стенами
    ring = cv2.dilate(prior, np.ones((31, 31), np.uint8)) > 0
    near = gray[ring & (prior == 0)]
    near = near[near > tone + 20]
    floor = int(np.argmax(_smooth_hist(near))) if near.size > 100 else 255
    tol = max(10.0, 0.25 * (floor - tone))
    share = float(np.mean(np.abs(inside.astype(np.int16) - tone) <= tol))
    return {"tone": tone, "floor": floor, "share": round(share, 2),
            "filled": share >= FILLED_MIN_SHARE and floor - tone >= 30}


def _instance_thicknesses(binary, wall_polys, outline, reach_k=1.0):
    """
    Толщина каждой стены YOLO, измеренная ПО ИЗОБРАЖЕНИЮ: поперёк оси экземпляра
    берём пробег маски, проходящий через ось (залитые стены), или расстояние
    между крайними линиями (контурные). Оценивать толщину по всем коротким
    пробегам в приоре нельзя: их большинство — текст, штриховка, мебель
    (замерено: «тонкая стена» выходила 2 px при настоящих 13).
    """
    h, w = binary.shape
    b = binary > 0
    out = []
    for wp in wall_polys:
        poly = wp.get("poly")
        if poly is None or len(poly) < 3:
            continue
        (cx, cy), (rw, rh), ang = cv2.minAreaRect(np.asarray(poly, np.float32))
        if rw < rh:
            rw, rh, ang = rh, rw, ang + 90.0
        if rw < 12 or rh < 2:
            continue
        ux, uy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        nx, ny = -uy, ux
        reach = int(max(rh * reach_k, 6))
        ts = np.arange(-reach, reach + 1)
        vals = []
        for f in np.linspace(-0.35, 0.35, 9):
            px, py = cx + ux * rw * f, cy + uy * rw * f
            xs = np.round(px + nx * ts).astype(int)
            ys = np.round(py + ny * ts).astype(int)
            ok = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
            line = np.zeros(ts.shape, bool)
            line[ok] = b[ys[ok], xs[ok]]
            idx = np.flatnonzero(line)
            if idx.size == 0:
                continue
            # контурные: меряем БЕЛЫЙ канал между двумя линиями; залитые — сам пробег
            d = np.diff(np.concatenate(([0], (~line if outline else line).astype(np.int8), [0])))
            st, en = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
            if st.size == 0:
                continue
            mid = (st + en) / 2.0 - reach
            j = int(np.argmin(np.abs(mid)))                   # пробег, ближайший к оси экземпляра
            if st[j] > 0 and en[j] < len(line):               # ограничен с обеих сторон
                vals.append(en[j] - st[j])
        if len(vals) >= 4:
            out.append(float(np.median(vals)))
    return np.array(out)


def _narrow_channels(white, prior, thick, min_prior=0.6):
    """
    «Цилиндр» по белому: узкое белое (каналы стен) исчезает при открытии ядром
    шире самой толстой стены, широкое (комнаты, бумага) остаётся.
    Канал стены и соседний узкий промежуток (стена ↔ размерная линия) — разные
    связные куски белого: их разделяет линия стены. Берём только те, что лежат
    в приоре YOLO, иначе стена «толстеет» до размерной линии.
    """
    k = int(round(thick * 1.35 + 2)) | 1
    narrow = cv2.subtract(white, cv2.morphologyEx(white, cv2.MORPH_OPEN, _rect(k)))
    n, lab, st, _ = cv2.connectedComponentsWithStats(narrow, connectivity=4)
    inside = np.bincount(lab[prior > 0], minlength=n).astype(np.float64)
    keep = (inside / np.maximum(st[:, cv2.CC_STAT_AREA], 1)) >= min_prior
    keep[0] = False
    return (keep[lab]).astype(np.uint8) * 255


def _confirmed_thick(ink, wall_polys, cap):
    """
    Толщина самой толстой стены контурного чертежа (px оригинала), которую
    подтверждают ОБА источника: ширина маски YOLO и белый канал на картинке
    расходятся не больше чем на четверть. По одной картинке нельзя — каналом
    оказывается и ниша, и промежуток между мебелью; по одной YOLO тоже — её
    маска бывает раздута на пятно. 0 — подтверждённых нет.
    """
    best = 0.0
    for wp in wall_polys:
        poly = wp.get("poly")
        if poly is None or len(poly) < 3:
            continue
        (_, _), (rw, rh), _ = cv2.minAreaRect(np.asarray(poly, np.float32))
        length, width = max(rw, rh), min(rw, rh)
        t = _instance_thicknesses(ink, [wp], outline=True)
        if t.size == 0:
            continue
        t = float(t[0])
        if 0.75 * width <= t <= 1.25 * width and length >= 3.0 * t and t <= cap:
            best = max(best, t)
    return best


def _rect(k):
    k = int(max(1, k))
    return cv2.getStructuringElement(cv2.MORPH_RECT, (k, k))


def build_wall_mask(img_bgr, wall_polys):
    """
    Маска стен в рабочем масштабе. Возвращает (mask uint8, prior uint8, info) или
    (None, None, info), если стиль не разобрать (тогда пайплайн берёт прежний путь).
    info["scale"] — во сколько раз рабочая маска крупнее оригинала.
    """
    gray0 = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    prior0 = prior_mask(gray0.shape, wall_polys)
    style = analyse_style(gray0, prior0)
    if style is None:
        return None, None, {"reason": "мало данных в масках YOLO"}
    info = dict(style)
    cap0 = int(0.08 * max(gray0.shape))

    # цвет стен: медиана по пикселям приора в тоне стен. Яркости мало — золотая
    # плашка с номером квартиры темнее порога и давала «стену» (замерено).
    sel = (prior0 > 0) & (np.abs(gray0.astype(np.int16) - style["tone"]) <= 12)
    wall_bgr = np.median(img_bgr[sel], axis=0) if sel.sum() > 50 else np.array([style["tone"]] * 3, float)
    wall_chroma = (wall_bgr[2] - wall_bgr[1], wall_bgr[0] - wall_bgr[1])   # (R-G, B-G)

    def solid(gray, bgr):
        thr = style["tone"] + 0.5 * (style["floor"] - style["tone"])
        b, g, r = [bgr[..., i].astype(np.int16) for i in range(3)]
        chroma = np.abs((r - g) - wall_chroma[0]) + np.abs((b - g) - wall_chroma[1])
        return ((gray < thr) & (chroma <= 45)).astype(np.uint8) * 255

    def ink_of(gray):
        return (gray < min(style["floor"] - 50, 170)).astype(np.uint8) * 255

    # толщины стен в масштабе 1 → выбор рабочего масштаба
    binary0 = solid(gray0, img_bgr) if style["filled"] else ink_of(gray0)
    ts = _instance_thicknesses(binary0, wall_polys, outline=not style["filled"])
    ts = ts[(ts >= 2) & (ts <= cap0)]
    if ts.size < 3:
        return None, None, dict(info, reason="толщину стен по изображению измерить не удалось")
    thin0, thick0 = float(np.percentile(ts, 10)), float(np.percentile(ts, 95))
    scale = int(min(MAX_UPSCALE, max(1, math.ceil(MIN_THIN_PX / max(thin0, 1.0)))))
    if scale > 1:
        bgr = cv2.resize(img_bgr, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        prior = cv2.resize(prior0, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_NEAREST)
    else:
        bgr, gray, prior = img_bgr, gray0, prior0
    thin, thick = thin0 * scale, thick0 * scale
    info.update(scale=scale, thin=round(thin, 1), thick=round(thick, 1))

    if style["filled"]:
        mask = solid(gray, bgr)
    else:
        ink = ink_of(gray)
        white = cv2.bitwise_not(ink)
        narrow = _narrow_channels(white, prior, thick)
        # Толстые стены (наружная у балкона, шахта в 0.35-0.5 м) шире ядра по
        # типичной толщине: их канал оставался «комнатой», и соседние помещения
        # сливались (замерено на 0d608379, 22896745). Ядро под самую толстую
        # стену — только если её толщину подтверждают и YOLO, и картинка, и
        # берём лишь каналы, примыкающие к уже найденной сети стен.
        big = _confirmed_thick(ink_of(gray0), wall_polys, cap0) * scale
        if big > thick * 1.15:
            wide = _narrow_channels(white, prior, big, min_prior=0.75)
            near = cv2.dilate(narrow, _rect(3)) > 0
            n, lab = cv2.connectedComponents(wide, connectivity=4)
            touch = np.zeros(n, bool)
            touch[np.unique(lab[near & (wide > 0)])] = True
            touch[0] = False
            add = touch[lab] & (narrow == 0)
            narrow = cv2.bitwise_or(narrow, add.astype(np.uint8) * 255)
            info["thick_max"] = round(big, 1)
        # линии, ограничивающие оставленные каналы, — тоже стена
        grow = cv2.dilate(narrow, _rect(2 * max(2, int(round(0.35 * thin))) + 1))
        mask = cv2.bitwise_or(narrow, cv2.bitwise_and(ink, grow))
    # одиночные линии (мебель, размеры, текст) тоньше любой стены — убираем
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, _rect(max(2, round(0.55 * thin))))

    # Толщины перемеряем уже по готовой маске. Первая оценка шла по сырой
    # картинке, и на штрихованных стенах «каналом» оказывалась ячейка штриховки:
    # наружные стены потом отбрасывались как «слишком толстые» (замерено на
    # 1a64d385 — маска верная, а стен из неё не вышло).
    scaled = [dict(w, poly=np.asarray(w["poly"], np.float32) * scale) for w in wall_polys
              if w.get("poly") is not None and len(w["poly"]) >= 3]
    ts2 = _instance_thicknesses(mask, scaled, outline=False, reach_k=1.8)
    ts2 = ts2[(ts2 >= 2) & (ts2 <= cap0 * scale)]
    if ts2.size >= 3:
        # 85-й перцентиль, не 95-й: у узлов пробег поперёк стены уходит в соседнюю стену
        # «Тонкая» — меньшая из двух оценок: на чертеже с толстыми штрихованными
        # стенами и тонкими перегородками в две линии перемер видит только
        # толстые, и перегородки потом отсеивались как «тоньше стены» (0a9e291c).
        info.update(thin=round(min(thin, float(np.percentile(ts2, 10))), 1),
                    thick=round(float(np.percentile(ts2, 85)), 1))
    return mask, prior, info


# ───────────────────────── маска → стены ─────────────────────────

def _run_lengths(m):
    """Длина горизонтального пробега через каждый пиксель булевой маски."""
    h, w = m.shape
    flat = np.pad(m, ((0, 0), (0, 1))).ravel()
    d = np.diff(np.concatenate(([0], flat.astype(np.int8))))
    starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    lens = ends - starts
    out = np.zeros(flat.shape, np.int32)
    out[flat] = np.repeat(lens, lens)
    return out.reshape(h, w + 1)[:, :w]


def _fit_band(ys, xs):
    """
    Полоса по пикселям компоненты ВДОЛЬ оси x: ось (МНК по центрам столбцов),
    толщина (медиана высоты столбца), концы. Возвращает dict или None.
    """
    x0, x1 = int(xs.min()), int(xs.max())
    n = x1 - x0 + 1
    cnt = np.bincount(xs - x0, minlength=n).astype(np.float64)
    sy = np.bincount(xs - x0, weights=ys, minlength=n)
    ok = cnt > 0
    if ok.sum() < 2:
        return None
    cx = np.arange(n)[ok] + x0
    cy = sy[ok] / cnt[ok]
    t_col = float(np.median(cnt[ok]))
    # столбцы заметно тоньше/толще медианы — узлы и обрывы, ось по ним не строим
    core = np.abs(cnt[ok] - t_col) <= max(2.0, 0.35 * t_col)
    if core.sum() >= 2:
        slope, icpt = np.polyfit(cx[core], cy[core], 1)
    else:
        slope, icpt = 0.0, float(np.mean(cy))
    return {"x0": x0, "x1": x1, "slope": float(slope), "icpt": float(icpt), "t_col": t_col}


def _straight_pieces(ys, xs, depth=0):
    """
    Компонента может быть ЛОМАНОЙ: две косые стены эркера сходятся в вершине и
    при разбиении на классы сливаются в одну — прямая по ней выходила
    горизонтальной «коробкой» вокруг всего излома (замерено на 1a64d385).
    Режем в точке, где ось сильнее всего уходит от хорды «начало — конец», пока
    куски не станут прямыми. → [(ys, xs)].
    """
    x0, x1 = int(xs.min()), int(xs.max())
    n = x1 - x0 + 1
    if depth >= 3 or n < 12:
        return [(ys, xs)]
    cnt = np.bincount(xs - x0, minlength=n).astype(np.float64)
    cols = np.flatnonzero(cnt > 0)
    if cols.size < 12:
        return [(ys, xs)]
    cy = np.bincount(xs - x0, weights=ys, minlength=n)[cols] / cnt[cols]
    t_col = float(np.median(cnt[cols]))
    k = max(2, cols.size // 20)
    ya, yb = float(np.median(cy[:k])), float(np.median(cy[-k:]))
    chord = ya + (yb - ya) * (cols - cols[0]) / max(cols[-1] - cols[0], 1)
    dev = np.abs(cy - chord)
    j = int(np.argmax(dev))
    if dev[j] <= max(0.6 * t_col, 3.0):
        return [(ys, xs)]                       # ось не уходит от хорды дальше полутолщины — прямая
    # Излом — это когда половины идут под РАЗНЫМИ углами. Местный выступ на прямой
    # стене (пилон, утолщение) тоже уводит ось от хорды, но резать по нему нельзя:
    # обрезок отбрасывался, в стене появлялась щель, а щель становилась «окном»
    # (замерено на 9ed23641).
    if j < 4 or cols.size - j < 4:
        return [(ys, xs)]
    s1 = np.polyfit(cols[:j + 1], cy[:j + 1], 1)[0]
    s2 = np.polyfit(cols[j:], cy[j:], 1)[0]
    if abs(math.atan(s1) - math.atan(s2)) < math.radians(8.0):
        return [(ys, xs)]
    cut = x0 + int(cols[j])
    left = xs <= cut
    if left.sum() < 20 or (~left).sum() < 20:
        return [(ys, xs)]
    return _straight_pieces(ys[left], xs[left], depth + 1) + _straight_pieces(ys[~left], xs[~left], depth + 1)


def _component_walls(labels, stats, cls, mask, prior, info):
    """Компоненты одного класса (h/v) → стены. Для v работаем в транспонированных координатах."""
    thin, thick = info["thin"], info["thick"]
    t_max = max(2.2 * thick, 3.0 * thin)
    t_cap = 0.12 * min(mask.shape)                                 # толще 12% кадра стен не бывает
    walls = []
    pieces = []
    for i in range(1, stats.shape[0]):
        x, y, w, h, area = stats[i]
        if area < 0.6 * thin * thin:
            continue
        sub = labels[y:y + h, x:x + w] == i
        ys, xs = np.nonzero(sub)
        pieces.extend(_straight_pieces(ys + y, xs + x))
    for ys, xs in pieces:
        area = len(ys)
        if area < 0.6 * thin * thin:
            continue
        band = _fit_band(ys, xs)
        if band is None:
            continue
        length = band["x1"] - band["x0"] + 1
        t = band["t_col"] / math.sqrt(1.0 + band["slope"] ** 2)   # толщина поперёк оси
        in_prior = float(np.mean(prior[(ys, xs) if cls == "h" else (xs, ys)] > 0))
        fill = area / max(length * band["t_col"], 1.0)             # насколько компонента — ровная полоса
        if t < 0.5 * thin or fill < 0.6 or t > t_cap:
            continue                                               # не полоса
        if t > t_max and length < 4.0 * t:
            continue                                               # толстое И короткое — пятно (мебель, подпись)
        if in_prior < STRICT_PRIOR and (length < 3.0 * t or fill < 0.8):
            continue                                               # вне приора верим только явным полосам
        # YOLO эту полосу не видел вовсе: берём её только как продолжение сети стен
        # (см. vectorize_mask) и только если она по толщине похожа на стену
        # На контурном чертеже в маску попадает только канал, который вместе со своей
        # связной сетью каналов лежит в приоре (см. build_wall_mask), так что и тут
        # «сирота» — кусок той же сети стен. Отбрасывать его нельзя: без наружной
        # стены, которую YOLO пропустил, комната выходит на улицу (замерено на 22896745).
        orphan = in_prior < CLASS_KEEP_PRIOR
        if orphan and (length < 4.0 * t or fill < 0.85 or t > 1.4 * thick):
            continue
        if length < 0.8 * t:
            continue
        slanted = abs(band["slope"]) > SLANT_MIN_SLOPE
        if slanted and length < 3.0 * t:
            continue                                               # короткие косые огрызки — створки, откосы
        if slanted:
            xa, xb = band["x0"], band["x1"]
            ya, yb = band["slope"] * xa + band["icpt"], band["slope"] * xb + band["icpt"]
        else:
            xa, xb = band["x0"], band["x1"] + 1                    # +1: правая грань последнего пикселя
            ya = yb = float(np.median(ys)) + 0.5 if cls else 0.0
            # центр полосы — середина между её гранями, а не медиана пикселей
            rows = np.bincount(ys - ys.min())
            good = np.flatnonzero(rows >= 0.5 * rows.max())
            ya = yb = ys.min() + (good.min() + good.max() + 1) / 2.0
            t = float(good.max() - good.min() + 1)
        a, b = (xa, ya), (xb, yb)
        if cls == "v":
            a, b = (a[1], a[0]), (b[1], b[0])
        walls.append({"start": [float(a[0]), float(a[1])], "end": [float(b[0]), float(b[1])],
                      "thickness": float(t), "slanted": bool(slanted),
                      "in_prior": round(in_prior, 2), "axis": cls, "orphan": bool(orphan)})
    return walls


def _adopt_orphans(walls):
    """
    Полосы тона стен, которые YOLO не увидел. Мебель в тон стен стоит отдельно
    или торчит из стены боком, а пропущенная стена ПРОДОЛЖАЕТ сеть: её торец
    упирается в тело уже принятой стены. Принимаем по цепочке, остальное отбрасываем.
    """
    def end_in_body(w, o):
        for e in (w["start"], w["end"]):
            (ax, ay), (bx, by) = o["start"], o["end"]
            L = math.hypot(bx - ax, by - ay)
            if L == 0:
                continue
            ux, uy = (bx - ax) / L, (by - ay) / L
            s = (e[0] - ax) * ux + (e[1] - ay) * uy
            d = abs(-(e[0] - ax) * uy + (e[1] - ay) * ux)
            if -2 <= s <= L + 2 and d <= o["thickness"] / 2.0 + 2:
                return True
        return False

    accepted = [w for w in walls if not w["orphan"]]
    pending = [w for w in walls if w["orphan"]]
    changed = True
    while changed and pending:
        changed = False
        for w in list(pending):
            if any(end_in_body(w, o) for o in accepted):
                accepted.append(w)
                pending.remove(w)
                changed = True
    return accepted


def _extend_ends(walls, mask, info):
    """
    Дотянуть концы ровных стен сквозь узел до наружной грани поперечной стены:
    пока следующий срез поперёк стены закрыт маской. Узлы при разбиении на
    классы достаются более длинной стене, короткая без этого не доходила бы до угла.
    """
    h, w = mask.shape
    m = mask > 0
    limit = int(2.4 * info["thick"]) + 2
    for wl in walls:
        if wl["slanted"]:
            continue
        horiz = wl["axis"] == "h"
        c = wl["start"][1] if horiz else wl["start"][0]
        half = wl["thickness"] / 2.0
        lo, hi = int(round(c - half)), int(round(c + half))
        lo, hi = max(lo, 0), min(hi, (h if horiz else w))
        if hi - lo < 1:
            continue

        def covered(p):
            if p < 0 or p >= (w if horiz else h):
                return False
            sl = m[lo:hi, p] if horiz else m[p, lo:hi]
            return sl.mean() >= 0.85

        k = 0 if horiz else 1
        a, b = wl["start"][k], wl["end"][k]
        p, n = int(round(b)), 0
        while n < limit and covered(p):
            p += 1
            n += 1
        b = float(p) if n else b
        p, n = int(round(a)) - 1, 0
        while n < limit and covered(p):
            p -= 1
            n += 1
        a = float(p + 1) if n else a
        wl["start"][k], wl["end"][k] = a, b
    return walls


def _merge_collinear(walls, info):
    """Склеить ровные стены на одной оси и одной толщины, которые касаются или перекрываются."""
    tol_c = max(2.0, 0.25 * info["thin"])
    out, used = [], [False] * len(walls)
    order = sorted(range(len(walls)), key=lambda i: (walls[i]["axis"], walls[i]["start"][0 if walls[i]["axis"] == "h" else 1]))
    for i in order:
        if used[i]:
            continue
        cur = walls[i]
        used[i] = True
        if cur["slanted"]:
            out.append(cur)
            continue
        k, c = (0, 1) if cur["axis"] == "h" else (1, 0)
        changed = True
        while changed:
            changed = False
            for j in order:
                if used[j] or walls[j]["slanted"] or walls[j]["axis"] != cur["axis"]:
                    continue
                o = walls[j]
                if abs(o["start"][c] - cur["start"][c]) > tol_c:
                    continue
                if abs(o["thickness"] - cur["thickness"]) > max(2.0, 0.25 * max(o["thickness"], cur["thickness"])):
                    continue
                if o["start"][k] > cur["end"][k] + 1.0 or o["end"][k] < cur["start"][k] - 1.0:
                    continue
                la, lb = cur["end"][k] - cur["start"][k], o["end"][k] - o["start"][k]
                cc = (cur["start"][c] * la + o["start"][c] * lb) / max(la + lb, 1e-6)
                cur = dict(cur)
                cur["start"] = list(cur["start"]); cur["end"] = list(cur["end"])
                cur["start"][k] = min(cur["start"][k], o["start"][k])
                cur["end"][k] = max(cur["end"][k], o["end"][k])
                cur["start"][c] = cur["end"][c] = cc
                cur["thickness"] = (cur["thickness"] * la + o["thickness"] * lb) / max(la + lb, 1e-6)
                cur["in_prior"] = round((cur["in_prior"] * la + o["in_prior"] * lb) / max(la + lb, 1e-6), 2)
                used[j] = True
                changed = True
        out.append(cur)
    return out


def vectorize_mask(mask, prior, info):
    """Маска стен → стены [{start, end, thickness, slanted, in_prior, axis}] в координатах маски."""
    m = mask > 0
    hrun = _run_lengths(m)
    vrun = _run_lengths(m.T).T
    is_h = m & (hrun >= vrun)
    is_v = m & ~is_h
    walls = []
    n, labels, stats, _ = cv2.connectedComponentsWithStats(is_h.astype(np.uint8), connectivity=4)
    walls += _component_walls(labels, stats, "h", mask, prior, info)
    n, labels, stats, _ = cv2.connectedComponentsWithStats(np.ascontiguousarray(is_v.T).astype(np.uint8), connectivity=4)
    walls += _component_walls(labels, stats, "v", mask, prior, info)
    walls = _extend_ends(walls, mask, info)
    walls = _adopt_orphans(walls)
    walls = _merge_collinear(walls, info)
    return walls


def detect_image_walls(img_bgr, wall_polys):
    """
    Главная функция: стены по изображению в пикселях ОРИГИНАЛА.
    Возвращает (walls, info). walls пуст, если чертёж не поддался — вызывающий
    код обязан иметь запасной путь.
    """
    mask, prior, info = build_wall_mask(img_bgr, wall_polys)
    if mask is None:
        return [], info
    walls = vectorize_mask(mask, prior, info)
    s = float(info["scale"])
    for i, w in enumerate(walls):
        w["start"] = [round(w["start"][0] / s, 2), round(w["start"][1] / s, 2)]
        w["end"] = [round(w["end"][0] / s, 2), round(w["end"][1] / s, 2)]
        w["thickness"] = round(w["thickness"] / s, 2)
        w["id"] = f"wall_{i + 1}"
    info["walls"] = len(walls)
    return walls, info
