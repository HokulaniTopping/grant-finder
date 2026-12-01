import os
from collections.abc import Iterator

import psycopg
import pytest
from dotenv import load_dotenv

load_dotenv()


@pytest.fixture
def conn() -> Iterator[psycopg.Connection]:
    """A Neon connection whose changes are all rolled back after the test."""
    if not os.getenv("DATABASE_URL"):
        pytest.skip("DATABASE_URL is not set")
    with (
        psycopg.connect(os.environ["DATABASE_URL"]) as conn,
        conn.transaction(force_rollback=True),
    ):
        yield conn
