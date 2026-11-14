import logging
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.parsed_plan import ParsedPlan
from app.models.project import Project
from app.schemas.parsed_plan import ParsedPlanResponse, ParsedPlanUpdate
from app.parsing.pipeline import parsing_pipeline

logger = logging.getLogger(__name__)
router = APIRouter()


def _polygon_area_px(poly):
    """Площадь полигона в пикселях² (формула шнурков)."""
    if not poly or len(poly) < 3:
        return 0.0
    a = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return abs(a) / 2.0


# Эмпирическая поправка для ФОЛБЭКА: контур стен раздут шумом детекции (ловит
# размерные линии/соседние стены), поэтому площадь по нему завышена ~в 1.5 раза,
# и без поправки модель выходит слишком мелкой. Подтверждено на 3 чертежах.
FALLBACK_AREA_FACTOR = 1.5


def _calibrate_ppm(walls, rooms, area_m2, floor_px, floor_confident):
    """
    Масштаб ppm = sqrt(площадь_в_px² / площадь_в_м²). Возвращает (ppm, method).

    Основа — площадь ПОЛА, замеренная по изображению плана при парсинге (floor_px,
    в нормализованных px). Это ровно то, что вводит пользователь (сумма площадей
    комнат = пол без стен) → без систематического сдвига.

    Если замер пола не уверен (floor_confident=False, напр. пол того же оттенка
    что фон) — ФОЛБЭК: площадь по контуру стен × FALLBACK_AREA_FACTOR (контур
    раздут, поправка компенсирует). method ('image_floor' | 'fallback_1.5') идёт
    на фронт для плашки «точный / приблизительный масштаб».
    """
    if area_m2 <= 0:
        return None, None
    if floor_px and floor_px > 0 and floor_confident:
        return (floor_px / area_m2) ** 0.5, "image_floor"
    px = parsing_pipeline._footprint_area_px(walls)
    if px <= 0:
        px = sum(_polygon_area_px(r.get("polygon")) for r in rooms)
    if px <= 0:
        return None, None
    return (px / (area_m2 * FALLBACK_AREA_FACTOR)) ** 0.5, "fallback_1.5"


def _room_label(room):
    poly = room.get("polygon") or []
    cx = sum(p[0] for p in poly) / len(poly) if poly else 0
    cy = sum(p[1] for p in poly) / len(poly) if poly else 0
    return {"text": room.get("label", ""), "position": [round(cx), round(cy)]}


def _carry_room_names(new_rooms, old_rooms):
    """Тип/имя/id, заданные пользователем, — на пересчитанную комнату с наибольшим перекрытием."""
    from shapely.geometry import Polygon

    def poly(r):
        try:
            g = Polygon(r.get("polygon") or [])
            return g if g.is_valid else g.buffer(0)
        except Exception:
            return None

    olds = [(r, poly(r)) for r in old_rooms]
    used = set()
    for nr in new_rooms:
        g = poly(nr)
        best = None
        for k, (r, og) in enumerate(olds):
            if k in used or g is None or og is None or og.is_empty or g.is_empty:
                continue
            inter = g.intersection(og).area
            if inter >= 0.5 * min(g.area, og.area) and (best is None or inter > best[0]):
                best = (inter, k)
        if best:
            used.add(best[1])
            src = olds[best[1]][0]
            for key in ("id", "type", "label"):
                if src.get(key):
                    nr[key] = src[key]
    seen = set()                      # id должны остаться уникальными
    for i, nr in enumerate(new_rooms):
        if nr["id"] in seen:
            nr["id"] = f"room_new_{i + 1}"
        seen.add(nr["id"])
    return new_rooms


@router.get("/{project_id}/parsed-plan", response_model=ParsedPlanResponse)
def get_parsed_plan(project_id: str, db: Session = Depends(get_db)):
    parsed = db.query(ParsedPlan).filter(
        ParsedPlan.project_id == project_id
    ).order_by(ParsedPlan.version.desc()).first()
    if not parsed:
        raise HTTPException(status_code=404, detail="No parsed plan found")
    return parsed


def derive_plan(new_data, stored, area_m2=None):
    """
    Всё производное от стен и проёмов: полигоны стен, комнаты, масштаб, контур
    для 3D и проёмы. Один и тот же расчёт для сохранения и для живого
    предпросмотра в редакторе — редактор рисует ровно то, что уйдёт в 3D.
    new_data — присланное клиентом (меняется на месте), stored — что лежит в БД.
    """

    # Как получена геометрия — знает только сервер (клиент это поле не
    # редактирует). «image» = стены с реальной толщиной: комнаты и контур
    # пересчитываются из стен, а не берутся из присланного.
    geometry = stored.get("geometry") or {}
    measured = geometry.get("source") == "image"
    if geometry:
        new_data["geometry"] = geometry
    if stored.get("method"):
        new_data["method"] = stored["method"]

    walls = new_data.get("walls", [])
    if walls:
        # у стен, нарисованных в редакторе или возвращённых из правок ИИ,
        # нет polygon — достраиваем той же формулой, что при парсинге
        walls = parsing_pipeline._build_wall_polygons(walls)
        new_data["walls"] = walls

    # Комнаты — производное от стен: пользователь двигает стены, а не рисует
    # комнаты заново. Имя и тип комнаты, которые он задал, переносятся на
    # новую комнату по наибольшему перекрытию.
    if walls:
        rooms = parsing_pipeline._vector_rooms(walls)
        if rooms:
            new_data["rooms"] = _carry_room_names(rooms, new_data.get("rooms", []))
            new_data["labels"] = [_room_label(r) for r in new_data["rooms"]]

    # Если пользователь указал площадь квартиры — считаем ТОЧНЫЙ масштаб
    # (ppm) из неё и обновляем scale + площади комнат. Это чинит масштаб
    # всего (стены, комнаты, мебель), т.к. авто-оценка ppm часто врёт.
    if area_m2 and area_m2 > 0:
        # floor_px/confident берём из СЕРВЕРНЫХ данных парсинга (фронт мог их
        # не прислать) — это замер пола по изображению при парсинге.
        ex_scale = stored.get("scale") or {}
        floor_px = ex_scale.get("floor_px")
        floor_ok = ex_scale.get("floor_confident")
        rooms_px = sum(_polygon_area_px(r.get("polygon")) for r in new_data.get("rooms", []))
        if measured and rooms_px > 0:
            # комнаты — точные полигоны пола между стенами: их сумма и есть
            # площадь, которую вводит пользователь
            ppm, method = (rooms_px / area_m2) ** 0.5, "rooms_area"
        else:
            ppm, method = _calibrate_ppm(
                new_data.get("walls", []), new_data.get("rooms", []),
                area_m2, floor_px, floor_ok,
            )
        if ppm:
            scale = new_data.get("scale") or {}
            scale["pixels_per_meter"] = ppm
            scale["unit"] = "m"
            scale["from_area"] = True
            scale["area_m2"] = area_m2
            scale["scale_method"] = method          # для плашки на 3D
            scale["floor_px"] = floor_px             # сохранить замер пола
            scale["floor_confident"] = floor_ok
            new_data["scale"] = scale

    ppm = (new_data.get("scale") or {}).get("pixels_per_meter")
    if ppm:
        for room in new_data.get("rooms", []):
            a = _polygon_area_px(room.get("polygon"))
            if a > 0:
                room["area_sqm"] = round(a / (ppm * ppm), 1)
            room.pop("area_px", None)

    # Фронт при Confirm НЕ присылает render_walls — пересчитываем его из
    # (отредактированных) стен с актуальным ppm, иначе 3D теряет проёмы,
    # ровные углы и правильную толщину.
    try:
        if walls:
            rw, openings = parsing_pipeline._build_render_walls(
                walls, new_data.get("doors", []), new_data.get("windows", []), ppm, measured=measured
            )
            new_data["render_walls"] = rw
            new_data["openings"] = openings
    except Exception as e:
        logger.warning(f"render_walls regen on update failed: {e}")
    return new_data


@router.post("/{project_id}/parsed-plan/preview")
def preview_parsed_plan(project_id: str, data: ParsedPlanUpdate, db: Session = Depends(get_db)):
    """
    Предпросмотр правок без сохранения: по стенам и проёмам из редактора вернуть
    комнаты, контур стен и проёмы — то, что получится в 3D. В БД ничего не пишет.
    """
    parsed = db.query(ParsedPlan).filter(
        ParsedPlan.project_id == project_id
    ).order_by(ParsedPlan.version.desc()).first()
    if not parsed:
        raise HTTPException(status_code=404, detail="No parsed plan found")
    if data.data is None:
        raise HTTPException(status_code=422, detail="data is required")
    d = derive_plan(data.data.model_dump(), parsed.data or {}, data.area_m2)
    return {"rooms": d.get("rooms", []), "labels": d.get("labels", []), "scale": d.get("scale"),
            "render_walls": d.get("render_walls", []), "openings": d.get("openings", [])}


@router.put("/{project_id}/parsed-plan", response_model=ParsedPlanResponse)
def update_parsed_plan(project_id: str, data: ParsedPlanUpdate, db: Session = Depends(get_db)):
    parsed = db.query(ParsedPlan).filter(
        ParsedPlan.project_id == project_id
    ).order_by(ParsedPlan.version.desc()).first()
    if not parsed:
        raise HTTPException(status_code=404, detail="No parsed plan found")

    if data.data is not None:
        new_data = derive_plan(data.data.model_dump(), parsed.data or {}, data.area_m2)
        # Аудит ИИ-судьи фронт присылает с решениями пользователя (user_action у
        # правок и предложений — это разметка для дообучения YOLO). Если клиент
        # его не прислал — переносим серверный, иначе сохранение стирало бы след.
        ex_review = (parsed.data or {}).get("ai_review")
        if ex_review is not None and new_data.get("ai_review") is None:
            new_data["ai_review"] = ex_review
        parsed.data = new_data
    if data.is_confirmed is not None:
        parsed.is_confirmed = data.is_confirmed
        if data.is_confirmed:
            project = db.query(Project).filter(Project.id == project_id).first()
            if project:
                project.status = "confirmed"

    db.commit()
    db.refresh(parsed)
    return parsed
