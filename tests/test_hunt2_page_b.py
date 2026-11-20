"""Hunt phase 2, the page, part B: three suspicions of the triage paper that no model test found (lib.js App.refresh and
views/settings.js). Each test asserts what a person should see; the views run in Node under the fake DOM of tests/_views.py."""
from __future__ import annotations

import pytest

from _views import needs_node, run_views

PROBE = r"""
// ---- Settings, as the app answers it -----------------------------------------------------------------------------------
const server = { settings: null };
const reset = () => { server.settings = { threshold: 0.6, backend: "claude_code", claude_speed: "normal", claude_thought: "balanced", k: 8, per_doc: 2, expand: false, decompose: false, notify: "away", ocr: "auto", ocr_lang: "eng" }; };
// `puts`: what to do with the n-th save of settings: "hold" (answered when released, by the function it pushes to `held`), "fail" or nothing
const mounted = async (t, tab, opts = {}) => {
  reset();
  t.state({ settings: { ...server.settings } });
  const held = [], log = [];
  t.answer(/.*/, (body, path, method) => {
    const bare = path.split("?")[0];
    if (method === "GET" && bare === "/api/state") {
      const snap = { ...t.LIB.App.state, settings: { ...server.settings } };   // what the app holds when the read arrives
      return opts.holdState && opts.holdState() ? new Promise((res) => held.push(() => res(snap))) : snap;
    }
    if (method === "PUT" && bare === "/api/settings") {
      log.push(body);
      const how = opts.save ? opts.save(body, log.length) : null;
      const apply = () => { Object.assign(server.settings, body); return { settings: { ...server.settings }, backend_label: "x" }; };
      if (how === "fail") return t.fail(500, "database is locked");
      if (how === "hold") return new Promise((res) => held.push(() => res(apply())));
      if (how === "hold-fail") return new Promise((res) => held.push(() => res(t.fail(500, "database is locked"))));
      return apply();
    }
    if (method === "GET" && /^\/api\/projects\/[^/]+\/hypotheses$/.test(bare)) return { hypotheses: [] };
    if (method === "GET" && /^\/api\/projects\/[^/]+\/calibration$/.test(bare)) return { total: 0, bins: [] };
    if (method === "GET" && bare === "/api/servers") return { servers: [], suggested: [] };
    if (method === "GET") return bare === "/api/jobs" ? { jobs: [] } : {};
    return undefined;
  });
  await t.render("views/settings.js", "renderSettings", [tab]);
  await t.settle(50);
  return { held, log };
};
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
