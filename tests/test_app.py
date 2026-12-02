from collections.abc import Iterator

from fastapi.testclient import TestClient

from app.db import get_conn
from app.main import app

client = TestClient(app)


def test_home_page_loads() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert "Grant Finder" in response.text
    assert 'id="org-profile"' in response.text


def test_tracker_link_serves_the_page() -> None:
    response = client.get("/t/some-token")
    assert response.status_code == 200
    assert "Your tracker" in response.text


def test_matches_endpoint_rejects_unknown_island() -> None:
    def no_database() -> Iterator[None]:
        yield None

    app.dependency_overrides[get_conn] = no_database
    try:
        response = client.post("/api/matches", json={"island": "atlantis"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
