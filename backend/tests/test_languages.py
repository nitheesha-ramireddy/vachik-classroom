def test_languages(client):
    r = client.get("/api/languages")
    assert r.status_code == 200
    data = r.json()
    assert data["provider"] == "mock"
    assert any(l["code"] == "en" for l in data["items"])
