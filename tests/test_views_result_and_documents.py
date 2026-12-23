"""The result page, a document's page and the Documents page, run in Node with tests/_views.py (views/result.js,
doc-page.js, doc-leave-out.js, doc-reading.js, sources.js): where the screen and the focus are after a judgement, the
excerpts awaiting manual review, Judge it myself and "more…" only when there is more (0.19.8); Check against the corpus
on a working document's selection, Documents grouped by role (0.19.0); "N together" and the two-language box.
"""
from __future__ import annotations

import pytest

from _views import needs_node, run_views

PROBE = r"""
// ---- the result page ----------------------------------------------------------------------------------------
const LONG = "Repair cafés bring neighbours together. ".repeat(30) + "Volunteers fix toasters for free and teach others how. " + "The evenings end with coffee. ".repeat(30);
const PX = (o) => ({ passage_id: "p1", doc_id: "d1", title: "Repair report", text: "Volunteers fix toasters for free.", quote: "Volunteers fix toasters",
  quote_start: 0, quote_end: 23, verdict: "supports", ai_verdict: "supports", confidence: 0.9, counted: true, read_by: "claude-sonnet",
  in_corpus: true, page: 3, round: 1, found_by: "keywords", ...o });
const LONG_P = (o) => PX({ passage_id: "p2", title: "Long report", text: LONG, quote_start: LONG.indexOf("Volunteers"), quote_end: LONG.indexOf("Volunteers") + 23, ...o });
const WAITING = (o) => PX({ passage_id: "p3", title: "Interview notes", verdict: null, ai_verdict: null, counted: false, read_by: "you", waiting_for_you: true, confidence: null, ...o });
const RESULT = (passages, o = {}, part = {}) => ({ hyp_id: "h1", text: "Repair cafés build community", status: "supported", threshold: 0.6, options: {},
  decomposed: false, model: "claude-sonnet",
  parts: [{ claim_id: "c1", part: 1, claim: "Repair cafés build community", status: "supported", passages, rounds_info: [], model: "claude-sonnet", ...part }], ...o });
const H = "/api/projects/Study/hypotheses/h1";
// `result` is what GET …/hypotheses/h1 answers now (a function: it may change as the test goes on)
async function result(t, answer, settings = {}) {
  t.state({ settings: { threshold: 0.6, ...settings } });
  t.answer("GET /api/projects/Study/retractions", { by_doc: {} });
  t.answer("GET /api/projects/Study/sharing/check/h1", { shared: false });
  t.answer(/^GET \/api\/projects\/Study\/documents\/[^/]+\/file\?check=1$/, t.fail(404, "no file"));
  t.answer(`GET ${H}/unread`, { documents: [] });
  t.answer("GET /api/servers", { servers: [] });
  t.answer("GET /api/projects/Study/shared-folder", { folder: null });
  t.answer("GET /api/projects/Study/sync-poller", t.fail(404, "none"));
  t.answer("GET /api/local-status", { running: false, models: [] });
  t.answer(`GET ${H}?*`, typeof answer === "function" ? answer : () => answer);
  await t.render("views/result.js", "renderResult", ["h1"], {});
}
const card = (t, id) => t.view.querySelector(`[data-passage="${id}"]`);

await scenario("judged: the screen stays", async (t) => {
  let now = RESULT([PX(), LONG_P(), PX({ passage_id: "p4", title: "Third report" })]);
  await result(t, () => now);
  // where the cards are: the one judged sat at 300 px; moved into "not about this" it would be at 900 px
  // (its judging row 150 px below the card's top)
  const cardTop = (el) => (el.closest(".also-read") ? 900 : 300);
  t.layout((el) => (el.classList.contains("moved-ph") ? { top: 300, left: 0, width: 600, height: 40 }
    : el.classList.contains("ev") ? { top: cardTop(el), left: 0, width: 600, height: 200 }
    : el.classList.contains("judge") ? { top: cardTop(el) + 150, left: 0, width: 600, height: 30 } : null));
  t.answer("PUT /api/projects/Study/claims/c1/judgements/p1", (body) => {
    now = RESULT([PX({ verdict: null, user_verdict: "not_relevant", my_verdict: "not_relevant", changed: true, counted: false, reviewed: true }), LONG_P(), PX({ passage_id: "p4", title: "Third report" })]);
    return { moved: null };
  });
  const scrollsBefore = t.scrolls.length;
  await t.click("Not about this", { within: card(t, "p1") });
  const put = t.calls.find((c) => c.method === "PUT");
  const ph = t.view.querySelector(".moved-ph");
  const out = { put: put.body, focus: t.focused(), placeholder: ph ? t.text(ph) : null,
    scrolled: t.scrolls.slice(scrollsBefore).filter((s) => s.window), cardNote: t.text(card(t, "p1").querySelector(".ev-moved")) };
  const into = t.scrolls.length;
  await t.click("Show it", { within: ph });
  out.showIt = t.scrolls.slice(into).filter((s) => s.into);
  return out;
});

await scenario("awaiting manual review, chosen", async (t) => {
  await result(t, RESULT([PX(), WAITING({ by_choice: true, access: "local" })]));
  return { head: t.text(t.view.querySelector(".evidence-head:last-of-type, .evidence-head")), heads: t.view.querySelectorAll(".evidence-head").map((x) => t.text(x)),
    top: t.text(card(t, "p3").querySelector(".ev-top")) };
});

await scenario("second opinion differs: Show them", async (t) => {
  const SO = { model: "qwen", verdict: "partially_supports", confidence: 0.7, agrees: false };
  await result(t, RESULT([PX({ second: SO, user_verdict: "supports", reviewed: true, judged_by: "you" }), PX({ passage_id: "p4", title: "Third report" }),
    PX({ passage_id: "p5", title: "Fifth report", second: SO })], { second_read: 3, disagreements: 2, excerpts_read: 3 }),
    { ollama_model: "llama", second_model: "qwen" });
  const ask = t.view.querySelector(".ask-card");
  const fact = t.text(ask.querySelector(".ask-facts"));
  const went = [];
  for (let i = 0; i < 3; i++) {
    const at = t.scrolls.length;
    await t.click("Show them", { within: ask });
    went.push(t.scrolls.slice(at).filter((x) => x.into).map((x) => x.into.label));
  }
  return { fact, went };
});

await scenario("awaiting manual review, no AI may read", async (t) => {
  await result(t, RESULT([PX(), WAITING({ by_choice: false, access: "none" }), WAITING({ passage_id: "p5", by_choice: false, access: "local" })]));
  return { heads: t.view.querySelectorAll(".evidence-head").map((x) => t.text(x)),
    tops: ["p3", "p5"].map((id) => t.text(card(t, id).querySelector(".ev-top"))) };
});

const UNREAD = (o) => PX({ passage_id: "p7", verdict: null, ai_verdict: null, counted: false, read_by: "waiting", confidence: null, ...o });
for (const [name, passages, part] of [["read", [PX()], {}], ["stopped", [UNREAD({ stopped: true })], { ended: { how: "stopped", why: "Stopped before it was read." } }],
  ["failed", [], { ended: { how: "failed", why: "A step failed." } }], ["for the local model", [PX(), UNREAD({ waiting_local: true })], { waiting_local: 1 }]])
  await scenario(`nothing more to choose: ${name}`, async (t) => {
    await result(t, RESULT(passages, {}, { more_available: false, ...part }));
    return { read: /Every (matching )?excerpt/.test(t.allText(t.view)), other: !!t.find("Search with other words") };
  });
for (const [name, waiting] of [["no AI may read them", [WAITING({ by_choice: false, access: "none" })]],
  ["the local model read them", [WAITING({ access: "local", suggestion: { lean: "supports", quote: "Volunteers" } })]],
  ["you chose to", [WAITING({ by_choice: true, access: "local" })]],
  ["both", [WAITING({ by_choice: false, access: "none" }), WAITING({ passage_id: "p5", access: "local", suggestion: { lean: "supports", quote: "Volunteers" } })]]])
  await scenario(`they wait for you: ${name}`, async (t) => {
    await result(t, RESULT([PX(), ...waiting]));
    return (t.allText(t.view).match(/\d+ excerpts? [^.]*for your judgement: the answer may change\./) || [null])[0];
  });

await scenario("judge it myself", async (t) => {
  let now = RESULT([PX(), PX({ passage_id: "p6", title: "Local notes", verdict: null, ai_verdict: null, counted: false, read_by: "waiting", waiting_local: true, confidence: null })],
    { waiting_local: 1 }, { waiting_local: 1 });
  await result(t, () => now, { restricted_model: "qwen3:8b" });
  const panel = t.view.querySelector(".wait-local");
  const before = { text: t.text(panel), buttons: t.buttons(panel) };
  t.answer(`POST ${H}/judge-local`, () => {
    now = RESULT([PX(), WAITING({ passage_id: "p6", title: "Local notes", by_choice: true, access: "local" })]);
    return { ok: true, n: 1 };
  });
  await t.click("Judge it myself", { within: panel });
  return { before, posts: t.calls.filter((c) => c.method === "POST").map((c) => [c.path, c.body]), toasts: t.toasts(),
    panelAfter: !!t.view.querySelector(".wait-local"), top: t.text(card(t, "p6").querySelector(".ev-top")) };
});

await scenario("more and less", async (t) => {
  await result(t, RESULT([PX(), LONG_P()]));
  const short = card(t, "p1"), long = card(t, "p2");
  const out = { shortMore: t.find(/^(More|Less) context$/, { within: short }) !== null, longFolded: t.text(long.querySelector(".passage")),
    shortDetails: t.allText(short.querySelector(".ev-more-panel")).includes("Open the whole document at this place") };
  await t.click("More context", { within: long });
  const again = card(t, "p2");
  out.longWhole = t.text(again.querySelector(".passage"));
  out.links = t.text(again).includes("Open the whole document at this place");
  out.focus = t.focused();
  await t.click("Less context", { within: again });
  out.folded = t.text(card(t, "p2").querySelector(".passage"));
  return out;
});

// ---- a document's page --------------------------------------------------------------------------------------
const DOC = "/api/projects/Study/documents/d1";
const PARA = "Repair cafés make repairing an everyday practice again. ";
async function docPage(t, role, long = false, more = {}, blockMore = {}) {
  const text = long ? PARA.repeat(20) : PARA;   // a paragraph of 1,120 characters, to select more than 1,000 of
  t.state({ settings: {} });
  t.answer(`GET ${DOC}?*`, { doc_id: "d1", title: "My draft", kind: "md", total_blocks: 2, ...more,
    blocks: [{ n: 0, kind: "heading", text: "Draft", start: 0, end: 5 }, { n: 1, kind: "paragraph", text, start: 6, end: 6 + text.length, ...blockMore }] });
  t.answer(/^GET \/api\/projects\/Study\/documents\/d1\/role/, { role });
  t.answer(`GET ${DOC}/nonscientific-suggestion`, { suggested: false });
  t.answer(`GET ${DOC}/notes`, { notes: [] });
  await t.render("views/doc-page.js", "renderDocument", ["d1"], {});
}
const textNode = (root, words) => { const walk = (n) => { for (const c of n.childNodes) { if (c instanceof Text && c.data.includes(words)) return c; const f = c.childNodes && walk(c); if (f) return f; } return null; }; return walk(root); };
async function selectAndLook(t, words, len) {
  const node = textNode(t.view, words);
  const at = node.data.indexOf(words);
  const said = t.select(node, at, at + len);
  node.parentNode.dispatchEvent(new Event("mouseup", { bubbles: true }));
  await t.settle(10);
  const bar = t.view.querySelector(".dv-selbar, [class*=selbar]");
  return { said, bar: bar && !t.hidden(bar) ? t.buttons(bar).map((b) => b.label) : null };
}
for (const [role, len] of [["working", 30], ["evidence", 30], ["working", 1000], ["working", 1010]]) {
  await scenario(`${len} characters selected in a ${role} document`, async (t) => {
    await docPage(t, role, len > 100);
    const r = await selectAndLook(t, "Repair cafés make", len);
    if (r.bar && r.bar.includes("Check against the corpus")) await t.click("Check against the corpus");
    return { ...r, length: r.said.trim().length, navs: t.navs };
  });
}

await scenario("leave out, together", async (t) => {
  await docPage(t, "evidence", false, {}, { together: 2 });
  const shown = (n) => t.view.querySelectorAll(`#block-${n} .dv-act button`).map((b) => [b.getAttribute("aria-label"), t.text(b)]);
  return { alone: shown(0), together: shown(1) };
});
await scenario("two languages", async (t) => {
  await docPage(t, "evidence", false, { reader: 6, languages: { two: ["en", "nl"], names: { en: "English", nl: "Dutch" }, shares: { en: 0.52, nl: 0.48 } } });
  t.answer(`PUT ${DOC}/language`, { keep: "en", left_out: 7, languages: { kept: "en" } });
  await t.click("Reading");
  const box = t.view.querySelector(".dv-languages");
  const before = t.text(box);
  await t.click("Keep only English", { within: box });
  return { before, put: t.calls.find((c) => c.method === "PUT"), after: t.text(t.view.querySelector(".dv-languages")), focus: t.focused(), toasts: t.toasts() };
});
await scenario("documents by role", async (t) => {
  t.state({ settings: {} });
  const D = (id, title) => ({ doc_id: id, title, file: `${id}.pdf`, kind: "pdf", ai_access: "cloud", added_at: "2026-11-01" });
  t.answer("GET /api/projects/Study", { search: null, passages: 30 });
  t.answer(/^GET \/api\/projects\/Study\/documents(\?.*)?$/, { documents: [D("d1", "Field notes"), D("d2", "Bourdieu, Distinction"), D("d3", "My chapter draft"), D("d4", "Survey report")] });
  t.answer(/^GET \/api\/projects\/Study\/document-roles/, { roles: { d2: "theory", d3: "working" }, nonscientific: [] });
  t.answer("GET /api/projects/Study/nonscientific-suggestions", { suggested: {} });
  t.answer("GET /api/projects/Study/map/documents?*", t.fail(404, "no answers yet"));
  await t.render("views/sources.js", "renderSources");
  await t.click("Role", { within: t.view.querySelector(".docs-group-by") });
  const groups = t.view.querySelectorAll(".doc-group").map((g) => ({ key: g.getAttribute("data-group"), text: t.text(g) }));
  return { groups, kept: localStorage.getItem("enlens.docs-group:Study"), calls: t.calls.map((c) => `${c.method} ${c.path}`) };
});

// triage views-rs (review B2): two presses, the newer one answered and drawn first; the older one's answer comes after: it must not put the screen
// or the keyboard at its card ("the keyboard goes where the latest press put it")
await scenario("older press answered after a newer one was drawn", async (t) => {
  const ps = (...moved) => RESULT([PX(moved.includes("p1") ? { verdict: null, user_verdict: "not_relevant", my_verdict: "not_relevant", changed: true, counted: false, reviewed: true } : {}), LONG_P(),
    PX({ passage_id: "p4", title: "Third report", ...(moved.includes("p4") ? { verdict: null, user_verdict: "not_relevant", my_verdict: "not_relevant", changed: true, counted: false, reviewed: true } : {}) })]);
  let now = ps();
  await result(t, () => now);
  const cardTop = (el) => (el.closest(".also-read") ? 900 : el.getAttribute("data-passage") === "p4" ? 700 : 300);
  t.layout((el) => (el.classList.contains("moved-ph") ? { top: 300, left: 0, width: 600, height: 40 }
    : el.classList.contains("ev") ? { top: cardTop(el), left: 0, width: 600, height: 200 }
    : el.classList.contains("judge") ? { top: cardTop(el) + 150, left: 0, width: 600, height: 30 } : null));
  const gates = {};
  t.answer("PUT /api/projects/Study/claims/c1/judgements/p1", () => new Promise((go) => { gates.p1 = () => { now = ps("p1", ...(now.parts[0].passages.some((x) => x.passage_id === "p4" && x.user_verdict) ? ["p4"] : [])); go({ moved: null }); }; }));
  t.answer("PUT /api/projects/Study/claims/c1/judgements/p4", () => new Promise((go) => { gates.p4 = () => { now = ps("p4", ...(now.parts[0].passages.some((x) => x.passage_id === "p1" && x.user_verdict) ? ["p1"] : [])); go({ moved: null }); }; }));
  await t.click("Not about this", { within: card(t, "p1") });
  await t.click("Not about this", { within: card(t, "p4") });
  gates.p4(); await t.settle(50);
  const scrollsBefore = t.scrolls.length;
  gates.p1(); await t.settle(50);
  const note = (id) => { const el = card(t, id); const n = el && el.querySelector(".ev-moved"); return n ? t.text(n) : null; };
  return { p4Note: note("p4"), p1Note: note("p1"), scrolledAfter: t.scrolls.slice(scrollsBefore).filter((s) => s.window && s.by && (s.by[1] !== 0)).length };
});
// triage views-rs (page batch 4): a comment typed and left while an earlier save of the same card is on its way is sent when that save answers
await scenario("comment left while an earlier save is on its way", async (t) => {
  let note = "";
  let now = () => RESULT([PX({ user_note: note, my_note: note }), LONG_P()]);
  await result(t, () => now());
  const sent = [], gates = [];
  t.answer("PUT /api/projects/Study/claims/c1/judgements/p1", (body) => new Promise((go) => { sent.push(body.note); gates.push(() => { note = body.note; go({ moved: null }); }); }));
  const box = () => card(t, "p1").querySelector('[data-hold^="comment:"]');
  await t.type(box(), "see page");
  box().dispatchEvent(new Event("blur", { bubbles: false })); box().blur();   // left: the first save is on its way
  await t.settle(20);
  await t.type(box(), "see page 4");
  box().dispatchEvent(new Event("blur", { bubbles: false })); box().blur();   // left again while the first save has not answered
  await t.settle(20);
  const whileFirst = [...sent];
  gates[0](); await t.settle(100);
  if (gates[1]) { gates[1](); await t.settle(100); }
  return { whileFirst, sent, kept: note, shown: box().value };
});
// guard: the card was drawn whole while the first save's re-read is on its way, then the page is left
await scenario("left comment, page left before the re-read answers", async (t) => {
  let note = "", p2v = null, holdGet = false;
  const getGates = [];
  const now = () => RESULT([PX({ user_note: note, my_note: note }), LONG_P(p2v ? { verdict: null, user_verdict: p2v, my_verdict: p2v, changed: true, counted: false, reviewed: true } : {})]);
  await result(t, () => holdGet ? new Promise((go) => getGates.push(() => go(now()))) : now());
  const sent = [], gates = [];
  t.answer("PUT /api/projects/Study/claims/c1/judgements/p1", (body) => new Promise((go) => { sent.push(body.note); gates.push(() => { note = body.note; go({ moved: null }); }); }));
  t.answer("PUT /api/projects/Study/claims/c1/judgements/p2", (body) => { p2v = body.verdict; return { moved: null }; });
  const box = () => card(t, "p1").querySelector('[data-hold^="comment:"]');
  await t.type(box(), "see page");
  box().dispatchEvent(new Event("blur", { bubbles: false })); box().blur();
  await t.settle(20);
  await t.type(box(), "see page 4");
  box().dispatchEvent(new Event("blur", { bubbles: false })); box().blur();
  await t.settle(20);
  holdGet = true;
  gates[0](); await t.settle(50);          // the first save answers: its re-read is on its way
  holdGet = false;
  await t.click("Not about this", { within: card(t, "p2") });   // drawn whole: p1's card is made again
  await t.settle(50);
  const before = [...sent], boxNow = box() ? box().value : null;
  t.cleanup(); t.view.remove();            // the page is left
  await t.settle(20);
  getGates.forEach((g) => g()); await t.settle(100);
  return { before, sent, boxNow, gets: getGates.length };
});
// a judgement pressed while a left comment waits: the re-send carries the verdict the re-read showed
await scenario("left comment, Agree pressed meanwhile", async (t) => {
  const srv = { verdict: null, note: "" };
  const now = () => RESULT([PX(srv.verdict ? { user_note: srv.note, my_note: srv.note, user_verdict: srv.verdict, my_verdict: srv.verdict, reviewed: true, judged_by: "you" } : { user_note: srv.note, my_note: srv.note }), LONG_P()]);
  await result(t, () => now());
  const bodies = [], gates = [];
  t.answer("PUT /api/projects/Study/claims/c1/judgements/p1", (body) => new Promise((go) => { bodies.push({ verdict: body.verdict, note: body.note }); gates.push(() => { srv.verdict = body.verdict; srv.note = body.note; go({ moved: null }); }); }));
  const box = () => card(t, "p1").querySelector('[data-hold^="comment:"]');
  await t.type(box(), "see page");
  box().dispatchEvent(new Event("blur", { bubbles: false })); box().blur();
  await t.settle(20);
  await t.type(box(), "see page 4");
  box().dispatchEvent(new Event("blur", { bubbles: false })); box().blur();
  await t.settle(20);
  await t.click("Agree", { within: card(t, "p1") });
  await t.settle(20);
  gates[0](); await t.settle(100);        // the comment's save answers (the Agree has not yet)
  for (let i = 1; i < gates.length; i++) { gates[i](); await t.settle(100); }
  return { bodies, server: srv };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    return run_views(PROBE, tmp_path_factory.mktemp("result"))


# ---- the result page -----------------------------------------------------------------------------------------
@needs_node
def test_a_judgement_is_saved_for_the_excerpt_with_the_strictness_shown(page):
    assert page["judged: the screen stays"]["put"] == {"verdict": "not_relevant", "note": "", "threshold": 0.6}


@needs_node
def test_after_a_judgement_moves_the_card_the_screen_stays_at_its_old_place(page):
    j = page["judged: the screen stays"]
    assert j["placeholder"] == "Moved to “not about this hypothesis” · Show it"
    assert [s["by"] for s in j["scrolled"] if "by" in s] == [[0, 0]]   # not the 600 px down to the card's new place
    assert j["cardNote"].startswith("Moved here, to the excerpts that are not about this: your judgement is now “Not about this”.")


@needs_node
def test_after_a_judgement_the_keyboard_goes_on_from_show_it(page):
    j = page["judged: the screen stays"]
    assert j["focus"]["label"] == "Show it"
    assert j["showIt"] == [{"into": {"tag": "article", "label": "Not about this: Repair report", "cls": j["showIt"][0]["into"]["cls"]},
                            "how": {"behavior": "smooth", "block": "center"}}]


@needs_node
def test_an_older_press_answered_after_a_newer_one_was_drawn_does_not_move_the_screen_to_its_card(page):
    """Triage views-rs (review B2, finding 3): the newest press decides where the screen and the keyboard are (the older press's note is not pinned here)."""
    j = page["older press answered after a newer one was drawn"]
    assert j["scrolledAfter"] == 0


@needs_node
def test_show_them_goes_to_each_excerpt_where_the_second_opinion_differs_judged_or_not(page):
    s = page["second opinion differs: Show them"]
    assert "judged 2 differently" in s["fact"] and "Show them" in s["fact"]
    # the judged one too ("Next to review" passes over it), then the other, then round again
    labels = [w[-1] if w else None for w in s["went"]]
    assert labels[0] and "Repair report" in labels[0]
    assert labels[1] and "Fifth report" in labels[1]
    assert labels[2] == labels[0]


@needs_node
def test_an_excerpt_you_chose_to_judge_says_awaiting_manual_review_and_why(page):
    a = page["awaiting manual review, chosen"]
    assert a["top"] == "Awaiting manual review you chose to judge it instead of the local model"
    assert any(h.startswith("Awaiting manual review: 1 excerpt\nYou chose to judge this one yourself rather than start the local model.")
               for h in a["heads"])


@needs_node
def test_an_excerpt_no_ai_may_read_says_awaiting_manual_review_with_its_documents_mark(page):
    a = page["awaiting manual review, no AI may read"]
    assert a["tops"] == ["Awaiting manual review its document is marked No AI",
                         "Awaiting manual review its document is marked Only a local AI, and no local model is chosen"]
    assert any(h.startswith("Awaiting manual review: 2 excerpts\nNo AI may read these") for h in a["heads"])


@needs_node
def test_a_part_with_excerpts_left_unread_does_not_say_every_one_was_read(page):
    got = {k: page[f"nothing more to choose: {k}"] for k in ("read", "stopped", "failed", "for the local model")}
    assert {k: v["read"] for k, v in got.items()} == {"read": True, "stopped": False, "failed": False, "for the local model": False}
    assert all(v["other"] for v in got.values())


@needs_node
def test_only_excerpts_that_no_ai_may_read_are_said_to_be_so(page):
    got = {k: page[f"they wait for you: {k}"] for k in ("no AI may read them", "the local model read them", "you chose to", "both")}
    assert got == {"no AI may read them": "1 excerpt from documents no AI may read waits for your judgement: the answer may change.",
                   "the local model read them": "1 excerpt waits for your judgement: the answer may change.",
                   "you chose to": "1 excerpt waits for your judgement: the answer may change.",
                   "both": "2 excerpts wait for your judgement: the answer may change."}


@needs_node
def test_judge_it_myself_comes_first_posts_to_judge_local_and_the_excerpt_then_waits_for_you(page):
    j = page["judge it myself"]
    labels = [b["label"] for b in j["before"]["buttons"]]
    assert labels[0] == "Judge it myself" and any(x.startswith("Start") for x in labels[1:])
    assert "It then waits for your judgement, marked Awaiting manual review" in j["before"]["text"]
    assert j["posts"] == [["/api/projects/Study/hypotheses/h1/judge-local", {}]]
    assert any("The excerpt waits for your judgement" in x for x in j["toasts"])
    assert j["panelAfter"] is False
    assert j["top"] == "Awaiting manual review you chose to judge it instead of the local model"


@needs_node
def test_more_shows_only_when_the_folded_card_leaves_text_out(page):
    m = page["more and less"]
    assert m["shortMore"] is False and m["shortDetails"] is True     # its ways into the document are under Details
    assert m["longFolded"].startswith("…") and m["longFolded"].endswith("more…")
    assert m["longWhole"].endswith("less") and m["longWhole"].count("Repair cafés bring neighbours together.") == 30
    assert m["links"] is True and m["focus"]["label"] == "Less context"
    assert m["folded"] == m["longFolded"]


# ---- a document's page ---------------------------------------------------------------------------------------
@needs_node
def test_a_selection_in_a_working_document_offers_check_against_the_corpus_and_goes_to_hypotheses(page):
    w = page["30 characters selected in a working document"]
    assert w["bar"][-1] == "Check against the corpus"
    assert w["navs"] == ["#/hypotheses?text=Repair%20caf%C3%A9s%20make%20repairing%20an&from=d1"]


@needs_node
def test_a_selection_in_an_evidence_document_does_not_offer_check_against_the_corpus(page):
    e = page["30 characters selected in a evidence document"]
    assert e["bar"] and "Highlight" in e["bar"] and "Check against the corpus" not in e["bar"]
    assert e["navs"] == []


@needs_node
def test_check_against_the_corpus_takes_a_selection_of_at_most_1000_characters(page):
    at = page["1000 characters selected in a working document"]
    assert at["length"] == 1000 and "Check against the corpus" in at["bar"]
    assert at["navs"][0].startswith("#/hypotheses?text=Repair") and at["navs"][0].endswith("&from=d1")
    over = page["1010 characters selected in a working document"]
    assert over["length"] > 1000 and "Highlight" in over["bar"] and "Check against the corpus" not in over["bar"]
    assert over["navs"] == []


@needs_node
def test_a_block_read_together_with_others_says_how_many_go_when_it_is_left_out(page):
    b = page["leave out, together"]
    assert b["together"] == [["Leave out 3 blocks: text", "Leave out 3 together"]]
    assert b["alone"] == [["Leave out: text", "Leave out"]]


@needs_node
def test_a_document_in_two_languages_offers_to_keep_one_and_says_which_counts(page):
    lang = page["two languages"]
    assert lang["before"].startswith("In two languages: English 52 %, Dutch 48 %.")
    assert lang["before"].endswith("Keep only English Keep only Dutch")
    assert lang["put"]["body"] == {"keep": "en"}
    assert lang["after"] == "Only the English counts: the Dutch is left out of searches, codes, themes and checks. Count both again"
    assert lang["focus"]["label"] == "Count both again"
    assert any("7 paragraphs left out" in x for x in lang["toasts"])


# ---- the Documents page --------------------------------------------------------------------------------------
@needs_node
def test_documents_grouped_by_role_show_evidence_theory_and_working_documents_apart(page):
    r = page["documents by role"]
    assert [(g["key"], g["text"].splitlines()[0]) for g in r["groups"]] == [
        ("evidence", "Evidence 2 documents"), ("theory", "Theory 1 document"), ("working", "Your working documents 1 document")]
    assert r["groups"][0]["text"].endswith("Field notes\nSurvey report")
    assert r["groups"][1]["text"].endswith("Bourdieu, Distinction") and r["groups"][2]["text"].endswith("My chapter draft")
    assert r["kept"] == "role"                                 # the choice is kept for the project


@needs_node
def test_a_comment_left_while_an_earlier_save_of_the_card_is_on_its_way_is_sent_when_that_save_answers(page):
    """Triage views-rs (page batch 4): the box was left, so the person expects the words saved; they stayed only as a draft (views/result.js, saveNote)."""
    j = page["comment left while an earlier save is on its way"]
    assert j["whileFirst"] == ["see page"]
    assert j["sent"] == ["see page", "see page 4"]
    assert j["kept"] == "see page 4"


@needs_node
def test_a_comment_left_while_an_earlier_save_is_on_its_way_is_not_sent_once_the_page_is_left(page):
    """Fails without `box.isConnected &&` (result.js saveNote re-send): p1 drawn whole by p2's save, page left, then the first save's re-read answers."""
    assert page["left comment, page left before the re-read answers"]["sent"] == ["see page"]

@needs_node
def test_a_left_comment_sent_later_does_not_take_back_a_judgement_pressed_meanwhile(page):
    """Fails at 57fca4d: the re-send carries the verdict of the re-read (none) after the Agree, so the app keeps no judgement."""
    assert page["left comment, Agree pressed meanwhile"]["server"] == {"verdict": "supports", "note": "see page 4"}
