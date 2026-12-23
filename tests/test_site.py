"""Checks that legal pages stay off the site until they're turned on, together and with nothing left blank."""
import importlib.util
import json
import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Loaded by path, because Python has its own module called "site".
spec = importlib.util.spec_from_file_location("atlas_site", ROOT / "pipeline" / "site.py")
site = importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)
failures = 0


def check(label, passed):
    global failures
    print(("PASS " if passed else "FAIL ") + label)
    failures += 0 if passed else 1


def stops(run):
    try:
        run()
    except SystemExit:
        return True
    return False


with tempfile.TemporaryDirectory() as folder:
    web = pathlib.Path(folder)
    (web / "data").mkdir()
    (web / "legal").mkdir()
    site.WEB = web

    def setup(config, details):
        (web / "data" / "site-config.json").write_text(json.dumps(config), encoding="utf-8")
        (web / "legal" / "details.json").write_text(json.dumps(details), encoding="utf-8")

    page = "By <!--#legal operator-->. Write to <!--#legal email-->.<!--#legal-draft-->"
    every = {"termsUrl": "terms.html", "privacyUrl": "privacy.html", "refundUrl": "refunds.html"}
    setup({"termsUrl": "", "privacyUrl": "", "refundUrl": ""}, {})
    check("legal pages are off by default", site.legal_pages() == [])
    draft = site.fill_legal("terms.html", page, True)
    check("a draft marks what's missing and says it isn't in effect", "[your support email]" in draft and "Draft, not in effect" in draft)
    check("a page with a gap can't be published", stops(lambda: site.fill_legal("terms.html", page, False)))
    setup({"termsUrl": "terms.html"}, {})
    check("one page can't be turned on alone", stops(site.legal_pages))
    setup(every, {"operator": "Example & Co", "email": "help@example.org"})
    check("all three turn on together", len(site.legal_pages()) == 3)
    done = site.fill_legal("terms.html", page, False)
    check("a published page has the details and no draft note", "Example &amp; Co" in done and "mailto:help@example.org" in done and "Draft" not in done and "<!--" not in done)

used = {key for name, _ in site.LEGAL_PAGES.values() for key in __import__("re").findall(r"<!--#legal (\w+)-->", (ROOT / "web" / "legal" / name).read_text(encoding="utf-8"))}
check("every gap in the pages has a place to fill it in", used <= set(json.loads((ROOT / "web" / "legal" / "details.json").read_text(encoding="utf-8"))) and used <= set(site.LEGAL_BLANKS))

print("\nAll site tests passed" if not failures else f"\n{failures} failed")
sys.exit(1 if failures else 0)
