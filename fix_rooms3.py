import os

BASE_DIR = "."
files = {}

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
    "        self.min_room_area_ratio = 0.008\n"
    "        self.max_room_area_ratio = 0.5\n\n"
    "    def detect(self, preprocessed: dict, walls: List[dict]) -> List[dict]:\n"
    '        logger.info("Detecting rooms...")\n\n'
    '        proc_w, proc_h = preprocessed["processed_size"]\n'
    "        total_area = proc_w * proc_h\n\n"
    "        if not walls:\n"
    "            return []\n\n"
    "        # APPROACH: Draw walls on blank image, then find enclosed spaces\n"
    "        # Key: do NOT over-dilate, keep internal walls!\n\n"
    "        wall_img = np.zeros((proc_h, proc_w), dtype=np.uint8)\n\n"
    "        # Draw detected walls\n"
    "        for wall in walls:\n"
    '            pt1 = (int(wall["start"][0]), int(wall["start"][1]))\n'
    '            pt2 = (int(wall["end"][0]), int(wall["end"][1]))\n'
    "            cv2.line(wall_img, pt1, pt2, 255, 8)\n\n"
    "        # ALSO add walls from binary image (catches things Hough missed)\n"
    '        binary = preprocessed["image_binary"]\n'
    "        # Thin the binary walls first\n"
    "        kernel_thin = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))\n"
    "        binary_thin = cv2.erode(binary, kernel_thin, iterations=1)\n"
    "        wall_img = cv2.bitwise_or(wall_img, binary_thin)\n\n"
    "        # MINIMAL dilation — just enough to close tiny pixel gaps\n"
    "        # but NOT enough to merge internal walls\n"
    "        kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))\n"
    "        wall_img = cv2.dilate(wall_img, kernel_close, iterations=2)\n\n"
    "        # Also close door-sized gaps in walls\n"
    "        # Use morphological close (dilate then erode)\n"
    "        kernel_door = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))\n"
    "        wall_closed = cv2.morphologyEx(wall_img, cv2.MORPH_CLOSE, kernel_door, iterations=3)\n\n"
    "        # Rooms = inverted (white spaces between walls)\n"
    "        rooms_mask = cv2.bitwise_not(wall_closed)\n\n"
    "        # Remove thin slivers\n"
    "        kernel_open = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))\n"
    "        rooms_mask = cv2.morphologyEx(rooms_mask, cv2.MORPH_OPEN, kernel_open, iterations=1)\n\n"
    "        # Find connected components\n"
    "        num_labels, labels_map, stats, centroids = cv2.connectedComponentsWithStats(\n"
    "            rooms_mask, connectivity=4\n"
    "        )\n\n"
    '        logger.info(f"Connected components: {num_labels - 1}")\n\n'
    "        rooms = []\n"
    "        room_idx = 0\n\n"
    "        for i in range(1, num_labels):\n"
    "            area = stats[i, cv2.CC_STAT_AREA]\n"
    "            x = stats[i, cv2.CC_STAT_LEFT]\n"
    "            y = stats[i, cv2.CC_STAT_TOP]\n"
    "            w = stats[i, cv2.CC_STAT_WIDTH]\n"
    "            h = stats[i, cv2.CC_STAT_HEIGHT]\n"
    "            area_ratio = area / total_area\n\n"
    "            # Skip background (outside apartment)\n"
    "            touches_border = (\n"
    "                x <= 5 or y <= 5 or\n"
    "                x + w >= proc_w - 5 or\n"
    "                y + h >= proc_h - 5\n"
    "            )\n\n"
    "            if touches_border:\n"
    '                logger.info(f"  Component {i}: SKIP (touches border, ratio={area_ratio:.3f})")\n'
    "                continue\n\n"
    "            if area_ratio > self.max_room_area_ratio:\n"
    '                logger.info(f"  Component {i}: SKIP (too large, ratio={area_ratio:.3f})")\n'
    "                continue\n\n"
    "            if area_ratio < self.min_room_area_ratio:\n"
    "                continue\n\n"
    "            # Skip thin shapes\n"
    "            if w < 30 or h < 30:\n"
    "                continue\n"
    "            aspect = max(w, h) / (min(w, h) + 1)\n"
    "            if aspect > 8:\n"
    "                continue\n\n"
    "            # Get contour\n"
    "            component_mask = (labels_map == i).astype(np.uint8) * 255\n"
    "            contours, _ = cv2.findContours(\n"
    "                component_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE\n"
    "            )\n"
    "            if not contours:\n"
    "                continue\n\n"
    "            contour = max(contours, key=cv2.contourArea)\n"
    "            epsilon = 0.015 * cv2.arcLength(contour, True)\n"
    "            approx = cv2.approxPolyDP(contour, epsilon, True)\n"
    "            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx]\n\n"
    "            if len(polygon) > 12:\n"
    "                polygon = [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]\n"
    "            if len(polygon) < 3:\n"
    "                continue\n\n"
    "            room_type = self._classify(area_ratio)\n"
    "            room_idx += 1\n\n"
    "            rooms.append({\n"
    '                "id": f"room_{room_idx}",\n'
    '                "type": room_type,\n'
    '                "label": ROOM_LABELS.get(room_type, room_type),\n'
    '                "polygon": polygon,\n'
    '                "area_sqm": 0,\n'
    '                "area_px": float(area),\n'
    "            })\n\n"
    '            logger.info(f"  Room {room_idx}: {room_type} ratio={area_ratio:.3f} "\n'
    '                        f"size=({w}x{h})")\n\n'
    '        logger.info(f"Total rooms: {len(rooms)}")\n\n'
    "        # If still only 1 room found, try alternative approach\n"
    "        if len(rooms) <= 1:\n"
    '            logger.info("Only 0-1 rooms found, trying stricter approach...")\n'
    "            rooms2 = self._detect_strict(preprocessed, walls)\n"
    "            if len(rooms2) > len(rooms):\n"
    "                rooms = rooms2\n\n"
    "        return rooms\n\n"
    "    def _detect_strict(self, preprocessed, walls):\n"
    '        \"\"\"Alternative: draw ONLY detected wall lines, very thin.\"\"\"\n'
    '        proc_w, proc_h = preprocessed["processed_size"]\n'
    "        total_area = proc_w * proc_h\n\n"
    "        wall_img = np.zeros((proc_h, proc_w), dtype=np.uint8)\n"
    "        for wall in walls:\n"
    '            pt1 = (int(wall["start"][0]), int(wall["start"][1]))\n'
    '            pt2 = (int(wall["end"][0]), int(wall["end"][1]))\n'
    "            cv2.line(wall_img, pt1, pt2, 255, 4)\n\n"
    "        # Extend wall lines to image edges where they're close\n"
    "        # This helps close the outline\n"
    "        for wall in walls:\n"
    '            sx, sy = wall["start"]\n'
    '            ex, ey = wall["end"]\n'
    "            is_h = abs(ey - sy) < abs(ex - sx)\n\n"
    "            if is_h:\n"
    "                # Extend horizontal line to edges if close\n"
    "                if sx < 50:\n"
    "                    cv2.line(wall_img, (0, sy), (sx, sy), 255, 4)\n"
    "                if ex > proc_w - 50:\n"
    "                    cv2.line(wall_img, (ex, ey), (proc_w, ey), 255, 4)\n"
    "            else:\n"
    "                if sy < 50:\n"
    "                    cv2.line(wall_img, (sx, 0), (sx, sy), 255, 4)\n"
    "                if ey > proc_h - 50:\n"
    "                    cv2.line(wall_img, (ex, ey), (ex, proc_h), 255, 4)\n\n"
    "        # Close gaps at wall intersections\n"
    "        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))\n"
    "        wall_img = cv2.morphologyEx(wall_img, cv2.MORPH_CLOSE, kernel, iterations=2)\n\n"
    "        rooms_mask = cv2.bitwise_not(wall_img)\n"
    "        kernel_open = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))\n"
    "        rooms_mask = cv2.morphologyEx(rooms_mask, cv2.MORPH_OPEN, kernel_open, iterations=1)\n\n"
    "        num_labels, labels_map, stats, centroids = cv2.connectedComponentsWithStats(\n"
    "            rooms_mask, connectivity=4\n"
    "        )\n\n"
    '        logger.info(f"Strict approach: {num_labels - 1} components")\n\n'
    "        rooms = []\n"
    "        room_idx = 0\n\n"
    "        for i in range(1, num_labels):\n"
    "            area = stats[i, cv2.CC_STAT_AREA]\n"
    "            x = stats[i, cv2.CC_STAT_LEFT]\n"
    "            y = stats[i, cv2.CC_STAT_TOP]\n"
    "            w = stats[i, cv2.CC_STAT_WIDTH]\n"
    "            h = stats[i, cv2.CC_STAT_HEIGHT]\n"
    "            area_ratio = area / total_area\n\n"
    "            touches_border = (\n"
    "                x <= 2 or y <= 2 or\n"
    "                x + w >= proc_w - 2 or\n"
    "                y + h >= proc_h - 2\n"
    "            )\n"
    "            if touches_border:\n"
    "                continue\n"
    "            if area_ratio > self.max_room_area_ratio or area_ratio < self.min_room_area_ratio:\n"
    "                continue\n"
    "            if w < 30 or h < 30:\n"
    "                continue\n"
    "            if max(w,h) / (min(w,h)+1) > 8:\n"
    "                continue\n\n"
    "            component_mask = (labels_map == i).astype(np.uint8) * 255\n"
    "            contours, _ = cv2.findContours(\n"
    "                component_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE\n"
    "            )\n"
    "            if not contours:\n"
    "                continue\n"
    "            contour = max(contours, key=cv2.contourArea)\n"
    "            epsilon = 0.015 * cv2.arcLength(contour, True)\n"
    "            approx = cv2.approxPolyDP(contour, epsilon, True)\n"
    "            polygon = [[int(p[0][0]), int(p[0][1])] for p in approx]\n"
    "            if len(polygon) > 12:\n"
    "                polygon = [[x,y],[x+w,y],[x+w,y+h],[x,y+h]]\n"
    "            if len(polygon) < 3:\n"
    "                continue\n\n"
    "            room_type = self._classify(area_ratio)\n"
    "            room_idx += 1\n"
    "            rooms.append({\n"
    '                "id": f"room_{room_idx}",\n'
    '                "type": room_type,\n'
    '                "label": ROOM_LABELS.get(room_type, room_type),\n'
    '                "polygon": polygon,\n'
    '                "area_sqm": 0,\n'
    '                "area_px": float(area),\n'
    "            })\n"
    '            logger.info(f"  Strict room {room_idx}: {room_type} ratio={area_ratio:.3f}")\n\n'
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
# 2. ТЕСТОВЫЙ ПЛАН — гарантированно замкнутые комнаты
# ============================================================

files["apps/backend/test_plans/generate_test_plan.py"] = (
    "import cv2\n"
    "import numpy as np\n\n\n"
    "def generate_simple_plan(filename='test_plan_simple.png'):\n"
    "    img = np.ones((800, 1000, 3), dtype=np.uint8) * 255\n"
    "    c = (0, 0, 0)  # wall color\n"
    "    t = 10  # outer wall thickness\n"
    "    ti = 7  # inner wall thickness\n\n"
    "    # Outer walls — FULLY closed rectangle\n"
    "    # Top\n"
    "    cv2.line(img, (100, 100), (900, 100), c, t)\n"
    "    # Bottom\n"
    "    cv2.line(img, (100, 700), (900, 700), c, t)\n"
    "    # Left\n"
    "    cv2.line(img, (100, 100), (100, 700), c, t)\n"
    "    # Right\n"
    "    cv2.line(img, (900, 100), (900, 700), c, t)\n\n"
    "    # Inner vertical wall (divides left and right)\n"
    "    # WITH A GAP for door\n"
    "    cv2.line(img, (500, 100), (500, 280), c, ti)   # top part\n"
    "    cv2.line(img, (500, 380), (500, 700), c, ti)   # bottom part\n"
    "    # Gap at 280-380 = door\n\n"
    "    # Inner horizontal wall (divides right side)\n"
    "    cv2.line(img, (500, 400), (620, 400), c, ti)\n"
    "    cv2.line(img, (720, 400), (900, 400), c, ti)\n"
    "    # Gap at 620-720 = door\n\n"
    "    cv2.imwrite(filename, img)\n"
    '    print(f"Created: {filename}")\n\n\n'
    "def generate_complex_plan(filename='test_plan_complex.png'):\n"
    "    img = np.ones((1000, 1200, 3), dtype=np.uint8) * 255\n"
    "    c = (0, 0, 0)\n"
    "    t = 10\n"
    "    ti = 7\n\n"
    "    # Outer walls\n"
    "    cv2.line(img, (100, 100), (1100, 100), c, t)   # top\n"
    "    cv2.line(img, (100, 900), (1100, 900), c, t)   # bottom\n"
    "    cv2.line(img, (100, 100), (100, 900), c, t)    # left\n"
    "    cv2.line(img, (1100, 100), (1100, 900), c, t)  # right\n\n"
    "    # Vertical divider (main)\n"
    "    cv2.line(img, (600, 100), (600, 230), c, ti)\n"
    "    cv2.line(img, (600, 330), (600, 900), c, ti)\n"
    "    # Door gap 230-330\n\n"
    "    # Horizontal divider left side\n"
    "    cv2.line(img, (100, 500), (400, 500), c, ti)\n"
    "    cv2.line(img, (500, 500), (600, 500), c, ti)\n"
    "    # Door gap 400-500\n\n"
    "    # Horizontal divider right side\n"
    "    cv2.line(img, (600, 500), (800, 500), c, ti)\n"
    "    cv2.line(img, (900, 500), (1100, 500), c, ti)\n"
    "    # Door gap 800-900\n\n"
    "    # Small room (bathroom) bottom-left\n"
    "    cv2.line(img, (350, 500), (350, 700), c, ti)\n"
    "    cv2.line(img, (100, 700), (250, 700), c, ti)\n"
    "    cv2.line(img, (350, 700), (350, 700), c, ti)\n"
    "    # close it\n"
    "    cv2.line(img, (250, 700), (350, 700), c, ti)  # bottom of bathroom gap? no keep closed\n"
    "    # Actually make door in the bathroom wall\n"
    "    cv2.line(img, (350, 580), (350, 500), c, ti)  # top part of bathroom wall\n"
    "    # rewrite: bathroom right wall with gap\n"
    "    # clear previous\n"
    "    cv2.line(img, (350, 500), (350, 570), c, ti)\n"
    "    cv2.line(img, (350, 650), (350, 700), c, ti)\n"
    "    # gap 570-650 = door\n\n"
    "    cv2.imwrite(filename, img)\n"
    '    print(f"Created: {filename}")\n\n\n'
    'if __name__ == "__main__":\n'
    "    generate_simple_plan()\n"
    "    generate_complex_plan()\n"
    '    print("Done!")\n'
)


def create():
    print("=" * 50)
    print("  FIX ROOMS v3")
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