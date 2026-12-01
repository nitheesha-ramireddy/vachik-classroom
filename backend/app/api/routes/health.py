from fastapi import APIRouter, Depends

from app.api.deps import get_app_settings, get_tts_provider
from app.core.config import Settings
from app.services.tts.base import TTSProvider

router = APIRouter()


@router.get("/health")
def health(
    settings: Settings = Depends(get_app_settings),
    tts: TTSProvider = Depends(get_tts_provider),
):
    available = tts.is_available()
    return {
        "status": "ok",
        "app": settings.app_name,
        "environment": settings.app_env,
        "tts_provider": tts.name,
        "tts_available": available,
        "model_id": settings.vachik_model_id,
        "model_loaded": bool(getattr(tts, "_loaded", None)) if tts.name == "vachik" else available,
        "message": tts.availability_message(),
    }
