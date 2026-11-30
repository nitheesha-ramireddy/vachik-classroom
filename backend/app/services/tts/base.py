from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class TTSResult:
    audio_bytes: bytes
    duration_seconds: float | None
    sample_rate: int
    format: str = "wav"
    voice: str | None = None
    language: str | None = None


@dataclass
class LanguageInfoData:
    code: str
    name: str
    voices: list[str]


class TTSProvider(Protocol):
    name: str

    def is_available(self) -> bool: ...

    def availability_message(self) -> str | None: ...

    def list_languages(self) -> list[LanguageInfoData]: ...

    def generate(self, text: str, language: str, voice: str | None = None) -> TTSResult: ...
