# Presentation notes

Slides: `docs/slides/presentation.html`, saved as `docs/presentation.pdf`. To rebuild the PDF
after editing the HTML:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer \
  --print-to-pdf=docs/presentation.pdf "file://$PWD/docs/slides/presentation.html"
```

Target: 8 minutes total. Times are on each slide.

| Slides | Time | Requirement |
|---|---|---|
| 2–4: user, how it works, the agent | 2½ min | user, task, README diagram traced for one action, what the agent does, its tools, data it reads/writes |
| 5: live demo | 3 min | one realistic input through the public URL |
| 6–7: challenge, eval result | 1½ min | one challenge with the coding agent; one saved Pydantic Evals result |
| 8: next improvement | 30 s | one improvement |

Slides 6 and 8 are marked ✏️ **Draft**. Put them in your own words, and remove the ✏️ line before you rebuild the PDF.

## Demo script (3 minutes)

Open <https://grant-finder-432082080981.us-west1.run.app> before you start. Have the
description below ready to paste. These steps were run against the live app on 2026-12-13.

1. **Describe (20 s).** Paste:
   > We're a 501(c)(3) on O'ahu with 4 staff. We run after-school coding and Hawaiian culture programs for about 60 middle schoolers in Waianae. Annual budget is around $350k. We want money for laptops and a summer program next year.

2. **Check the fields (40 s).** The AI fills in org type `501(c)(3)`, island O'ahu, budget
   350,000, focus areas youth education, STEM, and Hawaiian culture, and needs equipment and programs.
   Point at one quote, such as "around $350k" → budget. *"Every field shows the words it
   came from. If the island were missing, it would ask instead of guessing."*

3. **Matches (60 s).** Strong Foundation and Castle Foundation are ranked first: "Funds
   youth education; pays for programs." Open one and show the funder's eligibility sentence, the
   source link, and the "listing checked" date. Scroll down:
   - **Excluded:** the Kauaʻi cultural grant ("Only open to organizations on Kauaʻi") and Ola Maui Nui (Maui County only)
   - **Closed:** both DHHL grants (deadlines Nov 25 and Dec 1)
   *"The model only extracted fields. These decisions are rules in plain Python."*

4. **Save and track (50 s).** Save Castle, change its status to *drafting*, then copy
   the private link, open it in a new tab, and show that it's still there.

5. **Optional, if time allows (10 s).** In search, type "helping kūpuna stay healthy at home" to show search by meaning.

**Backup:** if the network fails, play the matching part of your recorded demo video.

## Video (3 minutes)

Record the same script. On a Mac, press **⌘⇧5** to open screen recording. Upload it as an
unlisted YouTube video or a Google Drive file anyone with the link can view, and send me the
link for the README.

## Raw material for the reflection

These are facts, not the reflection; that's yours to write. One clear moment you could use
is the first deploy (Dec 4):

- Local tests failed at first because `.venv` had been copied from an old Desktop folder,
  and its scripts pointed at the wrong Python.
- GitHub Actions deploy: there was no `GCP_*` variable at first, so the job was skipped. Then
  "permission to act as service account" (Cloud Build's compute account). Then "the
  --mount option requires BuildKit" (fixed in the Dockerfile, PR #20).
- The live app returned 500 on every database call. The `grant-finder-database-url` secret
  held `projects/.../secrets/DATABASE_URL_grant_finder` pasted four times. A second try used
  the owner account. The third try used `grant_finder_app`, which is what the
  least-privilege rule requires.
- A second `grant-finder` service in `us-central1` plus a Cloud Build trigger, left over from
  a console setup, made the console show "URL hidden until first successful build".
- Who did what: you ran every Cloud Shell and Neon step and handled the secrets. The agent
  read logs, narrowed each failure, fixed code and docs through PRs, and watched the
  deploys.
