"""Run the eval set and save the results.

    uv run python -m evals.run --label baseline --model claude-haiku-5.5
    uv run python -m evals.run --label gemini-flash --model gemini-3.5-flash

Only the extraction model changes between runs. The judge model, cases, rules,
grant data, and evaluation date stay the same.
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import logfire
from dotenv import load_dotenv
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_evals.reporting import ReportCase

load_dotenv()

from app.agent import _gateway
from evals.dataset import (
    DATASET_VERSION,
    EVAL_DATE,
    ProfileInput,
    RunOutput,
    build_dataset,
    run_profile,
)

RESULTS = Path(__file__).parent / "results"
DEFAULT_JUDGE = "claude-sonnet-5"


def _case_result(case: ReportCase[ProfileInput, RunOutput, None]) -> dict[str, object]:
    return {
        "name": case.source_case_name or case.name,
        "run": case.name,
        "input": case.inputs.description,
        "output": case.output.model_dump(),
        "assertions": {
            k: {"pass": v.value, "reason": v.reason} for k, v in case.assertions.items()
        },
        "scores": {k: {"value": v.value, "reason": v.reason} for k, v in case.scores.items()},
        "evaluator_errors": {f.name: f.error_message for f in case.evaluator_failures},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--label", required=True, help="file name for this run's results")
    parser.add_argument("--model", required=True, help="extraction model on the gateway")
    parser.add_argument("--judge", default=DEFAULT_JUDGE, help="LLM judge model (keep fixed)")
    parser.add_argument("--repeat", type=int, default=3, help="runs per case")
    args = parser.parse_args()

    logfire.configure(send_to_logfire="if-token-present", service_name="grant-finder-evals",
                      console=False)
    logfire.instrument_pydantic_ai()

    model = OpenAIChatModel(args.model, provider=_gateway())
    judge = OpenAIChatModel(args.judge, provider=_gateway())
    dataset = build_dataset(judge)

    async def task(inputs: ProfileInput) -> RunOutput:
        return await run_profile(inputs.description, model)

    report = dataset.evaluate_sync(task, name=args.label, max_concurrency=4, repeat=args.repeat)
    report.print(include_input=False, include_output=False, include_durations=False)

    RESULTS.mkdir(exist_ok=True)
    out = {
        "label": args.label,
        "dataset_version": DATASET_VERSION,
        "extraction_model": args.model,
        "judge_model": args.judge,
        "eval_date": EVAL_DATE.isoformat(),
        "repeat": args.repeat,
        "ran_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "cases": [_case_result(c) for c in report.cases],
        "failures": [{"name": f.name, "error": f.error_message} for f in report.failures],
    }
    path = RESULTS / f"{args.label}.json"
    path.write_text(json.dumps(out, indent=2, ensure_ascii=False, default=str) + "\n")
    print(f"Saved {path}")


if __name__ == "__main__":
    main()
