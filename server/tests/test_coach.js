// The application coach: what it accepts, what it works out itself, and what it refuses to pass on from the model.
import assert from "node:assert/strict";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { after, describe, it } from "node:test";
import Anthropic from "@anthropic-ai/sdk";
import { GoogleGenAI } from "@google/genai";
import { budgetProblem, checkReview, COACH_RULES, hideContacts, numbersIn, readDraft, runReview, similarRequests, steadiness, withoutPredictions } from "../lib/coach.js";
import { readConfig } from "../lib/config.js";
import { reviewerFor } from "../lib/deps.js";
import { writeWithGemini } from "../lib/gemini.js";
import { STATES } from "../lib/tools.js";
import { writeWithClaude } from "../lib/write-json.js";
import { localStore, pickApplications, readingSheet, tryCoach } from "../scripts/test-coach.js";
import { fakeAnthropic, fakeStore, PROJECT_ROOT, replyWith, testConfig } from "./helpers.js";

const read = name => JSON.parse(fs.readFileSync(path.join(PROJECT_ROOT, "web", "data", name), "utf8"));
const guides = read("coach.json");
const ANSWERS = {
  organization: "Mentors Inc", title: "Youth Mentoring", amount: "$100,000",
  description: "We run a youth mentoring program for 40 students in Ward 3.", population: "Young people in Ward 3.",
};
const draftOf = (sections = ANSWERS, state = "FL") => readDraft({ state, sections }, guides);
const entry = (key, extra = {}) => ({ key, rating: "needs_work", finding: "Say more.", add: ["Add a figure."], suggested_text: "", paragraphs: [], ...extra });
const reply = (sections, extra = {}) => ({ overview: "A good start.", sections, first_fixes: [], mismatches: [], ...extra });
const find = (review, key) => review.sections.find(s => s.key === key);

describe("state question sets", () => {
  it("cover every state in the atlas with usable questions", () => {
    assert.deepEqual(Object.keys(guides).sort(), [...STATES].sort());
    for (const [state, guide] of Object.entries(guides)) {
      const keys = guide.sections.map(s => s.key);
      assert.equal(new Set(keys).size, keys.length, state);
      for (const key of ["organization", "amount"]) assert.ok(keys.includes(key), `${state} ${key}`);
      for (const s of guide.sections) assert.ok(s.label && s.ask.endsWith("?") && s.tip.endsWith("."), `${state} ${s.key}`);
      assert.ok(guide.groundwork.length >= 3 && guide.basis && guide.request, state);
    }
  });
  it("only point at patterns that exist", () => {
    const known = read("compare.json")[0].nonprofit.features.map(f => f.key);
    for (const s of guides.FL.sections) if (s.feature) assert.ok(known.includes(s.feature), s.feature);
  });
  it("never ask for a tax ID, or for a named person's contact details", () => {
    for (const guide of Object.values(guides)) for (const s of guide.sections) assert.doesNotMatch(s.ask, /tax id|phone|email|home address/i);
  });
});

describe("reading a draft", () => {
  it("keeps known sections and ignores anything else", () => {
    const draft = readDraft({ state: "FL", sections: { ...ANSWERS, secret: "x".repeat(50), purpose: 7 } }, guides);
    assert.deepEqual(Object.keys(draft.sections).sort(), Object.keys(ANSWERS).sort());
  });
  it("refuses an unknown state, an empty draft and one that's too long", () => {
    const code = (body, expected) => assert.throws(() => readDraft(body, guides), e => e.code === expected);
    code({ state: "NY", sections: ANSWERS }, "state_required");
    code({ state: "constructor", sections: ANSWERS }, "state_required");
    code({ state: "FL", sections: { title: "Hi" } }, "draft_too_short");
    code({ state: "FL" }, "draft_too_short");
    code({ state: "FL", document: "word ".repeat(7000) }, "draft_too_long");
  });
  it("numbers the paragraphs of a pasted document without losing text", () => {
    const draft = readDraft({ state: "LA", document: Array.from({ length: 900 }, (_, i) => `Line ${i}`).join("\n\n") }, guides);
    assert.ok(draft.paragraphs.length <= 400);
    assert.match(draft.text, /Line 0\n[^]*Line 899$/);
  });
  it("removes contact details and ID numbers but leaves amounts alone", () => {
    assert.equal(hideContacts("Call (850) 555-0100 or 850-555-0100, a.b@c.org, EIN 12-3456789, SSN 123-45-6789"), "Call [phone removed] or [phone removed], [email removed], EIN [tax ID removed], SSN [number removed]");
    for (const text of ["$1,250,000 for 2026-2027", "$250000 and 1200 students", "FY2026-27", "120 to 150 people"]) assert.equal(hideContacts(text), text);
  });
});

describe("similar past requests", () => {
  const rows = Array.from({ length: 60 }, (_, i) => ({
    id: `FL-FY2026-27-${i}`, state: "FL", year: "FY2026-27", name: i < 40 ? `Youth Mentoring ${i}` : `Water Main ${i}`, organization: i === 5 ? "Mentors, Inc." : `Group ${i}`,
    requested: 100, appropriated: i % 2 ? 50 : null, vetoed: null, status: i % 2 ? "Funded" : i % 4 ? "Vetoed by Governor" : "No budget citation found", countedIn: i === 6 ? { id: "FL-FY2026-27-5", kind: "repeat" } : null,
    hay: i < 40 ? `youth mentoring students ${i}` : `water main pipes ${i}`,
  }));
  const store = { ...fakeStore(), records: async () => ({ records: rows, byId: new Map(rows.map(r => [r.id, r])) }) };

  it("picks requests on the same subject and counts what happened", async () => {
    const found = await similarRequests(draftOf(), store);
    assert.equal(found.compared, 30);
    assert.equal(found.in_budget + found.vetoed <= 30, true);
    assert.equal(found.counted, true);
    assert.ok(found.examples.every(x => x.name.startsWith("Youth Mentoring")));
  });
  it("leaves out repeat filings and the record being tested", async () => {
    const found = await similarRequests(draftOf(), { ...store, records: async () => ({ records: rows.slice(0, 8), byId: new Map() }) }, { exclude: "FL-FY2026-27-1" });
    assert.equal(found.compared, 6);
  });
  it("finds the organization's own past requests even if the name is written differently", async () => {
    assert.deepEqual((await similarRequests(draftOf(), store)).own_past.map(x => x.id), ["FL-FY2026-27-5"]);
  });
  it("counts Florida's earlier years apart, once enough have been read", async () => {
    const older = Array.from({ length: 1200 }, (_, i) => ({ ...rows[i % 60], id: `FL-old-${i}`, year: i % 2 ? "FY2024-25" : "FY2023-24", status: i % 3 ? "In enrolled budget (veto check pending)" : "No budget citation found", countedIn: null }));
    const wording = Object.fromEntries(older.map((r, i) => [r.id, i % 60 < 40 ? "mentoring for students" : "pipes"]));
    const all = { ...store, records: async () => ({ records: [...rows, ...older], byId: new Map() }) };
    const { earlier, compared } = await similarRequests(draftOf(), { ...all, floridaDescriptions: async () => wording });
    assert.equal(compared, 30);
    assert.deepEqual([earlier.compared, earlier.from, earlier.to], [100, "FY2023-24", "FY2024-25"]);
    assert.ok(earlier.in_budget > 50 && earlier.in_budget < 80);
    const few = Object.fromEntries(Object.entries(wording).slice(0, 900));
    assert.equal((await similarRequests(draftOf(), { ...all, floridaDescriptions: async () => few })).earlier, null);
    assert.equal((await similarRequests(draftOf(), { ...all, floridaDescriptions: async () => { throw new Error("not published yet"); } })).earlier, null);
  });
  it("says whether a pattern held in earlier years, or nothing when there are too few", () => {
    const year = (fiscal_year, rate_with, with_n = 200) => ({ fiscal_year, nonprofit: { features: [{ key: "has_match", with_n, without_n: 300, rate_with, rate_without: 50 }] } });
    const years = [year("FY2022-23", 60), year("FY2023-24", 40), year("FY2024-25", 55), year("FY2025-26", 90, 12), year("FY2026-27", 99)];
    assert.match(steadiness(years, "FY2026-27", "has_match"), /more often in 2 of 3\.$/);
    assert.equal(steadiness(years.slice(1), "FY2026-27", "has_match"), "");
  });
  it("doesn't count a share where only awards are published", async () => {
    assert.equal((await similarRequests(draftOf(ANSWERS, "DE"), fakeStore())).counted, false);
  });
});

describe("checking the model's reply", () => {
  it("returns every section in the state's order, and never rates an empty one", () => {
    const review = checkReview(reply([entry("purpose", { rating: "strong" }), entry("title", { rating: "strong" })]), draftOf());
    assert.deepEqual(review.sections.map(s => s.key), guides.FL.sections.map(s => s.key));
    assert.equal(find(review, "purpose").rating, "missing");
    assert.equal(find(review, "title").rating, "strong");
    assert.equal(find(review, "description").rating, "needs_work", "an answer the model skipped still needs a look");
    assert.equal(find(review, "construction").rating, "skipped", "an optional section can stay empty");
  });
  it("holds back wording with a number the person didn't give", () => {
    const run = suggested_text => find(checkReview(reply([entry("description", { suggested_text })]), draftOf()), "description");
    assert.equal(run("The program mentors 40 students in Ward 3.").suggested, "The program mentors 40 students in Ward 3.");
    assert.equal(run("The program mentors forty students, [number] of them in grade [grade, such as 9].").withheld, undefined);
    assert.deepEqual([run("The program mentors 85 students.").suggested, run("The program mentors 85 students.").withheld], ["", "facts"]);
  });
  it("holds back wording copied from another application", () => {
    const texts = new Map([["FL-1", { description: "Our mentors meet weekly with students to build lasting skills for work and life." }]]);
    const s = find(checkReview(reply([entry("description", { suggested_text: "We say our mentors meet weekly with students to build lasting skills." })]), draftOf(), texts), "description");
    assert.deepEqual([s.suggested, s.withheld], ["", "copied"]);
  });
  it("drops predictions but keeps the rest", () => {
    assert.equal(withoutPredictions("Add a target. This will improve your chances. Name the test you'll use."), "Add a target. Name the test you'll use.");
    for (const text of ["You are more likely to be funded.", "There is a 70% chance.", "This guarantees funding.", "It will be funded.", "That helps you win the grant."]) assert.equal(withoutPredictions(text), "", text);
    for (const text of ["Say how likely demand is to grow.", "Give a target, such as 70% of students passing.", "State the award you received in 2024."]) assert.equal(withoutPredictions(text), text);
    const review = checkReview(reply([entry("title", { rating: "strong", finding: "This is likely to be funded." })], { overview: "Your odds are good." }), draftOf());
    assert.equal(review.overview, "");
    assert.equal(find(review, "title").finding, "This answers the question.");
  });
  it("puts pasted paragraphs under the questions they answer, word for word", () => {
    const draft = readDraft({ state: "FL", document: "Youth Mentoring\nWe help 40 students in Ward 3 with weekly mentoring.\nWe ask for $100,000." }, guides);
    const review = checkReview(reply([entry("description", { paragraphs: [2, 2, 99, -1] }), entry("amount", { rating: "missing", paragraphs: [3] }), entry("purpose", { rating: "strong" })]), draft);
    assert.equal(find(review, "description").answer, "We help 40 students in Ward 3 with weekly mentoring.");
    assert.equal(find(review, "amount").rating, "needs_work");
    assert.equal(find(review, "purpose").rating, "missing");
    assert.deepEqual(review.unplaced, ["Youth Mentoring"]);
  });
  it("lists up to three open sections to fix first, using the model's order", () => {
    const review = checkReview(reply([entry("title", { rating: "strong" })], { first_fixes: ["title", "outcomes", "outcomes"] }), draftOf());
    assert.equal(review.first.length, 3);
    assert.equal(review.first[0], "outcomes");
    assert.ok(!review.first.includes("title"));
  });
  it("survives a reply with nothing in it", () => {
    assert.equal(checkReview({}, draftOf()).sections.length, guides.FL.sections.length);
  });
});

describe("figures", () => {
  it("reads the same number written different ways", () => {
    assert.ok(numbersIn("$1.2 million").has(1200000));
    assert.ok(numbersIn("$1,200,000").has(1200000));
    assert.ok(numbersIn("three staff").has(3));
  });
  it("notices a budget that doesn't add up to the request", () => {
    const check = (amount, budget) => budgetProblem({ amount, budget });
    assert.match(check("$100,000", "Salaries $60,000, supplies $30,000"), /add up to \$90,000, but the amount requested is \$100,000/);
    assert.equal(check("$100,000", "Salaries $60,000, supplies $40,000"), null);
    assert.equal(check("100000", "Salaries $60,000, supplies $40,000. Total $100,000"), null);
    assert.match(check("100,000", "Salaries $60,000, supplies $30,000. Total $100,000"), /\$90,000/);
    assert.equal(check("$100,000", "Mostly salaries"), null);
    assert.equal(check("$50,000 one-time and $50,000 ongoing", "Salaries $60,000, supplies $30,000"), null);
  });
});

describe("one review, start to finish", () => {
  const servers = [];
  after(() => { for (const s of servers) { s.closeAllConnections?.(); s.close(); } });
  const store = { ...fakeStore(), coach: async () => guides };
  const good = reply([entry("title", { rating: "strong" }), entry("description", { suggested_text: "We mentor 40 students in Ward 3." })]);

  async function claude(replies) {
    const api = await fakeAnthropic(replies);
    servers.push(api);
    const config = { ...testConfig(), reviewMaxTokens: 16000 }, events = [];
    const client = new Anthropic({ apiKey: "x", baseURL: api.url, maxRetries: 0 });
    return { api, events, go: (extra = {}) => runReview({ write: job => writeWithClaude({ client, config, ...job }), store, draft: draftOf(), emit: e => events.push(e), ...extra }) };
  }
  const text = (value, extra = {}) => replyWith({ content: [{ type: "text", text: typeof value === "string" ? value : JSON.stringify(value) }], ...extra });

  it("sends Claude the rules, the questions and the draft, and returns the checked review", async () => {
    const { api, events, go } = await claude([text(good)]);
    const result = await go();
    assert.equal(result.status, "answered");
    assert.equal(find(result.payload.review, "description").suggested, "We mentor 40 students in Ward 3.");
    assert.ok(result.costMicros > 0 && !("json" in result));
    const { body } = api.requests[0], sent = JSON.parse(body.messages[0].content);
    assert.equal(body.system, COACH_RULES);
    assert.equal(body.output_config.format.type, "json_schema");
    assert.equal(body.max_tokens, 16000);
    assert.equal(body.tools, undefined);
    assert.equal(sent.questions.length, guides.FL.sections.length);
    assert.equal(sent.draft.answers.title, "Youth Mentoring");
    assert.ok(events.some(e => /Reviewing section 2 of 14/.test(e.text)));
  });
  it("tries once more when a reply isn't usable, then gives up", async () => {
    const once = await claude([text("{\"overview\":", { stop_reason: "schema_enforcement_failed" }), text(good)]);
    assert.equal((await once.go()).status, "answered");
    const twice = await claude([text("nope"), text("nope"), text(good)]);
    const failed = await twice.go();
    assert.deepEqual([failed.status, failed.code, twice.api.requests.length], ["failed", "provider_error", 2]);
  });
  it("reports a refusal, a reply that ran out of room, and a cancelled review", async () => {
    assert.equal((await (await claude([text("", { stop_reason: "refusal" })])).go()).status, "refused");
    assert.equal((await (await claude([text("{", { stop_reason: "max_tokens" })])).go()).code, "review_too_long");
    const stop = new AbortController(), held = await claude([replyWith({ content: [{ type: "text", text: "{" }], holdOpen: true })]);
    setTimeout(() => stop.abort(), 150);
    assert.equal((await held.go({ signal: stop.signal })).status, "stopped");
  });

  async function gemini(replies) {
    const requests = [], queue = [...replies];
    const server = http.createServer(async (req, res) => {
      let body = "";
      for await (const data of req) body += data;
      requests.push({ url: req.url, body: JSON.parse(body) });
      const next = queue.shift();
      if (typeof next === "number") { res.writeHead(next, { "content-type": "application/json" }); return res.end(JSON.stringify({ error: { code: next, message: "stand-in", status: "ERROR" } })); }
      res.writeHead(200, { "content-type": "text/event-stream" });
      res.end(`data: ${JSON.stringify({ candidates: [{ content: { role: "model", parts: [{ text: next.text }] }, finishReason: next.reason || "STOP" }], usageMetadata: { promptTokenCount: 1000, candidatesTokenCount: 100 } })}\n\n`);
    });
    await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
    servers.push(server);
    const client = new GoogleGenAI({ apiKey: "x", httpOptions: { baseUrl: `http://127.0.0.1:${server.address().port}` } });
    const config = { ...testConfig({ model: "gemini-3.8-flash", fallbackModels: ["gemini-3.6-flash"], retryDelayMs: 1 }), reviewMaxTokens: 16000 };
    return { requests, go: () => runReview({ write: job => writeWithGemini({ client, config, ...job }), store, draft: draftOf() }) };
  }
  it("works the same way on Gemini", async () => {
    const { requests, go } = await gemini([{ text: JSON.stringify(good) }]);
    const result = await go();
    assert.equal(result.status, "answered");
    assert.equal(find(result.payload.review, "title").rating, "strong");
    const { generationConfig } = requests[0].body;
    assert.equal(generationConfig.responseMimeType, "application/json");
    assert.deepEqual(generationConfig.responseJsonSchema.required, ["overview", "sections", "first_fixes", "mismatches"]);
  });
  it("waits and changes model when Gemini is busy, and handles blocked and cut-off replies", async () => {
    const busy = await gemini([503, 503, { text: JSON.stringify(good) }]);
    assert.equal((await busy.go()).status, "answered");
    assert.match(busy.requests[2].url, /gemini-3\.6-flash/);
    assert.equal((await (await gemini([{ text: "", reason: "SAFETY" }])).go()).status, "refused");
    assert.equal((await (await gemini([{ text: "{", reason: "MAX_TOKENS" }])).go()).code, "review_too_long");
    assert.equal((await (await gemini([400])).go()).code, "server_config");
  });
  it("stays off until the chosen service has a key", () => {
    assert.equal(reviewerFor(readConfig({}), store), null);
    assert.equal(reviewerFor(readConfig({ ADVISOR_PROVIDER: "gemini" }), store), null);
    assert.equal(typeof reviewerFor(readConfig({ GEMINI_API_KEY: "x" }), store), "function");
  });
});

describe("the trial on past applications", () => {
  const live = localStore();
  it("picks real applications, half funded, and never tells the coach which", async () => {
    const chosen = await pickApplications(live, 6);
    assert.equal(chosen.length, 6);
    const asked = [];
    const review = async ({ draft, exclude }) => {
      asked.push({ draft, exclude });
      const sections = draft.guide.sections.map(({ key }) => entry(key, { rating: draft.sections[key]?.length > 90 ? "strong" : "needs_work", suggested_text: key === "outcomes" ? "We will serve 987654 people." : "" }));
      return { status: "answered", costMicros: 1000, payload: { state: "FL", review: checkReview(reply(sections), draft), similar: {} } };
    };
    const { done, summary } = await tryCoach({ store: live, review, count: 6, log() {} });
    assert.equal(summary.finished, 6);
    assert.equal(summary.noticedVague, 6);
    assert.equal(summary.noticedMissing, 6);
    assert.ok(summary.withheld >= 6);
    assert.equal(summary.spentMicros, 12000);
    assert.equal(done.filter(r => r.funded).length, 3);
    for (const { draft, exclude } of asked) {
      assert.ok(chosen.some(c => c.record.id === exclude), "its own record is left out of the comparison");
      assert.doesNotMatch(draft.text, /Vetoed by Governor|Not found in/);
    }
    const sheet = readingSheet(done, guides.FL);
    assert.equal((sheet.match(/^## Application/gm) || []).length, 6);
    assert.doesNotMatch(sheet, /Vetoed by Governor/);
  });
  it("stops at the spending cap", async () => {
    const { summary } = await tryCoach({ store: live, review: async () => ({ status: "failed", code: "busy", costMicros: 600 }), count: 6, capMicros: 1000, log() {} });
    assert.ok(summary.stoppedAtCap && summary.reviews <= 4);
  });
});

describe("wording that is safe to suggest", () => {
  const draft = draftOf({ ...ANSWERS, activities: "Tutoring twice a week, open 24 hours, 7 days a week." });
  const suggest = suggested_text => checkReview({ overview: "", first_fixes: [], mismatches: [], sections: [{ key: "activities", rating: "needs_work", finding: "Vague.", add: ["Say more."], suggested_text, paragraphs: [] }] }, draft).sections.find(s => s.key === "activities");
  it("doesn't mistake lists or everyday phrases for invented figures", () => {
    for (const text of ["1. Assess each student.\n2. Tutor them.\n3) Check in with families.", "Help comes one step at a time, and no one is turned away.", "We're open 24 hours, seven days a week."]) assert.equal(suggest(text).suggested, text);
  });
  it("still holds back figures the person never gave", () => {
    for (const text of ["1. Assess 85 students.", "Tutoring for nine schools.", "The other $924,000 comes from the county."]) assert.equal(suggest(text).withheld, "facts");
  });
});

describe("reading a PDF in the browser", () => {
  const source = fs.readFileSync(path.join(PROJECT_ROOT, "web", "assets", "coach.js"), "utf8").replaceAll("\r", "");
  const { pdfLines, pdfText } = new Function(`${source.slice(source.indexOf("/** One page as lines"), source.indexOf("/** A .docx is a zip file."))}; return { pdfLines, pdfText };`)();
  const at = (str, x, y, width, height = 10) => ({ str, width, height, transform: [height, 0, 0, height, x, y] });
  const page = (items, boxes = []) => pdfText([pdfLines(items, boxes)]);
  it("puts headings back above their text and joins wrapped lines", () => {
    assert.equal(page([at("2. Outcome", 50, 640, 60), at("1. Purpose", 50, 700, 60), at("We mentor young people who need steady", 50, 685, 480), at("support after school.", 50, 672, 110), at("Better grades.", 50, 625, 80)]),
      "1. Purpose\nWe mentor young people who need steady support after school.\n2. Outcome\nBetter grades.");
  });
  it("keeps table rows on their own lines", () => {
    assert.equal(page([at("Salaries", 50, 700, 40), at("$150,000", 480, 700, 50), at("Supplies", 50, 687, 40), at("$20,000", 480, 687, 50)]), "Salaries $150,000\nSupplies $20,000");
  });
  it("puts typed form answers under their question", () => {
    const box = (fieldValue, y) => ({ subtype: "Widget", fieldValue, rect: [50, y, 500, y + 20] });
    assert.equal(page([at("Title of project", 50, 700, 80), at("Amount", 50, 650, 40)], [box("$250,000", 625), box("Youth Mentoring", 675), box("", 600)]), "Title of project\nYouth Mentoring\nAmount\n$250,000");
  });
  it("leaves two-column pages in the order they were written", () => {
    assert.equal(page([at("Left one.", 50, 700, 200), at("Left two.", 50, 680, 200), at("Right one.", 330, 700, 200), at("Right two.", 330, 680, 200)]), "Left one.\nLeft two.\nRight one.\nRight two.");
  });
  it("drops page numbers and repeated headings only", () => {
    const pages = [1, 2, 3].map(n => pdfLines([at("Our draft", 50, 780, 60), at(`Part ${n}.`, 50, 700, 40), at("We meet weekly.", 50, 660, 80), at("Thank you.", 50, 600, 60), at("Contact us.", 50, 560, 60), at(`Page ${n} of 3`, 280, 30, 50)], []));
    assert.equal(pdfText(pages).match(/We meet weekly\./g).length, 3);
    assert.doesNotMatch(pdfText(pages), /Our draft|Page \d/);
  });
});
