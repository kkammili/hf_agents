from __future__ import annotations


def normalize_answer(draft_answer: str, _: str) -> str:
    """Return a submission-safe bare answer string from a draft response."""

    cleaned = (draft_answer or "").strip()
    if cleaned.upper().startswith("FINAL ANSWER:"):
        cleaned = cleaned.split(":", 1)[1].strip()

    if not cleaned:
        cleaned = "Unknown"

    if "\n" in cleaned:
        cleaned = cleaned.splitlines()[0].strip()

    return cleaned.strip("`\"'")
