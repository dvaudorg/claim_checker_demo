"""The pages of the documents, their notes, search and marks, read closely before the release (views/doc-page.js, doc-role.js,
doc-leave-out.js, sources.js, notes.js, options.js, near.js, mixed.js, quicklook.js): what a page says after a failed or late
request, and what a second press or an answer that comes late does."""
from __future__ import annotations

import json
import subprocess

import pytest
from _views import NODE, STATIC, needs_node, run_views
from test_hunt15_concepts import _model_label
from test_hunt1_merge import abc  # noqa: F401  (fixture)
from test_hunt3_renames import _book, _passages

from enlens_claims import claimcheck, codebooks, profile

PROBE = r"""
const DOC = "/api/projects/Study/documents/d1";
const held = () => { let release; const promise = new Promise((r) => { release = r; }); return { promise, release }; };
const block = (n, more = {}) => ({ n, kind: "body", label: `Paragraph ${n + 1}`, text: `Words of part ${n}.`, start: n * 100, end: n * 100 + 17 + String(n).length, included: true, ...more });
function doc(t, { blocks, total, ...more } = {}) {
  const bs = blocks || [block(0), block(1)];
  t.state({ settings: {} });
  t.answer(`GET ${DOC}?*`, (b, path) => {
    const q = new URLSearchParams(path.split("?")[1]), off = Number(q.get("offset"));
    return { doc_id: "d1", title: "Field notes", file: "field.txt", kind: "text", reader: 8, total_blocks: total || bs.length, blocks: bs.slice(off, off + 500), ...more };
  });
  t.answer(`GET ${DOC}/role`, { role: null, impact: { checks: [] }, answers: [], started: [] });
  t.answer(`GET ${DOC}/nonscientific-suggestion`, { suggestion: null, answered_no: null });
  t.answer(`GET ${DOC}/notes`, { notes: [] });
  t.answer(`GET ${DOC}/file?*`, {});
}
const page = (t, query = {}) => t.render("views/doc-page.js", "renderDocument", ["d1"], query);

await scenario("a quote far into a long document", async (t) => {
  doc(t, { blocks: Array.from({ length: 620 }, (_, n) => block(n)) });
  await page(t, { q: "60000-60005" });
  await t.settle(200);
  return { marked: t.view.querySelectorAll("mark.quote").map((m) => m.textContent), text: t.text(t.view.querySelector(".dv-span-note")) };
});

await scenario("a quote far into a long document, and the rest cannot be loaded", async (t) => {
  doc(t, { blocks: Array.from({ length: 620 }, (_, n) => block(n)) });
  t.answer(new RegExp(`^GET ${DOC}\\?view=blocks&offset=500`), t.fail(503, "The project is busy."));
  await page(t, { q: "60000-60005" });
  await t.settle(200);
  t.errors.splice(0);
  return t.text(t.view.querySelector(".dv-span-note"));
});
await scenario("a quote that is in no part of the text", async (t) => {
  doc(t, { blocks: Array.from({ length: 620 }, (_, n) => block(n)) });
  await page(t, { q: "990000-990005" });
  await t.settle(200);
  return t.text(t.view.querySelector(".dv-span-note"));
});
await scenario("the notes of a document, read at the second try", async (t) => {
  doc(t);
  let n = 0;
  t.answer(`GET ${DOC}/notes`, () => (n++ ? { notes: [] } : t.fail(503, "The project is busy.")));
  await page(t, { tab: "notes" });
  await t.click("Try again", { within: t.view.querySelector(".dv-panel") });
  await t.settle();
  return t.text(t.view.querySelector(".dv-panel"));
});
await scenario("the notes of a document could not be read", async (t) => {
  doc(t);
  t.answer(`GET ${DOC}/notes`, t.fail(503, "The project is busy."));
  await page(t, { tab: "notes" });
  return { panel: t.text(t.view.querySelector(".dv-panel")), toasts: t.toasts() };
});

await scenario("the text starts here, corrected at once", async (t) => {
  const bs = Array.from({ length: 9 }, (_, n) => block(n, { share: n / 9 }));
  doc(t, { blocks: bs });
  await page(t);
  const first = held();
  t.answer(`PUT ${DOC}/bounds`, async (body) => {
    if (body.block === 2) await first.promise;
    return { blocks: bs.slice(0, 3).map((b) => ({ ...b, included: b.n >= body.block, changed: b.n < body.block, bound: b.n === body.block ? "start" : null })), left_out: body.block, doc: {} };
  });
  await t.click("The text starts here: Paragraph 3");
  await t.click("The text starts here: Paragraph 2");      // the first press was one paragraph too far
  first.release();
  await t.settle(2000);
  return { sent: t.calls.filter((c) => c.method === "PUT").map((c) => c.body.block), errors: t.errors.splice(0) };
});

await scenario("the rest of a long document, asked for while the app is busy", async (t) => {
  doc(t, { blocks: Array.from({ length: 620 }, (_, n) => block(n)) });
  await page(t);
  let busy = true;
  t.answer(new RegExp(`^GET ${DOC}\\?view=blocks&offset=500`), () => (busy ? t.fail(503, "The project is busy.") : { total_blocks: 620, blocks: Array.from({ length: 120 }, (_, i) => block(500 + i)) }));
  await t.click(/^Show the rest of the document/);
  busy = false;
  const b = t.find(/^Show the rest of the document/);
  return { there: !!b, disabled: !!b && b.disabled };
});
for (const [name, view, fn, params, query, own, slow] of [
  ["a document's page", "views/doc-page.js", "renderDocument", ["d1"], { tab: "notes" }, "#/doc/d1?tab=notes", `GET ${DOC}/role`],
  ["a search", "views/search.js", "renderSearch", [], { q: "repair" }, "#/search?q=repair", "GET /api/projects/Study"],
  ["the codes of the documents", "views/profile.js", "renderProfile", [], {}, "#/profile", "GET /api/projects/Study/documents"],
  ["the hypotheses", "views/hypotheses.js", "renderHypotheses", [], {}, "#/hypotheses", "GET /api/projects/Study"],
]) for (const left of [false, true]) await scenario(`${name}, ${left ? "left while it loads" : "stayed on"}`, async (t) => {
  doc(t);
  const wait = held(), was = history.replaceState, set = [];
  t.answer("GET /api/projects/Study", { search: {}, passages: 3, ai_access: { default: "cloud" } });
  t.answer("GET /api/projects/Study/documents", { documents: [{ doc_id: "d1", title: "Field notes" }] });
  t.answer("GET /api/projects/Study/search?*", { total: 0, words: [], lines: [], per_document: [] });
  t.answer("GET /api/projects/Study/profile?*", { frameworks: [{ name: "sdg", title: "SDG (3 codes)", codes: 3, label: "target", groups: 0 }], pass1: { done: true, passages: 5 }, stats: {}, grid: { codes: [], documents: [], cells: {} } });
  t.answer("GET /api/projects/Study/profile/plan?*", { passages: 5, with_candidates: 5, already_read: 0, to_read: 5, run: {} });
  t.answer("GET /api/projects/Study/profile/calibration?*", { total: 0, bins: [] });
  t.answer("GET /api/jobs", { jobs: [] });
  t.answer("GET /api/projects/Study/hypotheses?*", { hypotheses: [], counts: {}, total: 0 });
  const answers = { [`GET ${DOC}/role`]: { role: null, impact: { checks: [] }, answers: [], started: [] }, "GET /api/projects/Study": { search: {}, passages: 3 }, "GET /api/projects/Study/documents": { documents: [{ doc_id: "d1", title: "Field notes" }] } };
  t.answer(slow, () => wait.promise.then(() => answers[slow]));
  history.replaceState = (a, b, url) => { set.push(url); };
  const box = document.createElement("div");
  document.getElementById("view").appendChild(box);
  const done = (await t.module(view))[fn](box, params, query);
  await t.settle();
  if (left) box.remove();                                  // what the app does with a page that is left
  wait.release();
  await Promise.resolve(done).catch(() => {}); await t.settle();
  history.replaceState = was;
  t.errors.splice(0);
  return set;
});

// ---- marks
await scenario("non-scientific: how many checks read it is not known", async (t) => {
  t.state({ settings: {} });
  t.answer(`GET ${DOC}/role`, t.fail(503, "The project is busy."));
  const m = await t.module("views/doc-role.js");
  m.setNonscientific("Study", "d1", "Field notes", true);
  await t.settle();
  return t.dialog() ? t.text(t.dialog()) : t.toasts().join(" ");
});
for (const by of ["ai", "role", "science", "answers"]) await scenario(`the marks of the documents could not be read, by ${by}`, async (t) => {
  t.state({ settings: {} });
  localStorage.setItem("enlens.docs-group:Study", by);
  t.answer("GET /api/projects/Study", { search: null, passages: 3, ai_access: { chosen: true, default: "cloud" } });
  t.answer(/^GET \/api\/projects\/Study\/documents(\?.*)?$/, { new_reader: 8, ai_access: { default: "cloud" },
    documents: [{ doc_id: "d1", title: "Practice theory", file: "theory.pdf", kind: "pdf", reader: 8, ai_access: "cloud" }] });
  let n = 0;
  t.answer(/^GET \/api\/projects\/Study\/document-roles/, () => (n++ ? { roles: { d1: "theory" }, nonscientific: [] } : t.fail(503, "The project is busy.")));
  t.answer("GET /api/projects/Study/nonscientific-suggestions", { suggested: {} });
  t.answer("GET /api/projects/Study/map/documents?*", { answers: {}, hypotheses: 9, last_check: "2027-01-01T00:00:00Z" });
  await t.render("views/sources.js", "renderSources");
  const text = t.text(), failed = !!t.view.querySelector(".docs-marks-failed");
  await t.click("Try again", { within: t.view.querySelector(".docs-marks-failed") });
  await t.settle();
  return { text, failed, then: t.text(), still: !!t.view.querySelector(".docs-marks-failed") };
});

await scenario("No to a suggestion, pressed twice", async (t) => {
  t.state({ settings: {} });
  let n = 0;
  t.answer(`POST ${DOC}/nonscientific-suggestion`, () => (n++ ? t.fail(409, "This document has no suggestion to answer now") : { declined: true }));
  const m = await t.module("views/doc-role.js");
  document.getElementById("view").append(m.suggestLine("Study", "d1", "Field notes", "a newspaper article", () => {}));
  const b = t.find("No");
  b.click(); b.click();
  await t.settle();
  return { sent: n, toasts: t.toasts() };
});
await scenario("No to a suggestion that could not be kept", async (t) => {
  t.state({ settings: {} });
  let n = 0;
  t.answer(`POST ${DOC}/nonscientific-suggestion`, () => (n++ ? { declined: true } : t.fail(503, "The project is busy.")));
  const m = await t.module("views/doc-role.js");
  document.getElementById("view").append(m.suggestLine("Study", "d1", "Field notes", "a newspaper article", () => {}));
  await t.click("No"); await t.settle();
  await t.click("No"); await t.settle();
  return n;
});

// ---- notes
const NOTE = (n, more = {}) => ({ note_id: `n${n}`, doc_id: "d1", title: "Field notes", present: true, mine: true, start: n * 10, end: n * 10 + 5, quote: `quote ${n}`, text: `note ${n}`, colour: "yellow", created_at: "2026-11-18T10:00:00Z", ...more });
await scenario("evidence: another check chosen before the first one's parts came", async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/hypotheses", { hypotheses: [{ hyp_id: "h1", text: "Repair cafés build a community" }, { hyp_id: "h2", text: "Repair cafés save money" }] });
  const slow = held();
  t.answer("GET /api/projects/Study/hypotheses/h1", () => slow.promise.then(() => ({ parts: [{ claim_id: "c1", claim: "community" }] })));
  t.answer("GET /api/projects/Study/hypotheses/h2", { parts: [{ claim_id: "c2", claim: "money" }] });
  t.answer("POST /api/projects/Study/notes/n1/evidence", (b) => ({ new: true, hyp_id: b.claim_id === "c1" ? "h1" : "h2" }));
  const m = await t.module("views/notes.js");
  m.useAsEvidence(NOTE(1));
  await t.settle();
  const sel = t.dialog().querySelector("select");
  await t.type(sel, "h1");
  await t.type(sel, "h2");
  slow.release();
  await t.settle();
  const chosen = sel.value;
  await t.click("Add as evidence", { within: t.dialog() });
  return { chosen, sent: t.calls.filter((c) => c.method === "POST").map((c) => c.body.claim_id) };
});
await scenario("evidence: the parts of the check could not be read", async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/hypotheses", { hypotheses: [{ hyp_id: "h1", text: "Repair cafés build a community" }] });
  t.answer("GET /api/projects/Study/hypotheses/h1", t.fail(503, "The project is busy."));
  const m = await t.module("views/notes.js");
  m.useAsEvidence(NOTE(1));
  await t.settle();
  await t.type(t.dialog().querySelector("select"), "h1");
  await t.click("Add as evidence", { within: t.dialog() });
  return t.text(t.dialog());
});
const oneCheck = async (t, answer) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/hypotheses", { hypotheses: [{ hyp_id: "h1", text: "Repair cafés build a community" }] });
  t.answer("GET /api/projects/Study/hypotheses/h1", answer);
  t.answer("POST /api/projects/Study/notes/n1/evidence", { new: true, hyp_id: "h1" });
  (await t.module("views/notes.js")).useAsEvidence(NOTE(1));
  await t.settle();
  await t.type(t.dialog().querySelector("select"), "h1");
  return () => t.calls.filter((c) => c.method === "POST").map((c) => c.body.claim_id);
};
await scenario("evidence: the parts are read at the second try", async (t) => {
  let n = 0;
  const sent = await oneCheck(t, () => (n++ ? { parts: [{ claim_id: "c1", claim: "community" }] } : t.fail(503, "The project is busy.")));
  await t.click("Add as evidence", { within: t.dialog() });
  await t.settle();
  return { sent: sent(), open: !!t.dialog() };
});
await scenario("evidence: Add pressed before the parts came", async (t) => {
  const slow = held();
  const sent = await oneCheck(t, () => slow.promise.then(() => ({ parts: [{ claim_id: "c1", claim: "community" }, { claim_id: "c2", claim: "money" }] })));
  await t.click("Add as evidence", { within: t.dialog() });
  slow.release();
  await t.settle();
  const first = sent();
  await t.type(t.dialog().querySelectorAll("select")[1], "c2");
  await t.click("Add as evidence", { within: t.dialog() });
  await t.settle();
  return { first, then: sent() };
});
await scenario("evidence: a check without parts", async (t) => {
  await oneCheck(t, { parts: [] });
  await t.click("Add as evidence", { within: t.dialog() });
  return t.text(t.dialog());
});
await scenario("a note older than the most the app gives, looked for from a check", async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/notes?*", { notes: [NOTE(1), NOTE(2)], total: 5002 });
  (await t.module("views/notes.js")).addNoteToPart("c1", "A part");
  await t.settle();
  await t.type("Search your notes", "note 610", { wait: 1000 });
  return t.text(t.dialog().querySelector(".note-pick"));
});
await scenario("the last note of the document shown is removed", async (t) => {
  t.state({ settings: {} });
  let notes = [NOTE(1), NOTE(2, { doc_id: "d2", title: "Interviews" }), NOTE(3, { doc_id: "d2", title: "Interviews" })];
  t.answer("GET /api/projects/Study/notes?*", (b, path) => {
    const d = new URLSearchParams(path.split("?")[1]).get("doc");
    const got = notes.filter((n) => !d || n.doc_id === d);
    return { notes: got, total: got.length, documents: ["d1", "d2"].map((id) => ({ doc_id: id, title: id, present: true, notes: notes.filter((n) => n.doc_id === id).length })).filter((x) => x.notes) };
  });
  t.answer(/^GET \/api\/projects\/Study\/sharing/, { items: [] });
  t.answer("GET /api/projects/Study/sharing/note/n1", { item: { kind: "note", key: "n1", state: "private" } });
  t.answer("DELETE /api/projects/Study/notes/n1", () => { notes = notes.slice(1); return { deleted: "n1" }; });
  await t.render("views/notes.js", "renderNotes", [], {});
  const sel = t.view.querySelector("select.notes-doc");
  await t.type(sel, "d1");
  await t.click("Remove");
  await t.click(/^Remove/, { within: t.dialog() });
  await t.settle();
  return { filter: sel.options[Math.max(0, sel.selectedIndex)].textContent, list: t.text(t.view.querySelector(".notes-list")) };
});
await scenario("a note of a project with many, looked for from a check", async (t) => {
  t.state({ settings: {} });
  const all = Array.from({ length: 620 }, (_, n) => NOTE(n));
  t.answer("GET /api/projects/Study/notes?*", (b, path) => { const q = new URLSearchParams(path.split("?")[1]); const w = q.get("q"); const got = all.filter((n) => !w || n.text.includes(w)); return { notes: got.slice(0, Number(q.get("limit") || 200)), total: got.length }; });
  const m = await t.module("views/notes.js");
  m.addNoteToPart("c1", "A part");
  await t.settle();
  await t.type("Search your notes", "note 610", { wait: 1000 });
  return t.text(t.dialog().querySelector(".note-pick"));
});

// ---- the code picker
await scenario("a code typed and Enter at once", async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/frameworks/sdg", { framework: { label: "target", items: [{ code: "1.1", description: "Poverty" }, { code: "6.4", description: "Water use" }] } });
  const m = await t.module("views/options.js");
  const p = m.pickCode({ project: "Study", framework: "sdg" });
  await t.settle();
  const f = t.field("Search codes");
  f.value = "6.4"; f.dispatchEvent(new Event("input", { bubbles: true }));
  await t.press("Enter", f);
  return (await p).code;
});

// ---- a quick look that comes to nothing
const looks = {
  "stopped": {},
  "failed": { ends: { state: "error", error: "The file is damaged." } },
  "without text": { ends: { state: "done", result: { documents_added: [] } } },
  "stopped, another project chosen meanwhile": { chosen: "Other" },
  "read": { ends: { state: "done", result: { documents_added: [{ doc_id: "d9" }] } } },
};
for (const [name, { ends, chosen }] of Object.entries(looks)) await scenario(`a quick look, ${name}`, async (t) => {
  t.state({ settings: {} }, { project: "Study" });
  t.answer("GET /api/projects/Study/overview", { documents: 12, passages: 300 });
  await t.render("views/overview.js", "renderOverview");
  const all = [{ name: "Study" }, { name: "Other" }, { name: "report", temporary: { from: "Study" } }];
  let now = "Study", job = { state: "running" };
  t.answer("GET /api/state", () => ({ projects: all, project: now, settings: { project: now }, statuses: [] }));
  t.answer("PUT /api/settings", (b) => { now = b.project || now; return { settings: { project: now } }; });
  t.answer(/^POST \/api\/quicklook/, () => { now = "report"; return { project: { name: "report" }, job: { id: "q1" } }; });
  t.answer("GET /api/jobs/q1", () => ({ id: "q1", progress: {}, ...job }));
  t.answer("POST /api/jobs/q1/cancel", () => { job = { state: "cancelled" }; return {}; });
  const input = t.view.querySelector("input[type=file]");
  input.files = [new File(["aaa"], "report.pdf")];
  input.dispatchEvent(new Event("change"));
  await t.settle(600);
  if (chosen) now = chosen;                                // in another tab
  if (ends) job = ends; else await t.click("Stop", { within: t.dialog() });
  await t.settle(3000);
  t.errors.splice(0);
  return { app: now, page: t.LIB.App.project, navs: t.navs };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    return run_views(PROBE, tmp_path_factory.mktemp("reading_pages_docs"))


# ---- a document's page
@needs_node
def test_show_the_rest_can_be_pressed_again_after_a_failure(page):
    r = page["the rest of a long document, asked for while the app is busy"]
    assert r["there"] and not r["disabled"], r


@needs_node
@pytest.mark.parametrize("name", ["a document's page", "a search", "the codes of the documents", "the hypotheses"])
def test_a_page_left_while_it_loads_leaves_the_address_alone(page, name):
    assert page[f"{name}, stayed on"], "the page keeps its own address while it is open"
    assert page[f"{name}, left while it loads"] == []


@needs_node
def test_no_to_a_suggestion_pressed_twice_is_one_no(page):
    r = page["No to a suggestion, pressed twice"]
    assert r["sent"] == 1 and len(r["toasts"]) == 1, r
    assert page["No to a suggestion that could not be kept"] == 2, "after a failure it can be pressed again"


@needs_node
def test_a_quote_beyond_the_first_500_parts_is_not_said_to_be_missing(page):
    r = page["a quote far into a long document"]
    assert r["marked"] == ["Words"]                                  # it is there, and highlighted
    assert "could not be placed" not in r["text"], r["text"]


@needs_node
def test_a_quote_whose_part_could_not_be_loaded_is_not_said_to_be_missing(page):
    said = page["a quote far into a long document, and the rest cannot be loaded"]
    assert "could not be loaded" in said, said
    assert "could not be placed" in page["a quote that is in no part of the text"]


@needs_node
def test_the_notes_can_be_read_again_from_their_panel(page):
    said = page["the notes of a document, read at the second try"]
    assert "None yet" in said and "could not be read" not in said, said


@needs_node
def test_notes_that_could_not_be_read_are_not_said_to_be_none(page):
    r = page["the notes of a document could not be read"]
    assert "None yet" not in r["panel"], r


@needs_node
def test_where_the_text_starts_corrected_at_once_is_saved(page):
    r = page["the text starts here, corrected at once"]
    assert r["sent"] == [2, 1], r


# ---- marks
@needs_node
def test_the_dialog_never_says_no_check_read_it_when_that_is_not_known(page):
    said = page["non-scientific: how many checks read it is not known"]
    assert "No check has read it yet" not in said, said


@needs_node
@pytest.mark.parametrize("by", ["ai", "role", "science", "answers"])
def test_documents_whose_marks_could_not_be_read_are_listed_and_not_called_evidence(page, by):
    r = page[f"the marks of the documents could not be read, by {by}"]
    assert r["failed"] and "Practice theory" in r["text"], r["text"][-500:]
    assert "behind none of your" not in r["text"]
    if by != "ai":
        assert "Not known" in r["text"], r["text"][-500:]
    assert not r["still"] and "Practice theory" in r["then"] and "Not known" not in r["then"], r["then"][-500:]


# ---- notes
@needs_node
def test_a_note_goes_to_the_check_that_is_chosen(page):
    r = page["evidence: another check chosen before the first one's parts came"]
    assert r == {"chosen": "h2", "sent": ["c2"]}


@needs_node
def test_a_check_whose_parts_could_not_be_read_is_not_said_to_have_none(page):
    said = page["evidence: the parts of the check could not be read"]
    assert "has no part" not in said, said


@needs_node
def test_a_check_is_read_again_when_the_note_is_added(page):
    assert page["evidence: the parts are read at the second try"] == {"sent": ["c1"], "open": False}
    assert page["evidence: Add pressed before the parts came"] == {"first": [], "then": ["c2"]}    # (which part is the person's choice)
    assert "has no part" in page["evidence: a check without parts"]


@needs_node
def test_the_notes_page_shows_the_document_it_is_filtered_by(page):
    r = page["the last note of the document shown is removed"]
    assert not (r["filter"] == "All documents" and "No note matches" in r["list"]), r


@needs_node
def test_every_note_of_a_large_project_can_be_found_from_a_check(page):
    said = page["a note of a project with many, looked for from a check"]
    assert "No note matches" not in said, said


@needs_node
def test_a_search_that_leaves_notes_out_says_so(page):
    said = page["a note older than the most the app gives, looked for from a check"]
    assert "No note matches" not in said and "5,000 newest" in said, said


@needs_node
def test_enter_takes_the_code_typed(page):
    assert page["a code typed and Enter at once"] == "6.4"


@needs_node
@pytest.mark.parametrize("how", ["stopped", "failed", "without text"])
def test_after_a_quick_look_that_came_to_nothing_the_project_before_it_is_open(page, how):
    assert page[f"a quick look, {how}"] == {"app": "Study", "page": "Study", "navs": []}


@needs_node
def test_a_quick_look_moves_nobody_from_the_project_they_chose_meanwhile(page):
    assert page["a quick look, stopped, another project chosen meanwhile"]["app"] == "Other"
    r = page["a quick look, read"]
    assert r["app"] == "report" and r["navs"], r


# ---- the label's Undo, and a list's line taken out
def _node(tmp_path, js: str):
    f = tmp_path / "probe.mjs"
    f.write_text(js, encoding="utf-8")
    r = subprocess.run([NODE, str(f)], check=False, capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.loads(r.stdout)


@pytest.fixture
def helpers(tmp_path):
    """Calls a pure function of a view: helpers("near", "dropLines", …)."""
    from _views import DOM

    def call(view: str, fn: str, *args):
        url = (STATIC / "views" / f"{view}.js").as_uri()
        return _node(tmp_path, DOM + f"\nconst m = await import({json.dumps(url)});\n"
                     f"process.stdout.write(JSON.stringify(m.{fn}(...{json.dumps(args)})));\nprocess.exit(0);\n")
    return call


@needs_node
def test_undo_gives_a_label_of_ones_own_its_note_back(loaded, helpers):
    codebooks.create(loaded, "water", "Water", "project", "csv", {"csv": "code,description\nA,Water use\n"})
    pid = loaded.scalar("SELECT passage_id FROM passages WHERE section='body' ORDER BY passage_id LIMIT 1")
    lid = profile.add_label(loaded, "water", pid, "A", note="The river, not the tap")

    def item():
        return next(x for x in profile.effective(loaded, "water") if x["label_id"] == lid)
    was = {k: item().get(k) for k in ("source", "relevance", "direction", "reason", "decision", "added_by", "decided_by", "note")}
    was["added_by"] = {"id": "me", "me": True}
    sent = {"decision": "change", "relevance": "mentioned", "note": "typed on the wrong label"}
    profile.set_label(loaded, lid, "change", "mentioned", None, sent["note"])
    for b in helpers("mixed", "undoLabel", was, sent):
        profile.set_label(loaded, lid, b["decision"], b.get("relevance"), b.get("direction"), b.get("note"))
    assert item()["relevance"] == "main"
    assert item()["reason"] == "The river, not the tap"


@needs_node
def test_undo_gives_a_label_without_a_note_back_without_one(loaded, helpers):
    codebooks.create(loaded, "water", "Water", "project", "csv", {"csv": "code,description\nA,Water use\n"})
    pid = loaded.scalar("SELECT passage_id FROM passages WHERE section='body' ORDER BY passage_id LIMIT 1")
    lid = profile.add_label(loaded, "water", pid, "A")

    def item():
        return next(x for x in profile.effective(loaded, "water") if x["label_id"] == lid)
    before = item()
    sent = {"decision": "change", "relevance": "mentioned", "note": "typed on the wrong label"}
    profile.set_label(loaded, lid, "change", "mentioned", None, sent["note"])
    for b in helpers("mixed", "undoLabel", {**before, "added_by": {"id": "me", "me": True}}, sent):
        profile.set_label(loaded, lid, b["decision"], b.get("relevance"), b.get("direction"), b.get("note"))
    assert {k: item()[k] for k in ("relevance", "direction", "reason")} == {k: before[k] for k in ("relevance", "direction", "reason")}


@needs_node
def test_undo_gives_a_colleagues_label_its_own_note_back(abc, helpers):  # noqa: F811
    anna, ben, _carol = abc
    _book(anna, ben)
    with ben:
        profile.add_label(ben.ws, "cb", _passages(ben)[0], "K1", note="Ben's words")
    anna.bring_in(ben.send())
    with anna:
        def item():
            return next(x for x in profile.effective(anna.ws, "cb") if x["code"] == "K1")
        before = item()
        assert before["reason"] == "Ben's words"
        sent = {"decision": "change", "relevance": "mentioned", "note": "typed on the wrong label"}
        profile.set_label(anna.ws, before["label_id"], "change", "mentioned", None, sent["note"])
        for b in helpers("mixed", "undoLabel", {**before, "added_by": {"id": "ben", "me": False}}, sent):
            profile.set_label(anna.ws, before["label_id"], b["decision"], b.get("relevance"), b.get("direction"), b.get("note"))
        assert {k: item().get(k) for k in ("relevance", "reason", "decision")} == {k: before.get(k) for k in ("relevance", "reason", "decision")}


@needs_node
def test_undo_gives_the_note_of_ones_own_earlier_change_back(loaded, helpers):
    """An AI's label changed with a note, then changed once more by mistake: Undo says the first change again, its note with it."""
    codebooks.create(loaded, "water", "Water", "project", "csv", {"csv": "code,description\nA,Water use\n"})
    pid = loaded.scalar("SELECT passage_id FROM passages WHERE section='body' ORDER BY passage_id LIMIT 1")
    _model_label(loaded, "water", pid, "A")

    def item():
        return next(x for x in profile.effective(loaded, "water") if x["passage_id"] == pid)

    def shown():
        return {k: item().get(k) for k in ("relevance", "decision", "person_note")}
    lid = item()["label_id"]
    profile.set_label(loaded, lid, "change", "mentioned", None, "see p. 4")
    seen, doc = shown(), pid.split(":")[0]
    was = next(x for c in profile.doc_profile(loaded, "water", doc)["codes"] for x in c["items"] if x["label_id"] == lid)    # (as the page has it)
    assert was["note"] == "see p. 4"
    assert seen == {"relevance": "mentioned", "decision": "change", "person_note": "see p. 4"}
    sent = {"decision": "change", "relevance": "main", "note": "typed on the wrong label"}
    profile.set_label(loaded, lid, "change", "main", None, sent["note"])
    for b in helpers("mixed", "undoLabel", was, sent):
        profile.set_label(loaded, lid, b["decision"], b.get("relevance"), b.get("direction"), b.get("note"))
    assert shown() == seen


@needs_node
def test_a_line_taken_out_of_a_spreadsheet_takes_its_whole_row(helpers):
    text = ('hypothesis,note\n"Green hydrogen creates jobs near the plant","seen in\nthe two regional reports"\n'
            "Green hydrogen creates jobs close to the plant,\nRepair cafes save money,\n")
    items = claimcheck.parse_batch(text)
    assert len(items) == 3
    left = helpers("near", "dropLines", text, items, [0])
    if left is not None:                                             # (None: the page asks the person to do it)
        assert [x["text"] for x in claimcheck.parse_batch(left)] == [x["text"] for x in items[1:]]


@needs_node
def test_a_quoted_row_on_one_line_is_still_taken_out(helpers):
    text = 'hypothesis,note\n"Jobs, near the plant","one ""quoted"" word"\nRepair cafes save money,\n'
    items = claimcheck.parse_batch(text)
    left = helpers("near", "dropLines", text, items, [0])
    assert [x["text"] for x in claimcheck.parse_batch(left)] == ["Repair cafes save money"]
