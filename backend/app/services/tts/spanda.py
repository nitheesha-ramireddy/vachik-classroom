from __future__ import annotations

import io
import json
import math
import threading
import wave
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.services.tts.base import LanguageInfoData, TTSResult

# Spanda Telugu call-centre 5M (official Vachik ONNX model).
# Runtime approach adapted from public PiVo/FARGAN Spanda architecture and the
# Swecha krishivaani reference integration (direct ONNX Runtime inference).

SPANDA_LANGUAGES: dict[str, str] = {"te": "Telugu"}
SPANDA_VOICES: dict[str, list[str]] = {"te": ["synth_te_ccF"]}

VOWELS = {
    "అ": "a",
    "ఆ": "aa",
    "ఇ": "i",
    "ఈ": "ii",
    "ఉ": "u",
    "ఊ": "uu",
    "ఎ": "e",
    "ఏ": "ee",
    "ఐ": "ai",
    "ఒ": "o",
    "ఓ": "oo",
    "ఔ": "au",
    "ఋ": "rr",
    "ౠ": "rrh",
}
SIGNS = {
    "ా": "aa",
    "ి": "i",
    "ీ": "ii",
    "ు": "u",
    "ూ": "uu",
    "ె": "e",
    "ే": "ee",
    "ై": "ai",
    "ొ": "o",
    "ో": "oo",
    "ౌ": "au",
    "ృ": "rx",
    "ౄ": "rrh",
}
CONSONANTS = {
    "క": "k",
    "ఖ": "kh",
    "గ": "g",
    "ఘ": "gh",
    "ఙ": "ng",
    "చ": "c",
    "ఛ": "ch",
    "జ": "j",
    "ఝ": "jh",
    "ఞ": "nj",
    "ట": "tx",
    "ఠ": "txh",
    "డ": "dx",
    "ఢ": "dxh",
    "ణ": "nx",
    "త": "t",
    "థ": "th",
    "ద": "d",
    "ధ": "dh",
    "న": "n",
    "ప": "p",
    "ఫ": "ph",
    "బ": "b",
    "భ": "bh",
    "మ": "m",
    "య": "y",
    "ర": "r",
    "ల": "l",
    "ళ": "lx",
    "వ": "w",
    "శ": "sh",
    "ష": "sx",
    "స": "s",
    "హ": "h",
}
PUNCTUATION = {",": 4, ".": 5, "?": 6, "!": 7}
TELUGU_BLOCK = set("".join([chr(c) for c in range(0x0C00, 0x0C80)]))


class SpandaTextError(ValueError):
    pass


@dataclass
class _LoadedSpanda:
    sessions: dict[str, Any]
    config: dict[str, Any]
    phone_table: dict[str, int]
    sample_rate: int
    voice_name: str


class VachikSpandaProvider:
    name = "vachik-spanda"

    def __init__(self, model_id: str, cache_dir: str | None = None, device: str = "cpu"):
        self.model_id = model_id
        self.cache_dir = cache_dir
        self.device = device
        self._lock = threading.Lock()
        self._loaded: _LoadedSpanda | None = None
        self._load_error: str | None = None

    def _model_dir(self) -> Path:
        # Allow local dir path as model_id
        p = Path(self.model_id)
        if p.exists() and p.is_dir():
            return p
        base = Path(self.cache_dir) if self.cache_dir else Path("./models")
        # Common local layouts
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
        # Try to download from HF if model_id looks like repo id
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
        raise RuntimeError(f"Missing Spanda model files in {model_dir}: {missing}")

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
            return f"Vachik Spanda ONNX runtime ready. Model: {self.model_id}"
        return self._load_error

    def list_languages(self) -> list[LanguageInfoData]:
        return [
            LanguageInfoData(code=code, name=name, voices=list(SPANDA_VOICES.get(code, [])))
            for code, name in SPANDA_LANGUAGES.items()
        ]

    def _load(self) -> _LoadedSpanda:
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
            voices = cfg.get("voices") or ["synth_te_ccF"]
            self._loaded = _LoadedSpanda(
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
            raise SpandaTextError("Text must be a non-empty Telugu sentence.")
        from app.services.text_normalization import normalize_numbers

        text = normalize_numbers(text, "te")
        if any(("A" <= c <= "Z") or ("a" <= c <= "z") for c in text):
            raise SpandaTextError(
                "This Vachik Spanda Telugu model accepts Telugu script only. "
                "Avoid Latin letters. English text cannot be spoken by this Telugu-only model."
            )
        if not any("\u0c00" <= c <= "\u0c7f" for c in text):
            raise SpandaTextError("Text must contain Telugu script for this model.")
        return text

    def _anusvara(self, next_char: str) -> str:
        if next_char in {"క", "ఖ", "గ", "ఘ", "ఙ"}:
            return "ng"
        if next_char in {"చ", "ఛ", "జ", "ఝ", "ఞ"}:
            return "nj"
        if next_char in {"ట", "ఠ", "డ", "ఢ", "ణ", "త", "థ", "ద", "ధ", "న"}:
            return "n"
        return "m"

    def _phonemize(self, text: str, phone_table: dict[str, int]) -> list[int]:
        text = self._validate_text(text)
        clean = "".join(c for c in text if c not in "\u200c\u200d\u200b")
        out: list[int] = []

        def word_boundary() -> None:
            if out and out[-1] != phone_table["_"]:
                out.append(phone_table["_"])

        i = 0
        while i < len(clean):
            ch = clean[i]
            if ch in PUNCTUATION:
                if out and out[-1] == phone_table["_"]:
                    out.pop()
                out.append(PUNCTUATION[ch])
                i += 1
                if i < len(clean) and not clean[i].isspace():
                    word_boundary()
                continue
            if ch.isspace():
                word_boundary()
                i += 1
                continue
            if ch in VOWELS:
                out.append(phone_table[VOWELS[ch]])
                i += 1
                continue
            if ch in CONSONANTS:
                out.append(phone_table[CONSONANTS[ch]])
                j = i + 1
                virama = False
                if j < len(clean) and clean[j] == "్":
                    virama = True
                    j += 1
                if j < len(clean) and clean[j] in SIGNS:
                    out.append(phone_table[SIGNS[clean[j]]])
                    j += 1
                elif not virama:
                    out.append(phone_table["a"])
                if j < len(clean) and clean[j] == "ం":
                    nxt = clean[j + 1] if j + 1 < len(clean) else ""
                    out.append(phone_table[self._anusvara(nxt)])
                    j += 1
                i = j
                continue
            if ch == "ం":
                out.append(phone_table["m"])
                i += 1
                continue
            if ch == "ః":
                out.append(phone_table["h"])
                i += 1
                continue
            # ignore unknown punctuation/symbols not in telugu block
            if ord(ch) < 128 and ch not in PUNCTUATION:
                i += 1
                continue
            raise SpandaTextError(f"Unsupported character for Telugu Spanda model: {ch}")

        while out and out[-1] == phone_table["_"]:
            out.pop()
        return [phone_table["<bos>"], *out, phone_table["<eos>"]]

    # ---- synthesis ----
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

    def estimate_frames(self, text: str, language: str = "te", voice: str | None = None) -> int:
        loaded = self._load()
        frames, _, _, _ = self._prepare(text, loaded)
        return frames

    def _prepare(self, text: str, loaded: _LoadedSpanda):
        import numpy as np

        cfg = loaded.config
        arch = cfg["architecture"]
        phone_ids = self._phonemize(text, loaded.phone_table)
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

    def _synthesize(self, loaded: _LoadedSpanda, text: str) -> tuple[Any, int]:
        import numpy as np

        cfg = loaded.config
        arch = cfg["architecture"]
        frames, durations, enc, _tokens = self._prepare(text, loaded)
        if frames == 0:
            raise RuntimeError("The model produced no speech frames.")
        if frames > int(arch["max_utterance_frames"]):
            limit = arch["max_utterance_frames"]
            raise SpandaTextError(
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
        if language not in SPANDA_LANGUAGES:
            raise ValueError(
                f"Unsupported language '{language}' for Vachik Spanda Telugu model. "
                "This model supports Telugu (te) only."
            )
        selected_voice = voice or SPANDA_VOICES["te"][0]
        if selected_voice not in SPANDA_VOICES["te"]:
            raise ValueError(f"Unsupported voice '{selected_voice}' for language '{language}'")
        loaded = self._load()
        try:
            pcm, sr = self._synthesize(loaded, text)
        except SpandaTextError:
            raise
        except ValueError:
            raise
        except Exception as e:
            raise RuntimeError(f"Vachik Spanda inference failed: {e}") from e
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
