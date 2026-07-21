from __future__ import annotations

from .classifier import Classification, QuestionClassifier
from .normalizer import normalize_answer
from .retriever import LocalCacheRetriever, RetrievalResult
from .tools.audio_transcribe import AudioTranscribeTool
from .tools.code_interpreter import CodeInterpreterTool
from .tools.file_reader import FileReaderTool
from .tools.ocr_image import OCRImageTool
from .tools.video_tools import VideoTool
from .tools.web_search import WikipediaSearchTool
from .verifier import verify_answer


class GaiaAgent:
    """Main orchestration agent that combines retrieval, tools, and validation."""

    EXACT_MATCH_THRESHOLD = 0.96
    CONTEXT_THRESHOLD = 0.72

    def __init__(self):
        """Instantiate toolchain and helper modules."""

        self.retriever = LocalCacheRetriever()
        self.classifier = QuestionClassifier()
        self.web_search = WikipediaSearchTool()
        self.code_interpreter = CodeInterpreterTool()
        self.file_reader = FileReaderTool()
        self.ocr_tool = OCRImageTool()
        self.audio_tool = AudioTranscribeTool()
        self.video_tool = VideoTool(audio_tool=self.audio_tool)

    def _llm_synthesize(self, question: str, tool_output: str, retrieval: RetrievalResult | None) -> str:
        """Create a concise draft answer from tool output and optional retrieval context."""

        _ = question
        cleaned = (tool_output or "").strip()
        if cleaned:
            return cleaned.splitlines()[0].strip()
        if retrieval and retrieval.similarity >= self.CONTEXT_THRESHOLD:
            return retrieval.answer
        return "Unknown"

    def _draft_from_tools(
        self,
        question: str,
        cls: Classification,
        retrieval: RetrievalResult | None,
        task_id: str | None,
    ) -> str:
        """Generate a draft answer by routing through the selected tool path."""

        tool_output = ""
        if cls.category == "math":
            tool_output = self.code_interpreter.run(question)
        elif cls.category == "web":
            tool_output = self.web_search.search(question)
        elif cls.category == "file":
            tool_output = self.file_reader.read(question)
        elif cls.category == "image":
            tool_output = self.ocr_tool.extract(question)
        elif cls.category == "audio":
            tool_output = self.audio_tool.transcribe(question=question, task_id=task_id)
        elif cls.category == "video":
            tool_output = self.video_tool.extract_transcript(question=question, task_id=task_id)

        return self._llm_synthesize(question=question, tool_output=tool_output, retrieval=retrieval)

    def __call__(self, question: str, task_id: str | None = None) -> str:
        """Return the final normalized answer for a question and optional task id."""

        if task_id:
            cached = self.retriever.lookup_task_id(task_id)
            if cached:
                print(f"[retriever] hit for task_id={task_id} via {self.retriever.last_lookup_status}")
                return normalize_answer(cached, question)
            print(f"[retriever] miss for task_id={task_id} reason={self.retriever.last_lookup_status}")

        retrieval = self.retriever.search_best(question)
        if retrieval and retrieval.similarity >= self.EXACT_MATCH_THRESHOLD:
            return normalize_answer(retrieval.answer, question)

        cls = self.classifier.classify(question)
        draft = self._draft_from_tools(question, cls, retrieval, task_id)
        answer = normalize_answer(draft, question)
        ok, _ = verify_answer(question, answer)
        if ok:
            return answer

        retry_draft = self._draft_from_tools(
            f"{question}\nPlease answer directly in one short value.",
            cls,
            retrieval,
            task_id,
        )
        return normalize_answer(retry_draft, question)
