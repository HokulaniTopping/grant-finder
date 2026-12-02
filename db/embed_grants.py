"""Embed every grant that has no embedding yet. Safe to run again; it skips done grants.

Run after adding or editing grant listings:  uv run python -m db.embed_grants
"""

import os

import psycopg
from dotenv import load_dotenv

from app.agent import gateway_embedder, grant_text
from app.queries import grants_without_embedding, set_embedding

load_dotenv()

# Commits at the end, rolls back everything on an error.
with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
    grants = grants_without_embedding(conn)
    if not grants:
        raise SystemExit("Every grant already has an embedding, so nothing was changed.")
    result = gateway_embedder().embed_documents_sync([grant_text(g) for g in grants])
    for grant, embedding in zip(grants, result.embeddings, strict=True):
        set_embedding(conn, str(grant["id"]), list(embedding))

print(f"Embedded {len(grants)} grants.")
