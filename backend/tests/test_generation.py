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
    # create directly bypassing? no, use valid create then patch db not exposed; test create validation
    r = client.post("/api/lessons", json={"title": "T", "content": "ok", "language": "bad"})
    assert r.status_code == 422
