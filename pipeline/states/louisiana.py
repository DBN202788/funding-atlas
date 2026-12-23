"""Louisiana adapter: NGO funding requests and the acts that fund them.

Request pages list board members' and officers' names and addresses. Those pages
are read in memory and never saved. Only the fields in KEEP_FIELDS are extracted,
so anything personal is left out by design, not removed afterward.

legis.la.gov doesn't resolve from every machine, so requests are stored in
data/derived and the public acts in data/raw/louisiana_acts. A machine that can't
reach the site can still rebuild from those saved copies.
"""
import datetime
import html as html_lib
import json
import pathlib
import re
import urllib.request

import louisiana_acts
from fetch import USER_AGENT, fetch
from repeats import same_name
from tagging import categorize

ROOT = pathlib.Path(__file__).resolve().parents[2]
DERIVED = ROOT / "data" / "derived"
BASE = "https://www.legis.la.gov/legis"
REQUEST_DELAY_SECONDS = 3
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)")

# Page field id -> saved name. Officers, incorporators, addresses, contacts, tax IDs and
# the state-official relationship answers are deliberately absent.
KEEP_FIELDS = {
    "LabelVEntityName": "name",
    "LabelVEntityType": "entity_type",
    "LabelVRequestAmount": "amount",
    "LabelVRequestType": "request_type",
    "LabelVSOSStanding": "good_standing",
    "LabelVProjectSummary": "summary",
    "LabelVBudgetSalary": "budget_salaries",
    "LabelVBudgetProfServ": "budget_professional",
    "LabelVBudgetContracts": "budget_contracts",
    "LabelVBudgetAcq": "budget_acquisitions",
    "LabelVBudgetRepairs": "budget_repairs",
    "LabelVBudgetOpServices": "budget_operating",
    "LabelVBudgetOther": "budget_other",
    "LabelVAuditIssues": "audit_issues",
    "LabelVPublicPurpose": "purpose",
    "LabelVGoalsAndObjectives": "goals",
    "LabelVTimeEstimate": "time_estimate",
}
MONEY_FIELDS = {"amount", "budget_salaries", "budget_professional", "budget_contracts", "budget_acquisitions", "budget_repairs", "budget_operating", "budget_other"}
TEXT_LIMITS = {"summary": 900, "purpose": 500, "goals": 700, "time_estimate": 120}

# Budget bills to read for each session. A new session needs its supplemental bill added.
SESSION_BILLS = {"26RS": ["HB1", "HB2", "HB312", "HB313", "HB314", "HB3"]}
MAIN_BILLS = ["HB1", "HB2"]  # The main and capital budgets carry these numbers every year.


def session_label(session):
    return f"20{session[:2]} Regular Session"


def sessions(today=None):
    today = today or datetime.date.today()
    return [f"{str(y)[2:]}RS" for y in range(2026, today.year + 2)]


def directory_url(session):
    return f"{BASE}/NGO/NgoSearch.aspx?s={session}"


def request_url(ngo_id):
    return f"{BASE}/NGO/NgoDoc.aspx?NgoId={ngo_id}&search=ALL"


def parse_directory(page):
    """Return [(ngo_id, listed_name)] from a session's directory page."""
    rows = []
    for ngo_id, name in re.findall(r'href="NgoDoc\.aspx\?NgoId=(\d+)[^"]*"[^>]*>(.*?)</a>', page, re.S):
        rows.append((ngo_id, re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", name))).strip()))
    return rows


def clean_text(value):
    value = re.sub(r"<br\s*/?>", " ", value, flags=re.I)
    value = html_lib.unescape(re.sub(r"<[^>]+>", " ", value))
    value = PHONE.sub("[phone removed]", EMAIL.sub("[email removed]", value))
    return re.sub(r"\s+", " ", value).strip()


def parse_request(page):
    """Extract only the kept fields from a request page."""
    result = {}
    for field_id, name in KEEP_FIELDS.items():
        match = re.search(rf'<span[^>]*id="[^"]*{field_id}"[^>]*>(.*?)</span>', page, re.S)
        text = clean_text(match.group(1)) if match else ""
        if name in MONEY_FIELDS:
            digits = re.sub(r"[^\d.]", "", text)
            result[name] = int(float(digits)) if digits else None
        else:
            result[name] = text[:TEXT_LIMITS[name]] if name in TEXT_LIMITS else text
    return result


def requests_path(session):
    return DERIVED / f"la_requests_{session}.json"


def load_requests(session):
    path = requests_path(session)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def update_requests(session, refresh_all=False):
    """Read any request not already saved. Returns (saved, directory_rows, failures)."""
    import time

    rows = parse_directory(fetch(directory_url(session), "louisiana", refresh=True).decode("utf-8", "replace"))
    saved = load_requests(session)
    failures = []
    for ngo_id, listed in rows:
        if ngo_id in saved and not refresh_all:
            continue
        try:
            # Read into memory only. This page must not reach data/raw.
            request = urllib.request.Request(request_url(ngo_id), headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                page = response.read().decode("utf-8", "replace")
            record = parse_request(page)
            record["listed_name"] = listed
            if not record["name"] or record["amount"] is None:
                failures.append((ngo_id, "missing name or amount"))
            saved[ngo_id] = record
        except Exception as error:
            failures.append((ngo_id, str(error)))
        time.sleep(REQUEST_DELAY_SECONDS)
    if rows:
        DERIVED.mkdir(parents=True, exist_ok=True)
        requests_path(session).write_text(json.dumps(saved, ensure_ascii=False, indent=0), encoding="utf-8")
    return saved, rows, failures


def bill_url(session, bill):
    return f"{BASE}/BillInfo.aspx?s={session}&b={bill}&sbi=y"


def bill_documents(page):
    """Find the signed act and veto message links on a bill's page."""
    documents = {}
    for href, text in re.findall(r'<a[^>]+href="([^"]*ViewDocument[^"]*)"[^>]*>(.*?)</a>', page, re.S):
        label = re.sub(r"\s+", " ", html_lib.unescape(re.sub(r"<[^>]+>", " ", text))).strip()
        url = BASE + "/" + html_lib.unescape(href).lstrip("./")
        act = re.match(r"\w+ Act (\d+)$", label)
        if act:
            documents["act"] = (url, act.group(1))
        elif label.endswith("Veto Message"):
            documents["veto"] = (url, None)
    return documents


def update_acts(session):
    """Save each bill's signed act and veto message, which are public documents."""
    found = {}
    for bill in SESSION_BILLS.get(session, MAIN_BILLS):
        try:
            page = fetch(bill_url(session, bill), "louisiana_bills", refresh=True).decode("utf-8", "replace")
            documents = bill_documents(page)
            for kind, (url, number) in documents.items():
                fetch(url, "louisiana_acts")
            found[bill] = {k: {"url": u, "number": n} for k, (u, n) in documents.items()}
        except Exception as error:
            found[bill] = {"error": str(error)}
    DERIVED.mkdir(parents=True, exist_ok=True)
    (DERIVED / f"la_acts_{session}.json").write_text(json.dumps(found, indent=1), encoding="utf-8")
    return found


TYPE_LABEL = {
    "Non-Profit Corporation": "Nonprofit corporation (from form)",
    "Non-Profit Religious Corp.": "Nonprofit religious corporation (from form)",
    "Limited Liability Company": "Limited liability company (from form)",
    "Association": "Association (from form)",
    "Corporation": "Corporation (from form)",
}
STATUS_FUNDED = "Appropriated (name match)"
STATUS_POSSIBLE = "Possible match, check source"
STATUS_NONE = "No appropriation found by name"
STATUS_VETOED = "Vetoed by Governor"
STATUS_WAITING = "Requested (budget not yet checked)"


def entry_wording(entry):
    """The act's own words, without the repeated funding-source opening."""
    text = re.sub(r"^Payable out of .*?(?=\bto\s|\bthe city\b|\bthe town\b|\bthe village\b|\bfor\s)", "", entry["text"])
    return text.strip()[:220]


def is_shared(entry):
    """A line split among several recipients can't be credited in full to any one of them."""
    return bool(re.search(r"\bpro rata\b|\bthe following\b", entry["text"], re.I))


# Words that describe almost any project, so they can't show which request a line is for.
GENERIC_WORDS = set("planning construction acquisition renovation renovations project projects phase facility facilities improvements improvement purchase building program programs expenses operating services service center new louisiana orleans city parish community development support state equipment upgrades funding fund office".split())
UNSURE = "The act doesn't say which of this organization's requests the money is for."


def words_of(text):
    return {w[:-1] if len(w) > 4 and w.endswith("s") else w for w in louisiana_acts.normalize(text).split() if len(w) > 2 and w not in louisiana_acts.STOP_TOKENS}


def request_for_line(entry, rivals):
    """Which of an organization's requests a budget line is for: (ngo_id, reason), or (None, "") if the act doesn't show it."""
    if len(rivals) == 1:
        return next(iter(rivals)), "only"
    names = set().union(*(words_of(f"{r.get('name')} {r.get('listed_name')}") for r in rivals.values()))
    line_words = words_of(entry_wording(entry)) - names - {w[:-1] if w.endswith("s") else w for w in GENERIC_WORDS} - GENERIC_WORDS
    texts = {i: words_of(" ".join(str(r.get(k) or "") for k in ("summary", "purpose", "goals"))) for i, r in rivals.items()}
    shared_by_all = set.intersection(*texts.values())
    capital = entry["bill"] in louisiana_acts.CAPITAL_BILLS
    scores = {}
    for ngo_id, request in rivals.items():
        amount = request.get("amount") == entry["amount"]
        wording = len(line_words & (texts[ngo_id] - shared_by_all))
        kind = 0.5 if capital == ("Capital" in (request.get("request_type") or "")) else 0
        scores[ngo_id] = (3 * amount + wording + kind, amount, wording)
    ranked = sorted(scores.items(), key=lambda kv: -kv[1][0])
    best, runner_up = ranked[0], ranked[1]
    # The type of budget alone isn't enough to tell two requests apart.
    if not (best[1][1] or best[1][2]) or best[1][0] <= runner_up[1][0]:
        return None, ""
    return best[0], "amount" if best[1][1] else "wording"


def assign_lines(usable, matches, counted_in, decided=None):
    """Credit each budget line to one request. Returns {line key: (ngo_id, reason)}."""
    claims = {}
    for ngo_id in usable:
        if ngo_id not in counted_in:
            for entry in matches[ngo_id]["confirmed"]:
                claims.setdefault((entry["bill"], entry["page"], entry["start"]), (entry, {}))[1][ngo_id] = usable[ngo_id]
    assigned = {key: request_for_line(entry, rivals) for key, (entry, rivals) in claims.items()}
    for (bill, page, start), (entry, rivals) in claims.items():
        choice = (decided or {}).get(f"{bill} p. {page} line {start}", {}).get("request")
        if choice in rivals:
            assigned[(bill, page, start)] = (choice, "read by hand")
    settled = {ngo_id for ngo_id, _ in assigned.values() if ngo_id}
    for key, (entry, rivals) in claims.items():
        if assigned[key][0] is None:
            # Kept on one request so the money still counts once. Prefer one that has no line of its own.
            waiting = [i for i in rivals if i not in settled] or list(rivals)
            assigned[key] = (max(waiting, key=lambda i: (rivals[i].get("amount") or 0, i)), "unsure")
    return assigned


def find_counted_in(usable, review):
    """Requests whose amount is already inside another one: written in la_review.json, or filed twice."""
    found = {child: {"parent": parent, "kind": "part"} for child, parent in review.get("part_of", {}).items() if child in usable and parent in usable}
    first = {}
    for ngo_id in sorted(usable, key=int):
        request = usable[ngo_id]
        key = (same_name(request.get("listed_name") or request.get("name")), request.get("amount"))
        if ngo_id in found or not request.get("amount"):
            continue
        if key in first:
            found[ngo_id] = {"parent": first[key], "kind": "repeat"}
        else:
            first[key] = ngo_id
    return found


def build_records(session, requests, entries, review):
    """Create one record per request, counting each budget line only once. entries is None before the acts are read."""
    waiting = entries is None
    entries = entries or []
    excluded = {k.lower(): v for k, v in review.get("exclude_requests", {}).items()}
    downgrade = {k.lower(): v for k, v in review.get("downgrade_to_possible", {}).items()}
    usable = {k: r for k, r in requests.items() if (r.get("name") or "").strip().lower() not in excluded}
    matches = louisiana_acts.match_requests(usable, entries)
    same = review.get("same_organization", {})
    for ngo_id in set(same) & set(matches):
        # Only the line that was read counts. A similar name on another line can be a different organization.
        chosen = [e for e in matches[ngo_id]["possible"] if f"{e['bill']} p. {e['page']} line {e['start']}" == same[ngo_id]["line"]]
        if chosen:
            matches[ngo_id] = {"confirmed": matches[ngo_id]["confirmed"] + chosen, "possible": []}
    for ngo_id, line in ({} if waiting else review.get("table_lines", {})).items():
        entry = louisiana_acts.table_entry(usable[ngo_id].get("name"), line, session) if ngo_id in usable else None
        if entry:
            matches[ngo_id]["confirmed"].append(entry)
    decided = review.get("line_for", {})
    mentions = {} if waiting else louisiana_acts.text_mentions(usable, matches, session)
    counted_in = find_counted_in(usable, review)
    assigned = assign_lines(usable, matches, counted_in, decided)
    records, details = [], {}
    for ngo_id, request in sorted(usable.items(), key=lambda kv: -(kv[1].get("amount") or 0)):
        found = matches[ngo_id]
        confirmed, possible = found["confirmed"], found["possible"]
        note = ""
        if (request.get("name") or "").strip().lower() in downgrade:
            note = downgrade[request["name"].strip().lower()]
            possible, confirmed = confirmed + possible, []

        inside = counted_in.get(ngo_id)
        budgeted, vetoed, lines, own, others, shared, unsure = 0, 0, [], [], [], False, False
        for entry in confirmed:
            line_shared = is_shared(entry)
            holder, reason = assigned.get((entry["bill"], entry["page"], entry["start"]), (None, ""))
            if inside:
                # The money is counted on the main request. For one piece of it, show only the matching line.
                mine = inside["kind"] == "repeat" or entry["amount"] == request.get("amount")
            else:
                mine = holder == ngo_id
            if line_shared:
                shared = True
            line = {
                "act": louisiana_acts.BILL_LABEL[entry["bill"]], "page": entry["page"], "lines": f"{entry['start']}-{entry['end']}" if entry["end"] != entry["start"] else str(entry["start"]),
                "amount": entry["amount"], "for": holder, "why": reason,
                "vetoed": entry["fully_vetoed"], "shared": line_shared, "wording": entry_wording(entry), "url": entry["act_url"],
            }
            lines.append(line)
            (own if mine else others).append((entry, line))
            if mine:
                unsure = unsure or reason == "unsure"
                if not line_shared:
                    budgeted += 0 if entry["fully_vetoed"] else entry["amount"]
                    vetoed += entry.get("vetoed_amount") or 0
        all_vetoed = bool(confirmed) and all(e["fully_vetoed"] for e, _ in own or others)
        open_lines = any(line["why"] == "unsure" for _, line in others)
        cite = lambda pairs: "; ".join(f"{x['act']} p. {x['page']}, {'lines' if '-' in x['lines'] else 'line'} {x['lines']}: \"{x['wording'][:90]}\"{' (vetoed)' if x['vetoed'] else ''}" for _, x in pairs[:4])

        if waiting:
            status, evidence = STATUS_WAITING, f"Filed for the {session_label(session)}. This session's budget acts haven't been read yet, so the outcome isn't known here."
        elif own and all_vetoed:
            status, evidence = STATUS_VETOED, f"Organization named in {cite(own)}. Removed by the Governor's veto letter."
        elif own:
            status, evidence = STATUS_FUNDED, f"Organization named in {cite(own)}."
            if any(x["vetoed"] for _, x in own):
                evidence += " Some of its lines were vetoed."
        elif others and open_lines and all_vetoed:
            status, evidence = STATUS_VETOED, f"Every line naming this organization was vetoed: {cite(others)}. {UNSURE}"
        elif others and open_lines:
            status, evidence = STATUS_POSSIBLE, f"The act names this organization in {cite([p for p in others if p[1]['why'] == 'unsure'])}. {UNSURE} The amounts are counted on another of its requests."
        elif others:
            status, evidence = STATUS_NONE, f"The acts name this organization, but the lines fit its other requests: {cite(others)}."
        elif possible:
            near = "; ".join(f"{louisiana_acts.BILL_LABEL[e['bill']]} p. {e['page']}: \"{entry_wording(e)[:90]}\"" for e in possible[:3])
            status, evidence = STATUS_POSSIBLE, f"Similar name, but not an exact match: {near}. {note}".strip()
        elif mentions.get(ngo_id):
            status, evidence = STATUS_POSSIBLE, "Name appears in the act's text outside a standard funding line: " + "; ".join(mentions[ngo_id][:3]) + ". Read the act to see what it says."
        else:
            status, evidence = STATUS_NONE, "The organization's name wasn't found in Act 3, Act 4 or Act 961. It could still be funded under other wording."
        if shared:
            evidence += " At least one line is shared among several recipients, so its amount isn't credited here."
        if confirmed and ngo_id in same:
            evidence += " " + same[ngo_id]["why"]
        evidence += "".join(f" {choice['why']}" for choice in decided.values() if own and choice["request"] == ngo_id)
        if unsure and own:
            evidence += " " + UNSURE
        link = None
        if inside:
            link = {"id": f"LA-{session}-{inside['parent']}", "kind": inside["kind"], "budgeted": budgeted or None}
            evidence += f" This money is counted on request {inside['parent']}." if own else ""
            budgeted, vetoed = 0, 0

        name = (request.get("listed_name") or request.get("name")).replace("¿", "")  # A misprinted character on the site.
        records.append({
            "id": f"LA-{session}-{ngo_id}",
            "state": "LA",
            "program": "NGO Funding Request",
            "fiscal_year": session_label(session),
            "name": name,
            "organization": (request.get("name") or "").replace("¿", "") or None,
            "group": request.get("request_type"),
            "category": categorize(name, request.get("summary"), request.get("purpose")),
            "recipient_type": TYPE_LABEL.get(request.get("entity_type"), "Other (from form)"),
            "sponsor": None,
            "requested": request.get("amount"),
            "appropriated": 0 if status == STATUS_VETOED else budgeted or None,
            "vetoed_amount": vetoed or None,
            "status": status,
            "form_number": ngo_id,
            "search_text": (request.get("summary") or "")[:300],
            "match_method": "Organization name",
            "evidence": evidence,
            "source_url": request_url(ngo_id),
            "budget_url": (own or others)[0][0]["act_url"] if own or others else None,
            "veto_url": next((e["veto_url"] for e, _ in own or others if e["fully_vetoed"]), None),
            "counted_in": link,
            "unsure": unsure and not inside,
        })
        details[ngo_id] = {k: request.get(k) for k in ("entity_type", "request_type", "good_standing", "audit_issues", "summary", "purpose", "goals", "time_estimate", "budget_salaries", "budget_professional", "budget_contracts", "budget_acquisitions", "budget_repairs", "budget_operating", "budget_other")}
        details[ngo_id]["budget_lines"] = lines
    return records, details, excluded


def acts_signed(session):
    path = DERIVED / f"la_acts_{session}.json"
    found = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return [f"Act {bill['act']['number']}" for bill in found.values() if bill.get("act")]


def collect(refresh=False):
    """Refresh saved requests and acts where possible, then match them."""
    records, reports = [], []
    review_path = ROOT / "data" / "manual" / "la_review.json"
    review = json.loads(review_path.read_text(encoding="utf-8")) if review_path.exists() else {}
    global LA_DETAILS
    LA_DETAILS = {}
    for session in sessions():
        known = bool(load_requests(session)) or session in SESSION_BILLS
        if not known and not refresh:
            continue
        report = {"state": "LA", "fiscal_year": session_label(session), "source": directory_url(session)}
        listed = None
        if refresh:
            try:
                saved, rows, failures = update_requests(session)
                if not rows and not saved:
                    continue  # This session's directory doesn't exist yet.
                listed = len(rows)
                report["failures"] = failures[:10]
                update_acts(session)
            except Exception as error:
                if session not in SESSION_BILLS:
                    continue
                report["refresh_problem"] = str(error)
        requests = load_requests(session)
        if not requests:
            report.update(status="unreachable", reason=report.get("refresh_problem", "No saved requests yet"))
            reports.append(report)
            continue
        if session in SESSION_BILLS:
            entries, act_report = louisiana_acts.load_all_entries(session)
        else:
            # Requests are filed months before the budget passes, so they're shown without an outcome until then.
            entries, act_report = None, {}
            signed = acts_signed(session)
            if signed:
                report["new_budget"] = f"Louisiana's {session_label(session)} budget acts are signed ({', '.join(signed)}). Add them to SESSION_BILLS so requests get outcomes."
        session_records, details, excluded = build_records(session, requests, entries, review)
        records += session_records
        LA_DETAILS[session] = details
        counts = {}
        for record in session_records:
            counts[record["status"]] = counts.get(record["status"], 0) + 1
        report.update(status="published", records=len(session_records), listed=listed or len(requests), excluded=len(requests) - len(session_records), outcomes=counts, acts=act_report)
        reports.append(report)
    return records, reports


LA_DETAILS = {}
