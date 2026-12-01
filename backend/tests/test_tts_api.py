def test_voices_endpoint(client):
    r = client.get("/api/voices")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] > 0
    assert any(v["language"] == "te" for v in data["items"])


def test_tts_generate_endpoint(client):
    r = client.post(
        "/api/tts/generate",
        json={"text": "Hello world", "language": "en", "voice": "en_ta_f"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["audio_id"].endswith(".wav")
    assert data["audio_url"].startswith("/api/tts/audio/")
    assert data["sample_rate"] == 24000

    audio = client.get(data["audio_url"])
    assert audio.status_code == 200
    assert audio.headers["content-type"].startswith("audio/wav")
    assert len(audio.content) > 44


def test_tts_generate_validation(client):
    r = client.post("/api/tts/generate", json={"text": "", "language": "en"})
    assert r.status_code == 422

    r = client.post("/api/tts/generate", json={"text": "ok", "language": "xx"})
    assert r.status_code == 422

    r = client.post(
        "/api/tts/generate",
        json={"text": "ok", "language": "en", "voice": "bad_voice"},
    )
    assert r.status_code == 422


def test_tts_audio_not_found(client):
    r = client.get("/api/tts/audio/missing.wav")
    assert r.status_code == 404


def test_tts_telugu_rejects_latin_text(client):
    r = client.post(
        "/api/tts/generate",
        json={"text": "Hello world", "language": "te"},
    )
    assert r.status_code == 422
    assert "translate" in str(r.json()).lower()


def test_tts_telugu_rejects_digits(client):
    r = client.post(
        "/api/tts/generate",
        json={"text": "పాఠం 5", "language": "te"},
    )
    assert r.status_code == 422
    assert "digit" in str(r.json()).lower() or "number" in str(r.json()).lower()


def test_tts_english_rejects_digits(client):
    r = client.post(
        "/api/tts/generate",
        json={"text": "Lesson 5", "language": "en"},
    )
    assert r.status_code == 422
    assert "digit" in str(r.json()).lower() or "number" in str(r.json()).lower()
