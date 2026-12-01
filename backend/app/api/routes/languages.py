from fastapi import APIRouter, Depends

from app.api.deps import get_app_settings, get_tts_provider
from app.core.config import Settings
from app.schemas.generation import ContentLimits, LanguageInfo, LanguagesResponse, UploadLimit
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
    limits = ContentLimits(
        max_text_length=settings.max_text_length,
        max_extracted_text_length=settings.max_extracted_text_length,
        upload_limits=[
            UploadLimit(ext=".txt", max_bytes=settings.max_upload_txt_bytes, label="TXT"),
            UploadLimit(ext=".docx", max_bytes=settings.max_upload_docx_bytes, label="DOCX"),
            UploadLimit(ext=".pdf", max_bytes=settings.max_upload_pdf_bytes, label="PDF"),
            UploadLimit(ext=".pptx", max_bytes=settings.max_upload_pptx_bytes, label="PPTX"),
        ],
    )
    return LanguagesResponse(
        items=items,
        default_model_id=settings.vachik_model_id,
        provider=tts.name,
        provider_available=tts.is_available(),
        provider_message=tts.availability_message(),
        limits=limits,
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
