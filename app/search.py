"""Find the grants nearest in meaning to a piece of text."""

import logfire
import psycopg

from app.agent import EmbedQuery
from app.queries import nearest_grants

# How many grants the database hands to the rules for one profile.
SHORTLIST_SIZE = 10


async def similar_grants(
    conn: psycopg.Connection, embed: EmbedQuery, text: str, limit: int
) -> dict[str, float]:
    """Slug -> similarity for the nearest grants, or {} when the text can't be embedded.

    An empty result makes matching fall back to every grant, so a gateway outage
    slows matching down instead of breaking it.
    """
    if not text.strip():
        return {}
    try:
        embedding = await embed(text)
    except Exception:  # noqa: BLE001 -- any gateway failure falls back the same way
        logfire.exception("Embedding failed; matching every grant instead")
        return {}
    return nearest_grants(conn, embedding, limit)
