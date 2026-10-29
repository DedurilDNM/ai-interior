import os

BASE_DIR = "."
files = {}

files["apps/backend/app/parsing/ai_cleaner.py"] = '''import base64
import json
import logging
import cv2
import numpy as np
from pathlib import Path
from typing import Optional
from openai import OpenAI
from app.core.config import settings

logger = logging.getLogger(__name__)


class AICleaner:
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

    def is_available(self):
        return self.client is not None

    def clean(self, image_path, preprocessed):
        if not self.client:
            return None

        logger.info(f"AI Cleaner: analyzing {image_path}")

        try:
            result = self._analyze(image_path)
            if not result:
                return None

            cleaned = self._apply(
                preprocessed["image_binary_raw"].copy(),
                result
            )
            return cleaned
        except Exception as e:
            logger.error(f"AI Cleaner error: {e}")
            return None

    def _analyze(self, image_path):
        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()
        ext = Path(image_path).suffix.lower().lstrip(".")
        mime = {"png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg"}.get(ext,"image/png")

        system = """You analyze floor plans. Look at the image and tell me:

1. How thick are the WALLS in pixels (approximately)?
   - Walls are the THICKEST black lines on the plan
   - They form the apartment boundary and room dividers

2. What NON-WALL elements exist?
   - dimension_lines: thin lines with measurements (3.5m, 4200)
   - text: room names, labels
   - furniture: sink, toilet, bathtub, table symbols
   - hatching: diagonal line patterns
   - door_arcs: curved lines showing door swing

3. How thick are dimension lines compared to walls?

Respond JSON only:
{
  "wall_thickness_px": 8,
  "dimension_line_thickness_px": 2,
  "has_dimension_lines": true,
  "has_text": true,
  "has_furniture": true,
  "has_hatching": false,
  "has_door_arcs": true,
  "thickness_ratio": 4,
  "notes": "walls are about 4x thicker than dimension lines"
}"""

        try:
            r = self.client.chat.completions.create(
                model=settings.AI_MODEL,
                messages=[
                    {"role":"system","content":system},
                    {"role":"user","content":[
                        {"type":"text","text":"Analyze this floor plan. How thick are walls vs other lines? What non-wall elements exist? JSON only."},
                        {"type":"image_url","image_url":{"url":f"data:{mime};base64,{b64}","detail":"high"}}
                    ]}
                ],
                max_tokens=1000,
                temperature=0.0,
            )
            raw = r.choices[0].message.content.strip()
            logger.info(f"AI Cleaner response: {raw[:300]}")
            return self._parse_json(raw)
        except Exception as e:
            logger.error(f"AI API error: {e}")
            return None

    def _apply(self, binary, ai_info):
        h, w = binary.shape

        wall_thick = ai_info.get("wall_thickness_px", 8)
        dim_thick = ai_info.get("dimension_line_thickness_px", 2)
        ratio = ai_info.get("thickness_ratio", 3)
        has_dims = ai_info.get("has_dimension_lines", False)
        has_text = ai_info.get("has_text", False)
        has_furniture = ai_info.get("has_furniture", False)

        # Scale thickness to our preprocessed image size (1500px wide)
        scale_factor = 1500 / max(w, 1)
        wall_px = max(3, int(wall_thick * scale_factor))
        dim_px = max(1, int(dim_thick * scale_factor))

        # Minimum thickness to keep: slightly less than wall thickness
        # This is the KEY parameter
        min_keep = max(2, dim_px + 1)

        logger.info(f"  AI info: wall={wall_thick}px, dim={dim_thick}px, ratio={ratio}")
        logger.info(f"  Scaled: wall={wall_px}px, dim={dim_px}px, min_keep={min_keep}px")
        logger.info(f"  Has: dims={has_dims}, text={has_text}, furniture={has_furniture}")

        cleaned = binary.copy()

        # Step 1: Remove very small components (dots, small text)
        if has_text:
            cleaned = self._remove_small(cleaned, min_area=100)

        # Step 2: GENTLE morphological opening
        # Only remove lines MUCH thinner than walls
        if has_dims and ratio >= 2:
            # Opening kernel = dimension line thickness
            # This removes dim lines but keeps walls
            open_size = max(2, min_keep)
            
            # Horizontal opening
            kh = cv2.getStructuringElement(cv2.MORPH_RECT, (1, open_size))
            oh = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kh)
            
            # Vertical opening
            kv = cv2.getStructuringElement(cv2.MORPH_RECT, (open_size, 1))
            ov = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kv)
            
            cleaned = cv2.bitwise_or(oh, ov)
            logger.info(f"  Applied gentle opening (kernel={open_size})")

        # Step 3: Remove compact shapes (furniture) — ONLY if AI says there is furniture
        if has_furniture:
            cleaned = self._remove_compact_gentle(cleaned)

        # Step 4: Close tiny gaps in walls
        kc = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        cleaned = cv2.morphologyEx(cleaned, cv2.MORPH_CLOSE, kc, iterations=1)

        return cleaned

    def _remove_small(self, binary, min_area=100):
        n, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
        result = np.zeros_like(binary)
        removed = 0
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] >= min_area:
                result[labels == i] = 255
            else:
                removed += 1
        logger.info(f"  Removed {removed} tiny components")
        return result

    def _remove_compact_gentle(self, binary):
        """Remove only VERY compact shapes — likely furniture symbols."""
        h, w = binary.shape
        total = h * w
        n, labels, stats, _ = cv2.connectedComponentsWithStats(binary, 8)
        result = np.zeros_like(binary)
        removed = 0
        for i in range(1, n):
            cw = stats[i, cv2.CC_STAT_WIDTH]
            ch = stats[i, cv2.CC_STAT_HEIGHT]
            area = stats[i, cv2.CC_STAT_AREA]
            aspect = max(cw, ch) / (min(cw, ch) + 1)
            area_ratio = area / total
            
            # Only remove if: compact AND medium-sized (not too big, not too small)
            # Very compact (aspect < 2) AND area 0.05-2% of image = furniture
            is_furniture = (aspect < 2.0 and 0.0005 < area_ratio < 0.015)
            
            if is_furniture:
                removed += 1
            else:
                result[labels == i] = 255
        
        logger.info(f"  Removed {removed} furniture-like shapes")
        return result

    def _parse_json(self, text):
        if not text: return None
        text = text.strip()
        try: return json.loads(text)
        except: pass
        if "```json" in text:
            s = text.find("```json")+7; e = text.find("```",s)
            if e>s:
                try: return json.loads(text[s:e].strip())
                except: pass
        if "```" in text:
            for p in text.split("```"):
                p=p.strip()
                if p.startswith("json"): p=p[4:].strip()
                if p.startswith("{"):
                    try: return json.loads(p)
                    except: pass
        b = text.find("{")
        if b>=0:
            d=0
            for i in range(b,len(text)):
                if text[i]=="{": d+=1
                elif text[i]=="}":
                    d-=1
                    if d==0:
                        try: return json.loads(text[b:i+1])
                        except: pass
                        break
        return None


ai_cleaner = AICleaner()
'''


def create():
    print("=" * 50)
    print("  GENTLE AI CLEANING")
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