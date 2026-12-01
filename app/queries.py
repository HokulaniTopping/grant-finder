"""SQL queries the app runs, one function per question."""

from datetime import date

import psycopg


def tracker_grants(
    conn: psycopg.Connection, access_token: str
) -> list[tuple[str, str, date | None]]:
    """The grants on an organization's tracker, as (name, status, deadline)."""
    return conn.execute(
        """
        SELECT grants.name, saved_grants.status, grants.deadline
        FROM organizations
        JOIN saved_grants ON saved_grants.organization_id = organizations.id
        JOIN grants ON grants.id = saved_grants.grant_id
        WHERE organizations.access_token = %s
        ORDER BY grants.deadline NULLS LAST, grants.name
        """,
        (access_token,),
    ).fetchall()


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
