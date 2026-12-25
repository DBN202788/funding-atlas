# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Delegated: plain HTML, CSS and JavaScript, split into separate pages with shared files and no build step. The data pipeline is Python, the member server is Node on Vercel, and the site is static on GitHub Pages with Vercel serving the same pages for testing. A framework would add a build step and a rebuild without solving a problem the product has.

## Users

- **Nonprofit staff and grant writers** preparing a request to a state legislature, often without research experience. They want to know what similar groups asked for, what got funded, and what to prepare.
- **Paying members** (the same people, more often): they use the advisor, check drafts, and save work across visits.
- Consultants and community leaders researching funding in their state.

## Product Purpose

Shows what nonprofits and communities asked state legislatures to fund, what reached a budget or act, and what to prepare before applying, with every figure linked to its source document. Success means a first-time applicant can find comparable funded projects and know what their state's form will ask, in minutes.

## Positioning

Built from the legislatures' own records, request by request, with each record linked to the source and checked against printed totals. It says what the record doesn't show (veto reasons, unfunded outcomes, name-match limits) instead of filling gaps with guesses.

## Operating Context

- States loaded: Florida (requests, budget links and vetoes for every year from FY2017-18, and application forms), Delaware (awards, FY2017–FY2027), Louisiana (2026 requests matched to acts, with vetoes, and 2027 requests), Maryland (bond initiatives, 2019–2026), Utah (requests only, 2016–2026), Mississippi (local projects with vetoes, 2022–2026 except 2025), Texas (budget items, 2022–2027), Georgia (budget changes, FY2022–FY2027), Alabama (named budget lines, FY2021–FY2027). Hawaii and Virginia are candidates.
- Data refreshes weekly on GitHub. New budgets are found automatically, and an issue tells the owner when one needs a person. The member server runs on Vercel, with Supabase for accounts and drafts.
- Sign-in methods: email and password, email link, and Google once it's enabled.

## Capabilities and Constraints

- **Free and public:** search, records, comparisons, patterns, state checklists, the program builder's outline, and "how similar requests fared".
- **Organization lookup (free, Florida only so far):** type an organization's name, or describe a new one, to see its past requests, the closest requests from similar groups, what the funded ones covered, and what to prepare. Groups are matched by the words their forms share, with no AI. It says when too few were funded to show a pattern, and offers names that look alike without merging them. A description typed for a new group stays in the browser unless the person sends it to the coach or advisor.
- **Membership:** the advisor (free accounts get a few questions to try it), the application coach, draft checks with the advisor, saved drafts, and exports. Price is undecided; Stripe is set up in test mode only.
- The advisor runs on Gemini's free tier while testing, with Claude planned for launch.
- **Application coach:** asks each state's questions one at a time or sorts a pasted draft, reads PDF, Word and text files inside the browser, rates each answer strong, needs work or missing, and suggests edits from the person's own facts. Florida is compared with full applications (FY2026-27 now, with FY2018-19 to FY2025-26 added as their forms are read), and Louisiana with form summaries. The other states get their questions, checklist and whatever public outcomes exist. It never adds facts, copies another application, or predicts funding. Sell it as "a stronger, complete, state-ready application".
- Never present a pattern as a prediction or a chance of funding. Never infer a veto reason.
- Legal pages (terms, privacy, refunds) are drafted in `web/legal/` but not published. They need the owner's details and a professional's review, and live payments stay off until they're up.

## Brand Commitments

- Product name: "Legislative Funding Atlas" (working name, availability not yet checked).
- Plain, careful voice: says what the record shows and what it doesn't.

## Evidence on Hand

- 34,928 records across nine states, with source links, in `web/data/`.
- No testimonials, customer logos, usage figures or press exist. Don't invent any.

## Product Principles

1. Every figure traces to a public source, one click away.
2. Say what the data can't tell you, plainly and in place.
3. Research stays free. Membership pays for help, not for access to public records.
4. A first-time applicant should never feel lost.

## Accessibility & Inclusion

WCAG 2.2 AA. Users include people new to research and people on phones, sometimes on slow connections.
