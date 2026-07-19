from __future__ import annotations

import csv
from io import BytesIO
import re
from typing import Iterable
from pathlib import Path

import pandas as pd
import requests
from docx import Document
from pypdf import PdfReader

from .http_utils import default_headers


class FileReaderTool:
    """Read and extract text from local or remote GAIA-style attachment files."""

    FILE_PATTERN = re.compile(
        r"((?:https?://\S+|[\w\-/\.]+)\.(?:txt|csv|xlsx|xls|pdf|docx|json|py))",
        re.IGNORECASE,
    )
    MAX_CHARS = 4000

    def _extract_candidates(self, question: str) -> list[str]:
        """Extract file path or URL candidates from question text."""

        return [m.group(1).strip(").,;:\"'") for m in self.FILE_PATTERN.finditer(question or "")]

    def _is_url(self, candidate: str) -> bool:
        """Return True if the candidate is an HTTP(S) URL."""

        return candidate.startswith("http://") or candidate.startswith("https://")

    def _read_remote_bytes(self, url: str) -> bytes:
        """Download remote file bytes from a URL."""

        response = requests.get(url, headers=default_headers(), timeout=25)
        response.raise_for_status()
        return response.content

    def _resolve_path(self, candidate: str) -> Path | None:
        """Resolve an absolute or cwd-relative local path candidate."""

        path = Path(candidate)
        if path.exists():
            return path
        if not path.is_absolute():
            local = Path.cwd() / path
            if local.exists():
                return local
        return None

    def _read_csv(self, path: Path) -> str:
        """Read a preview of CSV rows from a local file path."""

        rows: list[str] = []
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            for idx, row in enumerate(reader):
                rows.append(",".join(row))
                if idx >= 4:
                    break
        return "\n".join(rows)

    def _read_xlsx(self, path_or_buffer: Path | BytesIO) -> str:
        """Read a preview of spreadsheet content from path or bytes."""

        frame = pd.read_excel(path_or_buffer, nrows=10)
        return frame.to_csv(index=False).strip()

    def _read_pdf(self, path_or_buffer: Path | BytesIO) -> str:
        """Extract text from the first PDF pages."""

        reader = PdfReader(path_or_buffer)
        texts: list[str] = []
        for page in reader.pages[:5]:
            text = (page.extract_text() or "").strip()
            if text:
                texts.append(text)
        return "\n".join(texts)

    def _read_docx(self, path_or_buffer: Path | BytesIO) -> str:
        """Extract paragraph text from a DOCX document."""

        doc = Document(path_or_buffer)
        chunks: list[str] = []
        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if text:
                chunks.append(text)
            if len("\n".join(chunks)) > self.MAX_CHARS:
                break
        return "\n".join(chunks)

    def _slice(self, text: str) -> str:
        """Bound output length to avoid oversized tool responses."""

        return text.strip()[: self.MAX_CHARS]

    def _read_source(self, source: Path | BytesIO, suffix: str) -> str:
        """Dispatch file parsing based on extension."""

        suffix = suffix.lower()
        if suffix in {".txt", ".json", ".py"}:
            if isinstance(source, BytesIO):
                return self._slice(source.getvalue().decode("utf-8", errors="replace"))
            return self._slice(source.read_text(encoding="utf-8", errors="replace"))
        if suffix == ".csv":
            if isinstance(source, BytesIO):
                rows: list[str] = []
                reader = csv.reader(BytesIO(source.getvalue()).getvalue().decode("utf-8", errors="replace").splitlines())
                for idx, row in enumerate(reader):
                    rows.append(",".join(row))
                    if idx >= 9:
                        break
                return "\n".join(rows)
            return self._read_csv(source)
        if suffix in {".xlsx", ".xls"}:
            return self._slice(self._read_xlsx(source))
        if suffix == ".pdf":
            return self._slice(self._read_pdf(source))
        if suffix == ".docx":
            return self._slice(self._read_docx(source))
        raise ValueError(f"Unsupported file extension: {suffix}")

    def _iter_sources(self, candidates: Iterable[str]) -> Iterable[tuple[Path | BytesIO, str]]:
        """Yield resolvable local/remote sources from candidate strings."""

        for candidate in candidates:
            suffix = Path(candidate).suffix
            if self._is_url(candidate):
                content = self._read_remote_bytes(candidate)
                yield BytesIO(content), suffix
                continue

            path = self._resolve_path(candidate)
            if path:
                yield path, path.suffix

    def read(self, question: str) -> str:
        """Read the first successfully parsed file referenced in a question."""

        candidates = self._extract_candidates(question)
        if not candidates:
            return ""

        last_error: Exception | None = None
        for source, suffix in self._iter_sources(candidates):
            try:
                content = self._read_source(source, suffix)
            except Exception as exc:
                last_error = exc
                continue
            if content:
                return content

        if last_error:
            raise RuntimeError(f"Failed to parse candidate files: {last_error}") from last_error
        return ""
