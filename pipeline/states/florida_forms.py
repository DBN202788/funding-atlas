"""Reads program details from downloaded Florida request form PDFs.

The form has changed almost every year, so questions are found by their wording,
not their number. FY2018-19 is the oldest year that can be read: FY2017-18 forms
are scanned pictures of paper.

Contact sections (the requestor's, the recipient's and the lobbyist's details) are
never read into the output. Only the recipient organization, its county and type,
and whether a lobbyist is listed are kept. Emails and phone numbers are also
scrubbed from free text, because applicants sometimes type them there.

Checkbox answers are small images in most years, so they are read by finding the
option whose image differs from the others in its group. FY2020-21 draws its boxes
instead, and FY2018-19 and FY2019-20 use a symbol font.
"""
import hashlib
import json
import pathlib
import re
import site
import sys

sys.path.append(site.getusersitepackages())
import pymupdf  # noqa: E402

from fetch import cache_path  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
DERIVED = ROOT / "data" / "derived"
OLDEST_YEAR = "FY2018-19"
# Raise this when a fix changes answers already saved, so those forms are read again.
READER = 2
HEADER = re.compile(r"^\s*(The Florida Senate|Local Funding Initiative Request(?: - Fiscal Year \d{4}-\d{4})?|LFIR ?#: ?\d+|Fiscal Year \d{4}-\d{4}.*|Page \d+ of \d+)\s*$")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?(?:\(\d{3}\)\s?\d{3}[\s.-]?\d{4}|\d{3}[\s.-]\d{3}[\s.-]\d{4})(?!\d)")
ORG_TYPES = [("For Profit", "For-profit"), ("501(c)(3)", "Nonprofit 501(c)(3)"), ("501(c)(4)", "Nonprofit 501(c)(4)"), ("Local Entity", "Local government or entity"), ("University or College", "University or college"), ("Other", "Other")]
SERVED_WORDS = r"(?:individual|people|person|resident|student|youth|child|adult|famil|citizen|participant|client|senior|veteran|household|patient|customer|member|visitor|learner|visits?)"


def scrub(text):
    return PHONE.sub("[phone removed]", EMAIL.sub("[email removed]", text or ""))


def tidy(text):
    return re.sub(r"\s+", " ", scrub(text or "")).strip()


def full_text(doc):
    lines = []
    for page in doc:
        for line in page.get_text("text", sort=True).splitlines():
            if not HEADER.match(line):
                lines.append(line)
    return "\n".join(lines)


def between(text, start, end):
    begin = re.search(start, text)
    if not begin:
        return ""
    stop = re.search(end, text[begin.end():])
    return text[begin.end():begin.end() + stop.start()] if stop else text[begin.end():]


def number(pattern, text):
    match = re.search(pattern + r"\s+\$?([\d,]+)", text)
    return int(match.group(1).replace(",", "")) if match and match.group(1).replace(",", "") else 0


def yes_no(pattern, text):
    match = re.search(pattern + r"\s*(Yes|No)\b", text)
    return match.group(1) if match else None


def checkbox_groups(doc):
    """Return [(label_text, page, y, image_digest)] for lines that have a checkbox image beside them."""
    options = []
    for page_number, page in enumerate(doc):
        images = [i for i in page.get_image_info(hashes=True) if i["bbox"][2] - i["bbox"][0] < 20]
        lines = []
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                text = "".join(span["text"] for span in line["spans"]).strip()
                if text:
                    lines.append((text, line["bbox"]))
        for image in images:
            x0, y0, x1, y1 = image["bbox"]
            mid = (y0 + y1) / 2
            beside = [t for t, box in lines if box[0] >= x0 and box[1] <= mid <= box[3] and box[0] - x1 < 40]
            if beside:
                options.append((beside[0], page_number, y0, image["digest"].hex()))
    return sorted(options, key=lambda o: (o[1], o[2]))


def selected(options):
    """The chosen option is the one whose image differs from the rest of its group."""
    if len(options) < 2:
        return None
    digests = [o[3] for o in options]
    rare = [o for o in options if digests.count(o[3]) == 1]
    return rare[0][0] if len(rare) == 1 else None


def group_after(options, first_label, count):
    """Find a run of options starting at a given label, skipping earlier matches already used."""
    for index, option in enumerate(options):
        if option[0].startswith(first_label):
            return index, options[index:index + count]
    return None, []


def drawn_choice(doc, question):
    """The word beside the filled box on a question's row, for forms that draw their checkboxes."""
    for page in doc:
        words = page.get_text("words")
        rows = [line["bbox"] for block in page.get_text("dict")["blocks"] for line in block.get("lines", []) if re.search(question, "".join(s["text"] for s in line["spans"]), re.I)]
        if not rows:
            continue
        top, bottom = rows[0][1] - 2, rows[0][3] + 2
        for drawing in page.get_drawings():
            box = drawing["rect"]
            if drawing.get("fill") == (0.0, 0.0, 0.0) and 2 < box.width < 7 and 2 < box.height < 7 and top <= (box.y0 + box.y1) / 2 <= bottom:
                beside = [w for w in words if 0 < w[0] - box.x1 < 20 and w[1] <= (box.y0 + box.y1) / 2 <= w[3]]
                if beside:
                    return min(beside, key=lambda w: w[0])[4]
        return None
    return None


def marked_org_type(doc, text):
    """What kind of organization is marked, for every way the forms have shown it."""
    _, group = group_after(checkbox_groups(doc), "For Profit", 6)
    chosen = selected(group)
    symbol = re.findall(r"^\s*\uf0a4\s*(.+)$", text, re.M)
    if not chosen and len(symbol) == 1:
        chosen = symbol[0]
    if not chosen:
        for label in (r"For-profit Entity", r"Non-Profit 501\(c\) ?\(3\)", r"Non-Profit 501\(c\) ?\(4\)", r"Local Entity", r"University or College", r"Other \(please"):
            if drawn_choice(doc, r"^\s*" + label):
                chosen = re.sub(r"\\|\?", "", label).replace("For-profit", "For Profit")
                break
    chosen = re.sub(r"[\s-]", "", re.sub(r"(?i)^non[\s-]?profit", "", chosen or "")).lower()
    return next((label for key, label in ORG_TYPES if chosen and chosen.startswith(key.replace(" ", "").lower())), None)


def amounts_2018(doc):
    """FY2018-19 lists operations, capital and total side by side, so the column decides which is which."""
    for page in doc:
        words = page.get_text("words")
        start = [w[3] for w in words if w[4] == "Outlay"]
        if not start or "Operations" not in {w[4] for w in words}:
            continue
        row = [w for w in words if start[0] < w[1] < start[0] + 30 and re.fullmatch(r"\$?[\d,]+", w[4])]
        found = {"operating": 0, "capital": 0, "total": 0}
        for w in row:
            middle = (w[0] + w[2]) / 2 / page.rect.width
            found["operating" if middle < 0.36 else "capital" if middle < 0.66 else "total"] = int(re.sub(r"\D", "", w[4]) or 0)
        return found
    return {"operating": 0, "capital": 0, "total": 0}


Q = r"\n\s*\d{1,2}\.\s+"  # A numbered question on its own line.
AGENCY_CONTACTED = r"State Agency [Cc]ontacted\s*\?"


def parse_form(pdf_bytes):
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    text = "\n" + full_text(doc)
    q_amount = between(text, Q + r"Amount of (?:the )?Non-?recurring", Q + r"(?:Total Project Cost|Type, amount and percent)")
    q_total = between(text, Q + r"Total Project Cost", Q + r"(?:Has this project|Previous Year Funding)")
    q_match = between(text, Q + r"Type, amount and percent", Q + r"Total Project Cost") or q_total
    q_performance = between(text, Q + r"Program Performance", Q + r"(?:Is this project|The owner|Reques[to]+r Contact|List the owner)")
    q_lobbyist = between(text, Q + r"(?:Lobbyist Contact Information|If there is a registered lobbyist)", r"\Z")
    q_recipient = between(text, Q + r"Recipient Contact Information", Q + r"(?:Lobbyist|If there is a registered lobbyist)")

    purpose = between(q_performance, r"\b[a-g]\.\s+What (?:is the )?specific purpose or goal.*?\n", r"\n\s*[a-g]\.\s*What (?:are the )?activities")
    activities = between(q_performance, r"\b[a-g]\.\s+What (?:are the )?activities and services.*?\n", r"\n\s*[a-g]\.\s*(?:What (?:are the )?direct services|How will the funds)")
    direct = between(q_performance, r"\b[a-g]\.\s+What (?:are the )?direct services.*?\n", r"\n\s*[a-g]\.\s*Who is the target")
    population = between(q_performance, r"\b[a-g]\.\s+Who is the target population.*?\n", r"\n\s*[a-g]\.\s*What is the expected")
    outcome = between(q_performance, r"\b[a-g]\.\s+What is the expected benefit.*?(?:\n.*?measured\?)?\s*\n", r"\n\s*[a-g]\.\s*What are the suggested")

    org = re.search(r"a\. Organization:?[ \t]+(\S.{0,200}?)\n\s*b\. (?:Municipality|County)", q_recipient, re.S)
    county = re.search(r"b\. (?:Municipality and )?County:?[ \t]+(.+)", q_recipient)

    options = checkbox_groups(doc)
    first, federal_group = group_after(options, "Yes, Applied", 4)
    federal = selected(federal_group)
    state_group = options[first + 4:first + 8] if first is not None else []
    state_other = selected(state_group)

    if re.search(r"Amount Requested for Operations", q_amount):
        listed = amounts_2018(doc)
        operating, capital, state_ask = listed["operating"], listed["capital"], listed["total"]
    else:
        operating, capital = number(r"Operati(?:ng|ons)", q_amount), number(r"Fixed Capital Outlay", q_amount)
        state_ask = number(r"Total State Funds Requested", q_amount)
    state_ask = state_ask or operating + capital
    match = {k: number(p, q_match) for k, p in (("federal", r"Federal"), ("state", r"State \(excluding.*?\)"), ("local", r"Local"), ("other", r"Other"))}
    total_cost = number(r"Total Project Costs? for Fiscal Year \d{4}-\d{4}", q_total) or number(r"Requested State Funds\):", q_total)
    match_total = sum(match.values())

    # Forms that draw their boxes print both answers, so the text alone can't say which was chosen.
    boxes = bool(re.search(AGENCY_CONTACTED + r"\s+Yes\s+No\b", text))
    answer = (lambda pattern: {"Yes": "Yes", "No": "No"}.get(drawn_choice(doc, pattern))) if boxes else (lambda pattern: yes_no(pattern, text))
    agency = between(text, Q + r"State Agency to receive requested funds\s*:?", AGENCY_CONTACTED)
    if not agency:
        agency = between(text, r"b\.\s+If no, which is the most appropriate state agency.*?requested\?", Q + "Amount of") or ""
        agency = agency if agency.strip() else between(text, r"a\. If yes, which state agency\?", r"\n\s*b\.\s+If no")

    lobbyist = re.search(r"a\. Name:?[ \t]+(\S.*)", q_lobbyist)
    lobbyist = lobbyist.group(1).strip() if lobbyist else ""
    population_text, outcome_text = tidy(population), tidy(outcome)
    return {
        "organization": tidy(org.group(1)) if org else None,
        "county": tidy(county.group(1)) if county else None,
        "org_type": marked_org_type(doc, text),
        "agency": tidy(agency) or None,
        "agency_contacted": answer(AGENCY_CONTACTED),
        "operating": operating,
        "capital": capital,
        "state_request": state_ask,
        "match_total": match_total,
        "match_local": match["local"],
        "match_other": match["other"],
        "match_federal": match["federal"],
        "total_cost": total_cost,
        "prior_state_funding": answer(r"(?:Has this project previously received state funding|provided in a previous state budget for this activity)\?"),
        "future_funding": answer(r"Is future(?:-year)? funding likely to be requested\?"),
        "shovel_ready": yes_no(r'"shovel ready" \(i\.e permitted\)\?', text),
        "federal_assistance": federal,
        "other_state_assistance": state_other,
        "has_lobbyist": bool(lobbyist and not re.match(r"b\. Firm|none\b|n/?a\b|no lobbyist", lobbyist, re.I)),
        "states_number_served": bool(re.search(r"\b\d[\d,]*\+?\s+(?:\w+\s+){0,3}?" + SERVED_WORDS, population_text, re.I)),
        "numeric_outcome_target": bool(re.search(r"\d+(?:\.\d+)?\s?(?:%|percent)", outcome_text, re.I)),
        "names_measurement_method": bool(re.search(r"\b(survey|pre[- /]?(?:and )?post|assessment|tracked?|tracking|data collection|report(?:s|ing)?|metric|evaluat|measured? (?:by|through|using))\b", outcome_text, re.I)),
        "description": tidy(between(text, Q + r"Project/Program Description:?", Q + r"State Agency"))[:900],
        "purpose": tidy(purpose)[:500],
        "activities": tidy(activities)[:500],
        "direct_services": tidy(direct)[:400],
        "population": population_text[:500],
        "outcome": outcome_text[:700],
        "reader": READER,
    }


def is_read(form):
    """Whether a saved form was read by the current version of this reader."""
    return bool(form) and form.get("reader") == READER


def saved_forms(fiscal_year):
    path = DERIVED / f"fl_forms_{fiscal_year}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def unreadable_forms(fiscal_year):
    """Forms already tried that have no text, such as scans. They'd fail again, so they're left alone."""
    path = DERIVED / "fl_unreadable.json"
    listed = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return set(listed.get(f"{fiscal_year} reader {READER}", []))


def add_unreadable(fiscal_year, forms):
    path = DERIVED / "fl_unreadable.json"
    listed = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    listed[f"{fiscal_year} reader {READER}"] = sorted(unreadable_forms(fiscal_year) | set(forms))
    path.write_text(json.dumps(listed, indent=1), encoding="utf-8")


def finished_forms(fiscal_year):
    """Forms that don't need to be downloaded again."""
    return {form for form, saved in saved_forms(fiscal_year).items() if is_read(saved)} | unreadable_forms(fiscal_year)


def extract_year(fiscal_year, records, refresh=False):
    """Parse every downloaded form for a year and keep results in data/derived.

    The results file is what gets committed, so the automatic update job can use
    past forms without holding the original PDFs and their contact details.
    """
    DERIVED.mkdir(parents=True, exist_ok=True)
    path = DERIVED / f"fl_forms_{fiscal_year}.json"
    saved = saved_forms(fiscal_year)
    errors, skip = [], set() if refresh else finished_forms(fiscal_year)
    for record in records:
        form = record["form_number"]
        if form in skip:
            continue
        pdf = cache_path(record["source_url"], "florida_forms")
        if not pdf.exists():
            continue
        try:
            parsed = parse_form(pdf.read_bytes())
            if not parsed["description"] and not parsed["state_request"]:
                raise ValueError("no text could be read, so this is probably a scanned page")
            saved[form] = parsed
        except Exception as error:
            errors.append((form, str(error)))
    if errors:
        add_unreadable(fiscal_year, [form for form, _ in errors])
    for form in saved.values():
        # Older readings counted "None" as a lobbyist's name, so that answer is unknown until the form is read again.
        if not is_read(form):
            form["has_lobbyist"] = None
    # Written beside the old file and then swapped in, so a job that's cut off can't leave half a file.
    fresh = path.with_suffix(".tmp")
    fresh.write_text(json.dumps(saved, ensure_ascii=False, indent=0), encoding="utf-8")
    fresh.replace(path)
    return saved, errors


def digest_of(path):
    return hashlib.sha1(pathlib.Path(path).read_bytes()).hexdigest()
