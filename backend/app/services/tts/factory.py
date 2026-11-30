from __future__ import annotations

from app.core.config import Settings
from app.services.tts.base import TTSProvider
from app.services.tts.mock import MockTTSProvider
from app.services.tts.vachik import VachikProvider


def create_tts_provider(settings: Settings) -> TTSProvider:
    provider = settings.tts_provider.lower().strip()
    if provider == "mock":
        return MockTTSProvider()
    if provider == "vachik":
        return VachikProvider(
            model_id=settings.vachik_model_id,
            cache_dir=settings.vachik_cache_dir,
            device=settings.vachik_device,
        )
    raise ValueError(f"Unknown TTS_PROVIDER '{settings.tts_provider}'. Use 'vachik' or 'mock'.")
