"""AI logic: extract structured fields from a description, and embed text for search.

The model only extracts fields and quotes the words each one came from. Rules in
app/rules.py decide what happens next: a field whose quote is not in the
description is dropped, and missing required fields become follow-up questions.
Embeddings place grants and profiles by meaning, so the database can find the
grants nearest to a profile before the rules check them.
"""

import os
from collections.abc import Awaitable, Callable
from functools import cache
from typing import Literal, get_args

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.embeddings import Embedder
from pydantic_ai.embeddings.openai import OpenAIEmbeddingModel
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.rules import follow_up_questions, quote_in_text

DEFAULT_MODEL = "claude-haiku-5.5"
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_DIMENSIONS = 1536  # matches grants.embedding vector(1536)

EmbedQuery = Callable[[str], Awaitable[list[float]]]

Island = Literal[
    "oahu", "maui", "hawaii", "kauai", "molokai", "lanai", "niihau", "kahoolawe"
]
FocusArea = Literal[
    "youth education",
    "STEM",
    "Hawaiian culture",
    "Hawaiian language",
    "food security",
    "environment",
    "conservation",
    "health",
    "community development",
    "disaster recovery",
]
FundingUse = Literal["programs", "equipment", "capital", "operating", "events"]
FieldName = Literal[
    "name", "org_type", "island", "location", "population", "budget", "focus", "needs"
]


class Evidence(BaseModel):
    """The exact words in the description that a field was taken from."""

    field: FieldName
    quote: str = Field(description="Copied word for word from the description.")


class ProfileFields(BaseModel):
    """Structured fields for one organization. Unknown values stay empty."""

    name: str | None = None
    org_type: str | None = Field(
        default=None, description='Legal type, e.g. "501(c)(3)" or "fiscally sponsored".'
    )
    island: Island | None = None
    location: str | None = Field(default=None, description="Town or district.")
    population: str | None = Field(default=None, description="Who the organization serves.")
    budget: int | None = Field(
        default=None, ge=0, le=2_000_000_000, description="Annual budget in dollars."
    )
    focus: list[FocusArea] = []
    needs: list[FundingUse] = []
    evidence: list[Evidence] = []


class ExtractedProfile(BaseModel):
    fields: ProfileFields
    follow_up_questions: list[str]


INSTRUCTIONS = """\
You read a short description of a Hawaii nonprofit and fill in its profile fields.

Rules:
- Only fill a field when the description states it. Never guess. Leave it empty otherwise.
- For every field you fill, add one evidence entry whose quote is copied word for word
  from the description. A field without a matching quote will be thrown away.
- org_type: the organization's legal type, using one of these when it fits:
  "501(c)(3)", "fiscally sponsored", "nonprofit", or "public school". A school run by
  the state or a district is a "public school"; "501c3" is "501(c)(3)"; a group with a
  fiscal sponsor is "fiscally sponsored".
- island: use one of the listed keys. Fill it only when the description names the island
  or a town on it, and quote those words.
- budget: whole dollars, so "around $350k" is 350000.
- focus and needs: pick only from the allowed values, and include every one that fits.
  Programs for children or students are youth education; coding or science is STEM.
  "laptops" is equipment; "a summer program" is programs; "keep the lights on" or "salaries" is operating.
"""

profile_agent = Agent(output_type=ProfileFields, instructions=INSTRUCTIONS, name="profile")


@cache
def _gateway() -> OpenAIProvider:
    return OpenAIProvider(
        base_url=os.environ["LLM_GATEWAY_URL"], api_key=os.environ["OPENAI_API_KEY"]
    )


@cache
def gateway_model() -> Model:
    """The chat model behind the course LLM gateway, configured from the environment."""
    return OpenAIChatModel(os.environ.get("LLM_MODEL", DEFAULT_MODEL), provider=_gateway())


@cache
def gateway_embedder() -> Embedder:
    """The embedding model behind the course LLM gateway."""
    name = os.environ.get("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
    return Embedder(OpenAIEmbeddingModel(name, provider=_gateway()))


async def embed_query(text: str) -> list[float]:
    """Embed a profile or search text through the gateway."""
    result = await gateway_embedder().embed_query(text)
    return list(result.embeddings[0])


def query_embedder() -> EmbedQuery:
    """FastAPI dependency for the embedding function; tests swap in a fake."""
    return embed_query


def _joined(values: object) -> str:
    return ", ".join(str(v) for v in values) if isinstance(values, list) else ""


def grant_text(grant: dict[str, object]) -> str:
    """The text a grant is embedded from: what it funds and who may apply."""
    return "\n".join(
        [
            f"{grant['name']} from {grant['funder']}.",
            f"Funds: {_joined(grant.get('focus_areas'))}.",
            f"Pays for: {_joined(grant.get('uses'))}.",
            f"Who may apply: {grant['eligibility_sentence']}",
        ]
    )


def profile_text(description: str | None, fields: dict[str, object]) -> str:
    """The text a profile is searched by: its own words, plus the confirmed fields."""
    parts = [description or ""]
    for label, key in (("Focus", "focus"), ("Needs", "needs"), ("Serves", "population")):
        value = _joined(fields.get(key)) if key != "population" else fields.get(key)
        if value:
            parts.append(f"{label}: {value}.")
    return " ".join(p for p in parts if p).strip()


def keep_supported(description: str, fields: ProfileFields) -> ProfileFields:
    """Drop every field that has no quote actually found in the description."""
    evidence = [e for e in fields.evidence if quote_in_text(e.quote, description)]
    supported = {e.field for e in evidence}
    empty = ProfileFields()
    updates = {
        name: getattr(empty, name) for name in get_args(FieldName) if name not in supported
    }
    return fields.model_copy(update=updates | {"evidence": evidence})


async def extract_profile(description: str, model: Model) -> ExtractedProfile:
    """Extract fields from a description and list the questions still to ask."""
    result = await profile_agent.run(description, model=model)
    fields = keep_supported(description, result.output)
    return ExtractedProfile(
        fields=fields, follow_up_questions=follow_up_questions(fields.model_dump())
    )
