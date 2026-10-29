import os

BASE_DIR = "."
files = {}

# ============================================================
# 1. GPT WALL CLEANER — ИИ чистит стены
# ============================================================

files["apps/backend/app/parsing/gpt_analyzer.py"] = (
    "import base64\n"
    "import json\n"
    "import logging\n"
    "import cv2\n"
    "import numpy as np\n"
    "from pathlib import Path\n"
    "from typing import Optional, Dict, List\n"
    "from openai import OpenAI\n"
    "from app.core.config import settings\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "WALL_CLEANUP_PROMPT = \"\"\"You are an expert architect analyzing a floor plan.\n\n"
    "I will show you TWO images:\n"
    "1. The original floor plan\n"
    "2. The same plan with detected lines drawn in RED\n\n"
    "Each red line has a NUMBER label next to it.\n\n"
    "Your job:\n"
    "1. Look at each numbered red line\n"
    "2. Decide if it is a REAL WALL or NOT (dimension line, text, furniture, decoration, etc.)\n"
    "3. Check if any REAL walls are MISSING from the red lines\n\n"
    "Respond ONLY with valid JSON:\n"
    "{\n"
    '  "keep": [1, 2, 4, 7],\n'
    '  "remove": [3, 5, 6],\n'
    '  "remove_reasons": {\n'
    '    "3": "dimension/measurement line",\n'
    '    "5": "text underline",\n'
    '    "6": "furniture outline"\n'
    "  },\n"
    '  "missing_walls": [\n'
    "    {\n"
    '      "description": "wall between kitchen and corridor",\n'
    '      "approximate_start": "near line 2 end",\n'
    '      "approximate_end": "near line 7 start"\n'
    "    }\n"
    "  ],\n"
    '  "wall_issues": [\n'
    "    {\n"
    '      "line_id": 4,\n'
    '      "issue": "should be longer, extend to meet line 7"\n'
    "    }\n"
    "  ],\n"
    '  "total_real_walls": 12,\n'
    '  "confidence": 0.85\n'
    "}\n\n"
    "Rules:\n"
    "- Dimension lines (with numbers like 3.5m, 4200) are NOT walls\n"
    "- Door arcs are NOT walls\n"
    "- Furniture outlines are NOT walls\n"
    "- Text underlines are NOT walls\n"
    "- Short isolated lines that don't connect to anything are NOT walls\n"
    "- Real walls form the boundary of the apartment and divide rooms\n"
    "- Real walls are typically straight, horizontal or vertical\n"
    "- Real walls connect to other walls at corners\n"
    "\"\"\"\n\n\n"
    "ROOM_ANALYSIS_PROMPT = \"\"\"You are an expert architect.\n"
    "Analyze this floor plan image and identify ALL rooms.\n\n"
    "Respond ONLY with valid JSON:\n"
    "{\n"
    '  "rooms": [\n'
    "    {\n"
    '      "id": "room_1",\n'
    '      "type": "living_room",\n'
    '      "label": "Living Room",\n'
    '      "position": "left side",\n'
    '      "relative_size": "large",\n'
    '      "estimated_area_sqm": 24.0\n'
    "    }\n"
    "  ],\n"
    '  "doors": [\n'
    '    {"id": "door_1", "description": "between room_1 and room_2", "connects": ["room_1", "room_2"]}\n'
    "  ],\n"
    '  "windows": [\n'
    '    {"id": "win_1", "room_id": "room_1", "wall_side": "top"}\n'
    "  ],\n"
    '  "labels_found": ["Kitchen", "3.5m"],\n'
    '  "total_rooms": 5,\n'
    '  "estimated_total_area_sqm": 65.0,\n'
    '  "plan_description": "2-bedroom apartment"\n'
    "}\n\n"
    "Room types: living_room, bedroom, kitchen, bathroom, corridor, office, storage, balcony\n"
    "\"\"\"\n\n\n"
    "class GPTAnalyzer:\n\n"
    "    def __init__(self):\n"
    "        self.client = None\n"
    "        if settings.AI_API_KEY:\n"
    "            self.client = OpenAI(\n"
    "                api_key=settings.AI_API_KEY,\n"
    "                base_url=settings.AI_API_BASE,\n"
    "            )\n"
    '            logger.info(f"GPT Analyzer ready: {settings.AI_MODEL}")\n'
    "        else:\n"
    '            logger.warning("AI_API_KEY not set")\n\n'
    "    def is_available(self) -> bool:\n"
    "        return self.client is not None\n\n"
    "    def _encode_image(self, path: str) -> str:\n"
    '        with open(path, "rb") as f:\n'
    "            return base64.b64encode(f.read()).decode(\"utf-8\")\n\n"
    "    def _get_mime(self, path: str) -> str:\n"
    "        ext = Path(path).suffix.lower()\n"
    '        return {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(\n'
    '            ext.lstrip("."), "image/png"\n'
    "        )\n\n"
    "    def _call_api(self, system_prompt: str, user_text: str, images: list) -> Optional[dict]:\n"
    '        \"\"\"Call GPT Vision API with images.\"\"\"\n'
    "        if not self.client:\n"
    "            return None\n\n"
    "        content = [{\"type\": \"text\", \"text\": user_text}]\n"
    "        for img_path in images:\n"
    "            b64 = self._encode_image(img_path)\n"
    "            mime = self._get_mime(img_path)\n"
    "            content.append({\n"
    '                "type": "image_url",\n'
    '                "image_url": {"url": f"data:{mime};base64,{b64}", "detail": "high"},\n'
    "            })\n\n"
    "        try:\n"
    "            response = self.client.chat.completions.create(\n"
    "                model=settings.AI_MODEL,\n"
    "                messages=[\n"
    '                    {"role": "system", "content": system_prompt},\n'
    '                    {"role": "user", "content": content},\n'
    "                ],\n"
    "                max_tokens=2000,\n"
    "                temperature=0.1,\n"
    "            )\n"
    "            text = response.choices[0].message.content.strip()\n"
    "            # Clean markdown\n"
    '            if text.startswith("```"):\n'
    "                lines = text.split(\"\\n\")\n"
    "                lines = [l for l in lines if not l.strip().startswith(\"```\")]\n"
    "                text = \"\\n\".join(lines)\n"
    "            return json.loads(text)\n"
    "        except json.JSONDecodeError as e:\n"
    '            logger.error(f"Invalid JSON from GPT: {e}")\n'
    "            return None\n"
    "        except Exception as e:\n"
    '            logger.error(f"GPT API error: {e}")\n'
    "            return None\n\n"
    "    # ─── STEP 1: Clean walls ───\n\n"
    "    def clean_walls(\n"
    "        self,\n"
    "        original_image_path: str,\n"
    "        walls: List[dict],\n"
    "        preprocessed: dict,\n"
    "    ) -> List[dict]:\n"
    '        \"\"\"Send original plan + detected walls overlay to GPT.\n'
    "        GPT decides which lines are real walls and which are noise.\n"
    '        Returns cleaned wall list.\"\"\"\n\n'
    "        if not self.client or not walls:\n"
    "            return walls\n\n"
    '        logger.info(f"Cleaning walls with GPT: {len(walls)} lines to check")\n\n'
    "        # Create overlay image: original + red numbered lines\n"
    "        overlay_path = self._create_wall_overlay(\n"
    "            original_image_path, walls, preprocessed\n"
    "        )\n\n"
    "        if not overlay_path:\n"
    "            return walls\n\n"
    "        # Send both images to GPT\n"
    "        result = self._call_api(\n"
    "            system_prompt=WALL_CLEANUP_PROMPT,\n"
    "            user_text=(\n"
    "                f\"I detected {len(walls)} lines on this floor plan. \"\n"
    "                \"Image 1 is the original plan. \"\n"
    "                \"Image 2 shows the detected lines in RED with numbers. \"\n"
    "                \"Which lines are real walls? Which should be removed?\"\n"
    "            ),\n"
    "            images=[original_image_path, overlay_path],\n"
    "        )\n\n"
    "        # Clean up temp file\n"
    "        try:\n"
    "            os.remove(overlay_path)\n"
    "        except:\n"
    "            pass\n\n"
    "        if not result:\n"
    '            logger.warning("GPT wall cleanup returned no result")\n'
    "            return walls\n\n"
    "        # Apply GPT decisions\n"
    '        keep_ids = set(result.get("keep", []))\n'
    '        remove_ids = set(result.get("remove", []))\n\n'
    "        if not keep_ids and not remove_ids:\n"
    "            return walls\n\n"
    "        cleaned = []\n"
    "        for i, wall in enumerate(walls):\n"
    "            line_num = i + 1\n"
    "            if line_num in remove_ids:\n"
    '                reason = result.get("remove_reasons", {}).get(str(line_num), "unknown")\n'
    '                logger.info(f"  REMOVE wall {line_num}: {reason}")\n'
    "            elif keep_ids and line_num not in keep_ids:\n"
    '                logger.info(f"  REMOVE wall {line_num}: not in keep list")\n'
    "            else:\n"
    "                cleaned.append(wall)\n"
    '                logger.info(f"  KEEP wall {line_num}")\n\n'
    '        logger.info(f"Walls after cleanup: {len(walls)} -> {len(cleaned)}")\n\n'
    "        # Handle wall issues (extend walls etc)\n"
    '        issues = result.get("wall_issues", [])\n'
    "        for issue in issues:\n"
    '            logger.info(f"  Wall issue: line {issue.get(\"line_id\")}: {issue.get(\"issue\")}")\n\n'
    "        return cleaned\n\n"
    "    def _create_wall_overlay(self, original_path: str, walls: list, preprocessed: dict) -> Optional[str]:\n"
    '        \"\"\"Create image with original plan + red wall lines + numbers.\"\"\"\n'
    "        try:\n"
    "            img = cv2.imread(original_path)\n"
    "            if img is None:\n"
    "                return None\n\n"
    "            # Resize to match preprocessed size\n"
    '            proc_w, proc_h = preprocessed["processed_size"]\n'
    "            img = cv2.resize(img, (proc_w, proc_h))\n\n"
    "            # Draw walls in red with numbers\n"
    "            for i, wall in enumerate(walls):\n"
    '                pt1 = (int(wall["start"][0]), int(wall["start"][1]))\n'
    '                pt2 = (int(wall["end"][0]), int(wall["end"][1]))\n'
    "                # Red line\n"
    "                cv2.line(img, pt1, pt2, (0, 0, 255), 3)\n"
    "                # Number label\n"
    "                mid_x = (pt1[0] + pt2[0]) // 2\n"
    "                mid_y = (pt1[1] + pt2[1]) // 2\n"
    "                # White background for number\n"
    "                cv2.circle(img, (mid_x, mid_y), 15, (255, 255, 255), -1)\n"
    "                cv2.putText(\n"
    "                    img, str(i + 1),\n"
    "                    (mid_x - 8, mid_y + 5),\n"
    "                    cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2,\n"
    "                )\n\n"
    "            # Save to temp file\n"
    "            import tempfile\n"
    '            overlay_path = tempfile.mktemp(suffix=".png")\n'
    "            cv2.imwrite(overlay_path, img)\n"
    '            logger.info(f"Wall overlay saved: {overlay_path}")\n'
    "            return overlay_path\n\n"
    "        except Exception as e:\n"
    '            logger.error(f"Failed to create overlay: {e}")\n'
    "            return None\n\n"
    "    # ─── STEP 2: Analyze rooms ───\n\n"
    "    def analyze_rooms(self, image_path: str) -> Optional[dict]:\n"
    '        \"\"\"Analyze plan to identify rooms, types, doors, windows.\"\"\"\n'
    "        if not self.client:\n"
    "            return None\n\n"
    '        logger.info(f"Analyzing rooms with GPT: {image_path}")\n\n'
    "        result = self._call_api(\n"
    "            system_prompt=ROOM_ANALYSIS_PROMPT,\n"
    "            user_text=\"Analyze this floor plan. Identify all rooms, their types, doors, and windows.\",\n"
    "            images=[image_path],\n"
    "        )\n\n"
    "        if result:\n"
    '            logger.info(f"GPT found {result.get(\"total_rooms\", 0)} rooms")\n'
    "        return result\n\n\n"
    "import os\n"
    "gpt_analyzer = GPTAnalyzer()\n"
)

# ============================================================
# 2. PIPELINE — двухэтапный: стены → комнаты
# ============================================================

files["apps/backend/app/parsing/pipeline.py"] = (
    "import logging\n"
    "from typing import Optional, List\n\n"
    "from app.parsing.preprocessor import Preprocessor\n"
    "from app.parsing.wall_detector import WallDetector\n"
    "from app.parsing.room_detector import RoomDetector\n"
    "from app.parsing.door_window_detector import DoorWindowDetector\n"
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
    "        self.scale_estimator = ScaleEstimator()\n\n"
    "    def run(self, file_path: str, progress_callback=None) -> dict:\n"
    '        logger.info(f"=== PARSING START: {file_path} ===")\n\n'
    "        # ── Step 1: Preprocess ──\n"
    "        if progress_callback:\n"
    '            progress_callback("preprocessing", 5)\n'
    "        preprocessed = self.preprocessor.process(file_path)\n\n"
    "        # ── Step 2: OpenCV detect ALL lines ──\n"
    "        if progress_callback:\n"
    '            progress_callback("detecting_lines", 15)\n'
    "        raw_walls = self.wall_detector.detect(preprocessed)\n"
    '        logger.info(f"OpenCV found {len(raw_walls)} lines")\n\n'
    "        # ── Step 3: GPT cleans walls ──\n"
    "        walls = raw_walls\n"
    "        if gpt_analyzer.is_available():\n"
    "            if progress_callback:\n"
    '                progress_callback("ai_cleaning_walls", 25)\n'
    "            try:\n"
    "                walls = gpt_analyzer.clean_walls(\n"
    "                    file_path, raw_walls, preprocessed\n"
    "                )\n"
    "            except Exception as e:\n"
    '                logger.warning(f"GPT wall cleanup failed: {e}, using raw walls")\n'
    "                walls = raw_walls\n"
    "        else:\n"
    '            logger.info("GPT not available, using raw OpenCV walls")\n\n'
    "        # ── Step 4: GPT analyzes rooms ──\n"
    "        gpt_rooms_result = None\n"
    "        if gpt_analyzer.is_available():\n"
    "            if progress_callback:\n"
    '                progress_callback("ai_analyzing_rooms", 45)\n'
    "            try:\n"
    "                gpt_rooms_result = gpt_analyzer.analyze_rooms(file_path)\n"
    "            except Exception as e:\n"
    '                logger.warning(f"GPT room analysis failed: {e}")\n\n'
    "        # ── Step 5: Build rooms ──\n"
    "        if progress_callback:\n"
    '            progress_callback("building_rooms", 65)\n\n'
    "        if gpt_rooms_result and gpt_rooms_result.get(\"rooms\"):\n"
    '            logger.info("Building rooms from GPT analysis")\n'
    "            rooms = self._build_rooms_from_gpt(gpt_rooms_result, walls, preprocessed)\n"
    "            doors = self._build_doors_from_gpt(gpt_rooms_result, rooms)\n"
    "            windows = self._build_windows_from_gpt(gpt_rooms_result, rooms)\n"
    "            labels = self._build_labels(gpt_rooms_result, rooms)\n"
    "            scale = self._build_scale(gpt_rooms_result, rooms)\n"
    "        else:\n"
    '            logger.info("Using OpenCV-only detection")\n'
    "            rooms = self.room_detector.detect(preprocessed, walls)\n"
    "            doors_list, windows_list = self.door_window_detector.detect(preprocessed, walls)\n"
    "            doors = doors_list\n"
    "            windows = windows_list\n"
    "            labels = []\n"
    "            scale = self.scale_estimator.estimate(preprocessed, labels, rooms)\n\n"
    "        # Auto-generate labels\n"
    "        if not labels and rooms:\n"
    "            for room in rooms:\n"
    '                poly = room.get("polygon", [])\n'
    "                if poly:\n"
    "                    cx = sum(p[0] for p in poly) // len(poly)\n"
    "                    cy = sum(p[1] for p in poly) // len(poly)\n"
    '                    labels.append({"text": room["label"], "position": [cx, cy]})\n\n'
    "        # ── Step 6: Calculate areas ──\n"
    "        if progress_callback:\n"
    '            progress_callback("calculating", 80)\n\n'
    "        if scale and rooms:\n"
    '            ppm = scale.get("pixels_per_meter", 100)\n'
    "            for room in rooms:\n"
    '                apx = room.get("area_px", 0)\n'
    "                if apx > 0 and ppm > 0:\n"
    '                    room["area_sqm"] = round(apx / (ppm * ppm), 1)\n'
    '                room.pop("area_px", None)\n\n'
    "        # ── Step 7: Normalize coordinates ──\n"
    "        if progress_callback:\n"
    '            progress_callback("normalizing", 90)\n\n'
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
    '            "ai_used": gpt_analyzer.is_available(),\n'
    '            "raw_walls_count": len(raw_walls),\n'
    '            "cleaned_walls_count": len(walls),\n'
    "        }\n\n"
    '        logger.info(f"=== DONE: {len(rooms)} rooms, {len(walls)} walls "\n'
    '                    f"(raw: {len(raw_walls)}), "\n'
    '                    f"{len(doors)} doors, {len(windows)} windows ===")\n'
    "        return result\n\n"
    "    def _build_rooms_from_gpt(self, gpt_result, walls, preprocessed):\n"
    '        gpt_rooms = gpt_result.get("rooms", [])\n'
    '        proc_w, proc_h = preprocessed["processed_size"]\n'
    "        if not gpt_rooms:\n"
    "            return []\n\n"
    "        # Find bounding box from walls\n"
    "        if walls:\n"
    "            ax, ay = [], []\n"
    "            for w in walls:\n"
    '                ax.extend([w["start"][0], w["end"][0]])\n'
    '                ay.extend([w["start"][1], w["end"][1]])\n'
    "            min_x, max_x = min(ax), max(ax)\n"
    "            min_y, max_y = min(ay), max(ay)\n"
    "        else:\n"
    "            min_x, min_y = 50, 50\n"
    "            max_x, max_y = proc_w - 50, proc_h - 50\n\n"
    "        tw = max_x - min_x\n"
    "        th = max_y - min_y\n"
    "        n = len(gpt_rooms)\n\n"
    "        # Grid layout\n"
    "        if n <= 2:\n"
    "            grid = [(0,0.5,0,1),(0.5,1,0,1)]\n"
    "        elif n <= 4:\n"
    "            grid = [(0,0.5,0,0.5),(0.5,1,0,0.5),(0,0.5,0.5,1),(0.5,1,0.5,1)]\n"
    "        elif n <= 6:\n"
    "            grid = [(0,0.33,0,0.5),(0.33,0.66,0,0.5),(0.66,1,0,0.5),\n"
    "                    (0,0.33,0.5,1),(0.33,0.66,0.5,1),(0.66,1,0.5,1)]\n"
    "        else:\n"
    "            grid = [(0,0.25,0,0.5),(0.25,0.5,0,0.5),(0.5,0.75,0,0.5),(0.75,1,0,0.5),\n"
    "                    (0,0.25,0.5,1),(0.25,0.5,0.5,1),(0.5,0.75,0.5,1),(0.75,1,0.5,1)]\n\n"
    "        # Try to match position descriptions\n"
    "        pos_map = {\n"
    '            "left": (0,0.5,0,1), "right": (0.5,1,0,1),\n'
    '            "top": (0,1,0,0.5), "bottom": (0,1,0.5,1),\n'
    '            "top-left": (0,0.5,0,0.5), "top-right": (0.5,1,0,0.5),\n'
    '            "bottom-left": (0,0.5,0.5,1), "bottom-right": (0.5,1,0.5,1),\n'
    '            "center": (0.25,0.75,0.25,0.75),\n'
    "        }\n\n"
    "        rooms = []\n"
    "        used_grid = set()\n\n"
    "        for i, gr in enumerate(gpt_rooms):\n"
    '            pos_desc = gr.get("position", "").lower()\n'
    "            bounds = None\n"
    "            for key, val in pos_map.items():\n"
    "                if key in pos_desc:\n"
    "                    bounds = val\n"
    "                    break\n"
    "            if not bounds:\n"
    "                idx = i % len(grid)\n"
    "                while idx in used_grid and idx < len(grid) - 1:\n"
    "                    idx += 1\n"
    "                bounds = grid[idx]\n"
    "                used_grid.add(idx)\n\n"
    "            x1f, x2f, y1f, y2f = bounds\n"
    "            pad = 5\n"
    "            rx1 = int(min_x + tw * x1f) + pad\n"
    "            rx2 = int(min_x + tw * x2f) - pad\n"
    "            ry1 = int(min_y + th * y1f) + pad\n"
    "            ry2 = int(min_y + th * y2f) - pad\n\n"
    "            rooms.append({\n"
    '                "id": gr.get("id", f"room_{i+1}"),\n'
    '                "type": gr.get("type", "bedroom"),\n'
    '                "label": gr.get("label", gr.get("type", "Room")),\n'
    '                "polygon": [[rx1,ry1],[rx2,ry1],[rx2,ry2],[rx1,ry2]],\n'
    '                "area_sqm": gr.get("estimated_area_sqm", 15),\n'
    '                "area_px": float((rx2-rx1)*(ry2-ry1)),\n'
    "            })\n\n"
    "        return rooms\n\n"
    "    def _build_doors_from_gpt(self, gpt_result, rooms):\n"
    "        doors = []\n"
    '        for i, gd in enumerate(gpt_result.get("doors", [])):\n'
    '            connects = gd.get("connects", [])\n'
    "            if len(connects) >= 2:\n"
    '                r1 = next((r for r in rooms if r["id"] == connects[0]), None)\n'
    '                r2 = next((r for r in rooms if r["id"] == connects[1]), None)\n'
    "                if r1 and r2:\n"
    '                    c1 = [sum(p[0] for p in r1["polygon"])//4, sum(p[1] for p in r1["polygon"])//4]\n'
    '                    c2 = [sum(p[0] for p in r2["polygon"])//4, sum(p[1] for p in r2["polygon"])//4]\n'
    "                    doors.append({\n"
    '                        "id": f"door_{i+1}",\n'
    '                        "position": [(c1[0]+c2[0])//2, (c1[1]+c2[1])//2],\n'
    '                        "width": 80,\n'
    "                    })\n"
    "        return doors\n\n"
    "    def _build_windows_from_gpt(self, gpt_result, rooms):\n"
    "        windows = []\n"
    '        for i, gw in enumerate(gpt_result.get("windows", [])):\n'
    '            rid = gw.get("room_id", "")\n'
    '            room = next((r for r in rooms if r["id"] == rid), None)\n'
    "            if room:\n"
    '                p = room["polygon"]\n'
    '                side = gw.get("wall_side", "top")\n'
    '                if side == "top":\n'
    "                    pos = [(p[0][0]+p[1][0])//2, p[0][1]]\n"
    '                elif side == "bottom":\n'
    "                    pos = [(p[2][0]+p[3][0])//2, p[2][1]]\n"
    '                elif side == "left":\n'
    "                    pos = [p[0][0], (p[0][1]+p[3][1])//2]\n"
    "                else:\n"
    "                    pos = [p[1][0], (p[1][1]+p[2][1])//2]\n"
    "                windows.append({\n"
    '                    "id": f"win_{i+1}",\n'
    '                    "position": pos,\n'
    '                    "width": 100,\n'
    "                })\n"
    "        return windows\n\n"
    "    def _build_labels(self, gpt_result, rooms):\n"
    "        labels = []\n"
    "        for room in rooms:\n"
    '            poly = room["polygon"]\n'
    "            cx = sum(p[0] for p in poly) // len(poly)\n"
    "            cy = sum(p[1] for p in poly) // len(poly)\n"
    '            labels.append({"text": room["label"], "position": [cx, cy]})\n'
    "        return labels\n\n"
    "    def _build_scale(self, gpt_result, rooms):\n"
    '        total = gpt_result.get("estimated_total_area_sqm", 60)\n'
    "        total_px = sum(r.get(\"area_px\", 10000) for r in rooms)\n"
    "        if total > 0 and total_px > 0:\n"
    "            import math\n"
    "            ppm = math.sqrt(total_px / total)\n"
    '            return {"pixels_per_meter": round(ppm, 1), "unit": "m", "estimated": True, "source": "ai"}\n'
    '        return {"pixels_per_meter": 100, "unit": "m", "estimated": True}\n\n'
    "    def _normalize(self, walls, rooms, doors, windows, labels, processed_size):\n"
    "        all_x, all_y = [], []\n"
    "        for w in walls:\n"
    '            all_x.extend([w["start"][0], w["end"][0]])\n'
    '            all_y.extend([w["start"][1], w["end"][1]])\n'
    "        for r in rooms:\n"
    '            for p in r["polygon"]: all_x.append(p[0]); all_y.append(p[1])\n'
    "        for d in doors:\n"
    '            all_x.append(d["position"][0]); all_y.append(d["position"][1])\n'
    "        for w in windows:\n"
    '            all_x.append(w["position"][0]); all_y.append(w["position"][1])\n'
    "        if not all_x:\n"
    "            return walls, rooms, doors, windows, labels\n\n"
    "        mnx, mxx = min(all_x), max(all_x)\n"
    "        mny, mxy = min(all_y), max(all_y)\n"
    "        sw = max(mxx - mnx, 1)\n"
    "        sh = max(mxy - mny, 1)\n"
    "        sc = min(TARGET_WIDTH / sw, TARGET_HEIGHT / sh)\n\n"
    "        def tx(x, y):\n"
    "            return int((x-mnx)*sc+PADDING), int((y-mny)*sc+PADDING)\n\n"
    "        for w in walls:\n"
    '            w["start"] = list(tx(*w["start"]))\n'
    '            w["end"] = list(tx(*w["end"]))\n'
    "        for r in rooms:\n"
    '            r["polygon"] = [list(tx(*p)) for p in r["polygon"]]\n'
    "        for d in doors:\n"
    '            d["position"] = list(tx(*d["position"]))\n'
    '            d["width"] = max(int(d.get("width",80)*sc), 10)\n'
    "        for w in windows:\n"
    '            w["position"] = list(tx(*w["position"]))\n'
    '            w["width"] = max(int(w.get("width",100)*sc), 10)\n'
    "        for l in labels:\n"
    '            if l["position"] != [0,0]:\n'
    '                l["position"] = list(tx(*l["position"]))\n'
    "        return walls, rooms, doors, windows, labels\n\n\n"
    "parsing_pipeline = ParsingPipeline()\n"
)

# ============================================================
# 3. PARSING SERVICE — показывает инфо об ИИ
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
    "            if uploaded and uploaded.file_path:\n"
    "                try:\n"
    "                    from app.parsing.pipeline import parsing_pipeline\n\n"
    "                    def progress_cb(stage, progress):\n"
    "                        job.stage = stage\n"
    "                        job.progress = progress\n"
    "                        db.commit()\n\n"
    '                    logger.info(f"Parsing: {uploaded.file_path}")\n'
    "                    result = parsing_pipeline.run(\n"
    "                        uploaded.file_path,\n"
    "                        progress_callback=progress_cb,\n"
    "                    )\n\n"
    '                    if not result.get("walls"):\n'
    '                        logger.warning("No walls found")\n'
    "                        result = None\n\n"
    "                except Exception as e:\n"
    '                    logger.warning(f"Parsing failed: {e}")\n'
    "                    result = None\n\n"
    "            if result is None:\n"
    '                logger.info("Using mock result")\n'
    "                result = self._mock()\n\n"
    "            existing = db.query(ParsedPlan).filter(\n"
    "                ParsedPlan.project_id == project.id\n"
    "            ).count()\n\n"
    "            parsed = ParsedPlan(\n"
    "                project_id=project.id,\n"
    "                version=existing + 1,\n"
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
    '            logger.error(f"Error: {e}")\n'
    '            job.status = "failed"\n'
    "            job.error_message = str(e)\n"
    '            job.stage = "error"\n'
    "            job.finished_at = datetime.utcnow()\n"
    '            project.status = "failed"\n'
    "            db.commit()\n"
    "            raise\n\n"
    "    def _mock(self):\n"
    "        return {\n"
    '            "rooms": [\n'
    '                {"id":"room_1","type":"living_room","label":"Living Room","polygon":[[0,0],[600,0],[600,400],[0,400]],"area_sqm":24.0},\n'
    '                {"id":"room_2","type":"kitchen","label":"Kitchen","polygon":[[600,0],[900,0],[900,400],[600,400]],"area_sqm":12.0},\n'
    '                {"id":"room_3","type":"bedroom","label":"Bedroom","polygon":[[0,400],[450,400],[450,750],[0,750]],"area_sqm":15.75},\n'
    "            ],\n"
    '            "walls": [\n'
    '                {"id":"wall_1","start":[0,0],"end":[900,0],"thickness":15},\n'
    '                {"id":"wall_2","start":[900,0],"end":[900,400],"thickness":15},\n'
    '                {"id":"wall_3","start":[0,0],"end":[0,750],"thickness":15},\n'
    '                {"id":"wall_4","start":[0,750],"end":[450,750],"thickness":15},\n'
    '                {"id":"wall_5","start":[600,0],"end":[600,400],"thickness":12},\n'
    '                {"id":"wall_6","start":[0,400],"end":[450,400],"thickness":12},\n'
    "            ],\n"
    '            "doors": [{"id":"door_1","position":[300,400],"width":90}],\n'
    '            "windows": [{"id":"win_1","position":[200,0],"width":150}],\n'
    '            "labels": [{"text":"Living Room","position":[300,200]}],\n'
    '            "scale": {"pixels_per_meter":100,"unit":"m","estimated":True},\n'
    "        }\n\n"
    "    def get_job(self, db, job_id):\n"
    "        return db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()\n\n"
    "    def get_project_jobs(self, db, project_id):\n"
    "        return db.query(ProcessingJob).filter(\n"
    "            ProcessingJob.project_id == project_id\n"
    "        ).order_by(ProcessingJob.created_at.desc()).all()\n\n\n"
    "parsing_service = ParsingService()\n"
)


def create():
    print("=" * 50)
    print("  GPT VISION: CLEAN WALLS + ROOM ANALYSIS")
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