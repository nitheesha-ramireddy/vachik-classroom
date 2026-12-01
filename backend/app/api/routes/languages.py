from fastapi import APIRouter, Depends

from app.api.deps import get_app_settings, get_tts_provider
from app.core.config import Settings
from app.schemas.generation import LanguageInfo, LanguagesResponse
from app.services.tts.base import TTSProvider

router = APIRouter()


@router.get("/languages", response_model=LanguagesResponse)
def list_languages(
    settings: Settings = Depends(get_app_settings),
    tts: TTSProvider = Depends(get_tts_provider),
):
    items = [
        LanguageInfo(code=lang.code, name=lang.name, voices=lang.voices)
        for lang in tts.list_languages()
    ]
    return LanguagesResponse(
        items=items,
        default_model_id=settings.vachik_model_id,
        provider=tts.name,
        provider_available=tts.is_available(),
        provider_message=tts.availability_message(),
    )


@router.get("/voices")
def list_voices(
    tts: TTSProvider = Depends(get_tts_provider),
):
    voices = []
    for lang in tts.list_languages():
        for voice in lang.voices:
            voices.append({"id": voice, "language": lang.code, "language_name": lang.name})
    return {"items": voices, "total": len(voices)}
