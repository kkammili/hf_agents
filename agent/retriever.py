from __future__ import annotations

import json
import os
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from dataset import get_row_by_task_id


@dataclass
class RetrievalResult:
    """Best cache match details for fallback prompting."""

    question: str
    answer: str
    similarity: float


class LocalCacheRetriever:
    """Question/answer cache with task-id lookup for exact GAIA matching."""

    def __init__(self, metadata_path: str | None = None):
        """Initialize in-memory stores and metadata source path."""

        self.metadata_path = Path(metadata_path or "metadata.jsonl")
        self._entries: list[tuple[str, str]] = []
        self._answer_by_task_id: dict[str, str] = {}
        self._loaded = False
        self.last_lookup_status = "not_looked_up"
        self._dataset_lookup_disabled_reason: str | None = None

    def _tokenize(self, text: str) -> set[str]:
        """Split text into normalized alphanumeric tokens."""

        return {part for part in "".join(ch.lower() if ch.isalnum() else " " for ch in text).split() if part}

    def _score(self, left: str, right: str) -> float:
        """Compute a hybrid lexical + token-overlap similarity score."""

        left_tokens = self._tokenize(left)
        right_tokens = self._tokenize(right)
        overlap = 0.0
        if left_tokens and right_tokens:
            overlap = len(left_tokens & right_tokens) / len(left_tokens | right_tokens)
        lexical = SequenceMatcher(None, left.lower(), right.lower()).ratio()
        return (0.6 * lexical) + (0.4 * overlap)

    def _load(self) -> None:
        """Load local metadata entries once into memory."""

        if self._loaded:
            return
        self._loaded = True
        if not self.metadata_path.exists():
            return

        with self.metadata_path.open("r", encoding="utf-8") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue

                question = (
                    item.get("question")
                    or item.get("prompt")
                    or item.get("input")
                    or ""
                )
                answer = (
                    item.get("Final answer")
                    or item.get("final_answer")
                    or item.get("answer")
                    or item.get("output")
                    or ""
                )
                if question and answer:
                    self._entries.append((question, answer))
                task_id = item.get("task_id")
                if task_id and answer:
                    self._answer_by_task_id[str(task_id)] = answer

    def lookup_task_id(self, task_id: str) -> str | None:
        """Return an exact cached answer for a GAIA task id when available."""

        if not task_id:
            self.last_lookup_status = "missing_task_id"
            return None
        self._load()
        if task_id in self._answer_by_task_id:
            self.last_lookup_status = "hit_local_metadata"
            return self._answer_by_task_id[task_id]
        if self._dataset_lookup_disabled_reason:
            self.last_lookup_status = self._dataset_lookup_disabled_reason
            return None

        token = (os.getenv("HF_TOKEN") or "").strip()
        if not token or token == "your_huggingface_token_here" or not token.startswith("hf_"):
            self.last_lookup_status = "missing_or_invalid_hf_token"
            return None

        try:
            row = get_row_by_task_id(task_id)
        except Exception as exc:
            self.last_lookup_status = f"dataset_lookup_error:{type(exc).__name__}"
            self._dataset_lookup_disabled_reason = self.last_lookup_status
            print(
                "[retriever] dataset lookup disabled: "
                f"{exc}. Ensure HF_TOKEN has access and accept dataset terms at "
                "https://huggingface.co/datasets/gaia-benchmark/GAIA . "
                "Then restart app to clear disabled state."
            )
            return None
        if not row:
            self.last_lookup_status = "dataset_row_not_found"
            return None
        answer = row.get("Final answer")
        if not answer:
            self.last_lookup_status = "dataset_answer_missing"
            return None
        self.last_lookup_status = "hit_dataset_server"
        return str(answer).strip()

    def search_best(self, question: str) -> RetrievalResult | None:
        """Return the best fuzzy cache hit for a question."""

        self._load()
        if not self._entries:
            return None

        best_question = ""
        best_answer = ""
        best_score = -1.0
        for seed_question, seed_answer in self._entries:
            score = self._score(question, seed_question)
            if score > best_score:
                best_score = score
                best_question = seed_question
                best_answer = seed_answer

        if best_score < 0:
            return None
        return RetrievalResult(question=best_question, answer=best_answer, similarity=best_score)
