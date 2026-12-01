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
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'t.db'}")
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
