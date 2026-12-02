"""Finding grants by meaning with pgvector, against a real database (rolled back)."""

from collections.abc import Iterator
from datetime import date

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.agent import EMBEDDING_DIMENSIONS, query_embedder
from app.db import get_conn
from app.main import app
from app.queries import matching_grants, nearest_grants, set_embedding

# A fake embedding: one dimension per topic word, so "kupuna" texts sit near each other.
TOPICS = ["kupuna", "keiki", "reef", "food"]


def fake_embed(text: str) -> list[float]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    for i, word in enumerate(TOPICS):
        if word in text.lower():
            vector[i] = 1.0
    vector[-1] = 0.01  # never all zeros, which has no direction
    return vector


async def fake_embed_query(text: str) -> list[float]:
    return fake_embed(text)


def _add_grant(conn: psycopg.Connection, slug: str, text: str) -> None:
    conn.execute(
        "INSERT INTO grants (slug, name, funder, source_url, eligibility_sentence, "
        "amount_text, retrieved_on) VALUES (%s, %s, 'Funder', 'https://example.org', "
        "%s, '$1', %s)",
        (slug, slug, text, date(2026, 11, 23)),
    )
    conn.execute(
        "INSERT INTO grant_islands (grant_id, island) "
        "SELECT id, 'statewide' FROM grants WHERE slug = %s",
        (slug,),
    )
    set_embedding(conn, slug, fake_embed(text))


@pytest.fixture
def search_conn(conn: psycopg.Connection) -> psycopg.Connection:
    # Only the test grants have embeddings, so results do not depend on seeded data.
    conn.execute("UPDATE grants SET embedding = NULL")
    _add_grant(conn, "t-kupuna", "Programs for kupuna and elders.")
    _add_grant(conn, "t-reef", "Reef restoration on Maui.")
    _add_grant(conn, "t-keiki", "Keiki after-school programs.")
    return conn


@pytest.fixture
def client(search_conn: psycopg.Connection) -> Iterator[TestClient]:
    def test_conn() -> Iterator[psycopg.Connection]:
        yield search_conn

    app.dependency_overrides[get_conn] = test_conn
    app.dependency_overrides[query_embedder] = lambda: fake_embed_query
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_nearest_grants_come_back_closest_first(search_conn: psycopg.Connection) -> None:
    nearest = nearest_grants(search_conn, fake_embed("we help kupuna"), limit=2)

    assert next(iter(nearest)) == "t-kupuna"
    assert len(nearest) == 2
    assert nearest["t-kupuna"] > 0.9


def test_shortlist_keeps_grants_that_have_no_embedding_yet(
    search_conn: psycopg.Connection,
) -> None:
    grants = matching_grants(search_conn, only=["t-kupuna"])

    slugs = {g["id"] for g in grants}
    assert "t-kupuna" in slugs
    assert "t-reef" not in slugs
    assert "castle-general" in slugs  # seeded grant, embedding cleared above


def test_search_endpoint_returns_grants_by_meaning(client: TestClient) -> None:
    response = client.get("/api/search", params={"q": "elder care for kupuna"})

    assert response.status_code == 200
    results = response.json()
    assert results[0]["slug"] == "t-kupuna"
    assert results[0]["source_url"].startswith("https://")
    assert results[0]["retrieved_on"] == "2026-11-23"


def test_search_endpoint_rejects_empty_query(client: TestClient) -> None:
    assert client.get("/api/search", params={"q": "  "}).status_code == 422


def test_matches_rank_the_closest_grant_first_when_scores_tie(client: TestClient) -> None:
    response = client.post(
        "/api/matches",
        json={
            "description": "We support kupuna in Hilo.",
            "org_type": "501(c)(3)",
            "island": "hawaii",
            "budget": 90000,
        },
    )

    assert response.status_code == 200
    assert response.json()["matches"][0]["slug"] == "t-kupuna"


def test_matches_still_work_when_embedding_fails(
    search_conn: psycopg.Connection, client: TestClient
) -> None:
    async def broken(text: str) -> list[float]:
        raise RuntimeError("gateway down")

    app.dependency_overrides[query_embedder] = lambda: broken
    response = client.post(
        "/api/matches",
        json={"org_type": "501(c)(3)", "island": "oahu", "budget": 350000},
    )

    assert response.status_code == 200
    slugs = [m["slug"] for m in response.json()["matches"]]
    assert {"t-kupuna", "t-reef", "castle-general"} <= set(slugs)


def test_matches_show_seeded_grants_with_sources(client: TestClient) -> None:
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

    body = response.json()
    assert body["follow_up_questions"] == []
    assert all(m["source_url"] and m["eligibility_sentence"] for m in body["matches"])
    assert "ola-maui-nui" in [r["slug"] for r in body["excluded"]]


def test_matches_ask_for_island_before_matching(client: TestClient) -> None:
    response = client.post("/api/matches", json={"org_type": "501(c)(3)", "budget": 350000})

    body = response.json()
    assert body["follow_up_questions"] == ["Which island is your organization on?"]
    assert body["matches"] == []
