def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_redirect_stats_delete_flow(client):
    create_response = client.post(
        "/api/v1/urls",
        json={"url": "https://example.com/path"},
    )

    assert create_response.status_code == 201
    created = create_response.json()
    short_code = created["short_code"]

    redirect_response = client.get(
        f"/{short_code}",
        follow_redirects=False,
    )

    assert redirect_response.status_code == 302
    assert redirect_response.headers["location"] == "https://example.com/path"

    stats_response = client.get(f"/api/v1/urls/{short_code}/stats")

    assert stats_response.status_code == 200
    assert stats_response.json()["click_count"] == 1

    delete_response = client.delete(f"/api/v1/urls/{short_code}")

    assert delete_response.status_code == 204

    missing_response = client.get(f"/api/v1/urls/{short_code}/stats")

    assert missing_response.status_code == 404


def test_create_url_with_past_expiration_returns_422(client):
    response = client.post(
        "/api/v1/urls",
        json={
            "url": "https://example.com",
            "expires_at": "2020-01-01T00:00:00",
        },
    )

    assert response.status_code == 422
