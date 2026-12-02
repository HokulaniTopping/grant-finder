# Instructions for coding agents

Grant Finder is an app that helps small Hawaii nonprofits find and track grant opportunities that fit their mission, location, and eligibility requirements.

The full proposal is in `docs/proposal.md`.

## Layout

- `app/main.py`: FastAPI routes. No business rules here.
- `app/agent.py`: AI logic: profile extraction (Pydantic AI) and embeddings, through the course LLM gateway.
- `app/rules.py`: business rules in plain Python: eligibility, deadlines, ranking, follow-up questions, quote checks.
- `app/search.py`: finds the grants nearest in meaning (pgvector), with a fallback when embedding fails.
- `app/queries.py`: SQL, one function per question. `app/db.py`: the connection dependency.
- `app/static/index.html`: the whole web page (plain HTML and JavaScript).
- `app/grants.py` and `data/grants.json`: the grant listings and their vocabulary.
- `db/migrations/`: dbmate migrations. `db/seed.py`: sample rows. `db/embed_grants.py`: fills missing grant embeddings.
- `evals/`: Pydantic Evals set, runner, chart, and judge review. Results in `evals/results/`.
- `docs/`: `proposal.md` (requirements as built), `EVALUATIONS.md`, `DEPLOY.md`, `final-project-checklist.md`.

## Commands

```bash
uv run fastapi dev app/main.py            # run locally at http://127.0.0.1:8000
uv run pytest                             # database tests skip without DATABASE_URL
uv run ruff check
uv run mypy

npx dbmate status                         # then: npx dbmate migrate
uv run python db/seed.py                  # once, on an empty database
uv run python -m db.embed_grants          # after adding or editing grants

uv run python -m evals.run --label NAME --model MODEL
uv run python -m evals.chart baseline gemini-flash
```

## Important constraints

- The model extracts fields; rules in `app/rules.py` decide eligibility and ranking. Missing information is "unknown" or a follow-up question, never a guess.
- Every claim shown to the user comes with its source: the eligibility sentence and link for a grant, and the quoted words for an extracted field.
- Never edit a migration that has already run; add a new one. Never run `dbmate rollback`.
- Do not commit secrets or `.env` values to Git.
- The deployed app connects to Neon as `grant_finder_app`, which only has the privileges listed in `db/migrations/20261202204600_create_app_role.sql`. A migration that adds a table the app uses must also `GRANT` that role exactly what it needs. `tests/test_app_role.py` runs the app's queries as that role.
- Deployment steps are in `docs/DEPLOY.md`. Merges to the default branch redeploy through the `deploy` job in `.github/workflows/ci.yml`.
- Use clear, testable business rules rather than vague behavior.
- The project should help nonprofits find relevant grants, explain why the match fits, and track application progress.
