"""
Система координат парсинга — ЕДИНАЯ: пиксели ОРИГИНАЛЬНОЙ картинки плана.

Детекторы работают на разных картинках: YOLO — на оригинале, OpenCV-детекторы
стен и комнат — на препроцессированной копии (ширина 1500 px,
preprocessed["scale_factor"] = 1500 / ширина_оригинала). Раньше их результаты
складывались без приведения, и комнаты оказывались сдвинуты и растянуты
относительно стен (×1.14 на плане 1320 px, ×3.1 на плане 484 px) — ломались
полы в 3D и площади комнат.

Правило: всё, что выходит из детектора, сразу приводится к пикселям оригинала.
Препроцессированное пространство — внутренняя деталь конкретного детектора и
наружу не выходит. Нормализация в ~900×750 делается один раз, в `_normalize`.
"""


def scale_wall(wall, f):
    """Копия стены: координаты и линейные размеры умножены на f."""
    out = dict(wall)
    out["start"] = [wall["start"][0] * f, wall["start"][1] * f]
    out["end"] = [wall["end"][0] * f, wall["end"][1] * f]
    for key in ("thickness", "length"):
        if wall.get(key) is not None:
            out[key] = wall[key] * f
    return out


def scale_opening(opening, f):
    """Копия двери/окна: позиция и ширина умножены на f."""
    out = dict(opening)
    if opening.get("position"):
        out["position"] = [opening["position"][0] * f, opening["position"][1] * f]
    if opening.get("width") is not None:
        out["width"] = opening["width"] * f
    return out


def scale_room(room, f):
    """Копия комнаты: полигон умножен на f, площадь в px — на f²."""
    out = dict(room)
    out["polygon"] = [[int(round(x * f)), int(round(y * f))] for x, y in room["polygon"]]
    if room.get("area_px") is not None:
        out["area_px"] = room["area_px"] * f * f
    return out
