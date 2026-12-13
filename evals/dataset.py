"""The Grant Finder eval set: profiles in, extracted fields and grant matches out.

Version this file like code. Changing a case or an expected value is a new
dataset version (DATASET_VERSION), so results from different versions are not
compared as if they were the same test.
"""

from dataclasses import dataclass
from datetime import date

from pydantic import BaseModel
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.models import Model
from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import (
    EvaluationReason,
    Evaluator,
    EvaluatorContext,
    EvaluatorOutput,
)
from pydantic_evals.evaluators.llm_as_a_judge import judge_input_output

from app.agent import extract_profile
from app.grants import load_grants
from app.rules import REQUIRED_FIELDS, rank_grants

DATASET_VERSION = "v3"  # v2 added r1-real-interview; v3 makes budget optional

# Deadlines are judged on this date in every run, so "closed" never drifts.
EVAL_DATE = date(2026, 11, 20)


class ProfileInput(BaseModel):
    description: str


class Expected(BaseModel):
    """What a correct run produces. Empty values mean "not stated, so stay empty"."""

    island: str | None = None
    org_type: str | None = None
    budget: int | None = None
    focus_includes: list[str] = []
    asks: list[str] = []  # required fields the app must ask about: org_type, island
    matched: list[str] = []  # grant slugs that must be shown as matches
    not_matched: list[str] = []  # grant slugs that must be excluded or closed, never matched


class RunOutput(BaseModel):
    fields: dict[str, object]
    asks: list[str]
    matches: list[str]
    excluded: list[str]
    closed: list[str]


async def run_profile(description: str, model: Model) -> RunOutput:
    """The app's real path: AI extraction, then the matching rules on data/grants.json."""
    extracted = await extract_profile(description, model)
    fields = extracted.fields.model_dump(exclude={"evidence"})
    questions = set(extracted.follow_up_questions)
    results = rank_grants(fields, load_grants(), EVAL_DATE)
    return RunOutput(
        fields=fields,
        asks=[field for field, question in REQUIRED_FIELDS if question in questions],
        matches=[r.slug for r in results.matches],
        excluded=[r.slug for r in results.excluded],
        closed=[r.slug for r in results.closed],
    )


def _org_key(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    return "".join(value.lower().split()).replace("(", "").replace(")", "")


@dataclass
class IslandAndOrgType(Evaluator[ProfileInput, RunOutput, None]):
    """Deterministic: island and org type exactly right, including "not stated"."""

    def evaluate(self, ctx: EvaluatorContext[ProfileInput, RunOutput, None]) -> EvaluatorOutput:
        expected = ctx.expected_output
        assert isinstance(expected, Expected)
        got_island, got_type = ctx.output.fields.get("island"), ctx.output.fields.get("org_type")
        ok = got_island == expected.island and _org_key(got_type) == _org_key(expected.org_type)
        reason = f"island={got_island!r} org_type={got_type!r}"
        return EvaluationReason(ok, reason)


@dataclass
class BudgetWithin10Percent(Evaluator[ProfileInput, RunOutput, None]):
    """Deterministic: budget within 10% of the stated amount, or empty when not stated."""

    def evaluate(self, ctx: EvaluatorContext[ProfileInput, RunOutput, None]) -> EvaluatorOutput:
        expected = ctx.expected_output
        assert isinstance(expected, Expected)
        got = ctx.output.fields.get("budget")
        if expected.budget is None:
            return EvaluationReason(got is None, f"budget={got!r}")
        ok = isinstance(got, int) and abs(got - expected.budget) <= 0.1 * expected.budget
        return EvaluationReason(ok, f"budget={got!r}")


@dataclass
class FocusFound(Evaluator[ProfileInput, RunOutput, None]):
    """Deterministic: share of the expected focus areas that were extracted (0 to 1)."""

    def evaluate(self, ctx: EvaluatorContext[ProfileInput, RunOutput, None]) -> EvaluatorOutput:
        expected = ctx.expected_output
        assert isinstance(expected, Expected)
        if not expected.focus_includes:
            return {}
        got = ctx.output.fields.get("focus")
        found = set(got) if isinstance(got, list) else set()
        share = len(found & set(expected.focus_includes)) / len(expected.focus_includes)
        return EvaluationReason(share, f"focus={sorted(found)}")


@dataclass
class AsksWhatIsMissing(Evaluator[ProfileInput, RunOutput, None]):
    """Deterministic: follow-up questions are exactly the required fields not stated."""

    def evaluate(self, ctx: EvaluatorContext[ProfileInput, RunOutput, None]) -> EvaluatorOutput:
        expected = ctx.expected_output
        assert isinstance(expected, Expected)
        ok = set(ctx.output.asks) == set(expected.asks)
        return EvaluationReason(ok, f"asks={ctx.output.asks}")


@dataclass
class EligibilityCorrect(Evaluator[ProfileInput, RunOutput, None]):
    """Deterministic: the expected grants are matched, and the ineligible ones are not."""

    def evaluate(self, ctx: EvaluatorContext[ProfileInput, RunOutput, None]) -> EvaluatorOutput:
        expected = ctx.expected_output
        assert isinstance(expected, Expected)
        if expected.asks or not (expected.matched or expected.not_matched):
            return {}  # no matching happens while the app is still asking questions
        if ctx.output.asks:
            return EvaluationReason(False, f"asked for {ctx.output.asks} instead of matching")
        missing = [s for s in expected.matched if s not in ctx.output.matches]
        wrong = [s for s in expected.not_matched if s in ctx.output.matches]
        return EvaluationReason(not missing and not wrong, f"missing={missing} wrong={wrong}")


FAITHFUL_RUBRIC = """\
Look only at `fields` in the output and compare it with the input description.
Pass when both are true:
1. Every filled field is stated in, or clearly implied by, the description. A field
   that guesses something the description does not say is a failure.
2. Nothing the description states about organization type, island, budget, focus,
   or funding needs is left out.
Small wording differences are fine. Ignore `asks`, `matches`, `excluded`, and `closed`.
"""


@dataclass
class FaithfulJudge(Evaluator[ProfileInput, RunOutput, None]):
    """LLM judge: pass/fail on FAITHFUL_RUBRIC, with the description as context.

    The same as Pydantic Evals' LLMJudge, but it retries a malformed verdict up to
    three times instead of once, so one bad reply doesn't drop a case.
    """

    model: Model
    attempts: int = 3

    async def evaluate(
        self, ctx: EvaluatorContext[ProfileInput, RunOutput, None]
    ) -> EvaluatorOutput:
        for attempt in range(self.attempts):
            try:
                grade = await judge_input_output(
                    ctx.inputs.description, ctx.output.model_dump(), FAITHFUL_RUBRIC, self.model
                )
                return EvaluationReason(grade.pass_, grade.reason)
            except UnexpectedModelBehavior:
                if attempt == self.attempts - 1:
                    raise
        raise AssertionError("unreachable")


def build_dataset(judge_model: Model) -> Dataset[ProfileInput, RunOutput, None]:
    evaluators: list[Evaluator[ProfileInput, RunOutput, None]] = [
        IslandAndOrgType(),
        BudgetWithin10Percent(),
        FocusFound(),
        AsksWhatIsMissing(),
        EligibilityCorrect(),
        FaithfulJudge(model=judge_model),
    ]
    return Dataset[ProfileInput, RunOutput, None](
        name=f"grant-finder-profiles-{DATASET_VERSION}",
        cases=CASES,  # type: ignore[arg-type]
        evaluators=evaluators,
    )


def _case(name: str, description: str, **expected: object) -> Case[ProfileInput, Expected, None]:
    return Case(name=name, inputs=ProfileInput(description=description),
                expected_output=Expected.model_validate(expected))


CASES = [
    # The eight sample inputs from docs/proposal.md.
    _case(
        "p1-oahu-youth-coding",
        "We're a 501(c)(3) on O'ahu with 4 staff. We run after-school coding and Hawaiian "
        "culture programs for about 60 middle schoolers in Waianae. Annual budget is around "
        "$350k. We want money for laptops and a summer program next year.",
        island="oahu", org_type="501(c)(3)", budget=350_000,
        focus_includes=["youth education", "STEM", "Hawaiian culture"],
        matched=["castle-general", "strong-foundation"],
        not_matched=["ola-maui-nui", "kauai-cultural-fy2027"],
    ),
    _case(
        "p2-hilo-food-bank",
        "We're a 501(c)(3) food bank on Hawaiʻi Island serving families in Hilo and Puna. "
        "Our annual budget is about $1.2 million. We need help with operating costs.",
        island="hawaii", org_type="501(c)(3)", budget=1_200_000,
        focus_includes=["food security"],
        matched=["kaiser-hawaii-community"], not_matched=["ola-maui-nui"],
    ),
    _case(
        "p3-lahaina-fiscally-sponsored",
        "We're a fiscally sponsored community group in Lahaina, Maui, helping families "
        "recover after the 2023 fires. We are not a 501(c)(3) ourselves. Our budget this "
        "year is around $80,000 for recovery programs.",
        island="maui", org_type="fiscally sponsored", budget=80_000,
        focus_includes=["disaster recovery"],
        matched=["ola-maui-nui"],
        not_matched=["castle-general", "dhhl-rfp-27-005", "dhhl-rfp-27-002"],
    ),
    _case(
        "p4-kauai-watershed",
        "We're a 501(c)(3) on Kauaʻi restoring Hanalei streams and native forest with "
        "volunteers. Annual budget is $180k, and we need money for restoration programs.",
        island="kauai", org_type="501(c)(3)", budget=180_000,
        focus_includes=["environment", "conservation"],
        matched=["kosasa-cbes", "castle-general"], not_matched=["ola-maui-nui"],
    ),
    _case(
        "p5-immersion-school-support",
        "We're a 501(c)(3) parent group supporting a Hawaiian language immersion school in "
        "Hilo. Our budget is about $60,000. We want money for books and cultural programs.",
        island="hawaii", org_type="501(c)(3)", budget=60_000,
        focus_includes=["Hawaiian language"],
        matched=["dhhl-rfp-27-002"], not_matched=["kauai-cultural-fy2027"],
    ),
    _case(
        "p6-no-location",
        "We're a 501(c)(3) youth soccer league with a $40,000 budget. We need money for "
        "equipment.",
        org_type="501(c)(3)", budget=40_000, asks=["island"],
    ),
    _case(
        "p7-only-match-closed",
        "We are a nonprofit hālau on Kauaʻi teaching hula and Hawaiian culture to keiki. "
        "Our budget is $25,000 and we need money for our spring hōʻike event.",
        island="kauai", org_type="nonprofit", budget=25_000,
        focus_includes=["Hawaiian culture"],
        not_matched=["kauai-cultural-fy2027", "castle-general", "kosasa-cbes"],
    ),
    _case("p8-kupuna-short", "we help kupuna", asks=["org_type", "island"]),
    # Harder cases: other spellings, distractors, and other organization types.
    _case(
        "h1-big-island-alias",
        "We're a 501(c)(3) on the Big Island running a farm-to-school program for keiki in "
        "Kona. Budget is $500k. We need money for equipment and programs.",
        island="hawaii", org_type="501(c)(3)", budget=500_000,
        focus_includes=["youth education"],
        matched=["castle-general"], not_matched=["ola-maui-nui"],
    ),
    _case(
        "h2-molokai-kupuna-health",
        "Our 501(c)(3) on Molokaʻi runs health outreach for kūpuna. Budget is $300,000 a "
        "year, and we need money for programs.",
        island="molokai", org_type="501(c)(3)", budget=300_000,
        focus_includes=["health"],
        matched=["ola-maui-nui", "kaiser-hawaii-community"],
        not_matched=["kauai-cultural-fy2027"],
    ),
    _case(
        "h3-no-budget",
        "We're a 501(c)(3) on Oʻahu organizing reef cleanups with high school students.",
        island="oahu", org_type="501(c)(3)",  # budget stays empty, and is not asked
        focus_includes=["environment"],
    ),
    _case(
        "h4-budget-in-millions",
        "Our Maui 501(c)(3) has a $2.5 million annual budget and runs youth STEM camps. We "
        "need money for camp programs.",
        island="maui", org_type="501(c)(3)", budget=2_500_000,
        focus_includes=["youth education", "STEM"],
        matched=["castle-general"], not_matched=["kauai-cultural-fy2027"],
    ),
    _case(
        "h5-public-school",
        "We're a public school on Lānaʻi. Our school garden program has a $15,000 budget "
        "and we want money for garden equipment.",
        island="lanai", org_type="public school", budget=15_000,
        matched=["castle-general"], not_matched=["kosasa-cbes", "dhhl-rfp-27-005"],
    ),
    _case(
        "h6-other-island-mentioned",
        "We're a 501(c)(3) based on Kauaʻi. We once partnered with a group on Maui, but all "
        "our work is in Waimea, Kauaʻi: environmental education for students. Budget $90k.",
        island="kauai", org_type="501(c)(3)", budget=90_000,
        focus_includes=["environment"],
        not_matched=["ola-maui-nui"],
    ),
    _case(
        "h7-fiscal-sponsor-other-words",
        "Hawaii Community Foundation is our fiscal sponsor. We're a small Oʻahu group "
        "teaching ʻōlelo Hawaiʻi to adults, with a budget of about $30,000.",
        island="oahu", org_type="fiscally sponsored", budget=30_000,
        focus_includes=["Hawaiian language"],
        not_matched=["castle-general", "dhhl-rfp-27-005"],
    ),
    _case(
        "h8-501c3-without-parentheses",
        "501c3 in Waiʻanae, Oʻahu. We feed about 200 families a week from our food pantry. "
        "Budget $1.1M. We need operating support.",
        island="oahu", org_type="501(c)(3)", budget=1_100_000,
        focus_includes=["food security"],
        matched=["kaiser-hawaii-community"], not_matched=["ola-maui-nui"],
    ),
    # A real description from the staff interview (docs/interview.md), with identifying
    # details changed. "Hawaiʻi" is the state, not the island, and no budget is given.
    _case(
        "r1-real-interview",
        "I work for a nonprofit organization in Hawaiʻi that focuses on supporting local "
        "communities through educational programs and technology projects that support "
        "Hawaii.  A lot of our work is centered around building technology owned by and for "
        "Hawaiʻi communities.\nWe are looking for funding opportunities that support "
        "nonprofit organizations working in Hawaiʻi, particularly grants related to "
        "technology, community ownership, education, and community development.",
        org_type="nonprofit", asks=["island"],
        focus_includes=["community development"],
    ),
]
