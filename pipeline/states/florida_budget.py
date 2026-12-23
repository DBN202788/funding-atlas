"""Links Florida Senate request forms to the enacted budget and the Governor's vetoes.

Since at least FY2021-22 the General Appropriations Act cites the Senate form
number beside each project, as "(SF 1994)" or "(Senate Form 1994)". That makes
these links exact, so no name matching is involved in deciding a project was funded.

The enrolled budget is the version sent to the Governor, so it still contains
items the Governor later vetoed. Vetoes come from the signed law, where they're
struck through (see florida_vetoes.py). Until a year's law is published, its
records say that the check is outstanding.
"""
import datetime
import json
import pathlib
import re
import site
import sys

sys.path.append(site.getusersitepackages())
import pymupdf  # noqa: E402

import florida_vetoes  # noqa: E402
from fetch import cache_path, fetch  # noqa: E402

B = "https://www.flsenate.gov/Session/Bill"
BUDGETS = {
    "FY2026-27": ("HB 5001-E", f"{B}/2026E/5001E/BillText/er/PDF"),
    "FY2025-26": ("SB 2500", f"{B}/2025/2500/BillText/er/PDF"),
    "FY2024-25": ("HB 5001", f"{B}/2024/5001/BillText/er/PDF"),
    "FY2023-24": ("SB 2500", f"{B}/2023/2500/BillText/er/PDF"),
    "FY2022-23": ("HB 5001", f"{B}/2022/5001/BillText/er/PDF"),
    "FY2021-22": ("SB 2500", f"{B}/2021/2500/BillText/er/PDF"),
    "FY2020-21": ("HB 5001", f"{B}/2020/5001/BillText/er/PDF"),
    "FY2019-20": ("SB 2500", f"{B}/2019/2500/BillText/er/PDF"),
    "FY2018-19": ("HB 5001", f"{B}/2018/5001/BillText/er/PDF"),
    "FY2017-18": ("SB 2500", f"{B}/2017/2500/BillText/er/PDF"),
}
ROOT = pathlib.Path(__file__).resolve().parents[2]
# Budget amounts always carry commas. A bare number after a citation is the next
# specific appropriation number, as in "(SF 3349). 2018 SPECIAL CATEGORIES".
AMOUNT_AFTER = re.compile(r"\s*\.*\s*(\d{1,3}(?:,\d{3})+)\b")
# Back sections move leftover money, as in "funds in Specific Appropriation 458 of chapter 2023-239,
# for the Telecare Program (SF 1114) shall revert". That number is an earlier year's request.
EARLIER_LAW = re.compile(r"chapter\s+\d{4}-\d+", re.I)
LAW_FOLLOWS = re.compile(r"\s*,?\s*(?:provided\s+|appropriated\s+)?in\s+Specific\s+Appropriations?\s+[\w\s,]{1,40}of\s+chapter\s+\d{4}-\d+", re.I)
REVERTS = re.compile(r"\brevert")
NEW_SENTENCE = re.compile(r"\.\s+(?:The|These|This|From|Funds|Of|SECTION|Section|Nonrecurring|Recurring)\b")
STOP_WORDS = {"the", "of", "and", "for", "in", "to", "a", "at", "on", "program", "project"}


DISCOVERED = ROOT / "data" / "derived" / "fl_budgets_discovered.json"


def known_budgets():
    budgets = dict(BUDGETS)
    if DISCOVERED.exists():
        budgets.update({k: tuple(v) for k, v in json.loads(DISCOVERED.read_text(encoding="utf-8")).items()})
    return budgets


def discover_budget(fiscal_year):
    """Try the usual addresses for a new year's enrolled budget. Returns (bill, url) or None.

    A candidate counts only if it's a PDF that cites many Senate forms, which rules
    out other bills that happen to live at a similar address.
    """
    year = fiscal_year[2:6]
    sessions = [year, f"{year}E", f"{year}A", f"{year}B", f"{year}C"]
    numbers = [("HB 5001", "5001"), ("SB 2500", "2500")]
    for session in sessions:
        suffix = session[len(year):]
        for bill, number in numbers:
            url = f"{B}/{session}/{number}{suffix}/BillText/er/PDF"
            try:
                body = fetch(url, "florida_gaa")
            except Exception:
                continue
            if body[:4] != b"%PDF":
                cache_path(url, "florida_gaa").unlink(missing_ok=True)
                continue
            items, _ = parse_budget(body)
            if len(items) >= 100:
                found = json.loads(DISCOVERED.read_text(encoding="utf-8")) if DISCOVERED.exists() else {}
                found[fiscal_year] = [f"{bill}{'-' + suffix if suffix else ''}", url]
                DISCOVERED.parent.mkdir(parents=True, exist_ok=True)
                DISCOVERED.write_text(json.dumps(found, indent=1), encoding="utf-8")
                return found[fiscal_year][0], url
    return None


def tokens(text):
    return {t for t in re.findall(r"[a-z0-9]+", (text or "").lower()) if t not in STOP_WORDS}


def title_overlap(title, context):
    wanted = tokens(title)
    return len(wanted & tokens(context)) / len(wanted) if wanted else 0.0


def budget_line_text(context):
    """Return the project wording just before a citation, without the previous line item."""
    boundaries = list(re.finditer(r"\.{3,}\s*[\d,]*|\d,\d{3}\s*\n|\)\s*\n", context))
    tail = context[boundaries[-1].end():] if boundaries else context
    return re.sub(r"\s+", " ", tail).strip()


def squeeze(text):
    return re.sub(r"[^a-z0-9]", "", (text or "").lower())


def earlier_request(before, after=""):
    """Return the wording that names an earlier year's project, or None if the citation is this year's."""
    if LAW_FOLLOWS.match(after):
        return re.split(r"SECTION\s+\d+\.", before)[-1][-250:]
    laws = list(EARLIER_LAW.finditer(before))
    tail = before[laws[-1].end():] if laws else ""
    return tail if laws and not REVERTS.search(tail) and not NEW_SENTENCE.search(tail) else None


def parse_budget(pdf_bytes):
    """Return {form_number: item} from the citations in a budget PDF."""
    items, uncited_amounts, previous = {}, 0, ""
    for page_number, page in enumerate(pymupdf.open(stream=pdf_bytes, filetype="pdf"), start=1):
        text = page.get_text()
        for cluster in florida_vetoes.clusters(text):
            senate = florida_vetoes.senate_forms(cluster)
            if not senate:
                continue
            after = AMOUNT_AFTER.match(text[cluster[-1].end():cluster[-1].end() + 160])
            amount = int(after.group(1).replace(",", "")) if after else None
            uncited_amounts += amount is None
            start = cluster[0].start()
            earlier = earlier_request((previous + text[:start])[-700:], text[cluster[-1].end():]) if amount is None else None
            for position, match in enumerate(senate):
                items.setdefault(match.group(2), {"lines": []})["lines"].append({
                    # One line can cite two forms, so its money is counted once, on the first form.
                    "page": page_number, "amount": amount if position == 0 else None,
                    "context": text[max(0, start - 220):start], "earlier": earlier,
                })
        previous = text
    return items, uncited_amounts


def link(records, look_for_new_budgets=False):
    """Set budget status on Florida records in place and return per-year reports."""
    by_year = {}
    for record in records:
        by_year.setdefault(record["fiscal_year"], []).append(record)

    budgets = known_budgets()
    today = datetime.date.today()
    reports = []
    for fiscal_year, year_records in sorted(by_year.items()):
        # The budget for a fiscal year passes in the spring or summer of its first calendar year.
        session_over = (today.year, today.month) >= (int(fiscal_year[2:6]), 3)
        if fiscal_year not in budgets and look_for_new_budgets and session_over:
            found = discover_budget(fiscal_year)
            if found:
                budgets[fiscal_year] = found
        if fiscal_year not in budgets:
            for record in year_records:
                record["status"] = "Requested (budget not yet checked)"
            reports.append({"state": "FL", "fiscal_year": fiscal_year, "status": "requests_only",
                            "reason": "Budget link for this year has not been processed"})
            continue

        bill, url = budgets[fiscal_year]
        report = {"state": "FL", "fiscal_year": fiscal_year, "bill": bill, "source": url}
        try:
            items, without_amount = parse_budget(fetch(url, "florida_gaa"))
        except Exception as error:
            report.update(status="error", reason=str(error))
            reports.append(report)
            for record in year_records:
                record["status"] = "Requested (budget not yet checked)"
            continue

        vetoes, waiting = florida_vetoes.vetoes_for(fiscal_year, url, {form: [line["amount"] for line in item["lines"]] for form, item in items.items()}, look=look_for_new_budgets)

        forms = {r["form_number"]: r for r in year_records}
        overlaps, weak_links, earlier, vetoed_count, vetoed_amount, partly, funded = [], [], [], 0, 0, 0, 0
        for form, item in items.items():
            record = forms.get(form)
            if not record:
                continue
            struck = vetoes["struck"].get(form, {}) if vetoes else {}
            lines = [dict(line, struck=struck.get(str(i))) for i, line in enumerate(item["lines"])
                     if line["earlier"] is None or title_overlap(record["name"], line["earlier"]) >= 0.5]
            if not lines:
                earlier.append(form)
                continue
            context = " ".join(line["context"] for line in lines)
            overlap = title_overlap(record["name"], context)
            overlaps.append(overlap)
            if overlap < 0.34:
                weak_links.append({"form": form, "title": record["name"], "budget_text": re.sub(r"\s+", " ", context)[-140:]})

            pages = list(dict.fromkeys(line["page"] for line in lines))
            record["budget_pages"] = pages
            record["match_method"] = "Exact form-number citation"
            record["evidence"] = f"Request form {form} is cited in {bill} (enrolled), p. {', '.join(map(str, pages[:4]))}"
            record["budget_url"] = url
            if vetoes:
                record["budget_text"] = budget_line_text(lines[0]["context"])

            def money(chosen):
                amounts = [line["amount"] for line in chosen if line["amount"] is not None]
                return sum(amounts) if amounts else None

            kept, gone = [line for line in lines if not line["struck"]], [line for line in lines if line["struck"]]
            # Keeping last year's unspent money isn't new funding, so it doesn't turn a veto into an award.
            carried = [line for line in kept if line["earlier"] is not None and line["amount"] is None]
            only_carried = bool(gone) and len(carried) == len(kept) > 0
            if only_carried:
                kept = []
            record["appropriated"] = money(kept)
            if gone:
                record["vetoed_amount"] = money(gone)
                record["veto_url"] = vetoes["url"]
                vetoed_amount += record["vetoed_amount"] or 0
                where = f"chapter {vetoes['chapter']}, p. {', '.join(map(str, dict.fromkeys(line['struck'] for line in gone)))}"
            if gone and not kept:
                record["status"] = "Vetoed by Governor"
                record["appropriated"] = 0
                record["evidence"] += f"; struck out as vetoed by the Governor in the signed law ({where})"
                if only_carried:
                    record["evidence"] += f". Page {carried[0]['page']} separately deals with unspent money from an earlier year and prints no amount for it"
                vetoed_count += 1
            else:
                record["status"] = "Funded" if vetoes else "In enrolled budget (veto check pending)"
                funded += 1
                if gone:
                    partly += 1
                    record["evidence"] += f"; the Governor vetoed {'$' + format(record['vetoed_amount'], ',') if record['vetoed_amount'] else 'part'} of it, struck out in the signed law ({where})"

        for record in year_records:
            if record["status"] == "Requested":
                record["status"] = "No budget citation found"

        overlaps.sort()
        report.update(
            status="published",
            forms_cited=len(items),
            forms_linked=len(overlaps),
            forms_cited_not_in_listing=sorted(set(items) - set(forms))[:40],
            citations_without_amount=without_amount,
            median_title_overlap=round(overlaps[len(overlaps) // 2], 2) if overlaps else None,
            weak_title_links=len(weak_links),
            weak_examples=weak_links[:8],
            funded_or_pending=funded,
            vetoed=vetoed_count,
            partly_vetoed=partly,
            vetoed_amount=vetoed_amount,
            earlier_year_numbers=earlier,
            veto_check="applied" if vetoes else "pending",
        )
        if vetoes:
            report["law"] = vetoes["url"]
        else:
            report["veto_reason"] = waiting
            report["new_budget"] = f"Florida's {fiscal_year} budget is linked, but vetoes aren't checked yet: {waiting}. Each update tries again."
        reports.append(report)
    return reports
