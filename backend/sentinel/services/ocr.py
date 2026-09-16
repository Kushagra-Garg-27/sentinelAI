"""
SentinelAI — Screenshot OCR text extraction service.

Uses Tesseract OCR narrowly to extract visible text (e.g. UPI IDs, account numbers)
from screenshot evidence (architecture.md Section 5.1).
Gracefully handles missing local tesseract binary.
"""

import logging
from pathlib import Path
from PIL import Image
import pytesseract

logger = logging.getLogger("sentinel.ocr")


def extract_text_from_image(image_path: Path | str) -> str:
    """
    Extract text from a screenshot image using Tesseract OCR.

    Returns extracted text string, or an empty string / notice if OCR fails.
    """
    path = Path(image_path)
    if not path.exists():
        logger.warning(f"Screenshot image not found at {path}")
        return ""

    try:
        with Image.open(path) as img:
            # Convert to RGB if needed
            if img.mode != "RGB":
                img = img.convert("RGB")
            text = pytesseract.image_to_string(img)
            return text.strip()
    except pytesseract.TesseractNotFoundError:
        logger.info("Tesseract binary not found in system PATH. OCR skipped.")
        return "[OCR notice: Tesseract engine not installed on host machine]"
    except Exception as exc:
        logger.warning(f"Failed to extract text via OCR from {path}: {exc}")
        return f"[OCR extraction error: {exc}]"
