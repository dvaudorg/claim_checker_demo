"""Hunt phase 2, the page, part A: three suspicions of the triage paper that no model test found (hypotheses.js and
sources.js). Each test asserts what a person should see; the views run in Node under the fake DOM of tests/_views.py."""
from __future__ import annotations

import pytest

from _views import needs_node, run_views

PROBE = r"""
// ---- the Hypotheses page, as the app answers it -------------------------------------------------------------------
const FW = { frameworks: [{ name: "sdg", title: "SDG targets", label: "target" }], passages: 40, search: null };
const mounted = async (t, extra = () => {}) => {
  t.state({ settings: { backend: "claude_code", threshold: 0.6 } });
  t.answer("GET /api/projects/Study", FW);
  t.answer("GET /api/projects/Study/documents", { documents: [{ doc_id: "d1", title: "Report", ai_access: "cloud" }] });
  t.answer("GET /api/projects/Study/hypotheses?*", { hypotheses: [], counts: {} });
  t.answer("GET /api/jobs", { jobs: [] });
  t.answer("GET /api/projects/Study/hypotheses/similar", {});
  t.answer("POST /api/projects/Study/hypotheses/similar", {});
  t.answer("GET /api/projects/Study/suggest?*", { codes: [] });
  t.answer("GET /api/projects/Study/frameworks/sdg", { framework: { label: "target", items: [{ code: "T1", description: "first" }, { code: "T2", description: "second" }] } });
  extra();
  await t.render("views/hypotheses.js", "renderHypotheses", [], {});
};
const draftNow = () => JSON.parse(sessionStorage.getItem("enlens.draft") || "null");

// suspicion 1: the code picker, answered after the person left the page
await scenario("code picker answered after leaving", async (t) => {
  await mounted(t);
  const view = t.view;
  view.querySelector(".code-btn").click();
  await t.settle(50);
  const open = !!t.dialog();
  // the person goes back (the router's cleanup, then the page is replaced); the modal dialog is still open
  t.cleanup(); t.cleanup = null; view.remove();
  const own = { text: "Words typed on the page the person went to", framework: "sdg", code: "", codeDesc: "" };
  sessionStorage.setItem("enlens.draft", JSON.stringify(own));
  const before = t.calls.length;
  document.querySelector(".picker-item").click();
  await t.settle(1000);
  return { open, draft: draftNow(), own, asked: t.calls.slice(before).map((c) => `${c.method} ${c.path}`) };
});

// suspicion 2: a check still running when the page is opened again (after a reload), for the text in the box
await scenario("check picked up again blocks Check for its text", async (t) => {
  const text = "Repair cafes build community ties";
  sessionStorage.setItem("enlens.activeCheck", JSON.stringify("j1"));
  sessionStorage.setItem("enlens.draft", JSON.stringify({ text, framework: "sdg", code: "", codeDesc: "" }));
  await mounted(t, () => {
    t.answer("GET /api/jobs/j1", { id: "j1", project: "Study", kind: "check", state: "running", title: text, progress: {}, seconds: 3 });
  });
  const run = t.view.querySelector(".hyp-actions .btn-primary");
  return { disabled: !!run.disabled, counter: t.text(t.view.querySelector(".hyp-counter")) };
});

// ---- the Documents page ---------------------------------------------------------------------------------------------
// suspicion 3: the marks (roles) of a read of the documents that turns out stale are still written
await scenario("stale read of the documents writes no marks", async (t) => {
  t.state({ settings: { backend: "claude_code", threshold: 0.6 } });
  const docs = ["d1", "d2", "d3"].map((id, i) => ({ doc_id: id, title: "Doc " + id, file: id + ".pdf", kind: "pdf", pages: 3, ai_access: i === 0 ? "none" : "local", added_at: "2026-11-01T10:00:00+00:00" }));
  const held = [];          // the reads of the roles while held: [resolve, body]
  let hold = false;
  const PA = { default: "cloud", chosen: true };
  t.answer(/.*/, {});
  t.answer("GET /api/projects/Study", { search: null, passages: 30, ai_access: PA });
  t.answer("GET /api/projects/Study/documents", () => ({ documents: docs.map((d) => ({ ...d })), ai_access: PA }));
  t.answer("GET /api/projects/Study/map/documents?*", t.fail(404, "no answers yet"));
  t.answer("GET /api/projects/Study/nonscientific-suggestions", { suggested: {} });
  t.answer("GET /api/projects/Study/document-roles", () => (hold ? new Promise((res) => held.push(res)) : { roles: {}, nonscientific: [] }));
  t.answer("GET /api/jobs", { jobs: [] });
  t.answer("PUT /api/projects/Study/documents/ai-access", t.fail(500, "database is locked"));
  await t.render("views/sources.js", "renderSources", [], {});
  await t.settle(50);
  const rowOf = (id) => t.view.querySelectorAll(".doc-list > li").find((r) => { const k = r.querySelector(".doc-tick"); return k && k.getAttribute("aria-label") === "Select Doc " + id; });
  const tighten = async (id) => {
    const row = rowOf(id);
    const open = t.find(`Details of Doc ${id}`, { within: row });
    if (open) await t.click(open);
    const radio = rowOf(id).querySelector(".doc-access").querySelectorAll("[role=radio]").find((r) => r.textContent.trim() === "No AI");
    await t.click(radio);
    await t.settle(50);
  };
  hold = true;
  await tighten("d2");     // its failed save reads the list again: the older read (A)
  await tighten("d3");     // the same again: the newer read (B)
  const reads = held.length;
  held[1]({ roles: { d1: "theory" }, nonscientific: [] });   // B's marks come first: d1 is a theory document
  await t.settle(50);
  held[0]({ roles: {}, nonscientific: [] });                 // then A's, which are older
  await t.settle(50);
  // the person groups the list by role: it is drawn from the marks the page holds now
  const by = t.view.querySelectorAll(".docs-group-by [role=radio]").find((r) => r.textContent.trim() === "Role");
  await t.click(by);
  await t.settle(50);
  const group = (() => { for (let n = rowOf("d1"); n; n = n.parentNode) if (n.dataset && n.dataset.group) return n.dataset.group; return null; })();
  return { reads, group };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    return run_views(PROBE, tmp_path_factory.mktemp("hunt2a"))


@needs_node
def test_a_code_picked_after_leaving_the_page_does_not_write_the_draft(page):
    """hypotheses.js codeBtn: the picker is a modal dialog the router does not close; a code chosen after the person
    left must not write the draft of the page they went to, nor ask for suggestions from a page that is gone."""
    r = page["code picker answered after leaving"]
    assert r["open"], r
    assert r["draft"] == r["own"], r
    assert not r["asked"], r


@needs_node
def test_a_check_picked_up_again_after_a_reload_blocks_check_for_the_same_text(page):
    """hypotheses.js: the check the page follows again after a reload is the one for the text in the box: Check must be
    disabled and the counter say it is being checked, as when the page started it itself."""
    r = page["check picked up again blocks Check for its text"]
    assert r["disabled"] is True and "being checked" in r["counter"], r


@needs_node
def test_a_read_of_the_documents_that_turned_out_stale_does_not_write_the_marks(page):
    """sources.js loadMarks: two reads of the list, the newer one's marks answered first; when the older one's marks
    arrive they must not replace the newer ones: grouped by role, the theory document is still in Theory."""
    r = page["stale read of the documents writes no marks"]
    assert r["reads"] == 2, r
    assert r["group"] == "theory", r
