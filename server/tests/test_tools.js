// The server's tools must agree with the website and with the real published data.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { describe, it } from "node:test";
import { createDataStore, DataUnavailable, requestedOnce } from "../lib/data.js";
import { RULES } from "../lib/prompt.js";
import { inputProblem, OUTCOMES, runTool, TOOLS } from "../lib/tools.js";
import { fakeStore, PROJECT_ROOT, SERVER_ROOT } from "./helpers.js";

const WEB = path.join(PROJECT_ROOT, "web");
const piece_fl = 'FL: { year: "FY2026-27", rates: true';
const page = fs.readFileSync(path.join(WEB, "assets", "atlas.js"), "utf8").replaceAll(String.fromCharCode(13), "");
const localFetch = async url => {
  const file = path.join(WEB, "data", url.split("/").pop());
  return fs.existsSync(file) ? new Response(fs.readFileSync(file)) : new Response("", { status: 404 });
};
const realStore = () => createDataStore({ baseUrl: "https://data.test", fetchImpl: localFetch });
const call = async (name, input, store = fakeStore()) => {
  const result = await runTool({ id: "t", name, input }, store);
  return result.is_error ? result : JSON.parse(result.content);
};

describe("advisor tools", () => {
  it("uses exactly the website's rules", () => {
    const match = page.match(/const RULES = `([\s\S]*?)`;/);
    assert.equal(RULES, match[1]);
  });

  it("offers every outcome the website knows", () => {
    const block = page.match(/const STATUS_STYLE = \{([\s\S]*?)\n\};/)[1];
    const keys = [...block.matchAll(/^\s*"([^"]+)":/gm)].map(m => m[1]);
    assert.deepEqual([...OUTCOMES].sort(), keys.sort());
  });

  it("offers the same tools as the website", () => {
    const names = [...page.matchAll(/\{ name: "(\w+)", description: "/g)].map(m => m[1]);
    assert.deepEqual(TOOLS.map(t => t.name), names);
  });

  it("checks tool input", () => {
    assert.equal(inputProblem("get_requirements", { state: "FL" }), null);
    assert.match(inputProblem("get_requirements", {}), /required/);
    assert.match(inputProblem("get_requirements", { state: "CA" }), /one of/);
    assert.match(inputProblem("search_funding", { query: 5 }), /text/);
    assert.match(inputProblem("search_funding", { sql: "x" }), /Unknown field/);
    assert.match(inputProblem("delete_all", {}), /Unknown tool/);
    assert.match(inputProblem("search_funding", null), /object/);
  });

  it("searches with every word required, biggest awards first", async () => {
    const found = await call("search_funding", { query: "mentor", state: "FL" });
    assert.equal(found.total_matches, 2);
    assert.deepEqual(found.records.map(r => r.id), ["FL-FY2026-27-1", "FL-FY2026-27-2"]);
    assert.equal((await call("search_funding", { query: "mentor arts" })).total_matches, 0);
    assert.equal((await call("search_funding", { outcome: "Vetoed by Governor" })).total_matches, 1);
  });

  it("shares results across states when no state is named", async () => {
    const store = realStore();
    const all = await call("search_funding", { query: "youth" }, store);
    assert.equal(all.records.length, 15);
    assert.deepEqual([...new Set(all.records.map(r => r.state))].sort(), [...new Set(all.records.map(r => r.state))].sort());
    assert.ok(new Set(all.records.map(r => r.state)).size >= 3);
    assert.equal(all.total_matches, Object.values(all.by_state).reduce((sum, state) => sum + state.matches, 0));
    assert.ok(all.by_state.DE.budgeted > 0);
    const florida = await call("search_funding", { query: "youth", state: "FL" }, store);
    assert.ok(florida.records.every(r => r.state === "FL"));
    assert.equal(florida.by_state.DE.matches, 0);
  });

  it("counts a request once when it was filed twice", async () => {
    const at = (id, requested, countedIn = null) => ({ id, requested, countedIn });
    const main = at("A", 100), twin = at("B", 100, { id: "A", kind: "repeat" }), third = at("C", 100, { id: "A", kind: "repeat" });
    assert.deepEqual(requestedOnce([main, twin, third, at("D", 5), at("E", null)]), { total: 105, repeats: 2 });
    assert.deepEqual(requestedOnce([twin, third]), { total: 100, repeats: 1 }, "still counted when the main filing isn't in the list");
    const piece = at("P", 24, { id: "W", kind: "part" }), other = at("Q", 10, { id: "W", kind: "part" });
    assert.deepEqual(requestedOnce([at("W", 43), piece]), { total: 43, repeats: 1 });
    assert.deepEqual(requestedOnce([piece, other]), { total: 34, repeats: 0 });
    // Louisiana: Audubon asked for $42.8M once, not $66.6M.
    const audubon = await call("search_funding", { query: "audubon nature", state: "LA", fiscal_year: "2026 Regular Session" }, realStore());
    assert.equal(audubon.records.find(r => r.id === "LA-26RS-3383").same_request_as, "LA-26RS-3299");
    const page = fs.readFileSync(path.join(WEB, "assets", "atlas.js"), "utf8"), library = fs.readFileSync(path.join(SERVER_ROOT, "lib", "data.js"), "utf8");
    const body = text => text.replace(/\r/g, "").match(/function requestedOnce\(rows\) \{[\s\S]*?\n\}/)[0];
    assert.equal(body(page), body(library), "the website and the advisor must count the same way");
  });

  it("keeps request sponsors and bill sponsors apart", async () => {
    const store = realStore();
    for (const state of ["MS", "TX", "GA", "AL", "DE", "LA"]) {
      const { records } = await call("search_funding", { query: "", state }, store);
      assert.ok(records.length > 0, state);
      assert.ok(records.every(r => r.sponsor === "Sponsor not listed in source."), state);
      assert.ok(records.some(r => r.bill_sponsor), state);
    }
    const florida = await call("search_funding", { query: "mentor", state: "FL" }, store);
    assert.ok(florida.records.some(r => r.sponsor !== "Sponsor not listed in source."));
    assert.ok(florida.records.every(r => !("bill_sponsor" in r)));
  });

  it("summarizes by program area", async () => {
    const [youth] = await call("summarize_funding", { state: "FL" });
    assert.deepEqual(youth, { area: "Youth", records: 2, in_budget: 1, vetoed: 1, requested: 400, budgeted: 50 });
  });

  it("describes how similar requests fared, without a prediction", async () => {
    const fake = await call("comparable_outcomes", { query: "mentor", state: "FL" });
    assert.deepEqual([fake.matches, fake.in_budget, fake.vetoed, fake.in_budget_percent, fake.median_budgeted], [2, 1, 1, null, 50]);
    assert.match(fake.limits, /doesn't predict/);
    assert.equal(JSON.stringify(fake).includes("chance"), false);
    assert.equal((await call("comparable_outcomes", { state: "FL" })).is_error, true);
  });

  it("gets real comparable outcomes, and shows no rates where they'd mislead", async () => {
    const store = realStore();
    const fl = await call("comparable_outcomes", { query: "mentor", state: "FL" }, store);
    assert.equal(fl.matches, fl.in_budget + fl.vetoed + fl.other);
    assert.ok(fl.matches >= 10);
    assert.equal(fl.in_budget_percent, Math.round(fl.in_budget / fl.matches * 100));
    assert.ok(fl.lowest_budgeted <= fl.median_budgeted && fl.median_budgeted <= fl.highest_budgeted);
    const everyFl = await call("comparable_outcomes", { query: "a", state: "FL" }, store);
    assert.equal(everyFl.year, "FY2026-27");
    const de = await call("comparable_outcomes", { query: "arts", state: "DE" }, store);
    assert.ok(de.matches > 0);
    assert.deepEqual([de.in_budget_percent, de.vetoed_percent], [null, null]);
    assert.match(de.limits, /awards only/);
    const la = await call("comparable_outcomes", { query: "ward", state: "LA" }, store);
    assert.match(la.limits, /matching organization names/);
  });

  it("uses the same outcome rules as the website", () => {
    for (const piece of ['FL: { year: "FY2026-27", rates: true', 'LA: { year: "2026 Regular Session", rates: true', 'DE: { year: "FY2027", rates: false']) assert.ok(page.includes(piece), piece);
    assert.ok(fs.readFileSync(path.join(SERVER_ROOT, "lib", "tools.js"), "utf8").includes(piece_fl));
  });

  it("says plainly that no reason was given for a veto, and links the letter", async () => {
    const fake = await call("get_veto_details", { id: "FL-FY2026-27-2" });
    assert.deepEqual([fake.vetoed, fake.reason_given_for_this_item, fake.what_the_letter_says], [true, false, "No reason given."]);
    assert.deepEqual((await call("get_veto_details", { id: "FL-FY2026-27-1" })).vetoed, false);
    assert.equal((await call("get_veto_details", { id: "nope" })).is_error, true);
    const store = realStore();
    const vetoed = await call("search_funding", { state: "LA", outcome: "Vetoed by Governor" }, store);
    const real = await call("get_veto_details", { id: vetoed.records[0].id }, store);
    assert.match(real.letter_url, /^https:/);
    assert.equal(vetoed.records[0].veto_letter, real.letter_url);
    assert.match(real.what_the_letter_says, /no reason/i);
    const fl = await call("search_funding", { state: "FL", fiscal_year: "FY2026-27", outcome: "Vetoed by Governor" }, store);
    assert.match((await call("get_veto_details", { id: fl.records[0].id }, store)).what_the_letter_says, /no reason/i);
  });

  it("reads only applications that have been read", async () => {
    assert.equal((await call("get_application", { id: "LA-26RS-3" })).organization, "Ward");
    assert.equal((await call("get_application", { id: "DE-FY2027-9" })).is_error, true);
    assert.equal((await call("get_application", { id: "nope" })).is_error, true);
  });

  it("gets the same answers from the real published data as the audited figures", async () => {
    const store = realStore();
    const ward = await call("search_funding", { query: "18th ward", state: "LA" }, store);
    const record = ward.records[0];
    assert.equal(record.budgeted, 120000);
    assert.equal(record.requested, 150000);
    const form = await call("get_application", { id: record.id }, store);
    assert.equal(form.is_error, undefined);
    assert.ok(form.summary);
    // Louisiana: 2911 Academy, Heroes of New Orleans and Volunteers of America were settled by hand in December 2026.
    // Six more Community Power South requests were shown as vetoed until lines were credited by project.
    const vetoed = await call("search_funding", { state: "LA", outcome: "Vetoed by Governor" }, store);
    assert.equal(vetoed.total_matches, 23);
    // Florida: counted from the strike marks in chapter 2026-232, not from the scanned letter used before.
    const fl = await call("summarize_funding", { state: "FL", fiscal_year: "FY2026-27" }, store);
    assert.equal(fl.reduce((sum, area) => sum + area.records, 0), 2808);
    assert.equal(fl.reduce((sum, area) => sum + area.vetoed, 0), 481);
    assert.equal(fl.reduce((sum, area) => sum + area.in_budget, 0), 1371);
    assert.ok((await call("compare_applications", {}, store)).counts);
    assert.ok((await call("get_requirements", { state: "LA" }, store)).items.length > 5);
  });

  it("has no email addresses in the searchable text", async () => {
    const { records } = await realStore().records();
    assert.ok(records.length > 20000);
    assert.equal(/\b[\w.+-]+@[\w-]+\.[a-z]{2,}\b/i.test(records.map(r => r.hay).join(" ")), false);
  });

  it("reports missing data clearly, and tries again next time", async () => {
    let healthy = false;
    const store = createDataStore({ baseUrl: "https://data.test", fetchImpl: async () => healthy ? new Response("{}") : new Response("", { status: 500 }) });
    await assert.rejects(store.meta(), DataUnavailable);
    healthy = true;
    assert.deepEqual(await store.meta(), {});
  });
});
