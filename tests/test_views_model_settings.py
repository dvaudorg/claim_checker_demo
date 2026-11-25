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
    if (name === "strictness") w.model.lastStrict = value;   // S1: what the person last chose is what the app keeps
    if (c.kind === "range") await w.t.type(el, value);
    else if (c.kind === "switch") await w.t.click(el);
    else await w.t.click(radios(w, c).find((r) => r.textContent.trim() === value));
  }),
});

// "Back to normal (60%)": a pick of the strictness that a person may make while the slider (or the app) already shows 60%
Object.assign(C, {
  normal: () => cmd("normal", [], (w) => !!element(w, "strictness") && w.t.field("Back to normal (60%)", { within: w.view }) !== undefined, async (w) => {
    w.model.sets = (w.model.sets || 0) + 1;
    w.model.lastStrict = 0.6;
    await w.t.click("Back to normal (60%)", { within: w.view });
  }),
});

// the controls of the tab that is open: Checking (basics) or AI
const SET_ARBS = (world) => (world.ai ? [
  FC.constantFrom("Slower", "Normal", "Faster").map((v) => C.set("speed", v)),
  FC.constantFrom("Energy efficient", "Balanced", "Intelligence").map((v) => C.set("thought", v)),
] : [
  FC.constantFrom(0.5, 0.65, 0.7).map((v) => C.set("strictness", v)),
  FC.constant(C.normal()),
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
  always: [
    { code: "S5", words: "the saves of settings go one at a time", check(w) {
      // FOUND-16 (fixed in phase 2): a save waits for the one before it, so two are never on their way at once
      const on = w.t.calls.filter((c) => c.method === "PUT" && c.path === "/api/settings" && c.done === null);
      return on.length > 1 ? `${on.length} saves of settings are on their way at once` : null;
    } },
  ],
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
  // overtaken: 30 before phase 2. The saves of settings now go one at a time (FOUND-16), so two saves of one setting can no longer be answered the
  // other way round; what still overtakes is the reads of the page (the polls, the strictness changes it asks for), which is about a tenth of the runs
  shapeMins: { overtaken: 5, "left-pending": 20, "fail-retry": 15, "twice-pending": 20 },
};

// FOUND-15, 16 and 17 (fixed in phase 2): a failed save puts a Basics control back, saves go one at a time, and a save answered after the
// person came back reaches the page drawn again; their regression entries below keep them.

// S1 (and S4): every control shows the setting it keeps, in the page's own state and in the app
function checkControls(w, code) {
  const app = w.t.LIB.App.settings();
  for (const [name, c] of Object.entries(CONTROLS)) {
    const el = element(w, name); if (!el) continue;
    const puts = keyed(w, c);
    // the newest save of this setting failed: S3 says what to expect then (an earlier one that failed changes nothing: the later is the one kept)
    if (puts.length && puts[puts.length - 1].failed) continue;
    const want = server.settings[c.key], shown = shownValue(w, name);
    if (shown !== want) return `${name} shows ${JSON.stringify(shown)}, the app keeps ${JSON.stringify(want)}`;
    // the person's last pick of the strictness is what the app keeps (a pick that equals what the app keeps then is still a pick)
    if (code === "S1" && name === "strictness" && w.model.lastStrict !== undefined && want !== w.model.lastStrict) return `the person's last pick of strictness was ${JSON.stringify(w.model.lastStrict)}, the app keeps ${JSON.stringify(want)}`;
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
    const want = server.settings[c.key], shown = shownValue(w, name);
    if (shown !== want) return `${name} was not saved and shows ${JSON.stringify(shown)}; the app keeps ${JSON.stringify(want)}`;
  }
  return null;
}

const REGRESSIONS = [
  // what the runner printed with a fault planted for a moment in lib.js (latestPick: a failed pick puts the control back although a later pick
  // was made), recorded again in phase 2 (the saves go one at a time now, which changed the old schedule): the control is put back to the value saved
  // before while the later save then succeeds
  { name: "S1 each control shows what the app keeps", fails: [{ n: 1, how: "500" }], world: {"ai":true}, scheduler: FC.schedulerFor()`
      -> [task${1}] promise::PUT /api/settings resolved
      -> [task${2}] promise::PUT /api/settings resolved
      -> [task${3}] promise::PUT /api/settings resolved
      -> [task${4}] promise::GET /api/servers resolved`,
  steps: [
  C.set("thought", "Energy efficient"),
  C.tick(600),
  C.leave(),
  C.tick(1000),
  C.back(),
  C.release(),
  C.set("speed", "Normal"),
  C.set("speed", "Slower"),
  C.set("speed", "Faster"),
  C.release(),
  C.release(),
  C.release(),
  C.tick(0),
  C.tick(0)] },
  // the findings of phase 2, fixed: each one replays as the run that found it, and now passes
  { name: "fixed FOUND-15 a failed save on Basics leaves the control showing what the app did not keep", fails: [{ n: 1, how: "500" }], world: {"ai":false}, scheduler: FC.schedulerFor()`
      -> [task${1}] promise::PUT /api/settings resolved
      -> [task${2}] promise::PUT /api/settings resolved`,
  steps: [
  C.set("decompose", false),
  C.set("k", 4),
  C.set("k", 4),
  C.set("k", 8),
  C.release(),
  C.release(),
  C.release(),
  C.set("synonyms", false)] },
  // re-recorded in phase 2: the saves go one at a time, so two answers cannot be turned round; the replay makes the picks of the old run and lets
  // the answers through in order. It fails (with the old page) ONLY through S5, the property that checks the "one at a time": do not loosen S5
  // without seeing this entry go with it
  { name: "fixed FOUND-16 two saves of one setting answered the other way round leave the older value in the app", fails: [{ n: 0, how: "down" }], world: {"ai":true}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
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
  { name: "fixed FOUND-17 a save answered after the person came back leaves the control showing the old value", fails: [{ n: 0, how: "500" }], world: {"ai":false}, scheduler: FC.schedulerFor()`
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
  // R-1 of the review of the fixes: a save of the page left, answered while the page drawn again has a save of its own waiting behind it: when that one
  // has answered the page shows what the app keeps (S1)
  { name: "fixed R-1 a save of the page left, answered while the new page has a save waiting", fails: [], world: {"ai":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.set("strictness", 0.5),
    C.leave(),
    C.back(),
    C.set("k", 4),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // triage views-rs (a long run, seed 1346931777, path "82"): two picks of the strictness, the person leaves before the first is answered and
  // comes back; the left page's slider goes on to save the newer pick, which was counted as the new page's own save, so the new page, drawn
  // before it, was not shown it (FOUND-17's sync passed over it). Cut by hand from the shrunk run (its failed save of k played no part)
  { name: "S1 a strictness picked before leaving and saved after the return shows on the page drawn again", fails: [], world: {"ai":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.set("strictness", 0.65),
    C.set("strictness", 0.5),
    C.leave(),
    C.release(),
    C.back()] },
  // triage views-rs (the long run after the fix above, seed 1724632494, path "168"): a strictness picked, the person leaves before it is
  // answered and comes back, and picks another: the left page's slider put its older pick back over the newer one (it saves until the app
  // keeps its own pick). Cut by hand from the shrunk run
  { name: "S1 a strictness picked after coming back is not put back by the page left", fails: [], world: {"ai":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.set("strictness", 0.7),
    C.leave(),
    C.back(),
    C.set("strictness", 0.5),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // review of triage views-rs (a long run, seed 939175526, path 201:14:14:2:7:8:20): a strictness pick waiting for the loop's next turn was not
  // counted in the page's saves on their way, so the sync of a save answered meanwhile (the left page's) put the slider to the value just kept,
  // and nothing put it back to the pick that was then saved
  { name: "S1 a waiting strictness pick is the page's own: the sync of a save answered meanwhile does not move the slider", fails: [{ n: 2, how: "down" }, { n: 1, how: "500" }], world: {"ai":false}, scheduler: FC.schedulerFor([1, 4, 3, 2, 6, 5, 7, 9, 8, 11, 13, 12, 10, 15, 14, 17, 16, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30]),
    steps: [
  C.set("strictness", 0.5),
  C.set("k", 4),
  C.set("strictness", 0.7),
  C.leave(),
  C.release(),
  C.release(),
  C.back(),
  C.set("per_doc", 1),
  C.set("synonyms", false),
  C.release(),
  C.back(),
  C.set("strictness", 0.5),
  C.set("strictness", 0.7),
  C.set("strictness", 0.65),
  C.release(),
  C.release(),
  C.release(),
  C.set("synonyms", true)] },
  // review of triage views-rs (finding 2): a strictness picked, the person leaves before it is answered and comes back, and presses "Back to normal
  // (60%)": the page's loop compared 0.6 with what the app kept (0.6), sent nothing, and the older pick landed over it
  { name: "S1 a pick made after coming back that equals what the app keeps is not lost to the page left", fails: [], world: {"ai":false}, scheduler: FC.schedulerFor([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39]),
    steps: [
    C.set("strictness", 0.7),
    C.leave(),
    C.back(),
    C.normal(),
    C.release(),
    C.release(),
    C.release(),
    C.release()] },
  // review of triage views-rs (a long run, seed 558364043, path 30:2:1:3, shrunk; already there before the batch): Slower picked, the page left and drawn again, the left page's
  // save answered, and Slower picked again on the new page whose save fails: the answer of the old page's save reached latestPick.kept while a pick was on its way and was not
  // remembered, so the failed pick put the control back to "normal" while the app keeps "slower"
  { name: "S3 a speed picked again after the page left saved it shows what the app keeps when that save fails", fails: [{ n: 2, how: "500" }], world: {"ai":true}, scheduler: FC.schedulerFor()`
-> [task${1}] promise::PUT /api/settings resolved
-> [task${2}] promise::PUT /api/settings resolved
-> [task${3}] promise::PUT /api/settings resolved
-> [task${4}] promise::GET /api/servers resolved
-> [task${5}] promise::GET /api/servers resolved`,
  steps: [
  C.set("thought", "Energy efficient"),
  C.set("speed", "Slower"),
  C.tick(600),
  C.leave(),
  C.tick(1000),
  C.back(),
  C.release(),
  C.tick(0),
  C.set("speed", "Slower")] },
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


# the findings of phase 2, fixed in views/settings.js (and lib.js): each replay of the run that found it passes now
FOUND = {
    15: "fixed FOUND-15 a failed save on Basics leaves the control showing what the app did not keep",
    16: "fixed FOUND-16 two saves of one setting answered the other way round leave the older value in the app",
    17: "fixed FOUND-17 a save answered after the person came back leaves the control showing the old value",
    "r1": "fixed R-1 a save of the page left, answered while the new page has a save waiting",
}


def _found(n):
    @needs_node
    @needs_fast_check
    def test(model):
        assert_ok(model["reg:" + FOUND[n]])

    test.__name__ = f"test_found_{n}"
    return test


for _n in FOUND:
    globals()[f"test_found_{_n}"] = _found(_n)


@needs_node
@needs_fast_check
def test_regression_a_strictness_saved_by_the_page_left_shows_on_the_page_drawn_again(model):
    """Triage views-rs: the strictness slider's saves made after the person left are its own page's (views/settings.js, save's `own`)."""
    assert_ok(model["reg:S1 a strictness picked before leaving and saved after the return shows on the page drawn again"])


@needs_node
@needs_fast_check
def test_regression_a_strictness_picked_after_coming_back_is_not_put_back_by_the_page_left(model):
    """Triage views-rs: only the slider moved last goes on saving (views/settings.js, STRICT_PICKED)."""
    assert_ok(model["reg:S1 a strictness picked after coming back is not put back by the page left"])


@needs_node
@needs_fast_check
def test_regression_a_waiting_strictness_pick_is_not_moved_by_the_sync_of_a_save_answered_meanwhile(model):
    """Review of triage views-rs: the slider of a page with a pick waiting is left alone by the sync (views/settings.js, showKept)."""
    assert_ok(model["reg:S1 a waiting strictness pick is the page's own: the sync of a save answered meanwhile does not move the slider"])


@needs_node
@needs_fast_check
def test_regression_a_pick_equal_to_what_the_app_keeps_is_not_lost_to_the_page_left(model):
    """Review of triage views-rs: the last pick is what the app keeps (views/settings.js, STRICT_SENT)."""
    assert_ok(model["reg:S1 a pick made after coming back that equals what the app keeps is not lost to the page left"])


@needs_node
@needs_fast_check
def test_regression_a_pick_whose_save_fails_goes_back_to_the_value_the_app_keeps(model):
    """Review of triage views-rs (seed 558364043): latestPick.kept remembers the value kept even while a pick is on its way (lib.js)."""
    assert_ok(model["reg:S3 a speed picked again after the page left saved it shows what the app keeps when that save fails"])


@pytest.mark.random
@pytest.mark.heavy
@pytest.mark.skipif(os.environ.get("ENLENS_LONG_RANDOM") != "1", reason="the long random run of the nightly (ENLENS_LONG_RANDOM=1)")
@needs_node
@needs_fast_check
def test_settings_long_random_run(tmp_path):
    """3000 runs of up to 40 commands, in 6 Node processes with a random seed each (printed in its statistics line, and with the
    path of a failure: ENLENS_VIEWS_SEED and ENLENS_VIEWS_PATH rerun it here, shrunk)."""
    assert_long_ok(run_model_long(PIECE_JS, tmp_path, index=PIECE_INDEX))
