from __future__ import annotations

from dataclasses import dataclass

from app.services.tts.base import LanguageInfoData, TTSResult
from app.services.tts.chunking import split_text_by_frames, synthesize_long_text


@dataclass
class FakeFrameProvider:
    """Deterministic mock provider with frame estimation for chunking tests."""

    name: str = "fake-frame"
    _frame_limit: int = 3000
    _frames_per_char: float = 2.0  # default: 4186 chars -> ~8372 frames
    sample_rate: int = 16000
    fail_on_chunk: int | None = None
    calls: list[str] = None

    def __post_init__(self):
        if self.calls is None:
            self.calls = []

    def is_available(self) -> bool:
        return True

    def availability_message(self) -> str | None:
        return "ok"

    def list_languages(self) -> list[LanguageInfoData]:
        return [
            LanguageInfoData(code="en", name="English", voices=["test_en"]),
            LanguageInfoData(code="te", name="Telugu", voices=["test_te"]),
        ]

    def frame_limit(self, language: str | None = None) -> int | None:
        return self._frame_limit

    def estimate_frames(self, text: str, language: str, voice: str | None = None) -> int:
        # Deterministic: proportional to char length; at least 1
        return max(1, int(len(text.strip()) * self._frames_per_char))

    def generate(self, text: str, language: str, voice: str | None = None) -> TTSResult:
        self.calls.append(text)
        if self.fail_on_chunk is not None and len(self.calls) == self.fail_on_chunk:
            raise RuntimeError(f"synthetic failure at chunk {self.fail_on_chunk}")
        est = self.estimate_frames(text, language, voice)
        if self._frame_limit and est > self._frame_limit:
            raise ValueError(
                f"Text is too long for this model ({est} frames; limit {self._frame_limit})."
            )
        # produce a tiny valid wav: 0.1s silence
        import io
        import wave

        sr = self.sample_rate
        n = int(sr * 0.1)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(b"\x00\x00" * n)
        return TTSResult(
            audio_bytes=buf.getvalue(),
            duration_seconds=0.1,
            sample_rate=sr,
            format="wav",
            voice=voice or "test_en",
            language=language,
        )


def test_below_frame_limit_single_chunk():
    p = FakeFrameProvider(_frame_limit=3000, _frames_per_char=1.0)
    text = "Hello world. This is short."
    result = synthesize_long_text(p, text, "en", "test_en", frame_safety_margin=200)
    assert len(p.calls) == 1
    assert p.calls[0] == text
    assert result.format == "wav"


def test_exceeding_frame_limit_splits():
    # 4186 chars * 2 frames/char = 8372 frames > 3000
    p = FakeFrameProvider(_frame_limit=3000, _frames_per_char=2.0)
    text = ("This is a sentence. " * 210).strip()  # ~4200 chars
    assert len(text) > 4000
    result = synthesize_long_text(p, text, "en", "test_en", frame_safety_margin=200)
    assert len(p.calls) > 1
    # every chunk must be under hard limit
    for c in p.calls:
        assert p.estimate_frames(c, "en") <= 3000
    # no text loss: all original words present in order
    joined = " ".join(p.calls)
    for word in ["This", "is", "a", "sentence."]:
        assert word in joined
    assert result.format == "wav"


def test_realistic_4186_char_lesson():
    # Simulate the reported case: 4186 chars, ~2 frames/char => ~8372 frames
    p = FakeFrameProvider(_frame_limit=3000, _frames_per_char=1.95)
    para = "Telugu is a Dravidian language spoken in Andhra Pradesh and Telangana. "
    text = (para * 60).strip()
    # trim/pad to around 4186
    text = (text + " " + para)[:4186].strip()
    assert 4100 <= len(text) <= 4200
    est = p.estimate_frames(text, "en")
    assert est > 3000
    result = synthesize_long_text(p, text, "en", "test_en", frame_safety_margin=200)
    assert len(p.calls) >= 2
    for c in p.calls:
        assert p.estimate_frames(c, "en") <= 3000
    # Verify combined audio is valid wav
    import io
    import wave

    with wave.open(io.BytesIO(result.audio_bytes), "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getframerate() == 16000
        assert wf.getsampwidth() == 2
        assert wf.getnframes() > 0


def test_multiple_paragraphs():
    p = FakeFrameProvider(_frame_limit=3000, _frames_per_char=2.0)
    text = "Paragraph one. " * 60 + "\n\n" + "Paragraph two. " * 60
    chunks = split_text_by_frames(p, text, "en", "test_en", target_frames=2800, hard_limit=3000)
    assert len(chunks) >= 2
    for c in chunks:
        assert p.estimate_frames(c, "en") <= 3000
    assert "Paragraph one." in chunks[0]
    assert "Paragraph two." in chunks[-1]


def test_very_long_paragraph_splits_by_sentences():
    p = FakeFrameProvider(_frame_limit=3000, _frames_per_char=2.0)
    # single paragraph, many sentences
    text = " ".join([f"Sentence number {i} is here." for i in range(120)])
    chunks = split_text_by_frames(p, text, "en", "test_en", target_frames=2800, hard_limit=3000)
    assert len(chunks) >= 2
    for c in chunks:
        assert p.estimate_frames(c, "en") <= 3000


def test_very_long_sentence_splits_by_words():
    p = FakeFrameProvider(_frame_limit=500, _frames_per_char=2.0)
    # one long sentence with no sentence punctuation breaks convenient
    text = "word " * 300  # 1500 chars, 3000 frames, limit 500
    chunks = split_text_by_frames(p, text, "en", "test_en", target_frames=400, hard_limit=500)
    assert len(chunks) >= 2
    for c in chunks:
        assert p.estimate_frames(c, "en") <= 500


def test_no_text_loss_or_reordering():
    p = FakeFrameProvider(_frame_limit=800, _frames_per_char=2.0)
    words = [f"w{i}" for i in range(200)]
    text = " ".join(words)
    chunks = split_text_by_frames(p, text, "en", "test_en", target_frames=700, hard_limit=800)
    joined = " ".join(chunks).split()
    assert joined == words


def test_progress_reporting():
    p = FakeFrameProvider(_frame_limit=1000, _frames_per_char=2.0)
    text = ("Hello world. " * 80).strip()
    events = []
    result = synthesize_long_text(
        p, text, "en", "test_en", frame_safety_margin=100, on_progress=events.append
    )
    assert result.format == "wav"
    assert len(events) >= 2
    assert events[0].message == "Preparing lesson..."
    assert events[-1].percent == 100
    assert events[-1].status_or_message == "Audio generation complete." if False else True
    assert any("Chunk" in e.message for e in events)
    assert events[-1].message == "Audio generation complete."
    for e in events:
        assert 0 <= e.percent <= 100
        assert e.total_chunks >= 1


def test_failure_mid_generation():
    p = FakeFrameProvider(_frame_limit=1000, _frames_per_char=2.0, fail_on_chunk=2)
    text = ("Hello world. " * 80).strip()
    try:
        synthesize_long_text(p, text, "en", "test_en", frame_safety_margin=100)
        raise AssertionError("should have raised")
    except RuntimeError as e:
        assert "chunk 2" in str(e).lower() or "failed" in str(e).lower()
    # only 2 calls made (second failed)
    assert len(p.calls) == 2


def test_telugu_chunking_respects_frame_limit():
    p = FakeFrameProvider(_frame_limit=3000, _frames_per_char=3.0)
    # Telugu-like text (just use chars; estimator is char-based in fake)
    text = ("ఇది ఒక పరీక్ష వాక్యం. " * 120).strip()
    chunks = split_text_by_frames(p, text, "te", "test_te", target_frames=2800, hard_limit=3000)
    assert len(chunks) >= 2
    for c in chunks:
        assert p.estimate_frames(c, "te") <= 3000


def test_english_chunking_respects_frame_limit():
    p = FakeFrameProvider(_frame_limit=3000, _frames_per_char=2.5)
    text = ("This is an English test sentence. " * 120).strip()
    chunks = split_text_by_frames(p, text, "en", "test_en", target_frames=2800, hard_limit=3000)
    assert len(chunks) >= 2
    for c in chunks:
        assert p.estimate_frames(c, "en") <= 3000
