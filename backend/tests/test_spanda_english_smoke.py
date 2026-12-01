from pathlib import Path

import pytest

MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "vachik-spanda-english-5M"
HAS_MODEL = all(
    (MODEL_DIR / f).exists()
    for f in [
        "config.json",
        "tokenizer.json",
        "encoder.onnx",
        "decoder.onnx",
        "conditioning.onnx",
        "vocoder_step.onnx",
    ]
)


@pytest.mark.skipif(not HAS_MODEL, reason="Local Spanda English model files not present")
def test_spanda_english_real_inference(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_PROVIDER", "vachik-spanda-en")
    monkeypatch.setenv("VACHIK_MODEL_ID", str(MODEL_DIR))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'en.db'}")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))

    from fastapi.testclient import TestClient

    from app.core.config import reset_settings_cache
    from app.main import create_app

    reset_settings_cache()
    app = create_app()
    with TestClient(app) as client:
        langs = client.get("/api/languages").json()
        assert any(lang["code"] == "en" for lang in langs["items"])

        r = client.post(
            "/api/tts/generate",
            json={"text": "Hello, welcome to Vachik Classroom.", "language": "en"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["sample_rate"] == 16000
        assert data["format"] == "wav"
        audio = client.get(data["audio_url"])
        assert audio.status_code == 200
        assert audio.headers["content-type"].startswith("audio/wav")
        assert len(audio.content) > 1000
    reset_settings_cache()


@pytest.mark.skipif(not HAS_MODEL, reason="Local Spanda English model files not present")
def test_spanda_english_normalizes_numbers(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_PROVIDER", "vachik-spanda-en")
    monkeypatch.setenv("VACHIK_MODEL_ID", str(MODEL_DIR))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'en2.db'}")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))

    from fastapi.testclient import TestClient

    from app.core.config import reset_settings_cache
    from app.main import create_app

    reset_settings_cache()
    app = create_app()
    with TestClient(app) as client:
        r = client.post(
            "/api/tts/generate",
            json={"text": "There are 5 students.", "language": "en"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["sample_rate"] == 16000
        audio = client.get(data["audio_url"])
        assert audio.status_code == 200
        assert len(audio.content) > 1000
    reset_settings_cache()
