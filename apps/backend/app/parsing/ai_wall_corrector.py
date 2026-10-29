"""
AI Wall Corrector — uses GPT-4o Vision to correct YOLO wall detection.

Flow:
  1. Render YOLO walls overlay on original image
  2. Send both to GPT-4o Vision
  3. GPT returns corrections in JSON
  4. Apply corrections to wall list
"""

import cv2
import numpy as np
import base64
import json
import logging
import requests
import tempfile
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)


class AIWallCorrector:

    def __init__(self):
        self.api_key = None
        self.api_base = None
        self.model = None
        self._load_config()

    def _load_config(self):
        """Load API config from environment."""
        try:
            from app.core.config import settings
            self.api_key = getattr(settings, "AI_API_KEY", None)
            self.api_base = getattr(settings, "AI_API_BASE", "https://neuroapi.host/v1")
            self.model = getattr(settings, "AI_MODEL", "gpt-4o-mini")
            if self.api_key:
                logger.info(f"AI Wall Corrector: {self.model} @ {self.api_base}")
        except Exception as e:
            logger.warning(f"AI config load failed: {e}")

    def is_available(self) -> bool:
        return bool(self.api_key)

    def correct(self, image_path: str, walls: list, doors: list, windows: list) -> dict:
        """
        Main method: send image + current detection to GPT-4o,
        get corrections back.
        """
        if not self.is_available():
            logger.warning("AI Wall Corrector: API not configured")
            return {"walls": walls, "doors": doors, "windows": windows}

        logger.info(f"AI Wall Corrector: analyzing {len(walls)} walls...")

        try:
            # 1. Render overlay image
            overlay_path = self._render_overlay(image_path, walls, doors, windows)
            if overlay_path is None:
                return {"walls": walls, "doors": doors, "windows": windows}

            # 2. Encode both images to base64
            original_b64 = self._encode_image(image_path)
            overlay_b64 = self._encode_image(overlay_path)

            if not original_b64 or not overlay_b64:
                return {"walls": walls, "doors": doors, "windows": windows}

            # 3. Ask GPT-4o
            corrections = self._ask_gpt(original_b64, overlay_b64, walls)

            # 4. Apply corrections
            result = self._apply_corrections(walls, doors, windows, corrections)

            logger.info(
                f"AI Corrector result: "
                f"{len(result['walls'])} walls "
                f"(+{corrections.get('added', 0)} added, "
                f"-{corrections.get('removed', 0)} removed)"
            )

            return result

        except Exception as e:
            logger.error(f"AI Wall Corrector error: {e}")
            return {"walls": walls, "doors": doors, "windows": windows}

    def _render_overlay(self, image_path: str, walls: list, doors: list, windows: list) -> Optional[str]:
        """Render detected walls/doors/windows on top of original image."""
        img = cv2.imread(image_path)
        if img is None:
            return None

        h, w = img.shape[:2]

        # Get plan bounds for scaling back to image coordinates
        all_x = []
        all_y = []
        for wall in walls:
            all_x.extend([wall["start"][0], wall["end"][0]])
            all_y.extend([wall["start"][1], wall["end"][1]])

        if not all_x:
            return None

        # The walls are in normalized SVG space (0-1000 range after pipeline)
        # We need to scale them to image pixel space
        plan_w = max(all_x) - min(all_x)
        plan_h = max(all_y) - min(all_y)
        plan_min_x = min(all_x)
        plan_min_y = min(all_y)

        if plan_w < 1 or plan_h < 1:
            return None

        scale_x = w / (plan_w + 100)
        scale_y = h / (plan_h + 100)
        scale = min(scale_x, scale_y) * 0.9
        offset_x = (w - plan_w * scale) / 2
        offset_y = (h - plan_h * scale) / 2

        def to_px(x, y):
            px = int((x - plan_min_x) * scale + offset_x)
            py = int((y - plan_min_y) * scale + offset_y)
            return px, py

        overlay = img.copy()

        # Draw walls
        for i, wall in enumerate(walls):
            x1, y1 = to_px(wall["start"][0], wall["start"][1])
            x2, y2 = to_px(wall["end"][0], wall["end"][1])
            cv2.line(overlay, (x1, y1), (x2, y2), (0, 0, 255), 4)

            # Wall number
            mx, my = (x1 + x2) // 2, (y1 + y2) // 2
            cv2.putText(
                overlay, str(i + 1),
                (mx - 5, my - 5),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 200), 1
            )

        # Draw doors
        for door in doors:
            px, py = to_px(door["position"][0], door["position"][1])
            cv2.circle(overlay, (px, py), 8, (0, 255, 0), -1)
            cv2.putText(overlay, "D", (px - 5, py - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 180, 0), 1)

        # Draw windows
        for win in windows:
            px, py = to_px(win["position"][0], win["position"][1])
            cv2.rectangle(overlay, (px - 15, py - 4), (px + 15, py + 4), (255, 0, 0), 2)
            cv2.putText(overlay, "W", (px - 5, py - 8),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 0, 0), 1)

        # Semi-transparent blend
        result = cv2.addWeighted(img, 0.5, overlay, 0.5, 0)

        # Save to temp file
        temp = tempfile.NamedTemporaryFile(suffix=".jpg", delete=False)
        cv2.imwrite(temp.name, result)
        return temp.name

    def _encode_image(self, image_path: str) -> Optional[str]:
        """Encode image to base64."""
        try:
            with open(image_path, "rb") as f:
                return base64.b64encode(f.read()).decode("utf-8")
        except Exception as e:
            logger.error(f"Image encode error: {e}")
            return None

    def _ask_gpt(self, original_b64: str, overlay_b64: str, walls: list) -> dict:
        """Send images to GPT-4o and get wall corrections."""

        wall_list = "\n".join([
            f"  Wall {i+1}: from ({w['start'][0]},{w['start'][1]}) to ({w['end'][0]},{w['end'][1]})"
            for i, w in enumerate(walls)
        ])

        prompt = f"""You are an architectural floor plan analyzer.

I will show you TWO images:
1. ORIGINAL floor plan image
2. OVERLAY image - same plan with detected walls drawn in RED (numbered 1-{len(walls)}), doors in GREEN circles, windows in BLUE rectangles

Current detected walls ({len(walls)} total):
{wall_list}

Your task: Compare the original plan with the overlay and find errors.

Respond ONLY with valid JSON in this exact format:
{{
  "walls_to_remove": [1, 3, 5],
  "walls_to_add": [
    {{"start": [x1, y1], "end": [x2, y2]}},
    {{"start": [x1, y1], "end": [x2, y2]}}
  ],
  "analysis": "brief description of what was wrong"
}}

Rules:
- walls_to_remove: list of wall NUMBERS (1-based) that are WRONG (not real walls)
- walls_to_add: list of walls that are MISSING from the detection
- Use the same coordinate system as the detected walls
- If everything looks correct, return empty lists
- Maximum 5 walls to add, maximum 10 walls to remove
- Only add walls you are VERY SURE about
- Return ONLY the JSON, no other text"""

        payload = {
            "model": self.model,
            "max_tokens": 1000,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": prompt
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{original_b64}",
                                "detail": "high"
                            }
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{overlay_b64}",
                                "detail": "high"
                            }
                        }
                    ]
                }
            ]
        }

        response = requests.post(
            f"{self.api_base}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            },
            json=payload,
            timeout=60
        )

        if response.status_code != 200:
            logger.error(f"GPT API error: {response.status_code} {response.text[:200]}")
            return {}

        content = response.json()["choices"][0]["message"]["content"].strip()
        logger.info(f"GPT response: {content[:300]}")

        # Extract JSON from response
        try:
            # Try direct parse
            return json.loads(content)
        except json.JSONDecodeError:
            # Try to find JSON in response
            start = content.find("{")
            end = content.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(content[start:end])
                except json.JSONDecodeError:
                    pass

        logger.error(f"Could not parse GPT JSON response: {content[:200]}")
        return {}

    def _apply_corrections(self, walls: list, doors: list, windows: list, corrections: dict) -> dict:
        """Apply GPT corrections to wall list."""
        if not corrections:
            return {"walls": walls, "doors": doors, "windows": windows}

        result_walls = list(walls)

        # Remove wrong walls (1-based indices, remove in reverse order)
        to_remove = corrections.get("walls_to_remove", [])
        if to_remove:
            # Convert to 0-based, validate range
            indices_to_remove = set()
            for idx in to_remove:
                zero_idx = idx - 1
                if 0 <= zero_idx < len(result_walls):
                    indices_to_remove.add(zero_idx)

            logger.info(f"  Removing {len(indices_to_remove)} walls: {sorted(indices_to_remove)}")
            result_walls = [w for i, w in enumerate(result_walls) if i not in indices_to_remove]

        # Add missing walls
        to_add = corrections.get("walls_to_add", [])
        added = 0
        for wall_data in to_add[:5]:  # Max 5 additions
            if "start" in wall_data and "end" in wall_data:
                new_wall = {
                    "id": f"wall_ai_{len(result_walls) + 1}",
                    "start": [int(wall_data["start"][0]), int(wall_data["start"][1])],
                    "end": [int(wall_data["end"][0]), int(wall_data["end"][1])],
                    "thickness": 5,
                    "confidence": 0.9,
                    "length": int(np.sqrt(
                        (wall_data["end"][0] - wall_data["start"][0]) ** 2 +
                        (wall_data["end"][1] - wall_data["start"][1]) ** 2
                    )),
                }
                result_walls.append(new_wall)
                added += 1
                logger.info(f"  Added wall: {new_wall['start']} → {new_wall['end']}")

        # Re-number walls
        for i, w in enumerate(result_walls):
            w["id"] = f"wall_{i + 1}"

        corrections["added"] = added
        corrections["removed"] = len(to_remove)

        analysis = corrections.get("analysis", "")
        if analysis:
            logger.info(f"  GPT analysis: {analysis}")

        return {
            "walls": result_walls,
            "doors": doors,
            "windows": windows,
        }


# Singleton
ai_wall_corrector = AIWallCorrector()