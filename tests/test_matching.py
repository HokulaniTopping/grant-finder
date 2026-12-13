"""Ranking real grant listings for the sample profiles in docs/proposal.md."""

from datetime import date

from app.grants import load_grants
from app.rules import rank_grants, search_results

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


def test_more_similar_grant_ranks_first_when_scores_tie() -> None:
    grants = [g for g in load_grants() if g["id"] in ("castle-general", "strong-foundation")]
    similarity = {"castle-general": 0.2, "strong-foundation": 0.6}

    results = rank_grants(OAHU_YOUTH, grants, TODAY, similarity)

    assert _slugs(results.matches) == ["strong-foundation", "castle-general"]
    assert results.matches[0].similarity == 0.6


def test_results_show_when_each_listing_was_retrieved() -> None:
    results = rank_grants(OAHU_YOUTH, load_grants(), TODAY)

    assert all(r.retrieved_on == "2026-11-23" for r in results.matches)


def test_search_results_flag_closed_grants_closest_first() -> None:
    grants = load_grants()
    similarity = {"kauai-cultural-fy2027": 0.3, "castle-general": 0.5}

    results = search_results(grants, similarity, TODAY)

    assert [r.slug for r in results] == ["castle-general", "kauai-cultural-fy2027"]
    assert results[0].to_check == ()
    assert results[1].to_check == ("The deadline has passed.",)


def test_case2_hawaii_island_food_bank() -> None:
    profile = {
        "org_type": "501(c)(3)",
        "island": "hawaii",
        "budget": 1_200_000,
        "focus": ["food security"],
        "needs": ["operating"],
    }

    results = rank_grants(profile, load_grants(), TODAY)

    # The only food security listing is Maui County only, so it is excluded, with the reason.
    excluded = {r.slug: r for r in results.excluded}
    assert "Maui" in excluded["ola-maui-nui"].reason
    # Youth-only grants share nothing with a food bank, so they score 0 and rank below
    # the grant that pays operating costs.
    by_slug = {r.slug: r for r in results.matches}
    assert by_slug["strong-foundation"].score == 0
    assert _slugs(results.matches)[0] == "dhhl-rfp-27-005"


def test_case4_kauai_watershed_gets_environment_grants_first() -> None:
    profile = {
        "org_type": "501(c)(3)",
        "island": "kauai",
        "budget": 400_000,
        "focus": ["environment", "conservation"],
        "needs": ["programs"],
    }

    results = rank_grants(profile, load_grants(), TODAY)

    assert set(_slugs(results.matches)[:2]) == {"kosasa-cbes", "castle-general"}
    assert "conservation" in results.matches[0].reason
    assert "ola-maui-nui" in _slugs(results.excluded)


def test_case5_language_immersion_gets_culture_and_education_grants_first() -> None:
    profile = {
        "org_type": "501(c)(3)",
        "island": "oahu",
        "budget": 150_000,
        "focus": ["Hawaiian language", "Hawaiian culture", "youth education"],
        "needs": ["programs"],
    }

    results = rank_grants(profile, load_grants(), TODAY)

    top = _slugs(results.matches)[:3]
    assert "dhhl-rfp-27-002" in top  # Hawaiian culture
    assert {"castle-general", "strong-foundation"} & set(top)  # youth education
    # No listing names Hawaiian language yet, so the reasons stop at culture and education.
    assert not any("Hawaiian language" in r.reason for r in results.matches)


def test_profile_without_budget_still_gets_matches() -> None:
    profile = OAHU_YOUTH | {"budget": None}

    results = rank_grants(profile, load_grants(), TODAY)

    assert results.follow_up_questions == []
    assert _slugs(results.matches) == _slugs(rank_grants(OAHU_YOUTH, load_grants(), TODAY).matches)
