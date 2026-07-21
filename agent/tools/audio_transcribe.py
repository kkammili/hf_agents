from __future__ import annotations

from dataclasses import dataclass
import mimetypes
import os
from pathlib import Path
import re

import requests
from dotenv import load_dotenv

from .http_utils import default_headers

load_dotenv()


@dataclass
class AudioPayload:
    """Binary audio payload plus optional filename metadata."""

    data: bytes
    filename: str


class AudioTranscribeTool:
    """Transcribe audio from local files, URLs, or GAIA task attachments."""

    AUDIO_PATTERN = re.compile(
        r"((?:https?://\S+|[\w\-/\.]+)\.(?:mp3|wav|m4a|ogg|flac|aac|webm))",
        re.IGNORECASE,
    )

    def __init__(
        self,
        api_base_url: str | None = None,
        inference_model: str = "openai/whisper-large-v3-turbo",
    ):
        """Configure GAIA file API base URL and Whisper inference model."""

        self.api_base_url = api_base_url or os.getenv("GAIA_API_URL", "https://agents-course-unit4-scoring.hf.space")
        self.inference_model = inference_model

    def _extract_candidates(self, question: str) -> list[str]:
        """Extract audio path/URL candidates from question text."""

        return [m.group(1).strip(").,;:\"'") for m in self.AUDIO_PATTERN.finditer(question or "")]

    def _task_file_url(self, task_id: str) -> str:
        """Build the file-download endpoint for a GAIA task."""

        return f"{self.api_base_url.rstrip('/')}/files/{task_id}"

    def _download_bytes(self, url: str) -> AudioPayload:
        """Download binary content from a URL."""

        response = requests.get(url, headers=default_headers(), timeout=45)
        response.raise_for_status()
        disposition = response.headers.get("content-disposition", "")
        filename = ""
        if "filename=" in disposition:
            filename = disposition.split("filename=", 1)[1].strip().strip('"')
        if not filename:
            filename = Path(url.split("?")[0]).name or "audio.bin"
        return AudioPayload(data=response.content, filename=filename)

    def _load_local(self, path_text: str) -> AudioPayload | None:
        """Load audio bytes from an absolute or cwd-relative path."""

        path = Path(path_text)
        if not path.exists() and not path.is_absolute():
            path = Path.cwd() / path_text
        if not path.exists():
            return None
        return AudioPayload(data=path.read_bytes(), filename=path.name)

    def _load_from_task(self, task_id: str) -> AudioPayload | None:
        """Try loading an attached GAIA file by task id."""

        try:
            return self._download_bytes(self._task_file_url(task_id))
        except Exception:
            return None

    def _content_type(self, filename: str) -> str:
        """Guess content type from filename, defaulting to binary stream."""

        content_type, _ = mimetypes.guess_type(filename)
        return content_type or "application/octet-stream"

    def _has_inference_auth(self) -> bool:
        """Return True when a usable Hugging Face token is configured."""

        token = (os.getenv("HF_TOKEN") or "").strip()
        return bool(token and token != "your_huggingface_token_here")

    def transcribe_bytes(self, payload: AudioPayload) -> str:
        """Transcribe bytes with Hugging Face Inference API Whisper."""

        token = (os.getenv("HF_TOKEN") or "").strip()
        if not self._has_inference_auth():
            return ""

        endpoint = f"https://api-inference.huggingface.co/models/{self.inference_model}"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": self._content_type(payload.filename),
        }
        headers.update(default_headers())
        response = requests.post(endpoint, headers=headers, data=payload.data, timeout=180)
        response.raise_for_status()
        data = response.json()

        if isinstance(data, dict):
            text = data.get("text")
            if isinstance(text, str):
                return text.strip()
        return ""

    def transcribe(self, question: str, task_id: str | None = None) -> str:
        """Transcribe audio referenced by question or associated task attachment."""

        if not self._has_inference_auth():
            return ""

        for candidate in self._extract_candidates(question):
            try:
                if candidate.startswith(("http://", "https://")):
                    payload = self._download_bytes(candidate)
                else:
                    payload = self._load_local(candidate)
                if payload:
                    text = self.transcribe_bytes(payload)
                    if text:
                        return text
            except Exception:
                continue

        if task_id:
            payload = self._load_from_task(task_id)
            if payload:
                try:
                    return self.transcribe_bytes(payload)
                except Exception:
                    return ""
        return ""
