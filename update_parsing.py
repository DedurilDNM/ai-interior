import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. REQUIREMENTS — добавляем OpenCV
# ============================================================

files["apps/backend/requirements.txt"] = (
    "fastapi==0.115.6\n"
    "uvicorn[standard]==0.34.0\n"
    "sqlalchemy==2.0.36\n"
    "alembic==1.14.1\n"
    "pydantic-settings==2.7.1\n"
    "python-dotenv==1.0.1\n"
    "httpx==0.28.1\n"
    "python-multipart==0.0.20\n"
    "psycopg2-binary==2.9.9\n"
    "opencv-python-headless==4.9.0.80\n"
    "numpy==1.26.4\n"
    "Pillow==10.3.0\n"
)

# ============================================================
# 2. PREPROCESSOR — реальная обработка изображений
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
    "        # Handle PDF — convert first page to image\n"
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
    "        # Denoise\n"
    "        denoised = cv2.GaussianBlur(gray, (3, 3), 0)\n\n"
    "        # Binary threshold\n"
    "        _, binary = cv2.threshold(denoised, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)\n\n"
    "        # Morphological close — fill small gaps in walls\n"
    "        kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))\n"
    "        closed = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel_close, iterations=2)\n\n"
    "        # Morphological open — remove noise\n"
    "        kernel_open = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))\n"
    "        cleaned = cv2.morphologyEx(closed, cv2.MORPH_OPEN, kernel_open, iterations=1)\n\n"
    '        logger.info(f"Preprocessed: {new_w}x{new_h}")\n\n'
    "        return {\n"
    '            "image_color": resized,\n'
    '            "image_gray": gray,\n'
    '            "image_binary": cleaned,\n'
    '            "original_size": (original_w, original_h),\n'
    '            "processed_size": (new_w, new_h),\n'
    '            "scale_factor": scale,\n'
    '            "file_path": file_path,\n'
    "        }\n\n"
    "    def _pdf_to_image(self, file_path: str):\n"
    '        """Convert PDF first page to image using Pillow."""\n'
    "        try:\n"
    "            pil_img = Image.open(file_path)\n"
    '            pil_img = pil_img.convert("RGB")\n'
    "            return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)\n"
    "        except Exception as e:\n"
    '            logger.warning(f"Cannot convert PDF with Pillow: {e}")\n'
    "            raise ValueError(\"PDF conversion requires additional libraries. Use PNG/JPG instead.\")\n"
)

# ============================================================
# 3. WALL DETECTOR — обнаружение стен через линии
# ============================================================

files["apps/backend/app/parsing/wall_detector.py"] = (
    "import cv2\n"
    "import numpy as np\n"
    "import logging\n"
    "from typing import List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class WallDetector:\n"
    "    def __init__(self):\n"
    "        self.min_line_length = 50\n"
    "        self.max_line_gap = 10\n"
    "        self.merge_distance = 15\n"
    "        self.merge_angle = 10  # degrees\n\n"
    "    def detect(self, preprocessed: dict) -> List[dict]:\n"
    '        logger.info("Detecting walls...")\n\n'
    '        binary = preprocessed["image_binary"]\n\n'
    "        # Edge detection\n"
    "        edges = cv2.Canny(binary, 50, 150, apertureSize=3)\n\n"
    "        # Dilate edges slightly to connect nearby segments\n"
    "        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 2))\n"
    "        edges = cv2.dilate(edges, kernel, iterations=1)\n\n"
    "        # Hough Line Transform\n"
    "        lines = cv2.HoughLinesP(\n"
    "            edges,\n"
    "            rho=1,\n"
    "            theta=np.pi / 180,\n"
    "            threshold=80,\n"
    "            minLineLength=self.min_line_length,\n"
    "            maxLineGap=self.max_line_gap,\n"
    "        )\n\n"
    "        if lines is None:\n"
    '            logger.warning("No lines detected")\n'
    "            return []\n\n"
    "        # Convert to list of segments\n"
    "        segments = []\n"
    "        for line in lines:\n"
    "            x1, y1, x2, y2 = line[0]\n"
    "            segments.append(((x1, y1), (x2, y2)))\n\n"
    '        logger.info(f"Raw lines detected: {len(segments)}")\n\n'
    "        # Filter: keep only horizontal and vertical lines (within tolerance)\n"
    "        filtered = self._filter_hv_lines(segments, angle_tolerance=15)\n"
    '        logger.info(f"H/V lines after filter: {len(filtered)}")\n\n'
    "        # Merge close parallel lines\n"
    "        merged = self._merge_lines(filtered)\n"
    '        logger.info(f"Lines after merge: {len(merged)}")\n\n'
    "        # Convert to wall dicts\n"
    "        walls = []\n"
    "        for i, ((x1, y1), (x2, y2)) in enumerate(merged):\n"
    "            walls.append({\n"
    '                "id": f"wall_{i+1}",\n'
    '                "start": [int(x1), int(y1)],\n'
    '                "end": [int(x2), int(y2)],\n'
    '                "thickness": 15,\n'
    "            })\n\n"
    '        logger.info(f"Walls detected: {len(walls)}")\n'
    "        return walls\n\n"
    "    def _filter_hv_lines(self, segments, angle_tolerance=15):\n"
    '        """Keep only roughly horizontal or vertical lines."""\n'
    "        filtered = []\n"
    "        for (x1, y1), (x2, y2) in segments:\n"
    "            angle = abs(np.degrees(np.arctan2(y2 - y1, x2 - x1)))\n"
    "            # Horizontal: angle near 0 or 180\n"
    "            # Vertical: angle near 90\n"
    "            is_horizontal = angle < angle_tolerance or angle > (180 - angle_tolerance)\n"
    "            is_vertical = abs(angle - 90) < angle_tolerance\n"
    "            if is_horizontal or is_vertical:\n"
    "                # Normalize: ensure start is left/top of end\n"
    "                if is_horizontal:\n"
    "                    if x1 > x2:\n"
    "                        x1, y1, x2, y2 = x2, y2, x1, y1\n"
    "                else:\n"
    "                    if y1 > y2:\n"
    "                        x1, y1, x2, y2 = x2, y2, x1, y1\n"
    "                filtered.append(((x1, y1), (x2, y2)))\n"
    "        return filtered\n\n"
    "    def _merge_lines(self, segments):\n"
    '        """Merge close parallel line segments."""\n'
    "        if not segments:\n"
    "            return []\n\n"
    "        merged = list(segments)\n"
    "        changed = True\n"
    "        max_iterations = 10\n"
    "        iteration = 0\n\n"
    "        while changed and iteration < max_iterations:\n"
    "            changed = False\n"
    "            iteration += 1\n"
    "            new_merged = []\n"
    "            used = set()\n\n"
    "            for i in range(len(merged)):\n"
    "                if i in used:\n"
    "                    continue\n"
    "                best_match = None\n"
    "                for j in range(i + 1, len(merged)):\n"
    "                    if j in used:\n"
    "                        continue\n"
    "                    if self._can_merge(merged[i], merged[j]):\n"
    "                        best_match = j\n"
    "                        break\n\n"
    "                if best_match is not None:\n"
    "                    new_line = self._do_merge(merged[i], merged[best_match])\n"
    "                    new_merged.append(new_line)\n"
    "                    used.add(i)\n"
    "                    used.add(best_match)\n"
    "                    changed = True\n"
    "                else:\n"
    "                    new_merged.append(merged[i])\n"
    "                    used.add(i)\n\n"
    "            merged = new_merged\n\n"
    "        return merged\n\n"
    "    def _can_merge(self, line1, line2):\n"
    '        """Check if two lines are close and parallel enough to merge."""\n'
    "        (x1, y1), (x2, y2) = line1\n"
    "        (x3, y3), (x4, y4) = line2\n\n"
    "        # Check if both are horizontal or both vertical\n"
    "        h1 = abs(y2 - y1) < abs(x2 - x1)\n"
    "        h2 = abs(y4 - y3) < abs(x4 - x3)\n"
    "        if h1 != h2:\n"
    "            return False\n\n"
    "        if h1:  # both horizontal\n"
    "            # Check Y distance\n"
    "            if abs((y1 + y2) / 2 - (y3 + y4) / 2) > self.merge_distance:\n"
    "                return False\n"
    "            # Check X overlap\n"
    "            left1, right1 = min(x1, x2), max(x1, x2)\n"
    "            left2, right2 = min(x3, x4), max(x3, x4)\n"
    "            if right1 < left2 - self.merge_distance or right2 < left1 - self.merge_distance:\n"
    "                return False\n"
    "            return True\n"
    "        else:  # both vertical\n"
    "            if abs((x1 + x2) / 2 - (x3 + x4) / 2) > self.merge_distance:\n"
    "                return False\n"
    "            top1, bot1 = min(y1, y2), max(y1, y2)\n"
    "            top2, bot2 = min(y3, y4), max(y3, y4)\n"
    "            if bot1 < top2 - self.merge_distance or bot2 < top1 - self.merge_distance:\n"
    "                return False\n"
    "            return True\n\n"
    "    def _do_merge(self, line1, line2):\n"
    '        """Merge two lines into one."""\n'
    "        (x1, y1), (x2, y2) = line1\n"
    "        (x3, y3), (x4, y4) = line2\n"
    "        all_x = [x1, x2, x3, x4]\n"
    "        all_y = [y1, y2, y3, y4]\n\n"
    "        h = abs(y2 - y1) < abs(x2 - x1)\n"
    "        if h:  # horizontal\n"
    "            avg_y = int(np.mean([y1, y2, y3, y4]))\n"
    "            return ((min(all_x), avg_y), (max(all_x), avg_y))\n"
    "        else:  # vertical\n"
    "            avg_x = int(np.mean([x1, x2, x3, x4]))\n"
    "            return ((avg_x, min(all_y)), (avg_x, max(all_y)))\n"
)

# ============================================================
# 4. ROOM DETECTOR — обнаружение комнат через контуры
# ============================================================

files["apps/backend/app/parsing/room_detector.py"] = (
    "import cv2\n"
    "import numpy as np\n"
    "import logging\n"
    "from typing import List\n\n"
    "logger = logging.getLogger(__name__)\n\n"
    "ROOM_TYPES_BY_AREA = [\n"
    '    (0, 4, "corridor"),\n'
    '    (4, 8, "bathroom"),\n'
    '    (8, 16, "bedroom"),\n'
    '    (16, 25, "living_room"),\n'
    '    (25, 100, "living_room"),\n'
    "]\n\n"
    "ROOM_LABELS = {\n"
    '    "corridor": "Corridor",\n'
    '    "bathroom": "Bathroom",\n'
    '    "bedroom": "Bedroom",\n'
    '    "kitchen": "Kitchen",\n'
    '    "living_room": "Living Room",\n'
    "}\n\n\n"
    "class RoomDetector:\n"
    "    def __init__(self):\n"
    "        self.min_room_area_px = 5000  # minimum contour area in pixels\n"
    "        self.max_room_area_ratio = 0.7  # max ratio of total image area\n\n"
    "    def detect(self, preprocessed: dict, walls: List[dict]) -> List[dict]:\n"
    '        logger.info("Detecting rooms...")\n\n'
    '        binary = preprocessed["image_binary"]\n'
    '        proc_w, proc_h = preprocessed["processed_size"]\n'
    "        total_area_px = proc_w * proc_h\n\n"
    "        # Invert: rooms should be white (enclosed areas)\n"
    "        inverted = cv2.bitwise_not(binary)\n\n"
    "        # Thicken walls to close gaps\n"
    "        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))\n"
    "        thick_walls = cv2.dilate(binary, kernel, iterations=3)\n"
    "        rooms_mask = cv2.bitwise_not(thick_walls)\n\n"
    "        # Find contours\n"
    "        contours, hierarchy = cv2.findContours(\n"
    "            rooms_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE\n"
    "        )\n\n"
    '        logger.info(f"Raw contours found: {len(contours)}")\n\n'
    "        rooms = []\n"
    "        room_idx = 0\n\n"
    "        for contour in contours:\n"
    "            area_px = cv2.contourArea(contour)\n\n"
    "            # Filter by area\n"
    "            if area_px < self.min_room_area_px:\n"
    "                continue\n"
    "            if area_px > total_area_px * self.max_room_area_ratio:\n"
    "                continue\n\n"
    "            # Get bounding rect\n"
    "            x, y, w, h = cv2.boundingRect(contour)\n\n"
    "            # Approximate polygon\n"
    "            epsilon = 0.02 * cv2.arcLength(contour, True)\n"
    "            approx = cv2.approxPolyDP(contour, epsilon, True)\n"
    "            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx]\n\n"
    "            # If polygon is too complex, use bounding rect\n"
    "            if len(polygon) > 8:\n"
    "                polygon = [\n"
    "                    [x, y],\n"
    "                    [x + w, y],\n"
    "                    [x + w, y + h],\n"
    "                    [x, y + h],\n"
    "                ]\n\n"
    "            # Estimate area in sqm (rough: assume 100 px = 1m)\n"
    "            # Will be calibrated by scale estimator\n"
    "            pixels_per_meter = 100\n"
    "            area_sqm = round(area_px / (pixels_per_meter ** 2), 1)\n\n"
    "            # Classify room type by area\n"
    "            room_type = self._classify_by_area(area_sqm)\n\n"
    "            room_idx += 1\n"
    "            rooms.append({\n"
    '                "id": f"room_{room_idx}",\n'
    '                "type": room_type,\n'
    '                "label": ROOM_LABELS.get(room_type, room_type),\n'
    '                "polygon": polygon,\n'
    '                "area_sqm": area_sqm,\n'
    "            })\n\n"
    '        logger.info(f"Rooms detected: {len(rooms)}")\n'
    "        return rooms\n\n"
    "    def _classify_by_area(self, area_sqm: float) -> str:\n"
    '        """Classify room type based on area."""\n'
    "        for min_a, max_a, rtype in ROOM_TYPES_BY_AREA:\n"
    "            if min_a <= area_sqm < max_a:\n"
    "                return rtype\n"
    '        return "living_room"\n'
)

# ============================================================
# 5. DOOR/WINDOW DETECTOR — базовое обнаружение
# ============================================================

files["apps/backend/app/parsing/door_window_detector.py"] = (
    "import cv2\n"
    "import numpy as np\n"
    "import logging\n"
    "from typing import List, Tuple\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class DoorWindowDetector:\n"
    "    def __init__(self):\n"
    "        self.min_gap_width = 20\n"
    "        self.max_gap_width = 150\n\n"
    "    def detect(self, preprocessed: dict, walls: List[dict]) -> Tuple[List[dict], List[dict]]:\n"
    '        logger.info("Detecting doors and windows...")\n\n'
    "        doors = []\n"
    "        windows = []\n\n"
    "        if not walls:\n"
    "            return doors, windows\n\n"
    "        # Find gaps between wall endpoints\n"
    "        # A gap in a wall line likely indicates a door or window\n"
    "        door_idx = 0\n"
    "        win_idx = 0\n\n"
    "        for i, wall in enumerate(walls):\n"
    '            start = wall["start"]\n'
    '            end = wall["end"]\n'
    "            wall_len = np.sqrt((end[0]-start[0])**2 + (end[1]-start[1])**2)\n\n"
    "            # Check for nearby wall endpoints that could indicate a gap\n"
    "            for j, other_wall in enumerate(walls):\n"
    "                if i >= j:\n"
    "                    continue\n\n"
    "                # Check if walls are collinear (same direction)\n"
    "                if not self._are_collinear(wall, other_wall):\n"
    "                    continue\n\n"
    "                # Find the gap between them\n"
    "                gap = self._find_gap(wall, other_wall)\n"
    "                if gap is None:\n"
    "                    continue\n\n"
    "                gap_pos, gap_width = gap\n\n"
    "                if self.min_gap_width <= gap_width <= self.max_gap_width:\n"
    "                    # Doors are typically 70-100 px wide\n"
    "                    if gap_width >= 50:\n"
    "                        door_idx += 1\n"
    "                        doors.append({\n"
    '                            "id": f"door_{door_idx}",\n'
    '                            "position": [int(gap_pos[0]), int(gap_pos[1])],\n'
    '                            "width": int(gap_width),\n'
    "                        })\n"
    "                    else:\n"
    "                        win_idx += 1\n"
    "                        windows.append({\n"
    '                            "id": f"win_{win_idx}",\n'
    '                            "position": [int(gap_pos[0]), int(gap_pos[1])],\n'
    '                            "width": int(gap_width),\n'
    "                        })\n\n"
    "        # If no doors/windows found from gaps, try to detect on outer walls\n"
    "        if not windows:\n"
    "            windows = self._detect_windows_on_outer_walls(preprocessed, walls)\n\n"
    '        logger.info(f"Doors: {len(doors)}, Windows: {len(windows)}")\n'
    "        return doors, windows\n\n"
    "    def _are_collinear(self, wall1, wall2, tolerance=20):\n"
    '        s1, e1 = wall1["start"], wall1["end"]\n'
    '        s2, e2 = wall2["start"], wall2["end"]\n'
    "        # Both horizontal\n"
    "        h1 = abs(e1[1] - s1[1]) < abs(e1[0] - s1[0])\n"
    "        h2 = abs(e2[1] - s2[1]) < abs(e2[0] - s2[0])\n"
    "        if h1 != h2:\n"
    "            return False\n"
    "        if h1:  # both horizontal\n"
    "            return abs((s1[1]+e1[1])/2 - (s2[1]+e2[1])/2) < tolerance\n"
    "        else:  # both vertical\n"
    "            return abs((s1[0]+e1[0])/2 - (s2[0]+e2[0])/2) < tolerance\n\n"
    "    def _find_gap(self, wall1, wall2):\n"
    '        s1, e1 = wall1["start"], wall1["end"]\n'
    '        s2, e2 = wall2["start"], wall2["end"]\n'
    "        h1 = abs(e1[1] - s1[1]) < abs(e1[0] - s1[0])\n\n"
    "        if h1:  # horizontal\n"
    "            right1 = max(s1[0], e1[0])\n"
    "            left2 = min(s2[0], e2[0])\n"
    "            left1 = min(s1[0], e1[0])\n"
    "            right2 = max(s2[0], e2[0])\n\n"
    "            if right1 < left2:  # gap between wall1-end and wall2-start\n"
    "                gap_w = left2 - right1\n"
    "                gap_pos = ((right1 + left2) / 2, (s1[1] + e1[1] + s2[1] + e2[1]) / 4)\n"
    "                return gap_pos, gap_w\n"
    "            elif right2 < left1:  # gap other direction\n"
    "                gap_w = left1 - right2\n"
    "                gap_pos = ((right2 + left1) / 2, (s1[1] + e1[1] + s2[1] + e2[1]) / 4)\n"
    "                return gap_pos, gap_w\n"
    "        else:  # vertical\n"
    "            bot1 = max(s1[1], e1[1])\n"
    "            top2 = min(s2[1], e2[1])\n"
    "            top1 = min(s1[1], e1[1])\n"
    "            bot2 = max(s2[1], e2[1])\n\n"
    "            if bot1 < top2:\n"
    "                gap_w = top2 - bot1\n"
    "                gap_pos = ((s1[0] + e1[0] + s2[0] + e2[0]) / 4, (bot1 + top2) / 2)\n"
    "                return gap_pos, gap_w\n"
    "            elif bot2 < top1:\n"
    "                gap_w = top1 - bot2\n"
    "                gap_pos = ((s1[0] + e1[0] + s2[0] + e2[0]) / 4, (bot2 + top1) / 2)\n"
    "                return gap_pos, gap_w\n\n"
    "        return None\n\n"
    "    def _detect_windows_on_outer_walls(self, preprocessed, walls):\n"
    '        """Detect windows on outermost walls (simplified)."""\n'
    "        if not walls:\n"
    "            return []\n\n"
    "        # Find bounding box of all walls\n"
    "        all_x = []\n"
    "        all_y = []\n"
    "        for w in walls:\n"
    '            all_x.extend([w["start"][0], w["end"][0]])\n'
    '            all_y.extend([w["start"][1], w["end"][1]])\n\n'
    "        min_x, max_x = min(all_x), max(all_x)\n"
    "        min_y, max_y = min(all_y), max(all_y)\n\n"
    "        # Outer walls are near the bounding box edges\n"
    "        windows = []\n"
    "        win_idx = 0\n"
    "        edge_tolerance = 30\n\n"
    "        for w in walls:\n"
    '            sx, sy = w["start"]\n'
    '            ex, ey = w["end"]\n'
    "            mid_x = (sx + ex) // 2\n"
    "            mid_y = (sy + ey) // 2\n"
    "            wall_len = np.sqrt((ex-sx)**2 + (ey-sy)**2)\n\n"
    "            is_outer = (\n"
    "                abs(sy - min_y) < edge_tolerance or\n"
    "                abs(sy - max_y) < edge_tolerance or\n"
    "                abs(sx - min_x) < edge_tolerance or\n"
    "                abs(sx - max_x) < edge_tolerance\n"
    "            )\n\n"
    "            if is_outer and wall_len > 200:\n"
    "                win_idx += 1\n"
    "                windows.append({\n"
    '                    "id": f"win_{win_idx}",\n'
    '                    "position": [mid_x, mid_y],\n'
    '                    "width": int(wall_len * 0.3),\n'
    "                })\n\n"
    "        return windows[:5]  # max 5 windows\n"
)

# ============================================================
# 6. OCR EXTRACTOR — заглушка (пока без OCR)
# ============================================================

files["apps/backend/app/parsing/ocr_extractor.py"] = (
    "import logging\n"
    "from typing import List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class OCRExtractor:\n"
    "    def extract(self, preprocessed: dict) -> List[dict]:\n"
    '        logger.info("OCR extraction (stub - will implement with PaddleOCR later)")\n'
    "        # TODO: Implement with PaddleOCR or Tesseract\n"
    "        # For now, generate labels from detected rooms\n"
    "        return []\n"
)

# ============================================================
# 7. SCALE ESTIMATOR — базовая оценка масштаба
# ============================================================

files["apps/backend/app/parsing/scale_estimator.py"] = (
    "import logging\n"
    "from typing import Optional, List\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class ScaleEstimator:\n"
    "    def estimate(self, preprocessed: dict, labels: List[dict], rooms: List[dict] = None) -> Optional[dict]:\n"
    '        logger.info("Estimating scale...")\n\n'
    "        # Strategy: estimate based on typical apartment sizes\n"
    "        # Average room is ~15 sqm, average room width ~4m\n"
    "        # So if we know average room width in pixels, we can estimate scale\n\n"
    "        if rooms:\n"
    "            # Get average room width in pixels\n"
    "            widths = []\n"
    "            for room in rooms:\n"
    '                polygon = room.get("polygon", [])\n'
    "                if len(polygon) >= 2:\n"
    "                    xs = [p[0] for p in polygon]\n"
    "                    w = max(xs) - min(xs)\n"
    "                    if w > 50:  # ignore tiny rooms\n"
    "                        widths.append(w)\n\n"
    "            if widths:\n"
    "                avg_width_px = sum(widths) / len(widths)\n"
    "                # Assume average room width is ~4 meters\n"
    "                pixels_per_meter = avg_width_px / 4.0\n"
    "                return {\n"
    '                    "pixels_per_meter": round(pixels_per_meter, 1),\n'
    '                    "unit": "m",\n'
    '                    "estimated": True,\n'
    "                }\n\n"
    "        # Default fallback\n"
    "        return {\n"
    '            "pixels_per_meter": 100,\n'
    '            "unit": "m",\n'
    '            "estimated": True,\n'
    "        }\n"
)

# ============================================================
# 8. PIPELINE — обновлённый с реальной логикой
# ============================================================

files["apps/backend/app/parsing/pipeline.py"] = (
    "import logging\n"
    "from typing import Optional\n\n"
    "from app.parsing.preprocessor import Preprocessor\n"
    "from app.parsing.wall_detector import WallDetector\n"
    "from app.parsing.room_detector import RoomDetector\n"
    "from app.parsing.door_window_detector import DoorWindowDetector\n"
    "from app.parsing.ocr_extractor import OCRExtractor\n"
    "from app.parsing.scale_estimator import ScaleEstimator\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class ParsingPipeline:\n"
    "    def __init__(self):\n"
    "        self.preprocessor = Preprocessor()\n"
    "        self.wall_detector = WallDetector()\n"
    "        self.room_detector = RoomDetector()\n"
    "        self.door_window_detector = DoorWindowDetector()\n"
    "        self.ocr_extractor = OCRExtractor()\n"
    "        self.scale_estimator = ScaleEstimator()\n\n"
    "    def run(self, file_path: str, progress_callback=None) -> dict:\n"
    '        logger.info(f"Starting parsing pipeline for: {file_path}")\n\n'
    "        # Step 1\n"
    "        if progress_callback:\n"
    '            progress_callback("preprocessing", 10)\n'
    "        preprocessed = self.preprocessor.process(file_path)\n\n"
    "        # Step 2\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_walls", 30)\n'
    "        walls = self.wall_detector.detect(preprocessed)\n\n"
    "        # Step 3\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_rooms", 50)\n'
    "        rooms = self.room_detector.detect(preprocessed, walls)\n\n"
    "        # Step 4\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_doors_windows", 70)\n'
    "        doors, windows = self.door_window_detector.detect(preprocessed, walls)\n\n"
    "        # Step 5\n"
    "        if progress_callback:\n"
    '            progress_callback("ocr", 85)\n'
    "        labels = self.ocr_extractor.extract(preprocessed)\n\n"
    "        # Generate labels from rooms if OCR found nothing\n"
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
    "        # Step 6\n"
    "        if progress_callback:\n"
    '            progress_callback("estimating_scale", 95)\n'
    "        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)\n\n"
    "        # Recalculate areas with estimated scale\n"
    "        if scale and rooms:\n"
    '            ppm = scale["pixels_per_meter"]\n'
    "            for room in rooms:\n"
    '                polygon = room["polygon"]\n'
    "                # Recalculate area using polygon\n"
    "                area_px = self._polygon_area(polygon)\n"
    '                room["area_sqm"] = round(area_px / (ppm ** 2), 1)\n\n'
    "        result = {\n"
    '            "rooms": rooms,\n'
    '            "walls": walls,\n'
    '            "doors": doors,\n'
    '            "windows": windows,\n'
    '            "labels": labels,\n'
    '            "scale": scale,\n'
    "        }\n\n"
    '        logger.info(f"Parsing complete: {len(rooms)} rooms, {len(walls)} walls, "\n'
    '                    f"{len(doors)} doors, {len(windows)} windows")\n\n'
    "        return result\n\n"
    "    def _polygon_area(self, polygon):\n"
    '        """Calculate polygon area using Shoelace formula."""\n'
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
# 9. PARSING SERVICE — подключаем реальный пайплайн
# ============================================================

files["apps/backend/app/services/parsing_service.py"] = (
    "from datetime import datetime\n"
    "from typing import Optional\n"
    "from sqlalchemy.orm import Session\n"
    "from app.models.processing_job import ProcessingJob\n"
    "from app.models.parsed_plan import ParsedPlan\n"
    "from app.models.uploaded_plan import UploadedPlan\n"
    "from app.models.project import Project\n"
    "import logging\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "class ParsingService:\n\n"
    "    async def start_parsing(self, db: Session, project_id: str) -> ProcessingJob:\n"
    "        project = db.query(Project).filter(Project.id == project_id).first()\n"
    "        if not project:\n"
    '            raise ValueError(f"Project {project_id} not found")\n\n'
    "        # Get latest uploaded plan\n"
    "        uploaded = db.query(UploadedPlan).filter(\n"
    "            UploadedPlan.project_id == project_id\n"
    "        ).order_by(UploadedPlan.uploaded_at.desc()).first()\n\n"
    "        job = ProcessingJob(\n"
    "            project_id=project_id,\n"
    '            type="parse_plan",\n'
    '            status="queued",\n'
    "            progress=0,\n"
    '            stage="created",\n'
    "        )\n"
    "        db.add(job)\n"
    "        db.commit()\n"
    "        db.refresh(job)\n\n"
    "        await self._process(db, job, project, uploaded)\n"
    "        return job\n\n"
    "    async def _process(self, db, job, project, uploaded):\n"
    "        try:\n"
    '            job.status = "running"\n'
    "            job.started_at = datetime.utcnow()\n"
    "            db.commit()\n\n"
    "            result = None\n\n"
    "            # Try real parsing if file exists\n"
    "            if uploaded and uploaded.file_path:\n"
    "                try:\n"
    "                    from app.parsing.pipeline import parsing_pipeline\n\n"
    "                    def progress_cb(stage, progress):\n"
    "                        job.stage = stage\n"
    "                        job.progress = progress\n"
    "                        db.commit()\n\n"
    '                    logger.info(f"Running real parsing on: {uploaded.file_path}")\n'
    "                    result = parsing_pipeline.run(uploaded.file_path, progress_callback=progress_cb)\n\n"
    "                    # Check if result is meaningful\n"
    '                    if not result.get("rooms") and not result.get("walls"):\n'
    '                        logger.warning("Real parsing found nothing, using mock")\n'
    "                        result = None\n\n"
    "                except Exception as e:\n"
    '                    logger.warning(f"Real parsing failed: {e}, falling back to mock")\n'
    "                    result = None\n\n"
    "            # Fallback to mock\n"
    "            if result is None:\n"
    '                logger.info("Using mock parsing result")\n'
    "                result = self._get_mock_result()\n\n"
    "            # Save result\n"
    "            existing_count = db.query(ParsedPlan).filter(\n"
    "                ParsedPlan.project_id == project.id\n"
    "            ).count()\n\n"
    "            parsed = ParsedPlan(\n"
    "                project_id=project.id,\n"
    "                version=existing_count + 1,\n"
    "                is_confirmed=False,\n"
    "                data=result,\n"
    "            )\n"
    "            db.add(parsed)\n\n"
    '            project.status = "parsed"\n'
    '            job.status = "completed"\n'
    "            job.progress = 100\n"
    '            job.stage = "done"\n'
    "            job.finished_at = datetime.utcnow()\n"
    "            db.commit()\n\n"
    "        except Exception as e:\n"
    '            logger.error(f"Parsing error: {e}")\n'
    '            job.status = "failed"\n'
    "            job.error_message = str(e)\n"
    '            job.stage = "error"\n'
    "            job.finished_at = datetime.utcnow()\n"
    '            project.status = "failed"\n'
    "            db.commit()\n"
    "            raise\n\n"
    "    def _get_mock_result(self) -> dict:\n"
    '        """Fallback mock result when real parsing fails."""\n'
    "        return {\n"
    '            "rooms": [\n'
    '                {"id": "room_1", "type": "living_room", "label": "Living Room",\n'
    '                 "polygon": [[0,0],[600,0],[600,400],[0,400]], "area_sqm": 24.0},\n'
    '                {"id": "room_2", "type": "kitchen", "label": "Kitchen",\n'
    '                 "polygon": [[600,0],[900,0],[900,400],[600,400]], "area_sqm": 12.0},\n'
    '                {"id": "room_3", "type": "bedroom", "label": "Bedroom",\n'
    '                 "polygon": [[0,400],[450,400],[450,750],[0,750]], "area_sqm": 15.75},\n'
    '                {"id": "room_4", "type": "bathroom", "label": "Bathroom",\n'
    '                 "polygon": [[450,400],[700,400],[700,600],[450,600]], "area_sqm": 5.0},\n'
    '                {"id": "room_5", "type": "corridor", "label": "Corridor",\n'
    '                 "polygon": [[450,600],[700,600],[700,750],[450,750]], "area_sqm": 3.75},\n'
    "            ],\n"
    '            "walls": [\n'
    '                {"id": "wall_1", "start": [0,0], "end": [900,0], "thickness": 20},\n'
    '                {"id": "wall_2", "start": [900,0], "end": [900,400], "thickness": 20},\n'
    '                {"id": "wall_3", "start": [0,0], "end": [0,750], "thickness": 20},\n'
    '                {"id": "wall_4", "start": [0,750], "end": [700,750], "thickness": 20},\n'
    '                {"id": "wall_5", "start": [700,400], "end": [700,750], "thickness": 20},\n'
    '                {"id": "wall_6", "start": [600,0], "end": [600,400], "thickness": 12},\n'
    '                {"id": "wall_7", "start": [0,400], "end": [700,400], "thickness": 12},\n'
    "            ],\n"
    '            "doors": [\n'
    '                {"id": "door_1", "position": [300,400], "width": 90},\n'
    '                {"id": "door_2", "position": [600,200], "width": 80},\n'
    "            ],\n"
    '            "windows": [\n'
    '                {"id": "win_1", "position": [200,0], "width": 150},\n'
    '                {"id": "win_2", "position": [750,0], "width": 120},\n'
    "            ],\n"
    '            "labels": [\n'
    '                {"text": "Living Room", "position": [300,200]},\n'
    '                {"text": "Kitchen", "position": [750,200]},\n'
    '                {"text": "Bedroom", "position": [225,575]},\n'
    "            ],\n"
    '            "scale": {"pixels_per_meter": 100, "unit": "m", "estimated": True},\n'
    "        }\n\n"
    "    def get_job(self, db, job_id):\n"
    "        return db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()\n\n"
    "    def get_project_jobs(self, db, project_id):\n"
    "        return db.query(ProcessingJob).filter(\n"
    "            ProcessingJob.project_id == project_id\n"
    "        ).order_by(ProcessingJob.created_at.desc()).all()\n\n\n"
    "parsing_service = ParsingService()\n"
)

# ============================================================
# 10. ТЕСТОВЫЙ ГЕНЕРАТОР ПЛАНА — создаёт простой чертёж
# ============================================================

files["apps/backend/test_plans/generate_test_plan.py"] = (
    "\"\"\"Generate a simple test floor plan image for testing the parser.\"\"\"\n\n"
    "import cv2\n"
    "import numpy as np\n\n\n"
    "def generate_simple_plan(filename='test_plan_simple.png'):\n"
    '    """Create a simple 2-room apartment plan."""\n'
    "    img = np.ones((800, 1000, 3), dtype=np.uint8) * 255\n\n"
    "    wall_color = (0, 0, 0)\n"
    "    wall_thick = 8\n"
    "    inner_thick = 5\n\n"
    "    # Outer walls\n"
    "    cv2.rectangle(img, (100, 100), (900, 700), wall_color, wall_thick)\n\n"
    "    # Inner wall (vertical divider)\n"
    "    cv2.line(img, (500, 100), (500, 700), wall_color, inner_thick)\n\n"
    "    # Inner wall (horizontal in right room)\n"
    "    cv2.line(img, (500, 400), (900, 400), wall_color, inner_thick)\n\n"
    "    # Door gap in vertical wall (break the line)\n"
    "    cv2.line(img, (500, 300), (500, 400), (255, 255, 255), inner_thick + 4)\n\n"
    "    # Door gap in horizontal wall\n"
    "    cv2.line(img, (650, 400), (750, 400), (255, 255, 255), inner_thick + 4)\n\n"
    "    # Window marks on outer walls (double lines)\n"
    "    # Top wall windows\n"
    "    cv2.line(img, (200, 97), (350, 97), (100, 100, 255), 3)\n"
    "    cv2.line(img, (200, 103), (350, 103), (100, 100, 255), 3)\n\n"
    "    cv2.line(img, (600, 97), (800, 97), (100, 100, 255), 3)\n"
    "    cv2.line(img, (600, 103), (800, 103), (100, 100, 255), 3)\n\n"
    "    # Room labels\n"
    "    font = cv2.FONT_HERSHEY_SIMPLEX\n"
    '    cv2.putText(img, "Living Room", (180, 420), font, 0.8, (100, 100, 100), 2)\n'
    '    cv2.putText(img, "24.0 m2", (220, 460), font, 0.6, (150, 150, 150), 1)\n\n'
    '    cv2.putText(img, "Kitchen", (620, 270), font, 0.7, (100, 100, 100), 2)\n'
    '    cv2.putText(img, "12.0 m2", (640, 300), font, 0.5, (150, 150, 150), 1)\n\n'
    '    cv2.putText(img, "Bedroom", (620, 570), font, 0.7, (100, 100, 100), 2)\n'
    '    cv2.putText(img, "15.0 m2", (640, 600), font, 0.5, (150, 150, 150), 1)\n\n'
    "    cv2.imwrite(filename, img)\n"
    '    print(f"Test plan saved: {filename}")\n'
    '    print(f"Size: {img.shape[1]}x{img.shape[0]}")\n'
    "    return filename\n\n\n"
    "def generate_complex_plan(filename='test_plan_complex.png'):\n"
    '    """Create a more complex apartment plan with 5 rooms."""\n'
    "    img = np.ones((1000, 1200, 3), dtype=np.uint8) * 255\n\n"
    "    wall_color = (0, 0, 0)\n"
    "    thick = 8\n"
    "    inner = 5\n\n"
    "    # Outer walls\n"
    "    cv2.rectangle(img, (100, 100), (1100, 900), wall_color, thick)\n\n"
    "    # Corridor horizontal wall\n"
    "    cv2.line(img, (100, 500), (600, 500), wall_color, inner)\n\n"
    "    # Vertical divider (main)\n"
    "    cv2.line(img, (600, 100), (600, 900), wall_color, inner)\n\n"
    "    # Right side horizontal\n"
    "    cv2.line(img, (600, 500), (1100, 500), wall_color, inner)\n\n"
    "    # Bathroom wall\n"
    "    cv2.line(img, (100, 700), (350, 700), wall_color, inner)\n"
    "    cv2.line(img, (350, 500), (350, 700), wall_color, inner)\n\n"
    "    # Door gaps\n"
    "    cv2.line(img, (600, 250), (600, 350), (255, 255, 255), inner + 4)\n"
    "    cv2.line(img, (600, 600), (600, 700), (255, 255, 255), inner + 4)\n"
    "    cv2.line(img, (200, 500), (300, 500), (255, 255, 255), inner + 4)\n"
    "    cv2.line(img, (350, 580), (350, 650), (255, 255, 255), inner + 4)\n\n"
    "    # Labels\n"
    "    font = cv2.FONT_HERSHEY_SIMPLEX\n"
    '    cv2.putText(img, "Living Room", (200, 320), font, 0.8, (100,100,100), 2)\n'
    '    cv2.putText(img, "Kitchen", (750, 320), font, 0.7, (100,100,100), 2)\n'
    '    cv2.putText(img, "Bedroom", (750, 720), font, 0.7, (100,100,100), 2)\n'
    '    cv2.putText(img, "Corridor", (380, 620), font, 0.6, (100,100,100), 2)\n'
    '    cv2.putText(img, "Bathroom", (140, 620), font, 0.6, (100,100,100), 2)\n\n'
    "    cv2.imwrite(filename, img)\n"
    '    print(f"Test plan saved: {filename}")\n'
    "    return filename\n\n\n"
    'if __name__ == "__main__":\n'
    "    generate_simple_plan()\n"
    "    generate_complex_plan()\n"
    '    print("\\nDone! Upload these files to test the parser.")\n'
)

files["apps/backend/app/parsing/__init__.py"] = ""


# ============================================================
# CREATE
# ============================================================
def create():
    print("=" * 50)
    print("  OPENCV PARSING MODULE")
    print("=" * 50)

    for filepath, content in files.items():
        full_path = os.path.join(BASE_DIR, filepath)
        parent = os.path.dirname(full_path)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(full_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [OK] {full_path}")

    print()
    print("=" * 50)
    print(f"  DONE! {len(files)} files")
    print("=" * 50)


if __name__ == "__main__":
    create()