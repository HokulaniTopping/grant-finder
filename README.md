# Grant Finder

Grant Finder helps staff at small Hawaiʻi nonprofits find grants they can apply for,
see why each one fits, and track their applications in one place.

- **Live app:** <https://grant-finder-432082080981.us-west1.run.app>
- **Demo video:** [three-minute walkthrough](https://drive.google.com/file/d/1AToopgl7pn_54CKkrvN4KH8AZ599Ys0v/view?usp=sharing)
- **Presentation:** [Google Slides](https://docs.google.com/presentation/d/17K-ueH0DEOuSPKWW76Hh6YbreI2d7v0JuFn6vRfUMj4/view) ([PDF](docs/presentation.pdf))
- **Proposal and requirements:** [docs/proposal.md](docs/proposal.md)
- **Evaluations:** [docs/EVALUATIONS.md](docs/EVALUATIONS.md)
- **Deployment:** [docs/DEPLOY.md](docs/DEPLOY.md)

## What it does

1. **Describe your organization** in your own words. The AI fills in org type, island,
   budget, focus areas, and funding needs, and shows the words each field came from.
2. **Check the details.** Fix anything, and the app asks for whatever is still missing.
   It never guesses an island or org type.
3. **See matching grants**, ranked by fit. Each one shows the amount, the deadline, a
   one-line reason it fits, the exact eligibility sentence from the funder, a link to
   the source, and when the listing was last checked. Grants you can't apply for, and
   closed ones, are listed separately with the reason.
4. **Save grants to a tracker** and update their status (interested, drafting, submitted,
   awarded, declined). A private link brings you back to it later, with no account.
5. **Search by meaning**: describe a need, such as "helping kūpuna stay healthy at home",
   and find related grants even when the words differ.

## How it works

```mermaid
flowchart LR
    U["Browser<br/>(app/static/index.html)"] -->|HTTPS| API

    subgraph CR["Google Cloud Run"]
        API["FastAPI<br/>app/main.py"]
        AG["Pydantic AI agent<br/>app/agent.py"]
        RU["Rules<br/>app/rules.py"]
        API --> AG
        API --> RU
    end

    SM["Secret Manager"] -. "DB URL, API key,<br/>Logfire token" .-> CR
    AG -->|"extract fields,<br/>embed text"| GW["LLM gateway<br/>(chat + embeddings)"]
    API -->|"SQL as grant_finder_app"| DB[("Neon Postgres<br/>+ pgvector")]
    API -. traces .-> LF["Logfire"]
    AG -. traces .-> LF
```

Tracing one action, **"Find grants"**:

1. The browser sends the confirmed fields and the description to `POST /api/matches`.
2. The agent embeds the description through the gateway (`text-embedding-3-small`).
3. Neon's pgvector index returns the 10 grants nearest in meaning, with their island,
   org type, focus, and deadline lists.
4. The rules in `app/rules.py` remove grants for other islands or other org types, move
   past-deadline grants to "Closed", and rank the rest by shared focus areas and needs.
5. The page shows each grant with its reason and source. Logfire records the request,
   the model calls, and their timing.

**What the agent does:** it reads the description and returns structured fields
(`ProfileFields`), with a word-for-word quote for each. It has no tools and doesn't
write to the database. Fields whose quote isn't in the description are dropped.

**What it reads and writes:**

| Data | Read | Written |
|---|---|---|
| Grant listings, their lists and embeddings | every match and search | only by `db/seed.py` and `db/embed_grants.py` |
| Organizations (profile, focus areas, needs) | when the private link is opened | when the first grant is saved |
| Saved grants (current status) | on the tracker | on save and on status change |

## Run it locally

You need [uv](https://docs.astral.sh/uv/), Node (for `npx dbmate`), a Neon database,
and a key for the LLM gateway.

```bash
cp .env.example .env                  # then fill in the values
uv sync
npx dbmate migrate                    # create the tables
uv run python db/seed.py              # load the grant listings and sample organizations
uv run python -m db.embed_grants      # embed the grants for search
uv run fastapi dev app/main.py        # http://127.0.0.1:8000
```

With Docker instead of `fastapi dev`:

```bash
docker build -t grant-finder .
docker run --rm -p 8090:8080 --env-file .env grant-finder   # http://localhost:8090
```

## Checks

```bash
uv run pytest       # database tests run against DATABASE_URL and roll back; they skip without it
uv run ruff check
uv run mypy
```

GitHub Actions runs all three on every push and pull request, and redeploys to
Cloud Run after they pass on the default branch.

Each acceptance criterion in [docs/proposal.md](docs/proposal.md#acceptance-criteria)
links to the test that checks it.

## Evaluations

[docs/EVALUATIONS.md](docs/EVALUATIONS.md): 16 profiles run 3 times each, with
deterministic checks and an LLM judge, comparing the baseline model with one
alternative, and the judge compared with my own labels.

![Eval results](docs/images/eval-comparison.png)

## Repository layout

| Path | What's there |
|---|---|
| `app/` | FastAPI routes, the agent, the rules, search, SQL queries, and the web page |
| `db/` | dbmate migrations, the seed script, and the embedding script |
| `data/grants.json` | the grant listings, with each funder's eligibility sentence |
| `evals/` | the Pydantic Evals set, runner, chart, judge review, and saved results |
| `tests/` | pytest: rules, matching, extraction, API, tracker, search, database role |
| `docs/` | proposal, evaluations, deployment steps, and the project checklist |
