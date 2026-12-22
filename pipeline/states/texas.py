"""Texas adapter: projects and organizations named in the General Appropriations Act.

Texas publishes no list of members' budget requests. What it does publish is the act itself,
where some riders name a park, a museum, a water project or a nonprofit and give it an amount.
Those sections are listed below, chosen by reading each act. Every amount is read from the act's
own text, then compared with the total the section prints (or, where it prints none, with the
total read by hand). A section that doesn't match is held back.

The acts run to about 1,000 pages each, so the chosen sections are extracted once into
data/derived/tx_sections.json and the PDFs aren't stored in the repository.
"""
import json
import re

from common import APPROPRIATED, dollars, pdf_pages, record, shorten, squeeze, watch_for_new_budget
from fetch import ROOT, fetch

PROGRAM = "General Appropriations Act, named projects"
DERIVED = ROOT / "data" / "derived" / "tx_sections.json"
BASE = "https://www.lbb.texas.gov/Documents/GAA/General_Appropriations_Act_"
TPWD, TWDB, TXDOT, TEA = "Parks and Wildlife Department", "Water Development Board", "Department of Transportation", "Texas Education Agency"
HHSC, THC, DPS = "Health and Human Services Commission", "Texas Historical Commission", "Department of Public Safety"
GOVERNOR = "Trusteed Programs Within the Office of the Governor"


def listed(cite, agency, find, total, kind):
    """A section with a list of items. total is the figure the act prints, or the hand-read sum."""
    return {"cite": cite, "agency": agency, "find": find, "total": total, "kind": kind}


def single(cite, agency, find, total, name, organization=None, category=None):
    return {"cite": cite, "agency": agency, "find": find, "total": total, "name": name, "organization": organization, "category": category}


ACTS = {
    "2026-27": {"file": "2026_2027.pdf", "session": "89th Legislature", "sections": [
        listed("Rider 48", TPWD, r"48\. Parks and Wildlife Department: Direction for Local Park Grants", 60_000_000, "Local park grants"),
        listed("Rider 43", TPWD, r"43\. Local Parks Grants\.", 20_800_000, "Local park grants"),
        listed("Rider 29", TWDB, r"29\. Direction for Specific Water Infrastructure", 581_000_000, "Water projects"),
        listed("Rider 60", TXDOT, r"60\. Department of Transportation: Direction for Aviation", 106_800_000, "Airport projects"),
        listed("Rider 33", THC, r"33\. Historic Preservation Project Grants\.", 58_830_000, "Historic preservation and museums"),
        single("Rider 37", TEA, r"37\. Texas Academic Innovation and Mentoring\.", 4_275_000, "Texas Academic Innovation and Mentoring Program (Texas AIM)", "Texas Alliance of Boys and Girls Clubs"),
        single("Rider 74", TEA, r"74\. Santa Fe Ten Memorial\.", 2_700_000, "Santa Fe Ten Memorial", "Santa Fe Ten Memorial Foundation"),
        single("Rider 67", TEA, r"67\. Grant Program for Adaptive Equipment and Services\.", 5_000_000, "Adaptive equipment for children with multiple disabilities, Harris County and Dallas-Fort Worth (nonprofit grantee, such as Be an Angel)", category="Health & Disability"),
        single("Rider 89", TEA, r"89\. Grant Program for Out of School Programs\.", 5_000_000, "Out-of-school programs for ages 12-18 in Comal County (nonprofit grantee, such as the New Braunfels Youth Collaborative)"),
        single("Rider 55", GOVERNOR, r"55\. Community Services Infrastructure\.", 5_000_000, "Community services nonprofit in Montgomery County (organization not named)", category="Housing & Human Services"),
        single("Rider 56", GOVERNOR, r"56\. Anti-Gang Pilot Program\.", 3_000_000, "Helicopter for the Texas Gang Unit serving Bexar County", category="Public Safety & Justice"),
        single("Rider 53", DPS, r"53\. Texas Ranger Hall of Fame and Museum", 10_000_000, "Texas Ranger Hall of Fame and Museum expansion and Company F offices, Waco", category="Arts, Culture & History"),
        single("Rider 45", TPWD, r"45\. Grant for the Robb Elementary Memorial\.", 10_000_000, "Robb Elementary Memorial", category="Parks & Community Facilities"),
        single("Rider 49", TPWD, r"49\. Shell Bottom Boat Ramp\.", 850_000, "Shell Bottom Boat Ramp in Clear Lake Shores"),
        single("Rider 50", TPWD, r"50\. Southwestern Medical District Park\.", 2_000_000, "Southwestern Medical District Park", category="Parks & Community Facilities"),
        single("Rider 26", TWDB, r"26\. Water Well and Wastewater Treatment Facility Assistance\.", 1_400_000, "Water well and wastewater treatment facility", "City of Columbus"),
        single("Rider 25", "Texas Workforce Commission", r"25\. The Women's Institute for Technology Employment Training\.", 500_000, "Job training for single women with children", "Women's Institute for Technology Employment Training", "Workforce & Economic Development"),
        single("Rider 48", TXDOT, r"48\. Sergio Ivan Rodriguez Memorial Pedestrian Bridge Project\.", 10_000_000, "Sergio Ivan Rodriguez Memorial Pedestrian Bridge, Houston", category="Infrastructure & Transportation"),
        single("Rider 52", TXDOT, r"52\. State Highway 71 Pedestrian Crossing\.", 10_000_000, "State Highway 71 pedestrian crossing, City of Smithville", category="Infrastructure & Transportation"),
        single("Rider 57", TXDOT, r"57\. Improvements to Farm to Market Road 653\.", 28_400_000, "Farm to Market Road 653 improvements, City of El Campo", category="Infrastructure & Transportation"),
    ]},
    "2024-25": {"file": "2024_2025.pdf", "session": "88th Legislature", "sections": [
        listed("Rider 46", TPWD, r"46\. Local Parks Grants\.", 21_000_000, "Local park grants"),
        listed("Rider 52", TXDOT, r"52\. Appropriations for Department of Transportation\.", 73_000_000, "Transportation projects"),
        listed("Article IX, Section 17.38(a)", TWDB, r"Sec\. 17\.38\. Appropriation: Texas Water Development Board", 106_900_000, "Water projects"),
        listed("Article IX, Section 17.21", THC, r"Sec\. 17\.21\. Additional Funding for Texas Historical Commission\.", 27_150_000, "Historic preservation and museums"),
        single("Rider 47", TEA, r"47\. Texas Academic Innovation and Mentoring\.", 4_275_000, "Texas Academic Innovation and Mentoring Program (Texas AIM)", "Texas Alliance of Boys and Girls Clubs"),
        single("Rider 83", TEA, r"83\. Grant Program for Adaptive Equipment and Services\.", 5_000_000, "Adaptive equipment for children with multiple disabilities, Harris County and Dallas-Fort Worth", category="Health & Disability"),
        single("Rider 25", TWDB, r"25\. Wastewater Treatment Facility Assistance\.", 3_225_854, "Wastewater treatment facility", "City of Columbus"),
        single("Article IX, Section 17.20", "Texas Facilities Commission", r"Sec\. 17\.20\. Guadalupe County Medical Facility\.", 10_000_000, "Medical facility in Guadalupe County"),
        single("Article IX, Section 17.22", "Comptroller of Public Accounts", r"Sec\. 17\.22\. Bowie County Broadband\.", 4_500_000, "Bowie County broadband", category="Infrastructure & Transportation"),
        single("Article IX, Section 17.30", HHSC, r"Sec\. 17\.30\. Comal County Mental Health Facility\.", 1_000_000, "Comal County mental health facility"),
        single("Article IX, Section 17.31", HHSC, r"Sec\. 17\.31\. Sunrise Canyon Operational Funding\.", 1_273_700, "Sunrise Canyon Hospital operations", category="Health & Disability"),
        single("Article IX, Section 17.32", HHSC, r"Sec\. 17\.32\. Community Services Grant\.", 5_000_000, "Community services grant"),
        single("Article IX, Section 17.39", TXDOT, r"Sec\. 17\.39\. South Texas International Airport\.", 10_000_000, "South Texas International Airport"),
        single("Article IX, Section 17.40", TXDOT, r"Sec\. 17\.40\. Emergency and First Responder Airport Facilities\.", 5_000_000, "Emergency and first responder airport facilities"),
    ]},
    "2022-23": {"file": "2022_2023.pdf", "session": "87th Legislature", "sections": [
        listed("Article IX, Section 17.40(b) and (c)", TPWD, r"Sec\. 17\.40\. Recreational Facilities\.", 22_575_000, "Local park grants"),
        listed("Article IX, Section 17.25", THC, r"Sec\. 17\.25\. Courthouse Grants\.", 8_100_000, "Courthouse preservation"),
        single("Rider 50", TEA, r"50\. Texas Academic Innovation and Mentoring\.", 4_275_000, "Texas Academic Innovation and Mentoring Program (Texas AIM)", "Texas Alliance of Boys and Girls Clubs"),
        single("Rider 38", TPWD, r"38\. Texas State Aquarium Wildlife Rescue Center\.", 500_000, "Texas State Aquarium Wildlife Rescue Center", "Texas State Aquarium"),
        single("Article IX, Section 17.23", GOVERNOR, r"Sec\. 17\.23\. Victims of Human Trafficking\.", 10_000_000, "Services for male victims of sex trafficking in Denton County (organization not named)", category="Housing & Human Services"),
        single("Article IX, Section 17.24", THC, r"Sec\. 17\.24\. Caddo Mounds Visitors Center\.", 400_000, "Caddo Mounds Visitors Center", category="Arts, Culture & History"),
        single("Article IX, Section 17.31", HHSC, r"Sec\. 17\.31\. Multi-Assistance Center Demonstration Project\.", 7_500_000, "Multi-Assistance Center demonstration project", category="Health & Disability"),
        single("Article IX, Section 17.38", "General Land Office", r"Sec\. 17\.38\. Galveston Park Board of Trustees for Beach Patrol Services\.", 311_000, "Beach patrol services", "Galveston Park Board of Trustees", "Public Safety & Justice"),
        single("Article IX, Section 17.42", TWDB, r"Sec\. 17\.42\. Accumulated Siltation at Lake Houston\.", 50_000_000, "Removing silt from Lake Houston and the San Jacinto River"),
        single("Article IX, Section 17.43", TXDOT, r"Sec\. 17\.43\. Ector County Airport Runway\.", 15_000_000, "Ector County Airport runway"),
        single("Article IX, Section 17.44", TXDOT, r"Sec\. 17\.44\. Emergency and First Responder Airport Facilities\.", 5_000_000, "Hangar expansion at South Texas International Airport at Edinburg"),
    ]},
}
GROUP_CATEGORY = {
    "Local park grants": "Parks & Community Facilities", "Water projects": "Water & Environment", "Airport projects": "Infrastructure & Transportation",
    "Transportation projects": "Infrastructure & Transportation", "Historic preservation and museums": "Arts, Culture & History", "Courthouse preservation": "Arts, Culture & History",
}
NEXT_HEADING = re.compile(r"\n\s{0,8}(?:\d{1,3}\.|Sec\. ?1[78]\.\d+\.)\s+[A-Z]|\n\d Incorporates|\n6HF\b")
ITEM = re.compile(r"\((\d{1,2}|[a-z]{1,2})\)\s+")
PAGE_FURNITURE = re.compile(r"\n\s*A\w{2,4}-FSize[^\n]*|\n[^\n]*\(Continued\)[^\n]*|\n\s+[A-Z][A-Z ,&]{12,}(?=\n)")


def act_url(biennium):
    return BASE + ACTS[biennium]["file"]


def extract(biennium):
    """Finds each chosen section in the act. Returns {cite and agency: {page, text}}."""
    pages = pdf_pages(fetch(act_url(biennium), "texas_gaa"))
    text, starts = "", []
    for number, page in enumerate(pages, start=1):
        starts.append((len(text), number))
        text += PAGE_FURNITURE.sub("\n", "\n" + page)
    found = {}
    for section in ACTS[biennium]["sections"]:
        for match in re.finditer(r"\n\s{0,8}(?:" + section["find"].replace(" ", r"\s+") + ")", text):
            end = NEXT_HEADING.search(text, match.end())
            body = squeeze(text[match.start():end.start() if end else match.end() + 4000])
            if "$" in body:  # Skips the table of contents.
                found[f"{section['agency']}|{section['cite']}"] = {"page": max(n for at, n in starts if at <= match.start()), "text": body}
                break
    return found


def read_amounts(text):
    """The money a single-recipient rider gives over the two years."""
    each = re.search(r"\$([\d,]+)[^$]{0,90}?(?:in )?each (?:state )?fiscal year", text)
    if each:
        return 2 * dollars(each.group(1))
    both = re.search(r"\$([\d,]+) in fiscal year \d{4} and \$([\d,]+) in fiscal year \d{4}", text)
    if both:
        return dollars(both.group(1)) + dollars(both.group(2))
    return dollars(re.search(r"\$([\d,]+)", text).group(1))


def read_items(text):
    """[(label, name, amount)] for a list. Items about unspent balances carry no new money and are skipped."""
    marks, items = list(ITEM.finditer(text)), []
    for number, mark in enumerate(marks):
        chunk = text[mark.end():marks[number + 1].start() if number + 1 < len(marks) else len(text)]
        chunk = re.split(r"(?<=[.;]) (?=Any un|Unexpended)|\. (?=[A-Z][a-z]+ [a-z]+ )", chunk)[0].strip(" .;")
        if chunk.startswith("Unexpended balance"):
            continue
        amount = re.match(r"\$ ?([\d,]+) for (.+)", chunk) or re.match(r"In (?:Strategy )?[A-Z][^$]*\$([\d,]+) in General Revenue Funds.*?(?: for (?:the (?=preservation))?| to )(.+)", chunk)
        if amount:
            name = re.split(r"\. In addition,| in accordance with ", amount.group(2))[0]
            name = re.sub(r"^be deposited .*? to provide a grant for the ", "", name)
            name = re.sub(r";?,? and$|;$", "", name).strip(" ;,.")
            items.append((mark.group(1), re.sub(r"^the (?:purpose of )?(?:funding )?", "", name), dollars(amount.group(1))))
    return items


def build_records(biennium, sections):
    """Returns (records, problems). Sections whose amounts don't match are left out."""
    records, problems, position = [], [], 0
    url = act_url(biennium)
    for section in ACTS[biennium]["sections"]:
        label = f"{section['agency']}, {section['cite']}"
        found = sections.get(f"{section['agency']}|{section['cite']}")
        if not found:
            problems.append(f"{label}: not found in the act")
            continue
        text, source = found["text"], f"{url}#page={found['page']}"
        shared = {"state": "TX", "program": PROGRAM, "fiscal_year": f"{biennium} biennium", "status": APPROPRIATED,
                  "match_method": "Named in the act", "source_url": source, "budget_url": source}
        if "kind" in section:
            items = read_items(text)
        else:
            items = [(None, section["name"], read_amounts(text))]
        total = sum(amount for _, _, amount in items)
        if total != section["total"]:
            problems.append(f"{label}: read ${total:,}, expected ${section['total']:,}")
            continue
        for item_label, name, amount in items:
            position += 1
            where = f"General Appropriations Act for {biennium} ({ACTS[biennium]['session']}), {label}"
            if item_label:
                evidence = f"{where}, item ({item_label}): ${amount:,} for {name}. The list adds up to ${total:,}."
                fields = {"name": shorten(name[:1].upper() + name[1:]), "group": f"{section['agency']} / {section['kind']}", "category": GROUP_CATEGORY[section["kind"]]}
            else:
                evidence = f"{where}: “{shorten(re.sub(r'^(?:Sec. )?[0-9.]+ ', '', text), 420)}”"
                fields = {"name": shorten(section["name"]), "group": section["agency"], "organization": section["organization"]}
                if section["category"]:
                    fields["category"] = section["category"]
            records.append(record(id=f"TX-{biennium}-{position:03d}", appropriated=amount, form_number=section["cite"],
                                  evidence=evidence, search_text=shorten(text, 300) if not item_label else section["kind"], **shared, **fields))
    return records, problems


def collect(refresh=False):
    """A new act is added to ACTS by hand, because the sections that name projects change every time.

    A refresh checks for a newer act and reports it, so the owner is told.
    """
    derived = json.loads(DERIVED.read_text(encoding="utf-8")) if DERIVED.exists() else {}
    records, reports = [], []
    for biennium, act in ACTS.items():
        report = {"state": "TX", "fiscal_year": f"{biennium} biennium", "source": act_url(biennium)}
        reports.append(report)
        try:
            if set(derived.get(biennium, {})) != {f"{s['agency']}|{s['cite']}" for s in act["sections"]}:
                derived[biennium] = extract(biennium)
                DERIVED.write_text(json.dumps(derived, indent=1, ensure_ascii=False), encoding="utf-8")
            built, problems = build_records(biennium, derived[biennium])
        except Exception as error:
            report.update(status="error", reason=str(error))
            continue
        records += built
        report.update(status="published" if built else "held_back", records=len(built), total=sum(r["appropriated"] for r in built))
        if problems:
            report["left_out"] = problems
    if refresh and reports:
        watch_for_new_budget(reports[0], "Texas", "https://www.lbb.texas.gov/budget.aspx", r"General_Appropriations_Act_(20\d\d)[_-]\d+\.pdf", int(next(iter(ACTS))[:4]))
    return records, reports
