"""Database connections for the routes, handed out as FastAPI dependencies."""

import os
from collections.abc import Iterator

import psycopg


def get_conn() -> Iterator[psycopg.Connection]:
    """One connection per request; commits when the request succeeds."""
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        yield conn
