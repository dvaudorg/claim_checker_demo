"""Model-based test of views/hypotheses.js, the composer (bug hunt, phase 2, piece 1).

Five asynchronous streams meet on one text box: code suggestions (debounce 350), the list preview (400), the
near-duplicates (500), "Look before checking" (a job that is followed), and Check (a job that is followed, then the page
moves on). fast-check types, waits, presses and leaves in orders no hand-written scenario thought of, and a scheduler
decides in which order the fake server's answers arrive. The properties are what a person sees (docs/manual/, docs/
DESIGN.md): the suggestions are for the words in the box, the list's count is the list's, no check starts twice, a page the
person left does nothing. See tests/_views_model.py for the runner, the profiles and how a failure becomes a test.
"""
from __future__ import annotations

import os

import pytest

from _views import needs_fast_check, needs_node
from _views_model import RUNNER, assert_long_ok, assert_ok, run_model, run_model_long

PIECE_INDEX = 0

PIECE = r"""
// the texts a person types (a command prints one by its name)
nameConst({
  A: "Repair cafes build community ties",
  B: "Volunteers learn skills at repair events",
  M: "Repair cafes build community and cut waste",
  L: "Repair cafes build community ties\nVolunteers learn skills at repair events",
  L2: "Repair cafes build community ties\nshort",
  SHORT: "Too short",
  EMPTY: "",
});

// ---- the fake server: one job table; an answer carries the tag of the request that produced it
const server = {
  jobs: new Map(), seq: 0, violations: [],
  step(w) { for (const j of this.jobs.values()) if (j.state === "running") this.end(j); },
  settle(w) { this.step(w); },
  end(j) {
    j.state = "done"; j.seconds = 2;
    if (j.kind === "prepare") j.result = { parts: [j.text + " ·a", j.text + " ·b"], terms: [[], []], split: true };
    else if (j.kind === "check") j.result = { hyp_id: "h-" + j.id + "-" + tag(j.text) };
    else j.result = { batch_id: "b" + j.id, checked: j.items.map((x, i) => ({ hyp_id: "h-" + j.id + "-" + i })), total: j.items.length };
  },
  start(w, project, kind, body, call) {
    const id = "j" + (++this.seq);
    const text = kind === "batch" ? (body.items || []).map((x) => x.text).join("\n") : body.text;
    const j = { id, project, kind, state: "running", title: String(text).slice(0, 120), text: kind === "batch" ? text : body.text, items: body.items || [], progress: {}, seconds: 0, mount: call.mount, n: call.n };
    this.jobs.set(id, j);
    return j;
  },
};
const HYP = { frameworks: [{ name: "sdg", title: "SDG targets", label: "target" }], passages: 40, search: null };
const SETTINGS = { backend: "claude_code", threshold: 0.6 };
const encoded = (path, key) => decodeURIComponent((path.match(new RegExp("[?&]" + key + "=([^&]*)")) || [, ""])[1]);

function answers(t, w) {
  const jobView = (j) => ({ id: j.id, project: j.project, kind: j.kind, state: j.state, title: j.title, progress: j.progress, seconds: j.seconds, result: j.result });
  t.answer(/.*/, (body, path, method, call) => {
    const bare = path.split("?")[0];
    let m;
    if (method === "GET" && bare === "/api/state") return t.LIB.App.state;
    if (method === "GET" && bare === "/api/jobs") return { jobs: [...server.jobs.values()].map(jobView) };
    if (method === "GET" && (m = bare.match(/^\/api\/jobs\/([^/]+)$/))) { const j = server.jobs.get(m[1]); return j ? jobView(j) : t.fail(404, "No such job: " + m[1]); }
    if ((m = bare.match(/^\/api\/projects\/([^/]+)(\/.*)?$/))) {
      const project = decodeURIComponent(m[1]), rest = m[2] || "";
      if (method === "GET" && rest === "") return HYP;
      if (method === "GET" && rest === "/documents") return { documents: [{ doc_id: "d1", title: "Report", ai_access: "cloud" }, { doc_id: "d2", title: "Paper", ai_access: "cloud" }] };
      if (method === "GET" && rest === "/hypotheses") return { hypotheses: [], counts: {} };
      if (method === "GET" && rest === "/suggest") { const x = tag(encoded(path, "text")); return { codes: [{ code: x, description: "for " + x }] }; }
      if (method === "POST" && rest === "/batches/preview") return { items: lines(body.text).map((x) => ({ text: x })) };
      if (method === "POST" && rest === "/hypotheses/similar") return {};
      if (method === "POST" && rest === "/prepare") return { job: { id: server.start(w, project, "prepare", body, call).id } };
      if (method === "POST" && rest === "/checks") {
        const dup = [...server.jobs.values()].find((j) => j.kind === "check" && j.text === body.text && j.state === "running");
        if (dup) server.violations.push(`H4 two POST checks with the same text while the first one's job (${dup.id}) is not ended`);
        return { job: { id: server.start(w, project, "check", body, call).id } };
      }
      if (method === "POST" && rest === "/batches") {
        const text = (body.items || []).map((x) => x.text).join("\n");
        const dup = [...server.jobs.values()].find((j) => j.kind === "batch" && j.project === project && j.text === text && j.state === "running");
        if (dup) server.violations.push(`H4 two POST batches of the same list while the first one's job (${dup.id}) is not ended`);
      }
      if (method === "POST" && rest === "/batches") return { job: { id: server.start(w, project, "batch", body, call).id } };
    }
    return undefined;   // not answered: the harness lists it as a call it did not expect
  });
}

// ---- reading the page as a person does
const box = () => document.getElementById("hyp");
const runBtn = (w) => w.view.querySelector(".hyp-actions .btn-primary");
// what the suggestion row holds, unless the row is hidden (list mode hides the codebook row: nothing to see there)
const suggested = (w) => {
  const el = w.view.querySelector(".suggest");
  for (let n = el; n && n !== w.view; n = n.parentNode) if (n.hidden) return [];
  return [...new Set(w.t.allText(el).match(/T\d{4}/g) || [])];
};
const prepared = (w) => w.view.querySelectorAll(".prep-part-input").map((x) => x.value);
const sessionJob = (k) => { const v = sessionStorage.getItem("enlens." + k); return v === null ? null : JSON.parse(v); };

// ---- the commands
// FOUND-3: Check pressed, and the near-duplicate look (or the list's preview) it waits for, or the start itself, still on its
// way: when the person leaves now, the check starts all the same and the page they left follows it, takes over sessionStorage
// and, when it ends, moves them to its result (checkOne and checkList continue after cleanup, which cannot stop what has
// not begun). FOUND-4 is a look's POST prepare answered after the person left: the left page polls its job. FOUND-6: Check
// pressed again while the first press still waits for the list's count: the list is started twice (the button is only
// disabled once `busy` is set, after the count). A leave in those moments, and a second press, are not generated, so the
// hunt goes on; the regression tests below keep them (an entry with `strict: [3]` puts the exclusion of FOUND-3 back).
const START = (c) => c.method === "POST" && /\/(checks|batches)$/.test(c.path.split("?")[0]);
const unresolvedPress = (w) => {
  const calls = w.t.calls, last = w.model.pressCall;
  if (last === undefined || calls.slice(last).some(START)) return false;
  return calls.some((c) => c.done === null && /\/similar$|batches\/preview$/.test(c.path.split("?")[0]));
};
const outstanding = (w) => (!w.strict.has(3) && (w.t.calls.some((c) => c.done === null && START(c)) || unresolvedPress(w)))
  || (!w.strict.has(4) && w.t.calls.some((c) => c.done === null && c.method === "POST" && /\/prepare$/.test(c.path)));
const canPress = (w) => w.strict.has(6) || !unresolvedPress(w);
const TYPED = (x) => ({ field: "box", text: x });
Object.assign(C, {
  type: (label, x) => cmd("type", [label, x], (w) => !!box(), async (w) => { w.model.lastTyped = x; await w.t.type(box(), x); }, { typed: TYPED(x) }),
  click: (label) => cmd("click", [label], (w) => { const el = w.t.find(label, { within: w.view }); return !!el && !el.disabled; }, async (w) => { await w.t.click(w.t.find(label, { within: w.view })); }),
  check: () => cmd("check", [], (w) => { const b = runBtn(w); return !!b && !b.disabled && canPress(w); }, async (w) => { w.model.pressCall = w.t.calls.length; await w.t.click(runBtn(w)); }),
  press: (key, o) => cmd("press", [key, o], (w) => !!box() && !runBtn(w).disabled && canPress(w), async (w) => { w.model.pressCall = w.t.calls.length; await w.t.press(key, box(), o); }),
  jobStep: () => cmd("jobStep", [], (w) => jobsOf(server).some((j) => j.state === "running"), async (w) => { server.step(w); await w.t.settle(0); }),
});

const PIECE = {
  name: "hypotheses", index: PIECE_INDEX,
  own: /suggest|similar|batches\/preview|prepare|checks|batches$|\/api\/jobs\/[^/]+$/, keys: /activeCheck|activeBatch|draft/, poll: null,
  // FOUND-1: cleanup cancels the list preview and near-duplicate debounces but not fetchSuggestions', so a page the person
  // left (or another project's) still sends its suggest request when the 350 ms are up. Left out here, kept in REGRESSIONS.
  // FOUND-2: the same for the near-duplicate look (POST …/hypotheses/similar) that the list's preview starts when its
  // answer comes after the person left: a read-only request of a page that is gone.
  skipStale: { 1: /^GET \/api\/projects\/[^/]+\/suggest/, 2: /^POST \/api\/projects\/[^/]+\/hypotheses\/similar/ },
  busy: outstanding,
  settings: SETTINGS, server,
  async setup(t, w) {
    server.jobs.clear(); server.seq = 0; server.violations = [];
    t.state({ settings: SETTINGS });
    answers(t, w);
  },
  async render(t, w) { await t.render("views/hypotheses.js", "renderHypotheses", [], {}); },
  onBack(w) {
    const t_norm = (x) => flat(x).toLowerCase();
    // H6: the box holds what was typed, unless the check of that text has finished (forgetDraft)
    const want = w.model.lastTyped || "";
    const got = box().value;
    const finished = jobsOf(server).some((j) => j.kind === "check" && j.state === "done" && t_norm(j.text) === t_norm(want));
    if (got !== want && !(got === "" && finished)) throw new PropertyFailed("H6", `back to the page: the box holds ${JSON.stringify(got)} but the person typed ${JSON.stringify(want)}`);
  },
  arbs() {
    const texts = FC.constantFrom("A", "B", "M", "L", "L2", "SHORT", "EMPTY").map((n) => globalThis[n]);
    return [
      [4, FC.constant(C.release())],
      [11, FC.constantFrom(...TICKS).map((ms) => C.tick(ms))],
      [9, texts.map((x) => C.type("Your hypothesis", x))],
      [3, FC.constant(C.click("Look before checking"))],
      [3, FC.constant(C.check())],
      [2, FC.constant(C.press("Enter", { ctrl: true }))],
      [2, FC.constant(C.click("Check each part separately"))],
      [2, FC.constant(C.jobStep())],
      [4, FC.constant(C.leave())],
      [4, FC.constant(C.back())],
      [3, FC.constant(C.switchTo("Other"))],
      [2, FC.constant(C.switchTo("Study"))],
      [1, FC.constant(C.quiet())],
    ];
  },
  motifs() {
    const text = FC.constantFrom("A", "B", "M", "L", "L2", "SHORT").map((n) => globalThis[n]);
    const wait = FC.constantFrom(120, 350, 500, 1000);
    const ty = (x) => C.type("Your hypothesis", x);
    return [
      // two requests of one kind on their way at once, and the box typed in while they are
      [6, FC.tuple(text, text, wait, wait).map(([a, b, t1, t2]) => [ty(a), C.tick(t1), ty(b), C.tick(t2), C.release(), C.release()])],
      [4, FC.tuple(text, wait).map(([a, t1]) => [ty(a), C.tick(t1), ty(a), C.tick(t1), C.release()])],
      // the person leaves, or goes to another project, while a request is on its way
      [4, FC.tuple(text, wait, FC.constantFrom("leave", "Other", "Study")).map(([a, t1, how]) => [ty(a), C.tick(t1), how === "leave" ? C.leave() : C.switchTo(how), C.release(), C.back()])],
      [3, FC.tuple(text, wait).map(([a, t1]) => [ty(a), C.tick(t1), C.switchTo("Other"), C.tick(500), C.release(), C.release()])],
      // a look or a check, and the box changed meanwhile
      [3, FC.tuple(text, text).map(([a, b]) => [ty(a), C.tick(500), C.click("Look before checking"), ty(b), C.release(), C.jobStep(), C.release()])],
      [3, FC.tuple(text, text).map(([a, b]) => [ty(a), C.tick(500), C.release(), C.check(), ty(b), C.release(), C.jobStep(), C.release()])],
      // Check pressed twice at once, on a list the page has not counted yet
      [2, FC.constantFrom("L", "L2").map((n) => [ty(globalThis[n]), C.press("Enter", { ctrl: true }), C.check(), C.release(), C.release(), C.release()])],
    ];
  },
  always: [
    { code: "H3", words: "prepared parts are of the text in the box", check(w) {
      if (!w.mounted) return null;
      const cur = box().value.trim(), got = prepared(w);
      const bad = got.find((x) => x !== cur + " ·a" && x !== cur + " ·b");
      return got.length && bad !== undefined && !/^$/.test(bad) ? `the parts shown are ${JSON.stringify(got)} for a box holding ${JSON.stringify(cur)}` : null;
    } },
    { code: "H4", words: "no two checks of one text, or lists of one text, at once", check: () => server.violations[0] || null },
    { code: "H5", words: "a check's result opens only for the page now mounted, of its project", check(w) {
      const fresh = navs.slice(w.navsSeen); w.navsSeen = navs.length;
      for (const h of fresh) {
        const m = String(h).match(/^#\/h\/(.+)$/); if (!m) continue;
        const j = server.jobs.get((decodeURIComponent(m[1]).match(/^h-(j\d+)-/) || [])[1]);
        if (!w.mounted) return `${h} opened by a page the person had left`;
        if (!j) return `${h} is no job's result`;
        if (j.project !== w.project) return `${h} is the result of a check of ${j.project}, opened from the page of ${w.project}`;
      }
      return null;
    } },
    { code: "H7", words: "the active check kept in the tab is of the project that started it", check(w) {
      for (const x of ssWrites.slice(w.writesSeen)) {
        if (x.value === null || !/activeCheck|activeBatch/.test(x.key)) continue;
        const j = server.jobs.get(JSON.parse(x.value));
        if (!j || j.project !== x.project) return `${x.key} was set to ${x.value} (project ${j ? j.project : "none"}) by the page of ${x.project}`;
      }
      w.writesSeen = ssWrites.length; return null;
    } },
  ],
  quiet: [
    { code: "H1", words: "the suggestions shown are for the text in the box", check(w) {
      const text = box().value, single = lines(text).length < 2;
      // the newest request of this page decides: when its answer was an error there is nothing to show
      const mine = w.t.calls.filter((c) => c.mount === w.mountSeq && /\/suggest$/.test(c.path.split("?")[0]));
      const newest = mine[mine.length - 1];
      const want = single && text.trim().length >= 10 && !(newest && newest.failed) ? [tag(text.trim())] : [];
      const got = suggested(w);
      return JSON.stringify(got) === JSON.stringify(want) ? null : `shown ${JSON.stringify(got)}, wanted ${JSON.stringify(want)} for ${JSON.stringify(text)}`;
    } },
    { code: "H2", words: "the list line counts the list in the box", check(w) {
      const text = box().value;
      if (lines(text).length < 2) return null;
      const n = lines(text).filter((x) => x.length >= 10).length;
      const line = flat(w.t.text(w.view.querySelector(".hyp-list-line")));
      // the newest preview of this page failed: the list line says why instead of counting
      const asked = w.t.calls.filter((c) => c.mount === w.mountSeq && /\/batches\/preview$/.test(c.path.split("?")[0]));
      if (asked.length && asked[asked.length - 1].failed) return line ? null : "the preview failed and the list line is empty";
      // FOUND-5: preview() takes an answer for the text in the box whichever request it answers, so a failure that arrives after
      // a later request's good answer (the same text typed twice) replaces the list by its error. Left out; REGRESSIONS keeps it.
      if (!w.strict.has(5) && asked.some((f) => f.failed && asked.some((g) => !g.failed && g.n > f.n && g.done < f.done))) return null;
      const got = (line.match(/^(\d+) hypothes/) || [])[1];
      const label = flat(w.t.allText(runBtn(w)));
      if (Number(got) !== n) return `the list line says ${JSON.stringify(line)} for ${n} hypotheses`;
      return label === `Check ${n}` ? null : `the button says ${JSON.stringify(label)}, wanted Check ${n}`;
    } },
  ],
  shapeMins: { overtaken: 30, "left-pending": 20, switched: 10, "fail-retry": 15, "twice-pending": 20, "typed-while-waiting": 30 },
};

const REGRESSIONS = [
  // pasted from what the runner printed with a fault planted for a moment in views/hypotheses.js (`if (!mine()) return;`
  // dropped from fetchSuggestions): an older answer of suggestions drawn over the box's newer text
  { name: "H1 the suggestions shown are for the text in the box", fails: [{ n: 14, how: "down" }, { n: 5, how: "down" }, { n: 35, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::POST /api/projects/Study/batches/preview resolved
-> [task${3}] promise::POST /api/projects/Study/hypotheses/similar resolved
-> [task${4}] promise::POST /api/projects/Study/prepare resolved
-> [task${2}] promise::GET /api/projects/Study/suggest?text=Repair%20cafes%20build%20community%20 resolved
-> [task${6}] promise::GET /api/jobs/j1 resolved
-> [task${8}] promise::GET /api/state resolved
-> [task${7}] promise::GET /api/jobs resolved
-> [task${5}] promise::GET /api/jobs resolved`,
    steps: [
    C.release(),
    C.type("Your hypothesis", L),
    C.tick(500),
    C.click("Look before checking"),
    C.type("Your hypothesis", SHORT),
    C.release(),
    C.jobStep(),
    C.release(),
    C.click("Check each part separately"),
    C.switchTo("Study"),
    C.type("Your hypothesis", M),
    C.tick(500),
    C.click("Look before checking"),
    C.type("Your hypothesis", A),
    C.release(),
    C.jobStep(),
    C.release(),
    C.type("Your hypothesis", SHORT),
    C.tick(500),
    C.release()] },
  // the findings: each one's exclusion is off (`strict`), so each fails as it did when it was found (see the xfail tests)
  { name: "FOUND-1 a page the person left still asks for suggestions", strict: [1], fails: [{ n: 5, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::GET /api/projects/Study/suggest?text=Repair%20cafes%20build%20community%20 resolved`,
    steps: [
    C.check(),
    C.type("Your hypothesis", A),
    C.tick(120),
    C.type("Your hypothesis", A),
    C.tick(120),
    C.release(),
    C.leave()] },
  { name: "FOUND-2 a page the person left asks for near-duplicates when its list preview answers", strict: [2], fails: [{ n: 6, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::POST /api/projects/Study/batches/preview resolved
-> [task${2}] promise::POST /api/projects/Study/hypotheses/similar pending`,
    steps: [
    C.type("Your hypothesis", L2),
    C.tick(1000),
    C.switchTo("Other"),
    C.tick(500),
    C.release(),
    C.release(),
    C.leave(),
    C.type("Your hypothesis", A),
    C.tick(120),
    C.leave(),
    C.release(),
    C.back(),
    C.back()] },
  { name: "FOUND-3 Check pressed, person leaves, the left page still starts the check and follows it", strict: [3], fails: [{ n: 5, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::GET /api/projects/Study/suggest?text=Repair%20cafes%20build%20community%20 resolved
-> [task${2}] promise::POST /api/projects/Study/hypotheses/similar resolved
-> [task${3}] promise::POST /api/projects/Study/hypotheses/similar resolved
-> [task${6}] promise::POST /api/projects/Study/hypotheses/similar resolved
-> [task${5}] promise::GET /api/projects/Study/suggest?text=Repair%20cafes%20build%20community%20 resolved
-> [task${4}] promise::POST /api/projects/Study/checks resolved
-> [task${7}] promise::GET /api/jobs pending
-> [task${8}] promise::GET /api/jobs/j1 pending`,
    steps: [
    C.type("Your hypothesis", A),
    C.tick(500),
    C.release(),
    C.check(),
    C.type("Your hypothesis", A),
    C.release(),
    C.jobStep(),
    C.release(),
    C.type("Your hypothesis", A),
    C.tick(1000),
    C.switchTo("Other"),
    C.release(),
    C.back(),
    C.type("Your hypothesis", L),
    C.tick(120),
    C.type("Your hypothesis", SHORT),
    C.tick(1000),
    C.release(),
    C.release(),
    C.type("Your hypothesis", A)] },
  { name: "FOUND-4 Look pressed, person leaves, the left page still follows the look", strict: [4], fails: [{ n: 5, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${2}] promise::GET /api/projects/Other/suggest?text=Repair%20cafes%20build%20community%20 resolved
-> [task${3}] promise::POST /api/projects/Other/hypotheses/similar resolved
-> [task${4}] promise::POST /api/projects/Other/prepare resolved
-> [task${1}] promise::GET /api/projects/Study/suggest?text=Repair%20cafes%20build%20community%20 pending
-> [task${5}] promise::GET /api/jobs/j1 pending`,
    steps: [
    C.type("Your hypothesis", A),
    C.tick(120),
    C.switchTo("Other"),
    C.tick(500),
    C.release(),
    C.release(),
    C.click("Look before checking"),
    C.leave(),
    C.check(),
    C.type("Your hypothesis", A),
    C.type("Your hypothesis", A),
    C.tick(120),
    C.switchTo("Other"),
    C.tick(500),
    C.release(),
    C.release()] },
  { name: "FOUND-5 an older failed list preview replaces a newer good one", strict: [5], fails: [{ n: 11, how: "down" }, { n: 5, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::POST /api/projects/Study/batches/preview resolved
-> [task${2}] promise::GET /api/projects/Study/suggest?text=Repair%20cafes%20build%20community%20 resolved
-> [task${4}] promise::POST /api/projects/Study/prepare resolved
-> [task${8}] promise::POST /api/projects/Study/batches/preview resolved
-> [task${9}] promise::POST /api/projects/Study/hypotheses/similar resolved
-> [task${5}] promise::GET /api/jobs resolved
-> [task${7}] promise::POST /api/projects/Study/batches/preview resolved
-> [task${6}] promise::GET /api/jobs/j1 resolved
-> [task${3}] promise::POST /api/projects/Study/hypotheses/similar resolved`,
    steps: [
    C.jobStep(),
    C.type("Your hypothesis", L),
    C.press("Enter", {"ctrl":true}),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.type("Your hypothesis", A),
    C.tick(500),
    C.click("Look before checking"),
    C.type("Your hypothesis", A),
    C.release(),
    C.jobStep(),
    C.release(),
    C.back(),
    C.type("Your hypothesis", L2),
    C.tick(500),
    C.type("Your hypothesis", L2),
    C.tick(500),
    C.release()] },
  { name: "FOUND-6 Check pressed twice on an uncounted list starts the list twice", strict: [6], fails: [{ n: 10, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::POST /api/projects/Study/batches/preview resolved
-> [task${3}] promise::POST /api/projects/Study/hypotheses/similar resolved
-> [task${2}] promise::POST /api/projects/Study/hypotheses/similar resolved
-> [task${5}] promise::POST /api/projects/Study/batches resolved
-> [task${4}] promise::POST /api/projects/Study/batches resolved
-> [task${6}] promise::GET /api/jobs resolved
-> [task${9}] promise::GET /api/jobs/j2 resolved
-> [task${8}] promise::GET /api/jobs resolved
-> [task${7}] promise::GET /api/jobs/j1 resolved
-> [task${11}] promise::GET /api/jobs resolved
-> [task${13}] promise::GET /api/jobs resolved
-> [task${10}] promise::GET /api/jobs/j2 resolved
-> [task${14}] promise::GET /api/jobs resolved
-> [task${12}] promise::GET /api/projects/Study/hypotheses?threshold=0.6 resolved
-> [task${18}] promise::GET /api/projects/Study/hypotheses?batch=bj2 resolved
-> [task${17}] promise::GET /api/jobs resolved
-> [task${15}] promise::GET /api/state resolved
-> [task${16}] promise::GET /api/projects/Study/hypotheses?threshold=0.6 resolved`,
    steps: [
    C.click("Check each part separately"),
    C.type("Your hypothesis", L),
    C.press("Enter", {"ctrl":true}),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.click("Check each part separately")] },
];
"""


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    return run_model(PIECE_JS, tmp_path_factory.mktemp("views-model-hypotheses"), index=PIECE_INDEX)


PIECE_JS = PIECE


@needs_node
@needs_fast_check
def test_the_composer_holds_its_properties_under_any_order_of_answers(model):
    assert_ok(model["model"])


@needs_node
@needs_fast_check
def test_regression_a_stale_answer_of_suggestions_is_not_drawn(model):
    """The first run of the runner on a view with its newest-request guard removed (a fault planted for a moment): what it
    printed, pasted as it came. It fails with the fault and holds on the real page."""
    assert_ok(model["reg:H1 the suggestions shown are for the text in the box"])


# the findings (nothing in src/ is changed here): each regression entry has its exclusion off, so it fails as it did when
# it was found; strict xfail, so the day the page is fixed the test says so and the exclusion in PIECE can go
FOUND = {
    1: ("FOUND-1 a page the person left still asks for suggestions",
        "cleanup() cancels the preview and near-duplicate debounces but not fetchSuggestions', so a page left within 350 ms of typing still sends its suggest request"),
    2: ("FOUND-2 a page the person left asks for near-duplicates when its list preview answers",
        "preview() goes on to lookNear() when its answer comes after the person left: a request of a page that is gone, naming the old project"),
    3: ("FOUND-3 Check pressed, person leaves, the left page still starts the check and follows it",
        "checkOne/checkList continue after cleanup(): the check starts, the left page follows it, writes activeCheck and, when it ends, navigates to its result"),
    4: ("FOUND-4 Look pressed, person leaves, the left page still follows the look",
        "lookBtn's handler starts watchJob after cleanup() ran, so the left page polls the look's job to its end"),
    5: ("FOUND-5 an older failed list preview replaces a newer good one",
        "preview() compares the box's text, not the request: a failure answered after a later success of the same text shows the error and disables Check"),
    6: ("FOUND-6 Check pressed twice on an uncounted list starts the list twice",
        "checkList() sets busy only after the list is counted, so the button is enabled for a second press, which starts the same list again"),
}


def _found(n):
    name, why = FOUND[n]

    @pytest.mark.xfail(strict=True, reason=f"FOUND-{n}: {why}")
    @needs_node
    @needs_fast_check
    def test(model):
        assert_ok(model["reg:" + name])

    test.__name__ = f"test_found_{n}"
    return test


for _n in FOUND:
    globals()[f"test_found_{_n}"] = _found(_n)


@pytest.mark.random
@pytest.mark.heavy
@pytest.mark.skipif(os.environ.get("ENLENS_LONG_RANDOM") != "1", reason="the long random run of the nightly (ENLENS_LONG_RANDOM=1)")
@needs_node
@needs_fast_check
def test_the_composer_long_random_run(tmp_path):
    """3000 runs of up to 40 commands, in 6 Node processes with a random seed each (printed in its statistics line, and with the
    path of a failure: ENLENS_VIEWS_SEED and ENLENS_VIEWS_PATH rerun it here, shrunk)."""
    assert_long_ok(run_model_long(PIECE_JS, tmp_path, index=PIECE_INDEX))
