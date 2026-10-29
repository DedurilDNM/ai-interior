import base64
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

        return "\n".join(lines)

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
