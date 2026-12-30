const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const EXAMPLE = "A perfume dispenser placed outside hotels and restaurants. People choose from a range of cheap and expensive perfumes, pick how many sprays they want and pay for that amount. One spray costs about 10 rupees.";
const SLIDES = ["Cover", "Problem", "Solution", "Market", "Rivals", "Money", "Rollout", "Doubts", "Proof", "Ask"];
let id = "", run, slide = 1, timer, toastTimer, shown = {}, version = 0, saving = Promise.resolve();

// ---------- Server ----------
async function api(path, options = {}) {
  if (options.body) options = { ...options, headers: { "content-type": "application/json" }, body: JSON.stringify(options.body) };
  let res;
  try { res = await fetch("/api/runs" + path, options); } catch { throw Object.assign(new Error("Could not reach the server"), { offline: true }); }
  const data = res.status === 204 ? null : await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(typeof data?.detail === "string" ? data.detail : "That could not be saved. It may be too long."), { status: res.status });
  return data;
}
function toast(text) {
  clearTimeout(toastTimer);
  $("toast").textContent = text; $("toast").hidden = !text;
  if (text) toastTimer = setTimeout(toast, 8000, "");
}
const remembered = () => { try { return JSON.parse(localStorage.decks || "[]"); } catch { return []; } };
const remember = ids => { try { localStorage.decks = JSON.stringify(ids.slice(0, 50)); } catch { /* storage is off */ } };

// ---------- Agents' Markdown, built as DOM nodes so their text is never treated as HTML ----------
const inline = s => s.replace(/<br\s*\/?>/gi, " ").split(/\*\*(.+?)\*\*/g).map((t, i) => i % 2 ? el("strong", { textContent: t }) : t.replace(/[*`]/g, ""));
function copy(text) {
  const out = el("div", { className: "copy" });
  let list, table;
  for (const raw of text.split("\n")) {
    const line = raw.trim(); let m;
    if (!line.startsWith("|")) table = null;
    if (!line || /^([-*_]\s*){3,}$/.test(line)) { if (line) list = null; continue; }
    if (line.startsWith("|")) {
      list = null;
      if (/^[|\s:-]+$/.test(line)) continue;
      if (!table) out.append(table = el("table"));
      table.append(el("tr", {}, ...line.replace(/^\||\|$/g, "").split("|").map(c => el("td", {}, ...inline(c.trim())))));
    } else if (m = line.match(/^#+\s+(.*)/)) { list = null; out.append(el("h3", {}, ...inline(m[1]))); }
    else if (m = line.match(/^[-*•]\s+(.*)/)) { if (!list) out.append(list = el("ul")); list.append(el("li", {}, ...inline(m[1]))); }
    else { list = null; out.append(el("p", {}, ...inline(line))); }
  }
  return out;
}
function block(title, text, waiting) {
  const box = el("div", {}, el("h2", { textContent: title }));
  if (!text) { box.append(el("p", { className: "copy wait", textContent: waiting })); return box; }
  const body = copy(text);
  box.append(body);
  requestAnimationFrame(() => {
    if (body.scrollHeight < 340) return;
    body.classList.add("clip");
    const more = el("button", { className: "link more", type: "button", textContent: "Read all" });
    more.setAttribute("aria-expanded", "false");
    more.onclick = () => { const clipped = body.classList.toggle("clip"); more.textContent = clipped ? "Read all" : "Show less"; more.setAttribute("aria-expanded", String(!clipped)); };
    box.append(more);
  });
  return box;
}
// Redraw a section only when its content changes, so open text and focus survive polling
function put(parent, key, content, build) {
  const sig = JSON.stringify(content);
  if (shown[key]?.sig === sig) return;
  const node = build();
  shown[key] ? shown[key].node.replaceWith(node) : parent.append(node);
  shown[key] = { sig, node };
}
function research(parent, key) {
  const live = run.status === "running", idle = run.status === "failed" ? "Not reached" : "Waiting";
  if (run.status !== "queued") put(parent, key + "cases", [run.case_for, run.case_against, run.status], () => el("section", { className: "sheet split" },
    block("The case for", run.case_for, live ? "Researching the market" : idle),
    block("The case against", run.case_against, live && run.case_for ? "Looking for ways it fails" : idle)));
  if (run.synthesis) put(parent, key + "synthesis", run.synthesis, () => el("section", { className: "sheet" }, block("The verdict", run.synthesis)));
  run.rounds.forEach((r, i) => put(parent, key + "round" + i, [r, run.status === "failed"], () => {
    const note = block("The critic", r.critique, live ? "Reading the proposal" : idle);
    note.className = "note";
    return el("section", { className: "sheet round" }, block(`Proposal, round ${i + 1} of ${run.total_rounds}`, r.proposal), note);
  }));
}

// ---------- Fields ----------
const FACTS = {
  traction: { label: "Results so far", rows: 3, hint: "One per line, only what you can prove", placeholder: "40 paid sprays in a one-day test" },
  team: { label: "Team", rows: 3, hint: "One person per line", placeholder: "Your name, role, most relevant work" },
  amount: { label: "How much you are raising", placeholder: "₹20 lakh for 12 months" },
  market: { label: "Market figures", rows: 2, hint: "One per line, with the source", placeholder: "The figure, and where it is from" },
};
function field(label, value, { rows, hint, placeholder = "", needs, max = 600 }, save) {
  const input = el(rows ? "textarea" : "input", { value, placeholder, maxLength: max, id: "f" + Math.random().toString(36).slice(2) });
  rows ? input.rows = rows : input.type = "text";
  if (needs) input.className = "needs";
  // Saves when the field loses focus or Enter is pressed
  input.onchange = () => save(input.value, input);
  const box = el("div", {}, el("label", { textContent: label, htmlFor: input.id }), input);
  if (hint) box.append(el("p", { className: "hint", textContent: hint }));
  return box;
}
const factField = (key, facts, needs) => field(FACTS[key].label, key === "amount" ? facts.amount : facts[key].join("\n"), { ...FACTS[key], needs, max: key === "amount" ? 60 : 1000 },
  value => save("/facts", { [key]: key === "amount" ? value : value.split("\n").map(s => s.trim()).filter(Boolean) }));
// One save at a time, in order
function save(path, body) {
  const at = id;
  $("saved").textContent = "Saving";
  saving = saving.then(() => api(`/${at}${path}`, { method: "PATCH", body })).then(data => {
    if (id !== at) return;
    const wasDone = run?.status === "done";
    run = data; $("saved").textContent = "Saved"; toast("");
    if (wasDone) { overview(); loadDeck(); }
  }).catch(e => { if (id === at) { $("saved").textContent = "Not saved"; toast(e.message); } });
}

// ---------- Home ----------
async function home() {
  $("home").hidden = false; document.title = "Startup Pitch Deck";
  if (!$("sample").src) $("sample").src = "/sample#1";
  const ids = remembered();
  if (!ids.length) return $("library").hidden = true;
  let list;
  try { list = await api("?ids=" + ids.join(",")); } catch (e) { return toast(e.message); }
  remember(list.map(r => r.id));
  $("library").hidden = !list.length;
  $("decks").replaceChildren(...list.map(r => {
    const state = { queued: "Waiting", running: "In progress", failed: "Stopped", done: r.left ? `${r.left} left to finish` : "Ready to present" }[r.status];
    const cover = el("a", { className: "cover", href: "#" + r.id }, el("span", { textContent: r.title }));
    if (r.theme) cover.dataset.theme = r.theme;
    const remove = el("button", { className: "link", type: "button", textContent: "Delete" });
    remove.setAttribute("aria-label", `Delete ${r.title}`);
    remove.onclick = async () => {
      if (!confirm(`Delete "${r.title}"? This cannot be undone.`)) return;
      try { await api("/" + r.id, { method: "DELETE" }); home(); } catch (e) { toast(e.message); }
    };
    return el("li", {}, cover, el("div", { className: "row" }, el("span", { textContent: `${state}, ${new Date(r.created * 1000).toLocaleDateString("en", { day: "numeric", month: "short" })}` }), remove));
  }));
}
const count = () => $("hint").textContent = `${$("idea").value.length.toLocaleString("en")} of 2,000 characters`;
async function start(idea, button) {
  button.disabled = true;
  try {
    const { id: made } = await api("", { method: "POST", body: { idea } });
    remember([made, ...remembered()]);
    location.hash = made;
  } catch (e) { toast(e.status === 422 ? "Describe the idea in 30 to 2,000 characters" : e.message); }
  button.disabled = false;
}

// ---------- While the agents work ----------
function progress() {
  $("run").hidden = false;
  const n = run.rounds.length, answered = n && run.rounds[n - 1].critique, last = run.total_rounds;
  const stages = ["The case for", "The case against", "The verdict"];
  for (let i = 1; i <= last; i++) stages.push(`Proposal ${i}`, `Critic's notes ${i}`);
  stages.push("The deck");
  let at = run.case_for ? 1 : 0;
  if (run.case_against) at = 2;
  if (run.synthesis) at = 3 + Math.max(0, n * 2 - (answered || !n ? 0 : 1));
  const queued = run.status === "queued", failed = run.status === "failed";
  const step = queued ? "Waiting for another run to finish" : failed ? "The run stopped" : run.deck_step || ["Making the case for", "Making the case against", "Weighing both sides"][at] || (at === stages.length - 1 ? "Writing the deck" : (at - 3) % 2 ? "The critic is marking it up" : "Writing the proposal");
  if ($("step").textContent !== step) $("step").textContent = step;
  document.title = step + " - Startup Pitch Deck";
  $("bar").value = queued ? 0 : at / stages.length;
  $("stages").replaceChildren(...stages.map((s, i) => el("li", { textContent: s, className: i < at ? "past" : i === at && !queued && !failed ? "now" : "" })));
  $("wait").textContent = failed ? run.error : "Usually a few minutes. You can close this page and find the deck under Your decks.";
  $("retry").hidden = !failed; $("asks").hidden = failed;
  if (!$("early").children.length) $("early").append(...["traction", "team", "amount"].map(k => factField(k, run.facts)));
  research($("live"), "live");
}
async function poll(at) {
  let wait = 2000;
  try {
    const data = await api("/" + at);
    if (id !== at) return;
    const first = !run;
    run = data;
    if (run.status === "done") {
      // Keep a half-typed answer: leaving the field saves it before the form goes away
      if ($("early").contains(document.activeElement)) { document.activeElement.blur(); await saving; run = await api("/" + at); if (id !== at) return; }
      $("run").hidden = true; return workspace();
    }
    progress();
    if (run.status === "failed") return;
  } catch (e) {
    if (id !== at) return;
    if (e.status === 404) { remember(remembered().filter(x => x !== at)); history.replaceState(null, "", "/"); route(); return toast("That deck no longer exists"); }
    toast("Lost contact with the server. Trying again."); wait = 5000;
  }
  timer = setTimeout(poll, wait, at);
}

// ---------- Workspace ----------
function workspace() {
  $("work").hidden = false; slide = 1;
  if (!remembered().includes(id)) remember([id, ...remembered()]);
  $("download").href = `/decks/${id}?download=true`; $("pdf").href = `/decks/${id}?print=1`; $("present").href = `/decks/${id}`;
  $("saved").textContent = "";
  tab("deck"); overview(); loadDeck(); fields(); research($("view-research"), "tab");
}
function overview() {
  const name = run.deck.story.name || "Untitled deck", left = run.to_do;
  $("title").textContent = name; document.title = name + " - Startup Pitch Deck";
  $("left").textContent = left.length ? `${left.length} left to finish` : "Ready to present";
  $("todo").replaceChildren(...left.map(item => {
    const go = el("button", { type: "button" }, el("span", { textContent: item.label }), el("span", { textContent: `Slide ${item.slide}` }));
    go.onclick = () => { jump(item.slide); (document.querySelector(`[data-item="${item.id}"] :is(input, textarea)`))?.focus(); };
    return el("li", {}, go);
  }), ...(left.length ? [] : [el("li", { className: "hint", textContent: "Read it aloud once with the notes before you send it" })]));
  $("slides").replaceChildren(...SLIDES.map((label, i) => {
    const b = el("button", { type: "button", textContent: label, title: label, className: left.some(t => t.slide === i + 1) ? "open" : "" });
    if (slide === i + 1) b.setAttribute("aria-current", "true");
    b.onclick = () => jump(i + 1);
    return b;
  }));
}
function jump(n) {
  if (n !== slide) { slide = n; overview(); fields(); }
  $("frame").lastElementChild?.contentWindow.postMessage({ go: n }, "*");
}
// Load the new version behind the old one, then swap, so saving does not flash
function loadDeck() {
  const v = ++version, next = el("iframe", { title: "Your pitch deck", src: `/decks/${id}?v=${v}#${slide}`, allow: "fullscreen" });
  next.setAttribute("sandbox", "allow-scripts allow-popups");
  next.style.visibility = $("frame").children.length ? "hidden" : "";
  next.onload = () => { if (v !== version) return next.remove(); next.style.visibility = ""; while ($("frame").firstElementChild !== next) $("frame").firstElementChild.remove(); next.contentWindow.postMessage({ go: slide }, "*"); };
  $("frame").append(next);
}
addEventListener("message", e => {
  if (e.source !== $("frame").firstElementChild?.contentWindow || $("frame").children.length > 1) return;
  const n = e.data?.slide;
  if (Number.isInteger(n) && n >= 1 && n <= 10 && n !== slide) { slide = n; overview(); fields(); }
});
function fields() {
  const { story, plan } = run.deck, out = [], open = new Set(run.to_do.map(t => t.id));
  const text = (label, path, rows) => {
    const value = path.split(".").reduce((o, k) => o[k], run.deck);
    out.push(field(label, value, { rows }, v => save("/deck", { edits: { [path]: v } })));
  };
  const fact = key => { const box = factField(key, run.facts, open.has(key)); box.dataset.item = key; out.push(box); };
  const each = (list, path, label, parts) => list.forEach((_, i) => parts.forEach(([key, name, rows]) => text(`${label} ${i + 1}, ${name}`, `${path}.${i}.${key}`, rows)));
  const point = [["title", "title"], ["detail", "text", 2]];
  [
    () => { text("Name", "story.name"); text("One line", "story.tagline", 2); },
    () => { text("Headline", "story.problem_headline", 2); each(story.problems, "story.problems", "Problem", point); },
    () => { text("Headline", "story.solution_headline", 2); each(story.steps, "story.steps", "Step", point); each(story.differences, "story.differences", "Difference", point); },
    () => { fact("market"); text("Headline", "story.market_headline", 2); each(story.evidence, "story.evidence", "Found", [["text", "clear to remove", 2]]); each(story.segments, "story.segments", "Customer", [["who", "who"], ["why", "why", 2]]); },
    () => { text("Headline", "story.alternatives_headline", 2); each(story.alternatives, "story.alternatives", "Rival", [["name", "name"], ["good", "does well"], ["gap", "falls short"]]); text("You do well", "story.our_good"); text("You fall short", "story.our_gap"); },
    () => run.guesses.forEach(g => out.push(guess(g))),
    () => { text("Headline", "plan.rollout_headline", 2); each(plan.phases, "plan.phases", "Phase", [["when", "when"], ["goal", "goal"], ["work", "work", 2], ["test", "move on when", 2]]); },
    () => { text("Headline", "plan.questions_headline", 2); each(plan.questions, "plan.questions", "Question", [["question", "asked", 2], ["answer", "your answer", 3]]); },
    () => { fact("traction"); fact("team"); },
    () => { fact("amount"); text("Headline", "plan.ask_headline", 2); each(plan.spending, "plan.spending", "Spend", point); },
  ][slide - 1]();
  const note = slide > 5 ? ["plan", slide - 6] : ["story", slide - 1];
  if (run.deck[note[0]].notes[note[1]] !== undefined) text("Speaker notes", `${note[0]}.notes.${note[1]}`, 4);
  $("editing").textContent = `Edit slide ${slide}`;
  $("fields").replaceChildren(...out);
}
function guess({ id: key, label, value, given, basis }) {
  const input = el("input", { type: "number", min: 0, step: "any", value, id: "g-" + key }), tick = el("input", { type: "checkbox", checked: given });
  const box = el("div", { className: given ? "guess" : "guess open" }, el("label", { textContent: label, htmlFor: input.id }), input, el("label", { className: "check" }, tick, "Real figure"));
  if (basis && !given) box.append(el("p", { className: "hint", textContent: "Guessed from: " + basis }));
  box.dataset.item = key;
  const store = () => {
    if (input.value === "" || !input.validity.valid) return toast("Enter an amount of zero or more");
    box.classList.toggle("open", !tick.checked);
    save("/deck", { edits: { [`plan.economics.${key}`]: +input.value }, confirm: { [key]: tick.checked } });
  };
  input.onchange = tick.onchange = store;
  return box;
}
function tab(name) {
  for (const t of ["deck", "research"]) {
    $("tab-" + t).setAttribute("aria-selected", t === name); $("tab-" + t).tabIndex = t === name ? 0 : -1; $("view-" + t).hidden = t !== name;
  }
}
for (const t of ["deck", "research"]) {
  $("tab-" + t).onclick = () => tab(t);
  $("tab-" + t).onkeydown = e => { if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return; const other = t === "deck" ? "research" : "deck"; tab(other); $("tab-" + other).focus(); };
}

// ---------- Which screen ----------
function route() {
  clearTimeout(timer); toast("");
  id = location.hash.slice(1); run = undefined; shown = {}; version++;
  for (const box of ["live", "early", "frame", "view-research"]) $(box).replaceChildren();
  for (const screen of ["home", "run", "work"]) $(screen).hidden = true;
  $("new").hidden = !id; scrollTo(0, 0);
  id ? poll(id) : home();
}
$("form").onsubmit = e => { e.preventDefault(); start($("idea").value, $("submit")); };
$("retry").onclick = () => start(run.idea, $("retry"));
$("example").onclick = () => { $("idea").value = EXAMPLE; count(); $("idea").focus(); };
$("idea").oninput = count;
document.querySelectorAll('a[href="/"]').forEach(a => a.onclick = e => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); if (location.hash) { history.pushState(null, "", "/"); route(); } $("idea").focus(); });
// Back and forward fire both events; route once
addEventListener("popstate", route);
count(); route();
