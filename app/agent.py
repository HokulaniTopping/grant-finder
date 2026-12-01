"""AI logic: turn a plain-language nonprofit description into structured fields.

The model only extracts fields and quotes the words each one came from. Rules in
app/rules.py decide what happens next: a field whose quote is not in the
description is dropped, and missing required fields become follow-up questions.
"""

import os
from functools import cache
from typing import Literal, get_args

from pydantic import BaseModel, Field
from pydantic_ai import Agent
from pydantic_ai.models import Model
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.openai import OpenAIProvider

from app.rules import follow_up_questions, quote_in_text

DEFAULT_MODEL = "claude-haiku-5.5"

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
- island: use one of the listed keys. Fill it only when the description names the island
  or a town on it, and quote those words.
- budget: whole dollars, so "around $350k" is 350000.
- focus and needs: pick only from the allowed values, and include every one that fits.
  Programs for children or students are youth education; coding or science is STEM.
  "laptops" is equipment; "a summer program" is programs; "keep the lights on" or "salaries" is operating.
"""

profile_agent = Agent(output_type=ProfileFields, instructions=INSTRUCTIONS, name="profile")


@cache
def gateway_model() -> Model:
    """The chat model behind the course LLM gateway, configured from the environment."""
    provider = OpenAIProvider(
        base_url=os.environ["LLM_GATEWAY_URL"], api_key=os.environ["OPENAI_API_KEY"]
    )
    return OpenAIChatModel(os.environ.get("LLM_MODEL", DEFAULT_MODEL), provider=provider)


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
