"""Business rules for the Grant Finder app."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo


def requires_location(profile: dict[str, object]) -> bool:
    """Return True when a profile is missing enough location data to match grants safely.

    The proposal says the app should ask for the location before matching when the
    user has not provided one. This keeps the app from guessing and allows a clear,
    testable rule.
    """
    island = profile.get("island")
    location = profile.get("location")
    return not bool(island or location)


def hawaii_today() -> date:
    """Today's date in Hawaii, which decides whether a deadline has passed."""
    return datetime.now(ZoneInfo("Pacific/Honolulu")).date()


# Where a saved grant is in the application process. The database allows the same set.
TrackerStatus = Literal["interested", "drafting", "submitted", "awarded", "declined"]

DeadlineStatus = Literal["open", "closed", "unknown"]


def deadline_status(grant: dict[str, object], today: date) -> DeadlineStatus:
    """Classify a grant's deadline as open, closed, or unknown.

    The proposal says a grant whose deadline has already passed should not be shown
    as a match and should be listed under "Closed" instead. A deadline on `today`
    is still open. A missing or unreadable deadline is "unknown" so the app never
    guesses whether a nonprofit can still apply.
    """
    raw = grant.get("deadline")
    if isinstance(raw, datetime):
        deadline = raw.date()
    elif isinstance(raw, date):
        deadline = raw
    elif isinstance(raw, str):
        try:
            deadline = date.fromisoformat(raw.strip())
        except ValueError:
            return "unknown"
    else:
        return "unknown"
    return "open" if deadline >= today else "closed"


EligibilityStatus = Literal["eligible", "ineligible", "unknown"]


@dataclass(frozen=True)
class Eligibility:
    """The outcome of one eligibility rule, with the reason shown to the user."""

    status: EligibilityStatus
    reason: str


# Spellings people use for each island, mapped to one key.
_ISLAND_ALIASES = {
    "oahu": "oahu",
    "maui": "maui",
    "hawaii": "hawaii",
    "hawaii island": "hawaii",
    "big island": "hawaii",
    "kauai": "kauai",
    "molokai": "molokai",
    "lanai": "lanai",
    "niihau": "niihau",
    "kahoolawe": "kahoolawe",
}
_STATEWIDE = "statewide"

# How each island key is written when shown to the user.
_ISLAND_NAMES = {
    "oahu": "Oʻahu",
    "maui": "Maui",
    "hawaii": "Hawaiʻi Island",
    "kauai": "Kauaʻi",
    "molokai": "Molokaʻi",
    "lanai": "Lānaʻi",
    "niihau": "Niʻihau",
    "kahoolawe": "Kahoʻolawe",
}


def _island_name(name: str) -> str:
    return _ISLAND_NAMES.get(normalize_island(name) or "", name)


def normalize_island(name: str) -> str | None:
    """Return a single key for an island name, or None if it is not a Hawaii island.

    Ignores case, the ʻokina, apostrophes, and macrons, so "O'ahu", "Oʻahu", and
    "Oahu" all match.
    """
    cleaned = name.strip().lower()
    for mark in ("ʻ", "'", "‘", "’", "`"):
        cleaned = cleaned.replace(mark, "")
    cleaned = cleaned.translate(str.maketrans("āēīōū", "aeiou"))
    if cleaned == _STATEWIDE:
        return _STATEWIDE
    return _ISLAND_ALIASES.get(cleaned)


def island_eligibility(profile: dict[str, object], grant: dict[str, object]) -> Eligibility:
    """Decide whether a grant's island restriction allows the organization's island.

    A grant lists the islands it serves in "islands". An empty list or "Statewide"
    means any island. A grant with no "islands" key, or a profile with no island,
    is "unknown" rather than a guess.
    """
    islands = grant.get("islands")
    if not isinstance(islands, list):
        return Eligibility("unknown", "The grant does not say which islands it serves.")
    allowed = {normalize_island(str(name)) for name in islands}
    if not islands or _STATEWIDE in allowed:
        return Eligibility("eligible", "Open to organizations on any island.")
    org_island = profile.get("island")
    if not isinstance(org_island, str) or normalize_island(org_island) is None:
        return Eligibility("unknown", "Your island is not known yet.")
    if normalize_island(org_island) in allowed:
        return Eligibility("eligible", f"Open to organizations on {_island_name(org_island)}.")
    served = ", ".join(_island_name(str(name)) for name in islands)
    return Eligibility("ineligible", f"Only open to organizations on {served}.")


def _normalize_org_type(value: str) -> str:
    return "".join(value.lower().split()).replace("(", "").replace(")", "")


def org_type_eligibility(profile: dict[str, object], grant: dict[str, object]) -> Eligibility:
    """Decide whether the organization's legal type is one the grant accepts.

    A grant lists accepted types in "org_types", such as "501(c)(3)" or
    "fiscally sponsored". A missing list on either side is "unknown". The
    comparison ignores case, spaces, and parentheses, so "501c3" matches "501(c)(3)".
    A 501(c)(3) also qualifies for a grant that accepts any "nonprofit".
    """
    accepted = grant.get("org_types")
    if not isinstance(accepted, list) or not accepted:
        return Eligibility("unknown", "The grant does not say which organization types qualify.")
    org_type = profile.get("org_type")
    if not isinstance(org_type, str) or not org_type.strip():
        return Eligibility("unknown", "Your organization type is not known yet.")
    accepted_keys = {_normalize_org_type(str(t)) for t in accepted}
    org_key = _normalize_org_type(org_type)
    if org_key in accepted_keys or (org_key == "501c3" and "nonprofit" in accepted_keys):
        return Eligibility("eligible", f"Accepts {org_type} organizations.")
    allowed = ", ".join(str(t) for t in accepted)
    return Eligibility(
        "ineligible", f"Only accepts {allowed} organizations; yours is {org_type}."
    )


# Fields the app must have before matching, in the order it asks for them. Budget is
# not one: no eligibility rule uses it, and users may not want to share it up front.
REQUIRED_FIELDS = (
    ("org_type", "What type of organization are you, such as a 501(c)(3) or fiscally sponsored?"),
    ("island", "Which island is your organization on?"),
)


def follow_up_questions(profile: dict[str, object]) -> list[str]:
    """Return the questions to ask before matching, one per missing required field.

    An empty list means the profile has enough to match. A location given in place
    of an island counts as the island, as in `requires_location`.
    """
    questions = []
    for field, question in REQUIRED_FIELDS:
        if field == "island":
            if requires_location(profile):
                questions.append(question)
        elif profile.get(field) in (None, "", []):
            questions.append(question)
    return questions


def _lowered(values: object) -> set[str]:
    if not isinstance(values, list):
        return set()
    return {str(v).strip().lower() for v in values}


def match_score(profile: dict[str, object], grant: dict[str, object]) -> int:
    """Score how well a grant fits; higher ranks first.

    Each of the organization's focus areas that the grant also funds is worth 2.
    Each of its needs that the grant pays for ("uses") is worth 1. Matching ignores
    case. Missing lists score 0.
    """
    focus = _lowered(profile.get("focus")) & _lowered(grant.get("focus_areas"))
    needs = _lowered(profile.get("needs")) & _lowered(grant.get("uses"))
    return 2 * len(focus) + len(needs)


def _plain_text(text: str) -> str:
    cleaned = text.lower()
    for mark in ("ʻ", "'", "‘", "’", "`"):
        cleaned = cleaned.replace(mark, "")
    cleaned = cleaned.translate(str.maketrans("āēīōū", "aeiou"))
    return " ".join(cleaned.split())


def quote_in_text(quote: str, text: str) -> bool:
    """Return True when the quote really appears in the text.

    Every extracted profile field must point to the words it came from. A field
    whose quote is not in the user's description is treated as a guess and
    dropped. Matching ignores case, spacing, the ʻokina, apostrophes, and macrons.
    An empty quote never counts.
    """
    needle = _plain_text(quote)
    return bool(needle) and needle in _plain_text(text)


@dataclass(frozen=True)
class GrantResult:
    """One grant as shown to the user, with the source its reason is based on."""

    slug: str
    name: str
    funder: str
    amount: str
    deadline: str | None
    deadline_note: str | None
    source_url: str
    eligibility_sentence: str
    score: int
    reason: str
    to_check: tuple[str, ...] = ()
    retrieved_on: str | None = None
    similarity: float | None = None


@dataclass(frozen=True)
class MatchResults:
    """Grants sorted into matches, exclusions, and closed, or the questions to ask first."""

    follow_up_questions: list[str]
    matches: list[GrantResult]
    excluded: list[GrantResult]
    closed: list[GrantResult]


def _shared(
    profile: dict[str, object], grant: dict[str, object], mine: str, theirs: str
) -> list[str]:
    wanted = _lowered(profile.get(mine))
    raw = grant.get(theirs)
    return [str(v) for v in raw if str(v).lower() in wanted] if isinstance(raw, list) else []


def _fit_reason(profile: dict[str, object], grant: dict[str, object]) -> str:
    focus = _shared(profile, grant, "focus", "focus_areas")
    needs = _shared(profile, grant, "needs", "uses")
    if focus and needs:
        return f"Funds {', '.join(focus)}; pays for {', '.join(needs)}."
    if focus:
        return f"Funds {', '.join(focus)}."
    if needs:
        return f"Pays for {', '.join(needs)}."
    return "You look eligible, but it shares none of your focus areas or needs."


def _date_text(raw: object) -> str | None:
    if isinstance(raw, date):
        return raw.isoformat()
    return str(raw) if raw else None


def _result(
    grant: dict[str, object],
    score: int,
    reason: str,
    to_check: list[str],
    similarity: float | None = None,
) -> GrantResult:
    note = grant.get("deadline_note")
    return GrantResult(
        slug=str(grant["id"]),
        name=str(grant["name"]),
        funder=str(grant["funder"]),
        amount=str(grant["amount"]),
        deadline=_date_text(grant.get("deadline")),
        deadline_note=str(note) if note else None,
        source_url=str(grant["source_url"]),
        eligibility_sentence=str(grant["eligibility_sentence"]),
        score=score,
        reason=reason,
        to_check=tuple(to_check),
        retrieved_on=_date_text(grant.get("retrieved_on")),
        similarity=similarity,
    )


def _rank_key(result: GrantResult) -> tuple[int, float, bool, str, str]:
    # Highest score first, then closest in meaning, then the soonest deadline,
    # with unknown deadlines last.
    closeness = -(result.similarity or 0.0)
    return (-result.score, closeness, result.deadline is None, result.deadline or "", result.name)


def rank_grants(
    profile: dict[str, object],
    grants: list[dict[str, object]],
    today: date,
    similarity: dict[str, float] | None = None,
) -> MatchResults:
    """Sort grants into ranked matches, exclusions with a reason, and closed grants.

    Nothing is matched while a required field is missing; the questions come back
    instead. A grant that fails the island or org type rule is excluded with that
    rule's reason. An eligible grant whose deadline has passed is closed. Both of
    those lists are sorted by name. Every
    other grant is a match, ranked by match_score, with ties going to the grant
    closest in meaning to the profile (`similarity`, by slug). Rules that could not decide, and
    unlisted deadlines, are listed under to_check rather than hidden.
    """
    questions = follow_up_questions(profile)
    if questions:
        return MatchResults(questions, [], [], [])
    matches, excluded, closed = [], [], []
    for grant in grants:
        checks = [island_eligibility(profile, grant), org_type_eligibility(profile, grant)]
        failed = [c.reason for c in checks if c.status == "ineligible"]
        to_check = [c.reason for c in checks if c.status == "unknown"]
        status = deadline_status(grant, today)
        if failed:
            excluded.append(_result(grant, 0, " ".join(failed), to_check))
        elif status == "closed":
            closed.append(_result(grant, 0, "The deadline has passed.", to_check))
        else:
            if status == "unknown":
                note = str(grant.get("deadline_note") or "check the source").rstrip(".")
                to_check.append(f"Deadline not listed: {note}.")
            score = match_score(profile, grant)
            close = (similarity or {}).get(str(grant["id"]))
            matches.append(_result(grant, score, _fit_reason(profile, grant), to_check, close))
    by_name = sorted(excluded, key=lambda r: r.name), sorted(closed, key=lambda r: r.name)
    return MatchResults([], sorted(matches, key=_rank_key), *by_name)


def search_results(
    grants: list[dict[str, object]], similarity: dict[str, float], today: date
) -> list[GrantResult]:
    """Grants found by meaning, closest first.

    Eligibility rules are not applied, but a grant whose deadline has passed says so.
    """
    found = [g for g in grants if str(g["id"]) in similarity]
    found.sort(key=lambda g: -similarity[str(g["id"])])
    results = []
    for g in found:
        closed = deadline_status(g, today) == "closed"
        notes = ["The deadline has passed."] if closed else []
        reason = "Close in meaning to your search."
        results.append(_result(g, 0, reason, notes, similarity[str(g["id"])]))
    return results
