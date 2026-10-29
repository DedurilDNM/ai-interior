import os

BASE_DIR = "."
files = {}

files["apps/backend/app/parsing/gpt_analyzer.py"] = """import base64
import json
import logging
import cv2
import numpy as np
import os
import tempfile
from pathlib import Path
from typing import Optional, List
from openai import OpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)


class GPTAnalyzer:

    def __init__(self):
        self.client = None
        if settings.AI_API_KEY:
            self.client = OpenAI(
                api_key=settings.AI_API_KEY,
                base_url=settings.AI_API_BASE,
            )
            logger.info(f"GPT ready: {settings.AI_MODEL} at {settings.AI_API_BASE}")
        else:
            logger.warning("AI_API_KEY not set")

    def is_available(self) -> bool:
        return self.client is not None

    def _encode(self, path: str) -> str:
        with open(path, "rb") as f:
            return base64.b64encode(f.read()).decode()

    def _mime(self, path: str) -> str:
        ext = Path(path).suffix.lower().lstrip(".")
        return {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(ext, "image/png")

    def _call(self, system: str, user_text: str, images: list) -> Optional[dict]:
        if not self.client:
            return None

        content = [{"type": "text", "text": user_text}]
        for img in images:
            content.append({
                "type": "image_url",
                "image_url": {
                    "url": f"data:{self._mime(img)};base64,{self._encode(img)}",
                    "detail": "high"
                }
            })

        try:
            resp = self.client.chat.completions.create(
                model=settings.AI_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": content}
                ],
                max_tokens=2000,
                temperature=0.0,
            )
            raw = resp.choices[0].message.content.strip()
            logger.info(f"GPT response length: {len(raw)}")
            logger.info(f"GPT first 300 chars: {raw[:300]}")

            json_str = self._extract_json(raw)
            if json_str:
                return json.loads(json_str)
            else:
                logger.error("No JSON found in GPT response")
                return None

        except Exception as e:
            logger.error(f"GPT API error: {e}")
            return None

    def _extract_json(self, text: str) -> Optional[str]:
        text = text.strip()

        # Direct parse
        try:
            json.loads(text)
            return text
        except:
            pass

        # Find ```json ... ```
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end > start:
                candidate = text[start:end].strip()
                try:
                    json.loads(candidate)
                    return candidate
                except:
                    pass

        # Find ``` ... ```
        if "```" in text:
            parts = text.split("```")
            for part in parts:
                part = part.strip()
                if part.startswith("json"):
                    part = part[4:].strip()
                if part.startswith("{"):
                    try:
                        json.loads(part)
                        return part
                    except:
                        pass

        # Find { ... } anywhere
        brace_start = text.find("{")
        if brace_start >= 0:
            depth = 0
            for i in range(brace_start, len(text)):
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[brace_start:i+1]
                        try:
                            json.loads(candidate)
                            return candidate
                        except:
                            pass
                        break

        return None

    # ─── Clean walls ───

    def clean_walls(self, original_path: str, walls: List[dict], preprocessed: dict) -> List[dict]:
        if not self.client or not walls:
            return walls

        logger.info(f"GPT wall cleanup: {len(walls)} lines")

        overlay = self._make_overlay(original_path, walls, preprocessed)
        if not overlay:
            return walls

        system = (
            "You are an architect analyzing a floor plan. "
            "You MUST respond with PURE JSON only. "
            "No python code. No explanation. No markdown. Just raw JSON object.\\n\\n"
            "TASK: I detected lines on a floor plan and numbered them.\\n"
            "Image 1 = original plan.\\n"
            "Image 2 = same plan with RED lines and WHITE numbered circles.\\n\\n"
            "For each numbered line decide:\\n"
            "- WALL = structural boundary of apartment or room divider\\n"
            "- NOT WALL = dimension line, measurement text, furniture, door arc, annotation\\n\\n"
            "Rules:\\n"
            "- Lines with numbers nearby (3.5m, 4200) = dimension lines = NOT walls\\n"
            "- Door arcs = NOT walls\\n"
            "- Short isolated lines = NOT walls\\n"
            "- Apartment boundary and room dividers = WALLS\\n\\n"
            "Response format (pure JSON, nothing else):\\n"
            '{"walls": [1, 3, 5], "not_walls": [2, 4], "reasons": {"2": "dimension line", "4": "door arc"}}'
        )

        user = (
            f"There are {len(walls)} numbered red lines (1 to {len(walls)}). "
            "Which are real walls? Which are not? "
            "Reply ONLY with JSON. No code. No explanation."
        )

        result = self._call(system, user, [original_path, overlay])

        try:
            os.remove(overlay)
        except:
            pass

        if not result:
            logger.warning("GPT cleanup failed, keeping all walls")
            return walls

        wall_ids = set(result.get("walls", []))
        not_wall_ids = set(result.get("not_walls", []))
        reasons = result.get("reasons", {})

        logger.info(f"GPT: {len(wall_ids)} walls, {len(not_wall_ids)} not walls")

        if not not_wall_ids:
            logger.info("GPT found nothing to remove")
            return walls

        cleaned = []
        for i, wall in enumerate(walls):
            num = i + 1
            if num in not_wall_ids:
                r = reasons.get(str(num), "")
                logger.info(f"  REMOVE line {num}: {r}")
            else:
                cleaned.append(wall)

        logger.info(f"Walls: {len(walls)} -> {len(cleaned)}")
        return cleaned

    def _make_overlay(self, original_path, walls, preprocessed):
        try:
            img = cv2.imread(original_path)
            if img is None:
                return None
            pw, ph = preprocessed["processed_size"]
            img = cv2.resize(img, (pw, ph))

            for i, wall in enumerate(walls):
                pt1 = (int(wall["start"][0]), int(wall["start"][1]))
                pt2 = (int(wall["end"][0]), int(wall["end"][1]))
                num = i + 1
                cv2.line(img, pt1, pt2, (0, 0, 255), 5)
                mx = (pt1[0] + pt2[0]) // 2
                my = (pt1[1] + pt2[1]) // 2
                cv2.circle(img, (mx, my), 28, (255, 255, 255), -1)
                cv2.circle(img, (mx, my), 28, (0, 0, 200), 3)
                text = str(num)
                font = cv2.FONT_HERSHEY_SIMPLEX
                fs = 1.0 if num < 10 else 0.8
                (tw, th), _ = cv2.getTextSize(text, font, fs, 3)
                cv2.putText(img, text, (mx - tw//2, my + th//2), font, fs, (0, 0, 200), 3)

            path = tempfile.mktemp(suffix=".png")
            cv2.imwrite(path, img)
            logger.info(f"Overlay: {path}")
            return path
        except Exception as e:
            logger.error(f"Overlay error: {e}")
            return None

    # ─── Analyze rooms ───

    def analyze_rooms(self, image_path: str) -> Optional[dict]:
        if not self.client:
            return None

        logger.info(f"GPT room analysis: {image_path}")

        system = (
            "You are an architect. Analyze this floor plan image. "
            "You MUST respond with PURE JSON only. "
            "No python code. No explanation. No markdown. Just raw JSON.\\n\\n"
            "Identify all rooms, their types, doors, windows.\\n"
            "Room types: living_room, bedroom, kitchen, bathroom, corridor, office, storage, balcony\\n\\n"
            "Response format (pure JSON):\\n"
            '{"rooms": [{"id": "room_1", "type": "kitchen", "label": "Kitchen", '
            '"position": "top-right", "relative_size": "medium", "estimated_area_sqm": 12}], '
            '"doors": [{"id": "door_1", "connects": ["room_1", "room_2"]}], '
            '"windows": [{"id": "win_1", "room_id": "room_1", "wall_side": "top"}], '
            '"labels_found": ["Kitchen"], "total_rooms": 5, "estimated_total_area_sqm": 65}'
        )

        result = self._call(
            system,
            "Analyze this floor plan. List all rooms with types. Reply ONLY with JSON. No code.",
            [image_path],
        )
        if result:
            n = result.get("total_rooms", len(result.get("rooms", [])))
            logger.info(f"GPT found {n} rooms")
        return result


gpt_analyzer = GPTAnalyzer()
"""


def create():
    print("=" * 50)
    print("  FIX GPT v2")
    print("=" * 50)
    for fp, content in files.items():
        full = os.path.join(BASE_DIR, fp)
        parent = os.path.dirname(full)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"  [OK] {full}")
    print(f"\n  DONE!")

if __name__ == "__main__":
    create()