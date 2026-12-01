def test_languages(client):
    r = client.get("/api/languages")
    assert r.status_code == 200
    data = r.json()
    assert data["provider"] == "mock"
    assert any(lang["code"] == "en" for lang in data["items"])
