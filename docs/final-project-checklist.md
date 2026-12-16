# Final Project Checklist

## Feature PR

- [x] Create a feature branch (`feature/deadline-status`)
- [x] Implement a focused, testable feature (deadline status: open / closed / unknown)
- [x] Add tests for the new behavior
- [x] Run checks: `uv run pytest`, `uv run ruff check`, `uv run mypy`
- [x] Open a PR describing what the feature does and how it was verified ([PR #2](https://github.com/HokulaniTopping/grant-finder/pull/2))
- [x] PR reviewed and merged

## Skill PR

- [x] Create a skill branch (`skill/pr-prep`)
- [x] Add the skill file (`.github/skills/pr-prep/SKILL.md`)
- [x] Keep the skill clear, structured, and focused
- [x] Open a PR describing the skill's purpose and how to use it ([PR #3](https://github.com/HokulaniTopping/grant-finder/pull/3))
- [x] PR reviewed and merged

## Cleanup

- [x] Remove the stray `Grant Finder_ ICS 603 Final Project Proposal (1).md` from the repo root (duplicate of `docs/proposal.md`)

## Database (take-home guide: Design Your Project's Database)

Done when `db/migrations/`, `db/seed.py`, `db/queries.py`, `tests/test_queries.py`, and `.env.example` are merged through a PR, `npx dbmate status` shows `Pending: 0`, sample rows are loaded, and `uv run pytest` passes.

### Before starting
- [x] Add a **Saved records** answer to `docs/proposal.md` naming at least two linked kinds of records the app must remember after it stops

### Step 1: Create the database
- [x] Create a new Neon project just for Grant Finder
- [x] Put `DATABASE_URL` and `DBMATE_NO_DUMP_SCHEMA=true` in `.env`
- [x] Confirm `.env` is in `.gitignore`
- [x] Create `.env.example` with sample values only (committed)
- [x] `uv add "psycopg[binary]" python-dotenv`
- [x] Confirm `npx --version` works

### Step 2: Design the data model
- [x] Use the brainstorming skill to decide entities, attributes, relationships (one-to-many / many-to-many / one-to-one), required and unique values, and ON DELETE behavior
- [x] Answer each design question yourself (entity or attribute? how many on each side? needed now?)
- [x] Write the approved decisions into `docs/proposal.md` (no separate spec, no code yet)

### Step 3: Write the first migration
- [x] `npx dbmate new create_tables`
- [x] Have the agent write raw SQL under `-- migrate:up`, leaving `-- migrate:down` empty

### Step 4: Review the schema before running it
- [x] Every table has a primary key
- [x] Every relationship is a foreign key (no parent names stored as text)
- [x] No column stores a list
- [x] Required columns are `NOT NULL`
- [x] Values that must not repeat are `UNIQUE`
- [x] Junction tables have a composite primary key
- [x] Foreign-key columns that are filtered or joined on have an index
- [x] Every table is needed now
- [x] Moments use `timestamptz`, calendar dates use `date`
- [x] Each column's type matches its values
- [x] Every foreign key states its `ON DELETE` behavior

### Step 5: Run the migration
- [x] `npx dbmate status` shows the file pending
- [x] `npx dbmate migrate`
- [x] `npx dbmate status` shows `Pending: 0`

### Step 6: Load sample data
- [x] Write `db/seed.py` (stops if rows exist, one transaction, `RETURNING id`, `%s` parameters, 3–8 rows per table)
- [x] Sample rows include a parent with no children, a parent with several, a NULL optional column, and long text or an apostrophe (e.g. "O'ahu")
- [x] Read it, then run `uv run python db/seed.py` once

### Step 7: Write the test first
- [x] Pick one question the app asks its data
- [x] Add a stub in `db/queries.py` that raises `NotImplementedError`
- [x] Write `tests/test_queries.py` with a rollback fixture and `skipif` when `DATABASE_URL` is not set
- [x] Run `uv run pytest` and confirm it fails at `NotImplementedError` (red)

### Step 8: Write the query
- [x] Implement the function with `%s` parameters and a one-line docstring, without changing the test
- [x] Run `uv run pytest` and confirm it passes (green)

### Step 9: Pull request
- [x] Commit on a branch: `db/migrations/`, `db/seed.py`, `db/queries.py`, `tests/test_queries.py`, `.env.example`, `docs/proposal.md`, `pyproject.toml`, `uv.lock`
- [x] PR description lists each relationship and its kind
- [x] Confirm `.env` is not in the diff
- [x] Merge after review

### Rules going forward
- Every schema change is a new migration; never edit one that has already run
- Never run `dbmate rollback`
- Make a Neon branch before any migration that deletes data

## Proposal coverage (`docs/proposal.md`)

Everything the proposal promises, so the finished app covers all of it.

### Research and open questions
- [x] Interview one Hawaii nonprofit staff member about how they search for grants now (`docs/interview.md`)
- [x] Confirm which grant sources matter most to them (word of mouth, Grants.gov, foundation sites)
- [x] Decide whether matching is rule-based, AI-assisted, or a mix, and record the decision in the proposal
- [x] Add a **Saved records** answer to the proposal (also needed for the database work)

### Grant data
- [x] Collect a set of real public grant listings (foundation pages, county/state pages, PDFs, Grants.gov) covering education, culture, food, and environment
- [x] Each listing records: amount, deadline, island/location restriction, org-type requirement (e.g. 501(c)(3) only), focus areas, and the exact eligibility sentence
- [x] Store listings so the app can match against them (`data/grants.json`; moves to the database later)
- [ ] Check each listing against its source page and set `"verified": true`

### Core feature 1: Profile → structured fields
- [x] Profile form where the user types a plain-language description
- [x] `app/agent.py` extracts org type, island, focus areas, population, budget, and needs
- [x] User can review and confirm the extracted fields before matching
- [x] If location is missing, ask for it instead of guessing
- [x] If the profile is too short (e.g. "we help kupuna"), ask follow-up questions for org type and island (budget is optional since the staff interview)

### Core feature 2: Rank and explain matches
- [x] Island/location eligibility rule: exclude grants restricted to other islands
- [x] Org-type eligibility rule: exclude 501(c)(3)-only grants for fiscally sponsored groups, with the reason shown
- [x] Deadline rule: open / closed / unknown (`deadline_status`, PR #2)
- [x] Closed grants are not shown as matches and are listed under "Closed" instead
- [x] Rank eligible grants by fit to focus areas and needs (`match_score`, PR #5)
- [x] Each match shows the amount, the deadline, a one-line reason it fits, and the exact eligibility sentence that reason is based on
- [x] Excluded grants show why they were excluded
- [x] `POST /api/matches` returns real matches from Neon (replaced the `/api/grants` placeholder)

### Core feature 3: Save and track
- [x] User can save a grant to their tracker
- [x] User can update a saved grant's application status
- [x] Tracker page lists saved grants with deadline and status
- [x] Saved grants and statuses are stored in the database

### Sample input set (proposal table)
Each case should have a test or a recorded check.
- [x] 1. O'ahu 501(c)(3), youth coding + culture: youth education and STEM grants ranked first; other-island grants excluded
- [x] 2. Hawai'i Island food bank: food security grants matched; youth-only grants ranked low (`test_case2_hawaii_island_food_bank`). Youth-only grants score 0. The only food security listing is Maui-only, so it is excluded with the reason; add a real statewide or Hawai'i Island food security listing to show a true match
- [x] 3. Maui fiscally sponsored group: 501(c)(3)-only grants excluded with the reason shown
- [x] 4. Kaua'i watershed nonprofit: environmental and conservation grants matched (`test_case4_kauai_watershed_gets_environment_grants_first`)
- [x] 5. Hawaiian language immersion support group: culture, language, and education grants matched (`test_case5_language_immersion_gets_culture_and_education_grants_first`). Culture and education grants rank first; no listing names Hawaiian language yet
- [x] 6. No island or location: app asks for location before matching
- [x] 7. Only good match is past deadline: grant shown under "Closed", not as a match
- [x] 8. "we help kupuna": app asks follow-up questions before matching

### Acceptance criteria
- [x] AC1: For the O'ahu 501(c)(3) youth education profile, org type, island, focus area, and budget are extracted correctly (eval case `p1-oahu-youth-coding`: 3/3 runs pass)
- [x] AC2: For that profile, relevant grants come first and ineligible ones are filtered out with a reason
- [x] AC3: With no island or location, the app asks for location before matching

### End-to-end workflow
- [x] A user can go from profile form → confirm fields → review matches → save to tracker → update status, all in the running app (each step works in the browser and in API tests; try one real save yourself to tick this)

## Final project requirements (Module 12)

**Due Friday, December 18, 11:59 p.m. HST.** Cloud Run URL goes on the sign-up sheet by Dec 14 (if presenting Dec 15) or Dec 16 (if presenting Dec 17).

Goal: a classmate opens the public Cloud Run URL, finishes the workflow in a browser, and comes back to the saved result.

### Tech stack
- [x] FastAPI backend
- [x] Pydantic models validate structured data (profile fields, matches, tracker updates)
- [x] Pydantic AI implements the LLM agent
- [x] Linked records in PostgreSQL on Neon
- [x] pgvector stores grant embeddings in the same database
- [x] Pydantic Evals runs the eval cases
- [x] Logfire traces agent calls (local runs confirmed in Live; Cloud Run reads LOGFIRE_TOKEN from Secret Manager; live app traces confirmed in Live on 12/13)
- [x] uv manages dependencies; `uv.lock` committed
- [x] Ruff, mypy, and pytest run in GitHub Actions (`.github/workflows/ci.yml`)
- [x] Dockerfile (and .dockerignore)
- [x] Docker container connects to Neon with secrets passed in at run time (`docker run --env-file .env`), none baked into the image
- [x] Deployed to Google Cloud Run, `us-west1` (steps in `docs/DEPLOY.md`): https://grant-finder-432082080981.us-west1.run.app
- [x] Credentials stored in Google Secret Manager (four `grant-finder-*` secrets)

### Core workflow (15 pts)
- [x] Browser interface backed by FastAPI for the proposal's user and task
- [x] Looks up relevant records from the database (grant listings)
- [x] Uses the LLM to extract profile fields, with structured output
- [x] Shows the source behind each factual claim: eligibility sentence + source link for every match and exclusion, and the profile text behind each extracted field
- [x] Saves at least two linked kinds of records (organization → saved grants) so the user can reopen their work after a restart
- [x] User can return to their saved result (private tracker link `/t/{token}`)

### Semantic feature (10 pts)
- [x] Embed each grant listing and store it in a pgvector column
- [x] A feature the user can try: semantic search ("describe what you need") over grants, or "similar grants" from a saved grant
- [x] Instructor feedback: pgvector pulls the 10 nearest grants before the rules score them
- [x] Instructor feedback: each listing stores `retrieved_on`, shown next to the deadline
- [x] Run the new migration on Neon, then `uv run python -m db.embed_grants` once

### Evaluation (10 pts)
- [x] Versioned Pydantic Evals set with at least 15 cases (input + expected result); the 8 proposal cases count
- [x] At least one deterministic check (e.g. extracted island and org type match exactly)
- [x] An LLM-judge rubric (e.g. "does the one-line reason follow from the eligibility sentence?")
- [x] Compare the judge's decisions with your own judgments (14/16 agree; see `docs/EVALUATIONS.md`)
- [x] Baseline run, then change one factor (model, temperature, or tools) and rerun the same cases
- [x] `docs/EVALUATIONS.md`: baseline settings, the changed factor, results for both runs, what you learned
- [x] Images in the write-up (chart comparing runs, or screenshots of interesting cases)
- [x] Explain how the synthetic profiles were checked against real user inputs (`docs/EVALUATIONS.md`, case `r1-real-interview`, dataset v2)

### Tests and CI (5 pts)
- [x] In `docs/proposal.md`, link each acceptance criterion to the test that checks it
- [x] Test the failure case: an invalid tracker edit shows an error and the saved record keeps its original values (`test_invalid_status_edit_shows_error_and_keeps_saved_value`)
- [x] pytest, Ruff, and mypy pass in the latest GitHub Actions run on the default branch
- [x] Rename `master` to `main` (the requirements say `main`)

### Deployment and spending controls (5 pts)
- [x] Budget alert on the Google Cloud project
- [x] Public Cloud Run URL, checked from another machine (phone on cellular)
- [x] Merges to the default branch redeploy the app (`deploy` job in `ci.yml`; first merge deploy: PR #20)
- [x] Dedicated PostgreSQL login role for the app, granted only the operations it needs on each table (`grant_finder_app` migration + `tests/test_app_role.py`)
- [x] Cloud Run connects as that role; credentials and other secrets come from Secret Manager
- [x] Spending limit on the model key
- [x] Maximum number of instances set on the Cloud Run service (`--max-instances 2`)

### Repository (5 pts)
- [x] Build through pull requests
- [x] Update `AGENTS.md` and `docs/proposal.md` to describe the app as built
- [ ] README links to the live app and the recorded demo (live app linked; demo video still a placeholder)
- [x] README diagram: browser → FastAPI on Cloud Run → agent → Neon (Postgres + pgvector) → model API and Logfire
- [x] Repository is public, or both instructors and both TAs are collaborators (public)

### Presentation (30 pts)
- [x] Sign up for a presentation slot
- [x] Cloud Run URL on the sign-up sheet by the deadline
- [x] Record a three-minute demo video before the presentation date
- [ ] Slides as a PDF (`docs/presentation.pdf`)
- [ ] 2½ min: user, task, README diagram traced for one action, what the agent does, its tools, data it reads/writes
- [ ] 3 min: live demo with one realistic input through the public URL
- [ ] 1½ min: one challenge and how the coding agent helped or got in the way; one saved Pydantic Evals result
- [ ] 30 sec: one improvement you'd make next
- [ ] Rehearse to stay under 8 minutes

### Individual reflection (10 pts)
- [x] About one page at `docs/reflection.pdf`: what happened (one clear moment, what you tried, what the agent did vs. what you did) and what you learned

### Submission
- [ ] Code, tests, and evaluation materials committed
- [ ] `docs/EVALUATIONS.md`, `docs/reflection.pdf`, `docs/presentation.pdf` in the repo
- [ ] README links to the deployed app and the video
- [ ] Confirm with the TAs before the deadline that they can open the files, use the app, and play the video
