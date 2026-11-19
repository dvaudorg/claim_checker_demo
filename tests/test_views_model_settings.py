"""Model-based test of views/settings.js, save on change (bug hunt, phase 2, piece 3).

Every control saves when it is changed (DESIGN: everything saves when it is changed), through one saving state for the
page (`PAGE_SAVE`), with a picker (`latestPick`) that puts a control back to the value last saved when its save fails. Two
picks close together make two requests that the app may answer in either order, and one of them may fail. fast-check
changes controls, waits, leaves and comes back in orders no hand-written scenario thought of, and a scheduler decides in
which order the fake app's answers arrive. The properties are what a person sees: a control shows what the app keeps, the
page does not say Saving… for good, a control whose save failed goes back, and an error was said. See
tests/_views_model.py for the runner, the profiles and how a failure becomes a test.
"""
from __future__ import annotations

import os

import pytest

from _views import needs_fast_check, needs_node
from _views_model import assert_long_ok, assert_ok, run_model, run_model_long

PIECE_INDEX = 2

PIECE = r"""
const server = {
  settings: null,
  reset() { this.settings = { threshold: 0.6, backend: "claude_code", claude_speed: "normal", claude_thought: "balanced", k: 8, per_doc: 2, expand: false, decompose: false }; },
  settle() {},
};
const SETTINGS = { threshold: 0.6, backend: "claude_code", claude_speed: "normal", claude_thought: "balanced", k: 8, per_doc: 2, expand: false, decompose: false };

// what a person can change: the control's label (or its choice's name), the setting it keeps, the values it is given
const CONTROLS = {
  strictness: { key: "threshold", label: "How sure the AI must be before a judgement counts", kind: "range" },
  k: { key: "k", label: "How many excerpts the AI reads per check", kind: "range" },
  per_doc: { key: "per_doc", label: "At most this many from one document", kind: "range" },
  synonyms: { key: "expand", label: "Also search for other words (synonyms)", kind: "switch" },
  decompose: { key: "decompose", label: "Check each part of a hypothesis separately", kind: "switch" },
  speed: { key: "claude_speed", group: 1, kind: "choice", words: { Slower: "slower", Normal: "normal", Faster: "faster" } },
  thought: { key: "claude_thought", group: 0, kind: "choice", words: { "Energy efficient": "efficient", Balanced: "balanced", Intelligence: "intelligence" } },
};
const radios = (w, c) => { const g = w.view.querySelectorAll(".sc-speed")[c.group]; return g ? g.querySelectorAll("[role=radio]") : []; };
const element = (w, name) => {
  const c = CONTROLS[name];
  if (c.kind === "choice") return radios(w, c)[0] || null;
  return w.t.field(c.label, { within: w.view }) || null;
};
// what the control shows, as the setting's own kind of value
const shownValue = (w, name) => {
  const c = CONTROLS[name], el = element(w, name);
  if (!el) return undefined;
  if (c.kind === "range") return el.valueAsNumber;
  if (c.kind === "switch") return !!el.checked;
  const on = radios(w, c).find((r) => r.getAttribute("aria-checked") === "true");
  return on ? c.words[on.textContent.trim()] : undefined;
};
const keyed = (w, c) => w.t.calls.filter((x) => x.method === "PUT" && x.path === "/api/settings" && x.body && c.key in x.body);
const overtaken = (puts) => puts.some((a) => a.done !== null && puts.some((b) => b.n > a.n && b.done !== null && b.done < a.done));

function answers(t, w) {
  t.answer(/.*/, (body, path, method) => {
    const bare = path.split("?")[0];
    if (method === "GET" && bare === "/api/state") return { ...t.LIB.App.state, settings: { ...server.settings } };
    if (method === "PUT" && bare === "/api/settings") { Object.assign(server.settings, body); return { settings: { ...server.settings }, backend_label: "x" }; }
    if (method === "GET" && /^\/api\/projects\/[^/]+\/hypotheses$/.test(bare)) return { hypotheses: [] };
    if (method === "GET" && /^\/api\/projects\/[^/]+\/calibration$/.test(bare)) return { total: 0, bins: [] };
    if (method === "GET" && bare === "/api/servers") return { servers: [], suggested: [] };
    if (method === "GET" && bare === "/api/claude-setup") return { status: { found: true, signed_in: true, ready: true } };
    if (method === "GET" && bare === "/api/local-status") return { running: false, models: [] };
    if (method === "GET") return bare === "/api/jobs" ? { jobs: [] } : {};   // whatever else the render asks (the AI tab's status calls)
    return undefined;
  });
}

// ---- the commands
Object.assign(C, {
  set: (name, value) => cmd("set", [name, value], (w) => {
    const c = CONTROLS[name], el = element(w, name);
    if (!el || el.disabled) return false;
    if (c.kind === "choice") return !!radios(w, c).find((r) => r.textContent.trim() === value) && shownValue(w, name) !== c.words[value];
    return shownValue(w, name) !== value;   // a person cannot change a control to what it shows
  }, async (w) => {
    const c = CONTROLS[name], el = element(w, name);
    w.model.sets = (w.model.sets || 0) + 1;
    if (c.kind === "range") await w.t.type(el, value);
    else if (c.kind === "switch") await w.t.click(el);
    else await w.t.click(radios(w, c).find((r) => r.textContent.trim() === value));
  }),
});

// the controls of the tab that is open: Checking (basics) or AI
const SET_ARBS = (world) => (world.ai ? [
  FC.constantFrom("Slower", "Normal", "Faster").map((v) => C.set("speed", v)),
  FC.constantFrom("Energy efficient", "Balanced", "Intelligence").map((v) => C.set("thought", v)),
] : [
  FC.constantFrom(0.5, 0.65, 0.7).map((v) => C.set("strictness", v)),
  FC.constantFrom(4, 8, 12).map((v) => C.set("k", v)),
  FC.constantFrom(1, 2, 3).map((v) => C.set("per_doc", v)),
  FC.boolean().map((v) => C.set("synonyms", v)),
  FC.boolean().map((v) => C.set("decompose", v)),
]);
const VALUES = { k: [4, 8, 12], per_doc: [1, 2, 3], strictness: [0.5, 0.65, 0.7], speed: ["Slower", "Normal", "Faster"], thought: ["Energy efficient", "Balanced", "Intelligence"] };

const PIECE = {
  name: "settings", index: PIECE_INDEX,
  // a failing answer falls on a save (the n-th save sent), not on one of the polls of the AI tab
  failable: /^PUT \/api\/settings/,
  failMax: 2,
  own: /^PUT \/api\/settings/, keys: /^enlens\.settings/, poll: /^GET \/api\/(projects\/[^/]+\/queue|jobs|servers|claude-setup|local-status)/,
  // a pick made before the person left is theirs; its save may come after (saveStrict goes on to the newest value)
  pressed: (w, c) => c.method === "PUT" && (w.model.sets || 0) > 0,
  settings: SETTINGS, server,
  worldArb: () => FC.record({ ai: FC.boolean() }),
  async setup(t, w) { server.reset(); t.state({ settings: { ...SETTINGS } }); answers(t, w); },
  async render(t, w) { await t.render("views/settings.js", "renderSettings", [w.world.ai ? "model" : "basics"]); },
  onBack(w) {
    // S4: coming back, the controls show what the app keeps
    const bad = checkControls(w, "S4");
    if (bad) throw new PropertyFailed("S4", `back to the page: ${bad}`);
  },
  arbs(world) {
    return [
      [4, FC.constant(C.release())],
      [9, FC.constantFrom(...TICKS).map((ms) => C.tick(ms))],
      ...SET_ARBS(world).map((a) => [5, a]),
      [3, FC.constant(C.leave())],
      [3, FC.constant(C.back())],
      [1, FC.constant(C.quiet())],
    ];
  },
  motifs(world) {
    const one = FC.oneof(...SET_ARBS(world));
    const names = world.ai ? ["speed", "thought"] : ["k", "per_doc", "strictness"];
    return [
      // two picks of one control on their way, and the answers let through either way round
      [12, FC.tuple(FC.constantFrom(...names), FC.nat(2), FC.nat(2)).map(([n, a, b]) => {
        const v = VALUES[n];
        return [C.set(n, v[a]), C.set(n, v[b]), C.set(n, v[(a + 1) % 3]), C.release(), C.release(), C.release()];
      })],
      // two picks of a picker that change it, in either order: the first save fails (the fate the picker's latestPick is for)
      ...(world.ai ? [[12, FC.tuple(FC.constantFrom("speed", "thought"), FC.boolean()).map(([n, flip]) => {
        const two = n === "speed" ? ["Faster", "Slower"] : ["Intelligence", "Energy efficient"];
        const [x, y] = flip ? [two[1], two[0]] : two;
        return [C.set(n, x), C.set(n, y), C.release(), C.release(), C.release()];
      })]] : []),
      // the same pick twice while its save is on its way
      [3, FC.tuple(one, one).map(([a, b]) => [a, b, a, C.tick(120), C.release(), C.release()])],
      // the person leaves with saves on their way, and comes back
      [4, FC.tuple(one, one).map(([a, b]) => [a, b, C.leave(), C.release(), C.release(), C.back()])],
      [3, FC.tuple(one).map(([a]) => [a, C.tick(600), C.leave(), C.tick(1000), C.back(), C.release()])],
    ];
  },
  always: [],
  quiet: [
    { code: "S1", words: "each control shows what the app keeps", check: (w) => checkControls(w, "S1") },
    { code: "S2", words: "the page does not say Saving…", check(w) {
      const el = w.view.querySelector(".set-save-now");
      const text = flat(w.t.allText(el));
      return text === "Saving…" ? "the saving state still says Saving… with every answer in" : null;
    } },
    { code: "S3", words: "a control whose save failed shows what the app keeps, and an error was said", check(w) { return checkFailed(w); } },
  ],
  observe(w) {
    // an error is said when a save fails: seen when its answer comes in
    for (const c of w.t.calls) {
      if (c.method !== "PUT" || c.path !== "/api/settings" || c.done === null || c.seen) continue;
      c.seen = true;
      if (c.failed && !w.t.toasts().some((x) => x.length) ) w.model.silent = c;
    }
  },
  shapeMins: { overtaken: 30, "left-pending": 20, "fail-retry": 15, "twice-pending": 20 },
};

// FOUND-17: a save released after the page was drawn again (the person left and came back) while the page was drawn from its copy of
// the settings, which the save had not reached: the control is not drawn again from the answer, so it shows the value that was just
// saved over, and a pick that then fails puts it back to that old value. The save may be the old page's (its saveStrict goes on to the
// newest value) or the new one's. Left out here; the entry of REGRESSIONS puts it back.
const stale17 = (w, c, puts) => w.mountSeq > 1 && puts.some((p) => p.done !== null && p.done > w.mountReleased && p.body[c.key] === server.settings[c.key]);

// S1 (and S4): every control shows the setting it keeps, in the page's own state and in the app
function checkControls(w, code) {
  const app = w.t.LIB.App.settings();
  for (const [name, c] of Object.entries(CONTROLS)) {
    const el = element(w, name); if (!el) continue;
    const puts = keyed(w, c);
    // the newest save of this setting failed: S3 says what to expect then (an earlier one that failed changes nothing: the later is the one kept)
    if (puts.length && puts[puts.length - 1].failed) continue;
    // FOUND-16: two saves of one setting answered the other way round leave the older value in the app while the control shows the
    // newer: the control is not drawn again from an answer, and the page cannot know which landed last. Left out here.
    if (!w.strict.has(16) && overtaken(puts)) continue;
    if (!w.strict.has(17) && stale17(w, c, puts)) continue;   // FOUND-17
    const want = server.settings[c.key], shown = shownValue(w, name);
    if (shown !== want) return `${name} shows ${JSON.stringify(shown)}, the app keeps ${JSON.stringify(want)}`;
    if (app[c.key] !== want) return `the page's own copy of ${c.key} is ${JSON.stringify(app[c.key])}, the app keeps ${JSON.stringify(want)}`;
  }
  return null;
}
// S3: after a failed save with no later save of that setting, the control shows what the app keeps, and an error was said
function checkFailed(w) {
  if (w.model.silent) return `a save failed (call #${w.model.silent.n}) and no error was shown`;
  for (const [name, c] of Object.entries(CONTROLS)) {
    const el = element(w, name); if (!el) continue;
    const puts = keyed(w, c);
    const last = puts[puts.length - 1];
    if (!last || !last.failed) continue;
    // FOUND-15: on Basics (the strictness slider, the two counts, the two switches) a failed save leaves the control showing the value
    // the app did not keep: only the toast says so. The speed and thought pickers (latestPick) put themselves back. Left out for Basics.
    if (!w.strict.has(15) && c.kind !== "choice") continue;
    if (!w.strict.has(16) && overtaken(puts)) continue;   // FOUND-16 (see checkControls)
    if (!w.strict.has(17) && stale17(w, c, puts)) continue;   // FOUND-17
    const want = server.settings[c.key], shown = shownValue(w, name);
    if (shown !== want) return `${name} was not saved and shows ${JSON.stringify(shown)}; the app keeps ${JSON.stringify(want)}`;
  }
  return null;
}

const REGRESSIONS = [
  // pasted from what the runner printed with a fault planted for a moment in lib.js (latestPick: a failed pick puts the control back
  // although a later pick was made): the control is put back to the value saved before while the later save then succeeds
  { name: "S1 each control shows what the app keeps", fails: [{ n: 0, how: "down" }], world: {"ai":true}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/settings resolved
-> [task${2}] promise::PUT /api/settings resolved
-> [task${3}] promise::PUT /api/settings resolved
-> [task${5}] promise::PUT /api/settings resolved
-> [task${4}] promise::PUT /api/settings resolved
-> [task${6}] promise::GET /api/servers resolved`,
    steps: [
    C.set("thought", "Intelligence"),
    C.set("thought", "Balanced"),
    C.set("thought", "Energy efficient"),
    C.release(),
    C.release(),
    C.release(),
    C.back(),
    C.set("speed", "Slower"),
    C.set("speed", "Faster"),
    C.release(),
    C.release(),
    C.release(),
    C.tick(500)] },
  // the findings: each one's exclusion is off (`strict`), so each fails as it did when it was found (see the xfail tests)
  { name: "FOUND-15 a failed save on Basics leaves the control showing what the app did not keep", strict: [15], fails: [{ n: 0, how: "500" }], world: {"ai":false}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/settings resolved`,
    steps: [
    C.quiet(),
    C.quiet(),
    C.set("k", 4)] },
  { name: "FOUND-16 two saves of one setting answered the other way round leave the older value in the app", strict: [16], fails: [{ n: 0, how: "down" }], world: {"ai":true}, scheduler: FC.schedulerFor()`
-> [task${4}] promise::PUT /api/settings resolved
-> [task${2}] promise::PUT /api/settings resolved
-> [task${3}] promise::PUT /api/settings resolved
-> [task${1}] promise::PUT /api/settings resolved
-> [task${6}] promise::PUT /api/settings resolved
-> [task${5}] promise::PUT /api/settings resolved
-> [task${7}] promise::GET /api/servers resolved`,
    steps: [
    C.set("speed", "Slower"),
    C.tick(0),
    C.set("speed", "Normal"),
    C.set("speed", "Slower"),
    C.set("speed", "Faster"),
    C.release(),
    C.release(),
    C.release(),
    C.set("speed", "Slower"),
    C.set("speed", "Faster"),
    C.release(),
    C.release(),
    C.release()] },
  { name: "FOUND-17 a save answered after the person came back leaves the control showing the old value", strict: [17], fails: [{ n: 0, how: "500" }], world: {"ai":false}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/settings resolved
-> [task${2}] promise::PUT /api/settings resolved
-> [task${3}] promise::PUT /api/settings resolved
-> [task${5}] promise::GET /api/projects/Study/hypotheses?threshold=0.5 resolved
-> [task${6}] promise::PUT /api/settings resolved
-> [task${4}] promise::GET /api/projects/Study/hypotheses?threshold=0.6 resolved
-> [task${7}] promise::GET /api/projects/Study/calibration resolved`,
    steps: [
    C.set("k", 4),
    C.set("k", 4),
    C.set("k", 8),
    C.release(),
    C.release(),
    C.release(),
    C.set("strictness", 0.5),
    C.tick(600),
    C.leave(),
    C.tick(1000),
    C.back(),
    C.release(),
    C.tick(0),
    C.release(),
    C.set("k", 4),
    C.set("decompose", false),
    C.set("k", 4),
    C.tick(120),
    C.release(),
    C.release()] },
];
"""


PIECE_JS = PIECE


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    return run_model(PIECE_JS, tmp_path_factory.mktemp("views-model-settings"), index=PIECE_INDEX)


@needs_node
@needs_fast_check
def test_settings_hold_their_properties_under_any_order_of_answers(model):
    assert_ok(model["model"])


@needs_node
@needs_fast_check
def test_regression_a_failed_pick_does_not_undo_a_later_one(model):
    """What the runner printed with latestPick's guard removed for a moment (a planted fault), pasted as it came: it fails with the
    fault and holds on the real page."""
    assert_ok(model["reg:S1 each control shows what the app keeps"])


FOUND = {
    15: ("FOUND-15 a failed save on Basics leaves the control showing what the app did not keep",
         "the strictness slider, the two counts and the two switches keep the new value after a failed save (only a toast says so); the speed and thought pickers put themselves back"),
    16: ("FOUND-16 two saves of one setting answered the other way round leave the older value in the app",
         "each pick is its own request and the page does not wait for the one before: the older one landing last leaves the older value in the app, the control shows the newer"),
    17: ("FOUND-17 a save answered after the person came back leaves the control showing the old value",
         "a page opened while a save is on its way is drawn from its copy of the settings and does not listen to App.listeners, so the answer does not reach its controls"),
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
def test_settings_long_random_run(tmp_path):
    """3000 runs of up to 40 commands, in 6 Node processes with a random seed each (printed in its statistics line, and with the
    path of a failure: ENLENS_VIEWS_SEED and ENLENS_VIEWS_PATH rerun it here, shrunk)."""
    assert_long_ok(run_model_long(PIECE_JS, tmp_path, index=PIECE_INDEX))
