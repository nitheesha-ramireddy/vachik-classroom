from __future__ import annotations

import io
import re
import wave

from app.services.tts.base import TTSProvider, TTSResult


def split_text_for_tts(text: str, max_chars: int) -> list[str]:
    """Split text into chunks at paragraph/sentence boundaries."""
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

        # Paragraph too large: split by sentences
        flush()
        sentences = re.split(r"(?<=[.!?।])\s+|\n+", para)
        sentences = [s.strip() for s in sentences if s.strip()]
        for sent in sentences:
            if len(sent) <= max_chars:
                candidate = f"{current} {sent}".strip() if current else sent
                if len(candidate) <= max_chars:
                    current = candidate
                else:
                    flush()
                    current = sent
                continue

            # Sentence too large: hard split at whitespace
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
                    # word itself too big - hard cut
                    while len(word) > max_chars:
                        chunks.append(word[:max_chars])
                        word = word[max_chars:]
                    buf = word
            if buf:
                chunks.append(buf)

    flush()
    return [c for c in chunks if c.strip()]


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
) -> TTSResult:
    chunks = split_text_for_tts(text, max_chunk_chars)
    if not chunks:
        raise ValueError("Text cannot be empty.")
    if len(chunks) > max_chunks:
        raise ValueError(
            f"Lesson is too long for audio generation ({len(chunks)} chunks; "
            f"maximum {max_chunks}). Please shorten or split the content into smaller lessons."
        
        )

    if len(chunks) == 1:
        return tts.generate(chunks[0], language, voice)

    pcm_parts: list[bytes] = []
    channels = sampwidth = framerate = None
    total_duration = 0.0
    last_voice = voice
    last_lang = language
    fmt = "wav"

    for chunk in chunks:
        result = tts.generate(chunk, language, voice)
        pcm, ch, sw, fr = _wav_to_pcm(result.audio_bytes)
        if channels is None:
            channels, sampwidth, framerate = ch, sw, fr
        else:
            if (ch, sw, fr) != (channels, sampwidth, framerate):
                raise RuntimeError("TTS chunks produced incompatible audio formats.")
        pcm_parts.append(pcm)
        if result.duration_seconds:
            total_duration += float(result.duration_seconds)
        last_voice = result.voice or last_voice
        last_lang = result.language or last_lang
        fmt = result.format or fmt

    assert channels is not None and sampwidth is not None and framerate is not None
    combined_pcm = b"".join(pcm_parts)
    wav = _pcm_to_wav(combined_pcm, channels, sampwidth, framerate)
    # compute duration from PCM if needed
    if total_duration <= 0:
        frames = len(combined_pcm) / (channels * sampwidth) if channels and sampwidth else 0
        total_duration = float(frames / framerate) if framerate else 0.0

    return TTSResult(
        audio_bytes=wav,
        duration_seconds=total_duration,
        sample_rate=framerate,
        format=fmt,
        voice=last_voice,
        language=last_lang,
    )
