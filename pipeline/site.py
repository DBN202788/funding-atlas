"""Builds the public website into dist/, ready for any static web host.

Each page in web/ is a full document. Lines like <!--#include masthead--> pull in the shared
parts from web/partials/, and the home page gets its coverage figures and opening lines from the
published records, so its first screen shows real data before any script runs.
Usage: python -I pipeline/site.py
Add --drafts to also build the legal pages in web/legal/ for reading. Without it, they're left out until
site-config.json points to them, and a page with a detail still blank stops the build.
"""
import html
import json
import pathlib
import re
import shutil
import sys
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DIST = ROOT / "dist"
STATE_NAMES = {"FL": "Florida", "DE": "Delaware", "LA": "Louisiana", "MD": "Maryland", "UT": "Utah",
               "MS": "Mississippi", "TX": "Texas", "GA": "Georgia", "AL": "Alabama"}
STATE_ORDER = ["FL", "LA", "MD", "DE", "UT", "MS", "TX", "GA", "AL"]
# The front page opens with a line from each of these, plus a vetoed one from Florida, so the sheet stays one screen long.
OPENING_LINES = {"FL", "TX"}
NO_SPONSOR = "Sponsor not listed in source."
STATE_NOTES = {
    "FL": "Senate project requests, linked to the enrolled budget by form number.",
    "DE": "Grant-in-Aid awards, reconciled to the act's printed totals.",
    "LA": "NGO requests, matched to the acts by organization name.",
    "MD": "Legislative Bond Initiative capital requests, with funding.",
    "UT": "Requests for Appropriation with sponsors. Outcomes aren't published.",
    "MS": "Local projects written into law, with vetoes applied.",
    "TX": "Budget act items that name a recipient or place.",
    "GA": "Selected changes to agency budgets.",
    "AL": "Selected lines from the enacted budget sheets.",
}
# What each state's public record holds, which is how the front page map is filled in.
STATE_KINDS = {"FL": "both", "LA": "both", "MD": "both", "UT": "asked", "DE": "given", "MS": "given", "TX": "given", "GA": "given", "AL": "given"}
KIND_NAMES = {"both": "Requests and outcomes", "given": "Budget items only", "asked": "Requests only"}
# One square per state, each near its place on the map, as (column, row). Equal squares keep Delaware as easy to press as Texas.
TILES = {
    "AK": (1, 1), "ME": (12, 1), "VT": (11, 2), "NH": (12, 2),
    "WA": (2, 3), "ID": (3, 3), "MT": (4, 3), "ND": (5, 3), "MN": (6, 3), "IL": (7, 3), "WI": (8, 3), "MI": (9, 3), "NY": (10, 3), "RI": (11, 3), "MA": (12, 3),
    "OR": (2, 4), "NV": (3, 4), "WY": (4, 4), "SD": (5, 4), "IA": (6, 4), "IN": (7, 4), "OH": (8, 4), "PA": (9, 4), "NJ": (10, 4), "CT": (11, 4),
    "CA": (2, 5), "UT": (3, 5), "CO": (4, 5), "NE": (5, 5), "MO": (6, 5), "KY": (7, 5), "WV": (8, 5), "VA": (9, 5), "MD": (10, 5), "DE": (11, 5),
    "AZ": (3, 6), "NM": (4, 6), "KS": (5, 6), "AR": (6, 6), "TN": (7, 6), "NC": (8, 6), "SC": (9, 6), "DC": (10, 6),
    "OK": (5, 7), "LA": (6, 7), "MS": (7, 7), "AL": (8, 7), "GA": (9, 7),
    "HI": (1, 8), "TX": (5, 8), "FL": (10, 8),
}
FUNDED = {"Funded", "Appropriated", "Appropriated (name match)", "Funded (veto check uncertain)", "In enrolled budget (veto check pending)"}


def esc(value):
    return html.escape(str(value if value is not None else ""), quote=True)


def money(n):
    return "—" if n is None else "$" + f"{round(n):,}"


def year_key(y):
    m = re.search(r"\d{4}", str(y))
    return m.group(0) if m else ""


def script_tables():
    """Reads the outcome marks from the site's script, so the page and the script can't disagree."""
    script = (WEB / "assets" / "atlas.js").read_text(encoding="utf-8")
    block = re.search(r"const STATUS_STYLE = \{([\s\S]*?)\n\};", script).group(1)
    styles = {m[1]: (m[2], m[3], m[4]) for m in re.finditer(r'^\s*"([^"]+)": \["(\w+)", "(\w+)", "([^"]+)"\]', block, re.M)}
    paths = {m[1]: m[2] for m in re.finditer(r"^\s*(\w+): '([^']*)',", re.search(r"const ICON_PATHS = \{([\s\S]*?)\n\};", script).group(1), re.M)}
    paths.update({m[1]: m[2] for m in re.finditer(r"^\s*\"([^\"]+)\": '([^']*)',", re.search(r"const AREA_ICONS = \{([\s\S]*?)\n\};", script).group(1), re.M)})
    return styles, paths


def decode(payload):
    d = payload["dict"]
    out = []
    for r in payload["rows"]:
        out.append({
            "state": d["state"][r[0]], "year": d["year"][r[2]], "name": r[3], "sponsor": "" if r[7] < 0 else d["sponsor"][r[7]],
            "requested": r[8], "appropriated": r[9], "vetoed": r[10], "status": d["status"][r[11]], "id": r[18], "category": d["category"][r[5]],
        })
    return out


def mark(status, styles, paths):
    cls, icon, label = styles.get(status, ("none", "dash", status))
    svg = f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths.get(icon, "")}</svg>'
    return f'<span class="mark {cls}">{svg}{esc(label)}</span>'


def line_item(r, styles, paths):
    vetoed = (r["status"] == "Vetoed by Governor" or bool(r["vetoed"])) and r["vetoed"] is not None
    amount = r["vetoed"] if vetoed else (r["appropriated"] if r["appropriated"] is not None else r["requested"])
    asked = not vetoed and r["appropriated"] is None and r["requested"] is not None
    meta = f'<span>{esc(STATE_NAMES.get(r["state"], r["state"]))} · {esc(r["year"])}</span>'
    if asked:
        meta += "<span>Amount asked</span>"
    meta += f'<span>{"Sponsor: " + esc(r["sponsor"]) if r["sponsor"] else NO_SPONSOR}</span>'
    meta += f'<span class="cite-ref" translate="no">{esc(r["id"])}</span>'
    return (f'<li{" class=\"vetoed\"" if vetoed else ""}><button class="line-title" type="button" data-id="{esc(r["id"])}">{esc(r["name"])}</button>'
            f'<span class="line-amt">{"<span class=\"sr-only\">Vetoed amount </span>" if vetoed else ""}{money(amount)}</span>'
            f'<span class="line-meta">{meta}</span><span class="line-out">{mark(r["status"], styles, paths)}</span></li>')


def drawn(name, paths):
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{paths.get(name, "")}</svg>'


def field_svg(groups, rows, key):
    """One square per request, filled down each column in turn. A pattern draws the squares, so 3,000 of them cost three shapes."""
    total, step, start, shapes = sum(n for _, n in groups), 8, 0, []
    columns = -(-total // rows)

    def block(column, row, wide, high):
        return f"M{column * step} {row * step}h{wide * step - 1}v{high * step - 1}h{1 - wide * step}z" if wide > 0 and high > 0 else ""
    for cls, n in groups:
        end = start + n
        (c0, r0), (c1, r1) = divmod(start, rows), divmod(end, rows)
        if c0 == c1:
            path = block(c0, r0, 1, r1 - r0)
        else:
            path = block(c0, r0, 1, rows - r0) + block(c0 + 1, 0, c1 - c0 - 1, rows) + block(c1, 0, 1, r1)
        if n:
            shapes.append(f'<path d="{path}" fill="url(#{key}-{cls})"/>')
        start = end
    marks = {
        "funded": '<rect class="f-funded" width="6" height="6"/>',
        "vetoed": '<rect class="f-vetoed" width="6" height="6"/><path class="f-slash" d="M0 6 6 0"/>',
        "none": '<rect class="f-none" width="6" height="6"/>',
    }
    defs = "".join(f'<pattern id="{key}-{cls}" width="{step}" height="{step}" patternUnits="userSpaceOnUse">{marks[cls]}</pattern>' for cls, n in groups if n)
    return f'<svg class="field-{key}" viewBox="0 0 {columns * step - 2} {rows * step - 2}" aria-hidden="true"><defs>{defs}</defs>{"".join(shapes)}</svg>'


def outcome_groups(rows):
    funded = sum(1 for r in rows if r["status"] in FUNDED)
    vetoed = sum(1 for r in rows if r["status"] == "Vetoed by Governor")
    return [("funded", funded), ("vetoed", vetoed), ("none", len(rows) - funded - vetoed)]


def year_drawing(records, paths):
    """The newest Florida year whose vetoes have been checked: every request, then the same requests by program area."""
    florida = [r for r in records if r["state"] == "FL"]
    checked = {r["year"] for r in florida if r["status"] in ("Funded", "Vetoed by Governor")}
    if not checked:
        raise SystemExit("No Florida year has been checked for vetoes, so the front page has nothing to draw.")
    year = max(checked, key=year_key)
    rows = [r for r in florida if r["year"] == year]
    groups, total = outcome_groups(rows), len(rows)
    funded, vetoed, other = (n for _, n in groups)
    names = {"funded": ("Funded after vetoes", "check"), "vetoed": ("Vetoed by the Governor", "x"), "none": ("No budget citation found", "dash")}
    key = "".join(f'<li style="--n:{n}"><b>{n:,}</b><span class="mark {cls}">{drawn(names[cls][1], paths)}{names[cls][0]}</span><span class="small muted">{n / total:.0%} of requests</span></li>' for cls, n in groups)
    label = f"Of {total:,} Florida requests in {year}, {funded:,} were funded after vetoes, {vetoed:,} were vetoed and {other:,} have no budget citation."
    field = f'<div class="field-plate" role="img" aria-label="{esc(label)}">{field_svg(groups, 18, "wide")}{field_svg(groups, 42, "tall")}</div><ul class="field-key">{key}</ul>'

    areas = sorted({r["category"] for r in rows}, key=lambda c: (c == "Other", -sum(1 for r in rows if r["category"] == c)))
    sizes = {c: outcome_groups([r for r in rows if r["category"] == c]) for c in areas}
    most = max(sum(n for _, n in g) for g in sizes.values())
    items = []
    for area in areas:
        count = sum(n for _, n in sizes[area])
        segs = "".join(f'<span class="seg {cls}" style="width:{n / most:.2%}"></span>' for cls, n in sizes[area] if n)
        words = ", ".join(f"{n:,} {w}" for (_, n), w in zip(sizes[area], ("funded", "vetoed", "with no citation")))
        href = "records.html?" + urllib.parse.urlencode({"state": "FL", "year": year, "area": area})
        items.append(f'<li><a class="area" href="{esc(href)}" data-tip="{esc(area)}: {words}">{drawn(area, paths)}<span class="area-name">{esc(area)}</span><span class="area-n">{count:,}<span class="sr-only"> requests: {words}</span></span><span class="track" aria-hidden="true">{segs}</span></a></li>')
    return {"stat year": esc(year), "stat filed": f"{total:,}", "home-field": field, "home-areas": "".join(items)}


def state_map(records):
    """The nine states on a map of equal squares, and a panel for each with its records by year."""
    tiles = "".join(f'<span class="tile" style="grid-area:{row}/{col}" aria-hidden="true">{code}</span>' for code, (col, row) in TILES.items() if code not in STATE_KINDS)
    panels = []
    for state in STATE_ORDER:
        rows = [r for r in records if r["state"] == state]
        if not rows:
            continue
        first = not panels
        years = sorted({r["year"] for r in rows}, key=lambda y: (year_key(y), y))
        counts = [sum(1 for r in rows if r["year"] == y) for y in years]
        col, row = TILES[state]
        name, kind = STATE_NAMES[state], STATE_KINDS[state]
        tiles += (f'<button class="tile on {kind}" type="button" data-state="{state}" aria-pressed="{"true" if first else "false"}" aria-controls="coverage" style="grid-area:{row}/{col}" '
                  f'data-tip="{name}: {len(rows):,} records">{state}<span class="sr-only"> {name}, {len(rows):,} records</span></button>')
        bars = "".join(f'<span style="--h:{n / max(counts):.3f}" data-tip="{esc(y)}: {n:,} records"></span>' for y, n in zip(years, counts))
        spoken = "; ".join(f"{y}: {n:,}" for y, n in zip(years, counts))
        ends = f'<span>{esc(years[0])}</span>' + (f'<span>{esc(years[-1])}</span>' if len(years) > 1 else "")
        panels.append(f'<li data-panel="{state}"{"" if first else " hidden"}><b>{name}</b><span class="n">{len(rows):,} records</span>'
                      f'<span class="d">{esc(STATE_NOTES[state])}</span>'
                      f'<span class="year-bars" role="img" aria-label="Records by year. {esc(spoken)}">{bars}</span><span class="year-ends" aria-hidden="true">{ends}</span>'
                      f'<a href="records.html?state={state}">Open {name}\'s records</a></li>')
    legend = "".join(f'<li><i class="tile on {kind}"></i>{label}</li>' for kind, label in KIND_NAMES.items())
    return {"home-map": f'<div class="tilemap" role="group" aria-label="States in the atlas">{tiles}</div><ul class="map-key">{legend}</ul>', "home-coverage": "".join(panels)}


def advisor_example(r):
    """A sample answer built from a real record, so the front page never quotes a made-up one."""
    return (f'<p class="turn-q">What was the largest {STATE_NAMES[r["state"]]} request funded in {esc(r["year"])}?</p>'
            f'<div class="answer"><p>{esc(r["name"])}, at {money(r["appropriated"])}. <button class="cite" type="button" data-id="{esc(r["id"])}" translate="no">{esc(r["id"])}</button></p></div>')


def home_parts():
    """The opening lines, map and drawings for the home page, from the published records."""
    records = decode(json.loads((WEB / "data" / "records.json").read_text(encoding="utf-8")))
    meta = json.loads((WEB / "data" / "meta.json").read_text(encoding="utf-8"))
    styles, paths = script_tables()
    lines, example = [], None
    for state in STATE_ORDER:
        rows = [r for r in records if r["state"] == state]
        if not rows:
            continue
        years = sorted({r["year"] for r in rows}, key=lambda y: (year_key(y), y))
        latest = [r for r in rows if r["year"] == years[-1]]
        funded = [r for r in latest if r["status"] in FUNDED and r["appropriated"]]
        pick = max(funded, key=lambda r: r["appropriated"]) if funded else max(latest, key=lambda r: r["requested"] or 0)
        if state in OPENING_LINES:
            lines.append(pick)
        if state == "FL":
            settled = [r for r in rows if r["status"] == "Funded" and r["appropriated"]]
            example = max(settled, key=lambda r: (year_key(r["year"]), r["appropriated"])) if settled else None
            vetoed = [r for r in latest if r["status"] == "Vetoed by Governor" and r["vetoed"]]
            if vetoed:
                lines.append(max(vetoed, key=lambda r: r["vetoed"]))
    return {
        "home-lines": "".join(line_item(r, styles, paths) for r in lines),
        "home-example": advisor_example(example) if example else "",
        **state_map(records),
        **year_drawing(records, paths),
        "stat total": f"{len(records):,}",
        "stat checked": esc(meta.get("checked") or meta.get("generated") or ""),
    }


LEGAL_PAGES = {"termsUrl": ("terms.html", "Terms"), "privacyUrl": ("privacy.html", "Privacy"), "refundUrl": ("refunds.html", "Refunds and cancelling")}
LEGAL_BLANKS = {"operator": "your legal or business name", "address": "your mailing address", "email": "your support email", "law": "your state", "effective": "date", "refundDays": "number"}


def legal_pages():
    """The legal pages site-config.json turns on. They link to each other, so it's all three or none."""
    config = json.loads((WEB / "data" / "site-config.json").read_text(encoding="utf-8"))
    chosen = [name for key, (name, _) in LEGAL_PAGES.items() if config.get(key) == name]
    if chosen and len(chosen) < len(LEGAL_PAGES):
        raise SystemExit("site-config.json must turn on terms.html, privacy.html and refunds.html together, because they link to each other.")
    return chosen


def fill_legal(name, text, draft):
    """Puts the owner's details into a legal page. A draft shows what's missing; a published page can't have gaps."""
    details = json.loads((WEB / "legal" / "details.json").read_text(encoding="utf-8"))

    def detail(match):
        key = match.group(1)
        value = str(details.get(key) or "").strip()
        if value and key == "email":
            return f'<a href="mailto:{esc(value)}">{esc(value)}</a>'
        if not value and not draft:
            raise SystemExit(f"{name} can't be published: fill in \"{key}\" in web/legal/details.json first.")
        return esc(value) if value else f'<mark class="blank">[{LEGAL_BLANKS[key]}]</mark>'
    text = re.sub(r"<!--#legal (\w+)-->", detail, text)
    note = '<p class="notice"><b>Draft, not in effect.</b> Have a qualified professional review it first. Marked gaps are details only you can supply.</p>'
    return text.replace("<!--#legal-draft-->", note if draft else "")


def render(name, parts_cache=None, draft=False):
    """Returns the finished HTML for one page in web/."""
    legal = {page for page, _ in LEGAL_PAGES.values()}
    text = (WEB / "legal" / name if name in legal else WEB / name).read_text(encoding="utf-8")
    partials = {p.stem: p.read_text(encoding="utf-8").rstrip("\n") for p in (WEB / "partials").glob("*.html")}

    def include(match):
        return partials[match.group(1)]
    text = re.sub(r"<!--#include ([\w-]+)-->", include, text)
    text = text.replace("<!--#legal-links-->", "".join(f'<li><a href="{page}">{label}</a></li>' for page, label in LEGAL_PAGES.values() if draft or page in legal_pages()))
    if name in legal:
        text = fill_legal(name, text, draft)
    if "<!--#home-" in text or "<!--#stat " in text:
        parts = parts_cache if parts_cache is not None else home_parts()
        text = re.sub(r"<!--#((?:home-[\w-]+)|(?:stat \w+))-->", lambda m: parts[m.group(1)], text)
    # Mark the current page in the navigation.
    text = text.replace(f'<li><a href="{name}">', f'<li><a href="{name}" aria-current="page">')
    leftover = re.search(r"<!--#[^>]*-->", text)
    if leftover:
        raise SystemExit(f"{name}: unknown placeholder {leftover.group(0)}")
    return text


NOT_FOUND = """<main id="main" class="page" tabindex="-1">
  <header class="page-head"><h1>That page isn't in the atlas</h1><p class="lede">The address may be mistyped, or the page may have moved when the site was reorganized.</p></header>
  <div class="row"><a class="btn" href="index.html">Go to the front page</a><a class="btn quiet" href="records.html">Search the records</a></div>
</main>"""


def not_found(page: str) -> str:
    """The 404 page: the site's frame around a short message. GitHub Pages serves it at the
    missing address, so a base address keeps its styles and links working at any depth."""
    page = re.sub(r"<main\b.*?</main>", lambda _: NOT_FOUND, page, count=1, flags=re.S)
    page = re.sub(r"<title>.*?</title>", "<title>Page not found · Legislative Funding Atlas</title>", page, count=1)
    page = page.replace('data-page="sources"', 'data-page="missing"', 1).replace(' aria-current="page"', "")
    return page.replace("<head>", '<head>\n<base href="/funding-atlas/">', 1)


def build(drafts=False):
    if not (WEB / "data" / "records.json").exists():
        raise SystemExit("Run pipeline/build.py or pipeline/update.py first.")
    shutil.rmtree(DIST, ignore_errors=True)
    (DIST / "data").mkdir(parents=True)
    parts = home_parts()
    for page in sorted(WEB.glob("*.html")):
        (DIST / page.name).write_text(render(page.name, parts), encoding="utf-8")
    for page in [name for name, _ in LEGAL_PAGES.values()] if drafts else legal_pages():
        (DIST / page).write_text(render(page, draft=drafts), encoding="utf-8")
    shutil.copytree(WEB / "assets", DIST / "assets")
    for item in (WEB / "data").iterdir():
        if item.is_file():
            shutil.copy2(item, DIST / "data" / item.name)
    # The footer and the sources page link to this file, so a missing copy stops the build.
    shutil.copy2(ROOT / "data" / "out" / "funding.csv", DIST / "data" / "funding.csv")
    (DIST / "robots.txt").write_text("User-agent: *\nAllow: /\nDisallow: /app.html\nDisallow: /signin.html\n", encoding="utf-8")
    (DIST / ".nojekyll").write_text("", encoding="utf-8")
    (DIST / "404.html").write_text(not_found(render("sources.html", parts)), encoding="utf-8")
    size = sum(p.stat().st_size for p in DIST.rglob("*") if p.is_file())
    print(f"Built dist/ ({size / 1e6:.1f} MB)")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    build(drafts="--drafts" in sys.argv[1:])
