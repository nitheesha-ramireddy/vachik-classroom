def test_create_and_get_lesson(client):
    payload = {"title": "Test", "content": "Hello world", "language": "en", "voice": "en_ta_f"}
    r = client.post("/api/lessons", json=payload)
    assert r.status_code == 201
    lesson = r.json()
    assert lesson["title"] == "Test"
    assert lesson["status"] == "draft"

    r2 = client.get(f"/api/lessons/{lesson['id']}")
    assert r2.status_code == 200
    assert r2.json()["id"] == lesson["id"]


def test_list_lessons_filter(client):
    client.post("/api/lessons", json={"title": "Math", "content": "Numbers", "language": "en"})
    client.post("/api/lessons", json={"title": "Science", "content": "Plants", "language": "hi"})
    r = client.get("/api/lessons", params={"q": "Math"})
    assert r.status_code == 200
    assert r.json()["total"] == 1
    r = client.get("/api/lessons", params={"language": "hi"})
    assert r.json()["total"] == 1


def test_create_lesson_validation(client):
    r = client.post("/api/lessons", json={"title": "", "content": "x", "language": "en"})
    assert r.status_code == 422
    r = client.post("/api/lessons", json={"title": "T", "content": "   ", "language": "en"})
    assert r.status_code in (400, 422)
    r = client.post("/api/lessons", json={"title": "T", "content": "ok", "language": "xx"})
    assert r.status_code == 422


def test_delete_lesson(client):
    r = client.post("/api/lessons", json={"title": "T", "content": "ok", "language": "en"})
    lid = r.json()["id"]
    d = client.delete(f"/api/lessons/{lid}")
    assert d.status_code == 204
    g = client.get(f"/api/lessons/{lid}")
    assert g.status_code == 404


def test_curated_samples_seeded(client):
    r = client.get("/api/lessons")
    assert r.status_code == 200
    items = r.json()["items"]
    samples = [i for i in items if i.get("is_sample")]
    assert len(samples) == 2
    langs = {s["language"] for s in samples}
    assert langs == {"en", "te"}


def test_user_lesson_coexists_with_samples(client):
    before = client.get("/api/lessons").json()["total"]
    r = client.post(
        "/api/lessons",
        json={"title": "Mine", "content": "Hello world", "language": "en"},
    )
    assert r.status_code == 201
    assert r.json()["is_sample"] is False
    after = client.get("/api/lessons").json()["total"]
    assert after == before + 1


def test_create_lesson_at_max_length(client):
    content = "a" * 20000
    r = client.post("/api/lessons", json={"title": "Max", "content": content, "language": "en"})
    assert r.status_code == 201
    assert len(r.json()["content"]) == 20000


def test_create_lesson_exceeds_max_length(client):
    content = "a" * 20001
    r = client.post(
        "/api/lessons",
        json={"title": "Too long", "content": content, "language": "en"},
    )
    assert r.status_code == 422
