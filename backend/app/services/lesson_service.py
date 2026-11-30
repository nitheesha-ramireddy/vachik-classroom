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
        self._validate_content(payload.content)
        self._validate_language(payload.language, payload.voice)
        lesson = Lesson(
            title=payload.title.strip(),
            content=payload.content.strip(),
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
        selected_voice = voice or lesson.voice
        self._validate_content(lesson.content)
        self._validate_language(lesson.language, selected_voice)

        lesson.status = "generating"
        lesson.error_message = None
        lesson.voice = selected_voice
        lesson.updated_at = utcnow()
        self.db.commit()
        self.db.refresh(lesson)

        try:
            result = self.tts.generate(lesson.content, lesson.language, selected_voice)
        except ValueError as e:
            lesson.status = "failed"
            lesson.error_message = str(e)
            lesson.updated_at = utcnow()
            self.db.commit()
            self.db.refresh(lesson)
            raise ValidationAppError(str(e)) from e
        except Exception as e:
            lesson.status = "failed"
            lesson.error_message = str(e)
            lesson.updated_at = utcnow()
            self.db.commit()
            self.db.refresh(lesson)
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
        return lesson

    def _validate_content(self, content: str) -> None:
        text = (content or "").strip()
        if not text:
            raise ValidationAppError("Lesson content cannot be empty.")
        if len(text) > self.settings.max_text_length:
            raise ValidationAppError(
                f"Lesson content is too long ({len(text)} characters). "
                f"Maximum allowed is {self.settings.max_text_length}."
            )

    def _validate_language(self, language: str, voice: str | None) -> None:
        langs = {lang.code: lang for lang in self.tts.list_languages()}
        if language not in langs:
            supported = ", ".join(sorted(langs.keys()))
            raise ValidationAppError(f"Unsupported language '{language}'. Supported: {supported}")
        if voice and voice not in langs[language].voices:
            raise ValidationAppError(
                f"Unsupported voice '{voice}' for language '{language}'."
            )
