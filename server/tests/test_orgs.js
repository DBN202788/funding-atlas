// The organization lookup. The website and the server must search the same way, and the pipeline must shorten words the same way.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { describe, it } from "node:test";
import { runTool } from "../lib/tools.js";
import { closestRequests, findOrgs, openOrgs, organizationHistory, similarNames, similarOrganizations, stem, subjectOf, sumUp } from "../lib/orgs.js";
import { fakeStore, PROJECT_ROOT, SERVER_ROOT } from "./helpers.js";

const FUNDED = new Set(["Funded"]);
const read = (...parts) => fs.readFileSync(path.join(...parts), "utf8").replaceAll("\r", "");
// Words: 0 tutoring, 1 homework, 2 drainage, 3 culvert, 4 teens
const payload = {
  state: "FL", years: ["FY2025-26", "FY2026-27"], read: [40, 60], listed: [50, 60], unnamed: 0, types: ["Local government or entity", "Nonprofit 501(c)(3)", "Nonprofit 501(c)(4)"],
  features: [["has_match", "Lists matching funds"], ["states_number_served", "States how many people it will serve"]],
  words: [["tutoring", 20], ["homework", 10], ["drainage", 20], ["culvert", 5], ["teens", 10]],
  orgs: [
    ["bright kids", "Bright Kids, Inc.", ["The Bright Kids"], 1, "Leon", [[0, "1", 0, [0, 1]], [1, "2", 1, [0, 1, 4]]]],
    ["bright kids of tampa", "Bright Kids of Tampa", [], 1, "Hillsborough", [[1, "3", 3, [0, 1]], [1, "4", 0, [2, 3]]]],
    ["study hall", "Study Hall", [], 2, "Duval", [[1, "5", 1, [0, 4]], [1, "6", 1, [0, 1, 4]]]],
    ["city of ocala", "City of Ocala", [], 0, "Marion", [[1, "7", 0, [0, 1]], [1, "8", 0, [2, 3]]]],
    ["study haul", "Study Haul", [], 1, "Duval", [[1, "9", 0, [2, 3]]]],
  ],
};
const outcomes = { 1: ["Vetoed by Governor", 100, null], 2: ["Funded", 200, 150], 3: ["Funded", 300, 250], 4: ["No budget citation found", 10, null], 5: ["Funded", 50, 50], 6: ["No budget citation found", 400, null], 7: ["Funded", 900, 900], 8: ["Funded", 1, 1], 9: ["Funded", 1, 1] };
const byId = new Map(payload.orgs.flatMap(o => o[5]).map(([y, form]) => { const id = `FL-${payload.years[y]}-${form}`, [status, requested, appropriated] = outcomes[form]; return [id, { id, name: `Request ${form}`, year: payload.years[y], status, requested, appropriated, vetoed: null, countedIn: null }]; }));
const index = openOrgs(payload);

describe("organization lookup", () => {
  it("is the same code on the website and the server", () => assert.equal(read(PROJECT_ROOT, "web", "assets", "orgs.js"), read(SERVER_ROOT, "lib", "orgs.js")));
  it("shortens words the way the pipeline does", () => { for (const [word, want] of JSON.parse(read(PROJECT_ROOT, "tests", "orgs_cases.json")).stems) assert.equal(stem(word), want, word); });

  it("finds a name however it's typed, exact match first", () => {
    assert.deepEqual(findOrgs(index, "BRIGHT KIDS INC.").map(o => o.key), ["bright kids", "bright kids of tampa"]);
    assert.deepEqual(findOrgs(index, "tampa kids").map(o => o.key), ["bright kids of tampa"]);
    assert.deepEqual(findOrgs(index, "x"), []);
    assert.deepEqual(findOrgs(index, "nobody here"), []);
  });
  it("points out names that look alike without merging them", () => {
    assert.deepEqual(similarNames(index, index.byKey.get("bright kids")).map(o => o.key), ["bright kids of tampa"]);
    assert.deepEqual(similarNames(index, index.byKey.get("city of ocala")), []);
  });
  it("compares both kinds of nonprofit, one request each, and never the group itself", () => {
    const found = closestRequests(index, byId, subjectOf(index, "Tutoring and homework for teens"), { kind: "nonprofit", exclude: "bright kids" });
    assert.deepEqual(found.map(m => m.record.id), ["FL-FY2026-27-6", "FL-FY2026-27-3"]);
    assert.equal(found[0].shared.length, 3);
  });
  it("leaves out repeat filings and handles words it doesn't know", () => {
    const again = new Map([...byId].map(([id, r]) => [id, { ...r, countedIn: id.endsWith("-6") ? { id: "x" } : null }]));
    assert.ok(!closestRequests(index, again, subjectOf(index, "tutoring homework teens"), {}).some(m => m.record.id.endsWith("-6")));
    assert.deepEqual(closestRequests(index, byId, subjectOf(index, "zebra"), {}), []);
    assert.deepEqual(closestRequests(index, byId, subjectOf(index, "tutoring only"), {}), []);
  });
  it("counts what happened", () => {
    const sum = sumUp(index, closestRequests(index, byId, subjectOf(index, "tutoring homework"), {}), FUNDED);
    assert.equal(sum.compared, sum.funded + sum.vetoed + sum.uncited);
    assert.ok(sum.features.every(f => f.funded_with <= sum.funded));
  });

  it("tells the advisor about one organization, or gives names to choose from", () => {
    const history = organizationHistory(index, byId, "The Bright Kids", FUNDED);
    assert.deepEqual([history.found, history.requests, history.funded, history.vetoed], [true, 2, 1, 1]);
    assert.deepEqual(history.list.map(r => r.id), ["FL-FY2026-27-2", "FL-FY2025-26-1"]);
    assert.deepEqual(history.latest_form.not_found, ["States how many people it will serve"]);
    assert.match(history.covers, /FY2025-26: 40 of 50 forms read/);
    const unsure = organizationHistory(index, byId, "study", FUNDED);
    assert.equal(unsure.found, false);
    assert.equal(unsure.names_like_it.length, 2);
  });
  it("tells the advisor about similar ones, with limits and no prediction", () => {
    const near = similarOrganizations(index, byId, { organization: "Bright Kids" }, FUNDED);
    assert.equal(near.compared_with, "FL-FY2026-27-2");
    assert.ok(near.closest.every(m => m.organization !== "Bright Kids, Inc."));
    assert.match(near.limits, /doesn't predict/);
    assert.ok(!/chance|likely|probab/i.test(JSON.stringify(near)));
    assert.equal(similarOrganizations(index, byId, {}, FUNDED).found, false);
  });
  it("works through the advisor's tools", async () => {
    const store = { ...fakeStore(), records: async () => ({ records: [...byId.values()], byId }), organizations: async () => index };
    const result = await runTool({ id: "t", name: "similar_organizations", input: { description: "Tutoring and homework help for teens" } }, store);
    assert.ok(!result.is_error, result.content);
    assert.ok(JSON.parse(result.content).organizations_compared >= 2);
    assert.ok((await runTool({ id: "t", name: "organization_history", input: {} }, store)).is_error);
  });
});
