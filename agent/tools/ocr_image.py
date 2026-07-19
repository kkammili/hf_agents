from __future__ import annotations

from io import BytesIO
from pathlib import Path
import re

from PIL import Image, ImageOps
import numpy as np
import requests

try:
    import pytesseract
    from pytesseract import TesseractNotFoundError
except Exception:  # pragma: no cover - optional import in runtime environments
    pytesseract = None
    TesseractNotFoundError = RuntimeError

try:
    from rapidocr_onnxruntime import RapidOCR
except Exception:  # pragma: no cover - optional import in runtime environments
    RapidOCR = None

from .http_utils import default_headers


class OCRImageTool:
    """OCR tool for extracting text from image paths or URLs."""

    IMAGE_PATTERN = re.compile(
        r"((?:https?://\S+|[\w\-/\.]+)\.(?:png|jpg|jpeg|webp|bmp|tif|tiff|gif))",
        re.IGNORECASE,
    )
    MAX_CHARS = 2500

    def __init__(self):
        """Initialize available OCR backends."""

        self._rapid_ocr = RapidOCR() if RapidOCR is not None else None

    def _extract_candidates(self, question: str) -> list[str]:
        """Extract image path/URL candidates from question text."""

        return [m.group(1).strip(").,;:\"'") for m in self.IMAGE_PATTERN.finditer(question or "")]

    def _load_from_local(self, candidate: str) -> Image.Image | None:
        """Load an image from absolute or cwd-relative local path."""

        path = Path(candidate)
        if path.exists():
            return Image.open(path)
        if not path.is_absolute():
            local = Path.cwd() / path
            if local.exists():
                return Image.open(local)
        return None

    def _load_from_url(self, url: str) -> Image.Image:
        """Download and open an image from URL."""

        response = requests.get(url, headers=default_headers(), timeout=25)
        response.raise_for_status()
        return Image.open(BytesIO(response.content))

    def _prepare(self, image: Image.Image) -> Image.Image:
        """Preprocess image for improved OCR quality."""

        gray = ImageOps.grayscale(image)
        contrast = ImageOps.autocontrast(gray)
        return contrast.point(lambda px: 255 if px > 160 else 0)

    def _ocr_with_tesseract(self, image: Image.Image) -> str:
        """Run OCR with pytesseract when the backend is available."""

        if pytesseract is None:
            return ""
        return pytesseract.image_to_string(image, config="--psm 6").strip()

    def _ocr_with_rapid(self, image: Image.Image) -> str:
        """Run OCR with RapidOCR as fallback or primary backend."""

        if self._rapid_ocr is None:
            return ""
        result, _ = self._rapid_ocr(np.array(image))
        if not result:
            return ""
        return "\n".join(line[1] for line in result if len(line) > 1).strip()

    def _extract_text(self, image: Image.Image) -> str:
        """Extract text using available OCR backends in priority order."""

        text = ""
        tesseract_error: Exception | None = None
        try:
            text = self._ocr_with_tesseract(image)
        except TesseractNotFoundError as exc:
            tesseract_error = exc
        if text:
            return text

        text = self._ocr_with_rapid(image)
        if text:
            return text
        if tesseract_error is not None and self._rapid_ocr is None:
            raise RuntimeError(
                "No OCR backend available. Install Tesseract binary or keep rapidocr-onnxruntime installed."
            ) from tesseract_error
        return ""

    def extract(self, question: str) -> str:
        """Extract OCR text from the first resolvable image reference."""

        candidates = self._extract_candidates(question)
        if not candidates:
            return ""

        last_error: Exception | None = None
        for candidate in candidates:
            try:
                image = self._load_from_url(candidate) if candidate.startswith(("http://", "https://")) else self._load_from_local(candidate)
                if image is None:
                    continue
                prepared = self._prepare(image)
                text = self._extract_text(prepared)
                if text:
                    return text[: self.MAX_CHARS]
            except Exception as exc:
                last_error = exc
                continue

        if last_error:
            raise RuntimeError(f"OCR failed for image candidates: {last_error}") from last_error
        return ""
