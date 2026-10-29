import os

BASE_DIR = "."
files = {}

files["apps/backend/app/parsing/yolo_detector.py"] = """import cv2
import numpy as np
import logging
from pathlib import Path
from typing import List, Tuple
from ultralytics import YOLO

logger = logging.getLogger(__name__)

# Path to our trained model
MODEL_PATH = Path(__file__).parent / "best.pt"

ROOM_LABELS = {
    "corridor": "Corridor",
    "bathroom": "Bathroom",
    "bedroom": "Bedroom",
    "kitchen": "Kitchen",
    "living_room": "Living Room",
}


class YOLODetector:

    def __init__(self):
        self.model = None
        if MODEL_PATH.exists():
            try:
                self.model = YOLO(str(MODEL_PATH))
                logger.info(f"YOLO trained model loaded: {MODEL_PATH}")
            except Exception as e:
                logger.error(f"YOLO load failed: {e}")
        else:
            logger.warning(f"YOLO model not found: {MODEL_PATH}")

    def is_available(self) -> bool:
        return self.model is not None

    def detect(self, image_path: str, preprocessed: dict) -> dict:
        if not self.model:
            return {"walls": [], "doors": [], "windows": []}

        logger.info(f"YOLO detecting on: {image_path}")

        proc_w, proc_h = preprocessed["processed_size"]

        # Run YOLO
        results = self.model(image_path, verbose=False, conf=0.25)

        walls = []
        doors = []
        windows = []

        wall_idx = 0
        door_idx = 0
        win_idx = 0

        for result in results:
            if result.boxes is None:
                continue

            for box in result.boxes:
                cls = int(box.cls[0])
                conf = float(box.conf[0])
                x1, y1, x2, y2 = box.xyxy[0].tolist()

                class_name = self.model.names.get(cls, "unknown")

                logger.info(f"  YOLO: {class_name} ({conf:.2f}) [{x1:.0f},{y1:.0f},{x2:.0f},{y2:.0f}]")

                if class_name == "wall":
                    wall_idx += 1
                    # Convert box to wall line (center line of the box)
                    cx1, cy1, cx2, cy2 = int(x1), int(y1), int(x2), int(y2)
                    w = cx2 - cx1
                    h = cy2 - cy1

                    if w > h:
                        # Horizontal wall
                        mid_y = (cy1 + cy2) // 2
                        walls.append({
                            "id": f"wall_{wall_idx}",
                            "start": [cx1, mid_y],
                            "end": [cx2, mid_y],
                            "thickness": max(h, 4),
                        })
                    else:
                        # Vertical wall
                        mid_x = (cx1 + cx2) // 2
                        walls.append({
                            "id": f"wall_{wall_idx}",
                            "start": [mid_x, cy1],
                            "end": [mid_x, cy2],
                            "thickness": max(w, 4),
                        })

                elif class_name == "door":
                    door_idx += 1
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    w = int(x2 - x1)
                    doors.append({
                        "id": f"door_{door_idx}",
                        "position": [cx, cy],
                        "width": w,
                    })

                elif class_name == "window":
                    win_idx += 1
                    cx = int((x1 + x2) / 2)
                    cy = int((y1 + y2) / 2)
                    w = int(x2 - x1)
                    windows.append({
                        "id": f"win_{win_idx}",
                        "position": [cx, cy],
                        "width": w,
                    })

        logger.info(f"YOLO result: {len(walls)} walls, {len(doors)} doors, {len(windows)} windows")

        return {
            "walls": walls,
            "doors": doors,
            "windows": windows,
        }


yolo_detector = YOLODetector()
"""

files["apps/backend/app/parsing/pipeline.py"] = """import logging
from typing import Optional, List

from app.parsing.preprocessor import Preprocessor
from app.parsing.wall_detector import WallDetector
from app.parsing.room_detector import RoomDetector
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
        self.room_detector = RoomDetector()
        self.scale_estimator = ScaleEstimator()

    def run(self, file_path: str, progress_callback=None) -> dict:
        logger.info(f"=== PARSING START: {file_path} ===")

        # Step 1: Preprocess
        if progress_callback:
            progress_callback("preprocessing", 10)
        preprocessed = self.preprocessor.process(file_path)

        # Step 2: Try YOLO trained model first
        yolo_walls = []
        yolo_doors = []
        yolo_windows = []

        if yolo_detector.is_available():
            if progress_callback:
                progress_callback("yolo_detecting", 25)
            yolo_result = yolo_detector.detect(file_path, preprocessed)
            yolo_walls = yolo_result.get("walls", [])
            yolo_doors = yolo_result.get("doors", [])
            yolo_windows = yolo_result.get("windows", [])
            logger.info(f"YOLO: {len(yolo_walls)} walls, {len(yolo_doors)} doors, {len(yolo_windows)} windows")

        # Step 3: Also run OpenCV wall detection
        if progress_callback:
            progress_callback("opencv_detecting", 40)
        opencv_walls = self.wall_detector.detect(preprocessed)
        logger.info(f"OpenCV: {len(opencv_walls)} walls")

        # Step 4: Merge results - YOLO takes priority, OpenCV fills gaps
        if progress_callback:
            progress_callback("merging", 55)

        if yolo_walls:
            # Use YOLO walls as primary
            walls = yolo_walls
            # Add OpenCV walls that don't overlap with YOLO walls
            for cv_wall in opencv_walls:
                if not self._wall_overlaps(cv_wall, yolo_walls):
                    walls.append(cv_wall)
            logger.info(f"Merged walls: {len(walls)} (YOLO: {len(yolo_walls)} + OpenCV extra: {len(walls) - len(yolo_walls)})")
        else:
            walls = opencv_walls
            logger.info(f"Using OpenCV walls only: {len(walls)}")

        doors = yolo_doors
        windows = yolo_windows

        # Step 5: Detect rooms from walls
        if progress_callback:
            progress_callback("detecting_rooms", 65)
        rooms = self.room_detector.detect(preprocessed, walls)

        # Step 6: Generate labels
        if progress_callback:
            progress_callback("generating_labels", 75)
        labels = []
        for room in rooms:
            poly = room.get("polygon", [])
            if poly:
                cx = sum(p[0] for p in poly) // len(poly)
                cy = sum(p[1] for p in poly) // len(poly)
                labels.append({"text": room["label"], "position": [cx, cy]})

        # Step 7: Scale
        if progress_callback:
            progress_callback("estimating_scale", 85)
        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)

        # Step 8: Calculate areas
        if scale and rooms:
            ppm = scale.get("pixels_per_meter", 100)
            for room in rooms:
                apx = room.get("area_px", 0)
                if apx > 0 and ppm > 0:
                    room["area_sqm"] = round(apx / (ppm * ppm), 1)
                    if room["area_sqm"] < 0.5:
                        room["area_sqm"] = round(apx / 10000, 1)
                room.pop("area_px", None)

        # Step 9: Normalize
        if progress_callback:
            progress_callback("normalizing", 92)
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
            "detection_method": "yolo+opencv" if yolo_walls else "opencv",
        }

        logger.info(f"=== DONE: {len(rooms)} rooms, {len(walls)} walls, "
                    f"{len(doors)} doors, {len(windows)} windows ===")
        return result

    def _wall_overlaps(self, wall, wall_list, threshold=30):
        ws = wall["start"]
        we = wall["end"]
        wm = [(ws[0]+we[0])/2, (ws[1]+we[1])/2]

        for w in wall_list:
            s = w["start"]
            e = w["end"]
            m = [(s[0]+e[0])/2, (s[1]+e[1])/2]
            dist = ((wm[0]-m[0])**2 + (wm[1]-m[1])**2) ** 0.5
            if dist < threshold:
                return True
        return False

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


parsing_pipeline = ParsingPipeline()
"""


def create():
    print("=" * 50)
    print("  CONNECT TRAINED YOLO MODEL")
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