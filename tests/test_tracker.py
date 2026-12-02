"""Saving grants and tracking status through the API, against Neon (rolled back)."""

from collections.abc import Iterator

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.db import get_conn
from app.main import app

PROFILE = {
    "description": "We're a 501(c)(3) on O'ahu running youth coding programs.",
    "fields": {
        "name": "Waiʻanae Test Org",
        "org_type": "501(c)(3)",
        "island": "oahu",
        "budget": 350000,
        "focus": ["youth education", "STEM"],
        "needs": ["equipment"],
    },
}


@pytest.fixture
def client(conn: psycopg.Connection) -> Iterator[TestClient]:
    def test_conn() -> Iterator[psycopg.Connection]:
        yield conn

    app.dependency_overrides[get_conn] = test_conn
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _new_org(client: TestClient) -> str:
    response = client.post("/api/organizations", json=PROFILE)
    assert response.status_code == 201
    return str(response.json()["access_token"])


def test_organization_reopens_by_private_token(client: TestClient) -> None:
    token = _new_org(client)

    body = client.get(f"/api/organizations/{token}").json()

    assert body["organization"]["name"] == "Waiʻanae Test Org"
    assert body["organization"]["island"] == "oahu"
    assert body["organization"]["focus"] == ["STEM", "youth education"]
    assert body["organization"]["needs"] == ["equipment"]
    assert body["tracker"] == []


def test_saved_grant_appears_on_tracker_with_its_source(client: TestClient) -> None:
    token = _new_org(client)

    response = client.post(f"/api/organizations/{token}/saved", json={"slug": "castle-general"})
    tracker = client.get(f"/api/organizations/{token}").json()["tracker"]

    assert response.status_code == 201
    assert [g["slug"] for g in tracker] == ["castle-general"]
    assert tracker[0]["status"] == "interested"
    assert tracker[0]["source_url"].startswith("https://")
    assert tracker[0]["retrieved_on"] == "2026-11-23"


def test_saving_the_same_grant_twice_keeps_one_entry(client: TestClient) -> None:
    token = _new_org(client)

    client.post(f"/api/organizations/{token}/saved", json={"slug": "castle-general"})
    client.post(f"/api/organizations/{token}/saved", json={"slug": "castle-general"})

    assert len(client.get(f"/api/organizations/{token}").json()["tracker"]) == 1


def test_status_update_is_saved(client: TestClient) -> None:
    token = _new_org(client)
    client.post(f"/api/organizations/{token}/saved", json={"slug": "castle-general"})

    response = client.patch(
        f"/api/organizations/{token}/saved/castle-general", json={"status": "drafting"}
    )

    assert response.status_code == 200
    tracker = client.get(f"/api/organizations/{token}").json()["tracker"]
    assert tracker[0]["status"] == "drafting"


def test_invalid_status_edit_shows_error_and_keeps_saved_value(client: TestClient) -> None:
    token = _new_org(client)
    client.post(f"/api/organizations/{token}/saved", json={"slug": "castle-general"})
    client.patch(f"/api/organizations/{token}/saved/castle-general", json={"status": "drafting"})

    response = client.patch(
        f"/api/organizations/{token}/saved/castle-general", json={"status": "won"}
    )

    assert response.status_code == 422
    assert "drafting" in response.text  # the error lists the allowed statuses
    tracker = client.get(f"/api/organizations/{token}").json()["tracker"]
    assert tracker[0]["status"] == "drafting"


def test_unknown_token_is_not_found(client: TestClient) -> None:
    assert client.get("/api/organizations/not-a-real-token").status_code == 404
    saved = client.post("/api/organizations/not-a-real-token/saved", json={"slug": "castle-general"})
    assert saved.status_code == 404
    edit = client.patch(
        "/api/organizations/not-a-real-token/saved/castle-general", json={"status": "drafting"}
    )
    assert edit.status_code == 404


def test_saving_unknown_grant_is_not_found(client: TestClient) -> None:
    token = _new_org(client)

    response = client.post(f"/api/organizations/{token}/saved", json={"slug": "no-such-grant"})

    assert response.status_code == 404


def test_editing_a_grant_that_is_not_saved_is_not_found(client: TestClient) -> None:
    token = _new_org(client)

    response = client.patch(
        f"/api/organizations/{token}/saved/castle-general", json={"status": "drafting"}
    )

    assert response.status_code == 404
