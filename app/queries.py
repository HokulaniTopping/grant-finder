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
               grants.deadline, grants.deadline_note, grants.source_url,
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


def matching_grants(conn: psycopg.Connection) -> list[dict[str, object]]:
    """Every grant with its lists, in the shape the rules in app/rules.py expect.

    A grant with no accepted org types gets org_types None, so the org type rule
    reports "unknown" instead of treating it as open to everyone.
    """
    rows = conn.execute(
        """
        SELECT g.slug, g.name, g.funder, g.source_url, g.eligibility_sentence,
               g.amount_text, g.deadline, g.deadline_note,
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
        ORDER BY g.slug
        """
    ).fetchall()
    keys = (
        "id", "name", "funder", "source_url", "eligibility_sentence",
        "amount", "deadline", "deadline_note", "islands", "org_types",
        "focus_areas", "uses",
    )
    grants = [dict(zip(keys, row, strict=True)) for row in rows]
    for grant in grants:
        grant["org_types"] = grant["org_types"] or None
    return grants
