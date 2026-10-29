import os

BASE_DIR = "."
files = {}

files["apps/backend/app/parsing/wall_detector.py"] = """import cv2
import numpy as np
import logging
from typing import List, Tuple

logger = logging.getLogger(__name__)


class WallDetector:
    \"\"\"
    Smart wall detection with filtering:
    1. Detect all lines (Hough)
    2. Filter: keep only H/V lines
    3. Merge close parallel lines
    4. Remove dimension lines (thin, with text nearby, parallel to walls)
    5. Remove short isolated lines (text fragments)
    6. Keep only lines that connect to other lines (wall network)
    \"\"\"

    def __init__(self):
        self.min_line_length = 50
        self.max_line_gap = 15
        self.merge_distance = 20
        self.min_wall_length = 40

    def detect(self, preprocessed: dict) -> List[dict]:
        logger.info("=== SMART WALL DETECTION ===")

        binary = preprocessed["image_binary"]
        gray = preprocessed["image_gray"]
        proc_w, proc_h = preprocessed["processed_size"]

        # Step 1: Edge detection
        edges = cv2.Canny(binary, 50, 150, apertureSize=3)

        # Step 2: Hough Lines
        lines = cv2.HoughLinesP(
            edges, rho=1, theta=np.pi/180,
            threshold=40,
            minLineLength=self.min_line_length,
            maxLineGap=self.max_line_gap,
        )

        if lines is None:
            logger.warning("No lines detected")
            return []

        segments = []
        for line in lines:
            x1, y1, x2, y2 = line[0]
            segments.append(((x1, y1), (x2, y2)))

        logger.info(f"Step 1 - Raw lines: {len(segments)}")

        # Step 3: Keep only horizontal and vertical
        filtered = self._filter_hv(segments)
        logger.info(f"Step 2 - H/V filter: {len(filtered)}")

        # Step 4: Merge close parallel lines
        merged = self._merge_lines(filtered)
        logger.info(f"Step 3 - After merge: {len(merged)}")

        # Step 5: Measure line thickness in original image
        with_thickness = self._measure_thickness(merged, gray)

        # Step 6: Remove thin lines (likely dimension lines)
        thick_only = self._filter_thin_lines(with_thickness, gray)
        logger.info(f"Step 4 - After thin filter: {len(thick_only)}")

        # Step 7: Remove lines with text nearby (dimension annotations)
        no_dimensions = self._filter_dimension_lines(thick_only, binary, gray)
        logger.info(f"Step 5 - After dimension filter: {len(no_dimensions)}")

        # Step 8: Remove isolated short lines
        connected = self._filter_isolated(no_dimensions)
        logger.info(f"Step 6 - After isolation filter: {len(connected)}")

        # Step 9: Remove parallel duplicate lines (keep thicker one)
        final = self._remove_parallel_duplicates(connected)
        logger.info(f"Step 7 - Final walls: {len(final)}")

        # Convert to wall dicts
        walls = []
        for i, (seg, thickness) in enumerate(final):
            (x1, y1), (x2, y2) = seg
            length = np.sqrt((x2-x1)**2 + (y2-y1)**2)
            if length < self.min_wall_length:
                continue
            walls.append({
                "id": f"wall_{i+1}",
                "start": [int(x1), int(y1)],
                "end": [int(x2), int(y2)],
                "thickness": int(thickness),
            })

        logger.info(f"=== WALLS DETECTED: {len(walls)} ===")
        return walls

    def _filter_hv(self, segments, tolerance=12):
        result = []
        for (x1, y1), (x2, y2) in segments:
            angle = abs(np.degrees(np.arctan2(y2-y1, x2-x1)))
            is_h = angle < tolerance or angle > (180 - tolerance)
            is_v = abs(angle - 90) < tolerance
            if is_h or is_v:
                if is_h and x1 > x2:
                    x1, y1, x2, y2 = x2, y2, x1, y1
                elif is_v and y1 > y2:
                    x1, y1, x2, y2 = x2, y2, x1, y1
                result.append(((x1, y1), (x2, y2)))
        return result

    def _merge_lines(self, segments):
        if not segments:
            return []
        merged = list(segments)
        changed = True
        iters = 0
        while changed and iters < 15:
            changed = False
            iters += 1
            new = []
            used = set()
            for i in range(len(merged)):
                if i in used:
                    continue
                best = None
                for j in range(i+1, len(merged)):
                    if j in used:
                        continue
                    if self._can_merge(merged[i], merged[j]):
                        best = j
                        break
                if best is not None:
                    new.append(self._do_merge(merged[i], merged[best]))
                    used.add(i)
                    used.add(best)
                    changed = True
                else:
                    new.append(merged[i])
                    used.add(i)
            merged = new
        return merged

    def _can_merge(self, l1, l2):
        (x1,y1),(x2,y2) = l1
        (x3,y3),(x4,y4) = l2
        h1 = abs(y2-y1) < abs(x2-x1)
        h2 = abs(y4-y3) < abs(x4-x3)
        if h1 != h2:
            return False
        d = self.merge_distance
        if h1:
            if abs((y1+y2)/2 - (y3+y4)/2) > d:
                return False
            if max(min(x1,x2), min(x3,x4)) > min(max(x1,x2), max(x3,x4)) + d:
                return False
            return True
        else:
            if abs((x1+x2)/2 - (x3+x4)/2) > d:
                return False
            if max(min(y1,y2), min(y3,y4)) > min(max(y1,y2), max(y3,y4)) + d:
                return False
            return True

    def _do_merge(self, l1, l2):
        (x1,y1),(x2,y2) = l1
        (x3,y3),(x4,y4) = l2
        h = abs(y2-y1) < abs(x2-x1)
        if h:
            avg_y = int(np.mean([y1,y2,y3,y4]))
            return ((min(x1,x2,x3,x4), avg_y), (max(x1,x2,x3,x4), avg_y))
        else:
            avg_x = int(np.mean([x1,x2,x3,x4]))
            return ((avg_x, min(y1,y2,y3,y4)), (avg_x, max(y1,y2,y3,y4)))

    def _measure_thickness(self, segments, gray):
        \"\"\"Measure the thickness of each line in the original image.\"\"\"
        result = []
        for (x1, y1), (x2, y2) in segments:
            mx = (x1 + x2) // 2
            my = (y1 + y2) // 2
            is_h = abs(y2 - y1) < abs(x2 - x1)

            # Sample perpendicular to line
            thickness = 1
            h, w = gray.shape[:2]

            if is_h:
                # Horizontal line — measure vertical thickness
                for t in range(1, 30):
                    y_up = my - t
                    y_down = my + t
                    if y_up < 0 or y_down >= h:
                        break
                    if gray[y_up, mx] > 200 and gray[y_down, mx] > 200:
                        thickness = t * 2
                        break
            else:
                # Vertical line — measure horizontal thickness
                for t in range(1, 30):
                    x_left = mx - t
                    x_right = mx + t
                    if x_left < 0 or x_right >= w:
                        break
                    if gray[my, x_left] > 200 and gray[my, x_right] > 200:
                        thickness = t * 2
                        break

            result.append(((x1, y1), (x2, y2), thickness))

        return result

    def _filter_thin_lines(self, lines_with_thickness, gray):
        \"\"\"Remove lines that are thinner than average (likely dimension lines).\"\"\"
        if not lines_with_thickness:
            return []

        thicknesses = [t for _, _, t in lines_with_thickness if t > 0]
        if not thicknesses:
            return [(((x1,y1),(x2,y2)), t) for (x1,y1),(x2,y2),t in lines_with_thickness]

        avg_t = np.mean(thicknesses)
        median_t = np.median(thicknesses)
        threshold = max(median_t * 0.5, 2)

        logger.info(f"  Thickness stats: avg={avg_t:.1f}, median={median_t:.1f}, threshold={threshold:.1f}")

        result = []
        for (x1, y1), (x2, y2), t in lines_with_thickness:
            length = np.sqrt((x2-x1)**2 + (y2-y1)**2)

            # Very long lines are likely walls regardless of thickness
            if length > 200:
                result.append((((x1,y1),(x2,y2)), max(t, int(median_t))))
                continue

            # Thin + short = likely dimension line
            if t < threshold and length < 150:
                logger.info(f"  Removing thin line: thickness={t}, length={length:.0f}")
                continue

            result.append((((x1,y1),(x2,y2)), t))

        return result

    def _filter_dimension_lines(self, lines, binary, gray):
        \"\"\"Remove lines that have text/numbers nearby (dimension annotations).\"\"\"
        result = []
        h, w = gray.shape[:2]

        for seg, thickness in lines:
            (x1, y1), (x2, y2) = seg
            mx = (x1 + x2) // 2
            my = (y1 + y2) // 2
            length = np.sqrt((x2-x1)**2 + (y2-y1)**2)
            is_h = abs(y2 - y1) < abs(x2 - x1)

            # Check for small objects (text) near the line
            has_text_nearby = False

            if is_h:
                # Check above and below
                for offset in [-25, -15, 15, 25]:
                    check_y = my + offset
                    if 0 <= check_y < h:
                        # Sample a strip
                        x_start = max(0, min(x1, x2) + 10)
                        x_end = min(w, max(x1, x2) - 10)
                        if x_end > x_start:
                            strip = binary[check_y, x_start:x_end]
                            white_ratio = np.sum(strip > 0) / max(len(strip), 1)
                            # High density of white pixels near line = text
                            if 0.1 < white_ratio < 0.6:
                                has_text_nearby = True
                                break
            else:
                # Check left and right
                for offset in [-25, -15, 15, 25]:
                    check_x = mx + offset
                    if 0 <= check_x < w:
                        y_start = max(0, min(y1, y2) + 10)
                        y_end = min(h, max(y1, y2) - 10)
                        if y_end > y_start:
                            strip = binary[y_start:y_end, check_x]
                            white_ratio = np.sum(strip > 0) / max(len(strip), 1)
                            if 0.1 < white_ratio < 0.6:
                                has_text_nearby = True
                                break

            # If text nearby AND line is relatively short = dimension line
            if has_text_nearby and length < 200 and thickness < 8:
                logger.info(f"  Removing dimension line: len={length:.0f}, thick={thickness}")
                continue

            result.append((seg, thickness))

        return result

    def _filter_isolated(self, lines):
        \"\"\"Remove lines that don't connect to any other line.\"\"\"
        if len(lines) <= 3:
            return lines

        connect_dist = 40
        result = []

        for i, (seg_i, t_i) in enumerate(lines):
            (x1, y1), (x2, y2) = seg_i
            length = np.sqrt((x2-x1)**2 + (y2-y1)**2)

            # Long lines are always kept
            if length > 150:
                result.append((seg_i, t_i))
                continue

            # Check if this line connects to any other line
            connected = False
            for j, (seg_j, t_j) in enumerate(lines):
                if i == j:
                    continue
                (x3, y3), (x4, y4) = seg_j

                # Check if endpoints are close
                for px, py in [(x1,y1), (x2,y2)]:
                    for qx, qy in [(x3,y3), (x4,y4)]:
                        dist = np.sqrt((px-qx)**2 + (py-qy)**2)
                        if dist < connect_dist:
                            connected = True
                            break
                    if connected:
                        break
                if connected:
                    break

            if connected:
                result.append((seg_i, t_i))
            else:
                logger.info(f"  Removing isolated line: len={length:.0f}")

        return result

    def _remove_parallel_duplicates(self, lines):
        \"\"\"If two lines are very close and parallel, keep the thicker/longer one.\"\"\"
        if len(lines) <= 1:
            return lines

        to_remove = set()

        for i in range(len(lines)):
            if i in to_remove:
                continue
            seg_i, t_i = lines[i]
            (x1,y1),(x2,y2) = seg_i
            len_i = np.sqrt((x2-x1)**2 + (y2-y1)**2)
            is_h_i = abs(y2-y1) < abs(x2-x1)

            for j in range(i+1, len(lines)):
                if j in to_remove:
                    continue
                seg_j, t_j = lines[j]
                (x3,y3),(x4,y4) = seg_j
                len_j = np.sqrt((x4-x3)**2 + (y4-y3)**2)
                is_h_j = abs(y4-y3) < abs(x4-x3)

                if is_h_i != is_h_j:
                    continue

                # Check if parallel and close
                if is_h_i:
                    dist = abs((y1+y2)/2 - (y3+y4)/2)
                    overlap = min(max(x1,x2), max(x3,x4)) - max(min(x1,x2), min(x3,x4))
                else:
                    dist = abs((x1+x2)/2 - (x3+x4)/2)
                    overlap = min(max(y1,y2), max(y3,y4)) - max(min(y1,y2), min(y3,y4))

                if dist < 30 and overlap > 30:
                    # Remove the thinner/shorter one
                    score_i = len_i * t_i
                    score_j = len_j * t_j
                    if score_i >= score_j:
                        to_remove.add(j)
                        logger.info(f"  Removing parallel duplicate: line {j+1} (score {score_j:.0f} < {score_i:.0f})")
                    else:
                        to_remove.add(i)
                        logger.info(f"  Removing parallel duplicate: line {i+1} (score {score_i:.0f} < {score_j:.0f})")
                        break

        result = [lines[i] for i in range(len(lines)) if i not in to_remove]
        return result
"""


def create():
    print("=" * 50)
    print("  SMART WALL DETECTION")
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