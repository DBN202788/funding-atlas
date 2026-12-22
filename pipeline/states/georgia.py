"""Georgia adapter: outside organizations and local projects named in the state budget.

The House Budget and Research Office publishes, for each General Appropriations Act, either a track
sheet (FY2023, FY2025, FY2027) or a conference committee report (FY2022, FY2024, FY2026). Both list
each change item with what the Governor, House and Senate proposed and what the conference settled on.

These are CHANGES to an agency's budget, not a grantee's whole funding, and nothing here is a request
an organization filed. Georgia publishes no list of those.

CHOSEN lists the items to publish, picked by reading every item that names an outside organization,
local government or local project. Every program total in a document must match what its items add up to,
or that year is held back. The items read are kept in data/derived/ga_items.json, so the PDFs aren't
stored in the repository. Delete a year there to read its document again.

Georgia governors rarely veto these items. They tell agencies to "disregard" the wording instead, and
for FY2027 to withhold the money. STATEMENT_NOTES lists every published item named in a signing statement.
"""
import json
import re
import site
import sys
from pathlib import Path

from common import APPROPRIATED, DISREGARDED, DROPPED, record, shorten, squeeze, watch_for_new_budget
from fetch import fetch

DERIVED = Path(__file__).resolve().parents[2] / "data" / "derived" / "ga_items.json"
BASE = "https://www.legis.ga.gov/api/document/docs/default-source/house-budget-and-research-office-document-library/"
OLD = BASE + "previous-fiscal-years/"
COLUMNS = ("Governor", "House", "Senate", "Conference")
SOURCES = {
    "FY2027": ("HB 974", "track", BASE + "2027-fiscal-year/fy_2027_track_sheet_conf_cmte_(hb_974).pdf", (474, 621, 768, 914)),
    "FY2026": ("HB 68", "report", BASE + "2026-fiscal-year/fy_2026_house_and_senate_agreements_(hb_68).pdf", (376, 448, 520, 592)),
    "FY2025": ("HB 916", "track", OLD + "2025-fiscal-year/fy_2025_track_conf_cmte_version_(hb_916).pdf", (474, 621, 768, 914)),
    "FY2024": ("HB 19", "report", OLD + "2024_fiscal_year/fy_2024_conference_committee_agreements_(hb_19.pdf", (376, 448, 520, 592)),
    "FY2023": ("HB 911", "track", OLD + "2023_fiscal_year/fy_2023_tracking_sheet_conf_cmte_hb_911.pdf", (513, 643, 773, 903)),
    "FY2022": ("HB 81", "report", OLD + "2022_fiscalyear/fy_2022_conference_committee_agreements_(hb_81).pdf", (376, 448, 520, 592)),
}
STATEMENTS = {
    "FY2027": BASE + "2027-fiscal-year/fy_2027_budget_governor_signing_statement_(hb_974).pdf",
    "FY2026": BASE + "2026-fiscal-year/fy_2026_budget_governor_signing_statement_(hb_68).pdf",
    "FY2024": OLD + "2024_fiscal_year/fy_2024_governor_line_item_veto_and_disregard_statements_(hb_19).pdf",
    "FY2023": OLD + "2023_fiscal_year/fy_2023_governor_vetoes_and_language_disregard.pdf",
}
WITHHELD = "The Governor told the agency to disregard this item and withhold the money, saying new laws would cost more than expected (signing statement, line {})."
# Items named in a signing statement. FY2027 and FY2023 statements cite the bill's line numbers; the others cite item numbers.
# The FY2022 and FY2025 statements were read too, and name none of the items published here.
STATEMENT_NOTES = {
    "FY2027": {number: WITHHELD.format(line) for number, line in {
        "16.8.2": 1026, "17.14.1": 1285, "17.16.3": 1296, "23.10.6": 1785, "24.1.8": 1818, "28.2.6": 2430, "28.9.4": 2530,
        "30.7.3": 2868, "30.7.4": 2869, "30.7.5": 2870, "30.7.6": 2871, "30.7.7": 2872, "38.1.6": 3239, "38.4.8": 3286, "38.5.7": 3301,
        "39.10.10": 3562, "41.9.3": 3766, "41.15.6": 3832, "41.15.8": 3834, "46.5.10": 4403, "46.5.11": 4404}.items()},
    "FY2026": {"142.9": "The Governor told the department to disregard this item and withhold the money (signing statement, line 142.9)."},
    "FY2024": {
        "64.7": "The Governor told the agency to disregard this line, and to use its crisis capacity study and pay for services based on expected use (signing statement, line 64.7).",
        "83.6": "The Governor told the agency to disregard this line, saying money for community services should go through competitive grants (signing statement, line 83.6).",
        "91.14": "The Governor told the agency to disregard this line, noting the council already gets $100,000 a year and doesn't provide direct patient care (signing statement, line 91.14).",
        "99.7": "The Governor told the agency to disregard this line, saying the amount was too small to cover the added fellowships (signing statement, line 99.7).",
        "144.10": "The Governor told the agency to disregard this line until it addresses concerns from an audit of the Young Farmers program (signing statement, line 144.10).",
        "185.5": "The Governor told the agency to disregard this line, saying it gave money to one organization without competition. The statement gives the amount as $250,000 (signing statement, line 185.5).",
        "212.6": "The Governor told the agency to disregard this line and first set measures of how the service helps people find work (signing statement, line 212.6).",
        "227.1": "The Governor told the agency to disregard this line, saying it would replace federal money already paying for these positions (signing statement, line 227.1).",
        "256.2": "The Governor told the agency to disregard this line, saying state money shouldn't replace federal money (signing statement, line 256.2).",
        "295.10": "The Governor told the agency to disregard this line and serve more communities with existing staff (signing statement, line 295.10).",
        "301.4": "The Governor told the agency to disregard this line, saying donations had already paid for the center's move (signing statement, line 301.4).",
    },
    "FY2023": {"41.15.8": "The Governor told the board to disregard this line (signing statement, line 3829)."},
}
# Item number: who the money is for, as worded in the document.
CHOSEN = {
    "FY2027": {
        "15.3.11": "Citizen Advocacy", "15.4.6": "Cobb County Jail", "16.6.2": "Southern Georgia Area Agency on Aging",
        "16.8.2": "Metropolitan North Georgia Water Planning District", "17.12.5": "Augusta University", "17.14.1": "Phoebe Health-Morehouse Consortium",
        "17.16.1": "Philadelphia College of Osteopathic Medicine (PCOM)", "17.16.3": "Andrew College", "23.10.6": "Georgia Humanities", "24.1.8": "Georgia youth camps",
        "28.2.6": "Court Appointed Special Advocates (CASA)", "28.9.4": "Georgia Memory Net", "30.6.5": "Rockdale County", "30.7.3": "Domestic violence shelters",
        "30.7.4": "Sexual assault centers", "30.7.5": "Child advocacy centers", "30.7.6": "Child advocacy centers", "30.7.7": "Child advocacy centers",
        "38.1.6": "Sickle Cell Foundation of Georgia", "38.4.8": "Trauma Recovery Center", "38.5.7": "Georgia Poison Center",
        "39.10.10": "Georgia Association of Chiefs of Police and Georgia Sheriffs' Association", "41.9.3": "Georgia Research Alliance", "41.15.6": "Georgia Cancer Center at Augusta University",
        "41.15.8": "State Botanical Garden", "46.5.10": "Southern Crescent Technical College", "46.5.11": "Central Georgia Technical College",
    },
    "FY2026": {
        "62.3": "Hope House", "64.9": "Citizen Advocacy", "66.10": "North Fulton behavioral health crisis center", "94.10": "Georgia Rural Health Association",
        "141.3": "Martin Luther King Jr. Center for Nonviolent Social Change", "141.4": "Georgia World Congress Center Authority", "142.7": "Bibb County Young Farmer program",
        "142.9": "Georgia FFA Foundation", "144.4": "Plasma Games", "168.4": "Great Promise Partnership", "228.2": "Receiving Hope Center", "228.7": "Chatham County",
        "246.4": "SAM Shortline Railroad", "262.4": "Reach Out and Read Georgia", "277.3": "Georgia Association of Chiefs of Police and Georgia Sheriffs' Association",
        "278.8": "North Central Georgia Law Enforcement Academy", "300.5": "Skidaway Institute", "364.1": "Cumberland Community Improvement District",
        "380.93": "Shurling Library", "380.94": "South Cobb Regional Library", "380.97": "East Side Branch library, Athens",
    },
    "FY2025": {
        "15.4.4": "Dodge County jail", "15.4.5": "Jail-based restoration, including Cobb County", "15.5.7": "Fulton County crisis center", "15.5.8": "Community Service Board of Middle Georgia",
        "15.5.9": "Serenity Behavioral Health Systems", "15.9.5": "Gateway", "16.12.2": "Metropolitan North Georgia Water Planning District", "17.4.6": "Federally qualified health centers",
        "17.13.1": "Mercer School of Medicine", "17.13.2": "Mercer School of Medicine", "24.1.10": "Barrow and Peach County Young Farmer programs", "24.3.7": "Adaptive sports program",
        "24.5.1": "Communities in Schools", "27.11.9": "Literacy Lab", "28.2.3": "Child advocacy centers", "28.8.5": "Georgia Memory Net",
        "28.24.1": "Gwinnett Commercial Sexual Exploitation Recovery Center", "30.8.6": "Sexual assault centers", "30.8.7": "Sexual assault centers", "34.1.5": "Tybee Island",
        "38.5.6": "Georgia Poison Center", "39.9.9": "Georgia Association of Chiefs of Police and Georgia Sheriffs' Association", "47.15.4": "Chatham area transit",
    },
    "FY2024": {
        "51.6": "Georgia Grown Farm to Food Bank program", "64.7": "Fulton County crisis center", "64.12": "Highland Rivers", "64.14": "Georgia Mental Health Consumer Network",
        "64.18": "View Point Health", "83.6": "Helping Hands Ending Hunger", "83.7": "McIntosh County", "91.5": "Federally qualified health centers", "91.7": "Mercy Care",
        "91.9": "Colquitt Regional Medical Center", "91.10": "St. Francis Hospital", "91.11": "Archbold Medical Center", "91.14": "Georgia Council of Lupus Education and Awareness",
        "99.7": "Medical College of Georgia", "99.9": "Morehouse School of Medicine", "101.4": "Morehouse School of Medicine", "103.2": "Philadelphia College of Osteopathic Medicine (PCOM)",
        "144.10": "Barrow and Hall County Young Farmer programs", "146.7": "Plasma Games", "148.1": "Communities in Schools", "185.5": "Literacy Lab", "212.6": "Georgia Radio Reading Service",
        "227.1": "Sexual assault centers", "252.2": "Sickle Cell Foundation of Georgia", "256.2": "Georgia Poison Center", "295.9": "Middle Georgia State University aviation program",
        "295.10": "Archway Partnership", "301.4": "Anne Frank Holocaust Education Center", "363.5": "Henry County",
    },
    "FY2023": {
        "13.3.7": "Georgia Grown Farm to Food Bank program", "15.1.6": "Hope House", "15.5.6": "Augusta crisis center", "15.5.7": "Bradley Center of St. Francis Hospital",
        "15.5.23": "Grady Memorial Hospital", "15.7.4": "Extra Special People", "15.7.6": "Matthew Reardon Center for Autism", "16.12.1": "Resource Conservation and Development Councils",
        "16.12.2": "Georgia Rural Water Association", "17.4.6": "Coastal Community Health Services and South Central Primary Care", "17.12.4": "Archbold Medical Center", "17.12.5": "Augusta University",
        "17.12.7": "Southern Regional Medical Center", "17.12.8": "Southeast Georgia Health System", "17.12.9": "Emory University", "17.12.10": "Memorial Health Meadows Hospital",
        "17.12.11": "Coffee Regional Hospital", "17.13.1": "Mercer School of Medicine", "17.14.1": "Morehouse School of Medicine", "17.14.3": "Morehouse School of Medicine",
        "17.16.1": "PCOM South Georgia", "23.9.5": "National Infantry Museum", "23.9.6": "Georgia World Congress Center Authority", "23.9.7": "Georgia World Congress Center Authority",
        "23.9.8": "Martin Luther King Jr. Center for Nonviolent Social Change", "24.1.11": "Floyd, Banks, Barrow and Pelham Young Farmer programs", "24.1.12": "Georgia FFA Association",
        "24.1.13": "Calhoun County", "24.3.7": "American Association of Adapted Sports Programs", "24.10.7": "Meriwether County", "28.4.9": "Court Appointed Special Advocates (CASA)",
        "28.23.11": "Georgia Radio Reading Service", "28.23.12": "Friends of Disabled Adults and Children (FODAC)", "30.8.1": "Sexual assault centers",
        "34.7.8": "Southwest Georgia Railroad Excursion Authority", "34.7.9": "Georgia State Games Commission", "38.1.6": "Sickle Cell Foundation of Georgia", "38.4.6": "McIntosh County",
        "38.4.8": "McIntosh County", "41.15.8": "Georgia Aviation Hall of Fame",
    },
    "FY2022": {
        "48.4": "Southwest Georgia Project", "57.11": "Rockdale Cares", "59.7": "Bradley Center at St. Francis-Emory", "77.1": "Southern Georgia Regional Commission Area Agency on Aging",
        "78.2": "Food banks", "87.2": "Federally qualified health centers in Jeff Davis and Marion counties", "87.6": "South Central Primary Care Center", "95.4": "Southeast Georgia Health System",
        "96.2": "Mercer School of Medicine", "134.1": "Georgia Historical Society", "134.2": "Georgia World Congress Center Authority",
        "135.4": "Fulton, Pickens, Ware and Worth County Young Farmer programs", "140.6": "Georgia Cyber Center", "180.2": "Broken Shackle Ranch",
        "180.3": "Court Appointed Special Advocates (CASA)", "199.2": "Friends of Disabled Adults and Children (FODAC)", "212.4": "Sexual assault centers", "239.1": "Georgia CORE",
        "239.2": "Sickle Cell Foundation of Georgia", "278.2": "Clark Atlanta University", "280.4": "Middle Georgia State University", "338.1": "Athens-Clarke County Transit and others",
        "338.2": "Metropolitan Atlanta Rapid Transit Authority (MARTA)", "347.2": "Augusta veterans cemetery",
    },
}
# FY2023 prints some program names on a separate line, so these are written in.
PROGRAM_NAMES = {"17.12": "Graduate Medical Education", "17.13": "Mercer School of Medicine Grant", "17.14": "Morehouse School of Medicine Grant",
                 "17.16": "Undergraduate Medical Education", "28.23": "Vocational Rehabilitation"}
# Titles written by hand where the document's wording doesn't stand on its own.
TITLES = {
    "FY2027": {"16.8.2": "Metropolitan North Georgia Water Planning District study of Lake Lanier water quality", "24.1.8": "Yearly repairs at Georgia youth camps",
               "28.2.6": "Court appointed special advocates (CASA), to expand across the state", "30.7.5": "Child advocacy centers, partly moved from the Department of Human Services",
               "30.7.6": "Child advocacy centers, partly moved from another council program", "39.10.10": "Required training for police chiefs and sheriffs"},
    "FY2026": {"142.7": "A Young Farmer position in Bibb County"},
    "FY2025": {"24.3.7": "Adaptive sports program", "15.4.5": "Jail-based restoration programs (first proposed for Cobb County)", "17.13.2": "Mercer School of Medicine's Valdosta campus expansion",
               "24.5.1": "Communities in Schools program expansion, to match grants"},
    "FY2024": {"144.10": "Young Farmer positions in Barrow and Hall counties, plus an oversight position", "212.6": "Georgia Radio Reading Service", "148.1": "Communities in Schools affiliates", "256.2": "Georgia Poison Center", "363.5": "Passing track improvement in Henry County"},
    "FY2023": {"23.9.6": "Georgia World Congress Center Authority public safety costs for the FIFA World Cup", "17.12.7": "Southern Regional Medical Center residency planning", "17.12.8": "Southeast Georgia Health System residency planning"},
    "FY2022": {"95.4": "Planning for new graduate medical education programs (first proposed for Southeast Georgia Health System)", "78.2": "Food banks (first proposed for the Community Outreach in Action Food Bank)", "134.1": "Georgia Historical Society",
               "338.1": "Athens-Clarke County Transit and other transit projects", "338.2": "MARTA Bankhead Station"},
}
DEBT_PROGRAMS = {"50.2", "51.2"}  # State bonds: several items share one number, so they can't be added up.
MONEY = re.compile(r"^(\(?\$[\d,]+\)?|-)$")
STATE_FUNDS = re.compile(r"^(State General Funds|Tobacco Settlement|Lottery|Motor Fuel|Hospital Provider|Nursing Home|Ambulance|Trauma|Brain & Spinal|Safe Harbor|Transportation Trust|Hazardous Waste|Solid Waste)", re.I)


def amount(text):
    value = int(re.sub(r"\D", "", text) or 0)
    return -value if text.startswith("(") else value


def track_edges(words, default):
    """Track sheets print State and Total under each column. Some sections shift them, so read them off a full row."""
    rows = {}
    for word in words:
        if MONEY.match(word[4]) and word[2] > 380:
            rows.setdefault(round(word[3] / 2), []).append(word[2])
    full = [sorted(row) for row in rows.values() if len(row) == 8]
    return tuple(max(full, key=lambda row: sum(abs(a - b) < 4 for other in full for a, b in zip(row, other)))[::2]) if full else default


def lines_of(page, edges):
    """Groups a page's words into lines, with the money that sits in the chosen columns pulled out."""
    grouped = {}
    for word in sorted(page.get_text("words"), key=lambda w: w[3]):
        base = next((b for b in reversed(grouped) if abs(b - word[3]) <= 3), None)
        grouped.setdefault(word[3] if base is None else base, []).append(word)
    for base in sorted(grouped):
        words, money, text = sorted(grouped[base]), {}, []
        for word in words:
            column = next((name for name, edge in zip(COLUMNS, edges) if abs(edge - word[2]) <= 4), None)
            if MONEY.match(word[4]) and word[2] > edges[0] - 5:
                if column:
                    money[column] = amount(word[4])
                elif edges[-1] < 600:  # A dollar figure inside a sentence.
                    text.append(word[4])
            elif word[0] < edges[0] - 10 or edges[-1] < 600:
                text.append(word[4])
        yield words[0][0], squeeze(" ".join(text)), money


def read_items(body, layout, edges):
    """Returns (items, checks). An item is {number, program, agency, page, text, amounts}."""
    sys.path.append(site.getusersitepackages())
    import pymupdf
    items, checks, program, agency, item = [], [], "", "", None
    program_number, statewide = "", False
    with pymupdf.open(stream=body, filetype="pdf") as document:
        for page_number, page in enumerate(document, start=1):
            columns = track_edges(page.get_text("words"), edges) if layout == "track" else edges
            for left, text, money in lines_of(page, columns):
                section = re.match(r"Section \d+: (.+)", text)
                if section:
                    agency, item = section.group(1), None
                elif layout == "track":
                    start = re.match(r"(\d+\.\d+\.\d+)\.? ?(.*)", text)
                    heading = re.match(r"(\d+\.\d+)\.? ([A-Z].*?)(?: HB \d+.*)?$", text)
                    if text == "[S]":  # FY2023 prints the statewide mark on the line above the item.
                        item, statewide = None, True
                    elif start and left < 45:
                        item = {"number": start.group(1), "program": program, "agency": agency, "page": page_number, "text": ("[S]" if statewide else "") + start.group(2), "amounts": money}
                        items.append(item)
                        statewide = False
                    elif heading and left < 45:
                        program_number, program, item = heading.group(1), heading.group(2), None
                    elif text.startswith("Program Net"):
                        checks.append({"program": program_number, "page": page_number, "printed": money})
                        item = None
                    elif re.search(r"\bHB \d+$|^HB \d+|Agency Net|^Track Sheet|Budget$|^Gov's Rec|^State Total|^Funds Funds|^Key to", text):
                        if not re.match(r"HB \d+", text) or money:
                            item = None if left > 200 or money else item
                    elif item and not money and text:
                        item["text"] += " " + text
                else:
                    heading = re.match(r"\d+\.\d{3,4} ?-(.+?)(?: Appropriation \(HB.*)?$", text)
                    start = re.match(r"(\d+\.\d{1,2}) (\[[\d.]+\])? ?(.*)", text)
                    if heading:
                        program, item = heading.group(1), None
                    elif start and left < 40:
                        item = {"number": start.group(1), "program": program, "agency": agency, "page": page_number, "text": start.group(3), "amounts": {}, "funds": 0}
                        items.append(item)
                    elif item and money:
                        if text.startswith("Total Public Funds"):
                            checks.append({"program": item["number"], "page": page_number, "printed": money, "found": item.pop("all", {})})
                        else:
                            item["funds"] += 1
                            total = item.setdefault("all", {})
                            for column, value in money.items():
                                total[column] = total.get(column, 0) + value
                                if STATE_FUNDS.match(text):
                                    item["amounts"][column] = item["amounts"].get(column, 0) + value
                    elif item and not item["funds"] and text and not re.match(r"HB \d+ \(FY|Appropriation \(HB", text):
                        item["text"] += " " + text
    return items, checks


def clean(text):
    """Drops page footers and column headings that run into an item's wording."""
    text = re.sub(r" \d+/\d+/\d{4} Page \d+ of \d+(?: Drafted by Senate Budget and Evaluation Office)?", "", text)
    text = re.split(r" (?:House Budget and Research Office|Gov's State Funds|Draft)\b", text)[0]
    return squeeze(re.sub(r"\[[PS]\]|\bNet$", "", text))


def mismatches(items, checks, layout):
    """The printed program totals that the items read don't add up to."""
    sums = {}
    for item in items:
        total = sums.setdefault(item["number"].rsplit(".", 1)[0], {})
        for column, value in item["amounts"].items():
            total[column] = total.get(column, 0) + value
    bad = []
    for check in checks:
        found = sums.get(check["program"], {}) if layout == "track" else check["found"]
        if check["program"] not in DEBT_PROGRAMS and any(found.get(c, 0) != check["printed"].get(c, 0) for c in COLUMNS):
            bad.append(f"{check['program']} (p. {check['page']})")
    return bad


def read_year(year, refresh=False):
    bill, layout, url, edges = SOURCES[year]
    items, checks = read_items(fetch(url, "georgia", refresh), layout, edges)
    picked = {}
    for item in items:
        if item["number"] in CHOSEN[year] and item["number"] not in picked:
            picked[item["number"]] = {key: item[key] for key in ("program", "agency", "page", "amounts")} | {"text": clean(item["text"])}
    return {"items_read": len(items), "totals_checked": len(checks), "mismatched": mismatches(items, checks, layout), "items": picked}


def title(text, final):
    """The item's own wording without its "Increase funds for" opening. The conference's wording wins if it kept the item."""
    settled = re.search(r"\((?:S and |H and |S & )?CC: ?(?:Yes; )?(.{25,})\)$", text)
    text = settled.group(1) if settled and final > 0 else re.split(r" ?\((?:H|S|CC|S and CC|S & CC|H and S|H & S|G)[ :;]", text)[0]
    opening = (r"^(?:Upon selection, )?(?:Increase|Provide|Restore|Transfer)(?: additional| one- ?time| capitation)* (?:funds|funding)"
               r"(?: (?:and|to) (?:utilize existing funds|recognize|provide one- ?time matching funds)(?: \(?\$[\d,]+\)?(?: in base funds)?)?)?(?: for| to)? (?:one-time funding (?:for|to) )?(?:the )?")
    text = re.sub(opening, "", text)
    return shorten(text[:1].upper() + text[1:])


def money(value):
    return f"-${-value:,}" if value < 0 else f"${value:,}"


def build_records(year, items):
    bill, layout, url, _ = SOURCES[year]
    records = []
    for number, organization in CHOSEN[year].items():
        item = items[number]
        final = item["amounts"].get("Conference", 0)
        note = STATEMENT_NOTES.get(year, {}).get(number)
        status = DROPPED if final <= 0 else DISREGARDED if note else APPROPRIATED
        program = PROGRAM_NAMES.get(number.rsplit(".", 1)[0], item["program"]) if item["program"].startswith("HB ") else item["program"]
        offers = ", ".join(f"{column} {money(item['amounts'][column])}" for column in COLUMNS[:3] if item["amounts"].get(column))
        source = f"{url}#page={item['page']}"
        evidence = (f"{bill}, {'track sheet' if layout == 'track' else 'conference committee report'} p. {item['page']}, item {number}: “{shorten(item['text'], 900)}” "
                    f"State funds proposed: {offers or 'none before conference'}. Final: {money(final)}. This is a change to the agency's budget, not the recipient's whole funding.")
        records.append(record(
            id=f"GA-{year}-{number}", state="GA", program="Budget change items", fiscal_year=year, name=TITLES.get(year, {}).get(number) or title(item["text"], final), organization=organization,
            group=f"{item['agency']} / {program}", appropriated=final if final > 0 else None, status=status, form_number=number, match_method="Named in the budget document",
            evidence=f"{evidence} {note}" if note and final > 0 else evidence, source_url=source, budget_url=source, veto_url=STATEMENTS[year] if note and final > 0 else None,
            search_text=f"{item['text']} {organization} {program}"))
    return records


def collect(refresh=False):
    """New budgets are added by hand, because someone has to pick the items that name a recipient."""
    derived = json.loads(DERIVED.read_text(encoding="utf-8")) if DERIVED.exists() else {}
    records, reports = [], []
    for year, (_, _, url, _) in SOURCES.items():
        report = {"state": "GA", "fiscal_year": year, "source": url}
        reports.append(report)
        try:
            if set(derived.get(year, {}).get("items", {})) != set(CHOSEN[year]):
                derived[year] = read_year(year)
                missing = sorted(set(CHOSEN[year]) - set(derived[year]["items"]))
                if missing:
                    raise ValueError(f"items not found: {', '.join(missing)}")
                DERIVED.write_text(json.dumps(derived, indent=1, ensure_ascii=False), encoding="utf-8")
        except Exception as error:
            report.update(status="error", reason=str(error))
            continue
        found = derived[year]
        report.update(items_read=found["items_read"], totals_checked=found["totals_checked"])
        if found["mismatched"]:
            report.update(status="held_back", reason=f"Totals don't match for {', '.join(found['mismatched'])}")
            continue
        built = build_records(year, found["items"])
        records += built
        report.update(status="published", records=len(built), total=sum(r["appropriated"] or 0 for r in built if r["status"] == APPROPRIATED))
    if refresh and reports:
        # "AFY" bills change the current year's budget and aren't read here.
        watch_for_new_budget(reports[0], "Georgia", "https://opb.georgia.gov/budget-information/budget-documents/appropriations-bills", r"-\s*FY\s*(20\d\d)[\s-]*Appropriations Bill", int(next(iter(SOURCES))[2:]))
    return records, reports
