"""Draw the baseline vs changed-factor chart for docs/EVALUATIONS.md.

    uv run python -m evals.chart baseline baseline-orgtype-prompt gemini-flash
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

RESULTS = Path(__file__).parent / "results"
OUT = Path(__file__).parent.parent / "docs" / "images" / "eval-comparison.png"
CHECKS = [
    ("IslandAndOrgType", "Island + org type\nexact"),
    ("BudgetWithin10Percent", "Budget\nwithin 10%"),
    ("AsksWhatIsMissing", "Asks only\nwhat's missing"),
    ("EligibilityCorrect", "Eligibility\ncorrect"),
    ("FaithfulJudge", "LLM judge:\nfaithful fields"),
]
COLORS = ["#9aa7ab", "#c98a2b", "#1f6f6a"]


def pass_rates(label: str) -> tuple[str, list[float], list[str]]:
    run = json.loads((RESULTS / f"{label}.json").read_text())
    rates, counts = [], []
    for key, _ in CHECKS:
        values = [c["assertions"][key]["pass"] for c in run["cases"] if key in c["assertions"]]
        rates.append(100 * sum(values) / len(values))
        counts.append(f"{sum(values)}/{len(values)}")
    return run["extraction_model"], rates, counts


def main() -> None:
    labels = sys.argv[1:]
    fig, ax = plt.subplots(figsize=(10, 4.8), dpi=150)
    width = 0.8 / len(labels)
    for i, label in enumerate(labels):
        model, rates, counts = pass_rates(label)
        xs = [x + (i - (len(labels) - 1) / 2) * width for x in range(len(CHECKS))]
        bars = ax.bar(xs, rates, width, label=f"{label} ({model})", color=COLORS[i])
        for bar, count in zip(bars, counts, strict=True):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + 1, count,
                    ha="center", va="bottom", fontsize=7, color="#333333")
    ax.set_xticks(range(len(CHECKS)), [name for _, name in CHECKS], fontsize=9)
    ax.set_ylabel("Runs passing (%)")
    ax.set_ylim(0, 112)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("Grant Finder evals: 16 cases × 3 runs, judge = claude-sonnet-5", fontsize=11)
    ax.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=len(labels), fontsize=9)
    fig.tight_layout()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT)
    print(f"Saved {OUT}")


if __name__ == "__main__":
    main()
