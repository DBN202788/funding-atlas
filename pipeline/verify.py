"""Independent checks on the published dataset. Run after build.py.

These read the built SQLite file and re-derive figures from the source PDFs and
pages by a route separate from the adapters, so a bug in a parser is less likely
to confirm itself. Exits non-zero if any check fails.
"""
import glob
import json
import os
import pathlib
import random
import re
import site
import sqlite3
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.append(site.getusersitepackages())
import pymupdf  # noqa: E402

from fetch import cache_path  # noqa: E402

ROOT = HERE.parent
STAGING = os.environ.get("ATLAS_STAGING")
OUT = pathlib.Path(STAGING) / "out" if STAGING else ROOT / "data" / "out"
WEB = pathlib.Path(STAGING) / "web" if STAGING else ROOT / "web" / "data"
db = sqlite3.connect(OUT / "funding.sqlite")
db.row_factory = sqlite3.Row
failures = []


def check(label, passed, detail=""):
    print(("PASS " if passed else "FAIL ") + label + (f"  [{detail}]" if detail else ""))
    if not passed:
        failures.append(label)


# 1. No duplicate ids, and every record has a source.
total = db.execute("select count(*) from records").fetchone()[0]
unique = db.execute("select count(distinct id) from records").fetchone()[0]
check("record ids are unique", total == unique, f"{total} rows")
missing = db.execute("select count(*) from records where source_url is null or source_url = ''").fetchone()[0]
check("every record links to a source", missing == 0)
bad = db.execute("select count(*) from records where source_url not like 'https://%'").fetchone()[0]
check("every source link is a full https address", bad == 0, f"{bad} bad")

# 2. Delaware per-year sums equal the grand totals printed in each act's synopsis.
# FY2017 prints no grand total, so its four section totals were added by hand. FY2020's lines add up to $12 more than
# the act's total, because the act rounds a line that's repeated 38 times.
PRINTED = {"FY2027": 99407051, "FY2026": 98283625, "FY2025": 98498026, "FY2024": 71992624, "FY2023": 69393906, "FY2022": 63248262,
           "FY2021": 54454798, "FY2020": 55053772 + 12, "FY2019": 52145638, "FY2018": 37248905, "FY2017": 23228686 + 16470687 + 5889906 + 305287}
for year, printed in PRINTED.items():
    parsed = db.execute("select sum(appropriated) from records where state='DE' and fiscal_year=?", (year,)).fetchone()[0]
    check(f"Delaware {year} sum equals printed grand total", parsed == printed, f"{parsed:,} vs {printed:,}")

# 3. Random Florida budget links: the cited number and amount appear in the budget page itself.
random.seed(2026)
url = "https://www.flsenate.gov/Session/Bill/2026E/5001E/BillText/er/PDF"
doc = pymupdf.open(cache_path(url, "florida_gaa"))
sample = db.execute("select * from records where fiscal_year='FY2026-27' and status='Funded' and appropriated > 0").fetchall()
misses = []
for row in random.sample(list(sample), 60):
    form, amount = row["form_number"], f"{row['appropriated']:,}"
    pages = re.search(r"p\. ([\d, ]+)", row["evidence"]).group(1)
    page_numbers = [int(p) for p in pages.split(",") if p.strip()]
    text = " ".join(doc[p - 1].get_text() for p in page_numbers)
    # Forms split across lines of the budget add up, so the sum may not print as one number.
    if not re.search(rf"\(SF\s+{form}\)", text) or (amount not in text and len(page_numbers) == 1):
        misses.append((form, amount, page_numbers))
check("60 random funded Florida records verify against the budget page", len(misses) <= 3, f"misses: {misses}")

# 3b. Florida vetoes, read by eye from the signed laws' pages. The last three were wrong when a scanned letter was used.
EYE = {("FY2023-24", "3207"): (0, 500000), ("FY2023-24", "3208"): (0, 34152450), ("FY2023-24", "2713"): (0, 4000000), ("FY2023-24", "2958"): (0, 11000000),
       ("FY2023-24", "1037"): (9000000, None), ("FY2023-24", "2739"): (20000000, None), ("FY2023-24", "3198"): (75000000, None),
       ("FY2026-27", "2319"): (0, 750000), ("FY2026-27", "3176"): (0, 80060), ("FY2026-27", "3565"): (0, 500000), ("FY2026-27", "2938"): (350000, None), ("FY2026-27", "3711"): (450000, None)}
wrong = []
for (year, form), expected in EYE.items():
    row = db.execute("select appropriated, vetoed_amount from records where state='FL' and fiscal_year=? and form_number=?", (year, form)).fetchone()
    if not row or tuple(row) != expected:
        wrong.append((year, form, tuple(row) if row else None))
check("Florida outcomes match the signed laws' pages", not wrong, str(wrong))
unchecked = [r[0] for r in db.execute("select distinct fiscal_year from records where state='FL' and status like 'In enrolled%' and fiscal_year <= 'FY2026-27'")]
check("every Florida year through FY2026-27 has its vetoes", not unchecked, str(unchecked))

# 4. Vetoed records: nothing counted as money in the budget, and each has a veto source.
leak = db.execute("select count(*) from records where status='Vetoed by Governor' and appropriated > 0").fetchone()[0]
check("vetoed records carry no budgeted money", leak == 0)
no_link = db.execute("select count(*) from records where status='Vetoed by Governor' and (veto_url is null or veto_url='')").fetchone()[0]
check("vetoed records link to the veto message", no_link == 0)

# 5. Funded amounts should not exceed the request by a wide margin, which would suggest a misread number.
odd = db.execute("select form_number, name, requested, appropriated from records where state='FL' and appropriated > requested * 3 and requested > 0").fetchall()
print(f"INFO Florida records budgeted above 3x the request: {len(odd)}")
for row in odd[:15]:
    print("     ", dict(row))

# 5b. Louisiana: anchors read by hand from the acts, and every veto letter fully applied.
la_total = db.execute("select count(*) from records where state='LA' and id like 'LA-26RS-%'").fetchone()[0]
if la_total:
    def la_row(pattern):
        return db.execute("select * from records where state='LA' and id like 'LA-26RS-%' and name like ?", (pattern,)).fetchone()
    ward = la_row("18th Ward")
    check("Louisiana: 18th Ward has Act 961 $25,000 plus Act 4 $95,000", ward["appropriated"] == 120000 and ward["requested"] == 150000, str(ward["appropriated"]))
    raices = la_row("RAICES NUEVAS")
    check("Louisiana: Raices Nuevas is vetoed, per veto no. 11 of HB 312", raices["status"] == "Vetoed by Governor" and raices["appropriated"] == 0)
    project = la_row("Project 70805%")
    check("Louisiana: Project 70805 is vetoed, per veto no. 9 of HB 2", project["status"] == "Vetoed by Governor")
    team = la_row("Team Gleason%")
    check("Louisiana: Team Gleason has Act 961 $1,000,000", team["appropriated"] == 1000000)
    meta_reports = json.loads((WEB / "meta.json").read_text(encoding="utf-8"))["reports"]
    la_report = next(r for r in meta_reports if r["state"] == "LA" and r["fiscal_year"] == "2026 Regular Session")
    for bill, info in la_report["acts"].items():
        check(f"Louisiana {bill}: every veto in the letter was read", info["vetoes_in_letter"] == info["veto_ranges_read"], f"{info['veto_ranges_read']} of {info['vetoes_in_letter']}")
        check(f"Louisiana {bill}: every veto lands on a parsed line or is explained", len(info["vetoes_not_placed"]) <= (1 if bill == "HB1" else 0), str(info["vetoes_not_placed"]))
    check("Louisiana: every listed request has a record, except excluded test entries", la_total + la_report["excluded"] == la_report["listed"], f"{la_total} + {la_report['excluded']} of {la_report['listed']}")
    la = {r["id"][8:]: r for r in db.execute("select * from records where id like 'LA-26RS-%'")}
    check("Louisiana: Audubon's $42,800,000 request holds both lines", la["3299"]["appropriated"] == 42800000 and la["3299"]["requested"] == 42800000)
    check("Louisiana: Audubon's Riverfront request is counted inside the larger one", la["3383"]["counted_in_id"] == "LA-26RS-3299" and not la["3383"]["appropriated"])
    check("Louisiana: Odyssey House's $7,000,000 is on its gambling treatment request", la["3319"]["appropriated"] == 7000000)
    check("Louisiana: a vetoed line doesn't mark an organization's other requests as vetoed", la["3303"]["status"] == "Vetoed by Governor" and la["3305"]["status"] != "Vetoed by Governor")
    waiting = db.execute("select count(*) from records where state='LA' and status like 'Requested%' and (appropriated is not null or vetoed_amount is not null)").fetchone()[0]
    check("Louisiana: requests waiting for a budget carry no budget money", waiting == 0)
    # Read by hand in the acts, from names the acts spell differently and from the table on p. 198 of Act 3.
    hand = {"3253": (4220853, None), "3254": (1000000, None), "3426": (250000, None), "3449": (150000, None), "3316": (6871958, None), "3442": (0, 500000), "3335": (0, 18050), "3468": (0, 6550000)}
    got = {r["form_number"]: (r["appropriated"], r["vetoed_amount"]) for r in db.execute("select form_number, appropriated, vetoed_amount from records where state='LA' and fiscal_year='2026 Regular Session'")}
    check("Louisiana: matches settled by hand have the acts' amounts", all(got.get(k) == v for k, v in hand.items()), str({k: got.get(k) for k in hand if got.get(k) != hand[k]}))
    overstated = db.execute("select sum(appropriated) from records where state='LA' and status like 'Possible%'").fetchone()[0]
    check("Louisiana: possible matches never count as money", not overstated)
    # Only approved fields may appear, so a new personal field can't slip through.
    allowed = {"entity_type", "request_type", "good_standing", "audit_issues", "summary", "purpose", "goals", "time_estimate",
               "budget_salaries", "budget_professional", "budget_contracts", "budget_acquisitions", "budget_repairs",
               "budget_operating", "budget_other", "budget_lines"}
    la_details = json.loads((WEB / "forms_LA-26RS.json").read_text(encoding="utf-8"))
    unexpected = {key for detail in la_details.values() for key in detail} - allowed
    check("Louisiana: published forms use only approved fields", not unexpected, str(unexpected))
    raw_requests = json.loads((ROOT / "data" / "derived" / "la_requests_26RS.json").read_text(encoding="utf-8"))
    saved_fields = {key for request in raw_requests.values() for key in request}
    check("Louisiana: saved requests use only approved fields", not (saved_fields - allowed - {"name", "listed_name", "amount"}), str(saved_fields - allowed))
    check("Louisiana: no request pages were saved", not (ROOT / "data" / "raw" / "louisiana_requests").exists())

if db.execute("select count(*) from records where state='MD'").fetchone()[0]:
    # Figures from the 2026 Joint Chairmen's Report, read by hand from the published PDF.
    def md_total(column_session):
        return db.execute("select sum(appropriated) from records where state='MD' and fiscal_year=?", (column_session,)).fetchone()[0]
    def md_row(name):
        return db.execute("select * from records where state='MD' and fiscal_year='2026 Regular Session' and name=?", (name,)).fetchone()
    check("Maryland: Allegany College of Maryland has $61,000, as in the report", md_row("Allegany College of Maryland")["appropriated"] == 61000)
    check("Maryland: Allegany County Support Home has $300,000, as in the report", md_row("Allegany County Support Home")["appropriated"] == 300000)
    check("Maryland: Barton Hose Company has no funding, as in the report", md_row("Barton Hose Company")["status"] == "No funding listed")
    check("Maryland: 2026 total funding matches the source table", md_total("2026 Regular Session") == 77933915, str(md_total("2026 Regular Session")))
    check("Maryland: unfunded requests never count as money", not db.execute("select sum(appropriated) from records where state='MD' and status<>'Funded'").fetchone()[0])
if db.execute("select count(*) from records where state='UT'").fetchone()[0]:
    check("Utah: no outcome is claimed, because the list doesn't show one", db.execute("select count(*) from records where state='UT' and (status<>'Requested (budget not yet checked)' or appropriated is not null)").fetchone()[0] == 0)
    rfa = db.execute("select * from records where state='UT' and name='Strangulation Forensic Exam Reimbursement Program' and fiscal_year='2026 General Session'").fetchone()
    check("Utah: H.A.R. 104 of 2026 adds its three listed amounts to $720,000", rfa is not None and rfa["requested"] == 720000 and rfa["form_number"] == "H.A.R. 104")



def loaded(state):
    return db.execute("select count(*) from records where state=?", (state,)).fetchone()[0]


def year_figures(state, year, condition="1=1"):
    """Count, budgeted and vetoed dollars for one year."""
    return tuple(db.execute(f"select count(*), coalesce(sum(appropriated),0), coalesce(sum(vetoed_amount),0) from records where state=? and fiscal_year=? and {condition}", (state, year)).fetchone())


def amount_of(state, year, pattern):
    row = db.execute("select appropriated, vetoed_amount, status from records where state=? and fiscal_year=? and name like ?", (state, year, pattern)).fetchone()
    return tuple(row) if row else None


if loaded("MS"):
    # Vetoes were added up by hand from the Governor's messages. Each list plus its vetoes equals the law's own total.
    for year, count, listed, vetoes, vetoed in (("2026", 361, 253000000, 7, 4150000), ("2024", 341, 249375000, 0, 0), ("2023", 402, 371896000, 6, 3900000), ("2022", 297, 214790300, 9, 19250000)):
        n, budgeted, struck = year_figures("MS", f"{year} Regular Session")
        check(f"Mississippi {year}: kept plus vetoed equals the law's total", (n, budgeted + struck) == (count, listed), f"{n} projects, ${budgeted + struck:,}")
        check(f"Mississippi {year}: vetoes match the Governor's message", (year_figures("MS", f"{year} Regular Session", "status='Vetoed by Governor'")[0], struck) == (vetoes, vetoed), f"${struck:,}")
    check("Mississippi: Tupelo's Blue Suede project is vetoed, per the 2026 message", (amount_of("MS", "2026 Regular Session", "%Blue Suede%") or (0, 0, ""))[1:] == (2000000, "Vetoed by Governor"))
if loaded("TX"):
    for year, figures in {"2026-27 biennium": (106, 925555000), "2024-25 biennium": (38, 277324554), "2022-23 biennium": (22, 123661000)}.items():
        check(f"Texas {year}: items match the figures checked against the act", year_figures("TX", year)[:2] == figures, str(year_figures("TX", year)[:2]))
    check("Texas: Olmito Nature Park Nature Center has $3,000,000, as in Rider 48", (amount_of("TX", "2026-27 biennium", "Olmito Nature Park%") or (0,))[0] == 3000000)
if loaded("GA"):
    for year, figures in {"FY2027": (27, 3495980), "FY2026": (21, 14756844), "FY2025": (23, 28162081), "FY2024": (29, 6038045), "FY2023": (40, 33719177), "FY2022": (24, 12611885)}.items():
        kept = db.execute("select coalesce(sum(appropriated),0) from records where state='GA' and fiscal_year=? and status='Appropriated'", (year,)).fetchone()[0]
        check(f"Georgia {year}: items match the committee report", (year_figures("GA", year)[0], kept) == figures, f"{year_figures('GA', year)[0]} items, ${kept:,}")
    unlinked = db.execute("select count(*) from records where status='In budget, Governor said to disregard' and (veto_url is null or appropriated is null or appropriated <= 0)").fetchone()[0]
    check("Georgia: every item marked disregard has an amount and links to the Governor's statement", unlinked == 0)
if loaded("AL"):
    AL_TOTALS = {("FY2027", "ETF"): 74301060, ("FY2027", "SGF"): 32799070, ("FY2026", "ETF"): 65538528, ("FY2026", "SGF"): 31470368, ("FY2025", "ETF"): 58164224, ("FY2025", "SGF"): 42884070,
                 ("FY2024", "ETF"): 53362691, ("FY2024", "SGF"): 25997070, ("FY2023", "ETF"): 45124334, ("FY2023", "SGF"): 16704070, ("FY2022", "ETF"): 39610176, ("FY2022", "SGF"): 13864070,
                 ("FY2021", "ETF"): 33580716, ("FY2021", "SGF"): 9995320}
    wrong = {key: got for key, want in AL_TOTALS.items() if (got := db.execute("select sum(appropriated) from records where id like ?", (f"AL-{key[0]}-{key[1]}-%",)).fetchone()[0]) != want}
    check("Alabama: all 14 sheets match the figures checked against the sheets", not wrong, str(wrong))
    # The cited page must print both the amount and the start of the name.
    documents, misses = {}, []
    for row in random.sample(db.execute("select * from records where state='AL' and appropriated > 0").fetchall(), 60):
        url, page = row["source_url"].split("#page=")
        document = documents.setdefault(url, pymupdf.open(cache_path(url, "alabama")))
        text = document[int(page) - 1].get_text()
        name = re.search(r"line \d+: “([^”\s]+)", row["evidence"])[1]
        if f"{row['appropriated']:,}" not in text or name not in text:
            misses.append(row["id"])
    check("60 random Alabama records show their name and amount on the cited page", not misses, str(misses))
no_money = db.execute("select count(*) from records where status='Proposed, not in final budget' and appropriated > 0").fetchone()[0]
check("items dropped before the final budget carry no money", no_money == 0)

# 5d. A repeat filing points at a real record with the same amount, and never adds money of its own.
linked = db.execute("""select r.id, r.requested, r.appropriated, r.vetoed_amount, r.state, r.fiscal_year, m.id main, m.requested main_requested,
    m.state main_state, m.fiscal_year main_year, m.counted_in_id further from records r left join records m on m.id = r.counted_in_id where r.counted_in_id is not null""").fetchall()
check("every repeat filing points to a record in the same state and year", linked and all(r["main"] and (r["state"], r["fiscal_year"]) == (r["main_state"], r["main_year"]) for r in linked), f"{len(linked)} linked")
check("no repeat points to another repeat", not [r["id"] for r in linked if r["further"]])
check("a repeat's amount is within the record that carries it", all(r["requested"] <= r["main_requested"] for r in linked))
check("repeats carry no budget or veto money of their own", not [r["id"] for r in linked if r["appropriated"] or r["vetoed_amount"]])

# 5c. Bill sponsors are kept apart from request sponsors, and match what the bills print.
mixed = db.execute("select count(*) from records where state in ('DE','LA','MS','TX','GA','AL') and sponsor is not null").fetchone()[0]
check("states whose sources name no request sponsor don't show one", mixed == 0, f"{mixed} records")
unsourced = db.execute("select count(*) from records where bill_sponsor is not null and (bill_url is null or bill_url not like 'https://%')").fetchone()[0]
check("every bill sponsor links to an official page", unsourced == 0)
without = db.execute("select state, count(*) n from records where state in ('DE','MS','TX','GA','AL') and bill_sponsor is null and evidence not like '%funded by its own bill%' group by 1").fetchall()
check("every act or budget item names its bill's sponsor", not without, str([dict(r) for r in without]))
unread = []
for row in db.execute("select distinct state, bill_url, bill_sponsor from records where state in ('DE','MS') and bill_url is not null"):
    path = cache_path(row["bill_url"], {"DE": "delaware", "MS": "mississippi"}[row["state"]])
    page = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", path.read_bytes().decode("utf-8", "replace")))
    header = re.search(r"(?:Primary Sponsor:|By: ?(?:Representative|Senator)).{0,140}", page)
    names = re.findall(r"[A-Z][a-z]\w+", re.sub(r"\((?:primary|additional)\)|Reps?\.|Sens?\.", "", row["bill_sponsor"]))
    if not header or not all(name in header[0] for name in names):
        unread.append(row["bill_url"])
check("Delaware and Mississippi bill sponsors appear in the bills themselves", not unread, str(unread))

# 6. Personal contact details must not be in the published files.
web = "".join(pathlib.Path(p).read_text(encoding="utf-8") for p in glob.glob(str(WEB / "*.json")))
# A real address has a letter or digit on each side of the @. File names like Day_@_Center.pdf don't.
emails = re.findall(r"[\w.+-]*[A-Za-z0-9]@[A-Za-z0-9][\w-]*\.[a-zA-Z]{2,}", web)
# Digits just before it mean a longer number, such as a property parcel: 10-29-15-33300-000-0010.
phones = re.findall(r"(?<!\d)\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)", web)
check("no email addresses in published data", not emails, str(emails[:3]))
check("no phone numbers in published data", not phones, str(phones[:3]))
form_files = glob.glob(str(WEB / "forms_*.json"))
for path in form_files:
    forms = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    leaked = {key for form in forms.values() for key in form if re.search(r"first_name|last_name|email|phone|lobbyist_name|firm", key)}
    check(f"{pathlib.Path(path).name} has no contact fields", not leaked, str(leaked))

# 7. The organization lookup must point at real records and account for every form read.
lookup = json.loads((WEB / "orgs_FL.json").read_text(encoding="utf-8"))
known = {row["id"] for row in db.execute("select id from records where state = 'FL'")}
filed = [f"FL-{lookup['years'][r[0]]}-{r[1]}" for org in lookup["orgs"] for r in org[5]]
missing = [i for i in filed if i not in known]
check("every request in the organization lookup is a published record", not missing, str(missing[:3]))
check("every form read is listed once in the organization lookup", len(filed) == len(set(filed)) and len(filed) + lookup["unnamed"] == sum(lookup["read"]), f"{len(filed)} + {lookup['unnamed']} of {sum(lookup['read'])}")

print("\nCounts by state and status")
for row in db.execute("select state, status, count(*) n, sum(requested) r, sum(appropriated) a from records group by 1,2 order by 1,3 desc"):
    print(" ", dict(row))
print("\nFAILED: " + ", ".join(failures) if failures else "\nAll checks passed")
sys.exit(1 if failures else 0)
