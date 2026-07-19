from __future__ import annotations

import os
import tempfile
from pathlib import Path
import re

from yt_dlp import YoutubeDL
from youtube_transcript_api import YouTubeTranscriptApi

from .audio_transcribe import AudioPayload, AudioTranscribeTool


class VideoTool:
    """Extract spoken content from video sources using captions or audio."""

    YOUTUBE_URL_PATTERN = re.compile(
        r"(https?://(?:www\.)?(?:youtube\.com/watch\?v=[\w-]+|youtu\.be/[\w-]+)[^\s]*)",
        re.IGNORECASE,
    )
    VIDEO_FILE_PATTERN = re.compile(
        r"((?:https?://\S+|[\w\-/\.]+)\.(?:mp4|mkv|mov|webm|avi))",
        re.IGNORECASE,
    )

    def __init__(self, audio_tool: AudioTranscribeTool):
        """Initialize with an audio tool used for fallback transcription."""

        self.audio_tool = audio_tool

    def _extract_youtube_urls(self, question: str) -> list[str]:
        """Extract YouTube links from question text."""

        return [m.group(1).strip(").,;:\"'") for m in self.YOUTUBE_URL_PATTERN.finditer(question or "")]

    def _extract_video_candidates(self, question: str) -> list[str]:
        """Extract direct video file references from question text."""

        return [m.group(1).strip(").,;:\"'") for m in self.VIDEO_FILE_PATTERN.finditer(question or "")]

    def _youtube_video_id(self, url: str) -> str | None:
        """Parse video id from common YouTube URL formats."""

        if "youtu.be/" in url:
            return url.split("youtu.be/", 1)[1].split("?", 1)[0]
        if "v=" in url:
            return url.split("v=", 1)[1].split("&", 1)[0]
        return None

    def _youtube_captions(self, url: str) -> str:
        """Fetch caption transcript from YouTube when available."""

        video_id = self._youtube_video_id(url)
        if not video_id:
            return ""
        rows = YouTubeTranscriptApi.get_transcript(video_id)
        return " ".join(row.get("text", "").strip() for row in rows if row.get("text"))

    def _download_audio_from_url(self, url: str) -> AudioPayload | None:
        """Download best available audio stream for a video URL."""

        with tempfile.TemporaryDirectory(prefix="gaia-video-") as tmp_dir:
            output_template = str(Path(tmp_dir) / "audio.%(ext)s")
            options = {
                "format": "bestaudio/best",
                "outtmpl": output_template,
                "quiet": True,
                "no_warnings": True,
                "noprogress": True,
            }
            with YoutubeDL(options) as ydl:
                info = ydl.extract_info(url, download=True)
                downloaded = ydl.prepare_filename(info)
            audio_path = Path(downloaded)
            if not audio_path.exists():
                return None
            return AudioPayload(data=audio_path.read_bytes(), filename=audio_path.name)

    def extract_transcript(self, question: str, task_id: str | None = None) -> str:
        """Return transcript text from video references or GAIA task attachment."""

        youtube_urls = self._extract_youtube_urls(question)
        has_token = bool((os.getenv("HF_TOKEN") or "").strip()) and os.getenv("HF_TOKEN") != "your_huggingface_token_here"

        for url in youtube_urls:
            try:
                captions = self._youtube_captions(url)
                if captions:
                    return captions
            except Exception:
                pass
            if not has_token:
                continue
            try:
                payload = self._download_audio_from_url(url)
                if payload:
                    text = self.audio_tool.transcribe_bytes(payload)
                    if text:
                        return text
            except Exception:
                continue

        for candidate in self._extract_video_candidates(question):
            if candidate in youtube_urls:
                continue
            try:
                if candidate.startswith(("http://", "https://")):
                    if not has_token:
                        continue
                    payload = self._download_audio_from_url(candidate)
                else:
                    path = Path(candidate)
                    if not path.exists() and not path.is_absolute():
                        path = Path.cwd() / candidate
                    payload = AudioPayload(data=path.read_bytes(), filename=path.name) if path.exists() else None
                text = self.audio_tool.transcribe_bytes(payload) if payload else ""
                if text:
                    return text
            except Exception:
                continue

        if task_id:
            try:
                return self.audio_tool.transcribe(question="", task_id=task_id)
            except Exception:
                return ""
        return ""
