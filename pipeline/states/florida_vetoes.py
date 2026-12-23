"""Reads the Governor's vetoes from Florida's signed budget laws.

The Laws of Florida print each budget with vetoed text struck through ("Language
stricken has been vetoed by the Governor"). The strike marks are drawn lines, so a
veto can be read exactly, with no scanned letter and no name matching.

A law is used only when its request numbers and amounts are the same as the enrolled
budget's, in the same order. What was read is kept in data/derived/fl_vetoes.json, so
a finished year never needs its law downloaded again.
"""
import html
import json
import pathlib
import re
import site
import sys

sys.path.append(site.getusersitepackages())
import pymupdf  # noqa: E402

from fetch import fetch  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
SAVED = ROOT / "data" / "derived" / "fl_vetoes.json"
LAW_URL = "https://laws.flrules.org/{}/{}"
CHAPTERS = {
    "FY2026-27": "2026-232", "FY2025-26": "2025-198", "FY2024-25": "2024-231", "FY2023-24": "2023-239", "FY2022-23": "2022-156",
    "FY2021-22": "2021-36", "FY2020-21": "2020-111", "FY2019-20": "2019-115", "FY2018-19": "2018-9", "FY2017-18": "2017-70",
}
CITATION = re.compile(r"\(\s*(SF|Senate\s+Form|HF|HB)\s+(\d{3,4})\s*\)")
AMOUNT_AFTER = re.compile(r"[\s.]*(\d{1,3}(?:,\d{3})+)(?![\d,])")


def clusters(text):
    """Yield adjacent citations together: "(HF 2115) (SF 1994)" describes a single project."""
    matches, index = list(CITATION.finditer(text)), 0
    while index < len(matches):
        cluster = [matches[index]]
        while index + 1 < len(matches) and not text[cluster[-1].end():matches[index + 1].start()].strip():
            index += 1
            cluster.append(matches[index])
        index += 1
        yield cluster


def senate_forms(cluster):
    return [m for m in cluster if m.group(1).startswith(("SF", "Senate"))]


def struck_text(page):
    """Return a page's text and, for each character, whether a line is drawn through its word."""
    lines = [d["rect"] for d in page.get_drawings() if d["rect"].height < 1.5 and d["rect"].width > 2]
    text, struck, last = "", [], None
    for x0, y0, x1, y1, word, block, line, _ in page.get_text("words"):
        middle, reach = (y0 + y1) / 2, (y1 - y0) * 0.3
        covered = sum(max(0, min(x1, r.x1) - max(x0, r.x0)) for r in lines if abs((r.y0 + r.y1) / 2 - middle) < reach)
        gap = "" if last is None else " " if last == (block, line) else "\n"
        last = (block, line)
        text += gap + word
        struck += [False] * len(gap) + [covered >= 0.6 * (x1 - x0)] * len(word)
    return text, struck


def read_law(pdf_bytes):
    """Return {form number: [[page, amount, struck], ...]} in the order the law cites them."""
    forms = {}
    for number, page in enumerate(pymupdf.open(stream=pdf_bytes, filetype="pdf"), start=1):
        text, struck = struck_text(page)
        for cluster in clusters(text):
            after = AMOUNT_AFTER.match(text, cluster[-1].end())
            amount = int(after.group(1).replace(",", "")) if after else None
            for position, match in enumerate(senate_forms(cluster)):
                # One line can cite two forms, so its money is counted once, on the first form.
                gone = struck[match.start(2)] or bool(after and struck[after.start(1)])
                forms.setdefault(match.group(2), []).append([number, amount if position == 0 else None, gone])
    return forms


def problem_with(law, budget_lines):
    """Say why a law can't be used for this budget, or return None. budget_lines is {form: [amount, ...]}."""
    different = [form for form in set(law) | set(budget_lines) if [line[1] for line in law.get(form, [])] != budget_lines.get(form, [])]
    if different:
        return f"{len(different)} request numbers don't match the enrolled budget, such as {', '.join(sorted(different)[:5])}"
    if not any(line[2] for lines in law.values() for line in lines):
        return "no struck text was found, so vetoes may be marked in a new way"
    return None


def find_chapters(budget_url):
    """Return the chapter numbers on a budget bill's page. The bill's own comes first."""
    page = html.unescape(re.sub(r"<[^>]+>", " ", fetch(budget_url.split("/BillText")[0], "florida_gaa", refresh=True).decode("utf-8", "replace")))
    return list(dict.fromkeys("-".join(found) for found in re.findall(r"Chapter\s+No\.\s*(\d{4})-(\d+)", page)))


def vetoes_for(fiscal_year, budget_url, budget_lines, look=False):
    """Return ({"chapter", "url", "struck": {form: {line index: law page}}}, None), or (None, reason)."""
    saved = json.loads(SAVED.read_text(encoding="utf-8")) if SAVED.exists() else {}
    if fiscal_year not in saved:
        chapters, reason = [CHAPTERS[fiscal_year]] if fiscal_year in CHAPTERS else [], "the signed law isn't published yet"
        if not chapters and look:
            try:
                chapters = find_chapters(budget_url)[:3]
            except Exception as error:
                reason = f"the bill's page couldn't be read ({error})"
        for chapter in chapters:
            url = LAW_URL.format(*chapter.split("-"))
            try:
                body = fetch(url, "florida_laws")
                law = read_law(body) if body[:4] == b"%PDF" else {}
            except Exception as error:
                reason = f"chapter {chapter} couldn't be read ({error})"
                continue
            problem = problem_with(law, budget_lines)
            if problem:
                reason = f"chapter {chapter}: {problem}"
                continue
            struck = {form: {str(i): line[0] for i, line in enumerate(lines) if line[2]} for form, lines in sorted(law.items())}
            saved[fiscal_year] = {"chapter": chapter, "url": url, "struck": {form: lines for form, lines in struck.items() if lines}}
            SAVED.parent.mkdir(parents=True, exist_ok=True)
            SAVED.write_text(json.dumps(saved, separators=(",", ":"), sort_keys=True).replace('"},"', '"},\n"').replace('},"FY', '},\n"FY'), encoding="utf-8")
            break
        else:
            return None, reason
    return saved[fiscal_year], None
