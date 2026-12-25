// Reads the same published data files as the website, so the two can't disagree.
import { openOrgs } from "./orgs.js";

export class DataUnavailable extends Error {}

export function decodeRecords(payload) {
  const d = payload.dict;
  return payload.rows.map(r => {
    const rec = {
      state: d.state[r[0]], year: d.year[r[2]], name: r[3], group: r[4] < 0 ? "" : d.group[r[4]], category: d.category[r[5]],
      sponsor: r[7] < 0 ? "" : d.sponsor[r[7]], requested: r[8], appropriated: r[9], vetoed: r[10], status: d.status[r[11]], form: r[12], vetoUrl: r[17] < 0 ? "" : d.veto[r[17]], id: r[18], organization: r[19] || "",
      billSponsor: (r[21] || []).map(i => `${payload.bills[i][0]}: ${payload.bills[i][1]}`).join("; "),
      countedIn: r[22] ? { id: r[22][0], kind: r[22][1] } : null,
    };
    rec.hay = `${rec.name} ${rec.organization} ${rec.group} ${rec.sponsor} ${rec.category} ${rec.form} ${r[20] || ""}`.toLowerCase();
    return rec;
  });
}

/** Adds up requested amounts, counting a request once when it was filed more than once. The website does the same. */
export function requestedOnce(rows) {
  const ids = new Set(rows.map(r => r.id)), amounts = new Map();
  let repeats = 0;
  for (const r of rows) {
    if (r.requested == null) continue;
    const key = !r.countedIn || (r.countedIn.kind === "part" && !ids.has(r.countedIn.id)) ? r.id : r.countedIn.id;
    if (amounts.has(key) || (r.countedIn && ids.has(r.countedIn.id))) { repeats += 1; continue; }
    amounts.set(key, r.requested);
  }
  return { total: [...amounts.values()].reduce((s, n) => s + n, 0), repeats };
}

export function createDataStore({ baseUrl, fetchImpl = fetch, ttlMs = 3600_000 }) {
  const cache = new Map();
  const load = (name, parse = x => x) => {
    const hit = cache.get(name);
    if (hit && Date.now() - hit.at < ttlMs) return hit.value;
    const value = fetchImpl(`${baseUrl}/${name}`).then(async response => {
      if (!response.ok) throw new DataUnavailable(`${name}: HTTP ${response.status}`);
      return parse(await response.json());
    }).catch(error => {
      cache.delete(name);
      throw error instanceof DataUnavailable ? error : new DataUnavailable(`${name}: ${error.message}`);
    });
    cache.set(name, { at: Date.now(), value });
    return value;
  };
  return {
    records: () => load("records.json", payload => {
      const records = decodeRecords(payload);
      return { records, byId: new Map(records.map(r => [r.id, r])) };
    }),
    meta: () => load("meta.json"),
    forms: key => load(`forms_${key}.json`),
    compare: () => load("compare.json"),
    floridaYears: () => load("fl_years.json"),
    floridaDescriptions: () => load("fl_descriptions.json"),
    organizations: () => load("orgs_FL.json", openOrgs),
    coach: () => load("coach.json"),
    requirements: () => load("requirements.json"),
    vetoNotes: () => load("veto_notes.json"),
  };
}
