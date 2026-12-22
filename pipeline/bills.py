"""Who sponsored the budget bill behind a record.

A bill sponsor carried the whole bill. That isn't the same as the legislator who asked for one
project, so it is kept apart from a record's own `sponsor` and always labeled as a bill sponsor.
Each entry was read from the official page or document it links to. Delaware's come from the
bill page the act is read from.
"""
import html as html_lib
import re

from fetch import fetch

NOT_LISTED = "Sponsor not listed in source."

_AL = "https://alison.legislature.state.al.us/files/pdf/SearchableInstruments/"
_GA = "https://www.legis.ga.gov/api/document/docs/default-source/house-budget-and-research-office-document-library/"
_LA = "https://www.legis.la.gov/legis/ViewDocument.aspx?d="
_MS = "https://billstatus.ls.state.ms.us/documents/"
_TX = "https://capitol.texas.gov/BillLookup/History.aspx?LegSess="

# (state, year, part) -> (bill, sponsors as the source names them, where that is printed)
BILLS = {
    ("LA", "26RS", "HB 1"): ("HB 1", "Rep. McFarland", _LA + "1481824"),
    ("LA", "26RS", "HB 2"): ("HB 2", "Rep. Bacala", _LA + "1481825"),
    ("LA", "26RS", "HB 312"): ("HB 312", "Rep. McFarland", _LA + "1481867"),
    ("MS", "2026 Regular Session", ""): ("SB 2189", "Sen. Hopson", _MS + "2026/html/SB/2100-2199/SB2189SG.htm"),
    ("MS", "2024 Regular Session", ""): ("SB 2468", "Sen. Hopson", _MS + "2024/html/SB/2400-2499/SB2468SG.htm"),
    ("MS", "2023 Regular Session", ""): ("HB 603", "Rep. Read", _MS + "2023/html/HB/0600-0699/HB0603SG.htm"),
    ("MS", "2022 Regular Session", ""): ("HB 1353", "Reps. Read and Stamps", _MS + "2022/html/HB/1300-1399/HB1353SG.htm"),
    ("TX", "2026-27 biennium", ""): ("SB 1", "Sen. Huffman (author); Rep. Bonnen (House sponsor)", _TX + "89R&Bill=SB1"),
    ("TX", "2024-25 biennium", ""): ("HB 1", "Rep. Bonnen (author); Sen. Huffman (Senate sponsor)", _TX + "88R&Bill=HB1"),
    ("TX", "2022-23 biennium", ""): ("SB 1", "Sen. Nelson (author); Rep. Bonnen (House sponsor)", _TX + "87R&Bill=SB1"),
    # The House's session reports name the first sponsor.
    ("GA", "FY2027", ""): ("HB 974", "Rep. Jon Burns", _GA + "newsandhighlights/2026/2026_end_of_session_report_by_committee.pdf"),
    ("GA", "FY2026", ""): ("HB 68", "Rep. Jon Burns", _GA + "newsandhighlights/2025/2025_end_of_session_report_by_committee.pdf"),
    ("GA", "FY2025", ""): ("HB 916", "Rep. Jon Burns", _GA + "newsandhighlights/2024/2024_end_of_session_report_by_committee_with_vetoes.pdf"),
    ("GA", "FY2024", ""): ("HB 19", "Rep. Jon Burns", _GA + "newsandhighlights/2023/2023_end_of_session_report_by_committee.pdf"),
    ("GA", "FY2023", ""): ("HB 911", "Rep. David Ralston", _GA + "daily-report-2022/2022_end_of_session_report_revised420.pdf"),
    ("GA", "FY2022", ""): ("HB 81", "Rep. David Ralston", _GA + "session-reports/2021_end_of_session_report.pdf"),
    ("AL", "FY2027", "ETF"): ("HB 238", "Rep. Garrett", _AL + "2026RS/HB238-enr.pdf"),
    ("AL", "FY2027", "SGF"): ("SB 146", "Sen. Albritton", _AL + "2026RS/SB146-enr.pdf"),
    ("AL", "FY2026", "ETF"): ("SB 112", "Sen. Orr", _AL + "2025RS/SB112-enr.pdf"),
    ("AL", "FY2026", "SGF"): ("HB 186", "Reps. Reynolds and Blackshear", _AL + "2025RS/HB186-enr.pdf"),
    ("AL", "FY2025", "ETF"): ("HB 145", "Rep. Garrett", _AL + "2024RS/HB145-enr.pdf"),
    ("AL", "FY2025", "SGF"): ("SB 67", "Sen. Albritton", _AL + "2024RS/SB67-enr.pdf"),
    ("AL", "FY2024", "ETF"): ("SB 88", "Sen. Orr", _AL + "2023RS/SB88-enr.pdf"),
    ("AL", "FY2024", "SGF"): ("HB 124", "Rep. Reynolds", _AL + "2023RS/HB124-enr.pdf"),
    ("AL", "FY2023", "ETF"): ("HB 135", "Rep. Garrett", _AL + "2022RS/PrintFiles/HB135-Int.pdf"),
    ("AL", "FY2023", "SGF"): ("SB 106", "Sen. Albritton", _AL + "2022RS/PrintFiles/SB106-Enr.pdf"),
    ("AL", "FY2022", "ETF"): ("SB 189", "Sens. Orr, Waggoner, Allen, Butler, Whatley, Albritton, Coleman-Madison, Livingston, Stutts, Price, Beasley, Roberts, Sessions, Gudger and Reed", _AL + "2021RS/PrintFiles/SB189-Int.pdf"),
    ("AL", "FY2022", "SGF"): ("HB 309", "Rep. Clouse", _AL + "2021RS/PrintFiles/HB309-Int.pdf"),
    ("AL", "FY2021", "ETF"): ("HB 187", "Rep. Poole", _AL + "2020RS/PrintFiles/HB187-Int.pdf"),
    ("AL", "FY2021", "SGF"): ("SB 157", "Sen. Albritton", _AL + "2020RS/PrintFiles/SB157-Int.pdf"),
}
STATES = {"DE", "LA", "MS", "TX", "GA", "AL"}


def delaware_bill(bill, page):
    """Reads the primary and additional sponsors from a Delaware bill page."""
    text = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", page)))
    found = re.search(r"Primary Sponsor: (.+?) (?:Additional Sponsor\(s\): (.+?) )?(?:Co-Sponsor\(s\):|Long Title:)", text)
    if not found:
        return None
    primary = ("Sen. " if bill.startswith("SB") else "Rep. ") + found[1]
    additional = re.sub(r"\s+,", ",", found[2] or "").strip()
    return primary + " (primary)" + (f"; {additional} (additional)" if additional else "")


def bills_for(record, louisiana_details, delaware, found):
    """The bills that carried this record's money, or an empty list where the source doesn't say."""
    state, year = record["state"], record["fiscal_year"]
    if state == "DE":
        return [delaware[year]] if delaware.get(year) else []
    if state == "LA":
        # Only confirmed matches: a possible match may be another organization's line.
        if not record.get("budget_url"):
            return []
        session = record["id"].split("-")[1]
        lines = louisiana_details.get(session, {}).get(record["form_number"], {}).get("budget_lines", [])
        numbers = [re.search(r"\((HB \d+)", line["act"])[1] for line in lines]
        return [BILLS[key] for key in dict.fromkeys(("LA", session, n) for n in numbers) if key in BILLS]
    if state == "AL":
        # A few recipients are funded by a bill of their own, which the comparison sheet doesn't number.
        if "funded by its own bill" in record["evidence"]:
            return []
        key = (state, year, record["id"].split("-")[2])
    else:
        key = (state, year, "")
    bill = BILLS.get(key) or found.get(key)
    return [tuple(bill)] if bill else []


def attach(records, reports, louisiana_details):
    """Adds `bills` to every record, and reports years whose bill sponsor hasn't been recorded."""
    delaware, missing = {}, {}
    # Mississippi and Alabama's newer years come with the bill and sponsor their readers found.
    found = {(r["state"], r["fiscal_year"], r.get("stage", "")): r["found_bill"] for r in reports if r.get("found_bill")}
    for report in reports:
        if report.get("state") == "DE" and report.get("status") == "published":
            page = fetch(report["source"], "delaware").decode("utf-8", "replace")
            sponsors = delaware_bill(report["bill"], page)
            if sponsors:
                delaware[report["fiscal_year"]] = (report["bill"], sponsors, report["source"])
    for record in records:
        record["bills"] = bills_for(record, louisiana_details, delaware, found) if record["state"] in STATES else []
        record["bill"] = "; ".join(b[0] for b in record["bills"]) or None
        record["bill_sponsor"] = "; ".join(f"{b[0]}: {b[1]}" if len(record["bills"]) > 1 else b[1] for b in record["bills"]) or None
        record["bill_url"] = " ".join(b[2] for b in record["bills"]) or None
        expected = record["state"] in STATES and "funded by its own bill" not in record["evidence"] and (record["state"] != "LA" or record.get("budget_url"))
        if expected and not record["bills"]:
            missing[(record["state"], record["fiscal_year"])] = missing.get((record["state"], record["fiscal_year"]), 0) + 1
    return [{"state": s, "fiscal_year": y, "stage": "bill_sponsors", "status": "missing", "records": n} for (s, y), n in sorted(missing.items())]
