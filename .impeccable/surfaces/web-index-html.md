---
version: 1
slug: "web-index-html"
primary_target: "web/index.html"
related_targets: ["web/app.html","web/signin.html","web/membership.html"]
---

# Surface brief: Legislative Funding Atlas, public site and member app

Scope: the public site (home, Explore, state guides, Patterns, Program builder, Sources, Membership) and the member app (sign-in, dashboard, advisor, drafts, account and billing). Home and Membership are Persuade; Explore, the member app and the sign-in page are Operate; state guides and Sources are Read.

Audience and job: nonprofit staff and grant writers checking what peers asked a legislature for and what was funded, then preparing their own request. Members return for the advisor and saved drafts.

Primary action: search every request from the home page's first screen, with real results showing at once.

Constraints: plain HTML, CSS and JS, no build step; GitHub Pages plus Vercel; every figure links to its source; no invented prices, customers or claims; WCAG 2.2 AA; works on phones and slow connections.

## Direction contract

THESIS: The site is typeset like the appropriations act it reports on: a public record you can cite, not a product brochure. It refuses the civic-tech default of a centred hero, a row of feature cards and a pricing table.

OWN-WORLD: Legal-paper white with ink black text, one navy for links and actions, and enrolled-bill red used only for vetoes and strikes. A serif text face sets headings and reading copy, a plain sans sets controls and data, and a monospace sets citations only. Section marks (§) sit in a left margin as working anchors, rules are hairlines, and outcomes are drawn marks: enacted check, red strike for vetoed, query for possible, dash for not found.

STORY: A visitor understands this is the public record of what legislatures funded, believes it because every line carries a citation and states its limits, and searches at once. A member signs in to a calm workspace with the advisor, drafts and billing.

FIRST VIEWPORT: Desktop: a thin masthead with the wordmark at left, nav centred, and Sign in plus Membership at the right. Below it is a sheet with a § margin. The heading "What legislatures funded, line by line" at about 4.5rem, with the search field directly under it, full width of the text column, as the primary action. Beneath, live result lines from the real data, with vetoed lines struck in red and citations in monospace. In the right column, notes on the record: coverage by state and a link to the method.

FORM: The Enrolled Bill, position 1 on the ordered list (the pick), seed:0d0a8a9177df0145. Signature interaction: typing in the search rewrites the result lines in place, like an amended section, with a brief strike-and-insert transition and no page reload.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance

Unresolved: price for membership; legal pages; Google sign-in needs the owner's Google Cloud setup.
