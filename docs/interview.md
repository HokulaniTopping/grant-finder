# Staff interview

One conversation (20–30 minutes) with someone at a small Hawaiʻi nonprofit who looks
for grants as part of their job. It answers three open items:

- how they search for grants now (proposal: "verify the real grant-search workflow")
- which grant sources matter most to them (proposal: open question)
- how real descriptions compare with the synthetic eval profiles (`docs/EVALUATIONS.md`)

Ask before you start whether you may take notes and use what they say, without their
name or organization, in a class project. Don't record their name, organization, or
anything they ask you to leave out.

## Questions

**Their work (2 min)**
1. What does your organization do, and what's your role?
2. How much of your time goes to finding and applying for grants?

**How they search now (8 min)**

3. Walk me through the last time you looked for a grant. Where did you start?
4. Which websites, newsletters, people, or lists do you check? Which ones actually lead
   to grants you apply for?
5. How do you decide whether you're eligible? What part of a listing do you read first?
6. Have you ever spent time on an application and then found out you weren't eligible?
   What happened?
7. How do you keep track of deadlines and where each application stands?

**A real description (5 min). This is for the evals.**

8. "If you had to describe your organization to a grant finder in two or three sentences,
   what would you write?" Ask them to write or say it, and copy it word for word.
9. Is there anything you'd leave out on purpose, such as budget or legal status? Why?

**Try the app (5–10 min, if they're willing)**

10. Open the live app on their device or yours:
    <https://grant-finder-432082080981.us-west1.run.app>. Paste their description from
    question 8. Without explaining, watch them check the fields and read the matches.
    - Were the extracted fields right? What did they correct?
    - Did they read the eligibility sentence and source link? Did they trust the reason?
    - Would the "listing checked" date make them go to the source first?
11. What would make this worth using instead of what you do now?

## Notes

Anonymous. Details that could identify the organization were changed; see the description below.

- **Date:** December 2026
- **Role and type of organization:** grant coordinator (administration, programs, and grant research), small Hawaiʻi nonprofit running education and technology programs

**How they search now:** Google first, with keywords for the current project (e.g. "environmental grants in Hawaiʻi"), then foundation and government sites. Grant work takes about 20–30% of their time, and more when a project needs funding. Finding grants is only part of it; "figuring out whether we're eligible and then actually putting together the application takes a lot of work."

**Sources that matter most:** other nonprofits sharing opportunities by word of mouth (the most useful), Grants.gov for federal funding, and local foundation websites. Newsletters help, but most of what they send isn't relevant or eligible.

**How they decide eligibility; any wasted applications:** they read who a grant is for first (nonprofits? which areas? which org types?), then the amount and what it funds, then requirements that disqualify at once: 501(c)(3) status, matching funds, minimum operating budget. They once spent time gathering materials for a grant that looked like a great fit, then found it was only open in certain states: "we could have figured that out earlier if the information had been easier to find."

**How they track deadlines and status:** a Google Sheet (grant name, amount, deadline, eligibility requirements, status) plus Google Calendar for deadlines. It works, but it's hard to keep updated with several grants at once.

**Their description (question 8), with identifying details changed:**

> I work for a nonprofit organization in Hawaiʻi that focuses on supporting local communities through educational programs and technology projects that support Hawaii.  A lot of our work is centered around building technology owned by and for Hawaiʻi communities.
> We are looking for funding opportunities that support nonprofit organizations working in Hawaiʻi, particularly grants related to technology, community ownership, education, and community development.

Changed from their words: one sentence about the organization's mission, and one of the four topics, which together could identify it. Everything else is word for word.

**What they'd leave out, and why:** the exact budget ("I wouldn't want to share sensitive financial information just to search for grants") and the exact legal structure or tax details, until an opportunity looks promising. They'd say they're a nonprofit.

**Trying the app: what they corrected, trusted, or ignored:** the extracted fields were "pretty accurate": it found that they're a Hawaiʻi nonprofit and their main areas. They'd fix anything that misread their programs. The eligibility sentence is "probably the most important part for me." They would always click the source link before applying. They'd trust the reason more if it said which parts of their description matched. The "listing checked" date matters because grants change often.

**What would make it worth using:** saving time, with relevant grants in one place and an explanation of why they qualify. They'd like filters for location, amount, deadline, and nonprofit requirements, and saving grants to come back to. "I wouldn't necessarily stop checking the original grant websites, but I would definitely use something like this as my starting point."

## What changes because of this

- **Proposal:** both open questions are answered (sources and the real workflow); see `docs/proposal.md`.
- **Evals:** the description above is case `r1-real-interview` (dataset `v2`). How it differs from the synthetic profiles is in `docs/EVALUATIONS.md`.
- **App, for a decision (not changed yet):**
  - **Budget is required before matching, but no rule uses it.** This interviewee wouldn't give a budget up front, so they would be stuck at the follow-up question. Making budget optional would remove that barrier; it changes proposal case 8, which expects the app to ask for it.
  - **There's no "Statewide" choice for the island.** Their description names only "Hawaiʻi", the state, and the island list offers single islands only. An organization that works on several islands has no honest answer to "Which island?"; a "Statewide" option would give it one.
  - **Requested:** filters (location, amount, deadline, requirements) and a reason that names the matching words from their description.
