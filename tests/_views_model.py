"""Model-based tests of the page's views (bug hunt, phase 2): fast-check drives a real view under the fake DOM of
tests/_views.py, with a scheduler that decides in which order the fake server's answers arrive.

One piece (a view, its fake server, its commands and properties) is a JavaScript object a test file defines after
`RUNNER`; `run_model(piece_js, tmp, index=…)` runs it in one Node process and returns what `Scenarios` returns: the
scenario "model" (the property run) and one scenario "reg:<name>" per entry of the piece's REGRESSIONS. A scenario's
value is {ok, stats, report}: the runner never throws, so the Python test asserts `ok` and shows `report`.

Profiles (what a run is, section 5 of the spec): `ci` (CI set: 40 runs of up to 20 commands, a fixed seed, no
shrinking), `ci-win` (the same, 20 runs, on Windows), `here` (the same as `ci`, but a failure is shrunk for up to 90 s),
`long` (ENLENS_LONG_RANDOM=1: 3000 runs of up to 40 commands in 6 Node processes of 500, each with its own random seed that is
printed, a 600 s limit per piece: lib.js keeps a page's elements in module state that nothing here can clear, about 1 MB a
run, so a process of 3000 runs would hold 3 GB).
ENLENS_VIEWS_SEED and ENLENS_VIEWS_PATH rerun a failure of the nightly run here.

A failure prints the seed and path, and a line of the shape `{ name, fails, scheduler, steps }` that can be pasted into
the piece's REGRESSIONS to keep it as a plain test (no replay script).
"""
from __future__ import annotations

import os
import random
import sys
from pathlib import Path

from _views import FC_ENTRY, run_views

BASE_SEED = 20261119


def profile(index: int, *, long: bool = False) -> dict:
    """The profile of this run (see the module's docstring): `long` is asked for by the nightly's test, never by the others."""
    ci = bool(os.environ.get("CI"))
    if long:
        p = {"name": "long", "numRuns": 500, "maxCommands": 40, "shrink": False, "timeCap": 100_000,
             "seed": random.SystemRandom().randrange(1, 2**31)}
    elif ci:
        p = {"name": "ci-win" if sys.platform == "win32" else "ci", "numRuns": 20 if sys.platform == "win32" else 40,
             "maxCommands": 20, "shrink": False, "timeCap": 0, "seed": BASE_SEED + index}
    else:
        p = {"name": "here", "numRuns": 40, "maxCommands": 20, "shrink": True, "timeCap": 90_000, "seed": BASE_SEED + index}
    if os.environ.get("ENLENS_VIEWS_SEED"):
        p["seed"] = int(os.environ["ENLENS_VIEWS_SEED"])
    p["path"] = os.environ.get("ENLENS_VIEWS_PATH") or None
    if long and p["path"]:   # a nightly failure rerun here: the nightly's sizes, and now it is shrunk (for up to 90 s)
        p.update(shrink=True, timeCap=0, shrinkCap=90_000)
    # ENLENS_VIEWS_STRICT=3,5 puts the known findings FOUND-3 and FOUND-5 back into the properties (their exclusions off)
    p["strict"] = [int(x) for x in os.environ.get("ENLENS_VIEWS_STRICT", "").split(",") if x.strip()]
    # the windows profile is its own: `ci-win` can be asked for here (ENLENS_VIEWS_PROFILE=ci-win) to measure it
    if os.environ.get("ENLENS_VIEWS_PROFILE") == "ci-win":
        p.update(name="ci-win", numRuns=20, maxCommands=20, shrink=False, timeCap=0)
    return p


def run_model(piece_js: str, tmp: Path, *, index: int, regressions: bool = True, long: bool = False):
    """Run a piece (its JavaScript, after RUNNER) and its REGRESSIONS in one Node process."""
    prof = profile(index, long=long)
    assert FC_ENTRY.is_file(), f"fast-check is not installed ({FC_ENTRY} is missing): run `npm ci --prefix tests/js` (Node 22.12 or later)"
    tail = 'await scenario("model", () => runModel(PIECE));\n'
    if regressions and prof["name"] != "long":
        tail += 'for (const e of REGRESSIONS) await scenario("reg:" + e.name, () => runEntry(PIECE, e));\n'
    consts = {"FC_URL": FC_ENTRY.as_uri(), "PROFILE": prof, "PIECE_INDEX": index}
    return run_views(RUNNER + piece_js + tail, tmp, consts=consts, timeout=1500 if prof["name"] == "long" else 600)


LONG_CHUNKS = 6


def run_model_long(piece_js: str, tmp: Path, *, index: int) -> list:
    """The long profile: LONG_CHUNKS processes of 500 runs, each with a seed of its own; stops at the first that fails."""
    out = []
    for k in range(LONG_CHUNKS):
        folder = tmp / f"chunk{k}"
        folder.mkdir()
        out.append(run_model(piece_js, folder, index=index, regressions=False, long=True))
        if not out[-1]["model"]["ok"]:
            break
    return out


def assert_long_ok(results: list) -> None:
    """The long run: print every chunk's statistics line (and so its seed), fail with the report of the first chunk that failed."""
    for r in results:
        assert_ok(r["model"])


def assert_ok(result) -> None:
    """Print the statistics line (pytest -s shows it) and fail with the report when the run did not hold."""
    print("\n" + result["stats"])
    assert result["ok"], "\n" + result["report"]


RUNNER = r"""
// ---- the model runner (tests/_views_model.py) ----------------------------------------------------------------------
const FC = (await import(FC_URL)).default;
const realNow = Date.now.bind(Date);
const require_fs = () => process.getBuiltinModule("node:fs");   // for ENLENS_VIEWS_TRACE, a file that lists each command and the calls pending
const nodeMajor = Number(process.versions.node.split(".")[0]), nodeMinor = Number(process.versions.node.split(".")[1]);
if (nodeMajor < 22 || (nodeMajor === 22 && nodeMinor < 12)) throw new Error(`the page's model tests need Node 22.12 or later; this is ${process.version}`);

class PropertyFailed extends Error { constructor(code, words) { super(`${code} ${words}`); this.code = code; this.words = words; } }
const NAMES = new Map();   // a constant of the piece's, by its value: a command prints it by name, as it was written
const nameConst = (obj) => { for (const [k, v] of Object.entries(obj)) { globalThis[k] = v; NAMES.set(v, k); } };
const src = (v) => (v instanceof RegExp ? String(v) : typeof v === "string" && NAMES.has(v) ? NAMES.get(v) : JSON.stringify(v));
// a command: `check(w)` is "can a person do it now", `run(w)` does it; toString() is its own source text
const OFF_PAGE = ["release", "tick", "back", "switchTo", "quiet"];   // what a person can do whether or not the page is open
function cmd(kind, args, check, run, extra = {}) {
  const key = `${kind}(${args.map(src).join(", ")})`;
  return { kind, args, key, check: (w) => (OFF_PAGE.includes(kind) || w.mounted) && check(w), run, ...extra, toString() { return `C.${key}`; } };
}
const tag = (x) => "T" + String(Array.from(String(x)).reduce((a, c) => (a * 31 + c.charCodeAt(0)) % 10000, 7)).padStart(4, "0");
const lines = (text) => String(text).split(/\r?\n/).map((x) => x.trim()).filter(Boolean);
const flat = (x) => String(x || "").replace(/\s+/g, " ").trim();
const TICKS = [0, 120, 350, 500, 1000, 2600, 5200];   // the debounces (350, 400, 500), watchJob (500), a toast (2500), armWait (5000)

let currentW = null;
const ssWrites = [];
for (const m of ["setItem", "removeItem"]) {
  const orig = sessionStorage[m].bind(sessionStorage);
  sessionStorage[m] = (k, v) => { ssWrites.push({ key: String(k), value: m === "setItem" ? String(v) : null, project: currentW && currentW.project, mounted: !!(currentW && currentW.mounted) }); return orig(k, v); };
}

// ---- the world of one run
function newWorld(piece, scheduler, fails, runIndex, world) {
  clock.now = 0;
  Date.now = () => 1.7e12 + runIndex * 1e9 + clock.now;
  LIB.App.lastRun = null; LIB.Connection.down = false; LIB.App.listeners.clear();
  ssWrites.length = 0;
  const t = newRun(piece.name);
  const w = { t, s: scheduler, piece, runIndex, world, project: "Study", mounted: false, gateOn: false, mountSeq: 0, log: [], skipped: 0, shapes: new Set(),
    model: {}, fieldText: {}, skipKinds: {}, ci: 0, leftAtN: null, leftNavs: 0, leftWrites: 0, switchedAtN: null, navsSeen: 0, writesSeen: 0, view: null };
  currentW = w;
  t.gate = async (c) => {
    c.mount = w.mountSeq; c.cmd = w.ci;
    if (w.piece.onSend) w.piece.onSend(w, c);   // the app takes a snapshot of what it will answer when the request arrives (the answer may be delivered late)
    if (w.piece.failable && w.gateOn && w.piece.failable.test(`${c.method} ${c.path}`)) c.nf = w.nFailable = (w.nFailable === undefined ? 0 : w.nFailable + 1);
    if (!w.gateOn) return undefined;
    await w.s.schedule(Promise.resolve(), `${c.method} ${c.path.slice(0, 70)}`);
    // `n` is the n-th call sent in the run; a piece with `failable` counts only the calls it matches (settings: the saves, so a
    // failure does not fall on a poll)
    const f = fails.find((x) => x.n === (w.piece.failable ? c.nf : c.n));
    return f ? (f.how === "down" ? t.down() : t.fail(500, "database is locked")) : undefined;
  };
  return w;
}

async function mount(w, project) {
  w.gateOn = false;
  w.project = project;
  w.mountSeq++;
  await w.piece.render(w.t, w);
  w.view = w.t.view;
  w.mounted = true; w.leftAtN = null; w.mountReleased = w.t.released;   // answers let through before this page was drawn
  w.gateOn = true;
}
function leave(w) {
  try { if (typeof w.t.cleanup === "function") w.t.cleanup(); } catch (e) { report(e); }
  w.t.cleanup = null;
  w.model.held = null;   // a field typed in goes with its page
  if (w.t.view) w.t.view.remove();
  w.mounted = false;
  w.leftAtN = w.t.calls.length; w.leftNavs = navs.length; w.leftWrites = ssWrites.length;
}

// ---- the shared commands
const pending = (w) => w.t.calls.filter((c) => c.done === null);
const C = {
  release: () => cmd("release", [], (w) => w.s.count() > 0, async (w) => { await w.s.waitOne(); await w.t.settle(0); }),
  tick: (ms) => cmd("tick", [ms], () => true, async (w) => { await w.t.settle(ms); }),
  leave: () => cmd("leave", [], (w) => w.mounted && !(w.piece.busy && w.piece.busy(w)), async (w) => { if (pending(w).length) { w.shapes.add("left-pending"); } leave(w); }),
  back: () => cmd("back", [], (w) => !w.mounted, async (w) => { await mount(w, w.project); if (w.piece.onBack) w.piece.onBack(w); }),
  switchTo: (name) => cmd("switchTo", [name], (w) => w.project !== name && !(w.mounted && w.piece.busy && w.piece.busy(w)), async (w) => {
    if (w.mounted) { if (pending(w).length) { w.shapes.add("left-pending"); w.shapes.add("switched"); } leave(w); }
    w.t.state({ projects: [{ name: "Study" }, { name: "Other" }], settings: w.piece.settings }, { project: name });
    w.switchedAtN = name === "Other" ? w.t.calls.length : null;   // P2 is about leaving Study for Other
    await mount(w, name);
  }),
  quiet: () => cmd("quiet", [], () => true, async (w) => { await quiesce(w); checkQuiet(w); }),
};

// ---- properties: P0 to P2 for every piece, the piece's own beside them
function checkAlways(w, where) {
  const t = w.t;
  if (w.piece.observe) w.piece.observe(w);   // what a piece wants to see as answers come in (an error shown, say)
  // an error that is a known finding is left out (`allowErrors`: {finding number: RegExp}), as for P1 and P2
  const bad = errors.filter((e) => !Object.entries(w.piece.allowErrors || {}).some(([id, rx]) => !w.strict.has(Number(id)) && rx.test(e)));
  if (bad.length) throw new PropertyFailed("P0", `no error: the page logged ${bad[0].slice(0, 300)}`);
  if (t.unexpected.length) throw new PropertyFailed("P0", `no call without an answer: ${t.unexpected[0]}`);
  const own = w.piece.own;
  // a known finding is left out of P1 and P2 so the hunt goes on (`skipStale`); its own regression test puts it back
  const known = (c) => Object.entries(w.piece.skipStale || {}).some(([id, rx]) => !w.strict.has(Number(id)) && rx.test(`${c.method} ${c.path}`))
    || !!(w.piece.pressed && w.piece.pressed(w, c));   // a call the person's own press asked for, whichever page it was on
  if (!w.mounted && w.leftAtN !== null) {
    const late = t.calls.slice(w.leftAtN).filter((c) => own.test(`${c.method} ${c.path}`) && !known(c));
    if (late.length) throw new PropertyFailed("P1", `a left page goes quiet: it sent ${late[0].method} ${late[0].path.slice(0, 80)} after the person left`);
    if (navs.length > w.leftNavs) throw new PropertyFailed("P1", `a left page goes quiet: location.hash became ${navs[navs.length - 1]} after the person left`);
    const wr = ssWrites.slice(w.leftWrites).filter((x) => w.piece.keys.test(x.key));
    if (wr.length) throw new PropertyFailed("P1", `a left page goes quiet: it wrote ${wr[0].key} to sessionStorage after the person left`);
  }
  if (w.switchedAtN !== null) {
    const stale = t.calls.slice(w.switchedAtN).filter((c) => /\/projects\/Study(\/|\?|$)/.test(c.path) && !known(c));
    if (stale.length) throw new PropertyFailed("P2", `after a switch to Other no call names Study: ${stale[0].method} ${stale[0].path.slice(0, 80)}`);
  }
  for (const p of w.piece.always) { const bad = p.check(w); if (bad) throw new PropertyFailed(p.code, `${p.words}: ${bad}`); }
}
function checkQuiet(w) {
  if (!w.mounted) return;
  for (const p of w.piece.quiet) { const bad = p.check(w); if (bad) throw new PropertyFailed(p.code, `${p.words}: ${bad}`); }
}

// ---- quiet: every fake job ended, every answer let through, nothing new sent but the piece's polls
async function quiesce(w) {
  const t = w.t, s = w.s;
  let quiet = false;
  for (let round = 0; round < 20; round++) {
    const before = t.calls.length;
    w.piece.server.settle(w);
    while (s.count()) { await s.waitOne(); await t.settle(0); if (w.piece.observe) w.piece.observe(w); }
    await t.settle(6000);
    const sent = t.calls.slice(before).filter((c) => !(w.piece.poll && w.piece.poll.test(`${c.method} ${c.path}`)));
    if (!sent.length) { quiet = true; break; }
  }
  while (s.count()) { await s.waitOne(); await t.settle(0); if (w.piece.observe) w.piece.observe(w); }
  if (!quiet) w.capped = true;
  checkAlways(w);
}

// ---- the shapes of one run, from its call log and its command log
const kindOf = (c) => `${c.method} ${c.path.split("?")[0]}`;
function shapesOf(w) {
  const calls = w.t.calls, out = new Set(w.shapes);
  const byKind = new Map();
  for (const c of calls) { if (!byKind.has(kindOf(c))) byKind.set(kindOf(c), []); byKind.get(kindOf(c)).push(c); }
  for (const list of byKind.values()) {
    for (let i = 0; i < list.length; i++) for (let j = i + 1; j < list.length; j++) {
      const a = list[i], b = list[j];
      if (a.done !== null && b.done !== null && b.done < a.done) out.add("overtaken");
      if (a.failed && !b.failed && b.done !== null && a.done !== null && b.done > a.done) out.add("fail-retry");
    }
  }
  if (w.piece.shapes) for (const x of w.piece.shapes(w)) out.add(x);
  return out;
}

// the commands of one run, in order
async function execute(piece, cmds, scheduler, fails, runIndex, strict = PROFILE.strict || [], world = {}) {
  const w = newWorld(piece, scheduler, fails, runIndex, world);
  w.strict = new Set(strict);   // the findings whose exclusions are off: a piece leaves out a known finding unless its number is here
  const t0 = performance.now();
  if (process.env.ENLENS_VIEWS_TRACE) require_fs().appendFileSync(process.env.ENLENS_VIEWS_TRACE, `run ${runIndex} rss ${Math.round(process.memoryUsage().rss / 1048576)} MB\n`);
  try {
    await piece.setup(w.t, w);
    await mount(w, "Study");
    checkAlways(w);
    w.ci = 0;
    const done = [];
    for (const c of cmds) {
      w.ci++;
      if (!c.check(w)) { w.skipped++; w.skipKinds[c.kind] = (w.skipKinds[c.kind] || 0) + 1; continue; }
      // a field typed in while a call that carried its earlier text is pending
      if (c.typed) {
        const before = (w.fieldText[c.typed.field] || "").trim();
        if (before && w.t.calls.some((x) => x.done === null && (decodeURIComponent(x.path) + JSON.stringify(x.body)).includes(before))) w.shapes.add("typed-while-waiting");
        w.fieldText[c.typed.field] = c.typed.text;
      }
      // the same command twice while the first one's call is pending
      const prev = [...done].reverse().find((x) => x.key === c.key);
      if (prev && w.t.calls.slice(prev.n0).some((x) => x.done === null)) w.shapes.add("twice-pending");
      const entry = { key: c.key, n0: w.t.calls.length };
      done.push(entry);
      if (piece.beforeCommand) piece.beforeCommand(w, c);
      if (process.env.ENLENS_VIEWS_TRACE) require_fs().appendFileSync(process.env.ENLENS_VIEWS_TRACE, `${w.runIndex} #${w.ci} ${c} pending=[${pending(w).map((x) => x.n + ":" + x.method + " " + x.path.split("?")[0].replace("/api/projects/", "")).join(", ")}] mounted=${w.mounted}\n`);
      try { await c.run(w); } catch (e) { if (e instanceof PropertyFailed) throw e; throw new PropertyFailed("P0", `${c} threw ${String((e && e.message) || e).slice(0, 200)}`); }
      w.ranCommands = (w.ranCommands || 0) + 1;
      checkAlways(w);
    }
    await quiesce(w);
    checkQuiet(w);
    if (w.s.count() !== 0) throw new PropertyFailed("P0", `answers were left pending: ${w.s.count()}`);
    return w;
  } finally {
    if (w.mounted) leave(w);   // a page left standing would keep its listeners into the next run
    w.ms = performance.now() - t0;
    Date.now = realNow;
    w.finalShapes = shapesOf(w);
    if (w.piece.after) w.piece.after(w);   // for a person looking into a failure (see ENLENS_VIEWS_TRACE)
    LASTW = w;
    w.t.gate = null; w.t.cleanup = null; w.view = null;   // nothing a scheduler keeps (its tasks are kept for its report) may hold a whole page
  }
}
let LASTW = null;

// ---- the statistics
const STATS = () => ({ skipKinds: {}, runs: 0, commands: 0, skipped: 0, answers: 0, overtaken: 0, failed: 0, ms: 0, caps: 0, allSkipped: 0, shapes: {} });
const addStats = (S, w) => {
  S.runs++; S.commands += (w.ranCommands || 0) + w.skipped; S.skipped += w.skipped;
  S.allSkipped += (w.ranCommands || 0) === 0 ? 1 : 0;
  const calls = w.t.calls;
  S.answers += calls.filter((c) => c.done !== null).length; S.failed += calls.filter((c) => c.failed).length;
  const k = new Map(); for (const c of calls) { if (!k.has(kindOf(c))) k.set(kindOf(c), []); k.get(kindOf(c)).push(c); }
  for (const l of k.values()) for (let i = 0; i < l.length; i++) if (l.slice(i + 1).some((b) => l[i].done !== null && b.done !== null && b.done < l[i].done)) S.overtaken++;
  S.ms += w.ms; if (w.capped) S.caps++;
  for (const [k, n] of Object.entries(w.skipKinds)) S.skipKinds[k] = (S.skipKinds[k] || 0) + n;
  for (const x of w.finalShapes) S.shapes[x] = (S.shapes[x] || 0) + 1;
};
const fmtN = (n) => n.toLocaleString("en-GB");
function statLines(piece, S, prof) {
  const rss = Math.round(process.memoryUsage().rss / 1048576);
  const head = `views model ${piece.name} [${prof.name}${prof.name === "long" ? `, seed ${prof.seed}` : ""}]: ${S.runs} runs, ${fmtN(S.commands)} commands (${fmtN(S.skipped)} skipped), ${fmtN(S.answers)} answers (${fmtN(S.overtaken)} overtaken, ${fmtN(S.failed)} failed), ${(S.ms / 1000).toFixed(1)} s, rss ${rss} MB, quiesce cap ${S.caps}, runs with every command skipped ${S.allSkipped}`;
  const shapes = Object.entries(piece.shapeMins).map(([name, min]) => `${name} ${Math.round(100 * (S.shapes[name] || 0) / Math.max(1, S.runs))}% (min ${min})`);
  return head + "\n  shapes: " + shapes.join(" · ") + "\n  skipped by command: " + Object.entries(S.skipKinds).map(([k, n]) => `${k} ${n}`).join(" · ");
}
function shapeShortfall(piece, S) {
  const low = Object.entries(piece.shapeMins).filter(([name, min]) => 100 * (S.shapes[name] || 0) / Math.max(1, S.runs) < min);
  return low.map(([name, min]) => `${name} formed in ${Math.round(100 * (S.shapes[name] || 0) / Math.max(1, S.runs))}% of the runs, under ${min}%`);
}

const callLog = (w) => (w ? w.t.calls : []).slice(-18).map((c) => `    #${c.n} (command ${c.cmd}, page ${c.mount}) ${c.method} ${c.path.slice(0, 90)}${c.method !== "GET" && c.body ? " " + JSON.stringify(c.body).slice(0, 70) : ""} -> ${c.done === null ? "never answered" : c.failed ? `answer ${c.done} FAILED` : `answer ${c.done}`}`).join("\n");

// ---- running the property
const orderOf = (s) => [...String(s).matchAll(/\$\{(\d+)\}/g)].map((m) => Number(m[1]));
const failsText = (fails) => `[${fails.map((f) => `{ n: ${f.n}, how: ${JSON.stringify(f.how)} }`).join(", ")}]`;
function pasteOf(piece, error, s, cmds, fails, world) {
  const steps = cmds.map(String).join(",\n    ");
  return `  { name: ${JSON.stringify(`${error.code} ${error.words.split(":")[0]}`.slice(0, 90))}, fails: ${failsText(fails)},${Object.keys(world).length ? ` world: ${JSON.stringify(world)},` : ""} scheduler: FC.${String(s)},\n    steps: [\n    ${steps}] },`;
}
async function replayAlone(piece, cmds, s, fails, world) {
  const order = orderOf(s);
  try { await execute(piece, cmds, FC.schedulerFor(order), fails, 10000 + (++SEQ), PROFILE.strict || [], world); return "no (it passed)"; }
  catch (e) { return e instanceof PropertyFailed ? "yes" : `no (${String(e && e.message).slice(0, 80)})`; }
}

// lib.js keeps a little between runs that this runner cannot clear (a project's first wait for Claude Code, a cache: all
// stamped with Date.now). A run that is the first of its process would meet them empty, every other run would meet them
// old; one throw-away run first makes every real run, a replay in a fresh process included, meet them old.
let warmed = false;
let SEQ = 0;   // every run after the model's own has a run index above all before it, so Date.now never goes back to a cache of an earlier run
async function warmUp(piece) {
  if (warmed) return;
  warmed = true;
  for (const waiting of [true, false]) {
    try { await execute(piece, [], FC.schedulerFor([]), [], -1, [], { waiting }); } catch (_) { /* only the state it leaves matters */ }
  }
  errors = [];
}

async function runModel(piece) {
  await warmUp(piece);
  const prof = PROFILE;
  const S = STATS();
  let idx = 0;
  // single commands, and short motifs (a burst of typing, typing then leaving…) that make the input shapes form: a motif is
  // generated as a list of the same plain commands, so a failure still prints as one list of steps
  const worldArb = piece.worldArb ? piece.worldArb() : FC.constant({});
  const failsArb = FC.array(FC.record({ n: piece.failable ? FC.integer({ min: 0, max: piece.failMax || 5 }) : FC.oneof({ weight: 4, arbitrary: FC.integer({ min: 5, max: 20 }) }, { weight: 1, arbitrary: FC.integer({ min: 0, max: 40 }) }), how: FC.constantFrom("500", "down") }), { minLength: piece.minFails || 1, maxLength: 3 });
  // the commands may depend on the world (which tab of Settings is open): the world is drawn first
  const commandsFor = (world) => {
    const single = piece.arbs(world).map(([weight, arbitrary]) => ({ weight, arbitrary: arbitrary.map((c) => [c]) }));
    const motifs = (piece.motifs ? piece.motifs(world) : []).map(([weight, arbitrary]) => ({ weight, arbitrary }));
    return FC.array(FC.oneof(...single, ...motifs), { minLength: 3, maxLength: Math.ceil(prof.maxCommands / 2) }).map((xs) => xs.flat().slice(0, prof.maxCommands));
  };
  const inputArb = worldArb.chain((world) => FC.tuple(commandsFor(world), failsArb).map(([cmds, fails]) => [cmds, fails, world]));
  const property = FC.asyncProperty(FC.scheduler(), inputArb, async (s, [cmds, fails, world]) => {
    const w = await execute(piece, cmds, s, fails, idx++, PROFILE.strict || [], world);
    addStats(S, w);
  });
  const params = { seed: prof.seed, numRuns: prof.numRuns, endOnFailure: true, verbose: 0 };
  if (prof.path) { params.path = prof.path; params.numRuns = Number(prof.path.split(":")[0]) + 1; }   // a nightly failure, rerun: the path names its run
  if (prof.timeCap && prof.name === "long") params.interruptAfterTimeLimit = prof.timeCap;
  let result = await FC.check(property, params);
  let shrunk = "no";
  const first = result;
  if (result.failed && prof.shrink) {
    const keep = JSON.stringify(S);
    const again = await FC.check(property, { seed: result.seed, path: result.counterexamplePath, numRuns: 1, endOnFailure: false, interruptAfterTimeLimit: prof.shrinkCap || prof.timeCap || 90000, verbose: 0 });
    if (again.failed) { result = again; shrunk = `yes, ${again.numShrinks} steps${again.interrupted ? ", interrupted" : ""}`; }
    Object.assign(S, JSON.parse(keep));
  }
  errors = [];
  const stats = statLines(piece, S, prof);
  if (result.failed) {
    const [s, [cmds, fails, world]] = result.counterexample;
    const err = result.errorInstance instanceof PropertyFailed ? result.errorInstance : new PropertyFailed("P0", String(result.errorInstance && result.errorInstance.stack || result.errorInstance).slice(0, 400));
    const alone = await replayAlone(piece, cmds, s, fails, world);
    errors = [];
    const log = callLog(LASTW);
    const report = `views model FAILED: ${piece.name}, ${err.code} ${err.words}\n  seed ${result.seed}, path "${result.counterexamplePath}", run ${first.numRuns} of ${prof.numRuns} (shrunk: ${shrunk})     replays alone: ${alone}\n`
      + `  commands: ${cmds.length}, answers failing: ${failsText(fails)}\n`
      + `  rerun here: ${prof.name === "long" ? "ENLENS_LONG_RANDOM=1 " : ""}ENLENS_VIEWS_SEED=${result.seed} ENLENS_VIEWS_PATH="${result.counterexamplePath}" python -m pytest tests/<this file> -s -q -k ${prof.name === "long" ? "long" : "model"}  (it shrinks, for up to 90 s)\n`
      + `  the last calls of that run:\n${log}\n`
      + `paste into REGRESSIONS in this test file:\n${pasteOf(piece, err, s, cmds, fails, world)}\n${stats}`;
    return { ok: false, stats, report };
  }
  const low = shapeShortfall(piece, S);
  const capShare = S.caps / Math.max(1, S.runs);
  const problems = [];
  if (low.length) problems.push(`input shapes that did not form often enough: ${low.join("; ")}`);
  if (capShare > 0.05) problems.push(`the page did not go quiet in ${S.caps} of ${S.runs} runs (above 5%)`);
  if (result.interrupted) problems.push(`interrupted by the time limit after ${result.numRuns} runs (not a failure)`);
  if (result.interrupted && !problems.filter((x) => !/interrupted/.test(x)).length) return { ok: true, stats, report: stats };
  if (problems.length) return { ok: false, stats, report: `views model FAILED: ${piece.name}, ${problems.join("; ")}\n${stats}` };
  return { ok: true, stats, report: stats };
}

// a pasted entry: its commands, its answers' fates and its scheduler, run once through the same code
async function runEntry(piece, e) {
  await warmUp(piece);
  try {
    await execute(piece, e.steps, e.scheduler, e.fails || [], 10000 + (++SEQ), [...(e.strict || []), ...(PROFILE.strict || [])], e.world || {});
    errors = [];
    return { ok: true, stats: "", report: `${e.name} held` };
  } catch (err) {
    errors = [];
    if (err instanceof PropertyFailed) return { ok: false, stats: "", report: `${e.name}: ${err.words}\n  the last calls of that run:\n${callLog(LASTW)}` };
    throw err;
  }
}

// ---- the fake server's pieces every piece uses
function jobsOf(server, project) { return [...server.jobs.values()].filter((j) => !project || j.project === project); }
"""
