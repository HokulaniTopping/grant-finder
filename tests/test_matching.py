"""Ranking real grant listings for the sample profiles in docs/proposal.md."""

from datetime import date

from app.grants import load_grants
from app.rules import rank_grants

TODAY = date(2026, 11, 1)

OAHU_YOUTH = {
    "org_type": "501(c)(3)",
    "island": "oahu",
    "budget": 350000,
    "focus": ["youth education", "STEM", "Hawaiian culture"],
    "needs": ["equipment", "programs"],
}


def _slugs(results: list) -> list[str]:  # type: ignore[type-arg]
    return [r.slug for r in results]


def test_ac2_relevant_grants_first_and_other_islands_excluded_with_reason() -> None:
    results = rank_grants(OAHU_YOUTH, load_grants(), TODAY)

    assert results.follow_up_questions == []
    scores = [r.score for r in results.matches]
    assert scores == sorted(scores, reverse=True)
    assert "castle-general" in _slugs(results.matches)[:3]
    assert "kaiser-hawaii-community" == _slugs(results.matches)[-1]
    excluded = {r.slug: r for r in results.excluded}
    assert "ola-maui-nui" in excluded
    assert "Maui" in excluded["ola-maui-nui"].reason
    assert "ola-maui-nui" not in _slugs(results.matches)


def test_ac3_no_island_asks_for_location_and_does_not_match() -> None:
    profile = OAHU_YOUTH | {"island": None}

    results = rank_grants(profile, load_grants(), TODAY)

    assert "Which island is your organization on?" in results.follow_up_questions
    assert results.matches == []
    assert results.excluded == []
    assert results.closed == []


def test_closed_grant_is_listed_under_closed_not_matches() -> None:
    profile = OAHU_YOUTH | {"island": "kauai", "org_type": "nonprofit"}

    results = rank_grants(profile, load_grants(), TODAY)

    assert "kauai-cultural-fy2027" in _slugs(results.closed)
    assert "kauai-cultural-fy2027" not in _slugs(results.matches)


def test_fiscally_sponsored_group_excluded_from_501c3_only_grants() -> None:
    profile = {
        "org_type": "fiscally sponsored",
        "island": "maui",
        "budget": 50000,
        "focus": ["disaster recovery"],
        "needs": ["programs"],
    }

    results = rank_grants(profile, load_grants(), TODAY)

    excluded = {r.slug: r for r in results.excluded}
    assert "castle-general" in excluded
    assert "yours is fiscally sponsored" in excluded["castle-general"].reason
    assert _slugs(results.matches)[0] == "ola-maui-nui"


def test_every_result_shows_its_source() -> None:
    results = rank_grants(OAHU_YOUTH, load_grants(), TODAY)

    for result in results.matches + results.excluded + results.closed:
        assert result.source_url.startswith("https://")
        assert result.eligibility_sentence


def test_unknown_rules_are_listed_to_check_not_hidden() -> None:
    results = rank_grants(OAHU_YOUTH, load_grants(), TODAY)

    strong = next(r for r in results.matches if r.slug == "strong-foundation")
    assert any("organization types" in note for note in strong.to_check)
    assert any("Deadline" in note for note in strong.to_check)
    assert not any(note.endswith("..") for note in strong.to_check)


def test_match_reason_names_shared_focus_and_needs() -> None:
    results = rank_grants(OAHU_YOUTH, load_grants(), TODAY)

    castle = next(r for r in results.matches if r.slug == "castle-general")
    assert "youth education" in castle.reason
    assert "programs" in castle.reason
