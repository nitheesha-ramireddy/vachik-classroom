import io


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
