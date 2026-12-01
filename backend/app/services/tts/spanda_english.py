from __future__ import annotations

import io
import json
import math
import re
import threading
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services.tts.base import LanguageInfoData, TTSResult

# Vachik Spanda English 5M - official ONNX model.
# Same PiVo/FARGAN Spanda architecture as Telugu; different G2P/frontend.

SPANDA_EN_LANGUAGES: dict[str, str] = {"en": "English"}
SPANDA_EN_VOICES: dict[str, list[str]] = {"en": ["synth_en_kk"]}


class SpandaEnglishTextError(ValueError):
    pass


@dataclass
class _LoadedSpandaEn:
    sessions: dict[str, Any]
    config: dict[str, Any]
    phone_table: dict[str, int]
    sample_rate: int
    voice_name: str


# Espeak IPA -> model phone tokens. Model uses en_* prefix for English-specific phones.
ESPEAK_MAP: dict[str, str] = {
    # vowels
    "ə": "en_ə",
    "ɪ": "en_ɪ",
    "ɛ": "en_ɛ",
    "æ": "en_æ",
    "ʌ": "en_ʌ",
    "ɔ": "en_ɔ",
    "ɑ": "en_ɑ",
    "ɒ": "en_ɑ",
    "ʊ": "en_ʊ",
    "ɜ": "en_ɜ",
    "ɐ": "en_ɐ",
    "ᵻ": "en_ᵻ",
    "ɚ": "en_ə",  # approximate; will be followed by r in some outputs
    "ɝ": "en_ɜ",
    # long vowels / diphthongs (espeak may give with length or as diphthong)
    "iː": "ii",
    "uː": "uu",
    "eː": "ee",
    "oː": "oo",
    "ɑː": "en_ɑ",
    "ɔː": "en_ɔ",
    "ɜː": "en_ɜ",
    "oʊ": "en_O",
    "əʊ": "en_O",
    "eɪ": "en_A",
    "aɪ": "en_I",
    "aʊ": "en_W",
    "ɔɪ": "en_Y",
    # consonants
    "p": "p",
    "b": "b",
    "t": "t",
    "d": "d",
    "k": "k",
    "g": "g",
    "f": "f",
    "v": "en_v",
    "θ": "en_θ",
    "ð": "en_ð",
    "s": "s",
    "z": "z",
    "ʃ": "sh",
    "ʒ": "en_ʒ",
    "h": "h",
    "m": "m",
    "n": "n",
    "ŋ": "ng",
    "l": "l",
    "ɹ": "en_ɹ",
    "r": "en_ɹ",
    "w": "w",
    "j": "y",
    "tʃ": "en_T",
    "dʒ": "j",
    # stress / markers
    "ˈ": "en_ˈ",
    "ˌ": "en_ˌ",
    # punctuation mapping will be handled separately
}

# Some espeak outputs use combining chars or alternatives
NORMALIZE_IPA = {
    "ɡ": "g",
    "ɫ": "l",
    "ɾ": "t",
    "ʔ": "",
    "ː": "ː",  # keep for length handling
}


class VachikSpandaEnglishProvider:
    name = "vachik-spanda-en"

    def __init__(self, model_id: str, cache_dir: str | None = None, device: str = "cpu"):
        self.model_id = model_id
        self.cache_dir = cache_dir
        self.device = device
        self._lock = threading.Lock()
        self._loaded: _LoadedSpandaEn | None = None
        self._load_error: str | None = None

    def _model_dir(self) -> Path:
        p = Path(self.model_id)
        if p.exists() and p.is_dir():
            return p
        base = Path(self.cache_dir) if self.cache_dir else Path("./models")
        name = self.model_id.split("/")[-1]
        candidates = [base / name, base / self.model_id.replace("/", "--")]
        for c in candidates:
            if c.exists() and c.is_dir():
                return c
        return base / name

    def _ensure_files(self) -> Path:
        model_dir = self._model_dir()
        required = [
            "config.json",
            "tokenizer.json",
            "encoder.onnx",
            "decoder.onnx",
            "conditioning.onnx",
            "vocoder_step.onnx",
        ]
        if all((model_dir / f).exists() for f in required):
            return model_dir
        if "/" in self.model_id and not Path(self.model_id).exists():
            try:
                from huggingface_hub import hf_hub_download
            except Exception as e:
                raise RuntimeError(
                    f"Model files missing in {model_dir} and huggingface_hub unavailable: {e}"
                ) from e
            model_dir.mkdir(parents=True, exist_ok=True)
            for f in required:
                if not (model_dir / f).exists():
                    hf_hub_download(repo_id=self.model_id, filename=f, local_dir=str(model_dir))
            return model_dir
        missing = [f for f in required if not (model_dir / f).exists()]
        raise RuntimeError(f"Missing Spanda English model files in {model_dir}: {missing}")

    def is_available(self) -> bool:
        try:
            import numpy  # noqa: F401
            import onnxruntime  # noqa: F401

            self._ensure_files()
            return True
        except Exception as e:
            self._load_error = str(e)
            return False

    def availability_message(self) -> str | None:
        if self.is_available():
            return f"Vachik Spanda English ONNX runtime ready. Model: {self.model_id}"
        return self._load_error

    def list_languages(self) -> list[LanguageInfoData]:
        return [
            LanguageInfoData(code=code, name=name, voices=list(SPANDA_EN_VOICES.get(code, [])))
            for code, name in SPANDA_EN_LANGUAGES.items()
        ]

    def _load(self) -> _LoadedSpandaEn:
        if self._loaded is not None:
            return self._loaded
        with self._lock:
            if self._loaded is not None:
                return self._loaded
            try:
                import onnxruntime as ort
            except Exception as e:
                raise RuntimeError("onnxruntime is required for Vachik Spanda models") from e
            model_dir = self._ensure_files()
            with (model_dir / "config.json").open(encoding="utf-8") as f:
                cfg = json.load(f)
            if cfg.get("model_type") != "vachik-spanda":
                raise RuntimeError(f"Unexpected model_type: {cfg.get('model_type')}")
            with (model_dir / "tokenizer.json").open(encoding="utf-8") as f:
                tok = json.load(f)
            if tok.get("type") != "vachik-phones":
                raise RuntimeError("Unsupported Spanda tokenizer type")
            phone_table = {p: i for i, p in enumerate(tok["phones"])}
            opts = ort.SessionOptions()
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            opts.intra_op_num_threads = max(1, min(4, (os_cpu_count() or 1)))
            opts.inter_op_num_threads = 1
            sessions = {}
            for name in ("encoder", "decoder", "conditioning", "vocoder_step"):
                sessions[name] = ort.InferenceSession(
                    str(model_dir / f"{name}.onnx"),
                    sess_options=opts,
                    providers=["CPUExecutionProvider"],
                )
            sample_rate = int(cfg.get("sample_rate", 16000))
            voices = cfg.get("voices") or ["synth_en_kk"]
            self._loaded = _LoadedSpandaEn(
                sessions=sessions,
                config=cfg,
                phone_table=phone_table,
                sample_rate=sample_rate,
                voice_name=str(voices[0]),
            )
            return self._loaded

    # ---- phonemizer ----
    def _validate_text(self, text: str) -> str:
        if not isinstance(text, str) or not text.strip():
            raise SpandaEnglishTextError("Text must be a non-empty English sentence.")
        from app.services.text_normalization import normalize_numbers

        text = normalize_numbers(text, "en")
        # Allow basic Latin, punctuation, spaces
        if re.search(r"[^\x00-\x7F]", text):
            # allow some common unicode punctuation
            cleaned = text
            for ch in "“”‘’—–…":
                cleaned = cleaned.replace(ch, " ")
            if re.search(r"[^\x00-\x7F]", cleaned):
                raise SpandaEnglishTextError(
                    "This Vachik Spanda English model supports English text only. "
                    "Unsupported non-English characters found."
                )
        return text

    def _phonemize_espeak(self, text: str) -> str:
        try:
            from phonemizer.backend import EspeakBackend
            from phonemizer.separator import Separator
        except Exception as e:
            raise RuntimeError(
                "phonemizer is required for English Spanda inference. "
                "Install it and ensure espeak-ng is available."
            ) from e
        backend = EspeakBackend("en-us", with_stress=True)
        ph = backend.phonemize(
            [text],
            separator=Separator(phone=" ", word=" _ ", syllable=""),
            strip=True,
            njobs=1,
        )[0]
        return ph

    def _map_phone(self, ph: str, phone_table: dict[str, int]) -> list[int]:
        # Normalize
        ph = NORMALIZE_IPA.get(ph, ph)
        if not ph:
            return []
        # direct map
        if ph in ESPEAK_MAP:
            token = ESPEAK_MAP[ph]
            if token in phone_table:
                return [phone_table[token]]
        # try en_ prefixed
        en_tok = f"en_{ph}"
        if en_tok in phone_table:
            return [phone_table[en_tok]]
        # try base
        if ph in phone_table:
            return [phone_table[ph]]
        # length marker: try to lengthen previous? ignore
        if ph == "ː":
            return []
        # unknown: skip silently? better skip to avoid crash; could log
        return []

    def _phonemize(self, text: str, phone_table: dict[str, int]) -> list[int]:
        text = self._validate_text(text)
        # Normalize punctuation
        text = text.replace("—", ",").replace("–", ",").replace("…", ".")
        text = text.replace(""", '"').replace(""", '"').replace("'", "'").replace("'", "'")
        ipa = self._phonemize_espeak(text)
        out: list[int] = []
        # split by whitespace, _ is word boundary marker
        for raw in ipa.split():
            if raw == "_":
                if out and out[-1] != phone_table.get("_", -1):
                    idx = phone_table.get("_")
                    if idx is not None:
                        out.append(idx)
                continue
            # handle punctuation tokens if any
            if raw in {",", ".", "?", "!"}:
                punct_map = {",": 4, ".": 5, "?": 6, "!": 7}
                if out and out[-1] == phone_table.get("_"):
                    out.pop()
                out.append(punct_map[raw])
                continue
            # some tokens may be combined like 'tʃ'
            # try longest match
            i = 0
            while i < len(raw):
                matched = False
                for ln in (3, 2, 1):
                    part = raw[i : i + ln]
                    ids = self._map_phone(part, phone_table)
                    if ids:
                        out.extend(ids)
                        i += ln
                        matched = True
                        break
                if not matched:
                    # try stripping stress marks already mapped
                    ch = raw[i]
                    if ch in "ˈˌ":
                        tok = ESPEAK_MAP.get(ch)
                        if tok and tok in phone_table:
                            out.append(phone_table[tok])
                    i += 1
        while out and phone_table.get("_") is not None and out and out[-1] == phone_table["_"]:
            out.pop()
        bos = phone_table.get("<bos>")
        eos = phone_table.get("<eos>")
        if bos is None or eos is None:
            raise RuntimeError("Tokenizer missing BOS/EOS tokens")
        return [bos, *out, eos]

    # ---- synthesis (same Spanda ONNX pipeline) ----
    def _durations(self, log_durations: Any, tokens: Any, cfg: dict[str, Any]) -> Any:
        import numpy as np

        maximum = int(cfg["max_token_frames"])
        pause_floor = int(cfg.get("pause_floor", 5))
        max_log = math.log1p(maximum)
        durations = np.zeros(len(tokens), dtype=np.int64)
        for i, (raw, tok) in enumerate(zip(log_durations, tokens, strict=False)):
            value = float(np.clip(raw, 0.0, max_log))
            frames = int(round(math.expm1(value)))
            frames = max(0, min(maximum, frames))
            t = int(tok)
            if 1 <= t <= 7:
                frames = max(frames, pause_floor)
            if t <= 2:
                frames = 0
            elif t >= 8:
                frames = max(frames, 1)
            durations[i] = frames
        return durations

    def _phase_features(self, durations: Any, maximum: int) -> Any:
        import numpy as np

        total = int(durations.sum())
        if total == 0:
            return np.zeros((0, 4), dtype=np.float32)
        starts = np.zeros(total, dtype=np.int32)
        counts = np.zeros(total, dtype=np.int32)
        index = 0
        for dur in durations:
            d = int(dur)
            for offset in range(d):
                starts[index] = index - offset
                counts[index] = d
                index += 1
        frac = (np.arange(total) - starts + 0.5) / np.maximum(counts, 1)
        return np.stack(
            (
                2.0 * frac - 1.0,
                np.sin(np.pi * frac),
                np.cos(np.pi * frac),
                np.log1p(counts) / math.log1p(maximum),
            ),
            axis=1,
        ).astype(np.float32)

    def _periods(self, features: Any) -> Any:
        import numpy as np

        log_pitch = np.clip(features[:, :, 18], -10.0, 10.0)
        period = 256.0 / np.power(2.0, log_pitch + 1.5)
        return np.clip(np.round(period), 32, 255).astype(np.int64)

    def _deemphasis(self, samples: Any, prev: float, coef: float) -> tuple[Any, float]:
        import numpy as np

        out = np.empty_like(samples)
        state = prev
        for i, s in enumerate(samples):
            state = float(s) + coef * state
            out[i] = state
        return out, state

    def frame_limit(self, language: str | None = None) -> int:
        loaded = self._load()
        return int(loaded.config["architecture"]["max_utterance_frames"])

    def estimate_frames(self, text: str, language: str = "en", voice: str | None = None) -> int:
        loaded = self._load()
        frames, _, _, _ = self._prepare(text, loaded)
        return frames

    def _prepare(self, text: str, loaded: _LoadedSpandaEn):
        import numpy as np

        cfg = loaded.config
        arch = cfg["architecture"]
        phone_ids = self._phonemize(text, loaded.phone_table)
        if len(phone_ids) <= 2:
            raise SpandaEnglishTextError("Could not phonemize the provided English text.")
        tokens = np.array([phone_ids], dtype=np.int64)

        enc, log_durations = loaded.sessions["encoder"].run(
            None,
            {
                "tokens": tokens,
                "voice": np.array([0], dtype=np.int64),
                "lengths": np.array([tokens.shape[1]], dtype=np.int64),
            },
        )
        durations = self._durations(log_durations[0], tokens[0], arch)
        frames = int(durations.sum())
        return frames, durations, enc, tokens

    def _synthesize(self, loaded: _LoadedSpandaEn, text: str) -> tuple[Any, int]:
        import numpy as np

        cfg = loaded.config
        arch = cfg["architecture"]
        frames, durations, enc, _tokens = self._prepare(text, loaded)
        if frames == 0:
            raise RuntimeError("The model produced no speech frames.")
        if frames > int(arch["max_utterance_frames"]):
            limit = arch["max_utterance_frames"]
            raise SpandaEnglishTextError(
                f"Text is too long for this model ({frames} frames; limit {limit})."
            )

        width = int(arch["width"])
        expanded = np.zeros((1, frames, width + 4), dtype=np.float32)
        cursor = 0
        for i, d in enumerate(durations):
            dd = int(d)
            if dd:
                expanded[0, cursor : cursor + dd, :width] = enc[0, i]
                cursor += dd
        expanded[0, :, width:] = self._phase_features(durations, int(arch["max_token_frames"]))

        heads = int(arch["kv_heads"])
        head_dim = width // int(arch["heads"])
        layers = int(arch["decoder_layers"])
        empty = np.zeros((1, heads, 0, head_dim), dtype=np.float32)
        cache = {f"{k}{layer}": empty for layer in range(layers) for k in ("key", "value")}
        features = np.zeros((frames, int(arch["feature_dim"])), dtype=np.float32)
        chunk = 16
        for pos in range(0, frames, chunk):
            size = min(chunk, frames - pos)
            outs = loaded.sessions["decoder"].run(
                None,
                {
                    "expanded": expanded[:, pos : pos + size],
                    "position": np.array(pos, dtype=np.int64),
                    **cache,
                },
            )
            features[pos : pos + size] = outs[0][0]
            cache = {
                f"{kind}{layer}": outs[1 + 2 * layer + kind_index]
                for layer in range(layers)
                for kind_index, kind in enumerate(("key", "value"))
            }

        state = {
            name: np.zeros((1, sz), dtype=np.float32)
            for name, sz in (
                ("memory", 256),
                ("gru1", 160),
                ("gru2", 128),
                ("gru3", 128),
                ("frame_state", 164),
            )
        }
        pcm = np.zeros(frames * 160, dtype=np.float32)
        de_state = 0.0
        deemph = float(cfg.get("deemphasis_coef", 0.85))
        for fi in range(frames):
            ctx = np.stack(
                (
                    features[max(0, fi - 1)],
                    features[fi],
                    features[min(frames - 1, fi + 1)],
                )
            )[None].astype(np.float32)
            periods = self._periods(ctx)
            cond = loaded.sessions["conditioning"].run(None, {"features": ctx, "periods": periods})[
                0
            ]
            subframes = []
            for sub in range(4):
                res = loaded.sessions["vocoder_step"].run(
                    None,
                    {
                        "conditioning": cond[:, 0, sub * 80 : (sub + 1) * 80],
                        "period": periods[:, 1],
                        **state,
                    },
                )
                state = dict(
                    zip(
                        ("memory", "gru1", "gru2", "gru3", "frame_state"),
                        res[1:],
                        strict=True,
                    )
                )
                subframes.append(res[0][0])
            out, de_state = self._deemphasis(np.concatenate(subframes), de_state, deemph)
            pcm[fi * 160 : (fi + 1) * 160] = out

        peak = float(np.max(np.abs(pcm))) if len(pcm) else 0.0
        rms = float(np.sqrt(np.mean(np.square(pcm)))) if len(pcm) else 0.0
        if not np.isfinite(pcm).all() or peak < 1e-4 or rms < 1e-5:
            raise RuntimeError("Generated audio is silent or invalid.")
        pcm = np.clip(pcm, -1.0, 1.0)
        return pcm, loaded.sample_rate

    def _to_wav_bytes(self, audio: Any, sample_rate: int) -> bytes:
        import numpy as np

        arr = np.asarray(audio).reshape(-1)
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
        if language not in SPANDA_EN_LANGUAGES:
            raise ValueError(
                f"Unsupported language '{language}' for Vachik Spanda English model. "
                "This model supports English (en) only."
            )
        selected_voice = voice or SPANDA_EN_VOICES["en"][0]
        if selected_voice not in SPANDA_EN_VOICES["en"]:
            raise ValueError(f"Unsupported voice '{selected_voice}' for language '{language}'")
        loaded = self._load()
        try:
            pcm, sr = self._synthesize(loaded, text)
        except SpandaEnglishTextError:
            raise
        except ValueError:
            raise
        except Exception as e:
            raise RuntimeError(f"Vachik Spanda English inference failed: {e}") from e
        wav = self._to_wav_bytes(pcm, sr)
        duration = float(len(pcm) / sr) if sr else None
        return TTSResult(
            audio_bytes=wav,
            duration_seconds=duration,
            sample_rate=sr,
            format="wav",
            voice=selected_voice,
            language=language,
        )


def os_cpu_count() -> int | None:
    try:
        import os

        return os.cpu_count()
    except Exception:
        return None
