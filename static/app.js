// All addresses are relative, so the app also works under a path such as /slide-gen/
const $ = id => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const n = Object.assign(document.createElement(tag), props); n.append(...kids); return n; };
const EXAMPLE = "A perfume dispenser placed outside hotels and restaurants. People choose from a range of cheap and expensive perfumes, pick how many sprays they want and pay for that amount. One spray costs about 10 rupees.";
const SLIDES = ["Cover", "Problem", "Solution", "Customers", "Alternatives", "Money", "Rollout", "Hard questions", "Results and team", "The ask"];
const THEMES = { wine: "Wine", forest: "Forest", harbor: "Harbour", clay: "Clay", graphite: "Graphite" };
let id = "", run, slide = 1, slot = "", timer, toastTimer, live = {}, past = {}, saving = Promise.resolve();

// ---------- Server ----------
async function api(path, options = {}) {
  if (options.body && !(options.body instanceof Blob)) options = { ...options, headers: { "content-type": "application/json" }, body: JSON.stringify(options.body) };
  let res;
  try { res = await fetch("api/runs" + path, options); } catch { throw Object.assign(new Error("Could not reach the server"), { offline: true }); }
  const data = res.status === 204 ? null : await res.json().catch(() => ({}));
  if (!res.ok) throw Object.assign(new Error(typeof data?.detail === "string" ? data.detail : "That could not be saved. It may be too long."), { status: res.status });
  return data;
}
function toast(text) {
  clearTimeout(toastTimer);
  $("toast").textContent = text; $("toast").hidden = !text;
  if (text) toastTimer = setTimeout(toast, 8000, "");
}
const remembered = () => { try { return JSON.parse(localStorage.pitchDecks || "[]"); } catch { return []; } };
const remember = ids => { try { localStorage.pitchDecks = JSON.stringify(ids.slice(0, 50)); } catch { /* storage is off */ } };

// ---------- What the agents wrote ----------
// Built as DOM nodes, so the agents' text is never treated as HTML
const plain = s => s.replace(/<br\s*\/?>/gi, " ").replace(/\*\*|`/g, "").replace(/(^|\s)[*_]([^*_]+)[*_](?=\W|$)/g, "$1$2").replace(/^[\s;:,–]+/, "").trim();
// Agents are asked for one conclusion and a few short sections, but do not always comply: tables and
// numbered lists become sections too
function parse(text) {
  const sections = []; let lead = "", now = null, columns = false;
  const open = title => sections.push(now = { title: plain(title).replace(/^\d+[.)]\s*/, "").replace(/:$/, ""), items: [] });
  const add = item => { if (!now) open(""); if (plain(item)) now.items.push(plain(item)); };
  for (const raw of text.split("\n")) {
    const line = raw.trim(); let m;
    if (!line || /^([-*_]\s*){3,}$/.test(line)) continue;
    if (line.startsWith("|")) {
      if (/^[|\s:-]+$/.test(line)) continue;
      const cells = line.replace(/^\||\|$/g, "").split("|").map(c => c.trim()).filter((c, i) => i || !/^(#|\d+)$/.test(c));
      if (columns) { open(cells[0]); cells.slice(1).flatMap(c => c.split(/<br\s*\/?>|•/i)).forEach(c => add(c)); }
      columns = true; continue;
    }
    columns = false;
    if ((m = line.match(/^#+\s+(.*)/)) || (m = line.match(/^(?:\*{1,3}|_)([^*_]+)(?:\*{1,3}|_):?(?:\s*\([^)]*\))?$/))) open(m[1]);
    else if (m = line.match(/^(?:\d+[.)]|[-*•])\s+\*\*(.+?)\*\*[:.]?\s*(.*)/)) { if (now?.title && line[0].match(/[-*•]/)) add(m[1] + ": " + m[2].replace(/^[:–-]\s*/, "")); else { open(m[1]); add(m[2]); } }
    else if (m = line.match(/^(?:\d+[.)]|[-*•])\s+(.*)/)) add(m[1]);
    else if (!lead && !sections.some(s => s.items.length)) { lead = plain(line); now = null; }
    else add(line);
  }
  return { lead, sections: sections.filter(s => s.items.length) };
}
function outputs() {
  const list = [
    { key: "for", group: "Research", name: "The case for", text: run.case_for, doing: "Looking for reasons it could work" },
    { key: "against", name: "The case against", text: run.case_against, doing: "Looking for ways it could fail" },
    { key: "verdict", name: "The verdict", text: run.synthesis, doing: "Weighing both sides" },
  ];
  for (let i = 0; i < run.total_rounds; i++) list.push(
    { key: "proposal" + i, group: `Round ${i + 1}`, name: i ? "Better proposal" : "Proposal", text: run.rounds[i]?.proposal, doing: i ? "Reworking the idea to answer the critic" : "Improving the idea" },
    { key: "critic" + i, name: "Critic's notes", text: run.rounds[i]?.critique, doing: "Marking up the proposal", critic: true });
  return list;
}
// One output at a time beside the list of steps. Opens the newest, unless the reader picked another
function show(steps, reader, view) {
  const list = outputs(), live = run.status === "running", ready = list.filter(o => o.text), latest = ready.at(-1);
  const working = live ? list.find(o => !o.text) : null, slides = live && !working;
  const at = ready.find(o => o.key === view.pick) ?? latest;
  const pick = key => { view.pick = key === latest?.key && run.status !== "done" ? "" : key; show(steps, reader, view); reader.scrollTop = 0; };
  const row = (name, state, note, key) => {
    const b = el("button", { type: "button", className: state, disabled: !key }, el("span", { textContent: name }), ...(note ? [el("small", { textContent: note })] : []));
    if (key) b.onclick = () => pick(key);
    if (key && key === at?.key) b.setAttribute("aria-current", "true");
    return b;
  };
  const searching = run.looking_up ? `Searching “${run.looking_up}”` : "Writing";
  const nodes = list.flatMap(o => [...(o.group ? [el("h2", { textContent: o.group })] : []),
    row(o.name, o.text ? "done" : o === working ? "now" : "", o === working ? searching : "", o.text && o.key)]);
  if (run.status !== "done") nodes.push(el("h2", { textContent: "Deck" }), row("Your ten slides", slides ? "now" : "", slides ? run.deck_step || "Writing" : ""));
  redraw(steps, nodes, JSON.stringify([list.map(o => !!o.text), at?.key, run.status, live && searching, run.deck_step]));

  reveal(steps);
  const failed = run.status === "failed", unread = live && latest && at !== latest;
  const next = at && ready[ready.indexOf(at) + 1], body = [];
  if (failed) { const again = el("button", { className: "button", type: "button", id: "retry", textContent: "Try again" }); again.onclick = () => start(run.idea, again); body.push(el("div", { className: "stopped" }, el("p", { textContent: run.error }), again)); }
  if (unread) { const b = el("button", { className: "button news", type: "button", textContent: `Show the newest: ${latest.name}` }); b.onclick = () => pick(latest.key); body.push(b); }
  if (at) {
    const { lead, sections } = parse(at.text);
    body.push(el("article", { className: at.critic ? "critic" : "" }, el("h2", { textContent: at.name }), ...(lead ? [el("p", { className: "say", textContent: lead })] : []),
      el("div", { className: "points" }, ...sections.map(s => el("section", {}, ...(s.title ? [el("h3", { textContent: s.title })] : []),
        s.items.length > 1 ? el("ul", {}, ...s.items.map(t => el("li", { textContent: t }))) : el("p", { textContent: s.items[0] })))),
      ...(next ? [Object.assign(el("button", { className: "button quiet", type: "button", textContent: `Next: ${next.name}` }), { onclick: () => pick(next.key) })] : [])));
  } else if (!failed) body.push(el("article", {}, el("p", { className: "say", textContent: live ? list[0].doing : "Another deck is being written first" }),
    el("p", { textContent: live ? "The first result opens here by itself in about half a minute." : "Yours starts by itself when that one is finished." })));
  if (redraw(reader, body, JSON.stringify([at?.key, at?.text, unread && latest.key, next?.key, failed, run.status === "queued"])) && at?.key !== view.at) { view.at = at?.key; reader.scrollTop = 0; }
}
// On phones the steps are a strip that scrolls sideways: keep the open one in view
function reveal(steps) {
  const b = steps.querySelector("[aria-current]");
  if (b && steps.dataset.at !== b.textContent + steps.clientWidth) { steps.dataset.at = b.textContent + steps.clientWidth; steps.scrollLeft += b.getBoundingClientRect().left - steps.getBoundingClientRect().left - 16; }
}
// Redraw only when something changed, and give focus back to the same button
function redraw(box, nodes, sign) {
  if (box.dataset.sign === sign) return false;
  const focus = [...box.querySelectorAll("button")].indexOf(document.activeElement);
  box.dataset.sign = sign; box.replaceChildren(...nodes);
  if (focus >= 0) (box.querySelectorAll("button")[focus] ?? box).focus({ preventScroll: true });
  return true;
}

// ---------- Home ----------
const thumb = src => { const f = el("iframe", { src, tabIndex: -1, loading: "lazy" }); f.setAttribute("sandbox", "allow-scripts"); f.setAttribute("aria-hidden", "true"); return f; };
async function home() {
  $("home").hidden = false; document.title = "Startup Pitch Deck";
  const ids = remembered();
  let list = [];
  if (ids.length) {
    try { list = await api("?ids=" + ids.join(",")); remember(list.map(r => r.id)); } catch (e) { toast(e.message); }
    if (id) return;
  }
  $("shelf").textContent = list.length ? "Your decks" : "What you will get";
  $("see").hidden = !list.length;
  $("decks").replaceChildren(...list.map(r => {
    const state = { queued: "Waiting to start", running: "Being written", failed: "Stopped", done: r.left ? `${r.left} left to finish` : "Ready to present" }[r.status];
    const open = el("a", { className: "deck", href: "#" + r.id }, el("div", { className: "cover" }, r.status === "done" ? thumb(`decks/${r.id}?rail`) : el("span", { textContent: state })), el("strong", { textContent: r.title }));
    const remove = el("button", { className: "link", type: "button", textContent: "Delete" });
    remove.setAttribute("aria-label", `Delete ${r.title}`);
    remove.onclick = async () => {
      if (!confirm(`Delete "${r.title}"? This cannot be undone.`)) return;
      try { await api("/" + r.id, { method: "DELETE" }); home(); } catch (e) { toast(e.message); }
    };
    return el("li", {}, open, el("div", { className: "row hint" }, el("span", { textContent: `${state}, ${new Date(r.created * 1000).toLocaleDateString("en", { day: "numeric", month: "short" })}` }), remove));
  }));
  // Nobody's first visit should be an empty shelf
  if (!list.length) $("decks").append(...[1, 3, 6].map(n => el("li", {}, el("a", { className: "deck", href: "sample#" + n, target: "_blank", rel: "noopener" },
    el("div", { className: "cover" }, thumb("sample?thumb#" + n)), el("strong", { textContent: `Sample: ${SLIDES[n - 1].toLowerCase()} slide` })))));
}
const count = () => $("hint").textContent = $("idea").value ? `${$("idea").value.length.toLocaleString("en")} of 2,000` : "";
async function start(idea, button) {
  button.disabled = true;
  try {
    const { id: made } = await api("", { method: "POST", body: { idea } });
    remember([made, ...remembered()]);
    $("idea").value = ""; count();
    location.hash = made;
  } catch (e) { toast(e.status === 422 ? "Describe the idea in 30 to 2,000 characters" : e.message); }
  button.disabled = false;
}

// ---------- While the agents work ----------
const QUESTIONS = {
  traction: { label: "What have you already shown?", placeholder: "40 paid sprays in a one-day test", hint: "Sales, a pilot or a survey. One per line" },
  team: { label: "Who is building it?", placeholder: "Asha Rao, chemist, 6 years in fragrance", hint: "One person per line" },
  amount: { label: "How much are you raising?", placeholder: "₹20 lakh for 12 months" },
};
function question(key) {
  const { label, placeholder, hint } = QUESTIONS[key], single = key === "amount";
  const input = el(single ? "input" : "textarea", { id: "q-" + key, placeholder, maxLength: single ? 60 : 800, value: single ? run.facts[key] : run.facts[key].join("\n") });
  single ? input.type = "text" : input.rows = 3;
  input.onchange = () => save("/facts", { method: "PATCH", body: { [key]: single ? input.value : input.value.split("\n").map(s => s.trim().slice(0, 200)).filter(Boolean).slice(0, 4) } });
  return el("div", {}, el("label", { textContent: label, htmlFor: input.id }), input, ...(hint ? [el("p", { className: "hint", textContent: hint })] : []));
}
function progress() {
  $("top").hidden = true; $("run").hidden = false;
  const list = outputs(), done = list.filter(o => o.text).length, all = list.length + 1;
  const doing = list.find(o => !o.text)?.doing || run.deck_step || "Writing your slides";
  const step = run.status === "queued" ? "Waiting to start" : run.status === "failed" ? "Stopped before it was finished" : `Step ${done + 1} of ${all}: ${doing}`;
  if ($("step").textContent !== step) $("step").textContent = step;
  document.title = step + " - Startup Pitch Deck";
  $("wait").textContent = run.status === "failed" ? "" : "Usually 2 to 5 minutes. You can close this page and come back";
  $("asks").hidden = run.status === "failed"; $("run").classList.toggle("alone", run.status === "failed");
  if (!$("early").children.length) $("early").append(...Object.keys(QUESTIONS).map(question));
  show($("steps"), $("reader"), live);
}
async function poll(at) {
  let wait = 2000;
  try {
    const data = await api("/" + at);
    if (id !== at) return;
    run = data;
    if (run.status === "done") {
      // Keep a half-typed answer: leaving the field saves it before the form goes away
      if ($("early").contains(document.activeElement)) { document.activeElement.blur(); await saving; run = await api("/" + at); if (id !== at) return; }
      $("run").hidden = true; return editor();
    }
    progress();
    if (run.status === "failed") return;
  } catch (e) {
    if (id !== at) return;
    if (e.status === 404) { remember(remembered().filter(x => x !== at)); history.replaceState(null, "", location.pathname); route(); return toast("That deck no longer exists"); }
    toast("Lost contact with the server. Trying again."); wait = 5000;
  }
  timer = setTimeout(poll, wait, at);
}

// ---------- Editor ----------
const main = () => $("frame").firstElementChild?.contentWindow, small = matchMedia("(max-width: 860px)");
// One save at a time, in order
function save(path, options) {
  const at = id;
  const say = text => { $("saved").textContent = $("kept").textContent = text; };
  say("Saving");
  return saving = saving.then(() => api(`/${at}${path}`, options)).then(data => {
    if (id !== at) return;
    const editing = run?.status === "done";
    run = data; say("Saved"); toast("");
    if (editing) refresh();
    return true;
  }).catch(e => { if (id === at) { say("Not saved"); toast(e.message); if (run?.status === "done") draw(); } });
}
const change = body => save("/deck", { method: "PATCH", body });
// The slide and the thumbnails redraw only what changed
function draw() {
  const news = { slides: run.slides, theme: run.deck.story.theme };
  main()?.postMessage(news, "*"); $("rail").querySelector("iframe")?.contentWindow.postMessage(news, "*");
}
function editor() {
  $("top").hidden = true; $("work").hidden = false; slide = 1; $("saved").textContent = $("kept").textContent = "";
  if (!remembered().includes(id)) remember([id, ...remembered()]);
  $("download").href = `decks/${id}?download=true`; $("pdf").href = `decks/${id}?print=1`;
  const frame = el("iframe", { title: "Slide", src: `decks/${id}?edit#1` });
  frame.setAttribute("sandbox", "allow-scripts");
  $("frame").replaceChildren(frame);
  $("rail").replaceChildren(thumb(`decks/${id}?rail`), ...SLIDES.map((name, i) => {
    const b = el("button", { type: "button" }, el("span", { textContent: i + 1 }));
    b.onclick = () => go(i + 1);
    return b;
  }));
  $("themes").replaceChildren(...Object.entries(THEMES).map(([key, name]) => {
    const b = el("button", { type: "button", title: name }); b.dataset.theme = key; b.setAttribute("aria-label", name);
    b.onclick = () => change({ theme: key });
    return b;
  }));
  refresh(); moved(); show($("past-steps"), $("past-reader"), past);
}
function refresh() {
  const left = run.to_do, name = run.deck.story.name || "Untitled deck";
  $("title").textContent = name; document.title = name + " - Startup Pitch Deck";
  $("undo").disabled = !run.can_undo;
  $("left").textContent = left.length ? `${left.length} left to finish` : "Ready to present";
  $("todo").replaceChildren(...left.map(item => {
    const guess = run.guesses.find(g => g.id === item.id);
    const open = el("button", { type: "button", className: "do" }, el("strong", { textContent: guess ? `${guess.label}: ${guess.id === "sales_per_month" ? "" : run.deck.plan.economics.currency}${guess.value.toLocaleString(run.deck.plan.economics.currency === "₹" ? "en-IN" : "en")}` : item.label }),
      el("span", { textContent: guess ? "A guess. Check it" : `Slide ${item.slide}` }));
    if (guess?.basis) open.title = "Guessed from: " + guess.basis;
    open.onclick = () => fill(item, guess);
    if (!guess) return el("li", {}, open);
    const keep = el("button", { type: "button", className: "link", textContent: "Keep" });
    keep.setAttribute("aria-label", `Keep ${guess.label}`); keep.onclick = () => change({ confirm: { [guess.id]: true } });
    return el("li", {}, open, keep);
  }), ...(left.length ? [] : [el("li", { className: "hint", textContent: "Read it aloud once with the notes before you send it" })]));
  for (const b of $("themes").children) b.setAttribute("aria-pressed", b.dataset.theme === run.deck.story.theme);
  marks(); draw(); if (document.activeElement !== $("notes")) notes();
}
function marks() {
  [...$("rail").querySelectorAll("button")].forEach((b, i) => {
    const open = run.to_do.some(t => t.slide === i + 1);
    b.className = open ? "open" : ""; b.setAttribute("aria-label", `Slide ${i + 1}, ${SLIDES[i]}${open ? ", unfinished" : ""}`);
    slide === i + 1 ? b.setAttribute("aria-current", "true") : b.removeAttribute("aria-current");
  });
}
function notes() {
  const [part, n] = slide > 5 ? ["plan", slide - 6] : ["story", slide - 1], text = run.deck[part].notes[n];
  $("notes-box").hidden = text === undefined; $("notes").value = text ?? "";
  $("notes").onchange = () => change({ edits: { [`${part}.notes.${n}`]: $("notes").value } });
}
function moved() {
  marks(); notes();
  $("prev").disabled = slide === 1; $("next").disabled = slide === SLIDES.length;
  $("present").href = `decks/${id}#${slide}`;
  $("tip").textContent = small.matches ? `Slide ${slide} of ${SLIDES.length}` : "Click any words, figure or photo on the slide to change it";
  $("rail").querySelector("[aria-current]").scrollIntoView({ block: "nearest", inline: "nearest" });
}
const go = n => main()?.postMessage({ go: n }, "*");
function fill(item, guess) {
  const path = guess ? "plan.economics." + item.id : item.id === "amount" ? "facts.amount" : `facts.${item.id}.0`;
  go(item.slide);
  if (small.matches) { wanted = path; return; }
  $("frame").firstElementChild.focus(); main().postMessage({ focus: path }, "*");
}
// Phones: the slide is too small to type on, so its words are listed as a form
let wanted = "";
function words(texts) {
  if ($("fields").contains(document.activeElement)) return;
  $("fields").replaceChildren(...texts.map(({ path, text, hint, number }, i) => {
    const input = el(number ? "input" : "textarea", { id: "w" + i, value: text, placeholder: hint });
    number ? Object.assign(input, { type: "number", min: 0, step: "any" }) : Object.assign(input, { rows: text.length > 40 || hint ? 2 : 1, maxLength: 600 });
    input.dataset.for = path;
    input.onchange = () => edited(path, number ? (input.value === "" ? NaN : +input.value) : input.value);
    const label = el("label", { htmlFor: input.id, textContent: number ? run.guesses.find(g => path.endsWith("." + g.id))?.label ?? "Amount" : /headline|name$/.test(path) ? "Headline" : hint ? "Yours to add" : "Text" });
    return el("div", {}, label, input);
  }));
  if (wanted) { const field = $("fields").querySelector(`[data-for="${wanted}"]`); if (field) { wanted = ""; field.focus(); } }
}
function edited(path, value) {
  if (typeof value === "number" && !(value >= 0)) { toast("Enter an amount of zero or more"); return draw(); }
  change({ edits: { [path]: value } });
}
addEventListener("message", e => {
  if (!run?.slides || e.source !== main()) return;
  const d = e.data ?? {};
  if (Number.isInteger(d.slide) && d.slide >= 1 && d.slide <= SLIDES.length) {
    if (d.slide !== slide) { slide = d.slide; if ($("fields").contains(document.activeElement)) document.activeElement.blur(); moved(); }
    if (small.matches && Array.isArray(d.texts)) words(d.texts);
  }
  if (typeof d.edit === "string") edited(d.edit, d.value);
  if (typeof d.confirm === "string") change({ confirm: { [d.confirm]: true } });
  if (typeof d.photo === "string") { slot = d.photo; $("remove").hidden = !run.photos.includes(slot); $("drop-text").textContent = "Choose a photo, or drop one here"; $("file").value = ""; $("photo").showModal(); }
  if (d.undo) undo();
  if (d.ready) draw();
});
const undo = () => { if (run.can_undo) save("/undo", { method: "POST" }); };
async function upload(file) {
  if (!file) return;
  $("drop-text").textContent = "Adding your photo";
  const ok = await save("/photos/" + slot, { method: "PUT", body: file });
  if (ok) $("photo").close(); else $("drop-text").textContent = "Choose another photo, or drop one here";
}
$("file").onchange = () => upload($("file").files[0]);
$("drop").ondragover = e => { e.preventDefault(); $("drop").classList.add("over"); };
$("drop").ondragleave = () => $("drop").classList.remove("over");
$("drop").ondrop = e => { e.preventDefault(); $("drop").classList.remove("over"); upload(e.dataTransfer.files[0]); };
$("remove").onclick = () => { save("/photos/" + slot, { method: "DELETE" }); $("photo").close(); };
$("undo").onclick = undo; $("prev").onclick = () => go(slide - 1); $("next").onclick = () => go(slide + 1);
$("open-research").onclick = () => { $("research").showModal(); reveal($("past-steps")); };
document.querySelectorAll("[data-close]").forEach(b => b.onclick = () => b.closest("dialog").close());
document.querySelectorAll("dialog").forEach(d => d.onclick = e => { if (e.target === d) d.close(); });
// Clicks inside the slide's frame do not reach this page, so watch for focus leaving too
addEventListener("click", e => { if (!$("export").contains(e.target) || e.target.closest("#export a")) $("export").open = false; });
addEventListener("blur", () => { $("export").open = false; });
addEventListener("keydown", e => {
  if (e.key === "Escape" && $("export").open) { $("export").open = false; $("export").firstElementChild.focus(); }
  if ($("work").hidden || document.querySelector("dialog[open]") || e.target.matches("input, textarea")) return;
  if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z") { e.preventDefault(); undo(); }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const by = { ArrowDown: 1, ArrowRight: 1, PageDown: 1, ArrowUp: -1, ArrowLeft: -1, PageUp: -1 }[e.key];
  if (by) { e.preventDefault(); go(slide + by); }
});

// ---------- Which screen ----------
function route() {
  clearTimeout(timer); toast("");
  id = location.hash.slice(1); run = undefined; live = {}; past = { pick: "verdict" }; wanted = "";
  document.querySelectorAll("dialog[open]").forEach(d => d.close());
  for (const box of ["steps", "reader", "early", "frame", "rail", "fields", "past-steps", "past-reader"]) { $(box).replaceChildren(); delete $(box).dataset.sign; }
  for (const screen of ["home", "run", "work"]) $(screen).hidden = true;
  $("top").hidden = false; $("back").hidden = !id; $("name").hidden = !!id; $("top").classList.toggle("inside", !!id); $("see").hidden = !!id; scrollTo(0, 0);
  id ? poll(id) : home();
}
$("form").onsubmit = e => { e.preventDefault(); start($("idea").value, $("submit")); };
$("example").onclick = () => { $("idea").value = EXAMPLE; count(); $("idea").focus(); };
$("idea").oninput = count;
document.querySelectorAll('a[href="./"]').forEach(a => a.onclick = e => { if (e.ctrlKey || e.metaKey || e.shiftKey) return; e.preventDefault(); if (location.hash) { history.pushState(null, "", location.pathname); route(); } });
// Back and forward fire both events; route once
addEventListener("popstate", route);
count(); route();
