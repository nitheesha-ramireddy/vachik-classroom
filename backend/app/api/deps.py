from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.services.audio_storage import AudioStorage
from app.services.lesson_service import LessonService
from app.services.tts.base import TTSProvider


def get_app_settings() -> Settings:
    return get_settings()


def get_tts_provider(request: Request) -> TTSProvider:
    return request.app.state.tts_provider


def get_audio_storage(request: Request) -> AudioStorage:
    return request.app.state.audio_storage


def get_db(request: Request) -> Generator[Session, None, None]:
    session_factory = request.app.state.session_factory
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


def get_lesson_service(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_app_settings),
    tts: TTSProvider = Depends(get_tts_provider),
    audio_storage: AudioStorage = Depends(get_audio_storage),
) -> LessonService:
    return LessonService(db=db, settings=settings, tts=tts, audio_storage=audio_storage)
