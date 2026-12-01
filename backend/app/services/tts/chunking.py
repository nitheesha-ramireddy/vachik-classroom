from __future__ import annotations

import io
import re
import wave
from collections.abc import Callable
from dataclasses import dataclass

from app.services.tts.base import TTSProvider, TTSResult


@dataclass
class ChunkProgress:
    current_chunk: int
    total_chunks: int
    percent: int
    message: str


ProgressCallback = Callable[[ChunkProgress], None]


def _estimate_frames(tts: TTSProvider, text: str, language: str, voice: str | None) -> int | None:
    fn = getattr(tts, "estimate_frames", None)
    if not callable(fn):
        return None
    return int(fn(text, language, voice))


def _frame_limit(tts: TTSProvider, language: str) -> int | None:
    fn = getattr(tts, "frame_limit", None)
    if not callable(fn):
        return None
    val = fn(language)
    return int(val) if val is not None else None


def split_text_for_tts(text: str, max_chars: int) -> list[str]:
    """Split text into chunks at paragraph/sentence boundaries (char-based fallback)."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", cleaned) if p.strip()]
    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
        current = ""

    for para in paragraphs:
        if len(para) <= max_chars:
            candidate = f"{current}\n\n{para}".strip() if current else para
            if len(candidate) <= max_chars:
                current = candidate
            else:
                flush()
                current = para
            continue

        flush()
        sentences = _split_sentences(para)
        for sent in sentences:
            if len(sent) <= max_chars:
                candidate = f"{current} {sent}".strip() if current else sent
                if len(candidate) <= max_chars:
                    current = candidate
                else:
                    flush()
                    current = sent
                continue

            flush()
            words = sent.split()
            if not words:
                continue
            buf = ""
            for word in words:
                candidate = f"{buf} {word}".strip() if buf else word
                if len(candidate) <= max_chars:
                    buf = candidate
                else:
                    if buf:
                        chunks.append(buf)
                    while len(word) > max_chars:
                        chunks.append(word[:max_chars])
                        word = word[max_chars:]
                    buf = word
            if buf:
                chunks.append(buf)

    flush()
    return [c for c in chunks if c.strip()]


def _split_sentences(text: str) -> list[str]:
    # Split at sentence-ending punctuation, keeping punctuation attached.
    parts = re.split(r"(?<=[.!?।\u0964])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p and p.strip()]


def split_text_by_frames(
    tts: TTSProvider,
    text: str,
    language: str,
    voice: str | None = None,
    *,
    target_frames: int,
    hard_limit: int,
) -> list[str]:
    """Split text so every chunk's estimated frames fit within target_frames.

    Uses actual provider frame estimation. Falls back to char-based splitting
    only when provider does not support frame estimation.
    """
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    def est(t: str) -> int:
        val = _estimate_frames(tts, t, language, voice)
        if val is None:
            # Should not happen if called correctly; conservative fallback.
            return max(1, len(t))
        return val

    # Fast path
    if est(cleaned) <= target_frames:
        return [cleaned]

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", cleaned) if p.strip()]
    if not paragraphs:
        paragraphs = [cleaned]

    chunks: list[str] = []
    current = ""

    def flush() -> None:
        nonlocal current
        if current.strip():
            chunks.append(current.strip())
        current = ""

    def fits(t: str) -> bool:
        return est(t) <= target_frames

    def push_unit(unit: str) -> None:
        nonlocal current
        unit = unit.strip()
        if not unit:
            return
        if fits(unit):
            candidate = f"{current}\n\n{unit}".strip() if current else unit
            if fits(candidate):
                current = candidate
            else:
                flush()
                current = unit
            return

        # Unit too big - split by sentences
        flush()
        sentences = _split_sentences(unit)
        if len(sentences) <= 1:
            sentences = [unit]
        for sent in sentences:
            push_sentence(sent)

    def push_sentence(sent: str) -> None:
        nonlocal current
        sent = sent.strip()
        if not sent:
            return
        if fits(sent):
            candidate = f"{current} {sent}".strip() if current else sent
            if fits(candidate):
                current = candidate
            else:
                flush()
                current = sent
            return

        # Sentence too big - split by words
        flush()
        words = sent.split()
        if not words:
            return
        buf = ""
        for word in words:
            candidate = f"{buf} {word}".strip() if buf else word
            if fits(candidate):
                buf = candidate
            else:
                if buf:
                    chunks.append(buf.strip())
                    buf = ""
                # Word alone too big: hard split by characters (rare)
                if fits(word):
                    buf = word
                else:
                    for piece in _hard_split_by_frames(word, est, target_frames):
                        if piece.strip():
                            chunks.append(piece.strip())
                    buf = ""
        if buf.strip():
            current = buf.strip()

    for para in paragraphs:
        push_unit(para)

    flush()

    # Final safety check: ensure nothing exceeds hard limit
    final: list[str] = []
    for c in chunks:
        if est(c) <= hard_limit:
            final.append(c)
        else:
            # Should be rare; split further aggressively
            final.extend(_hard_split_by_frames(c, est, target_frames))
    return [c for c in final if c.strip()]


def _hard_split_by_frames(text: str, est: Callable[[str], int], target: int) -> list[str]:
    """Last-resort split by character windows, guided by frame estimation."""
    text = text.strip()
    if not text:
        return []
    if est(text) <= target:
        return [text]
    # Binary-search-like shrinking by character count
    out: list[str] = []
    rest = text
    while rest:
        if est(rest) <= target:
            out.append(rest.strip())
            break
        lo, hi = 1, len(rest)
        best = 1
        while lo <= hi:
            mid = (lo + hi) // 2
            # try to cut at whitespace before mid
            cut = rest.rfind(" ", 0, mid + 1)
            if cut <= 0:
                cut = mid
            piece = rest[:cut].strip()
            if not piece:
                cut = mid
                piece = rest[:cut].strip()
            if not piece:
                piece = rest[:1]
                cut = 1
            if est(piece) <= target:
                best = len(piece)
                lo = cut + 1
            else:
                hi = cut - 1
        piece = rest[:best].strip()
        if not piece:
            # single char can't fit? take it anyway to avoid infinite loop
            piece = rest[:1]
            best = 1
        out.append(piece)
        rest = rest[best:].strip()
    return [c for c in out if c]


def _wav_to_pcm(audio_bytes: bytes) -> tuple[bytes, int, int, int]:
    with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        framerate = wf.getframerate()
        pcm = wf.readframes(wf.getnframes())
    return pcm, channels, sampwidth, framerate


def _pcm_to_wav(pcm: bytes, channels: int, sampwidth: int, framerate: int) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sampwidth)
        wf.setframerate(framerate)
        wf.writeframes(pcm)
    return buf.getvalue()


def synthesize_long_text(
    tts: TTSProvider,
    text: str,
    language: str,
    voice: str | None,
    *,
    max_chunk_chars: int = 1200,
    max_chunks: int = 40,
    frame_safety_margin: int = 200,
    on_progress: ProgressCallback | None = None,
) -> TTSResult:
    cleaned = (text or "").strip()
    if not cleaned:
        raise ValueError("Text cannot be empty.")

    frame_limit = _frame_limit(tts, language)
    estimate_fn = getattr(tts, "estimate_frames", None)
    if frame_limit and callable(estimate_fn):
        target = max(100, int(frame_limit) - int(frame_safety_margin))
        hard_limit = int(frame_limit)
        chunks = split_text_by_frames(
            tts, cleaned, language, voice, target_frames=target, hard_limit=hard_limit
        )
    else:
        chunks = split_text_for_tts(cleaned, max_chunk_chars)

    if not chunks:
        raise ValueError("Text cannot be empty.")
    if len(chunks) > max_chunks:
        raise ValueError(
            f"Lesson is too long for audio generation ({len(chunks)} chunks; "
            f"maximum {max_chunks}). Please shorten or split the content into smaller lessons."
        )

    total = len(chunks)
    if on_progress:
        on_progress(ChunkProgress(0, total, 0, "Preparing lesson..."))

    if total == 1:
        if on_progress:
            on_progress(ChunkProgress(1, 1, 10, "Generating audio: Chunk 1 of 1"))
        result = tts.generate(chunks[0], language, voice)
        if on_progress:
            on_progress(ChunkProgress(1, 1, 100, "Audio generation complete."))
        return result

    pcm_parts: list[bytes] = []
    channels = sampwidth = framerate = None
    total_duration = 0.0
    last_voice = voice
    last_lang = language
    fmt = "wav"

    for idx, chunk in enumerate(chunks, start=1):
        percent = int(((idx - 1) / total) * 100)
        if on_progress:
            on_progress(
                ChunkProgress(idx, total, percent, f"Generating audio: Chunk {idx} of {total}")
            )
        try:
            result = tts.generate(chunk, language, voice)
        except Exception as e:
            raise RuntimeError(f"Audio generation failed at chunk {idx} of {total}: {e}") from e

        pcm, ch, sw, fr = _wav_to_pcm(result.audio_bytes)
        if channels is None:
            channels, sampwidth, framerate = ch, sw, fr
        else:
            assert channels is not None and sampwidth is not None and framerate is not None
            if (ch, sw, fr) != (channels, sampwidth, framerate):
                raise RuntimeError(
                    f"Incompatible audio format in chunk {idx} of {total}: "
                    f"expected {channels}ch/{sampwidth * 8}bit/{framerate}Hz, "
                    f"got {ch}ch/{sw * 8}bit/{fr}Hz."
                )
        pcm_parts.append(pcm)
        if result.duration_seconds:
            total_duration += float(result.duration_seconds)
        last_voice = result.voice or last_voice
        last_lang = result.language or last_lang
        fmt = result.format or fmt

    assert channels is not None and sampwidth is not None and framerate is not None
    combined_pcm = b"".join(pcm_parts)
    wav = _pcm_to_wav(combined_pcm, channels, sampwidth, framerate)
    if total_duration <= 0:
        frames = len(combined_pcm) / (channels * sampwidth) if channels and sampwidth else 0
        total_duration = float(frames / framerate) if framerate else 0.0

    if on_progress:
        on_progress(ChunkProgress(total, total, 100, "Audio generation complete."))

    return TTSResult(
        audio_bytes=wav,
        duration_seconds=total_duration,
        sample_rate=framerate,
        format=fmt,
        voice=last_voice,
        language=last_lang,
    )
