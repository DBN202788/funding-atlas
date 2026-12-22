"""Builds the public website into dist/, ready for any static web host.

Each page in web/ is a full document. Lines like <!--#include masthead--> pull in the shared
parts from web/partials/, and the home page gets its coverage figures and opening lines from the
published records, so its first screen shows real data before any script runs.
Usage: python -I pipeline/site.py
"""
import html
import json
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DIST = ROOT / "dist"
STATE_NAMES = {"FL": "Florida", "DE": "Delaware", "LA": "Louisiana", "MD": "Maryland", "UT": "Utah",
               "MS": "Mississippi", "TX": "Texas", "GA": "Georgia", "AL": "Alabama"}
STATE_ORDER = ["FL", "LA", "MD", "DE", "UT", "MS", "TX", "GA", "AL"]
# The front page opens with one line from each of these, so the sheet stays one screen long.
OPENING_LINES = {"FL", "LA", "MD", "MS", "TX"}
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
    return styles, paths


def decode(payload):
    d = payload["dict"]
    out = []
    for r in payload["rows"]:
        out.append({
            "state": d["state"][r[0]], "year": d["year"][r[2]], "name": r[3], "sponsor": "" if r[7] < 0 else d["sponsor"][r[7]],
            "requested": r[8], "appropriated": r[9], "vetoed": r[10], "status": d["status"][r[11]], "id": r[18],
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


def home_parts():
    """The opening lines and coverage notes for the home page, from the published records."""
    records = decode(json.loads((WEB / "data" / "records.json").read_text(encoding="utf-8")))
    meta = json.loads((WEB / "data" / "meta.json").read_text(encoding="utf-8"))
    styles, paths = script_tables()
    lines, coverage = [], []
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
            vetoed = [r for r in latest if r["status"] == "Vetoed by Governor" and r["vetoed"]]
            if vetoed:
                lines.append(max(vetoed, key=lambda r: r["vetoed"]))
        span = years[0] if len(years) == 1 else f"{years[0]} to {years[-1]}"
        coverage.append(f'<li><b>{STATE_NAMES[state]}</b><span class="n">{len(rows):,}</span><span class="d">{esc(span)}. {esc(STATE_NOTES[state])}</span></li>')
    return {
        "home-lines": "".join(line_item(r, styles, paths) for r in lines),
        "home-coverage": "".join(coverage),
        "stat total": f"{len(records):,}",
        "stat checked": esc(meta.get("checked") or meta.get("generated") or ""),
    }


def render(name, parts_cache=None):
    """Returns the finished HTML for one page in web/."""
    text = (WEB / name).read_text(encoding="utf-8")
    partials = {p.stem: p.read_text(encoding="utf-8").rstrip("\n") for p in (WEB / "partials").glob("*.html")}

    def include(match):
        return partials[match.group(1)]
    text = re.sub(r"<!--#include ([\w-]+)-->", include, text)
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


def build():
    if not (WEB / "data" / "records.json").exists():
        raise SystemExit("Run pipeline/build.py or pipeline/update.py first.")
    shutil.rmtree(DIST, ignore_errors=True)
    (DIST / "data").mkdir(parents=True)
    parts = home_parts()
    for page in sorted(WEB.glob("*.html")):
        (DIST / page.name).write_text(render(page.name, parts), encoding="utf-8")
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
    build()
