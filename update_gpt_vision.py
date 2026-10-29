import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. CONFIG — добавляем AI настройки
# ============================================================

files["apps/backend/app/core/config.py"] = (
    "import os\n"
    "from pathlib import Path\n"
    "from typing import List, Optional\n"
    "from pydantic_settings import BaseSettings\n\n\n"
    "class Settings(BaseSettings):\n"
    '    PROJECT_NAME: str = "AI Interior Planner"\n'
    '    VERSION: str = "0.2.0"\n'
    "    DEBUG: bool = False\n\n"
    '    HOST: str = "0.0.0.0"\n'
    "    PORT: int = 8000\n"
    '    API_V1_PREFIX: str = "/api/v1"\n'
    '    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]\n\n'
    '    DATABASE_URL: str = "sqlite:///./storage/database.db"\n\n'
    "    STORAGE_PATH: str = str(Path(__file__).resolve().parent.parent.parent / \"storage\")\n"
    "    MAX_UPLOAD_SIZE_MB: int = 50\n\n"
    "    # AI Vision API\n"
    '    AI_API_KEY: Optional[str] = None\n'
    '    AI_API_BASE: str = "https://neuroapi.host/v1"\n'
    '    AI_MODEL: str = "gpt-4o"\n\n'
    "    class Config:\n"
    '        env_file = ".env"\n'
    '        env_file_encoding = "utf-8"\n\n\n'
    "settings = Settings()\n"
    "os.makedirs(settings.STORAGE_PATH, exist_ok=True)\n"
)

# ============================================================
# 2. GPT VISION ANALYZER — анализ плана через AI
# ============================================================

files["apps/backend/app/parsing/gpt_analyzer.py"] = (
    "import base64\n"
    "import json\n"
    "import logging\n"
    "from pathlib import Path\n"
    "from typing import Optional, Dict\n"
    "from openai import OpenAI\n"
    "from app.core.config import settings\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "SYSTEM_PROMPT = \"\"\"You are an expert architect analyzing floor plans.\n"
    "You receive an image of a 2D floor plan and must identify:\n"
    "1. All rooms with their types and approximate names\n"
    "2. Doors (locations described relative to rooms)\n"
    "3. Windows (locations described relative to rooms)\n"
    "4. Any text labels visible on the plan\n"
    "5. Scale information if visible (dimensions like 3.5m, 4200mm)\n\n"
    "Room types must be one of: living_room, bedroom, kitchen, bathroom, corridor, office, storage, balcony\n\n"
    "You MUST respond ONLY with valid JSON, no markdown, no explanation.\n"
    "Use this exact format:\n"
    "{\n"
    '  "rooms": [\n'
    '    {\n'
    '      "id": "room_1",\n'
    '      "type": "living_room",\n'
    '      "label": "Living Room",\n'
    '      "position": "left side of the plan",\n'
    '      "relative_size": "large",\n'
    '      "estimated_area_sqm": 24.0\n'
    "    }\n"
    "  ],\n"
    '  "doors": [\n'
    '    {\n'
    '      "id": "door_1",\n'
    '      "description": "between living room and kitchen",\n'
    '      "connects": ["room_1", "room_2"]\n'
    "    }\n"
    "  ],\n"
    '  "windows": [\n'
    '    {\n'
    '      "id": "win_1",\n'
    '      "description": "on the north wall of living room",\n'
    '      "room_id": "room_1"\n'
    "    }\n"
    "  ],\n"
    '  "labels_found": ["Kitchen", "3.5m", "Bedroom"],\n'
    '  "total_rooms": 5,\n'
    '  "estimated_total_area_sqm": 65.0,\n'
    '  "scale_info": "dimensions found: 3.5m marked on kitchen wall",\n'
    '  "plan_description": "Standard 2-bedroom apartment with open kitchen"\n'
    "}\n\"\"\"\n\n\n"
    "class GPTAnalyzer:\n"
    '    \"\"\"Analyzes floor plans using GPT-4 Vision API.\"\"\"\n\n'
    "    def __init__(self):\n"
    "        self.client = None\n"
    "        if settings.AI_API_KEY:\n"
    "            self.client = OpenAI(\n"
    "                api_key=settings.AI_API_KEY,\n"
    "                base_url=settings.AI_API_BASE,\n"
    "            )\n"
    '            logger.info(f"GPT Analyzer initialized: model={settings.AI_MODEL}, base={settings.AI_API_BASE}")\n'
    "        else:\n"
    '            logger.warning("AI_API_KEY not set — GPT analyzer disabled")\n\n'
    "    def is_available(self) -> bool:\n"
    "        return self.client is not None\n\n"
    "    def analyze(self, image_path: str) -> Optional[Dict]:\n"
    '        \"\"\"Send floor plan image to GPT Vision and get room analysis.\"\"\"\n'
    "        if not self.client:\n"
    '            logger.warning("GPT analyzer not available")\n'
    "            return None\n\n"
    "        path = Path(image_path)\n"
    "        if not path.exists():\n"
    '            logger.error(f"Image not found: {image_path}")\n'
    "            return None\n\n"
    "        try:\n"
    '            logger.info(f"Sending plan to GPT Vision: {image_path}")\n\n'
    "            # Read and encode image\n"
    '            with open(image_path, "rb") as f:\n'
    "                image_data = base64.b64encode(f.read()).decode(\"utf-8\")\n\n"
    "            # Determine mime type\n"
    "            ext = path.suffix.lower()\n"
    "            mime_types = {\n"
    '                ".png": "image/png",\n'
    '                ".jpg": "image/jpeg",\n'
    '                ".jpeg": "image/jpeg",\n'
    "            }\n"
    '            mime = mime_types.get(ext, "image/png")\n\n'
    "            # Call API\n"
    "            response = self.client.chat.completions.create(\n"
    "                model=settings.AI_MODEL,\n"
    "                messages=[\n"
    "                    {\n"
    '                        "role": "system",\n'
    '                        "content": SYSTEM_PROMPT,\n'
    "                    },\n"
    "                    {\n"
    '                        "role": "user",\n'
    '                        "content": [\n'
    "                            {\n"
    '                                "type": "text",\n'
    '                                "text": "Analyze this floor plan. Identify all rooms, their types, doors, windows, and any text labels. Respond with JSON only.",\n'
    "                            },\n"
    "                            {\n"
    '                                "type": "image_url",\n'
    '                                "image_url": {\n'
    '                                    "url": f"data:{mime};base64,{image_data}",\n'
    '                                    "detail": "high",\n'
    "                                },\n"
    "                            },\n"
    "                        ],\n"
    "                    },\n"
    "                ],\n"
    "                max_tokens=2000,\n"
    "                temperature=0.1,\n"
    "            )\n\n"
    "            # Parse response\n"
    "            content = response.choices[0].message.content\n"
    '            logger.info(f"GPT response length: {len(content)}")\n\n'
    "            # Clean markdown if present\n"
    '            content = content.strip()\n'
    '            if content.startswith("```"):\n'
    "                lines = content.split(\"\\n\")\n"
    "                lines = [l for l in lines if not l.strip().startswith(\"```\")]\n"
    "                content = \"\\n\".join(lines)\n\n"
    "            result = json.loads(content)\n"
    '            logger.info(f"GPT found {result.get(\"total_rooms\", 0)} rooms")\n'
    "            return result\n\n"
    "        except json.JSONDecodeError as e:\n"
    '            logger.error(f"GPT returned invalid JSON: {e}")\n'
    '            logger.error(f"Raw content: {content[:500]}")\n'
    "            return None\n"
    "        except Exception as e:\n"
    '            logger.error(f"GPT Vision API error: {e}")\n'
    "            return None\n\n\n"
    "gpt_analyzer = GPTAnalyzer()\n"
)

# ============================================================
# 3. PIPELINE — объединяем OpenCV + GPT Vision
# ============================================================

files["apps/backend/app/parsing/pipeline.py"] = (
    "import logging\n"
    "from typing import Optional, List\n\n"
    "from app.parsing.preprocessor import Preprocessor\n"
    "from app.parsing.wall_detector import WallDetector\n"
    "from app.parsing.room_detector import RoomDetector\n"
    "from app.parsing.door_window_detector import DoorWindowDetector\n"
    "from app.parsing.ocr_extractor import OCRExtractor\n"
    "from app.parsing.scale_estimator import ScaleEstimator\n"
    "from app.parsing.gpt_analyzer import gpt_analyzer\n\n"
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
    "        # Step 1: Preprocess image\n"
    "        if progress_callback:\n"
    '            progress_callback("preprocessing", 10)\n'
    "        preprocessed = self.preprocessor.process(file_path)\n\n"
    "        # Step 2: OpenCV — detect walls (reliable)\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_walls", 25)\n'
    "        walls = self.wall_detector.detect(preprocessed)\n\n"
    "        # Step 3: GPT Vision — analyze rooms, types, labels\n"
    "        gpt_result = None\n"
    "        if gpt_analyzer.is_available():\n"
    "            if progress_callback:\n"
    '                progress_callback("ai_analyzing", 40)\n'
    "            try:\n"
    "                gpt_result = gpt_analyzer.analyze(file_path)\n"
    "            except Exception as e:\n"
    '                logger.warning(f"GPT analysis failed: {e}")\n\n'
    "        # Step 4: Build rooms from GPT + OpenCV\n"
    "        if progress_callback:\n"
    '            progress_callback("building_rooms", 60)\n\n'
    "        if gpt_result and gpt_result.get(\"rooms\"):\n"
    '            logger.info("Using GPT Vision results for rooms")\n'
    "            rooms = self._build_rooms_from_gpt(gpt_result, walls, preprocessed)\n"
    "            doors = self._build_doors_from_gpt(gpt_result, rooms)\n"
    "            windows = self._build_windows_from_gpt(gpt_result, rooms)\n"
    "            labels = self._build_labels_from_gpt(gpt_result, rooms)\n"
    "            scale = self._build_scale_from_gpt(gpt_result, rooms)\n"
    "        else:\n"
    '            logger.info("GPT not available, using OpenCV only")\n'
    "            rooms = self.room_detector.detect(preprocessed, walls)\n"
    "            doors_list, windows_list = self.door_window_detector.detect(preprocessed, walls)\n"
    "            doors = doors_list\n"
    "            windows = windows_list\n"
    "            labels = []\n"
    "            scale = self.scale_estimator.estimate(preprocessed, labels, rooms)\n\n"
    "        # Generate labels if empty\n"
    "        if not labels and rooms:\n"
    "            for room in rooms:\n"
    '                poly = room.get("polygon", [])\n'
    "                if poly:\n"
    "                    cx = sum(p[0] for p in poly) // len(poly)\n"
    "                    cy = sum(p[1] for p in poly) // len(poly)\n"
    '                    labels.append({"text": room["label"], "position": [cx, cy]})\n\n'
    "        # Step 5: Normalize coordinates\n"
    "        if progress_callback:\n"
    '            progress_callback("normalizing", 85)\n\n'
    "        # Calculate areas before normalization\n"
    "        if scale and rooms:\n"
    '            ppm = scale.get("pixels_per_meter", 100)\n'
    "            for room in rooms:\n"
    '                apx = room.get("area_px", 0)\n'
    "                if apx > 0 and ppm > 0:\n"
    '                    room["area_sqm"] = round(apx / (ppm * ppm), 1)\n'
    '                room.pop("area_px", None)\n\n'
    "        walls, rooms, doors, windows, labels = self._normalize(\n"
    '            walls, rooms, doors, windows, labels, preprocessed["processed_size"]\n'
    "        )\n\n"
    "        if progress_callback:\n"
    '            progress_callback("finalizing", 95)\n\n'
    "        result = {\n"
    '            "rooms": rooms,\n'
    '            "walls": walls,\n'
    '            "doors": doors,\n'
    '            "windows": windows,\n'
    '            "labels": labels,\n'
    '            "scale": scale,\n'
    '            "ai_analysis": gpt_result,\n'
    "        }\n\n"
    '        logger.info(f"=== DONE: {len(rooms)} rooms, {len(walls)} walls, "\n'
    '                    f"{len(doors)} doors, {len(windows)} windows "\n'
    '                    f"(AI: {\"yes\" if gpt_result else \"no\"}) ===")\n'
    "        return result\n\n"
    "    def _build_rooms_from_gpt(self, gpt_result, walls, preprocessed):\n"
    '        \"\"\"Build room polygons using GPT room info + wall geometry.\"\"\"\n'
    '        gpt_rooms = gpt_result.get("rooms", [])\n'
    '        proc_w, proc_h = preprocessed["processed_size"]\n\n'
    "        if not gpt_rooms:\n"
    "            return []\n\n"
    "        # Strategy: divide the plan into grid cells based on number of rooms\n"
    "        # and assign each room to a cell based on GPT's position description\n"
    "        n_rooms = len(gpt_rooms)\n\n"
    "        # Find wall bounding box\n"
    "        if walls:\n"
    "            all_x = []\n"
    "            all_y = []\n"
    "            for w in walls:\n"
    '                all_x.extend([w["start"][0], w["end"][0]])\n'
    '                all_y.extend([w["start"][1], w["end"][1]])\n'
    "            min_x, max_x = min(all_x), max(all_x)\n"
    "            min_y, max_y = min(all_y), max(all_y)\n"
    "        else:\n"
    "            min_x, min_y = 50, 50\n"
    "            max_x, max_y = proc_w - 50, proc_h - 50\n\n"
    "        total_w = max_x - min_x\n"
    "        total_h = max_y - min_y\n\n"
    "        # Build rooms using GPT info\n"
    "        rooms = []\n"
    "        # Simple layout: split the space proportionally\n"
    "        # Position mapping\n"
    "        positions = {\n"
    '            "left": (0, 0.5, 0, 1),\n'
    '            "right": (0.5, 1, 0, 1),\n'
    '            "top": (0, 1, 0, 0.5),\n'
    '            "bottom": (0, 1, 0.5, 1),\n'
    '            "top-left": (0, 0.5, 0, 0.5),\n'
    '            "top-right": (0.5, 1, 0, 0.5),\n'
    '            "bottom-left": (0, 0.5, 0.5, 1),\n'
    '            "bottom-right": (0.5, 1, 0.5, 1),\n'
    '            "center": (0.2, 0.8, 0.2, 0.8),\n'
    "        }\n\n"
    "        used_areas = []\n\n"
    "        for i, gpt_room in enumerate(gpt_rooms):\n"
    '            room_id = gpt_room.get("id", f"room_{i+1}")\n'
    '            room_type = gpt_room.get("type", "bedroom")\n'
    '            room_label = gpt_room.get("label", room_type)\n'
    '            position_desc = gpt_room.get("position", "").lower()\n'
    '            size_desc = gpt_room.get("relative_size", "medium").lower()\n'
    '            area_sqm = gpt_room.get("estimated_area_sqm", 15)\n\n'
    "            # Find best position match\n"
    "            best_pos = None\n"
    "            for key, bounds in positions.items():\n"
    "                if key in position_desc:\n"
    "                    best_pos = bounds\n"
    "                    break\n\n"
    "            if not best_pos:\n"
    "                # Auto-assign based on index\n"
    "                if n_rooms <= 2:\n"
    "                    grid = [(0, 0.5, 0, 1), (0.5, 1, 0, 1)]\n"
    "                elif n_rooms <= 4:\n"
    "                    grid = [(0, 0.5, 0, 0.5), (0.5, 1, 0, 0.5),\n"
    "                            (0, 0.5, 0.5, 1), (0.5, 1, 0.5, 1)]\n"
    "                else:\n"
    "                    grid = [(0, 0.33, 0, 0.5), (0.33, 0.66, 0, 0.5), (0.66, 1, 0, 0.5),\n"
    "                            (0, 0.33, 0.5, 1), (0.33, 0.66, 0.5, 1), (0.66, 1, 0.5, 1)]\n"
    "                best_pos = grid[i % len(grid)]\n\n"
    "            # Scale factor based on size\n"
    "            size_factor = {\"small\": 0.8, \"medium\": 0.95, \"large\": 1.0}.get(size_desc, 0.95)\n\n"
    "            x1_frac, x2_frac, y1_frac, y2_frac = best_pos\n\n"
    "            # Calculate pixel coordinates\n"
    "            rx1 = int(min_x + total_w * x1_frac)\n"
    "            rx2 = int(min_x + total_w * x2_frac)\n"
    "            ry1 = int(min_y + total_h * y1_frac)\n"
    "            ry2 = int(min_y + total_h * y2_frac)\n\n"
    "            # Add small padding\n"
    "            pad = 5\n"
    "            rx1 += pad\n"
    "            ry1 += pad\n"
    "            rx2 -= pad\n"
    "            ry2 -= pad\n\n"
    "            polygon = [[rx1, ry1], [rx2, ry1], [rx2, ry2], [rx1, ry2]]\n"
    "            area_px = float((rx2 - rx1) * (ry2 - ry1))\n\n"
    "            rooms.append({\n"
    '                "id": room_id,\n'
    '                "type": room_type,\n'
    '                "label": room_label,\n'
    '                "polygon": polygon,\n'
    '                "area_sqm": area_sqm,\n'
    '                "area_px": area_px,\n'
    "            })\n\n"
    "        return rooms\n\n"
    "    def _build_doors_from_gpt(self, gpt_result, rooms):\n"
    '        gpt_doors = gpt_result.get("doors", [])\n'
    "        doors = []\n"
    "        for i, gpt_door in enumerate(gpt_doors):\n"
    '            connects = gpt_door.get("connects", [])\n'
    "            # Place door between two rooms\n"
    "            if len(connects) >= 2 and rooms:\n"
    "                r1 = next((r for r in rooms if r[\"id\"] == connects[0]), None)\n"
    "                r2 = next((r for r in rooms if r[\"id\"] == connects[1]), None)\n"
    "                if r1 and r2:\n"
    '                    p1 = r1["polygon"]\n'
    '                    p2 = r2["polygon"]\n'
    "                    cx1 = sum(p[0] for p in p1) // len(p1)\n"
    "                    cy1 = sum(p[1] for p in p1) // len(p1)\n"
    "                    cx2 = sum(p[0] for p in p2) // len(p2)\n"
    "                    cy2 = sum(p[1] for p in p2) // len(p2)\n"
    "                    doors.append({\n"
    '                        "id": f"door_{i+1}",\n'
    '                        "position": [(cx1+cx2)//2, (cy1+cy2)//2],\n'
    '                        "width": 80,\n'
    "                    })\n"
    "        return doors\n\n"
    "    def _build_windows_from_gpt(self, gpt_result, rooms):\n"
    '        gpt_windows = gpt_result.get("windows", [])\n'
    "        windows = []\n"
    "        for i, gpt_win in enumerate(gpt_windows):\n"
    '            room_id = gpt_win.get("room_id", "")\n'
    "            room = next((r for r in rooms if r[\"id\"] == room_id), None)\n"
    "            if room:\n"
    '                poly = room["polygon"]\n'
    "                # Place window on the top edge of the room\n"
    "                mid_x = (poly[0][0] + poly[1][0]) // 2\n"
    "                mid_y = poly[0][1]\n"
    "                windows.append({\n"
    '                    "id": f"win_{i+1}",\n'
    '                    "position": [mid_x, mid_y],\n'
    '                    "width": 100,\n'
    "                })\n"
    "        return windows\n\n"
    "    def _build_labels_from_gpt(self, gpt_result, rooms):\n"
    "        labels = []\n"
    '        for found in gpt_result.get("labels_found", []):\n'
    "            labels.append({\n"
    '                "text": found,\n'
    '                "position": [0, 0],  # will be updated\n'
    "            })\n"
    "        return labels\n\n"
    "    def _build_scale_from_gpt(self, gpt_result, rooms):\n"
    '        total_area = gpt_result.get("estimated_total_area_sqm", 60)\n'
    "        # Estimate pixels per meter from total area\n"
    "        if rooms:\n"
    "            total_px = sum(\n"
    '                r.get("area_px", 10000) for r in rooms\n'
    "            )\n"
    "            if total_area > 0:\n"
    "                import math\n"
    "                ppm = math.sqrt(total_px / total_area)\n"
    "                return {\n"
    '                    "pixels_per_meter": round(ppm, 1),\n'
    '                    "unit": "m",\n'
    '                    "estimated": True,\n'
    '                    "source": "gpt_vision",\n'
    "                }\n"
    "        return {\n"
    '            "pixels_per_meter": 100,\n'
    '            "unit": "m",\n'
    '            "estimated": True,\n'
    "        }\n\n"
    "    def _normalize(self, walls, rooms, doors, windows, labels, processed_size):\n"
    "        proc_w, proc_h = processed_size\n"
    "        all_x, all_y = [], []\n"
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
    '            w["start"] = list(tx(w["start"][0], w["start"][1]))\n'
    '            w["end"] = list(tx(w["end"][0], w["end"][1]))\n'
    "        for r in rooms:\n"
    '            r["polygon"] = [list(tx(p[0], p[1])) for p in r["polygon"]]\n'
    "        for d in doors:\n"
    '            d["position"] = list(tx(d["position"][0], d["position"][1]))\n'
    '            d["width"] = max(int(d.get("width", 80) * scale), 10)\n'
    "        for w in windows:\n"
    '            w["position"] = list(tx(w["position"][0], w["position"][1]))\n'
    '            w["width"] = max(int(w.get("width", 100) * scale), 10)\n'
    "        for l in labels:\n"
    '            if l["position"] != [0, 0]:\n'
    '                l["position"] = list(tx(l["position"][0], l["position"][1]))\n\n'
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
# 4. REQUIREMENTS — добавляем openai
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
    "openai>=1.0.0\n"
)


def create():
    print("=" * 50)
    print("  GPT VISION INTEGRATION")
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