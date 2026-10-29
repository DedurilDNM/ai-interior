import logging
from typing import List

logger = logging.getLogger(__name__)


class OCRExtractor:
    def extract(self, preprocessed: dict) -> List[dict]:
        logger.info("OCR extraction (stub - will implement with PaddleOCR later)")
        # TODO: Implement with PaddleOCR or Tesseract
        # For now, generate labels from detected rooms
        return []
