from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Literal

Category = Literal["math", "web", "file", "image", "audio", "video", "logic"]


@dataclass
class Classification:
    """Structured routing decision for the orchestrator."""

    category: Category
    needs_tools: bool


class QuestionClassifier:
    """Heuristic classifier that maps a question to one tool category."""

    def classify(self, question: str) -> Classification:
        """Classify a question into math/web/file/image/audio/video/logic."""

        q = question.lower()
        has_math_expression = bool(re.search(r"\d+\s*[-+/*^]\s*\d+", q))

        if any(token in q for token in ("pdf", "csv", "xlsx", "docx", "file", "document", "table")):
            return Classification(category="file", needs_tools=True)
        if any(token in q for token in ("image", "photo", "figure", "screenshot", "diagram", "ocr")):
            return Classification(category="image", needs_tools=True)
        if any(token in q for token in ("audio", "mp3", "transcript", "listen")):
            return Classification(category="audio", needs_tools=True)
        if any(token in q for token in ("video", "youtube", "yt", "clip")):
            return Classification(category="video", needs_tools=True)
        if has_math_expression or any(token in q for token in ("calculate", "sum", "average", "equation", "ratio", "percent", "math")):
            return Classification(category="math", needs_tools=True)
        if any(token in q for token in ("who", "when", "where", "wikipedia", "country", "capital", "website")):
            return Classification(category="web", needs_tools=True)

        return Classification(category="logic", needs_tools=False)
