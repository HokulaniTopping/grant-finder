from pathlib import Path
from typing import Annotated

import logfire
import psycopg
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException
from fastapi import Query as QueryParam
from fastapi.responses import FileResponse
from pydantic import BaseModel, StringConstraints
from pydantic_ai.models import Model

from app import queries
from app.agent import (
    EmbedQuery,
    ExtractedProfile,
    ProfileFields,
    extract_profile,
    gateway_model,
    profile_text,
    query_embedder,
)
from app.db import get_conn
from app.rules import (
    GrantResult,
    MatchResults,
    TrackerStatus,
    hawaii_today,
    rank_grants,
    search_results,
)
from app.search import SHORTLIST_SIZE, similar_grants

# Local runs read .env; on Cloud Run the values come from Secret Manager instead.
load_dotenv()

app = FastAPI(title="Grant Finder")

# Sends traces only when LOGFIRE_TOKEN is set, so tests and CI send nothing.
logfire.configure(send_to_logfire="if-token-present", service_name="grant-finder", console=False)
logfire.instrument_pydantic_ai()
logfire.instrument_fastapi(app)


Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
]
Conn = Annotated[psycopg.Connection, Depends(get_conn)]
Embed = Annotated[EmbedQuery, Depends(query_embedder)]
Query = Annotated[
    str, QueryParam(min_length=1, max_length=500), StringConstraints(strip_whitespace=True)
]


class ProfileRequest(BaseModel):
    description: Description


class MatchRequest(ProfileFields):
    """The confirmed fields, plus the description so search can use its own words."""

    description: str | None = None


class NewOrganization(BaseModel):
    description: Description
    fields: ProfileFields


class SaveRequest(BaseModel):
    slug: str


class StatusRequest(BaseModel):
    status: TrackerStatus


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"{what} not found.")


PAGE = Path(__file__).parent / "static" / "index.html"


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(PAGE)


@app.get("/t/{token}", include_in_schema=False)
def tracker_page(token: str) -> FileResponse:
    """The same page; its script reads the token from the address and loads the tracker."""
    return FileResponse(PAGE)


@app.post("/api/profile")
async def profile(
    request: ProfileRequest, model: Annotated[Model, Depends(gateway_model)]
) -> ExtractedProfile:
    return await extract_profile(request.description, model)


@app.post("/api/matches")
async def matches(request: MatchRequest, conn: Conn, embed: Embed) -> MatchResults:
    fields = request.model_dump(exclude={"description"})
    text = profile_text(request.description, fields)
    similarity = await similar_grants(conn, embed, text, SHORTLIST_SIZE)
    grants = queries.matching_grants(conn, only=list(similarity) if similarity else None)
    return rank_grants(fields, grants, hawaii_today(), similarity)


@app.get("/api/search")
async def search(q: Query, conn: Conn, embed: Embed) -> list[GrantResult]:
    similarity = await similar_grants(conn, embed, q, limit=5)
    grants = queries.matching_grants(conn, only=list(similarity)) if similarity else []
    return search_results(grants, similarity, hawaii_today())


@app.post("/api/organizations", status_code=201)
def create_organization(request: NewOrganization, conn: Conn) -> dict[str, str]:
    fields = request.fields.model_dump()
    token = queries.create_organization(conn, request.description, fields)
    return {"access_token": token}


@app.get("/api/organizations/{token}")
def get_organization(token: str, conn: Conn) -> dict[str, object]:
    org = queries.organization(conn, token)
    if org is None:
        raise _not_found("Tracker")
    return {"organization": org, "tracker": queries.tracker_grants(conn, token)}


@app.post("/api/organizations/{token}/saved", status_code=201)
def save_grant(token: str, request: SaveRequest, conn: Conn) -> dict[str, str]:
    if not queries.save_grant(conn, token, request.slug):
        raise _not_found("Tracker or grant")
    return {"slug": request.slug}


@app.patch("/api/organizations/{token}/saved/{slug}")
def update_status(token: str, slug: str, request: StatusRequest, conn: Conn) -> dict[str, str]:
    if not queries.update_status(conn, token, slug, request.status):
        raise _not_found("Saved grant")
    return {"slug": slug, "status": request.status}
