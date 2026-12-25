/* The application coach, in the member workspace. It loads after atlas.js and uses its helpers.
   Everything typed stays in this browser until the person asks for a review or saves to their account. */
const COACH_MAX = 30000;
let coachGuides = null, coachYears = null, coachRun = null, coachNote = "", coachPaste = "", coachUndo = {};
let coach = readCoach();

function readCoach() {
  const saved = store.get(COACH_KEY, null);
  const base = { state: "FL", at: "", mode: "write", answers: {}, ticks: {}, review: null, similar: null, checked: {}, savedId: null, dirty: false };
  return saved && typeof saved === "object" && saved.answers ? { ...base, ...saved } : base;
}
const keepCoach = () => store.set(COACH_KEY, coach);
const coachGuide = () => coachGuides[coach.state];
const answerTo = key => String(coach.answers[key] || "").trim();
const coachStarted = () => Object.values(coach.answers).some(text => String(text).trim());
const coachUnsaved = () => coach.dirty && coachStarted();
const coachBusy = () => Boolean(coachRun);
/** Answers written for another state's questions. They're kept, so switching back brings them into view. */
const strayAnswers = () => { const known = new Set(coachGuide().sections.map(s => s.key)); return Object.keys(coach.answers).filter(key => !known.has(key) && answerTo(key)).length; };
/** Gaps the coach leaves in suggested wording look like [number of students last year]. */
const gapsIn = text => (String(text).match(/\[[^\]\n]{3,}\]/g) || []).length;
function coachProgress() {
  return `${answerTo("title") || "Untitled application"}, for ${STATE_NAMES[coach.state]}${coach.review ? ". Reviewed." : ". Not reviewed yet."}`;
}

const COACH_MARKS = {
  strong: ["Strong", "funded", "check"], needs_work: ["Needs work", "pending", "half"], missing: ["Missing", "none", "dash"], skipped: ["Optional", "none", "dash"],
  changed: ["Changed since the review", "pending", "query"], written: ["Written", "pending", "file"], empty: ["Not started", "none", "dash"],
};
const reviewOf = key => coach.review?.sections.find(s => s.key === key) || null;
function standing(section) {
  const text = answerTo(section.key), found = reviewOf(section.key);
  if (found && (coach.checked[section.key] || "") === text) return found.rating;
  if (found && text) return "changed";
  return text ? "written" : section.optional ? "skipped" : "empty";
}
const coachMark = (kind, words = true) => { const [label, tone, drawing] = COACH_MARKS[kind]; return `<span class="mark ${tone}">${words ? icon(drawing) + label : icon(drawing, label)}</span>`; };

/** Brings over an idea from the program builder or the organization lookup. It asks before replacing anything already written. */
function takeFromBuilder() {
  const idea = store.get("atlas.toCoach", null);
  if (!idea) return;
  store.drop("atlas.toCoach");
  if (coachStarted() && !confirm("Start a new application in the coach? It replaces the one there now.")) return;
  coach = { ...readCoach(), state: coachGuides[idea.state] ? idea.state : "FL", at: "", answers: {}, ticks: {}, review: null, similar: null, checked: {}, savedId: null, dirty: true };
  const known = new Set(coachGuide().sections.map(s => s.key)), put = (keys, text) => {
    const key = keys.find(k => known.has(k));
    if (key && String(text || "").trim()) coach.answers[key] = [coach.answers[key], String(text).trim()].filter(Boolean).join("\n\n");
  };
  put(["title"], idea.idea); put(["organization"], idea.organization); put(["amount"], idea.amount && /^[\d,.]+$/.test(idea.amount) ? money(Number(idea.amount.replace(/,/g, ""))) : idea.amount);
  put(["need", "purpose", "description"], idea.need); put(["population", "description"], idea.population); put(["activities", "description"], idea.services); put(["outcomes", "description"], idea.outcomes); put(["match", "budget", "description"], idea.match);
  keepCoach();
}

async function viewCoach(main) {
  if (!coachGuides) {
    main.innerHTML = `<div class="stack">${appHead("Application coach")}<p class="thinking">Loading your state's questions…</p></div>`;
    try {
      const [guides] = await Promise.all([fetch("data/coach.json").then(r => { if (!r.ok) throw new Error(); return r.json(); }), fetch("data/fl_years.json").then(r => r.ok ? r.json() : []).then(d => { coachYears = d; }).catch(() => {}), compareData || fetch("data/compare.json").then(r => r.ok ? r.json() : []).then(d => { compareData = d; }).catch(() => {})]);
      coachGuides = guides;
    } catch { if (appRoute === "coach") main.innerHTML = `<div class="stack">${appHead("Application coach")}<p class="serif">The questions didn't load. Reload the page to try again.</p></div>`; return; }
  }
  if (!coachGuides[coach.state]) coach.state = "FL";
  takeFromBuilder();
  loadRecords().catch(() => {});
  if (appRoute === "coach") drawCoach();
}

function drawCoach(focus = "") {
  const main = $("#appMain");
  main.innerHTML = `<div class="stack coach-page">
    ${appHead("Application coach", "Write your request one question at a time, or bring a draft. Then see what's strong, what's missing and how to fix it.")}
    <div class="coach-bar">
      <label class="field">State<select id="cState">${Object.keys(coachGuides).map(s => `<option value="${s}"${s === coach.state ? " selected" : ""}>${esc(STATE_NAMES[s])}</option>`).join("")}</select></label>
      <div class="seg-control" role="group" aria-label="How to start"><button type="button" data-mode="write" aria-pressed="${coach.mode === "write"}">Answer questions</button><button type="button" data-mode="paste" aria-pressed="${coach.mode === "paste"}">Bring a draft</button></div>
      <div class="row coach-tools"><button class="btn quiet" type="button" id="cSave">Save to my account</button><button class="btn plain" type="button" id="cCopy">Copy</button><button class="btn plain" type="button" id="cDownload">Download</button><button class="btn plain" type="button" id="cClear">Start over</button></div>
    </div>
    <p class="small muted" id="cSaved" role="status">${esc(coachNote || (coach.savedId && !coach.dirty ? "Saved to your account." : "Your draft stays in this browser until you save it."))}</p>
    <p class="serif ink2 coach-basis">${esc(coachGuide().basis)}</p>
    ${strayAnswers() ? `<p class="small">${strayAnswers()} of your answers ${strayAnswers() === 1 ? "doesn't" : "don't"} match a question ${esc(STATE_NAMES[coach.state])} asks. ${strayAnswers() === 1 ? "It's" : "They're"} kept, and you'll see ${strayAnswers() === 1 ? "it" : "them"} again if you switch back.</p>` : ""}
    <div id="cResults"></div>
    <div id="cWork"></div>
    <section id="cReview" class="coach-review" aria-labelledby="cReviewTitle"></section>
  </div>`;
  $("#cState").onchange = e => { coach.state = e.target.value; coach.at = ""; coach.savedId = null; coach.review = null; coach.similar = null; coach.checked = {}; coachUndo = {}; touchCoach(); drawCoach("#cState"); };
  main.querySelectorAll(".coach-bar [data-mode]").forEach(b => b.onclick = () => { coach.mode = b.dataset.mode; keepCoach(); drawCoach(`.coach-bar [data-mode="${b.dataset.mode}"]`); });
  $("#cSave").onclick = e => saveCoach(e.currentTarget);
  $("#cCopy").onclick = async () => { try { await navigator.clipboard.writeText(coachText()); sayCoach("Copied. Paste it into the state's form or a document."); } catch { sayCoach("Copying was blocked by the browser. Use Download instead."); } };
  $("#cDownload").onclick = () => {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([coachText()], { type: "text/plain" })); link.download = `${(answerTo("title") || "application").replace(/[^\w -]+/g, "").trim().slice(0, 60) || "application"}.txt`;
    link.click(); setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };
  $("#cClear").onclick = () => {
    if (coachStarted() && !confirm("Clear this application from the browser? Copies saved to your account stay there.")) return;
    const state = coach.state; store.drop(COACH_KEY); coach = { ...readCoach(), state }; coachUndo = {}; coachNote = ""; coachPaste = ""; drawCoach("#cClear");
  };
  drawResults(); drawWork(); drawReviewBar();
  if (focus) $(focus)?.focus();
}
function sayCoach(text) { coachNote = ""; const el = $("#cSaved"); if (el) el.textContent = text; }
function touchCoach() { coach.dirty = true; coachNote = ""; keepCoach(); }

/* ---------- Writing ---------- */
const PATTERN_LABELS = { agency_contacted: ["Had contacted the agency", "Hadn't"], states_number_served: ["Said how many people", "Didn't"], names_measurement_method: ["Said how they'd measure", "Didn't"], has_match: ["Listed other funds", "Didn't"], prior_funding: ["Had state money before", "Hadn't"] };
/** Two bars from Florida's applications. A pattern, never a reason, so it always carries its counts. */
function patternChart(section) {
  const year = pickCompare(), f = coach.state === "FL" && section.feature && year?.nonprofit?.features.find(x => x.key === section.feature), labels = PATTERN_LABELS[section.feature];
  if (!f || !labels || !(f.with_n >= 30 && f.without_n >= 30)) return "";
  const past = (coachYears || []).filter(y => y.fiscal_year < year.fiscal_year).map(y => y.nonprofit.features.find(x => x.key === section.feature)).filter(x => x?.with_n >= 30 && x.without_n >= 30), higher = past.filter(x => x.rate_with > x.rate_without).length;
  const bar = (label, rate, n) => `<div class="bar-row"><span>${esc(label)}</span><span class="track"><span class="seg funded" style="width:${rate}%"></span></span><span class="val">${rate}% of ${n.toLocaleString()}</span></div>`;
  return `<figure class="coach-pattern"><figcaption>Share of ${esc(year.fiscal_year)} nonprofit requests that were funded</figcaption>${bar(labels[0], f.funded_rate_with, f.with_n)}${bar(labels[1], f.funded_rate_without, f.without_n)}
    <p class="small muted">${Math.abs(f.funded_rate_with - f.funded_rate_without) <= 3 ? "About the same either way. The form still asks for it." : "This is a pattern, not a reason. The record doesn't explain decisions."}${past.length >= 3 ? ` In earlier years, requests with this were in the budget lawmakers passed more often in ${higher} of ${past.length}.` : ""}</p></figure>`;
}
function drawWork(focus = false) {
  const box = $("#cWork"); if (!box) return;
  if (coach.mode === "paste") { drawPaste(box); return; }
  const { sections, groundwork } = coachGuide(), steps = [...sections.map(s => s.key), "groundwork"];
  if (!steps.includes(coach.at)) coach.at = steps[0];
  const index = steps.indexOf(coach.at), wide = matchMedia("(min-width: 861px)").matches;
  box.innerHTML = `<div class="coach-grid">
    <nav aria-label="Questions"><details class="coach-steps"${wide ? " open" : ""}><summary>${index < sections.length ? `Question ${index + 1} of ${sections.length}` : "Before you file"}</summary>
      <ol>${sections.map(s => `<li><button type="button" data-at="${s.key}"${s.key === coach.at ? ` aria-current="step"` : ""}><span>${esc(s.label)}</span><span data-mark="${s.key}">${coachMark(standing(s), false)}</span></button></li>`).join("")}
      <li><button type="button" data-at="groundwork"${coach.at === "groundwork" ? ` aria-current="step"` : ""}><span>Before you file</span><span class="small num" id="cTicks"></span></button></li></ol></details></nav>
    <div class="stack coach-step" id="cStep"></div></div>`;
  box.querySelectorAll("[data-at]").forEach(b => b.onclick = () => goTo(b.dataset.at));
  const tick = () => { const el = $("#cTicks"); if (el) el.textContent = `${groundwork.filter(g => coach.ticks[g.key]).length}/${groundwork.length}`; };
  tick();
  const moves = `<div class="row">${index > 0 ? `<button class="btn quiet" type="button" data-go="${steps[index - 1]}">Previous</button>` : ""}${index < steps.length - 1 ? `<button class="btn quiet" type="button" data-go="${steps[index + 1]}">Next</button>` : ""}</div>`;
  const step = $("#cStep");
  if (coach.at === "groundwork") {
    step.innerHTML = `<h2 tabindex="-1" id="cStepTitle">Before you file</h2><p class="serif ink2">These happen outside the application.</p><div>${groundwork.map(g => `<label class="check"><input type="checkbox" data-tick="${g.key}"${coach.ticks[g.key] ? " checked" : ""}><span>${esc(g.label)}</span></label>`).join("")}</div>
      <p class="small"><a href="guides.html">See ${esc(STATE_NAMES[coach.state])}'s dates, rules and official links</a></p>${moves}`;
    step.onchange = e => { const key = e.target.dataset.tick; if (key) { coach.ticks[key] = e.target.checked; touchCoach(); tick(); } };
  } else {
    const s = sections[index], value = esc(coach.answers[s.key] || "");
    step.onchange = null;
    step.innerHTML = `<h2 tabindex="-1" id="cStepTitle">${esc(s.label)}</h2>
      <div class="field coach-field"><label for="cAnswer">${esc(s.ask)}</label>
        ${s.kind === "long" ? `<textarea id="cAnswer" aria-describedby="cTip" maxlength="12000">${value}</textarea>` : `<input type="text" id="cAnswer" aria-describedby="cTip" autocomplete="off" maxlength="600"${s.kind === "money" ? ` inputmode="decimal" placeholder="$"` : ""} value="${value}">`}
        <span class="hint" id="cTip">${esc(s.tip)}</span></div>
      <p class="small" id="cGaps" role="status"></p>
      <div id="cAdvice"></div>${patternChart(s)}${moves}`;
    $("#cAnswer").oninput = e => { coach.answers[s.key] = e.target.value; touchCoach(); afterEdit(s); };
    drawAdvice(s); drawGaps(s);
  }
  step.querySelectorAll("[data-go]").forEach(b => b.onclick = () => goTo(b.dataset.go));
  if (focus) { $("#cStepTitle").focus({ preventScroll: true }); $("#cStep").scrollIntoView({ block: "nearest" }); }
}
function goTo(key) { coach.mode = "write"; coach.at = key; keepCoach(); drawWork(true); }
function afterEdit(section) {
  const mark = document.querySelector(`[data-mark="${section.key}"]`); if (mark) mark.innerHTML = coachMark(standing(section), false);
  drawAdvice(section); drawGaps(section); drawReviewCount();
}
function drawGaps(section) { const n = gapsIn(answerTo(section.key)), el = $("#cGaps"), text = n ? `Fill in the ${n === 1 ? "gap" : `${n} gaps`} in square brackets before you file.` : ""; if (el && el.textContent !== text) el.textContent = text; }
const WITHHELD = {
  facts: "The coach's suggested wording used a number that isn't in your draft, so it was left out.",
  copied: "The coach's suggested wording was too close to another organization's application, so it was left out.",
  prediction: "The coach's suggested wording made a promise about funding, so it was left out.",
};
function drawAdvice(section) {
  const box = $("#cAdvice"), found = reviewOf(section.key); if (!box) return;
  const kind = standing(section), undo = coachUndo[section.key];
  const want = found && found.rating !== "skipped" ? `${kind}|${Boolean(undo)}` : "";
  // Redrawn only when it changes, so typing stays quick and screen readers aren't interrupted.
  if (box.dataset.shown === want) return;
  box.dataset.shown = want;
  if (!want) { box.innerHTML = ""; return; }
  box.innerHTML = `<section class="panel sunk coach-advice" aria-label="The coach's advice"><div class="row between"><h3>The coach's advice</h3>${coachMark(kind)}</div>
    <p class="serif">${esc(found.finding)}</p>
    ${found.add.length ? `<ul class="serif">${found.add.map(a => `<li>${esc(a)}</li>`).join("")}</ul>` : ""}
    ${found.withheld ? `<p class="small muted">${WITHHELD[found.withheld]}</p>` : ""}
    ${undo != null ? `<div class="row"><button class="btn quiet" type="button" id="cUndo">Go back to my wording</button></div>`
      : found.suggested && kind === "needs_work" ? `<h4>One way to write it, using your facts</h4><div class="draft">${esc(found.suggested).replace(/\[[^\]\n]{3,}\]/g, "<mark>$&</mark>")}</div><div class="row"><button class="btn quiet" type="button" id="cUse">Use this wording</button><span class="small muted">Check that every fact is right.</span></div>` : ""}</section>`;
  const put = text => { coach.answers[section.key] = text; touchCoach(); $("#cAnswer").value = text; afterEdit(section); $("#cAnswer").focus(); };
  if ($("#cUse")) $("#cUse").onclick = () => { coachUndo[section.key] = coach.answers[section.key] || ""; put(found.suggested); };
  if ($("#cUndo")) $("#cUndo").onclick = () => { const before = coachUndo[section.key]; delete coachUndo[section.key]; put(before); };
}

/* ---------- Bringing a draft ---------- */
function drawPaste(box) {
  box.innerHTML = `<div class="stack coach-paste"><h2 id="cPasteTitle">Bring a draft</h2>
    <div class="field"><label for="cPaste">Paste your draft</label><textarea id="cPaste" aria-describedby="cPasteHint" spellcheck="true">${esc(coachPaste)}</textarea><span class="hint" id="cPasteHint">The coach places each part under the question it answers, in your own words. Leave out tax IDs, home addresses and other private details.</span></div>
    <div class="field"><label for="cFile">Or choose a PDF, Word or text file</label><input type="file" id="cFile" accept=".pdf,.docx,.txt,.md,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document,text/plain" aria-describedby="cFileHint"><span class="hint" id="cFileHint">The file is read in your browser, and stays there. Answers typed into a fillable PDF form are read too.</span></div>
    <p id="cFileMsg" class="form-msg" role="status"></p></div>`;
  $("#cPaste").oninput = e => { coachPaste = e.target.value; drawReviewCount(); };
  $("#cFile").onchange = async e => {
    const file = e.target.files[0], message = $("#cFileMsg"); if (!file) return;
    message.textContent = "Reading the file…"; message.className = "form-msg";
    try {
      coachPaste = (await readFile(file)).trim();
      if (!coachPaste) throw new Error("There's no text in that file. If it's a scan, type or paste the words instead.");
      if (!$("#cPaste")) return;
      $("#cPaste").value = coachPaste; message.textContent = `Read ${file.name}. Check the text above and delete any names, addresses or contact details, then choose Review my application.`; message.className = "form-msg good";
    } catch (error) { if ($("#cFileMsg")) { message.textContent = error.message || "That file couldn't be read. Paste the text instead."; message.className = "form-msg error"; } }
    drawReviewCount();
  };
}
async function readFile(file) {
  if (file.size > 20e6) throw new Error("That file is over 20 MB. Paste the text instead.");
  if (/\.(txt|md)$/i.test(file.name)) return file.text();
  if (/\.pdf$/i.test(file.name)) return readPdf(await file.arrayBuffer());
  if (!/\.docx$/i.test(file.name)) throw new Error("Choose a PDF, Word (.docx) or text file, or paste the text instead.");
  try { return await readWord(await file.arrayBuffer()); } catch { throw new Error("That Word file couldn't be read. Open it, copy the text and paste it above."); }
}
const PDF_PAGES = 60;
/** Reads a PDF's text with Mozilla's PDF.js, which is only downloaded when someone chooses a PDF. */
async function readPdf(buffer) {
  let loading;
  try {
    const base = new URL("assets/vendor/pdfjs/", document.baseURI), pdfjs = await import(new URL("pdf.min.mjs", base));
    pdfjs.GlobalWorkerOptions.workerSrc = String(new URL("pdf.worker.min.mjs", base));
    loading = pdfjs.getDocument({ data: new Uint8Array(buffer), verbosity: 0 });
    const pdf = await loading.promise, pages = [];
    if (pdf.numPages > PDF_PAGES) throw { plain: `That PDF has ${pdf.numPages} pages. Choose one with ${PDF_PAGES} or fewer, or paste the part you want reviewed.` };
    for (let n = 1; n <= pdf.numPages; n++) {
      const page = await pdf.getPage(n);
      pages.push(pdfLines((await page.getTextContent()).items, await page.getAnnotations()));
    }
    const text = pdfText(pages);
    if (text.replace(/\s/g, "").length < Math.min(200, 20 * pdf.numPages)) throw { plain: "That PDF looks like a scan, so there's no text to read. Type or paste the words instead." };
    return text;
  } catch (error) {
    throw new Error(error.plain || (error.name === "PasswordException" ? "That PDF has a password. Save a copy without one, or paste the text instead." : "That PDF couldn't be read. Open it, copy the text and paste it above."));
  } finally { loading?.destroy(); }
}
/** One page as lines, top to bottom. Answers typed into form boxes go beside or under the question they sit with. */
function pdfLines(items, annotations) {
  let lines = [], line = null;
  const add = (to, piece) => {
    const space = piece.x - to.right;
    // A wide space means table cells, which are never part of a wrapped sentence.
    if (space > to.size * 1.5) to.cells = true;
    to.text += (space > to.size * 0.2 && !/\s$/.test(to.text) ? " " : "") + piece.text; to.right = Math.max(to.right, piece.right);
  };
  for (const item of items) {
    if (!item.str?.trim()) { if (line && item.str) line.text += " "; continue; }
    const [, , , , x, y] = item.transform, piece = { text: item.str, x, y, size: item.height || 10, right: x + item.width };
    if (line && Math.abs(line.y - y) <= Math.max(piece.size, line.size) * 0.5 && x >= line.x) add(line, piece); else lines.push(line = piece);
  }
  // Some PDFs store headings apart from their text, so lines are put in the order they're seen. Two-column pages keep their own order.
  const middle = (Math.min(...lines.map(l => l.x)) + Math.max(...lines.map(l => l.right))) / 2, share = test => lines.filter(test).length / lines.length;
  if (!(share(l => l.x >= middle - 5) > 0.3 && share(l => l.right <= middle + 5) > 0.3)) {
    const sorted = [];
    for (const l of [...lines].sort((m, n) => n.y - m.y)) {
      const row = sorted.at(-1);
      if (row && Math.abs(row[0].y - l.y) <= Math.max(l.size, row[0].size) * 0.35) row.push(l); else sorted.push([l]);
    }
    lines = sorted.map(row => { const [first, ...rest] = row.sort((m, n) => m.x - n.x); for (const piece of rest) { add(first, piece); first.cells ||= piece.cells; } return first; });
  }
  for (const box of annotations) {
    const value = box.checkBox || box.radioButton ? (box.fieldValue === (box.exportValue ?? box.buttonValue) && /^(yes|no)$/i.test(box.fieldValue) ? box.fieldValue : "") : [].concat(box.fieldValue ?? "").join(", ");
    if (box.subtype !== "Widget" || !String(value).trim()) continue;
    const [x, bottom, right, top] = box.rect;
    // After the last line that starts above the box's lower edge.
    let at = lines.length;
    for (let i = 0; i < lines.length; i++) if (!lines[i].typed && lines[i].y < Math.min(bottom, top - 9)) { at = i; break; }
    lines.splice(at, 0, { text: String(value).trim(), x, y: bottom, size: 10, right, typed: true });
  }
  return lines;
}
/** Joins wrapped lines back into paragraphs, and drops page numbers and headings repeated at the top or bottom of every page. */
function pdfText(pages) {
  const plain = l => l.text.replace(/\s+/g, " ").trim(), ends = lines => [...lines.slice(0, 2), ...lines.slice(-2)].filter(l => !l.typed), seen = new Map(), out = [];
  for (const lines of pages) for (const text of new Set(ends(lines).map(plain))) seen.set(text, (seen.get(text) || 0) + 1);
  let before = null;
  for (const lines of pages) {
    const outer = new Set(ends(lines).filter(l => /^(page )?\d+( of \d+)?$/i.test(plain(l)) || (pages.length > 2 && seen.get(plain(l)) === pages.length)));
    const kept = lines.filter(l => plain(l) && !outer.has(l)), edge = Math.max(0, ...kept.map(l => l.right));
    for (const l of kept) {
      const text = plain(l), newPage = before && before.lines !== lines, gap = before ? before.y - l.y : 0;
      const wraps = before && !before.typed && !l.typed && !before.cells && !l.cells && before.right > before.edge * 0.8 && Math.abs(before.size - l.size) < 1
        && (newPage ? !/[.!?:]$/.test(out.at(-1)) : gap < Math.max(before.size, l.size) * 1.9) && !/^([•▪●◦*–-]|\(?[a-z\d]{1,2}[.)])\s/i.test(text);
      if (wraps) out[out.length - 1] = /[a-z]-$/.test(out.at(-1)) ? out.at(-1).slice(0, -1) + text : `${out.at(-1)} ${text}`;
      else out.push(text);
      before = { ...l, edge, lines };
    }
  }
  return out.join("\n");
}
/** A .docx is a zip file. This finds the document inside it and returns the text, one paragraph to a line. */
async function readWord(buffer) {
  const view = new DataView(buffer), bytes = new Uint8Array(buffer), names = new TextDecoder();
  let end = bytes.length - 22;
  while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end--;
  let at = view.getUint32(end + 16, true), text = null;
  for (let left = view.getUint16(end + 10, true); left > 0; left--) {
    if (view.getUint32(at, true) !== 0x02014b50) throw new Error("not a zip");
    const method = view.getUint16(at + 10, true), size = view.getUint32(at + 20, true), nameLength = view.getUint16(at + 28, true), start = view.getUint32(at + 42, true);
    if (names.decode(bytes.subarray(at + 46, at + 46 + nameLength)) === "word/document.xml") {
      const from = start + 30 + view.getUint16(start + 26, true) + view.getUint16(start + 28, true), part = bytes.subarray(from, from + size);
      text = method === 0 ? names.decode(part) : await new Response(new Blob([part]).stream().pipeThrough(new DecompressionStream("deflate-raw"))).text();
      break;
    }
    at += 46 + nameLength + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
  }
  const doc = new DOMParser().parseFromString(text, "application/xml"), W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
  if (text == null || doc.querySelector("parsererror")) throw new Error("no document");
  // Text boxes sit inside a paragraph, and Word also stores an older copy of each one, which is skipped.
  const owner = node => { for (let up = node.parentNode; up; up = up.parentNode) if (up.localName === "p") return up; return null; };
  const oldCopy = node => { for (let up = node.parentNode; up; up = up.parentNode) if (up.localName === "Fallback") return true; return false; };
  return [...doc.getElementsByTagNameNS(W, "p")].filter(p => !oldCopy(p)).map(p => [...p.getElementsByTagNameNS(W, "*")].filter(n => owner(n) === p).map(n => n.localName === "t" ? n.textContent : n.localName === "tab" && n.parentNode.localName === "r" ? "\t" : n.localName === "br" ? "\n" : "").join("")).map(line => line.trimEnd()).filter((line, i, all) => line || all[i - 1]).join("\n");
}

/* ---------- Asking for a review ---------- */
const coachPrivacy = () => account?.advisorProvider === "gemini" ? "This test version sends your draft to Google's free Gemini service, where Google may review it and use it to improve its products. Email addresses, phone numbers and tax IDs are taken out first. The atlas's server doesn't save your draft. Don't include private or personal details."
  : "Your draft goes to Anthropic's AI service to be reviewed. Email addresses, phone numbers and tax IDs are taken out first. The atlas's server doesn't save your draft. Don't include private or personal details.";
function drawReviewBar() {
  const box = $("#cReview"); if (!box) return;
  if (coachRun) {
    box.innerHTML = `<h2 id="cReviewTitle">Reviewing your application</h2><p class="thinking" id="cStatus" role="status">${esc(coachRun.status)}</p><div class="row"><button class="btn quiet" type="button" id="cStop">Stop</button><span class="small muted">Stopping still uses the question.</span></div>`;
    $("#cStop").onclick = () => coachRun?.controller.abort();
    return;
  }
  if (outOfQuestions()) {
    box.innerHTML = `<h2 id="cReviewTitle">${coach.review ? "Review again" : "Get a review"}</h2><p class="limit-note">You've used this month's ${account.questionLimit} questions, and a review uses one. They reset at the start of next month. You can keep writing and saving. <a href="#account">See your plan</a>.</p>`;
    return;
  }
  box.innerHTML = `<h2 id="cReviewTitle">${coach.review ? "Review again" : "Get a review"}</h2><p class="serif" id="cCount"></p>
    <div class="row"><button class="btn lg" type="button" id="cGo">Review my application</button><span class="small muted">Uses one monthly question. <span data-usage>${esc(usageLine())}</span></span></div>
    <p id="cError" class="form-msg error" role="alert"></p><p class="small muted">${esc(coachPrivacy())} The coach helps you write a stronger, complete application. It can't promise or predict funding.</p>`;
  $("#cGo").onclick = startReview;
  drawReviewCount();
}
function drawReviewCount() {
  const el = $("#cCount"); if (!el) return;
  if (coach.mode === "paste") { el.textContent = coachPaste.trim() ? "The coach will sort your draft into the state's questions, then review each part." : "Paste your draft or choose a file first."; return; }
  const asked = coachGuide().sections.filter(s => !s.optional), done = asked.filter(s => answerTo(s.key)).length, gaps = coachGuide().sections.filter(s => gapsIn(answerTo(s.key))).length;
  el.textContent = `${done} of ${asked.length} questions answered.${gaps ? ` ${gaps} ${gaps === 1 ? "answer has" : "answers have"} gaps to fill.` : ""}${done < asked.length ? " You can ask for a review at any point." : ""}`;
}
async function startReview() {
  if (coachRun) return;
  const pasted = coach.mode === "paste", guide = coachGuide(), sent = Object.fromEntries(guide.sections.map(s => [s.key, answerTo(s.key)]).filter(([, text]) => text));
  const size = pasted ? coachPaste.length : Object.values(sent).join("").length;
  const complain = code => { const el = $("#cError"); if (el) el.innerHTML = `${esc(ERR[code] || "The coach couldn't finish. You can try again.")}${code === "sign_in_required" ? ` <a href="${signInHref("app.html#coach")}">Sign in</a>.` : ""}`; };
  if (size < 60) { complain("draft_too_short"); (pasted ? $("#cPaste") : $("#cAnswer"))?.focus(); return; }
  if (size > COACH_MAX) { complain("draft_too_long"); return; }
  if (pasted && coachStarted() && !confirm("Your pasted draft will replace the answers already in the coach. Continue?")) return;
  const run = coachRun = { controller: new AbortController(), status: "Comparing with past requests…" }, state = coach.state;
  const tell = text => { run.status = text; const el = $("#cStatus"); if (el) el.textContent = text; };
  drawReviewBar(); $("#cStop").focus();
  let failed = null;
  try {
    const result = await streamApi("/api/review", pasted ? { state, document: coachPaste } : { state, sections: sent }, run.controller.signal, { onEvent: e => { if (e.type === "status") tell(e.text); }, onWait: () => tell("Your last question is still finishing. This review will start right after it.") });
    // The person may have changed state or signed out while waiting.
    if (coach.state !== state || !session) return;
    const { review, similar } = result;
    if (pasted) { coach.answers = Object.fromEntries(review.sections.filter(s => s.answer).map(s => [s.key, s.answer])); coach.mode = "write"; coachPaste = ""; coach.savedId = null; }
    coach.checked = pasted ? { ...coach.answers } : sent;
    coach.checked = Object.fromEntries(Object.entries(coach.checked).map(([k, v]) => [k, v.trim()]));
    coach.review = { ...review, sections: review.sections.map(({ answer, ...s }) => s), when: Date.now() };
    coach.similar = similar; coach.at = review.first[0] || coach.at; coachUndo = {};
    touchCoach();
  } catch (error) { failed = error.code || "server_error"; } finally { coachRun = null; }
  if (failed && failed !== "cancelled" && failed !== "sign_in_required") await loadAccount();
  if (failed === "cancelled") loadAccount().then(() => { if (appRoute !== "coach" || coachRun) return; const back = document.activeElement?.id === "cGo"; drawReviewBar(); if (back) $("#cGo")?.focus(); });
  if (appRoute !== "coach" || leaving) return;
  if (failed) { drawReviewBar(); if (failed !== "cancelled") complain(failed); $("#cGo")?.focus(); return; }
  drawCoach();
  $("#cResultsTitle").focus({ preventScroll: true }); $("#cResults").scrollIntoView({ block: "start" });
}

/* ---------- Results ---------- */
function drawResults() {
  const box = $("#cResults"), r = coach.review; if (!box) return;
  if (!r) { box.innerHTML = ""; return; }
  const guide = coachGuide(), label = key => guide.sections.find(s => s.key === key)?.label || "", count = rating => r.sections.filter(s => s.rating === rating).length, s = coach.similar;
  const pastRow = x => `<div><button class="recname" type="button" data-id="${esc(x.id)}">${esc(x.name)}</button><span class="small muted num">${x.requested != null ? `Asked ${short(x.requested)}` : ""}${x.requested != null && x.budgeted != null ? " · " : ""}${x.budgeted != null ? `Budgeted ${short(x.budgeted)}` : ""}</span>${pill(x.status)}</div>`;
  const sameKind = s && (s.counted ? "requests" : coach.state === "UT" ? "requests" : "budget items");
  box.innerHTML = `<section class="stack coach-results" aria-labelledby="cResultsTitle"><h2 id="cResultsTitle" tabindex="-1">Where your application stands</h2>
    ${splitBarKey([{ cls: "funded", n: count("strong"), label: "strong" }, { cls: "maybe", n: count("needs_work"), label: count("needs_work") === 1 ? "needs work" : "need work" }, { cls: "none", n: count("missing"), label: "missing" }])}
    ${r.overview ? `<p class="serif coach-overview">${esc(r.overview)}</p>` : ""}
    ${r.mismatches.length ? `<div class="notice"><b>Check these figures and facts</b><ul>${r.mismatches.map(m => `<li>${esc(m)}</li>`).join("")}</ul></div>` : ""}
    ${r.first.length ? `<div class="stack tight"><h3>Work on these first</h3><ol class="coach-first">${r.first.map(key => { const f = reviewOf(key); return `<li><button type="button" data-fix="${key}"><b>${esc(label(key))}</b><span>${esc(f?.add[0] || f?.finding || "")}</span>${icon("arrow")}</button></li>`; }).join("")}</ol></div>` : ""}
    ${r.unplaced?.length ? `<details class="fold"><summary>${r.unplaced.length} ${r.unplaced.length === 1 ? "part" : "parts"} of your draft didn't fit a question</summary><div class="draft">${esc(r.unplaced.join("\n"))}</div></details>` : ""}
    ${s?.compared ? `<details class="fold" open><summary>The ${s.compared === 1 ? "closest" : `${s.compared} closest`} past ${s.compared === 1 ? sameKind.replace(/s$/, "") : sameKind}, ${esc(s.year)}</summary><div class="stack">
      ${s.counted && s.compared >= 10 ? splitBarKey([{ cls: "funded", n: s.in_budget, label: "in the budget" }, { cls: "vetoed", n: s.vetoed, label: "vetoed" }, { cls: "none", n: s.compared - s.in_budget - s.vetoed, label: "no funding found" }]) : ""}
      ${s.median_requested || s.median_budgeted ? `<p class="serif">${[s.median_requested ? `Half asked for ${short(s.median_requested)} or less.` : "", s.median_budgeted ? `Half of the budgeted amounts were ${short(s.median_budgeted)} or less.` : ""].filter(Boolean).join(" ")}</p>` : ""}
      <div class="list-rows coach-past">${s.examples.map(pastRow).join("")}</div>
      ${s.earlier ? `<div class="stack tight"><h3>The ${s.earlier.compared} closest requests from ${esc(s.earlier.from)} to ${esc(s.earlier.to)}</h3>${splitBarKey([{ cls: "funded", n: s.earlier.in_budget, label: "in the budget" }, { cls: "vetoed", n: s.earlier.vetoed, label: "vetoed" }, { cls: "none", n: s.earlier.compared - s.earlier.in_budget - s.earlier.vetoed, label: "no funding found" }])}</div>` : ""}
      <p class="small muted">Matched by wording, so some may not be truly similar. ${esc(s.limits)} This shows what happened, not why.</p></div></details>` : s ? `<p class="small muted">No past requests were close enough to compare.</p>` : ""}
    ${s?.own_past?.length ? `<details class="fold"><summary>Your organization in the records</summary><div class="list-rows coach-past">${s.own_past.map(pastRow).join("")}</div></details>` : ""}
  </section>`;
  box.querySelectorAll("[data-fix]").forEach(b => b.onclick = () => { goTo(b.dataset.fix); $("#cStep").scrollIntoView({ block: "start" }); });
  box.querySelectorAll("[data-id]").forEach(b => b.onclick = async () => { try { await loadRecords(); openRecord(b.dataset.id); } catch { sayCoach("The records didn't load. Try again shortly."); } });
}

/* ---------- Keeping it ---------- */
function coachText() {
  return `${STATE_NAMES[coach.state]} ${coachGuide().request}\n\n${coachGuide().sections.filter(s => !s.optional || answerTo(s.key)).map(s => `${s.label.toUpperCase()}\n${s.ask}\n\n${answerTo(s.key) || "[Not answered yet]"}`).join("\n\n\n")}\n`;
}
async function saveCoach(button) {
  if (!coachStarted()) { sayCoach("Write an answer first, then save it."); return; }
  button.disabled = true;
  const data = { kind: "coach", state: coach.state, answers: coach.answers, ticks: coach.ticks, checked: coach.checked, review: coach.review, similar: coach.similar };
  // An account keeps up to 50 KB per draft. The words matter most, so a very long draft is saved without its review.
  if (new Blob([JSON.stringify(data)]).size > 45000) { data.review = null; data.similar = null; data.checked = {}; }
  const row = { title: (answerTo("title") || answerTo("organization") || "Untitled application").slice(0, 200), data, updated_at: new Date().toISOString() }, saved = supa.from("saved_items"), before = JSON.stringify(coach.answers);
  let { data: kept, error } = await (coach.savedId ? saved.update(row).eq("id", coach.savedId) : saved.insert(row)).select("id").single();
  if (error && coach.savedId) { coach.savedId = null; ({ data: kept, error } = await saved.insert(row).select("id").single()); }
  button.disabled = false;
  if (error) { sayCoach("That didn't save. Your draft is still in this browser, so try again."); return; }
  coach.savedId = kept.id; coach.dirty = JSON.stringify(coach.answers) !== before; keepCoach(); savedDrafts = null;
  sayCoach(coach.review && !data.review ? "Saved your answers. This draft is long, so its review is kept only in this browser." : "Saved to your account.");
}
function openSavedCoach(item) {
  if (coachUnsaved() && coach.savedId !== item.id && !confirm("The application in the coach has changes that aren't saved. Replace it with this one?")) return;
  const text = value => value && typeof value === "object" ? Object.fromEntries(Object.entries(value).map(([k, v]) => [k, typeof v === "boolean" ? v : String(v ?? "")])) : {};
  const d = item.data;
  store.drop(COACH_KEY);
  coach = { ...readCoach(), state: String(d.state || "FL"), answers: text(d.answers), ticks: text(d.ticks), checked: text(d.checked), review: d.review || null, similar: d.similar || null, savedId: item.id };
  coachUndo = {}; coachNote = ""; keepCoach();
  location.hash = "coach";
}
function forgetCoachCopy(id) { if (coach.savedId === id) { coach.savedId = null; coach.dirty = true; keepCoach(); } }
