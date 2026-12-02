"""
SentinelAI — Screenshot OCR text extraction service.

Uses Tesseract OCR narrowly to extract visible text (e.g. UPI IDs, account numbers)
from screenshot evidence (architecture.md Section 5.1).
Gracefully handles missing local tesseract binary.
"""

import asyncio
import logging
from pathlib import Path
from typing import Any

import pytesseract
from PIL import Image, UnidentifiedImageError

logger = logging.getLogger("sentinel.ocr")


def extract_text_from_image_with_status(image_path: Path | str) -> tuple[str, dict[str, Any]]:
    """
    Extract text from a screenshot image using Tesseract OCR.

    Returns a tuple of (extracted_text, module_status_dict). Never fabricates
    placeholder notice strings on failure.
    """
    path = Path(image_path)
    if not path.exists():
        logger.warning("Screenshot image not found at %s", path)
        return "", {"status": "failed", "reason": "screenshot_not_found"}

    try:
        with Image.open(path) as img:
            if img.mode != "RGB":
                img = img.convert("RGB")
            text = pytesseract.image_to_string(img).strip()
            return text, {"status": "ok", "reason": None}
    except pytesseract.TesseractNotFoundError:
        logger.warning("Tesseract binary not found in system PATH. OCR unavailable.")
        return "", {"status": "failed", "reason": "tesseract_not_found"}
    except (
        pytesseract.TesseractError,
        UnidentifiedImageError,
        OSError,
        ValueError,
        RuntimeError,
    ) as exc:
        logger.warning("Failed to extract text via OCR from %s: %s", path, exc)
        return "", {"status": "failed", "reason": f"ocr_failed: {type(exc).__name__}"}


def extract_text_from_image(image_path: Path | str) -> str:
    """Extract text from a screenshot image using Tesseract OCR, or return empty string on failure."""
    text, _ = extract_text_from_image_with_status(image_path)
    return text


async def extract_text_from_image_with_status_async(
    image_path: Path | str,
) -> tuple[str, dict[str, Any]]:
    """Run blocking Tesseract OCR off the asyncio event loop."""
    return await asyncio.to_thread(extract_text_from_image_with_status, image_path)
