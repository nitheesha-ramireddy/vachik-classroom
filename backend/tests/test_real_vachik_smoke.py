import os

import pytest


@pytest.mark.skipif(
    os.getenv("VACHIK_INTEGRATION") != "real",
    reason="Set VACHIK_INTEGRATION=real to run real Vachik smoke test",
)
def test_real_vachik_generation(tmp_path, monkeypatch):
    pytest.importorskip("vachik")
    monkeypatch.setenv("TTS_PROVIDER", "vachik")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'real.db'}")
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
            "/api/lessons",
            json={"title": "Real", "content": "నమస్కారం", "language": "te"},
        )
        assert r.status_code == 201
        lid = r.json()["id"]
        g = client.post(f"/api/lessons/{lid}/generate")
        assert g.status_code == 200
        assert g.json()["status"] == "ready"
    reset_settings_cache()
