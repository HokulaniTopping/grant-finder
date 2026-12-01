"""Database connections for the routes, handed out as FastAPI dependencies."""

import os
from collections.abc import Iterator
from typing import Annotated

import psycopg
from fastapi import Depends

from app.queries import matching_grants


def get_conn() -> Iterator[psycopg.Connection]:
    """One connection per request; commits when the request succeeds."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        yield conn


def load_matching_grants(
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
) -> list[dict[str, object]]:
    return matching_grants(conn)
