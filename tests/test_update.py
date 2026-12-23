"""Tests for the update safety logic and form parsing. Run: python -I tests/test_update.py"""
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "pipeline" / "states")]

import compare  # noqa: E402
import florida_forms as ff  # noqa: E402
import update  # noqa: E402

failures = 0


def check(label, passed):
    global failures
    print(("PASS " if passed else "FAIL ") + label)
    failures += 0 if passed else 1


before = {str(i): {"name": f"r{i}", "requested": 1, "budgeted": 1, "status": "Funded"} for i in range(1000)}

# A new application is detected.
after = dict(before, new1={"name": "new", "requested": 5, "budgeted": None, "status": "Requested"})
diff = update.compare_snapshots(before, after)
check("detects a new application", diff["new"] == ["new1"] and not diff["removed"])
check("a new application doesn't block publishing", not update.safety_problems(before, diff, []))

# A status change, such as a veto, is detected.
after = dict(before)
after["5"] = {"name": "r5", "requested": 1, "budgeted": 0, "status": "Vetoed by Governor"}
check("detects a changed outcome", update.compare_snapshots(before, after)["changed"] == ["5"])

# A broken parser or site that loses data must not publish.
after = {k: v for k, v in before.items() if int(k) >= 500}
diff = update.compare_snapshots(before, after)
check("losing half the records blocks publishing", bool(update.safety_problems(before, diff, [])))
after = {k: v for k, v in before.items() if int(k) >= 5}
diff = update.compare_snapshots(before, after)
check("a few removed records don't block publishing", not update.safety_problems(before, diff, []))

# A failed state blocks publishing.
diff = update.compare_snapshots(before, before)
check("a failed year blocks publishing", bool(update.safety_problems(before, diff, [{"status": "error", "state": "FL", "fiscal_year": "FY2030-31", "reason": "x"}])))

# Contact details are scrubbed from free text.
text = ff.scrub("Call (772) 555-0100 or 772-555-0100 or write jo.doe@example.org about 1,200 youth")
check("scrubs phones and emails", "555" not in text and "example.org" not in text and "1,200 youth" in text)

# Checkbox reading.
options = [("A", 0, 1, "x"), ("B", 0, 2, "y"), ("C", 0, 3, "x"), ("D", 0, 4, "x")]
check("finds the marked checkbox", ff.selected(options) == "B")
check("no mark returns nothing", ff.selected([("A", 0, 1, "x"), ("B", 0, 2, "x")]) is None)

# Comparison.
forms = {str(i): {"match_total": 10 if i < 15 else 0, "total_cost": 100, "org_type": "Nonprofit 501(c)(3)"} for i in range(40)}
records = [{"fiscal_year": "FY", "form_number": str(i), "status": "Funded" if i < 20 else "No budget citation found"} for i in range(40)]
result = compare.compare(records, forms, "FY")
match = next(f for f in result["all"]["features"] if f["key"] == "has_match")
check("comparison counts groups correctly", result["all"]["counts"] == {"funded": 20, "vetoed": 0, "uncited": 20} and match["funded"] == 75 and match["uncited"] == 0)
check("comparison hides percentages for tiny groups", match["vetoed"] is None)

# A form whose lobbyist answer isn't known yet is left out of that comparison, not counted as "no lobbyist".
known = {str(i): {"has_lobbyist": None if i % 2 else i < 20} for i in range(40)}
lobbyist = next(f for f in compare.compare(records, known, "FY")["all"]["features"] if f["key"] == "has_lobbyist")
check("unknown lobbyist answers aren't counted", (lobbyist["with_n"], lobbyist["without_n"]) == (10, 10))

# Earlier years count what was in the budget lawmakers passed, vetoed or not, so every year is measured the same way.
older = [{"state": "FL", "fiscal_year": y, "form_number": str(i), "status": s if i < 20 else "No budget citation found"} for y, s in (("FY2024-25", "In enrolled budget (veto check pending)"), ("FY2026-27", "Vetoed by Governor")) for i in range(40)]
yearly = compare.by_year(older, {"FY2024-25": forms, "FY2026-27": forms})
check("every year is compared the same way", [(y["fiscal_year"], y["nonprofit"]["in_budget"], y["all"]["features"][0]["rate_with"]) for y in yearly] == [("FY2024-25", 20, 100), ("FY2026-27", 20, 100)])
check("a year with no outcomes is left out", compare.by_year([dict(r, status="Requested") for r in older], {"FY2024-25": forms}) == [])


# The form's questions move and change wording almost every year. Each layout below is a made-up form in that year's style.
def make_pdf(lines, marks=()):
    doc = ff.pymupdf.open()
    page = doc.new_page()
    for n, line in enumerate(lines):
        for x, text in line if isinstance(line, list) else [(40, line)]:
            page.insert_text((x, 40 + n * 14), text, fontsize=9)
    for x, n in marks:
        page.draw_rect(ff.pymupdf.Rect(x, 33 + n * 14, x + 4, 37 + n * 14), color=None, fill=(0, 0, 0))
    return doc.tobytes()


ANSWERS = ["{0}a. What {1}specific purpose or goal will be achieved by the funds requested?", "Steady support.", "b. What {2}activities and services will be provided to meet the intended purpose of these funds?", "Weekly mentoring.",
           "{3}. What {2}direct services will be provided to citizens by the appropriation project?", "Mentoring.", "{4}. Who is the target population served by this project? How many individuals are expected to be served?", "60 students in Tampa.",
           "{5}. What is the expected benefit or outcome of this project? What is the methodology by which this outcome will", "be measured?", "80% improve, measured by survey.", "{6}. What are the suggested penalties that the contracting agency may consider?", "None."]


def answers(the=False, spending=False):
    letters = "defg" if spending else "cdef"
    lines = [a.format("", "is the " if the else "", "are the " if the else "", *letters) for a in ANSWERS]
    return lines[:4] + (["c. How will the funds be expended?", "Salaries 100"] if spending else []) + lines[4:]


contacts = lambda first, lobbyist: [f"{first}. Recipient Contact Information", "a. Organization  Example Youth Center", "b. Municipality and County  Orange", "c. Organization Type", f"{first + 1}. Lobbyist Contact Information", f"a. Name  {lobbyist}", "b. Firm Name"]
current = lambda first, lobbyist, performance=14: ["1. Project Title  Mentoring", "4. Project/Program Description", "Mentors for students.", "5. State Agency to receive requested funds  Department of Education", "State Agency contacted?  Yes",
    "6. Amount of the Nonrecurring Request for Fiscal Year 2026-2027", "Operations  100,000", "Fixed Capital Outlay  0", "Total State Funds Requested  100,000", "7. Total Project Cost for Fiscal Year 2026-2027 (including matching funds)", "Federal  0  0%", "Local  25,000  20%", "Other  0  0%",
    "Total Project Costs for Fiscal Year 2026-2027  125,000  100%", "8. Has this project previously received state funding?  No", "9. Is future funding likely to be requested?  Yes", f"{performance}. Program Performance", *answers(), f"{first - 1}. Requestor Contact Information", "a. First Name  Pat", *contacts(first, lobbyist)]
form = ff.parse_form(make_pdf(current(16, "Sam Example")))
check("reads a current form", (form["organization"], form["agency"], form["agency_contacted"], form["state_request"], form["match_local"], form["total_cost"], form["prior_state_funding"], form["future_funding"], form["has_lobbyist"]) == ("Example Youth Center", "Department of Education", "Yes", 100000, 25000, 125000, "No", "Yes", True))
check("reads the program answers", (form["description"], form["purpose"], form["activities"], form["direct_services"], form["population"], form["outcome"]) == ("Mentors for students.", "Steady support.", "Weekly mentoring.", "Mentoring.", "60 students in Tampa.", "80% improve, measured by survey."))
check("never keeps contact names", "Pat" not in str(form) and "Sam" not in str(form))
form = ff.parse_form(make_pdf(current(23, "None", 18)))
check("reads forms with extra questions", form["organization"] == "Example Youth Center" and form["outcome"].startswith("80%"))
check('"None" isn\'t a lobbyist', form["has_lobbyist"] is False and not ff.parse_form(make_pdf(current(16, "N/A")))["has_lobbyist"] and ff.parse_form(make_pdf(current(16, "Nona Example")))["has_lobbyist"])

old = ["1. Title of Project: Mentoring", "4. Project/Program Description:", "Mentors for students.", "5. State Agency Contacted? No", "a. If yes, which state agency?", "b. If no, which is the most appropriate state agency to place an appropriation for the issue being requested?", "Department of Education",
       "6. Amount of Non-recurring Requested for fiscal year 2018-19:", [(66, "Amount Requested for Operations"), (264, "Amount Requested for"), (453, "Total Amount of")], [(270, "Fixed Capital Outlay"), (438, "Requested State Funds")], [(292, "40,000"), (467, "40,000")],
       "7. Type, amount and percent of matching funds available for this project for fiscal year 2018-19:", "Federal  0  0.0%", "Local  10,000  20.0%", "Other  0  0.0%", "TOTAL  10,000  20.0 %", "8. Total Project Cost for fiscal year 2018-19 (including the Total Amount of Requested State Funds): 50,000", "9. Previous Year Funding Details:",
       "a. Has funding been provided in a previous state budget for this activity? Yes", "10. Is future-year funding likely to be requested?", "No", "11. Program Performance:", *answers(the=True, spending=True)[:4], "c. How will the funds be expended?"]
form = ff.parse_form(make_pdf(old))
check("reads an FY2018-19 form", (form["agency"], form["agency_contacted"], form["operating"], form["capital"], form["state_request"], form["match_local"], form["total_cost"], form["prior_state_funding"], form["future_funding"], form["purpose"]) == ("Department of Education", "No", 0, 40000, 40000, 10000, 50000, "Yes", "No", "Steady support."))

# FY2020-21 prints both answers and fills in a drawn box beside one.
drawn = ["5. State Agency to receive requested funds  Department of Education", [(40, "State Agency contacted?"), (210, "Yes"), (260, "No")], "6. Amount of the Nonrecurring Request for Fiscal Year 2020-2021", "Operations  900,000", "Fixed Capital Outlay  000", "Total State Funds Requested  900,000",
         "7. Total Project Cost for Fiscal Year 2020-2021", [(40, "8. Has this project previously received state funding?"), (340, "Yes"), (390, "No")], [(40, "9. Is future-year funding likely to be requested?"), (340, "Yes"), (390, "No")], "14. Recipient Contact Information", [(110, "For-profit Entity")], [(110, "Non-Profit 501(c) (3)")]]
form = ff.parse_form(make_pdf(drawn, [(250, 1), (330, 7), (95, 11)]))
check("reads drawn checkboxes", (form["agency_contacted"], form["prior_state_funding"], form["future_funding"], form["org_type"], form["capital"]) == ("No", "Yes", None, "Nonprofit 501(c)(3)", 0))

# Forms that can't be read are remembered, so the download doesn't fetch them forever.
with tempfile.TemporaryDirectory() as folder:
    kept, ff.DERIVED, paths = ff.DERIVED, pathlib.Path(folder), {n: pathlib.Path(folder) / f"{n}.pdf" for n in ("1", "2", "3")}
    real, ff.cache_path = ff.cache_path, lambda url, _: paths[url]
    paths["1"].write_bytes(make_pdf(current(16, "None")))
    paths["2"].write_bytes(make_pdf([]))
    (ff.DERIVED / "fl_forms_FY.json").write_text(json.dumps({"3": {"has_lobbyist": True, "description": "Read by the old reader."}}), encoding="utf-8")
    saved, errors = ff.extract_year("FY", [{"form_number": n, "source_url": n} for n in paths])
    check("a scanned form is skipped, not saved as blank", sorted(saved) == ["1", "3"] and [n for n, _ in errors] == ["2"])
    check("finished forms aren't downloaded again, and old readings are", ff.finished_forms("FY") == {"1", "2"} and saved["3"]["has_lobbyist"] is None)
    ff.DERIVED, ff.cache_path = kept, real

print("\nAll tests passed" if not failures else f"\n{failures} tests failed")
sys.exit(1 if failures else 0)
