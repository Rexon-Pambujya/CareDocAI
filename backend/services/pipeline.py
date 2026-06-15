from __future__ import annotations
import logging
from pathlib import Path
from time import perf_counter
from tempfile import NamedTemporaryFile

from backend.config import get_settings
from backend.schemas import ProcessResponse
from backend.services.asr import ASRService
from backend.services.database import DatabaseService
from backend.services.llm import LLMService
from backend.services.validation import ValidationService

logger = logging.getLogger(__name__)


class CareDocPipeline:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.asr = ASRService(model_size=self.settings.asr_model)
        self.llm = LLMService()
        self.validator = ValidationService()
        self.database = DatabaseService()

    def process(self, transcript: str | None = None, audio_bytes: bytes | None = None, audio_suffix: str = ".wav") -> ProcessResponse:
        start = perf_counter()
        transcript_text = transcript or ""
        input_source = "text" if transcript_text else "unknown"

        if not transcript_text and audio_bytes:
            transcript_text = self._transcribe_bytes(audio_bytes, audio_suffix)
            input_source = "audio"

        doc = self.llm.extract(transcript_text)
        doc = doc.model_copy(update={"source_notes": transcript_text})
        issues, needs_review, _score = self.validator.validate(doc)

        if needs_review:
            doc = doc.model_copy(update={"confidence": min(doc.confidence, 0.62)})

        latency_ms = int((perf_counter() - start) * 1000)

        try:
            self.database.save_documentation(
                doc=doc,
                transcript=transcript_text,
                latency_ms=latency_ms,
                needs_review=needs_review,
                validation_issues=issues,
            )
        except Exception as exc:
            logger.warning("Unable to persist documentation: %s", exc)

        return ProcessResponse(
            transcript=transcript_text,
            structured_documentation=doc,
            validation_issues=issues,
            needs_review=needs_review,
            latency_ms=latency_ms,
            input_source=input_source,
        )

    def _transcribe_bytes(self, audio_bytes: bytes, suffix: str) -> str:
        temp_path = None
        try:
            with NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp.flush()
                temp_path = tmp.name

            return self.asr.transcribe(temp_path)
        finally:
            if temp_path:
                try:
                    Path(temp_path).unlink(missing_ok=True)
                except Exception:
                    pass
