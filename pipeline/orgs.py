"""Groups applications by the organization that filed them, and picks out the words that say what each one is about.

The website's organization lookup and the advisor both read the file this makes. Outcomes aren't stored in it, only
record ids, so they always come from the published records. web/assets/orgs.js does the searching, and its key() and
stem() must give the same answers as the ones here. tests/orgs_cases.json holds the cases both are tested on.
"""
import collections
import math
import re

import compare

# What a new applicant could act on. Who lobbied or how large the request was isn't advice.
FEATURE_KEYS = ["has_match", "prior_funding", "agency_contacted", "states_number_served", "numeric_outcome_target", "names_measurement_method", "capital"]
FEATURES = [(k, label, test) for k, label, test in compare.FEATURES if k in FEATURE_KEYS]
FILLER = {"inc", "incorporated", "llc", "corp", "corporation", "the", "co", "ltd"}
NOT_NAMES = {"", "na", "n a", "none", "tbd", "same", "same as above", "see above", "various", "multiple", "applicant", "organization", "unknown", "city", "county", "town", "email removed", "phone removed"}
WORDS_PER_REQUEST = 24
MIN_ORGS_PER_WORD = 12
MAX_SHARE_PER_WORD = 0.2
WORD = re.compile(r"[A-Za-z]{4,}")
TEXT_FIELDS = ("description", "purpose", "activities", "direct_services", "population")
# Capitalized words are mostly places and people, which would match requests by location. These say who is served.
KEEP_CAPITALIZED = {"african", "american", "hispanic", "latino", "latina", "haitian", "black", "jewish", "caribbean", "native", "medicaid", "medicare", "alzheimer", "veteran", "autism", "stem", "headstart"}


# Words about how an application is written, not what it's for. As stems.
PLAIN_WORDS = set("""also already although amongst another approximate approximately around because become been before being below between beyond both called cannot compared consequence could currently date dedicated does doing done down each earlier eight either else ensure entire essential etc even every existing five following former four from fully fundamental further given gives going greater have having here however include increasingly indicate instead into itself just know known last later least less like made main make making many meet might million month more most much must near necessary need needed next nine note number off often once only order other otherwise ours over particular past per percent please possible post previous primary prior proven provide provided provider quarterly rather receive received recent recently remaining request requested result round same second section seek seven several shall should shown similar since some soon state still such than that their them then there therefore these they third this those three through throughout thus together total toward twice ultimately under unique until upon used using various very well were what when where whether which while will with within without would year your billion decade lack location rate success take taken week""".split())


def clean(name):
    """The name without form numbers, tax numbers and addresses that applicants typed into the same box."""
    name = re.sub(r"\[(?:email|phone) removed\]", " ", str(name or ""))
    name = re.sub(r"[\s(,-]*\b(?:LFIR|LFIRS|SF)\s*#?\s*:?\s*\d{3,4}\b\)?", " ", name, flags=re.I)
    name = re.sub(r"\s*\d{2}-?\d{7}\b", " ", name)
    name = re.sub(r"(?<=[A-Za-z])\d{8,9}\b", " ", name)
    return re.sub(r"\s+", " ", name).strip(" ,-/(")


def key(name, county=None):
    """One spelling for every way an organization writes its name, or "" if the box doesn't name one."""
    text = clean(name).lower().replace("&", " and ")
    text = re.split(r"\bd\s*[/.]?\s*b\s*[/.]?\s*a\b\.?|\b[fan]\s*/?\s*k\s*/?\s*a\b|\bformerly\b|\bdoing business as\b", text)[0] or text
    text = re.sub(r"\([^)]*\)?", " ", text)
    if re.match(r"\s*(?:the\s+)?(?:city|town|village) of\b", text):
        text = re.split(r"\s-\s|/|,", text)[0]
    text = re.sub(r"['’`.]", "", text)
    words = [w for w in re.sub(r"[^a-z0-9]+", " ", text).split() if w not in FILLER]
    text = " ".join(words)
    if re.match(r"(?:city|town|village) of ", text):
        text = re.sub(r" (?:florida|fl)$", "", text)
    county_name = re.match(r"^([a-z ]+? county)(?: florida| fl)?(?: (?:board of county.*|board of commissioners|bocc|administration|government|commission|a political subdivision.*))?$", text)
    if county_name:
        text = county_name.group(1)
    commissioners = re.match(r"^(?:board of county comm?iss?ioners|bocc)(?: (?:of )?([a-z ]+? county)(?: florida| fl)?)?$", text)
    if commissioners:
        text = commissioners.group(1) or (f"{county.lower()} county" if county and "," not in county and county != "Statewide" else "")
    return "" if text in NOT_NAMES or len(text) < 3 else text


def stem(word):
    """Drops plurals and -ing, so tutors, tutoring and tutor are one word. orgs.js has the same steps."""
    if len(word) > 5 and word.endswith("ies"):
        word = word[:-3] + "y"
    elif len(word) > 4 and word.endswith("s") and word[-2] not in "sui":
        word = word[:-1]
    return word[:-3] if len(word) > 6 and word.endswith("ing") else word


def request_text(record, form):
    return " ".join([record["name"]] + [str(form.get(k) or "") for k in TEXT_FIELDS])


def subject_words(texts, owners):
    """For each text, the words that set it apart. Returns the word list and each text's positions in it.

    A word only one or two organizations use says who wrote the text, not what it's about, so it isn't kept.
    """
    stems, counts, spellings = {}, [], collections.defaultdict(collections.Counter)
    capital, seen = collections.Counter(), collections.Counter()
    for text in texts:
        found = collections.Counter()
        for word, n in collections.Counter(WORD.findall(text)).items():
            lower = word.lower()
            stemmed = stems.get(lower) or stems.setdefault(lower, stem(lower))
            found[stemmed] += n
            spellings[stemmed][lower] += n
            seen[stemmed] += n
            if word[0].isupper():
                capital[stemmed] += n
        counts.append(found)
    used_in, used_by = collections.Counter(w for found in counts for w in found), collections.defaultdict(set)
    for owner, found in zip(owners, counts):
        for word in found:
            used_by[word].add(owner)
    total = len(texts)
    usable = {w for w, n in used_in.items() if len(used_by[w]) >= MIN_ORGS_PER_WORD and n <= total * MAX_SHARE_PER_WORD
              and w not in PLAIN_WORDS and (w in KEEP_CAPITALIZED or capital[w] / seen[w] < 0.75)}
    picked = []
    for found in counts:
        scores = {w: (1 + math.log(n)) * math.log(total / used_in[w]) for w, n in found.items() if w in usable}
        picked.append(sorted(scores, key=lambda w: (-scores[w], w))[:WORDS_PER_REQUEST])
    words = sorted({w for chosen in picked for w in chosen})
    index = {w: i for i, w in enumerate(words)}
    # Shown to people, so a real spelling is kept. It has to give the same stem back.
    shown = [next((s for s, _ in spellings[w].most_common() if stem(s) == w), w) for w in words]
    return [[s, used_in[w]] for s, w in zip(shown, words)], [sorted(index[w] for w in chosen) for chosen in picked]


def build(records, all_forms):
    """Florida's organizations, each with its requests, for every year whose forms have been read."""
    filed = []
    for record in records:
        form = all_forms.get(record["fiscal_year"], {}).get(record.get("form_number")) if record["state"] == "FL" else None
        if form:
            filed.append((record, form))
    filed.sort(key=lambda x: (x[0]["fiscal_year"], x[0]["id"]))
    names = [key(f.get("organization"), f.get("county")) for _, f in filed]
    words, chosen = subject_words([request_text(r, f) for r, f in filed], names)
    years = sorted({r["fiscal_year"] for r, _ in filed})
    types = sorted({f.get("org_type") for _, f in filed if f.get("org_type")})
    groups, unnamed = collections.defaultdict(list), 0
    for (record, form), name, subject in zip(filed, names, chosen):
        if not name:
            unnamed += 1
            continue
        bits = sum(1 << i for i, (_, _, test) in enumerate(FEATURES) if test(form))
        groups[name].append((record, form, bits, subject))
    # A name cut off by the form's line length ("Association for Development of") joins the one full name that starts the same way.
    for name in [n for n in groups if n.split()[-1] in {"of", "and", "for", "to"} and len(n.split()) > 3]:
        full = [n for n in groups if n.startswith(name + " ")]
        if len(full) == 1:
            groups[full[0]] = sorted(groups[full[0]] + groups.pop(name), key=lambda x: (x[0]["fiscal_year"], x[0]["id"]))
    orgs = []
    for name in sorted(groups):
        requests = groups[name]
        spelled = collections.Counter(clean(f["organization"]) for _, f, _, _ in requests)
        newest = [clean(f["organization"]) for _, f, _, _ in reversed(requests)]
        shown = max(spelled, key=lambda s: (spelled[s], -newest.index(s)))
        kinds = collections.Counter(f.get("org_type") for _, f, _, _ in requests if f.get("org_type"))
        counties = collections.Counter(f.get("county") for _, f, _, _ in requests if f.get("county"))
        orgs.append([
            name, shown, [s for s, _ in spelled.most_common(6) if s != shown],
            types.index(kinds.most_common(1)[0][0]) if kinds else -1,
            counties.most_common(1)[0][0] if counties else "",
            [[years.index(r["fiscal_year"]), r["form_number"], bits, subject] for r, _, bits, subject in requests],
        ])
    listed = collections.Counter(r["fiscal_year"] for r in records if r["state"] == "FL")
    read = collections.Counter(r["fiscal_year"] for r, _ in filed)
    return {
        "state": "FL", "years": years, "read": [read[y] for y in years], "listed": [listed[y] for y in years], "unnamed": unnamed,
        "types": types, "features": [[k, label] for k, label, _ in FEATURES], "words": words, "orgs": orgs,
    }
