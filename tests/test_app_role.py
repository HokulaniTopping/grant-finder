"""The app's database role can do what the app does, and nothing else (rolled back)."""

import psycopg
import pytest
from psycopg import errors

from app import queries
from tests.test_search import fake_embed


@pytest.fixture
def app_conn(conn: psycopg.Connection) -> psycopg.Connection:
    """The test connection, switched to the app role for the rest of the test."""
    if not conn.execute("SELECT 1 FROM pg_roles WHERE rolname = 'grant_finder_app'").fetchone():
        pytest.skip("grant_finder_app role not created yet; run npx dbmate migrate")
    conn.execute("GRANT grant_finder_app TO CURRENT_USER")
    conn.execute("SET ROLE grant_finder_app")
    return conn


def _denied(conn: psycopg.Connection, sql: str) -> None:
    with pytest.raises(errors.InsufficientPrivilege), conn.transaction():
        conn.execute(sql)


def test_app_role_can_run_the_whole_app_flow(app_conn: psycopg.Connection) -> None:
    fields = {"org_type": "501(c)(3)", "island": "oahu", "focus": ["STEM"], "needs": ["equipment"]}
    token = queries.create_organization(app_conn, "Role test org", fields)

    assert queries.organization(app_conn, token) is not None
    assert queries.matching_grants(app_conn)
    queries.nearest_grants(app_conn, fake_embed("kupuna"), limit=3)
    assert queries.save_grant(app_conn, token, "castle-general")
    assert queries.update_status(app_conn, token, "castle-general", "drafting")
    assert queries.tracker_grants(app_conn, token)[0]["status"] == "drafting"


def test_app_role_cannot_delete_or_change_grants(app_conn: psycopg.Connection) -> None:
    _denied(app_conn, "DELETE FROM saved_grants")
    _denied(app_conn, "DELETE FROM organizations")
    _denied(app_conn, "UPDATE grants SET name = 'changed'")
    _denied(app_conn, "UPDATE grants SET embedding = NULL")
    _denied(app_conn, "INSERT INTO grants (slug) VALUES ('x')")
    _denied(app_conn, "UPDATE saved_grants SET organization_id = 1")
    _denied(app_conn, "UPDATE organizations SET access_token = 'stolen'")


def test_app_role_cannot_change_the_schema(app_conn: psycopg.Connection) -> None:
    _denied(app_conn, "CREATE TABLE sneaky (id int)")
    _denied(app_conn, "DROP TABLE saved_grants")
