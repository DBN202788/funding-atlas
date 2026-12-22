"""Mississippi adapter: the Local Improvements Projects lists.

Most years the Legislature passes one bill that names several hundred local projects, each
with a recipient, a purpose and an amount. Items are lettered, so the parser follows the
letters in order and stops if one is missing. The parsed sum is then compared with the
amounts the law transfers into the fund, and a year that doesn't match is held back.

The lists show what the Legislature approved. Mississippi publishes no list of requests.
"""
import datetime
import html as html_lib
import json
import re
import urllib.request

from common import APPROPRIATED, VETOED, dollars, record, shorten, squeeze
from fetch import ROOT, USER_AGENT, fetch

BASE = "https://billstatus.ls.state.ms.us"
PROGRAM = "Local Improvements Projects"


def bill_page(year, chamber, number, folder="html", suffix="SG"):
    low = number // 100 * 100
    return f"{BASE}/documents/{year}/{folder}/{chamber}/{low:04d}-{low + 99:04d}/{chamber}{number:04d}{suffix}.htm"


def veto_page(year, chamber, number):
    return f"{BASE}/documents/{year}/html/veto/{chamber}{number:04d}.htm"


# start: the words just before item (a). transfers: where the law prints what goes into the fund.
YEARS = [
    {"year": 2026, "bill": ("SB", 2189), "law": "Senate Bill 2189", "section": "4(2)", "veto": True,
     "start": r"passed separately during the 2026 Regular Session, as follows:", "fund_bill": ("SB", 2917)},
    {"year": 2024, "bill": ("SB", 2468), "law": "Senate Bill 2468", "section": "10", "veto": False,
     "start": r"passed separately during the 2024 Regular Session, as follows:"},
    {"year": 2023, "bill": ("HB", 603), "law": "House Bill 603", "section": "28", "veto": True,
     "start": r"2023 Regular Session, to spend those monies, as follows:",
     # Section 3 also moves $13,759,700 left in the 2022 fund. The list spends exactly the Section 1 amount.
     "carried_over": 13_759_700},
    # The 2022 list spends less than the fund held. The 2023 law swept out what was left, so that is the check.
    {"year": 2022, "bill": ("HB", 1353), "law": "House Bill 1353", "section": "25(2)", "veto": True, "swept_by": (2023, "HB", 603),
     "start": r"disbursed by the Department of Finance and Administration as follows: (?=\(a\) To the Department of Archives and History for the purpose of providing a grant to the Scott Ford House)"},
]


FOUND = ROOT / "data" / "derived" / "ms_found.json"
SEARCH_FOLDER = "mississippi_search"  # Bills opened while looking for a list. Not kept in the repository.
# The list has been in a budget, bond or capital bill, so only bills with these titles are opened.
LIKELY_TITLE = re.compile(r"special fund|disburse|local improvement|capital|bond|transfer|budget", re.I)
BECAME_LAW = re.compile(r"Approved by Governor|Partially Vetoed|Law W/?(?:ith)?out|Veto Overridden", re.I)


def all_measures(year):
    """Every bill of a session: [(chamber, number, title, author, last action)]. Read into memory, as it changes daily."""
    request = urllib.request.Request(f"{BASE}/{year}/pdf/all_measures/allmsrs.xml", headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        page = response.read().decode("iso-8859-1")
    field = lambda block, name: html_lib.unescape((re.search(rf"<{name}>(.*?)</{name}>", block, re.S) or ["", ""])[1]).strip()
    measures = []
    for block in re.findall(r"<MSRGROUP>(.*?)</MSRGROUP>", page, re.S):
        number = re.match(r"(HB|SB)\s*(\d+)", field(block, "MEASURE"))
        if number:
            measures.append((number[1], int(number[2]), field(block, "SHORTTITLE"), field(block, "AUTHOR"), field(block, "ACTION")))
    return measures


def find_list(text, year):
    """Where a law's project list starts: (section, start pattern), or None if the law has no list."""
    for start in re.finditer(r"as follows: (?=\(a\) To )", text):
        before = text[:start.end()]
        section = list(re.finditer(r"SECTION (\d+)\. ", before))
        if not section or f"{year} Local Improvements Projects Fund" not in before[section[-1].start():]:
            continue
        parts = re.findall(r" \((\d)\) (?=[A-Z])", before[section[-1].start():])
        lead = before[max(section[-1].start(), len(before) - 90):]
        return section[-1][1] + (f"({parts[-1]})" if parts else ""), re.escape(lead.strip())
    return None


def discover(year):
    """Finds a session's project list without anyone naming the bill. Returns a YEARS entry, or None if there isn't one yet."""
    laws = [m for m in all_measures(year) if BECAME_LAW.search(m[4]) and LIKELY_TITLE.search(m[2])]
    for chamber, number, _, author, action in laws:
        text = page_text(fetch(bill_page(year, chamber, number), SEARCH_FOLDER))
        found = find_list(text, year)
        if not found:
            continue
        entry = {"year": year, "bill": [chamber, number], "law": f"{'Senate' if chamber == 'SB' else 'House'} Bill {number}", "section": found[0],
                 "start": found[1], "veto": "Partially Vetoed" in action, "sponsor": f"{'Sen.' if chamber == 'SB' else 'Rep.'} {author}"}
        if not fund_transfers(text, year):
            # The money can be moved into the fund by a different law, as in 2026.
            for other, other_number, *_ in laws:
                if fund_transfers(page_text(fetch(bill_page(year, other, other_number), SEARCH_FOLDER)), year):
                    entry["fund_bill"] = [other, other_number]
                    break
        return entry
    return None


def all_years(refresh=False):
    """The years read by hand, plus any newer ones found automatically."""
    found = json.loads(FOUND.read_text(encoding="utf-8")) if FOUND.exists() else {}
    problem = None
    if refresh:
        for year in range(YEARS[0]["year"] + 1, datetime.date.today().year + 1):
            if str(year) in found and year < datetime.date.today().year:
                continue  # An earlier session's list no longer changes.
            try:
                entry = discover(year)
            except Exception as error:
                problem = f"Couldn't look for a {year} project list: {error}"
                continue
            if entry:
                found[str(year)] = entry
        if found:
            FOUND.write_text(json.dumps(found, indent=1), encoding="utf-8")
    return [found[y] for y in sorted(found, reverse=True)] + YEARS, problem


def page_text(body):
    page = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", body.decode("cp1252", "replace"))
    page = re.sub(r"(?i)<br[^>]*>|</(p|div|tr)>", "\n", page)
    return squeeze(html_lib.unescape(re.sub(r"<[^>]+>", "", page)).replace("\xa0", " "))


def next_labels(label):
    """The letters that can follow. The 2022 act doubles letters (z, aa, bb), later ones count (z, aa, ab)."""
    if len(label) == 1:
        return ["aa"] if label == "z" else [chr(ord(label) + 1)]
    options = []
    if len(set(label)) == 1:
        options.append("a" * (len(label) + 1) if label[0] == "z" else chr(ord(label[0]) + 1) * len(label))
    if len(label) == 2:
        first, second = label
        options.append(first + chr(ord(second) + 1) if second != "z" else chr(ord(first) + 1) + "a" if first != "z" else "aaa")
    return options


AMOUNT = re.compile(r"\$ ?(\d[\d,]*)(?:\.\d{2,3})?")


def split_items(text):
    """Returns [(label, wording, amount)] in letter order. A missing letter or amount stops the parse."""
    if not text.startswith("(a) "):
        raise ValueError("The project list doesn't start with item (a)")
    items, label, position = [], "a", 4
    while True:
        first_amount = AMOUNT.search(text, position)
        if not first_amount:
            raise ValueError(f"Item ({label}) has no amount")
        followers = "|".join(re.escape(n) for n in next_labels(label))
        after = re.compile(rf"\((?P<next>{followers})\) (?=[A-Z])|SECTION \d+\.").search(text, first_amount.end())
        chunk = text[position:after.start() if after else len(text)]
        if not after or not after.group("next"):
            chunk = re.split(r" \(\d\) (?=[A-Z])", chunk)[0]  # The section's own closing paragraphs.
        amount = list(AMOUNT.finditer(chunk))[-1]
        wording = f"{chunk[:amount.start()].rstrip(' .')}. {chunk[amount.end():].strip(' .')}".strip(" .")
        items.append((label, wording, dollars(amount.group(1))))
        if not after or not after.group("next"):
            return items
        label, position = after.group("next"), after.end()


def fund_transfers(text, year):
    """The printed amounts the law moves into that year's fund."""
    total = 0
    for sentence in re.split(r"SECTION \d+\. ", text):
        for match in re.finditer(r"\(\$([\d,]+)\.00\)((?:(?!\(\$).)*?)to the (?:\")?" + str(year) + r" Local Improvements Projects Fund", sentence):
            total += dollars(match.group(1))
    # Some laws print the transfers as a table of fund names and amounts.
    for match in re.finditer(str(year) + r" Local Improvements Projects Fund(?: created in Section \d+ of this act)?[. ]*(?:\d{10})? ?\$ ?([\d,]+)\.00", text):
        total += dollars(match.group(1))
    return total


def fund_leftover(text, year):
    """The amounts a later law moves out of that year's fund."""
    return sum(dollars(amount) for amount in re.findall(r"\(\$([\d,]+)\.00\) from the " + str(year) + r" Local Improvements Projects Fund", text))


PLACE = r"(?:, Mississippi,?)?"


def recipient_and_purpose(wording):
    """Reads who gets the money and what for. Returns (None, wording) when the text isn't in a known form."""
    text = squeeze(wording)
    patterns = [
        r"To the Department of [\w ,]+? for the purpose of providing a grant to (?:the )?(?P<who>.+?),? to (?P<what>.+)",
        r"To provide funds to (?:the )?(?P<who>.+?),? to (?:use to )?(?P<what>.+)",
        r"To assist (?:the )?(?P<who>(?!in paying).+?),? (?:in|with|to assist in) (?:paying|the payment of|defraying) (?:the |various |general |engineering |any )*(?:costs?|expenses) ?(?:associated with |of |for |related to |incurred (?:in|for) )?(?P<what>.*)",
        r"To assist (?:the )?(?P<who>(?!in paying).+?),? (?:in|with|to|for|by) (?P<what>.+)",
        r"To (?:the )?(?P<who>.+?),? (?:to assist (?:in|with) paying (?:the )?costs? (?:associated with |of |for )?|to assist (?:in|with) |for the purpose of |for |to be used for |to )(?P<what>.+)",
    ]
    if re.match(r"To (?:assist )?(?:in )?(?:pay|paying|defray|be|provide)\b(?! funds to)", text):
        what = re.sub(r"^To (?:assist )?(?:in )?(?:pay|paying|defray|be|provide)\b(?: (?:the )?costs? (?:associated with |of |for )?)?\s*", "", text)
        return None, re.sub(r"^funds to be ", "", what)
    for pattern in patterns:
        match = re.match(pattern, text)
        if match:
            who = re.sub(PLACE + "$", "", match.group("who")).strip(" ,")
            who = re.sub(r",?(?: Mississippi,?)? (?:with providing funds )?to assist$", "", who)
            who = re.sub(r"^Board of Supervisors of (.+ County)(?:, Mississippi)?$", r"\1", who)
            if 3 < len(who) <= 130 and re.match(r"[A-Z0-9]", who):
                return who, re.sub(r"^the ", "", match.group("what").strip(" .,")) or "general costs"
    return None, text


def vetoes(text, section):
    """{letters: amount} for the items of the project list the Governor's message strikes."""
    prefix = re.escape(section)
    spans = list(re.finditer(rf"Section {prefix}\(([a-z]{{1,14}})\)", text))
    found = {}
    for number, match in enumerate(spans):
        end = spans[number + 1].start() if number + 1 < len(spans) else len(text)
        amount = re.search(r"\$ ?(\d[\d,]*)", text[match.end():end])
        if amount:
            # One message prints "$1,000.000" for $1,000,000.
            found[match.group(1)] = dollars(re.match(r"[\d,]+(?:\.000)?", text[match.end():end][amount.start(1):]).group(0))
    return found


def build_year(entry, items, struck, source_url, veto_url):
    year, records = entry["year"], []
    for position, (label, wording, amount) in enumerate(items, start=1):
        who, what = recipient_and_purpose(wording)
        purpose = what[:1].upper() + what[1:]
        vetoed = label in struck
        cite = f"{entry['law']} ({year}), Section {entry['section']}({label})"
        evidence = f"{cite}: “{shorten(wording, 420)}” ${amount:,}."
        if vetoed:
            evidence += " The Governor's partial veto message strikes this item."
        records.append(record(
            id=f"MS-{year}-{position:03d}", state="MS", program=PROGRAM, fiscal_year=f"{year} Regular Session",
            name=shorten(f"{who}: {purpose}" if who else purpose), organization=who, search_text=shorten(wording, 300),
            appropriated=None if vetoed else amount, vetoed_amount=amount if vetoed else None,
            status=VETOED if vetoed else APPROPRIATED, form_number=f"{entry['section']}({label})",
            match_method="Named in the act", evidence=evidence, source_url=source_url, budget_url=source_url,
            veto_url=veto_url if vetoed else None,
        ))
    return records


def collect(refresh=False):
    records, reports = [], []
    years, problem = all_years(refresh)
    newest = years[0]["year"]
    for entry in years:
        year, (chamber, number) = entry["year"], entry["bill"]
        source_url = bill_page(year, chamber, number)
        report = {"state": "MS", "fiscal_year": f"{year} Regular Session", "source": source_url}
        if entry.get("sponsor"):
            report["found_bill"] = [f"{chamber} {number}", entry["sponsor"], source_url]
        if problem and year == newest:
            report["refresh_problem"] = problem
        reports.append(report)
        try:
            again = refresh and year == newest
            text = page_text(fetch(source_url, "mississippi", refresh=again))
            start = re.search(entry["start"], text)
            if not start:
                raise ValueError("The project list wasn't found in the bill")
            items = split_items(text[start.end():].lstrip())
            fund_text = page_text(fetch(bill_page(year, *entry["fund_bill"]), "mississippi", refresh=again)) if entry.get("fund_bill") else text
            printed, parsed = fund_transfers(fund_text, year) - entry.get("carried_over", 0), sum(amount for _, _, amount in items)
            veto_url = veto_page(year, chamber, number) if entry["veto"] else None
            struck = vetoes(page_text(fetch(veto_url, "mississippi", refresh=again)), entry["section"]) if veto_url else {}
            if entry.get("swept_by"):
                # Money that was never assigned, plus vetoed items, is what should have been left in the fund.
                later_year, later_chamber, later_number = entry["swept_by"]
                left = fund_leftover(page_text(fetch(bill_page(later_year, later_chamber, later_number), "mississippi")), year)
                printed -= left - sum(struck.values())
        except Exception as error:
            report.update(status="error", reason=str(error))
            continue
        amounts = {label: amount for label, _, amount in items}
        problems = [f"({label}) ${amount:,}" for label, amount in struck.items() if amounts.get(label) != amount]
        report.update(records=len(items), total=parsed, printed_total=printed, vetoed=len(struck), vetoed_total=sum(struck.values()))
        if parsed != printed:
            report.update(status="held_back", reason=f"Items add up to ${parsed:,}, but the law moves ${printed:,} into the fund.")
            continue
        if problems or (entry["veto"] and not struck):
            report.update(status="held_back", reason="Vetoes don't match the list: " + (", ".join(problems) or "none were read"))
            continue
        report["status"] = "published"
        records += build_year(entry, items, struck, source_url, veto_url)
    return records, reports


if __name__ == "__main__":
    import json
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    found, summaries = collect()
    print(json.dumps(summaries, indent=1))
