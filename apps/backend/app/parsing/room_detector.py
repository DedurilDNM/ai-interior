import cv2
import numpy as np
import logging
from typing import List

from app.parsing.coords import scale_room, scale_wall

logger = logging.getLogger(__name__)

ROOM_LABELS = {
    "corridor": "Corridor",
    "bathroom": "Bathroom",
    "bedroom": "Bedroom",
    "kitchen": "Kitchen",
    "living_room": "Living Room",
}


class RoomDetector:
    def __init__(self):
        self.min_room_area_ratio = 0.008
        self.max_room_area_ratio = 0.5

    def detect(self, preprocessed: dict, walls: List[dict]) -> List[dict]:
        """
        Стены на входе и комнаты на выходе — в пикселях ОРИГИНАЛА (см. coords.py).

        Внутри работаем на препроцессированной картинке: там лежит image_binary
        и под её размер (ширина 1500) подобраны пиксельные пороги ниже. Раньше
        стены рисовались в координатах оригинала прямо на холст 1500 px, поверх
        бинарной маски в координатах 1500 — два набора стен со сдвигом ×1.14
        склеивались, и комнаты выходили смещёнными относительно стен.
        """
        s = float(preprocessed.get("scale_factor") or 1.0)
        walls_proc = [scale_wall(w, s) for w in walls]
        rooms = self._detect_proc(preprocessed, walls_proc)
        return [scale_room(r, 1.0 / s) for r in rooms]

    def _detect_proc(self, preprocessed: dict, walls: List[dict]) -> List[dict]:
        """Поиск комнат в пространстве препроцессированной картинки."""
        logger.info("Detecting rooms...")

        proc_w, proc_h = preprocessed["processed_size"]
        total_area = proc_w * proc_h

        if not walls:
            return []

        # APPROACH: Draw walls on blank image, then find enclosed spaces
        # Key: do NOT over-dilate, keep internal walls!

        wall_img = np.zeros((proc_h, proc_w), dtype=np.uint8)

        # Draw detected walls
        for wall in walls:
            pt1 = (int(wall["start"][0]), int(wall["start"][1]))
            pt2 = (int(wall["end"][0]), int(wall["end"][1]))
            cv2.line(wall_img, pt1, pt2, 255, 8)

        # ALSO add walls from binary image (catches things Hough missed)
        binary = preprocessed["image_binary"]
        # Thin the binary walls first
        kernel_thin = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        binary_thin = cv2.erode(binary, kernel_thin, iterations=1)
        wall_img = cv2.bitwise_or(wall_img, binary_thin)

        # MINIMAL dilation — just enough to close tiny pixel gaps
        # but NOT enough to merge internal walls
        kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        wall_img = cv2.dilate(wall_img, kernel_close, iterations=2)

        # Also close door-sized gaps in walls
        # Use morphological close (dilate then erode)
        kernel_door = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        wall_closed = cv2.morphologyEx(wall_img, cv2.MORPH_CLOSE, kernel_door, iterations=3)

        # Rooms = inverted (white spaces between walls)
        rooms_mask = cv2.bitwise_not(wall_closed)

        # Remove thin slivers
        kernel_open = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        rooms_mask = cv2.morphologyEx(rooms_mask, cv2.MORPH_OPEN, kernel_open, iterations=1)

        # Find connected components
        num_labels, labels_map, stats, centroids = cv2.connectedComponentsWithStats(
            rooms_mask, connectivity=4
        )

        logger.info(f"Connected components: {num_labels - 1}")

        rooms = []
        room_idx = 0

        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            x = stats[i, cv2.CC_STAT_LEFT]
            y = stats[i, cv2.CC_STAT_TOP]
            w = stats[i, cv2.CC_STAT_WIDTH]
            h = stats[i, cv2.CC_STAT_HEIGHT]
            area_ratio = area / total_area

            # Skip background (outside apartment)
            touches_border = (
                x <= 5 or y <= 5 or
                x + w >= proc_w - 5 or
                y + h >= proc_h - 5
            )

            if touches_border:
                logger.info(f"  Component {i}: SKIP (touches border, ratio={area_ratio:.3f})")
                continue

            if area_ratio > self.max_room_area_ratio:
                logger.info(f"  Component {i}: SKIP (too large, ratio={area_ratio:.3f})")
                continue

            if area_ratio < self.min_room_area_ratio:
                continue

            # Skip thin shapes
            if w < 30 or h < 30:
                continue
            aspect = max(w, h) / (min(w, h) + 1)
            if aspect > 8:
                continue

            # Get contour
            component_mask = (labels_map == i).astype(np.uint8) * 255
            contours, _ = cv2.findContours(
                component_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            if not contours:
                continue

            contour = max(contours, key=cv2.contourArea)
            epsilon = 0.015 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx]

            if len(polygon) > 12:
                polygon = [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
            if len(polygon) < 3:
                continue

            room_type = self._classify(area_ratio)
            room_idx += 1

            rooms.append({
                "id": f"room_{room_idx}",
                "type": room_type,
                "label": ROOM_LABELS.get(room_type, room_type),
                "polygon": polygon,
                "area_sqm": 0,
                "area_px": float(area),
            })

            logger.info(f"  Room {room_idx}: {room_type} ratio={area_ratio:.3f} "
                        f"size=({w}x{h})")

        logger.info(f"Total rooms: {len(rooms)}")

        # If still only 1 room found, try alternative approach
        if len(rooms) <= 1:
            logger.info("Only 0-1 rooms found, trying stricter approach...")
            rooms2 = self._detect_strict(preprocessed, walls)
            if len(rooms2) > len(rooms):
                rooms = rooms2

        return rooms

    def _detect_strict(self, preprocessed, walls):
        """Alternative: draw ONLY detected wall lines, very thin."""
        proc_w, proc_h = preprocessed["processed_size"]
        total_area = proc_w * proc_h

        wall_img = np.zeros((proc_h, proc_w), dtype=np.uint8)
        for wall in walls:
            pt1 = (int(wall["start"][0]), int(wall["start"][1]))
            pt2 = (int(wall["end"][0]), int(wall["end"][1]))
            cv2.line(wall_img, pt1, pt2, 255, 4)

        # Extend wall lines to image edges where they're close
        # This helps close the outline
        for wall in walls:
            # int(): после приведения к единой системе координаты дробные,
            # а cv2.line принимает только целые
            sx, sy = (int(round(v)) for v in wall["start"])
            ex, ey = (int(round(v)) for v in wall["end"])
            is_h = abs(ey - sy) < abs(ex - sx)

            if is_h:
                # Extend horizontal line to edges if close
                if sx < 50:
                    cv2.line(wall_img, (0, sy), (sx, sy), 255, 4)
                if ex > proc_w - 50:
                    cv2.line(wall_img, (ex, ey), (proc_w, ey), 255, 4)
            else:
                if sy < 50:
                    cv2.line(wall_img, (sx, 0), (sx, sy), 255, 4)
                if ey > proc_h - 50:
                    cv2.line(wall_img, (ex, ey), (ex, proc_h), 255, 4)

        # Close gaps at wall intersections
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
        wall_img = cv2.morphologyEx(wall_img, cv2.MORPH_CLOSE, kernel, iterations=2)

        rooms_mask = cv2.bitwise_not(wall_img)
        kernel_open = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        rooms_mask = cv2.morphologyEx(rooms_mask, cv2.MORPH_OPEN, kernel_open, iterations=1)

        num_labels, labels_map, stats, centroids = cv2.connectedComponentsWithStats(
            rooms_mask, connectivity=4
        )

        logger.info(f"Strict approach: {num_labels - 1} components")

        rooms = []
        room_idx = 0

        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            x = stats[i, cv2.CC_STAT_LEFT]
            y = stats[i, cv2.CC_STAT_TOP]
            w = stats[i, cv2.CC_STAT_WIDTH]
            h = stats[i, cv2.CC_STAT_HEIGHT]
            area_ratio = area / total_area

            touches_border = (
                x <= 2 or y <= 2 or
                x + w >= proc_w - 2 or
                y + h >= proc_h - 2
            )
            if touches_border:
                continue
            if area_ratio > self.max_room_area_ratio or area_ratio < self.min_room_area_ratio:
                continue
            if w < 30 or h < 30:
                continue
            if max(w,h) / (min(w,h)+1) > 8:
                continue

            component_mask = (labels_map == i).astype(np.uint8) * 255
            contours, _ = cv2.findContours(
                component_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            if not contours:
                continue
            contour = max(contours, key=cv2.contourArea)
            epsilon = 0.015 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx]
            if len(polygon) > 12:
                polygon = [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]
            if len(polygon) < 3:
                continue

            room_type = self._classify(area_ratio)
            room_idx += 1
            rooms.append({
                "id": f"room_{room_idx}",
                "type": room_type,
                "label": ROOM_LABELS.get(room_type, room_type),
                "polygon": polygon,
                "area_sqm": 0,
                "area_px": float(area),
            })
            logger.info(f"  Strict room {room_idx}: {room_type} ratio={area_ratio:.3f}")

        return rooms

    def _classify(self, area_ratio: float) -> str:
        if area_ratio < 0.025:
            return "corridor"
        elif area_ratio < 0.05:
            return "bathroom"
        elif area_ratio < 0.10:
            return "bedroom"
        elif area_ratio < 0.15:
            return "kitchen"
        else:
            return "living_room"
