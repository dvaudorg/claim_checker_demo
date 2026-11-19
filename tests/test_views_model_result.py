"""Model-based test of views/result.js, a result under the five-second look (bug hunt, phase 2, piece 2).

A result page is looked at again every few seconds while a check waits (`armWait`), a judgement is saved and the page is
drawn again from the answer (`applyJudgement`), a comment or a note is typed in and saved on leaving the field, "New
answers came in" is held while a field is in use. fast-check does these in orders no hand-written scenario thought of,
and a scheduler decides in which order the fake server's answers arrive. The properties are what a person sees: the
verdict on a card is the one that was saved, what they are typing stays where it is, the note they wrote last is the one
that is kept. See tests/_views_model.py for the runner, the profiles and how a failure becomes a test.
"""
from __future__ import annotations

import os

import pytest

from _views import needs_fast_check, needs_node
from _views_model import assert_long_ok, assert_ok, run_model, run_model_long

PIECE_INDEX = 1

PIECE = r"""
nameConst({ N1: "Check the 2019 report by hand", N2: "Trust the newer survey", N3: "ask the author", C1: "the next sentence says", C2: "see page 4", C3: "not clear" });

const PX = (o) => ({ passage_id: "p1", doc_id: "d1", title: "Repair report", text: "Volunteers fix toasters for free.", quote: "Volunteers fix toasters",
  quote_start: 0, quote_end: 23, verdict: "supports", ai_verdict: "supports", confidence: 0.9, counted: true, read_by: "claude-sonnet",
  in_corpus: true, page: 3, round: 1, found_by: "keywords", ...o });
const AI = { p1: "supports", p2: "partially_supports", p3: "refutes", p4: "supports", p5: "refutes", p6: "partially_supports" };
// the two verdicts a card does not carry: a judgement that changes what is shown
const OTHER = { p1: ["Partly supports", "Contradicts"], p2: ["Supports", "Contradicts"], p3: ["Supports", "Partly supports"] };
const SHOWN = { supports: "Supports", partially_supports: "Partly supports", refutes: "Contradicts" };
const H = (project) => `/api/projects/${project}/hypotheses/h1`;

// ---- the fake server: per project, the judgements the person saved, the note and the excerpts there are
const server = {
  stores: {},
  of(project, w) { return this.stores[project] || (this.stores[project] = { judge: {}, note: "", extra: 0, status: w.world.waiting ? "waiting" : "supported", noteLog: [] }); },
  ids(s) { return ["p1", "p2", "p3", ...["p4", "p5", "p6"].slice(0, s.extra)]; },
  sig(s) { return this.ids(s).map((id) => id + ":" + ((s.judge[id] && s.judge[id].verdict) || AI[id]) + ":" + ((s.judge[id] && s.judge[id].note) || "")).join("|") + "|" + s.status; },
  build(project, w) {
    const s = this.of(project, w);
    const passages = this.ids(s).map((id) => {
      const j = s.judge[id];
      return PX({ passage_id: id, text: "Excerpt " + id + " of the report.", quote: "Excerpt " + id, quote_end: 9 + id.length, ai_verdict: AI[id], verdict: (j && j.verdict) || AI[id],
        my_verdict: j && j.verdict ? j.verdict : null, user_verdict: j && j.verdict ? j.verdict : null, my_note: j ? j.note : "", user_note: j ? j.note : "",
        changed: !!(j && j.verdict && j.verdict !== AI[id]), reviewed: !!(j && j.verdict) });
    });
    return { hyp_id: "h1", text: "Repair cafés build community", status: s.status, threshold: 0.6, options: {}, decomposed: false, model: "claude-sonnet", note: s.note,
      parts: [{ claim_id: "c1", part: 1, claim: "Repair cafés build community", status: s.status, passages, rounds_info: [], model: "claude-sonnet" }] };
  },
  settle(w) { for (const s of Object.values(this.stores)) s.status = "supported"; },
};
const SETTINGS = { threshold: 0.6, backend: "claude_code" };

function answers(t, w) {
  t.answer(/.*/, (body, path, method, call) => {
    const bare = path.split("?")[0];
    let m;
    if (method === "GET" && bare === "/api/state") return t.LIB.App.state;
    if (method === "GET" && bare === "/api/jobs") return { jobs: [] };
    if (method === "GET" && bare === "/api/servers") return { servers: [] };
    if (method === "GET" && bare === "/api/local-status") return { running: false, models: [] };
    if (!(m = bare.match(/^\/api\/projects\/([^/]+)(\/.*)?$/))) return undefined;
    const project = decodeURIComponent(m[1]), rest = m[2] || "";
    const s = server.of(project, w);
    if (method === "GET" && rest === "/retractions") return { by_doc: {} };
    if (method === "GET" && rest === "/sharing/check/h1") return { shared: false };
    if (method === "GET" && /^\/documents\/[^/]+\/file$/.test(rest)) return t.fail(404, "no file");
    if (method === "GET" && rest === "/shared-folder") return { folder: null };
    if (method === "GET" && rest === "/sync-poller") return t.fail(404, "none");
    if (method === "GET" && rest === "/queue") return { route: "claude_code", can_start: true, waiting: 3, being_answered: 0, runner: {} };
    if (method === "GET" && rest === "/hypotheses/h1/unread") return { documents: [] };
    if (method === "GET" && rest === "/hypotheses/h1") return call.snap.body;   // as the app saw it when the request arrived
    if (method === "PUT" && (m = rest.match(/^\/claims\/c1\/judgements\/(p\d)$/))) {
      if (body.verdict || (body.note && body.note.trim())) s.judge[m[1]] = { verdict: body.verdict || null, note: body.note || "" }; else delete s.judge[m[1]];
      return { moved: null };
    }
    if (method === "PUT" && rest === "/hypotheses/h1/note") { s.note = body.note; s.noteLog.push(body.note); return { saved: true }; }
    return undefined;
  });
}

// ---- reading the page as a person does
const cardOf = (w, id) => w.view.querySelector(`[data-passage="${id}"]`);
const panelOf = (card) => card.querySelector(".judge-panel");
const ACT = "button, [role=radio], [role=button]";
const shownVerdict = (w, card) => { const first = w.t.text(card).split("\n")[0]; const m = first.match(/^(Supports|Partly supports|Contradicts)\b/); return m ? m[1] : null; };
const noteBox = () => document.getElementById("note");
const commentBox = (card) => card && card.querySelector('[data-hold^="comment:"]');
const blurActive = () => { const a = document.activeElement; if (a && a !== document.body) { a.dispatchEvent(new Event("blur", { bubbles: false })); a.blur(); } };
// a field in use: the one the person is in, or a note typed and not (yet) kept by the app (the page's noteDirty)
const heldNow = (w) => {
  const a = document.activeElement;
  if (w.model.held || (a && a !== document.body && a.dataset && a.dataset.hold)) return true;
  if (noteBox() && noteBox().value !== server.of(w.project, w).note) return true;
  // the newest save of the note failed: the page still has it as not saved (it says Not saved)
  const saves = w.t.calls.filter((c) => c.method === "PUT" && c.path === `${H(w.project)}/note`);
  return !!saves.length && saves[saves.length - 1].failed;
};
const drawnSig = (w) => w.view.querySelectorAll("[data-passage]").map((c) => c.dataset.passage).sort().join(",");

// ---- the commands
Object.assign(C, {
  judge: (pid, v) => cmd("judge", [pid, v], (w) => {
    const card = cardOf(w, pid); if (!card || !panelOf(card)) return false;
    return !!w.t.find(v, { within: panelOf(card), hidden: true, sel: ACT });
  }, async (w) => {
    const card = cardOf(w, pid), panel = panelOf(card);
    blurActive(); w.model.held = null;
    if (w.t.hidden(panel)) { const toggle = w.t.find(/^(Judge differently|Edit judgement|Judge this excerpt)/, { within: card }); if (toggle) await w.t.click(toggle); }
    const opt = w.t.find(v, { within: panelOf(cardOf(w, pid)), sel: ACT });
    if (opt) await w.t.click(opt);
  }),
  undo: () => cmd("undo", [], (w) => !!w.t.find("Undo", { within: document.getElementById("toasts") }), async (w) => { blurActive(); w.model.held = null; w.model.undone = (w.model.undone || 0) + 1; await w.t.click(w.t.find("Undo", { within: document.getElementById("toasts") })); }),
  comment: (pid, x) => cmd("comment", [pid, x], (w) => { const card = cardOf(w, pid); return !!card && !!commentBox(card); }, async (w) => {
    const card = cardOf(w, pid);
    blurActive();
    if (w.t.hidden(panelOf(card))) { const toggle = w.t.find(/^(Judge differently|Edit judgement|Judge this excerpt)/, { within: card }); if (toggle) await w.t.click(toggle); }
    const el = commentBox(cardOf(w, pid));
    await w.t.type(el, x);
    w.model.held = { key: el.dataset.hold, value: x, rel: w.t.released }; w.model.lastComment = x;
  }, { typed: { field: "comment", text: x } }),
  note: (x) => cmd("note", [x], () => !!noteBox(), async (w) => { blurActive(); await w.t.type(noteBox(), x); w.model.held = { key: "note", value: x, rel: w.t.released }; (w.model.notes = w.model.notes || {})[w.project] = x; }, { typed: { field: "note", text: x } }),
  blur: () => cmd("blur", [], () => true, async (w) => { blurActive(); w.model.held = null; await w.t.settle(0); }),
  showThem: () => cmd("showThem", [], (w) => { const b = w.t.find("Show them", { within: w.view.querySelector(".res-new-answers") || w.view }); return !!b && !!w.view.querySelector(".res-new-answers") && !w.view.querySelector(".res-new-answers").hidden; },
    async (w) => { const b = w.t.find("Show them", { within: w.view.querySelector(".res-new-answers") }); b.click(); await w.t.settle(0); w.model.showed = true; }),
  elsewhere: () => cmd("elsewhere", [], (w) => server.of(w.project, w).extra < 3, async (w) => { if (w.model.held) w.shapes.add("job-ends-while-held"); server.of(w.project, w).extra++; await w.t.settle(0); }),
});

const PIECE = {
  name: "result", index: PIECE_INDEX,
  own: /hypotheses\/h1(\?|\/note)|judgements/, keys: /enlens\.(result|draft)/, poll: /^GET \/api\/projects\/[^/]+\/(hypotheses\/h1\?|queue$)/,
  // FOUND-12: cleanup() saves a note typed and not saved yet (saveNoteOnLeave) but does not cancel the debounce that was going to, so
  // a second PUT of the same note leaves the page 600 ms after the person typed, from a page that is gone.
  // FOUND-10: a judgement saved just before the person left: its answer comes to the page they left, which fetches the result again
  // (applyJudgement), draws it into a page that is gone and asks what is unread. Read-only, but requests of a left page naming the old project.
  skipStale: { 12: /^PUT \/api\/projects\/[^/]+\/hypotheses\/h1\/note/, 10: /^GET \/api\/projects\/[^/]+\/hypotheses\/h1(\?|\/unread)/ },
  // the Undo of a toast outlives its page and undoes that save where it was made: the person pressed it, so its call is theirs
  pressed: (w, c) => c.method === "PUT" && /\/judgements\//.test(c.path) && (w.model.undone || 0) > 0,
  // FOUND-11: saveNoteOnLeave() wraps a promise in try/catch, which cannot catch it: when the app does not answer, the browser logs an
  // uncaught rejection (the console only; the person sees nothing).
  allowErrors: { 11: /^TypeError: Failed to fetch/ },
  minFails: 2,   // fail-retry needs a failed answer and a later good one of its kind: the first calls are many, the saves few
  settings: SETTINGS, server,
  // the app answers a read with what it holds when the read arrives; the answer may be let through later (the saves apply when let through)
  onSend(w, c) {
    const m = c.method === "GET" && c.path.match(/^\/api\/projects\/([^/]+)\/hypotheses\/h1\?/);
    if (!m) return;
    const project = decodeURIComponent(m[1]), s = server.of(project, w);
    c.snap = { body: server.build(project, w), verdicts: Object.fromEntries(server.ids(s).map((id) => [id, (s.judge[id] && s.judge[id].verdict) || AI[id]])) };
    c.verdicts = c.snap.verdicts;
  },
  worldArb: () => FC.record({ waiting: FC.boolean() }),
  async setup(t, w) {
    server.stores = {};
    const R = await t.module("views/result.js"); R.forgetOriginals();
    t.state({ settings: SETTINGS });
    answers(t, w);
  },
  async render(t, w) { await t.render("views/result.js", "renderResult", ["h1"], {}); },
  onBack(w) { w.model.held = null; },
  arbs() {
    const pid = FC.constantFrom("p1", "p2", "p3");
    const verdict = FC.constantFrom("Supports", "Partly supports", "Contradicts");
    const comment = FC.constantFrom("C1", "C2", "C3").map((n) => globalThis[n]);
    const noteText = FC.constantFrom("N1", "N2", "N3").map((n) => globalThis[n]);
    return [
      [4, FC.constant(C.release())],
      [11, FC.constantFrom(...TICKS).map((ms) => C.tick(ms))],
      [4, FC.tuple(pid, verdict).map(([p, v]) => C.judge(p, v))],
      [2, FC.constant(C.undo())],
      [6, FC.tuple(pid, comment).map(([p, x]) => C.comment(p, x))],
      [5, noteText.map((x) => C.note(x))],
      [2, FC.constant(C.blur())],
      [2, FC.constant(C.showThem())],
      [2, FC.constant(C.elsewhere())],
      [2, FC.constant(C.leave())],
      [2, FC.constant(C.back())],
      [3, FC.constant(C.switchTo("Other"))],
      [2, FC.constant(C.switchTo("Study"))],
      [1, FC.constant(C.quiet())],
    ];
  },
  motifs(world) {
    const pid = FC.constantFrom("p1", "p2", "p3");
    const verdict = FC.constantFrom("Supports", "Partly supports", "Contradicts");
    const noteText = FC.constantFrom("N1", "N2", "N3").map((n) => globalThis[n]);
    const comment = FC.constantFrom("C1", "C2", "C3").map((n) => globalThis[n]);
    const wait = FC.constantFrom(600, 1000, 5200);
    return [
      // the look is on its way when a judgement is saved: the look's answer, taken before the save, may be let through last
      ...(world.waiting ? [[16, FC.tuple(pid, FC.nat(1)).map(([p, k]) => [C.tick(5200), C.judge(p, OTHER[p][k]), C.release(), C.release(), C.release(), C.release()])]] : []),
      // a judgement saved while the look is on its way, and another look after it
      [5, FC.tuple(pid, verdict, wait).map(([p, v, t1]) => [C.tick(t1), C.judge(p, v), C.tick(t1), C.release(), C.release(), C.release()])],
      [3, FC.tuple(pid, verdict, pid, verdict).map(([p, v, q, u]) => [C.judge(p, v), C.judge(q, u), C.release(), C.release(), C.release(), C.release()])],
      // the note typed twice, saved by the pause, answers let through the other way round
      [8, FC.tuple(noteText, noteText, wait).map(([a, b, t1]) => [C.note(a), C.tick(700), C.note(b), C.tick(700), C.blur(), C.release(), C.release(), C.release()])],
      // a comment typed again in its card while the save of the first is on its way
      [6, FC.tuple(pid, comment, comment).map(([p, x, y]) => [C.comment(p, x), C.blur(), C.comment(p, y), C.release(), C.release(), C.release()])],
      // a comment typed while new answers come in, then the bar
      [4, FC.tuple(pid, comment).map(([p, x]) => [C.comment(p, x), C.elsewhere(), C.tick(5200), C.release(), C.tick(5200), C.release(), C.showThem()])],
      [3, FC.tuple(noteText).map(([a]) => [C.note(a), C.elsewhere(), C.tick(5200), C.release(), C.tick(700), C.release(), C.showThem(), C.blur()])],
      // the person leaves, or goes to another project, with answers on their way
      [9, FC.tuple(pid, verdict, FC.constantFrom("leave", "Other", "Other")).map(([p, v, how]) => [C.judge(p, v), how === "leave" ? C.leave() : C.switchTo("Other"), C.release(), C.release(), C.back()])],
      [2, FC.tuple(noteText).map(([a]) => [C.note(a), C.tick(700), C.leave(), C.release(), C.back()])],
    ];
  },
  always: [
    { code: "R2", words: "what is being typed stays, with the focus", check(w) {
      const held = w.model.held; if (!held || !w.mounted) return null;
      const el = [...w.view.querySelectorAll("[data-hold]")].find((x) => x.dataset.hold === held.key);
      // FOUND-7 and FOUND-8: a save (a comment saved on leaving its field, a judgement) still on its way, or answered, while the
      // person types in a comment. The save's answer draws the page, and draw() gives the field back nothing while the save's
      // focusAfter is set: the focus goes to the card's first button (Agree) and the keys the person types go there (7), and the
      // comment's draft is dropped "because it went with the save", so the field shows the older text the save carried (8).
      // Left out of the checks; the entries of REGRESSIONS put them back (`strict`).
      const saves = w.t.calls.filter((c) => c.method === "PUT" && /\/judgements\//.test(c.path));
      const inSave = saves.some((c) => c.done === null || c.done > held.rel)
        || saves.some((c) => c.done !== null && w.t.calls.some((g) => g.method === "GET" && /\/hypotheses\/h1\?/.test(g.path) && g.rel0 >= c.done && (g.done === null || g.done > held.rel)));   // its re-read too
      if (!el) return inSave && !w.strict.has(8) ? null : `the field ${held.key} is gone from the page`;
      if (el.value !== held.value && (w.strict.has(8) || !inSave)) return `${held.key} holds ${JSON.stringify(el.value)}, the person typed ${JSON.stringify(held.value)}`;
      // 7 at its root: putOnce() sets the save's focusAfter before the request and clears it only in the drawing that follows. A
      // save that failed (or whose re-read failed) leaves it set, and the next redraw of any kind (the look, "Show them", a note's
      // answer) uses it up instead of giving the typed field back: the focus goes to the card's Agree button. So after a failed
      // save the focus check is left out (as it is for a save in flight, above).
      const puts = w.t.calls.filter((c) => c.method === "PUT" && /\/judgements\//.test(c.path) && c.mount === w.mountSeq && c.done !== null);
      const stale = puts.some((p) => p.failed || w.t.calls.some((g) => g.method === "GET" && /\/hypotheses\/h1\?/.test(g.path) && g.rel0 >= p.done && g.failed));
      if (document.activeElement !== el && (w.strict.has(7) || !(inSave || stale))) return `${held.key} is no longer the field in use (focus is on ${JSON.stringify(w.t.focused())})`;
      return null;
    } },
    { code: "R3", words: "a page shows an answer the app gave", check(w) {
      if (!w.mounted) return null;
      const bar = w.view.querySelector(".res-new-answers");
      if (w.model.showed) {
        w.model.showed = false;
        if (bar && !bar.hidden) return "after Show them the bar is still there";
      }
      return null;
    } },
  ],
  quiet: [
    { code: "R1", words: "each card shows the verdict of the newest answer the page asked for", check(w) {
      if (heldNow(w)) return null;
      // Only on the first opening of the page: once the person has left and come back, a request of the page they left (the re-read of a save
      // answered late) is stamped with the new page and cannot be told from its own, and the new page's first read may have been answered
      // by the app before it applied a save that was still on its way: nothing the page could know.
      if (w.mountSeq > 1) return null;
      // what the app said to the newest request of this page (by when it was sent: the page draws the newest request's answer and drops an older
      // one that arrives later, which is right; the app may have changed between two answers, and nothing in the page could know). When that
      // request failed the page says so ("could not show it yet: open it again") and keeps what it drew.
      const reads = w.t.calls.filter((c) => c.method === "GET" && c.mount === w.mountSeq && c.path.startsWith(`${H(w.project)}?`));   // not a left page's (FOUND-10)
      const newest = reads[reads.length - 1];
      if (!newest || newest.failed || newest.done === null) return null;
      for (const card of w.view.querySelectorAll("[data-passage]")) {
        const id = card.dataset.passage, want = newest.verdicts[id];
        if (!want || want === "not_relevant") continue;
        const got = shownVerdict(w, card);
        if (got !== SHOWN[want]) return `${id} shows ${JSON.stringify(got)}, the newest answer (#${newest.n}) says ${JSON.stringify(SHOWN[want])}`;
      }
      return null;
    } },
    { code: "R3", words: "the bar 'New answers came in' is only there while a field is in use", check(w) {
      const bar = w.view.querySelector(".res-new-answers");
      if (!bar || bar.hidden || heldNow(w)) return null;
      // FOUND-14: armWait's look is `load(…).catch(() => {})` and only draw() or an unchanged answer arms the next one, so a look that
      // fails (the app busy for a moment) ends the five-second looking for good: the bar that was kept stays, and so does "Waiting for
      // Claude Code" however long ago it ended. Left out after a failed look; the entry of REGRESSIONS puts it back.
      if (!w.strict.has(14) && w.t.calls.some((c) => c.method === "GET" && c.mount === w.mountSeq && c.failed && c.path.startsWith(`${H(w.project)}?`))) return null;
      return "the bar is shown with no field in use";
    } },
    { code: "R4", words: "nothing says Saving…", check(w) {
      if (!/Saving…/.test(w.t.text(w.view))) return null;
      // FOUND-13: two judgements saved close together draw from the newest re-read only (the older one's is dropped, as it should be); when
      // that one fails, only its own card's "Saving…" is cleared and the older card says "Saving…" for good. Left out when a re-read failed.
      if (!w.strict.has(13) && w.t.calls.some((c) => c.method === "GET" && c.mount === w.mountSeq && c.failed && c.path.startsWith(`${H(w.project)}?`))) return null;
      return `the page says "Saving…" with every answer in`;
    } },
    { code: "R5", words: "the note the person wrote last is the one kept", check(w) {
      if (heldNow(w)) return null;
      for (const [project, last] of Object.entries(w.model.notes || {})) {
        const s = server.of(project, w);
        // the newest save of that project's note failed: the box says "Not saved" and an error was shown, so the app is right to keep the earlier note
        const sent = w.t.calls.filter((c) => c.method === "PUT" && c.path === `${H(project)}/note`);
        if (sent.length && sent[sent.length - 1].failed) continue;
        // FOUND-9: noteCard sends each save as its own request and does not wait for the one before: two saves overtaking one another
        // leave the older note in the app while the box says "Saved". Left out here; the entry of REGRESSIONS puts it back.
        const puts = sent.filter((c) => c.done !== null);
        if (!w.strict.has(9) && puts.some((a) => puts.some((b) => b.n > a.n && b.done < a.done))) continue;
        if (s.note !== last) return `the app keeps ${JSON.stringify(s.note)} for ${project}, the person's last note there was ${JSON.stringify(last)}`;
      }
      return null;
    } },
  ],
  shapes(w) {
    const out = [], calls = w.t.calls;
    const looks = calls.filter((c) => c.method === "GET" && /\/hypotheses\/h1\?/.test(c.path) && c.done !== null);
    const puts = calls.filter((c) => c.method === "PUT" && /\/judgements\//.test(c.path) && c.done !== null);
    if (looks.some((l) => puts.some((p) => l.rel0 < p.done && p.rel0 < l.done))) out.push("look-crosses-save");
    return out;
  },
  shapeMins: { overtaken: 30, "left-pending": 20, switched: 10, "fail-retry": 15, "twice-pending": 20, "typed-while-waiting": 30, "look-crosses-save": 15, "job-ends-while-held": 10 },
};

const REGRESSIONS = [
  // pasted from what the runner printed with a fault planted for a moment in views/result.js (`mine()` dropped from fetchResult: the
  // answer of an older request drawn over a newer one): a look sent before a save and answered after the save's own re-read
  { name: "R1 each card shows the verdict of the newest answer the page asked for", fails: [{ n: 17, how: "down" }, { n: 16, how: "down" }], world: {"waiting":true}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${2}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${8}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${4}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
-> [task${6}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${10}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${7}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${9}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${3}] promise::PUT /api/projects/Study/claims/c1/judgements/p3 resolved
-> [task${12}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
-> [task${14}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${5}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${11}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${15}] promise::GET /api/projects/Study/hypotheses/h1/unread resolved
-> [task${13}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved`,
    steps: [
    C.comment("p3", C3),
    C.elsewhere(),
    C.tick(5200),
    C.release(),
    C.tick(5200),
    C.release(),
    C.showThem(),
    C.comment("p1", C3),
    C.note(N2),
    C.note(N2),
    C.tick(700),
    C.note(N2),
    C.tick(700),
    C.blur(),
    C.release(),
    C.release(),
    C.release(),
    C.tick(5200),
    C.judge("p1", "Partly supports"),
    C.release()] },
  // the findings: each one's exclusion is off (`strict`), so each fails as it did when it was found (see the xfail tests)
  { name: "FOUND-7 a failed or unanswered save leaves its focus note, and the next redraw takes the focus from the box being typed in", strict: [7], fails: [{ n: 5, how: "500" }, { n: 0, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
-> [task${2}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved`,
    steps: [
    C.showThem(),
    C.comment("p1", C1),
    C.blur(),
    C.comment("p1", C1),
    C.release(),
    C.release(),
    C.release(),
    C.elsewhere()] },
  { name: "FOUND-8 a comment typed while its earlier save is on its way is replaced by the saved text", strict: [8], fails: [{ n: 5, how: "500" }, { n: 0, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
-> [task${2}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved`,
    steps: [
    C.showThem(),
    C.comment("p1", C2),
    C.blur(),
    C.comment("p1", C1),
    C.release(),
    C.release(),
    C.release(),
    C.elsewhere()] },
  { name: "FOUND-9 two note saves overtaking one another leave the older note in the app", strict: [9], fails: [{ n: 5, how: "500" }, { n: 0, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor()`
-> [task${2}] promise::PUT /api/projects/Study/claims/c1/judgements/p3 resolved
-> [task${1}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${3}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${7}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${6}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${4}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${5}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${9}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
-> [task${10}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${8}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${11}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${12}] promise::GET /api/projects/Study/hypotheses/h1/unread resolved`,
    steps: [
    C.tick(5200),
    C.judge("p3", "Partly supports"),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.note(N1),
    C.tick(700),
    C.note(N2),
    C.tick(700),
    C.blur(),
    C.release(),
    C.release(),
    C.release(),
    C.tick(5200),
    C.judge("p1", "Partly supports"),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  { name: "FOUND-10 a judgement saved just before leaving: the page left re-reads the result", strict: [10], fails: [{ n: 5, how: "500" }, { n: 5, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/projects/Study/claims/c1/judgements/p3 resolved
-> [task${2}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 pending`,
    steps: [
    C.judge("p3", "Supports"),
    C.leave(),
    C.release(),
    C.release(),
    C.back(),
    C.note(N1),
    C.elsewhere(),
    C.tick(5200),
    C.release(),
    C.tick(700),
    C.release(),
    C.showThem(),
    C.blur(),
    C.judge("p1", "Supports"),
    C.leave(),
    C.release(),
    C.release(),
    C.back()] },
  { name: "FOUND-11 the note saved on leaving is an unhandled rejection when the app does not answer", strict: [11], fails: [{ n: 5, how: "500" }, { n: 9, how: "down" }], world: {"waiting":false}, scheduler: FC.schedulerFor()`
-> [task${2}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${1}] promise::PUT /api/projects/Study/hypotheses/h1/note pending`,
    steps: [
    C.note(N1),
    C.tick(700),
    C.leave(),
    C.release(),
    C.back(),
    C.comment("p1", C1),
    C.blur(),
    C.comment("p1", C1),
    C.release(),
    C.release(),
    C.release(),
    C.back(),
    C.tick(0)] },
  { name: "FOUND-12 a note typed just before leaving is saved again by the page left", strict: [12], fails: [{ n: 5, how: "500" }, { n: 5, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${2}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved`,
    steps: [
    C.note(N1),
    C.leave(),
    C.elsewhere()] },
  { name: "FOUND-13 a judgement whose re-read was overtaken by a failing one says Saving… for good", strict: [13], fails: [{ n: 17, how: "down" }, { n: 17, how: "500" }, { n: 12, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor()`
-> [task${3}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${1}] promise::PUT /api/projects/Study/claims/c1/judgements/p3 resolved
-> [task${5}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${2}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${4}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${7}] promise::PUT /api/projects/Study/claims/c1/judgements/p2 resolved
-> [task${8}] promise::PUT /api/projects/Study/claims/c1/judgements/p2 resolved
-> [task${6}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${9}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${10}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved`,
    steps: [
    C.comment("p3", C2),
    C.note(N2),
    C.tick(700),
    C.note(N1),
    C.tick(700),
    C.blur(),
    C.release(),
    C.release(),
    C.release(),
    C.comment("p2", C1),
    C.elsewhere(),
    C.tick(5200),
    C.release(),
    C.tick(5200),
    C.release(),
    C.showThem(),
    C.judge("p2", "Supports"),
    C.comment("p3", C1),
    C.showThem()] },
  { name: "FOUND-14 one failed look stops the page looking again", strict: [14], fails: [{ n: 17, how: "down" }, { n: 18, how: "down" }, { n: 13, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
-> [task${2}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${3}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${4}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${6}] promise::PUT /api/projects/Study/claims/c1/judgements/p2 resolved
-> [task${7}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${5}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
-> [task${8}] promise::PUT /api/projects/Study/claims/c1/judgements/p2 resolved
-> [task${9}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
-> [task${11}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${10}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${12}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved`,
    steps: [
    C.comment("p1", C1),
    C.blur(),
    C.comment("p1", C2),
    C.release(),
    C.release(),
    C.release(),
    C.switchTo("Study"),
    C.note(N1),
    C.tick(5200),
    C.judge("p2", "Contradicts"),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.judge("p2", "Supports"),
    C.judge("p1", "Contradicts"),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.tick(120)] },
];
"""


PIECE_JS = PIECE


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    return run_model(PIECE_JS, tmp_path_factory.mktemp("views-model-result"), index=PIECE_INDEX)


@needs_node
@needs_fast_check
def test_a_result_holds_its_properties_under_any_order_of_answers(model):
    assert_ok(model["model"])


@needs_node
@needs_fast_check
def test_regression_an_older_answer_is_not_drawn_over_a_newer_one(model):
    """What the runner printed with the newest-request guard of fetchResult removed for a moment (a planted fault), pasted as it
    came: it fails with the fault and holds on the real page."""
    assert_ok(model["reg:R1 each card shows the verdict of the newest answer the page asked for"])


FOUND = {
    7: ("FOUND-7 a failed or unanswered save leaves its focus note, and the next redraw takes the focus from the box being typed in",
        "putOnce() sets focusAfter before the request and only a drawing clears it: after a failed save the next redraw (the look, Show them) skips giveBack() and puts the focus on the card's Agree button"),
    8: ("FOUND-8 a comment typed while its earlier save is on its way is replaced by the saved text",
        "putOnce() deletes the comment's draft when its save succeeds, so the answer's redraw shows the older saved text over what was typed after the save was sent"),
    9: ("FOUND-9 two note saves overtaking one another leave the older note in the app",
        "noteCard sends each save as its own request without waiting for the one before: the older request landing last leaves the older note, the box says Saved"),
    10: ("FOUND-10 a judgement saved just before leaving: the page left re-reads the result",
         "applyJudgement() goes on after the person left: it fetches the result again (and what is unread) for a page that is gone"),
    11: ("FOUND-11 the note saved on leaving is an unhandled rejection when the app does not answer",
         "saveNoteOnLeave() puts fetch() in try/catch, which cannot catch a promise: the console logs an uncaught TypeError"),
    12: ("FOUND-12 a note typed just before leaving is saved again by the page left",
         "cleanup() saves the note (saveNoteOnLeave) but does not cancel the 600 ms debounce, so the page left sends the same note again"),
    13: ("FOUND-13 a judgement whose re-read was overtaken by a failing one says Saving… for good",
         "applyJudgement() of the older save is dropped as stale; the newer one's re-read fails and clears only its own card's Saving…"),
    14: ("FOUND-14 one failed look stops the page looking again",
         "armWait()'s look is load().catch(() => {}) and only draw() or an unchanged answer arms the next one: a failed look ends the looking, and the kept bar stays"),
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
def test_a_result_long_random_run(tmp_path):
    """3000 runs of up to 40 commands, in 6 Node processes with a random seed each (printed in its statistics line, and with the
    path of a failure: ENLENS_VIEWS_SEED and ENLENS_VIEWS_PATH rerun it here, shrunk)."""
    assert_long_ok(run_model_long(PIECE_JS, tmp_path, index=PIECE_INDEX))
