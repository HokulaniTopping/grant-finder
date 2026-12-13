"""Profile extraction, run against a fake model so no API key or network is needed."""

import asyncio

from fastapi.testclient import TestClient
from pydantic_ai.models.test import TestModel

from app.agent import extract_profile, gateway_model
from app.main import app

SAMPLE = (
    "We're a 501(c)(3) on O'ahu with 4 staff. We run after-school coding and Hawaiian "
    "culture programs for about 60 middle schoolers in Waianae. Annual budget is around "
    "$350k. We want money for laptops and a summer program next year."
)

SAMPLE_OUTPUT = {
    "name": None,
    "org_type": "501(c)(3)",
    "island": "oahu",
    "location": "Waianae",
    "population": "middle school students",
    "budget": 350000,
    "focus": ["youth education", "STEM", "Hawaiian culture"],
    "needs": ["equipment", "programs"],
    "evidence": [
        {"field": "org_type", "quote": "501(c)(3)"},
        {"field": "island", "quote": "O'ahu"},
        {"field": "location", "quote": "Waianae"},
        {"field": "population", "quote": "60 middle schoolers"},
        {"field": "budget", "quote": "around $350k"},
        {"field": "focus", "quote": "after-school coding and Hawaiian culture programs"},
        {"field": "needs", "quote": "laptops and a summer program"},
    ],
}


def _extract(description: str, output: dict[str, object]):  # type: ignore[no-untyped-def]
    return asyncio.run(extract_profile(description, TestModel(custom_output_args=output)))


def test_ac1_sample_profile_fields_are_kept() -> None:
    result = _extract(SAMPLE, SAMPLE_OUTPUT)

    assert result.fields.org_type == "501(c)(3)"
    assert result.fields.island == "oahu"
    assert result.fields.budget == 350000
    assert "youth education" in result.fields.focus
    assert result.follow_up_questions == []


def test_field_whose_quote_is_not_in_profile_is_dropped() -> None:
    output = SAMPLE_OUTPUT | {
        "island": "hawaii",
        "evidence": [
            {"field": "org_type", "quote": "501(c)(3)"},
            {"field": "island", "quote": "Big Island"},
            {"field": "budget", "quote": "around $350k"},
        ],
    }

    result = _extract(SAMPLE, output)

    assert result.fields.island is None
    assert all(e.field != "island" for e in result.fields.evidence)


def test_field_without_any_quote_is_dropped() -> None:
    output = SAMPLE_OUTPUT | {"evidence": [{"field": "island", "quote": "O'ahu"}]}

    result = _extract(SAMPLE, output)

    assert result.fields.island == "oahu"
    assert result.fields.org_type is None
    assert result.fields.budget is None
    assert result.fields.focus == []


def test_short_profile_gets_follow_up_questions() -> None:
    output = {
        "name": None,
        "org_type": None,
        "island": None,
        "location": None,
        "population": "kupuna",
        "budget": None,
        "focus": ["health"],
        "needs": [],
        "evidence": [
            {"field": "population", "quote": "kupuna"},
            {"field": "focus", "quote": "help kupuna"},
        ],
    }

    result = _extract("we help kupuna", output)

    assert len(result.follow_up_questions) == 2  # org type and island; budget is optional


def test_profile_endpoint_returns_fields_and_questions() -> None:
    app.dependency_overrides[gateway_model] = lambda: TestModel(
        custom_output_args=SAMPLE_OUTPUT
    )
    try:
        response = TestClient(app).post("/api/profile", json={"description": SAMPLE})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    body = response.json()
    assert body["fields"]["island"] == "oahu"
    assert body["follow_up_questions"] == []


def test_profile_endpoint_rejects_empty_description() -> None:
    app.dependency_overrides[gateway_model] = lambda: TestModel()
    try:
        response = TestClient(app).post("/api/profile", json={"description": "   "})
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
