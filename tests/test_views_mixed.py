"""The Mixed label on the pages (views/mixed.js): the chip and its box, the filter, whose label and decision it is, what each button
sends and Undo puts back, on a document's codes, a codebook's page and the bibliography; and a model of a document's codes in which
colleagues' words come in while a person works and the app's answers arrive in any order."""
from __future__ import annotations

import os

import pytest

from _views import needs_fast_check, needs_node, run_views
from _views_model import assert_long_ok, assert_ok, run_model, run_model_long

PIECE_INDEX = 4

COMMON = r"""
const ME = { id: "p1", me: true, name: "you", copy: false }, BEN = { id: "p2", me: false, name: "Ben", copy: false }, CAROL = { id: "p3", me: false, name: "Carol", copy: false };
const HERE = { id: null, me: false, name: null, copy: true }, BENS_COPY = { ...BEN, copy: true };
const says = (p, relevance, direction = "helps", via = null) => ({ ...p, relevance, direction, rejected: relevance === null, via });
const label = (o) => ({ passage_id: "p:1", source: "person", label_id: "l1", relevance: "main", direction: "helps", quote: "a quote", reason: "", location: "page 1", provisional: false,
  decision: null, decided_by: null, added_by: BEN, counts: true, mixed: null, note: null, ...o });
const profileOf = (items) => {
  const mixed = items.filter((x) => x.mixed).length;
  return { framework_title: "Repair", code_label: "code", directional: true, pass1: { done: true }, passages: 5, n_pages: 2, read_by_model: 0, mixed,
    codes: items.length ? [{ code: "X1", description: "Skills", share: 0.5, passages: items.filter((x) => x.counts).length, main: 1, mixed, pages: [1], positions: [10], items }] : [] };
};
async function codes(t, query = {}) {
  t.answer("GET /api/projects/Study/frameworks", { frameworks: [{ name: "repair", title: "Repair" }] });
  t.answer("GET /api/projects/Study/profile/plan?*", { passages: 5, with_candidates: 5, already_read: 5, to_read: 0, run: {} });
  t.answer(/^GET \/api\/projects\/Study\/search/, { lines: [] });
  const m = await t.module("views/doc-codes.js");
  const ctx = { query: { code: "X1", ...query }, docBase: "/api/projects/Study/documents/d1", base: "/api/projects/Study", keepUrl() {}, project: "Study", watchers: [], docId: "d1",
    jumpTo() {}, paint() {}, framework: "repair", tab: "codes" };
  const panel = m.codesPanel(ctx);
  document.getElementById("view").appendChild(panel.el);
  t.view = panel.el;
  await t.settle(50);
  return panel;
}
const PUT = "PUT /api/projects/Study/labels/l1";
"""

PROBE = COMMON + r"""
await scenario("the box", async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/documents/d1/profile?*", profileOf([label({ added_by: ME, mixed: [says(ME, "main"), says(BEN, "mentioned", "mixed"), says(CAROL, null, null, "Ben"), says(HERE, "main", "not_stated")] })]));
  await codes(t);
  const chip = document.querySelector(".mixed-mark"), pop = document.querySelector(".mixed-wrap .pop");
  const out = { tag: chip.tagName, word: t.text(chip), icon: !!chip.querySelector("svg"), closed: pop.hidden };
  chip.focus(); out.focus = !pop.hidden;
  out.lines = pop.querySelectorAll(".mixed-voice").map((x) => t.text(x)); out.settle = t.text(pop.querySelector(".mixed-settle"));
  await t.press("Escape", chip); out.escape = pop.hidden;
  chip.dispatchEvent(new Event("mouseenter")); out.hover = !pop.hidden; chip.dispatchEvent(new Event("mouseleave")); out.away = pop.hidden;
  await t.click(chip); chip.dispatchEvent(new Event("mouseleave")); out.pinned = !pop.hidden;
  return out;
});
const CASES = {
  mine: { added_by: ME }, bens: { reason: "In passing." }, "no name": { added_by: HERE }, "bens copy": { added_by: BENS_COPY },
  agreed: { decision: "accept", decided_by: ME, chosen_by: BEN }, "agreed before he changed it": { decision: "accept", decided_by: ME, chosen_by: ME }, "carol agreed": { decision: "accept", decided_by: CAROL },
  rejected: { decision: "reject", decided_by: ME, counts: false, mixed: [says(ME, null), says(BEN, "main")] },
  "carol rejected": { decision: "reject", decided_by: CAROL, counts: false, mixed: [says(BEN, "main"), says(CAROL, null)] },
  "of the AI, ben changed": { source: "model", added_by: null, decision: "change", decided_by: BEN, confidence: 0.8, note: "Half of it." },
};
for (const [name, o] of Object.entries(CASES)) await scenario(`whose: ${name}`, async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/documents/d1/profile?*", profileOf([label(o)]));
  t.answer(PUT, {});
  await codes(t);
  const li = document.querySelector(".dv-item"), buttons = t.buttons(li.querySelector(".dv-decide")).map((x) => x.label).filter((x) => !/^(Save the change|Wrong code|Change how)/.test(x));
  return { chips: li.querySelectorAll(".chips > .chip").map((x) => t.text(x)), buttons, folds: li.querySelectorAll("summary").map((x) => t.text(x)), text: t.text(li), sum: t.text(document.querySelector(".dv-sum")) };
});
const UNDO = {
  "change mine": [{ added_by: ME }, "change"], "change bens": [{}, "change"], "change one without a name": [{ added_by: HERE }, "change"],
  "change bens after agreeing": [{ decision: "accept", decided_by: ME }, "change"], "change bens that carol agreed with": [{ decision: "accept", decided_by: CAROL }, "change"],
  "reject bens after agreeing before he changed it": [{ decision: "accept", decided_by: ME, chosen_by: ME }, "Reject"],
  "change bens after rejecting": [{ decision: "reject", decided_by: ME, counts: false, mixed: [says(ME, null), says(BEN, "main")] }, "change"],
  "reject bens": [{}, "Reject"], "reject bens after agreeing": [{ decision: "accept", decided_by: ME }, "Reject"], "remove mine": [{ added_by: ME }, "Remove my label"],
  "clear a rejection": [{ decision: "reject", decided_by: ME, counts: false, mixed: [says(ME, null), says(BEN, "main")] }, "You rejected it"],
};
for (const [name, [o, act]] of Object.entries(UNDO)) await scenario(`undo: ${name}`, async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/documents/d1/profile?*", profileOf([label(o)]));
  t.answer(PUT, {});
  await codes(t);
  const li = document.querySelector(".dv-item");
  if (act === "change") { li.querySelector(".judge-diff").open = true; await t.click(li.querySelector("input[value=mentioned]")); await t.click("Save the change", { within: li }); }
  else await t.click(act, { within: li });
  await t.click("Undo");
  return t.calls.filter((c) => c.method === "PUT").map((c) => [c.body.decision, c.body.relevance, c.body.direction].filter((x) => x !== undefined));
});
await scenario("the box closes", async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/documents/d1/profile?*", profileOf([label({ mixed: [says(ME, null), says(BEN, "main")] })]));
  await codes(t);
  const chip = document.querySelector(".mixed-mark"), pop = document.querySelector(".mixed-wrap .pop"), out = {};
  const tap = (el) => el.dispatchEvent(new Event("pointerup", { bubbles: true }));
  chip.dispatchEvent(new Event("mouseenter")); await t.press("Escape", document.body); out.pointed = pop.hidden;
  await t.click(chip); tap(pop); tap(chip); out.stays = !pop.hidden;
  await t.press("Escape", document.querySelector(".dv-decide button")); out.escape = pop.hidden;
  await t.click(chip); out.again = !pop.hidden; tap(document.querySelector(".dv-quote")); out.elsewhere = pop.hidden;
  await t.click(chip); out.once = !pop.hidden;
  return out;
});
for (const [name, top, bar] of [["room below", 100, 0], ["room above", 300, 0], ["under the page's bar", 300, 230], ["no room", 40, 0]]) await scenario(`the box in a panel that scrolls: ${name}`, async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/documents/d1/profile?*", profileOf([label({ mixed: [says(ME, null), says(BEN, "main")] })]));
  await codes(t);
  const chip = document.querySelector(".mixed-mark"), pop = document.querySelector(".mixed-wrap .pop"), panel = document.createElement("div"), was = getComputedStyle, out = {};
  panel.className = "dv-panel-box"; document.getElementById("view").append(panel); panel.append(t.view);
  const head = document.createElement("div"); head.className = "topbar"; document.body.append(head);
  globalThis.getComputedStyle = (el) => ({ ...was(el), overflowY: el === panel ? "auto" : "visible" });
  const at = (el, y, height) => { el._rect = { left: 10, width: 200, top: y, height }; };
  at(panel, 0, name === "no room" ? 120 : 340); at(head, 0, bar); t.layout((el) => (el === document.documentElement ? { top: 0, left: 0, width: 390, height: 800, clientWidth: 390, clientHeight: 800 } : null)); at(chip, top, 20); at(pop, top + 26, 100); panel.scrollTop = 0;
  try {
    chip.focus(); out.above = pop.classList.contains("pop-above"); out.still = panel.scrollTop;
    await t.click(chip); out.scrolled = panel.scrollTop;
    await t.press("Escape", chip); out.after = pop.classList.contains("pop-above") && !pop.hidden;
  } finally { globalThis.getComputedStyle = was; }
  return out;
});
await scenario("a label that went elsewhere", async (t) => {
  t.state({ settings: {} });
  let name = "l1";
  t.answer("GET /api/projects/Study/documents/d1/profile?*", () => { const p = profileOf([label({ label_id: name })]); if (name === "l2") p.codes[0].code = "X9"; return p; });
  t.answer(PUT, () => t.fail(404, "Not found: l1"));
  await codes(t);
  name = "l2";
  await t.click("Agree");
  return { now: document.querySelectorAll("[data-lid]").map((x) => x.dataset.lid), words: t.text(document.body) };
});
await scenario("a colleague's work came in", async (t) => {
  t.state({ settings: {} });
  let name = "l1";
  t.answer("GET /api/projects/Study/documents/d1/profile?*", () => profileOf([label({ label_id: name })]));
  await codes(t);
  name = "l2"; window.dispatchEvent(new CustomEvent("enlens-sync-news", { detail: {} })); await t.settle(50);
  return document.querySelectorAll("[data-lid]").map((x) => x.dataset.lid);
});
await scenario("no keyword pass", async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/documents/d1/profile?*", { ...profileOf([label({ quote: "bens" })]), pass1: { done: false } });
  await codes(t);
  return { items: t.view.querySelectorAll(".dv-item .dv-quote").map((x) => t.text(x)), words: t.text(t.view) };
});
await scenario("the filter", async (t) => {
  t.state({ settings: {} });
  let mixed = true;
  t.answer("GET /api/projects/Study/documents/d1/profile?*", () => profileOf([label({ label_id: "l0", quote: "plain" }), label({ quote: "both", mixed: mixed ? [says(ME, null), says(BEN, "main")] : null })]));
  const panel = await codes(t);
  const items = () => t.view.querySelectorAll(".dv-item .dv-quote").map((x) => t.text(x));
  const out = { words: t.view.querySelectorAll(".mixed-filter button").map((x) => t.text(x)), all: items() };
  await t.click(t.view.querySelector(".mixed-filter [data-value=mixed]"));
  out.mixed = items(); out.focused = document.activeElement.dataset.value; out.on = panel.mixedOnly();
  mixed = false; await panel.live();                     // settled meanwhile: the filter goes, and every label is there again
  out.after = items(); out.filter = !!t.view.querySelector(".mixed-filter"); out.off = panel.mixedOnly();
  return out;
});
await scenario("a link to the Mixed labels", async (t) => {
  t.state({ settings: {} });
  t.answer("GET /api/projects/Study/documents/d1/profile?*", profileOf([label({ quote: "plain" }), label({ quote: "both", mixed: [says(ME, null), says(BEN, "main")] })]));
  await codes(t, { code: undefined, mixed: "1" });
  return t.view.querySelectorAll(".dv-item .dv-quote").map((x) => t.text(x));
});
await scenario("a codebook's page", async (t) => {
  let answer = { count: 2, directional: true, items: [
    { label_id: "l1", code: "X1", doc_id: "d 1", title: "Mending together", location: "page 2", quote: "a quote", text: null, counts: false, mixed: [says(ME, null), says(BEN, "main")] },
    { label_id: "l2", code: "X2", doc_id: "d2", title: "Costs", location: "", quote: null, text: "The passage", counts: true, mixed: [says(BEN, "main"), says(CAROL, "main", "hinders")] }] };
  t.answer("GET /api/projects/Study/codebooks/repair/mixed", () => answer);
  const m = await t.module("views/mixed.js"), body = document.createElement("div"), view = document.getElementById("view");
  const x = m.codebookMixed({ project: "Study", name: "repair", codes: () => [{ code: "X1", description: "Skills" }, { code: "X2", description: "Costs" }, { code: "X3", description: "" }], body });
  view.append(x.el, body); await x.load();
  const out = { words: view.querySelectorAll(".mixed-filter button").map((b) => t.text(b)), before: body.hidden };
  await t.click(view.querySelector("[data-value=mixed]"));
  Object.assign(out, { during: body.hidden, codes: view.querySelectorAll("h2").map((b) => t.text(b)), links: view.querySelectorAll("li a").map((a) => a.getAttribute("href")), who: view.querySelectorAll(".cb-mixed-who").map((b) => t.text(b)),
    not: t.text(view).includes("It does not count in this copy.") });
  answer = { count: 0, items: [] }; await x.load();
  out.none = [body.hidden, !!view.querySelector(".mixed-filter")];
  return out;
});
await scenario("the bibliography", async (t) => {
  t.state({ settings: {} });
  const W = (key) => ({ key, title: `Work ${key}`, authors: "A", cite: "A 2020", type: "article", notices: [] }), D = (id) => ({ doc_id: id, title: `Doc ${id}`, file: `${id}.pdf` });
  const row = (k, o) => ({ work: W(k), doc: D(k), status: "confirmed", method: "title", score: 1, by: null, mixed: null, ...o });
  const vs = [{ ...ME, same: false, via: null }, { ...BEN, same: true, via: null }];
  const linked = [row("auto", { status: "auto", method: "doi" }), row("mine", { by: ME, method: "person" }), row("bens", { by: BEN }), row("old", { by: HERE }), row("copy", { by: BENS_COPY })];
  t.answer("GET /api/projects/Study/bibliography", { bibliography: { kind: "file", name: "r.ris", pulled_at: "2026-11-18T10:00:00Z" }, counts: { works: 6, to_find: 0, linked: 5, confirm: 0, not_in: 0, mixed: 1 },
    to_find: [], linked, confirm: [], not_in: [], mixed: [row("both", { status: "rejected", by: ME, mixed: vs })], retractions: {}, ai_access: { chosen: true, default: "cloud" } });
  t.answer("PUT /api/projects/Study/bibliography/links", () => ({ bibliography: { kind: "file", name: "r.ris", pulled_at: "2026-11-18T10:00:00Z" }, counts: { works: 6, linked: 5 }, to_find: [], linked, confirm: [], not_in: [], mixed: [], retractions: {}, ai_access: {} }));
  await t.render("views/bibliography.js", "renderBibliography");
  const rows = () => t.view.querySelectorAll(".bib-table tbody tr").map((r) => [t.text(r.querySelector(".bib-how")), t.buttons(r.querySelector(".actions")).map((b) => b.label.replace(/ .*(Work|Doc).*/, ""))]);
  const out = { linked: rows() };
  for (const k of ["auto", "mine", "bens", "old"]) { await t.click(`Unlink Work ${k} from Doc ${k}`); await t.click("Undo"); }
  out.sent = t.calls.filter((c) => c.method === "PUT").map((c) => [c.body.item_key, c.body.decision]);
  return out;
});
await scenario("the bibliography's Mixed list", async (t) => {
  t.state({ settings: {} });
  const row = { work: { key: "w", title: "Work", authors: "A", cite: "A 2020", type: "article", notices: [] }, doc: { doc_id: "d", title: "Doc", file: "d.pdf" }, status: "rejected", method: "title", by: ME,
    mixed: [{ ...ME, same: false, via: null }, { ...BEN, same: true, via: "Carol" }] };
  t.answer("GET /api/projects/Study/bibliography", { bibliography: { kind: "file", name: "r.ris", pulled_at: "2026-11-18T10:00:00Z" }, counts: { works: 1, to_find: 1, linked: 0, confirm: 0, not_in: 0, mixed: 1 },
    to_find: [], linked: [], confirm: [], not_in: [], mixed: [row], retractions: {}, ai_access: { chosen: true, default: "cloud" } });
  await t.render("views/bibliography.js", "renderBibliography");
  await t.click(t.view.querySelector(".bib-lists [data-value=mixed]"));
  t.view.querySelector(".mixed-mark").focus();
  return { how: t.text(t.view.querySelector(".bib-how")), buttons: t.view.querySelectorAll(".actions button").map((b) => t.text(b)) };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    return run_views(PROBE, tmp_path_factory.mktemp("mixed"))


@needs_node
def test_the_box_says_who_chose_what_and_opens_by_focus_hover_and_click(page):
    r = page["the box"]
    assert (r["tag"], r["word"], r["icon"]) == ("BUTTON", "Mixed", True)
    assert r["lines"] == ["You: main topic, helps", "Ben: mentioned, helps and hinders", "Carol: not this code · via Ben’s file", "In this copy: main topic"]
    assert r["settle"].startswith("It stays Mixed until everybody says the same")
    assert [r[k] for k in ("closed", "focus", "escape", "hover", "away", "pinned")] == [True] * 6, r


@needs_node
def test_the_box_closes_by_escape_and_by_a_tap_beside_it_wherever_the_focus_is(page):
    r = page["the box closes"]
    assert r == dict.fromkeys(("pointed", "stays", "escape", "again", "elsewhere", "once"), True)


@needs_node
def test_the_box_is_whole_in_a_panel_that_scrolls(page):
    """It opens above the mark where the panel's lower edge would cut it off, or, once the mark is pressed, is scrolled into view."""
    def of(name):
        r = page[f"the box in a panel that scrolls: {name}"]
        return r["above"], r["still"], r["scrolled"], r["after"]
    assert of("room below") == (False, 0, 0, False)
    assert of("room above") == (True, 0, 0, False)
    assert of("under the page's bar") == (False, 0, 90, False)
    assert of("no room") == (False, 0, 50, False)


@needs_node
def test_a_label_that_a_colleagues_change_moved_is_drawn_where_it_is_now(page):
    r = page["a label that went elsewhere"]
    assert r["now"] == ["l2"] and "the codebook or the document has changed" in r["words"] and "Not found" not in r["words"]
    assert page["a colleague's work came in"] == ["l2"]


@needs_node
def test_peoples_labels_are_shown_before_any_keyword_is_looked_for(page):
    r = page["no keyword pass"]
    assert r["items"] == ["bens"] and "Find the codes by keywords" in r["words"] and "No codes found yet" not in r["words"]


@needs_node
@pytest.mark.parametrize("name, chips, buttons, says", [
    ("mine", ["added by you"], ["Remove my label"], "Your note: added by you"),
    ("bens", ["added by Ben"], ["Agree", "Reject", "Another code here"], "Ben’s note: In passing."),
    ("no name", ["added in this copy"], ["Agree", "Reject", "Another code here"], ""),
    ("bens copy", ["added in Ben’s copy"], ["Agree", "Reject", "Another code here"], ""),
    ("agreed", ["added by Ben", "you agree"], ["You agree", "Reject", "Another code here"], ""),
    ("agreed before he changed it", ["added by Ben", "you: main topic, helps"], ["You agreed", "Reject", "Another code here"], ""),
    ("carol agreed", ["added by Ben", "Carol agrees"], ["Agree", "Reject", "Another code here"], ""),
    ("rejected", ["added by Ben", "rejected by you"], ["Agree", "You rejected it", "Another code here"], ""),
    ("carol rejected", ["added by Ben", "rejected by Carol"], ["Agree", "Reject", "Another code here"], ""),
    ("of the AI, ben changed", ["labelled by the AI", "changed by Ben"], ["Agree", "Reject", "Another code here"], "Ben’s note: Half of it."),
])
def test_a_label_says_whose_it_is_and_offers_what_is_yours_to_do(page, name, chips, buttons, says):
    r = page[f"whose: {name}"]
    assert [c for c in r["chips"] if c not in ("main topic", "helps")] == chips, r
    assert r["buttons"] == buttons and "Change how it applies" in r["folds"] and says in r["text"], r
    assert r["sum"].startswith("No code" if "rejected" in name else "1 code"), r


@needs_node
@pytest.mark.parametrize("name, sent", [
    ("change mine", [["change", "main", "helps"]]), ("change bens", [["reject"]]), ("change one without a name", [["change", "main", "helps"]]),
    ("change bens after agreeing", [["reject"], ["accept"]]), ("change bens that carol agreed with", [["reject"]]),
    ("change bens after rejecting", [["reject"], ["reject"]]), ("reject bens", [["clear"]]), ("reject bens after agreeing", [["accept"]]),
    ("reject bens after agreeing before he changed it", [["change", "main", "helps"]]),
    ("remove mine", [["clear"]]), ("clear a rejection", [["reject"]])])
def test_undo_puts_back_what_you_had_said_and_nobody_elses(page, name, sent):
    """(What these do to the label: `test_hunt3_mixed.py`, test_undo_of_a_change_…)"""
    assert page[f"undo: {name}"][1:] == sent


@needs_node
def test_the_filter_shows_the_mixed_labels_and_goes_when_there_is_none(page):
    r = page["the filter"]
    assert r["words"] == ["All labels 2", "Mixed 1"] and r["all"] == ["plain", "both"] and r["mixed"] == ["both"]
    assert r["focused"] == "mixed" and r["on"] and not r["off"] and not r["filter"] and r["after"] == ["plain", "both"], r
    assert page["a link to the Mixed labels"] == ["both"]


@needs_node
def test_a_codebooks_page_lists_its_mixed_labels_with_a_link_to_each(page):
    r = page["a codebook's page"]
    assert r["words"] == ["All codes 3", "Mixed 2"] and (r["before"], r["during"], r["none"]) == (False, True, [False, False])
    assert r["codes"] == ["X1 Skills", "X2 Costs"] and r["not"]
    assert r["links"][0] == "#/doc/d%201?tab=codes&framework=repair&code=X1&mixed=1"
    assert r["who"] == ["You: not this code · Ben: main topic, helps", "Ben: main topic, helps · Carol: main topic, hinders"]


@needs_node
def test_the_bibliography_says_who_decided_and_clears_only_yours(page):
    r = page["the bibliography"]
    assert [x[0] for x in r["linked"]] == ["Same DOI", "You linked it", "Ben confirmed it", "Confirmed in this copy", "Confirmed in Ben’s copy"]
    assert [x[1] for x in r["linked"]] == [["Unlink"], ["Unlink", "Clear"], ["Unlink"], ["Unlink", "Clear"], ["Unlink"]]
    assert r["sent"] == [["auto", "different"], ["auto", "clear"], ["mine", "different"], ["mine", "same"], ["bens", "different"], ["bens", "clear"],
                         ["old", "different"], ["old", "same"]]
    m = page["the bibliography's Mixed list"]
    assert m["how"].startswith("You rejected it Mixed You: not the same work Ben: the same work · via Carol’s file"), m
    assert m["buttons"] == ["Same work", "Clear my decision"], m


# ---- the model: a document's codes ------------------------------------------------------------------------------------------
PIECE = COMMON + r"""
// Two labels Ben added; what I said of each is null, "accept", "reject" or a choice {rel}; Carol's word comes and changes
const server = {
  labels: [],
  reset() { this.labels = ["l1", "l2"].map((id) => ({ id, ben: "main", carol: null, mine: null })); },
  settle() {},
  words(l) { return [l.mine === null ? undefined : l.mine === "accept" ? l.ben : l.mine === "reject" ? null : l.mine.rel, l.ben, l.carol === null ? undefined : l.carol].filter((x) => x !== undefined); },
  mixed(l) { return new Set(this.words(l)).size > 1; },
  put(id, body) {
    const l = this.labels.find((x) => x.id === id), own = l.mine && l.mine.rel;
    if (body.decision === "change") l.mine = { rel: body.relevance };
    else if (body.decision === "reject") l.mine = own ? null : "reject";
    else if (body.decision === "accept") l.mine = own ? l.mine : "accept";
    else if (!own) l.mine = null;
  },
  profile() {
    return profileOf(this.labels.filter((l) => l.mine !== "reject" || this.mixed(l)).map((l) => {
      const own = l.mine && l.mine.rel, vs = [];
      if (l.mine) vs.push(says(ME, own || (l.mine === "accept" ? l.ben : null)));
      vs.push(says(BEN, l.ben)); if (l.carol) vs.push(says(CAROL, l.carol));
      return label({ label_id: l.id, quote: l.id, relevance: own || l.ben, added_by: own ? ME : BEN, decision: own ? null : l.mine, decided_by: own || !l.mine ? null : ME, counts: l.mine !== "reject", mixed: this.mixed(l) ? vs : null });
    }));
  },
};
const row = (w, id) => w.view.querySelector(`[data-lid="${id}"]`);
const said = (x) => JSON.stringify(x);
const idle = (w) => !w.t.calls.some((c) => c.done === null);
Object.assign(C, {
  press: (id, name) => cmd("press", [id, name], (w) => idle(w) && !!row(w, id) && !!w.t.find(name, { within: row(w, id) }), async (w) => {
    w.model.before = { id, mine: server.labels.find((l) => l.id === id).mine, clean: true };
    await w.t.click(name, { within: row(w, id) });
  }),
  change: (id, rel) => cmd("change", [id, rel], (w) => idle(w) && !!row(w, id), async (w) => {
    w.model.before = { id, mine: server.labels.find((l) => l.id === id).mine, clean: true };
    row(w, id).querySelector(".judge-diff").open = true;
    await w.t.click(row(w, id).querySelector(`input[value=${rel}]`)); await w.t.click("Save the change", { within: row(w, id) });
  }),
  undo: () => cmd("undo", [], (w) => idle(w) && !!w.model.before && !!w.t.find("Undo"), async (w) => { w.model.want = { ...w.model.before, from: w.t.calls.length }; w.model.before = null; await w.t.click("Undo"); }),
  carol: (id, rel) => cmd("carol", [id, rel], () => true, async (w) => { server.labels.find((l) => l.id === id).carol = rel; w.panel.live(); await w.t.settle(0); }),
  filter: (on) => cmd("filter", [on], (w) => !!w.view.querySelector(".mixed-filter"), async (w) => { await w.t.click(w.view.querySelector(`.mixed-filter [data-value=${on ? "mixed" : "all"}]`)); }),
});
const PIECE = {
  name: "mixed", index: PIECE_INDEX, failable: /^PUT \/api\/projects\/Study\/labels/, failMax: 0,
  own: /^PUT \/api\/projects/, keys: /^enlens\.mixed/, poll: /^GET \/api\/jobs/, settings: {}, server,
  worldArb: () => FC.record({}),
  async setup(t) { server.reset(); t.state({ settings: {} }); },
  async render(t, w) {
    // an answer is what the app held when the question reached it, however late it arrives
    t.answer(/^GET \/api\/projects\/Study\/documents\/d1\/profile/, (b, p, m, call) => call.held || server.profile());
    t.answer(/^PUT \/api\/projects\/Study\/labels/, (body, path) => { server.put(path.split("/").pop(), body); return {}; });
    w.panel = await codes(t);
  },
  onSend(w, c) { if (/\/profile\?/.test(c.path) && c.method === "GET") c.held = server.profile(); },
  arbs() {
    const id = FC.constantFrom("l1", "l2");
    return [[6, FC.constant(C.release())], [3, FC.constantFrom(...TICKS).map((ms) => C.tick(ms))], [2, FC.constant(C.quiet())],
      [8, FC.tuple(id, FC.constantFrom("Agree", "You agree", "Reject", "You rejected it", "Remove my label")).map(([a, b]) => C.press(a, b))],
      [5, FC.tuple(id, FC.constantFrom("main", "mentioned")).map(([a, b]) => C.change(a, b))], [4, FC.constant(C.undo())],
      [5, FC.tuple(id, FC.constantFrom("main", "mentioned")).map(([a, b]) => C.carol(a, b))], [3, FC.boolean().map((x) => C.filter(x))]];
  },
  motifs() {
    const id = FC.constantFrom("l1", "l2"), act = (i) => FC.oneof(FC.constantFrom("Agree", "Reject").map((n) => C.press(i, n)), FC.constantFrom("main", "mentioned").map((r) => C.change(i, r)));
    return [
      // say something, say something else, and undo it
      [10, id.chain((i) => FC.tuple(act(i), act(i)).map(([a, b]) => [a, C.quiet(), b, C.quiet(), C.undo(), C.quiet()]))],
      // Carol's word comes twice, and the answers let through either way round
      [8, id.map((i) => [C.carol(i, "mentioned"), C.carol(i, "main"), C.release(), C.release()])],
      [4, id.map((i) => [C.carol(i, "mentioned"), C.quiet(), C.filter(true), C.press(i, "Reject"), C.quiet(), C.carol(i, "main"), C.quiet()])]];
  },
  always: [],
  quiet: [
    { code: "M1", words: "the labels, the chips and the filter's number are the app's", check(w) {
      const p = server.profile(), items = p.codes.flatMap((c) => c.items), only = w.panel.mixedOnly();
      if (only && !p.mixed) return "the filter is on with nothing Mixed";
      const want = items.filter((x) => !only || x.mixed).map((x) => [x.label_id, !!x.mixed]), got = w.view.querySelectorAll("[data-lid]").map((x) => [x.dataset.lid, !!x.querySelector(".mixed-mark")]);
      if (said(want) !== said(got)) return `shown ${said(got)}, the app has ${said(want)}`;
      const f = w.view.querySelector(".mixed-filter"), n = f ? Number(f.querySelector("[data-value=mixed] .count").textContent) : 0;
      return n === p.mixed ? null : `the filter counts ${n}, the app ${p.mixed}`;
    } },
    { code: "M2", words: "Remove is offered on your own label only", check(w) {
      for (const l of server.labels) { const r = row(w, l.id); if (r && !!w.t.find("Remove my label", { within: r }) !== !!(l.mine && l.mine.rel)) return `${l.id}: ${said(l.mine)}`; }
      return null;
    } },
    { code: "M3", words: "Undo puts back what you had said", check(w) {
      const u = w.model.want; w.model.want = null;
      if (!u || w.t.calls.slice(u.from).some((c) => c.failed && c.method === "PUT")) return null;   // (an undo that did not reach the app changed nothing)
      const now = server.labels.find((l) => l.id === u.id).mine;
      return said(now) === said(u.mine) ? null : `${u.id}: ${said(now)}, before it ${said(u.mine)}`;
    } },
  ],
  shapeMins: { overtaken: 5 },
};
const REGRESSIONS = [];
"""


@needs_node
@needs_fast_check
def test_the_codes_show_what_people_said_whatever_order_the_answers_come_in(tmp_path):
    assert_ok(run_model(PIECE, tmp_path, index=PIECE_INDEX)["model"])


@pytest.mark.random
@pytest.mark.heavy
@pytest.mark.skipif(os.environ.get("ENLENS_LONG_RANDOM") != "1", reason="the long random run of the nightly (ENLENS_LONG_RANDOM=1)")
@needs_node
@needs_fast_check
def test_mixed_long_random_run(tmp_path):
    assert_long_ok(run_model_long(PIECE, tmp_path, index=PIECE_INDEX))
