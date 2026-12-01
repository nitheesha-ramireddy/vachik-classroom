from pathlib import Path

import pytest

TE_DIR = Path(__file__).resolve().parents[1] / "models" / "vachik-spanda-telugu-callcentre-5M"
EN_DIR = Path(__file__).resolve().parents[1] / "models" / "vachik-spanda-english-5M"
FILES = [
    "config.json",
    "tokenizer.json",
    "encoder.onnx",
    "decoder.onnx",
    "conditioning.onnx",
    "vocoder_step.onnx",
]
HAS_BOTH = all((TE_DIR / f).exists() for f in FILES) and all((EN_DIR / f).exists() for f in FILES)


@pytest.mark.skipif(not HAS_BOTH, reason="Local Spanda Telugu+English model files not present")
def test_composite_routes_english_and_telugu(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_PROVIDER", "vachik-spanda")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'both.db'}")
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
        codes = {lang["code"] for lang in langs["items"]}
        assert "en" in codes and "te" in codes

        en = client.post("/api/tts/generate", json={"text": "Hello students.", "language": "en"})
        assert en.status_code == 200
        assert en.json()["sample_rate"] == 16000

        te = client.post("/api/tts/generate", json={"text": "నమస్కారం విద్యార్థులారా.", "language": "te"})
        assert te.status_code == 200
        assert te.json()["sample_rate"] == 16000

        bad = client.post("/api/tts/generate", json={"text": "Bonjour", "language": "fr"})
        assert bad.status_code == 422
    reset_settings_cache()
