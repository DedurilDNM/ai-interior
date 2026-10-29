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


@router.get("/{project_id}/parsed-plan", response_model=ParsedPlanResponse)
def get_parsed_plan(project_id: str, db: Session = Depends(get_db)):
    parsed = db.query(ParsedPlan).filter(
        ParsedPlan.project_id == project_id
    ).order_by(ParsedPlan.version.desc()).first()
    if not parsed:
        raise HTTPException(status_code=404, detail="No parsed plan found")
    return parsed


@router.put("/{project_id}/parsed-plan", response_model=ParsedPlanResponse)
def update_parsed_plan(project_id: str, data: ParsedPlanUpdate, db: Session = Depends(get_db)):
    parsed = db.query(ParsedPlan).filter(
        ParsedPlan.project_id == project_id
    ).order_by(ParsedPlan.version.desc()).first()
    if not parsed:
        raise HTTPException(status_code=404, detail="No parsed plan found")

    if data.data is not None:
        new_data = data.data.model_dump()

        # Если пользователь указал площадь квартиры — считаем ТОЧНЫЙ масштаб
        # (ppm) из неё и обновляем scale + площади комнат. Это чинит масштаб
        # всего (стены, комнаты, мебель), т.к. авто-оценка ppm часто врёт.
        if data.area_m2 and data.area_m2 > 0:
            # floor_px/confident берём из СЕРВЕРНЫХ данных парсинга (фронт мог их
            # не прислать) — это замер пола по изображению при парсинге.
            ex_scale = (parsed.data or {}).get("scale") or {}
            floor_px = ex_scale.get("floor_px")
            floor_ok = ex_scale.get("floor_confident")
            ppm, method = _calibrate_ppm(
                new_data.get("walls", []), new_data.get("rooms", []),
                data.area_m2, floor_px, floor_ok,
            )
            if ppm:
                scale = new_data.get("scale") or {}
                scale["pixels_per_meter"] = ppm
                scale["unit"] = "m"
                scale["from_area"] = True
                scale["scale_method"] = method          # для плашки на 3D
                scale["floor_px"] = floor_px             # сохранить замер пола
                scale["floor_confident"] = floor_ok
                new_data["scale"] = scale
                for room in new_data.get("rooms", []):
                    a = _polygon_area_px(room.get("polygon"))
                    if a > 0:
                        room["area_sqm"] = round(a / (ppm * ppm), 1)

        # Фронт при Confirm НЕ присылает render_walls — пересчитываем его из
        # (отредактированных) стен с актуальным ppm, иначе 3D теряет проёмы,
        # ровные углы и правильную толщину.
        try:
            walls = new_data.get("walls", [])
            if walls:
                # у стен, нарисованных в редакторе или возвращённых из правок ИИ,
                # нет polygon — достраиваем той же формулой, что при парсинге
                walls = parsing_pipeline._build_wall_polygons(walls)
                new_data["walls"] = walls
                ppm = (new_data.get("scale") or {}).get("pixels_per_meter")
                rw, openings = parsing_pipeline._build_render_walls(
                    walls, new_data.get("doors", []), new_data.get("windows", []), ppm
                )
                new_data["render_walls"] = rw
                new_data["openings"] = openings
        except Exception as e:
            logger.warning(f"render_walls regen on update failed: {e}")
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
