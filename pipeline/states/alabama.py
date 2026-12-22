"""Alabama adapter: organizations and local projects named in the state's two budgets.

The Legislative Services Agency's Fiscal Division publishes a comparison sheet for each budget:
the Education Trust Fund (ETF) and the State General Fund (SGF). Rows show last year's amount,
what the Governor and each chamber proposed, and what was enacted.

Most rows are state agencies, so NAMED lists the outside organizations and local projects to
publish, chosen by reading the sheets. Every row is checked with the sheet's own arithmetic
(enacted minus the compared column must equal the printed difference), and a row that fails is
left out. Rows that look like organizations but aren't in NAMED go to the review list.

Nothing here is a request an organization filed. Alabama publishes no list of those.
"""
import json
import re
import site
import sys
import urllib.request
from collections import Counter

from common import APPROPRIATED, DROPPED, record, shorten, squeeze
from fetch import ROOT, USER_AGENT, fetch
from tagging import categorize

BASE = "https://alaleg.gov/files/pdf/lsa/Fiscal/"
PROGRAM = {"ETF": "Education Trust Fund", "SGF": "State General Fund"}
# Right edge of each amount column. "checks" pairs a printed difference with the column it is measured against.
SHEETS = [
    ("FY2027", "ETF", "FY2027/ETF/ETF-FY27-ENACTED.pdf", "Act 2026-380", {"last year": 579, "Governor": 673, "House": 765, "enacted": 869}, {959: "last year"}),
    ("FY2027", "SGF", "FY2027/SGF/SGF-FY27-ENACTED.pdf", "Act 2026-383", {"last year": 494, "Governor": 602, "Senate": 708, "enacted": 824}, {945: "last year"}),
    ("FY2026", "ETF", "FY2026/ETF/ETF-FY2026-ENACTED.pdf", "Act 2025-270", {"last year": 572, "Governor": 667, "Senate": 763, "enacted": 858}, {953: "last year"}),
    ("FY2026", "SGF", "FY2026/SGF/SGF-FY2026-ENACTED.pdf", "Act 2025-251", {"last year": 395, "Governor": 489, "House": 577, "enacted": 664}, {751: "last year"}),
    ("FY2025", "ETF", "FY2025/ETF/ETF_FY_2025_ENACTED.pdf", "Act 2024-351", {"last year": 524, "Governor": 614, "House": 703, "Senate": 793, "enacted": 882}, {972: "last year"}),
    ("FY2025", "SGF", "FY2025/SGF/SGF_FY_2025_ENACTED.pdf", "Act 2024-355", {"last year": 411, "Governor": 497, "Senate": 579, "enacted": 665}, {751: "last year"}),
    ("FY2024", "ETF", "FY2024/ETF/ETF-FY24-ENACTED.pdf", "Act 2023-379", {"last year": 497, "Governor": 585, "Senate": 664, "House": 743, "enacted": 823}, {902: "House", 981: "Senate"}),
    ("FY2024", "SGF", "FY2024/SGF/SGF-FY24-ENACTED.pdf", "Act 2023-382", {"Governor": 452, "House": 546, "Senate": 639, "enacted": 733}, {826: "House", 919: "Senate"}),
    ("FY2023", "ETF", "FY2023/ETF/ETF-FY23-enacted.pdf", "Act 2022-393", {"last year": 695, "Governor": 819, "House": 943, "enacted": 1067}, {1191: "last year"}),
    ("FY2023", "SGF", "FY2023/SGF/SGF-FY23-enacted.pdf", "Act 2022-270", {"last year": 364, "Governor": 452, "Senate": 541, "House": 629, "enacted": 718}, {806: "last year"}),
    ("FY2022", "ETF", "FY2022/ETF/ETF-FY-2022-ENACTED.pdf", "Act 2021-342", {"last year": 623, "Senate": 723, "enacted": 832}, {947: "last year"}),
    ("FY2022", "SGF", "FY2022/SGF/SGF-FY-2022-ENACTED.pdf", "Act 2021-479", {"last year": 433, "House": 521, "Senate": 612, "enacted": 702}, {793: "last year"}),
    ("FY2021", "ETF", "FY2021/ETF/ETF-FY-2021-ENACTED.pdf", "Act 2020-169", {"last year": 676, "House": 773, "enacted": 873}, {973: "last year"}),
    ("FY2021", "SGF", "FY2021/SGF/SGF-FY-2021-ENACTED.pdf", "Act 2020-168", {"last year": 470, "Senate": 566, "enacted": 663}, {762: "last year"}),
]
TOLERANCE = 7
AMOUNT = re.compile(r"^\(?-?\$?\d{1,3}(?:,\d{3})*\)?$")

# Pattern at the start of the row's wording, and the name to show. None shows the sheet's own wording.
NAMED = [(re.compile(pattern, re.I), name) for pattern, name in [
    (r"A\.G\. Gaston Boys and Girls Club", "A.G. Gaston Boys and Girls Club"),
    (r"AIDS Alabama", "AIDS Alabama"),
    (r"AKEEP", "AKEEP Education and Teacher Recruitment Partnership"),
    (r"ARC of ", None),
    (r"Addiction Prevention Coalition", "Addiction Prevention Coalition"),
    (r"Alabama Baseball Coaches Association", "Alabama Baseball Coaches Association"),
    (r"Alabama Bass Trail", "Alabama Bass Trail"),
    (r"Alabama CASA Network", "Alabama CASA Network"),
    (r"Alabama Center for the Arts", "Alabama Center for the Arts"),
    (r"(?:For the )?Alabama Coalition Against Domestic Violence|COALITION AGAINST DOMESTIC VIOLENCE", "Alabama Coalition Against Domestic Violence"),
    (r"Alabama Football Coaches Association", "Alabama Football Coaches Association"),
    (r"Alabama Forestry Foundation", "Alabama Forestry Foundation, Black Belt Initiative"),
    (r"Alabama Kidney Foundation", "Alabama Kidney Foundation"),
    (r"Kidney Foundation for dialysis", "Alabama Kidney Foundation, dialysis patient transportation"),
    (r"Alabama Network of Children's Advocacy Centers", "Alabama Network of Children's Advocacy Centers"),
    (r"Alabama Network of Family Resource Centers", "Alabama Network of Family Resource Centers"),
    (r"Alabama Prison Arts and Education Project", "Alabama Prison Arts and Education Project"),
    (r"Alabama Rare\b", "Alabama Rare"),
    (r"Alabama Scenic River Trail", "Alabama Scenic River Trail"),
    (r"Alabama Shakespeare Festival", "Alabama Shakespeare Festival"),
    (r"Alabama Sheriff'?s'? Youth Ranch", "Alabama Sheriffs Youth Ranches"),
    (r"Alabama Sports Council", "Alabama Sports Council"),
    (r"Alabama Sports Festival", "Alabama Sports Festival"),
    (r"Alabama Sports Officials Foundation", "Alabama Sports Officials Foundation"),
    (r"Alabama Trails Foundation|Trails Foundation, Alabama", "Alabama Trails Foundation"),
    (r"Alabama Veterans Museum and Archives", "Alabama Veterans Museum and Archives"),
    (r"American Village\b", None),
    (r"Amyotrophic Lateral Sclerosis \(ALS\) Association", "ALS Association"),
    (r"Arlington House", "Arlington House"),
    (r"Association of Free Clinics", "Association of Free Clinics"),
    (r"Baldwin County Youth Dream Center", "Baldwin County Youth Dream Center"),
    (r"Ballard House", "Ballard House"),
    (r"Beacon House", "Beacon House"),
    (r"Bell Center", "Bell Center"),
    (r"Bessemer Area YMCA", "Bessemer Area YMCA"),
    (r"Better Basics", "Better Basics"),
    (r"Big Brothers/Big Sisters", "Big Brothers Big Sisters"),
    (r"Birmingham Civil Rights Museum", "Birmingham Civil Rights Museum"),
    (r"Birmingham Negro Baseball Museum", "Birmingham Negro Baseball Museum"),
    (r"Black Belt Treasures", "Black Belt Treasures"),
    (r"Black ?Belt Adventures", "Black Belt Adventures"),
    (r"Black Women's Mental Health", "Black Women's Mental Health"),
    (r"Boys and Girls Clubs of Alabama", "Boys and Girls Clubs of Alabama"),
    (r"Boys and Girls Clubs for TANF", "Boys and Girls Clubs, TANF-approved programs"),
    (r"Boys and Girls Club (?:in|of) ", None),
    (r"Buckmasters", "Buckmasters"),
    (r"Camp ASCCA", "Camp ASCCA"),
    (r"Cancer Wellness Foundation", "Cancer Wellness Foundation"),
    (r"Capri Theat", "Capri Theatre"),
    (r"Carnegie Library in Eufaula", "Carnegie Library in Eufaula"),
    (r"Central Alabama Crime Stoppers", "Central Alabama Crime Stoppers"),
    (r"Child Advocacy Centers", "Child Advocacy Centers"),
    (r"Children's Hospital", None),
    (r"(?:City|Town) of ", None),
    (r"Coach Safely", "Coach Safely Initiative"),
    (r"Coalition of Alabama Waterway Associations", "Coalition of Alabama Waterway Associations"),
    (r"Community Action Association of Alabama", "Community Action Association of Alabama"),
    (r"Community Foundation of Northeast Alabama", "Community Foundation of Northeast Alabama"),
    (r"Decatur Youth Symphony", "Decatur Youth Symphony"),
    (r"Decatur-Morgan County Entrepreneurial Center", "Decatur-Morgan County Entrepreneurial Center"),
    (r"Disability Resource Network", "Disability Resource Network"),
    (r"Dolly Parton Imagination Library", "Dolly Parton Imagination Library"),
    (r"Dothan Area Botanical Gardens", "Dothan Area Botanical Gardens"),
    (r"EarlyWorks", "EarlyWorks Children's Museum"),
    (r"East Alabama Chamber of Commerce", "East Alabama Chamber of Commerce"),
    (r"East Alabama Food Bank|Food Bank of East Alabama", "Food Bank of East Alabama"),
    (r"Epilepsy Foundation", "Epilepsy Foundation"),
    (r"Eufaula Heritage Association", "Eufaula Heritage Association"),
    (r"Exceptional Foundation", "Exceptional Foundation"),
    (r"Faunsdale Foundation", "Faunsdale Foundation"),
    (r"Forge Breast Cancer Survivor Center", "Forge Breast Cancer Survivor Center"),
    (r"Franklin Primary Health Center", "Franklin Primary Health Center"),
    (r"Freshwater Land Trust", "Freshwater Land Trust"),
    (r"Friends of ", None),
    (r"Geneva River Festival", "Geneva River Festival"),
    (r"Good Samaritan", "Good Samaritan, Cullman"),
    (r"Greenhill Senior Center", "Greenhill Senior Center"),
    (r"Healthy Eating, Active Living", "HEAL, Inc. (Healthy Eating, Active Living)"),
    (r"Heart Gallery Alabama", "Heart Gallery Alabama"),
    (r"Helping Families Initiative", "Helping Families Initiative"),
    (r"Historic First Baptist Church of Selma", "Historic First Baptist Church of Selma"),
    (r"Historic Holman House", "Historic Holman House, Ozark"),
    (r"Historic Kennedy Cox House", "Historic Kennedy Cox House, Mobile"),
    (r"Historic Uchee Methodist Church", "Historic Uchee Methodist Church"),
    (r"Home Instruction for Parents of Pre-?school Youngsters", "HIPPY (Home Instruction for Parents of Preschool Youngsters)"),
    (r"Hope Outdoors", "Hope Outdoors"),
    (r"Hudson ?Alpha Institute for Biotechnology", "HudsonAlpha Institute for Biotechnology"),
    (r"Hudson ?Alpha Institute - Science", "HudsonAlpha Institute, science teacher training"),
    (r"Huntsville Area Crime Stoppers", "Huntsville Area Crime Stoppers"),
    (r"Innovation Depot", "Innovation Depot"),
    (r"Inzer House", "Inzer House"),
    (r"Jazz Hall of Fame", "Jazz Hall of Fame"),
    (r"Jobs for Alabama's Graduates", "Jobs for Alabama's Graduates (JAG)"),
    (r"Jones Valley Teaching Farm", "Jones Valley Teaching Farm"),
    (r"Kid One Transport", "Kid One Transport"),
    (r"Kindervision", "Kindervision"),
    (r"Lakeshore Foundation", "Lakeshore Foundation, Support our Veterans Program"),
    (r"Liberty Learning Foundation", "Liberty Learning Foundation"),
    (r"Lions Sight", "Lions Sight eye screenings"),
    (r"Magic City Classic", "Magic City Classic"),
    (r"Magic Moments", "Magic Moments"),
    (r"Main Street Alabama", "Main Street Alabama program members"),
    (r"McWane (?:Science )?Center", "McWane Science Center"),
    (r"Mowa Band of Indians", "MOWA Band of Choctaw Indians"),
    (r"Museum of East Alabama", "Museum of East Alabama"),
    (r"New Schools for Alabama", "New Schools for Alabama"),
    (r"North Alabama Agriplex", "North Alabama Agriplex"),
    (r"North Alabama Food Bank", "North Alabama Food Bank"),
    (r"Phenix City Art Center", "Phenix City Art Center"),
    (r"Pioneer Museum", "Pioneer Museum, Troy"),
    (r"Railroad Park", "Railroad Park"),
    (r"Rainbow Omega", "Rainbow Omega"),
    (r"Reach and Teach", "Reach and Teach"),
    (r"Reading is Fundamental", "Reading Is Fundamental"),
    (r"Red Mountain Park", "Red Mountain Park"),
    (r"Red Mountain Theat", "Red Mountain Theatre"),
    (r"Redemption Earned", "Redemption Earned"),
    (r"Roebuck YMCA", "Roebuck YMCA project"),
    (r"Scottsboro Boys Museum", "Scottsboro Boys Museum"),
    (r"Singing River Trail", "Singing River Trail"),
    (r"Small Magic", "Small Magic"),
    (r"SOUTHERN PREPARATORY ACADEMY|LYMAN WARD", "Southern Preparatory Academy (formerly Lyman Ward)"),
    (r"Southern Research Institute", "Southern Research Institute"),
    (r"State of Alabama Humanities Foundation|Humanities Foundation", "Alabama Humanities Foundation"),
    (r"Still Serving Veterans", "Still Serving Veterans"),
    (r"TALLADEGA COLLEGE", "Talladega College"),
    (r"TSC Alliance", "TSC Alliance"),
    (r"TUSKEGEE UNIVERSITY", "Tuskegee University"),
    (r"Teach For America", "Teach For America"),
    (r"The Dannon Project", "The Dannon Project"),
    (r"The Good Sport", "The Good Sport"),
    (r"Tuskegee Cultural Center", "Tuskegee Cultural Center"),
    (r"U\.S\. Veterans Memorial Foundation", "U.S. Veterans Memorial Foundation"),
    (r"UCP ", None),
    (r"United Ability", "United Ability"),
    (r"Urban Impact|Urban League of Greater", "Urban Impact (formerly Urban League of Greater Birmingham)"),
    (r"VOICES for Alabama's Children", "VOICES for Alabama's Children"),
    (r"Veterans Recovery Resources", "Veterans Recovery Resources, Mobile"),
    (r"Victims of Crime and Leniency|ALABAMA - for VOCAL", "Victims of Crime and Leniency (VOCAL)"),
    (r"Virginia Caples", "Virginia Caples Learning Living Institute"),
    (r"Wiregrass Area Food Bank", "Wiregrass Area Food Bank"),
    (r"Wiregrass Rehabilitation Center", "Wiregrass Rehabilitation Center"),
    (r"Women's Foundation of Alabama", "Women's Foundation of Alabama"),
    (r"(?:For )?Woodlawn Foundation", "Woodlawn Foundation"),
    (r"Woolley Institute|Ear Institute, Alabama", "Woolley Institute for Spoken Language Education"),
    (r"Yellowhammer Outdoors", "Yellowhammer Outdoors"),
    (r"Athens Limestone Tourism", "Athens Limestone Tourism"),
    (r"Barber Motor Speedway", "Barber Motor Speedway race"),
    (r"Bay Minette Utilities", "Bay Minette Utilities"),
    (r"Birmingham Convention and Visitor", "Birmingham Convention and Visitors Bureau"),
    (r"Birmingham Rapid Transit|Birmingham-Jefferson Transit Authority", "Birmingham-Jefferson transit"),
    (r"C\.M\. Newton Classic", "C.M. Newton Classic"),
    (r"Calhoun County Substance Prevention", "Calhoun County Substance Prevention Services"),
    (r"Clotilda Shipwreck", "Clotilda Shipwreck Stabilization Project"),
    (r"(?:Crenshaw|Jefferson) County economic development", None),
    (r"Cullman Regional Airport", "Cullman Regional Airport"),
    (r"Cullman Tourism Board", "Cullman Tourism Board"),
    (r"Decatur Morgan Hospital", "Decatur Morgan Hospital"),
    (r"East Metro (?:Area )?Crime Center", "East Metro Area Crime Center"),
    (r"Ensley Park", "Ensley Park"),
    (r"Frisco City Park", "Frisco City Park"),
    (r"Gilm(?:er|ore) Turnham Building", "Gilmer Turnham Building, Auburn"),
    (r"Golf Fore Impact", "Golf Fore Impact"),
    (r"Honda Battle of the Bands", "Honda Battle of the Bands"),
    (r"Huntsville Hospital Health System", "Huntsville Hospital Health System, workforce development"),
    (r"Indy Grand Prix of Alabama", "Indy Grand Prix of Alabama"),
    (r"Memorial Park for renovations", "Memorial Park renovations"),
    (r"Mobile Airport Authority", "Mobile Airport Authority"),
    (r"Mobile Infirmary", "Mobile Infirmary"),
    (r"Mobile Sports Authority", "Mobile Sports Authority"),
    (r"Nature Discovery Center", "Nature Discovery Center Project"),
    (r"Para-Cycling Road World", "Para-Cycling Road World Championship"),
    (r"Poplar Head Farmers Market", "Poplar Head Farmers Market"),
    (r"Port of (?:Bayou La Batre|Florence)", None),
    (r"Pride of Atmore", "Pride of Atmore, downtown revitalization"),
    (r"Project Help US Medical Reserve", "Project Help US Medical Reserve Corps"),
    (r"Rock School Project", "Rock School Project, Springville"),
    (r"SEC (?:Baseball|Softball)", None),
    (r"SWAC Championship", "SWAC Championship Series"),
    (r"Saban Center", "Saban Center"),
    (r"Selma (?:Memorial )?stadium", "Selma Memorial Stadium"),
    (r"Semmes Senior Center", "Semmes Senior Center upgrades"),
    (r"Senior Olympics in Tuscaloosa", "Senior Olympics, Tuscaloosa"),
    (r"Shoals Entrepreneurial Center", "Shoals Entrepreneurial Center"),
    (r"Studio 60 Senior Center", "Studio 60 Senior Center"),
    (r"Support Our Veterans Program .*Lakeshore", "Lakeshore Foundation, Support our Veterans Program"),
    (r"Swift-Cole House", "Swift-Cole House, Baldwin County"),
    (r"Troy Regional Medical Center", "Troy Regional Medical Center"),
    (r"Village Creek", None),
    (r"West Escambia Utilities", "West Escambia Utilities"),
    (r"World Games", "World Games, Birmingham"),
    (r"World Police and Fire Games", "World Police and Fire Games, Birmingham"),
]]
LOOKS_NAMED = re.compile(r"\b(foundation|association|clubs?|ymca|ywca|museum|coalition|society|ministr\w+|food bank|festival|inc)\b", re.I)
# Seen and left out: state bodies, or wording that continues another row.
REVIEWED = re.compile(r"Foundation Program|^Association Training|Regional Councils|Agricultural Museum|District Attorneys Association|Major League Fishing|Clerk of the House|State Fair Association|State Black Archives|grant program|^Jazz Festival|Festival Promotion|earmarking|Allocation|^Foundation", re.I)


def number(text):
    value = int(re.sub(r"[^\d]", "", text) or 0)
    return -value if text.startswith("(") or "-" in text else value


def sheet_rows(body, columns, checks):
    """Reads each numbered row. Returns [{line, page, name, amounts, ok}]."""
    sys.path.append(site.getusersitepackages())
    import pymupdf
    edges = {**{edge: name for name, edge in columns.items()}, **{edge: edge for edge in checks}}
    first_edge, rows = min(edges), []
    with pymupdf.open(stream=body, filetype="pdf") as document:
        for page_number, page in enumerate(document, start=1):
            words = page.get_text("words")
            # The last column repeats line numbers on some pages, so only the left margin counts.
            # The margin varies by sheet, so it is taken from the leftmost numbers on the page.
            digits = [w for w in words if w[4].isdigit() and w[2] < 90]
            margin = min((w[2] for w in digits), default=0) + 14
            marks = sorted((w[3], int(w[4])) for w in digits if w[2] < margin)
            above = 0
            for baseline, line in marks:
                inside = sorted((w for w in words if above + 3 < w[3] <= baseline + 3.5 and w[2] >= 0), key=lambda w: (round(w[3] / 4), w[0]))
                above = baseline
                name, amounts = [], {}
                for word in inside:
                    if word[2] < margin and word[4].isdigit():
                        continue
                    if AMOUNT.match(word[4]) and word[2] > first_edge - 60:
                        edge = min(edges, key=lambda e: abs(e - word[2]))
                        if abs(edge - word[2]) <= TOLERANCE:
                            amounts[edges[edge]] = number(word[4])
                            continue
                    if word[0] < first_edge - 20:
                        name.append(word[4])
                wording = squeeze(" ".join(name))
                if not wording or line == 1:
                    continue
                ok = all(amounts.get("enacted", 0) - amounts.get(compared, 0) == amounts.get(edge, 0) for edge, compared in checks.items())
                rows.append({"line": line, "page": page_number, "name": wording, "amounts": amounts, "ok": ok})
    return rows


FOUND = ROOT / "data" / "derived" / "al_found.json"
SHEET_LISTS = ["https://alaleg.gov/lsa/fiscal-division/dashboards/budget-spreadsheets", "https://alaleg.gov/lsa/fiscal-division/appropriation-acts-and-spreadsheets"]
SHEET_LINK = re.compile(r"files/pdf/lsa/Fiscal/((FY20\d\d)[^\"'<>\\]*?/(ETF|SGF)/[^\"'<>\\]*?enacted\.pdf)", re.I)
BILLS_FOLDER = "https://alison.legislature.state.al.us/files/pdf/SearchableInstruments/"


def read_layout(body):
    """Works out a sheet's columns from the page itself. Returns {columns, checks, act, bill}; raises if anything is unclear.

    Columns run: last year, each proposal, enacted, then enacted minus last year. A wrong reading can't be
    published, because collect() still needs 97% of rows to agree with the sheet's printed differences.
    """
    sys.path.append(site.getusersitepackages())
    import pymupdf
    with pymupdf.open(stream=body, filetype="pdf") as document:
        edges = Counter(round(w[2]) for page in document for w in page.get_text("words") if "," in w[4] and AMOUNT.match(w[4]))
        first = document[0]
        words = first.get_text("words")
        title = squeeze(" ".join(w[4] for w in words))
    groups = []
    for edge in sorted(edges):
        if groups and edge - groups[-1][-1] <= 4:
            groups[-1].append(edge)
        else:
            groups.append([edge])
    sizes = [(sum(edges[e] for e in g), max(g, key=lambda e: edges[e])) for g in groups]
    columns_at = [edge for size, edge in sizes if size >= 0.15 * max(n for n, _ in sizes)]
    if not 4 <= len(columns_at) <= 6:
        raise ValueError(f"expected four to six amount columns, found {len(columns_at)}")
    act, bill = re.search(r"\(ACT\s*(\d{4}-\d+)\)", title, re.I), re.search(r"\b(HB|SB)\s?(\d+)\b", title)
    if not act or not bill:
        raise ValueError("the title doesn't name the bill and act")
    *middle, enacted, difference = columns_at[1:]
    top_amount = min(w[1] for w in words if "," in w[4] and AMOUNT.match(w[4]) and w[2] > columns_at[0] - 60)
    labels, left = {"last year": columns_at[0]}, columns_at[0]
    for edge in middle:
        over = {w[4].title() for w in words if left < (w[0] + w[2]) / 2 <= edge + 6 and w[1] < top_amount} & {"Governor", "House", "Senate"}
        if len(over) != 1 or over & set(labels):
            raise ValueError("a column heading couldn't be read")
        labels[over.pop()], left = edge, edge
    if not any("ENACTED" in w[4] for w in words if left < (w[0] + w[2]) / 2 <= enacted + 6 and w[1] < top_amount):
        raise ValueError("the enacted column couldn't be found")
    return {"columns": dict(labels, enacted=enacted), "checks": {difference: "last year"}, "act": f"Act {act[1]}", "bill": f"{bill[1]} {bill[2]}"}


def read_sponsor(bill, fiscal_year):
    """The sponsor printed on the enrolled bill, with a link to it, or None."""
    import pymupdf
    url = f"{BILLS_FOLDER}{int(fiscal_year[2:]) - 1}RS/{bill.replace(' ', '')}-enr.pdf"
    with pymupdf.open(stream=fetch(url, "alabama_bills"), filetype="pdf") as document:
        text = squeeze(document[0].get_text())
    who = re.search(r"By (Representative|Senator)(s?) (.+?) RFD", text)
    return [bill, f"{'Rep' if who[1] == 'Representative' else 'Sen'}{who[2]}. {who[3]}", url] if who else None


def all_sheets(refresh=False):
    """The sheets read by hand, plus newer ones found on the Legislature's page. Returns (sheets, problems)."""
    found = json.loads(FOUND.read_text(encoding="utf-8")) if FOUND.exists() else {}
    problems = []
    if refresh:
        listed = {}
        for page in SHEET_LISTS:
            try:
                with urllib.request.urlopen(urllib.request.Request(page, headers={"User-Agent": USER_AGENT}), timeout=60) as response:
                    for path, year, budget in SHEET_LINK.findall(response.read().decode("utf-8", "replace")):
                        listed.setdefault((year.upper(), budget.upper()), path)
            except Exception as error:
                problems.append(f"Couldn't look for new Alabama sheets: {error}")
        for (year, budget), path in listed.items():
            if year <= SHEETS[0][0]:
                continue
            try:
                layout = read_layout(fetch(BASE + path, "alabama", refresh=True))
                layout["checks"] = {str(k): v for k, v in layout["checks"].items()}
                sponsor = read_sponsor(layout["bill"], year)
                if not sponsor:
                    raise ValueError(f"the sponsor of {layout['bill']} couldn't be read")
                found[f"{year} {budget}"] = dict(layout, path=path, sponsor=sponsor)
            except Exception as error:
                problems.append(f"New {year} {budget} sheet couldn't be read: {error}")
        if found:
            FOUND.write_text(json.dumps(found, indent=1), encoding="utf-8")
    newer = [(key.split()[0], key.split()[1], v["path"], v["act"], v["columns"], {int(k): c for k, c in v["checks"].items()}, v.get("sponsor")) for key, v in sorted(found.items(), reverse=True)]
    return newer + [sheet + (None,) for sheet in SHEETS], problems


def find_name(wording):
    for pattern, name in NAMED:
        if pattern.match(wording):
            return name or re.sub(r"(?<=\w)- ", ", ", shorten(re.sub(r"\s*\((?:one-time|includes [^)]*|name change[^)]*|was [^)]*)\)", "", wording), 110))
    return None


def collect(refresh=False):
    records, reports = [], []
    sheets, problems = all_sheets(refresh)
    newest = sheets[0][0]
    for fiscal_year, budget, path, act, columns, checks, found_bill in sheets:
        url = BASE + path
        report = {"state": "AL", "fiscal_year": fiscal_year, "stage": budget, "source": url}
        if found_bill:
            report["found_bill"] = found_bill
        if problems and not reports:
            unread = [p for p in problems if p.startswith("New ")]
            if unread:
                report["new_budget"] = "Alabama: " + "; ".join(unread)
            if len(unread) < len(problems):
                report["refresh_problem"] = "; ".join(p for p in problems if p not in unread)
        reports.append(report)
        try:
            rows = sheet_rows(fetch(url, "alabama", refresh=refresh and fiscal_year == newest), columns, checks)
        except Exception as error:
            report.update(status="error", reason=str(error))
            continue
        with_money = [r for r in rows if r["amounts"]]
        matched = sum(r["ok"] for r in with_money)
        report.update(rows=len(with_money), rows_matched=matched)
        if len(with_money) < 150 or matched < 0.97 * len(with_money):
            report.update(status="held_back", records=0, reason=f"Only {matched} of {len(with_money)} rows agree with the sheet's printed differences.")
            continue
        agency, built, left_out, unlisted = "", [], [], []
        for row in rows:
            heading = squeeze(re.sub(r"^[\W\d]+|\(\D.*|#|\bO&M\b", " ", row["name"])).strip(" -")
            if heading.upper() == heading and len(heading.split()) > 1 and not find_name(row["name"]):
                agency = heading
            name = find_name(row["name"])
            if not name:
                if row["amounts"] and LOOKS_NAMED.search(row["name"]) and not REVIEWED.search(row["name"]):
                    unlisted.append(row["name"])
                continue
            amounts = row["amounts"]
            proposed = max((amounts.get(k, 0) for k in ("Governor", "House", "Senate")), default=0)
            enacted = amounts.get("enacted", 0)
            if not enacted and (not proposed or "moved" in row["name"].lower()):
                continue
            if not row["ok"]:
                left_out.append(f"line {row['line']}: {name}")
                continue
            steps = "; ".join(f"{label} {f'${amounts[label]:,}' if amounts.get(label) else 'nothing'}" for label in columns if label not in ("enacted",))
            standalone = heading.upper() == heading  # Funded by its own bill, not through an agency.
            shown = "" if standalone else agency.title().replace(" Of", " of").replace(" The", " the").replace(" And ", " and ").replace(" On", " on").replace("'S", "'s")
            place = re.match(r"(?:City|Town) of [A-Z][\w'.]*(?: [A-Z][\w'.]*)*", name)
            built.append(record(
                id=f"AL-{fiscal_year}-{budget}-{row['line']:03d}", state="AL", program=PROGRAM[budget], fiscal_year=fiscal_year,
                name=name, organization=place.group(0) if place else name, group=shown or None,
                category=categorize(name if "Economic and Community" in shown else f"{name} {shown}"),
                appropriated=enacted or None, status=APPROPRIATED if enacted else DROPPED,
                form_number=f"{budget} line {row['line']}", match_method="Named in the budget comparison sheet",
                evidence=f"{PROGRAM[budget]} comparison sheet, {fiscal_year} ({'funded by its own bill, not the main act' if standalone else act}), line {row['line']}: “{shorten(row['name'], 300)}”.{' Part of this amount is federal TANF money.' if 'TANF' in row['name'] and 'includes' in row['name'] else ''} Enacted {f'${enacted:,}' if enacted else 'nothing'}. Compared with: {steps}.",
                search_text=shorten(f"{row['name']} {shown}", 300),
                source_url=f"{url}#page={row['page']}", budget_url=url,
            ))
        funded = {r["name"] for r in built if r["appropriated"]}
        built = [r for r in built if r["appropriated"] or r["name"] not in funded]
        records += built
        report.update(status="published", records=len(built), total=sum(r["appropriated"] or 0 for r in built))
        if left_out:
            report["left_out"] = left_out
        if unlisted:
            report["unlisted"] = sorted(set(unlisted))
    return records, reports
