"""Hunt phase 2, the page, part A: three suspicions of the triage paper that no model test found (hypotheses.js and
sources.js). Each test asserts what a person should see; the views run in Node under the fake DOM of tests/_views.py."""
from __future__ import annotations

import pytest

from _views import needs_node, run_views

PROBE = r"""
// ---- the Hypotheses page, as the app answers it -------------------------------------------------------------------
const FW = { frameworks: [{ name: "sdg", title: "SDG targets", label: "target" }], passages: 40, search: null };
const prepare = (t, extra = () => {}) => {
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
};
const mounted = async (t, extra = () => {}) => { prepare(t, extra); await t.render("views/hypotheses.js", "renderHypotheses", [], {}); };
const runOf = (t) => t.view.querySelector(".hyp-actions .btn-primary");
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

// review R-4: a check picked up again for a hypothesis of more than 120 characters (a job's title is its first 120)
await scenario("long check picked up again blocks Check", async (t) => {
  const text = "Repair cafes build community ties and, over several years of regular meetings, teach volunteers practical skills that they then use in their own homes and streets";
  sessionStorage.setItem("enlens.activeCheck", JSON.stringify("j1"));
  sessionStorage.setItem("enlens.draft", JSON.stringify({ text, framework: "sdg", code: "", codeDesc: "" }));
  await mounted(t, () => {
    t.answer("GET /api/jobs/j1", { id: "j1", project: "Study", kind: "check", state: "running", title: text.slice(0, 120), progress: {}, seconds: 3 });
  });
  return { long: text.length, disabled: !!runOf(t).disabled };
});

// review R-5: Check pressed, the person leaves before the start is answered (the start goes on), and comes back
await scenario("sent, left, came back", async (t) => {
  const text = "Repair cafes build community ties";
  sessionStorage.setItem("enlens.draft", JSON.stringify({ text, framework: "sdg", code: "", codeDesc: "" }));
  let release = null, state = "running";
  const job = () => ({ id: "j1", project: "Study", kind: "check", state, title: text, progress: {}, seconds: 3, result: state === "done" ? { hyp_id: "h1" } : undefined });
  prepare(t, () => {
    t.answer("POST /api/projects/Study/checks", () => new Promise((res) => { release = () => res({ job: { id: "j1" } }); }));
    t.answer("GET /api/jobs/j1", () => job());
    t.answer("GET /api/jobs", () => ({ jobs: release ? [job()] : [] }));
  });
  await t.render("views/hypotheses.js", "renderHypotheses", [], {});
  await t.click(runOf(t));
  await t.settle(50);
  const posted = t.calls.filter((c) => c.method === "POST" && /\/checks$/.test(c.path)).length;
  const view = t.view;
  t.cleanup(); t.cleanup = null; view.remove();    // the person leaves while the start is on its way
  release();
  await t.settle(50);
  await t.render("views/hypotheses.js", "renderHypotheses", [], {});   // and comes back
  const inviting = !runOf(t).disabled;
  state = "done";
  await t.settle(8000);
  return { posted, inviting, draft: JSON.parse(sessionStorage.getItem("enlens.draft") || "null"), navs: [...t.navs] };
});

// Check pressed, and the person leaves while the look for a near-duplicate it waits for is still on its way: no start was sent
await scenario("pressed, left before the start was sent", async (t) => {
  const text = "Tool libraries lower household spending";
  sessionStorage.setItem("enlens.draft", JSON.stringify({ text, framework: "sdg", code: "", codeDesc: "" }));
  let release = null;
  prepare(t, () => {
    t.answer("POST /api/projects/Study/hypotheses/similar", () => new Promise((res) => { release = () => res({}); }));
    t.answer("POST /api/projects/Study/checks", { job: { id: "j1" } });
  });
  const starts = () => t.calls.filter((c) => c.method === "POST" && /\/checks$/.test(c.path)).length;
  await t.render("views/hypotheses.js", "renderHypotheses", [], {});
  await t.click(runOf(t));
  await t.settle(50);
  const looked = !!release, before = starts();
  const view = t.view;
  t.cleanup(); t.cleanup = null; view.remove();    // the person leaves
  if (release) release();
  await t.settle(200);
  const left = starts(), draft = draftNow();
  t.answer("POST /api/projects/Study/hypotheses/similar", {});
  await t.render("views/hypotheses.js", "renderHypotheses", [], {});   // and comes back: the words are there, to be checked
  return { looked, before, left, draft: draft && draft.text, box: t.view.querySelector("textarea").value, usable: !runOf(t).disabled };
});

// review R-6: the page opened with ?job=, left before the read of that job answers
await scenario("opened with a job, left before it answered", async (t) => {
  let release = null;
  prepare(t, () => {
    t.answer("GET /api/jobs/j9", () => new Promise((res) => { release = () => res({ id: "j9", project: "Study", kind: "check", state: "done", title: "x", progress: {}, seconds: 3, result: { hyp_id: "h9" } }); }));
  });
  const mod = await import(new URL("views/hypotheses.js", STATIC).href);
  const page = document.createElement("div"); page.setAttribute("class", "page"); document.getElementById("view").appendChild(page);
  const done = mod.renderHypotheses(page, [], { job: "j9" });
  await t.settle(50);
  page.remove();                                    // the person went elsewhere
  const navs = t.navs.length;
  release();
  const cleanup = await done;
  await t.settle(200);
  if (typeof cleanup === "function") cleanup();
  return { moved: t.navs.slice(navs), active: sessionStorage.getItem("enlens.activeCheck") };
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
// review R-7: a role changed while a reload's marks read (sent before the change) is on its way
await scenario("role changed during a reload", async (t) => {
  t.state({ settings: { backend: "claude_code", threshold: 0.6 } });
  const docs = ["d1", "d2", "d3"].map((id, i) => ({ doc_id: id, title: "Doc " + id, file: id + ".pdf", kind: "pdf", pages: 3, ai_access: i === 0 ? "none" : "local", added_at: "2026-11-01T10:00:00+00:00" }));
  const kept = {};          // the roles the app keeps
  const held = [];          // the reads of the roles while held: each with the roles as the app kept them when it was sent
  let hold = false;
  const PA = { default: "cloud", chosen: true };
  t.answer(/.*/, {});
  t.answer("GET /api/projects/Study", { search: null, passages: 30, ai_access: PA });
  t.answer("GET /api/projects/Study/documents", () => ({ documents: docs.map((d) => ({ ...d })), ai_access: PA }));
  t.answer("GET /api/projects/Study/map/documents?*", t.fail(404, "no answers yet"));
  t.answer("GET /api/projects/Study/nonscientific-suggestions", { suggested: {} });
  t.answer("GET /api/projects/Study/document-roles", () => {
    const body = { roles: { ...kept }, nonscientific: [] };
    return hold ? new Promise((res) => held.push(() => res(body))) : body;
  });
  t.answer("GET /api/jobs", { jobs: [] });
  t.answer("PUT /api/projects/Study/documents/ai-access", t.fail(500, "database is locked"));
  t.answer("PUT /api/projects/Study/documents/d1/role", () => { kept.d1 = "theory"; return {}; });
  await t.render("views/sources.js", "renderSources", [], {});
  await t.settle(50);
  const rowOf = (id) => t.view.querySelectorAll(".doc-list > li").find((r) => { const k = r.querySelector(".doc-tick"); return k && k.getAttribute("aria-label") === "Select Doc " + id; });
  const open = async (id) => { const b = t.find(`Details of Doc ${id}`, { within: rowOf(id) }); if (b) await t.click(b); };
  hold = true;
  await open("d2");
  const radio = rowOf("d2").querySelector(".doc-access").querySelectorAll("[role=radio]").find((r) => r.textContent.trim() === "No AI");
  await t.click(radio);                // its failed save reads the list again: the marks read is held (A, sent before the change)
  await t.settle(50);
  await open("d1");
  await t.click(t.find("Mark as theory…", { within: rowOf("d1") }));
  await t.settle(50);
  const d = t.dialog();
  await t.click(t.find("Mark as theory", { within: d }));
  await t.settle(50);
  const sent = held.length;
  // the change's own read of the marks answers first, then the reload's older one, then any read that follows
  for (let n = 0; n < 6 && held.length; n += 1) {
    const order = n === 0 ? held.length - 1 : 0;
    held.splice(order, 1)[0]();
    await t.settle(50);
  }
  hold = false;
  await t.settle(50);
  const by = t.view.querySelectorAll(".docs-group-by [role=radio]").find((r) => r.textContent.trim() === "Role");
  await t.click(by);
  await t.settle(50);
  const group = (() => { for (let n = rowOf("d1"); n; n = n.parentNode) if (n.dataset && n.dataset.group) return n.dataset.group; return null; })();
  return { sent, group };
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


@needs_node
def test_a_long_check_picked_up_again_blocks_check_for_its_text(page):
    """review R-4: the job's title is the first 120 characters of the hypothesis; Check stays disabled for the whole text."""
    r = page["long check picked up again blocks Check"]
    assert r["long"] > 120 and r["disabled"] is True, r


@needs_node
def test_a_check_sent_just_before_leaving_is_picked_up_again_on_return(page):
    """review R-5: the start was sent, the person left and came back: the box does not invite the same check, and the
    draft is cleared when the check ends."""
    r = page["sent, left, came back"]
    assert r["posted"] == 1 and r["inviting"] is False, r
    assert r["draft"] is None, r


@needs_node
def test_a_check_whose_start_was_not_sent_when_the_person_left_is_not_started(page):
    """Check pressed, and the page left before the start was sent: nothing is checked, and the words wait in the box."""
    r = page["pressed, left before the start was sent"]
    assert r["looked"] and r["before"] == 0, r
    assert r["left"] == 0, r
    assert r["draft"] == r["box"] == "Tool libraries lower household spending" and r["usable"], r


@needs_node
def test_a_page_opened_with_a_job_and_left_before_the_read_moves_nobody(page):
    """review R-6: a finished job read after the person left must not take them to its result, nor write activeCheck."""
    r = page["opened with a job, left before it answered"]
    assert r["moved"] == [] and r["active"] is None, r


@needs_node
def test_a_role_changed_during_a_reload_is_not_drawn_over_by_the_older_marks(page):
    """review R-7: the reload's marks were asked before the person changed a role; they answer after the change was shown
    and must not put the old roles back."""
    r = page["role changed during a reload"]
    assert r["sent"] >= 2, r
    assert r["group"] == "theory", r
