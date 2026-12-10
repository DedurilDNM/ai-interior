"""
Офлайн-тесты геометрии по изображению: синтетические планы + подставной YOLO.
Запуск: venv\\Scripts\\python -m pytest tests -q
"""

import cv2
import numpy as np
import pytest
from shapely.geometry import Point
from shapely.ops import unary_union

from app.parsing import image_walls as iw
from app.parsing import plan_geometry as pg
from app.parsing import plan_render as pr

OUT_T, IN_T = 20, 8     # толщина наружных стен и перегородки, px


def rect_poly(x1, y1, x2, y2, grow=3):
    """«Маска YOLO» стены: её прямоугольник, раздутый на несколько px (YOLO размыт)."""
    return {"poly": np.array([[x1 - grow, y1 - grow], [x2 + grow, y1 - grow], [x2 + grow, y2 + grow], [x1 - grow, y2 + grow]],
                             np.float32), "box": [x1, y1, x2, y2], "conf": 0.9}


def filled_plan(wall=(60, 60, 60), floor=(255, 255, 255)):
    """
    Квартира 500×300: наружные стены 20 px, перегородка 8 px с дверью 60 px,
    окно 100 px в верхней стене (линии остекления), диван у стены, золотая плашка.
    → (img, raw-детекции YOLO, истина).
    """
    img = np.full((420, 640, 3), floor, np.uint8)
    cv2.rectangle(img, (60, 60), (560, 80), wall, -1)        # верх
    cv2.rectangle(img, (60, 340), (560, 360), wall, -1)      # низ
    cv2.rectangle(img, (60, 60), (80, 360), wall, -1)        # лево
    cv2.rectangle(img, (540, 60), (560, 360), wall, -1)      # право
    cv2.rectangle(img, (296, 80), (304, 340), wall, -1)      # перегородка x=300
    cv2.rectangle(img, (296, 180), (304, 240), floor, -1)    # дверь в перегородке: y 180..240
    cv2.rectangle(img, (380, 60), (480, 80), floor, -1)      # окно в верхней стене: x 380..480
    for y in (64, 70, 76):
        cv2.line(img, (380, y), (480, y), (120, 120, 120), 1)
    cv2.rectangle(img, (90, 250), (190, 330), (112, 112, 112), -1)   # диван (серый, почти как стена)
    cv2.rectangle(img, (400, 200), (470, 270), (80, 140, 170), -1)   # золотая плашка (BGR)
    raw = {
        "walls": [rect_poly(60, 60, 560, 80), rect_poly(60, 340, 560, 360), rect_poly(60, 60, 80, 360),
                  rect_poly(540, 60, 560, 360), rect_poly(296, 80, 304, 340),
                  rect_poly(90, 250, 96, 330)],                       # ложная «стена» по краю дивана
        "doors": [{"box": [300, 180, 360, 240], "conf": 0.9}],        # бокс с дугой — сбоку от стены
        "windows": [{"box": [380, 60, 480, 80], "conf": 0.8}],
    }
    return img, raw


def geometry(img, raw):
    yolo_walls = [{"start": [w["box"][0], (w["box"][1] + w["box"][3]) / 2], "end": [w["box"][2], (w["box"][1] + w["box"][3]) / 2]}
                  if w["box"][2] - w["box"][0] > w["box"][3] - w["box"][1] else
                  {"start": [(w["box"][0] + w["box"][2]) / 2, w["box"][1]], "end": [(w["box"][0] + w["box"][2]) / 2, w["box"][3]]}
                  for w in raw["walls"]]
    return pg.assemble(img, raw, yolo_walls)


def find_wall(walls, horizontal, coord, tol=3):
    for w in walls:
        is_h = w["start"][1] == w["end"][1]
        c = w["start"][1] if is_h else w["start"][0]
        if is_h == horizontal and abs(c - coord) <= tol:
            return w
    return None


# ───────────── стены ─────────────

def test_walls_get_real_thickness_and_position():
    img, raw = filled_plan()
    geo, info = geometry(img, raw)
    assert geo is not None and info["filled"]
    top = find_wall(geo["walls"], True, 70)
    part = find_wall(geo["walls"], False, 300)
    assert top and abs(top["thickness"] - OUT_T) <= 1.5
    assert part and abs(part["thickness"] - IN_T) <= 1.5      # перегородка тоньше наружной стены
    # стены сшиты через проёмы и сведены в узлы на осевых
    assert abs(top["start"][0] - 70) <= 2 and abs(top["end"][0] - 550) <= 2
    assert abs(part["start"][1] - 70) <= 2 and abs(part["end"][1] - 350) <= 2


def test_furniture_and_colored_label_are_not_walls():
    img, raw = filled_plan()
    geo, _ = geometry(img, raw)
    assert len(geo["walls"]) == 5, [(w["start"], w["end"]) for w in geo["walls"]]
    for w in geo["walls"]:                                    # ни одна стена не лежит в диване/плашке
        mx, my = (w["start"][0] + w["end"][0]) / 2, (w["start"][1] + w["end"][1]) / 2
        assert not (90 <= mx <= 190 and 250 <= my <= 330)
        assert not (400 <= mx <= 470 and 200 <= my <= 270)


@pytest.mark.parametrize("wall,floor", [((60, 60, 60), (255, 255, 255)), ((0, 0, 0), (225, 240, 225)),
                                        ((150, 150, 150), (255, 255, 255))])
def test_wall_tone_is_learned_from_the_drawing(wall, floor):
    img, raw = filled_plan(wall, floor)
    geo, info = geometry(img, raw)
    assert geo is not None and info["filled"] and abs(info["tone"] - wall[0]) <= 12
    assert find_wall(geo["walls"], False, 300) is not None


def test_slanted_wall_keeps_its_angle():
    img = np.full((400, 500, 3), 255, np.uint8)
    pts = np.array([[100, 80], [112, 76], [212, 316], [200, 320]], np.int32)   # полоса ~12 px под ~22° к вертикали
    cv2.fillPoly(img, [pts], (40, 40, 40))
    cv2.rectangle(img, (60, 60), (400, 76), (40, 40, 40), -1)
    cv2.rectangle(img, (60, 320), (400, 336), (40, 40, 40), -1)
    raw = {"walls": [{"poly": pts.astype(np.float32) + np.array([[-3, 0], [3, 0], [3, 0], [-3, 0]], np.float32),
                      "box": [100, 76, 212, 320], "conf": 0.9},
                     rect_poly(60, 60, 400, 76), rect_poly(60, 320, 400, 336)], "doors": [], "windows": []}
    walls, info = iw.detect_image_walls(img, raw["walls"])
    slanted = [w for w in walls if w["slanted"]]
    assert len(slanted) == 1
    dx, dy = slanted[0]["end"][0] - slanted[0]["start"][0], slanted[0]["end"][1] - slanted[0]["start"][1]
    assert abs(abs(dx / dy) - 100 / 240) < 0.06               # наклон как на чертеже


def test_bent_component_is_split_but_bump_is_not():
    # эркер: две косые стены сходятся в вершине — должны выйти ДВЕ скошенные стены
    img = np.full((400, 600, 3), 255, np.uint8)
    left = np.array([[100, 193], [300, 293], [300, 307], [100, 207]], np.int32)
    right = np.array([[300, 293], [500, 193], [500, 207], [300, 307]], np.int32)
    cv2.fillPoly(img, [left], (40, 40, 40))
    cv2.fillPoly(img, [right], (40, 40, 40))
    cv2.rectangle(img, (100, 60), (500, 76), (40, 40, 40), -1)
    cv2.rectangle(img, (100, 60), (116, 207), (40, 40, 40), -1)
    cv2.rectangle(img, (484, 60), (500, 207), (40, 40, 40), -1)
    grow = np.array([[0, -3], [0, -3], [0, 3], [0, 3]], np.float32)
    raw = [{"poly": left.astype(np.float32) + grow, "box": [100, 193, 300, 307], "conf": 0.9},
           {"poly": right.astype(np.float32) + grow, "box": [300, 193, 500, 307], "conf": 0.9},
           rect_poly(100, 60, 500, 76), rect_poly(100, 60, 116, 207), rect_poly(484, 60, 500, 207)]
    walls, _ = iw.detect_image_walls(img, raw)
    slanted = [w for w in walls if w["slanted"]]
    assert len(slanted) == 2, [(w["start"], w["end"]) for w in walls]
    slopes = sorted((w["end"][1] - w["start"][1]) / (w["end"][0] - w["start"][0]) for w in slanted)
    assert slopes[0] == pytest.approx(-0.5, abs=0.06) and slopes[1] == pytest.approx(0.5, abs=0.06)
    # прямая стена с пилоном посередине остаётся ОДНОЙ стеной
    img = np.full((300, 600, 3), 255, np.uint8)
    cv2.rectangle(img, (50, 100), (550, 116), (40, 40, 40), -1)
    cv2.rectangle(img, (280, 116), (320, 150), (40, 40, 40), -1)            # пилон вниз
    cv2.rectangle(img, (50, 100), (66, 250), (40, 40, 40), -1)
    cv2.rectangle(img, (534, 100), (550, 250), (40, 40, 40), -1)
    walls, _ = iw.detect_image_walls(img, [rect_poly(50, 100, 550, 116), rect_poly(280, 100, 320, 150),
                                           rect_poly(50, 100, 66, 250), rect_poly(534, 100, 550, 250)])
    horiz = [w for w in walls if w["start"][1] == w["end"][1] and abs(w["start"][1] - 108) < 3]
    assert len(horiz) == 1 and abs(horiz[0]["start"][0] - 50) <= 2 and abs(horiz[0]["end"][0] - 551) <= 2


def test_wall_missed_by_yolo_is_adopted_only_as_part_of_the_network():
    img, raw = filled_plan()
    cv2.rectangle(img, (80, 146), (296, 154), (60, 60, 60), -1)      # перегородка, которую YOLO не увидел
    cv2.rectangle(img, (340, 250), (348, 330), (60, 60, 60), -1)     # тёмная панель отдельно от стен
    geo, _ = geometry(img, raw)
    assert find_wall(geo["walls"], True, 150) is not None             # продолжает сеть стен — принята
    assert find_wall(geo["walls"], False, 344) is None                # стоит отдельно — мебель


def test_outline_walls_are_filled_between_two_lines():
    img = np.full((400, 600, 3), 255, np.uint8)
    for (x1, y1, x2, y2) in [(60, 60, 540, 78), (60, 322, 540, 340), (60, 60, 78, 340), (522, 60, 540, 340)]:
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 0), 1)
    cv2.line(img, (60, 30), (540, 30), (0, 0, 0), 1)          # размерная линия над планом
    raw = {"walls": [rect_poly(60, 60, 540, 78), rect_poly(60, 322, 540, 340),
                     rect_poly(60, 60, 78, 340), rect_poly(522, 60, 540, 340)], "doors": [], "windows": []}
    walls, info = iw.detect_image_walls(img, raw["walls"])
    assert not info["filled"]
    top = find_wall(walls, True, 69)
    assert top and abs(top["thickness"] - 19) <= 2            # канал + обе линии, не до размерной линии
    assert len(walls) == 4


def outline_plan_with_thick_wall():
    """Контурный план 480×280: наружные стены 18 px, между комнатами стена-шахта 40 px."""
    img = np.full((400, 600, 3), 255, np.uint8)
    for (x1, y1, x2, y2) in [(60, 60, 540, 78), (60, 322, 540, 340), (60, 60, 78, 340), (522, 60, 540, 340)]:
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 0), 1)
    # толстая стена x 280..320: две линии от верхней стены до нижней, внутренняя грань стен разорвана
    cv2.rectangle(img, (281, 78), (319, 322), (255, 255, 255), -1)
    cv2.line(img, (280, 78), (280, 322), (0, 0, 0), 1)
    cv2.line(img, (320, 78), (320, 322), (0, 0, 0), 1)
    # толстая стена — одна из многих: YOLO отдаёт наружные стены по нескольку раз,
    # и типичная толщина по ним — тонкая, как на настоящих планах
    outer = [rect_poly(60, 60, 540, 78), rect_poly(60, 322, 540, 340), rect_poly(60, 60, 78, 340), rect_poly(522, 60, 540, 340)]
    raw = {"walls": outer * 4 + [rect_poly(280, 78, 320, 322, grow=2)], "doors": [], "windows": []}
    return img, raw


def test_thick_outline_wall_separates_rooms():
    img, raw = outline_plan_with_thick_wall()
    walls, info = iw.detect_image_walls(img, raw["walls"])
    thick = find_wall(walls, False, 300, tol=4)
    assert thick is not None and abs(thick["thickness"] - 41) <= 3    # канал шире ядра по типичной толщине
    rooms = pr.free_space_rooms(pg.snap_junctions(walls), half_of, min_area=1000, min_inradius=10)
    assert len(rooms) == 2


def test_outline_wall_missed_by_yolo_is_adopted_from_the_network():
    img = np.full((400, 600, 3), 255, np.uint8)
    for (x1, y1, x2, y2) in [(60, 60, 540, 78), (60, 322, 540, 340), (60, 60, 78, 340), (522, 60, 540, 340)]:
        cv2.rectangle(img, (x1, y1), (x2, y2), (0, 0, 0), 1)
    cv2.rectangle(img, (61, 61), (539, 77), (255, 255, 255), -1)
    cv2.rectangle(img, (61, 323), (539, 339), (255, 255, 255), -1)
    cv2.rectangle(img, (61, 61), (77, 339), (255, 255, 255), -1)
    cv2.rectangle(img, (523, 61), (539, 339), (255, 255, 255), -1)
    raw = {"walls": [rect_poly(60, 60, 540, 78), rect_poly(60, 322, 540, 340),
                     rect_poly(522, 60, 540, 340)], "doors": [], "windows": []}   # левую стену YOLO не видит
    walls, _ = iw.detect_image_walls(img, raw["walls"])
    assert find_wall(walls, False, 69, tol=3) is not None


def test_corner_gap_is_closed():
    walls = [{"start": [0, 0], "end": [0, 100], "thickness": 10, "axis": "v"},
             {"start": [12, 112], "end": [100, 200], "thickness": 10, "slanted": True}]   # скос не доходит до угла
    out = pg.snap_junctions(walls)
    v = next(w for w in out if w.get("axis") == "v")
    s = next(w for w in out if w.get("slanted"))
    assert s["start"] == pytest.approx(v["end"], abs=0.5)
    assert v["end"][1] == pytest.approx(100, abs=0.5)


def test_door_gap_is_not_closed_as_corner():
    walls = [{"start": [0, 0], "end": [0, 100], "thickness": 10, "axis": "v"},
             {"start": [60, 160], "end": [200, 160], "thickness": 10, "axis": "h"}]   # проём ~0.9 м — не щель
    out = pg.snap_junctions(walls)
    assert out[0]["end"] == [0, 100] and out[1]["start"] == [60, 160]


def test_jog_door_closes_the_room():
    # перегородка кончается в коридоре, ниже — параллельная стена; дверь идёт поперёк между ними
    walls = [{"start": [100, 100], "end": [400, 100], "thickness": 10, "axis": "h", "slanted": False},
             {"start": [0, 200], "end": [105, 200], "thickness": 10, "axis": "h", "slanted": False}]
    dets = [{"type": "door", "box": [106, 105, 186, 195], "conf": 0.9}]
    merged = [dict(w) for w in walls]
    openings, used = [], set()
    pg._jog_doors(merged, dets, used, openings, lambda wi, e: False, 300, 5.0)
    assert len(merged) == 3 and used == {0}
    jog = merged[2]
    assert jog["start"][0] == pytest.approx(105) and jog["end"][0] == pytest.approx(105)
    assert jog["start"][1] == pytest.approx(100) and jog["end"][1] == pytest.approx(200)
    assert openings[0]["type"] == "door"


def test_small_gap_between_walls_does_not_leak_the_room():
    walls = [{"start": [0, 0], "end": [200, 0], "thickness": 10}, {"start": [200, 0], "end": [200, 200], "thickness": 10},
             {"start": [200, 200], "end": [0, 200], "thickness": 10}, {"start": [0, 200], "end": [0, 12], "thickness": 10}]
    assert pr.free_space_rooms(walls, half_of, min_area=1000) == []               # щель 12 px — комната «на улице»
    rooms = pr.free_space_rooms(walls, half_of, min_area=1000, seal=10)
    assert len(rooms) == 1 and rooms[0].area == pytest.approx(190 * 190, rel=0.05)


def test_random_picture_is_not_a_plan():
    import math
    img, raw = filled_plan()
    geo, _ = geometry(img, raw)
    assert pg.looks_like_plan(geo["walls"])
    # тот же план, повёрнутый на 30°, — всё ещё план
    c, s_ = math.cos(math.radians(30)), math.sin(math.radians(30))
    turned = [dict(w, start=[w["start"][0] * c - w["start"][1] * s_, w["start"][0] * s_ + w["start"][1] * c],
                   end=[w["end"][0] * c - w["end"][1] * s_, w["end"][0] * s_ + w["end"][1] * c]) for w in geo["walls"]]
    assert pg.looks_like_plan(turned)
    # «стены» по окружности (шина, колесо) — не план
    ring = [{"start": [100 * math.cos(a), 100 * math.sin(a)], "end": [100 * math.cos(a + 0.3), 100 * math.sin(a + 0.3)]}
            for a in [i * 0.3 for i in range(21)]]
    assert pg.ortho_share(ring) < 0.3 and not pg.looks_like_plan(ring)


def test_unreadable_drawing_falls_back():
    img = np.full((300, 300, 3), 255, np.uint8)
    geo, info = pg.assemble(img, {"walls": [rect_poly(50, 50, 250, 60)], "doors": [], "windows": []},
                            [{"start": [50, 55], "end": [250, 55]}])
    assert geo is None and info["reason"]


# ───────────── проёмы ─────────────

def test_door_and_window_come_from_wall_gaps():
    img, raw = filled_plan()
    geo, _ = geometry(img, raw)
    assert len(geo["doors"]) == 1 and len(geo["windows"]) == 1
    d, w = geo["doors"][0], geo["windows"][0]
    assert d["snapped"] and abs(d["width"] - 60) <= 2          # ширина = разрыв стены, а не бокс с дугой
    assert abs(d["position"][0] - 300) <= 2 and abs(d["position"][1] - 210) <= 2
    assert w["snapped"] and abs(w["width"] - 100) <= 2 and abs(w["position"][0] - 430) <= 2


def test_gap_without_detection_is_classified_by_drawing():
    img, raw = filled_plan()
    raw["doors"], raw["windows"] = [], []                      # YOLO не увидел ни двери, ни окна
    geo, _ = geometry(img, raw)
    assert [o["source"] for o in geo["windows"]] == ["gap+symbol"]   # линии остекления → окно
    assert [o["source"] for o in geo["doors"]] == ["gap"]            # пустой разрыв дверной ширины → дверь


def test_duplicate_detections_give_one_opening():
    img, raw = filled_plan()
    raw["doors"] = raw["doors"] * 3
    raw["windows"] = raw["windows"] + [{"box": [384, 58, 476, 82], "conf": 0.6}]
    geo, _ = geometry(img, raw)
    assert len(geo["doors"]) == 1 and len(geo["windows"]) == 1


def test_detection_must_cover_the_gap():
    # два куска стены на одной линии далеко друг от друга и дверь между ними:
    # это не проём во всю длину разрыва
    img = np.full((420, 640, 3), 255, np.uint8)
    cv2.rectangle(img, (60, 60), (560, 80), (60, 60, 60), -1)
    cv2.rectangle(img, (60, 340), (560, 360), (60, 60, 60), -1)
    cv2.rectangle(img, (60, 60), (80, 360), (60, 60, 60), -1)
    cv2.rectangle(img, (540, 60), (560, 360), (60, 60, 60), -1)
    cv2.rectangle(img, (80, 196), (160, 204), (60, 60, 60), -1)      # обрывки перегородки y=200
    cv2.rectangle(img, (440, 196), (540, 204), (60, 60, 60), -1)     # между ними 280 px пустоты
    raw = {"walls": [rect_poly(60, 60, 560, 80), rect_poly(60, 340, 560, 360), rect_poly(60, 60, 80, 360),
                     rect_poly(540, 60, 560, 360), rect_poly(80, 196, 160, 204), rect_poly(440, 196, 540, 204)],
           "doors": [{"box": [270, 200, 330, 260], "conf": 0.9}], "windows": []}
    geo, _ = geometry(img, raw)
    assert geo["doors"] == []
    assert len([w for w in geo["walls"] if w["start"][1] == w["end"][1] and abs(w["start"][1] - 200) < 3]) == 2


def test_door_without_gap_is_dropped_on_filled_plan():
    img, raw = filled_plan()
    raw["doors"].append({"box": [150, 330, 210, 390], "conf": 0.9})   # «дверь» на сплошной нижней стене
    geo, _ = geometry(img, raw)
    assert len(geo["doors"]) == 1


# ───────────── рендер и комнаты ─────────────

def half_of(w):
    return w["thickness"] / 2.0


def test_corner_of_thick_and_thin_wall_is_solid_without_protrusion():
    walls = [{"start": [0, 0], "end": [100, 0], "thickness": 20},      # толстая горизонтальная
             {"start": [100, 0], "end": [100, 80], "thickness": 8}]    # тонкая вертикальная, общий узел (100, 0)
    polys, exts = pr.wall_polygons(walls, half_of)
    band = unary_union(polys)
    assert exts[0][1] == pytest.approx(4) and exts[1][0] == pytest.approx(10)
    assert band.contains(Point(103, -9)) and band.contains(Point(103, 9))   # угол закрыт до наружных граней
    assert not band.contains(Point(105, 0)) and not band.contains(Point(100, -11))   # и не торчит за них
    # 104×20 (горизонтальная) + 90×8 (вертикальная с удлинением) − 8×20 (их перекрытие)
    assert band.area == pytest.approx(104 * 20 + 90 * 8 - 8 * 20, rel=0.01)


def test_openings_are_cut_along_the_wall_including_slanted():
    walls = [{"start": [0, 0], "end": [200, 100], "thickness": 12}]    # скошенная стена
    doors = [{"position": [100, 50], "width": 40, "snapped": True}]
    render, openings = pr.build_render(walls, doors, [], half_of, lambda t, o: o["width"],
                                       {"door": (0.0, 2.1), "window": (0.8, 2.1)})
    assert len(render) == 2 and len(openings) == 1                     # стена разрезана проёмом надвое
    assert openings[0]["type"] == "door" and openings[0]["head_h"] == 2.1
    from shapely.geometry import Polygon
    assert Polygon(openings[0]["polygon"]).area == pytest.approx(40 * 12, rel=0.03)


def test_rooms_are_free_space_between_walls():
    img, raw = filled_plan()
    geo, _ = geometry(img, raw)
    rooms = pr.free_space_rooms(geo["walls"], half_of, min_area=1000, min_inradius=10)
    assert len(rooms) == 2                                             # дверь в перегородке комнаты не сливает
    areas = sorted(r.area for r in rooms)
    assert areas[0] == pytest.approx((296 - 80) * (340 - 80), rel=0.03)
    assert areas[1] == pytest.approx((540 - 304) * (340 - 80), rel=0.03)


def test_result_is_json_serializable(tmp_path):
    # numpy-типы в результате роняли сохранение в БД (JSON-колонка)
    import json
    from app.parsing.pipeline import _plain
    img, raw = filled_plan()
    raw["doors"].append({"box": [np.float32(20), np.float32(180), np.float32(80), np.float32(240)], "conf": np.float32(0.9)})
    geo, info = geometry(img, raw)
    json.dumps(geo)                                   # геометрия сама отдаёт обычные типы
    assert json.loads(json.dumps(_plain({"a": np.bool_(True), "b": [np.float64(1.5)], "c": np.arange(2)}))) == \
        {"a": True, "b": [1.5], "c": [0, 1]}


def test_pipeline_scale_from_doors():
    from app.parsing.pipeline import DOOR_CLEAR_WIDTH_M, parsing_pipeline
    doors = [{"width": 85.0, "snapped": True}, {"width": 86.0, "snapped": True}, {"width": 300.0, "snapped": False}]
    assert parsing_pipeline._ppm_from_doors(doors) == pytest.approx(86.0 / DOOR_CLEAR_WIDTH_M, rel=0.01)
    assert parsing_pipeline._ppm_from_doors([{"width": 50, "snapped": False}]) is None
