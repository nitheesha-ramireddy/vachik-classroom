def test_generate_lesson_audio(client):
    r = client.post("/api/lessons", json={"title": "T", "content": "Hello world", "language": "en"})
    lid = r.json()["id"]
    g = client.post(f"/api/lessons/{lid}/generate", json={"voice": "en_ta_f"})
    assert g.status_code == 200
    data = g.json()
    assert data["status"] == "ready"
    assert data["audio_url"]

    audio = client.get(f"/api/lessons/{lid}/audio")
    assert audio.status_code == 200
    assert audio.headers["content-type"].startswith("audio/")

    dl = client.get(f"/api/lessons/{lid}/download")
    assert dl.status_code == 200


def test_generate_invalid_language(client):
    # Create with invalid language should fail validation.
    r = client.post("/api/lessons", json={"title": "T", "content": "ok", "language": "bad"})
    assert r.status_code == 422


def test_generate_long_lesson_chunks(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_PROVIDER", "mock")
    monkeypatch.setenv("TTS_MAX_CHUNK_CHARS", "60")
    monkeypatch.setenv("TTS_MAX_CHUNKS", "20")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 't.db'}")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    from fastapi.testclient import TestClient

    from app.core.config import reset_settings_cache
    from app.main import create_app

    reset_settings_cache()
    try:
        with TestClient(create_app()) as c:
            content = "Hello world. " * 20  # long enough to chunk
            r = c.post("/api/lessons", json={"title": "Long", "content": content, "language": "en"})
            assert r.status_code == 201
            lid = r.json()["id"]
            g = c.post(f"/api/lessons/{lid}/generate", json={})
            assert g.status_code == 200
            data = g.json()
            assert data["status"] == "ready"
            audio = c.get(f"/api/lessons/{lid}/audio")
            assert audio.status_code == 200
            assert audio.headers["content-type"].startswith("audio/wav")
            assert len(audio.content) > 44
    finally:
        reset_settings_cache()


# ---- Frame-aware chunking integration tests ----


class _FakeFrameProvider:
    name = "fake-frame"

    def __init__(self, frame_limit=3000, frames_per_char=2.0, fail_on_chunk=None):
        self._frame_limit = frame_limit
        self._frames_per_char = frames_per_char
        self._fail_on_chunk = fail_on_chunk
        self.calls: list[str] = []

    def is_available(self):
        return True

    def availability_message(self):
        return "ok"

    def list_languages(self):
        from app.services.tts.base import LanguageInfoData

        return [
            LanguageInfoData(code="en", name="English", voices=["test_en"]),
            LanguageInfoData(code="te", name="Telugu", voices=["test_te"]),
        ]

    def frame_limit(self, language=None):
        return self._frame_limit

    def estimate_frames(self, text, language, voice=None):
        return max(1, int(len(text.strip()) * self._frames_per_char))

    def generate(self, text, language, voice=None):
        self.calls.append(text)
        if self._fail_on_chunk and len(self.calls) == self._fail_on_chunk:
            raise RuntimeError(f"synthetic failure at chunk {self._fail_on_chunk}")
        est = self.estimate_frames(text, language, voice)
        if self._frame_limit and est > self._frame_limit:
            raise ValueError(
                f"Text is too long for this model ({est} frames; limit {self._frame_limit})."
            )
        import io
        import wave

        sr = 16000
        n = int(sr * 0.1)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(sr)
            wf.writeframes(b"\x00\x00" * n)
        return __import__("app.services.tts.base", fromlist=["TTSResult"]).TTSResult(
            audio_bytes=buf.getvalue(),
            duration_seconds=0.1,
            sample_rate=sr,
            format="wav",
            voice=voice or "test_en",
            language=language,
        )


def _client_with_provider(tmp_path, monkeypatch, provider):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 't.db'}")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    from fastapi.testclient import TestClient

    from app.api.deps import get_tts_provider
    from app.core.config import reset_settings_cache
    from app.main import create_app

    reset_settings_cache()
    app = create_app()
    app.dependency_overrides[get_tts_provider] = lambda: provider
    return TestClient(app)


def test_frame_aware_long_lesson_4186_chars(tmp_path, monkeypatch):
    provider = _FakeFrameProvider(frame_limit=3000, frames_per_char=1.95)
    with _client_with_provider(tmp_path, monkeypatch, provider) as c:
        para = "Telugu is a Dravidian language spoken in Andhra Pradesh and Telangana. "
        text = (para * 60).strip()
        text = (text + " " + para)[:4186].strip()
        assert 4100 <= len(text) <= 4200
        assert provider.estimate_frames(text, "en") > 3000

        r = c.post("/api/lessons", json={"title": "Long", "content": text, "language": "en"})
        assert r.status_code == 201, r.text
        lid = r.json()["id"]
        g = c.post(f"/api/lessons/{lid}/generate", json={})
        assert g.status_code == 200, g.text
        data = g.json()
        assert data["status"] == "ready"
        assert len(provider.calls) >= 2
        for chunk in provider.calls:
            assert provider.estimate_frames(chunk, "en") <= 3000

        audio = c.get(f"/api/lessons/{lid}/audio")
        assert audio.status_code == 200
        assert audio.headers["content-type"].startswith("audio/wav")
        assert len(audio.content) > 44


def test_frame_aware_progress_endpoint(tmp_path, monkeypatch):
    provider = _FakeFrameProvider(frame_limit=1000, frames_per_char=2.0)
    with _client_with_provider(tmp_path, monkeypatch, provider) as c:
        text = ("Hello world. " * 80).strip()
        r = c.post("/api/lessons", json={"title": "Progress", "content": text, "language": "en"})
        lid = r.json()["id"]
        g = c.post(f"/api/lessons/{lid}/generate", json={})
        assert g.status_code == 200
        p = c.get(f"/api/lessons/{lid}/generation-progress")
        assert p.status_code == 200
        pdata = p.json()
        assert pdata["status"] == "complete"
        assert pdata["percent"] == 100
        assert pdata["total_chunks"] >= 1


def test_frame_aware_mid_generation_failure(tmp_path, monkeypatch):
    provider = _FakeFrameProvider(frame_limit=1000, frames_per_char=2.0, fail_on_chunk=2)
    with _client_with_provider(tmp_path, monkeypatch, provider) as c:
        text = ("Hello world. " * 80).strip()
        r = c.post("/api/lessons", json={"title": "Fail", "content": text, "language": "en"})
        lid = r.json()["id"]
        g = c.post(f"/api/lessons/{lid}/generate", json={})
        assert g.status_code in (422, 500)
        lesson = c.get(f"/api/lessons/{lid}").json()
        assert lesson["status"] == "failed"
        assert lesson["error_message"]
        assert (
            "chunk 2" in lesson["error_message"].lower()
            or "failed" in lesson["error_message"].lower()
        )
        # no audio should be served
        audio = c.get(f"/api/lessons/{lid}/audio")
        assert audio.status_code == 404
