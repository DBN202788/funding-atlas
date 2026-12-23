"""Checks that the job reading Florida's earlier forms stops on time, keeps what it read, and picks up where it left off.

A made-up clock stands in for the real one: each download takes 10 seconds, like the site's crawl delay.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "pipeline" / "states")]

import download_forms as job  # noqa: E402

failures = 0


def check(label, passed, detail=""):
    global failures
    print(("PASS " if passed else "FAIL ") + label + (f"  [{detail}]" if detail and not passed else ""))
    failures += 0 if passed else 1


class Clock:
    now = 0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class NoFile:
    def exists(self):
        return False


clock, read, downloads = Clock(), {}, []
YEARS = ["FY2018-19", "FY2019-20", "FY2020-21"]


def fetch(url, folder, refresh=False):
    if folder == "florida_forms":
        clock.now += 10
        downloads.append(url)
        if len(downloads) > 5000:
            raise SystemExit("FAIL the job never stops")
        return b"%PDF"
    return url.encode()


def listing(page, fiscal_year):
    return [{"form_number": str(n), "source_url": f"{fiscal_year}/{n}"} for n in range(500)]


def extract(fiscal_year, rows):
    read.setdefault(fiscal_year, set()).update(u.split("/")[1] for u in downloads if u.startswith(fiscal_year))
    return read[fiscal_year], []


job.time, job.fetch, job.latest_year = clock, fetch, lambda: "FY2020-21"
job.florida.parse_listing, job.florida.fiscal_years = listing, lambda: YEARS
job.cache_path = lambda url, folder: NoFile()
job.florida_forms.finished_forms = lambda y: set(read.get(y, ()))
job.florida_forms.extract_year = extract

done, remaining = job.download_history(max_minutes=60)
check("stops when its time is up", 60 * 60 <= clock.now <= 60 * 60 + 60, f"{clock.now} seconds")
check("keeps everything it downloaded", done == sum(map(len, read.values())) == len(downloads), f"{done}, {len(downloads)}")
check("counts what's left in every year", done + remaining == 1000, f"{done} + {remaining}")
runs = 1
while remaining and runs < 10:
    more, remaining = job.download_history(max_minutes=60)
    done, runs = done + more, runs + 1
check("later runs finish the rest without repeating any", (done, remaining, len(set(downloads))) == (1000, 0, len(downloads)), f"{done}, {remaining}")

print("\nAll history tests passed" if not failures else f"\n{failures} failed")
sys.exit(1 if failures else 0)
