import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. ROOM DETECTOR — рисуем стены, заливаем области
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
    "        self.wall_thickness = 22\n"
    "        self.min_room_area_ratio = 0.008\n"
    "        self.max_room_area_ratio = 0.7\n\n"
    "    def detect(self, preprocessed: dict, walls: List[dict]) -> List[dict]:\n"
    '        logger.info("Detecting rooms...")\n\n'
    '        proc_w, proc_h = preprocessed["processed_size"]\n'
    "        total_area = proc_w * proc_h\n\n"
    "        if not walls:\n"
    '            logger.warning("No walls provided, cannot detect rooms")\n'
    "            return []\n\n"
    "        # Step 1: Create image with only walls drawn thick\n"
    "        wall_img = np.zeros((proc_h, proc_w), dtype=np.uint8)\n"
    "        for wall in walls:\n"
    '            pt1 = (int(wall["start"][0]), int(wall["start"][1]))\n'
    '            pt2 = (int(wall["end"][0]), int(wall["end"][1]))\n'
    "            cv2.line(wall_img, pt1, pt2, 255, self.wall_thickness)\n\n"
    "        # Step 2: Close small gaps in walls (door openings etc)\n"
    "        # We want to find CLOSED rooms, so close all gaps\n"
    "        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 15))\n"
    "        closed_walls = cv2.dilate(wall_img, kernel, iterations=2)\n"
    "        closed_walls = cv2.erode(closed_walls, kernel, iterations=1)\n\n"
    "        # Step 3: Invert — rooms are white, walls are black\n"
    "        rooms_mask = cv2.bitwise_not(closed_walls)\n\n"
    "        # Step 4: Find connected components\n"
    "        num_labels, labels_map, stats, centroids = cv2.connectedComponentsWithStats(\n"
    "            rooms_mask, connectivity=4\n"
    "        )\n\n"
    '        logger.info(f"Connected components found: {num_labels - 1}")\n\n'
    "        rooms = []\n"
    "        room_idx = 0\n\n"
    "        # Collect all components with their areas\n"
    "        components = []\n"
    "        for i in range(1, num_labels):  # skip background 0\n"
    "            area = stats[i, cv2.CC_STAT_AREA]\n"
    "            x = stats[i, cv2.CC_STAT_LEFT]\n"
    "            y = stats[i, cv2.CC_STAT_TOP]\n"
    "            w = stats[i, cv2.CC_STAT_WIDTH]\n"
    "            h = stats[i, cv2.CC_STAT_HEIGHT]\n"
    "            cx = int(centroids[i][0])\n"
    "            cy = int(centroids[i][1])\n"
    "            components.append({\n"
    '                "label_id": i, "area": area,\n'
    '                "x": x, "y": y, "w": w, "h": h,\n'
    '                "cx": cx, "cy": cy,\n'
    "            })\n\n"
    "        # Sort by area descending\n"
    "        components.sort(key=lambda c: c[\"area\"], reverse=True)\n\n"
    "        # The LARGEST component is usually the OUTSIDE (background)\n"
    "        # Skip it if it touches the image border\n"
    "        for comp in components:\n"
    "            area_ratio = comp[\"area\"] / total_area\n\n"
    "            # Skip outside (touches all borders)\n"
    "            touches_border = (\n"
    '                comp["x"] <= 2 or\n'
    '                comp["y"] <= 2 or\n'
    '                comp["x"] + comp["w"] >= proc_w - 2 or\n'
    '                comp["y"] + comp["h"] >= proc_h - 2\n'
    "            )\n\n"
    "            if area_ratio > self.max_room_area_ratio:\n"
    '                logger.info(f"  Skipping component (too large): area_ratio={area_ratio:.3f}")\n'
    "                continue\n\n"
    "            if area_ratio < self.min_room_area_ratio:\n"
    '                logger.info(f"  Skipping component (too small): area_ratio={area_ratio:.4f}")\n'
    "                continue\n\n"
    "            if touches_border and area_ratio > 0.3:\n"
    '                logger.info(f"  Skipping component (outside): area_ratio={area_ratio:.3f}")\n'
    "                continue\n\n"
    "            # Skip very thin shapes\n"
    '            if comp["w"] < 20 or comp["h"] < 20:\n'
    "                continue\n"
    '            aspect = max(comp["w"], comp["h"]) / (min(comp["w"], comp["h"]) + 1)\n'
    "            if aspect > 10:\n"
    "                continue\n\n"
    "            # Get contour of this component\n"
    "            component_mask = (labels_map == comp[\"label_id\"]).astype(np.uint8) * 255\n"
    "            contours, _ = cv2.findContours(\n"
    "                component_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE\n"
    "            )\n\n"
    "            if not contours:\n"
    "                continue\n\n"
    "            contour = max(contours, key=cv2.contourArea)\n\n"
    "            # Simplify polygon\n"
    "            epsilon = 0.015 * cv2.arcLength(contour, True)\n"
    "            approx = cv2.approxPolyDP(contour, epsilon, True)\n"
    "            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx]\n\n"
    "            if len(polygon) > 12:\n"
    '                x, y, w, h = comp["x"], comp["y"], comp["w"], comp["h"]\n'
    "                polygon = [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]\n\n"
    "            if len(polygon) < 3:\n"
    "                continue\n\n"
    "            # Classify room\n"
    "            room_type = self._classify(area_ratio)\n"
    "            room_idx += 1\n\n"
    "            rooms.append({\n"
    '                "id": f"room_{room_idx}",\n'
    '                "type": room_type,\n'
    '                "label": ROOM_LABELS.get(room_type, room_type),\n'
    '                "polygon": polygon,\n'
    '                "area_sqm": 0,\n'
    '                "area_px": float(comp["area"]),\n'
    "            })\n\n"
    '            logger.info(f"  Room {room_idx}: type={room_type}, "\n'
    '                        f"area_ratio={area_ratio:.3f}, "\n'
    '                        f"bbox=({comp[\"x\"]},{comp[\"y\"]},{comp[\"w\"]},{comp[\"h\"]})")\n\n'
    '        logger.info(f"Rooms detected: {len(rooms)}")\n'
    "        return rooms\n\n"
    "    def _classify(self, area_ratio: float) -> str:\n"
    "        if area_ratio < 0.025:\n"
    '            return "corridor"\n'
    "        elif area_ratio < 0.05:\n"
    '            return "bathroom"\n'
    "        elif area_ratio < 0.10:\n"
    '            return "bedroom"\n'
    "        elif area_ratio < 0.15:\n"
    '            return "kitchen"\n'
    "        else:\n"
    '            return "living_room"\n'
)

# ============================================================
# 2. DOOR/WINDOW DETECTOR — убираем ложные окна
# ============================================================

files["apps/backend/app/parsing/door_window_detector.py"] = (
    "import cv2\n"
    "import numpy as np\n"
    "import logging\n"
    "from typing import List, Tuple\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class DoorWindowDetector:\n"
    "    def __init__(self):\n"
    "        self.door_min_gap = 40\n"
    "        self.door_max_gap = 200\n\n"
    "    def detect(self, preprocessed: dict, walls: List[dict]) -> Tuple[List[dict], List[dict]]:\n"
    '        logger.info("Detecting doors and windows...")\n\n'
    "        if not walls:\n"
    "            return [], []\n\n"
    "        doors = self._detect_doors(walls)\n"
    '        windows = self._detect_windows(preprocessed, walls)\n\n'
    '        logger.info(f"Doors: {len(doors)}, Windows: {len(windows)}")\n'
    "        return doors, windows\n\n"
    "    def _detect_doors(self, walls: List[dict]) -> List[dict]:\n"
    '        \"\"\"Detect doors as gaps between collinear wall segments.\"\"\"\n'
    "        doors = []\n"
    "        door_idx = 0\n\n"
    "        # Group walls by orientation and position\n"
    "        h_walls = []  # horizontal\n"
    "        v_walls = []  # vertical\n\n"
    "        for wall in walls:\n"
    '            sx, sy = wall["start"]\n'
    '            ex, ey = wall["end"]\n'
    "            dx = abs(ex - sx)\n"
    "            dy = abs(ey - sy)\n"
    "            if dx > dy:\n"
    "                h_walls.append(wall)\n"
    "            else:\n"
    "                v_walls.append(wall)\n\n"
    "        # Find gaps in horizontal walls (same Y, gap in X)\n"
    "        doors += self._find_gaps_in_group(h_walls, horizontal=True)\n\n"
    "        # Find gaps in vertical walls (same X, gap in Y)\n"
    "        doors += self._find_gaps_in_group(v_walls, horizontal=False)\n\n"
    "        # Re-number\n"
    "        for i, d in enumerate(doors):\n"
    '            d["id"] = f"door_{i+1}"\n\n'
    "        return doors\n\n"
    "    def _find_gaps_in_group(self, walls: List[dict], horizontal: bool) -> List[dict]:\n"
    '        \"\"\"Find gaps between wall segments that are on the same line.\"\"\"\n'
    "        if not walls:\n"
    "            return []\n\n"
    "        doors = []\n"
    "        tolerance = 25  # pixels\n\n"
    "        for i, w1 in enumerate(walls):\n"
    "            for j, w2 in enumerate(walls):\n"
    "                if i >= j:\n"
    "                    continue\n\n"
    '                s1, e1 = w1["start"], w1["end"]\n'
    '                s2, e2 = w2["start"], w2["end"]\n\n'
    "                if horizontal:\n"
    "                    # Check same Y level\n"
    "                    avg_y1 = (s1[1] + e1[1]) / 2\n"
    "                    avg_y2 = (s2[1] + e2[1]) / 2\n"
    "                    if abs(avg_y1 - avg_y2) > tolerance:\n"
    "                        continue\n\n"
    "                    # Find gap in X\n"
    "                    right1 = max(s1[0], e1[0])\n"
    "                    left1 = min(s1[0], e1[0])\n"
    "                    right2 = max(s2[0], e2[0])\n"
    "                    left2 = min(s2[0], e2[0])\n\n"
    "                    # Gap between end of w1 and start of w2\n"
    "                    gap1 = left2 - right1\n"
    "                    gap2 = left1 - right2\n\n"
    "                    gap = max(gap1, gap2)\n"
    "                    if self.door_min_gap <= gap <= self.door_max_gap:\n"
    "                        if gap1 > gap2:\n"
    "                            gap_x = (right1 + left2) / 2\n"
    "                        else:\n"
    "                            gap_x = (right2 + left1) / 2\n"
    "                        gap_y = (avg_y1 + avg_y2) / 2\n"
    "                        doors.append({\n"
    '                            "id": "door",\n'
    '                            "position": [int(gap_x), int(gap_y)],\n'
    '                            "width": int(gap),\n'
    "                        })\n"
    "                else:\n"
    "                    # Check same X level\n"
    "                    avg_x1 = (s1[0] + e1[0]) / 2\n"
    "                    avg_x2 = (s2[0] + e2[0]) / 2\n"
    "                    if abs(avg_x1 - avg_x2) > tolerance:\n"
    "                        continue\n\n"
    "                    # Find gap in Y\n"
    "                    bot1 = max(s1[1], e1[1])\n"
    "                    top1 = min(s1[1], e1[1])\n"
    "                    bot2 = max(s2[1], e2[1])\n"
    "                    top2 = min(s2[1], e2[1])\n\n"
    "                    gap1 = top2 - bot1\n"
    "                    gap2 = top1 - bot2\n\n"
    "                    gap = max(gap1, gap2)\n"
    "                    if self.door_min_gap <= gap <= self.door_max_gap:\n"
    "                        if gap1 > gap2:\n"
    "                            gap_y = (bot1 + top2) / 2\n"
    "                        else:\n"
    "                            gap_y = (bot2 + top1) / 2\n"
    "                        gap_x = (avg_x1 + avg_x2) / 2\n"
    "                        doors.append({\n"
    '                            "id": "door",\n'
    '                            "position": [int(gap_x), int(gap_y)],\n'
    '                            "width": int(gap),\n'
    "                        })\n\n"
    "        return doors\n\n"
    '    def _detect_windows(self, preprocessed: dict, walls: List[dict]) -> List[dict]:\n'
    '        \"\"\"Detect windows by looking for parallel lines on walls in the original image.\"\"\"\n'
    '        logger.info("Looking for window markers...")\n\n'
    '        binary_raw = preprocessed.get("image_binary_raw")\n'
    "        if binary_raw is None:\n"
    "            return []\n\n"
    "        # Find all walls on the outer boundary\n"
    "        all_x = []\n"
    "        all_y = []\n"
    "        for w in walls:\n"
    '            all_x.extend([w["start"][0], w["end"][0]])\n'
    '            all_y.extend([w["start"][1], w["end"][1]])\n\n'
    "        if not all_x:\n"
    "            return []\n\n"
    "        min_x, max_x = min(all_x), max(all_x)\n"
    "        min_y, max_y = min(all_y), max(all_y)\n"
    "        border_tol = 30\n\n"
    "        windows = []\n"
    "        win_idx = 0\n\n"
    "        for w in walls:\n"
    '            sx, sy = w["start"]\n'
    '            ex, ey = w["end"]\n'
    "            wall_len = np.sqrt((ex-sx)**2 + (ey-sy)**2)\n\n"
    "            # Only check outer walls\n"
    "            is_outer = (\n"
    "                abs(sy - min_y) < border_tol and abs(ey - min_y) < border_tol or\n"
    "                abs(sy - max_y) < border_tol and abs(ey - max_y) < border_tol or\n"
    "                abs(sx - min_x) < border_tol and abs(ex - min_x) < border_tol or\n"
    "                abs(sx - max_x) < border_tol and abs(ex - max_x) < border_tol\n"
    "            )\n\n"
    "            if not is_outer:\n"
    "                continue\n\n"
    "            # Check for parallel line marks near this wall\n"
    "            # (windows are typically drawn as double/triple lines)\n"
    "            mid_x = (sx + ex) // 2\n"
    "            mid_y = (sy + ey) // 2\n\n"
    "            # Sample a region around the wall midpoint\n"
    "            is_horizontal = abs(ey - sy) < abs(ex - sx)\n\n"
    "            if is_horizontal:\n"
    "                # Check pixels above and below the wall\n"
    "                region_y1 = max(0, mid_y - 15)\n"
    "                region_y2 = min(binary_raw.shape[0], mid_y + 15)\n"
    "                region_x1 = max(0, mid_x - int(wall_len * 0.3))\n"
    "                region_x2 = min(binary_raw.shape[1], mid_x + int(wall_len * 0.3))\n"
    "            else:\n"
    "                region_y1 = max(0, mid_y - int(wall_len * 0.3))\n"
    "                region_y2 = min(binary_raw.shape[0], mid_y + int(wall_len * 0.3))\n"
    "                region_x1 = max(0, mid_x - 15)\n"
    "                region_x2 = min(binary_raw.shape[1], mid_x + 15)\n\n"
    "            if region_y2 <= region_y1 or region_x2 <= region_x1:\n"
    "                continue\n\n"
    "            region = binary_raw[region_y1:region_y2, region_x1:region_x2]\n"
    "            white_ratio = np.sum(region > 0) / max(region.size, 1)\n\n"
    "            # Windows have distinctive parallel lines — higher white pixel density\n"
    "            # but not as much as a solid wall\n"
    "            # Only detect if we see clear window markers (parallel lines pattern)\n"
    "            # This is intentionally strict to avoid false positives\n"
    "            if 0.15 < white_ratio < 0.45:\n"
    "                # Check for parallel line pattern using edge detection\n"
    "                edges = cv2.Canny(region, 50, 150)\n"
    "                edge_ratio = np.sum(edges > 0) / max(edges.size, 1)\n\n"
    "                if edge_ratio > 0.08:  # has clear edge pattern\n"
    "                    win_idx += 1\n"
    "                    windows.append({\n"
    '                        "id": f"win_{win_idx}",\n'
    '                        "position": [mid_x, mid_y],\n'
    '                        "width": int(wall_len * 0.4),\n'
    "                    })\n\n"
    '        logger.info(f"Windows detected: {len(windows)}")\n'
    "        return windows\n"
)

# ============================================================
# 3. PIPELINE — без изменений (из прошлого fix)
#    но добавляем лучший подсчёт площадей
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
    '        logger.info(f"=== PARSING START: {file_path} ===")\n\n'
    "        if progress_callback:\n"
    '            progress_callback("preprocessing", 10)\n'
    "        preprocessed = self.preprocessor.process(file_path)\n\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_walls", 30)\n'
    "        walls = self.wall_detector.detect(preprocessed)\n\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_rooms", 50)\n'
    "        rooms = self.room_detector.detect(preprocessed, walls)\n\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_doors_windows", 70)\n'
    "        doors, windows = self.door_window_detector.detect(preprocessed, walls)\n\n"
    "        if progress_callback:\n"
    '            progress_callback("ocr", 85)\n'
    "        labels = self.ocr_extractor.extract(preprocessed)\n\n"
    "        # Auto-generate labels from rooms\n"
    "        if not labels and rooms:\n"
    "            for room in rooms:\n"
    '                poly = room.get("polygon", [])\n'
    "                if poly:\n"
    "                    cx = sum(p[0] for p in poly) // len(poly)\n"
    "                    cy = sum(p[1] for p in poly) // len(poly)\n"
    "                    labels.append({\n"
    '                        "text": room["label"],\n'
    '                        "position": [cx, cy],\n'
    "                    })\n\n"
    "        if progress_callback:\n"
    '            progress_callback("estimating_scale", 90)\n'
    "        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)\n\n"
    "        if progress_callback:\n"
    '            progress_callback("normalizing", 95)\n\n'
    "        # Calculate areas BEFORE normalization (using original pixel coords)\n"
    "        if scale and rooms:\n"
    '            ppm = scale["pixels_per_meter"]\n'
    "            for room in rooms:\n"
    '                apx = room.get("area_px", 0)\n'
    "                if apx > 0 and ppm > 0:\n"
    '                    room["area_sqm"] = round(apx / (ppm * ppm), 1)\n'
    "                else:\n"
    '                    poly_area = self._polygon_area(room["polygon"])\n'
    '                    room["area_sqm"] = round(poly_area / (ppm * ppm), 1)\n'
    '                if room["area_sqm"] < 0.5:\n'
    '                    room["area_sqm"] = round(apx / 10000, 1) if apx > 0 else 1.0\n'
    '                room.pop("area_px", None)\n\n'
    "        # Normalize all coordinates\n"
    "        walls, rooms, doors, windows, labels = self._normalize(\n"
    '            walls, rooms, doors, windows, labels, preprocessed["processed_size"]\n'
    "        )\n\n"
    "        result = {\n"
    '            "rooms": rooms,\n'
    '            "walls": walls,\n'
    '            "doors": doors,\n'
    '            "windows": windows,\n'
    '            "labels": labels,\n'
    '            "scale": scale,\n'
    "        }\n\n"
    '        logger.info(f"=== DONE: {len(rooms)} rooms, {len(walls)} walls, "\n'
    '                    f"{len(doors)} doors, {len(windows)} windows ===")\n'
    "        return result\n\n"
    "    def _normalize(self, walls, rooms, doors, windows, labels, processed_size):\n"
    "        proc_w, proc_h = processed_size\n"
    "        all_x, all_y = [], []\n\n"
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
    "        src_w = max(max_x - min_x, 1)\n"
    "        src_h = max(max_y - min_y, 1)\n"
    "        scale = min(TARGET_WIDTH / src_w, TARGET_HEIGHT / src_h)\n\n"
    "        def tx(x, y):\n"
    "            return int((x - min_x) * scale + PADDING), int((y - min_y) * scale + PADDING)\n\n"
    "        for w in walls:\n"
    '            sx, sy = tx(w["start"][0], w["start"][1])\n'
    '            ex, ey = tx(w["end"][0], w["end"][1])\n'
    '            w["start"] = [sx, sy]\n'
    '            w["end"] = [ex, ey]\n\n'
    "        for r in rooms:\n"
    '            r["polygon"] = [list(tx(p[0], p[1])) for p in r["polygon"]]\n\n'
    "        for d in doors:\n"
    '            d["position"] = list(tx(d["position"][0], d["position"][1]))\n'
    '            d["width"] = max(int(d["width"] * scale), 10)\n\n'
    "        for w in windows:\n"
    '            w["position"] = list(tx(w["position"][0], w["position"][1]))\n'
    '            w["width"] = max(int(w["width"] * scale), 10)\n\n'
    "        for l in labels:\n"
    '            l["position"] = list(tx(l["position"][0], l["position"][1]))\n\n'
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
# 4. SCALE ESTIMATOR — лучшая оценка для тестовых планов
# ============================================================

files["apps/backend/app/parsing/scale_estimator.py"] = (
    "import numpy as np\n"
    "import logging\n"
    "from typing import Optional, List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class ScaleEstimator:\n"
    "    def estimate(self, preprocessed, labels, rooms=None) -> Optional[dict]:\n"
    '        logger.info("Estimating scale...")\n\n'
    "        if rooms:\n"
    "            # Estimate based on typical room sizes\n"
    "            # Average apartment room is about 15-20 sqm\n"
    "            # Average room width is about 4m\n"
    "            widths = []\n"
    "            for room in rooms:\n"
    '                polygon = room.get("polygon", [])\n'
    "                if len(polygon) >= 3:\n"
    "                    xs = [p[0] for p in polygon]\n"
    "                    ys = [p[1] for p in polygon]\n"
    "                    w = max(xs) - min(xs)\n"
    "                    h = max(ys) - min(ys)\n"
    "                    widths.append(max(w, h))\n\n"
    "            if widths:\n"
    "                avg_width = np.mean(widths)\n"
    "                # Assume average room largest dimension is ~5m\n"
    "                ppm = avg_width / 5.0\n"
    '                logger.info(f"Scale estimated from rooms: {ppm:.1f} px/m")\n'
    "                return {\n"
    '                    "pixels_per_meter": round(ppm, 1),\n'
    '                    "unit": "m",\n'
    '                    "estimated": True,\n'
    "                }\n\n"
    "        return {\n"
    '            "pixels_per_meter": 100,\n'
    '            "unit": "m",\n'
    '            "estimated": True,\n'
    "        }\n"
)


# ============================================================
def create():
    print("=" * 50)
    print("  FIX ROOMS + DOORS + WINDOWS")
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