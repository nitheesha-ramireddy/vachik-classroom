from __future__ import annotations

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.deps import get_app_settings, get_audio_storage, get_tts_provider
from app.core.config import Settings
from app.core.exceptions import NotFoundError, TTSGenerationError, ValidationAppError
from app.services.audio_storage import AudioStorage
from app.services.tts.base import TTSProvider

router = APIRouter()


def _validate_text_for_language(text: str, language: str) -> None:
    if language == "te":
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
        if re.search(r"[0-9]", text):
            raise ValidationAppError(
                "English speech is selected, but the content contains digits. Please write "
                "numbers as words (for example, 5 as five) before generating audio."
            )


class TTSGenerateRequest(BaseModel):
    text: str = Field(min_length=1)
    language: str = Field(min_length=1, max_length=32)
    voice: str | None = Field(default=None, max_length=64)


class TTSGenerateResponse(BaseModel):
    audio_id: str
    audio_url: str
    download_url: str
    duration_seconds: float | None
    sample_rate: int
    format: str
    language: str
    voice: str | None
    provider: str


@router.post("/tts/generate", response_model=TTSGenerateResponse)
def generate_tts(
    payload: TTSGenerateRequest,
    settings: Settings = Depends(get_app_settings),
    tts: TTSProvider = Depends(get_tts_provider),
    storage: AudioStorage = Depends(get_audio_storage),
):
    text = payload.text.strip()
    if not text:
        raise ValidationAppError("Text cannot be empty.")
    if len(text) > settings.max_text_length:
        raise ValidationAppError(
            f"Text is too long ({len(text)} characters). "
            f"Maximum allowed is {settings.max_text_length}."
        )

    _validate_text_for_language(text, payload.language)

    langs = {lang.code: lang for lang in tts.list_languages()}
    if payload.language not in langs:
        supported = ", ".join(sorted(langs.keys()))
        raise ValidationAppError(
            f"Unsupported language '{payload.language}'. Supported: {supported}"
        )
    if payload.voice and payload.voice not in langs[payload.language].voices:
        raise ValidationAppError(
            f"Unsupported voice '{payload.voice}' for language '{payload.language}'."
        )

    try:
        result = tts.generate(text, payload.language, payload.voice)
    except ValueError as e:
        raise ValidationAppError(str(e)) from e
    except Exception as e:
        raise TTSGenerationError(str(e)) from e

    audio_id = f"tts-{uuid.uuid4().hex}.{result.format or 'wav'}"
    # Save using audio storage with the generated audio_id name.
    path = storage.path_for(audio_id)
    path.write_bytes(result.audio_bytes)

    return TTSGenerateResponse(
        audio_id=audio_id,
        audio_url=f"/api/tts/audio/{audio_id}",
        download_url=f"/api/tts/audio/{audio_id}?download=1",
        duration_seconds=result.duration_seconds,
        sample_rate=result.sample_rate,
        format=result.format or "wav",
        language=result.language or payload.language,
        voice=result.voice or payload.voice,
        provider=tts.name,
    )


@router.get("/tts/audio/{audio_id}")
def get_tts_audio(
    audio_id: str,
    download: int = 0,
    storage: AudioStorage = Depends(get_audio_storage),
):
    # Prevent path traversal
    safe_name = Path(audio_id).name
    if safe_name != audio_id or not safe_name.endswith(".wav"):
        raise NotFoundError("Audio not found")
    path = storage.path_for(safe_name)
    if not path.exists():
        raise NotFoundError("Audio not found")
    filename = safe_name if download else safe_name
    return FileResponse(
        path,
        media_type="audio/wav",
        filename=filename,
        content_disposition_type="attachment" if download else "inline",
    )
