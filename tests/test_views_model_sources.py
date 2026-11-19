"""Model-based test of views/sources.js, the documents list (bug hunt, phase 2, piece 4).

Who may read a document with AI is changed in the list: the answer carries the documents again (`patchDocs`), a failure
reads the whole list again (`reloadDocs`), and nothing in the page asks which of two answers is the newer. fast-check
changes settings, groups and filters the list, leaves and comes back, and a scheduler decides in which order the fake
app's answers arrive. The properties are what a person sees: the heading counts the documents, each row says what the app
keeps, each document is in one group and that group is its setting. See tests/_views_model.py for the runner, the
profiles and how a failure becomes a test.
"""
from __future__ import annotations

import os

import pytest

from _views import needs_fast_check, needs_node
from _views_model import assert_long_ok, assert_ok, run_model, run_model_long

PIECE_INDEX = 3

PIECE = r"""
nameConst({ F_DOC: "Doc", F_D3: "Doc d3", F_NONE: "zzz", F_EMPTY: "" });

const DEFAULT = "cloud";
const LEVELS = { cloud: "Claude may read it", local: "Only a local AI", none: "No AI" };
const GROUPS = { cloud: "cloud", local: "local", none: "none" };
const server = {
  docs: [],
  reset() {
    this.docs = [["d1", "none"], ["d2", "local"], ["d3", "cloud"], ["d4", "local"]].map(([id, ai]) => ({ doc_id: id, title: "Doc " + id, file: id + ".pdf", kind: "pdf", pages: 3, ai_access: ai, added_at: "2026-11-0" + id.slice(1) + "T10:00:00+00:00", sent: 0 }));
  },
  settle() {},
};
const SETTINGS = { threshold: 0.6, backend: "claude_code" };
const PA = () => ({ default: DEFAULT, chosen: true });
const docsAnswer = () => ({ documents: server.docs.map((d) => ({ ...d })), ai_access: PA() });

function answers(t, w) {
  t.answer(/.*/, (body, path, method, call) => {
    const bare = path.split("?")[0];
    let m;
    if (method === "GET" && bare === "/api/state") return t.LIB.App.state;
    if (method === "GET" && bare === "/api/jobs") return { jobs: [] };
    if (!(m = bare.match(/^\/api\/projects\/([^/]+)(\/.*)?$/))) return undefined;
    const rest = m[2] || "";
    if (method === "GET" && rest === "") return { search: null, passages: 30, ai_access: PA() };
    if (method === "GET" && rest === "/documents") return call.snap || docsAnswer();   // as the app held it when the read arrived
    if (method === "GET" && rest === "/document-roles") return { roles: {}, nonscientific: [] };
    if (method === "GET" && rest === "/nonscientific-suggestions") return { suggested: {} };
    if (method === "GET" && rest === "/map/documents") return t.fail(404, "no answers yet");
    if (method === "PUT" && rest === "/documents/ai-access") {
      const changed = [];
      for (const id of body.doc_ids) { const d = server.docs.find((x) => x.doc_id === id); if (d) { d.ai_access = body.ai_access || DEFAULT; changed.push({ ...d }); } }
      return { documents: changed, ai_access: PA() };
    }
    return undefined;
  });
}

// ---- reading the page as a person does
const rowsOf = (w) => w.view.querySelectorAll(".doc-list > li");
const idOf = (row) => { const el = row.querySelector(".doc-tick"); const m = el && String(el.getAttribute("aria-label") || "").match(/^Select Doc (d\d)$/); return m ? m[1] : null; };
// what a row says its setting is: its open panel's choice, else the group it is in (the list grouped by the AI setting)
const accessOf = (row, w) => {
  const on = row.querySelector('.doc-access [aria-checked="true"]');
  if (on) return Object.entries(LEVELS).find(([, words]) => words === on.textContent.trim())?.[0] || null;
  return grouping(w) === "AI setting" ? Object.entries(GROUPS).find(([, g]) => g === groupOf(w, row))?.[0] || null : undefined;
};
const groupOf = (w, row) => { for (let n = row; n && n !== w.view; n = n.parentNode) if (n.dataset && n.dataset.group) return n.dataset.group; return null; };
const heading = (w) => { const h = w.view.querySelector('[aria-label="Documents in this project"] h2'); return h ? h.textContent : ""; };
const rowFor = (w, doc) => rowsOf(w).find((r) => idOf(r) === doc);
const accessGroup = (w, row) => row.querySelector(".doc-access");
function grouping(w) { const on = w.view.querySelector(".docs-group-by [aria-checked='true']"); return on ? on.textContent.trim() : null; }

// FOUND-18: reloadDocs() has no newest-answer guard: a read that failed and is answered after a later read that was good replaces the
// good list by "could not be read" (failedLoad). Left out where it shows (D1 and D2); the entry of REGRESSIONS puts it back.
const failedOver = (w, reads) => !w.strict.has(18) && reads.some((f) => f.failed && f.done !== null && reads.some((g) => !g.failed && g.n > f.n && g.done !== null && g.done < f.done));

// FOUND-19: reloadDocs() waits for the documents, the marks and the map together, and draws the documents as it read them when the last of
// the four answers: a change saved and shown in between (patchDocs) is drawn over by the older list. Left out where it shows (D2, D3).
const RELOAD = /\/(documents|map\/documents|nonscientific-suggestions|document-roles)(\?|$)/;
const reloadOverPatch = (w) => {
  if (w.strict.has(19)) return false;
  const calls = w.t.calls;
  return calls.some((g) => g.method === "GET" && /\/documents$/.test(g.path.split("?")[0]) && g.done !== null && (() => {
    const end = Math.max(...calls.filter((x) => x.cmd === g.cmd && x.method === "GET" && RELOAD.test(x.path) && x.done !== null).map((x) => x.done));
    return calls.some((p) => p.method === "PUT" && /ai-access$/.test(p.path) && p.done !== null && p.done > g.done && p.done < end);
  })());
};

// ---- the commands
Object.assign(C, {
  access: (doc, level) => cmd("access", [doc, level], (w) => {
    const row = rowFor(w, doc); if (!row) return false;
    return accessOf(row, w) !== level;   // a person changes it to something else; unknown (a closed row in another grouping) is allowed
  }, async (w) => {
    w.model.picked = (w.model.picked || 0) + 1;
    let row = rowFor(w, doc);
    if (!accessGroup(w, row) || w.t.hidden(accessGroup(w, row))) { const open = w.t.find(`Details of Doc ${doc}`, { within: row }); if (open) await w.t.click(open); }
    row = rowFor(w, doc);
    const grp = accessGroup(w, row);
    const radio = grp && grp.querySelectorAll("[role=radio]").find((r) => r.textContent.trim() === LEVELS[level]);
    if (!radio || radio.getAttribute("aria-checked") === "true") return;
    await w.t.click(radio);
    // loosening is asked about first: the person says yes
    const d = w.t.dialog();
    if (d) { const yes = w.t.find(/^Let (Claude|a local AI) read/, { within: d }); if (yes) await w.t.click(yes); }
  }),
  group: (label) => cmd("group", [label], (w) => {
    const g = w.view.querySelector(".docs-group-by [role=radio]") ? w.view.querySelectorAll(".docs-group-by [role=radio]").find((r) => r.textContent.trim() === label) : null;
    return !!g && g.getAttribute("aria-checked") !== "true";
  }, async (w) => { await w.t.click(w.view.querySelectorAll(".docs-group-by [role=radio]").find((r) => r.textContent.trim() === label)); }),
  filter: (x) => cmd("filter", [x], (w) => !!w.view.querySelector('input[aria-label="Filter the documents by title or file name"]'), async (w) => {
    w.model.filter = x;
    await w.t.type(w.view.querySelector('input[aria-label="Filter the documents by title or file name"]'), x);
  }),
});

const PIECE = {
  name: "sources", index: PIECE_INDEX,
  own: /ai-access$|\/documents(\?|$)|\/map\/documents/, keys: /^enlens\.sources/, poll: /^GET \/api\/jobs/,
  // the answers to the person's own picks and a failed pick's reload; a failing answer falls on those, not on the first reads
  failable: /ai-access$|\/documents(\?|$)/,
  // a pick made before the person left still reads the list again if it fails (setAccess goes on after the answer)
  pressed: (w, c) => (w.model.picked || 0) > 0 && (c.method === "PUT" || /\/documents(\?|$)|\/map\/documents|\/document-roles|nonscientific-suggestions/.test(c.path)),
  // the app answers a read of the documents with what it holds when the read arrives; the answer may be let through later
  onSend(w, c) { if (c.method === "GET" && /\/documents(\?|$)/.test(c.path) && !/map\//.test(c.path)) c.snap = docsAnswer(); },
  settings: SETTINGS, server,
  async setup(t, w) { server.reset(); t.state({ settings: { ...SETTINGS } }); answers(t, w); },
  async render(t, w) { await t.render("views/sources.js", "renderSources", [], {}); },
  arbs() {
    const doc = FC.constantFrom("d1", "d2", "d3", "d4");
    const level = FC.constantFrom("cloud", "local", "none");
    return [
      [4, FC.constant(C.release())],
      [9, FC.constantFrom(...TICKS).map((ms) => C.tick(ms))],
      [7, FC.tuple(doc, level).map(([d, l]) => C.access(d, l))],
      [2, FC.constantFrom("AI setting", "Role", "Needs a look", "None").map((x) => C.group(x))],
      [2, FC.constantFrom("F_DOC", "F_D3", "F_NONE", "F_EMPTY").map((n) => C.filter(globalThis[n]))],
      [2, FC.constant(C.leave())],
      [3, FC.constant(C.back())],
      [1, FC.constant(C.quiet())],
    ];
  },
  motifs() {
    const doc = FC.constantFrom("d1", "d2", "d3", "d4");
    const level = FC.constantFrom("cloud", "local", "none");
    return [
      // two changes on their way, answered either way round
      [6, FC.tuple(doc, level, doc, level).map(([d, l, e, m]) => [C.access(d, l), C.access(e, m), C.access(d, m), C.release(), C.release(), C.release()])],
      // the same change twice while its call is on its way
      [3, FC.tuple(doc, level).map(([d, l]) => [C.access(d, l), C.access(d, l), C.release(), C.release()])],
      // the person leaves with changes on their way, and comes back
      [4, FC.tuple(doc, level).map(([d, l]) => [C.access(d, l), C.leave(), C.release(), C.release(), C.back()])],
      [3, FC.tuple(doc, level, doc, level).map(([d, l, e, m]) => [C.access(d, l), C.access(e, m), C.leave(), C.release(), C.back(), C.release()])],
    ];
  },
  always: [
    { code: "D3", words: "each document is in one group", check(w) {
      if (!w.mounted) return null;
      const seen = new Map();
      for (const row of rowsOf(w)) {
        const id = idOf(row); if (!id) continue;
        seen.set(id, (seen.get(id) || 0) + 1);
      }
      for (const [id, n] of seen) if (n > 1) return `${id} is drawn ${n} times`;
      return null;
    } },
  ],
  quiet: [
    { code: "D3", words: "under the AI setting each document's group is its setting", check(w) {
      if (grouping(w) !== "AI setting" || reloadOverPatch(w)) return null;
      for (const row of rowsOf(w)) {
        const on = row.querySelector('.doc-access [aria-checked="true"]'); if (!on) continue;   // a closed row says it by its group alone
        const shown = Object.entries(LEVELS).find(([, words]) => words === on.textContent.trim())?.[0], group = groupOf(w, row);
        if (shown && group !== GROUPS[shown]) return `${idOf(row)} is in the group ${group} and its row says ${shown}`;
      }
      return null;
    } },
    { code: "D1", words: "the heading counts the documents, and so do the rows", check(w) {
      const n = server.docs.length;
      const lastGet = w.t.calls.filter((c) => c.method === "GET" && c.mount === w.mountSeq && /\/documents$/.test(c.path.split("?")[0])).pop();
      if (lastGet && lastGet.failed) return null;   // the list could not be read: the page says so
      if (failedOver(w, w.t.calls.filter((c) => c.method === "GET" && c.mount === w.mountSeq && /\/documents$/.test(c.path.split("?")[0])))) return null;
      if (!new RegExp(`^${n} documents? in this project`).test(heading(w))) return `the heading says ${JSON.stringify(heading(w))} for ${n} documents`;
      if (!w.model.filter) { const rows = rowsOf(w).length; if (rows !== n) return `${rows} rows are drawn for ${n} documents`; }
      return null;
    } },
    { code: "D2", words: "each row says what the app keeps", check(w) {
      const reads = w.t.calls.filter((c) => c.method === "GET" && c.mount === w.mountSeq && /\/documents$/.test(c.path.split("?")[0]));
      const puts = w.t.calls.filter((c) => c.method === "PUT" && /ai-access$/.test(c.path));
      if (failedOver(w, reads) || reloadOverPatch(w)) return null;
      if (puts.some((p) => p.failed) && reads.some((r) => r.failed)) return null;   // the list could not be re-read after a failed change
      // a page drawn after the person came back from a read the app answered before it applied a save that was still on its way (the old
      // page's): the page cannot know, and nothing re-reads. Left out when a save was answered after this page was drawn.
      if (w.mountSeq > 1 && puts.some((p) => p.done !== null && p.done > w.mountReleased)) return null;
      for (const row of rowsOf(w)) {
        const id = idOf(row), shown = accessOf(row, w), kept = server.docs.find((d) => d.doc_id === id);
        if (kept && shown !== undefined && shown !== kept.ai_access) return `${id} says ${shown}, the app keeps ${kept.ai_access}`;
      }
      return null;
    } },
  ],
  shapeMins: { overtaken: 30, "left-pending": 20, "fail-retry": 15, "twice-pending": 20 },
};

const REGRESSIONS = [
  // pasted from what the runner printed with a fault planted for a moment in views/sources.js (patchDocs: a document whose setting changed
  // is no longer moved to the group of its new setting): the row says one setting and its group another
  { name: "D3 under the AI setting each document's group is its setting", fails: [{ n: 0, how: "down" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${4}] promise::GET /api/projects/Study/nonscientific-suggestions resolved
-> [task${2}] promise::GET /api/projects/Study/map/documents?threshold=0.6 resolved
-> [task${3}] promise::GET /api/projects/Study/documents resolved
-> [task${5}] promise::GET /api/projects/Study/document-roles resolved
-> [task${8}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${10}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${9}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${6}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${7}] promise::PUT /api/projects/Study/documents/ai-access resolved`,
    steps: [
    C.access("d2", "none"),
    C.access("d2", "none"),
    C.release(),
    C.release(),
    C.back(),
    C.access("d3", "cloud"),
    C.access("d2", "cloud"),
    C.access("d3", "cloud"),
    C.release(),
    C.release(),
    C.release(),
    C.access("d2", "none"),
    C.access("d1", "local"),
    C.access("d4", "none"),
    C.access("d1", "none"),
    C.release(),
    C.release(),
    C.release()] },
  // the findings: each one's exclusion is off (`strict`), so each fails as it did when it was found (see the xfail tests)
  { name: "FOUND-18 an older failed read of the documents replaces the newer good list by an error", strict: [18], fails: [{ n: 5, how: "500" }, { n: 3, how: "down" }, { n: 1, how: "down" }], scheduler: FC.schedulerFor()`
-> [task${2}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${5}] promise::GET /api/projects/Study/nonscientific-suggestions resolved
-> [task${3}] promise::GET /api/projects/Study/map/documents?threshold=0.6 resolved
-> [task${1}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${6}] promise::GET /api/projects/Study/document-roles resolved
-> [task${7}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${8}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${12}] promise::GET /api/projects/Study/document-roles resolved
-> [task${9}] promise::GET /api/projects/Study/map/documents?threshold=0.6 resolved
-> [task${11}] promise::GET /api/projects/Study/nonscientific-suggestions resolved
-> [task${10}] promise::GET /api/projects/Study/documents resolved
-> [task${4}] promise::GET /api/projects/Study/documents resolved`,
    steps: [
    C.access("d1", "local"),
    C.access("d2", "none"),
    C.access("d2", "none"),
    C.access("d2", "none"),
    C.release(),
    C.release(),
    C.release(),
    C.access("d4", "cloud"),
    C.access("d4", "cloud"),
    C.access("d4", "cloud"),
    C.release(),
    C.release(),
    C.release(),
    C.tick(500),
    C.access("d2", "cloud"),
    C.access("d2", "cloud"),
    C.release(),
    C.release(),
    C.filter(F_DOC)] },
  { name: "FOUND-19 a reload still waiting for its last answer draws the documents over a change saved meanwhile", strict: [19], fails: [{ n: 3, how: "down" }], scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${3}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${4}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${8}] promise::GET /api/projects/Study/document-roles resolved
-> [task${5}] promise::GET /api/projects/Study/map/documents?threshold=0.6 resolved
-> [task${7}] promise::GET /api/projects/Study/nonscientific-suggestions resolved
-> [task${10}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${2}] promise::PUT /api/projects/Study/documents/ai-access resolved
-> [task${6}] promise::GET /api/projects/Study/documents resolved
-> [task${9}] promise::PUT /api/projects/Study/documents/ai-access resolved`,
    steps: [
    C.access("d1", "cloud"),
    C.access("d1", "cloud"),
    C.release(),
    C.release(),
    C.access("d4", "cloud"),
    C.access("d3", "none"),
    C.access("d4", "none"),
    C.release(),
    C.release(),
    C.release(),
    C.release(),
    C.access("d4", "cloud"),
    C.filter(F_DOC),
    C.tick(2600),
    C.access("d1", "cloud"),
    C.access("d4", "local"),
    C.access("d1", "local"),
    C.release(),
    C.release(),
    C.release()] },
];
"""


PIECE_JS = PIECE


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    return run_model(PIECE_JS, tmp_path_factory.mktemp("views-model-sources"), index=PIECE_INDEX)


@needs_node
@needs_fast_check
def test_the_documents_list_holds_its_properties_under_any_order_of_answers(model):
    assert_ok(model["model"])


@needs_node
@needs_fast_check
def test_regression_a_document_moves_to_the_group_of_its_new_setting(model):
    """What the runner printed with the move of patchDocs removed for a moment (a planted fault), pasted as it came: it fails with the
    fault and holds on the real page."""
    assert_ok(model["reg:D3 under the AI setting each document's group is its setting"])


FOUND = {
    18: ("FOUND-18 an older failed read of the documents replaces the newer good list by an error",
         "reloadDocs() has no newest-answer guard: a read that failed, answered after a later good one, replaces the good list by failedLoad's error"),
    19: ("FOUND-19 a reload still waiting for its last answer draws the documents over a change saved meanwhile",
         "reloadDocs() draws the documents as it read them once the marks and the map have answered too: a patchDocs in between is drawn over by the older list"),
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
def test_the_documents_list_long_random_run(tmp_path):
    """3000 runs of up to 40 commands, in 6 Node processes with a random seed each (printed in its statistics line, and with the
    path of a failure: ENLENS_VIEWS_SEED and ENLENS_VIEWS_PATH rerun it here, shrunk)."""
    assert_long_ok(run_model_long(PIECE_JS, tmp_path, index=PIECE_INDEX))
