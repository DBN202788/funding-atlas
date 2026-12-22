"""Checks repeat filings, Louisiana line crediting and the search for new budgets, using saved pages only."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "pipeline" / "states")]
import alabama  # noqa: E402
import common  # noqa: E402
import louisiana  # noqa: E402
import mississippi  # noqa: E402
import repeats  # noqa: E402
import update  # noqa: E402
from fetch import cache_path  # noqa: E402

failures = 0


def check(label, ok, detail=""):
    global failures
    failures += not ok
    print(("PASS " if ok else "FAIL ") + label + (f": {detail}" if detail and not ok else ""))


def filing(record_id, name="Youth Center", amount=100, **more):
    return {"id": record_id, "state": "FL", "fiscal_year": "FY2027-28", "name": name, "requested": amount, **more}


# Repeat filings
pair = [filing("FL-1"), filing("FL-2", "Youth Center, Inc.")]
repeats.link(pair)
check("two filings of one request are linked", pair[1]["counted_in"] == {"id": "FL-1", "kind": "repeat", "budgeted": None} and pair[0]["counted_in"] is None)
funded = [filing("FL-1"), filing("FL-2", appropriated=50)]
repeats.link(funded)
check("the filing with budget money is the main one", funded[0]["counted_in"]["id"] == "FL-2")
for label, two in {
    "different amounts": [filing("FL-1"), filing("FL-2", amount=200)],
    "different years": [filing("FL-1"), filing("FL-2", fiscal_year="FY2026-27")],
    "different organizations": [filing("FL-1", organization="A"), filing("FL-2", organization="B")],
    "money on both": [filing("FL-1", appropriated=5), filing("FL-2", appropriated=9)],
    "no amounts": [filing("FL-1", amount=None), filing("FL-2", amount=None)],
}.items():
    check(f"{label}: not a repeat", repeats.link(two) == {})

# Louisiana budget lines
rivals = {"1": {"name": "Zoo Group", "amount": 500, "summary": "renovate the elephant house", "request_type": "Capital Outlay"},
          "2": {"name": "Zoo Group", "amount": 900, "summary": "run the summer camp", "request_type": "General Appropriation"}}
line = lambda amount, words: {"bill": "HB1", "amount": amount, "page": 1, "start": 1, "end": 2, "text": f"Payable to Zoo Group {words}", "fully_vetoed": False}
original = louisiana.entry_wording
louisiana.entry_wording = lambda entry: entry["text"]
check("a line goes to the request with the same amount", louisiana.request_for_line(line(500, ""), rivals)[0] == "1")
check("a line goes to the request with the same project", louisiana.request_for_line(line(77, "for elephant care"), rivals)[0] == "1")
check("a line that fits neither isn't assigned", louisiana.request_for_line(line(77, "for operating expenses"), rivals)[0] is None)
louisiana.entry_wording = original
check("session names follow the year", louisiana.session_label("28RS") == "2028 Regular Session")

# New budgets found without anyone naming them
for entry in mississippi.YEARS:
    text = mississippi.page_text(cache_path(mississippi.bill_page(entry["year"], *entry["bill"]), "mississippi").read_bytes())
    found = mississippi.find_list(text, entry["year"])
    check(f"Mississippi {entry['year']}: the project list is found in the law", bool(found) and found[0] == entry["section"], str(found))
    check(f"Mississippi {entry['year']}: no list is found for another year", mississippi.find_list(text, entry["year"] + 1) is None)
read, wrong = 0, []
for year, budget, path, act, columns, checks in alabama.SHEETS:
    try:
        layout = alabama.read_layout(cache_path(alabama.BASE + path, "alabama").read_bytes())
    except ValueError:
        continue  # An unusual sheet is reported to the owner, not guessed at.
    read += 1
    if layout["act"] != act or list(layout["columns"]) != list(columns) or any(abs(layout["columns"][k] - columns[k]) > 2 for k in columns):
        wrong.append((year, budget))
check("Alabama: every layout read from a sheet matches the one checked by hand", read >= 9 and not wrong, f"{read} read, wrong: {wrong}")

report = {}
years_on_page = common.years_on_page
common.years_on_page = lambda url, pattern: [2027, 2029]
common.watch_for_new_budget(report, "Texas", "https://example.test", "", 2027)
check("a newer budget is reported", "2029" in report.get("new_budget", ""))
common.years_on_page = lambda url, pattern: []
common.watch_for_new_budget(quiet := {}, "Texas", "https://example.test", "", 2027)
check("a changed page is reported, not ignored", "changed" in quiet.get("refresh_problem", "") and "new_budget" not in quiet)
common.years_on_page = years_on_page
items = update.review_items([{"state": "TX", "fiscal_year": "2026-27 biennium", "status": "published", **report}], [], [], [], {"removed": []}, [])
check("the owner's list starts with the new budget", any(heading == update.NEW_BUDGET for heading, _ in items), str(items))
workflow = (ROOT / ".github" / "workflows" / "update.yml").read_text(encoding="utf-8")
held = update.review_items([{"state": "MS", "fiscal_year": "2027 Regular Session", "status": "held_back", "reason": "Totals differ", "found_bill": ["SB 1", "Sen. A", ""]}], [], [], [], {"removed": []}, [])
check("a new year that can't be published is reported as a new budget", any(heading == update.NEW_BUDGET for heading, _ in held), str(held))
check("the workflow looks for the same heading", f"## {update.NEW_BUDGET}" in workflow)

print("\nAll new-budget tests passed" if not failures else f"\n{failures} failed")
sys.exit(1 if failures else 0)
