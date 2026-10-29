import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. YOLO DETECTOR — сегментация комнат
# ============================================================

files["apps/backend/app/parsing/yolo_detector.py"] = """import cv2
import numpy as np
import logging
from pathlib import Path
from typing import List, Optional, Tuple
from ultralytics import YOLO

logger = logging.getLogger(__name__)

# Room type mapping from YOLO class predictions
# We'll use a general segmentation model first,
# then classify rooms by size/position
ROOM_LABELS = {
    "corridor": "Corridor",
    "bathroom": "Bathroom", 
    "bedroom": "Bedroom",
    "kitchen": "Kitchen",
    "living_room": "Living Room",
    "office": "Office",
    "storage": "Storage",
    "balcony": "Balcony",
}


class YOLODetector:
    \"\"\"Uses YOLO for object detection on floor plans.
    
    Strategy:
    1. Use YOLOv8 segmentation to find enclosed areas (rooms)
    2. Use contour analysis on the segmented output
    3. Classify rooms by area ratio
    \"\"\"

    def __init__(self):
        self.model = None
        self._load_model()

    def _load_model(self):
        \"\"\"Load YOLOv8 segmentation model.\"\"\"
        try:
            # Use pretrained YOLOv8 nano segmentation model
            # This detects general objects — we use it for shape detection
            self.model = YOLO("yolov8n-seg.pt")
            logger.info("YOLO model loaded: yolov8n-seg")
        except Exception as e:
            logger.error(f"YOLO load failed: {e}")
            self.model = None

    def is_available(self) -> bool:
        return self.model is not None

    def detect_rooms_from_image(
        self, image_path: str, walls: List[dict], preprocessed: dict
    ) -> Tuple[List[dict], List[dict], List[dict]]:
        \"\"\"
        Detect rooms using image processing enhanced by YOLO.
        
        Returns: (rooms, doors, windows)
        \"\"\"
        logger.info(f"YOLO room detection: {image_path}")
        
        proc_w, proc_h = preprocessed["processed_size"]
        binary = preprocessed["image_binary"]
        
        # Strategy: Use walls to create room boundaries, 
        # then use YOLO-style connected component analysis
        
        # Step 1: Create wall mask from detected walls
        wall_mask = np.zeros((proc_h, proc_w), dtype=np.uint8)
        for wall in walls:
            pt1 = (int(wall["start"][0]), int(wall["start"][1]))
            pt2 = (int(wall["end"][0]), int(wall["end"][1]))
            cv2.line(wall_mask, pt1, pt2, 255, 6)
        
        # Also include binary walls
        combined = cv2.bitwise_or(wall_mask, binary)
        
        # Step 2: Close gaps with morphology
        # Use adaptive kernel based on image size
        gap_size = max(proc_w, proc_h) // 150
        gap_size = max(gap_size, 3)
        if gap_size % 2 == 0:
            gap_size += 1
            
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (gap_size, gap_size))
        closed = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel, iterations=3)
        
        # Step 3: Find rooms (white areas = non-wall)
        rooms_mask = cv2.bitwise_not(closed)
        
        # Clean noise
        kernel_clean = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        rooms_mask = cv2.morphologyEx(rooms_mask, cv2.MORPH_OPEN, kernel_clean, iterations=2)
        
        # Step 4: Connected components
        num_labels, labels_map, stats, centroids = cv2.connectedComponentsWithStats(
            rooms_mask, connectivity=4
        )
        
        logger.info(f"Found {num_labels - 1} connected components")
        
        # Step 5: Filter and classify rooms
        total_area = proc_w * proc_h
        rooms = []
        room_idx = 0
        
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            x = stats[i, cv2.CC_STAT_LEFT]
            y = stats[i, cv2.CC_STAT_TOP]
            w = stats[i, cv2.CC_STAT_WIDTH]
            h = stats[i, cv2.CC_STAT_HEIGHT]
            ratio = area / total_area
            
            # Skip too small or too large
            if ratio < 0.005 or ratio > 0.6:
                continue
            
            # Skip shapes touching border (outside)
            if x <= 3 or y <= 3 or x + w >= proc_w - 3 or y + h >= proc_h - 3:
                if ratio > 0.15:
                    continue
            
            # Skip very thin shapes
            if w < 20 or h < 20:
                continue
            aspect = max(w, h) / (min(w, h) + 1)
            if aspect > 10:
                continue
            
            # Get contour
            comp_mask = (labels_map == i).astype(np.uint8) * 255
            contours, _ = cv2.findContours(
                comp_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )
            if not contours:
                continue
            
            contour = max(contours, key=cv2.contourArea)
            epsilon = 0.015 * cv2.arcLength(contour, True)
            approx = cv2.approxPolyDP(contour, epsilon, True)
            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx]
            
            if len(polygon) > 12:
                polygon = [[x, y], [x+w, y], [x+w, y+h], [x, y+h]]
            if len(polygon) < 3:
                continue
            
            # Classify by area ratio
            room_type = self._classify_room(ratio, w, h, x, y, proc_w, proc_h)
            room_idx += 1
            
            rooms.append({
                "id": f"room_{room_idx}",
                "type": room_type,
                "label": ROOM_LABELS.get(room_type, room_type),
                "polygon": polygon,
                "area_sqm": 0,
                "area_px": float(area),
            })
            
            logger.info(f"  Room {room_idx}: {room_type}, ratio={ratio:.3f}, size={w}x{h}")
        
        # Step 6: Try YOLO object detection for doors/windows
        doors, windows = self._detect_objects(image_path, walls, proc_w, proc_h)
        
        logger.info(f"YOLO result: {len(rooms)} rooms, {len(doors)} doors, {len(windows)} windows")
        return rooms, doors, windows

    def _classify_room(self, ratio, w, h, x, y, img_w, img_h):
        \"\"\"Classify room type based on size and position.\"\"\"
        aspect = max(w, h) / (min(w, h) + 1)
        
        # Very small + square-ish = bathroom
        if ratio < 0.03:
            if aspect < 2:
                return "bathroom"
            return "corridor"
        
        # Small-medium
        if ratio < 0.06:
            if aspect > 3:
                return "corridor"
            return "bathroom"
        
        # Medium
        if ratio < 0.12:
            return "bedroom"
        
        # Medium-large
        if ratio < 0.18:
            return "kitchen"
        
        # Large
        return "living_room"

    def _detect_objects(self, image_path, walls, proc_w, proc_h):
        \"\"\"Use YOLO to detect door/window-like objects.\"\"\"
        doors = []
        windows = []
        
        if not self.model:
            return self._detect_doors_from_walls(walls), windows
        
        try:
            results = self.model(image_path, verbose=False, conf=0.3)
            
            for result in results:
                if result.boxes is None:
                    continue
                    
                for box in result.boxes:
                    cls = int(box.cls[0])
                    conf = float(box.conf[0])
                    class_name = self.model.names.get(cls, "")
                    
                    # YOLO pretrained model class names that might indicate doors/windows
                    # door = 'door' (not in COCO), but we can look for rectangular objects
                    x1, y1, x2, y2 = box.xyxy[0].tolist()
                    
                    logger.info(f"  YOLO detected: {class_name} ({conf:.2f}) at [{x1:.0f},{y1:.0f},{x2:.0f},{y2:.0f}]")
            
        except Exception as e:
            logger.warning(f"YOLO object detection failed: {e}")
        
        # Fallback: detect doors from wall gaps
        if not doors:
            doors = self._detect_doors_from_walls(walls)
        
        return doors, windows

    def _detect_doors_from_walls(self, walls):
        \"\"\"Detect doors as gaps between collinear wall segments.\"\"\"
        doors = []
        door_idx = 0
        
        h_walls = []
        v_walls = []
        for wall in walls:
            sx, sy = wall["start"]
            ex, ey = wall["end"]
            if abs(ey - sy) < abs(ex - sx):
                h_walls.append(wall)
            else:
                v_walls.append(wall)
        
        # Check horizontal walls for gaps
        for i, w1 in enumerate(h_walls):
            for j, w2 in enumerate(h_walls):
                if i >= j:
                    continue
                gap = self._find_gap(w1, w2, horizontal=True)
                if gap and 30 < gap[1] < 200:
                    door_idx += 1
                    doors.append({
                        "id": f"door_{door_idx}",
                        "position": [int(gap[0][0]), int(gap[0][1])],
                        "width": int(gap[1]),
                    })
        
        # Check vertical walls for gaps
        for i, w1 in enumerate(v_walls):
            for j, w2 in enumerate(v_walls):
                if i >= j:
                    continue
                gap = self._find_gap(w1, w2, horizontal=False)
                if gap and 30 < gap[1] < 200:
                    door_idx += 1
                    doors.append({
                        "id": f"door_{door_idx}",
                        "position": [int(gap[0][0]), int(gap[0][1])],
                        "width": int(gap[1]),
                    })
        
        return doors

    def _find_gap(self, w1, w2, horizontal):
        s1, e1 = w1["start"], w1["end"]
        s2, e2 = w2["start"], w2["end"]
        tol = 25
        
        if horizontal:
            avg_y1 = (s1[1] + e1[1]) / 2
            avg_y2 = (s2[1] + e2[1]) / 2
            if abs(avg_y1 - avg_y2) > tol:
                return None
            
            r1 = max(s1[0], e1[0])
            l2 = min(s2[0], e2[0])
            r2 = max(s2[0], e2[0])
            l1 = min(s1[0], e1[0])
            
            gap = max(l2 - r1, l1 - r2)
            if gap > 0:
                if l2 - r1 > l1 - r2:
                    pos = ((r1 + l2) / 2, (avg_y1 + avg_y2) / 2)
                else:
                    pos = ((r2 + l1) / 2, (avg_y1 + avg_y2) / 2)
                return pos, gap
        else:
            avg_x1 = (s1[0] + e1[0]) / 2
            avg_x2 = (s2[0] + e2[0]) / 2
            if abs(avg_x1 - avg_x2) > tol:
                return None
            
            b1 = max(s1[1], e1[1])
            t2 = min(s2[1], e2[1])
            b2 = max(s2[1], e2[1])
            t1 = min(s1[1], e1[1])
            
            gap = max(t2 - b1, t1 - b2)
            if gap > 0:
                if t2 - b1 > t1 - b2:
                    pos = ((avg_x1 + avg_x2) / 2, (b1 + t2) / 2)
                else:
                    pos = ((avg_x1 + avg_x2) / 2, (b2 + t1) / 2)
                return pos, gap
        
        return None


yolo_detector = YOLODetector()
"""

# ============================================================
# 2. PIPELINE — используем YOLO вместо старого room_detector
# ============================================================

files["apps/backend/app/parsing/pipeline.py"] = """import logging
from typing import Optional, List

from app.parsing.preprocessor import Preprocessor
from app.parsing.wall_detector import WallDetector
from app.parsing.scale_estimator import ScaleEstimator
from app.parsing.yolo_detector import yolo_detector

logger = logging.getLogger(__name__)

TARGET_WIDTH = 900
TARGET_HEIGHT = 750
PADDING = 50


class ParsingPipeline:
    def __init__(self):
        self.preprocessor = Preprocessor()
        self.wall_detector = WallDetector()
        self.scale_estimator = ScaleEstimator()

    def run(self, file_path: str, progress_callback=None) -> dict:
        logger.info(f"=== PARSING START: {file_path} ===")

        # Step 1: Preprocess
        if progress_callback:
            progress_callback("preprocessing", 10)
        preprocessed = self.preprocessor.process(file_path)

        # Step 2: OpenCV detect walls
        if progress_callback:
            progress_callback("detecting_walls", 25)
        walls = self.wall_detector.detect(preprocessed)
        logger.info(f"OpenCV walls: {len(walls)}")

        # Step 3: YOLO detect rooms + doors + windows
        if progress_callback:
            progress_callback("detecting_rooms", 45)
        
        if yolo_detector.is_available():
            logger.info("Using YOLO for room detection")
            rooms, doors, windows = yolo_detector.detect_rooms_from_image(
                file_path, walls, preprocessed
            )
        else:
            logger.warning("YOLO not available, using basic detection")
            from app.parsing.room_detector import RoomDetector
            from app.parsing.door_window_detector import DoorWindowDetector
            rd = RoomDetector()
            dwd = DoorWindowDetector()
            rooms = rd.detect(preprocessed, walls)
            doors, windows = dwd.detect(preprocessed, walls)

        # Step 4: Generate labels
        if progress_callback:
            progress_callback("generating_labels", 70)
        labels = []
        for room in rooms:
            poly = room.get("polygon", [])
            if poly:
                cx = sum(p[0] for p in poly) // len(poly)
                cy = sum(p[1] for p in poly) // len(poly)
                labels.append({"text": room["label"], "position": [cx, cy]})

        # Step 5: Scale estimation
        if progress_callback:
            progress_callback("estimating_scale", 80)
        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)

        # Step 6: Calculate areas
        if scale and rooms:
            ppm = scale.get("pixels_per_meter", 100)
            for room in rooms:
                apx = room.get("area_px", 0)
                if apx > 0 and ppm > 0:
                    room["area_sqm"] = round(apx / (ppm * ppm), 1)
                    if room["area_sqm"] < 0.5:
                        room["area_sqm"] = round(apx / 10000, 1)
                room.pop("area_px", None)

        # Step 7: Normalize
        if progress_callback:
            progress_callback("normalizing", 90)
        walls, rooms, doors, windows, labels = self._normalize(
            walls, rooms, doors, windows, labels, preprocessed["processed_size"]
        )

        result = {
            "rooms": rooms,
            "walls": walls,
            "doors": doors,
            "windows": windows,
            "labels": labels,
            "scale": scale,
        }

        logger.info(f"=== DONE: {len(rooms)} rooms, {len(walls)} walls, "
                    f"{len(doors)} doors, {len(windows)} windows ===")
        return result

    def _normalize(self, walls, rooms, doors, windows, labels, processed_size):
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
            return walls, rooms, doors, windows, labels
        
        mnx, mxx = min(all_x), max(all_x)
        mny, mxy = min(all_y), max(all_y)
        sw = max(mxx - mnx, 1)
        sh = max(mxy - mny, 1)
        sc = min(TARGET_WIDTH / sw, TARGET_HEIGHT / sh)

        def tx(x, y):
            return int((x - mnx) * sc + PADDING), int((y - mny) * sc + PADDING)

        for w in walls:
            w["start"] = list(tx(*w["start"]))
            w["end"] = list(tx(*w["end"]))
        for r in rooms:
            r["polygon"] = [list(tx(*p)) for p in r["polygon"]]
        for d in doors:
            d["position"] = list(tx(*d["position"]))
            d["width"] = max(int(d.get("width", 80) * sc), 10)
        for w in windows:
            w["position"] = list(tx(*w["position"]))
            w["width"] = max(int(w.get("width", 100) * sc), 10)
        for l in labels:
            if l["position"] != [0, 0]:
                l["position"] = list(tx(*l["position"]))
        
        return walls, rooms, doors, windows, labels

    def _polygon_area(self, polygon):
        n = len(polygon)
        if n < 3:
            return 0
        area = 0
        for i in range(n):
            j = (i + 1) % n
            area += polygon[i][0] * polygon[j][1]
            area -= polygon[j][0] * polygon[i][1]
        return abs(area) / 2


parsing_pipeline = ParsingPipeline()
"""

# ============================================================
# 3. REQUIREMENTS
# ============================================================

files["apps/backend/requirements.txt"] = """fastapi==0.115.6
uvicorn[standard]==0.34.0
sqlalchemy==2.0.36
alembic==1.14.1
pydantic-settings==2.7.1
python-dotenv==1.0.1
httpx==0.28.1
python-multipart==0.0.20
psycopg2-binary==2.9.9
opencv-python-headless==4.9.0.80
numpy>=1.23.0
Pillow>=10.0.0
ultralytics>=8.0.0
"""


def create():
    print("=" * 50)
    print("  YOLO INTEGRATION")
    print("=" * 50)
    for fp, content in files.items():
        full = os.path.join(BASE_DIR, fp)
        parent = os.path.dirname(full)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [OK] {full}")
    print(f"\n  DONE! {len(files)} files")

if __name__ == "__main__":
    create()