import cv2
import numpy as np
from pathlib import Path
from PIL import Image
import logging

logger = logging.getLogger(__name__)


class Preprocessor:
    def __init__(self, target_width: int = 1500):
        self.target_width = target_width

    def process(self, file_path: str) -> dict:
        logger.info(f"Preprocessing: {file_path}")

        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if path.suffix.lower() == ".pdf":
            img = self._pdf_to_image(file_path)
        else:
            img = cv2.imread(file_path)

        if img is None:
            raise ValueError(f"Cannot read image: {file_path}")

        original_h, original_w = img.shape[:2]
        logger.info(f"Original size: {original_w}x{original_h}")

        # Resize
        scale = self.target_width / original_w
        new_w = self.target_width
        new_h = int(original_h * scale)
        resized = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)

        # Grayscale
        if len(resized.shape) == 3:
            gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        else:
            gray = resized

        # Binary (inverted: walls = white)
        _, binary_raw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

        # === KEY STEP: Extract only THICK lines (walls) ===
        walls_only = self._extract_walls(binary_raw)

        logger.info(f"Preprocessed: {new_w}x{new_h}")

        return {
            "image_color": resized,
            "image_gray": gray,
            "image_binary": walls_only,
            "image_binary_raw": binary_raw,
            "original_size": (original_w, original_h),
            "processed_size": (new_w, new_h),
            "scale_factor": scale,
            "file_path": file_path,
        }

    def _extract_walls(self, binary):
        """Extract only thick structural lines (walls).
        Remove thin lines (dimensions, text, hatching).
        
        Strategy:
        1. Erode to remove thin lines
        2. Dilate back to restore wall thickness
        3. This kills text and dimension lines but keeps walls
        """
        h, w = binary.shape

        # Step 1: Calculate adaptive kernel size based on image
        # Walls are typically 5-15 pixels thick at 1500px width
        # Text/dimensions are 1-3 pixels thick
        wall_thickness = max(3, min(w, h) // 300)
        
        logger.info(f"  Wall extraction: estimated wall thickness = {wall_thickness}px")

        # Step 2: Remove small connected components (text characters)
        cleaned = self._remove_small_components(binary, min_area=200)

        # Step 3: Morphological opening to remove thin lines
        # Horizontal thin lines removal
        kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (1, wall_thickness))
        opened_h = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel_h)

        # Vertical thin lines removal  
        kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (wall_thickness, 1))
        opened_v = cv2.morphologyEx(cleaned, cv2.MORPH_OPEN, kernel_v)

        # Combine: keep pixels that survived either horizontal or vertical opening
        walls = cv2.bitwise_or(opened_h, opened_v)

        # Step 4: Close small gaps in walls
        kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        walls = cv2.morphologyEx(walls, cv2.MORPH_CLOSE, kernel_close, iterations=2)

        # Step 5: Remove remaining small objects
        walls = self._remove_small_components(walls, min_area=500)

        # Step 6: Keep only elongated shapes (walls are long and thin)
        walls = self._keep_elongated(walls, min_aspect=3, min_length=50)

        logger.info(f"  Wall extraction complete")
        return walls

    def _remove_small_components(self, binary, min_area=200):
        """Remove connected components smaller than min_area pixels."""
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
        
        result = np.zeros_like(binary)
        kept = 0
        removed = 0
        
        for i in range(1, num_labels):
            area = stats[i, cv2.CC_STAT_AREA]
            if area >= min_area:
                result[labels == i] = 255
                kept += 1
            else:
                removed += 1
        
        logger.info(f"  Small components: kept {kept}, removed {removed}")
        return result

    def _keep_elongated(self, binary, min_aspect=3, min_length=50):
        """Keep only elongated shapes (walls). Remove compact shapes (dots, characters)."""
        num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)
        
        result = np.zeros_like(binary)
        kept = 0
        removed = 0
        
        for i in range(1, num_labels):
            w = stats[i, cv2.CC_STAT_WIDTH]
            h = stats[i, cv2.CC_STAT_HEIGHT]
            area = stats[i, cv2.CC_STAT_AREA]
            
            # Aspect ratio: how elongated is the shape
            aspect = max(w, h) / (min(w, h) + 1)
            max_dim = max(w, h)
            
            # Keep if: elongated enough OR very large (outer wall block)
            if (aspect >= min_aspect and max_dim >= min_length) or area > 5000:
                result[labels == i] = 255
                kept += 1
            else:
                removed += 1
        
        logger.info(f"  Elongated filter: kept {kept}, removed {removed}")
        return result

    def _pdf_to_image(self, file_path: str):
        try:
            pil_img = Image.open(file_path)
            pil_img = pil_img.convert("RGB")
            return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)
        except Exception as e:
            logger.warning(f"Cannot convert PDF: {e}")
            raise ValueError("Use PNG/JPG instead of PDF")
