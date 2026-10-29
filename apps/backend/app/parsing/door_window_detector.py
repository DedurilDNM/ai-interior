import cv2
import numpy as np
import logging
from typing import List, Tuple

logger = logging.getLogger(__name__)


class DoorWindowDetector:
    def __init__(self):
        self.door_min_gap = 40
        self.door_max_gap = 200

    def detect(self, preprocessed: dict, walls: List[dict]) -> Tuple[List[dict], List[dict]]:
        logger.info("Detecting doors and windows...")

        if not walls:
            return [], []

        doors = self._detect_doors(walls)
        windows = self._detect_windows(preprocessed, walls)

        logger.info(f"Doors: {len(doors)}, Windows: {len(windows)}")
        return doors, windows

    def _detect_doors(self, walls: List[dict]) -> List[dict]:
        """Detect doors as gaps between collinear wall segments."""
        doors = []
        door_idx = 0

        # Group walls by orientation and position
        h_walls = []  # horizontal
        v_walls = []  # vertical

        for wall in walls:
            sx, sy = wall["start"]
            ex, ey = wall["end"]
            dx = abs(ex - sx)
            dy = abs(ey - sy)
            if dx > dy:
                h_walls.append(wall)
            else:
                v_walls.append(wall)

        # Find gaps in horizontal walls (same Y, gap in X)
        doors += self._find_gaps_in_group(h_walls, horizontal=True)

        # Find gaps in vertical walls (same X, gap in Y)
        doors += self._find_gaps_in_group(v_walls, horizontal=False)

        # Re-number
        for i, d in enumerate(doors):
            d["id"] = f"door_{i+1}"

        return doors

    def _find_gaps_in_group(self, walls: List[dict], horizontal: bool) -> List[dict]:
        """Find gaps between wall segments that are on the same line."""
        if not walls:
            return []

        doors = []
        tolerance = 25  # pixels

        for i, w1 in enumerate(walls):
            for j, w2 in enumerate(walls):
                if i >= j:
                    continue

                s1, e1 = w1["start"], w1["end"]
                s2, e2 = w2["start"], w2["end"]

                if horizontal:
                    # Check same Y level
                    avg_y1 = (s1[1] + e1[1]) / 2
                    avg_y2 = (s2[1] + e2[1]) / 2
                    if abs(avg_y1 - avg_y2) > tolerance:
                        continue

                    # Find gap in X
                    right1 = max(s1[0], e1[0])
                    left1 = min(s1[0], e1[0])
                    right2 = max(s2[0], e2[0])
                    left2 = min(s2[0], e2[0])

                    # Gap between end of w1 and start of w2
                    gap1 = left2 - right1
                    gap2 = left1 - right2

                    gap = max(gap1, gap2)
                    if self.door_min_gap <= gap <= self.door_max_gap:
                        if gap1 > gap2:
                            gap_x = (right1 + left2) / 2
                        else:
                            gap_x = (right2 + left1) / 2
                        gap_y = (avg_y1 + avg_y2) / 2
                        doors.append({
                            "id": "door",
                            "position": [int(gap_x), int(gap_y)],
                            "width": int(gap),
                        })
                else:
                    # Check same X level
                    avg_x1 = (s1[0] + e1[0]) / 2
                    avg_x2 = (s2[0] + e2[0]) / 2
                    if abs(avg_x1 - avg_x2) > tolerance:
                        continue

                    # Find gap in Y
                    bot1 = max(s1[1], e1[1])
                    top1 = min(s1[1], e1[1])
                    bot2 = max(s2[1], e2[1])
                    top2 = min(s2[1], e2[1])

                    gap1 = top2 - bot1
                    gap2 = top1 - bot2

                    gap = max(gap1, gap2)
                    if self.door_min_gap <= gap <= self.door_max_gap:
                        if gap1 > gap2:
                            gap_y = (bot1 + top2) / 2
                        else:
                            gap_y = (bot2 + top1) / 2
                        gap_x = (avg_x1 + avg_x2) / 2
                        doors.append({
                            "id": "door",
                            "position": [int(gap_x), int(gap_y)],
                            "width": int(gap),
                        })

        return doors

    def _detect_windows(self, preprocessed: dict, walls: List[dict]) -> List[dict]:
        """Detect windows by looking for parallel lines on walls in the original image."""
        logger.info("Looking for window markers...")

        binary_raw = preprocessed.get("image_binary_raw")
        if binary_raw is None:
            return []

        # Find all walls on the outer boundary
        all_x = []
        all_y = []
        for w in walls:
            all_x.extend([w["start"][0], w["end"][0]])
            all_y.extend([w["start"][1], w["end"][1]])

        if not all_x:
            return []

        min_x, max_x = min(all_x), max(all_x)
        min_y, max_y = min(all_y), max(all_y)
        border_tol = 30

        windows = []
        win_idx = 0

        for w in walls:
            sx, sy = w["start"]
            ex, ey = w["end"]
            wall_len = np.sqrt((ex-sx)**2 + (ey-sy)**2)

            # Only check outer walls
            is_outer = (
                abs(sy - min_y) < border_tol and abs(ey - min_y) < border_tol or
                abs(sy - max_y) < border_tol and abs(ey - max_y) < border_tol or
                abs(sx - min_x) < border_tol and abs(ex - min_x) < border_tol or
                abs(sx - max_x) < border_tol and abs(ex - max_x) < border_tol
            )

            if not is_outer:
                continue

            # Check for parallel line marks near this wall
            # (windows are typically drawn as double/triple lines)
            mid_x = (sx + ex) // 2
            mid_y = (sy + ey) // 2

            # Sample a region around the wall midpoint
            is_horizontal = abs(ey - sy) < abs(ex - sx)

            if is_horizontal:
                # Check pixels above and below the wall
                region_y1 = max(0, mid_y - 15)
                region_y2 = min(binary_raw.shape[0], mid_y + 15)
                region_x1 = max(0, mid_x - int(wall_len * 0.3))
                region_x2 = min(binary_raw.shape[1], mid_x + int(wall_len * 0.3))
            else:
                region_y1 = max(0, mid_y - int(wall_len * 0.3))
                region_y2 = min(binary_raw.shape[0], mid_y + int(wall_len * 0.3))
                region_x1 = max(0, mid_x - 15)
                region_x2 = min(binary_raw.shape[1], mid_x + 15)

            if region_y2 <= region_y1 or region_x2 <= region_x1:
                continue

            region = binary_raw[region_y1:region_y2, region_x1:region_x2]
            white_ratio = np.sum(region > 0) / max(region.size, 1)

            # Windows have distinctive parallel lines — higher white pixel density
            # but not as much as a solid wall
            # Only detect if we see clear window markers (parallel lines pattern)
            # This is intentionally strict to avoid false positives
            if 0.15 < white_ratio < 0.45:
                # Check for parallel line pattern using edge detection
                edges = cv2.Canny(region, 50, 150)
                edge_ratio = np.sum(edges > 0) / max(edges.size, 1)

                if edge_ratio > 0.08:  # has clear edge pattern
                    win_idx += 1
                    windows.append({
                        "id": f"win_{win_idx}",
                        "position": [mid_x, mid_y],
                        "width": int(wall_len * 0.4),
                    })

        logger.info(f"Windows detected: {len(windows)}")
        return windows
