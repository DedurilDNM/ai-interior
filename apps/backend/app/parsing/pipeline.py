"""
Parsing Pipeline v2 — YOLO-SEG primary, OpenCV fallback.
"""

import logging
import math
import statistics
import cv2
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, LineString, box
from shapely.ops import unary_union, linemerge
from app.core.config import settings
from app.parsing.ai_reviewer import get_ai_reviewer, transform_audit
from app.parsing.coords import scale_opening, scale_wall
from app.parsing import plan_geometry, plan_render
from app.parsing.preprocessor import Preprocessor
from app.parsing.yolo_seg_detector import yolo_seg_detector
from app.parsing.wall_detector import WallDetector
from app.parsing.room_detector import ROOM_LABELS, RoomDetector
from app.parsing.scale_estimator import ScaleEstimator


logger = logging.getLogger(__name__)

TARGET_WIDTH = 900
TARGET_HEIGHT = 750
PADDING = 50

# Реальная толщина стен для 3D (в метрах). Задаём в метрах, а не в пикселях,
# чтобы стены были одинаково реалистичны на квартирах любого размера:
# в пиксели переводим через ppm (pixels_per_meter). Иначе у больших квартир
# (мало px/метр) фиксированная пиксельная толщина даёт слишком толстые стены.
WALL_THICKNESS_M = 0.15
WALL_THICKNESS_MIN_PX = 3.0  # страховка, если ppm не определён/мал

# Стандартизация ширины дверей: YOLO даёт раздутую/шумную ширину (ловит дугу),
# но в реале дверей 2-3 типа. Классифицируем детектированную ширину (в метрах,
# width/ppm) по двум порогам в 3 класса и подменяем на реальную ширину.
DOOR_THRESH_SMALL_MED = 1.5   # детект < этого → маленькая
DOOR_THRESH_MED_LARGE = 2.0   # детект < этого → средняя, иначе большая
DOOR_WIDTH_SMALL = 1.05       # реальные ширины (м), ×1.5 от базовых
DOOR_WIDTH_MEDIUM = 1.28
DOOR_WIDTH_LARGE = 1.50

# Высоты проёмов в метрах (потолок/wall_height — живой параметр на фронте,
# здесь НЕ запекаем). Двери и окна — единая модель {sill_h, head_h}:
#   дверь: проём открыт снизу до head_h, выше — перемычка;
#   окно:  подоконник 0..sill_h, стекло sill_h..head_h, перемычка выше.
ROOM_LABELS_RU = {
    "living_room": "Гостиная", "bedroom": "Спальня", "kitchen": "Кухня", "bathroom": "Санузел",
    "corridor": "Коридор", "balcony": "Балкон", "storage": "Кладовая",
}

DOOR_CLEAR_WIDTH_M = 0.85  # типичный дверной проём в свету — масштаб по дверям
DOOR_HEAD_M = 2.10        # высота дверного проёма (низ перемычки)
WINDOW_SILL_M = 0.80      # высота подоконника
WINDOW_HEAD_M = 2.10      # верх окна (низ перемычки окна)
WINDOW_WIDTH_MAX_M = 3.6  # ограничение ширины окна (от выбросов детекта)

# Замер площади пола ПО ИЗОБРАЖЕНИЮ плана — для калибровки масштаба из введённой
# площади (надёжнее шумной YOLO-геометрии: пол на картинке = ровно то, что юзер
# вводит — сумма площадей комнат). Заливаем фон по цвету от углов (стоп на стенах
# И на более светлом полу), крупнейший НЕ-фон регион = квартира, пол = он − стены.
FLOOR_FLOOD_TOL = 18       # допуск цвета заливки фона
FLOOR_WALL_THR = 120       # темнее этого = стена (исключаем из площади пола)
FLOOR_MIN_FRAME_FRAC = 0.10  # квартира должна занять >10% кадра, иначе не уверены
FLOOR_MIN_FLOOR_FRAC = 0.55  # пол >55% квартиры, иначе заливка утекла (пол≈фон)


def _plain(obj):
    """Рекурсивно привести numpy-скаляры и массивы к обычным типам Python."""
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return _plain(obj.tolist())
    if isinstance(obj, np.generic):
        return obj.item()
    return obj


class ParsingPipeline:
    def __init__(self):
        self.preprocessor = Preprocessor()
        self.wall_detector = WallDetector()
        self.room_detector = RoomDetector()
        self.scale_estimator = ScaleEstimator()

    def run(self, file_path, progress_callback=None):
        method = "unknown"

        # Step 1: Preprocess
        if progress_callback:
            progress_callback("preprocessing", 10)
        preprocessed = self.preprocessor.process(file_path)
        # OpenCV-детекторы работают на препроцессированной копии (ширина 1500),
        # YOLO — на оригинале. Всё приводим к пикселям оригинала (см. coords.py).
        to_orig = 1.0 / float(preprocessed.get("scale_factor") or 1.0)

        # Step 2: YOLO-SEG or OpenCV
        yolo_result = None
        if yolo_seg_detector.is_available():
            logger.info(f"=== YOLO-SEG Pipeline: {file_path} ===")
            if progress_callback:
                progress_callback("yolo_seg_detecting", 30)

            yolo_result = yolo_seg_detector.detect(file_path)
            walls = yolo_result["walls"]
            doors = yolo_result["doors"]
            windows = yolo_result["windows"]
            method = "yolo_seg"

            logger.info(f"YOLO-SEG: {len(walls)} walls, {len(doors)} doors, {len(windows)} windows")

            if not (walls or doors or windows):
                # YOLO не увидел ничего похожего на план — ни стен, ни проёмов.
                # Добирать стены OpenCV тут НЕЛЬЗЯ: он дополняет слабый результат,
                # но на шумной картинке «находит» десятки ложных линий (проверено:
                # 62 компоненты на мусорном изображении), и пользователь получил бы
                # план из мусора. Пустой результат → задача failed с причиной.
                logger.info("YOLO-SEG found nothing plan-like — not a floor plan")
                return {
                    "rooms": [], "walls": [], "render_walls": [], "openings": [],
                    "doors": [], "windows": [], "labels": [], "scale": None,
                    "method": method,
                }

            if len(walls) < 3:
                logger.info("YOLO-SEG found < 3 walls, adding OpenCV walls...")
                if progress_callback:
                    progress_callback("opencv_supplement", 45)
                cv_walls = [scale_wall(w, to_orig) for w in self.wall_detector.detect(preprocessed)]
                for cv_w in cv_walls:
                    if not self._wall_overlaps(cv_w, walls):
                        walls.append(cv_w)
                method = "yolo_seg+opencv"

        else:
            logger.info(f"=== OpenCV Pipeline: {file_path} ===")
            if progress_callback:
                progress_callback("detecting_walls", 30)
            # двери ищем по разрывам в том же пространстве, где найдены стены
            # (пороги _detect_doors_from_gaps подобраны под него), потом приводим
            walls_proc = self.wall_detector.detect(preprocessed)
            doors_proc = self._detect_doors_from_gaps(walls_proc)
            walls = [scale_wall(w, to_orig) for w in walls_proc]
            doors = [scale_opening(d, to_orig) for d in doors_proc]
            windows = []
            method = "opencv"

        # Оригинал плана — для геометрии по изображению, ИИ-судьи и замеров.
        # YOLO-координаты в системе оригинала, поэтому всё меряем на нём.
        orig_bgr = cv2.imread(file_path)
        orig_gray = cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2GRAY) if orig_bgr is not None else None

        # Step 2.2: геометрия по ИЗОБРАЖЕНИЮ. YOLO говорит, где стены и какого типа
        # проём, а положение, концы и толщину снимаем с самого чертежа (см.
        # image_walls / plan_geometry). Если чертёж не поддался — остаёмся на
        # стенах YOLO: результат будет грубее, но парсинг не падает.
        geometry = {"source": "yolo"}
        if yolo_result is not None and orig_bgr is not None:
            if progress_callback:
                progress_callback("image_geometry", 45)
            try:
                geo, ginfo = plan_geometry.assemble(orig_bgr, yolo_result["raw"], walls)
            except Exception as e:
                logger.exception("image geometry crashed")
                geo, ginfo = None, {"reason": f"{type(e).__name__}: {e}"}
            if geo:
                walls, doors, windows = geo["walls"], geo["doors"], geo["windows"]
                geometry = {"source": "image", "style": "filled" if ginfo.get("filled") else "outline",
                            "coverage": ginfo.get("coverage")}
                method = "yolo_seg+image"
            else:
                geometry["reason"] = ginfo.get("reason")
            logger.info(f"Image geometry: {geometry}")
        measured = geometry["source"] == "image"

        if not measured:
            for i, w in enumerate(walls):
                w["id"] = f"wall_{i + 1}"

        # Не план: YOLO «находит стены» и на посторонних картинках, но у плана они
        # образуют прямоугольную сетку. Отдаём пустой результат — задача завершится
        # честной ошибкой «не похоже на план», а не квартирой из мусора.
        if yolo_result is not None and not plan_geometry.looks_like_plan(walls):
            logger.info(f"Not a floor plan: ortho share {plan_geometry.ortho_share(walls):.2f}, walls {len(walls)}")
            return {
                "rooms": [], "walls": [], "render_walls": [], "openings": [],
                "doors": [], "windows": [], "labels": [], "scale": None,
                "method": method, "geometry": dict(geometry, reason="стены не образуют план"),
            }

        # Step 2.5: ИИ-судья (вердикты по детекциям, проверенные по изображению).
        # До комнат — чтобы комнаты строились по исправленным стенам. Любой отказ
        # ИИ не ломает парсинг: результат YOLO остаётся как есть.
        # Судья нужен только на запасном пути (стены YOLO): он отсеивает ложные
        # стены и дубли проёмов. Когда геометрия снята с изображения, это уже
        # сделано самим чертежом — стена есть там, где она нарисована, проём там,
        # где разрыв, — и платный запрос на 5-45 секунд ничего бы не добавил.
        ai_review = None
        if settings.AI_REVIEW_ENABLED and not measured:
            if progress_callback:
                progress_callback("ai_review", 50)
            try:
                walls, doors, windows, ai_review = get_ai_reviewer().review(orig_bgr, walls, doors, windows)
            except Exception as e:
                logger.exception("AI review crashed")
                ai_review = {"status": "error", "reason": f"{type(e).__name__}: {e}"}
            if ai_review.get("status") == "ok" and ai_review["summary"]["applied"]:
                method += "+ai_review"

        # Step 3: Detect rooms
        if progress_callback:
            progress_callback("detecting_rooms", 60)
        rooms = self._vector_rooms(walls) if measured else []
        if not rooms:
            # стены не замкнулись (или старый путь) — прежний растровый детектор
            rooms = self.room_detector.detect(preprocessed, walls)

        # Step 4: Labels
        labels = []
        for room in rooms:
            poly = room.get("polygon", [])
            if poly:
                cx = sum(p[0] for p in poly) // len(poly)
                cy = sum(p[1] for p in poly) // len(poly)
                labels.append({"text": room["label"], "position": [cx, cy]})

        # Step 5: Scale
        if progress_callback:
            progress_callback("estimating_scale", 80)
        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)

        # Step 6: Areas
        if scale and rooms:
            ppm = scale.get("pixels_per_meter", 100)
            for room in rooms:
                apx = room.get("area_px", 0)
                if apx > 0 and ppm > 0:
                    room["area_sqm"] = round(apx / (ppm * ppm), 1)
                    if room["area_sqm"] < 0.5:
                        room["area_sqm"] = round(apx / 10000, 1)
                room.pop("area_px", None)

        

        # Уточняем проёмы по РЕАЛЬНОМУ разрыву стены в изображении (ДО нормализации,
        # в координатах оригинала): убирает лишний вырез и смещение от шумной
        # YOLO-ширины; проём точно совпадает с чертежом и не лезет на соседнюю стену.
        try:
            self._refine_openings_from_image(orig_gray, walls, doors, windows)
        except Exception as e:
            logger.warning(f"opening refine failed: {e}")

        # Step 7: Normalize
        if progress_callback:
            progress_callback("normalizing", 95)
        walls, rooms, doors, windows, labels, sc, tx = self._normalize(
            walls, rooms, doors, windows, labels, preprocessed["processed_size"], precise=measured
        )
        # как лечь исходной картинке под план в редакторе: x_норм = x_ориг·scale + dx
        dx, dy = tx(0.0, 0.0)
        geometry["norm"] = {"scale": round(sc, 6), "dx": round(float(dx), 2), "dy": round(float(dy), 2)}
        if orig_bgr is not None:
            geometry["image_size"] = [int(orig_bgr.shape[1]), int(orig_bgr.shape[0])]
        if ai_review:
            ai_review = transform_audit(ai_review, tx, sc)

        # Площадь пола по ИЗОБРАЖЕНИЮ (для калибровки масштаба из площади на
        # Confirm). floor_px_orig в пикселях оригинала → в нормализованное × sc².
        # Если метод не уверен — на Confirm фолбэк (контур × поправка) + плашка 3D.
        try:
            floor_px_orig, floor_ok = self._measure_floor_px(orig_bgr) if orig_bgr is not None else (0.0, False)
            floor_px_norm = floor_px_orig * (sc * sc)
        except Exception as e:
            logger.warning(f"floor measure step failed: {e}")
            floor_px_norm, floor_ok = 0.0, False
        if scale is None:
            scale = {}
        scale["floor_px"] = round(floor_px_norm, 1)
        scale["floor_confident"] = bool(floor_ok)

        if measured:
            # Масштаб по дверям: проём в свету стандартен (~0.85 м), а его ширина
            # теперь снята с чертежа точно. Прежняя оценка «комната ≈ 5 м» врала
            # в 1.6-3 раза. Площадь, введённая на Confirm, по-прежнему точнее.
            ppm_doors = self._ppm_from_doors(doors)
            if ppm_doors:
                scale.update(pixels_per_meter=ppm_doors, unit="m", estimated=True, scale_method="doors")
            ppm_now = scale.get("pixels_per_meter")
            for room in rooms:
                a = plan_render.Polygon(room["polygon"]).area if len(room["polygon"]) >= 3 else 0.0
                room["area_sqm"] = round(a / (ppm_now * ppm_now), 1) if ppm_now else 0
        else:
            # ✅ Регуляризация: снап координат к сетке → ровные стыки и углы
            # (стены по изображению уже ровные и сведены в узлы)
            walls = self._regularize_walls(walls)

        # ✅ Строим polygon
        walls = self._build_wall_polygons(walls)

        # ✅ Union стен → монолитные контуры с чистыми углами + проёмы дверей
        # толщина стен — от реального масштаба (ppm), не от пикселей
        ppm = (scale or {}).get("pixels_per_meter") if scale else None
        render_walls, openings = self._build_render_walls(walls, doors, windows, ppm, measured=measured)

        result = {
            "rooms": rooms,
            "walls": walls,
            "render_walls": render_walls,
            "openings": openings,
            "doors": doors,
            "windows": windows,
            "labels": labels,
            "scale": scale,
            "method": method,
            "geometry": geometry,
        }
        if ai_review is not None:
            result["ai_review"] = ai_review

        # Результат уходит в JSON-колонку БД: числа и флаги numpy (np.float64,
        # np.bool_) json не сериализует — сохранение падало (поймано на копии БД).
        result = _plain(result)

        logger.info(
            f"=== RESULT ({method}): "
            f"{len(rooms)} rooms, {len(walls)} walls, "
            f"{len(doors)} doors, {len(windows)} windows ==="
        )
        return result

    

    



    def _regularize_walls(self, walls, tol=12):
        """
        Регуляризация стен: снап X и Y координат к общим линиям.
        Стены, что должны лежать на одной оси, но стоят со смещением
        (напр. y=423 и y=430), подтягиваются к единому значению.
        Убирает ступеньки/джоги в стыках → ровные углы.
        Стены строго по осям, поэтому снап обеих координат безопасен.
        """
        if not walls:
            return walls

        def cluster(vals):
            vals = sorted(set(vals))
            if not vals:
                return {}
            groups = [[vals[0]]]
            for v in vals[1:]:
                if v - groups[-1][-1] <= tol:
                    groups[-1].append(v)
                else:
                    groups.append([v])
            m = {}
            for g in groups:
                rep = int(round(sum(g) / len(g)))
                for v in g:
                    m[v] = rep
            return m

        xs = [c for w in walls for c in (w["start"][0], w["end"][0])]
        ys = [c for w in walls for c in (w["start"][1], w["end"][1])]
        mx = cluster(xs)
        my = cluster(ys)

        out = []
        for w in walls:
            w2 = dict(w)
            w2["start"] = [mx[w["start"][0]], my[w["start"][1]]]
            w2["end"] = [mx[w["end"][0]], my[w["end"][1]]]
            # выродившиеся (нулевая длина после снапа) — пропускаем
            if w2["start"] == w2["end"]:
                continue
            out.append(w2)
        return out

    def _build_wall_polygons(self, walls):
        """
        Строит 2D polygon для каждой стены
        на основе centerline + thickness.
        Чистка углов делается позже в _build_render_walls (morphological
        closing), поэтому здесь концы НЕ продлеваем — иначе на Т-стыках
        и свободных концах появляются выступы.
        """
        result = []

        for w in walls:
            x1, y1 = w["start"]
            x2, y2 = w["end"]
            t = w.get("thickness", 10)

            dx = x2 - x1
            dy = y2 - y1
            length = math.hypot(dx, dy)

            if length == 0:
                continue

            # перпендикуляр
            nx = -dy / length
            ny =  dx / length
            offset = t / 2

            p1 = [x1 + nx * offset, y1 + ny * offset]
            p2 = [x1 - nx * offset, y1 - ny * offset]
            p3 = [x2 - nx * offset, y2 - ny * offset]
            p4 = [x2 + nx * offset, y2 + ny * offset]

            w_new = dict(w)
            w_new["polygon"] = [
                [int(p1[0]), int(p1[1])],
                [int(p2[0]), int(p2[1])],
                [int(p3[0]), int(p3[1])],
                [int(p4[0]), int(p4[1])]
            ]

            result.append(w_new)

        return result

    def _footprint_area_px(self, walls, bridge=30):
        """
        Площадь квартиры по ВНЕШНЕМУ контуру стен — для калибровки масштаба из
        введённой пользователем площади. НЕ зависит от детекции комнат (она
        неполная и завышает/занижает масштаб): берём только стены.

        Метод (устойчив, проверено — площадь не пляшет от bridge=20..50):
        буферизуем сеть центральных линий стен (перемычка `bridge` сшивает
        разрывы детекции) → заполняем внутренние дыры (комнаты) → снимаем
        кольцо буфера эрозией. Получаем контур по осям наружных стен, который
        повторяет реальные границы квартиры, включая ВОГНУТЫЕ углы (Г-форму).
        Берём крупнейший контур — висячие фрагменты стен игнорируются.

        Возвращает площадь в пикселях² (0.0 если стен нет/не сошлось).
        """
        lines = []
        for w in walls:
            s, e = w.get("start"), w.get("end")
            if s and e and list(s) != list(e):
                try:
                    lines.append(LineString([tuple(s), tuple(e)]))
                except Exception:
                    pass
        if not lines:
            return 0.0

        def _largest(g):
            if isinstance(g, Polygon):
                return g
            polys = [x for x in getattr(g, "geoms", []) if isinstance(x, Polygon)]
            return max(polys, key=lambda x: x.area) if polys else None

        try:
            blob = unary_union(lines).buffer(bridge, join_style=2)
            big = _largest(blob)
            if big is None:
                return 0.0
            filled = Polygon(big.exterior)              # залить дыры-комнаты
            eroded = _largest(filled.buffer(-bridge, join_style=2))  # снять кольцо
            return eroded.area if eroded else 0.0
        except Exception as e:
            logger.warning(f"footprint area failed: {e}")
            return 0.0

    def _measure_floor_px(self, img_bgr):
        """
        Площадь пола квартиры по ИЗОБРАЖЕНИЮ плана (в пикселях оригинала).
        Возвращает (floor_px, confident).

        Фон вокруг квартиры заливаем по цвету от 4 углов: заливка стоит на стенах
        И на более светлом полу (порог цвета) — поэтому НЕ протекает в квартиру
        даже через дверные/оконные разрывы стен. Крупнейший НЕ-залитый регион =
        квартира (пол+стены); пол = он минус тёмные пиксели стен. Это ровно то,
        что вводит пользователь (сумма площадей комнат), поэтому масштаб из такой
        площади не имеет систематического сдвига.

        confident=False, когда метод не сработал (пол того же оттенка, что фон →
        заливка протекла): тогда выше делается фолбэк (контур стен × поправка).
        Координаты — в пикселях ОРИГИНАЛА (как YOLO-стены), наверху переводим в
        нормализованное пространство множителем sc².
        """
        try:
            g = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
            H, W = g.shape
            mask = np.zeros((H + 2, W + 2), np.uint8)
            ff = g.copy()
            for seed in [(0, 0), (W - 1, 0), (0, H - 1), (W - 1, H - 1)]:
                cv2.floodFill(
                    ff, mask, seed, 255,
                    loDiff=FLOOR_FLOOD_TOL, upDiff=FLOOR_FLOOD_TOL,
                    flags=cv2.FLOODFILL_FIXED_RANGE | cv2.FLOODFILL_MASK_ONLY | (255 << 8),
                )
            exterior = mask[1:-1, 1:-1] > 0
            inside = (~exterior).astype(np.uint8)
            n, lab, stats, _ = cv2.connectedComponentsWithStats(inside, 8)
            if n <= 1:
                return 0.0, False
            big = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
            flat = lab == big                      # квартира целиком (пол+стены)
            floor = flat & (g >= FLOOR_WALL_THR)   # пол без стен
            floor_px = float(floor.sum())
            flat_px = float(flat.sum())
            frame = float(H * W)
            confident = (
                flat_px / frame > FLOOR_MIN_FRAME_FRAC
                and floor_px / max(flat_px, 1.0) > FLOOR_MIN_FLOOR_FRAC
            )
            return floor_px, bool(confident)
        except Exception as e:
            logger.warning(f"floor measure failed: {e}")
            return 0.0, False

    @staticmethod
    def _bridge_gaps(mask, bridge):
        """
        Заполняет КОРОТКИЕ закрытые промежутки (<=bridge) между открытыми
        участками. Нужно для окон: остекление разбито ИМПОСТАМИ (тонкие тёмные
        перемычки 1-3 px), из-за которых один проём читался как несколько
        створок. Реальный простенок между окнами на порядок толще и не сшивается.
        Промежутки на краях (не между открытыми участками) не трогаем.
        """
        if bridge <= 0 or mask.size == 0:
            return mask
        out = mask.copy()
        n = len(out)
        i = 0
        while i < n:
            if out[i]:
                i += 1
                continue
            j = i
            while j < n and not out[j]:
                j += 1
            if i > 0 and j < n and (j - i) <= bridge:
                out[i:j] = True
            i = j
        return out

    def _refine_openings_from_image(self, gray, walls, doors, windows,
                                    open_thr=0.45, dark_val=120):
        """
        Уточняет позицию и ширину проёмов по ИЗОБРАЖЕНИЮ плана — корневой источник
        истины (сам чертёж точнее шумной YOLO-ширины бокса, куда попадает дуга
        двери). Дверь = разрыв в стене, окно = светлая секция с тонкими линиями —
        оба СВЕТЛЕЕ сплошной стены. Ставим position в центр найденного участка,
        width = его длину, snapped=True.

        ДВА РЕЖИМА — по физике объекта:
        * ДВЕРЬ — один короткий разрыв. Ищем ТОЛЬКО в окрестности детекции
          (±YOLO_w/2+запас). Без этого ограничения снап расползался по тонким
          внутренним стенам и вырезал их целиком (были «двери» по 4 м).
        * ОКНО — длинное остекление, разбитое ИМПОСТАМИ. Сканируем ВСЮ стену и
          сшиваем микро-разрывы (bridge ~ полтолщины стены), иначе вырезалась
          одна створка вместо всего окна (замерено: импосты 1-3 px, реальные
          простенки 91-153 px — разница на два порядка).

        Валидация: участок ограничен стеной, не длиннее разумного (доля стены и
        кратность детект-ширины). Иначе snapped=False → прежняя логика (3 класса
        дверей / детект-ширина окна). Координаты ОРИГИНАЛА (как YOLO).
        """
        if gray is None or not walls:
            return
        H, W = gray.shape
        MAX_WALL_FRAC = 0.9   # проём не может занимать почти всю стену
        MAX_WIN_FACTOR = 5.0  # окно не шире 5x детекта — страховка от расползания
        # Порог сшивки импостов. Замерено: импосты 1-3 px, реальные простенки
        # 9 / 51 / 91 / 153 px — разделяет ДЛИНА, а не темнота (диапазоны
        # «темноты» у импоста и простенка пересекаются: 0.48-0.76 против 0.71-0.97).
        # Толщину стены от YOLO брать НЕЛЬЗЯ — она завышена (20 px = 0.7 м на одном
        # плане и 0.37 м на другом). Привязываем к разрешению кадра: ~0.1 м в обоих
        # случаях → импост сшивается, простенок 0.4 м сохраняется.
        bridge_px = max(3, min(10, int(round(min(H, W) * 0.005))))

        items = ([("door", o) for o in (doors or [])] +
                 [("window", o) for o in (windows or [])])
        for typ, op in items:
            pos = op.get("position")
            if not pos or op.get("snapped"):
                continue                      # уже снят с разрыва стены (plan_geometry)
            yolo_w = max(int(op.get("width", 40)), 8)
            # ближайшая стена + проекция центра проёма на её ось
            best = None
            for w in walls:
                ax, ay = w["start"]; bx, by = w["end"]
                dx, dy = bx - ax, by - ay
                l2 = dx * dx + dy * dy
                if l2 == 0:
                    continue
                t = max(0.0, min(1.0, ((pos[0]-ax)*dx + (pos[1]-ay)*dy) / l2))
                projx, projy = ax + t*dx, ay + t*dy
                dist = math.hypot(pos[0]-projx, pos[1]-projy)
                if best is None or dist < best[0]:
                    best = (dist, w, projx, projy)
            if best is None:
                continue
            _, w, projx, projy = best
            ax, ay = w["start"]; bx, by = w["end"]
            is_h = abs(by - ay) < abs(bx - ax)
            thick = int(max(w.get("thickness", 10), 6))
            half = thick // 2 + 2
            if is_h:
                fixed = int(round((ay + by) / 2))
                wlo, whi = int(min(ax, bx)), int(max(ax, bx)); c = int(round(projx))
            else:
                fixed = int(round((ax + bx) / 2))
                wlo, whi = int(min(ay, by)), int(max(ay, by)); c = int(round(projy))
            if whi - wlo < 6:
                continue
            # диапазон сканирования: дверь — окрестность детекции, окно — вся стена
            if typ == "door":
                search = yolo_w // 2 + int(max(6, 0.3 * yolo_w))
                lo = max(wlo, c - search); hi = min(whi, c + search)
            else:
                lo, hi = wlo, whi
            if hi - lo < 6:
                continue
            # доля тёмных в поперечной полосе → открыто/стена
            n = hi - lo + 1
            opn = np.empty(n, dtype=bool)
            for k, i in enumerate(range(lo, hi + 1)):
                if is_h:
                    strip = gray[max(0, fixed-half):fixed+half+1, min(max(i, 0), W-1)]
                else:
                    strip = gray[min(max(i, 0), H-1), max(0, fixed-half):fixed+half+1]
                opn[k] = (float(np.mean(strip < dark_val)) < open_thr) if strip.size else False
            # сшить импосты (окно) / мелкий шум (дверь)
            opn = self._bridge_gaps(opn, bridge_px if typ == "window" else 3)
            ci = max(0, min(n-1, c - lo))
            if not opn[ci]:
                idxs = np.where(opn)[0]
                if len(idxs) == 0:
                    continue
                ci = int(idxs[np.argmin(np.abs(idxs - ci))])
            l = ci
            while l > 0 and opn[l-1]:
                l -= 1
            r = ci
            while r < n - 1 and opn[r+1]:
                r += 1
            run = r - l + 1
            if run < 6:
                continue
            if l == 0 and r == n - 1:
                continue  # сплошной стены рядом нет → это не проём
            if typ == "window":
                # окно должно упираться в стену с ОБЕИХ сторон и быть вменяемым
                if l == 0 or r == n - 1:
                    continue
                if run > MAX_WALL_FRAC * (whi - wlo + 1):
                    continue
                if run > MAX_WIN_FACTOR * yolo_w:
                    continue
            mid = (l + r) / 2.0 + lo
            if is_h:
                op["position"] = [int(round(mid)), fixed]
            else:
                op["position"] = [fixed, int(round(mid))]
            op["width"] = int(run)
            op["snapped"] = True

    def _vector_rooms(self, walls):
        """
        Комнаты как куски свободного места между стенами (проёмы закрыты). Точные
        полигоны вместо прежних «коробок» растрового детектора; пересчитываются
        из стен после любой правки. Тип — грубая догадка по доле площади.
        """
        if not walls:
            return []
        halves = sorted(max(float(w.get("thickness") or 0), WALL_THICKNESS_MIN_PX) / 2 for w in walls)
        med = halves[len(halves) // 2]
        try:
            polys = plan_render.free_space_rooms(
                walls, lambda w: max(float(w.get("thickness") or 0), WALL_THICKNESS_MIN_PX) / 2,
                min_area=(8 * med) ** 2, min_inradius=4 * med, seal=2 * med)
        except Exception as e:
            logger.warning(f"vector rooms failed: {e}")
            return []
        total = sum(g.area for g in polys) or 1.0
        polys.sort(key=lambda g: -g.area)
        rooms = []
        for i, g in enumerate(polys):
            share = g.area / total
            minx, miny, maxx, maxy = g.bounds
            aspect = max(maxx - minx, maxy - miny) / max(min(maxx - minx, maxy - miny), 1.0)
            if i == 0 and len(polys) > 1:
                typ = "living_room"
            elif share < 0.03:
                typ = "storage"                     # ниша, шахта, кладовка
            elif share < 0.09:
                typ = "corridor" if aspect > 2.2 else "bathroom"
            elif share < 0.16:
                typ = "kitchen"
            else:
                typ = "bedroom"
            rooms.append({
                "id": f"room_{i + 1}", "type": typ, "label": ROOM_LABELS_RU.get(typ, typ),
                "polygon": [[round(x, 2), round(y, 2)] for x, y in list(g.exterior.coords)[:-1]],
                "area_sqm": 0, "area_px": float(g.area),
            })
        return rooms

    def _ppm_from_doors(self, doors):
        """Пикселей на метр по дверям, снятым с разрыва стены. None — дверей нет."""
        widths = sorted(float(d["width"]) for d in (doors or []) if d.get("snapped") and d.get("width"))
        if not widths:
            return None
        return round(widths[len(widths) // 2] / DOOR_CLEAR_WIDTH_M, 2)

    def _half_of(self, wall):
        return max(float(wall.get("thickness") or 0), WALL_THICKNESS_MIN_PX) / 2.0

    def _build_render_walls(self, walls, doors=None, windows=None, ppm=None, measured=False):
        """
        measured=True — стены с реальной толщиной (геометрия по изображению):
        у каждой своя толщина, узлы достраиваются (см. plan_render). Ниже —
        прежний путь для стен YOLO и старых проектов: одна толщина от масштаба.
        """
        if measured:
            def width_for(typ, op):
                raw = float(op.get("width", 80))
                if op.get("snapped"):
                    return raw
                if typ == "door":
                    return self._standard_door_width(raw, ppm)
                return min(raw, WINDOW_WIDTH_MAX_M * ppm) if ppm and ppm > 0 else raw

            return plan_render.build_render(
                walls, doors, windows, self._half_of, width_for,
                {"door": (0.0, DOOR_HEAD_M), "window": (WINDOW_SILL_M, WINDOW_HEAD_M)})
        return self._build_render_walls_uniform(walls, doors, windows, ppm)

    def _build_render_walls_uniform(self, walls, doors=None, windows=None, ppm=None):
        """
        Строит монолитный контур стен через БУФЕР СЕТИ центральных линий.

        Вместо объединения отдельных прямоугольников (что даёт выемки/ступеньки
        на стыках по центрам) — собираем все центральные линии в единую сеть,
        объединяем (unary_union связывает их в общих узлах) и буферизуем одним
        вызовом: cap_style=flat (свободные концы ровные, без выступов),
        join_style=mitre (углы и Т-стыки заполняются чисто). Толщина единая.
        Это стандартный метод реконструкции стен из плана — даёт ровные углы.

        Толщина стен задаётся в РЕАЛЬНЫХ метрах (WALL_THICKNESS_M) и переводится
        в пиксели через ppm — так стены одинаково реалистичны на квартирах
        любого размера (большие перестают быть слишком толстыми).

        Если переданы doors — вырезает дверные проёмы (сквозные дыры на всю
        высоту = проход) через _cut_openings.
        """
        lines = []
        for w in walls:
            s = w.get("start")
            e = w.get("end")
            if not s or not e or list(s) == list(e):
                continue
            try:
                lines.append(LineString([tuple(s), tuple(e)]))
            except Exception as ex:
                logger.warning(f"Skip wall line: {ex}")

        if not lines:
            return [], []

        # толщина в пикселях = реальная толщина (м) × ppm; если ppm нет —
        # запасной вариант: медиана детектированных толщин
        if ppm and ppm > 0:
            half = max(WALL_THICKNESS_M * ppm, WALL_THICKNESS_MIN_PX) / 2
        else:
            thicks = [w.get("thickness", 12) for w in walls] or [12]
            half = statistics.median(thicks) / 2
            if half <= 0:
                half = 6

        try:
            # linemerge сливает связанные отрезки в непрерывные полилинии:
            # общие вершины становятся ВНУТРЕННИМИ (mitre-заполнение угла),
            # flat-колпачки остаются только на свободных концах. Без него
            # unary_union держит отрезки раздельно → колпачок в каждом углу
            # → ступенька в полтолщины на L-стыках.
            net = linemerge(unary_union(lines))
            merged = net.buffer(half, cap_style=2, join_style=2)
        except Exception as e:
            logger.warning(f"network buffer failed: {e}")
            return [], []

        if merged.is_empty:
            return [], []

        # ✅ Вырезаем дверные проёмы; openings — метаданные для перемычек в 3D
        openings = []
        if doors or windows:
            try:
                merged, openings = self._cut_openings(merged, walls, doors, windows, half, ppm)
            except Exception as e:
                logger.warning(f"cut openings failed: {e}")

        # difference может вернуть Polygon / MultiPolygon / GeometryCollection —
        # достаём только полигоны
        if isinstance(merged, Polygon):
            geoms = [merged]
        elif isinstance(merged, MultiPolygon):
            geoms = list(merged.geoms)
        elif hasattr(merged, "geoms"):
            geoms = [g for g in merged.geoms if isinstance(g, Polygon)]
        else:
            return [], openings

        # Отбрасываем крошечные осколки (артефакты резки у стыков), НО только
        # настоящие блобы — малые И по площади, И по длинной стороне. Тонкий
        # простенок между двумя близкими проёмами мал по площади, но ВЫТЯНУТ
        # (длинная сторона = длина простенка ≫ толщины) — его НЕ трогаем.
        # Раньше фильтр был только по площади (3·толщина²) и удалял простенки
        # короче ~3 толщин (~0.45 м): между близкими окнами пропадала стена,
        # т.к. сквозной вырез делает короткий простенок изолированным полигоном.
        # Порог завязан на толщину стены → работает на ЛЮБОМ плане.
        min_area = (2 * half) ** 2 * 3
        min_long = 2 * half * 1.5  # ниже этого по длинной стороне — точно мусор

        render = []
        idx = 0
        for g in geoms:
            if g.is_empty:
                continue
            minx, miny, maxx, maxy = g.bounds
            longside = max(maxx - minx, maxy - miny)
            if g.area < min_area and longside < min_long:
                continue
            idx += 1
            # float (не int!): край стены и перемычка проёма берут ОДНО и то же
            # точное число → нет щели/смещения от округления. round(2) — для
            # компактного JSON, точности 0.01px с запасом.
            exterior = [[round(x, 2), round(y, 2)] for x, y in g.exterior.coords[:-1]]
            interiors = []
            for ring in g.interiors:
                hole = [[round(x, 2), round(y, 2)] for x, y in ring.coords[:-1]]
                if len(hole) >= 3:
                    interiors.append(hole)
            render.append({
                "id": f"render_wall_{idx}",
                "polygon": exterior,
                "holes": interiors,
            })
        return render, openings

    def _standard_door_width(self, width_px, ppm):
        """
        Подменяет шумную/раздутую ширину двери от YOLO на одну из 3 стандартных
        (маленькая / средняя / большая) по двум порогам. Классификация по
        детект-ширине в метрах (width/ppm), результат — в ПИКСЕЛЯХ (для выреза).
        Если ppm нет — оставляем детект как есть.
        """
        if not ppm or ppm <= 0:
            return width_px
        w_m = width_px / ppm
        if w_m < DOOR_THRESH_SMALL_MED:
            std_m = DOOR_WIDTH_SMALL
        elif w_m < DOOR_THRESH_MED_LARGE:
            std_m = DOOR_WIDTH_MEDIUM
        else:
            std_m = DOOR_WIDTH_LARGE
        return std_m * ppm

    def _cut_openings(self, band, walls, doors, windows, half, ppm=None, max_perp=70):
        """
        Вырезает проёмы (двери И окна) из контура стен. Возвращает (band, openings),
        где openings — единые записи {polygon, holes, type, sill_h, head_h} для 3D.

        Для каждого проёма: снап к ближайшей стене (ориентация ОТ стены, не от
        is_horizontal — флаг YOLO врёт; штраф за близость к концу стены), стандарт
        ширины (дверь — 3 класса; окно — детект с ограничением), зажатие внутри
        пролёта (углы целы), вырез box. polygon проёма = band ∩ box — ровно кусок
        стены, поэтому грани совпадают со стеной ПО ПОСТРОЕНИЮ.

        Высоты (единая модель): дверь sill_h=0, head_h=DOOR_HEAD (снизу проход,
        сверху перемычка); окно sill_h=WINDOW_SILL, head_h=WINDOW_HEAD (подоконник
        снизу, стекло в середине, перемычка сверху).
        """
        items = ([("door", op) for op in (doors or [])] +
                 [("window", op) for op in (windows or [])])
        if not items:
            return band, []

        depth = 2 * half + 8       # гарантированно сквозь стену
        corner_margin = half + 4   # отступ проёма от концов стены — углы целы

        def pt_seg(p, a, b):
            px, py = p
            ax, ay = a
            bx, by = b
            dx, dy = bx - ax, by - ay
            l2 = dx * dx + dy * dy
            if l2 == 0:
                return math.hypot(px - ax, py - ay), 0.0, (ax, ay)
            t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / l2))
            return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t, (ax + t * dx, ay + t * dy)

        def width_for(typ, op):
            raw_px = op.get("width", 80)
            # проём уточнён по изображению → берём ТОЧНУЮ ширину реального разрыва
            # (совпадает с чертежом, без 3-классовой аппроксимации/раздутого детекта)
            if op.get("snapped"):
                return raw_px
            if typ == "door":
                return self._standard_door_width(raw_px, ppm)
            # окно: детект (привязка хорошая), но не шире WINDOW_WIDTH_MAX
            if ppm and ppm > 0:
                return min(raw_px, WINDOW_WIDTH_MAX_M * ppm)
            return raw_px

        records = []  # (cut_box, type, sill_h, head_h)
        for typ, op in items:
            pos = op.get("position")
            if not pos:
                continue
            best = None  # (score, dist, proj, wall)
            for w in walls:
                dist, t, proj = pt_seg(pos, w["start"], w["end"])
                centrality = min(t, 1.0 - t)
                score = dist + 30.0 * (1.0 - 2.0 * centrality)
                if best is None or score < best[0]:
                    best = (score, dist, proj, w)
            if best is None or best[1] > max_perp:
                continue
            _, _, (cx, cy), w = best
            is_h = (w["start"][1] == w["end"][1])  # ориентация ОТ стены
            width = width_for(typ, op)
            if is_h:   # горизонтальная стена → проём вдоль X
                wlo = min(w["start"][0], w["end"][0])
                whi = max(w["start"][0], w["end"][0])
                lo = max(cx - width / 2, wlo + corner_margin)
                hi = min(cx + width / 2, whi - corner_margin)
                if hi <= lo:
                    continue
                cbox = box(lo, cy - depth / 2, hi, cy + depth / 2)
            else:      # вертикальная стена → проём вдоль Y
                wlo = min(w["start"][1], w["end"][1])
                whi = max(w["start"][1], w["end"][1])
                lo = max(cy - width / 2, wlo + corner_margin)
                hi = min(cy + width / 2, whi - corner_margin)
                if hi <= lo:
                    continue
                cbox = box(cx - depth / 2, lo, cx + depth / 2, hi)

            if typ == "door":
                sill_h, head_h = 0.0, DOOR_HEAD_M
            else:
                sill_h, head_h = WINDOW_SILL_M, WINDOW_HEAD_M
            records.append((cbox, typ, sill_h, head_h))

        # 1) Дедуп дублей детекции ОДНОГО типа: YOLO иногда выдаёт один и тот же
        # проём дважды (немного смещённые боксы) → перекрывающиеся вырезы и
        # рваный простенок. Схлопываем перекрытые более чем на половину площади
        # меньшего, оставляя больший. Реальные соседние проёмы не перекрываются.
        deduped = []
        for rec in records:
            cbox, typ = rec[0], rec[1]
            dup_idx = -1
            for k, ex in enumerate(deduped):
                if ex[1] != typ:
                    continue
                inter = cbox.intersection(ex[0]).area
                base = min(cbox.area, ex[0].area)
                if base > 0 and inter / base > 0.5:
                    dup_idx = k
                    break
            if dup_idx >= 0:
                if cbox.area > deduped[dup_idx][0].area:
                    deduped[dup_idx] = rec
            else:
                deduped.append(rec)

        # 2) Дверь и окно в ОДНОМ остеклённом блоке (балконный узел: дверь + окно
        # рядом без простенка). Раньше окно выбрасывалось целиком и проём сжимался
        # до ширины двери. Теперь ПОДРЕЗАЕМ окно по двери: дверь остаётся сквозной
        # (в пол), а окно получает свой подоконник рядом — ровно как на чертеже.
        door_boxes = [r[0] for r in deduped if r[1] == "door"]
        if door_boxes:
            doors_u = unary_union(door_boxes)
            min_keep = (0.3 * ppm) if (ppm and ppm > 0) else 10.0
            trimmed_records = []
            for rec in deduped:
                if rec[1] != "window":
                    trimmed_records.append(rec)
                    continue
                try:
                    rest = rec[0].difference(doors_u)
                except Exception:
                    trimmed_records.append(rec)
                    continue
                parts = ([rest] if isinstance(rest, Polygon)
                         else [g for g in getattr(rest, "geoms", []) if isinstance(g, Polygon)])
                parts = [g for g in parts if not g.is_empty and g.area > 0]
                if not parts:
                    continue  # окно целиком внутри двери — дверь его и представляет
                big = max(parts, key=lambda g: g.area)
                minx, miny, maxx, maxy = big.bounds
                if max(maxx - minx, maxy - miny) < min_keep:
                    continue  # остаток слишком мал, чтобы быть окном
                trimmed_records.append((big, rec[1], rec[2], rec[3]))
            deduped = trimmed_records
        records = deduped

        if not records:
            return band, []

        cuts_u = unary_union([r[0] for r in records])
        try:
            result = band.difference(cuts_u)
        except Exception as e:
            logger.warning(f"opening difference failed: {e}")
            return band, []

        # polygon проёма = band ∩ его box (ровно вырезанный кусок стены).
        # Пер-проёмное пересечение — чтобы сохранить тип/высоты у каждого.
        openings_out = []
        for cbox, typ, sill_h, head_h in records:
            try:
                removed = band.intersection(cbox)
            except Exception:
                continue
            geoms = []
            if isinstance(removed, Polygon):
                geoms = [removed]
            elif hasattr(removed, "geoms"):
                geoms = [g for g in removed.geoms if isinstance(g, Polygon)]
            for g in geoms:
                if g.is_empty or g.area <= 1:
                    continue
                ext = [[round(x, 2), round(y, 2)] for x, y in g.exterior.coords[:-1]]
                holes = [[[round(x, 2), round(y, 2)] for x, y in r.coords[:-1]]
                         for r in g.interiors if len(r.coords) > 3]
                openings_out.append({
                    "polygon": ext, "holes": holes,
                    "type": typ, "sill_h": sill_h, "head_h": head_h,
                })
        return result, openings_out

    def _wall_overlaps(self, new_wall, existing_walls, threshold=30):
        ns, ne = new_wall["start"], new_wall["end"]
        nmx = (ns[0] + ne[0]) / 2
        nmy = (ns[1] + ne[1]) / 2
        for ew in existing_walls:
            es, ee = ew["start"], ew["end"]
            emx = (es[0] + ee[0]) / 2
            emy = (es[1] + ee[1]) / 2
            if math.sqrt((nmx - emx) ** 2 + (nmy - emy) ** 2) < threshold:
                return True
        return False

    def _detect_doors_from_gaps(self, walls):
        doors = []
        idx = 0
        h_walls = [w for w in walls if abs(w["end"][1] - w["start"][1]) < abs(w["end"][0] - w["start"][0])]
        v_walls = [w for w in walls if abs(w["end"][1] - w["start"][1]) >= abs(w["end"][0] - w["start"][0])]

        for group in [h_walls, v_walls]:
            is_h = group == h_walls
            for i, w1 in enumerate(group):
                for j, w2 in enumerate(group):
                    if i >= j:
                        continue
                    s1, e1 = w1["start"], w1["end"]
                    s2, e2 = w2["start"], w2["end"]
                    if is_h:
                        if abs((s1[1] + e1[1]) / 2 - (s2[1] + e2[1]) / 2) > 25:
                            continue
                        r1 = max(s1[0], e1[0])
                        l2 = min(s2[0], e2[0])
                        r2 = max(s2[0], e2[0])
                        l1 = min(s1[0], e1[0])
                        gap = max(l2 - r1, l1 - r2)
                        if 30 < gap < 200:
                            idx += 1
                            px = (r1 + l2) // 2 if l2 - r1 > l1 - r2 else (r2 + l1) // 2
                            py = int((s1[1] + e1[1] + s2[1] + e2[1]) / 4)
                            doors.append({"id": f"door_{idx}", "position": [px, py], "width": int(gap)})
                    else:
                        if abs((s1[0] + e1[0]) / 2 - (s2[0] + e2[0]) / 2) > 25:
                            continue
                        b1 = max(s1[1], e1[1])
                        t2 = min(s2[1], e2[1])
                        b2 = max(s2[1], e2[1])
                        t1 = min(s1[1], e1[1])
                        gap = max(t2 - b1, t1 - b2)
                        if 30 < gap < 200:
                            idx += 1
                            px = int((s1[0] + e1[0] + s2[0] + e2[0]) / 4)
                            py = (b1 + t2) // 2 if t2 - b1 > t1 - b2 else (b2 + t1) // 2
                            doors.append({"id": f"door_{idx}", "position": [px, py], "width": int(gap)})
        return doors

    def _normalize(self, walls, rooms, doors, windows, labels, processed_size, precise=False):
        all_x, all_y = [], []
        for w in walls:
            all_x.extend([w["start"][0], w["end"][0]])
            all_y.extend([w["start"][1], w["end"][1]])
        for r in rooms:
            for p in r["polygon"]:
                all_x.append(p[0])
                all_y.append(p[1])
        for d in doors:
            all_x.append(d["position"][0])
            all_y.append(d["position"][1])
        for w in windows:
            all_x.append(w["position"][0])
            all_y.append(w["position"][1])

        if not all_x:
            return walls, rooms, doors, windows, labels, 1.0, lambda x, y: (x, y)

        mnx, mxx = min(all_x), max(all_x)
        mny, mxy = min(all_y), max(all_y)
        sw = max(mxx - mnx, 1)
        sh = max(mxy - mny, 1)
        sc = min(TARGET_WIDTH / sw, TARGET_HEIGHT / sh)

        if precise:
            # стены по изображению: без округления до целого (иначе тонкая стена
            # гуляет на полпикселя относительно своей толщины) и толщина в масштабе
            def tx(x, y):
                return round((x - mnx) * sc + PADDING, 2), round((y - mny) * sc + PADDING, 2)
        else:
            def tx(x, y):
                return int((x - mnx) * sc + PADDING), int((y - mny) * sc + PADDING)

        for w in walls:
            w["start"] = list(tx(*w["start"]))
            w["end"] = list(tx(*w["end"]))
            if precise and w.get("thickness"):
                w["thickness"] = round(float(w["thickness"]) * sc, 2)
        for r in rooms:
            r["polygon"] = [list(tx(*p)) for p in r["polygon"]]
        for d in doors:
            d["position"] = list(tx(*d["position"]))
            d["width"] = round(d.get("width", 80) * sc, 2) if precise else max(int(d.get("width", 80) * sc), 10)
        for w in windows:
            w["position"] = list(tx(*w["position"]))
            w["width"] = round(w.get("width", 100) * sc, 2) if precise else max(int(w.get("width", 100) * sc), 10)
        for l in labels:
            if l["position"] != [0, 0]:
                l["position"] = list(tx(*l["position"]))

        return walls, rooms, doors, windows, labels, sc, tx


parsing_pipeline = ParsingPipeline()