/* The organization lookup's searching and counting. The website and the member server use the same file:
   server/lib/orgs.js is a copy, and server/tests/test_orgs.js fails if the two differ. It only reads data/orgs_FL.json,
   made by pipeline/orgs.py, and takes every outcome from the published records. */

const FILLER = new Set(["inc", "incorporated", "llc", "corp", "corporation", "the", "co", "ltd"]);
// Two kinds of nonprofit are compared together. Everything else is compared with its own kind.
export const KINDS = { "Nonprofit 501(c)(3)": "nonprofit", "Nonprofit 501(c)(4)": "nonprofit", "Local government or entity": "government", "University or college": "university", "For-profit": "business", Other: "other" };
export const KIND_NAMES = { nonprofit: "Nonprofits", government: "Local governments", university: "Colleges and universities", business: "Businesses", other: "Other organizations" };
const CLOSEST = 25, CLOSE_ENOUGH = 0.6, MIN_SHARED = 2, STANDARD = 4;

/** The same words however a name is typed. pipeline/orgs.py also merges county offices, which a search doesn't need. */
export const plain = text => String(text || "").toLowerCase().replace(/&/g, " and ").replace(/['’`.]/g, "").replace(/[^a-z0-9]+/g, " ").trim().split(" ").filter(w => w && !FILLER.has(w)).join(" ");

/** Drops plurals and -ing, so tutors, tutoring and tutor are one word. Matches stem() in pipeline/orgs.py. */
export function stem(word) {
  if (word.length > 5 && word.endsWith("ies")) word = word.slice(0, -3) + "y";
  else if (word.length > 4 && word.endsWith("s") && !"sui".includes(word.at(-2))) word = word.slice(0, -1);
  return word.length > 6 && word.endsWith("ing") ? word.slice(0, -3) : word;
}

export function openOrgs(payload) {
  const total = payload.read.reduce((sum, n) => sum + n, 0);
  const weights = payload.words.map(([, usedIn]) => Math.log(total / usedIn));
  const orgs = payload.orgs.map(([key, name, aliases, type, county, requests]) => {
    const kind = type < 0 ? "" : KINDS[payload.types[type]] || "other";
    const org = { key, name, aliases, type: type < 0 ? "" : payload.types[type], kind, county };
    org.hay = [key, ...[name, ...aliases].map(plain)].join(" | ");
    org.requests = requests.map(([year, form, features, words]) => ({ id: `FL-${payload.years[year]}-${form}`, year: payload.years[year], features, words, org }));
    return org;
  });
  return {
    ...payload, total, weights, orgs, byKey: new Map(orgs.map(o => [o.key, o])),
    wordIndex: new Map(payload.words.map(([word], i) => [stem(word), i])),
  };
}

/** Organizations whose name holds every word typed, best match first. */
export function findOrgs(index, query, limit = 8) {
  const q = plain(query), terms = q.split(" ").filter(Boolean);
  if (q.length < 2) return [];
  const rank = o => o.key === q || plain(o.name) === q ? 4 : o.key.startsWith(q) ? 3 : ` ${o.hay} `.includes(` ${q} `) ? 2 : o.hay.includes(q) ? 1 : 0;
  return index.orgs.filter(o => terms.every(t => o.hay.includes(t))).map(o => [rank(o), o])
    .sort((a, b) => b[0] - a[0] || b[1].requests.length - a[1].requests.length || a[1].name.localeCompare(b[1].name)).slice(0, limit).map(x => x[1]);
}

/** Whether two names differ by one slip of the keys: a letter added, dropped, changed or swapped. */
function slips(a, b) {
  let i = 0, j = 0;
  while (i < a.length && a[i] === b[i]) i++;
  while (j < a.length - i && a[a.length - 1 - j] === b[b.length - 1 - j]) j++;
  return a.length - i - j < 3 && b.length - i - j < 3 && !/\d/.test(b.slice(i, b.length - j));
}

/** Names close enough to be the same group typed another way. They're offered, never merged. */
export function similarNames(index, org, limit = 4) {
  const common = new Set(["of", "and", "for", "in", "florida", "county", "center", "foundation", "community", "services", "city", "university", "college", "health", "school", "south", "north", "central", "association", "society", "museum"]);
  const own = org.key.split(" "), telling = own.filter(w => !common.has(w));
  if (org.kind === "government" || !telling.length) return [];
  return index.orgs.filter(o => {
    if (o === org) return false;
    const [short, long] = o.key.length < org.key.length ? [o.key, org.key] : [org.key, o.key];
    if (long.startsWith(short + " ") && short.split(" ").some(w => !common.has(w))) return true;
    if (short.length > 11 && short[0] === long[0] && long.length - short.length < 3 && slips(short, long)) return true;
    const words = new Set(o.key.split(" "));
    return telling.length >= 2 && telling.every(w => words.has(w));
  }).sort((a, b) => b.requests.length - a.requests.length).slice(0, limit);
}

/** What a passage is about, as weights on the words the applications use. */
export function subjectOf(index, text) {
  const subject = new Map();
  for (const [word] of String(text || "").toLowerCase().matchAll(/[a-z]{4,}/g)) {
    const i = index.wordIndex.get(stem(word));
    if (i != null) subject.set(i, 1);
  }
  return subject;
}
export const subjectOfRequest = request => new Map(request.words.map(i => [i, 1]));

/** The closest request from each other organization. Rare words count for more than common ones. */
export function closestRequests(index, byId, subject, { kind = "", exclude = "", limit = CLOSEST } = {}) {
  const w = index.weights, size = Math.sqrt([...subject].reduce((sum, [i, n]) => sum + n * n * w[i], 0));
  if (!size) return [];
  const best = [];
  for (const org of index.orgs) {
    if (org.key === exclude || (kind && org.kind !== kind)) continue;
    let top = null;
    for (const request of org.requests) {
      const shared = request.words.filter(i => subject.has(i));
      if (shared.length < MIN_SHARED) continue;
      const record = byId.get(request.id);
      // A repeat filing would count the same request twice.
      if (!record || record.countedIn) continue;
      const score = shared.reduce((sum, i) => sum + subject.get(i) * w[i], 0) / (size * Math.sqrt(request.words.reduce((sum, i) => sum + w[i], 0)));
      if (!top || score > top.score) top = { org, request, record, score, shared: shared.sort((a, b) => w[b] - w[a]).map(i => index.words[i][0]) };
    }
    if (top) best.push(top);
  }
  best.sort((a, b) => b.score - a.score);
  // Measured against the fifth closest, so one near-twin at the top doesn't rule out the rest.
  const bar = (best[Math.min(STANDARD, best.length - 1)]?.score || 0) * CLOSE_ENOUGH;
  return best.filter(x => x.score >= bar).slice(0, limit);
}

const middle = values => {
  const sorted = [...values].sort((a, b) => a - b), m = sorted.length >> 1;
  return !sorted.length ? null : sorted.length % 2 ? sorted[m] : (sorted[m - 1] + sorted[m]) / 2;
};

/** What happened to a set of requests, and what the funded ones' forms included. `funded` is the set of statuses that count as in a budget. */
export function sumUp(index, matches, funded) {
  const got = matches.filter(m => funded.has(m.record.status)), vetoed = matches.filter(m => m.record.status === "Vetoed by Governor");
  const amounts = got.map(m => m.record.appropriated).filter(n => n != null);
  return {
    compared: matches.length, funded: got.length, vetoed: vetoed.length, uncited: matches.length - got.length - vetoed.length,
    typical_request: middle(matches.map(m => m.record.requested).filter(n => n != null)),
    typical_award: middle(amounts), smallest_award: amounts.length ? Math.min(...amounts) : null, largest_award: amounts.length ? Math.max(...amounts) : null,
    features: index.features.map(([key, label], i) => ({ key, label, funded_with: got.filter(m => m.request.features & (1 << i)).length })),
  };
}
/** What the advisor is told about one organization, or the names to choose from when it isn't clear which is meant. */
export function organizationHistory(index, byId, name, funded) {
  const found = findOrgs(index, name), exact = found.filter(o => o.key === plain(name) || [o.name, ...o.aliases].some(n => plain(n) === plain(name)));
  const org = exact[0] || (found.length === 1 ? found[0] : null), covers = coverageOf(index);
  if (!org) return { found: false, names_like_it: found.map(o => o.name), covers, note: found.length ? "Ask which organization is meant, or use the closest name exactly as given." : "No Florida form that has been read names it. It may be new, or listed under another name. search_funding covers every state." };
  const records = org.requests.map(r => byId.get(r.id)).filter(Boolean).reverse(), last = org.requests.at(-1);
  return {
    found: true, organization: org.name, also_written_as: org.aliases, type: org.type, county: org.county,
    requests: records.length, funded: records.filter(r => funded.has(r.status)).length, vetoed: records.filter(r => r.status === "Vetoed by Governor").length,
    list: records.slice(0, 15).map(r => ({ id: r.id, name: r.name, year: r.year, requested: r.requested, budgeted: r.appropriated, vetoed: r.vetoed, status: r.status, ...(r.countedIn ? { same_request_as: r.countedIn.id } : {}) })),
    latest_form: { id: last.id, includes: labels(index, last, true), not_found: labels(index, last, false) },
    other_names_that_look_alike: similarNames(index, org).map(o => o.name), covers,
  };
}
/** What the advisor is told about the closest requests to an organization's latest one, or to a description. */
export function similarOrganizations(index, byId, { organization = "", description = "", request = "" }, funded) {
  const found = organization ? findOrgs(index, organization) : [], q = plain(organization);
  const org = request ? index.orgs.find(o => o.requests.some(r => r.id === request)) : found.find(o => o.key === q || [o.name, ...o.aliases].some(n => plain(n) === q)) || (found.length === 1 ? found[0] : null);
  if (!org && !description) return { found: false, names_like_it: found.map(o => o.name), note: "Give an organization's name exactly as listed, or describe the work in a sentence or two." };
  const from = org && (org.requests.find(r => r.id === request) || org.requests.at(-1)), subject = org && !description ? subjectOfRequest(from) : subjectOf(index, description);
  const matches = closestRequests(index, byId, subject, { kind: org ? org.kind : "nonprofit", exclude: org?.key }), sum = sumUp(index, matches, funded);
  return {
    ...(org && !description ? { compared_with: from.id } : {}), kind: (KIND_NAMES[org ? org.kind : "nonprofit"] || "").toLowerCase(), organizations_compared: sum.compared, funded: sum.funded, vetoed: sum.vetoed, no_budget_citation: sum.uncited,
    middle_request: sum.typical_request, middle_award: sum.typical_award, smallest_award: sum.smallest_award, largest_award: sum.largest_award,
    on_the_funded_forms: sum.features.map(f => ({ feature: f.label, forms: f.funded_with, of: sum.funded })),
    closest: matches.slice(0, 10).map(m => ({ id: m.record.id, organization: m.org.name, request: m.record.name, year: m.record.year, requested: m.record.requested, budgeted: m.record.appropriated, status: m.record.status, words_in_common: m.shared.slice(0, 5) })),
    limits: "Florida only. Matched by shared words, so some won't be truly alike. It shows what happened, not why, and doesn't predict funding.", covers: coverageOf(index),
  };
}
const labels = (index, request, wanted) => index.features.filter((_, i) => Boolean(request.features & (1 << i)) === wanted).map(f => f[1]);
const coverageOf = index => index.years.map((year, i) => `${year}: ${index.read[i]} of ${index.listed[i]} forms read`).join("; ");

/** Which of the counted features a request's form has. */
export const hasFeature = (index, request, key) => Boolean(request.features & (1 << index.features.findIndex(f => f[0] === key)));
