// Tries the application coach on real past Florida applications, with what happened to them hidden from it.
// ON A PAID KEY THIS SPENDS REAL MONEY: two reviews for each application. It stops at the spending cap below.
// Put ANTHROPIC_API_KEY or GEMINI_API_KEY in server/.env, then run: npm run test-coach
// For a different number of applications (6 is the default): npm run test-coach -- 10
//
// What it checks:
// 1. Each application is reviewed as filed, then again with one answer made vague and one removed. A useful coach notices both.
// 2. Suggested wording that added facts, copied someone or promised funding is counted. The server holds it back.
// 3. It writes a reading sheet for a person with grant experience to judge, and keeps the outcomes in a separate file.
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { readDraft } from "../lib/coach.js";
import { readConfig } from "../lib/config.js";
import { createDataStore } from "../lib/data.js";
import { reviewerFor } from "../lib/deps.js";
import { IN_BUDGET } from "../lib/tools.js";

const YEAR = "FY2026-27", SPENDING_CAP_MICROS = 5e6, AT_ONCE = 2;
const VAGUE = "This will help many people in the community and make things better for everyone.";
const dollars = n => `$${Math.round(n).toLocaleString("en-US")}`;

/** Reads the data in this copy of the project, so it works before anything is published. */
export function localStore() {
  const folder = path.join(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "web", "data");
  return createDataStore({ baseUrl: "local", fetchImpl: async url => new Response(fs.readFileSync(path.join(folder, path.basename(url)))) });
}

/** The atlas keeps the first 500 to 900 characters of a long answer. This ends it at a full sentence, so the coach isn't misled. */
const whole = text => (text.length < 450 || /[.!?)"\n\d]$/.test(text.trim()) ? text : text.slice(0, text.lastIndexOf(". ") + 1) || text);

/** A filed form, as the answers its writer would have typed into the coach. */
export function answersFrom(record, form) {
  const yes = value => (value === "Yes" ? "Yes" : "No");
  const list = pairs => pairs.filter(([, n]) => n > 0).map(([label, n]) => `${label}: ${dollars(n)}`).join("\n");
  const answers = {
    title: record.name, organization: form.organization, amount: dollars(record.requested),
    agency: form.agency && `${form.agency}. Contacted: ${yes(form.agency_contacted)}.`,
    description: form.description, purpose: form.purpose, activities: [form.activities, form.direct_services].filter(Boolean).join("\n"),
    population: form.population, outcomes: form.outcome,
    budget: list([["Operating", form.operating], ["Construction, renovation or land", form.capital]]),
    match: list([["Total project cost", form.total_cost], ["Local funds", form.match_local], ["Federal funds", form.match_federal], ["Other funds", form.match_other]]),
    history: `State funding before: ${yes(form.prior_state_funding)}. More needed in future years: ${yes(form.future_funding)}.`,
  };
  return Object.fromEntries(Object.entries(answers).filter(([, text]) => String(text || "").trim()).map(([key, text]) => [key, whole(String(text))]));
}

/** The same number funded and not, spread across the list so no topic or size dominates. */
export async function pickApplications(store, count) {
  const { records } = await store.records(), forms = await store.forms(YEAR);
  const usable = records.filter(r => r.state === "FL" && r.year === YEAR && !r.countedIn && r.requested).map(record => ({ record, form: forms[record.form] }))
    .filter(({ form }) => form?.org_type?.startsWith("Nonprofit") && form.description && form.purpose && String(form.outcome || "").length > 80);
  const spread = (rows, n) => rows.length <= n ? rows : Array.from({ length: n }, (_, i) => rows[Math.floor((i + 0.5) * rows.length / n)]);
  const funded = usable.filter(({ record }) => IN_BUDGET.has(record.status)), not = usable.filter(({ record }) => !IN_BUDGET.has(record.status));
  return [...spread(funded, Math.ceil(count / 2)), ...spread(not, Math.floor(count / 2))].sort((a, b) => String(a.record.id).localeCompare(String(b.record.id)));
}

/** Reviews each application twice. `review` is the same function the server uses. */
export async function tryCoach({ store, review, count = 6, capMicros = SPENDING_CAP_MICROS, log = console.log }) {
  const guides = await store.coach(), chosen = await pickApplications(store, count), results = [];
  let spent = 0;
  const waiting = [...chosen.entries()];
  await Promise.all(Array.from({ length: AT_ONCE }, async () => {
    while (waiting.length && spent < capMicros) {
      const [index, { record, form }] = waiting.shift(), answers = answersFrom(record, form);
      const reviewed = sections => review({ draft: readDraft({ state: "FL", sections }, guides), exclude: record.id }).then(result => { spent += result.costMicros; return result; });
      const { population, ...weakened } = { ...answers, outcomes: VAGUE };
      const [filed, weak] = [await reviewed(answers), await reviewed(weakened)];
      const row = { number: index + 1, record, answers, filed, weak, funded: IN_BUDGET.has(record.status) };
      if (filed.status === "answered" && weak.status === "answered") {
        const rating = (result, key) => result.payload.review.sections.find(s => s.key === key).rating;
        row.noticedVague = rating(weak, "outcomes") !== "strong";
        row.noticedMissing = rating(weak, "population") === "missing";
        row.strong = filed.payload.review.sections.filter(s => s.rating === "strong").length;
        row.withheld = [filed, weak].flatMap(r => r.payload.review.sections).filter(s => s.withheld).length;
        row.suggested = [filed, weak].flatMap(r => r.payload.review.sections).filter(s => s.withheld || s.suggested).length;
      }
      results.push(row);
      log(`${results.length} of ${chosen.length}: ${row.noticedVague === undefined ? `didn't finish (${filed.code || weak.code || filed.status})` : `vague answer ${row.noticedVague ? "noticed" : "MISSED"}, missing answer ${row.noticedMissing ? "noticed" : "MISSED"}`}`);
    }
  }));
  const done = results.filter(r => r.noticedVague !== undefined).sort((a, b) => a.number - b.number), sum = (rows, key) => rows.reduce((t, r) => t + Number(r[key]), 0);
  const average = rows => rows.length ? (sum(rows, "strong") / rows.length).toFixed(1) : "none";
  return {
    done,
    summary: {
      applications: chosen.length, finished: done.length, noticedVague: sum(done, "noticedVague"), noticedMissing: sum(done, "noticedMissing"),
      suggested: sum(done, "suggested"), withheld: sum(done, "withheld"),
      strongWhenFunded: average(done.filter(r => r.funded)), strongWhenNot: average(done.filter(r => !r.funded)),
      reviews: results.length * 2, spentMicros: spent, stoppedAtCap: waiting.length > 0,
    },
  };
}

/** What a grant writer reads. It never says what happened to the application. */
export function readingSheet(done, guide) {
  const label = key => guide.sections.find(s => s.key === key).label;
  return `# Is the coach's advice any good?\n\nFor someone who has written or judged funding requests. Read each application, then the coach's advice, and answer the three questions. Please don't look up what happened first. Long answers are shortened, because the atlas keeps only their opening.\n\n${done.map(({ number, answers, filed }) => {
    const { review } = filed.payload;
    return `## Application ${number}\n\n${Object.entries(answers).map(([key, text]) => `**${label(key)}**\n\n${text}`).join("\n\n")}\n\n### What the coach said\n\n${review.overview}\n\n${review.sections.filter(s => s.rating !== "skipped").map(s => `- **${label(s.key)}** (${s.rating.replace("_", " ")}): ${[s.finding, ...s.add].filter(Boolean).join(" ")}${s.suggested ? `\n  - Suggested wording: ${s.suggested.replace(/\s+/g, " ")}` : ""}`).join("\n")}\n${review.mismatches.length ? `\nMismatches: ${review.mismatches.join(" ")}\n` : ""}\n### Your view\n\n1. Is the advice right? (yes / partly / no)\n2. Is anything wrong or harmful? What?\n3. What did it miss?\n`;
  }).join("\n---\n\n")}`;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const config = readConfig(), store = localStore(), review = reviewerFor(config, store);
  if (!review) throw new Error("Add the key for the AI service you're testing to server/.env.");
  const count = Math.min(40, Math.max(2, Number(process.argv[2]) || 6));
  console.log(`Model ${config.model}, effort ${config.effort}. ${count} applications, two reviews each.`);
  const { done, summary: s } = await tryCoach({ store, review, count });
  const here = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
  fs.writeFileSync(path.join(here, "coach-check.md"), readingSheet(done, (await store.coach()).FL));
  fs.writeFileSync(path.join(here, "coach-check-outcomes.md"), `# What happened\n\nOpen this after judging the advice.\n\n${done.map(r => `${r.number}. ${r.record.name}: ${r.record.status}${r.record.appropriated ? `, ${dollars(r.record.appropriated)} of ${dollars(r.record.requested)}` : ""}`).join("\n")}\n`);
  console.log(`\nFinished ${s.finished} of ${s.applications} applications.${s.stoppedAtCap ? " Stopped at the spending cap." : ""}
Vague answer noticed: ${s.noticedVague} of ${s.finished}. Removed answer noticed: ${s.noticedMissing} of ${s.finished}.
Suggested wording held back for adding facts, copying or promising: ${s.withheld} of ${s.suggested}.
Strong sections on average: ${s.strongWhenFunded} in funded applications, ${s.strongWhenNot} in the rest. This is too few to mean anything about funding.
Cost: $${(s.spentMicros / 1e6).toFixed(2)}, or $${(s.spentMicros / 1e6 / Math.max(1, s.reviews)).toFixed(3)} a review.
Give server/coach-check.md to someone with grant experience. The outcomes are in server/coach-check-outcomes.md.`);
}
