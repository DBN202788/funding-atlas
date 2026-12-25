/* The organization lookup. It loads after atlas.js and uses its helpers. The searching is in orgs.js.
   What a new organization types here stays on the page: it's never sent, saved or put in the address. */
import { closestRequests, findOrgs, hasFeature, KIND_NAMES, similarNames, subjectOf, subjectOfRequest, sumUp } from "./orgs.js";

const FIRST_ROWS = 8, MIN_WORDS = 3, MIN_FUNDED = 3;
// What a person can act on, in the order the form asks for it.
const TO_PREPARE = [
  ["states_number_served", "Say how many people you'll serve", "Give one number and how you worked it out."],
  ["names_measurement_method", "Say how you'll measure results", "Name the survey, test or record you'll use, and who collects it."],
  ["numeric_outcome_target", "Set a target someone can check", "For example, the share of students who finish the program."],
  ["has_match", "List the other money behind the project", "Include grants, donations and donated services, with amounts."],
  ["agency_contacted", "Contact the state agency before you file", "The form asks whether you have."],
];
let index = null, find = null, now = { org: null, request: null, text: "", name: "", kind: "", mode: "find", every: false };

const plural = (n, one, many = one + "s") => `${n.toLocaleString()} ${n === 1 ? one : many}`;
const listOf = items => items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;
const orgLink = org => `organizations.html?${new URLSearchParams({ org: org.key })}`;
const recordOf = request => byId.get(request.id);
const kindName = kind => (KIND_NAMES[kind] || "Organizations").toLowerCase();

/* ---------- Finding an organization ---------- */
function drawFinder() {
  const { mode } = now;
  find.innerHTML = `<div class="seg-control" role="group" aria-label="How to look"><button type="button" data-how="find" aria-pressed="${mode === "find"}">Find an organization</button><button type="button" data-how="new" aria-pressed="${mode === "new"}">Describe a new one</button></div>
    ${mode === "find" ? `<div class="org-find"><form class="lookup-big" role="search" id="oForm">
        <label for="oQ">${icon("search")}<span class="sr-only">Organization name</span><input id="oQ" type="search" role="combobox" aria-expanded="false" aria-controls="oList" aria-autocomplete="list" placeholder="Organization name…" autocomplete="off" spellcheck="false" enterkeyhint="search"></label>
        <button class="btn" type="submit">Look up</button></form>
        <div class="org-list" id="oPop" hidden><ul id="oList" class="palette-list" role="listbox" aria-label="Matching organizations"></ul></div></div>
      <p class="small ink2" id="oNote" role="status">${coverage()}</p>`
    : `<form class="org-new" id="oNew">
        <label class="field">What will the money pay for?<span class="hint" id="oTextHint">Two or three sentences: what you'll do, for whom, and where. This stays on this page.</span><textarea id="oText" rows="4" maxlength="3000" aria-describedby="oTextHint oNewNote">${esc(now.text)}</textarea></label>
        <div class="org-new-row"><label class="field">Kind of organization<select id="oKind">${Object.entries(KIND_NAMES).map(([k, label]) => `<option value="${k}"${k === (now.newKind || "nonprofit") ? " selected" : ""}>${label}</option>`).join("")}</select></label>
        <label class="field">Its name, if it has one<input type="text" id="oName" maxlength="150" autocomplete="organization" value="${esc(now.name)}"></label>
        <button class="btn" type="submit">See similar organizations</button></div>
        <p class="small ink2" id="oNewNote" role="status"></p></form>`}`;
  find.querySelectorAll("[data-how]").forEach(b => b.onclick = () => { if (b.dataset.how === mode) return; now = { ...now, mode: b.dataset.how, org: null, request: null }; history.pushState(null, "", "organizations.html"); drawFinder(); drawResult(); find.querySelector(`[data-how="${now.mode}"]`).focus(); });
  if (mode === "find") startCombobox(); else $("#oNew").onsubmit = e => { e.preventDefault(); describe(); };
}
function coverage() {
  const partial = index.years.filter((_, i) => index.read[i] < index.listed[i]);
  return `${plural(index.orgs.length, "organization")} from ${index.total.toLocaleString()} Florida request forms, ${esc(index.years[0])} to ${esc(index.years.at(-1))}.${partial.length ? ` Forms from ${esc(listOf(partial))} are still being read.` : ""}`;
}
function startCombobox() {
  const input = $("#oQ"), list = $("#oList"), pop = $("#oPop"), note = $("#oNote");
  let at = -1, found = [];
  const close = () => { pop.hidden = true; at = -1; input.setAttribute("aria-expanded", "false"); input.removeAttribute("aria-activedescendant"); };
  const draw = () => {
    const q = input.value.trim(); at = -1; input.removeAttribute("aria-activedescendant");
    if (q.length < 2) { close(); note.textContent = coverage(); return; }
    found = findOrgs(index, q);
    if (!found.length) { close(); note.innerHTML = `No Florida form we've read names “${esc(q)}”. Try fewer words, <button class="textlink" type="button" id="oDescribe">describe the organization instead</button>, or <a href="${esc(recordsUrl(q))}">search every state's records</a>.`; $("#oDescribe").onclick = () => { now = { ...now, mode: "new", name: q, org: null, request: null }; drawFinder(); drawResult(); $("#oText").focus(); }; return; }
    list.innerHTML = found.map((o, i) => `<li role="option" id="oo-${i}" aria-selected="false"><span class="po"><span class="t">${esc(o.name)}</span><span class="m">${esc([o.county && (o.county === "Statewide" ? "Statewide" : o.county + " County"), o.type].filter(Boolean).join(" · "))}</span><span class="o small muted">${plural(o.requests.length, "request")}</span></span></li>`).join("");
    pop.hidden = false; input.setAttribute("aria-expanded", "true");
    note.textContent = `${plural(found.length, "organization")} shown. Use the arrow keys to choose one.`;
  };
  const move = step => {
    if (pop.hidden) return;
    at = (at + step + found.length + (at < 0 && step < 0 ? 1 : 0)) % found.length;
    [...list.children].forEach((li, i) => li.setAttribute("aria-selected", i === at));
    input.setAttribute("aria-activedescendant", `oo-${at}`); list.children[at].scrollIntoView({ block: "nearest" });
  };
  input.oninput = draw;
  input.onfocus = () => { if (input.value.trim() && pop.hidden) draw(); };
  input.onkeydown = e => { if (e.key === "ArrowDown") { e.preventDefault(); if (pop.hidden) draw(); move(1); } else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); } else if (e.key === "Escape" && !pop.hidden) { e.preventDefault(); close(); } };
  input.onblur = close;
  list.onmousedown = e => e.preventDefault();
  list.onclick = e => { const li = e.target.closest("[role=option]"); if (li) choose(found[[...list.children].indexOf(li)]); };
  $("#oForm").onsubmit = e => { e.preventDefault(); if (pop.hidden) draw(); const pick = found[at] || (input.value.trim().length > 1 && found[0]); if (pick) choose(pick); };
  const choose = org => { close(); input.value = org.name; note.textContent = coverage(); show(org); };
}
function show(org, push = true) {
  now = { ...now, mode: "find", org, request: org.requests.at(-1), kind: org.kind, every: false, all: false };
  if (push) history.pushState(null, "", orgLink(org));
  drawResult(true);
}
function describe() {
  const text = $("#oText").value.trim(), subject = subjectOf(index, text), note = $("#oNewNote");
  now = { ...now, text, name: $("#oName").value.trim(), newKind: $("#oKind").value, kind: $("#oKind").value, every: false };
  if (subject.size < MIN_WORDS) { note.textContent = "Say a little more, such as who you'll serve and what you'll do for them."; $("#oText").focus(); return; }
  note.textContent = "";
  drawResult(true);
}

/* ---------- What the records show ---------- */
function historyPart(org) {
  const rows = org.requests.map(recordOf).filter(Boolean).reverse(), x = statusSplit(rows), filed = new Set(rows.map(r => r.year));
  const years = index.years.map((year, i) => {
    const own = rows.filter(r => r.year === year), asked = requestedOnce(own).total, got = own.reduce((sum, r) => sum + (FUNDED.has(r.status) && r.appropriated || 0), 0);
    return { label: year.replace("FY", ""), asked, got, gap: own.length ? asked || got ? "" : "No amount" : index.read[i] < index.listed[i] ? "Not all read" : "None", tip: `${year}: asked for ${money(asked)}, ${got ? money(got) + " budgeted" : "nothing budgeted"}` };
  });
  const shown = now.all ? rows : rows.slice(0, FIRST_ROWS);
  return ["history", "What it asked for, and what happened", `
    ${filed.size > 1 ? `<div class="stack">${legend([["asked", "Asked for"], ["funded", "Budgeted"]])}${yearsChart(years, "Amounts asked for and budgeted each year")}</div>` : ""}
    ${splitBarKey([{ cls: "funded", n: x.f, label: "funded" }, { cls: "vetoed", n: x.v, label: "vetoed" }, { cls: "none", n: x.o, label: "with no budget citation" }])}
    <div class="table-wrap" tabindex="0" role="region" aria-label="Requests from this organization"><table class="res"><thead><tr><th scope="col">Request</th><th scope="col">Year</th><th scope="col" class="num">Asked</th><th scope="col" class="num">Budgeted</th><th scope="col">Outcome</th></tr></thead><tbody>
      ${shown.map(r => `<tr><td><button class="recname" type="button" data-id="${esc(r.id)}">${esc(r.name)}</button>${r.countedIn ? `<div class="recmeta">Filed more than once</div>` : ""}</td><td data-label="Year">${esc(r.year)}</td><td class="num" data-label="Asked">${money(r.requested)}</td><td class="num" data-label="Budgeted">${money(r.appropriated)}</td><td>${pill(r.status)}</td></tr>`).join("")}</tbody></table></div>
    ${rows.length > shown.length ? `<div><button class="btn quiet" type="button" id="oAll">Show all ${rows.length} requests</button></div>` : ""}
    <p class="small muted">A request with no citation may still have been funded under other wording. Earlier years and other states list requests by project name, so <a href="${esc(recordsUrl(org.name.replace(/[.,]?\s*(inc|llc|corp)\.?$/i, "").replace(/[^\w\s&'-]/g, " ")))}">search every record for this name</a>.</p>`];
}
function similarPart(matches, sum) {
  const { org, request, kind, every } = now, shown = every ? matches : matches.slice(0, FIRST_ROWS);
  const controls = `<div class="org-compare">${org && org.requests.length > 1 ? `<label class="field">Compare this request<select id="oRequest">${[...org.requests].reverse().map(r => [r, recordOf(r)]).filter(x => x[1]).map(([r, rec]) => `<option value="${esc(r.id)}"${r === request ? " selected" : ""}>${esc(`${rec.year}: ${rec.name}`)}</option>`).join("")}</select></label>` : ""}
    <label class="field">With requests from<select id="oWith">${[["", "Every kind of organization"], ...Object.entries(KIND_NAMES)].map(([k, label]) => `<option value="${k}"${k === kind ? " selected" : ""}>${label}</option>`).join("")}</select></label></div>`;
  if (!matches.length) return ["similar", "Similar organizations", `${controls}<p class="serif">No close matches among ${esc(kindName(kind))}. ${org ? "Try every kind of organization, or another request." : "Try every kind of organization, or describe the work in other words."}</p>`];
  const awards = sum.typical_award == null ? "" : sum.funded > 2 ? ` Half the funded ones got ${short(sum.typical_award)} or more, within a range of ${short(sum.smallest_award)} to ${short(sum.largest_award)}.` : ` The funded ${sum.funded === 1 ? "one got" : "ones got up to"} ${short(sum.largest_award)}.`;
  return ["similar", "Similar organizations", `${controls}
    <p class="lede">These are the closest requests from ${plural(matches.length, "other organization")}, by what the forms say.${sum.typical_request ? ` Half asked for ${short(sum.typical_request)} or more.` : ""}${awards}</p>
    ${splitBarKey([{ cls: "funded", n: sum.funded, label: "funded" }, { cls: "vetoed", n: sum.vetoed, label: "vetoed" }, { cls: "none", n: sum.uncited, label: "with no budget citation" }])}
    <div class="table-wrap" tabindex="0" role="region" aria-label="Similar organizations"><table class="res"><thead><tr><th scope="col">Organization and request</th><th scope="col">Words in common</th><th scope="col" class="num">Asked</th><th scope="col" class="num">Budgeted</th><th scope="col">Outcome</th></tr></thead><tbody>
      ${shown.map(m => `<tr><td><button class="recname" type="button" data-id="${esc(m.record.id)}">${esc(m.record.name)}</button><div class="recmeta"><a href="${esc(orgLink(m.org))}">${esc(m.org.name)}</a> · ${esc(m.record.year)}</div></td><td class="small ink2" data-label="In common">${esc(m.shared.slice(0, 5).join(", "))}</td><td class="num" data-label="Asked">${money(m.record.requested)}</td><td class="num" data-label="Budgeted">${money(m.record.appropriated)}</td><td>${pill(m.record.status)}</td></tr>`).join("")}</tbody></table></div>
    ${matches.length > shown.length ? `<div><button class="btn quiet" type="button" id="oEvery">Show all ${matches.length}</button></div>` : ""}
    <p class="small muted">Matched by shared words, so some won't be truly alike. This shows what happened, not why, and it doesn't predict your result.</p>`];
}
function coveredPart(matches, sum) {
  const funded = matches.filter(m => FUNDED.has(m.record.status)), year = pickCompare(), all = year?.nonprofit?.features || [];
  if (!funded.length) return null;
  const showAll = now.kind === "nonprofit" && all.length, own = now.org && now.request, enough = funded.length >= MIN_FUNDED;
  const topics = new Map();
  for (const m of funded) for (const i of m.request.words) topics.set(i, (topics.get(i) || 0) + 1);
  const common = [...topics].filter(x => x[1] > 2).sort((a, b) => b[1] - a[1] || index.weights[b[0]] - index.weights[a[0]]).slice(0, 14);
  return ["covered", "What the funded ones covered", `
    ${enough ? "" : `<p class="serif">Only ${funded.length === 1 ? "one similar request was" : `${funded.length} similar requests were`} funded, too few to show a pattern.${showAll ? " This shows funded nonprofits as a whole instead." : ""}</p>`}
    ${enough || showAll ? `<div class="table-wrap" tabindex="0" role="region" aria-label="What the funded applications included"><table class="cmp org-covered"><thead><tr><th scope="col">On the form</th>${own ? `<th scope="col">The request compared</th>` : ""}${enough ? `<th scope="col">Similar funded requests</th>` : ""}${showAll ? `<th scope="col" class="num">All funded nonprofits, <span class="nowrap">${esc(year.fiscal_year)}</span></th>` : ""}</tr></thead><tbody>
      ${sum.features.map(f => { const of = all.find(x => x.key === f.key); return `<tr><th scope="row">${esc(f.label)}</th>${own ? `<td>${hasFeature(index, now.request, f.key) ? `<span class="mark funded">${icon("check")}Yes</span>` : `<span class="mark none">${icon("dash")}Not found</span>`}</td>` : ""}${enough ? `<td><span class="org-share"><span class="track" aria-hidden="true"><span class="seg funded" style="width:${f.funded_with / funded.length * 100}%"></span></span><span class="num">${f.funded_with} of ${funded.length}</span></span></td>` : ""}${showAll ? `<td class="num">${of?.funded == null ? "—" : of.funded + "%"}</td>` : ""}</tr>`; }).join("")}</tbody></table></div>` : ""}
    ${common.length ? `<div class="stack tight"><h3>Subjects that come up in more than two of them</h3><p class="serif org-topics">${common.map(([i, n]) => `<span>${esc(index.words[i][0])} <span class="small muted num">${n}</span></span>`).join(" ")}</p></div>` : ""}
    <div class="stack tight"><h3>Read the closest funded applications</h3><div class="list-rows">${funded.slice(0, 4).map(m => `<div><span class="org-read"><button class="recname" type="button" data-id="${esc(m.record.id)}">${esc(m.record.name)}</button><span class="recmeta">${esc(m.org.name)} · ${esc(m.record.year)} · ${m.record.appropriated == null ? "amount not stated" : short(m.record.appropriated)}</span></span><a class="btn quiet" href="${esc(safeUrl(m.record.url))}" target="_blank" rel="noopener">Original form<span class="sr-only"> for ${esc(m.record.name)}</span>${icon("out")}</a></div>`).join("")}</div></div>
    <p class="small muted">These are patterns, not reasons: the record doesn't explain decisions. “Yes” and “Not found” come from automatic checks of each form, so confirm against the original. Learn from the structure, then write your own.</p>`];
}
function preparePart() {
  const { org, request } = now, has = key => org && request && hasFeature(index, request, key);
  const items = TO_PREPARE.map(item => [...item, has(item[0])]).sort((a, b) => a[3] - b[3]);
  return ["prepare", "What to prepare", `
    <ul class="org-prepare">${items.map(([, title, how, done]) => `<li>${org ? done ? `<span class="mark funded">${icon("check")}On the form</span>` : `<span class="mark none">${icon("dash")}Not found</span>` : ""}<span><b>${esc(title)}</b><span>${esc(how)}</span></span></li>`).join("")}</ul>
    <div class="row">${membersWanted() ? `<button class="btn" type="button" id="oCoach">Write it with the coach</button>` : ""}<button class="btn quiet" type="button" id="oAsk"${advisorWanted() ? "" : " hidden"}>Ask the advisor</button><a class="btn quiet" href="guides.html" id="oGuide">Florida's dates and checklist</a></div>
    ${membersWanted() ? `<p class="small muted">The coach asks each question on Florida's form and shows what's missing. It ${session ? "uses your membership's questions" : "needs an account"}. Nothing from another group's application is copied into yours.</p>` : ""}`];
}
function drawResult(focus = false) {
  const box = $("#oResult"), { org, mode, text } = now;
  document.title = `${org ? org.name + " · " : ""}Organizations · Legislative Funding Atlas`;
  if (mode === "find" ? !org : !text || subjectOf(index, text).size < MIN_WORDS) { box.innerHTML = mode === "find" ? starters() : ""; return; }
  const subject = org ? subjectOfRequest(now.request) : subjectOf(index, text);
  const matches = closestRequests(index, byId, subject, { kind: now.kind, exclude: org?.key }), sum = sumUp(index, matches, FUNDED);
  const alike = org ? similarNames(index, org) : [];
  box.innerHTML = `<div class="org-head"><h2 tabindex="-1" id="oTitle">${esc(org ? org.name : now.name || "Your organization")}</h2>
      <p class="ink2">${org ? esc([org.county && (/Statewide|,/.test(org.county) ? org.county : org.county + " County"), org.type, plural(org.requests.length, "request")].filter(Boolean).join(" · ")) : "New to Florida's records. Based on what you wrote."}</p>
      ${alike.length ? `<p class="small">Names that look alike: ${alike.map(o => `<a href="${esc(orgLink(o))}">${esc(o.name)}</a>`).join(", ")}. They may be the same group or a different one.</p>` : ""}</div>
    ${parts([org && historyPart(org), similarPart(matches, sum), coveredPart(matches, sum), preparePart()])}`;
  wire();
  if (focus) { $("#oTitle").focus({ preventScroll: true }); $("#oTitle").scrollIntoView({ block: "start" }); }
}
/** Redraws after a choice, and puts the keyboard back on the same control. */
const redraw = (change, back) => { now = { ...now, ...change }; drawResult(); $(back)?.focus({ preventScroll: true }); };
function wire() {
  const on = (id, event, run) => { const el = $("#" + id); if (el) el["on" + event] = run; };
  on("oRequest", "change", e => redraw({ request: now.org.requests.find(r => r.id === e.target.value), every: false }, "#oRequest"));
  on("oWith", "change", e => redraw({ kind: e.target.value, every: false }, "#oWith"));
  // The button goes away once pressed, so the keyboard moves to the first row it added.
  on("oAll", "click", () => redraw({ all: true }, `#history tbody tr:nth-child(${FIRST_ROWS + 1}) .recname`));
  on("oEvery", "click", () => redraw({ every: true }, `#similar tbody tr:nth-child(${FIRST_ROWS + 1}) .recname`));
  on("oGuide", "click", () => store.set("atlas.ready", "FL"));
  on("oCoach", "click", () => { store.set("atlas.toCoach", { state: "FL", organization: now.org ? now.org.name : now.name, services: now.org ? "" : now.text }); if (session) location.href = "app.html#coach"; else goSignIn("app.html#coach"); });
  on("oAsk", "click", () => {
    if (!sample && !session) { goSignIn(now.org ? `organizations.html?org=${encodeURIComponent(now.org.key)}` : "organizations.html"); return; }
    if (now.org) askInChat(`What can ${now.org.name} learn from similar organizations?`, `Use organization_history for "${now.org.name}", then similar_organizations for the same name. Then say, for a Florida request: (1) what it asked for before and what happened, (2) how similar organizations fared, with counts and limits, (3) what the funded ones' forms commonly included that its latest form doesn't, as patterns and not reasons, (4) the three things most worth preparing. Read up to two funded forms with get_application if it helps. Don't estimate its chance of funding.`);
    else askInChat("What can a new organization learn from similar ones?", `Use similar_organizations with this description. Then say, for a first Florida request: (1) how similar organizations fared, with counts and limits, (2) what the funded ones' forms commonly included, as patterns and not reasons, (3) the three things most worth preparing. Read up to two funded forms with get_application if it helps. Don't estimate its chance of funding.\n\nDESCRIPTION:\n${now.text.slice(0, 1500)}`);
  });
}
function starters() {
  const yearsOf = o => new Set(o.requests.map(r => r.year)).size;
  const regulars = index.orgs.filter(o => o.kind === "nonprofit").map(o => [yearsOf(o), o]).sort((a, b) => b[0] - a[0] || b[1].requests.length - a[1].requests.length).slice(0, 8).map(x => x[1]);
  return `<section class="stack org-start"><h2>Nonprofits that ask most often</h2><div class="list-rows">${regulars.map(o => { const x = statusSplit(o.requests.map(recordOf).filter(Boolean)); return `<div><a class="t" href="${esc(orgLink(o))}">${esc(o.name)}</a><span class="small ink2 num">${plural(o.requests.length, "request")} in ${yearsOf(o)} years, ${x.f} funded</span></div>`; }).join("")}</div></section>`;
}

/* ---------- Start ---------- */
function fromAddress() {
  const params = new URLSearchParams(location.search), id = params.get("request"), key = params.get("org");
  const org = id ? index.orgs.find(o => o.requests.some(r => r.id === id)) : index.byKey.get(key);
  if (org) { show(org, false); if (id) now.request = org.requests.find(r => r.id === id); }
  else now = { ...now, org: null, request: null, mode: now.mode === "new" && !key && !id ? "new" : "find" };
  drawFinder(); drawResult();
  if (org) $("#oQ").value = org.name;
  else if (key || id) $("#oNote").textContent = "That organization isn't in the forms we've read. Search for it by name.";
}
(async () => {
  try {
    await Promise.all([loadMeta(), loadRecords()]);
    const [loaded, compared] = await Promise.all([loadOrgs(), fetch("data/compare.json").then(r => r.ok ? r.json() : []).catch(() => [])]);
    index = loaded.index; compareData ||= compared;
  } catch { view().innerHTML = `<div class="stack"><h2>The organizations didn't load</h2><p class="serif">Reload the page to try again. If it keeps happening, the data file may be missing from this copy.</p></div>`; return; }
  view().innerHTML = `<div id="oFind" class="stack"></div><div id="oResult"></div>`;
  find = $("#oFind");
  $("#oResult").addEventListener("click", e => { const t = e.target.closest("[data-id]"); if (t) openRecord(t.dataset.id); });
  fromAddress();
  addEventListener("popstate", fromAddress);
  // Signing in finishes after the page is drawn, and it changes what the last section offers.
  document.addEventListener("atlas:account", () => { if (now.org || now.text) drawResult(); });
})();
