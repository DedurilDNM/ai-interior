"""
YOLO Segmentation Detector v3
- Walls: mask → minAreaRect → center line
- Doors/Windows: orientation from nearest wall
"""

import cv2
import numpy as np
import logging
from pathlib import Path
from ultralytics import YOLO
from app.core.config import settings
from app.core.config import settings

logger = logging.getLogger(__name__)

MODEL_PATH = Path(settings.yolo_model_path)

print(">>> USING YOLO SEG DETECTOR <<<")
print(f">>> SETTINGS PATH: {settings.yolo_model_path}")
class YOLOSegDetector:

    def __init__(self):
        self.model = None
        if MODEL_PATH.exists():
            try:
                self.model = YOLO(str(MODEL_PATH))
                logger.info(f"YOLO-SEG model loaded: {MODEL_PATH}")
                logger.info(f"  Classes: {self.model.names}")
            except Exception as e:
                logger.error(f"YOLO-SEG load failed: {e}")
        else:
            logger.warning(f"YOLO-SEG model not found: {MODEL_PATH}")

    def is_available(self):
        return self.model is not None

    def detect(self, image_path, conf=0.18, iou=0.4, scales=(1024, 640)):
        """conf/iou/scales — параметры, чтобы их можно было подбирать на валидации
        без правки кода. Дефолты = прежнее поведение (обратная совместимость)."""
        if not self.model:
            return {"walls": [], "doors": [], "windows": []}

        logger.info(f"YOLO-SEG detecting: {image_path}")

        raw_walls = []
        raw_doors = []
        raw_windows = []
        # Сырые детекции для геометрии по изображению (image_walls/plan_geometry):
        # полигоны масок стен как приор «где стены» и боксы проёмов как тип.
        wall_polys, door_boxes, window_boxes = [], [], []

        # ── Multi-scale inference ─────────────────────────
        for imgsz in scales:
            results = self.model(
                image_path,
                verbose=False,
                conf=conf,
                iou=iou,
                imgsz=imgsz,
                augment=False,
            )

            for result in results:
                if result.boxes is None:
                    continue

                has_masks = result.masks is not None and len(result.masks) > 0

                for i, box in enumerate(result.boxes):
                    cls = int(box.cls[0])
                    conf = float(box.conf[0])
                    name = self.model.names.get(cls, "unknown").lower()
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    bw = x2 - x1
                    bh = y2 - y1

                    raw_box = {"box": [float(x1), float(y1), float(x2), float(y2)], "conf": conf}
                    if "wall" in name:
                        wall = None
                        poly = result.masks.xy[i] if has_masks and i < len(result.masks.xy) else None
                        wall_polys.append(dict(raw_box, poly=poly))
                        if has_masks and i < len(result.masks.xy):
                            wall = self._mask_to_wall(result.masks.xy[i], conf)
                        if wall is None:
                            wall = self._bbox_to_wall(x1, y1, x2, y2, conf)
                        if wall:
                            raw_walls.append(wall)

                    elif "door" in name:
                        door_boxes.append(raw_box)
                        raw_doors.append({
                            "position": [int((x1 + x2) / 2), int((y1 + y2) / 2)],
                            "width": int(max(bw, bh)),
                            "bbox_is_horizontal": bw > bh,
                            "confidence": round(conf, 2),
                        })

                    elif "window" in name:
                        window_boxes.append(raw_box)
                        raw_windows.append({
                            "position": [int((x1 + x2) / 2), int((y1 + y2) / 2)],
                            "width": int(max(bw, bh)),
                            "bbox_is_horizontal": bw > bh,
                            "confidence": round(conf, 2),
                        })
        # ─────────────────────────────────────────────────

        logger.info(f"  Raw: {len(raw_walls)} walls, {len(raw_doors)} doors, {len(raw_windows)} windows")

        # Post-process walls
        walls = self._orthogonalize_walls(raw_walls)
        walls = self._merge_close_walls(walls)
        walls = self._remove_duplicates(walls)
        walls = self._solve_orthogonal_intersections(walls)

        for i, w in enumerate(walls):
            w["id"] = f"wall_{i + 1}"

        # Orient doors/windows by nearest wall
        doors = []
        seen_door_positions = set()
        for i, d in enumerate(raw_doors):
            pos_key = (d["position"][0] // 30, d["position"][1] // 30)
            if pos_key in seen_door_positions:
                continue
            seen_door_positions.add(pos_key)
            is_h = self._get_orientation_from_wall(
                d["position"], walls, d["bbox_is_horizontal"]
            )
            doors.append({
                "id": f"door_{len(doors) + 1}",
                "position": d["position"],
                "width": max(d["width"], 20),
                "is_horizontal": is_h,
            })

        windows = []
        seen_win_positions = set()
        for i, w in enumerate(raw_windows):
            pos_key = (w["position"][0] // 30, w["position"][1] // 30)
            if pos_key in seen_win_positions:
                continue
            seen_win_positions.add(pos_key)
            is_h = self._get_orientation_from_wall(
                w["position"], walls, w["bbox_is_horizontal"]
            )
            windows.append({
                "id": f"win_{len(windows) + 1}",
                "position": w["position"],
                "width": max(w["width"], 20),
                "is_horizontal": is_h,
            })

        logger.info(
            f"YOLO-SEG result: {len(walls)} walls, {len(doors)} doors, {len(windows)} windows"
        )

        return {"walls": walls, "doors": doors, "windows": windows,
                "raw": {"walls": wall_polys, "doors": door_boxes, "windows": window_boxes}}





    def _solve_orthogonal_intersections(self, walls, tolerance=20):
        """
        Чистит T-junction пересечения.
        Работает только с H/V стенами.
        """
        walls = [dict(w) for w in walls]

        for i in range(len(walls)):
            for j in range(len(walls)):
                if i == j:
                    continue

                w1 = walls[i]
                w2 = walls[j]

                x1s, y1s = w1["start"]
                x1e, y1e = w1["end"]

                x2s, y2s = w2["start"]
                x2e, y2e = w2["end"]

                # определить ориентацию
                w1_horizontal = abs(y1e - y1s) < abs(x1e - x1s)
                w2_horizontal = abs(y2e - y2s) < abs(x2e - x2s)

                # только H-V пары
                if w1_horizontal == w2_horizontal:
                    continue

                # гарантируем: w1 горизонтальная, w2 вертикальная
                if not w1_horizontal:
                    w1, w2 = w2, w1
                    x1s, y1s = w1["start"]
                    x1e, y1e = w1["end"]
                    x2s, y2s = w2["start"]
                    x2e, y2e = w2["end"]

                # горизонтальная линия y = const
                hy = y1s
                hx_min = min(x1s, x1e)
                hx_max = max(x1s, x1e)

                # вертикальная линия x = const
                vx = x2s
                vy_min = min(y2s, y2e)
                vy_max = max(y2s, y2e)

                # потенциальная точка пересечения
                ix = vx
                iy = hy

                # проверяем близость
                if (hx_min - tolerance <= ix <= hx_max + tolerance and
                    vy_min - tolerance <= iy <= vy_max + tolerance):

                    # корректируем горизонтальную
                    if abs(ix - hx_min) < tolerance:
                        if x1s < x1e:
                            w1["start"] = [ix, hy]
                        else:
                            w1["end"] = [ix, hy]

                    if abs(ix - hx_max) < tolerance:
                        if x1s > x1e:
                            w1["start"] = [ix, hy]
                        else:
                            w1["end"] = [ix, hy]

                    # корректируем вертикальную
                    if abs(iy - vy_min) < tolerance:
                        if y2s < y2e:
                            w2["start"] = [vx, iy]
                        else:
                            w2["end"] = [vx, iy]

                    if abs(iy - vy_max) < tolerance:
                        if y2s > y2e:
                            w2["start"] = [vx, iy]
                        else:
                            w2["end"] = [vx, iy]

        return walls



    # ─── Orientation helper ──────────────────────────

    def _get_orientation_from_wall(self, point, walls, fallback_is_h):
        """Find nearest wall and return its orientation."""
        px, py = point
        min_dist = float("inf")
        nearest_is_h = fallback_is_h

        for w in walls:
            sx, sy = w["start"]
            ex, ey = w["end"]
            dist = self._point_to_seg_dist(px, py, sx, sy, ex, ey)
            if dist < min_dist:
                min_dist = dist
                nearest_is_h = abs(ey - sy) < abs(ex - sx)

        if min_dist < 80:
            return nearest_is_h
        return fallback_is_h




    def _point_to_seg_dist(self, px, py, x1, y1, x2, y2):
        dx = x2 - x1
        dy = y2 - y1
        len2 = dx * dx + dy * dy
        if len2 == 0:
            return np.sqrt((px - x1) ** 2 + (py - y1) ** 2)
        t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / len2))
        proj_x = x1 + t * dx
        proj_y = y1 + t * dy
        return np.sqrt((px - proj_x) ** 2 + (py - proj_y) ** 2)

    # ─── Mask / BBox → Wall ──────────────────────────

    def _mask_to_wall(self, polygon_points, conf):
        pts = np.array(polygon_points, dtype=np.float32)
        if len(pts) < 3:
            return None

        rect = cv2.minAreaRect(pts)
        center = rect[0]
        w, h = rect[1]
        angle = rect[2]

        if w < 1 or h < 1:
            return None

        if w >= h:
            thickness, length, wall_angle = h, w, angle
        else:
            thickness, length, wall_angle = w, h, angle + 90

        if length < 15:
            return None

        # ── 2 типа стен ──────────────────────────────────
        if thickness >= 18:
            thickness = 20  # несущая стена
        else:
            thickness = 12  # перегородка
        # ─────────────────────────────────────────────────

        angle_rad = np.radians(wall_angle)
        half = length / 2
        dx = half * np.cos(angle_rad)
        dy = half * np.sin(angle_rad)

        return {
            "start": [int(center[0] - dx), int(center[1] - dy)],
            "end": [int(center[0] + dx), int(center[1] + dy)],
            "thickness": int(thickness),
            "confidence": round(conf, 2),
            "length": int(length),
        }

    def _bbox_to_wall(self, x1, y1, x2, y2, conf):
        w, h = x2 - x1, y2 - y1
        if max(w, h) < 15:
            return None

        if w >= h:
            length = w
            thickness = h
            # ── 2 типа стен ──
            thickness = 20 if thickness >= 18 else 12
            # ─────────────────
            mid_y = int((y1 + y2) / 2)
            return {
                "start": [int(x1), mid_y],
                "end": [int(x2), mid_y],
                "thickness": int(thickness),
                "confidence": round(conf, 2),
                "length": int(w),
            }
        else:
            length = h
            thickness = w
            # ── 2 типа стен ──
            thickness = 20 if thickness >= 18 else 12
            # ─────────────────
            mid_x = int((x1 + x2) / 2)
            return {
                "start": [mid_x, int(y1)],
                "end": [mid_x, int(y2)],
                "thickness": int(thickness),
                "confidence": round(conf, 2),
                "length": int(h),
            }

    # ─── Post-processing ─────────────────────────────

    def _orthogonalize_walls(self, walls, tolerance=15):
        result = []
        for w in walls:
            sx, sy = w["start"]
            ex, ey = w["end"]
            dx, dy = ex - sx, ey - sy
            angle = abs(np.degrees(np.arctan2(dy, dx)))

            if angle < tolerance or angle > (180 - tolerance):
                mid_y = (sy + ey) // 2
                if sx > ex:
                    sx, ex = ex, sx
                w["start"] = [sx, mid_y]
                w["end"] = [ex, mid_y]
            elif abs(angle - 90) < tolerance:
                mid_x = (sx + ex) // 2
                if sy > ey:
                    sy, ey = ey, sy
                w["start"] = [mid_x, sy]
                w["end"] = [mid_x, ey]

            result.append(w)
        return result
    
    def _merge_close_walls(self, walls, distance=15):
        if len(walls) <= 1:
            return walls

        merged = list(walls)
        changed = True
        iters = 0

        while changed and iters < 10:
            changed = False
            iters += 1
            new_merged = []
            used = set()

            for i in range(len(merged)):
                if i in used:
                    continue
                best = None
                for j in range(i + 1, len(merged)):
                    if j in used:
                        continue
                    if self._can_merge(merged[i], merged[j], distance):
                        best = j
                        break
                if best is not None:
                    new_merged.append(self._do_merge(merged[i], merged[best]))
                    used.update([i, best])
                    changed = True
                else:
                    new_merged.append(merged[i])
                    used.add(i)
            merged = new_merged

        return merged

    def _can_merge(self, w1, w2, distance):
        s1, e1 = w1["start"], w1["end"]
        s2, e2 = w2["start"], w2["end"]
        h1 = abs(e1[1] - s1[1]) < abs(e1[0] - s1[0])
        h2 = abs(e2[1] - s2[1]) < abs(e2[0] - s2[0])
        if h1 != h2:
            return False

        if h1:
            if abs((s1[1] + e1[1]) / 2 - (s2[1] + e2[1]) / 2) > distance:
                return False
            overlap = min(max(s1[0], e1[0]), max(s2[0], e2[0])) - max(min(s1[0], e1[0]), min(s2[0], e2[0]))
            return overlap > -distance
        else:
            if abs((s1[0] + e1[0]) / 2 - (s2[0] + e2[0]) / 2) > distance:
                return False
            overlap = min(max(s1[1], e1[1]), max(s2[1], e2[1])) - max(min(s1[1], e1[1]), min(s2[1], e2[1]))
            return overlap > -distance

    def _do_merge(self, w1, w2):
        s1, e1 = w1["start"], w1["end"]
        s2, e2 = w2["start"], w2["end"]
        is_h = abs(e1[1] - s1[1]) < abs(e1[0] - s1[0])

        if is_h:
            avg_y = int(np.mean([s1[1], e1[1], s2[1], e2[1]]))
            return {
                "start": [min(s1[0], e1[0], s2[0], e2[0]), avg_y],
                "end": [max(s1[0], e1[0], s2[0], e2[0]), avg_y],
                "thickness": max(w1.get("thickness", 5), w2.get("thickness", 5)),
                "confidence": max(w1.get("confidence", 0), w2.get("confidence", 0)),
                "length": max(s1[0], e1[0], s2[0], e2[0]) - min(s1[0], e1[0], s2[0], e2[0]),
            }
        else:
            avg_x = int(np.mean([s1[0], e1[0], s2[0], e2[0]]))
            return {
                "start": [avg_x, min(s1[1], e1[1], s2[1], e2[1])],
                "end": [avg_x, max(s1[1], e1[1], s2[1], e2[1])],
                "thickness": max(w1.get("thickness", 5), w2.get("thickness", 5)),
                "confidence": max(w1.get("confidence", 0), w2.get("confidence", 0)),
                "length": max(s1[1], e1[1], s2[1], e2[1]) - min(s1[1], e1[1], s2[1], e2[1]),
            }

    def _remove_duplicates(self, walls, distance=20):
        if len(walls) <= 1:
            return walls
        to_remove = set()
        for i in range(len(walls)):
            if i in to_remove:
                continue
            for j in range(i + 1, len(walls)):
                if j in to_remove:
                    continue
                s1, e1 = walls[i]["start"], walls[i]["end"]
                s2, e2 = walls[j]["start"], walls[j]["end"]
                mx1, my1 = (s1[0] + e1[0]) / 2, (s1[1] + e1[1]) / 2
                mx2, my2 = (s2[0] + e2[0]) / 2, (s2[1] + e2[1]) / 2
                if np.sqrt((mx1 - mx2) ** 2 + (my1 - my2) ** 2) < distance:
                    si = walls[i].get("confidence", 0) * walls[i].get("length", 1)
                    sj = walls[j].get("confidence", 0) * walls[j].get("length", 1)
                    to_remove.add(j if si >= sj else i)
                    if i in to_remove:
                        break
        return [walls[i] for i in range(len(walls)) if i not in to_remove]


yolo_seg_detector = YOLOSegDetector()