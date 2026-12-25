"""Checks how applications are grouped by organization, and which words are kept to compare them."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "pipeline" / "states")]
import orgs  # noqa: E402

failures = 0


def check(label, passed, detail=""):
    global failures
    print(("PASS " if passed else "FAIL ") + label + (f": {detail}" if detail and not passed else ""))
    failures += 0 if passed else 1


cases = json.loads((ROOT / "tests" / "orgs_cases.json").read_text(encoding="utf-8"))
wrong = [(n, orgs.key(n, c)) for n, c, want in cases["keys"] if orgs.key(n, c) != want]
check("names are grouped the way they should be", not wrong, str(wrong))
wrong = [(w, orgs.stem(w)) for w, want in cases["stems"] if orgs.stem(w) != want]
check("words are shortened the way they should be", not wrong, str(wrong))


def request(number, year="FY2025-26", state="FL", status="Funded"):
    return {"id": f"{state}-{year}-{number}", "state": state, "fiscal_year": year, "name": "Project", "form_number": str(number), "status": status}


def form(name, text="tutoring", **more):
    return {"organization": name, "description": text, "org_type": "Nonprofit 501(c)(3)", "county": "Leon", **more}


# Twelve groups tutor children, twelve drain roads, and one writes about zebras in every request.
records, forms = [], {"FY2024-25": {}, "FY2025-26": {}}
for i in range(12):
    records += [request(i), request(100 + i)]
    forms["FY2025-26"][str(i)] = form(f"Tutors {chr(65 + i)}x Inc", "tutoring and homework for zebras" if i == 0 else "tutoring and homework")
    forms["FY2025-26"][str(100 + i)] = form(f"City of Town{chr(65 + i)}", "stormwater drainage culvert", org_type="Local government or entity")
# Enough other requests that tutoring isn't a word everyone uses.
for i in range(200, 250):
    records.append(request(i))
    forms["FY2025-26"][str(i)] = form(f"Group {i}", "art")
extra = [
    (request(900, "FY2024-25"), form("The Tutors Ax, Inc. LFIR # 1601", "tutoring", match_total=500)),
    (request(901), form("Association for the Development of", "homework")),
    (request(902), form("Association for the Development of Exceptional Learners", "homework")),
    (request(903), form("N/A", "homework")),
]
for record, filed in extra:
    records.append(record)
    forms[record["fiscal_year"]][record["form_number"]] = filed
records += [request(1, state="LA"), request(77777)]
built = orgs.build(records, forms)
by_key = {o[0]: o for o in built["orgs"]}
words = [w for w, _ in built["words"]]
tutors = by_key["tutors ax"]
check("two spellings of a name become one organization", len(tutors[5]) == 2 and len(tutors[2]) == 1, str(tutors))
check("its requests run from oldest to newest", [built["years"][r[0]] for r in tutors[5]] == ["FY2024-25", "FY2025-26"])
check("a form's features are kept as marks", tutors[5][0][2] & 1 == 1 and tutors[5][1][2] & 1 == 0)
check("a name the form cut short joins its full name", "association for development of" not in by_key and len(by_key["association for development of exceptional learners"][5]) == 2)
check("a form with no name is counted, not listed", built["unnamed"] == 1 and "" not in by_key)
check("only words several organizations use are kept", "tutoring" in words and "drainage" in words and "zebras" not in words, str(words))
check("other states and unread forms are left out", sum(len(o[5]) for o in built["orgs"]) + built["unnamed"] == 78 and built["read"] == [1, 77] and built["listed"] == [1, 78], str((built["read"], built["listed"])))
check("no outcome is stored here", "Funded" not in json.dumps(built))

print("\nAll organization tests passed" if not failures else f"\n{failures} failed")
sys.exit(1 if failures else 0)
