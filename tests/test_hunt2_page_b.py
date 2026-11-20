"""Hunt phase 2, the page, part B: three suspicions of the triage paper that no model test found (lib.js App.refresh and
views/settings.js). Each test asserts what a person should see; the views run in Node under the fake DOM of tests/_views.py."""
from __future__ import annotations

import pytest

from _views import needs_node, run_views

PROBE = r"""
// ---- Settings, as the app answers it -----------------------------------------------------------------------------------
const server = { settings: null, project: "A" };
const reset = () => {
  server.project = "A";
  server.settings = { threshold: 0.6, backend: "claude_code", claude_speed: "normal", claude_thought: "balanced", k: 8, per_doc: 2, expand: false, decompose: false, notify: "away", ocr: "auto", ocr_lang: "eng",
    use_fable: false, themes_k: 20, update_channel: "stable", routing: true, second_pass: false, claude_plan: "auto" };
};
// `puts`: what to do with the n-th save of settings: "hold" (answered when released, by the function it pushes to `held`), "fail" or nothing
const mounted = async (t, tab, opts = {}) => {
  reset();
  if (opts.backend) server.settings.backend = opts.backend;
  t.state({ settings: { ...server.settings } });
  const held = [], log = [];
  t.answer(/.*/, (body, path, method) => {
    const bare = path.split("?")[0];
    if (method === "GET" && bare === "/api/state") {
      const snap = { ...t.LIB.App.state, settings: { ...server.settings }, project: server.project };   // what the app holds when the read arrives
      return opts.holdState && opts.holdState() ? new Promise((res) => held.push(() => res(snap))) : snap;
    }
    if (method === "PUT" && bare === "/api/settings") {
      log.push(body);
      const how = opts.save ? opts.save(body, log.length) : null;
      const apply = () => { Object.assign(server.settings, body); return { settings: { ...server.settings }, backend_label: "x" }; };
      if (how === "fail") return t.fail(500, "database is locked");
      if (how === "hold") return new Promise((res) => held.push(() => res(apply())));
      if (how === "hold-early") { const out = apply(); return new Promise((res) => held.push(() => res(out))); }   // kept at once, answered later
      if (how === "hold-fail") return new Promise((res) => held.push(() => res(t.fail(500, "database is locked"))));
      return apply();
    }
    if (method === "GET" && /^\/api\/projects\/[^/]+\/hypotheses$/.test(bare)) return { hypotheses: [] };
    if (method === "GET" && /^\/api\/projects\/[^/]+\/calibration$/.test(bare)) return { total: 0, bins: [] };
    if (method === "GET" && bare === "/api/servers") return { servers: [], suggested: [] };
    if (method === "GET" && bare === "/api/routing") return { route: server.settings.backend === "claude_code" ? "claude_code" : "ollama", rows: [], routing: true, local_small_model: "", plan: { chosen: "auto", titles: {} } };
    if (method === "GET") return bare === "/api/jobs" ? { jobs: [] } : {};
    return undefined;
  });
  await t.render("views/settings.js", "renderSettings", [tab]);
  await t.settle(50);
  return { held, log };
};
const LABEL = { strict: "How sure the AI must be before a judgement counts", k: "How many excerpts the AI reads per check" };
const radioOn = (t, group) => { const on = t.view.querySelectorAll("[role=radio]").find((r) => r.getAttribute("aria-checked") === "true" && group.test(t.text(r))); return on ? t.text(on).trim() : null; };

// suspicion 1 (lib.js App.refresh): a read of /api/state asked before a save of the settings and answered after it
await scenario("old state answer after a save", async (t) => {
  let hold = false;
  const { held } = await mounted(t, "basics", { holdState: () => hold });
  const App = t.LIB.App;
  hold = true;
  const asked = App.refresh();                  // the app holds threshold 0.6 when this read arrives
  hold = false;
  await t.settle(0);
  await t.type("How sure the AI must be before a judgement counts", 0.8);   // saved at once: the app keeps 0.8
  await t.settle(50);
  const afterSave = App.settings().threshold;
  held[0]();                                    // the old answer lands now
  await asked;
  await t.settle(50);
  return { held: held.length, afterSave, now: App.settings().threshold, app: server.settings.threshold };
});

// suspicion 2 (settings.js saveStrict): the slider is moved to 0.5, whose save fails, and on to 0.7 while it is on its way
await scenario("a newer slider value after a failed strictness save", async (t) => {
  const { held, log } = await mounted(t, "basics", { save: (body, n) => (n === 1 ? "hold-fail" : null) });
  const label = "How sure the AI must be before a judgement counts";
  await t.type(label, 0.5);                     // its save is on its way
  await t.type(label, 0.7);                     // the person moves on while it is
  held[0]();                                    // the first save fails
  await t.settle(100);
  await t.settle(100);
  return { saves: log.map((b) => b.threshold), app: server.settings.threshold, shown: t.field(label, { within: t.view }).valueAsNumber };
});

// suspicion 3 (settings.js notifySection and ocrBlock): a failed save leaves the choice or the switch showing what was not kept
await scenario("failed save of the notification choice", async (t) => {
  await mounted(t, "general", { save: () => "fail" });
  const before = radioOn(t, /not in front|Always|Never/);
  const always = t.view.querySelectorAll("[role=radio]").find((r) => t.text(r).trim() === "Always");
  await t.click(always);
  await t.settle(100);
  return { before, after: radioOn(t, /not in front|Always|Never/), app: server.settings.notify };
});
await scenario("failed save of the text recognition switch", async (t) => {
  await mounted(t, "documents", { save: () => "fail" });
  const sw = t.field("Read scanned PDF pages (text recognition)", { within: t.view });
  const before = !!sw.checked;
  await t.click(sw);
  await t.settle(100);
  return { before, after: !!sw.checked, aria: sw.getAttribute("aria-checked"), app: server.settings.ocr };
});

// ---- R-1: a save of the page that was left, answered while the new page has a save of its own waiting behind it
await scenario("R-1 the new page, with a save of its own waiting, shows what the old page's save kept", async (t) => {
  const { held } = await mounted(t, "basics", { save: (b, n) => (n === 1 ? "hold" : null) });
  await t.type(LABEL.strict, 0.5);                       // saved, but not answered yet
  t.cleanup(); t.cleanup = null; t.view.remove();        // the person leaves Settings
  await t.render("views/settings.js", "renderSettings", ["basics"]);   // and comes back: drawn from the settings as they are (0.6)
  await t.settle(50);
  const back = t.field(LABEL.strict, { within: t.view }).valueAsNumber;
  await t.type(LABEL.k, 4);                              // waits behind the first save
  held[0]();                                             // the first save answers: the page has a save of its own waiting
  await t.settle(100); await t.settle(100);
  return { back, strict: t.field(LABEL.strict, { within: t.view }).valueAsNumber, k: t.field(LABEL.k, { within: t.view }).valueAsNumber, app: server.settings.threshold };
});
await scenario("R-1 the same on the AI tab", async (t) => {
  const { held } = await mounted(t, "model", { save: (b, n) => (n === 1 ? "hold" : null) });
  const radio = (name) => t.view.querySelectorAll(".sc-speed [role=radio]").find((r) => t.text(r).trim() === name);
  await t.click(radio("Intelligence"));
  t.cleanup(); t.cleanup = null; t.view.remove();
  await t.render("views/settings.js", "renderSettings", ["model"]);
  await t.settle(50);
  await t.click(radio("Faster"));
  held[0]();
  await t.settle(100); await t.settle(100);
  const on = (g) => { const r = t.view.querySelectorAll(".sc-speed")[g].querySelectorAll("[role=radio]").find((x) => x.getAttribute("aria-checked") === "true"); return r ? t.text(r).trim() : null; };
  return { thought: on(0), speed: on(1), app: [server.settings.claude_thought, server.settings.claude_speed] };
});

// ---- R-2 and N-e: App.refresh
await scenario("R-2 an older read waits for the newest (a project switch)", async (t) => {
  let hold = false;
  const { held } = await mounted(t, "basics", { holdState: () => hold });
  const App = t.LIB.App;
  App.state.project = "A"; App.project = "A";
  server.project = "B";                                  // the app has switched project; two reads are asked afterwards (the switch's, a job's)
  hold = true;
  let first = null;
  const p1 = App.refresh().then((x) => { first = x; return x; });
  const p2 = App.refresh();
  hold = false;
  held[0]();                                             // the older read answers first
  await t.settle(50);
  const early = first ? first.project : null;            // what the first caller was told before the newest answered
  held[1]();
  await p2; await p1; await t.settle(0);
  return { early, last: first && first.project, now: App.project };
});
await scenario("N-e a read keeps what another tab changed", async (t) => {
  let hold = false;
  const { held } = await mounted(t, "basics", { holdState: () => hold, save: (b, n) => (n === 1 ? "hold-early" : null) });
  const App = t.LIB.App;
  await t.type(LABEL.strict, 0.8);                       // kept at once by the app, answered later
  server.settings.k = 12;                                // another tab changes the count
  hold = true; const asked = App.refresh(); hold = false; await t.settle(0);   // this read sees 0.8 and 12
  held[0]();                                             // the save's answer (0.8, count 8: as it was then) comes first
  await t.settle(50);
  held[1]();
  await asked; await t.settle(50);
  return { threshold: App.settings().threshold, k: App.settings().k };
});

// ---- R-8: the OCR languages typed while a failed save answers
await scenario("R-8 a failed save does not wipe the languages being typed", async (t) => {
  const { held } = await mounted(t, "documents", { save: (b, n) => (n === 1 ? "hold-fail" : null) });
  const lang = t.field("Languages of the scanned documents", { within: t.view });
  await t.type(lang, "eng+nld");                         // saved, not answered
  lang.focus(); lang.value = "eng+nld+fra"; lang.dispatchEvent(new Event("input", { bubbles: true }));   // the person goes on typing
  held[0]();
  await t.settle(100);
  return { value: lang.value, focused: document.activeElement === lang };
});

// ---- N-a: switches and choices put back, with saves queued and the first failing
const openAll = async (t) => { for (const d of t.view.querySelectorAll("details")) d.open = true; await t.settle(50); };
const threeClicks = async (t, tab, find, read, key) => {
  const { held } = await mounted(t, tab, { save: (b, n) => (n === 1 ? "hold-fail" : null), backend: tab === "advanced" ? "ollama" : null });
  await openAll(t);
  const el = find(t);
  await t.click(el); await t.click(el); await t.click(el);
  held[0]();
  await t.settle(100); await t.settle(100); await t.settle(100);
  return { shown: read(el), app: server.settings[key] };
};
await scenario("N-a use_fable: on, off, on with the first failing", (t) =>
  threeClicks(t, "model", (t) => t.field("Let the auditor use Fable", { within: t.view }), (el) => !!el.checked, "use_fable"));
await scenario("N-a meaning search: three clicks with the first failing", async (t) => {
  const r = await threeClicks(t, "documents", (t) => t.field("Find excerpts by meaning as well as by shared words", { within: t.view }), (el) => !!el.checked, "embed_backend");
  return { shown: r.shown, app: r.app !== "off" };
});
const failedClick = async (t, label, key) => {
  await mounted(t, "advanced", { save: () => "fail", backend: "ollama" });
  await openAll(t);
  const el = t.field(label, { within: t.view });
  await t.click(el); await t.settle(100);
  return { shown: !!el.checked, app: server.settings[key] };
};
await scenario("N-a routing switch: a failed save puts it back", (t) => failedClick(t, "Use the model of each task (recommended)", "routing"));
await scenario("N-a second pass switch: a failed save puts it back", (t) => failedClick(t, "Sort the best excerpts again by wording", "second_pass"));
await scenario("N-a themes per set: a failed save puts the slider back", async (t) => {
  await mounted(t, "documents", { save: () => "fail" });
  const el = t.field("Themes per set", { within: t.view });
  await t.type(el, 40); await t.settle(100);
  return { shown: el.valueAsNumber, app: server.settings.themes_k };
});
await scenario("N-a Claude plan: a failed save puts the choice back", async (t) => {
  await mounted(t, "advanced", { save: () => "fail" });
  await openAll(t);
  const el = t.view.querySelector("#routing-plan");
  await t.type(el, "pro"); await t.settle(100);
  return { shown: el.value, app: server.settings.claude_plan };
});
await scenario("N-a update channel: a failed save puts the choice back", async (t) => {
  await mounted(t, "general", { save: () => "fail" });
  await t.click(t.view.querySelectorAll("[role=radio]").find((r) => t.text(r).trim() === "Early")); await t.settle(100);
  const on = t.view.querySelectorAll("#update-channel [role=radio]").find((r) => r.getAttribute("aria-checked") === "true");
  return { shown: on ? t.text(on).trim() : null, app: server.settings.update_channel };
});

// ---- N-d: a sync does not move a slider the person is holding
await scenario("N-d a sync leaves a slider in use where it is", async (t) => {
  const { held } = await mounted(t, "basics", { save: (b, n) => (n === 1 ? "hold" : null) });
  await t.type(LABEL.k, 4);
  t.cleanup(); t.cleanup = null; t.view.remove();
  await t.render("views/settings.js", "renderSettings", ["basics"]);
  await t.settle(50);
  const el = t.field(LABEL.k, { within: t.view });
  el.focus(); el.value = 12; el.dispatchEvent(new Event("input", { bubbles: true }));   // the person is dragging it
  held[0]();
  await t.settle(100);
  return { value: el.valueAsNumber };
});

// ---- the result page, as the app answers it ------------------------------------------------------------------------------
const AIV = { p1: "supports", p2: "partially_supports", p3: "refutes" };
const rs = { judge: {} };
const rbuild = () => ({ hyp_id: "h1", text: "Repair cafés build community", status: "supported", threshold: 0.6, options: {}, decomposed: false, model: "claude-sonnet", note: "",
  parts: [{ claim_id: "c1", part: 1, claim: "Repair cafés build community", status: "supported", rounds_info: [], model: "claude-sonnet",
    passages: ["p1", "p2", "p3"].map((id) => { const j = rs.judge[id];
      return { passage_id: id, doc_id: "d1", title: "Repair report", text: "Excerpt " + id + " of the report.", quote: "Excerpt " + id, quote_start: 0, quote_end: 9 + id.length, verdict: (j && j.verdict) || AIV[id], ai_verdict: AIV[id],
        confidence: 0.9, counted: true, read_by: "claude-sonnet", in_corpus: true, page: 3, round: 1, found_by: "keywords", my_verdict: j && j.verdict ? j.verdict : null, user_verdict: j && j.verdict ? j.verdict : null,
        my_note: j ? j.note : "", user_note: j ? j.note : "", changed: !!(j && j.verdict && j.verdict !== AIV[id]), reviewed: !!(j && j.verdict) }; }) }] });
// `get(n)`: what to do with the n-th read of the result after the page is drawn: "hold" (answered when released: held[i](bad) fails it when bad)
const resultMounted = async (t, get = () => null) => {
  rs.judge = {};
  t.state({ settings: { backend: "claude_code", threshold: 0.6 } });
  const held = []; let reads = -1, live = false;
  t.answer(/.*/, (body, path, method) => {
    const bare = path.split("?")[0]; let m;
    if (method === "GET" && bare === "/api/state") return t.LIB.App.state;
    if (method === "GET" && bare === "/api/jobs") return { jobs: [] };
    if (method === "GET" && bare === "/api/servers") return { servers: [] };
    if (method === "GET" && bare === "/api/local-status") return { running: false, models: [] };
    if (!(m = bare.match(/^\/api\/projects\/([^/]+)(\/.*)?$/))) return undefined;
    const rest = m[2] || "";
    if (method === "GET" && rest === "/retractions") return { by_doc: {} };
    if (method === "GET" && rest === "/sharing/check/h1") return { shared: false };
    if (method === "GET" && /^\/documents\/[^/]+\/file$/.test(rest)) return t.fail(404, "no file");
    if (method === "GET" && rest === "/shared-folder") return { folder: null };
    if (method === "GET" && rest === "/sync-poller") return t.fail(404, "none");
    if (method === "GET" && rest === "/queue") return { route: "claude_code", can_start: true, waiting: 3, being_answered: 0, runner: {} };
    if (method === "GET" && rest === "/hypotheses/h1/unread") return { documents: [] };
    if (method === "GET" && rest === "/hypotheses/h1") {
      const snap = rbuild();
      if (live && get(++reads) === "hold") return new Promise((res) => held.push((bad) => res(bad ? t.fail(500, "database is locked") : snap)));
      return snap;
    }
    if (method === "PUT" && (m = rest.match(/^\/claims\/c1\/judgements\/(p\d)$/))) { rs.judge[m[1]] = { verdict: body.verdict || null, note: body.note || "" }; return { moved: null }; }
    return undefined;
  });
  await t.render("views/result.js", "renderResult", ["h1"], {});
  await t.settle(50);
  live = true;
  return { held };
};
const cardOf = (t, id) => t.view.querySelector(`[data-passage="${id}"]`);
const openJudge = async (t, id) => { const b = t.find(/^(Judge differently|Edit judgement|Judge this excerpt)/, { within: cardOf(t, id) }); if (b) await t.click(b); };
const mouseOn = async (t, el) => { el.dispatchEvent(new Event("mousedown", { bubbles: true, cancelable: true })); el.click(); await t.settle(50); };   // a mouse press that keeps the focus where it is

// R-3: a comment typed in the card, then Agree pressed by the mouse (the box keeps the focus)
await scenario("R-3 Agree after a comment on the same card", async (t) => {
  await resultMounted(t);
  await openJudge(t, "p1");
  const box = cardOf(t, "p1").querySelector('[data-hold^="comment:"]');
  await t.type(box, "see page 4");
  const focusedBefore = document.activeElement === box;
  await mouseOn(t, t.find("Agree", { within: cardOf(t, "p1") }));
  const a = document.activeElement;
  return { focusedBefore, onComment: !!(a && a.dataset && a.dataset.hold && a.dataset.hold.startsWith("comment:")), inCard: !!cardOf(t, "p1") && cardOf(t, "p1").contains(a), tag: a && a.tagName, saved: rs.judge.p1 };
});
// FOUND-7 must stay: a field in use in ANOTHER place still wins
await scenario("R-3 a comment in another card keeps the focus when a judgement is saved", async (t) => {
  await resultMounted(t);
  await openJudge(t, "p2");
  const box2 = cardOf(t, "p2").querySelector('[data-hold^="comment:"]');
  await t.type(box2, "typing here");
  await mouseOn(t, t.find("Agree", { within: cardOf(t, "p1") }));   // Agree on p1 is clicked, the focus is on p2's box
  const a = document.activeElement;
  return { onP2: !!(a && a.dataset && a.dataset.hold === "comment:c1|p2"), value: a && a.value };
});

// N-b: a place note left behind when this save's re-read is dropped and the newer read fails
await scenario("N-b a failed newer read leaves no place note for the next redraw", async (t) => {
  const { held } = await resultMounted(t, (n) => (n < 2 ? "hold" : null));
  for (const d of t.view.querySelectorAll("details")) d.open = true;
  await t.click(t.find("Agree", { within: cardOf(t, "p1") }));      // the save is kept; its re-read (held[0]) is on its way
  const thr = t.field("See this result at another strictness", { within: t.view });
  await t.type(thr, 0.7);                                           // a newer read (held[1])
  held[0](); await t.settle(50);                                    // the save's re-read is dropped
  held[1](true); await t.settle(50);                                // the newer read fails: nothing is drawn
  await t.type(t.field("See this result at another strictness", { within: t.view }), 0.8);   // an unrelated redraw
  await t.settle(50);
  return { flashing: t.view.querySelectorAll(".ev-flash").length, moved: t.view.querySelectorAll(".ev-moved").length };
});

// N-c: "Saving…" must stay while a second save of the card is still being read again
await scenario("N-c Saving… stays while the card's second save is read again", async (t) => {
  const { held } = await resultMounted(t, (n) => (n < 2 ? "hold" : null));
  await openJudge(t, "p1");
  const radio = (name) => t.find(name, { within: cardOf(t, "p1").querySelector(".judge-panel"), sel: "button, [role=radio], [role=button]" });
  await t.click(radio("Partly supports"));                          // save 1, re-read held[0]
  await t.click(radio("Contradicts"));                              // save 2, re-read held[1]
  held[0](); await t.settle(50);                                    // the first re-read answers, and is dropped (a newer one is on its way)
  return { saying: /Saving…/.test(t.text(cardOf(t, "p1"))) };
});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory):
    return run_views(PROBE, tmp_path_factory.mktemp("hunt2b"))


@needs_node
def test_an_old_answer_of_the_state_does_not_put_old_settings_back_after_a_save(page):
    """lib.js App.refresh: a /api/state asked before a settings save and answered after it must not replace the saved
    value in the page's own copy (App.settings), which every page draws from."""
    r = page["old state answer after a save"]
    assert r["held"] == 1 and r["afterSave"] == 0.8 and r["app"] == 0.8, r
    assert r["now"] == 0.8, r


@needs_node
def test_a_newer_strictness_made_while_a_save_fails_is_still_saved(page):
    """settings.js saveStrict: the slider was moved on to 0.7 while the save of 0.5 was on its way and failed: the
    person's last choice is saved (not dropped), and the slider shows what the app keeps."""
    r = page["a newer slider value after a failed strictness save"]
    assert r["saves"] == [0.5, 0.7], r
    assert r["app"] == 0.7 and r["shown"] == 0.7, r


@needs_node
def test_a_failed_save_of_the_notification_choice_puts_the_choice_back(page):
    """settings.js notifySection: the save of "Always" fails; the choice shows what the app keeps."""
    r = page["failed save of the notification choice"]
    assert r["app"] == "away" and r["before"] == r["after"] and "not in front" in r["after"], r


@needs_node
def test_a_failed_save_of_the_text_recognition_switch_puts_the_switch_back(page):
    """settings.js ocrBlock: the save of the switch fails; the switch shows what the app keeps."""
    r = page["failed save of the text recognition switch"]
    assert r["app"] == "auto" and r["before"] is True, r
    assert r["after"] is True and r["aria"] == "true", r


# ---- the review of the fixes (views-review.md): R-1, R-2, R-3, R-8 and the notes N-a to N-e -------------------------------
@needs_node
def test_r1_a_save_answered_while_the_new_page_has_a_save_waiting_still_reaches_the_page(page):
    """settings.js: the update of the page drawn again must not be skipped for good when it had a save of its own waiting
    behind the old page's: the slider shows what the app keeps once the new page's own save has answered."""
    r = page["R-1 the new page, with a save of its own waiting, shows what the old page's save kept"]
    assert r["back"] == 0.6 and r["app"] == 0.5, r
    assert r["strict"] == 0.5 and r["k"] == 4, r
    r = page["R-1 the same on the AI tab"]
    assert r["thought"] == "Intelligence" and r["app"] == ["intelligence", "faster"], r


@needs_node
def test_r2_an_older_read_of_the_state_waits_for_the_newest(page):
    """lib.js App.refresh: a caller whose read is out of date (the project switch's, after a job's read was asked) is
    handed the newest state, not the old one."""
    r = page["R-2 an older read waits for the newest (a project switch)"]
    assert r["early"] is None, r
    assert r["last"] == "B" and r["now"] == "B", r


@needs_node
def test_ne_a_read_keeps_what_another_tab_changed_besides_the_save(page):
    """lib.js App.refresh: only what the save changed is kept over the read; the count another tab changed stays."""
    r = page["N-e a read keeps what another tab changed"]
    assert r == {"threshold": 0.8, "k": 12}, r


@needs_node
def test_r3_agree_pressed_with_the_comment_box_in_use_goes_on_from_the_card(page):
    """result.js draw: the judged card's own comment box does not win the focus back (it may be off the screen): the
    keyboard goes on from the card's way back. A field in use in another place still wins (FOUND-7)."""
    r = page["R-3 Agree after a comment on the same card"]
    assert r["focusedBefore"] and r["saved"] == {"verdict": "supports", "note": "see page 4"}, r
    assert not r["onComment"] and r["inCard"] and r["tag"] == "BUTTON", r
    r = page["R-3 a comment in another card keeps the focus when a judgement is saved"]
    assert r["onP2"] and r["value"] == "typing here", r


@needs_node
def test_r8_a_failed_save_does_not_wipe_the_languages_being_typed(page):
    r = page["R-8 a failed save does not wipe the languages being typed"]
    assert r["value"] == "eng+nld+fra" and r["focused"], r


@needs_node
@pytest.mark.parametrize("name", ["N-a use_fable: on, off, on with the first failing", "N-a meaning search: three clicks with the first failing",
                                  "N-a routing switch: a failed save puts it back", "N-a second pass switch: a failed save puts it back"])
def test_na_a_switch_shows_what_the_app_keeps_after_a_failed_first_save(page, name):
    r = page[name]
    assert r["shown"] == r["app"], r


@needs_node
def test_na_a_failed_save_puts_a_slider_a_select_and_a_choice_back(page):
    r = page["N-a themes per set: a failed save puts the slider back"]
    assert r["shown"] == r["app"] == 20, r
    r = page["N-a Claude plan: a failed save puts the choice back"]
    assert r["shown"] == r["app"] == "auto", r
    r = page["N-a update channel: a failed save puts the choice back"]
    assert r["shown"] == "Stable" and r["app"] == "stable", r


@needs_node
def test_nb_a_failed_newer_read_leaves_no_place_note_for_the_next_redraw(page):
    r = page["N-b a failed newer read leaves no place note for the next redraw"]
    assert r == {"flashing": 0, "moved": 0}, r


@needs_node
def test_nc_saving_stays_while_a_second_save_of_the_card_is_read_again(page):
    r = page["N-c Saving… stays while the card's second save is read again"]
    assert r["saying"] is True, r


@needs_node
def test_nd_a_sync_leaves_a_slider_in_use_where_it_is(page):
    r = page["N-d a sync leaves a slider in use where it is"]
    assert r["value"] == 12, r
