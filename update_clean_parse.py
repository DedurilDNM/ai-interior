import os

BASE_DIR = "."
files = {}

files["apps/backend/app/parsing/preprocessor.py"] = '''import cv2
import numpy as np
from pathlib import Path
from PIL import Image
import logging

logger = logging.getLogger(__name__)


class Preprocessor:
    def __init__(self, target_width: int = 1500):
        self.target_width = target_width

    def process(self, file_path: str) -> dict:
        logger.info(f"Preprocessing: {file_path}")

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if path.suffix.lower() == ".pdf":
            img = self._pdf_to_image(file_path)
        else:
            img = cv2.imread(file_path)

        if img is None:
            raise ValueError(f"Cannot read image: {file_path}")

        original_h, original_w = img.shape[:2]
        logger.info(f"Original size: {original_w}x{original_h}")

        # Resize
        scale = self.target_width / original_w
        new_w = self.target_width
        new_h = int(original_h * scale)
        resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)

        # Grayscale
        if len(resized.shape) == 3:
            gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        else:
            gray = resized

        # Binary (inverted: walls = white)
        _, binary_raw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # === KEY STEP: Extract only THICK lines (walls) ===
        walls_only = self._extract_walls(binary_raw)

        logger.info(f"Preprocessed: {new_w}x{new_h}")

        return {
            "image_color": resized,
            "image_gray": gray,
            "image_binary": walls_only,
            "image_binary_raw": binary_raw,
            "original_size": (original_w, original_h),
            "processed_size": (new_w, new_h),
            "scale_factor": scale,
            "file_path": file_path,
        }

    def _extract_walls(self, binary):
        """Extract only thick structural lines (walls).
        Remove thin lines (dimensions, text, hatching).
        
        Strategy:
        1. Erode to remove thin lines
        2. Dilate back to restore wall thickness
        3. This kills text and dimension lines but keeps walls
        """
        h, w = binary.shape

        # Step 1: Calculate adaptive kernel size based on image
        # Walls are typically 5-15 pixels thick at 1500px width
        # Text/dimensions are 1-3 pixels thick
        wall_thickness = max(3, min(w, h) // 300)
        
        logger.info(f"  Wall extraction: estimated wall thickness = {wall_thickness}px")

        # Step 2: Remove small connected components (text characters)
        cleaned = self._remove_small_components(binary, min_area=200)

        # Step 3: Morphological opening to remove thin lines
        # Horizontal thin lines removal
        kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (1, wall_thickness))
        opened_h = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel_h)

        # Vertical thin lines removal  
        kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (wall_thickness, 1))
        opened_v = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel_v)

        # Combine: keep pixels that survived either horizontal or vertical opening
        walls = cv2.bitwise_or(opened_h, opened_v)

        # Step 4: Close small gaps in walls
        kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        walls = cv2.morphologyEx(walls, cv2.MORPH_CLOSE, kernel_close, iterations=2)

        # Step 5: Remove remaining small objects
        walls = self._remove_small_components(walls, min_area=500)

        # Step 6: Keep only elongated shapes (walls are long and thin)
        walls = self._keep_elongated(walls, min_aspect=3, min_length=50)

        logger.info(f"  Wall extraction complete")
        return walls

    def _remove_small_components(self, binary, min_area=200):
        """Remove connected components smaller than min_area pixels."""
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
        
        result = np.zeros_like(binary)
        kept = 0
        removed = 0
        
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            if area >= min_area:
                result[labels == i] = 255
                kept += 1
            else:
                removed += 1
        
        logger.info(f"  Small components: kept {kept}, removed {removed}")
        return result

    def _keep_elongated(self, binary, min_aspect=3, min_length=50):
        """Keep only elongated shapes (walls). Remove compact shapes (dots, characters)."""
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
        
        result = np.zeros_like(binary)
        kept = 0
        removed = 0
        
        for i in range(1, num_labels):
            w = stats[i, cv2.CC_STAT_WIDTH]
            h = stats[i, cv2.CC_STAT_HEIGHT]
            area = stats[i, cv2.CC_STAT_AREA]
            
            # Aspect ratio: how elongated is the shape
            aspect = max(w, h) / (min(w, h) + 1)
            max_dim = max(w, h)
            
            # Keep if: elongated enough OR very large (outer wall block)
            if (aspect >= min_aspect and max_dim >= min_length) or area > 5000:
                result[labels == i] = 255
                kept += 1
            else:
                removed += 1
        
        logger.info(f"  Elongated filter: kept {kept}, removed {removed}")
        return result

    def _pdf_to_image(self, file_path: str):
        try:
            pil_img = Image.open(file_path)
            pil_img = pil_img.convert("RGB")
            return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        except Exception as e:
            logger.warning(f"Cannot convert PDF: {e}")
            raise ValueError("Use PNG/JPG instead of PDF")
'''

files["apps/backend/app/parsing/pipeline.py"] = '''import logging
from typing import Optional, List

from app.parsing.preprocessor import Preprocessor
from app.parsing.wall_detector import WallDetector
from app.parsing.room_detector import RoomDetector
from app.parsing.scale_estimator import ScaleEstimator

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
        logger.info(f"=== CLEAN PARSING: {file_path} ===")

        # Step 1: Preprocess — extract only thick lines (walls)
        if progress_callback:
            progress_callback("preprocessing", 10)
        preprocessed = self.preprocessor.process(file_path)

        # Step 2: Detect walls from cleaned image
        if progress_callback:
            progress_callback("detecting_walls", 30)
        walls = self.wall_detector.detect(preprocessed)
        logger.info(f"Walls found: {len(walls)}")

        # Step 3: Detect rooms between walls
        if progress_callback:
            progress_callback("detecting_rooms", 55)
        rooms = self.room_detector.detect(preprocessed, walls)
        logger.info(f"Rooms found: {len(rooms)}")

        # Step 4: Detect doors (gaps in walls)
        if progress_callback:
            progress_callback("detecting_doors", 70)
        doors = self._detect_doors(walls)
        logger.info(f"Doors found: {len(doors)}")

        # Step 5: Labels
        if progress_callback:
            progress_callback("generating_labels", 80)
        labels = []
        for room in rooms:
            poly = room.get("polygon", [])
            if poly:
                cx = sum(p[0] for p in poly) // len(poly)
                cy = sum(p[1] for p in poly) // len(poly)
                labels.append({"text": room["label"], "position": [cx, cy]})

        # Step 6: Scale
        if progress_callback:
            progress_callback("estimating_scale", 88)
        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)

        # Step 7: Areas
        if scale and rooms:
            ppm = scale.get("pixels_per_meter", 100)
            for room in rooms:
                apx = room.get("area_px", 0)
                if apx > 0 and ppm > 0:
                    room["area_sqm"] = round(apx / (ppm * ppm), 1)
                    if room["area_sqm"] < 0.5:
                        room["area_sqm"] = round(apx / 10000, 1)
                room.pop("area_px", None)

        # Step 8: Normalize
        if progress_callback:
            progress_callback("normalizing", 95)
        walls, rooms, doors, windows, labels = self._normalize(
            walls, rooms, doors, [], labels, preprocessed["processed_size"]
        )

        # Re-number walls
        for i, w in enumerate(walls):
            w["id"] = f"wall_{i+1}"

        result = {
            "rooms": rooms,
            "walls": walls,
            "doors": doors,
            "windows": [],
            "labels": labels,
            "scale": scale,
            "method": "clean_opencv",
        }

        logger.info(f"=== RESULT: {len(rooms)} rooms, {len(walls)} walls, {len(doors)} doors ===")
        return result

    def _detect_doors(self, walls):
        """Detect doors as gaps between collinear wall segments."""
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
                s1, e1 = w1["start"], w1["end"]
                s2, e2 = w2["start"], w2["end"]
                
                # Same Y level?
                if abs((s1[1]+e1[1])/2 - (s2[1]+e2[1])/2) > 25:
                    continue
                
                # Find gap
                r1 = max(s1[0], e1[0])
                l2 = min(s2[0], e2[0])
                r2 = max(s2[0], e2[0])
                l1 = min(s1[0], e1[0])
                
                gap = max(l2 - r1, l1 - r2)
                if 30 < gap < 200:
                    door_idx += 1
                    if l2 - r1 > l1 - r2:
                        px = (r1 + l2) // 2
                    else:
                        px = (r2 + l1) // 2
                    py = int((s1[1]+e1[1]+s2[1]+e2[1]) / 4)
                    doors.append({
                        "id": f"door_{door_idx}",
                        "position": [px, py],
                        "width": int(gap),
                    })

        # Check vertical walls for gaps
        for i, w1 in enumerate(v_walls):
            for j, w2 in enumerate(v_walls):
                if i >= j:
                    continue
                s1, e1 = w1["start"], w1["end"]
                s2, e2 = w2["start"], w2["end"]
                
                if abs((s1[0]+e1[0])/2 - (s2[0]+e2[0])/2) > 25:
                    continue
                
                b1 = max(s1[1], e1[1])
                t2 = min(s2[1], e2[1])
                b2 = max(s2[1], e2[1])
                t1 = min(s1[1], e1[1])
                
                gap = max(t2 - b1, t1 - b2)
                if 30 < gap < 200:
                    door_idx += 1
                    px = int((s1[0]+e1[0]+s2[0]+e2[0]) / 4)
                    if t2 - b1 > t1 - b2:
                        py = (b1 + t2) // 2
                    else:
                        py = (b2 + t1) // 2
                    doors.append({
                        "id": f"door_{door_idx}",
                        "position": [px, py],
                        "width": int(gap),
                    })

        return doors

    def _normalize(self, walls, rooms, doors, windows, labels, processed_size):
        all_x, all_y = [], []
        for w in walls:
            all_x.extend([w["start"][0], w["end"][0]])
            all_y.extend([w["start"][1], w["end"][1]])
        for r in rooms:
            for p in r["polygon"]:
                all_x.append(p[0]); all_y.append(p[1])
        for d in doors:
            all_x.append(d["position"][0]); all_y.append(d["position"][1])
        for w in windows:
            all_x.append(w["position"][0]); all_y.append(w["position"][1])
        if not all_x:
            return walls, rooms, doors, windows, labels
        mnx, mxx = min(all_x), max(all_x)
        mny, mxy = min(all_y), max(all_y)
        sw = max(mxx-mnx, 1)
        sh = max(mxy-mny, 1)
        sc = min(TARGET_WIDTH/sw, TARGET_HEIGHT/sh)
        def tx(x, y):
            return int((x-mnx)*sc+PADDING), int((y-mny)*sc+PADDING)
        for w in walls:
            w["start"] = list(tx(*w["start"]))
            w["end"] = list(tx(*w["end"]))
        for r in rooms:
            r["polygon"] = [list(tx(*p)) for p in r["polygon"]]
        for d in doors:
            d["position"] = list(tx(*d["position"]))
            d["width"] = max(int(d.get("width",80)*sc), 10)
        for w in windows:
            w["position"] = list(tx(*w["position"]))
            w["width"] = max(int(w.get("width",100)*sc), 10)
        for l in labels:
            if l["position"] != [0,0]:
                l["position"] = list(tx(*l["position"]))
        return walls, rooms, doors, windows, labels


parsing_pipeline = ParsingPipeline()
'''


def create():
    print("=" * 50)
    print("  CLEAN OPENCV PARSING")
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