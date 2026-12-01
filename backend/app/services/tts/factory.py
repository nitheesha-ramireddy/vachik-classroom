from __future__ import annotations

from app.core.config import Settings
from app.services.tts.base import TTSProvider
from app.services.tts.mock import MockTTSProvider
from app.services.tts.spanda import VachikSpandaProvider
from app.services.tts.vachik import VachikProvider


def create_tts_provider(settings: Settings) -> TTSProvider:
    provider = settings.tts_provider.lower().strip()
    if provider == "mock":
        return MockTTSProvider()
    if provider == "vachik":
        # Auto-detect Spanda ONNX models by model id
        if "spanda" in settings.vachik_model_id.lower():
            return VachikSpandaProvider(
                model_id=settings.vachik_model_id,
                cache_dir=settings.vachik_cache_dir,
                device=settings.vachik_device,
            )
        return VachikProvider(
            model_id=settings.vachik_model_id,
            cache_dir=settings.vachik_cache_dir,
            device=settings.vachik_device,
        )
    if provider in {"vachik-spanda", "spanda"}:
        model_id = settings.vachik_model_id
        if not model_id or model_id == "viswamaicoe/vachik-bhava-indic-82M":
            model_id = "viswamaicoe/vachik-spanda-telugu-callcentre-5M"
        return VachikSpandaProvider(
            model_id=model_id,
            cache_dir=settings.vachik_cache_dir,
            device=settings.vachik_device,
        )
    raise ValueError(
        f"Unknown TTS_PROVIDER '{settings.tts_provider}'. "
        "Use 'vachik', 'vachik-spanda', or 'mock'."
    )
