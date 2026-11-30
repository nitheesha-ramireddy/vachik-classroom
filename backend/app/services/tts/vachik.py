from __future__ import annotations

import io
import os
import threading
import wave
from dataclasses import dataclass
from typing import Any

from app.services.tts.base import LanguageInfoData, TTSResult

BHAVA_LANGUAGES: dict[str, str] = {
    "te": "Telugu",
    "kn": "Kannada",
    "ml": "Malayalam",
    "ta": "Tamil",
    "hi": "Hindi",
    "mr": "Marathi",
    "bn": "Bengali",
    "en": "Indian English",
}

# Fallback voice metadata from Vachik Bhava model card (2026-11-30).
BHAVA_FALLBACK_VOICES: dict[str, list[str]] = {
    "te": ["syspin_te_f", "syspin_te_m", "te_ccF"],
    "kn": ["syspin_kn_f", "syspin_kn_m"],
    "ml": ["itts_ml_f", "itts_ml_m"],
    "ta": ["itts_ta_f", "itts_ta_m"],
    "hi": ["hi_alpha_f", "hi_psi_m"],
    "mr": ["itts_mr_f", "itts_mr_m"],
    "bn": ["rasa_bn_f", "itts_bn_m"],
    "en": ["en_ta_f", "en_te_m", "app_agent_f", "app_agent_m", "en_alpha_f", "en_omega_m"],
}


@dataclass
class _LoadedModel:
    tts: Any
    sample_rate: int
    voices_by_language: dict[str, list[str]]


class VachikProvider:
    name = "vachik"

    def __init__(self, model_id: str, cache_dir: str | None = None, device: str = "cpu"):
        self.model_id = model_id
        self.cache_dir = cache_dir
        self.device = device
        self._lock = threading.Lock()
        self._loaded: _LoadedModel | None = None
        self._load_error: str | None = None

    def _import_vachik(self):
        try:
            import vachik  # type: ignore

            return vachik
        except Exception as e:  # pragma: no cover - depends on env
            raise RuntimeError(
                "The 'vachik' Python package is not installed. "
                "The Vachik model card documents `pip install \"vachik[bhava]\"`, "
                "but the package was not publicly discoverable at integration time. "
                "Install the official Vachik runtime when available, or use "
                "TTS_PROVIDER=mock for deterministic tests."
            ) from e

    def is_available(self) -> bool:
        try:
            self._import_vachik()
            return True
        except Exception as e:
            self._load_error = str(e)
            return False

    def availability_message(self) -> str | None:
        if self.is_available():
            return f"Vachik runtime detected. Model: {self.model_id}"
        return self._load_error

    def _load(self) -> _LoadedModel:
        if self._loaded is not None:
            return self._loaded
        with self._lock:
            if self._loaded is not None:
                return self._loaded
            vachik = self._import_vachik()
            if self.cache_dir:
                os.environ.setdefault("HF_HOME", self.cache_dir)
                os.environ.setdefault("HUGGINGFACE_HUB_CACHE", self.cache_dir)

            # Documented API: vachik.from_pretrained(model_id)
            from_pretrained = getattr(vachik, "from_pretrained", None)
            if from_pretrained is None:
                raise RuntimeError("Installed 'vachik' package does not expose from_pretrained().")

            try:
                tts = from_pretrained(self.model_id)
            except Exception as e:  # pragma: no cover - depends on external model/runtime
                raise RuntimeError(
                    f"Failed to load Vachik model '{self.model_id}'. "
                    "Ensure model files are available, dependencies are installed, "
                    f"and any required HF_TOKEN/hardware is configured. {e}"
                ) from e

            sample_rate = int(getattr(tts, "sample_rate", 24000))
            voices_by_language = self._voices_from_model(tts)
            self._loaded = _LoadedModel(
                tts=tts, sample_rate=sample_rate, voices_by_language=voices_by_language
            )
            return self._loaded

    def _voices_from_model(self, tts: Any) -> dict[str, list[str]]:
        # Try documented/runtime APIs defensively.
        voices_data: Any = None
        for attr in ("voices", "list_voices", "available_voices"):
            val = getattr(tts, attr, None)
            if callable(val):
                try:
                    voices_data = val()
                    break
                except Exception:
                    continue
            elif val is not None:
                voices_data = val
                break

        mapping: dict[str, list[str]] = {k: [] for k in BHAVA_LANGUAGES}
        if isinstance(voices_data, dict):
            # Could be voice->metadata or lang->voices.
            # Heuristic: if values are dicts/lists with lang metadata, normalize.
            for k, v in voices_data.items():
                if isinstance(v, dict):
                    lang = str(v.get("language") or v.get("lang") or "").lower()
                    if lang in mapping:
                        mapping[lang].append(str(k))
                elif isinstance(v, list) and k in mapping:
                    mapping[k].extend([str(x) for x in v])
        elif isinstance(voices_data, list):
            # Unknown shape; ignore and fallback.
            pass

        # If runtime didn't give useful info, use fallback from model card.
        if not any(mapping.values()):
            mapping = {k: list(v) for k, v in BHAVA_FALLBACK_VOICES.items()}

        # Ensure all known languages exist.
        for lang in BHAVA_LANGUAGES:
            mapping.setdefault(lang, [])
        return mapping

    def list_languages(self) -> list[LanguageInfoData]:
        # Do not force model load just to list known Bhava languages in UI.
        try:
            loaded = self._loaded or self._load()
            voices_by_lang = loaded.voices_by_language
        except Exception:
            voices_by_lang = BHAVA_FALLBACK_VOICES
        return [
            LanguageInfoData(code=code, name=name, voices=list(voices_by_lang.get(code, [])))
            for code, name in BHAVA_LANGUAGES.items()
        ]

    def _resolve_voice(
        self, language: str, voice: str | None, voices_by_lang: dict[str, list[str]]
    ) -> str | None:
        voices = voices_by_lang.get(language, [])
        if voice:
            if voice not in voices:
                raise ValueError(f"Unsupported voice '{voice}' for language '{language}'")
            return voice
        return voices[0] if voices else None

    def _to_wav_bytes(self, audio: Any, sample_rate: int) -> bytes:
        try:
            import numpy as np  # type: ignore
        except Exception as e:  # pragma: no cover
            raise RuntimeError("numpy is required for Vachik audio conversion") from e

        arr = np.asarray(audio)
        if arr.ndim > 1:
            arr = arr.reshape(-1)
        # float32 [-1,1] -> int16 PCM
        arr = np.clip(arr, -1.0, 1.0)
        pcm = (arr * 32767.0).astype(np.int16)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sample_rate)
            wf.writeframes(pcm.tobytes())
        return buf.getvalue()

    def generate(self, text: str, language: str, voice: str | None = None) -> TTSResult:
        if language not in BHAVA_LANGUAGES:
            raise ValueError(f"Unsupported language: {language}")
        loaded = self._load()
        selected_voice = self._resolve_voice(language, voice, loaded.voices_by_language)

        tts = loaded.tts
        try:
            # Documented: audio = tts("...", voice="...")
            audio = tts(text, voice=selected_voice) if selected_voice else tts(text)
        except TypeError:
            # Some runtimes may use different kwarg names.
            audio = tts(text)
        except Exception as e:  # pragma: no cover - depends on runtime/model
            raise RuntimeError(f"Vachik inference failed: {e}") from e

        wav_bytes = self._to_wav_bytes(audio, loaded.sample_rate)
        duration_seconds = None
        try:
            import numpy as np  # type: ignore

            arr = np.asarray(audio).reshape(-1)
            duration_seconds = float(len(arr) / loaded.sample_rate) if loaded.sample_rate else None
        except Exception:
            duration_seconds = None

        return TTSResult(
            audio_bytes=wav_bytes,
            duration_seconds=duration_seconds,
            sample_rate=loaded.sample_rate,
            format="wav",
            voice=selected_voice,
            language=language,
        )
