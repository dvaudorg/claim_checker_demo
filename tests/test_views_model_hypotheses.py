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
  // the real server's same-work guard (server.py _same_work, Jobs.start(unique=...)): a check or list started again, with every word and option
  // the same (spaces aside), while the first runs in the project, gets the running job and nothing starts. (The reader, Settings' AI, is one here.)
  sameWork(project, kind, body) {
    const squash = (x) => String(x ?? "").split(/\s+/).filter(Boolean).join(" ");
    const key = JSON.stringify([project, kind, { ...body, text: body.text === undefined ? undefined : squash(body.text), items: body.items && body.items.map((x) => ({ ...x, text: squash(x.text) })) }]);
    return key;
  },
  start(w, project, kind, body, call) {
    if (kind !== "prepare") {
      const key = this.sameWork(project, kind, body);
      const running = [...this.jobs.values()].find((j) => j.state === "running" && j.kind === kind && j.key === key);
      if (running) return running;
    }
    const id = "j" + (++this.seq);
    const text = kind === "batch" ? (body.items || []).map((x) => x.text).join("\n") : body.text;
    const j = { id, project, kind, state: "running", title: String(text).slice(0, 120), text: kind === "batch" ? text : body.text, items: body.items || [], progress: {}, seconds: 0, mount: call.mount, n: call.n, key: kind === "prepare" ? null : this.sameWork(project, kind, body) };
    this.jobs.set(id, j);
    return j;
  },
};
const HYP = { frameworks: [{ name: "sdg", title: "SDG targets", label: "target" }], passages: 40, search: null };
const SETTINGS = { backend: "claude_code", threshold: 0.6 };
const encoded = (path, key) => decodeURIComponent((path.match(new RegExp("[?&]" + key + "=([^&]*)")) || [, ""])[1]);

// triage views-rs (review B2): the real server returns the running job for an identical start, so a second start of the same work (a
// Ctrl+Enter pressed again, another tab) is no second job and is not flagged. A start that came from the person pressing the Check button is:
// the page knows what this tab has running (or sent and not yet had answered), so it must not offer Check for those words again
// (the start is sent a request or two after the press, so the press is told by what the person did last: the button, or Ctrl+Enter)
const offered = (w, call) => w.model.startedBy === "button";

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
        const dup = [...server.jobs.values()].find((j) => j.kind === "check" && j.project === project && j.text === body.text && j.state === "running");
        if (dup && (dup.key !== server.sameWork(project, "check", body) || offered(w, call))) server.violations.push(`H4 two POST checks with the same text while the first one's job (${dup.id}) is not ended`);
        return { job: { id: server.start(w, project, "check", body, call).id } };
      }
      if (method === "POST" && rest === "/batches") {
        const text = (body.items || []).map((x) => x.text).join("\n");
        const dup = [...server.jobs.values()].find((j) => j.kind === "batch" && j.project === project && j.text === text && j.state === "running");
        if (dup && (dup.key !== server.sameWork(project, "batch", body) || offered(w, call))) server.violations.push(`H4 two POST batches of the same list while the first one's job (${dup.id}) is not ended`);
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
// FOUND-3, 4 and 6 (fixed in phase 2): a leave while Check, the near-duplicate look it waits for, the start or a look is on its way,
// and a second press while the first still waits for the list's count, are generated now. The regression entries below keep them.
const TYPED = (x) => ({ field: "box", text: x });
Object.assign(C, {
  type: (label, x) => cmd("type", [label, x], (w) => !!box(), async (w) => { w.model.lastTyped = x; await w.t.type(box(), x); }, { typed: TYPED(x) }),
  click: (label) => cmd("click", [label], (w) => { const el = w.t.find(label, { within: w.view }); return !!el && !el.disabled; }, async (w) => { await w.t.click(w.t.find(label, { within: w.view })); }),
  check: () => cmd("check", [], (w) => { const b = runBtn(w); return !!b && !b.disabled ; }, async (w) => { w.model.startedBy = "button"; await w.t.click(runBtn(w)); }),
  press: (key, o) => cmd("press", [key, o], (w) => !!box() && !runBtn(w).disabled , async (w) => { if (key === "Enter" && o && o.ctrl) w.model.startedBy = "keys"; await w.t.press(key, box(), o); }),
  jobStep: () => cmd("jobStep", [], (w) => jobsOf(server).some((j) => j.state === "running"), async (w) => { server.step(w); await w.t.settle(0); }),
  // for REGRESSIONS only (not generated): Check can be pressed now, for the words in the box (nothing of theirs runs)
  usable: () => cmd("usable", [], () => true, async (w) => {
    await w.t.settle(0);
    const b = runBtn(w), text = box().value.trim();
    const runs = jobsOf(server, w.project).some((j) => (j.kind === "check" || j.kind === "batch") && j.state === "running" && j.text === text);
    if (!runs && (!b || b.disabled)) throw new PropertyFailed("H8", `Check stays disabled for ${JSON.stringify(text)}, and nothing of it runs`);
  }),
});

const PIECE = {
  name: "hypotheses", index: PIECE_INDEX,
  own: /suggest|similar|batches\/preview|prepare|checks|batches$|\/api\/jobs\/[^/]+$/, keys: /activeCheck|activeBatch|draft/, poll: null,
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
  // the findings of phase 2, fixed: each one replays as the run that found it, and now passes
  { name: "fixed FOUND-1 a page the person left still asks for suggestions", fails: [{ n: 5, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::GET /api/projects/Study/suggest?text=Repair%20cafes%20build%20community%20 resolved`,
    steps: [
    C.check(),
    C.type("Your hypothesis", A),
    C.tick(120),
    C.type("Your hypothesis", A),
    C.tick(120),
    C.release(),
    C.leave()] },
  { name: "fixed FOUND-2 a page the person left asks for near-duplicates when its list preview answers", fails: [{ n: 6, how: "500" }], scheduler: FC.schedulerFor()`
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
  { name: "fixed FOUND-3 Check pressed, person leaves, the left page still starts the check and follows it", fails: [{ n: 5, how: "500" }], scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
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
  { name: "fixed FOUND-4 Look pressed, person leaves, the left page still follows the look", fails: [{ n: 5, how: "500" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::GET /api/projects/Other/suggest?text=Repair%20cafes%20build%20community%20 resolved
-> [task${2}] promise::POST /api/projects/Other/hypotheses/similar resolved
-> [task${3}] promise::POST /api/projects/Other/prepare resolved
-> [task${4}] promise::GET /api/jobs/j1 pending`,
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
  { name: "fixed FOUND-5 an older failed list preview replaces a newer good one", fails: [{ n: 11, how: "down" }, { n: 5, how: "500" }], scheduler: FC.schedulerFor()`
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
  { name: "fixed FOUND-6 Check pressed twice on an uncounted list starts the list twice", fails: [{ n: 10, how: "500" }], scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.click("Check each part separately"),
    C.type("Your hypothesis", L),
    C.press("Enter", {"ctrl":true}),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.click("Check each part separately")] },
  // review R-5: Check pressed, the person leaves before the start is answered and comes back: the box must not invite the same check
  // again (the fake server's H4 says so when a second start of the running text arrives)
  { name: "fixed R-5 a check sent just before leaving is picked up again on return", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.leave(),
    C.release(),
    C.release(),
    C.back(),
    C.release(),
    C.check(),
    C.release(),
    C.release()] },
  // triage VIEWS1 (a nightly run, seed 766411957, path "344", shrunk by hand): as R-5, but the start is answered only after the
  // person came back, so the page drawn on return did not know of it and offered the same list (or check) again
  { name: "fixed VIEWS1 a list sent just before leaving and answered after the return is not started again", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", L2),
    C.press("Enter", {"ctrl":true}),
    C.release(),
    C.release(),
    C.leave(),
    C.back(),
    C.check(),
    C.release(),
    C.release()] },
  { name: "fixed VIEWS1 a check sent just before leaving and answered after the return is not started again", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.leave(),
    C.back(),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // triage VIEWS1, review: the start is sent in Study, the person goes to Other before it is answered and it is answered
  // there; the page of Other threw Study's SENT away, so back in Study nothing was followed and Check offered it again
  { name: "fixed VIEWS1 a check sent just before switching project and answered there is not started again", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.switchTo("Other"),
    C.release(),
    C.switchTo("Study"),
    C.check(),
    C.release(),
    C.release(),
    C.release()] },
  { name: "fixed VIEWS1 a list sent just before switching project and answered there is not started again", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", L2),
    C.press("Enter", {"ctrl":true}),
    C.release(),
    C.release(),
    C.switchTo("Other"),
    C.release(),
    C.switchTo("Study"),
    C.check(),
    C.release(),
    C.release()] },
  // a start that fails once the person is back (or while on another project) leaves Check usable for the same words
  { name: "VIEWS1 a check sent just before leaving that fails after the return leaves Check usable", fails: [{ n: 7, how: "500" }], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.leave(),
    C.back(),
    C.release(),
    C.usable()] },
  { name: "VIEWS1 a check sent just before switching project that fails there leaves Check usable on return", fails: [{ n: 7, how: "down" }], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.switchTo("Other"),
    C.release(),
    C.switchTo("Study"),
    C.usable()] },
  // the page drawn twice while the start is on its way: only the page now drawn follows it, and Check stays blocked
  { name: "VIEWS1 a check still on its way through two returns is followed once and not started again", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.leave(),
    C.back(),
    C.leave(),
    C.back(),
    C.release(),
    C.check(),
    C.release(),
    C.release(),
    C.release()] },
  // triage VIEWS1, F3c (long runs, seeds 1673279020 and 1888406901): a list the page followed, picked up again from
  // activeBatch after a leave, did not block Check: a list job's title is "N hypotheses", not its words
  { name: "fixed F3c a running list picked up again on return is not started again", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", L2),
    C.press("Enter", {"ctrl":true}),
    C.release(),
    C.release(),
    C.release(),
    C.leave(),
    C.back(),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // triage VIEWS1, the long run after F3c (seed 1625791934, path "30", shrunk by hand): the box changed while the list's
  // near-duplicates were looked for, so the list sent was kept under the box's new words and Check offered it again
  { name: "fixed VIEWS1 a list whose box changed before it was sent is known by its own words", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", L),
    C.tick(500),
    C.release(),
    C.check(),
    C.type("Your hypothesis", SHORT),
    C.release(),
    C.release(),
    C.leave(),
    C.back(),
    C.type("Your hypothesis", L),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // triage VIEWS1 (the long run after F3c, seed 1112271175, path "176", shrunk by hand): Check pressed for other words while a
  // list ran; the box went back to the running list while those words were counted, and that list was sent again
  { name: "fixed VIEWS1 Check pressed for other words does not send the running list the box went back to", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", L2),
    C.tick(500),
    C.release(),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.type("Your hypothesis", L),
    C.press("Enter", {"ctrl":true}),
    C.type("Your hypothesis", L2),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // triage VIEWS1, second review: Check A in Study, the person goes to Other before it is answered and it is answered there;
  // a check of B started in Other put Study's SENT aside (one for the whole tab), so back in Study A was offered again
  { name: "fixed VIEWS1 a check started in another project does not put aside the one answered there for Study", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.switchTo("Other"),
    C.release(),
    C.type("Your hypothesis", B),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.switchTo("Study"),
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // triage VIEWS1, the owner's decision on H6 (a long run, seed 521646606, path "214"): a list that ended cleared the draft,
  // so the box was empty on return; a list's words now stay (only a finished check's go, as its result opens)
  { name: "fixed VIEWS1 a list that ended leaves its words in the box on return", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30]),
    steps: [
    C.type("Your hypothesis", L2),
    C.press("Enter", {"ctrl":true}),
    C.release(),
    C.release(),
    C.release(),
    C.jobStep(),
    C.tick(600),
    C.release(),
    C.release(),
    C.release(),
    C.leave(),
    C.back()] },
  // triage VIEWS1, second review (found while choosing the fix): A checked and followed in Study, B checked in Other, back
  // in Study A was not followed (activeCheck held B, of Other) and Check offered A again; the tab's own checks are asked
  { name: "fixed VIEWS1 a check followed in Study is followed again after a check in another project", fails: [], scheduler: FC.schedulerFor([1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40]),
    steps: [
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.switchTo("Other"),
    C.type("Your hypothesis", B),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.switchTo("Study"),
    C.type("Your hypothesis", A),
    C.tick(600),
    C.release(),
    C.release(),
    C.check(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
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


# the findings of phase 2, fixed in views/hypotheses.js: each replay of the run that found it passes now
FOUND = {
    1: "fixed FOUND-1 a page the person left still asks for suggestions",
    2: "fixed FOUND-2 a page the person left asks for near-duplicates when its list preview answers",
    3: "fixed FOUND-3 Check pressed, person leaves, the left page still starts the check and follows it",
    4: "fixed FOUND-4 Look pressed, person leaves, the left page still follows the look",
    5: "fixed FOUND-5 an older failed list preview replaces a newer good one",
    6: "fixed FOUND-6 Check pressed twice on an uncounted list starts the list twice",
    7: "fixed R-5 a check sent just before leaving is picked up again on return",
    8: "fixed VIEWS1 a list sent just before leaving and answered after the return is not started again",
    9: "fixed VIEWS1 a check sent just before leaving and answered after the return is not started again",
    10: "fixed VIEWS1 a check sent just before switching project and answered there is not started again",
    11: "fixed VIEWS1 a list sent just before switching project and answered there is not started again",
    12: "VIEWS1 a check sent just before leaving that fails after the return leaves Check usable",
    13: "VIEWS1 a check sent just before switching project that fails there leaves Check usable on return",
    14: "VIEWS1 a check still on its way through two returns is followed once and not started again",
    15: "fixed F3c a running list picked up again on return is not started again",
    16: "fixed VIEWS1 a list whose box changed before it was sent is known by its own words",
    17: "fixed VIEWS1 Check pressed for other words does not send the running list the box went back to",
    18: "fixed VIEWS1 a check started in another project does not put aside the one answered there for Study",
    19: "fixed VIEWS1 a list that ended leaves its words in the box on return",
    20: "fixed VIEWS1 a check followed in Study is followed again after a check in another project",
}


def _found(n):
    @needs_node
    @needs_fast_check
    def test(model):
        assert_ok(model["reg:" + FOUND[n]])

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
