from typing import Annotated

import logfire
from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, StringConstraints
from pydantic_ai.models import Model

from app.agent import ExtractedProfile, ProfileFields, extract_profile, gateway_model
from app.db import load_matching_grants
from app.rules import MatchResults, hawaii_today, rank_grants

# Local runs read .env; on Cloud Run the values come from Secret Manager instead.
load_dotenv()

app = FastAPI(title="Grant Finder")

# Sends traces only when LOGFIRE_TOKEN is set, so tests and CI send nothing.
logfire.configure(send_to_logfire="if-token-present", service_name="grant-finder", console=False)
logfire.instrument_pydantic_ai()
logfire.instrument_fastapi(app)


class ProfileRequest(BaseModel):
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]


@app.get("/", response_class=HTMLResponse)
def home() -> str:
    return """
    <html>
      <head><title>Grant Finder</title></head>
      <body>
        <h1>Grant Finder</h1>
        <form>
          <label for="org-profile">Organization profile</label>
          <textarea id="org-profile" name="org-profile" rows="6" cols="60"></textarea>
          <br><br>
          <button type="submit">Find grants</button>
        </form>
      </body>
    </html>
    """


@app.post("/api/profile")
async def profile(
    request: ProfileRequest, model: Annotated[Model, Depends(gateway_model)]
) -> ExtractedProfile:
    return await extract_profile(request.description, model)


@app.post("/api/matches")
def matches(
    fields: ProfileFields,
    grants: Annotated[list[dict[str, object]], Depends(load_matching_grants)],
) -> MatchResults:
    return rank_grants(fields.model_dump(), grants, hawaii_today())
