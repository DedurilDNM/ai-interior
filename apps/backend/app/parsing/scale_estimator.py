import numpy as np
import logging
from typing import Optional, List

logger = logging.getLogger(__name__)


class ScaleEstimator:
    def estimate(self, preprocessed, labels, rooms=None) -> Optional[dict]:
        logger.info("Estimating scale...")

        if rooms:
            # Estimate based on typical room sizes
            # Average apartment room is about 15-20 sqm
            # Average room width is about 4m
            widths = []
            for room in rooms:
                polygon = room.get("polygon", [])
                if len(polygon) >= 3:
                    xs = [p[0] for p in polygon]
                    ys = [p[1] for p in polygon]
                    w = max(xs) - min(xs)
                    h = max(ys) - min(ys)
                    widths.append(max(w, h))

            if widths:
                avg_width = np.mean(widths)
                # Assume average room largest dimension is ~5m
                ppm = avg_width / 5.0
                logger.info(f"Scale estimated from rooms: {ppm:.1f} px/m")
                return {
                    "pixels_per_meter": round(ppm, 1),
                    "unit": "m",
                    "estimated": True,
                }

        return {
            "pixels_per_meter": 100,
            "unit": "m",
            "estimated": True,
        }
