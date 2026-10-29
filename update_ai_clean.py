import os

BASE_DIR = "."
files = {}

files["apps/backend/app/parsing/ai_cleaner.py"] = '''import base64
import json
import logging
import cv2
import numpy as np
import tempfile
import os
from pathlib import Path
from typing import Optional
from openai import OpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)


class AICleaner:
    """AI cleans the floor plan image BEFORE OpenCV processes it.
    
    Identifies regions to erase: text, dimensions, furniture, hatching.
    Returns a cleaned image with only walls remaining.
    """

    def __init__(self):
        self.client = None
        if settings.AI_API_KEY:
            try:
                self.client = OpenAI(
                    api_key=settings.AI_API_KEY,
                    base_url=settings.AI_API_BASE,
                )
                logger.info(f"AI Cleaner ready: {settings.AI_MODEL}")
            except Exception as e:
                logger.error(f"AI Cleaner init failed: {e}")

    def is_available(self) -> bool:
        return self.client is not None

    def clean(self, image_path: str, preprocessed: dict) -> Optional[np.ndarray]:
        """Clean the floor plan: identify and remove non-wall elements.
        
        Returns cleaned binary image (walls only) or None if failed.
        """
        if not self.client:
            return None

        logger.info(f"AI Cleaner: analyzing {image_path}")

        try:
            # Divide image into grid segments to avoid hallucination
            result = self._analyze_plan(image_path)
            
            if not result:
                logger.warning("AI Cleaner returned no result")
                return None

            # Apply cleaning to the binary image
            cleaned = self._apply_cleaning(
                preprocessed["image_binary_raw"].copy(),
                result,
                preprocessed["processed_size"]
            )
            
            return cleaned

        except Exception as e:
            logger.error(f"AI Cleaner error: {e}")
            return None

    def _analyze_plan(self, image_path: str) -> Optional[dict]:
        """Send plan to AI and get list of non-wall regions."""
        
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        
        ext = Path(image_path).suffix.lower().lstrip(".")
        mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg"}.get(ext, "image/png")

        system = """You are an architect analyzing a floor plan image.

Your task: identify what is NOT a wall on this plan.

Walls are: thick structural lines forming room boundaries.

NOT walls (should be removed):
- Dimension/measurement lines (thin lines with numbers like 3.5m, 4200)
- Text labels (room names, dimensions text)
- Furniture symbols (beds, tables, sinks, toilets, etc.)
- Hatching/cross-hatching patterns
- Door arc symbols
- Window symbols (parallel lines)
- Arrows, circles, decorative elements
- Scale bars
- Title blocks

Respond with JSON only:
{
  "elements_to_remove": [
    {
      "type": "dimension_line",
      "description": "horizontal dimension line at top",
      "position": "top area of plan",
      "approximate_region": "top 15% of image"
    },
    {
      "type": "text",
      "description": "room label 'Kitchen'",
      "position": "center-right"
    },
    {
      "type": "furniture",
      "description": "bathroom fixtures",
      "position": "bottom-right corner"
    }
  ],
  "wall_description": "The plan shows a 3-room apartment with thick black walls forming the boundary and room divisions",
  "regions_with_walls_only": ["outer boundary", "vertical divider in center", "horizontal divider on right side"],
  "regions_to_clean": {
    "top": "has dimension lines - clean",
    "bottom": "has dimension lines and text - clean",
    "left": "has some text labels - clean",
    "right": "has furniture symbols - clean",
    "center": "mostly clean walls"
  },
  "estimated_wall_thickness_percent": 1.5,
  "plan_has_furniture": true,
  "plan_has_dimensions": true,
  "plan_has_text_labels": true
}"""

        try:
            response = self.client.chat.completions.create(
                model=settings.AI_MODEL,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": [
                        {
                            "type": "text",
                            "text": "Analyze this floor plan. What elements are NOT walls and should be removed? Respond with JSON only."
                        },
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:{mime};base64,{b64}", "detail": "high"}
                        }
                    ]}
                ],
                max_tokens=2000,
                temperature=0.0,
            )

            raw = response.choices[0].message.content.strip()
            logger.info(f"AI Cleaner response ({len(raw)} chars)")

            return self._extract_json(raw)

        except Exception as e:
            logger.error(f"AI Cleaner API error: {e}")
            return None

    def _apply_cleaning(self, binary: np.ndarray, ai_result: dict, proc_size: tuple) -> np.ndarray:
        """Apply AI analysis to clean the binary image."""
        h, w = binary.shape
        
        has_furniture = ai_result.get("plan_has_furniture", False)
        has_dimensions = ai_result.get("plan_has_dimensions", False)
        has_text = ai_result.get("plan_has_text_labels", False)
        wall_thickness_pct = ai_result.get("estimated_wall_thickness_percent", 1.5)
        
        logger.info(f"  AI says: furniture={has_furniture}, dimensions={has_dimensions}, text={has_text}")
        logger.info(f"  Estimated wall thickness: {wall_thickness_pct}%")
        
        # Calculate wall thickness in pixels
        wall_px = max(3, int(max(w, h) * wall_thickness_pct / 100))
        logger.info(f"  Wall thickness: ~{wall_px}px")
        
        cleaned = binary.copy()
        
        # Step 1: Remove small components (text, small symbols)
        if has_text or has_dimensions:
            min_area = wall_px * wall_px * 3
            cleaned = self._remove_small(cleaned, min_area)
        
        # Step 2: Morphological opening to remove thin lines
        if has_dimensions:
            # Remove lines thinner than walls
            thin_threshold = max(2, wall_px // 2)
            kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (1, thin_threshold))
            kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (thin_threshold, 1))
            opened_h = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel_h)
            opened_v = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel_v)
            cleaned = cv2.bitwise_or(opened_h, opened_v)
        
        # Step 3: Remove furniture (compact blobs)
        if has_furniture:
            cleaned = self._remove_compact(cleaned, max_aspect=2.5, max_area_ratio=0.02)
        
        # Step 4: Keep only elongated shapes
        cleaned = self._keep_elongated(cleaned, min_aspect=2.5, min_length=wall_px * 5)
        
        # Step 5: Close small gaps
        kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kernel_close, iterations=2)
        
        return cleaned

    def _remove_small(self, binary, min_area):
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
        result = np.zeros_like(binary)
        removed = 0
        for i in range(1, num_labels):
            if stats[i, cv2.CC_STAT_AREA] >= min_area:
                result[labels == i] = 255
            else:
                removed += 1
        logger.info(f"  Removed {removed} small components (min_area={min_area})")
        return result

    def _remove_compact(self, binary, max_aspect=2.5, max_area_ratio=0.02):
        """Remove compact shapes (furniture) — not elongated like walls."""
        h, w = binary.shape
        total = h * w
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
        result = np.zeros_like(binary)
        removed = 0
        for i in range(1, num_labels):
            cw = stats[i, cv2.CC_STAT_WIDTH]
            ch = stats[i, cv2.CC_STAT_HEIGHT]
            area = stats[i, cv2.CC_STAT_AREA]
            aspect = max(cw, ch) / (min(cw, ch) + 1)
            area_ratio = area / total
            
            # Compact + medium size = furniture
            if aspect < max_aspect and area_ratio < max_area_ratio and area_ratio > 0.0005:
                removed += 1
                continue
            result[labels == i] = 255
        logger.info(f"  Removed {removed} compact shapes (furniture)")
        return result

    def _keep_elongated(self, binary, min_aspect=2.5, min_length=30):
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
        result = np.zeros_like(binary)
        kept = 0
        for i in range(1, num_labels):
            cw = stats[i, cv2.CC_STAT_WIDTH]
            ch = stats[i, cv2.CC_STAT_HEIGHT]
            area = stats[i, cv2.CC_STAT_AREA]
            aspect = max(cw, ch) / (min(cw, ch) + 1)
            max_dim = max(cw, ch)
            
            if (aspect >= min_aspect and max_dim >= min_length) or area > 3000:
                result[labels == i] = 255
                kept += 1
        logger.info(f"  Kept {kept} elongated shapes (walls)")
        return result

    def _extract_json(self, text):
        if not text:
            return None
        text = text.strip()
        try:
            return json.loads(text)
        except:
            pass
        if "```json" in text:
            s = text.find("```json") + 7
            e = text.find("```", s)
            if e > s:
                try: return json.loads(text[s:e].strip())
                except: pass
        if "```" in text:
            for part in text.split("```"):
                part = part.strip()
                if part.startswith("json"): part = part[4:].strip()
                if part.startswith("{"):
                    try: return json.loads(part)
                    except: pass
        brace = text.find("{")
        if brace >= 0:
            depth = 0
            for i in range(brace, len(text)):
                if text[i] == "{": depth += 1
                elif text[i] == "}":
                    depth -= 1
                    if depth == 0:
                        try: return json.loads(text[brace:i+1])
                        except: pass
                        break
        return None


ai_cleaner = AICleaner()
'''

files["apps/backend/app/parsing/pipeline.py"] = '''import logging
from app.parsing.preprocessor import Preprocessor
from app.parsing.wall_detector import WallDetector
from app.parsing.room_detector import RoomDetector
from app.parsing.scale_estimator import ScaleEstimator
from app.parsing.ai_cleaner import ai_cleaner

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

    def run(self, file_path, progress_callback=None):
        logger.info(f"=== AI CLEAN + OPENCV: {file_path} ===")

        # Step 1: Preprocess
        if progress_callback:
            progress_callback("preprocessing", 10)
        preprocessed = self.preprocessor.process(file_path)

        # Step 2: AI cleans the image (removes text, dimensions, furniture)
        if ai_cleaner.is_available():
            if progress_callback:
                progress_callback("ai_cleaning", 25)
            cleaned = ai_cleaner.clean(file_path, preprocessed)
            if cleaned is not None:
                logger.info("AI cleaning applied — using cleaned image")
                preprocessed["image_binary"] = cleaned
            else:
                logger.info("AI cleaning failed — using raw image")

        # Step 3: OpenCV detects walls on CLEAN image
        if progress_callback:
            progress_callback("detecting_walls", 45)
        walls = self.wall_detector.detect(preprocessed)
        logger.info(f"Walls found: {len(walls)}")

        # Re-number
        for i, w in enumerate(walls):
            w["id"] = f"wall_{i+1}"

        # Step 4: Detect rooms
        if progress_callback:
            progress_callback("detecting_rooms", 60)
        rooms = self.room_detector.detect(preprocessed, walls)

        # Step 5: Detect doors
        if progress_callback:
            progress_callback("detecting_doors", 75)
        doors = self._detect_doors(walls)

        # Step 6: Labels
        labels = []
        for room in rooms:
            poly = room.get("polygon", [])
            if poly:
                cx = sum(p[0] for p in poly) // len(poly)
                cy = sum(p[1] for p in poly) // len(poly)
                labels.append({"text": room["label"], "position": [cx, cy]})

        # Step 7: Scale
        if progress_callback:
            progress_callback("estimating_scale", 85)
        scale = self.scale_estimator.estimate(preprocessed, labels, rooms)

        # Step 8: Areas
        if scale and rooms:
            ppm = scale.get("pixels_per_meter", 100)
            for room in rooms:
                apx = room.get("area_px", 0)
                if apx > 0 and ppm > 0:
                    room["area_sqm"] = round(apx / (ppm * ppm), 1)
                    if room["area_sqm"] < 0.5:
                        room["area_sqm"] = round(apx / 10000, 1)
                room.pop("area_px", None)

        # Step 9: Normalize
        if progress_callback:
            progress_callback("normalizing", 95)
        walls, rooms, doors, windows, labels = self._normalize(
            walls, rooms, doors, [], labels, preprocessed["processed_size"]
        )

        result = {
            "rooms": rooms,
            "walls": walls,
            "doors": doors,
            "windows": [],
            "labels": labels,
            "scale": scale,
            "method": "ai_clean+opencv",
        }

        logger.info(f"=== RESULT: {len(rooms)} rooms, {len(walls)} walls, {len(doors)} doors ===")
        return result

    def _detect_doors(self, walls):
        doors = []
        idx = 0
        h_walls = [w for w in walls if abs(w["end"][1]-w["start"][1]) < abs(w["end"][0]-w["start"][0])]
        v_walls = [w for w in walls if abs(w["end"][1]-w["start"][1]) >= abs(w["end"][0]-w["start"][0])]

        for group in [h_walls, v_walls]:
            is_h = group == h_walls
            for i, w1 in enumerate(group):
                for j, w2 in enumerate(group):
                    if i >= j: continue
                    s1, e1 = w1["start"], w1["end"]
                    s2, e2 = w2["start"], w2["end"]
                    if is_h:
                        if abs((s1[1]+e1[1])/2 - (s2[1]+e2[1])/2) > 25: continue
                        r1 = max(s1[0],e1[0]); l2 = min(s2[0],e2[0])
                        r2 = max(s2[0],e2[0]); l1 = min(s1[0],e1[0])
                        gap = max(l2-r1, l1-r2)
                        if 30 < gap < 200:
                            idx += 1
                            px = (r1+l2)//2 if l2-r1>l1-r2 else (r2+l1)//2
                            py = int((s1[1]+e1[1]+s2[1]+e2[1])/4)
                            doors.append({"id":f"door_{idx}","position":[px,py],"width":int(gap)})
                    else:
                        if abs((s1[0]+e1[0])/2 - (s2[0]+e2[0])/2) > 25: continue
                        b1 = max(s1[1],e1[1]); t2 = min(s2[1],e2[1])
                        b2 = max(s2[1],e2[1]); t1 = min(s1[1],e1[1])
                        gap = max(t2-b1, t1-b2)
                        if 30 < gap < 200:
                            idx += 1
                            px = int((s1[0]+e1[0]+s2[0]+e2[0])/4)
                            py = (b1+t2)//2 if t2-b1>t1-b2 else (b2+t1)//2
                            doors.append({"id":f"door_{idx}","position":[px,py],"width":int(gap)})
        return doors

    def _normalize(self, walls, rooms, doors, windows, labels, processed_size):
        all_x, all_y = [], []
        for w in walls:
            all_x.extend([w["start"][0], w["end"][0]])
            all_y.extend([w["start"][1], w["end"][1]])
        for r in rooms:
            for p in r["polygon"]: all_x.append(p[0]); all_y.append(p[1])
        for d in doors:
            all_x.append(d["position"][0]); all_y.append(d["position"][1])
        if not all_x:
            return walls, rooms, doors, windows, labels
        mnx, mxx = min(all_x), max(all_x)
        mny, mxy = min(all_y), max(all_y)
        sw, sh = max(mxx-mnx,1), max(mxy-mny,1)
        sc = min(TARGET_WIDTH/sw, TARGET_HEIGHT/sh)
        def tx(x,y): return int((x-mnx)*sc+PADDING), int((y-mny)*sc+PADDING)
        for w in walls: w["start"]=list(tx(*w["start"])); w["end"]=list(tx(*w["end"]))
        for r in rooms: r["polygon"]=[list(tx(*p)) for p in r["polygon"]]
        for d in doors: d["position"]=list(tx(*d["position"])); d["width"]=max(int(d.get("width",80)*sc),10)
        for w in windows: w["position"]=list(tx(*w["position"])); w["width"]=max(int(w.get("width",100)*sc),10)
        for l in labels:
            if l["position"]!=[0,0]: l["position"]=list(tx(*l["position"]))
        return walls, rooms, doors, windows, labels


parsing_pipeline = ParsingPipeline()
'''


def create():
    print("=" * 50)
    print("  AI CLEAN + OPENCV")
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