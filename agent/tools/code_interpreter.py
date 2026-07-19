from __future__ import annotations

from .math_tools import MathTool


class CodeInterpreterTool:
    """Simple interpreter wrapper for numeric expression questions."""

    def __init__(self):
        """Initialize code-interpreter helpers."""

        self.math = MathTool()

    def run(self, question: str) -> str:
        """Execute the supported computation path for a question."""

        return self.math.compute_from_text(question)
