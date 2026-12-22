"""Links filings of the same request, so its requested amount is counted once in totals.

Two legislators often file the same project. Each filing stays as its own record, because both were
filed, but totals should count the money once. A repeat has the same state, year, name and amount.
`counted_in` on a record names the record that carries its amount:
  {"id": other record, "kind": "repeat" or "part", "budgeted": the money that record shows for it}
Louisiana sets "part" itself, for a request that asks for one piece of a larger request.
"""
import re
from collections import defaultdict

CORPORATE = re.compile(r"\b(inc|incorporated|llc|corp|corporation)\b")


def same_name(text):
    text = re.sub(r"[^a-z0-9]+", " ", (text or "").lower().replace("'", "").replace("’", ""))
    return re.sub(r"\s+", " ", CORPORATE.sub(" ", text)).strip()


def link(records):
    """Adds `counted_in` to every record (None for most). Returns how many repeats were found by state."""
    groups = defaultdict(list)
    for record in records:
        record.setdefault("counted_in", None)
        if record.get("requested") and not record["counted_in"]:
            groups[(record["state"], record["fiscal_year"], same_name(record["name"]), record["requested"])].append(record)
    found = defaultdict(int)
    for (state, *_), filings in groups.items():
        organizations = {same_name(r["organization"]) for r in filings if r.get("organization")}
        with_money = [r for r in filings if r.get("appropriated") or r.get("vetoed_amount")]
        # Different recipients, or two separate budget lines, mean these are different requests.
        if len(filings) < 2 or len(organizations) > 1 or len(with_money) > 1:
            continue
        main = with_money[0] if with_money else min(filings, key=lambda r: (len(r["id"]), r["id"]))
        for record in filings:
            if record is not main:
                record["counted_in"] = {"id": main["id"], "kind": "repeat", "budgeted": None}
                found[state] += 1
    return dict(found)
