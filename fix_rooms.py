import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. PREPROCESSOR — удаляем текст перед детекцией
# ============================================================

files["apps/backend/app/parsing/preprocessor.py"] = (
    "import cv2\n"
    "import numpy as np\n"
    "from pathlib import Path\n"
    "from PIL import Image\n"
    "import logging\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class Preprocessor:\n"
    "    def __init__(self, target_width: int = 1500):\n"
    "        self.target_width = target_width\n\n"
    "    def process(self, file_path: str) -> dict:\n"
    '        logger.info(f"Preprocessing: {file_path}")\n\n'
    "        path = Path(file_path)\n"
    "        if not path.exists():\n"
    '            raise FileNotFoundError(f"File not found: {file_path}")\n\n'
    '        if path.suffix.lower() == ".pdf":\n'
    "            img = self._pdf_to_image(file_path)\n"
    "        else:\n"
    "            img = cv2.imread(file_path)\n\n"
    "        if img is None:\n"
    '            raise ValueError(f"Cannot read image: {file_path}")\n\n'
    "        original_h, original_w = img.shape[:2]\n"
    '        logger.info(f"Original size: {original_w}x{original_h}")\n\n'
    "        # Resize\n"
    "        scale = self.target_width / original_w\n"
    "        new_w = self.target_width\n"
    "        new_h = int(original_h * scale)\n"
    "        resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)\n\n"
    "        # Grayscale\n"
    "        if len(resized.shape) == 3:\n"
    "            gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)\n"
    "        else:\n"
    "            gray = resized\n\n"
    "        # Binary threshold (inverted: walls = white)\n"
    "        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)\n\n"
    "        # Remove text: keep only thick structures (walls)\n"
    "        # Text is thin, walls are thick\n"
    "        cleaned = self._remove_text(binary)\n\n"
    '        logger.info(f"Preprocessed: {new_w}x{new_h}")\n\n'
    "        return {\n"
    '            "image_color": resized,\n'
    '            "image_gray": gray,\n'
    '            "image_binary": cleaned,\n'
    '            "image_binary_raw": binary,\n'
    '            "original_size": (original_w, original_h),\n'
    '            "processed_size": (new_w, new_h),\n'
    '            "scale_factor": scale,\n'
    '            "file_path": file_path,\n'
    "        }\n\n"
    "    def _remove_text(self, binary):\n"
    '        \"\"\"Remove text by keeping only large connected components (walls).\"\"\"\n'
    "        # Find connected components\n"
    "        num_labels, labels, stats, centroids = cv2.connectedComponentsWithStats(\n"
    "            binary, connectivity=8\n"
    "        )\n\n"
    "        # Create clean image with only large components (walls)\n"
    "        cleaned = np.zeros_like(binary)\n\n"
    "        for i in range(1, num_labels):  # skip background (0)\n"
    "            area = stats[i, cv2.CC_STAT_AREA]\n"
    "            width = stats[i, cv2.CC_STAT_WIDTH]\n"
    "            height = stats[i, cv2.CC_STAT_HEIGHT]\n\n"
    "            # Walls are large and elongated\n"
    "            # Text characters are small\n"
    "            is_wall = False\n\n"
    "            # Large area = likely wall\n"
    "            if area > 500:\n"
    "                is_wall = True\n\n"
    "            # Long and thin = likely wall\n"
    "            aspect = max(width, height) / (min(width, height) + 1)\n"
    "            if aspect > 5 and area > 200:\n"
    "                is_wall = True\n\n"
    "            # Very small = definitely text or noise\n"
    "            if area < 100:\n"
    "                is_wall = False\n\n"
    "            # Text-like: moderate area but compact shape\n"
    "            if area < 300 and aspect < 3:\n"
    "                is_wall = False\n\n"
    "            if is_wall:\n"
    "                cleaned[labels == i] = 255\n\n"
    '        logger.info(f"Text removal: {num_labels} components -> kept walls")\n\n'
    "        # Close small gaps\n"
    "        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))\n"
    "        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel, iterations=2)\n\n"
    "        return cleaned\n\n"
    "    def _pdf_to_image(self, file_path: str):\n"
    "        try:\n"
    "            pil_img = Image.open(file_path)\n"
    '            pil_img = pil_img.convert("RGB")\n'
    "            return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)\n"
    "        except Exception as e:\n"
    '            logger.warning(f"Cannot convert PDF: {e}")\n'
    "            raise ValueError(\"Use PNG/JPG instead of PDF\")\n"
)

# ============================================================
# 2. WALL DETECTOR — фильтруем короткие линии (текст)
# ============================================================

files["apps/backend/app/parsing/wall_detector.py"] = (
    "import cv2\n"
    "import numpy as np\n"
    "import logging\n"
    "from typing import List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class WallDetector:\n"
    "    def __init__(self):\n"
    "        self.min_line_length = 80  # increased to skip text\n"
    "        self.max_line_gap = 15\n"
    "        self.merge_distance = 20\n\n"
    "    def detect(self, preprocessed: dict) -> List[dict]:\n"
    '        logger.info("Detecting walls...")\n\n'
    '        binary = preprocessed["image_binary"]\n\n'
    "        # Edge detection\n"
    "        edges = cv2.Canny(binary, 50, 150, apertureSize=3)\n\n"
    "        # Hough Line Transform\n"
    "        lines = cv2.HoughLinesP(\n"
    "            edges,\n"
    "            rho=1,\n"
    "            theta=np.pi / 180,\n"
    "            threshold=50,\n"
    "            minLineLength=self.min_line_length,\n"
    "            maxLineGap=self.max_line_gap,\n"
    "        )\n\n"
    "        if lines is None:\n"
    '            logger.warning("No lines detected")\n'
    "            return []\n\n"
    "        segments = []\n"
    "        for line in lines:\n"
    "            x1, y1, x2, y2 = line[0]\n"
    "            length = np.sqrt((x2-x1)**2 + (y2-y1)**2)\n"
    "            # Skip short segments (likely text remnants)\n"
    "            if length < self.min_line_length:\n"
    "                continue\n"
    "            segments.append(((x1, y1), (x2, y2)))\n\n"
    '        logger.info(f"Raw lines: {len(segments)}")\n\n'
    "        # Keep only horizontal and vertical\n"
    "        filtered = self._filter_hv_lines(segments, angle_tolerance=12)\n"
    '        logger.info(f"H/V lines: {len(filtered)}")\n\n'
    "        # Merge close parallel lines\n"
    "        merged = self._merge_lines(filtered)\n"
    '        logger.info(f"After merge: {len(merged)}")\n\n'
    "        # Convert to wall dicts\n"
    "        walls = []\n"
    "        for i, ((x1, y1), (x2, y2)) in enumerate(merged):\n"
    "            length = np.sqrt((x2-x1)**2 + (y2-y1)**2)\n"
    "            # Final filter: skip if too short after merging\n"
    "            if length < 60:\n"
    "                continue\n"
    "            walls.append({\n"
    '                "id": f"wall_{i+1}",\n'
    '                "start": [int(x1), int(y1)],\n'
    '                "end": [int(x2), int(y2)],\n'
    '                "thickness": 15,\n'
    "            })\n\n"
    '        logger.info(f"Walls detected: {len(walls)}")\n'
    "        return walls\n\n"
    "    def _filter_hv_lines(self, segments, angle_tolerance=12):\n"
    "        filtered = []\n"
    "        for (x1, y1), (x2, y2) in segments:\n"
    "            angle = abs(np.degrees(np.arctan2(y2 - y1, x2 - x1)))\n"
    "            is_h = angle < angle_tolerance or angle > (180 - angle_tolerance)\n"
    "            is_v = abs(angle - 90) < angle_tolerance\n"
    "            if is_h or is_v:\n"
    "                if is_h and x1 > x2:\n"
    "                    x1, y1, x2, y2 = x2, y2, x1, y1\n"
    "                elif is_v and y1 > y2:\n"
    "                    x1, y1, x2, y2 = x2, y2, x1, y1\n"
    "                filtered.append(((x1, y1), (x2, y2)))\n"
    "        return filtered\n\n"
    "    def _merge_lines(self, segments):\n"
    "        if not segments:\n"
    "            return []\n"
    "        merged = list(segments)\n"
    "        changed = True\n"
    "        iters = 0\n"
    "        while changed and iters < 10:\n"
    "            changed = False\n"
    "            iters += 1\n"
    "            new_merged = []\n"
    "            used = set()\n"
    "            for i in range(len(merged)):\n"
    "                if i in used:\n"
    "                    continue\n"
    "                best = None\n"
    "                for j in range(i+1, len(merged)):\n"
    "                    if j in used:\n"
    "                        continue\n"
    "                    if self._can_merge(merged[i], merged[j]):\n"
    "                        best = j\n"
    "                        break\n"
    "                if best is not None:\n"
    "                    new_merged.append(self._do_merge(merged[i], merged[best]))\n"
    "                    used.add(i)\n"
    "                    used.add(best)\n"
    "                    changed = True\n"
    "                else:\n"
    "                    new_merged.append(merged[i])\n"
    "                    used.add(i)\n"
    "            merged = new_merged\n"
    "        return merged\n\n"
    "    def _can_merge(self, l1, l2):\n"
    "        (x1,y1),(x2,y2) = l1\n"
    "        (x3,y3),(x4,y4) = l2\n"
    "        h1 = abs(y2-y1) < abs(x2-x1)\n"
    "        h2 = abs(y4-y3) < abs(x4-x3)\n"
    "        if h1 != h2:\n"
    "            return False\n"
    "        d = self.merge_distance\n"
    "        if h1:\n"
    "            if abs((y1+y2)/2 - (y3+y4)/2) > d:\n"
    "                return False\n"
    "            if max(min(x1,x2), min(x3,x4)) > min(max(x1,x2), max(x3,x4)) + d:\n"
    "                return False\n"
    "            return True\n"
    "        else:\n"
    "            if abs((x1+x2)/2 - (x3+x4)/2) > d:\n"
    "                return False\n"
    "            if max(min(y1,y2), min(y3,y4)) > min(max(y1,y2), max(y3,y4)) + d:\n"
    "                return False\n"
    "            return True\n\n"
    "    def _do_merge(self, l1, l2):\n"
    "        (x1,y1),(x2,y2) = l1\n"
    "        (x3,y3),(x4,y4) = l2\n"
    "        h = abs(y2-y1) < abs(x2-x1)\n"
    "        if h:\n"
    "            avg_y = int(np.mean([y1,y2,y3,y4]))\n"
    "            return ((min(x1,x2,x3,x4), avg_y), (max(x1,x2,x3,x4), avg_y))\n"
    "        else:\n"
    "            avg_x = int(np.mean([x1,x2,x3,x4]))\n"
    "            return ((avg_x, min(y1,y2,y3,y4)), (avg_x, max(y1,y2,y3,y4)))\n"
)

# ============================================================
# 3. ROOM DETECTOR — flood fill подход
# ============================================================

files["apps/backend/app/parsing/room_detector.py"] = (
    "import cv2\n"
    "import numpy as np\n"
    "import logging\n"
    "from typing import List\n\n"
    "logger = logging.getLogger(__name__)\n\n"
    "ROOM_LABELS = {\n"
    '    "corridor": "Corridor",\n'
    '    "bathroom": "Bathroom",\n'
    '    "bedroom": "Bedroom",\n'
    '    "kitchen": "Kitchen",\n'
    '    "living_room": "Living Room",\n'
    "}\n\n\n"
    "class RoomDetector:\n"
    "    def __init__(self):\n"
    "        self.min_room_area_ratio = 0.005  # min 0.5% of image\n"
    "        self.max_room_area_ratio = 0.6    # max 60% of image\n\n"
    "    def detect(self, preprocessed: dict, walls: List[dict]) -> List[dict]:\n"
    '        logger.info("Detecting rooms using flood fill...")\n\n'
    '        binary = preprocessed["image_binary"]\n'
    '        proc_w, proc_h = preprocessed["processed_size"]\n'
    "        total_area = proc_w * proc_h\n\n"
    "        # Create wall mask — thick walls to ensure rooms are closed\n"
    "        wall_mask = np.zeros((proc_h, proc_w), dtype=np.uint8)\n\n"
    "        # Draw walls from detected wall segments\n"
    "        for wall in walls:\n"
    '            pt1 = tuple(wall["start"])\n'
    '            pt2 = tuple(wall["end"])\n'
    "            cv2.line(wall_mask, pt1, pt2, 255, 20)  # thick lines\n\n"
    "        # Also use binary image walls\n"
    "        # Dilate binary to close gaps\n"
    "        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))\n"
    "        thick_binary = cv2.dilate(binary, kernel, iterations=3)\n\n"
    "        # Combine: walls from both sources\n"
    "        combined_walls = cv2.bitwise_or(wall_mask, thick_binary)\n\n"
    "        # Rooms = areas between walls (white in inverted image)\n"
    "        rooms_mask = cv2.bitwise_not(combined_walls)\n\n"
    "        # Clean small noise\n"
    "        kernel_small = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))\n"
    "        rooms_mask = cv2.morphologyEx(rooms_mask, cv2.MORPH_OPEN, kernel_small, iterations=2)\n\n"
    "        # Find contours of room areas\n"
    "        contours, _ = cv2.findContours(\n"
    "            rooms_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE\n"
    "        )\n\n"
    '        logger.info(f"Contours found: {len(contours)}")\n\n'
    "        rooms = []\n"
    "        room_idx = 0\n\n"
    "        # Sort contours by area (largest first)\n"
    "        contours = sorted(contours, key=cv2.contourArea, reverse=True)\n\n"
    "        for contour in contours:\n"
    "            area_px = cv2.contourArea(contour)\n"
    "            area_ratio = area_px / total_area\n\n"
    "            # Filter by area\n"
    "            if area_ratio < self.min_room_area_ratio:\n"
    "                continue\n"
    "            if area_ratio > self.max_room_area_ratio:\n"
    "                continue\n\n"
    "            # Get bounding rect\n"
    "            x, y, w, h = cv2.boundingRect(contour)\n\n"
    "            # Skip very thin shapes (not rooms)\n"
    "            if w < 30 or h < 30:\n"
    "                continue\n"
    "            aspect = max(w, h) / (min(w, h) + 1)\n"
    "            if aspect > 8:  # too elongated = not a room\n"
    "                continue\n\n"
    "            # Simplify polygon\n"
    "            epsilon = 0.02 * cv2.arcLength(contour, True)\n"
    "            approx = cv2.approxPolyDP(contour, epsilon, True)\n"
    "            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx]\n\n"
    "            # If too complex, use bounding rect\n"
    "            if len(polygon) > 10:\n"
    "                polygon = [\n"
    "                    [x, y], [x + w, y],\n"
    "                    [x + w, y + h], [x, y + h],\n"
    "                ]\n\n"
    "            # Classify room type by area\n"
    "            room_type = self._classify_by_area(area_ratio)\n\n"
    "            room_idx += 1\n"
    "            rooms.append({\n"
    '                "id": f"room_{room_idx}",\n'
    '                "type": room_type,\n'
    '                "label": ROOM_LABELS.get(room_type, room_type),\n'
    '                "polygon": polygon,\n'
    '                "area_sqm": 0,  # will be calculated by pipeline\n'
    '                "area_px": float(area_px),\n'
    "            })\n\n"
    '        logger.info(f"Rooms detected: {len(rooms)}")\n'
    "        return rooms\n\n"
    "    def _classify_by_area(self, area_ratio: float) -> str:\n"
    '        \"\"\"Classify room type by area ratio.\"\"\"\n'
    "        if area_ratio < 0.03:\n"
    '            return "corridor"\n'
    "        elif area_ratio < 0.06:\n"
    '            return "bathroom"\n'
    "        elif area_ratio < 0.12:\n"
    '            return "bedroom"\n'
    "        elif area_ratio < 0.18:\n"
    '            return "kitchen"\n'
    "        else:\n"
    '            return "living_room"\n'
)

# ============================================================
# 4. PIPELINE — пересчитываем площади правильно
# ============================================================

files["apps/backend/app/parsing/pipeline.py"] = (
    "import logging\n"
    "from typing import Optional, List\n\n"
    "from app.parsing.preprocessor import Preprocessor\n"
    "from app.parsing.wall_detector import WallDetector\n"
    "from app.parsing.room_detector import RoomDetector\n"
    "from app.parsing.door_window_detector import DoorWindowDetector\n"
    "from app.parsing.ocr_extractor import OCRExtractor\n"
    "from app.parsing.scale_estimator import ScaleEstimator\n\n"
    "logger = logging.getLogger(__name__)\n\n"
    "TARGET_WIDTH = 900\n"
    "TARGET_HEIGHT = 750\n"
    "PADDING = 50\n\n\n"
    "class ParsingPipeline:\n"
    "    def __init__(self):\n"
    "        self.preprocessor = Preprocessor()\n"
    "        self.wall_detector = WallDetector()\n"
    "        self.room_detector = RoomDetector()\n"
    "        self.door_window_detector = DoorWindowDetector()\n"
    "        self.ocr_extractor = OCRExtractor()\n"
    "        self.scale_estimator = ScaleEstimator()\n\n"
    "    def run(self, file_path: str, progress_callback=None) -> dict:\n"
    '        logger.info(f"=== PARSING PIPELINE START: {file_path} ===")\n\n'
    "        # Step 1: Preprocess\n"
    "        if progress_callback:\n"
    '            progress_callback("preprocessing", 10)\n'
    "        preprocessed = self.preprocessor.process(file_path)\n\n"
    "        # Step 2: Detect walls\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_walls", 30)\n'
    "        walls = self.wall_detector.detect(preprocessed)\n\n"
    "        # Step 3: Detect rooms\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_rooms", 50)\n'
    "        rooms = self.room_detector.detect(preprocessed, walls)\n\n"
    "        # Step 4: Detect doors/windows\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_doors_windows", 70)\n'
    "        doors, windows = self.door_window_detector.detect(preprocessed, walls)\n\n"
    "        # Step 5: OCR\n"
    "        if progress_callback:\n"
    '            progress_callback("ocr", 85)\n'
    "        labels = self.ocr_extractor.extract(preprocessed)\n\n"
    "        # Generate labels from rooms if OCR empty\n"
    "        if not labels and rooms:\n"
    "            for room in rooms:\n"
    '                polygon = room.get("polygon", [])\n'
    "                if polygon:\n"
    "                    cx = sum(p[0] for p in polygon) // len(polygon)\n"
    "                    cy = sum(p[1] for p in polygon) // len(polygon)\n"
    "                    labels.append({\n"
    '                        "text": room["label"],\n'
    '                        "position": [cx, cy],\n'
    "                    })\n\n"
    "        # Step 6: Scale estimation\n"
    "        if progress_callback:\n"
    '            progress_callback("estimating_scale", 90)\n'
    "        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)\n\n"
    "        # Step 7: Normalize coordinates\n"
    "        if progress_callback:\n"
    '            progress_callback("normalizing", 95)\n\n'
    "        walls, rooms, doors, windows, labels = self._normalize(\n"
    '            walls, rooms, doors, windows, labels, preprocessed["processed_size"]\n'
    "        )\n\n"
    "        # Recalculate areas after normalization\n"
    "        if scale and rooms:\n"
    '            orig_w = preprocessed["processed_size"][0]\n'
    "            norm_scale = TARGET_WIDTH / max(orig_w, 1)\n"
    '            ppm = scale["pixels_per_meter"] * norm_scale\n'
    "            if ppm > 0:\n"
    "                for room in rooms:\n"
    '                    area_px = self._polygon_area(room["polygon"])\n'
    '                    room["area_sqm"] = round(area_px / (ppm * ppm), 1)\n'
    '                    if room["area_sqm"] < 0.5:\n'
    '                        room["area_sqm"] = round(area_px / 5000, 1)\n'
    "                    # Remove internal field\n"
    '                    room.pop("area_px", None)\n'
    '            scale["pixels_per_meter"] = round(ppm, 1)\n\n'
    "        result = {\n"
    '            "rooms": rooms,\n'
    '            "walls": walls,\n'
    '            "doors": doors,\n'
    '            "windows": windows,\n'
    '            "labels": labels,\n'
    '            "scale": scale,\n'
    "        }\n\n"
    '        logger.info(f"=== PARSING COMPLETE: {len(rooms)} rooms, {len(walls)} walls, "\n'
    '                    f"{len(doors)} doors, {len(windows)} windows ===")\n\n'
    "        return result\n\n"
    "    def _normalize(self, walls, rooms, doors, windows, labels, processed_size):\n"
    "        proc_w, proc_h = processed_size\n\n"
    "        all_x = []\n"
    "        all_y = []\n"
    "        for w in walls:\n"
    '            all_x.extend([w["start"][0], w["end"][0]])\n'
    '            all_y.extend([w["start"][1], w["end"][1]])\n'
    "        for r in rooms:\n"
    '            for p in r["polygon"]:\n'
    "                all_x.append(p[0])\n"
    "                all_y.append(p[1])\n"
    "        for d in doors:\n"
    '            all_x.append(d["position"][0])\n'
    '            all_y.append(d["position"][1])\n'
    "        for w in windows:\n"
    '            all_x.append(w["position"][0])\n'
    '            all_y.append(w["position"][1])\n\n'
    "        if not all_x or not all_y:\n"
    "            return walls, rooms, doors, windows, labels\n\n"
    "        min_x, max_x = min(all_x), max(all_x)\n"
    "        min_y, max_y = min(all_y), max(all_y)\n"
    "        src_w = max_x - min_x if max_x > min_x else 1\n"
    "        src_h = max_y - min_y if max_y > min_y else 1\n\n"
    "        scale_x = TARGET_WIDTH / src_w\n"
    "        scale_y = TARGET_HEIGHT / src_h\n"
    "        scale = min(scale_x, scale_y)\n\n"
    "        def tx(x, y):\n"
    "            return int((x - min_x) * scale + PADDING), int((y - min_y) * scale + PADDING)\n\n"
    "        for w in walls:\n"
    '            sx, sy = tx(w["start"][0], w["start"][1])\n'
    '            ex, ey = tx(w["end"][0], w["end"][1])\n'
    '            w["start"] = [sx, sy]\n'
    '            w["end"] = [ex, ey]\n\n'
    "        for r in rooms:\n"
    '            r["polygon"] = [[nx, ny] for nx, ny in [tx(p[0], p[1]) for p in r["polygon"]]]\n\n'
    "        for d in doors:\n"
    '            dx, dy = tx(d["position"][0], d["position"][1])\n'
    '            d["position"] = [dx, dy]\n'
    '            d["width"] = max(int(d["width"] * scale), 10)\n\n'
    "        for w in windows:\n"
    '            wx, wy = tx(w["position"][0], w["position"][1])\n'
    '            w["position"] = [wx, wy]\n'
    '            w["width"] = max(int(w["width"] * scale), 10)\n\n'
    "        for l in labels:\n"
    '            lx, ly = tx(l["position"][0], l["position"][1])\n'
    '            l["position"] = [lx, ly]\n\n'
    '        logger.info(f"Normalized: ({src_w}x{src_h}) -> ({TARGET_WIDTH}x{TARGET_HEIGHT}), scale={scale:.2f}")\n'
    "        return walls, rooms, doors, windows, labels\n\n"
    "    def _polygon_area(self, polygon):\n"
    "        n = len(polygon)\n"
    "        if n < 3:\n"
    "            return 0\n"
    "        area = 0\n"
    "        for i in range(n):\n"
    "            j = (i + 1) % n\n"
    "            area += polygon[i][0] * polygon[j][1]\n"
    "            area -= polygon[j][0] * polygon[i][1]\n"
    "        return abs(area) / 2\n\n\n"
    "parsing_pipeline = ParsingPipeline()\n"
)

# ============================================================
# 5. ТЕСТОВЫЙ ПЛАН — чистый, без текста внутри стен
# ============================================================

files["apps/backend/test_plans/generate_test_plan.py"] = (
    "import cv2\n"
    "import numpy as np\n\n\n"
    "def generate_simple_plan(filename='test_plan_simple.png'):\n"
    '    \"\"\"Simple 3-room plan with clear walls.\"\"\"\n'
    "    img = np.ones((800, 1000, 3), dtype=np.uint8) * 255\n"
    "    black = (0, 0, 0)\n\n"
    "    # Outer walls (thick)\n"
    "    cv2.rectangle(img, (100, 100), (900, 700), black, 10)\n\n"
    "    # Inner vertical wall\n"
    "    cv2.line(img, (500, 100), (500, 700), black, 6)\n\n"
    "    # Inner horizontal wall (right side)\n"
    "    cv2.line(img, (500, 400), (900, 400), black, 6)\n\n"
    "    # Door gap: vertical wall\n"
    "    cv2.line(img, (500, 300), (500, 400), (255,255,255), 10)\n\n"
    "    # Door gap: horizontal wall\n"
    "    cv2.line(img, (650, 400), (750, 400), (255,255,255), 10)\n\n"
    "    # Door arc hints (small arcs near gaps)\n"
    "    cv2.ellipse(img, (500, 400), (40, 40), 0, 270, 360, (150,150,150), 1)\n"
    "    cv2.ellipse(img, (650, 400), (40, 40), 0, 0, 90, (150,150,150), 1)\n\n"
    "    cv2.imwrite(filename, img)\n"
    '    print(f"Created: {filename} (1000x800, 3 rooms, no text)")\n'
    "    return filename\n\n\n"
    "def generate_labeled_plan(filename='test_plan_labeled.png'):\n"
    '    \"\"\"Plan with room labels (for OCR testing later).\"\"\"\n'
    "    img = np.ones((800, 1000, 3), dtype=np.uint8) * 255\n"
    "    black = (0, 0, 0)\n"
    "    gray = (180, 180, 180)\n\n"
    "    # Outer walls\n"
    "    cv2.rectangle(img, (100, 100), (900, 700), black, 10)\n\n"
    "    # Inner walls\n"
    "    cv2.line(img, (500, 100), (500, 700), black, 6)\n"
    "    cv2.line(img, (500, 400), (900, 400), black, 6)\n\n"
    "    # Door gaps\n"
    "    cv2.line(img, (500, 300), (500, 400), (255,255,255), 10)\n"
    "    cv2.line(img, (650, 400), (750, 400), (255,255,255), 10)\n\n"
    "    # Labels (light gray so they don't interfere with wall detection)\n"
    "    font = cv2.FONT_HERSHEY_SIMPLEX\n"
    '    cv2.putText(img, "Living Room", (180, 420), font, 0.7, gray, 1)\n'
    '    cv2.putText(img, "Kitchen", (620, 270), font, 0.6, gray, 1)\n'
    '    cv2.putText(img, "Bedroom", (620, 570), font, 0.6, gray, 1)\n\n'
    "    cv2.imwrite(filename, img)\n"
    '    print(f"Created: {filename} (with light labels)")\n'
    "    return filename\n\n\n"
    "def generate_complex_plan(filename='test_plan_complex.png'):\n"
    '    \"\"\"5-room apartment.\"\"\"\n'
    "    img = np.ones((1000, 1200, 3), dtype=np.uint8) * 255\n"
    "    black = (0, 0, 0)\n\n"
    "    # Outer walls\n"
    "    cv2.rectangle(img, (100, 100), (1100, 900), black, 10)\n\n"
    "    # Main vertical divider\n"
    "    cv2.line(img, (600, 100), (600, 900), black, 6)\n\n"
    "    # Horizontal dividers\n"
    "    cv2.line(img, (100, 500), (600, 500), black, 6)\n"
    "    cv2.line(img, (600, 500), (1100, 500), black, 6)\n\n"
    "    # Bathroom walls\n"
    "    cv2.line(img, (100, 700), (350, 700), black, 6)\n"
    "    cv2.line(img, (350, 500), (350, 700), black, 6)\n\n"
    "    # Door gaps\n"
    "    cv2.line(img, (600, 250), (600, 350), (255,255,255), 10)\n"
    "    cv2.line(img, (600, 600), (600, 700), (255,255,255), 10)\n"
    "    cv2.line(img, (200, 500), (300, 500), (255,255,255), 10)\n"
    "    cv2.line(img, (350, 580), (350, 650), (255,255,255), 10)\n\n"
    "    cv2.imwrite(filename, img)\n"
    '    print(f"Created: {filename} (5 rooms, no text)")\n'
    "    return filename\n\n\n"
    'if __name__ == "__main__":\n'
    "    generate_simple_plan()\n"
    "    generate_labeled_plan()\n"
    "    generate_complex_plan()\n"
    '    print("\\nDone! Upload these to test the parser.")\n'
)


# ============================================================
def create():
    print("=" * 50)
    print("  FIX ROOM DETECTION")
    print("=" * 50)
    for filepath, content in files.items():
        full_path = os.path.join(BASE_DIR, filepath)
        parent = os.path.dirname(full_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [OK] {full_path}")
    print(f"\n  DONE! {len(files)} files")

if __name__ == "__main__":
    create()