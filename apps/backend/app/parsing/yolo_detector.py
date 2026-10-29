import cv2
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
