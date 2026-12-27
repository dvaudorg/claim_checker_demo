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
const blurActive = () => { if (currentW) currentW.model.agreed = null; const a = document.activeElement; if (a && a !== document.body) { a.dispatchEvent(new Event("blur", { bubbles: false })); a.blur(); } };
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
  // R-3: a comment typed in the card, then Agree pressed as a mouse does (the press keeps the focus in the comment box, which goes with the judgement)
  agree: (pid, x) => cmd("agree", [pid, x], (w) => { const card = cardOf(w, pid); return !!card && !!commentBox(card) && !!w.t.find("Agree", { within: card }); }, async (w) => {
    const card = cardOf(w, pid);
    blurActive();
    if (w.t.hidden(panelOf(card))) { const toggle = w.t.find(/^(Judge differently|Edit judgement|Judge this excerpt)/, { within: card }); if (toggle) await w.t.click(toggle); }
    await w.t.type(commentBox(cardOf(w, pid)), x);
    const b = w.t.find("Agree", { within: cardOf(w, pid) });
    b.dispatchEvent(new Event("mousedown", { bubbles: true, cancelable: true }));
    b.click();
    w.model.held = null; w.model.lastComment = x; w.model.agreed = { pid, rel: w.t.released };
    await w.t.settle(0);
  }, { typed: { field: "comment", text: x } }),
  note: (x) => cmd("note", [x], () => !!noteBox(), async (w) => { blurActive(); await w.t.type(noteBox(), x); w.model.held = { key: "note", value: x, rel: w.t.released }; (w.model.notes = w.model.notes || {})[w.project] = x; }, { typed: { field: "note", text: x } }),
  blur: () => cmd("blur", [], () => true, async (w) => { blurActive(); w.model.held = null; await w.t.settle(0); }),
  showThem: () => cmd("showThem", [], (w) => { const b = w.t.find("Show them", { within: w.view.querySelector(".res-new-answers") || w.view }); return !!b && !!w.view.querySelector(".res-new-answers") && !w.view.querySelector(".res-new-answers").hidden; },
    async (w) => { const b = w.t.find("Show them", { within: w.view.querySelector(".res-new-answers") }); b.click(); await w.t.settle(0); w.model.showed = true; }),
  elsewhere: () => cmd("elsewhere", [], (w) => server.of(w.project, w).extra < 3, async (w) => { if (w.model.held) w.shapes.add("job-ends-while-held"); server.of(w.project, w).extra++; await w.t.settle(0); }),
});

let views = 0;
const PIECE = {
  name: "result", index: PIECE_INDEX,
  own: /hypotheses\/h1(\?|\/note)|judgements/, keys: /enlens\.(result|draft)/, poll: /^GET \/api\/projects\/[^/]+\/(hypotheses\/h1\?|queue$)/,
  // FOUND-10 and FOUND-12 (fixed in phase 2): a left page no longer re-reads the result after a save nor sends its note again; their regression entries below keep them.
  // the Undo of a toast outlives its page and undoes that save where it was made: the person pressed it, so its call is theirs
  pressed: (w, c) => c.method === "PUT" && /\/judgements\//.test(c.path) && (w.model.undone || 0) > 0,
  // FOUND-11 (fixed in phase 2): the note saved on leaving no longer logs an uncaught rejection when the app does not answer.
  minFails: 2,   // fail-retry needs a failed answer and a later good one of its kind: the first calls are many, the saves few
  settings: SETTINGS, server,
  beforeCommand(w, c) {
    if (c.kind === "leave" || c.kind === "switchTo") (w.model.leaveCmds = w.model.leaveCmds || new Set()).add(w.ci);   // a command that leaves a page (see R5)
    if (c.kind === "tick" && c.args[0] >= 5000) w.model.longTick = w.t.released;   // the five seconds of the page's look (see R3)
  },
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
    w.resultPage = `views/result.js?run=${++views}`;   // a module of its own: what one keeps between pages must not pass on to the next run
    t.state({ settings: SETTINGS });
    answers(t, w);
  },
  async render(t, w) { await t.render(w.resultPage, "renderResult", ["h1"], {}); },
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
      [1, FC.tuple(pid, comment).map(([p, x]) => C.agree(p, x))],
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
      // FOUND-7 and FOUND-8 (fixed in phase 2): a save (a comment saved on leaving its field, a judgement) still on its way, or answered,
      // while the person types in a comment: the field keeps its text and the focus, whatever the save's answer redraws.
      if (!el) return `the field ${held.key} is gone from the page`;
      if (el.value !== held.value) return `${held.key} holds ${JSON.stringify(el.value)}, the person typed ${JSON.stringify(held.value)}`;
      if (document.activeElement !== el) return `${held.key} is no longer the field in use (focus is on ${JSON.stringify(w.t.focused())})`;
      return null;
    } },
    { code: "R7", words: "after Agree by the mouse the keyboard is not left in that card's comment box", check(w) {
      // R-3 (fixed in phase 2): the judgement took the comment along and the card was drawn again, often away from the screen: the keyboard goes on from the
      // card's way back. Only once the save and its re-read are in and went well (a failed save draws nothing, and the box rightly keeps the focus)
      const a = w.model.agreed; if (!a || !w.mounted) return null;
      const mine = w.t.calls.filter((c) => c.mount === w.mountSeq && (c.method === "PUT" && /\/judgements\//.test(c.path) || c.method === "GET" && /\/hypotheses\/h1\?/.test(c.path)));
      if (mine.some((c) => c.done === null || c.failed)) return null;
      const f = document.activeElement;
      return f && f.dataset && f.dataset.hold === `comment:c1|${a.pid}` ? `the focus is still in the comment box of ${a.pid} after its judgement was saved and drawn` : null;
    } },
    { code: "R6", words: "the notes box saves one at a time", check(w) {
      // FOUND-9 (fixed in phase 2): a save waits for the one before it, so two saves of the box are never on their way at once (the save on
      // leaving, a request of the page being left, is sent at once and is not one of them)
      const left = w.model.leaveCmds || new Set();
      const on = w.t.calls.filter((c) => c.method === "PUT" && c.path === `${H(w.project)}/note` && c.mount === w.mountSeq && c.done === null && !left.has(c.cmd));
      return on.length > 1 ? `${on.length} saves of the note are on their way at once` : null;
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
      // FOUND-14 (fixed in phase 2): a failed look is looked at again in five seconds, and the held answer is drawn then; until that
      // time has passed (no 5-second tick since the failed answer) the bar may stand.
      const looks = w.t.calls.filter((c) => c.method === "GET" && c.mount === w.mountSeq && c.path.startsWith(`${H(w.project)}?`));
      const lastLook = looks[looks.length - 1];
      if (lastLook && lastLook.failed && lastLook.done > (w.model.longTick || 0)) return null;
      return "the bar is shown with no field in use";
    } },
    { code: "R4", words: "nothing says Saving…", check(w) {
      if (!/Saving…/.test(w.t.text(w.view))) return null;
      return `the page says "Saving…" with every answer in`;
    } },
    { code: "R5", words: "the note the person wrote last is the one kept", check(w) {
      if (heldNow(w)) return null;
      for (const [project, last] of Object.entries(w.model.notes || {})) {
        const s = server.of(project, w);
        // the newest save of that project's note failed: the box says "Not saved" and an error was shown, so the app is right to keep the earlier note
        const sent = w.t.calls.filter((c) => c.method === "PUT" && c.path === `${H(project)}/note`);
        if (sent.length && sent[sent.length - 1].failed) continue;
        // FOUND-9 (fixed in phase 2): the saves of one page go one at a time. What stays, accepted: the save on leaving is
        // sent at once (keepalive) and the app may answer it before an older save of the page that is still on its way: a pair where the
        // newer one is the save of a leaving command is left out.
        // (T-3) only that pair excuses a difference: the save of a leaving command carried the last note and an older save landed after it
        const puts = sent.filter((c) => c.done !== null);
        const lastApplied = puts.reduce((m, c) => (!m || c.done > m.done ? c : m), null);
        const excused = !!lastApplied && puts.some((b) => (w.model.leaveCmds || new Set()).has(b.cmd) && b.n > lastApplied.n && b.done < lastApplied.done && b.body && b.body.note === last);
        if (s.note !== last && !excused) return `the app keeps ${JSON.stringify(s.note)} for ${project}, the person's last note there was ${JSON.stringify(last)}`;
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
  // overtaken: 10 since 2026-12-22. It forms in about 26% of the runs (15 to 35% by seed); with a minimum of 30 the
  // fixed seed just passed with 40 runs (30%) and always failed with the 20 runs of Windows (20%).
  shapeMins: { overtaken: 10, "left-pending": 20, switched: 10, "fail-retry": 15, "twice-pending": 20, "typed-while-waiting": 30, "look-crosses-save": 15, "job-ends-while-held": 10 },
};

// a scheduler that lets the newest call through first (an older one the app is slow to answer), for an entry whose order of
// calls a fix changes: a fixed order (schedulerFor) names the calls by the order they were sent
const newestFirst = () => {
  const q = [];
  return {
    schedule(p, label) { return new Promise((go) => q.push({ label, go: () => go(p) })); },
    count: () => q.length,
    async waitOne() { const x = q.pop(); x.go(); await Promise.resolve(); },
    toString: () => "newestFirst()",
  };
};

const REGRESSIONS = [
  // what the runner printed with a fault planted for a moment in views/result.js (`mine()` dropped from fetchResult: the answer of an older
  // request drawn over a newer one), recorded again in phase 2 (the notes save one at a time now, which changed the old schedule): a look
  // sent before a judgement and answered after it; the planted fault shows as a bar with no field in use
{ name: "R1 each card shows the verdict of the newest answer the page asked for", fails: [{ n: 11, how: "500" }, { n: 5, how: "down" }], world: {"waiting":true}, scheduler: FC.schedulerFor()`
      -> [task${1}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
      -> [task${2}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
      -> [task${3}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
      -> [task${5}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
      -> [task${4}] promise::PUT /api/projects/Study/claims/c1/judgements/p2 resolved
      -> [task${8}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
      -> [task${10}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
      -> [task${7}] promise::PUT /api/projects/Study/claims/c1/judgements/p3 resolved
      -> [task${12}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
      -> [task${6}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
      -> [task${11}] promise::GET /api/projects/Study/hypotheses/h1/unread resolved
      -> [task${9}] promise::PUT /api/projects/Study/hypotheses/h1/note resolved
      -> [task${13}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved`,
  steps: [
  C.tick(0),
  C.judge("p1", "Supports"),
  C.leave(),
  C.release(),
  C.release(),
  C.back(),
  C.switchTo("Study"),
  C.blur(),
  C.comment("p1", C3),
  C.elsewhere(),
  C.tick(5200),
  C.release(),
  C.tick(5200),
  C.release(),
  C.showThem(),
  C.comment("p2", C1),
  C.note(N2),
  C.tick(5200),
  C.judge("p3", "Partly supports"),
  C.release()] },
  // the findings of phase 2, fixed: each one replays as the run that found it, and now passes
  { name: "fixed FOUND-7 a failed or unanswered save leaves its focus note, and the next redraw takes the focus from the box being typed in", fails: [{ n: 5, how: "500" }, { n: 0, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.showThem(),
    C.comment("p1", C1),
    C.blur(),
    C.comment("p1", C1),
    C.release(),
    C.release(),
    C.release(),
    C.elsewhere()] },
  { name: "fixed FOUND-8 a comment typed while its earlier save is on its way is replaced by the saved text", fails: [{ n: 5, how: "500" }, { n: 0, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.showThem(),
    C.comment("p1", C2),
    C.blur(),
    C.comment("p1", C1),
    C.release(),
    C.release(),
    C.release(),
    C.elsewhere()] },
  // re-recorded in phase 2: the saves of the box go one at a time now, so the order of two answers cannot be turned round: the replay
  // types, saves twice and lets the answers through. It fails (with the old page) ONLY through R6, the property that checks the "one at a time":
  // do not loosen R6 without seeing this entry go with it
  { name: "fixed FOUND-9 two note saves overtaking one another leave the older note in the app", fails: [], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.note(N1),
    C.tick(700),
    C.note(N2),
    C.tick(700),
    C.blur(),
    C.release(),
    C.release(),
    C.release()] },
  { name: "fixed FOUND-10 a judgement saved just before leaving: the page left re-reads the result", fails: [{ n: 5, how: "500" }, { n: 5, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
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
  { name: "fixed FOUND-11 the note saved on leaving is an unhandled rejection when the app does not answer", fails: [{ n: 5, how: "500" }, { n: 9, how: "down" }], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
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
  { name: "fixed FOUND-12 a note typed just before leaving is saved again by the page left", fails: [{ n: 5, how: "500" }, { n: 5, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.note(N1),
    C.leave(),
    C.elsewhere()] },
  { name: "fixed FOUND-13 a judgement whose re-read was overtaken by a failing one says Saving… for good", fails: [{ n: 6, how: "500" }, { n: 10, how: "500" }, { n: 5, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor()`
-> [task${2}] promise::PUT /api/projects/Study/claims/c1/judgements/p1 resolved
-> [task${1}] promise::PUT /api/projects/Study/claims/c1/judgements/p3 resolved
-> [task${4}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${3}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved
-> [task${5}] promise::GET /api/projects/Study/hypotheses/h1?threshold=0.6 resolved`,
    steps: [
    C.comment("p3", C1),
    C.switchTo("Study"),
    C.release(),
    C.comment("p1", C3),
    C.blur(),
    C.comment("p1", C3),
    C.release(),
    C.release(),
    C.release(),
    C.comment("p1", C3)] },
  // re-recorded in phase 2 (the saves no longer change what a look finds): a note typed, a look that shows new answers (held, a bar), the next look
  // fails, the note is left: the page must look again by itself and draw them (the bar goes), as it did not before
  { name: "fixed FOUND-14 one failed look stops the page looking again", fails: [{ n: 9, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.note(N1),
    C.elsewhere(),
    C.tick(5200),
    C.release(),
    C.tick(5200),
    C.release(),
    C.blur(),
    C.tick(5200),
    C.release(),
    C.tick(5200),
    C.release()] },
  // R-3 of the review of the fixes: a comment typed in the card, then Agree pressed by the mouse: the keyboard goes on from the card, not from an
  // invisible comment box (R7 checks it; with the box given the focus back as FOUND-7's fix first did, this entry fails)
  { name: "fixed R-3 Agree after a comment typed in the card: the keyboard goes on from the card", fails: [], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.agree("p1", C1),
    C.release(),
    C.release(),
    C.release()] },
  // (a long run, seed 1934994288, path "18") the save of the note sent just before the
  // person left, and the save on leaving, answered after the saves of the page they came back to: the older note was kept. Cut
  // by hand from the shrunk run; with the fix the new page's save waits for them, which no fixed order (schedulerFor) can follow
  { name: "R5 a note saved just before leaving and answered after the next page's saves", fails: [], world: {"waiting":false}, scheduler: newestFirst(),
    steps: [
    C.note(N3),
    C.tick(700),
    C.leave(),
    C.back(),
    C.note(N1),
    C.tick(700),
    C.release(),
    C.release(),
    C.release(),
    C.leave(),
    C.back()] },
  // (a long run, seed 1679013237, path 122:3:8:6:6:6:6:6:6:6:6:6, shrunk) Agree pressed from a comment box and more typed in it before the save
  // answers: ownBox took the box for the one the press came from (same key, same words at the press) and gave the focus to Take back under the typing
  { name: "R2 words typed after pressing Agree in the comment box keep the focus when the save answers", fails: [{ n: 5, how: "500" }, { n: 5, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.agree("p2", C3),
    C.comment("p2", C3),
    C.elsewhere(),
    C.tick(5200),
    C.release(),
    C.tick(5200),
    C.release(),
    C.showThem(),
    C.judge("p1", "Supports"),
    C.leave(),
    C.release(),
    C.release(),
    C.back(),
    C.note(N1),
    C.judge("p1", "Supports"),
    C.judge("p1", "Supports"),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // (a long run, seed 1764879232, path 462:5:0:0:0:0:0:7, shrunk) two comments saved on card p1, then Agree pressed on p3, whose save is answered
  // before p1's comment save: the answer of the comment save replaced the page's note for p3 (focusAfter), so the keyboard stayed in p3's comment box
  { name: "R7 a comment save's answer does not replace another card's Agree note", fails: [{ n: 12, how: "down" }, { n: 5, how: "down" }], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 4, 3, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]),
    steps: [
    C.switchTo("Other"),
    C.comment("p1", C2),
    C.blur(),
    C.comment("p1", C1),
    C.release(),
    C.release(),
    C.release(),
    C.agree("p3", C2)] },
  // (the long run after the fix above, seed 735329840, path 297:3:9:7:13:20:18:18:18:20, shrunk) the same on one card: its comment saved twice, then Agree
  // pressed on it, the comment's save answering after the Agree's own
  { name: "R7 a comment save's answer does not replace the Agree note of its own card either", fails: [{ n: 5, how: "500" }, { n: 13, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor([1, 2, 4, 3, 7, 5, 6, 9, 10, 8, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30]),
    steps: [
    C.judge("p1", "Supports"),
    C.judge("p3", "Contradicts"),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.tick(0),
    C.judge("p2", "Supports"),
    C.switchTo("Other"),
    C.release(),
    C.release(),
    C.back(),
    C.judge("p1", "Contradicts"),
    C.tick(1000),
    C.tick(0),
    C.comment("p2", C1),
    C.blur(),
    C.comment("p2", C1),
    C.release(),
    C.release(),
    C.release(),
    C.agree("p2", C1)] },
  // (the long run after the fix above, seed 591518726, path 89:10:18:18:18:7:2:3:4:0:10, shrunk) the same with an older judgement: its save answering
  // after the Agree's own put its note over the Agree's
  { name: "R7 an older judgement's save answered after the Agree's does not replace its note", fails: [{ n: 18, how: "down" }, { n: 14, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor([3, 2, 1, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]),
    steps: [
    C.judge("p1", "Partly supports"),
    C.note(N1),
    C.tick(0),
    C.agree("p1", C1)] },
  // (review B2, seed 463200195, path 427:4:11:11:1:6:12:10:10:10:10:10:10:10:10:10, shrunk) Agree pressed twice from the comment box, the second press not sent
  // (the same save is on its way): the words typed for it counted as typing after the first press, so the box kept the focus after its judgement was drawn
  { name: "R7 an Agree pressed again from the comment box while the first is on its way: the answer leaves the box", fails: [{ n: 0, how: "500" }, { n: 5, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
  steps: [
  C.switchTo("Other"),
  C.agree("p1", C1),
  C.agree("p1", C1),
  C.judge("p3", "Contradicts"),
  C.switchTo("Other"),
  C.release(),
  C.release(),
  C.back(),
  C.note(N1),
  C.tick(700),
  C.note(N1),
  C.tick(700),
  C.blur(),
  C.release(),
  C.release(),
  C.release(),
  C.note(N1),
  C.tick(700),
  C.note(N1),
  C.tick(700),
  C.blur(),
  C.release(),
  C.release(),
  C.release(),
  C.switchTo("Other")] },
  { name: "ZZ409 full", fails: [{ n: 5, how: "500" }, { n: 5, how: "500" }], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20]),
    steps: [C.agree("p3", C1), C.agree("p3", C3), C.judge("p1", "Supports"), C.judge("p1", "Supports"), C.release(), C.release(), C.release(), C.release(),
    C.judge("p1", "Supports"), C.judge("p1", "Supports"), C.release(), C.release(), C.release(), C.release()] },
  { name: "ZZ409 min", fails: [], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
    steps: [C.agree("p3", C1), C.agree("p3", C3), C.release(), C.release(), C.release(), C.release()] },
  { name: "ZZ409 same words", fails: [], world: {"waiting":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]),
    steps: [C.agree("p3", C1), C.agree("p3", C1), C.release(), C.release(), C.release(), C.release()] },
  { name: "R3 a save answered after 'New answers came in' is drawn in place: the bar goes with no field in use", fails: [], world: {"waiting":true}, scheduler: newestFirst(),
    steps: [C.comment("p3", C1), C.quiet(), C.blur(), C.release(), C.release(), C.comment("p3", C2), C.blur(), C.release(), C.comment("p2", C3), C.tick(5200), C.release(), C.blur()] },
  { name: "R7 a comment left while its save was on its way, sent after an Agree pressed on another card, does not take the Agree's note", fails: [{ n: 5, how: "500" }, { n: 5, how: "down" }], world: {"waiting":false}, scheduler: FC.schedulerFor([2, 3, 4, 1, 5, 6, 8, 10, 7, 9, 12, 11]),
    steps: [C.blur(), C.comment("p1", C1), C.note(N3), C.tick(700), C.note(N1), C.tick(700), C.blur(), C.release(), C.release(), C.release(), C.comment("p2", C2), C.blur(), C.comment("p2", C1), C.release(), C.release(), C.release(), C.judge("p1", "Supports"), C.agree("p1", C1)] },
  { name: "R7 the same while a check waits, the left comment on p1 and the Agree on p3", fails: [{ n: 8, how: "500" }, { n: 20, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor([2, 3, 1, 4, 6, 5, 7, 8, 9, 10, 11, 12, 13]),
    steps: [C.tick(5200), C.note(N3), C.tick(700), C.note(N2), C.tick(700), C.blur(), C.release(), C.release(), C.release(), C.comment("p1", C1), C.blur(), C.comment("p1", C3), C.release(), C.release(), C.release(), C.agree("p3", C3)] },
  { name: "R3 a look held for an unsaved note only: once the note is saved and nothing is new, the bar goes", fails: [{ n: 10, how: "500" }, { n: 5, how: "down" }], world: {"waiting":true}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 10, 8, 12, 14, 15, 11, 16, 13, 9, 18, 19, 21, 7, 20, 22, 23, 17, 24]),
    steps: [C.judge("p2", "Contradicts"), C.switchTo("Other"), C.release(), C.release(), C.back(), C.back(), C.comment("p2", C3), C.blur(), C.comment("p2", C3), C.release(), C.release(), C.release(), C.quiet(), C.agree("p2", C1), C.showThem(), C.showThem(), C.tick(5200), C.judge("p1", "Contradicts"), C.release(), C.release(), C.release(), C.release(), C.comment("p2", C2), C.tick(2600), C.tick(5200), C.judge("p1", "Partly supports"), C.release(), C.release(), C.release(), C.release(), C.tick(5200), C.note(N1), C.tick(700), C.note(N3), C.tick(700), C.blur(), C.release(), C.release(), C.release(), C.tick(5200)] },
  { name: "R3 a look that finds nothing new while a field is in use takes the bar away", fails: [{ n: 5, how: "down" }, { n: 0, how: "500" }], world: {"waiting":true}, scheduler: FC.schedulerFor([2, 1, 3, 5, 4, 6, 7, 8, 9, 10, 11, 12, 13, 14]),
    steps: [ C.tick(600), C.judge("p1", "Supports"), C.tick(600), C.release(), C.release(), C.release(), C.note(N1), C.quiet(), C.tick(5200), C.judge("p2", "Contradicts"), C.tick(5200), C.release(), C.release(), C.release(), C.release(), C.note(N1), C.tick(700), C.note(N2), C.tick(700), C.blur(), C.release(), C.release(), C.release(), C.note(N1), C.quiet(), C.tick(5200), C.judge("p2", "Contradicts"), C.release(), C.release(), C.release(), C.release(), C.tick(0), C.tick(600), C.judge("p3", "Contradicts"), C.tick(600), C.release(), C.release(), C.release(), C.tick(5200), C.judge("p2", "Contradicts")] },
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


# the findings of phase 2, fixed in views/result.js: each replay of the run that found it passes now
FOUND = {
    7: "fixed FOUND-7 a failed or unanswered save leaves its focus note, and the next redraw takes the focus from the box being typed in",
    8: "fixed FOUND-8 a comment typed while its earlier save is on its way is replaced by the saved text",
    9: "fixed FOUND-9 two note saves overtaking one another leave the older note in the app",
    10: "fixed FOUND-10 a judgement saved just before leaving: the page left re-reads the result",
    11: "fixed FOUND-11 the note saved on leaving is an unhandled rejection when the app does not answer",
    12: "fixed FOUND-12 a note typed just before leaving is saved again by the page left",
    13: "fixed FOUND-13 a judgement whose re-read was overtaken by a failing one says Saving… for good",
    14: "fixed FOUND-14 one failed look stops the page looking again",
    "r3": "fixed R-3 Agree after a comment typed in the card: the keyboard goes on from the card",
}


def _found(n):
    @needs_node
    @needs_fast_check
    def test(model):
        assert_ok(model["reg:" + FOUND[n]])

    test.__name__ = f"test_found_{n}"
    return test


@needs_node
@needs_fast_check
def test_regression_a_note_saved_before_leaving_is_not_kept_over_a_newer_one(model):
    """The saves of a hypothesis's notes go one at a time also across its pages (views/result.js, afterNoteSaves)."""
    assert_ok(model["reg:R5 a note saved just before leaving and answered after the next page's saves"])


@needs_node
@needs_fast_check
def test_regression_words_typed_after_pressing_agree_in_the_comment_box_keep_the_focus(model):
    """OwnBox needs the box unchanged since the press (views/result.js, valueAtPress)."""
    assert_ok(model["reg:R2 words typed after pressing Agree in the comment box keep the focus when the save answers"])


@needs_node
@needs_fast_check
def test_regression_a_comment_saves_answer_does_not_replace_another_cards_agree_note(model):
    """A comment save's answer leaves the page's note of another card's Agree alone (views/result.js, putOnce)."""
    assert_ok(model["reg:R7 a comment save's answer does not replace another card's Agree note"])


@needs_node
@needs_fast_check
def test_regression_a_comment_saves_answer_does_not_replace_the_agree_note_of_its_own_card(model):
    """The same, on one card (views/result.js, putOnce)."""
    assert_ok(model["reg:R7 a comment save's answer does not replace the Agree note of its own card either"])


@needs_node
@needs_fast_check
def test_regression_an_older_judgements_save_answered_after_the_agrees_does_not_replace_its_note(model):
    """The notes of the presses go by the order of the presses (views/result.js, pressSeq)."""
    assert_ok(model["reg:R7 an older judgement's save answered after the Agree's does not replace its note"])


@needs_node
@needs_fast_check
def test_regression_an_agree_pressed_again_while_the_first_is_on_its_way_leaves_the_box(model):
    """Typing is counted per field, and a press not sent again is still the newest press (views/result.js, typedIn, newestAgree)."""
    assert_ok(model["reg:R7 an Agree pressed again from the comment box while the first is on its way: the answer leaves the box"])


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


@needs_node
@needs_fast_check
@pytest.mark.parametrize("nm", ["ZZ409 full", "ZZ409 min", "ZZ409 same words"])
def test_zz409(model, nm):
    assert_ok(model["reg:" + nm])


@needs_node
@needs_fast_check
def test_regression_a_save_drawn_in_place_after_new_answers_came_in_takes_the_bar_away(model):
    """An answer drawn in place leaves the bar with no field in use, and Show them would draw the older held answer (views/result.js, patchInPlace) (long run, seed 1967790779)."""
    assert_ok(model["reg:R3 a save answered after 'New answers came in' is drawn in place: the bar goes with no field in use"])


@needs_node
@needs_fast_check
def test_regression_a_look_that_finds_nothing_new_while_a_field_is_in_use_takes_the_bar_away(model):
    """"New answers came in" was held, and the next look found what the page already showed: with a field in use the bar stayed, so it stood
    there with nothing new behind it once the field was left (views/result.js, load) (nightly run, seed 313340013)."""
    assert_ok(model["reg:R3 a look that finds nothing new while a field is in use takes the bar away"])


@needs_node
@needs_fast_check
def test_regression_a_left_comment_sent_after_an_agree_does_not_take_its_note(model):
    """A comment box left while its save was on its way is sent after a later Agree; its answer leaves the Agree's note alone (views/result.js, putOnce late) (long run r7, r8, r25, r27)."""
    assert_ok(model["reg:R7 a comment left while its save was on its way, sent after an Agree pressed on another card, does not take the Agree's note"])
    assert_ok(model["reg:R7 the same while a check waits, the left comment on p1 and the Agree on p3"])


@needs_node
@needs_fast_check
def test_regression_a_look_held_for_an_unsaved_note_only_lets_the_bar_go(model):
    """The look that finds nothing new with no field in use takes the bar away (views/result.js, load) (long run r17, seed 2035079877)."""
    assert_ok(model["reg:R3 a look held for an unsaved note only: once the note is saved and nothing is new, the bar goes"])
