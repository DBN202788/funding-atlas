---
name: Legislative Funding Atlas
description: What legislatures funded, line by line, set like the enrolled act it reports on.
colors:
  paper: "#FDFCF9"
  paper-2: "#F4F2EC"
  paper-3: "#ECE9E1"
  rule: "#D8D4C9"
  rule-ink: "#1A1917"
  ink: "#161513"
  ink-2: "#45423B"
  ink-3: "#66625A"
  navy: "#284A7C"
  navy-hover: "#1C3A66"
  navy-ink: "#FFFFFF"
  navy-soft: "#E6ECF5"
  red: "#B3261E"
  red-soft: "#F7E4E1"
  red-ink: "#8F1D16"
  none: "#857F73"
  night-paper: "#141517"
  night-paper-2: "#1C1E21"
  night-paper-3: "#25282C"
  night-rule: "#34383E"
  night-rule-ink: "#D9D7D0"
  night-ink: "#ECEAE4"
  night-ink-2: "#C4C1B8"
  night-ink-3: "#A19E95"
  night-navy: "#A9C1EA"
  night-navy-hover: "#C6D6F2"
  night-navy-ink: "#0F1F38"
  night-navy-soft: "#1F2D44"
  night-red: "#F08D83"
  night-red-soft: "#3A1E1B"
  night-red-ink: "#F6B3AB"
  night-none: "#737880"
typography:
  display:
    fontFamily: "Source Serif 4, Iowan Old Style, Georgia, Times New Roman, serif"
    fontSize: "clamp(2.3rem, 1.4rem + 3.6vw, 4.5rem)"
    fontWeight: 420
    lineHeight: 1.02
    letterSpacing: "-0.015em"
  page-title:
    fontFamily: "Source Serif 4, Iowan Old Style, Georgia, Times New Roman, serif"
    fontSize: "clamp(2rem, 1.4rem + 2.2vw, 3.1rem)"
    fontWeight: 420
    lineHeight: 1.02
    letterSpacing: "-0.015em"
  headline:
    fontFamily: "Source Serif 4, Iowan Old Style, Georgia, Times New Roman, serif"
    fontSize: "clamp(1.55rem, 1.2rem + 1.2vw, 2.1rem)"
    fontWeight: 500
    lineHeight: 1.12
    letterSpacing: "-0.012em"
  title:
    fontFamily: "Source Serif 4, Iowan Old Style, Georgia, Times New Roman, serif"
    fontSize: "1.22rem"
    fontWeight: 500
    lineHeight: 1.12
    letterSpacing: "-0.006em"
  line-title:
    fontFamily: "Source Serif 4, Iowan Old Style, Georgia, Times New Roman, serif"
    fontSize: "1.12rem"
    fontWeight: 500
    lineHeight: 1.35
  prose:
    fontFamily: "Source Serif 4, Iowan Old Style, Georgia, Times New Roman, serif"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.6
  lede:
    fontFamily: "Source Serif 4, Iowan Old Style, Georgia, Times New Roman, serif"
    fontSize: "clamp(1.12rem, 1rem + 0.4vw, 1.32rem)"
    fontWeight: 400
    lineHeight: 1.5
  body:
    fontFamily: "Public Sans, Segoe UI, system-ui, -apple-system, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "Public Sans, Segoe UI, system-ui, -apple-system, sans-serif"
    fontSize: "0.78rem"
    fontWeight: 650
    lineHeight: 1.2
    letterSpacing: "0.05em"
  mono:
    fontFamily: "IBM Plex Mono, ui-monospace, Consolas, monospace"
    fontSize: "0.82em"
    fontWeight: 400
    letterSpacing: "0"
rounded:
  hairline: "2px"
  sheet: "3px"
  pill: "999px"
spacing:
  gutter: "1.25rem"
  section: "3.25rem"
  margin: "4.5rem"
  measure: "68ch"
  page-max: "92rem"
components:
  button-primary:
    backgroundColor: "{colors.navy}"
    textColor: "{colors.navy-ink}"
    typography: "{typography.body}"
    rounded: "{rounded.sheet}"
    padding: "0.62rem 1.05rem"
  button-primary-hover:
    backgroundColor: "{colors.navy-hover}"
    textColor: "{colors.navy-ink}"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.sheet}"
    padding: "0.62rem 1.05rem"
  button-quiet-hover:
    backgroundColor: "{colors.paper-2}"
  button-plain:
    backgroundColor: "transparent"
    textColor: "{colors.navy}"
    padding: "0.62rem 0.4rem"
  button-plain-hover:
    backgroundColor: "{colors.navy-soft}"
    textColor: "{colors.navy-hover}"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sheet}"
    padding: "0.6rem 0.7rem"
    height: "2.75rem"
  chip:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.pill}"
    padding: "0.32rem 0.8rem"
  chip-pressed:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
  segment-selected:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.hairline}"
    padding: "0.42rem 0.8rem"
  nav-current:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.sheet}"
    padding: "0.55rem 0.7rem"
  mark-funded:
    textColor: "{colors.navy}"
  mark-pending:
    textColor: "{colors.ink-2}"
  mark-none:
    textColor: "{colors.ink-3}"
  mark-vetoed:
    textColor: "{colors.red}"
  citation:
    backgroundColor: "{colors.navy-soft}"
    textColor: "{colors.navy}"
    typography: "{typography.mono}"
    rounded: "{rounded.hairline}"
    padding: "0.05rem 0.35rem"
  notice:
    backgroundColor: "{colors.paper-2}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sheet}"
    padding: "0.75rem 0.95rem"
  notice-veto:
    backgroundColor: "{colors.red-soft}"
  panel:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.sheet}"
    padding: "1.25rem"
  panel-sunk:
    backgroundColor: "{colors.paper-2}"
  dock-button:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.pill}"
    padding: "0.8rem 1.15rem"
---

# Design System: Legislative Funding Atlas

## Overview

**Creative North Star: "The Enrolled Bill"**

The site is set like the appropriations act it reports on. Paper, ink and hairline rules carry almost everything; a section margin on the left holds § marks and line numbers; each record is a numbered line with its amount set flush right; and a vetoed line is struck through in red, as the Governor's pen would leave it. The page reads as a document first and an interface second: a reader should feel they are looking at the record itself, annotated, not at a dashboard about it.

Density is that of a printed schedule: tight rows separated by 1px rules, tabular figures, and no cards floating over a tinted canvas. Hierarchy comes from the serif's size and weight, from the heavier ink rule that opens a block, and from the margin, never from colour fills or shadows. One navy does every action; red is spent only where the record itself records a veto. The night edition is the same record on dark paper, with its own tuned values, not an inversion.

Motion follows the amendment metaphor: when the home search changes, the old lines are struck and leave, and the new lines arrive with a navy underline that fades, as inserted text does in an amended bill. Every animation is gated behind `prefers-reduced-motion: no-preference`.

**Key Characteristics:**
- A two-column sheet: a 4.5rem section margin for § marks and line numbers, then the body.
- Source Serif 4 for headings, record names, amounts and prose; Public Sans for controls and meta; IBM Plex Mono for line numbers, citations, form numbers and dates.
- Hairline rules (`rule`) between lines, a heavier ink rule (`rule-ink`) to open a block or a table.
- Navy for every action; red only for what is struck or cannot stand (vetoes, struck amounts, a failed or destructive action, an unverified citation); ink for everything else, including limits and warnings.
- Flat at rest; a single shadow exists only for layers that float above the page.

## Colors

A warm paper-and-ink palette with one working accent and one reserved signal colour.

### Primary
- **Docket Navy** (`navy`): every action and every affirmative outcome. Primary buttons, links, the focus ring, the "Funded / Appropriated / Named in an act" mark, funded bar segments, the usage meter, and the inserted-line underline. Hover deepens to **Navy Hover** (`navy-hover`); **Navy Wash** (`navy-soft`) backs citations, text selection, plain-button hover and autofill.

### Secondary
- **Veto Red** (`red`): the struck line and the "Vetoed" mark. Text-decoration strikes at 2px, the hatched vetoed bar segment, and the veto notice (`red-soft` ground, `red` border). **Red Ink** (`red-ink`) is the darker text tone on a `red-soft` ground.

### Neutral
- **Enrolling Paper** (`paper`): the page and every surface that sits in it (panels, dialogs, inputs, table header cells).
- **Second Sheet** (`paper-2`): sunk panels, notices, the search trigger, row hover, menu hover, the sign-in aside.
- **Third Sheet** (`paper-3`): empty tracks for the meter and mini bars.
- **Hairline** (`rule`): the 1px rule between lines, rows, sections and chips.
- **Ink Rule** (`rule-ink`): the heavier 1px rule that opens a block (masthead foot, page-head foot, lines head, table top at 2px, dialog head), and the border of inputs and quiet buttons.
- **Ink** (`ink`): body text, headings, selected chips and segments, the current workspace nav item, the dock button, the tooltip.
- **Second Ink** (`ink-2`): ledes, labels, meta that must still read, and the pending outcome marks.
- **Margin Ink** (`ink-3`): § marks, line numbers, placeholders, secondary meta, the "not found" marks.
- **No-Record Grey** (`none`): the bar segment for requests with no outcome found.

The night tokens (`night-*`) map one-to-one onto these roles under `prefers-color-scheme: dark`.

### Named Rules
**The Veto Pen Rule.** Red marks only what is struck or cannot stand. In the record: the "Vetoed" mark, a struck title or amount, the vetoed bar segment and a veto notice. In the interface, the same pen marks three things: a message saying an action failed (`.form-msg.error`, and an invalid field's border), the one destructive button (`.btn.danger`, deleting an account), and an advisor citation that matches no record (`.cite.badref`), which is a claim struck for lack of evidence. Red is never decoration, never an accent, and never a warning about something that still works: usage limits, notices and empty states are ink.

**The Ink, Not Alarm Rule.** Limits, warnings and uncertain outcomes are set in ink. The advisor's monthly question limit is a serif ink note under an ink rule, the "veto check uncertain" and "possible match" marks are `ink-2`, and "not found" is `ink-3`. Running out of questions is a fact about a plan, not an error.

**The One Navy Rule.** Navy is the only colour that means "you can act here" or "this was funded". No second accent exists.

## Typography

**Display Font:** Source Serif 4 (with Iowan Old Style, Georgia)
**Body Font:** Public Sans (with Segoe UI, system-ui)
**Label/Mono Font:** IBM Plex Mono (with ui-monospace, Consolas)

All three are self-hosted as WOFF2 in `web/assets/fonts`, split latin / latin-ext, with `font-display: swap`. Source Serif 4 and Public Sans are variable (weights 200 to 900 and 100 to 900); Plex Mono ships 400 and 500.

**Character:** A book serif for anything that belongs to the record (titles, names, amounts, prose) and a civic sans for anything that operates on it (buttons, fields, meta). The mono is the clerk's hand: line numbers, citation keys, form numbers and dates.

### Hierarchy
- **Display** (420, `clamp(2.3rem, 1.4rem + 3.6vw, 4.5rem)`, 1.02, -0.015em): the home act's h1, kept to about 15ch.
- **Page Title** (420, `clamp(2rem, 1.4rem + 2.2vw, 3.1rem)`, 1.02, -0.015em): h1 in a page head. The sign-in and workspace h1s step down further but keep the weight and tracking.
- **Headline** (500, `clamp(1.55rem, 1.2rem + 1.2vw, 2.1rem)`, 1.12, -0.012em): section h2s, balanced with `text-wrap: balance`.
- **Title** (500, 1.22rem, -0.006em): h3s. Record names and clause titles take 600 at 1.06 to 1.22rem.
- **Line Title** (500, 1.12rem, 1.35): a record on an enrolled line; the amount beside it is the same serif with tabular lining figures.
- **Prose** (400, 1.125rem, 1.6): explanatory serif text, held to 68ch with `text-wrap: pretty`.
- **Lede** (400, `clamp(1.12rem, 1rem + 0.4vw, 1.32rem)`, 1.5, `ink-2`): the paragraph under a heading.
- **Body** (Public Sans 400, 1rem, 1.5): controls and interface text. Meta lines run 0.82 to 0.88rem in `ink-3`.
- **Label** (Public Sans 650, 0.78rem, 0.05 to 0.07em, uppercase, `ink-2`): table column heads, the margin-note headings beside the act ("Coverage", "Last checked") and colophon headings. Each names the content directly under it.
- **Mono** (Plex Mono 400, 0.82em): citation keys, form numbers, dates; line numbers at 0.78rem in `ink-3`.

### Named Rules
**The Light Headline Rule.** Headings are serif at weight 500; the h1 drops to about 420 with -0.015em tracking. Weight is never the way to make a heading louder; size and the ink rule are.

**The Tabular Figures Rule.** Every amount, count and table cell uses `tabular-nums lining-nums` so columns of money align like a printed schedule.

## Layout

The page frame is 92rem wide with a 1.25rem gutter (respecting safe-area insets). Inside it, content sits on a **sheet**: a 4.5rem section margin column, then a flexible body. The margin holds the § mark for each section (Source Serif, 1.35rem, `ink-3`, linked to the section's anchor) and, on the home act, the line numbers of the enrolled list. Sections are separated by a hairline and 3.25rem / 3rem of block padding.

The home page is the **act**: margin, main column, and a 17 to 21rem notes column divided off by an ink rule. At 1100px the notes drop under the main column; at 720px the margin collapses to zero.

Other recurring layouts: `split` (content plus an 18 to 24rem side), `split even`, `split lean` (1.25fr / 1fr), and `grid2`, all collapsing to one column at 960px. The records toolbar runs search plus five filters, then three columns at 1180px, then two at 640px. The member workspace is a 15rem sticky side nav plus a main column capped at 64rem; at 860px the nav becomes a horizontal scroller.

Responsive steps observed: 1180, 1100, 960, 860, 760, 720, 640 and 560px, plus a 640px container query that turns result tables into labelled stacked rows.

### Named Rules
**The Margin Survives Rule.** On phones the section margin goes to zero, but § marks and line numbers stay. The § mark moves above its heading (1.05rem); line numbers move inside the line with a 1.9rem indent. A § mark is always `§`, a narrow no-break space (U+202F), then the number, so it never breaks across a line.

**The Kept Height Rule.** When the home search finds nothing, the list is rewritten in place, not collapsed: the list's height is frozen into `--slot` before the change, a single serif "Nothing in the record matches" line takes the place of the lines, and the amount header and footnote turn `visibility: hidden` so nothing below jumps.

## Elevation & Depth

The page is flat. Depth is carried by paper tone (`paper` / `paper-2` / `paper-3`) and by rules, with the heavier ink rule marking where a block begins. A single shadow exists, and only for layers that float above the page.

### Shadow Vocabulary
- **Lifted Sheet** (`box-shadow: 0 1px 2px rgb(20 18 14 / 0.06), 0 12px 32px -8px rgb(20 18 14 / 0.18)`): dialogs, the search palette, the popover site menu, the chart tooltip, the advisor dock and its button.
- **Ink Lip** (`box-shadow: 0 1px 0 var(--rule-ink)`): the home lookup field only, a printed underline rather than a lift.
- **Inset Bars** (`inset 0 -2px 0 navy` on the palette input when focused; `inset 3px 0 0 navy` on the active palette option): state marks drawn as rules.

### Named Rules
**The Flat Page Rule.** Nothing that lives in the document flow casts a shadow. If it scrolls with the page it is drawn with rules and paper tone; only a layer that floats above the page is lifted.

## Shapes

Corners are almost square: 3px on every bordered control and surface (buttons, inputs, panels, dialogs, notices, the dock), 2px on inner parts (segment buttons, citation keys, bar tracks, legend swatches). Full pills (999px) are kept for three things: filter chips, the usage meter, and the floating dock button. Borders are 1px, with tables opened by a 2px ink rule and keyboard hints given a 2px bottom border like a key cap. Outcome marks and interface icons are drawn in one 24-unit grid, 2px stroke, round caps and joins, in `currentColor`.

## Components

### Buttons
Plain, typeset and quick; they change colour, never position.
- **Shape:** gently squared (3px).
- **Primary:** navy ground, white text, Public Sans 600 at 0.95rem, 0.62rem / 1.05rem padding. Large adds 0.8rem / 1.35rem at 1.02rem.
- **Hover / Focus:** background and border to `navy-hover` over 160ms on the standard ease; focus is a 2px navy outline offset 2px.
- **Quiet:** transparent with an ink-rule border; hover fills `paper-2`.
- **Plain:** a text button in navy; hover gets a `navy-soft` wash.
- **Danger:** red outline and text, `red-soft` on hover (within The Veto Pen Rule: the only destructive action).
- **Disabled:** 50% opacity, not-allowed cursor.

### Chips
- **Style:** pill outline in `rule`, `paper` ground, `ink-2` text at 0.88rem.
- **State:** pressed chips fill with `ink` and set `paper` text; there is no coloured selected state.

### Segmented control
An ink-bordered strip with 2px inner padding; the selected segment fills with `ink`. Used for the sign-in mode switch, where it stretches to the form's width.

### Cards / Containers
- **Corner Style:** 3px.
- **Background:** `paper` with a `rule` border (panel), or `paper-2` with no border (sunk panel).
- **Shadow Strategy:** none (The Flat Page Rule).
- **Internal Padding:** 1.25rem with a 1rem internal gap.
- **Notice:** ink-rule border on `paper-2`, 0.92rem; the veto notice swaps to a red border on `red-soft`.

### Inputs / Fields
- **Style:** `paper` ground, 1px ink-rule border, 3px corners, 2.75rem minimum height, 1rem text. Textareas set in the serif. Labels sit above in Public Sans 600 at 0.86rem in `ink-2`, with hints in `ink-3` at 400.
- **Focus:** 2px navy outline, offset 1px.
- **Autofill:** a `navy-soft` inset wash, ink text.

### Navigation
- **Masthead:** sticky, 3.75rem tall, paper at 94% with an 8px blur, closed by an ink rule. The wordmark is serif 650 with a `§` in `ink-3` before it. The site menu is measured: when it fits it runs inline, otherwise it collapses behind a Menu button into a popover anchored to that button. The current page is ink 650 with a 2px navy underline set 0.5em below.
- **Search trigger:** a `paper-2` field-like button with a key-cap hint reading "Ctrl K", or "⌘K" on Apple platforms; Ctrl/⌘+K opens the palette from anywhere. On phones the trigger shows only its icon.
- **Workspace nav:** icon plus label rows in `ink-2`; hover `paper-2`; current item fills with `ink`.

### Outcome Marks (signature)
Every record outcome is shown as a drawn mark plus a plain-language label, Public Sans 600 at 0.84rem, never a filled badge. The status vocabulary maps to four tones and six drawn icons:
- **Funded** (`navy`, check): Funded, Appropriated, Named in an act.
- **Pending** (`ink-2`): Possible match (query), Funded but veto check uncertain (alert), In budget with vetoes not checked (half-filled circle).
- **None** (`ink-3`, weight 500): Not found by name, No budget citation, No funding listed, Withdrawn (dash); Outcome not checked (query).
- **Vetoed** (`red`, x): Vetoed.

### Enrolled Lines (signature)
The home list is an ordered list set like the lines of a bill: a mono line number in the margin, a serif title and amount on the first row, mono or sans meta below, and the outcome mark aligned under the amount. Each line closes on a hairline. A vetoed line strikes its title and amount with a 2px red line. On search, outgoing lines are struck and slide 6px left over 180ms; incoming lines rise 4px over 320ms with a 30ms stagger, and their titles carry a navy underline that fades over 900ms.

### Clauses
Feature lists are set as statute clauses: a serif `(a)`, `(b)` in `ink-3`, a serif 600 clause title, a serif description at 62ch, and a quiet button aligned right (below the text on phones).

### Schedules (tables)
Opened by a 2px ink rule; column heads use the Label style; rows close on hairlines; numbers right-aligned and tabular; row hover fills `paper-2`. Under a 640px container width, result tables become stacked rows where each cell carries its own label.

### Request Field (signature)
One small square per request, filled down each column: navy for funded, hatched red for vetoed, dark ink for possible, grey for none. The totals stand under it as a key whose widths follow the counts. It is drawn from the records, by `pipeline/site.py` on the home page and `requestField` in `atlas.js` elsewhere, so it changes with the data. Phones get a taller field, never a scaled-down one.

### Coverage Map and Coverage Table
The home map is a tile grid of states: navy for requests with outcomes, `navy-soft` for budget items, hatched for requests only, outlined for states with no records. Pressing a tile shows that state's note. Sources shows states against years, shaded by count with the number printed in every cell; a year held back says "Held".

### Bars, Years and Areas
Split bars use the outcome colours in a fixed order. Year charts share one scale, set the budgeted bar in front of the requested one, and leave a dashed gap that names the reason for a missing year. Under 640px the years lie down, one to a row. Program areas carry a single-line navy drawing, a name, a count and a split bar. On Records, a bar is a button that sets the matching filter.

### Folds, Timelines and Steps
Long notes sit in native `details` with the chevron beside the label, closed by default, with their first line as the summary. Nothing a reader needs before acting is folded: notices about uncertain outcomes stay open on the page. Key dates run along a navy line, down the page on phones. The checking process is four drawn steps joined by chevrons.

### Application Coach
A quiet list of the state's questions sits beside one question at a time; on phones it folds to "Question 6 of 14". Each question carries a drawn mark: check for strong, half circle for needs work, dash for missing. The question is a serif label, its tip a sans hint, and the coach's advice one sunk panel below the answer. Suggested wording sits on paper with its gaps in italic brackets, and always comes with a way back to the person's own words. Results open under an ink rule: a split bar of sections, up to three things to work on first, then the closest past requests. Earlier years get their own split bar below, because their vetoes haven't been checked. Nothing is red except a vetoed past request, and there's no overall score.

### Organization Lookup
One large Request Field with a list of matching names under it, and a segmented control to describe a new group instead. The result is one organization per page: its name as a serif heading, then four § clauses in reading order (what it asked for, similar organizations, what the funded ones covered, what to prepare). Yearly bars show the amount asked in paper grey with the budgeted part in navy, and outcomes use the split bar. With fewer than three funded matches, a sentence replaces the pattern column. "Not found" on a form is a quiet dash, never red.

### Search Palette and Dock
The palette is a dialog 44rem wide, 9vh from the top, with a serif 1.15rem input, a navy inset underline when focused, options marked by a 3px navy inset bar, and a foot naming Enter and Esc. The advisor dock is a floating 28rem sheet (full screen under 560px) opened by an ink pill button; both rise 10px over 240 to 260ms.

### Citations
Advisor answers cite records with small mono keys on `navy-soft`; hover inverts to navy. A citation that resolves to nothing switches to `red-soft` / `red-ink` with a help cursor: a claim struck for lack of evidence, within The Veto Pen Rule.

## Do's and Don'ts

### Do:
- **Do** set every section with a § mark in the margin as `§` + U+202F + number, and keep it on phones above the heading.
- **Do** keep line numbers on phones, moved inside the line with a 1.9rem indent.
- **Do** spend red only on what is struck or cannot stand (The Veto Pen Rule).
- **Do** show usage limits, uncertain outcomes and "not found" results in ink tones (The Ink, Not Alarm Rule).
- **Do** set headings in Source Serif 4 at weight 500, and h1 at 420 with -0.015em tracking.
- **Do** rewrite the home lines in place on an empty search and keep the list's height (The Kept Height Rule).
- **Do** bind search to Ctrl/⌘+K and label the key cap for the reader's platform.
- **Do** open a block with an ink rule and separate its rows with hairlines.
- **Do** draw every chart from the published records, and print the number beside the mark.
- **Do** use tabular lining figures for every amount and count.
- **Do** gate all motion behind `prefers-reduced-motion: no-preference`, using the standard ease `cubic-bezier(0.16, 1, 0.3, 1)`.

### Don't:
- **Don't** use red for decoration, emphasis, a second accent or a general alert.
- **Don't** colour a usage limit, quota message or empty result as an error.
- **Don't** add a second accent colour; navy is the only action colour.
- **Don't** put shadows on anything that scrolls with the page (The Flat Page Rule).
- **Don't** make headings bolder to make them louder; use size and the rule.
- **Don't** animate a chart in; it must never look half-drawn.
- **Don't** shorten a caveat to make a page lighter. Fold it, or set it beside the chart it qualifies.
- **Don't** collapse the home list when a search finds nothing.
- **Don't** drop § marks or line numbers on small screens.
- **Don't** show outcomes as filled colour badges; use the drawn mark and its plain label.
- **Don't** invert the day palette for night; use the tuned `night-*` tokens.
- **Don't** add red anywhere else. A new red use must be something struck, refused or failed, and belongs in The Veto Pen Rule before it ships.
