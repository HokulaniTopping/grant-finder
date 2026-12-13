# Grant Finder

## Project goal

A grant finder and tracker that helps staff at small Hawaii nonprofits find grants they are eligible for, see why each one fits, and track their applications in one place.

## Intended user and problem

The user is a program or development staff member at a small Hawaii nonprofit (under about 10 staff) working in education, culture, food, or the environment.

Grant-seeking is usually only part of that person's job, not their whole job. Today it is difficult to manage because:

- Grant listings are spread across foundation websites, county pages, PDFs, and Grants.gov, with no single place to check.
- Eligibility rules are written in long, vague prose, so deciding whether an organization qualifies means reading every listing in full.
- Deadlines and application status are tracked in personal spreadsheets or email, so opportunities are missed.

An interview with a grant coordinator at a small Hawaiʻi nonprofit confirmed this workflow (notes in [`interview.md`](interview.md)). They start with Google, read who each grant is for before anything else, and track deadlines and status in a spreadsheet and calendar that is hard to keep current. They once prepared an application before finding out the grant was only open in certain states.

## Example input

An organization description the user types in plain language:

> "We're a 501(c)(3) on O'ahu with 4 staff. We run after-school coding and Hawaiian culture programs for about 60 middle schoolers in Waianae. Annual budget is around $350k. We want money for laptops and a summer program next year."

The app turns this into structured fields:

- org type = 501(c)(3)
- island = O'ahu
- focus = youth education, STEM, Hawaiian culture
- population = middle school students
- budget = about $350k
- needs = equipment, summer programming

## Sample input set

The org profiles below are synthetic. The grant listings they are matched against are real public listings.

| # | Input (org profile, summarized) | Expected result |
|---|---|---|
| 1 | O'ahu 501(c)(3), youth coding + Hawaiian culture, $350k budget | Youth education and STEM grants ranked first; grants restricted to other islands excluded |
| 2 | Hawai'i Island food bank, $1.2M budget | Food security grants matched; youth-only grants ranked low |
| 3 | Maui wildfire recovery group, fiscally sponsored (not a 501(c)(3)) | Grants that require 501(c)(3) status excluded, with the reason shown |
| 4 | Kaua'i watershed restoration nonprofit | Environmental and conservation grants matched |
| 5 | Hawaiian language immersion school support group | Culture, language, and education grants matched |
| 6 | Profile with no island or location given | App asks for the location before matching (no guess) |
| 7 | Profile whose only good match has a deadline that already passed | That grant not shown as a match; listed under "Closed" instead |
| 8 | Very short profile: "we help kupuna" | App asks follow-up questions (org type, island) before matching. Budget is optional (see the staff interview) |

## Expected result and value

Afterward, the user sees a ranked list of grants they likely qualify for. Each grant shows:

- the amount
- the deadline
- a one-line reason it fits
- the exact eligibility sentence the reason is based on

They can save a grant to their tracker and update its status as they apply.

This is valuable because a nonprofit staff member can save time while avoiding missed opportunities. The app should help by making the matching process faster and more consistent than reading every grant listing manually.

## Big-picture sketch

The user starts in the profile form, confirms the extracted fields, reviews matches, and saves the relevant grants to a tracker.

## Workflow summary

1. User enters a plain-language description of their organization.
2. The app extracts structured fields like org type, island, focus area, budget, and needs, and shows the words each one came from. Fields with no supporting words are dropped.
3. The user corrects or confirms the fields. If org type or island is missing, the app asks for it before matching. Budget is optional: no rule uses it, so a missing budget stays empty.
4. The app finds the grants nearest in meaning to the profile (pgvector), then applies the eligibility rules: island, org type, and deadline.
5. The app ranks eligible grants and shows why each fits, with the exact eligibility sentence and a link to its source. Ineligible and closed grants are listed separately with the reason.
6. The user saves grants to a tracker, updates their status, and comes back later through a private link.
7. The user can also search all grants by describing a need in their own words.

## Data source

The grant listings come from public grant opportunities, such as foundation pages, county and state funding pages, PDFs, and Grants.gov. Each listing's eligibility sentence is copied word for word from its source page, and `retrieved_on` records when the page was read. The listings live in `data/grants.json` and are loaded into Neon by `db/seed.py`. The organization profiles used for testing and evaluation are synthetic.

## Saved records

After it stops, the app must still remember:

- **Organizations**: the profile the user typed and the fields they confirmed, reachable through a private link so the user can return to their tracker without an account.
- **Grants**: the public grant listings, with the exact eligibility sentence and source link behind every match, plus an embedding for semantic search.
- **Saved grants**: each grant an organization saves to its tracker, with its current application status.

Organizations and grants are linked through saved grants: one organization saves many grants, and one grant can be saved by many organizations.

## Database design

PostgreSQL on Neon, raw SQL, created through dbmate migrations.

**Entities and attributes**

| Table | One row stores | Key columns |
|---|---|---|
| `organizations` | one nonprofit profile | private `access_token` (unique), the typed `description` (required), extracted `name`, `org_type`, `island`, `location`, `population`, `budget` (all optional until confirmed), `created_at` |
| `grants` | one public grant listing | `slug` (unique), `name`, `funder`, `source_url`, `eligibility_sentence`, `amount_text`, `retrieved_on` (date the listing was last read from its source; all required), `deadline` (date, optional), `deadline_note`, `verified`, `embedding` (vector(1536), optional until generated, with an HNSW cosine index) |
| `saved_grants` | one grant on one organization's tracker | `status` (required, one of interested, drafting, submitted, awarded, declined), `saved_at`, `updated_at` |
| `focus_areas` | one topic from the shared vocabulary (e.g. youth education) | `name` (unique) |
| `funding_uses` | one thing grant money can pay for (e.g. equipment) | `name` (unique) |
| `grant_islands` | one island a grant serves | `island` (one of the island keys or `statewide`) |
| `grant_org_types` | one legal type a grant accepts | `org_type` (one of 501(c)(3), fiscally sponsored, nonprofit, public school) |

**Relationships**

| Relationship | Kind | How it is stored | On delete |
|---|---|---|---|
| organizations ↔ grants (tracker) | many-to-many | `saved_grants` (organization_id, grant_id), unique per pair | deleting an organization deletes its saved grants; a grant on any tracker cannot be deleted |
| grants ↔ focus_areas | many-to-many | `grant_focus_areas`, composite primary key | cascade from grant; a focus area in use cannot be deleted |
| organizations ↔ focus_areas | many-to-many | `organization_focus_areas`, composite primary key | cascade from organization; restrict on focus area |
| grants ↔ funding_uses | many-to-many | `grant_funding_uses`, composite primary key | cascade from grant; restrict on use |
| organizations ↔ funding_uses (needs) | many-to-many | `organization_needs`, composite primary key | cascade from organization; restrict on use |
| grants → grant_islands | one-to-many | `grant_islands.grant_id`, primary key (grant_id, island) | cascade from grant |
| grants → grant_org_types | one-to-many | `grant_org_types.grant_id`, primary key (grant_id, org_type) | cascade from grant |

**Decisions**

- Lists (focus areas, needs, islands, accepted org types) are rows in their own tables, never a list in one column.
- Only the current status is stored, not a history of changes.
- A grant whose listing does not state which org types qualify has no `grant_org_types` rows; the eligibility rule then reports "unknown" rather than guessing.
- An organization's `org_type` is free text because extraction may return types the app does not list; its `island` is limited to the known island keys.

## Instructor feedback and how it was addressed

**Retrieval before scoring.** Matching does not call the model once per grant: the model only reads the profile, and the rules in `app/rules.py` filter and rank grants without model calls. To keep matching fast as listings grow (for example, from the Grants.gov API), the app embeds the profile and asks pgvector for the 10 grants nearest in meaning before the rules run. Grants without an embedding yet are always included, and if the embedding call fails, matching falls back to every grant. Among grants with the same rule score, the one closer in meaning ranks first.

**Stale listings.** Each grant stores `retrieved_on`, the date it was last read from its source page. The app shows it next to the deadline ("listing checked 2026-11-23") on matches, search results, and the tracker, so users know when to double-check the source. Update it whenever a listing is re-verified.

## How matching works (decision)

Matching is **a mix, with rules deciding**:

- **The model** reads the description and fills in structured fields, quoting the words each field came from (`app/agent.py`). A field whose quote is not in the description is dropped (`quote_in_text` in `app/rules.py`), so the app never keeps a guess.
- **Embeddings** pick the 10 grants nearest in meaning to the profile (`app/search.py`).
- **Plain rules** decide eligibility and ranking (`rank_grants` in `app/rules.py`): island, org type, and deadline rules, then a score for shared focus areas and needs. Each reason the user sees comes from a rule, next to the eligibility sentence it is based on.

Why: eligibility has to be explainable and the same every time, and the rules can be tested without a model. The model does the part rules can't: reading free text. The evals in `docs/EVALUATIONS.md` measure that part.

## Up to three core features

1. Turn a plain-language nonprofit profile into structured fields.
2. Rank and explain the most relevant grant matches based on eligibility criteria.
3. Save and track grant opportunities in a tracker with status updates.

## Acceptance criteria

1. Given a nonprofit profile for a 501(c)(3) youth education nonprofit on O'ahu, when the user enters a description, then the app extracts the organization type, island, focus area, and budget correctly.
   - Tested by: eval case `p1-oahu-youth-coding` in [`evals/dataset.py`](../evals/dataset.py) (real model, 3 of 3 runs pass; see [`docs/EVALUATIONS.md`](EVALUATIONS.md)), and `test_ac1_sample_profile_fields_are_kept` in [`tests/test_agent.py`](../tests/test_agent.py) (the extraction pipeline with a fake model).
2. Given that same nonprofit profile, when the user requests matches, then the app shows the relevant grants first and filters out ineligible matches with a reason.
   - Tested by: `test_ac2_relevant_grants_first_and_other_islands_excluded_with_reason` in [`tests/test_matching.py`](../tests/test_matching.py), and `test_matches_show_seeded_grants_with_sources` in [`tests/test_search.py`](../tests/test_search.py) (through the API and the database).
3. Given a profile with no island or location, when the user runs the matching flow, then the app asks for location before matching instead of guessing.
   - Tested by: `test_ac3_no_island_asks_for_location_and_does_not_match` in [`tests/test_matching.py`](../tests/test_matching.py), `test_matches_ask_for_island_before_matching` in [`tests/test_search.py`](../tests/test_search.py), and eval case `p6-no-location`.

**Failure case:** an invalid tracker edit shows an error and the saved record keeps its values. Tested by `test_invalid_status_edit_shows_error_and_keeps_saved_value` in [`tests/test_tracker.py`](../tests/test_tracker.py).

## Open questions

- ~~Confirm which grant sources matter most to nonprofit staff in Hawaii.~~ Answered by the interview: other nonprofits sharing opportunities by word of mouth matter most, then Grants.gov and local foundation websites. Newsletters help, but most of what they send isn't relevant or eligible.
- ~~Interview one nonprofit staff member to verify the real grant-search workflow.~~ Done; see [`interview.md`](interview.md). It led to making budget optional before matching (no rule uses it, and the interviewee wouldn't give it up front), and raised one open decision: whether to offer a "Statewide" island choice.
- ~~Decide whether matching should be rule-based, AI-assisted, or a mix of both.~~ Decided: a mix, with rules deciding (see "How matching works").
