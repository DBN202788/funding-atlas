# Legislative Funding Atlas

Helps nonprofits see what was requested from state legislatures, what reached a budget,
and what to prepare before applying. Everything links back to the source document.

## Project layout

| Path | Purpose |
|---|---|
| `pipeline/fetch.py` | Polite, cached downloader. It respects each site's crawl delay. |
| `pipeline/states/` | One adapter per state. Add a state by adding an adapter. |
| `pipeline/states/florida_budget.py` | Links Florida requests to budgets and vetoes. |
| `pipeline/tagging.py` | Keyword tags for program area and recipient type. |
| `pipeline/build.py` | Builds all outputs. |
| `pipeline/verify.py` | Independent checks. Run after every build. |
| `data/raw/` | Cached source documents (can be re-downloaded). |
| `data/manual/` | Decisions made by reading a match by hand, with the reason for each. |
| `data/out/` | `funding.sqlite` and `funding.csv`. |
| `pipeline/states/maryland.py`, `utah.py` | Maryland bond initiatives and Utah Requests for Appropriation. |
| `pipeline/states/mississippi.py`, `texas.py`, `georgia.py`, `alabama.py` | Named projects and recipients in those states' budget laws and reports. `common.py` holds what they share. |
| `pipeline/bills.py` | The sponsor of each budget bill. Add new sessions here by hand, from the bill itself. |
| `web/*.html` | The website's pages. Public research pages need no account; `signin.html` and `app.html` (the member workspace) appear once accounts are set up. |
| `web/assets/` | `atlas.js` (one script for every page), `coach.js` (the application coach, in the workspace only), `atlas.css`, and the self-hosted fonts. |
| `web/data/fl_years.json`, `fl_descriptions.json` | Yearly patterns and short descriptions from Florida's forms, for the application coach. Built with the rest of the data. |
| `pipeline/orgs.py` | Groups Florida's request forms by the organization that filed them, and picks the subject words used to compare them. Writes `web/data/orgs_FL.json`. It uses no AI. |
| `web/assets/orgs.js`, `organizations.js` | The organization lookup: the search and comparison, and its page. `server/lib/orgs.js` is a copy of `orgs.js` for the advisor; after changing one, copy it over the other. The server tests fail if they differ. |
| `web/assets/vendor/pdfjs/` | PDF.js, which reads a PDF draft inside the browser. It loads only when someone picks a PDF. |
| `web/data/coach.json` | The questions, tips and pre-filing steps the application coach uses for each state. Edited by hand when a state changes its form. |
| `web/partials/` | The masthead, footer and dialogs shared by every page, stitched in when the site is built. |
| `pipeline/site.py` | Builds the website into `dist/`, stitching in the shared parts and the home page's opening lines. Add `--drafts` to read the unpublished legal pages. |
| `pipeline/serve.py` | Serves `web/` on this computer for design work, stitching pages on each request. |
| `DESIGN.md` | The design system ("The Enrolled Bill"): colours, type, layout and components. |
| `server/` | The advisor, the application coach, sign-in checks and memberships. See `docs/MEMBERSHIP_SETUP.md`. |

## Run it

The full update job refreshes sources, checks the result and publishes only if the checks pass:

```bash
python -I pipeline/update.py
```

Add `--offline` to use saved copies only. Then build the public website into `dist/`:

```bash
python -I pipeline/site.py
```

To work on the pages, serve them on this computer at http://localhost:8765/:

```bash
python -I pipeline/serve.py
```

Run the tests:

```bash
python -I tests/test_update.py
```

```bash
python -I tests/test_new_budgets.py
```

```bash
python -I tests/test_end_to_end.py
```

Florida's request forms download on GitHub, 10 seconds apart, as the site asks. The weekly update reads new ones. `.github/workflows/florida_history.yml` reads the earlier years, FY2018-19 to FY2025-26. Start it once from the Actions tab: it runs for up to 150 minutes at a time, saves at the end of each run, restarts itself until it's done, and then rebuilds the site. It needs about 42 hours of running time in all.

To read one year on this computer instead (resumable, about 8 hours a year):

```bash
python -I pipeline/download_forms.py FY2026-27
```

PDF reading needs PyMuPDF (`pip install --user pymupdf`). See [docs/PUBLIC_LAUNCH.md](docs/PUBLIC_LAUNCH.md) to go public.

## How updates work

`.github/workflows/update.yml` runs every Monday once the project is on GitHub:

1. Downloads up to 500 new request forms.
2. Builds a new dataset in `data/staging`, from fresh copies of recent sources.
3. Runs `verify.py` and compares with the published data. New records are listed for the site.
4. Publishes only if every check passes. If a source is down, its last saved copy is used and flagged.
5. Updates `data/out/review.md` and a GitHub issue with anything a person should look at.
6. Rebuilds and deploys the website. A held-back update redeploys the previous data and emails the owner.

What it finds on its own, and what needs a person:

| State | By itself | Needs a person |
|---|---|---|
| Florida | New request years, forms, enrolled budgets, and vetoes once the signed law is published | |
| Delaware | New Grant-in-Aid acts and their sponsors | Only if an act doesn't match its printed totals |
| Maryland, Utah | New sessions | |
| Louisiana | New sessions' requests, shown as "Outcome not checked" | Adding the signed budget acts to `SESSION_BILLS`, once a year |
| Mississippi | New project lists, their vetoes and sponsors | Only if a list doesn't match the law's total |
| Alabama | New comparison sheets for recipients already in `NAMED` | New names, and sheets with an unusual layout |
| Texas, Georgia | Notices that a new budget is out | Picking the items that name a recipient, once per budget |

When a budget needs a person, the job opens a GitHub issue titled "New state budget to add to the atlas" and assigns it to the owner, then closes it once nothing is left. It can't write new state adapters or change checklists.

## Requests filed more than once

`pipeline/repeats.py` links filings with the same state, year, name and amount. Each stays as a record, and requested totals count it once. In Louisiana, a budget line goes to the request with the same amount or project words. A request that's part of a larger one is listed under `part_of` in `data/manual/la_review.json`.

## Rules for every adapter

1. A number is published only with a link to its source.
2. If a source has printed totals, the parsed data has to match them, or that year is held back.
3. Prefer exact identifiers over name matching. Anything uncertain gets its own status.
4. An appropriation is not a payment, and vetoes are tracked separately.
5. Don't copy personal contact details from filed forms into published data.
6. A budget bill's sponsor didn't necessarily ask for each item in it, so keep request sponsors and bill sponsors apart.

## Status

| State | Data | Remaining work |
|---|---|---|
| Florida | 19,178 Senate requests, FY2017-18 to FY2026-27. 10,254 linked to enrolled budgets by form number, with vetoes for every year. | House requests. |
| Delaware | 8,215 appropriations, FY2017 to FY2027, each year matching the act's printed totals. | |
| Louisiana | 227 NGO requests from the 2026 session, matched to Acts 3, 4 and 961 by name, with vetoes applied. 140 requests for 2027, with no outcome yet. | Load earlier sessions. One possible match (Xtreme Measures) can't be settled from the act, because it names a slightly different company. `legis.la.gov` fails DNS lookups on the build machine, so it's read only through GitHub's servers; use the Louisiana setup workflow for manual runs. New sessions need their budget bills added to `SESSION_BILLS`. |
| Maryland | 2,894 bond initiatives, 2019 to 2026, with outcomes. | |
| Utah | 1,725 requests, 2016 to 2026. | Outcomes aren't in the source list. |
| Mississippi | 1,401 Local Improvements projects from the 2022, 2023, 2024 and 2026 laws, with vetoes. | No 2025 list was found. A 2026 correction bill for older projects isn't applied. |
| Texas | 166 items from the 2022-23, 2024-25 and 2026-27 budgets, checked by hand. | Supplemental budget acts aren't read. New budgets need their sections added to `ACTS` in `texas.py`. |
| Georgia | 164 items from the FY2022 to FY2027 committee reports, including items the Governor said to disregard. | Hand-picked from agency budgets. Amended budgets and bonds aren't read. |
| Alabama | 818 named lines from the FY2021 to FY2027 comparison sheets. | Hand-picked lines. Line-item vetoes aren't checked separately. |
| Hawaii | None yet. | The site blocks automated access. Use a manual export or ask for permission. |

## Known limits

- Florida's request list has project titles, not recipient names. Forms add the recipient and its real type,
  but only FY2026-27 has been read so far. Until `florida_history.yml` has run, other years use keyword guesses.
  FY2017-18 forms are scanned paper with different questions, so they aren't read.
- Florida vetoes are read from the signed budget laws, which print vetoed lines struck through (`florida_vetoes.py`).
  A law is used only if its request numbers and amounts match the enrolled budget. A new year says "In budget, vetoes
  not checked" until its law is published, and each update looks for it. Some lines print no amount, so vetoed totals are a little low.
- Back sections of Florida's budget cite an earlier year's request numbers when they move leftover money. Those are skipped unless the project's name matches.
- The update job has run on GitHub since November 2026, but its searches for new Mississippi, Texas, Georgia
  and Alabama budgets haven't run there yet. Sites may treat a data center differently from this computer, so
  watch the first runs.
- "No budget citation" means no Senate form number was found. A project could still be funded through a
  House request or under other wording.
- Payment data is not loaded. A next source would be each state's spending or checkbook site.
- The Florida veto message is a third-party hosted copy of the Governor's letter. Replace it with an
  official copy if one can be found.
