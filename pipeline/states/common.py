"""Small helpers shared by the Mississippi, Texas, Georgia and Alabama adapters."""
import html as html_lib
import re
import site
import sys
import urllib.request

from fetch import USER_AGENT
from tagging import categorize, recipient_type

APPROPRIATED = "Appropriated"
VETOED = "Vetoed by Governor"
DROPPED = "Proposed, not in final budget"
DISREGARDED = "In budget, Governor said to disregard"


def pdf_pages(body):
    """The text of each PDF page, keeping the printed layout."""
    sys.path.append(site.getusersitepackages())
    import pymupdf
    with pymupdf.open(stream=body, filetype="pdf") as document:
        return [page.get_text(sort=True) for page in document]


def squeeze(text):
    return re.sub(r"\s+", " ", text or "").strip()


def dollars(text):
    return int(re.sub(r"[^\d]", "", text))


def shorten(text, limit=150):
    """Cuts at a word, so a long purpose still reads as a title. The full wording stays in the evidence."""
    text = squeeze(text).rstrip(" .;,")
    if len(text) <= limit:
        return text
    return text[:limit].rsplit(" ", 1)[0].rstrip(" ,;(") + "…"


def record(**fields):
    """Fills in the fields every record needs, with automatic tags where none are given."""
    base = {
        "organization": None, "group": None, "sponsor": None, "requested": None, "appropriated": None,
        "vetoed_amount": None, "form_number": None, "search_text": None, "budget_url": None, "veto_url": None,
    }
    base.update(fields)
    base.setdefault("category", categorize(base["name"], base["search_text"]))
    base.setdefault("recipient_type", recipient_type(base["organization"] or base["name"]))
    return base


def years_on_page(url, pattern):
    """The years an official page lists, read fresh. Used to notice a new budget."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        page = html_lib.unescape(response.read().decode("utf-8", "replace")).replace("\xa0", " ")
    return sorted({int(year) for year in re.findall(pattern, page)})


def watch_for_new_budget(report, state, url, pattern, newest):
    """Adds `new_budget` to a report when the state has published a later budget than the newest one read."""
    try:
        years = years_on_page(url, pattern)
    except Exception as error:
        report["refresh_problem"] = f"Couldn't check for a new {state} budget: {error}"
        return
    if not years:
        report["refresh_problem"] = f"The page that lists {state}'s budgets has changed: {url}"
    elif years[-1] > newest:
        report["new_budget"] = f"{state}'s budget for {years[-1]} is out, and its named items need picking by hand: {url}"
