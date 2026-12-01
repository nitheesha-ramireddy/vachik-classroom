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
        self._validate_content(payload.content, payload.language)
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
        self._validate_language(lesson.language, selected_voice)
        self._validate_content(lesson.content, lesson.language)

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

    def _validate_content(self, content: str, language: str | None = None) -> None:
        text = (content or "").strip()
        if not text:
            raise ValidationAppError("Lesson content cannot be empty.")
        if len(text) > self.settings.max_text_length:
            raise ValidationAppError(
                f"Lesson content is too long ({len(text)} characters). "
                f"Maximum allowed is {self.settings.max_text_length}."
            )
        if language:
            self._validate_content_for_language(text, language)

    def _validate_content_for_language(self, text: str, language: str) -> None:
        import re

        if language == "te":
            # Telugu Spanda accepts Telugu script; be explicit and actionable.
            latin = re.findall(r"[A-Za-z]", text)
            digits = re.findall(r"[0-9]", text)
            if latin:
                sample = "".join(dict.fromkeys(latin))[:12]
                raise ValidationAppError(
                    "Telugu speech is selected, but the content contains Latin/English letters "
                    f"({sample}...). Vachik Spanda Telugu supports Telugu script only and does not "
                    "translate English content. Please provide Telugu text, or switch the lesson "
                    "language to English."
                )
            if digits:
                raise ValidationAppError(
                    "Telugu speech is selected, but the content contains digits. Please write "
                    "numbers as Telugu words (for example, 5 as ఐదు) before generating audio."
                )
            unsupported = re.findall(r"[^\s\u0C00-\u0C7F.,!?;:()\"'“”‘’\-–—…]", text)
            if unsupported:
                sample = "".join(dict.fromkeys(unsupported))[:10]
                raise ValidationAppError(
                    f"Telugu speech contains unsupported characters ({sample}). "
                    "Please use Telugu script and common punctuation."
                )
        elif language == "en":
            # English Spanda currently has no number normalization.
            digits = re.findall(r"[0-9]", text)
            if digits:
                raise ValidationAppError(
                    "English speech is selected, but the content contains digits. Please write "
                    "numbers as words (for example, 5 as five) before generating audio."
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
