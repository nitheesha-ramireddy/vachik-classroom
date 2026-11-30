import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure test environment before importing app modules.
os.environ.setdefault("TTS_PROVIDER", "mock")
os.environ.setdefault("DATABASE_URL", "sqlite:///./data/test.db")
os.environ.setdefault("AUDIO_DIR", "./storage/test_audio")
os.environ.setdefault("UPLOAD_DIR", "./storage/test_uploads")

from app.core.config import reset_settings_cache  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_path = tmp_path / "test.db"
    audio_dir = tmp_path / "audio"
    upload_dir = tmp_path / "uploads"
    monkeypatch.setenv("TTS_PROVIDER", "mock")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("AUDIO_DIR", str(audio_dir))
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    reset_settings_cache()
    app = create_app()
    with TestClient(app) as c:
        yield c
    reset_settings_cache()
