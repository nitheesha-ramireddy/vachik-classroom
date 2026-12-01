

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
