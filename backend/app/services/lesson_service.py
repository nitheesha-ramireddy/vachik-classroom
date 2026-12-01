from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import NotFoundError, TTSGenerationError, ValidationAppError
from app.models.lesson import Lesson, utcnow
from app.schemas.lesson import LessonCreate
from app.services.audio_storage import AudioStorage
from app.services.tts.base import TTSProvider


class LessonService:
    def __init__(
        self, db: Session, settings: Settings, tts: TTSProvider, audio_storage: AudioStorage
    ):
        self.db = db
        self.settings = settings
        self.tts = tts
        self.audio_storage = audio_storage

    def list_lessons(self, q: str | None = None, language: str | None = None) -> list[Lesson]:
        stmt = select(Lesson).order_by(Lesson.created_at.desc())
        if q:
            stmt = stmt.where(Lesson.title.ilike(f"%{q.strip()}%"))
        if language:
            stmt = stmt.where(Lesson.language == language)
        return list(self.db.scalars(stmt).all())

    def count_lessons(self) -> int:
        return int(self.db.scalar(select(func.count()).select_from(Lesson)) or 0)

    def get_lesson(self, lesson_id: str) -> Lesson:
        lesson = self.db.get(Lesson, lesson_id)
        if not lesson:
            raise NotFoundError("Lesson not found")
        return lesson

    def create_lesson(self, payload: LessonCreate) -> Lesson:
        self._validate_language(payload.language, payload.voice)
        content = self._validate_content(payload.content, payload.language)
        lesson = Lesson(
            title=payload.title.strip(),
            content=content,
            language=payload.language,
            voice=payload.voice,
            status="draft",
        )
        self.db.add(lesson)
        self.db.commit()
        self.db.refresh(lesson)
        return lesson

    def delete_lesson(self, lesson_id: str) -> None:
        lesson = self.get_lesson(lesson_id)
        self.audio_storage.delete(lesson.audio_path)
        self.db.delete(lesson)
        self.db.commit()

    def generate_audio(self, lesson_id: str, voice: str | None = None) -> Lesson:
        lesson = self.get_lesson(lesson_id)
        if lesson.status == "generating":
            from app.services.generation_progress import get_progress

            p = get_progress(lesson_id)
            if p and p.status in {"preparing", "generating"}:
                raise ValidationAppError(
                    "Audio generation is already in progress for this lesson. Please wait."
                )
        selected_voice = voice or lesson.voice
        self._validate_language(lesson.language, selected_voice)
        content = self._validate_content(lesson.content, lesson.language)

        lesson.content = content
        lesson.status = "generating"
        lesson.error_message = None
        lesson.voice = selected_voice
        lesson.updated_at = utcnow()
        self.db.commit()
        self.db.refresh(lesson)

        from app.services.generation_progress import set_progress
        from app.services.tts.chunking import ChunkProgress, synthesize_long_text

        set_progress(
            lesson.id,
            status="preparing",
            current_chunk=0,
            total_chunks=0,
            percent=0,
            message="Preparing lesson...",
        )

        def on_progress(p: ChunkProgress) -> None:
            set_progress(
                lesson.id,
                status="generating" if p.percent < 100 else "complete",
                current_chunk=p.current_chunk,
                total_chunks=p.total_chunks,
                percent=p.percent,
                message=p.message,
            )

        try:
            result = synthesize_long_text(
                self.tts,
                content,
                lesson.language,
                selected_voice,
                max_chunk_chars=self.settings.tts_max_chunk_chars,
                max_chunks=self.settings.tts_max_chunks,
                frame_safety_margin=self.settings.tts_frame_safety_margin,
                on_progress=on_progress,
            )
        except ValueError as e:
            lesson.status = "failed"
            lesson.error_message = str(e)
            lesson.updated_at = utcnow()
            self.db.commit()
            self.db.refresh(lesson)
            set_progress(lesson.id, status="failed", percent=0, message=str(e))
            raise ValidationAppError(str(e)) from e
        except Exception as e:
            lesson.status = "failed"
            lesson.error_message = str(e)
            lesson.updated_at = utcnow()
            self.db.commit()
            self.db.refresh(lesson)
            set_progress(lesson.id, status="failed", percent=0, message=str(e))
            raise TTSGenerationError(str(e)) from e

        old_audio = lesson.audio_path
        filename = self.audio_storage.save(result.audio_bytes, lesson.id, result.format)
        if old_audio and old_audio != filename:
            self.audio_storage.delete(old_audio)

        lesson.audio_path = filename
        lesson.audio_duration_seconds = result.duration_seconds
        lesson.audio_size_bytes = len(result.audio_bytes)
        lesson.voice = result.voice or selected_voice
        lesson.status = "ready"
        lesson.error_message = None
        lesson.updated_at = utcnow()
        self.db.commit()
        self.db.refresh(lesson)
        from app.services.generation_progress import get_progress

        prev = get_progress(lesson.id)
        set_progress(
            lesson.id,
            status="complete",
            current_chunk=prev.total_chunks if prev and prev.total_chunks else 1,
            total_chunks=prev.total_chunks if prev and prev.total_chunks else 1,
            percent=100,
            message="Audio generation complete.",
        )
        return lesson

    def _validate_content(self, content: str, language: str | None = None) -> str:
        text = (content or "").strip()
        if not text:
            raise ValidationAppError("Lesson content cannot be empty.")
        if language:
            text = self._normalize_and_validate_language(text, language)
        if len(text) > self.settings.max_text_length:
            raise ValidationAppError(
                f"Lesson content is too long ({len(text)} characters). "
                f"Maximum allowed is {self.settings.max_text_length}."
            )
        return text

    def _normalize_and_validate_language(self, text: str, language: str) -> str:
        import re

        from app.services.text_normalization import normalize_numbers

        if language == "te":
            # Normalize digits to Telugu words before script validation.
            text = normalize_numbers(text, "te")
            latin = re.findall(r"[A-Za-z]", text)
            if latin:
                sample = "".join(dict.fromkeys(latin))[:12]
                raise ValidationAppError(
                    "Telugu speech is selected, but the content contains Latin/English letters "
                    f"({sample}...). Vachik Spanda Telugu supports Telugu script only and does not "
                    "translate English content. Please provide Telugu text, or switch the lesson "
                    "language to English."
                )
            unsupported = re.findall(r"[^\s\u0C00-\u0C7F.,!?;:()\"'“”‘’\-–—…]", text)
            if unsupported:
                sample = "".join(dict.fromkeys(unsupported))[:10]
                raise ValidationAppError(
                    f"Telugu speech contains unsupported characters ({sample}). "
                    "Please use Telugu script and common punctuation."
                )
        elif language == "en":
            text = normalize_numbers(text, "en")
        return text

    def _validate_language(self, language: str, voice: str | None) -> None:
        langs = {lang.code: lang for lang in self.tts.list_languages()}
        if language not in langs:
            supported = ", ".join(sorted(langs.keys()))
            raise ValidationAppError(f"Unsupported language '{language}'. Supported: {supported}")
        if voice and voice not in langs[language].voices:
            raise ValidationAppError(f"Unsupported voice '{voice}' for language '{language}'.")
