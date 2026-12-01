from pathlib import Path

import pytest

MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "vachik-spanda-telugu-callcentre-5M"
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


@pytest.mark.skipif(not HAS_MODEL, reason="Local Spanda Telugu model files not present")
def test_spanda_real_inference_telugu(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_PROVIDER", "vachik-spanda")
    monkeypatch.setenv("VACHIK_MODEL_ID", str(MODEL_DIR))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'spanda.db'}")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))

    from fastapi.testclient import TestClient

    from app.core.config import reset_settings_cache
    from app.main import create_app

    reset_settings_cache()
    app = create_app()
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert health.json()["tts_provider"] == "vachik-spanda"

        langs = client.get("/api/languages").json()
        assert any(lang["code"] == "te" for lang in langs["items"])

        r = client.post(
            "/api/tts/generate",
            json={"text": "నమస్కారం, ఇది వాచిక్ తరగతి గది పరీక్ష.", "language": "te"},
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


@pytest.mark.skipif(not HAS_MODEL, reason="Local Spanda Telugu model files not present")
def test_spanda_rejects_english_text(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_PROVIDER", "vachik-spanda")
    monkeypatch.setenv("VACHIK_MODEL_ID", str(MODEL_DIR))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'spanda2.db'}")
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
            json={"text": "Hello this is English", "language": "te"},
        )
        assert r.status_code in (422, 500)
        body = r.json()
        msg = str(body)
        assert "Telugu" in msg or "Latin" in msg or "English" in msg
    reset_settings_cache()
