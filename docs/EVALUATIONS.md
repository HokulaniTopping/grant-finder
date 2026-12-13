# Evaluations

Grant Finder's AI does one job: it reads a nonprofit's description and extracts
structured fields (org type, island, budget, focus areas, needs). Everything after
that, including eligibility, ranking, and follow-up questions, is plain rules in
`app/rules.py`. So the evals check two things: whether extraction is right, and
whether the rules then produce the right matches from what was extracted.

![Baseline vs changed model: pass rate per check](images/eval-comparison.png)

## How to run

```bash
uv run python -m evals.run --label baseline --model claude-haiku-5.5
uv run python -m evals.run --label gemini-flash --model gemini-3.5-flash
uv run python -m evals.run --label baseline-orgtype-prompt --model claude-haiku-5.5   # after the prompt fix
uv run python -m evals.chart baseline baseline-orgtype-prompt gemini-flash
uv run python -m evals.review make       # then fill in my_verdict
uv run python -m evals.review compare
```

| File | What it holds |
|---|---|
| `evals/dataset.py` | the cases, the task, and the evaluators (dataset `v1`) |
| `evals/run.py` | runs the set through Pydantic Evals and saves results |
| `evals/results/baseline.json`, `gemini-flash.json` | every run: input, output, each check and its reason |
| `evals/results/baseline-orgtype-prompt.json` | the follow-up run: baseline model with the org type prompt fix |
| `evals/results/*-rerun.json` | the same two configurations run again, to measure judge noise |
| `evals/human_review.csv` | my pass/fail labels next to the judge's |
| `evals/results/judge_agreement.json` | agreement between me and the judge |

## The cases (16)

All profiles are synthetic. The grant listings they are matched against are the
8 real listings in `data/grants.json`. Deadlines are judged as of 2026-11-20 in
every run, so "closed" doesn't drift.

| Case | What it tests |
|---|---|
| p1–p8 | the eight sample inputs in `docs/proposal.md`: O'ahu youth coding, Hilo food bank, Lahaina fiscally sponsored group, Kauaʻi watershed, immersion school support, no location, only match closed, "we help kupuna" |
| h1 | "Big Island" must become `hawaii` |
| h2 | Molokaʻi health group: eligible for the Maui County grant |
| h3 | no budget stated: must not guess (v1–v2: must ask; budget is optional from v3) |
| h4 | "$2.5 million" must become 2500000 |
| h5 | a public school, which is not a nonprofit type |
| h6 | mentions a Maui partner but works on Kauaʻi: the island must stay Kauaʻi |
| h7 | "Hawaii Community Foundation is our fiscal sponsor": must become `fiscally sponsored` |
| h8 | "501c3" without parentheses |

Each case states the expected island, org type, budget, focus areas that must be
found, which follow-up questions must be asked, which grants must be matched,
and which must not be.

## The checks

Deterministic (exact, no model):

- **Island + org type exact**: both right, including empty when not stated.
- **Budget within 10%**: or empty when not stated.
- **Asks only what's missing**: the follow-up questions are exactly the missing required fields.
- **Eligibility correct**: the expected grants are matched, and ineligible or closed ones are not. It fails if the app asked a question instead of matching.
- **Focus found**: the share of expected focus areas extracted (a score, not pass/fail).

LLM judge (`FaithfulJudge`, `claude-sonnet-5`): given the description and the
extracted fields, pass only if every filled field is stated or clearly implied,
and nothing stated about type, island, budget, focus, or needs is missing.

## Baseline and the changed factor

| Setting | Baseline | Changed run |
|---|---|---|
| Extraction model | **claude-haiku-5.5** (the app's default) | **gemini-3.5-flash** |
| Judge model | claude-sonnet-5 | claude-sonnet-5 |
| Instructions, cases, rules, grant data, date | same | same |
| Runs per case | 3 | 3 |

Only the extraction model changed. Each case ran 3 times because the models don't
answer identically every time: in a single early run, Gemini missed the org type
for the hālau (p7), but it got it right in all 3 runs of the final comparison.

## Results

| Check | Baseline (haiku-5.5) | Changed (gemini-3.5-flash) |
|---|---|---|
| Island + org type exact | 45/48 (94%) | 48/48 (100%) |
| Budget within 10% | 48/48 (100%) | 48/48 (100%) |
| Asks only what's missing | 45/48 (94%) | 48/48 (100%) |
| Eligibility correct | 36/39 (92%) | 39/39 (100%) |
| Focus found (average share) | 0.97 | 1.00 |
| LLM judge: faithful fields | 38/48 (79%) | 45/48 (94%) |

No task failures and no evaluator errors in either run.

### Interesting cases

**h5, public school on Lānaʻi: baseline fails all 3 runs.** Haiku leaves the org type empty:

```
baseline:     {"island": "lanai", "budget": 15000, "needs": ["equipment"]}
gemini-flash: {"org_type": "public school", "island": "lanai", "budget": 15000,
               "focus": ["youth education"], "needs": ["equipment"]}
```

With no org type, the app asks "What type of organization are you?" instead of
matching, so the user never sees the Castle Foundation grant, which accepts
public schools. The instructions only give 501(c)(3) and fiscally sponsored as
examples, which is the likely cause.

**p6, youth soccer league: the judge fails both models.** Both extract
`focus: ["youth education"]`, and the judge says soccer is sports, not education.
The app has no "youth sports" focus area, so the model picked the closest one.
The judge is right that it's a guess. The fix is a product decision (add a sports
area, or leave focus empty), not a model change.

**The judge varies, too.** Baseline cases p1, p3, p5, and h3 each failed the
judge in 1 of 3 runs while passing every deterministic check. Some of that is the
extraction changing between runs, and some is the judge being stricter on one
run than another, which is why the judge is compared with my own labels below.

## Follow-up: fix the prompt instead of the model

The h5 failure suggested a cheaper fix than switching models: the instructions only
gave 501(c)(3) and fiscally sponsored as examples. I added one rule to the
instructions in `app/agent.py`:

```
- org_type: the organization's legal type, using one of these when it fits:
  "501(c)(3)", "fiscally sponsored", "nonprofit", or "public school". A school run by
  the state or a district is a "public school"; "501c3" is "501(c)(3)"; a group with a
  fiscal sponsor is "fiscally sponsored".
```

Then I reran the same 16 cases × 3 with the baseline model and judge.

| Check | Baseline | Baseline + prompt fix | gemini-3.5-flash |
|---|---|---|---|
| Island + org type exact | 45/48 | **48/48** | 48/48 |
| Budget within 10% | 48/48 | 48/48 | 48/48 |
| Asks only what's missing | 45/48 | **48/48** | 48/48 |
| Eligibility correct | 36/39 | **39/39** | 39/39 |
| Focus found (average share) | 0.97 | 0.92 | 1.00 |
| LLM judge: faithful fields | 38/48 | 42/48 | 45/48 |

- **The public school case now passes in all 3 runs** (`org_type: "public school"`), and
  the user sees the Castle grant. On every deterministic check, the cheaper model with a
  clearer prompt now matches Gemini Flash. The app keeps the prompt fix and the baseline
  model.
- **Fixing one case moved another.** h3 (reef cleanups, no budget) now leaves the focus
  empty in 3 of 3 runs, up from 1 of 3, which is the whole drop in focus score. It doesn't
  change eligibility, because focus only affects ranking, but it is the reason every case
  is rerun after any prompt change.
- **The judge's 42/48 is the same as the baseline's own rerun (42/48)**, so the judge
  doesn't show a real difference here. The deterministic checks do.

## Judge vs. my judgments

`evals/human_review.csv` lists the 16 baseline cases (first run of each) with the
description and extracted fields. I labeled each pass or fail with the same rubric
**before** reading the judge's verdict, then ran `python -m evals.review compare`
(saved in `evals/results/judge_agreement.json`).

| | Judge: pass | Judge: fail |
|---|---|---|
| **Me: pass** | 11 | 1 |
| **Me: fail** | 1 | 3 |

**Agreement: 14 of 16 (87.5%).** We agreed on the clear failures: the public school
with no org type (h5), "youth education" for a soccer league (p6), and the reef
cleanup with no focus area (h3).

The two disagreements:

- **p1, O'ahu youth coding: me pass, judge fail.** The extraction listed
  `needs: ["programs", "equipment", "events"]`. The description mentions laptops and a
  summer program, but no event. The judge caught a small made-up need that I missed
  when reading quickly. **The judge was right.**
- **p7, Kauaʻi hālau: me fail, judge pass.** My note: "they need MONEY for their spring
  event." The extraction said `needs: ["events"]`, and in the app `needs` means "money
  needed for" (the page labels it that way). The review sheet showed only the raw field
  name, so I read it as "they need events." **The rubric and sheet were unclear, not the
  extraction.** A clearer sheet would label the column "money needed for."

So the judge is a useful second reader for small invented details, which a person
skims past. It is not a replacement for a person on what a field means in the
product: in p6 it was right that soccer isn't education, but it doesn't know the app
has no sports area to choose.

**The judge is also not repeatable.** After the comparison runs were saved, both were
run again with the same settings (`evals/results/*-rerun.json`). Every deterministic
check gave identical counts, but the judge's pass count moved from 38 to 42 out of 48
for the baseline and from 45 to 44 for Gemini Flash. A judge difference of a few runs
between two configurations is within this noise. The deterministic checks are the
stable signal.

## What I learned

- **Rules make the AI part small and testable.** Budget extraction and the eligibility
  rules were never the problem. The failures were all in extraction: missing an org type
  that doesn't match the examples in the prompt, or forcing a profile into the nearest
  focus area.
- **Changing the model helped here, but these are only 16 cases.** gemini-3.5-flash passed
  every deterministic check, and the judge preferred it (94% vs 79%). Before switching the
  app's default, I'd add cases for other organization types the prompt doesn't mention
  (churches, schools, clubs) and check cost and speed.
- **Try the cheap fix first.** One sentence in the instructions fixed the public school
  case with the same model, matching what switching models did on the deterministic checks.
- **The judge needs the app's vocabulary.** It marked "youth education" for a soccer
  league as a guess because it doesn't know the app has only ten focus areas. A rubric
  that lists the allowed areas would separate real guesses from vocabulary limits.
- **Getting a judge working was its own step.** Through the course gateway,
  `claude-sonnet-5.5` and the GPT-6 models rejected the forced tool call that Pydantic
  Evals uses for a verdict, so the judge is `claude-sonnet-5`. It comes from the same
  provider as the baseline model, which could favor the baseline. It preferred the other
  model anyway, and my own labels are the check on it.

## How the synthetic profiles compare with real ones

The 16 cases above are synthetic. To check them against real input, I interviewed a grant
coordinator at a small Hawaiʻi nonprofit (notes in [`interview.md`](interview.md)) and asked
them to describe their organization to a grant finder in two or three sentences. Their
answer, with identifying details changed, is now case **`r1-real-interview`**, which makes the
dataset **`v2`** (17 cases). The v1 results above are unchanged.

| | Synthetic (16 cases) | Real description |
|---|---|---|
| Length | 3–39 words, about 23 on average | 63 words |
| Island | given in 14 of 16 | none: only "Hawaiʻi", meaning the state |
| Budget | given in 14 of 16 | none, on purpose ("I wouldn't want to share sensitive financial information just to search for grants") |
| Org type | specific in 15 of 16 (mostly "501(c)(3)") | just "nonprofit"; they'd hold back legal and tax details until a grant looks promising |
| What money is for | stated in most ("laptops", "operating costs") | not stated |
| Wording | short, fact-dense, written to be parsed | first person ("I work for…"), mission language, topics outside the app's vocabulary (technology, community ownership) |

The synthetic profiles were cleaner than real input: they nearly always give the three
fields the app requires. A real user gives fewer facts and more mission.

### How the app does on it

Baseline settings (claude-haiku-5.5, judge claude-sonnet-5), 3 runs, judged as of the same
eval date:

| Check | r1-real-interview |
|---|---|
| Island + org type exact | 3/3 (island left empty; `nonprofit`) |
| Budget within 10% | 3/3 (left empty) |
| Asks only what's missing | 3/3 (asks for island and budget) |
| Focus found | 1.00 (community development) |
| LLM judge: faithful fields | **0/3** |

- **The rules did their job.** "Hawaiʻi" was never turned into Hawaiʻi Island, and nothing
  was guessed. The app asked for the island and budget instead of matching.
- **The judge failed every run, for two reasons.** In 2 of 3 runs the model added
  `youth education`, though the description says "educational programs", not youth. And
  "technology", the organization's main topic, is never captured, because the app has no
  technology focus area. That's the same vocabulary limit as the soccer league (p6): the
  closest area is STEM, which the model sometimes picks and sometimes doesn't.
- **This user would have been stuck at the budget question.** Budget was required before
  matching, but no eligibility rule used it, and this interviewee wouldn't give it up front.
  It is optional now (below).

### What changes because of this

- **Kept:** the r1 case, so every later change is tested against one real description.
- **Made budget optional (dataset `v3`).** No rule needs it, and this user wouldn't give it,
  so the app no longer asks for it before matching. Cases p8, h3, and r1 now expect no budget
  question; a missing budget still stays empty, never guessed. The v1 and v2 results above
  were recorded under the old rule.
- **Still decisions (not made yet):** a "Statewide" island choice for organizations that work
  on several islands, and focus areas for technology (with the judge's rubric listing the
  allowed areas, as noted above).
- **Still synthetic:** one interview is one organization. The other 16 cases stay, but they
  are cleaner than real input, so the v1 pass rates are likely higher than real use.
