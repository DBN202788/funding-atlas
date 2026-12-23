"""Checks how struck-out text is read in Florida's signed laws and Delaware's Grant-in-Aid acts, using made-up pages."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "pipeline" / "states")]
import delaware  # noqa: E402
import florida_budget  # noqa: E402
import florida_vetoes  # noqa: E402

pymupdf = florida_vetoes.pymupdf
failures = 0


def check(label, ok, detail=""):
    global failures
    failures += not ok
    print(("PASS " if ok else "FAIL ") + label + (f": {detail}" if detail and not ok else ""))


def make_pdf(lines, struck=()):
    """Each line is text, or a list of (x, text). struck holds the numbers of lines drawn through."""
    doc = pymupdf.open()
    page = doc.new_page()
    for n, line in enumerate(lines):
        for x, text in line if isinstance(line, list) else [(60, line)]:
            page.insert_text((x, 60 + n * 14), text, fontsize=9)
            if n in struck:
                page.draw_line((x, 57 + n * 14), (x + pymupdf.get_text_length(text, fontsize=9), 57 + n * 14), width=0.3)
    return doc.tobytes()


# Florida: the law and the budget cite the same projects, and the law strikes some out.
LINES = ["Kept Center (HF 1000) (SF 2001).......... 500,000", "Struck Center (SF 2002).......... 250,000", "Split Program (SF 2003).......... 100,000", "Split Program (SF 2003).......... 40,000",
         "From the funds in Specific Appropriation 5, $90,000 is provided for the Prose Project (Senate Form 2004).",
         "The balance of funds in Specific Appropriation 9 of chapter 2025-198, Laws of Florida, for the Old Fire Station (SF 2005) shall revert.",
         "The balance of funds in Specific Appropriation 9 of chapter 2025-198, Laws of Florida, is hereby reverted for the Pilot (SF 2006).",
         "The balance of funds provided for the Zoo Camp (SF 2008) in Specific Appropriation 1802A of Chapter 2025-198 shall revert."]
budget, law = make_pdf(LINES), florida_vetoes.read_law(make_pdf(LINES, struck=(1, 3, 4)))
items, _ = florida_budget.parse_budget(budget)
amounts = {form: [line["amount"] for line in item["lines"]] for form, item in items.items()}
check("reads each citation's amount and strike mark", law["2001"] == [[1, 500000, False]] and law["2002"] == [[1, 250000, True]] and [x[1:] for x in law["2003"]] == [[100000, False], [40000, True]], law)
check("reads a struck sentence with no amount of its own", law["2004"] == [[1, None, True]], law["2004"])
check("a law that matches the budget is used", florida_vetoes.problem_with(law, amounts) is None, florida_vetoes.problem_with(law, amounts))
check("a law with another amount isn't used", "2001" in florida_vetoes.problem_with(law, dict(amounts, **{"2001": [499999]})))
check("a law missing a project isn't used", "2999" in florida_vetoes.problem_with(law, dict(amounts, **{"2999": [5]})))
check("a law with nothing struck isn't used", "no struck text" in florida_vetoes.problem_with(florida_vetoes.read_law(budget), amounts))
check("an earlier year's request number is spotted", items["2005"]["lines"][0]["earlier"] is not None and items["2008"]["lines"][0]["earlier"] is not None and items["2006"]["lines"][0]["earlier"] is None and items["2001"]["lines"][0]["earlier"] is None)


def outcomes(vetoes, reason=None):
    names = {"2001": "Kept Center", "2002": "Struck Center", "2003": "Split Program", "2004": "Prose Project", "2005": "New Library Wing", "2006": "Pilot", "2007": "Never Cited"}
    records = [{"state": "FL", "fiscal_year": "FY2026-27", "form_number": k, "name": v, "status": "Requested"} for k, v in names.items()]
    saved = florida_budget.fetch, florida_vetoes.vetoes_for
    florida_budget.fetch, florida_vetoes.vetoes_for = lambda *a, **k: budget, lambda *a, **k: (vetoes, reason)
    try:
        reports = florida_budget.link(records)
    finally:
        florida_budget.fetch, florida_vetoes.vetoes_for = saved
    return {r["form_number"]: r for r in records}, reports[0]


struck = {form: {str(i): line[0] for i, line in enumerate(lines) if line[2]} for form, lines in law.items() if any(line[2] for line in lines)}
done, report = outcomes({"chapter": "2026-232", "url": "https://laws.flrules.org/2026/232", "struck": struck})
pick = lambda form: tuple(done[form].get(k) for k in ("status", "appropriated", "vetoed_amount"))
check("a kept project is funded", pick("2001") == ("Funded", 500000, None), pick("2001"))
check("a struck project is vetoed, with no money left", pick("2002") == ("Vetoed by Governor", 0, 250000) and "chapter 2026-232, p. 1" in done["2002"]["evidence"], done["2002"])
check("a project vetoed in part keeps the rest", pick("2003") == ("Funded", 100000, 40000) and "vetoed $40,000 of it" in done["2003"]["evidence"], done["2003"])
check("a vetoed project with no printed amount says so", pick("2004") == ("Vetoed by Governor", 0, None), pick("2004"))
check("last year's number isn't linked to a new project", pick("2005")[0] == "No budget citation found" and report["earlier_year_numbers"] == ["2005"], pick("2005"))
check("an uncited request stays uncited", pick("2007")[0] == "No budget citation found")
check("the report counts vetoes", (report["vetoed"], report["partly_vetoed"], report["vetoed_amount"], report["veto_check"]) == (2, 1, 290000, "applied"), report)
done, report = outcomes(None, "the signed law isn't published yet")
check("without the law, nothing is called funded or vetoed", {r["status"] for r in done.values()} == {"In enrolled budget (veto check pending)", "No budget citation found"} and "isn't published yet" in report["new_budget"], report)

# Delaware: amounts split into pieces, page footers, and introductions that name the recipient.
word = lambda x0, x1, text: (x0, 100, x1, 110, text, 0, 0, 0)
joined = lambda *words: [w[4] for w in delaware.join_split_amounts(list(words))]
check("joins an amount printed in pieces", joined(word(525, 547, "10,10"), word(545, 568, "9,451")) == ["10,109,451"] and joined(word(537, 547, "35"), word(545, 568, "4,732")) == ["354,732"])
check("keeps two whole amounts apart", joined(word(500, 535, "5,005"), word(536, 570, "20,000")) == ["5,005", "20,000"] and joined(word(100, 120, "10,10"), word(119, 140, "9,451")) == ["10,10", "9,451"])
check("knows a page total from a recipient", all(delaware.FOOTER.match(x) for x in ("Totals", "STATE TOTAL", "One Times Total")) and not delaware.FOOTER.match("Total Health Center"))
act = make_pdf([[(100, "Section 1. Funds are appropriated in the following amounts:")], [(100, "100 Black Men of Delaware"), (520, "$ 5,000")], [(100, "Totals"), (520, "5,000")],
                [(100, "Funds are appropriated to the Mayor and Council of Wilmington, the following sums to be used for:")], [(100, "(i) the prevention of fires"), (520, "7,000")], [(100, "Old amount"), (520, "9,000")]], struck=(5,))
items, _, _ = delaware.parse_act(act)
check("reads recipients and skips totals and struck lines", [(i["name"], i["amount"]) for i in items] == [("100 Black Men of Delaware", 5000), ("(i) the prevention of fires", 7000)], items)
check("credits lettered lines to the recipient named above them", delaware.clean_name(items[1]["name"], "Another Fire Co.", items[1]["under"]).endswith("Wilmington: prevention of fires"), items[1])
report = delaware.reconcile([{"section": n, "amount": 10} for n in (1, 2, 3, 4)], {1: 10, 2: 10, 3: 10, 4: 10}, 40, "FY2024")
short = delaware.reconcile([{"section": n, "amount": 10} for n in (1, 2, 3, 4)], {1: 10, 2: 10, 3: 9, 4: 10}, 39, "FY2024")
check("an act that doesn't match its totals is held back", report["ok"] and not short["ok"])

print(f"{failures} failed" if failures else "All budget mark checks passed.")
sys.exit(1 if failures else 0)
