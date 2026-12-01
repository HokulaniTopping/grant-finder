from fastapi.testclient import TestClient

from app.db import load_matching_grants
from app.grants import load_grants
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


def test_matches_endpoint_ranks_grants_with_sources() -> None:
    app.dependency_overrides[load_matching_grants] = load_grants
    try:
        response = client.post(
            "/api/matches",
            json={
                "org_type": "501(c)(3)",
                "island": "oahu",
                "budget": 350000,
                "focus": ["youth education", "STEM"],
                "needs": ["equipment"],
            },
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["follow_up_questions"] == []
    assert body["matches"]
    assert all(m["source_url"] and m["eligibility_sentence"] for m in body["matches"])
    assert "ola-maui-nui" in [r["slug"] for r in body["excluded"]]


def test_matches_endpoint_asks_for_island_before_matching() -> None:
    app.dependency_overrides[load_matching_grants] = load_grants
    try:
        response = client.post(
            "/api/matches", json={"org_type": "501(c)(3)", "budget": 350000}
        )
    finally:
        app.dependency_overrides.clear()

    body = response.json()
    assert body["follow_up_questions"] == ["Which island is your organization on?"]
    assert body["matches"] == []


def test_matches_endpoint_rejects_unknown_island() -> None:
    app.dependency_overrides[load_matching_grants] = load_grants
    try:
        response = client.post("/api/matches", json={"island": "atlantis"})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
