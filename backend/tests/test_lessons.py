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
