from __future__ import annotations

import io
import math
import wave

from app.services.tts.base import LanguageInfoData, TTSResult

LANGUAGES = [
    LanguageInfoData(code="te", name="Telugu", voices=["syspin_te_f", "syspin_te_m"]),
    LanguageInfoData(code="kn", name="Kannada", voices=["syspin_kn_f", "syspin_kn_m"]),
    LanguageInfoData(code="ml", name="Malayalam", voices=["itts_ml_f", "itts_ml_m"]),
    LanguageInfoData(code="ta", name="Tamil", voices=["itts_ta_f", "itts_ta_m"]),
    LanguageInfoData(code="hi", name="Hindi", voices=["hi_alpha_f", "hi_psi_m"]),
    LanguageInfoData(code="mr", name="Marathi", voices=["itts_mr_f", "itts_mr_m"]),
    LanguageInfoData(code="bn", name="Bengali", voices=["rasa_bn_f", "itts_bn_m"]),
    LanguageInfoData(code="en", name="Indian English", voices=["en_ta_f", "en_te_m"]),
]


class MockTTSProvider:
    name = "mock"

    def is_available(self) -> bool:
        return True

    def availability_message(self) -> str | None:
        return "Deterministic mock TTS provider for tests and local development."

    def list_languages(self) -> list[LanguageInfoData]:
        return LANGUAGES

    def frame_limit(self, language: str | None = None) -> int | None:
        return None

    def estimate_frames(self, text: str, language: str, voice: str | None = None) -> int:
        # Rough deterministic estimate for tests; mock has no real frame limit.
        return max(1, len(text.strip()))

    def generate(self, text: str, language: str, voice: str | None = None) -> TTSResult:
        lang = next((item for item in LANGUAGES if item.code == language), None)
        if lang is None:
            raise ValueError(f"Unsupported language: {language}")
        selected_voice = voice or (lang.voices[0] if lang.voices else None)
        if selected_voice and selected_voice not in lang.voices:
            raise ValueError(f"Unsupported voice '{selected_voice}' for language '{language}'")

        sample_rate = 24000
        duration = max(0.2, min(3.0, len(text) / 40))
        n_samples = int(sample_rate * duration)
        freq = 220.0
        amplitude = 12000
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            frames = bytearray()
            for i in range(n_samples):
                value = int(amplitude * math.sin(2 * math.pi * freq * (i / sample_rate)))
                frames += int(value).to_bytes(2, byteorder="little", signed=True)
            wf.writeframes(bytes(frames))
        return TTSResult(
            audio_bytes=buf.getvalue(),
            duration_seconds=duration,
            sample_rate=sample_rate,
            format="wav",
            voice=selected_voice,
            language=language,
        )
