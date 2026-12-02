"""SQL queries the app runs, one function per question."""

import secrets

import psycopg


def _dicts(cur: psycopg.Cursor) -> list[dict[str, object]]:
    names = [col.name for col in cur.description or []]
    return [dict(zip(names, row, strict=True)) for row in cur.fetchall()]


def _names(value: object) -> list[str]:
    return [str(v) for v in value] if isinstance(value, list) else []


def create_organization(
    conn: psycopg.Connection, description: str, fields: dict[str, object]
) -> str:
    """Save a confirmed profile and return its new private access token."""
    token = secrets.token_urlsafe(16)
    row = conn.execute(
        """
        INSERT INTO organizations
            (access_token, description, name, org_type, island, location, population, budget)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id
        """,
        (
            token, description, fields.get("name"), fields.get("org_type"),
            fields.get("island"), fields.get("location"), fields.get("population"),
            fields.get("budget"),
        ),
    ).fetchone()
    assert row is not None
    conn.execute(
        """
        INSERT INTO organization_focus_areas (organization_id, focus_area_id)
        SELECT %s, id FROM focus_areas WHERE name = ANY(%s)
        """,
        (row[0], _names(fields.get("focus"))),
    )
    conn.execute(
        """
        INSERT INTO organization_needs (organization_id, funding_use_id)
        SELECT %s, id FROM funding_uses WHERE name = ANY(%s)
        """,
        (row[0], _names(fields.get("needs"))),
    )
    return token


def organization(conn: psycopg.Connection, access_token: str) -> dict[str, object] | None:
    """An organization's saved profile with its focus areas and needs, or None."""
    cur = conn.execute(
        """
        SELECT o.name, o.description, o.org_type, o.island, o.location,
               o.population, o.budget,
               ARRAY(SELECT f.name FROM organization_focus_areas of
                     JOIN focus_areas f ON f.id = of.focus_area_id
                     WHERE of.organization_id = o.id ORDER BY f.name) AS focus,
               ARRAY(SELECT u.name FROM organization_needs n
                     JOIN funding_uses u ON u.id = n.funding_use_id
                     WHERE n.organization_id = o.id ORDER BY u.name) AS needs
        FROM organizations o
        WHERE o.access_token = %s
        """,
        (access_token,),
    )
    rows = _dicts(cur)
    return rows[0] if rows else None


def tracker_grants(conn: psycopg.Connection, access_token: str) -> list[dict[str, object]]:
    """The grants on an organization's tracker, soonest deadline first."""
    cur = conn.execute(
        """
        SELECT grants.slug, grants.name, grants.funder, grants.amount_text AS amount,
               grants.deadline, grants.deadline_note, grants.retrieved_on, grants.source_url,
               saved_grants.status, saved_grants.updated_at
        FROM organizations
        JOIN saved_grants ON saved_grants.organization_id = organizations.id
        JOIN grants ON grants.id = saved_grants.grant_id
        WHERE organizations.access_token = %s
        ORDER BY grants.deadline NULLS LAST, grants.name
        """,
        (access_token,),
    )
    return _dicts(cur)


def save_grant(conn: psycopg.Connection, access_token: str, slug: str) -> bool:
    """Put a grant on the tracker. False when the organization or grant does not exist."""
    cur = conn.execute(
        """
        INSERT INTO saved_grants (organization_id, grant_id)
        SELECT o.id, g.id FROM organizations o, grants g
        WHERE o.access_token = %s AND g.slug = %s
        ON CONFLICT (organization_id, grant_id) DO NOTHING
        """,
        (access_token, slug),
    )
    if cur.rowcount == 1:
        return True
    return bool(
        conn.execute(
            """
            SELECT 1 FROM saved_grants s
            JOIN organizations o ON o.id = s.organization_id
            JOIN grants g ON g.id = s.grant_id
            WHERE o.access_token = %s AND g.slug = %s
            """,
            (access_token, slug),
        ).fetchone()
    )


def update_status(conn: psycopg.Connection, access_token: str, slug: str, status: str) -> bool:
    """Change a saved grant's status. False when that grant is not on the tracker."""
    cur = conn.execute(
        """
        UPDATE saved_grants s
        SET status = %s, updated_at = now()
        FROM organizations o, grants g
        WHERE s.organization_id = o.id AND s.grant_id = g.id
          AND o.access_token = %s AND g.slug = %s
        """,
        (status, access_token, slug),
    )
    return cur.rowcount == 1


def matching_grants(
    conn: psycopg.Connection, only: list[str] | None = None
) -> list[dict[str, object]]:
    """Grants with their lists, in the shape the rules in app/rules.py expect.

    With `only`, returns those grants plus every grant not embedded yet, so a
    grant is never left out of matching just because it has no embedding.
    A grant with no accepted org types gets org_types None, so the org type rule
    reports "unknown" instead of treating it as open to everyone.
    """
    rows = conn.execute(
        """
        SELECT g.slug, g.name, g.funder, g.source_url, g.eligibility_sentence,
               g.amount_text, g.deadline, g.deadline_note, g.retrieved_on,
               ARRAY(SELECT island FROM grant_islands
                     WHERE grant_id = g.id ORDER BY island),
               ARRAY(SELECT org_type FROM grant_org_types
                     WHERE grant_id = g.id ORDER BY org_type),
               ARRAY(SELECT f.name FROM grant_focus_areas gf
                     JOIN focus_areas f ON f.id = gf.focus_area_id
                     WHERE gf.grant_id = g.id ORDER BY f.name),
               ARRAY(SELECT u.name FROM grant_funding_uses gu
                     JOIN funding_uses u ON u.id = gu.funding_use_id
                     WHERE gu.grant_id = g.id ORDER BY u.name)
        FROM grants g
        WHERE %(only)s::text[] IS NULL
           OR g.slug = ANY(%(only)s::text[])
           OR g.embedding IS NULL
        ORDER BY g.slug
        """,
        {"only": only},
    ).fetchall()
    keys = (
        "id", "name", "funder", "source_url", "eligibility_sentence",
        "amount", "deadline", "deadline_note", "retrieved_on", "islands",
        "org_types", "focus_areas", "uses",
    )
    grants = [dict(zip(keys, row, strict=True)) for row in rows]
    for grant in grants:
        grant["org_types"] = grant["org_types"] or None
    return grants


def _vector(values: list[float]) -> str:
    return "[" + ",".join(repr(float(v)) for v in values) + "]"


def nearest_grants(
    conn: psycopg.Connection, embedding: list[float], limit: int
) -> dict[str, float]:
    """The grants nearest in meaning, closest first, as slug -> cosine similarity."""
    rows = conn.execute(
        """
        SELECT slug, 1 - (embedding <=> %(v)s::vector) AS similarity
        FROM grants
        WHERE embedding IS NOT NULL
        ORDER BY embedding <=> %(v)s::vector
        LIMIT %(limit)s
        """,
        {"v": _vector(embedding), "limit": limit},
    ).fetchall()
    return {slug: float(similarity) for slug, similarity in rows}


def grants_without_embedding(conn: psycopg.Connection) -> list[dict[str, object]]:
    """Grants that still need an embedding, with the fields their text is built from."""
    missing = {
        row[0]
        for row in conn.execute("SELECT slug FROM grants WHERE embedding IS NULL").fetchall()
    }
    return [g for g in matching_grants(conn) if g["id"] in missing]


def set_embedding(conn: psycopg.Connection, slug: str, embedding: list[float]) -> None:
    """Store a grant's embedding."""
    conn.execute(
        "UPDATE grants SET embedding = %s::vector WHERE slug = %s", (_vector(embedding), slug)
    )
