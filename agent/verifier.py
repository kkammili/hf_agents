from __future__ import annotations


def verify_answer(question: str, answer: str) -> tuple[bool, str]:
    """Validate that an answer is non-empty and in bare submission format."""

    normalized_question = (question or "").strip()
    normalized_answer = (answer or "").strip()

    if not normalized_question:
        return False, "Missing question."
    if not normalized_answer:
        return False, "Missing answer."
    if normalized_answer.upper().startswith("FINAL ANSWER:"):
        return False, "Submitted answer must be the bare value without FINAL ANSWER prefix."
    if normalized_answer.lower() in {"unknown", "n/a", "none"}:
        return False, "Answer is non-informative."
    return True, "APPROVE"
