from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.parsed_plan import ParsedPlan
from app.models.layout_variant import LayoutVariant

router = APIRouter()


@router.get("/{project_id}/scene")
def get_scene_data(project_id: str, db: Session = Depends(get_db)):
    parsed = db.query(ParsedPlan).filter(
        ParsedPlan.project_id == project_id
    ).order_by(ParsedPlan.version.desc()).first()
    if not parsed or not parsed.data:
        raise HTTPException(status_code=404, detail="No parsed plan")

    layout = db.query(LayoutVariant).filter(
        LayoutVariant.project_id == project_id,
        LayoutVariant.is_selected == True,
    ).first()

    furniture = layout.furniture if layout else []

    plan = parsed.data
    scale = plan.get("scale", {})
    ppm = scale.get("pixels_per_meter", 100) if scale else 100

    # Convert everything to meters
    rooms_3d = []
    for room in plan.get("rooms", []):
        poly = room["polygon"]
        xs = [p[0] / ppm for p in poly]
        ys = [p[1] / ppm for p in poly]
        rooms_3d.append({
            "id": room["id"],
            "type": room["type"],
            "label": room["label"],
            "x": min(xs),
            "z": min(ys),
            "width": max(xs) - min(xs),
            "depth": max(ys) - min(ys),
            # точный контур пола (комнаты — свободное место между стенами)
            "polygon": [[p[0] / ppm, p[1] / ppm] for p in poly],
        })

    walls_3d = []

    for wall in plan.get("walls", []):
        thickness_m = wall.get("thickness", 15) / ppm

        polygon_3d = []
        for p in wall.get("polygon", []):
            polygon_3d.append([
                p[0] / ppm,
                p[1] / ppm
            ])

        walls_3d.append({
            "id": wall["id"],
            "x1": wall["start"][0] / ppm,
            "z1": wall["start"][1] / ppm,
            "x2": wall["end"][0] / ppm,
            "z2": wall["end"][1] / ppm,
            "thickness": thickness_m,
            "height": 2.8,
            "polygon": polygon_3d,   # ✅ ВОТ ЭТО ГЛАВНОЕ
        })

    render_walls_3d = []

    for rw in plan.get("render_walls", []):
        poly = [[p[0] / ppm, p[1] / ppm] for p in rw.get("polygon", [])]
        holes = [
            [[p[0] / ppm, p[1] / ppm] for p in hole]
            for hole in rw.get("holes", [])
        ]

        render_walls_3d.append({
            "id": rw["id"],
            "polygon": poly,
            "holes": holes,
            "height": 2.8
        })

    # проёмы (двери/окна) — полигоны (ровно куски стены) + тип + высоты
    openings_3d = []
    for op in plan.get("openings", []):
        poly = [[p[0] / ppm, p[1] / ppm] for p in op.get("polygon", [])]
        holes = [
            [[p[0] / ppm, p[1] / ppm] for p in hole]
            for hole in op.get("holes", [])
        ]
        openings_3d.append({
            "polygon": poly,
            "holes": holes,
            "type": op.get("type", "door"),
            "sill_h": op.get("sill_h", 0.0),
            "head_h": op.get("head_h", 2.1),
        })

    furniture_3d = []
    for f in furniture:
        furniture_3d.append({
            "id": f["id"],
            "name": f["name"],
            "category": f["category"],
            "x": f["x"] / ppm,
            "z": f["y"] / ppm,
            "width": f["width"] / ppm,
            "depth": f["height"] / ppm,
            "height": _furniture_height(f["category"]),
            "color": f.get("color", "#8B5CF6"),
        })

    doors_3d = []
    for d in plan.get("doors", []):
        doors_3d.append({
            "id": d["id"],
            "x": d["position"][0] / ppm,
            "z": d["position"][1] / ppm,
            "width": d.get("width", 80) / ppm,
            "is_horizontal": d.get("is_horizontal", True),  # ← ДОБАВИТЬ
        })

    windows_3d = []
    for w in plan.get("windows", []):
        windows_3d.append({
            "id": w["id"],
            "x": w["position"][0] / ppm,
            "z": w["position"][1] / ppm,
            "width": w.get("width", 100) / ppm,
            "is_horizontal": w.get("is_horizontal", True),  # ← ДОБАВИТЬ
        })

    return {
        "rooms": rooms_3d,
        "walls": walls_3d,
        "furniture": furniture_3d,
        "doors": doors_3d,
        "windows": windows_3d,
        "wall_height": 2.8,
        "door_height": 2.1,
        "pixels_per_meter": ppm,
        "render_walls": render_walls_3d,
        "openings": openings_3d,
        # как посчитан масштаб — для плашки на 3D:
        #   image_floor = точный (пол по чертежу), fallback_1.5 = приблизительный
        "scale_method": (scale or {}).get("scale_method", "unknown"),
    }


def _furniture_height(category: str) -> float:
    heights = {
        "bed": 0.5, "sofa": 0.8, "table": 0.75,
        "chair": 0.85, "nightstand": 0.55, "wardrobe": 2.0,
        "dresser": 0.8, "counter": 0.9, "fridge": 1.8,
        "tv_stand": 0.5, "shelf": 1.8, "bathtub": 0.6,
        "sink": 0.85, "toilet": 0.4, "rack": 1.0, "hanger": 1.7,
    }
    return heights.get(category, 0.7)
