import os

BASE_DIR = "."
files = {}

files["apps/backend/app/parsing/ai_judge.py"] = '''import base64
import json
import logging
import cv2
import numpy as np
import os
import tempfile
from pathlib import Path
from typing import Optional, List, Dict
from openai import OpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)


class AIJudge:
    """AI Vision as a JUDGE - checks and corrects OpenCV+YOLO results.
    
    Does NOT generate from scratch - only VALIDATES and CORRECTS
    what OpenCV and YOLO already found.
    """

    def __init__(self):
        self.client = None
        if settings.AI_API_KEY:
            try:
                self.client = OpenAI(
                    api_key=settings.AI_API_KEY,
                    base_url=settings.AI_API_BASE,
                )
                logger.info(f"AI Judge ready: {settings.AI_MODEL}")
            except Exception as e:
                logger.error(f"AI Judge init failed: {e}")

    def is_available(self) -> bool:
        return self.client is not None

    def judge_walls(
        self,
        original_path: str,
        walls: List[dict],
        doors: List[dict],
        windows: List[dict],
        preprocessed: dict,
    ) -> Dict:
        """Send original plan + detected elements to AI for review.
        
        AI acts as JUDGE:
        - Reviews each detected wall segment
        - Decides: keep or remove
        - Reviews doors and windows
        - Identifies rooms and their types
        
        Returns corrected results.
        """
        if not self.client:
            return None

        logger.info(f"AI Judge: reviewing {len(walls)} walls, {len(doors)} doors, {len(windows)} windows")

        # Create overlay image with numbered elements
        overlay_path = self._create_overlay(
            original_path, walls, doors, windows, preprocessed
        )
        if not overlay_path:
            return None

        # Build detailed description of what was found
        elements_desc = self._describe_elements(walls, doors, windows)

        try:
            result = self._call_ai(original_path, overlay_path, elements_desc, walls, doors, windows)
            return result
        finally:
            try:
                os.remove(overlay_path)
            except:
                pass

    def _describe_elements(self, walls, doors, windows) -> str:
        """Create text description of each detected element."""
        lines = []
        lines.append(f"DETECTED ELEMENTS ({len(walls)} walls, {len(doors)} doors, {len(windows)} windows):")
        lines.append("")
        
        for i, w in enumerate(walls):
            sx, sy = w["start"]
            ex, ey = w["end"]
            length = int(((ex-sx)**2 + (ey-sy)**2)**0.5)
            is_h = abs(ey-sy) < abs(ex-sx)
            direction = "horizontal" if is_h else "vertical"
            lines.append(f"  Wall W{i+1}: {direction}, length={length}px, from ({sx},{sy}) to ({ex},{ey})")

        for i, d in enumerate(doors):
            px, py = d["position"]
            lines.append(f"  Door D{i+1}: at ({px},{py}), width={d.get('width',0)}px")

        for i, w in enumerate(windows):
            px, py = w["position"]
            lines.append(f"  Window N{i+1}: at ({px},{py}), width={w.get('width',0)}px")

        return "\\n".join(lines)

    def _create_overlay(self, original_path, walls, doors, windows, preprocessed):
        """Create image showing original plan + colored detected elements with labels."""
        try:
            img = cv2.imread(original_path)
            if img is None:
                return None

            pw, ph = preprocessed["processed_size"]
            img = cv2.resize(img, (pw, ph))

            # Draw walls in RED with numbers
            for i, wall in enumerate(walls):
                pt1 = (int(wall["start"][0]), int(wall["start"][1]))
                pt2 = (int(wall["end"][0]), int(wall["end"][1]))
                cv2.line(img, pt1, pt2, (0, 0, 255), 4)
                mx = (pt1[0] + pt2[0]) // 2
                my = (pt1[1] + pt2[1]) // 2
                cv2.circle(img, (mx, my), 20, (255, 255, 255), -1)
                cv2.circle(img, (mx, my), 20, (0, 0, 255), 2)
                label = f"W{i+1}"
                fs = 0.5
                (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, fs, 2)
                cv2.putText(img, label, (mx-tw//2, my+th//2), cv2.FONT_HERSHEY_SIMPLEX, fs, (0,0,200), 2)

            # Draw doors in GREEN with numbers
            for i, door in enumerate(doors):
                px, py = int(door["position"][0]), int(door["position"][1])
                w = int(door.get("width", 30))
                cv2.circle(img, (px, py), 15, (0, 200, 0), -1)
                cv2.circle(img, (px, py), 15, (255, 255, 255), 2)
                label = f"D{i+1}"
                cv2.putText(img, label, (px-10, py+5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,255,255), 2)

            # Draw windows in BLUE with numbers
            for i, win in enumerate(windows):
                px, py = int(win["position"][0]), int(win["position"][1])
                w = int(win.get("width", 30))
                cv2.rectangle(img, (px-w//2, py-8), (px+w//2, py+8), (255, 100, 0), -1)
                label = f"N{i+1}"
                cv2.putText(img, label, (px-10, py+25), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255,100,0), 2)

            path = tempfile.mktemp(suffix=".png")
            cv2.imwrite(path, img)
            logger.info(f"AI Judge overlay saved: {path}")
            return path
        except Exception as e:
            logger.error(f"Overlay error: {e}")
            return None

    def _call_ai(self, original_path, overlay_path, elements_desc, walls, doors, windows) -> Optional[Dict]:
        """Call AI Vision API to judge the detected elements."""
        
        system_prompt = """You are an expert architect reviewing automated floor plan analysis.

You will see TWO images:
1. ORIGINAL floor plan
2. Same plan with DETECTED elements marked:
   - RED lines with "W1","W2"... = detected walls
   - GREEN circles with "D1","D2"... = detected doors  
   - BLUE rectangles with "N1","N2"... = detected windows

Your job is to REVIEW and CORRECT the detection results.

You MUST respond with PURE JSON only. No code, no explanation.

For each wall (W1, W2, etc.), decide:
- "keep" = it IS a real wall
- "remove" = it is NOT a wall (dimension line, text, furniture, etc.)

Also identify:
- Any rooms you can see and their types
- Room positions relative to the plan (left, right, top-left, etc.)

JSON format:
{
  "walls_to_keep": [1, 2, 4, 5],
  "walls_to_remove": [3, 6],
  "remove_reasons": {
    "3": "dimension/measurement line",
    "6": "furniture outline"
  },
  "doors_correct": [1, 2],
  "doors_wrong": [],
  "windows_correct": [1],
  "windows_wrong": [2],
  "rooms": [
    {
      "type": "living_room",
      "label": "Living Room", 
      "position": "left side",
      "relative_size": "large",
      "estimated_area_sqm": 20
    }
  ],
  "total_rooms": 4,
  "estimated_total_area_sqm": 60,
  "confidence": 0.85,
  "notes": "Wall W3 is clearly a dimension line with measurement text"
}

IMPORTANT RULES:
- Real walls form room boundaries - they are thick structural lines
- Dimension lines have numbers near them (3.5m, 4200) - they are NOT walls
- Door arcs (curved lines) near wall gaps = doors
- Double/triple lines on outer walls = windows
- Short isolated lines = probably text or decoration, NOT walls
- If unsure about a wall, KEEP it (better to keep than remove)"""

        # Encode images
        with open(original_path, "rb") as f:
            orig_b64 = base64.b64encode(f.read()).decode()
        with open(overlay_path, "rb") as f:
            overlay_b64 = base64.b64encode(f.read()).decode()

        orig_mime = "image/jpeg" if original_path.lower().endswith((".jpg",".jpeg")) else "image/png"
        
        user_content = [
            {
                "type": "text",
                "text": f"""Review this floor plan analysis.

{elements_desc}

Image 1 = ORIGINAL floor plan
Image 2 = Same plan with detected elements marked (RED=walls, GREEN=doors, BLUE=windows)

For each wall W1-W{len(walls)}, decide: keep or remove?
Also identify all rooms with their types.

Reply with JSON only."""
            },
            {
                "type": "image_url",
                "image_url": {"url": f"data:{orig_mime};base64,{orig_b64}", "detail": "high"}
            },
            {
                "type": "image_url", 
                "image_url": {"url": f"data:image/png;base64,{overlay_b64}", "detail": "high"}
            }
        ]

        try:
            logger.info("Calling AI Judge...")
            response = self.client.chat.completions.create(
                model=settings.AI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                max_tokens=3000,
                temperature=0.0,
            )
            
            raw = response.choices[0].message.content.strip()
            logger.info(f"AI Judge response ({len(raw)} chars)")
            logger.info(f"AI Judge first 300: {raw[:300]}")
            
            result = self._extract_json(raw)
            if result:
                keep = result.get("walls_to_keep", [])
                remove = result.get("walls_to_remove", [])
                rooms = result.get("rooms", [])
                logger.info(f"AI Judge: keep {len(keep)} walls, remove {len(remove)} walls, found {len(rooms)} rooms")
            return result

        except Exception as e:
            logger.error(f"AI Judge error: {e}")
            return None

    def _extract_json(self, text: str) -> Optional[dict]:
        if not text:
            return None
        text = text.strip()
        
        # Direct parse
        try:
            return json.loads(text)
        except:
            pass

        # Find in markdown
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            if end > start:
                try:
                    return json.loads(text[start:end].strip())
                except:
                    pass

        if "```" in text:
            for part in text.split("```"):
                part = part.strip()
                if part.startswith("json"):
                    part = part[4:].strip()
                if part.startswith("{"):
                    try:
                        return json.loads(part)
                    except:
                        pass

        # Find { ... }
        brace = text.find("{")
        if brace >= 0:
            depth = 0
            for i in range(brace, len(text)):
                if text[i] == "{": depth += 1
                elif text[i] == "}":
                    depth -= 1
                    if depth == 0:
                        try:
                            return json.loads(text[brace:i+1])
                        except:
                            pass
                        break
        return None


ai_judge = AIJudge()
'''

files["apps/backend/app/parsing/pipeline.py"] = '''import logging
from typing import Optional, List

from app.parsing.preprocessor import Preprocessor
from app.parsing.wall_detector import WallDetector
from app.parsing.room_detector import RoomDetector
from app.parsing.scale_estimator import ScaleEstimator
from app.parsing.yolo_detector import yolo_detector
from app.parsing.ai_judge import ai_judge

logger = logging.getLogger(__name__)

TARGET_WIDTH = 900
TARGET_HEIGHT = 750
PADDING = 50

ROOM_LABELS = {
    "living_room": "Living Room",
    "bedroom": "Bedroom",
    "kitchen": "Kitchen",
    "bathroom": "Bathroom",
    "corridor": "Corridor",
    "office": "Office",
    "storage": "Storage",
    "balcony": "Balcony",
}


class ParsingPipeline:
    def __init__(self):
        self.preprocessor = Preprocessor()
        self.wall_detector = WallDetector()
        self.room_detector = RoomDetector()
        self.scale_estimator = ScaleEstimator()

    def run(self, file_path: str, progress_callback=None) -> dict:
        logger.info(f"=== COUNCIL OF MODELS: {file_path} ===")

        # Step 1: Preprocess
        if progress_callback:
            progress_callback("preprocessing", 5)
        preprocessed = self.preprocessor.process(file_path)

        # Step 2: OpenCV detects lines
        if progress_callback:
            progress_callback("opencv_detecting", 15)
        opencv_walls = self.wall_detector.detect(preprocessed)
        logger.info(f"OpenCV found: {len(opencv_walls)} walls")

        # Step 3: YOLO detects objects
        yolo_walls = []
        yolo_doors = []
        yolo_windows = []
        if yolo_detector.is_available():
            if progress_callback:
                progress_callback("yolo_detecting", 25)
            yolo_result = yolo_detector.detect(file_path, preprocessed)
            yolo_walls = yolo_result.get("walls", [])
            yolo_doors = yolo_result.get("doors", [])
            yolo_windows = yolo_result.get("windows", [])
            logger.info(f"YOLO found: {len(yolo_walls)} walls, {len(yolo_doors)} doors, {len(yolo_windows)} windows")

        # Step 4: Merge OpenCV + YOLO walls
        if progress_callback:
            progress_callback("merging", 35)
        
        merged_walls = list(yolo_walls) if yolo_walls else []
        for cv_wall in opencv_walls:
            if not self._wall_overlaps(cv_wall, merged_walls):
                merged_walls.append(cv_wall)
        
        # Re-number
        for i, w in enumerate(merged_walls):
            w["id"] = f"wall_{i+1}"
        
        doors = yolo_doors
        windows = yolo_windows
        
        logger.info(f"Merged: {len(merged_walls)} walls, {len(doors)} doors, {len(windows)} windows")

        # Step 5: AI JUDGE reviews everything
        ai_rooms = []
        if ai_judge.is_available():
            if progress_callback:
                progress_callback("ai_judging", 45)
            
            try:
                judgment = ai_judge.judge_walls(
                    file_path, merged_walls, doors, windows, preprocessed
                )
                
                if judgment:
                    # Apply wall corrections
                    walls_to_remove = set(judgment.get("walls_to_remove", []))
                    if walls_to_remove:
                        reasons = judgment.get("remove_reasons", {})
                        before = len(merged_walls)
                        merged_walls = [
                            w for i, w in enumerate(merged_walls)
                            if (i + 1) not in walls_to_remove
                        ]
                        for idx in walls_to_remove:
                            reason = reasons.get(str(idx), "unknown")
                            logger.info(f"  AI removed W{idx}: {reason}")
                        logger.info(f"  Walls: {before} -> {len(merged_walls)}")
                    
                    # Apply door corrections
                    doors_wrong = set(judgment.get("doors_wrong", []))
                    if doors_wrong:
                        doors = [d for i, d in enumerate(doors) if (i+1) not in doors_wrong]
                    
                    # Apply window corrections
                    windows_wrong = set(judgment.get("windows_wrong", []))
                    if windows_wrong:
                        windows = [w for i, w in enumerate(windows) if (i+1) not in windows_wrong]
                    
                    # Get AI room analysis
                    ai_rooms = judgment.get("rooms", [])
                    logger.info(f"  AI found {len(ai_rooms)} rooms")
                    
            except Exception as e:
                logger.warning(f"AI Judge failed: {e}, continuing without")

        # Re-number walls after AI filtering
        for i, w in enumerate(merged_walls):
            w["id"] = f"wall_{i+1}"
        
        walls = merged_walls

        # Step 6: Build rooms
        if progress_callback:
            progress_callback("building_rooms", 65)
        
        if ai_rooms:
            # Use AI room analysis + wall geometry
            rooms = self._build_rooms_from_ai(ai_rooms, walls, preprocessed)
        else:
            # Fallback: detect rooms from walls
            rooms = self.room_detector.detect(preprocessed, walls)

        # Step 7: Labels
        if progress_callback:
            progress_callback("generating_labels", 80)
        labels = []
        for room in rooms:
            poly = room.get("polygon", [])
            if poly:
                cx = sum(p[0] for p in poly) // len(poly)
                cy = sum(p[1] for p in poly) // len(poly)
                labels.append({"text": room["label"], "position": [cx, cy]})

        # Step 8: Scale
        if progress_callback:
            progress_callback("estimating_scale", 88)
        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)

        # Step 9: Areas
        if scale and rooms:
            ppm = scale.get("pixels_per_meter", 100)
            for room in rooms:
                apx = room.get("area_px", 0)
                if apx > 0 and ppm > 0:
                    room["area_sqm"] = round(apx / (ppm * ppm), 1)
                    if room["area_sqm"] < 0.5:
                        room["area_sqm"] = round(apx / 10000, 1)
                room.pop("area_px", None)

        # Step 10: Normalize
        if progress_callback:
            progress_callback("normalizing", 95)
        walls, rooms, doors, windows, labels = self._normalize(
            walls, rooms, doors, windows, labels, preprocessed["processed_size"]
        )

        result = {
            "rooms": rooms,
            "walls": walls,
            "doors": doors,
            "windows": windows,
            "labels": labels,
            "scale": scale,
            "method": "council",
        }

        logger.info(f"=== COUNCIL RESULT: {len(rooms)} rooms, {len(walls)} walls, "
                    f"{len(doors)} doors, {len(windows)} windows ===")
        return result

    def _build_rooms_from_ai(self, ai_rooms, walls, preprocessed):
        proc_w, proc_h = preprocessed["processed_size"]
        
        if not walls:
            return []
        
        # Get wall bounding box
        ax = [w["start"][0] for w in walls] + [w["end"][0] for w in walls]
        ay = [w["start"][1] for w in walls] + [w["end"][1] for w in walls]
        min_x, max_x = min(ax), max(ax)
        min_y, max_y = min(ay), max(ay)
        tw = max_x - min_x
        th = max_y - min_y
        
        n = len(ai_rooms)
        
        # Grid positions
        pos_map = {
            "left": (0,0.5,0,1), "right": (0.5,1,0,1),
            "top": (0,1,0,0.5), "bottom": (0,1,0.5,1),
            "top-left": (0,0.5,0,0.5), "top-right": (0.5,1,0,0.5),
            "bottom-left": (0,0.5,0.5,1), "bottom-right": (0.5,1,0.5,1),
            "center": (0.2,0.8,0.2,0.8),
        }
        
        if n <= 2:
            grid = [(0,0.5,0,1),(0.5,1,0,1)]
        elif n <= 4:
            grid = [(0,0.5,0,0.5),(0.5,1,0,0.5),(0,0.5,0.5,1),(0.5,1,0.5,1)]
        elif n <= 6:
            grid = [(0,0.33,0,0.5),(0.33,0.66,0,0.5),(0.66,1,0,0.5),
                    (0,0.33,0.5,1),(0.33,0.66,0.5,1),(0.66,1,0.5,1)]
        else:
            grid = [(i/4,(i+1)/4,j/2,(j+1)/2) for j in range(2) for i in range(4)]
        
        rooms = []
        used = set()
        
        for i, ar in enumerate(ai_rooms):
            pos_desc = ar.get("position", "").lower()
            bounds = None
            for key, val in pos_map.items():
                if key in pos_desc:
                    bounds = val
                    break
            if not bounds:
                idx = i % len(grid)
                while idx in used and idx < len(grid)-1:
                    idx += 1
                bounds = grid[idx]
                used.add(idx)
            
            x1f, x2f, y1f, y2f = bounds
            pad = 5
            rx1 = int(min_x + tw * x1f) + pad
            rx2 = int(min_x + tw * x2f) - pad
            ry1 = int(min_y + th * y1f) + pad
            ry2 = int(min_y + th * y2f) - pad
            
            room_type = ar.get("type", "bedroom")
            rooms.append({
                "id": f"room_{i+1}",
                "type": room_type,
                "label": ROOM_LABELS.get(room_type, ar.get("label", room_type)),
                "polygon": [[rx1,ry1],[rx2,ry1],[rx2,ry2],[rx1,ry2]],
                "area_sqm": ar.get("estimated_area_sqm", 15),
                "area_px": float((rx2-rx1)*(ry2-ry1)),
            })
        
        return rooms

    def _wall_overlaps(self, wall, wall_list, threshold=30):
        ws = wall["start"]
        we = wall["end"]
        wm = [(ws[0]+we[0])/2, (ws[1]+we[1])/2]
        for w in wall_list:
            s = w["start"]
            e = w["end"]
            m = [(s[0]+e[0])/2, (s[1]+e[1])/2]
            dist = ((wm[0]-m[0])**2 + (wm[1]-m[1])**2) ** 0.5
            if dist < threshold:
                return True
        return False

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

files["apps/backend/app/core/config.py"] = """import os
from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    PROJECT_NAME: str = "AI Interior Planner"
    VERSION: str = "0.3.0"
    DEBUG: bool = False

    HOST: str = "0.0.0.0"
    PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: List[str] = ["http://localhost:3000", "http://localhost:5173"]

    DATABASE_URL: str = "sqlite:///./storage/database.db"

    STORAGE_PATH: str = str(Path(__file__).resolve().parent.parent.parent / "storage")
    MAX_UPLOAD_SIZE_MB: int = 50

    # AI Vision API
    AI_PROVIDER: str = "openai"
    AI_API_KEY: Optional[str] = None
    AI_API_BASE: str = "https://neuroapi.host/v1"
    AI_MODEL: str = "gpt-4o"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
os.makedirs(settings.STORAGE_PATH, exist_ok=True)
"""


def create():
    print("=" * 50)
    print("  COUNCIL OF MODELS: OpenCV + YOLO + AI Judge")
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