from __future__ import annotations

from app.core.config import Settings
from app.services.tts.base import LanguageInfoData, TTSProvider, TTSResult
from app.services.tts.mock import MockTTSProvider
from app.services.tts.spanda import VachikSpandaProvider
from app.services.tts.spanda_english import VachikSpandaEnglishProvider
from app.services.tts.vachik import VachikProvider


class CompositeSpandaProvider:
    """Routes requests to language-specific Spanda providers."""

    name = "vachik-spanda"

    def __init__(self, providers: dict[str, TTSProvider]):
        self._providers = providers

    def _provider_for(self, language: str) -> TTSProvider:
        p = self._providers.get(language)
        if p is None:
            supported = ", ".join(sorted(self._providers.keys()))
            raise ValueError(f"Unsupported language '{language}'. Supported: {supported}")
        return p

    def is_available(self) -> bool:
        return any(p.is_available() for p in self._providers.values())

    def availability_message(self) -> str | None:
        parts = []
        for lang, p in self._providers.items():
            status = "ready" if p.is_available() else "unavailable"
            parts.append(f"{lang}: {status}")
        return "Spanda providers - " + "; ".join(parts)

    def list_languages(self) -> list[LanguageInfoData]:
        langs: list[LanguageInfoData] = []
        for p in self._providers.values():
            langs.extend(p.list_languages())
        return langs

    def generate(self, text: str, language: str, voice: str | None = None) -> TTSResult:
        return self._provider_for(language).generate(text, language, voice)

    def frame_limit(self, language: str | None = None) -> int | None:
        if language:
            p = self._provider_for(language)
            fn = getattr(p, "frame_limit", None)
            return fn(language) if callable(fn) else None
        limits = []
        for lang, p in self._providers.items():
            fn = getattr(p, "frame_limit", None)
            if callable(fn):
                val = fn(lang)
                if val is not None:
                    limits.append(val)
        return min(limits) if limits else None

    def estimate_frames(self, text: str, language: str, voice: str | None = None) -> int:
        p = self._provider_for(language)
        fn = getattr(p, "estimate_frames", None)
        if callable(fn):
            return int(fn(text, language, voice))
        # Fallback rough estimate
        return max(1, len(text.strip()))


def create_tts_provider(settings: Settings) -> TTSProvider:
    provider = settings.tts_provider.lower().strip()
    if provider == "mock":
        return MockTTSProvider()
    if provider == "vachik":
        # Auto-detect Spanda ONNX models by model id
        if "spanda" in settings.vachik_model_id.lower():
            if "english" in settings.vachik_model_id.lower():
                return VachikSpandaEnglishProvider(
                    model_id=settings.vachik_model_id,
                    cache_dir=settings.vachik_cache_dir,
                    device=settings.vachik_device,
                )
            if "telugu" in settings.vachik_model_id.lower():
                return VachikSpandaProvider(
                    model_id=settings.vachik_model_id,
                    cache_dir=settings.vachik_cache_dir,
                    device=settings.vachik_device,
                )
            return _default_composite(settings)
        return VachikProvider(
            model_id=settings.vachik_model_id,
            cache_dir=settings.vachik_cache_dir,
            device=settings.vachik_device,
        )
    if provider in {"vachik-spanda", "spanda", "vachik-spanda-multi"}:
        return _default_composite(settings)
    if provider in {"vachik-spanda-en", "spanda-en"}:
        return VachikSpandaEnglishProvider(
            model_id=settings.vachik_model_id
            if "english" in settings.vachik_model_id.lower()
            else "viswamaicoe/vachik-spanda-english-5M",
            cache_dir=settings.vachik_cache_dir,
            device=settings.vachik_device,
        )
    if provider in {"vachik-spanda-te", "spanda-te"}:
        return VachikSpandaProvider(
            model_id=settings.vachik_model_id
            if "telugu" in settings.vachik_model_id.lower()
            else "viswamaicoe/vachik-spanda-telugu-callcentre-5M",
            cache_dir=settings.vachik_cache_dir,
            device=settings.vachik_device,
        )
    raise ValueError(
        f"Unknown TTS_PROVIDER '{settings.tts_provider}'. "
        "Use 'vachik', 'vachik-spanda', 'vachik-spanda-en', 'vachik-spanda-te', or 'mock'."
    )


def _default_composite(settings: Settings) -> CompositeSpandaProvider:
    te_id = "viswamaicoe/vachik-spanda-telugu-callcentre-5M"
    en_id = "viswamaicoe/vachik-spanda-english-5M"
    # If user explicitly set a spanda model id, put it in the right slot
    mid = settings.vachik_model_id.lower()
    if "english" in mid:
        en_id = settings.vachik_model_id
    elif "telugu" in mid:
        te_id = settings.vachik_model_id
    return CompositeSpandaProvider(
        providers={
            "te": VachikSpandaProvider(
                model_id=te_id,
                cache_dir=settings.vachik_cache_dir,
                device=settings.vachik_device,
            ),
            "en": VachikSpandaEnglishProvider(
                model_id=en_id,
                cache_dir=settings.vachik_cache_dir,
                device=settings.vachik_device,
            ),
        }
    )
