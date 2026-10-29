import os

BASE_DIR = "."
files = {}

files["apps/backend/app/parsing/gpt_analyzer.py"] = (
    "import base64\n"
    "import json\n"
    "import logging\n"
    "import cv2\n"
    "import numpy as np\n"
    "import os\n"
    "import tempfile\n"
    "from pathlib import Path\n"
    "from typing import Optional, Dict, List\n"
    "from openai import OpenAI\n"
    "from app.core.config import settings\n\n"
    "logger = logging.getLogger(__name__)\n\n\n"
    "WALL_CLEANUP_PROMPT = \"\"\"You are an expert architect analyzing floor plan images.\n\n"
    "You will see TWO images of the same floor plan:\n"
    "1. ORIGINAL floor plan\n"
    "2. Same plan with RED lines and BIG WHITE NUMBERS on each line\n\n"
    "Each detected line has a large white circle with a number inside it.\n\n"
    "YOUR TASK:\n"
    "Look at each numbered line and classify it:\n"
    "- WALL = real wall of the apartment (structural boundary)\n"
    "- NOT_WALL = dimension line, measurement annotation, text, furniture, door arc, decoration\n\n"
    "RULES for identifying NOT walls:\n"
    "- Lines with numbers/text near them (like 3.5m, 4200) = dimension lines, NOT walls\n"
    "- Very short lines that don't connect to other walls = NOT walls\n"
    "- Lines outside the main apartment outline = NOT walls\n"
    "- Curved or angled lines (door arcs) = NOT walls\n"
    "- Lines that are clearly part of text or labels = NOT walls\n"
    "- Thin lines between two numbers showing dimensions = NOT walls\n\n"
    "RULES for identifying REAL walls:\n"
    "- They form the outer boundary of the apartment\n"
    "- They divide interior into rooms\n"
    "- They are straight (horizontal or vertical)\n"
    "- They connect to other walls at corners or T-junctions\n"
    "- They are typically thick lines\n\n"
    "Respond ONLY with this JSON format:\n"
    "{\n"
    '  "walls": [1, 3, 5, 7, 8],\n'
    '  "not_walls": [2, 4, 6, 9],\n'
    '  "reasons": {\n'
    '    "2": "dimension line with measurement text",\n'
    '    "4": "too short, isolated, likely text",\n'
    '    "6": "door arc",\n'
    '    "9": "outside apartment boundary"\n'
    "  }\n"
    "}\n\n"
    "IMPORTANT: Every number from the image must appear in either 'walls' or 'not_walls' list.\n"
    "If unsure, put it in 'walls' (better to keep than remove).\n"
    "\"\"\"\n\n\n"
    "ROOM_ANALYSIS_PROMPT = \"\"\"You are an expert architect analyzing a floor plan.\n"
    "Identify ALL rooms in this plan.\n\n"
    "Respond ONLY with JSON:\n"
    "{\n"
    '  "rooms": [\n'
    '    {"id": "room_1", "type": "living_room", "label": "Living Room", "position": "left side", "relative_size": "large", "estimated_area_sqm": 24.0}\n'
    "  ],\n"
    '  "doors": [\n'
    '    {"id": "door_1", "connects": ["room_1", "room_2"]}\n'
    "  ],\n"
    '  "windows": [\n'
    '    {"id": "win_1", "room_id": "room_1", "wall_side": "top"}\n'
    "  ],\n"
    '  "labels_found": ["Kitchen", "3.5m"],\n'
    '  "total_rooms": 5,\n'
    '  "estimated_total_area_sqm": 65.0\n'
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
    '            logger.info(f"GPT ready: {settings.AI_MODEL}")\n'
    "        else:\n"
    '            logger.warning("AI_API_KEY not set")\n\n'
    "    def is_available(self) -> bool:\n"
    "        return self.client is not None\n\n"
    "    def _encode(self, path: str) -> str:\n"
    '        with open(path, "rb") as f:\n'
    "            return base64.b64encode(f.read()).decode()\n\n"
    "    def _mime(self, path: str) -> str:\n"
    "        ext = Path(path).suffix.lower().lstrip('.')\n"
    '        return {"png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg"}.get(ext,"image/png")\n\n'
    "    def _call(self, prompt: str, text: str, images: list) -> Optional[dict]:\n"
    "        if not self.client:\n"
    "            return None\n"
    "        content = [{\"type\":\"text\",\"text\":text}]\n"
    "        for img in images:\n"
    "            content.append({\n"
    '                "type":"image_url",\n'
    '                "image_url":{"url":f"data:{self._mime(img)};base64,{self._encode(img)}","detail":"high"}\n'
    "            })\n"
    "        try:\n"
    "            resp = self.client.chat.completions.create(\n"
    "                model=settings.AI_MODEL,\n"
    "                messages=[\n"
    '                    {"role":"system","content":prompt},\n'
    '                    {"role":"user","content":content}\n'
    "                ],\n"
    "                max_tokens=2000,\n"
    "                temperature=0.1,\n"
    "            )\n"
    "            raw = resp.choices[0].message.content.strip()\n"
    '            logger.info(f"GPT raw response ({len(raw)} chars): {raw[:300]}")\n'
    "            # Clean markdown\n"
    '            if raw.startswith("```"):\n'
    "                lines = raw.split(\"\\n\")\n"
    "                lines = [l for l in lines if not l.strip().startswith(\"```\")]\n"
    "                raw = \"\\n\".join(lines).strip()\n"
    "            return json.loads(raw)\n"
    "        except json.JSONDecodeError as e:\n"
    '            logger.error(f"JSON parse error: {e}\\nRaw: {raw[:500]}")\n'
    "            return None\n"
    "        except Exception as e:\n"
    '            logger.error(f"GPT error: {e}")\n'
    "            return None\n\n"
    "    # ─── Clean walls ───\n\n"
    "    def clean_walls(self, original_path: str, walls: List[dict], preprocessed: dict) -> List[dict]:\n"
    "        if not self.client or not walls:\n"
    "            return walls\n\n"
    '        logger.info(f"GPT wall cleanup: {len(walls)} lines")\n\n'
    "        overlay = self._make_overlay(original_path, walls, preprocessed)\n"
    "        if not overlay:\n"
    "            return walls\n\n"
    "        result = self._call(\n"
    "            WALL_CLEANUP_PROMPT,\n"
    "            f\"I found {len(walls)} lines on this floor plan. \"\n"
    "            \"Image 1 = original plan. Image 2 = detected lines in RED with numbers in WHITE circles. \"\n"
    "            \"Which numbered lines are REAL WALLS and which are NOT?\",\n"
    "            [original_path, overlay],\n"
    "        )\n\n"
    "        try:\n"
    "            os.remove(overlay)\n"
    "        except:\n"
    "            pass\n\n"
    "        if not result:\n"
    '            logger.warning("GPT returned nothing, keeping all walls")\n'
    "            return walls\n\n"
    "        # Parse result\n"
    '        wall_ids = set(result.get("walls", []))\n'
    '        not_wall_ids = set(result.get("not_walls", []))\n'
    '        reasons = result.get("reasons", {})\n\n'
    '        logger.info(f"GPT says: {len(wall_ids)} walls, {len(not_wall_ids)} not walls")\n\n'
    "        if not wall_ids and not not_wall_ids:\n"
    '            logger.warning("GPT returned empty lists, keeping all")\n'
    "            return walls\n\n"
    "        cleaned = []\n"
    "        for i, wall in enumerate(walls):\n"
    "            num = i + 1\n"
    "            if num in not_wall_ids:\n"
    "                reason = reasons.get(str(num), \"unknown\")\n"
    '                logger.info(f"  REMOVE line {num}: {reason}")\n'
    "            else:\n"
    "                cleaned.append(wall)\n"
    '                logger.info(f"  KEEP line {num}")\n\n'
    '        logger.info(f"Result: {len(walls)} -> {len(cleaned)} walls")\n'
    "        return cleaned\n\n"
    "    def _make_overlay(self, original_path, walls, preprocessed):\n"
    "        try:\n"
    "            img = cv2.imread(original_path)\n"
    "            if img is None:\n"
    "                return None\n\n"
    '            pw, ph = preprocessed["processed_size"]\n'
    "            img = cv2.resize(img, (pw, ph))\n\n"
    "            for i, wall in enumerate(walls):\n"
    '                pt1 = (int(wall["start"][0]), int(wall["start"][1]))\n'
    '                pt2 = (int(wall["end"][0]), int(wall["end"][1]))\n'
    "                num = i + 1\n\n"
    "                # Draw thick red line\n"
    "                cv2.line(img, pt1, pt2, (0, 0, 255), 4)\n\n"
    "                # Big white circle with number\n"
    "                mx = (pt1[0] + pt2[0]) // 2\n"
    "                my = (pt1[1] + pt2[1]) // 2\n"
    "                cv2.circle(img, (mx, my), 22, (255, 255, 255), -1)\n"
    "                cv2.circle(img, (mx, my), 22, (0, 0, 255), 2)\n\n"
    "                # Number text — big and clear\n"
    "                text = str(num)\n"
    "                font = cv2.FONT_HERSHEY_SIMPLEX\n"
    "                scale = 0.7 if num < 10 else 0.55\n"
    "                (tw, th), _ = cv2.getTextSize(text, font, scale, 2)\n"
    "                cv2.putText(\n"
    "                    img, text,\n"
    "                    (mx - tw // 2, my + th // 2),\n"
    "                    font, scale, (0, 0, 200), 2,\n"
    "                )\n\n"
    '            path = tempfile.mktemp(suffix=".png")\n'
    "            cv2.imwrite(path, img)\n"
    '            logger.info(f"Overlay saved: {path} ({len(walls)} lines)")\n'
    "            return path\n"
    "        except Exception as e:\n"
    '            logger.error(f"Overlay failed: {e}")\n'
    "            return None\n\n"
    "    # ─── Analyze rooms ───\n\n"
    "    def analyze_rooms(self, image_path: str) -> Optional[dict]:\n"
    "        if not self.client:\n"
    "            return None\n"
    '        logger.info(f"GPT room analysis: {image_path}")\n'
    "        result = self._call(\n"
    "            ROOM_ANALYSIS_PROMPT,\n"
    "            \"Analyze this floor plan. Identify all rooms, types, doors, windows.\",\n"
    "            [image_path],\n"
    "        )\n"
    "        if result:\n"
    '            logger.info(f"GPT found {result.get(\'total_rooms\', 0)} rooms")\n'
    "        return result\n\n\n"
    "gpt_analyzer = GPTAnalyzer()\n"
)


def create():
    print("=" * 50)
    print("  FIX GPT WALL CLEANUP")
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