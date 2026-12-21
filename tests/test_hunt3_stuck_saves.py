"""A save that is never answered (the app hangs on it) does not hold the saves behind it for good: it is given up after
lib.js SAVE_LIMIT, the page says "Not saved", what was typed stays and can be saved again, and an answer that comes after
all does not put the older value over a later one. Every queue of saves that wait one behind the other: a hypothesis's
notes, its judgements, Settings, a document's Leave out, a codebook drafted from theory. The views run in Node under the
fake DOM of tests/_views.py."""
from __future__ import annotations

import pytest

from _views import needs_node, run_views

PROBE = r"""
const LIMIT = 90000;
// the saves (PUT) matching `rx` go through hold(n): true holds the n-th until held[i]() lets the app keep it and answer
const holding = (t, rx, keep, hold) => {
  const held = [], sent = [];
  t.answer(rx, (body, path) => {
    sent.push(body);
    if (!hold(sent.length)) return keep(body, path);
    return new Promise((res) => held.push(() => res(keep(body, path))));
  });
  return { held, sent };
};
const toasts = (t) => document.getElementById("toasts").querySelectorAll(".toast").map((x) => t.text(x));
const leave = (t) => { t.cleanup(); t.cleanup = null; t.view.remove(); };

// ---- the result page ---------------------------------------------------------------------------------------------------
const app = { note: "", judge: {} };
const result = () => ({ hyp_id: "h1", text: "Repair cafés build community", status: "supported", threshold: 0.6, options: {}, decomposed: false, model: "claude-sonnet", note: app.note,
  parts: [{ claim_id: "c1", part: 1, claim: "Repair cafés build community", status: "supported", rounds_info: [], model: "claude-sonnet",
    passages: ["p1", "p2"].map((id) => { const j = app.judge[id];
      return { passage_id: id, doc_id: "d1", title: "Repair report", text: "Excerpt " + id + " of the report.", quote: "Excerpt " + id, quote_start: 0, quote_end: 9 + id.length, verdict: (j && j.verdict) || "supports", ai_verdict: "supports",
        confidence: 0.9, counted: true, read_by: "claude-sonnet", in_corpus: true, page: 3, round: 1, found_by: "keywords", my_verdict: j ? j.verdict : null, user_verdict: j ? j.verdict : null,
        my_note: j ? j.note : "", user_note: j ? j.note : "", changed: !!(j && j.verdict && j.verdict !== "supports"), reviewed: !!(j && j.verdict) }; }) }] });
const openResult = async (t) => { await t.render("views/result.js", "renderResult", ["h1"], {}); await t.settle(50); };
const resultPage = async (t, what, hold) => {
  app.note = ""; app.judge = {};
  t.state({ settings: { backend: "claude_code", threshold: 0.6 } });
  t.answer(/^GET /, (body, path) => {
    const bare = path.split("?")[0];
    if (bare === "/api/state") return t.LIB.App.state;
    if (bare === "/api/jobs") return { jobs: [] };
    if (/\/hypotheses\/h1$/.test(bare)) return result();
    if (/\/retractions$/.test(bare)) return { by_doc: {} };
    if (/\/unread$/.test(bare)) return { documents: [] };
    if (/\/file$/.test(bare) || /sync-poller$/.test(bare)) return t.fail(404, "none");
    if (/\/queue$/.test(bare)) return { route: "claude_code", can_start: true, waiting: 0, being_answered: 0, runner: {} };
    return {};
  });
  const s = what === "note" ? holding(t, /^PUT .*\/hypotheses\/h1\/note$/, (b) => { app.note = b.note; return {}; }, hold)
    : holding(t, /^PUT .*\/judgements\/p\d$/, (b, path) => { app.judge[path.slice(-2)] = { verdict: b.verdict || null, note: b.note || "" }; return { moved: null }; }, hold);
  await openResult(t);
  return s;
};
const says = (t) => t.text(t.view.querySelector(".note-saved"));
const noteBox = (t) => t.view.querySelector("#note");
const typeNote = async (t, text) => { const b = noteBox(t); b.value = text; b.dispatchEvent(new Event("input", { bubbles: true })); await t.settle(700); };

await scenario("a note", async (t) => {
  const { held, sent } = await resultPage(t, "note", (n) => n === 1);
  await typeNote(t, "First");
  await t.settle(LIMIT - 5000);
  const slow = { says: says(t), toasts: toasts(t) };          // a slow save is still waited for
  await t.settle(5000);
  const given = { says: says(t), box: noteBox(t).value, toasts: toasts(t) };
  await t.click("Save again");
  await t.settle(50);
  const again = { says: says(t), kept: app.note, sent: sent.map((b) => b.note) };
  return { slow, given, again };
});
await scenario("a note typed behind a stuck one", async (t) => {
  const { held, sent } = await resultPage(t, "note", (n) => n === 1);
  await typeNote(t, "First");
  await typeNote(t, "First and second");
  const waiting = sent.length;
  await t.settle(LIMIT);
  const after = { says: says(t), kept: app.note };
  held[0]();                                                  // the stuck one is kept after all, over the later one
  await t.settle(50);
  return { waiting, after, now: app.note, says: says(t), box: noteBox(t).value };
});
await scenario("a stuck note kept after all, and nothing later", async (t) => {
  const { held, sent } = await resultPage(t, "note", (n) => n === 1);
  await typeNote(t, "First");
  await t.settle(LIMIT);
  held[0](); await t.settle(50);
  return { says: says(t), kept: app.note, sent: sent.length };
});
await scenario("a note whose save on leaving is stuck", async (t) => {
  const { sent } = await resultPage(t, "note", (n) => n === 1);
  const b = noteBox(t); b.value = "Typed and left"; b.dispatchEvent(new Event("input", { bubbles: true }));
  leave(t);
  await openResult(t);
  const back = noteBox(t).value;
  await t.settle(LIMIT);
  const given = { box: noteBox(t).value, says: says(t) };
  leave(t);                                                   // and it is saved on the next way out
  await t.settle(50);
  return { back, given, kept: app.note, sent: sent.length };
});
await scenario("a note whose save on leaving is stuck, opened again later", async (t) => {
  await resultPage(t, "note", (n) => n === 1);
  const b = noteBox(t); b.value = "Typed and left"; b.dispatchEvent(new Event("input", { bubbles: true }));
  leave(t);
  await t.settle(LIMIT);
  await openResult(t);
  return { box: noteBox(t).value, says: says(t) };
});

const cardOf = (t, id) => t.view.querySelector(`[data-passage="${id}"]`);
const openJudge = async (t, id) => { const b = t.find(/^(Judge differently|Edit judgement)/, { within: cardOf(t, id) }); if (b) await t.click(b); };
const radio = (t, id, name) => t.find(name, { within: cardOf(t, id).querySelector(".judge-panel"), sel: "button, [role=radio], [role=button]" });
await scenario("a judgement", async (t) => {
  const { held, sent } = await resultPage(t, "judge", (n) => n === 1);
  await openJudge(t, "p1");
  await t.click(radio(t, "p1", "Partly supports"));
  await t.settle(LIMIT);
  const given = { says: t.text(cardOf(t, "p1")).includes("Not saved"), saving: t.text(cardOf(t, "p1")).includes("Saving…") };
  await t.click(radio(t, "p1", "Contradicts"));
  await t.settle(50);
  const later = app.judge.p1.verdict;
  held[0](); await t.settle(50);
  return { given, later, now: app.judge.p1.verdict, sent: sent.map((b) => b.verdict) };
});
await scenario("a comment left behind a stuck judgement", async (t) => {
  const { sent } = await resultPage(t, "judge", (n) => n === 1);
  await openJudge(t, "p1");
  await t.click(radio(t, "p1", "Partly supports"));
  const c = cardOf(t, "p1").querySelector('[data-hold^="comment:"]');
  c.focus(); c.value = "Only in towns"; c.dispatchEvent(new Event("input", { bubbles: true })); c.dispatchEvent(new Event("blur"));
  const waiting = sent.length;
  await t.settle(LIMIT); await t.settle(50);
  return { waiting, kept: app.judge.p1 || null };
});

// ---- Settings -----------------------------------------------------------------------------------------------------------
const K = "How many excerpts the AI reads per check", PER = "At most this many from one document";
const settingsPage = async (t, hold) => {
  const kept = { threshold: 0.6, backend: "claude_code", claude_speed: "normal", claude_thought: "balanced", k: 8, per_doc: 2, expand: false, decompose: false };
  t.state({ settings: { ...kept } });
  t.answer(/^GET /, (body, path) => {
    const bare = path.split("?")[0];
    if (bare === "/api/state") return { ...t.LIB.App.state, settings: { ...kept } };
    if (bare === "/api/jobs") return { jobs: [] };
    if (/\/hypotheses$/.test(bare)) return { hypotheses: [] };
    if (/\/calibration$/.test(bare)) return { total: 0, bins: [] };
    if (bare === "/api/servers") return { servers: [], suggested: [] };
    return {};
  });
  const s = holding(t, /^PUT \/api\/settings$/, (b) => { Object.assign(kept, b); return { settings: { ...kept }, backend_label: "x" }; }, hold);
  await t.render("views/settings.js", "renderSettings", ["basics"]);
  await t.settle(50);
  return { ...s, kept, shows: (label) => t.field(label, { within: t.view }).valueAsNumber };
};
await scenario("a setting", async (t) => {
  const { held, sent, kept, shows } = await settingsPage(t, (n) => n === 1);
  await t.type(K, 4);
  await t.settle(LIMIT);
  const given = { says: t.text(t.view).includes("Not saved"), toasts: toasts(t), k: shows(K) };
  await t.type(K, 5); await t.settle(50);
  const later = kept.k;
  held[0](); await t.settle(50);                              // the 4 is kept after all, over the 5
  return { given, later, now: kept.k, shows: shows(K) };
});
await scenario("a setting behind a stuck one", async (t) => {
  const { held, sent, kept, shows } = await settingsPage(t, (n) => n === 1);
  await t.type(K, 4);
  await t.type("How sure the AI must be before a judgement counts", 0.7);
  const waiting = sent.length;
  await t.settle(LIMIT); await t.settle(50);
  const after = kept.threshold;
  held[0](); await t.settle(50);                              // nothing later set it: the page shows what the app keeps
  return { waiting, after, k: kept.k, shows: shows(K), threshold: kept.threshold, still: t.text(t.view).includes("Not saved") };
});

// ---- a document: Leave out ----------------------------------------------------------------------------------------------
await scenario("leave out", async (t) => {
  const DOC = "/api/projects/Study/documents/d1", out = {};
  const block = (n) => ({ n, kind: "paragraph", text: "Paragraph " + n, label: "Paragraph " + n, start: n * 20, end: n * 20 + 11, included: !out[n] });
  const figures = () => ({ left_out: {}, passages_read: 3, passages_all: 3 });
  t.state({ settings: {} });
  t.answer(/^GET /, () => ({}));
  t.answer(`GET ${DOC}?*`, () => ({ doc_id: "d1", title: "My draft", kind: "md", reader: 2, total_blocks: 3, ...figures(), blocks: [1, 2, 3].map(block) }));
  const { held, sent } = holding(t, /^PUT .*\/blocks\/\d$/, (b, path) => { const n = Number(path.slice(-1)); out[n] = !b.included; return { blocks: [block(n)], group: [n], together: 1, alike: 1, doc: figures() }; }, (n) => n === 1);
  await t.render("views/doc-page.js", "renderDocument", ["d1", {}]).catch(() => {});
  await t.settle(100);
  const left = () => t.view.querySelectorAll(".passage-row.dv-out").map((r) => t.text(r).match(/Paragraph \d/)[0]);   // the rows shown as left out
  const before = left();
  await t.click("Leave out: Paragraph 1");
  await t.click("Leave out: Paragraph 2");
  const waiting = sent.length;
  await t.settle(LIMIT); await t.settle(1000);
  const given = { left: left(), toasts: toasts(t), sent: sent.length };
  held[0](); await t.settle(1000);
  return { before, waiting, given, after: left(), kept: { ...out } };
});

// ---- a codebook drafted from theory --------------------------------------------------------------------------------------
await scenario("a drafted codebook", async (t) => {
  const BASE = "/api/projects/Study/codebook-theory/draft";
  const kept = { rev: 3, title: "Repair theory" };
  t.state({ settings: { backend: "claude_code" } });
  t.answer(`GET ${BASE}`, { draft: { title: "Repair theory", name: "repair", where: "project", doc_ids: ["d1"], focus: "", rev: 3, reading: { state: "none", job: null, problems: [] }, left_out: [], groups: [],
    concepts: [{ key: "c1", name: "habitus", group: "", meaning: "Dispositions", when_to_use: "", when_not: "", keep: true, checked: false, how: "found", sources: [], examples: [], words: [], ai: null }] },
    offer: { offered: true, reader: "claude", parts: 1, why: "", documents: [] }, documents: [{ doc_id: "d1", title: "Practice theory" }] });
  t.answer(`GET ${BASE}/counts`, { documents: 1, counts: {} });
  const { held, sent } = holding(t, /^PUT .*\/draft$/, (b) => {
    if (b.rev !== kept.rev) return t.fail(409, "changed elsewhere");
    kept.rev += 1; kept.meaning = b.concepts[0].meaning; return { draft: { rev: kept.rev, reading: { stale: false } } }; }, (n) => n === 1);
  await t.render("views/theory-draft.js", "renderTheoryDraft");
  await t.click(/^habitus/i);
  await t.type("Definition", "Ways of acting"); await t.settle(900);
  await t.settle(LIMIT);
  const given = { bar: t.text(t.view.querySelector(".td-bar")), typed: t.field("Definition").value };
  held[0](); await t.settle(900);
  const late = { rev: kept.rev, sent: sent.length, bar: t.text(t.view.querySelector(".td-bar")) };
  await t.type("Definition", "Ways of acting learnt over a life"); await t.settle(900);
  return { given, late, kept: kept.meaning, reads: t.calls.filter((c) => c.method === "GET" && c.path === BASE).length };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    got = run_views(PROBE, tmp_path_factory.mktemp("hunt3stuck"))
    return got


@needs_node
def test_a_note_that_is_never_answered_is_said_not_saved_and_can_be_saved_again(page):
    r = page["a note"]
    assert r["slow"] == {"says": "Saving…", "toasts": []}, r
    assert r["given"]["says"] == "Not saved" and r["given"]["box"] == "First", r
    assert "Not saved: the app did not answer in time" in r["given"]["toasts"][0], r
    assert r["again"] == {"says": "Saved", "kept": "First", "sent": ["First", "First"]}, r


@needs_node
def test_a_note_typed_behind_a_stuck_save_is_saved_and_stays(page):
    r = page["a note typed behind a stuck one"]
    assert r["waiting"] == 1 and r["after"] == {"says": "Saved", "kept": "First and second"}, r
    assert r["now"] == r["box"] == "First and second" and r["says"] == "Saved", r


@needs_node
def test_a_stuck_note_that_is_kept_after_all_is_said_saved(page):
    assert page["a stuck note kept after all, and nothing later"] == {"says": "Saved", "kept": "First", "sent": 1}


@needs_node
def test_a_note_left_with_a_stuck_save_is_in_the_box_again(page):
    r = page["a note whose save on leaving is stuck"]
    assert r["given"] == {"box": "Typed and left", "says": "Not saved"}, r
    assert r["kept"] == "Typed and left" and r["sent"] == 2, r
    assert page["a note whose save on leaving is stuck, opened again later"] == {"box": "Typed and left", "says": "Not saved"}


@needs_node
def test_a_judgement_that_is_never_answered_can_be_made_again_and_the_later_one_stays(page):
    r = page["a judgement"]
    assert r["given"] == {"says": True, "saving": False} and r["later"] == "refutes", r
    assert r["now"] == "refutes" and r["sent"] == ["partially_supports", "refutes", "refutes"], r


@needs_node
def test_a_comment_left_behind_a_stuck_judgement_is_saved(page):
    r = page["a comment left behind a stuck judgement"]
    assert r["waiting"] == 1 and r["kept"] and r["kept"]["note"] == "Only in towns", r


@needs_node
def test_a_setting_that_is_never_answered_is_said_not_saved_and_the_later_one_stays(page):
    r = page["a setting"]
    assert r["given"]["says"] is True and r["given"]["k"] == 8 and len(r["given"]["toasts"]) == 1, r
    assert r["later"] == 5 and r["now"] == 5 and r["shows"] == 5, r


@needs_node
def test_a_setting_behind_a_stuck_one_is_saved(page):
    r = page["a setting behind a stuck one"]
    assert r["waiting"] == 1 and r["after"] == r["threshold"] == 0.7, r
    assert r["k"] == r["shows"] == 4 and r["still"] is False, r


@needs_node
def test_a_block_left_out_behind_a_stuck_one_goes_and_a_late_answer_is_shown(page):
    r = page["leave out"]
    assert r["before"] == [] and r["waiting"] == 1 and r["given"]["left"] == ["Paragraph 2"], r
    assert "Not saved" in r["given"]["toasts"][0] and r["given"]["sent"] == 2, r
    assert r["after"] == ["Paragraph 1", "Paragraph 2"] and r["kept"] == {"1": True, "2": True}, r


@needs_node
def test_a_drafted_codebook_whose_save_is_stuck_says_so_and_goes_on(page):
    r = page["a drafted codebook"]
    assert "Not kept yet" in r["given"]["bar"] and r["given"]["typed"] == "Ways of acting", r
    assert r["late"]["sent"] == 2 and "Not kept yet" not in r["late"]["bar"], r
    assert r["kept"] == "Ways of acting learnt over a life" and r["reads"] == 1, r
