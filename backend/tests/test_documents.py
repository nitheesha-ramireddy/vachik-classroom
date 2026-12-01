

def test_extract_txt(client):
    files = {"file": ("note.txt", b"Hello from text file", "text/plain")}
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 200
    assert "Hello from text file" in r.json()["text"]


def test_extract_empty_txt(client):
    files = {"file": ("empty.txt", b"   ", "text/plain")}
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 422


def test_extract_invalid_type(client):
    files = {"file": ("bad.exe", b"MZ...", "application/octet-stream")}
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 422
    assert "Supported formats" in str(r.json())


def test_extract_normalizes_text(client):
    content = b"Title\r\n\r\n\r\n\r\nHello&#x20;world   \n\n\n\nSame\nSame\n"
    files = {"file": ("note.txt", content, "text/plain")}
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 200
    data = r.json()
    assert "Hello world" in data["text"]
    assert "\n\n\n" not in data["text"]
    assert data["raw_text"]
    assert "&#x20;" in data["raw_text"]


def _make_docx(text: str) -> bytes:
    import io

    from docx import Document

    doc = Document()
    doc.add_heading("Lesson", level=1)
    doc.add_paragraph(text)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_pptx(text: str) -> bytes:
    import io

    from pptx import Presentation

    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Lesson"
    slide.shapes.placeholders[1].text = text
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_extract_docx(client):
    content = _make_docx("Hello from docx")
    files = {
        "file": (
            "lesson.docx",
            content,
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 200
    assert "Hello from docx" in r.json()["text"]


def test_extract_pptx(client):
    content = _make_pptx("Hello from pptx")
    files = {
        "file": (
            "lesson.pptx",
            content,
            "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        )
    }
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 200
    assert "Hello from pptx" in r.json()["text"]


def test_upload_txt_too_large(client):
    content = b"a" * (100 * 1024 + 1)
    files = {"file": ("big.txt", content, "text/plain")}
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 422
    assert "too large" in str(r.json()).lower()


def test_upload_docx_too_large(tmp_path, monkeypatch):
    # Avoid building a real 5MB docx; lower limit for test.
    monkeypatch.setenv("TTS_PROVIDER", "mock")
    monkeypatch.setenv("MAX_UPLOAD_DOCX_BYTES", "1024")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'t.db'}")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    from fastapi.testclient import TestClient

    from app.core.config import reset_settings_cache
    from app.main import create_app
    reset_settings_cache()
    try:
        with TestClient(create_app()) as client:
            content = _make_docx("x" * 2000)
            files = {
                "file": (
                    "big.docx",
                    content,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            }
            r = client.post("/api/documents/extract", files=files)
            assert r.status_code == 422
            assert "too large" in str(r.json()).lower()
    finally:
        reset_settings_cache()


def test_extract_empty_docx(client):
    import io

    from docx import Document
    doc = Document()
    buf = io.BytesIO()
    doc.save(buf)
    files = {
        "file": (
            "empty.docx",
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 422


def test_extract_corrupted_pdf(client):
    files = {"file": ("bad.pdf", b"%PDF-1.4 garbage", "application/pdf")}
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 422


def test_extract_corrupted_docx(client):
    files = {
        "file": (
            "bad.docx",
            b"PK\x03\x04garbage",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
    }
    r = client.post("/api/documents/extract", files=files)
    assert r.status_code == 422


def test_extract_over_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("TTS_PROVIDER", "mock")
    monkeypatch.setenv("MAX_EXTRACTED_TEXT_LENGTH", "50")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'t.db'}")
    monkeypatch.setenv("AUDIO_DIR", str(tmp_path / "audio"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    from fastapi.testclient import TestClient

    from app.core.config import reset_settings_cache
    from app.main import create_app
    reset_settings_cache()
    try:
        with TestClient(create_app()) as client:
            files = {"file": ("big.txt", ("word " * 30).encode("utf-8"), "text/plain")}
            r = client.post("/api/documents/extract", files=files)
            assert r.status_code == 200
            data = r.json()
            assert data["over_limit"] is True
            assert data["character_count"] > 50
            assert "text" in data and data["text"]
    finally:
        reset_settings_cache()

