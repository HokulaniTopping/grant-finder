"""Compare the LLM judge with your own judgments.

    uv run python -m evals.review make      # writes evals/human_review.csv from the baseline
    (fill in the my_verdict column: pass or fail, and a note if you like)
    uv run python -m evals.review compare   # agreement between you and the judge

`make` never overwrites a review you have started.
"""

import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).parent
REVIEW = HERE / "human_review.csv"
RUN = HERE / "results" / "baseline.json"
AGREEMENT = HERE / "results" / "judge_agreement.json"
JUDGE = "FaithfulJudge"
COLUMNS = ["case", "description", "extracted_fields", "my_verdict", "my_note",
           "judge_verdict", "judge_reason"]


def _first_runs() -> list[dict]:  # type: ignore[type-arg]
    seen, cases = set(), []
    for case in json.loads(RUN.read_text())["cases"]:
        if case["name"] not in seen:
            seen.add(case["name"])
            cases.append(case)
    return cases


def make() -> None:
    if REVIEW.exists():
        sys.exit(f"{REVIEW} already exists; delete it first to start over.")
    with REVIEW.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for case in _first_runs():
            fields = {k: v for k, v in case["output"]["fields"].items() if v not in (None, [])}
            judge = case["assertions"][JUDGE]
            writer.writerow({
                "case": case["name"],
                "description": case["input"],
                "extracted_fields": json.dumps(fields, ensure_ascii=False),
                "my_verdict": "",
                "my_note": "",
                "judge_verdict": "pass" if judge["pass"] else "fail",
                "judge_reason": judge["reason"],
            })
    print(f"Wrote {REVIEW}. Fill in my_verdict (pass or fail) before reading judge_verdict.")


def compare() -> None:
    with REVIEW.open(encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["my_verdict"].strip()]
    if not rows:
        sys.exit("No my_verdict values filled in yet.")
    agree = [r for r in rows if r["my_verdict"].strip().lower() == r["judge_verdict"]]
    both = {(m, j): 0 for m in ("pass", "fail") for j in ("pass", "fail")}
    for r in rows:
        both[(r["my_verdict"].strip().lower(), r["judge_verdict"])] += 1
    disagreements = [
        {"case": r["case"], "me": r["my_verdict"], "judge": r["judge_verdict"],
         "my_note": r["my_note"], "judge_reason": r["judge_reason"]}
        for r in rows if r not in agree
    ]
    result: dict[str, object] = {
        "labeled": len(rows),
        "agreement": round(len(agree) / len(rows), 3),
        "me_pass_judge_pass": both[("pass", "pass")],
        "me_pass_judge_fail": both[("pass", "fail")],
        "me_fail_judge_pass": both[("fail", "pass")],
        "me_fail_judge_fail": both[("fail", "fail")],
        "disagreements": disagreements,
    }
    AGREEMENT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "disagreements"}, indent=2))
    for d in disagreements:
        print(f"- {d['case']}: you {d['me']}, judge {d['judge']}")


if __name__ == "__main__":
    {"make": make, "compare": compare}[sys.argv[1]]()
