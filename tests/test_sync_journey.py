"""Phase 2, family 2: one stateful journey of sync and merge between three copies of a project (a Hypothesis state machine).

What a team meets: three people each keep their own copy of one project; they add documents, check hypotheses, edit a
check's note, judge excerpts, rename and mark documents, keep notes and a codebook, and exchange their work through a
shared folder or a storage space, or as zip files (also with files that come twice, late, cut off, or from a computer
that is offline). Whatever the order, the copies must agree once everything has been exchanged, nobody's work may be
lost, and what the manual promises about whose version counts must hold.
The machine holds no model of ENLENS: it keeps a log of what each person did (`did`), compares the
copies with each other (the canonical picture, `canon`), and checks properties that must hold whatever happened.

HOW TO PASTE A FAILURE AS A REGRESSION TEST
-------------------------------------------
Hypothesis prints the step program of a failing example, for example

    state = SyncJourney()
    state.team(channel='folder', order=[0, 1, 2])
    state.check(p=0, claim_i=1, same_second=False)
    state.inv_copies()
    ...
    state.teardown()

Paste those lines as printed into a plain test of tests/test_hunt2_sync.py, named for the fault. Every argument is a
plain value and the machine builds its own team, server and guards, so the pasted function needs no fixture. The last
test of this file, `test_a_pasted_program_runs_outside_hypothesis`, is such a program.

Run it as `pytest tests/test_sync_journey.py -s` to see the examples, steps, seconds, megabytes written and the input
shapes formed. `ENLENS_LONG_RANDOM=1` runs the long, exploring profile (marked `heavy`).
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import io
import json
import math
import os
import shutil
import sys
import tempfile
import threading
import time
import unicodedata
import uuid
from collections import Counter
from pathlib import Path
from urllib.parse import quote

import pytest

pytest.importorskip("hypothesis")

from helpers import same_programs_alone  # noqa: E402
from hypothesis import HealthCheck, Phase, settings  # noqa: E402
from hypothesis import event, note, strategies as st  # noqa: E402
from hypothesis.database import DirectoryBasedExampleDatabase  # noqa: E402
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, precondition, rule, run_state_machine_as_test  # noqa: E402

import writemeter  # noqa: E402  (tools/, on the path through conftest)
from owner_helpers import TEXTS  # noqa: E402
from roles_helpers import OLD  # noqa: E402
from test_app import Api  # noqa: E402
# the pilot's ways, imported and not copied: the stand-in grader, NFC, the shrink caps, and the switches
from test_pilot_journey import CI, LONG, SHRINKS, Grader as _PilotGrader, _cap_shrinking, nfc  # noqa: E402,F401

# the long profile's failing examples are kept in a database of this machine's own: the pilot's holds the pilot's, and an
# example saved for another machine (or an older version of this one) replays as a "flaky" data generation
DB = DirectoryBasedExampleDatabase(str(Path(__file__).resolve().parent.parent / ".pytest_cache" / "hypothesis-sync"))

# ---------------------------------------------------------------------------------------------------------------------
# Settings (as the pilot's): sync-ci (derandomised, never shrinks, ~20 s here), sync-win (the same, smaller: Windows runners
# are about 11 times slower), sync-long (the nightly hunt: random seeds, ~8 minutes), sync-here / sync-tiny / sync-custom
# (a person's local runs: ENLENS_SYNC_PROFILE=<name>, ENLENS_SYNC_SIZE=<max_examples>,<steps>).
# ---------------------------------------------------------------------------------------------------------------------
_phases = (Phase.explicit, Phase.reuse, Phase.generate, Phase.target) + ((Phase.shrink,) if SHRINKS else ())
_common = dict(deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large], print_blob=True,
               phases=_phases)
_custom = [int(x) for x in (os.environ.get("ENLENS_SYNC_SIZE") or "2,30").split(",")]
settings.register_profile("sync-tiny", max_examples=1, stateful_step_count=10, derandomize=True, database=None, **_common)
settings.register_profile("sync-here", max_examples=3, stateful_step_count=15, derandomize=True, database=None, **_common)
settings.register_profile("sync-ci", max_examples=1, stateful_step_count=30, derandomize=True, database=None, **_common)
settings.register_profile("sync-win", max_examples=1, stateful_step_count=15, derandomize=True, database=None, **_common)
settings.register_profile("sync-custom", max_examples=_custom[0], stateful_step_count=_custom[1], derandomize=True,
                          database=None, **_common)
# (200 x 40 was planned; at about 15 s a machine that is 50 minutes, and the nightly hunt is at most about 8 minutes here)
_long = [int(x) for x in (os.environ.get("ENLENS_SYNC_LONG_SIZE") or "30,40").split(",")]
settings.register_profile("sync-long", max_examples=_long[0], stateful_step_count=_long[1], derandomize=False, database=DB, **_common)
PROFILE_NAME = ("sync-long" if LONG else os.environ.get("ENLENS_SYNC_PROFILE")
                or (("sync-win" if os.name == "nt" else "sync-ci") if CI else "sync-here"))
PROFILE = settings.get_profile(PROFILE_NAME)

# ---------------------------------------------------------------------------------------------------------------------
# The team, the words and the stand-in grader (plain Python: no ENLENS code)
# ---------------------------------------------------------------------------------------------------------------------
NAMES = ("Anna", "Ben", "Carol")
IDS = ["p" + hashlib.sha1(f"sync-journey-{n}".encode()).hexdigest()[:12] for n in range(3)]
PROJECT = "Team"
START = dt.datetime(2026, 11, 11, 9, 0, tzinfo=dt.timezone.utc)
CLAIMS = ("Seawater desalination adds little to the cost of hydrogen.",
          "Electrolyser plants create local jobs mainly during construction.",
          "Large electrolysers can stabilise a grid with much wind power.",
          "Brine disposal near the coast can harm marine life.",
          "The plant had trouble finding welders in the first year.")
SETUP_DOCS = ("desalination", "jobs", "grid")
POOL = {"interview": TEXTS["interview"], "old": OLD,
        "brief": ("Hydrogen export policy brief\n\nExport agreements for green hydrogen name water use only in passing. "
                  "Few of them say who pays for desalination.\n\nPorts need new terminals for ammonia, which take "
                  "five to eight years to permit and build.\n"),
        "tides": ("Tides of the bay\n\nThe tide table of the bay was written down every morning by the harbour team. "
                  "Electrolyser plants near the bay need cooling water.\n\nThe survey of marine life near the coast "
                  "found brine plumes close to the outfall in the dry season.\n"),
        "welders": ("Welders and wages\n\nWelders were hard to find in the first year of every plant in the survey. "
                    "Wages for them rose by a fifth, and local jobs went to people trained in the region.\n\n"
                    "Large electrolysers need steady power from the grid.\n")}
POOL_KEYS = tuple(POOL)
ALL_TEXTS = {**{k: TEXTS[k] for k in SETUP_DOCS}, **POOL}
NOTE_WORDS = ("amber", "birch", "cedar", "dune")
TITLES = ("Renamed with a comma, here", "Harbour notes", "Café reading of it", "Second title")
CODE_WORDS = ("Alpha", "Beta", "Gamma", "Delta", "Omega")
VERDICTS = ("supports", "refutes", "partially_supports", "not_relevant")
MAX_CHECKS = 5
# What a step costs, in megabytes written (measured: a zip made 3.5, brought in 2.6, a round that reads 1.9): a plain
# number per rule, so the programs do not depend on a measurement, and an example spends at most CAP after its set-up
# (the CI profile keeps the test well under the 200 MB write budget; the long profile has no cap)
CAPS = {"sync-ci": 140, "sync-win": 140, "sync-here": 140, "sync-tiny": 40, "sync-custom": 140, "sync-long": None}
COST = {"zip": 6, "round": 2, "repeat": 3, "stale": 9, "truncated": 4, "offline": 1, "stopped": 2, "cross": 26, "order": 20,
        "round_trip": 24, "converge": 14}
MAX_DOCS = 8
CB = "cb"
THRESHOLD = 0.6


def doc_id_of(text: str) -> str:
    return "d" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def read_title(text: str) -> str:
    return next(ln.strip() for ln in text.splitlines() if ln.strip())


class Grader:
    """Stands in for Claude (`complete` as the suite's `Scripted`): a deterministic reading of every passage, a verdict
    from a hash of the claim and the passage, the quote its first four words."""
    name = "anthropic"

    def complete(self, kind, system, user, model, payload=None):
        if kind not in ("check", "reread"):
            return json.dumps({"terms": []})
        payload = payload or {}
        claim = payload.get("claim", "")
        out = []
        for i, p in enumerate(payload.get("passages", []), 1):
            text = p["text"]
            h = int(hashlib.sha1((claim + "|" + text).encode("utf-8")).hexdigest()[:6], 16)
            words = text.split()
            if h % 4 == 0 or len(words) < 6:
                continue
            quote_ = " ".join(words[1:5]) if " ".join(words[1:5]) in text else None
            if not quote_:
                continue
            verdict = ("supports", "refutes", "partially_supports", "supports")[h % 4]
            out.append({"passage": i, "verdict": verdict, "confidence": 0.9 if h % 3 else 0.4, "quote": quote_})
        return json.dumps({"evidence": out, "rationale": "stand-in"})


# ---------------------------------------------------------------------------------------------------------------------
# The shapes that matter (with the least share of examples that must form each) and what an example logs
# ---------------------------------------------------------------------------------------------------------------------
SHAPES = {"S1": (1, 2, "the same check note, excerpt or code changed on two copies between exchanges, then exchanged"),
          "S2": (1, 3, "a colleague edits a check after taking the maker's later edit, and a third copy takes both files"),
          "S3": (1, 3, "the same excerpt judged differently by two people in the same second, before an exchange"),
          "S4": (1, 3, "a removal on one copy and an edit of the same thing on another before an exchange"),
          "S5": (1, 2, "a relay (an item taken from a file of someone other than its maker), or one text added twice"),
          "S6": (1, 2, "a file brought in twice, or an older file after a newer one"),
          "S7": (1, 3, "a failed, offline or stopped exchange followed by a good one and a convergence"),
          "S8": (1, 3, "codebook edits in opposite orders: opposite merges, or both renaming one code"),
          "O": (1, 2, "a P1 whose files share an item")}
# amendment 1: each row of the table of changes that travel is a shape `T:<row>`, in the random profiles only (the fixed
# `test_sync_every_change_travels` runs every row once); a share of 1/5 of the examples
RANDOM_PROFILE = PROFILE_NAME not in ("sync-ci", "sync-win")
T_ROWS = ("C5", "C6", "J1", "J2", "J3", "J4", "J5", "N1", "N2", "G1", "D2", "D3", "D4", "D5", "P1", "B2", "B3", "K2", "K4",
          "H1", "H2", "H3")
# the most rows an example tries. The long run plays many examples that begin as the one before, and those try the same rows again: with
# eight, which was hardly enough without that, a row could stay under its share (SHAPES) for no other reason
ROWS_TRIED = 12 if LONG else 8
T_BATCH = {"C5": 0, "C6": 0, "J1": 0, "J2": 0, "J3": 0, "J4": 0, "J5": 0, "N1": 1, "N2": 1, "G1": 1, "D2": 1, "D3": 1, "D4": 1,
           "D5": 1, "P1": 1, "B2": 2, "B3": 2, "K2": 2, "K4": 2, "H1": 2, "H2": 2, "H3": 2}
if RANDOM_PROFILE:
    for _row in T_ROWS:
        # (a fifth: with the many examples of few steps a random run can bring, a quarter was missed by one now and then)
        SHAPES[f"T:{_row}"] = (1, 5, f"table row {_row}: its change travelled and T held")


# The machine leaves out nothing for a finding any more (every finding of tests/test_hunt2_sync.py is fixed, held or a known
# limit, and a held one is a strict-xfail test there). One rule of the property stays for good (it is no longer a finding, see
# tests/test_hunt2_sync.py for S5's program that passes with nothing left out): KEPT_APART. A code one person removed
# while another reworded it, in any steps and either order (`rm_edit_codes`, noted by `_note_kept_apart`), is left
# out of K5's `versions`, `current` and `removed` when two *different* copies are compared. Where it was removed it stays
# removed, with the other wording waiting; where it was reworded it stays reworded; a third copy holds what it took
# first, by the order of the files. The copies rightly differ (the paper's section 5, point 4: a rule needs a design,
# "whose word this copy holds"). Two copies of the *same* person (P1) must agree for the person who removed or reworded
# the code, so there it is left out only for a person who did neither.


THREE_WORDINGS = True    # the one named exemption, a known limit the manual states: a code has one place for a waiting wording
                         # (see `diff`; tests/test_hunt2_sync.py `test_three_people_who_rename_one_code_...` switches it off)
REMOVED_COUNTS = True    # with THREE_WORDINGS, the same limit: a removal counts as a wording (a code you removed that two
                         # colleagues reworded: the one waiting place holds the rewording taken last; tests/test_hunt2_sync.py
                         # `test_which_of_two_rewordings_...` switches it off)


class Did:
    """What each person did (the union of the rules' inputs, never a prediction): the one source the properties read."""

    def __init__(self):
        self.made: dict[str, list] = {}                 # base key -> the people who made it independently
        self.first_note: dict[str, str] = {}            # base key -> the note at creation
        self.notes: dict[tuple, str] = {}               # (person, base) -> the last note that person set
        self.note_history: dict[tuple, list] = {}       # (person, base) -> every note that person set, in order
        self.editors: dict[str, set] = {}               # base -> people who set its note
        self.judged: dict[tuple, tuple] = {}            # (person, base, part, passage) -> (verdict | None, second)
        self.titles: dict[tuple, str | None] = {}       # (person, doc) -> the last rename ("" gives back: None)
        self.title_history: dict[tuple, list] = {}      # (person, doc) -> every rename, in order
        self.marks: dict[tuple, bool] = {}
        self.removed: dict[int, set] = {0: set(), 1: set(), 2: set()}      # person -> check base keys removed
        self.removed_any: set = set()
        self.note_added: dict[str, tuple] = {}          # note id -> (person, doc)
        self.note_text: dict[str, str] = {}
        self.note_gone: set = set()
        self.codes: dict[tuple, object] = {}            # (person, uid) -> (code, description) | "removed"
        self.code_people: dict[str, set] = {}           # uid -> people who changed it
        self.labels: set = set()                        # (person, passage, code name at the time)
        self.runs_removed: set = set()                  # theme runs a person removed
        self.edits: list = []                           # (person, base, new note, the note it was built on)
        self.copy_removed: set = set()                  # (person, note) of a clash copy the person removed
        self.copy_removed_bases: set = set()            # checks a person removed a clash copy of (C5)
        self.docs_added: dict[str, list] = {}           # doc id -> people who added it


# ---------------------------------------------------------------------------------------------------------------------
# The machine
# ---------------------------------------------------------------------------------------------------------------------
class SyncJourney(RuleBasedStateMachine):
    """One example = one team of three copies in three ENLENS folders, one server. `__init__` takes no argument and no
    fixture; `teardown` puts everything away."""

    made = 0
    examples = 0
    steps = 0
    seconds = 0.0
    wrote_before = 0
    ran: Counter = Counter()
    shape_hits: Counter = Counter()
    lengths: list = []
    alive: list = []
    where: Counter = Counter()      # seconds in set-up / P1 / P2 / P3 (as ints of milliseconds)
    versions: list = []             # versions per base key at the end of an example
    rows_chosen: dict = {}          # which row of the table a place in a program tried (see `_row_to_try`)
    megabytes: Counter = Counter()  # bytes written, by the rule that ran (the invariants' share goes to the next rule)

    # -- set-up ----------------------------------------------------------------------------------------------------
    def __init__(self):
        super().__init__()
        self._down = False
        self._ready = False
        SyncJourney.alive.append(self)
        SyncJourney.made += 1
        SyncJourney.examples += 1
        self.n_example = SyncJourney.examples
        self.tmp = Path(tempfile.mkdtemp(prefix="enlens-sync-"))
        self.mp = pytest.MonkeyPatch()
        self.srv = None
        self.second = 0
        self.uuids = 0
        self.cur = None
        self.did = Did()
        self.count: Counter = Counter()
        self.shapes: set = set()
        self.n_steps = 0
        self.t0 = time.perf_counter()
        self.keys: dict[int, str] = {}       # claim index -> base key
        self.zips: dict[int, list] = {0: [], 1: [], 2: []}      # per sender: every zip made, in order
        self.taken: dict[int, dict] = {0: {}, 1: {}, 2: {}}     # receiver -> sender -> how many of that sender's zips taken
        self.last_in: dict[int, Path | None] = {0: None, 1: None, 2: None}
        self.pending: list = []              # shapes waiting for an exchange: ("S1", what, base)
        self.faulted = False
        self.n_since_conv = 0
        self.n_doc_files = 0
        self.orders = self.trips = self.convs = 0
        self.cost = 0
        self.dirty: set = set()
        self.fresh: dict[int, dict] = {}
        self.mod = [0, 0, 0]
        self.synced: dict = {}
        self.n_edits = 0
        self.code_n = 0
        self.fault_stage = 0
        self.exchanged = False
        self.rm_edit_codes: set = set()      # codes one copy removed while another reworded them (KEPT_APART)
        self.rewordings: dict = {}           # every (name, description) a person gave a code, by its uid (KEPT_APART)
        self.reworders: dict = {}            # the people who reworded or renamed a code, by its uid (THREE_WORDINGS)
        self.who_first: dict = {}
        self.channel = "folder"
        self.next_row: str | None = None
        self.pid = list(IDS)
        try:
            self._guard()
            self._serve()
        except BaseException:
            self.teardown()
            raise

    def _guard(self):
        mp, tmp = self.mp, self.tmp
        mp.setenv("ENLENS_HOME", str(tmp / "home-0"))
        mp.setenv("ENLENS_KEYCHAIN", "file")
        mp.setenv("ENLENS_NO_NOTIFY", "1")
        mp.setenv("ENLENS_CLAUDE", str(tmp / "no-claude-here"))
        mp.setenv("ENLENS_CODEX", str(tmp / "no-codex-here"))
        mp.setenv("ENLENS_AGY", str(tmp / "no-agy-here"))
        mp.setenv("ENLENS_AGENT_HOME", str(tmp / "agent-home"))
        mp.delenv("ENLENS_ROUTE", raising=False)
        mp.delenv("ANTHROPIC_API_KEY", raising=False)
        mp.setenv("ENLENS_READ_WORKERS", "1")
        mp.setenv("ENLENS_READ_HERE", "1")
        mp.setenv("ENLENS_TEST_FAST_SQLITE", "1")
        mp.setenv("ENLENS_TRY_SPACES", "1")
        from enlens_claims import cli, home, store, taskqueue
        from enlens_claims.gui import server
        import enlens_claims.sync, enlens_claims.ownership, enlens_claims.notes, enlens_claims.codebooks  # noqa: E401,F401
        import enlens_claims.people, enlens_claims.sharing  # noqa: E401,F401

        mp.setattr(taskqueue, "QUEUE_POLL", 0.1)
        mp.setattr(server, "FOLLOW_POLL", 0.1)
        mp.setattr(home, "make_backend", lambda s, key="", kinds=(): (Grader(), "stand-in"))
        mp.setattr(cli, "get_backend", lambda *a, **k: Grader())
        # ids repeat: uuid4 itself is a counter per machine (modules call it through the module)
        machine = self

        def fake_uuid4():
            machine.uuids += 1
            # (not the example's number: a pasted program must make the same ids wherever it runs)
            return uuid.UUID(hashlib.sha1(f"sync-journey-uuid-{machine.uuids}".encode()).hexdigest()[:32])

        mp.setattr(uuid, "uuid4", fake_uuid4)
        # the clock: every call in a step gives the step's second (a real clock gives one second to a whole request)
        real = store.now

        def fake_now() -> str:
            return (START + dt.timedelta(seconds=machine.second)).isoformat()

        for name, mod in list(sys.modules.items()):
            if name.startswith("enlens_claims") and getattr(mod, "now", None) is real:
                mp.setattr(mod, "now", fake_now)
        mp.setattr(store, "now", fake_now)
        # judgements and share marks are timed to the microsecond (`people._dt`, `sharing._dt`): the step's second plus a
        # tick that grows with every call, so two acts of one second are ordered as they were made
        machine.tick = 0

        class _Datetime(dt.datetime):
            @classmethod
            def now(cls, tz=None):
                machine.tick += 1
                at = START + dt.timedelta(seconds=machine.second, microseconds=machine.tick % 999_000)
                return at.astimezone(tz) if tz else at.replace(tzinfo=None)

        class _Dt:
            datetime = _Datetime

            def __getattr__(self, name):
                return getattr(dt, name)

        for name, mod in list(sys.modules.items()):
            if name.startswith("enlens_claims") and getattr(mod, "_dt", None) is dt:
                mp.setattr(mod, "_dt", _Dt())
        for n in range(3):
            self.homes_make(n)

    def homes_make(self, n: int):
        from enlens_claims import home

        h = self.tmp / f"home-{n}"
        os.environ["ENLENS_HOME"] = str(h)
        home.update_settings({"your_name": NAMES[n], "person_id": IDS[n], "backend": "baseline", "embed_backend": "off",
                              "threshold": THRESHOLD, "sync_paused": True})

    def _serve(self):
        from enlens_claims.gui.server import make_server

        os.environ["ENLENS_HOME"] = str(self.tmp / "home-0")
        self.srv, self.app = make_server("127.0.0.1", 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.api = Api(f"http://127.0.0.1:{self.srv.server_address[1]}", self.app.token)
        assert not any(t.name == "shared-folder-poller" and t.is_alive() for t in threading.enumerate())

    def teardown(self):
        if self._down:
            return
        self._down = True
        if self in SyncJourney.alive:
            SyncJourney.alive.remove(self)
        SyncJourney.lengths.append(getattr(self, "n_steps", 0))
        SyncJourney.seconds += time.perf_counter() - getattr(self, "t0", time.perf_counter())
        try:
            if self.srv is not None:
                try:
                    st_, jobs = self.api("GET", "/api/jobs")
                    for j in (jobs.get("jobs", []) if st_ == 200 else []):
                        if j["state"] in ("queued", "running"):
                            self.api("POST", f"/api/jobs/{j['id']}/cancel", {})
                    end = time.time() + 10
                    while time.time() < end:
                        st_, jobs = self.api("GET", "/api/jobs")
                        if st_ != 200 or not any(j["state"] in ("queued", "running") for j in jobs["jobs"]):
                            break
                        time.sleep(0.05)
                except Exception:  # noqa: BLE001 - the clean-up goes on
                    pass
                stopper = threading.Thread(target=self.srv.shutdown, daemon=True)
                stopper.start()
                stopper.join(10)
                assert not stopper.is_alive(), "the server did not stop within 10 s"
                self.srv.server_close()
                self.srv = None
        finally:
            try:
                from enlens_claims import home

                for path in list(home._OPEN):
                    home.close_project(path)
            except Exception:  # noqa: BLE001
                pass
            self.mp.undo()
            shutil.rmtree(self.tmp, ignore_errors=True)

    # -- plumbing ----------------------------------------------------------------------------------------------------
    def as_(self, p: int):
        """Act as person p: the one place `ENLENS_HOME` is switched (before it, no job may still run)."""
        if self.cur != p:
            if self.cur is not None and self.srv is not None:
                st_, jobs = self.api("GET", "/api/jobs")
                assert st_ == 200 and not any(j["state"] in ("queued", "running") for j in jobs["jobs"]), jobs
            os.environ["ENLENS_HOME"] = str(self.tmp / f"home-{p}")
            self.cur = p

    def call(self, p, method, path, body=None, raw=None, ok=(200,)):
        self.as_(p)
        st_, r = self.api(method, path, body=body, raw=raw)
        assert st_ < 500, f"{NAMES[p]}: {method} {path} answered {st_}: {r}"
        if ok is not None:
            assert st_ in ok, f"{NAMES[p]}: {method} {path} answered {st_}: {r}"
        return r if ok is not None else (st_, r)

    def pq(self, proj: str | None = None) -> str:
        return f"/api/projects/{quote(proj or PROJECT)}"

    def get(self, p, path, proj=None, **kw):
        return self.call(p, "GET", self.pq(proj) + path, **kw)

    def finish(self, job_id, timeout=240):
        job = self.api.wait(job_id, timeout)
        assert job["state"] == "done", job
        return job

    def ws(self, p, proj=None):
        from enlens_claims import home

        self.as_(p)
        return home.open_project(proj or PROJECT)

    def sql(self, p, query, args=(), proj=None):
        ws = self.ws(p, proj)
        return [tuple(r) for r in ws._conn().execute(query, args).fetchall()]

    def _begin(self, p=None, same_second=False, dirty=()):
        """A step begins: the clock moves on one second (or stays, for the realistic tie), the rule is counted."""
        SyncJourney.steps += 1
        self.n_steps += 1
        name = sys._getframe(1).f_code.co_name
        now_ = writemeter.written()
        SyncJourney.megabytes[getattr(self, "last_rule", "team")] += now_ - getattr(self, "last_mark", now_)
        self.last_rule, self.last_mark = name, now_
        self.count[name] += 1
        SyncJourney.ran[name] += 1
        if not (same_second and self.n_steps > 1):
            self.second += 1
        for d in dirty:
            self.touch(d)

    def afford(self, what: str, n: int = 1) -> bool:
        cap = CAPS.get(PROFILE_NAME)
        return cap is None or self.cost + n * COST[what] <= cap

    def spend(self, what: str, n: int = 1):
        self.cost += n * COST[what]

    def room(self, rule_: str, most: int | None = None, share: int = 4) -> bool:
        """Whether a rule may run again: none takes more than about a quarter of the steps of an example (or `most`)."""
        done = self.count[rule_]
        return (most is None or done < most) and done * share <= self.n_steps + 1

    def touch(self, p: int):
        self.dirty.add(p)
        self.fresh.pop(p, None)

    def canon_of(self, p: int) -> dict:
        if p not in self.fresh:
            self.fresh[p] = self.canon(p)
        return self.fresh[p]

    def lap(self, label: str):
        """Megabytes written since the last lap, under `label` (the report's "MB written by rule")."""
        now_ = writemeter.written()
        SyncJourney.megabytes[label] += now_ - getattr(self, "last_mark", now_)
        self.last_mark = now_

    def formed(self, name: str):
        if name in self.shapes:
            return
        self.shapes.add(name)
        SyncJourney.shape_hits[name] += 1
        try:
            event(f"shape {name}")
        except Exception:  # noqa: BLE001 - (a pasted program runs outside Hypothesis: nothing to record there)
            pass

    # -- set-up through routes ---------------------------------------------------------------------------------------
    def _upload(self, p: int, texts: list[str], batch: str):
        for i, t in enumerate(texts):
            self.n_doc_files += 1
            self.call(p, "POST", self.pq() + f"/uploads?batch={batch}&name=f{self.n_doc_files}.txt", raw=t.encode("utf-8"))
        r = self.call(p, "POST", self.pq() + "/ingest", {"batch": batch, "ai_access": "cloud"})
        return self.finish(r["job"]["id"])

    def sync_round(self, p: int) -> dict:
        r = self.call(p, "POST", self.pq() + "/shared-folder/sync")
        return self.finish(r["job"]["id"])["result"]

    @initialize(channel=st.sampled_from(("folder", "folder", "space")), order=st.permutations([0, 1, 2]))
    def team(self, channel, order):
        """Three people, ids in the permutation `order` (the folder reads colleagues in id order), the team's folder or
        storage space, roles, a check and a codebook everyone has (Anna's, made once the team folder is set; notes
        are for the rules: Ben's note in the planned set-up would cost a third round of passes)."""
        t0 = time.perf_counter()
        SyncJourney.steps += 1
        self.n_steps += 1
        SyncJourney.ran["team"] += 1
        self.last_mark = writemeter.written()
        self.channel = channel
        self.pid = [IDS[order[i]] for i in range(3)]
        for i in range(3):
            os.environ["ENLENS_HOME"] = str(self.tmp / f"home-{i}")
            from enlens_claims import home

            home.update_settings({"person_id": self.pid[i]})
        self.cur = None
        self.second = 1
        self.call(0, "POST", "/api/projects", {"name": PROJECT})
        self._upload(0, [TEXTS[k] for k in SETUP_DOCS], "setup")
        for k in SETUP_DOCS:
            self.did.docs_added.setdefault(doc_id_of(TEXTS[k]), []).append(0)
        self.lap("set-up: homes and documents")
        shared = self.tmp / "shared"
        shared.mkdir()
        self.shared = shared
        if channel == "folder":
            zipb = self.call(0, "GET", self.pq() + "/export.zip?scope=all")
            for n in (1, 2):
                self.call(n, "POST", f"/api/projects/import?name={PROJECT}", raw=zipb)
            for n in range(3):
                self.call(n, "PUT", self.pq() + "/shared-folder", {"path": str(shared)})
        else:
            self.store = self.tmp / "store"
            self.store.mkdir()
            self.call(0, "POST", self.pq() + "/space/dir", {"path": str(self.store)})
            self.sync_round(0)
            for n in (1, 2):
                inv = self.call(0, "POST", self.pq() + "/space/invites", {"label": NAMES[n]})
                self.call(n, "POST", "/api/join-team", {"link": inv["link"], "name": PROJECT})
        self.lap("set-up: join")
        self.second += 1
        self._check(0, 0)
        self.second += 1
        self._codebook_make()
        self.rounds_quiet()      # until quiet
        self.lap("set-up: rounds 1")
        for n in (1, 2):
            self.call(0, "PUT", self.pq() + f"/owner/roles/{self.pid[n]}", {"role": "co"})
        self.rounds_quiet()
        self.lap("set-up: rounds 2")
        self._converged_check(label="set-up")
        self._ready = True
        SyncJourney.where["setup"] += int(1000 * (time.perf_counter() - t0))
        self.dirty = {0, 1, 2}
        self.n_since_conv = 0

    def rounds_quiet(self, limit=6) -> int:
        """Rounds for A, B, C in id order, passes until a pass writes no bundle (more than `limit` is a finding: the
        copies never go quiet)."""
        order = sorted(range(3), key=lambda i: self.pid[i])
        for passes in range(1, limit + 1):
            self.second += 1
            wrote = []
            for p in order:
                res = self.sync_round(p)
                bad = [x for x in res["problems"] if x["kind"] not in ("documents",)]
                assert not bad, (NAMES[p], bad)
                wrote.append((res["wrote"] or {}).get("seq") if self.channel == "folder" else self._space_wrote(res))
            if not any(w for w in wrote):
                return passes
        raise AssertionError(f"the copies never went quiet in {limit} passes of rounds: {wrote}")

    @staticmethod
    def _space_wrote(res) -> object:
        w = res.get("wrote")
        return (w or {}).get("seq") if isinstance(w, dict) else w

    # -- the base content --------------------------------------------------------------------------------------------
    def _page(self, p, hid, proj=None):
        return self.get(p, f"/hypotheses/{hid}", proj=proj)

    def _check(self, p: int, claim_i: int) -> str:
        before = {r["hyp_id"] for r in self.get(p, "/hypotheses")["hypotheses"]}
        body = {"text": CLAIMS[claim_i], "k": 15, "per_doc": 5, "expand": False, "semantic": False, "second_pass": False,
                "decompose": False}
        r = self.call(p, "POST", self.pq() + "/checks", body)
        self.finish(r["job"]["id"])
        new = [r_["hyp_id"] for r_ in self.get(p, "/hypotheses")["hypotheses"] if r_["hyp_id"] not in before]
        assert len(new) == 1, new
        hid = new[0]
        self.call(p, "POST", self.pq() + "/sharing/share", {"items": [{"kind": "check", "key": hid}]})
        self.did.made.setdefault(hid, []).append(p)
        self.did.first_note.setdefault(hid, "")
        self.keys[claim_i] = hid
        # I1: the share names the acting person
        owner = self.sql(p, "SELECT owner FROM shares WHERE kind='check' AND key=?", (hid,))
        assert owner and owner[0][0] == self.pid[p], (hid, owner, self.pid[p])
        self.touch(p)
        return hid

    def _codebook_make(self):
        self.call(0, "POST", self.pq() + "/codebooks", {"name": CB, "title": CB, "where": "project", "start": "fresh"})
        st_ = self.get(0, f"/codebooks/{CB}")["codebook"]
        new = {k: st_[k] for k in ("title", "label", "directional") if k in st_}
        new["codes"] = [{"code": c, "description": f"about {c}", "group": "", "include": "", "exclude": "", "keywords": "",
                         "examples": []} for c in ("K1", "K2", "K3")]
        r = self.call(0, "PUT", self.pq() + f"/codebooks/{CB}", {"codebook": new, "merges": []})
        for c in r["codebook"]["codes"]:
            self.did.codes[(0, c["uid"])] = (c["code"], c["description"])

    def _note_add(self, p: int, doc_i: int, words_i: int) -> str:
        key = list(ALL_TEXTS)[doc_i % len(ALL_TEXTS)]
        did_ = doc_id_of(ALL_TEXTS[key])
        have = {d["doc_id"]: d for d in self.get(p, "/documents")["documents"]}
        if did_ not in have:
            did_ = sorted(have)[doc_i % len(have)]
        text = self.ws(p).scalar("SELECT text FROM documents WHERE doc_id=?", (did_,))
        w = text.split()
        a = text.index(w[3 + words_i])
        z = text.index(w[3 + words_i + 3], a) + len(w[3 + words_i + 3])
        word = NOTE_WORDS[words_i % 4]
        r = self.call(p, "POST", self.pq() + "/notes", {"doc_id": did_, "start": a, "end": z, "text": word, "colour": "yellow"})
        nid = r["note"]["note_id"]
        assert r["note"]["person_id"] == self.pid[p], (r["note"], self.pid[p])   # I1
        self.call(p, "POST", self.pq() + "/sharing/share", {"items": [{"kind": "note", "key": nid}]})
        self.did.note_added[nid] = (p, did_)
        self.did.note_text[nid] = word
        self.touch(p)
        return nid

    # -- the canonical picture of a copy (what must agree), read under that person's identity ----------------------------
    def canon(self, p: int, proj: str | None = None) -> dict:
        from enlens_claims import codebooks, frameworks
        from enlens_claims.sync import codebook_merge

        ws = self.ws(p, proj)
        out: dict = {}
        docs = self.get(p, "/documents", proj=proj)["documents"]
        out["K1"] = {"docs": {d["doc_id"]: d["chars"] for d in docs}, "nonsci": set(self.get(p, "/document-roles", proj=proj)["nonscientific"]),
                     "titles": {d["doc_id"]: nfc(d["title"]) for d in docs}}
        copies = {k: of for k, of in ws._conn().execute("SELECT key, of_key FROM sync_copies WHERE kind='check'")}
        rows = self.get(p, "/hypotheses", proj=proj)["hypotheses"]
        versions: dict[str, list] = {}
        primary: dict[str, tuple] = {}
        pages: dict[str, dict] = {}
        for r in rows:
            hid = r["hyp_id"]
            pg = self._page(p, hid, proj)
            pages[hid] = pg
            ver = (nfc(pg["text"]), pg.get("note") or "",
                   tuple((nfc(part["claim"]), tuple(sorted(((it["doc_id"], it["passage_id"], it.get("ai_verdict"), it.get("confidence"),
                                                             nfc(it.get("ai_quote")))
                                                            for it in part["passages"]), key=repr))) for part in pg["parts"]))
            base = copies.get(hid, hid)
            while base in copies and copies[base] != base:    # (a copy of a copy belongs to the first key)
                base = copies[base]
            versions.setdefault(base, []).append(ver)
            if base == hid:
                primary[base] = ver
        out["K2"] = {"versions": {b: sorted(v, key=repr) for b, v in versions.items()}, "primary": primary, "copies": copies, "pages": pages,
                     "listing": {r["hyp_id"]: r for r in rows}}
        # K3: judgements, by (base, part, passage)
        claim_of, version_of = {}, {}
        for cid, hid, part in ws._conn().execute("SELECT claim_id, hyp_id, part FROM user_claims"):
            claim_of[cid] = (copies.get(hid, hid), part or 0)
            version_of[cid] = hid
        j, jv = set(), set()
        for cid, pas, who, verdict, note, at, q, s, e in ws._conn().execute(
                "SELECT claim_id, passage_id, person_id, verdict, note, at, quote, start, end FROM judgements "
                "WHERE verdict IS NOT NULL OR (note IS NOT NULL AND note<>'')"):
            if cid in claim_of:
                j.add((claim_of[cid][0], claim_of[cid][1], pas, who, verdict, note or "", q, s, e, at))
                jv.add((version_of[cid], claim_of[cid][1], pas, who, verdict, note or "", q, s, e, at))
        out["K3"] = j
        out["K3v"] = jv   # the same, by the version (a clash copy's own id) each sits on: what X4-X7 compare
        out["judgements"] = [tuple(r) for r in ws._conn().execute(
            "SELECT claim_id, passage_id, person_id, verdict, at FROM judgements WHERE verdict IS NOT NULL")]
        out["claim_of"] = claim_of
        notes = self.get(p, "/notes?limit=5000", proj=proj)["notes"]
        out["K4"] = {(n["note_id"], n["person_id"], n["doc_id"], n["start"], n["end"], nfc(n["quote"]), n["text"], n["colour"],
                      n["edited_at"]) for n in notes}
        k5 = {}
        for cb in self.get(p, "/codebooks", proj=proj)["codebooks"]:
            if cb.get("source") == "bundled" or cb["name"] in ("sdg", "sdg_goals"):
                continue
            c = self.get(p, f"/codebooks/{cb['name']}", proj=proj)["codebook"]
            vers: dict[str, set] = {}
            for code in c["codes"]:
                vers.setdefault(code["uid"], set()).add((code["code"], code["description"]))
            for cl in c.get("clashes") or []:
                vers.setdefault(cl["uid"], set()).add((cl["theirs"].get("code"), cl["theirs"].get("description")))
            meta = frameworks.get(cb["name"], ws).meta or {}
            ev = sorted((e for e in (meta.get("events") or []) if isinstance(e, dict)), key=codebook_merge._event_order)
            k5[cb["name"]] = {"versions": {u: sorted(v, key=str) for u, v in vers.items()},
                              "current": {code["uid"] for code in c["codes"]},
                              "removed": {u for u, v in (meta.get("removed") or {}).items() if isinstance(v, dict)},
                              "events": [(e.get("op"), e.get("uid"), e.get("into_uid"), e.get("id")) for e in ev],
                              "clashes": sorted(cl["uid"] for cl in c.get("clashes") or [])}
        out["K5"] = k5
        out["K9"] = self._k9(p, proj)
        # (a label a colleague's merge or rename asks about stands under its old name here alone until the person answers; the same
        # label under the new name is in every copy)
        asked = {x for r in ws._conn().execute("SELECT value FROM meta WHERE key LIKE 'codebook_offers:%'")
                 for x in json.loads(r[0]).get("labels") or {}}
        # (by its code: two copies can call one code differently, when two people renamed it at the same time)
        whose = {n: codebooks.owners(n, fw.codes, fw.meta or {}) for n, fw in frameworks.available(ws).items()}
        out["K6"] = {(pid, fw, whose.get(fw, {}).get(code, code)) for lid, pid, fw, code in ws._conn().execute(
            "SELECT label_id, passage_id, framework, code FROM labels WHERE source='person'") if lid not in asked}
        out["K7"] = {tuple(r) for r in ws._conn().execute("SELECT kind, key, state, owner FROM shares")}
        out["K8"] = {r[0]: r[1] for r in ws._conn().execute("SELECT person_id, name FROM people")}
        return out

    # -- comparing pictures -------------------------------------------------------------------------------------------
    def _gone(self, base: str) -> bool:
        return base in self.did.removed_any

    def diff(self, a: dict, b: dict, soft: bool = False, same_person: int | None = None) -> list[str]:
        """What differs between two copies' pictures (K1, K3, K4, K7, K8, K2's base keys and, for a key one person only
        edited, its one version; K5's events; with `soft`, also every version set, K5's versions and K6)."""
        d = []
        if a["K1"]["docs"] != b["K1"]["docs"]:
            d.append(f"K1 documents {a['K1']['docs']} != {b['K1']['docs']}")
        if a["K1"]["nonsci"] != b["K1"]["nonsci"]:
            d.append(f"K1 non-scientific {a['K1']['nonsci']} != {b['K1']['nonsci']}")
        ka = {k for k in a["K2"]["versions"] if not self._gone(k)}
        kb = {k for k in b["K2"]["versions"] if not self._gone(k)}
        if ka != kb:
            d.append(f"K2 base keys {sorted(ka)} != {sorted(kb)}")
        for k in ka & kb:
            # (two people's copies rightly differ where a colleague who is not the maker edited the check: the maker's version
            # waits beside theirs in the maker's copy, and in their own they built on it; there the rule holds for a key only its
            # maker edited, and L and I8 below for the others. Two copies of one person that took the same files agree on every
            # check: which version is the check, and which wait beside it, does not depend on the order)
            if same_person is not None and k not in self.did.copy_removed_bases and a["K2"]["primary"].get(k) != b["K2"]["primary"].get(k):
                d.append(f"K2 {k}: the check is {a['K2']['primary'].get(k)} != {b['K2']['primary'].get(k)}")
            if same_person is not None and k not in self.did.copy_removed_bases or \
                    self.did.editors.get(k, set()) <= set(self.did.made.get(k, [])):
                if a["K2"]["versions"][k] != b["K2"]["versions"][k]:
                    d.append(f"K2 {k} (one editor): {a['K2']['versions'][k]} != {b['K2']['versions'][k]}")
            # (the planned soft check "K2 version sets equal for every key" is wrong where one person's later edit supersedes an
            # earlier version only their own copy has held: what must be in every copy is each editor's last note, below)
        # (a judgement is on a version of a check: two copies are asked for the same judgements of a check only when they hold
        # the same versions of it, else a copy that holds a colleague's version in place of the author's has no claim for it)
        # (and not for a check one person removed a clash copy of, C5: what was judged on that copy went with it, and which copies
        # hold which judgement of the versions around it is not specified: unsettled, see the report)
        alike = {k for k in a["K2"]["versions"] if a["K2"]["versions"].get(k) == b["K2"]["versions"].get(k)} - self.did.copy_removed_bases
        ja = {x for x in a["K3"] if not self._gone(x[0]) and x[0] in alike}
        jb = {x for x in b["K3"] if not self._gone(x[0]) and x[0] in alike}
        if ja != jb:
            d.append(f"K3 judgements only here {sorted(ja - jb, key=str)} / only there {sorted(jb - ja, key=str)}")
        if a["K4"] != b["K4"]:
            d.append(f"K4 notes only here {sorted(a['K4'] - b['K4'], key=str)} / only there {sorted(b['K4'] - a['K4'], key=str)}")
        keep = lambda x: x[0] in ("note", "codebook") or (x[0] == "check" and "-" not in x[1] and not self._gone(x[1]))  # noqa: E731
        sa = {x for x in a["K7"] if keep(x)}
        sb = {x for x in b["K7"] if keep(x)}
        if sa != sb:
            d.append(f"K7 shares only here {sorted(sa - sb, key=str)} / only there {sorted(sb - sa, key=str)}")
        ra = {k: v for k, v in a["K9"].items() if k not in self.did.runs_removed}
        rb = {k: v for k, v in b["K9"].items() if k not in self.did.runs_removed}
        if ra != rb:
            d.append(f"K9 theme runs {ra} != {rb}")
        if a["K8"] != b["K8"]:
            d.append(f"K8 names {a['K8']} != {b['K8']}")
        if set(a["K5"]) != set(b["K5"]):
            d.append(f"K5 codebooks {sorted(a['K5'])} != {sorted(b['K5'])}")
        for name in set(a["K5"]) & set(b["K5"]):
            x, y = a["K5"][name], b["K5"][name]
            if x["events"] != y["events"]:
                d.append(f"K5 {name} events {x['events']} != {y['events']}")
            # KEPT_APART (see the top of the file); for two copies of one person, only a code that person did not touch
            skip = {u for u in self.rm_edit_codes
                    if same_person is None or same_person not in self.did.code_people.get(u, set())}
            # THREE_WORDINGS (a known limit, tests/test_hunt2_sync.py `test_three_people_who_rename_one_code_...`): a code
            # that three different people reworded has two waiting places too few (one clash is kept per code), so the copies'
            # lists of versions of that code differ; left out of `versions` for that code only, while three wordings wait
            # (third review, R3-9: only while the two copies compared hold three or more wordings of the code between
            # them; a code three people had ever reworded was left out for the rest of the run)
            three = {u for u in set(x["versions"]) | set(y["versions"])
                     if len({tuple(t) for side in (x, y) for t in side["versions"].get(u, [])})
                     + (REMOVED_COUNTS and (u in x["removed"] or u in y["removed"])) >= 3} if THREE_WORDINGS else set()
            if soft:
                for key in ("versions", "current", "removed"):
                    gone = skip | three if key == "versions" else skip
                    xs = {u: v for u, v in x[key].items() if u not in gone} if key == "versions" else {u for u in x[key] if u not in gone}
                    ys = {u: v for u, v in y[key].items() if u not in gone} if key == "versions" else {u for u in y[key] if u not in gone}
                    if xs != ys:
                        d.append(f"K5? {name} {key} {x[key]} != {y[key]}")
                # second review (S10r): a kept-apart code may be current in one copy and removed in the other, but a
                # rewording of it must not be lost from one of them: it is the code's wording there or waits as a
                # clash, in both copies or in neither
                for u in sorted(skip - three):
                    rew = self.rewordings.get(u, set())
                    # (third review, R3-9: the same rewordings in both copies, not only some rewording in each. One
                    # named case is left to THREE_WORDINGS, the same known limit (tests/test_hunt2_sync.py
                    # `test_a_removed_code_two_people_reworded_...`): a copy that holds the code removed has one
                    # waiting place for the two or more rewordings the two copies hold between them; there the one
                    # it holds must be among the other's)
                    rx, ry = ({tuple(t) for t in side["versions"].get(u, [])} & rew for side in (x, y))
                    one_place = THREE_WORDINGS and len(rx | ry) >= 2 and (u in x["removed"] or u in y["removed"])
                    if rx != ry and not (one_place and (rx <= ry or ry <= rx)):
                        d.append(f"K5? {name} kept apart {u}: the copies hold different rewordings of it ({sorted(rx)} != "
                                 f"{sorted(ry)}): {x['versions'].get(u)} != {y['versions'].get(u)}")
        if soft and a["K6"] != b["K6"]:
            d.append(f"K6? labels {sorted(a['K6'] - b['K6'])} / {sorted(b['K6'] - a['K6'])}")
        return d

    def i6(self, a: dict, b: dict) -> list[str]:
        """Metamorphic (HARD): copies with the same primary version of a check, the same shown verdict on every excerpt
        and the same Non-scientific set say the same about it: status, part statuses, `counted`, the balance."""
        out = []
        if a["K1"]["nonsci"] != b["K1"]["nonsci"]:
            return out
        for k, va in a["K2"]["primary"].items():
            if b["K2"]["primary"].get(k) != va:
                continue
            pa, pb = a["K2"]["pages"][k], b["K2"]["pages"][k]
            shown = lambda pg: [(it["passage_id"], it.get("user_verdict")) for part in pg["parts"] for it in part["passages"]]  # noqa: E731
            if shown(pa) != shown(pb):
                continue
            ga = (pa["status"], [x["status"] for x in pa["parts"]], pa["balance"],
                  [(it["passage_id"], bool(it["counted"])) for part in pa["parts"] for it in part["passages"]])
            gb = (pb["status"], [x["status"] for x in pb["parts"]], pb["balance"],
                  [(it["passage_id"], bool(it["counted"])) for part in pb["parts"] for it in part["passages"]])
            if ga != gb:
                out.append(f"I6 {k}: {ga} != {gb}")
            la, lb = a["K2"]["listing"].get(k), b["K2"]["listing"].get(k)
            if la and lb and la["status"] != lb["status"]:
                out.append(f"I6 {k}: list row status {la['status']} != {lb['status']}")
        return out

    def _converged_check(self, label: str, soft: bool = True):
        """The full convergence check (P3's): every copy against the first; nothing lost; I6 across copies."""
        cs = [self.canon(p) for p in range(3)]
        problems = []
        for i in (1, 2):
            problems += [f"{NAMES[0]} vs {NAMES[i]}: {x}" for x in self.diff(cs[0], cs[i], soft=soft)]
        problems += [f"{NAMES[0]} vs {NAMES[1]}: {x}" for x in self.i6(cs[0], cs[1])]
        problems += self.nothing_lost(cs)
        for p, c in enumerate(cs):
            problems += self.whose_check(p, c)
        assert not problems, f"{label}: the copies do not agree:\n  " + "\n  ".join(problems)
        return cs

    def whose_check(self, p: int, c: dict) -> list[str]:
        """I8 (once the copies have exchanged everything): the version under the check's own id is this person's own last edit,
        or else its maker's last; never a third person's. After an edit of theirs the maker may have built on it, so either."""
        out = []
        for base, makers in self.did.made.items():
            if base not in c["K2"]["primary"] or self._gone(base) or len(makers) != 1 or base in self.did.copy_removed_bases:
                continue
            [maker] = makers
            may = {self.did.notes.get((who, base), self.did.first_note.get(base, "")) for who in (maker, p)
                   if who == maker or (p, base) in self.did.notes}
            got = c["K2"]["primary"][base][1]
            if got not in may:
                out.append(f"I8 {NAMES[p]}'s copy has {got!r} as the check {base}, {NAMES[maker]}'s; expected one of {sorted(may)}")
        return out

    def nothing_lost(self, cs: list[dict]) -> list[str]:
        """Each person's last judgement not taken back, each note added and not removed, is in every copy that holds the
        item; a removed note is in none."""
        out = []
        for nid, (who, doc) in self.did.note_added.items():
            for p, c in enumerate(cs):
                held = [n for n in c["K4"] if n[0] == nid]
                if nid in self.did.note_gone:
                    if held:
                        out.append(f"note {nid} removed by its author is in {NAMES[p]}'s copy")
                elif not held:
                    out.append(f"note {nid} (by {NAMES[who]}) is not in {NAMES[p]}'s copy")
                elif held[0][6] != self.did.note_text[nid]:
                    out.append(f"note {nid}: {NAMES[p]} holds {held[0][6]!r}, its author's last text is {self.did.note_text[nid]!r}")
        # L (amendment 1; FOUND? until it has run clean in the long profile): every copy that holds a check holds each editor's
        # LIVE version of it. A version is live when it is some editor's last note and no recorded edit was built on it (a
        # colleague's edit built on v rightly supersedes v: that was the false alarm the old comment feared); a version its own
        # person removed as a clash copy is left out (C5)
        for base in {e[1] for e in self.did.edits}:
            lasts = {who: n for (who, b), n in self.did.notes.items() if b == base}
            built = {e[3] for e in self.did.edits if e[1] == base and e[2] != e[3]}
            for p, c in enumerate(cs):
                if base not in c["K2"]["versions"] or self._gone(base):
                    continue
                held = {v[1] for v in c["K2"]["versions"][base]}
                for who, n in lasts.items():
                    if n not in built and n not in held and (p, n) not in self.did.copy_removed:
                        out.append(f"FOUND? L: {NAMES[p]}'s copy of {base} lacks the live version {n!r} of {NAMES[who]}; it holds {sorted(held)}")
        for (who, base, part, pas), (verdict, _at) in self.did.judged.items():
            for p, c in enumerate(cs):
                if base not in c["K2"]["versions"] or self._gone(base):
                    continue
                if c["K2"]["versions"][base] != cs[who]["K2"]["versions"].get(base) or base in self.did.copy_removed_bases:
                    continue     # (a copy holding other versions of the check than the judge's: see `diff`)
                rows = {x[3]: x for x in c["K3"] if x[0] == base and x[1] == part and x[2] == pas}
                got = rows.get(self.pid[who])
                if verdict is None:
                    if got and got[4]:
                        out.append(f"{NAMES[who]}'s judgement of {base}/{part}/{pas} was taken back and is in {NAMES[p]}'s copy: {got[4]}")
                elif not got or got[4] != verdict:
                    out.append(f"{NAMES[who]}'s judgement {verdict} of {base}/{part}/{pas} is {got and got[4]} in {NAMES[p]}'s copy")
        return out

    # -- edits (each through the route a person uses; `did` records the input, never a prediction) -------------------------
    def held(self, p: int) -> list[str]:
        """The base keys p holds now (a clash copy is a version of its base key, not a key)."""
        rows = self.sql(p, "SELECT hyp_id FROM hypotheses")
        copies = {r[0] for r in self.sql(p, "SELECT key FROM sync_copies WHERE kind='check'")}
        return sorted(r[0] for r in rows if r[0] not in copies)

    def common_keys(self, *ps: int) -> list[str]:
        sets = [set(self.held(p)) for p in ps]
        return sorted(set.intersection(*sets) - self.did.removed_any)

    def edited(self, p: int):
        self.touch(p)
        self.mod[p] += 1
        self.n_edits += 1
        self.n_since_conv += 1

    def _edit_note(self, p: int, base: str, text: str):
        self.did.edits.append((p, base, text, self._page(p, base).get("note") or ""))    # (L: what this version was built on)
        self.call(p, "PUT", self.pq() + f"/hypotheses/{base}/note", {"note": text})
        self.did.notes[(p, base)] = text
        self.did.note_history.setdefault((p, base), []).append(text)
        self.did.editors.setdefault(base, set()).add(p)
        self.edited(p)

    def items_of(self, p: int, base: str) -> list[tuple]:
        pg = self._page(p, base)
        return [(i, part["claim_id"], it) for i, part in enumerate(pg["parts"]) for it in part["passages"]]

    def _judge(self, p: int, base: str, item_i: int, verdict: str | None, comment: str | None = None, at: tuple | None = None):
        """`at`: judge exactly this (part, passage) (a macro judging the same excerpt on two copies)."""
        items = self.items_of(p, base)
        if not items:
            return None
        if at is not None:
            i, cid, it = next(x for x in items if (x[0], x[2]["passage_id"]) == at)
        else:
            i, cid, it = items[item_i % len(items)]
        body = {"verdict": verdict}
        if verdict is not None and comment:
            body["note"] = comment
        self.call(p, "PUT", self.pq() + f"/claims/{cid}/judgements/{it['passage_id']}", body)
        rows = self.sql(p, "SELECT person_id, verdict FROM judgements WHERE claim_id=? AND passage_id=? AND person_id=?",
                        (cid, it["passage_id"], self.pid[p]))
        if verdict is not None:   # I1: the row names the acting person
            assert rows and rows[0][1] == verdict, (rows, verdict, self.pid[p])
        self.did.judged[(p, base, i, it["passage_id"])] = (verdict, self.second)
        self.edited(p)
        return (i, it["passage_id"])

    def _rename(self, p: int, doc: str, title: str):
        self.call(p, "PUT", self.pq() + f"/documents/{doc}/title", {"title": title})
        self.did.titles[(p, doc)] = title or None
        self.did.title_history.setdefault((p, doc), []).append(title)
        self.edited(p)

    def _mark(self, p: int, doc: str, on: bool):
        self.call(p, "PUT", self.pq() + f"/documents/{doc}/nonscientific", {"nonscientific": on})
        self.did.marks[(p, doc)] = on
        self.edited(p)

    def _note_op(self, p: int, op: str, a: int, b: int):
        mine = [n for n, (who, _d) in sorted(self.did.note_added.items()) if who == p and n not in self.did.note_gone]
        if op == "add" or not mine:
            self._note_add(p, a, b)
        elif op == "edit":
            nid = mine[a % len(mine)]
            word = NOTE_WORDS[(b + 1) % 4] + str(self.n_steps)
            self.call(p, "PUT", self.pq() + f"/notes/{nid}", {"text": word})
            self.did.note_text[nid] = word
        else:
            nid = mine[a % len(mine)]
            self.call(p, "DELETE", self.pq() + f"/notes/{nid}")
            self.did.note_gone.add(nid)
        self.edited(p)

    def code_state(self, p: int) -> dict:
        return self.get(p, f"/codebooks/{CB}")["codebook"]

    def _code_put(self, p: int, st_: dict, codes: list, merges=()):
        new = {k: st_[k] for k in ("title", "label", "directional", "groups") if k in st_}
        new["codes"] = codes
        r = self.call(p, "PUT", self.pq() + f"/codebooks/{CB}", {"codebook": new, "merges": list(merges)})
        self.edited(p)
        return r

    def _code(self, p: int, op: str, a: int, b: int, name: str | None = None) -> str | None:
        """One change to the codebook; returns the uid of the code changed (None: nothing could be done)."""
        st_ = self.code_state(p)
        codes = [dict(c) for c in st_["codes"]]
        if not codes:
            op = "add"
        c = codes[a % len(codes)] if codes else None
        self.code_n += 1
        if op == "add":
            codes.append({"code": f"{CODE_WORDS[b % 5]}{self.code_n}", "description": "new", "group": "", "include": "",
                          "exclude": "", "keywords": "", "examples": []})
            r = self._code_put(p, st_, codes)
            uid = [x["uid"] for x in r["codebook"]["codes"] if x["code"] not in {y["code"] for y in st_["codes"]}][0]
            self.did.codes[(p, uid)] = (codes[-1]["code"], "new")
            self.did.code_people.setdefault(uid, set()).add(p)
            return uid
        uid = c["uid"]
        if op == "describe":
            c["description"] = f"{NOTE_WORDS[b % 4]} {self.code_n}"
            self._code_put(p, st_, codes)
            self.did.codes[(p, uid)] = (c["code"], c["description"])
            self.rewordings.setdefault(uid, set()).add((c["code"], c["description"]))
            self.reworders.setdefault(uid, set()).add(p)
        elif op == "rename":
            c["code"] = name or f"{CODE_WORDS[b % 5]}{self.code_n}"
            self._code_put(p, st_, codes)
            self.did.codes[(p, uid)] = (c["code"], c["description"])
            self.rewordings.setdefault(uid, set()).add((c["code"], c["description"]))
            self.reworders.setdefault(uid, set()).add(p)
        elif op == "remove":
            if len(codes) < 2:
                return None
            self._code_put(p, st_, [x for x in codes if x["uid"] != uid])
            self.did.codes[(p, uid)] = "removed"
        elif op == "merge":
            others = [x for x in codes if x["uid"] != uid]
            if not others:
                return None
            into = others[b % len(others)]
            self._code_put(p, st_, [x for x in codes if x["uid"] != uid], merges=[{"from": uid, "into": into["uid"]}])
            self.did.codes[(p, uid)] = "removed"
            self.did.code_people.setdefault(into["uid"], set()).add(p)
        self.did.code_people.setdefault(uid, set()).add(p)
        self._note_kept_apart(uid)
        return uid

    def _note_kept_apart(self, uid: str) -> None:
        """KEPT_APART: one person removed (or merged away) the code and another reworded or renamed it, whichever steps made
        them and in whichever order: a third copy holds what it took first. (It leaves out a little more than it must: a
        rewording made after the removal was taken.)"""
        removers = {q for (q, u), v in self.did.codes.items() if u == uid and v == "removed"}
        rewords = {q for (q, u), v in self.did.codes.items() if u == uid and v != "removed" and v[1] != "new"}
        if any(r != w for r in removers for w in rewords):
            self.rm_edit_codes.add(uid)

    def _label(self, p: int, doc_i: int, code_i: int):
        docs = sorted(d["doc_id"] for d in self.get(p, "/documents")["documents"])
        codes = [c["code"] for c in self.code_state(p)["codes"]]
        if not docs or not codes:
            return
        pas = f"{docs[doc_i % len(docs)]}:0000"
        if not self.sql(p, "SELECT 1 FROM passages WHERE passage_id=?", (pas,)):
            return
        code = codes[code_i % len(codes)]
        self.call(p, "POST", self.pq() + "/labels", {"framework": CB, "passage_id": pas, "code": code})
        # (a label has no person column: I1 for labels is that the row exists in the acting copy)
        assert self.sql(p, "SELECT 1 FROM labels WHERE source='person' AND passage_id=? AND framework=? AND code=?", (pas, CB, code))
        self.did.labels.add((p, pas, code))
        self.edited(p)

    def _remove_check(self, p: int, base: str):
        self.call(p, "DELETE", self.pq() + f"/hypotheses/{base}")
        self.did.removed[p].add(base)
        self.did.removed_any.add(base)
        self.edited(p)

    # -- exchanges --------------------------------------------------------------------------------------------------
    def export(self, s: int) -> int:
        data = self.call(s, "GET", self.pq() + "/export.zip?scope=shared")
        assert isinstance(data, bytes), data
        path = self.tmp / f"zip-{NAMES[s]}-{len(self.zips[s]) + 1}.zip"
        path.write_bytes(data)
        self.zips[s].append(path)
        return len(self.zips[s]) - 1

    @staticmethod
    def num(v) -> int:
        if isinstance(v, bool):
            return int(v)
        if isinstance(v, (int, float)):
            return int(v)
        if isinstance(v, dict):
            return sum(SyncJourney.num(x) for x in v.values())
        if isinstance(v, (list, tuple, set)):
            return len(v)
        return 0

    def report_total(self, rep: dict) -> dict:
        """The counts a report that says "nothing new" holds at zero."""
        g = lambda *path: self._dig(rep, path)  # noqa: E731
        got = {"documents.new": g("documents", "new"), "checks.new": g("checks", "new"), "checks.updated": g("checks", "updated"),
               "checks.clash": g("checks", "clash"), "themes": g("themes"), "codebooks.new": g("codebooks", "new"),
               "codebooks.updated": g("codebooks", "updated"), "codebooks.clash": g("codebooks", "clash"),
               "codebooks.merged": g("codebooks", "merged"), "judgements": g("judgements"),
               "judgements_elsewhere": g("judgements_elsewhere"), "reviews": g("reviews"),
               "labels": g("labels"), "notes": g("notes"), "via": g("via")}
        # (`log` was listed too: a false alarm. Bringing a file in writes a research-log entry that the sender takes at its
        # next exchange, as the manual says: "the log also records that their work was brought in")
        return {k: v for k, v in got.items() if v}

    def _dig(self, rep, path):
        v = rep
        for k in path:
            v = v.get(k) if isinstance(v, dict) else None
        return self.num(v)

    def note_report(self, rep: dict):
        if rep and self.num(rep.get("via")):
            self.formed("S5")

    def items(self, p: int) -> set:
        """The documents, checks and notes a copy holds (for S5: what a file brought that it lacked)."""
        return ({("doc", r[0]) for r in self.sql(p, "SELECT doc_id FROM documents")} |
                {("check", r[0]) for r in self.sql(p, "SELECT hyp_id FROM hypotheses")} |
                {("note", r[0]) for r in self.sql(p, "SELECT note_id FROM notes")})

    def maker_of(self, item: tuple) -> int | None:
        kind, key = item
        if kind == "doc":
            return (self.did.docs_added.get(key) or [None])[0]
        if kind == "note":
            return (self.did.note_added.get(key) or (None,))[0]
        return (self.did.made.get(key.split("-")[0]) or [None])[0]

    def note_relay(self, r: int, s: int | None, before: set):
        """S5: `r` took an item it lacked from a file of someone other than its maker."""
        if "S5" in self.shapes:
            return
        for item in self.items(r) - before:
            maker = self.maker_of(item)
            if maker is not None and maker != r and (s is None or maker != s):
                self.formed("S5")
                return

    def bring(self, r: int, s: int, idx: int, via_cli: bool = False) -> dict:
        path = self.zips[s][idx]
        before = self.items(r)
        if via_cli:
            from enlens_claims import cli, home

            self.as_(r)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["--ws", str(home.project_path(PROJECT)), "bring-in", str(path)])
            assert rc == 0 and "Traceback" not in err.getvalue(), (rc, err.getvalue(), out.getvalue()[:300])
            rep = {}
        else:
            rep = self.call(r, "POST", self.pq() + "/bring-in", raw=path.read_bytes())["report"]
            self.note_report(rep)
        self.note_relay(r, s, before)
        self.taken[r][s] = max(self.taken[r].get(s, 0), idx + 1)
        self.last_in[r] = (s, idx)
        self.touch(r)
        self.mod[r] += 1
        self.exchanged = True
        if self.fault_stage == 1:
            self.fault_stage = 2
        return rep

    def zip_to(self, s: int, r: int, via_cli: bool = False) -> dict:
        return self.bring(r, s, self.export(s), via_cli)

    def heads(self, p: int) -> dict:
        """p's own head.json in its mirror of the space (what a space round writes first when the copy wrote)."""
        return {str(f): (f.stat().st_mtime_ns, f.stat().st_size)
                for f in (self.tmp / f"home-{p}" / "spaces").glob(f"*/ENLENS-*/{self.pid[p]}/head.json")}

    def round_(self, p: int) -> dict:
        before = self.items(p)
        heads = self.heads(p) if self.channel == "space" else None
        res = self.sync_round(p)
        if heads is not None and self._space_wrote(res):   # a space round runs the space's round: p's head.json moves when p wrote
            assert self.heads(p) != heads, f"{NAMES[p]}'s round wrote {res.get('wrote')} and its head.json in the space's mirror did not change"
        self.note_relay(p, None, before)
        bad = [x for x in res["problems"] if x["kind"] not in ("documents",)]
        assert not bad, (NAMES[p], bad)
        for e in res.get("read") or []:
            self.note_report(e.get("report") or {})
        self.touch(p)
        self.mod[p] += 1
        self.exchanged = True
        if self.fault_stage == 1:
            self.fault_stage = 2
        return res

    def store_folder(self) -> Path:
        return self.shared if self.channel == "folder" else self.store

    # -- the rules ----------------------------------------------------------------------------------------------------
    def ok(self) -> bool:
        return self._ready

    @precondition(lambda self: self.ok() and self.free_turn() and len(self.did.docs_added) < MAX_DOCS and self.room("add_document"))
    @rule(p=st.integers(0, 2), key_i=st.integers(0, 4), twice=st.booleans(), same_second=st.booleans())
    def add_document(self, p, key_i, twice, same_second):
        """A person adds a document (the same text added on two copies is one document by content: `twice` goes for that)."""
        self._begin(p, same_second)
        have = {d["doc_id"] for d in self.get(p, "/documents")["documents"]}
        free = [k for k in POOL_KEYS if doc_id_of(POOL[k]) not in have]
        if not free:
            return
        added = [k for k in free if self.did.docs_added.get(doc_id_of(POOL[k]))]
        fresh = [k for k in free if not self.did.docs_added.get(doc_id_of(POOL[k]))]
        pick = (added if twice and added else fresh or free)
        key = pick[key_i % len(pick)]
        res = self._upload(p, [POOL[key]], f"b{self.n_steps}")["result"]
        assert res["added"] == 1, res
        did_ = doc_id_of(POOL[key])
        if self.did.docs_added.get(did_):
            self.formed("S5")
        self.did.docs_added.setdefault(did_, []).append(p)
        self.edited(p)

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("check", 6))
    @rule(p=st.integers(0, 2), claim_i=st.integers(0, 4), same_second=st.booleans())
    def check(self, p, claim_i, same_second):
        """A person checks a claim (through the app, with the stand-in grader) and shares it."""
        self._begin(p, same_second)
        held = {self.get(p, "/hypotheses")["hypotheses"][i]["text"] for i in range(len(self.get(p, "/hypotheses")["hypotheses"]))}
        order = [(claim_i + k) % 5 for k in range(5)]
        todo = [c for c in order if CLAIMS[c] not in held and (len(self.keys) < MAX_CHECKS or c in self.keys)]
        if not todo:
            return
        self._check(p, todo[0])
        self.edited(p)

    EDITS = ("note", "note", "judge", "judge", "judge", "rename", "mark", "note_add", "note_edit", "note_remove", "code_describe",
             "code_rename", "code_merge", "code_remove", "code_add", "label", "judge_copy")

    @precondition(lambda self: self.ok() and self.free_turn())   # (an edit costs little: a machine never has no rule left)
    @rule(p=st.integers(0, 2), what=st.sampled_from(EDITS), a=st.integers(0, 9), b=st.integers(0, 9),
          verdict=st.sampled_from(VERDICTS + (None,)), same_second=st.booleans())
    def edit(self, p, what, a, b, verdict, same_second):
        """One edit by one person, through the route they use."""
        self._begin(p, same_second)
        self.count["edit:" + what] += 1
        SyncJourney.ran["edit:" + what] += 1
        held = self.held(p)
        if what in ("note", "judge") and not held:
            return
        if what == "note":
            self._edit_note(p, held[a % len(held)], f"{NOTE_WORDS[b % 4]}-{self.n_steps}")
        elif what == "judge":
            base = held[a % len(held)]
            items = self.items_of(p, base)
            if not items:
                return
            _i, _cid, it = items[b % len(items)]
            mine = self.did.judged.get((p, base, _i, it["passage_id"]))
            if verdict is None and not (mine and mine[0]):
                verdict = VERDICTS[b % 4]
            self._judge(p, base, b, verdict, f"c{self.n_steps}" if verdict else None, at=(_i, it["passage_id"]))
        elif what == "judge_copy":     # amendment 1 (C6): a judgement on a colleague's version kept as a clash copy
            for hid, of in self.sql(p, "SELECT key, of_key FROM sync_copies WHERE kind='check'"):
                part = self._page(p, hid)["parts"][0]
                if part["passages"]:
                    it = part["passages"][b % len(part["passages"])]
                    self.call(p, "PUT", self.pq() + f"/claims/{part['claim_id']}/judgements/{it['passage_id']}",
                              {"verdict": VERDICTS[a % 3], "note": f"copy-{self.n_steps}"})
                    self.edited(p)
                    break
        elif what == "rename":
            docs = sorted(d["doc_id"] for d in self.get(p, "/documents")["documents"])
            self._rename(p, docs[a % len(docs)], (TITLES + ("",))[b % 5])
        elif what == "mark":
            docs = sorted(d["doc_id"] for d in self.get(p, "/documents")["documents"])
            self._mark(p, docs[a % len(docs)], bool(b % 2))
        elif what.startswith("note_"):
            self._note_op(p, what[5:], a, b)
        elif what == "label":
            self._label(p, a, b)
        else:
            self._code(p, what[5:], a, b)

    @precondition(lambda self: self.ok() and self.free_turn() and bool(self.keys) and not self.did.removed_any and self.room("remove_check", 1))
    @rule(p=st.integers(0, 2), a=st.integers(0, 9))
    def remove_check(self, p, a):
        """A person removes a check from their copy (at most once an example)."""
        self._begin(p)
        held = [k for k in self.held(p) if k not in self.did.removed_any]
        if len(held) < 2:
            return
        self._remove_check(p, held[a % len(held)])

    # -- macros: the situations that matter form in one step ----------------------------------------------------------------
    MACROS = {"both_note": ("S1",), "both_judge": ("S3",), "both_rename": ("S8",), "both_merge": ("S8",), "cross": ("S2", "S5"),
              "rm_check": ("S4",), "rm_code": ("S4",), "replay": ("S6",), "fault": ("S7",), "order": ("O",)}
    if RANDOM_PROFILE:
        MACROS["again"] = tuple(f"T:{r}" for r in T_ROWS)
        MACROS["remove_copy"] = ("S4",)
    PRICE = {"cross": "cross", "order": "order", "fault": "converge", "replay": "stale"}

    def missing(self) -> list[str]:
        return [k for k in SHAPES if k not in self.shapes]

    def free_turn(self) -> bool:
        """The free rules (the ones that hunt) take two steps of three while a shape is still to be formed, every step after."""
        return not self.missing() or self.n_steps % 3 == 0

    @precondition(lambda self: self.ok() and bool(self.missing()))
    @rule(kind_i=st.integers(0, 20), p=st.integers(0, 2), shift=st.integers(1, 2), third_first=st.booleans(),
          same_second=st.booleans(), k=st.sampled_from((2, 3)), perm=st.permutations([0, 1, 2]))
    def macro(self, kind_i, p, shift, third_first, same_second, k, perm):
        """The situations that matter, formed in one step while one is missing: two copies edited the same thing before an
        exchange (both change a check's note, judge one excerpt differently, rename or merge codes), a colleague edits after
        taking the maker's later edit and a third copy takes both files (M2), one copy removes what another edits (M3),
        a file again or an older file after a newer one, an exchange that fails and is followed by a good one and a
        convergence, files brought in two orders (P1)."""
        self._macro(kind_i, p, shift, third_first, same_second, k, perm)

    @precondition(lambda self: self.ok() and bool(self.missing()))
    @rule(kind_i=st.integers(0, 20), p=st.integers(0, 2), shift=st.integers(1, 2), third_first=st.booleans(),
          same_second=st.booleans(), k=st.sampled_from((2, 3)), perm=st.permutations([0, 1, 2]))
    def macro_more(self, kind_i, p, shift, third_first, same_second, k, perm):
        """The same, once more: the macros form the input shapes, so they come up twice as often as a plain rule."""
        self._macro(kind_i, p, shift, third_first, same_second, k, perm)

    def _macro(self, kind_i, p, shift, third_first, same_second, k, perm):
        self._begin(p)
        q = (p + shift) % 3
        t3 = 3 - p - q
        pool = [m for m in self.MACROS if m not in self.PRICE or self.afford(self.PRICE[m])]
        todo = [m for m in pool if any(sh not in self.shapes for sh in self.MACROS[m])]
        if not todo:     # (what is missing costs more than is left to spend: nothing to do this step)
            return
        at = kind_i % len(todo)
        for kind in todo[at:] + todo[:at]:    # (the first that can be done: a macro with nothing to work on tries the next)
            if self._macro_kind(kind, kind_i, p, q, t3, shift, third_first, same_second, k, perm):
                SyncJourney.ran["macro:" + kind] += 1
                if os.environ.get("ENLENS_SYNC_DEBUG"):
                    print(f"[step {self.n_steps}] macro {kind} p={p} q={q} same_second={same_second} pending={self.pending} shapes={sorted(self.shapes)}")
                return

    def _macro_kind(self, kind, kind_i, p, q, t3, shift, third_first, same_second, k, perm) -> bool:
        if kind == "replay":
            self._replay(kind_i % 2 and "repeat" or "stale", p, shift)
            return True
        if kind == "fault":
            self._fault(kind_i, p, 1 + kind_i % 4, converge=True)
            return True
        if kind == "order":
            self._order(p, k, perm)
            return True
        if kind == "again":     # amendment 1: a row of the table that has not been formed, alone (a batch of its own row)
            todo_rows = [r for r in T_ROWS if f"T:{r}" not in self.shapes and (r != "D4" or self._pool_free())]
            if not todo_rows or self.count["again"] >= ROWS_TRIED or not self.afford("round_trip"):
                return False       # (the row to try is drawn from those not formed yet)
            # (the row formed in the fewest examples so far: the rows spread over the examples, not the first rows every time)
            row = self._row_to_try(todo_rows, kind_i, (p, shift, third_first, same_second, k, tuple(perm)))
            self.count["again"] += 1
            if not [k for k in self.common_keys(0, 1, 2) if self.did.made.get(k) == [0]]:
                return False
            self.spend("round_trip")
            self.tour_rows(T_BATCH[row], ("C5", "C6") if row == "C6" else (row,))   # (C6 judges on the copy C5 makes)
            return True
        if kind == "remove_copy":     # C5 in the random profiles: a person removes a clash copy they hold, its author edits again
            return self._remove_copy(kind_i, p, q)
        if kind != "cross":
            self.spend("zip")
        if kind == "both_judge" and "S3" not in self.shapes:
            same_second = True
        keys = self.common_keys(p, q)
        if kind in ("both_note", "both_judge", "rm_check") and not keys:
            return False
        gap = (lambda: None) if same_second else (lambda: setattr(self, "second", self.second + 1))
        if kind == "both_note":
            base = keys[kind_i % len(keys)]
            self._edit_note(p, base, f"p{p}-{self.n_steps}")
            gap()
            self._edit_note(q, base, f"q{q}-{self.n_steps}")
            self.pending.append(("check", base))
            self.second += 1
            self.zip_to(q, p)
            
        elif kind == "both_judge":
            base = keys[kind_i % len(keys)]
            items = self.items_of(p, base)
            if not items:
                return False
            i, _cid, it = items[kind_i % len(items)]
            a_v, b_v = VERDICTS[kind_i % 3], VERDICTS[(kind_i + 1) % 3]
            self._judge(p, base, 0, a_v, f"p{self.n_steps}", at=(i, it["passage_id"]))
            gap()
            self._judge(q, base, 0, b_v, f"q{self.n_steps}", at=(i, it["passage_id"]))
            if same_second:
                self.formed("S3")
            self.pending.append(("judge", base))
            self.second += 1
            self.zip_to(q, p)
        elif kind == "both_rename":
            uids = [c["uid"] for c in self.code_state(p)["codes"]]
            common = [u for u in uids if u in {c["uid"] for c in self.code_state(q)["codes"]}]
            if not common:
                return False
            uid = common[kind_i % len(common)]
            self._code_by_uid(p, uid, "rename", f"{CODE_WORDS[0]}{self.n_steps}p")
            gap()
            self._code_by_uid(q, uid, "rename", f"{CODE_WORDS[1]}{self.n_steps}q")
            self.formed("S8")
            self.pending.append(("code", uid))
            self.second += 1
            self.zip_to(q, p)
        elif kind == "both_merge":
            ps, qs = [c["uid"] for c in self.code_state(p)["codes"]], [c["uid"] for c in self.code_state(q)["codes"]]
            common = [u for u in ps if u in qs]
            if len(common) < 2:
                return False
            u1, u2 = common[kind_i % len(common)], common[(kind_i + 1) % len(common)]
            self._merge(p, u1, u2)
            gap()
            self._merge(q, u2, u1)
            self.formed("S8")
            self.pending.append(("code", u1))
            self.second += 1
            self.zip_to(q, p)
        elif kind == "cross":
            keys3 = [k for k in self.common_keys(0, 1, 2) if self.did.made.get(k) == [p]]
            if not keys3:
                return False
            base = keys3[kind_i % len(keys3)]
            self._edit_note(p, base, f"maker-{self.n_steps}")
            if "S5" not in self.shapes:   # a note of the maker's too: the third copy takes it from the other's file, a relay
                self._note_add(p, kind_i, kind_i % 3)
                third_first = False
            self.second += 1
            self.zip_to(p, q)
            self.second += 1
            self._edit_note(q, base, f"other-{self.n_steps}")
            self.second += 1
            self.zip_to(q, p)
            self.second += 1
            first, second = (p, q) if third_first else (q, p)
            self.zip_to(first, t3)
            self.zip_to(second, t3)
            self.spend("cross")
            self.formed("S2")
        elif kind == "rm_check":
            base = keys[kind_i % len(keys)]
            if self.did.removed_any or len(keys) < 2:
                return False
            self._remove_check(p, base)
            gap()
            self._edit_note(q, base, f"after-removal-{self.n_steps}")
            self.formed("S4")
        elif kind == "rm_code":
            ps, qs = [c["uid"] for c in self.code_state(p)["codes"]], [c["uid"] for c in self.code_state(q)["codes"]]
            common = [u for u in ps if u in qs]
            if not common or len(ps) < 2:
                return False
            uid = common[kind_i % len(common)]
            self._code_by_uid(p, uid, "remove")
            gap()
            self._code_by_uid(q, uid, "describe")
            self.formed("S4")
        return True

    def _row_to_try(self, rows: list[str], kind_i: int, drawn: tuple = ()) -> str:
        """The row formed in the fewest examples so far. What an example does may depend on nothing but its own steps, or Hypothesis,
        which plays some again, finds that they go another way: so the row chosen at a place is kept, and the same place gives it
        again. A pasted program sets `state.next_row` before the step, as the failure's report says."""
        place = (kind_i, drawn, self.n_steps, self.second, self.cost, self.channel, tuple(self.pid), tuple(sorted(self.shapes)), tuple(rows))
        row, self.next_row = self.next_row, None
        if row is None:
            row = SyncJourney.rows_chosen.setdefault(place, min(rows, key=lambda r: (SyncJourney.shape_hits[f"T:{r}"], (T_ROWS.index(r) + kind_i) % len(T_ROWS))))
        try:
            note(f"  # (the next step tries the row {row!r}: in a pasted program, state.next_row = {row!r} before it)")
        except Exception:  # noqa: BLE001 - (a pasted program runs outside Hypothesis)
            pass
        return row

    def _remove_copy(self, kind_i, p, q) -> bool:
        """C5: `p` removes a colleague's version of a check it holds as a clash copy; half the time its author edits it
        again and a pass follows (the copy comes back, as a copy)."""
        for base in self.held(p):
            for hid, of in self.sql(p, "SELECT key, of_key FROM sync_copies WHERE kind='check'"):
                if of == base and base not in self.did.removed[p]:
                    note = self._page(p, hid).get("note") or ""
                    self.call(p, "DELETE", self.pq() + f"/hypotheses/{hid}")
                    self.did.copy_removed.add((p, note)); self.did.copy_removed_bases.add(base)
                    self.edited(p)
                    self.tpass({p})
                    if any(n == note for n in (self._page(p, h).get("note") or "" for h, o in
                                               self.sql(p, "SELECT key, of_key FROM sync_copies WHERE kind='check'") if o == base)):
                        self.tfail("C5", f"{NAMES[p]} removed a clash copy and a pass brought the same version back")
                    self.formed("S4")
                    return True
        return False

    def _code_by_uid(self, p: int, uid: str, op: str, name: str | None = None):
        idx = [c["uid"] for c in self.code_state(p)["codes"]].index(uid)
        return self._code(p, op, idx, self.n_steps, name)

    def _merge(self, p: int, u_from: str, u_into: str):
        st_ = self.code_state(p)
        codes = [dict(c) for c in st_["codes"]]
        self._code_put(p, st_, [c for c in codes if c["uid"] != u_from], merges=[{"from": u_from, "into": u_into}])
        self.did.codes[(p, u_from)] = "removed"
        self.did.code_people.setdefault(u_from, set()).add(p)
        self.did.code_people.setdefault(u_into, set()).add(p)
        self._note_kept_apart(u_from)

    # -- exchanges as rules -------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("send_zip") and self.afford("zip"))
    @rule(s=st.integers(0, 2), shift=st.integers(1, 2), cli_i=st.integers(0, 3), same_second=st.booleans())
    def send_zip(self, s, shift, cli_i, same_second):
        """X1/X2: s's file of what it shared goes to r through the app (or, one in four, the command line)."""
        self._begin(s, same_second)
        self.spend("zip")
        self.zip_to(s, (s + shift) % 3, via_cli=cli_i == 0)

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("round") and self.afford("round"))
    @rule(p=st.integers(0, 2), same_second=st.booleans())
    def round(self, p, same_second):
        """X3: the Team tab's Sync now."""
        self._begin(p, same_second)
        self.spend("round")
        self.round_(p)

    REPLAYS = ("repeat", "stale", "truncated")

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("replay") and self.afford("stale"))
    @rule(kind_i=st.integers(0, 5), s=st.integers(0, 2), shift=st.integers(1, 2))
    def replay(self, kind_i, s, shift):
        """X4 a file again, X5 an older file after a newer one, X6 a file cut off: none changes the copy."""
        self._begin(s)
        self._replay(self.REPLAYS[kind_i % 3], s, shift)

    def _replay(self, kind: str, s: int, shift: int):
        r = (s + shift) % 3

        SyncJourney.ran["replay:" + kind] += 1
        self.spend(kind)
        if kind == "repeat":
            if self.last_in[r] is None:
                self.spend("zip")
                self.zip_to(s, r)
            src, idx = self.last_in[r]
            before = self.snap(self.canon_of(r))
            rep = self.bring(r, src, idx)
            after = self.snap(self.canon(r))
            assert not self.report_total(rep), (f"{NAMES[r]} took {NAMES[src]}'s file again and the report says "
                                                f"{self.report_total(rep)}: {rep.get('lines')}\n{self.snap_diff(before, after)}")
            assert before == after, f"{NAMES[r]} took {NAMES[src]}'s file again and the copy changed:\n{self.snap_diff(before, after)}"
            self.formed("S6")
        elif kind == "stale":
            if len(self.zips[s]) < 2:
                self.export(s)
                self.export(s)
            newest = len(self.zips[s]) - 1
            if self.taken[r].get(s, 0) < newest + 1:
                self.bring(r, s, newest)
            before = self.snap(self.canon(r))
            rep = self.bring(r, s, 0)
            after = self.snap(self.canon(r))
            assert not self.report_total(rep), (f"{NAMES[r]} took {NAMES[s]}'s older file and the report says "
                                                f"{self.report_total(rep)}: {rep.get('lines')}\n{self.snap_diff(before, after)}")
            assert before == after, f"{NAMES[r]} took {NAMES[s]}'s older file and the copy changed:\n{self.snap_diff(before, after)}"
            self.formed("S6")
        else:
            data = self.zips[s][self.export(s)].read_bytes()
            before = self.snap(self.canon_of(r))
            code, body = self.call(r, "POST", self.pq() + "/bring-in", raw=data[: len(data) // 2], ok=None)
            assert 400 <= code < 500, f"a file cut off answered {code}: {body}"
            after = self.snap(self.canon(r))
            assert before == after, f"a file cut off changed the copy:\n{self.snap_diff(before, after)}"
            self.fault_stage = 1

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("fault") and self.afford("converge")
                  and self.afford("offline", 2))
    @rule(kind_i=st.integers(0, 1), p=st.integers(0, 2), n=st.integers(1, 4))
    def fault(self, kind_i, p, n):
        """X7 the shared folder (or the space's store) is away during a round, X8 a round stopped at its n-th look."""
        self._begin(p)
        self._fault(kind_i, p, n, converge=False)

    def _fault(self, kind_i: int, p: int, n: int, converge: bool):
        kind_i %= 2
        before = {q: self.snap(self.canon_of(q)) for q in range(3)} if kind_i == 0 else None
        self.spend("offline" if kind_i == 0 else "stopped")
        if kind_i == 0:
            d = self.store_folder()
            away = d.with_name(d.name + "-away")
            d.rename(away)
            try:
                res = self.sync_round(p)
            finally:
                away.rename(d)
            kinds = {x["kind"] for x in res["problems"]}
            assert res["problems"] and kinds <= {"unreachable"}, f"a round with the folder away: {res['problems']}"
            for q in range(3):
                after = self.snap(self.canon(q))
                assert before[q] == after, f"a round with the folder away changed {NAMES[q]}'s copy:\n{self.snap_diff(before[q], after)}"
        else:
            from enlens_claims.sync import folder

            ws = self.ws(p)
            calls = [0]

            def should_stop():
                calls[0] += 1
                return calls[0] >= n

            folder.sync_now(ws, should_stop=should_stop)
            self.touch(p)
            self.mod[p] += 1
            self.exchanged = True
        self.fault_stage = 1
        # S7: a good exchange follows, and (in a macro) a convergence
        self.second += 1
        self.spend("round")
        self.round_(p)
        if converge and self.afford("converge"):
            self._converge()

    # -- amendment 1: every change that travels, and where it must show (T, "the change arrived") ---------------------------
    # A tour batch makes its rows' first values, ONE pass, all second changes, ONE pass, then T for each row: after the
    # pass every copy that holds the thing shows its author's LAST value, and what its author removed or took back shows
    # nowhere. A pass: the authors' rounds, then every copy's round in id order.
    BATCHES = {0: ("C5", "C6", "J1", "J2", "J3", "J4", "J5"), 1: ("N1", "N2", "G1", "D2", "D3", "D4", "D5", "P1"),
               2: ("B2", "B3", "K2", "K4", "H1", "H2", "H3")}

    def tpass(self, authors):
        self.second += 1
        for p in [*dict.fromkeys(authors), *sorted(range(3), key=lambda i: self.pid[i])]:
            self.round_(p)

    def tfail(self, row: str, what: str):
        raise AssertionError(f"T:{row}: {what}")

    def tkey(self):
        """The check the rows work on: Anna's own, held by all three, removed by no one."""
        return next(k for k in self.common_keys(0, 1, 2) if self.did.made.get(k) == [0])

    def _put_j(self, p, base, i, verdict, note=None, words=None, nth=0):
        items = self.items_of(p, base)
        pi, cid, it = items[i % len(items)]
        body = {"verdict": verdict}
        if note is not None:
            body["note"] = note
        if words:
            found = [m for m in range(len(it["text"])) if it["text"].startswith(words, m)]
            body.update(quote=words, quote_start=found[min(nth, len(found) - 1)])
        self.call(p, "PUT", self.pq() + f"/claims/{cid}/judgements/{it['passage_id']}", body)
        self.did.judged[(p, base, pi, it["passage_id"])] = (verdict, self.second)
        self.edited(p)
        return cid, it["passage_id"]

    def _jrow(self, p, cid, pas, who):
        """The author's judgement as copy `p` holds it on the author's own claim; None where the copy has no such claim (it
        holds the author's version of the check as a clash copy, whose claims have ids of their own: a judgement made on a
        clash copy and one of a version only held as a copy are the amendment's C6)."""
        if not self.sql(p, "SELECT 1 FROM user_claims WHERE claim_id=?", (cid,)):
            return None
        return self.sql(p, "SELECT verdict, note, quote, start, end FROM judgements WHERE claim_id=? AND passage_id=? AND person_id=?",
                        (cid, pas, self.pid[who]))

    def claim_hyp(self, p, cid):
        r = self.sql(p, "SELECT hyp_id FROM user_claims WHERE claim_id=?", (cid,))
        return r[0][0] if r else cid

    def claim_base(self, p, cid):
        for c, h in self.sql(p, "SELECT claim_id, hyp_id FROM user_claims WHERE claim_id=?", (cid,)):
            return next((of for k, of in self.sql(p, "SELECT key, of_key FROM sync_copies WHERE kind='check'") if k == h), h)
        return cid

    def _tj_check(self, row, author, cid, pas):
        want = self._jrow(author, cid, pas, author)
        mine = self._page(author, self.claim_hyp(author, cid)).get("note") or ""
        for p in range(3):
            # (asked only where the copy holds the claim AS the author's version of the check: a copy with a version of its own
            # under that claim id, or only a clash copy of the author's version, keeps the judgement on that version's claim)
            got = self._jrow(p, cid, pas, author)
            if got is None or (self._page(p, self.claim_hyp(p, cid)).get("note") or "") != mine:
                continue
            if got != want:
                self.tfail(row, f"{NAMES[p]}'s copy shows {got} of {NAMES[author]}'s judgement, the author's last is {want}")

    def _words_of(self, p, base, i, n=2):
        it = self.items_of(p, base)[i % len(self.items_of(p, base))][2]
        w = it["text"].split()
        return " ".join(w[3:3 + n]), " ".join(w[8:8 + n])

    def _copy_of(self, p, base, note):
        for hid, of in self.sql(p, "SELECT key, of_key FROM sync_copies WHERE kind='check'"):
            if of == base and (self._page(p, hid).get("note") or "") == note:
                return hid
        return None

    def tour(self, batch: int):
        """One batch of the table's rows, each once: first values, a pass, second changes, a pass, T for each row."""
        self._begin()
        self.tour_rows(batch, self.BATCHES[batch])

    def _pool_free(self):
        """The POOL documents none of the three copies holds: the ones row D4 can still add (it needs a document that is new
        to every copy, and `add_document` can use the whole POOL up)."""
        have = set()
        for p in range(3):
            have |= {d["doc_id"] for d in self.get(p, "/documents")["documents"]}
        return [k for k in POOL_KEYS if doc_id_of(POOL[k]) not in have]

    def tour_rows(self, batch: int, rows):
        t0 = time.perf_counter()
        st_ = {}
        base = self.tkey()
        n = self.n_steps
        authors = set()
        # ---- first values
        if "C5" in rows:    # a clash copy of Ben's version in Anna's copy (the maker's), removed by Anna, then Ben edits again
            self._edit_note(1, base, f"t-c5-1-{n}"); authors.add(1)
        if "J1" in rows:
            st_["J1"] = self._put_j(0, base, 0, "supports"); authors.add(0)
        if "J2" in rows:
            st_["J2"] = self._put_j(1, base, 0, "supports", note=f"first-{n}"); authors.add(1)
        if "J3" in rows:
            w1, w2 = self._words_of(2, base, 0)
            st_["J3"] = self._put_j(2, base, 0, "supports", words=w1); authors.add(2)
        if "J4" in rows:
            st_["J4"] = self._put_j(2, base, 1, "refutes"); authors.add(2)
        if "J5" in rows:
            st_["J5"] = self._put_j(1, base, 1, None, note=f"only-a-comment-{n}"); authors.add(1)
        if "N1" in rows:
            st_["N1"] = self._note_add(1, 0, 1); authors.add(1)
        if "N2" in rows:
            st_["N2"] = self._note_add(0, 1, 2); authors.add(0)
        if "G1" in rows:
            for k in (1, 2):
                e = self.call(0, "POST", self.pq() + "/log", {"text": f"log-{k}-{n}"})["entry"]["entry_id"]
                self.call(0, "POST", self.pq() + "/sharing/share", {"items": [{"kind": "log", "key": e}]})
                st_[f"G1.{k}"] = e
            authors.add(0)
        common = set.intersection(*({d["doc_id"] for d in self.get(p_, "/documents")["documents"]} for p_ in range(3)))
        docs = [{"doc_id": d} for d in sorted(common)]
        d0, d1 = docs[0]["doc_id"], docs[1]["doc_id"]
        if "D2" in rows:
            self._mark(0, d0, True); authors.add(0)
        if "D3" in rows:
            self.call(1, "PUT", self.pq() + "/document-roles", {"doc_ids": [d1], "role": "theory"}); self.edited(1); authors.add(1)
        if "D4" in rows:    # a document marked Non-scientific before the others hold it: it arrives marked
            free = self._pool_free()
            st_["D4"] = doc_id_of(POOL[free[0]])
            self._upload(2, [POOL[free[0]]], f"tour{n}")
            self.did.docs_added.setdefault(st_["D4"], []).append(2)
            self._mark(2, st_["D4"], True); authors.add(2)
        if "D5" in rows:
            self._rename(0, d1, f"Tour title {n}"); authors.add(0)
        if "P1" in rows:
            self.call(1, "PUT", "/api/settings", {"your_name": f"Ben {n}"}); self.edited(1); authors.add(1)
        if "B2" in rows or "B3" in rows:
            # a code every copy has: a colleague decides on Anna's label in their own copy, under the name the code has there
            have = [{c["uid"] for c in self.code_state(p)["codes"]} for p in range(3)]
            first = next((c for c in self.code_state(0)["codes"] if all(c["uid"] in x for x in have)), None)
            if first is None:
                rows = tuple(r for r in rows if r not in ("B2", "B3"))
            for k, row in ((0, "B2"), (1, "B3")):
                if row in rows:
                    pas = f"{d0 if k == 0 else d1}:0000"
                    if not self.sql(0, "SELECT 1 FROM passages WHERE passage_id=?", (pas,)):
                        pas = self.sql(0, "SELECT passage_id FROM passages LIMIT 1 OFFSET ?", (k,))[0][0]
                    lid = self.call(0, "POST", self.pq() + "/labels", {"framework": CB, "passage_id": pas, "code": first["code"]})["label_id"]
                    self.edited(0)
                    st_[row] = (first["uid"], pas)
                    assert lid == self._label_now(0, row, st_[row])
            authors.add(0)
        if "K2" in rows or "K4" in rows:
            s0 = self.code_state(0)
            codes = [dict(c) for c in s0["codes"]]
            st_["K2uid"] = codes[0]["uid"]
            if "K2" in rows:
                codes[0]["group"] = f"G1-{n}"
            s0["title"] = f"cb title {n}" if "K4" in rows else s0["title"]
            self._code_put(0, s0, codes)
            authors.add(0)
        if "H1" in rows or "H2" in rows:
            r = self.call(0, "POST", self.pq() + "/themes", {"k": 2})
            run = self.finish(r["job"]["id"])["result"]["run_id"]
            self.call(0, "POST", self.pq() + "/sharing/share", {"items": [{"kind": "themes", "key": run}]})
            st_["H"] = run; authors.add(0); self.edited(0)
        if "H3" in rows:
            r = self.call(1, "POST", self.pq() + "/themes", {"k": 3, "seed": 1})
            run = self.finish(r["job"]["id"])["result"]["run_id"]
            self.call(1, "POST", self.pq() + "/sharing/share", {"items": [{"kind": "themes", "key": run}]})
            st_["H3"] = run; authors.add(1); self.edited(1)
        self.tpass(authors)
        # ---- second changes
        authors = set()
        if "C5" in rows:
            hid = self._copy_of(0, base, f"t-c5-1-{n}")
            if hid is None:
                self.tfail("C5", "Ben's version of Anna's check did not arrive beside hers after a pass")
            self.call(0, "DELETE", self.pq() + f"/hypotheses/{hid}"); self.edited(0)
            self.did.copy_removed.add((0, f"t-c5-1-{n}")); self.did.copy_removed_bases.add(base)
            st_["C5.gone"] = f"t-c5-1-{n}"
            if "C6" in rows:   # (C6, first: Anna judges on the clash copy before she removes it, below)
                pass
            self._edit_note(1, base, f"t-c5-2-{n}"); authors.update({0, 1})
        if "J1" in rows:
            st_["J1"] = self._put_j(0, base, 0, "refutes"); authors.add(0)
        if "J2" in rows:
            st_["J2"] = self._put_j(1, base, 0, "supports", note=f"second-{n}"); authors.add(1)
        if "J3" in rows:
            st_["J3"] = self._put_j(2, base, 0, "supports", words=w2); authors.add(2)
        if "J4" in rows:
            st_["J4"] = self._put_j(2, base, 1, None); authors.add(2)
        if "J5" in rows:
            st_["J5"] = self._put_j(1, base, 1, "supports", note=f"only-a-comment-{n}"); authors.add(1)
        if "N1" in rows:
            self.call(1, "PUT", self.pq() + f"/notes/{st_['N1']}", {"text": f"changed-{n}", "colour": "green"})
            self.did.note_text[st_["N1"]] = f"changed-{n}"; self.edited(1); authors.add(1)
        if "N2" in rows:
            self.call(0, "DELETE", self.pq() + f"/notes/{st_['N2']}"); self.did.note_gone.add(st_["N2"]); self.edited(0); authors.add(0)
        if "G1" in rows:
            self.call(0, "PUT", self.pq() + f"/log/{st_['G1.1']}", {"text": f"log-1-changed-{n}"})
            self.call(0, "DELETE", self.pq() + f"/log/{st_['G1.2']}"); self.edited(0); authors.add(0)
        if "D2" in rows:
            self._mark(0, d0, False); authors.add(0)
        if "D3" in rows:
            self.call(1, "PUT", self.pq() + "/document-roles", {"doc_ids": [d1], "role": None}); self.edited(1); authors.add(1)
        if "P1" in rows:
            self.call(1, "PUT", "/api/settings", {"your_name": f"Benedek {n}"}); self.edited(1); authors.add(1)
        if "B2" in rows:
            self.call(0, "PUT", self.pq() + f"/labels/{self._label_on_page(0, 'B2', st_['B2'])}", {"decision": "accept", "note": f"agree-{n}"})
            self.call(1, "PUT", self.pq() + f"/labels/{self._label_on_page(1, 'B2', st_['B2'])}", {"decision": "change", "relevance": "mentioned", "note": f"b-changed-{n}"})
            self.edited(0); self.edited(1); authors.update({0, 1})
        if "B3" in rows:
            self.call(2, "PUT", self.pq() + f"/labels/{self._label_on_page(2, 'B3', st_['B3'])}", {"decision": "reject", "note": f"c-reject-{n}"}); self.edited(2); authors.add(2)
        if "K2" in rows:
            s0 = self.code_state(0); codes = [dict(c) for c in s0["codes"]]
            if st_["K2uid"] in [c["uid"] for c in codes]:
                codes[[c["uid"] for c in codes].index(st_["K2uid"])]["group"] = f"G2-{n}"
            self._code_put(0, s0, codes); authors.add(0)
        if "K4" in rows:
            s0 = self.code_state(0); s0["title"] = f"cb title two {n}"; self._code_put(0, s0, [dict(c) for c in s0["codes"]]); authors.add(0)
        if "H2" in rows:
            v = self.get(0, f"/themes/{st_['H']}")
            self.call(0, "PUT", self.pq() + f"/themes/{st_['H']}/edit", {"what": "rename", "theme_id": v["themes"][0]["theme_id"], "value": f"Tour theme {n}"})
            self.edited(0); authors.add(0)
        if "H3" in rows:
            self.call(1, "DELETE", self.pq() + f"/themes/{st_['H3']}"); self.edited(1); authors.add(1)
            self.did.runs_removed.add(st_["H3"])
        self.tpass(authors)
        if "B3" in rows:    # Clear: taken back by its author, in a pass of its own
            self.call(2, "PUT", self.pq() + f"/labels/{self._label_now(2, 'B3', st_['B3'])}", {"decision": "clear"}); self.edited(2)
            self.tpass({2})
        # ---- T for every row
        for row in rows:
            self._t_check(row, st_, base, d0, d1, n)
            if f"T:{row}" not in self.shapes:
                self.formed(f"T:{row}")
        SyncJourney.where["tour"] += int(1000 * (time.perf_counter() - t0))

    def _t_check(self, row, st_, base, d0, d1, n):
        if row == "C5":
            old, new = f"t-c5-1-{n}", f"t-c5-2-{n}"
            notes = [(self._page(0, h).get("note") or "") for h, of in self.sql(0, "SELECT key, of_key FROM sync_copies WHERE kind='check'") if of == base]
            if old in notes or new not in notes:
                self.tfail(row, f"after Ben's later edit Anna's copies of his version are {notes}: the removed {old!r} must not be there, {new!r} must")
        elif row == "C6":
            # a judgement on a clash copy, kept (removing the copy takes its judgements with it): Anna judges the second excerpt
            # on her clash copy of Ben's version of the check; it must show under the base check in the copies that hold that
            # version
            hid = self._copy_of(0, base, f"t-c5-2-{n}")
            if hid is None:
                self.tfail(row, "Ben's version did not arrive beside Anna's check")
            cpart = self._page(0, hid)["parts"][0]
            it = cpart["passages"][1 % len(cpart["passages"])]
            self.call(0, "PUT", self.pq() + f"/claims/{cpart['claim_id']}/judgements/{it['passage_id']}", {"verdict": "partially_supports", "note": f"on-copy-{n}"})
            self.edited(0)
            self.tpass({0})
            for p in (1, 2):
                holds = self._copy_of(p, base, f"t-c5-2-{n}") is not None or (self._page(p, base).get("note") or "") == f"t-c5-2-{n}"
                if holds and not self.sql(p, "SELECT 1 FROM judgements WHERE person_id=? AND note=?", (self.pid[0], f"on-copy-{n}")):
                    self.tfail(row, f"{NAMES[p]} holds Ben's version of the check and has no judgement of Anna's on it")
        elif row in ("J1", "J2", "J3", "J4", "J5"):
            self._tj_check(row, {"J1": 0, "J2": 1, "J3": 2, "J4": 2, "J5": 1}[row], *st_[row])
        elif row == "N1":
            want = {(x[0], x[6], x[7]) for x in self.canon_of(1)["K4"] if x[0] == st_["N1"]}
            for p in range(3):
                got = {(x[0], x[6], x[7]) for x in self.canon_of(p)["K4"] if x[0] == st_["N1"]}
                if got != {(st_["N1"], f"changed-{n}", "green")}:
                    self.tfail(row, f"{NAMES[p]}'s copy shows the note as {got}")
        elif row == "N2":
            for p in range(3):
                if any(x[0] == st_["N2"] for x in self.canon_of(p)["K4"]):
                    self.tfail(row, f"{NAMES[p]}'s copy still shows the note its author removed")
        elif row == "G1":
            for p in range(3):
                got = {e["entry_id"]: e["text"] for e in self.get(p, "/log?limit=500")["entries"] if e.get("kind") == "entry"
                       and e["person_id"] == self.pid[0] and e["entry_id"] in (st_["G1.1"], st_["G1.2"])}
                if got != {st_["G1.1"]: f"log-1-changed-{n}"}:
                    self.tfail(row, f"{NAMES[p]}'s copy shows Anna's log entries as {got}")
        elif row == "D2":
            for p in range(3):
                if d0 in self.get(p, "/document-roles")["nonscientific"]:
                    self.tfail(row, f"{NAMES[p]}'s copy still shows the document Non-scientific after Anna marked it, then cleared it")
        elif row == "D3":
            for p in range(3):
                got = self.get(p, f"/documents/{d1}/role")["role"]
                if got is not None:
                    self.tfail(row, f"{NAMES[p]}'s copy shows the role {got!r} after Ben set it and cleared it")
        elif row == "D4":
            for p in range(3):
                held = {d["doc_id"] for d in self.get(p, "/documents")["documents"]}
                if st_["D4"] not in held or st_["D4"] not in self.get(p, "/document-roles")["nonscientific"]:
                    self.tfail(row, f"{NAMES[p]}'s copy shows the document Carol marked before it travelled as {'absent' if st_['D4'] not in held else 'not Non-scientific'}")
        elif row == "D5":
            for p in (1, 2):
                t = next(d["title"] for d in self.get(p, "/documents")["documents"] if d["doc_id"] == d1)
                if t == f"Tour title {n}":
                    self.tfail(row, f"{NAMES[p]}'s copy took Anna's new title (a rename stays in the renamer's copy)")
        elif row == "P1":
            for p in range(3):
                got = self.canon_of(p)["K8"].get(self.pid[1])
                if got != f"Benedek {n}":
                    self.tfail(row, f"{NAMES[p]}'s copy names Ben {got!r}, his last name is 'Benedek {n}'")
        elif row == "B2":
            # his change of a person's label is his own choice, and stands beside Anna's in every copy (choices.py)
            chose = [self.sql(p, "SELECT value FROM meta WHERE key LIKE 'choice:label:%' AND key LIKE ?", (f"%|{self._label_now(p, row, st_['B2'])}|{self.pid[1]}",))
                     for p in range(3)]
            if any(c != chose[1] for c in chose) or [json.loads(r[0])["v"][0] for r in chose[1]] != ["mentioned"]:
                self.tfail(row, f"the copies hold what Ben chose for the label as {chose}")
        elif row == "B3":
            for p in range(3):
                if held := self._reviews(p, self._label_now(p, row, st_["B3"]), 2):
                    self.tfail(row, f"{NAMES[p]}'s copy still holds Carol's decision on the label she cleared: {held}")
        elif row == "K2":
            for p in range(3):
                cs_ = self.code_state(p)
                if st_["K2uid"] in {x["uid"] for x in cs_.get("clashes", [])}:
                    continue    # (a copy that kept its own wording of the code beside Anna's keeps its own group: an open clash)
                got = [c["group"] for c in cs_["codes"] if c["uid"] == st_["K2uid"]]
                if got and got != [f"G2-{n}"] and st_["K2uid"] not in self.rm_edit_codes:
                    self.tfail(row, f"{NAMES[p]}'s copy has the code in group {got}, Anna's last is 'G2-{n}'")
        elif row == "K4":
            for p in range(3):
                t = next(c["title"] for c in self.get(p, "/codebooks")["codebooks"] if c["name"] == CB)
                if t != f"cb title two {n}":
                    self.tfail(row, f"{NAMES[p]}'s copy titles the codebook {t!r}, Anna's last is 'cb title two {n}'")
        elif row == "H1":
            want = self._k9(0)
            for p in (1, 2):
                if st_["H"] not in self._k9(p):
                    self.tfail(row, f"{NAMES[p]}'s copy has no theme run {st_['H']} that Anna made and shared")
        elif row == "H2":
            for p in range(3):
                names = [t["name"] for t in self.get(p, f"/themes/{st_['H']}")["themes"]]
                if f"Tour theme {n}" not in names:
                    self.tfail(row, f"{NAMES[p]}'s copy names the themes {names}: Anna's rename 'Tour theme {n}' is missing")
        elif row == "H3":
            if st_["H3"] in self._k9(1):
                self.tfail(row, f"Ben removed the theme run {st_['H3']} and his copy shows it again")

    def _label_now(self, p, row, label) -> str:
        """The id copy `p` has now for the label Anna gave (`label`: the code's uid, the passage). The id is made from the
        code's name, so it is another one once a colleague's rename or merge of the code has come in."""
        from enlens_claims import frameworks, profile

        uid, pas = label
        names = {c["uid"]: c["code"] for c in self.code_state(p)["codes"]}
        removed = (frameworks.get(CB, self.ws(p)).meta or {}).get("removed") or {}
        passed = set()
        while uid not in names and uid not in passed and (removed.get(uid) or {}).get("merged_into_uid"):
            passed.add(uid)
            uid = removed[uid]["merged_into_uid"]
        lid = profile.label_id(CB, pas, names.get(uid) or (removed.get(uid) or {}).get("code") or "", "person")
        if not self.sql(p, "SELECT 1 FROM labels WHERE label_id=?", (lid,)):
            self.tfail(row, f"{NAMES[p]}'s copy has no label by Anna on {pas} (code {label[0]}, now {uid}: {names.get(uid)!r})")
        return lid

    def _label_on_page(self, p, row, label) -> str:
        """The same, for a decision: a person decides on what the document's page shows them, so the page has this id."""
        lid = self._label_now(p, row, label)
        shown = [i["label_id"] for c in self.get(p, f"/documents/{label[1].split(':')[0]}/profile?framework={CB}")["codes"] for i in c["items"]]
        if lid not in shown:
            self.tfail(row, f"{NAMES[p]}'s page of the document shows the labels {shown}, not Anna's ({lid})")
        return lid

    def _reviews(self, p, label_id, who):
        return self.sql(p, "SELECT decision, note, corrected FROM reviews WHERE item_kind='label' AND item_id=? AND person_id=? ORDER BY review_id",
                        (label_id, self.pid[who]))

    def _k9(self, p, proj=None) -> dict:
        """K9: theme runs by id: theme names, sizes and whether removed."""
        out = {}
        for r in self.get(p, "/themes", proj=proj)["runs"]:
            v = self.get(p, f"/themes/{r['run_id']}", proj=proj)
            out[r["run_id"]] = tuple(sorted((t["name"], t["size"], bool(t["removed"])) for t in v["themes"]))
        return out

    # -- what a copy must keep, whatever came in (after every step, for the copies the step touched) ----------------------
    @staticmethod
    def snap(c: dict) -> dict:
        """The part of a picture that must not change when nothing new came in (ids of clash copies included). Judgements
        by the version they sit on (K3v), not by the check (K3): a judgement that moves onto another version, or onto a
        second one, is a change too."""
        return {"docs": c["K1"]["docs"], "nonsci": c["K1"]["nonsci"], "titles": c["K1"]["titles"], "K2": c["K2"]["versions"],
                "copies": c["K2"]["copies"], "primary": c["K2"]["primary"], "K3v": c["K3v"], "K4": c["K4"], "K5": c["K5"],
                "K6": c["K6"], "K8": c["K8"],
                "K7": {x for x in c["K7"] if x[0] != "check" or "-" not in x[1]}}   # (a clash copy's id is its copy's own)

    @staticmethod
    def snap_diff(a: dict, b: dict) -> str:
        return "\n".join(f"  {k}: {a[k]} -> {b[k]}" for k in a if a[k] != b[k])[:2500]

    def check_copy(self, p: int, c: dict) -> list[str]:
        out = []
        me = self.pid[p]
        copies = c["K2"]["copies"]
        # I2 no copy holds two versions of one base key with equal content, a clash copy of a clash copy, or more versions
        # than people who made or edited it
        for hid, of in copies.items():
            if of in copies or hid.count("-") >= 2:
                out.append(f"I2 {NAMES[p]}: {hid} is a clash copy of a clash copy ({of})")
        for base, vers in c["K2"]["versions"].items():
            if len(vers) != len(set(vers)):
                out.append(f"I2 {NAMES[p]}: {base} holds one version twice: {vers}")
            # (distinct versions: a twice-held one is the first check's.) At most one version of your own and one of each
            # colleague: a colleague who edited nothing may still be the one whose file shows a version (a version of Ben's
            # that Carol took and sent on is held beside Anna's, who never saw Ben's own file hold it, until Carol moves on:
            # the addendum's section 3 (a)), so "no more versions than people who made or edited it" is not a property
            if len(set(vers)) > len(NAMES):
                out.append(f"I2 {NAMES[p]}: {base} holds {len(set(vers))} different versions, {len(NAMES)} people in the team")
        # I3 what p removed is absent from p's copy
        for base in self.did.removed[p]:
            # (the check itself: a colleague's version kept beside it as a clash copy is another row, which stays until it is
            # removed too: counting it was a false alarm)
            if base in c["K2"]["primary"]:
                out.append(f"I3 {NAMES[p]} removed {base} and holds it again")
        for nid in self.did.note_gone:
            if self.did.note_added[nid][0] == p and any(n[0] == nid for n in c["K4"]):
                out.append(f"I3 {NAMES[p]} removed note {nid} and holds it again")
        # I4 a colleague's version of your own check never replaces yours
        for base, makers in self.did.made.items():
            if makers == [p] and base in c["K2"]["primary"] and base not in self.did.removed[p]:
                want = self.did.notes.get((p, base), self.did.first_note.get(base, ""))
                got = c["K2"]["primary"][base][1]
                if got != want:
                    out.append(f"I4 {NAMES[p]}'s own check {base} holds the note {got!r}, its maker's last is {want!r}")
        # I5 the verdict shown is the viewer's own, else the latest colleague's, else the AI's
        rows: dict[tuple, list] = {}
        for cid, pas, who, verdict, at in c["judgements"]:
            rows.setdefault((cid, pas), []).append((who, verdict, at))
        for hid, pg in c["K2"]["pages"].items():
            for part in pg["parts"]:
                for it in part["passages"]:
                    got = rows.get((part["claim_id"], it["passage_id"]), [])
                    mine = [v for w, v, _at in got if w == me]
                    others = [(at, v) for w, v, at in got if w != me]
                    if mine:
                        want = set(mine)
                    elif others:
                        top = max(at for at, _v in others)
                        want = {v for at, v in others if at == top}
                    else:
                        want = {None}
                    shown = it.get("user_verdict")
                    if shown not in want:
                        out.append(f"I5 {NAMES[p]}: {hid} {it['passage_id']} shows {shown!r}, expected one of {sorted(map(str, want))} from {got}")
        # I7 a title is the copy's own last rename, or read from the file; never a colleague's rename
        for doc, title in c["K1"]["titles"].items():
            text = next((t for t in ALL_TEXTS.values() if doc_id_of(t) == doc), None)
            own = self.did.titles.get((p, doc), "absent")
            if own != "absent" and own:
                want = {nfc(" ".join(own.split()))}
            elif text is not None:
                want = {nfc(read_title(text))}
            else:
                continue
            if title not in want:
                out.append(f"I7 {NAMES[p]}: document {doc} is titled {title!r}, expected one of {sorted(want)}")
        return out

    @invariant()
    def inv_copies(self):
        """After every step, for the copies it touched: I2 to I5 and I7 (I1 is checked where an edit is made)."""
        if not self._ready or not self.dirty:
            return
        problems = []
        for p in sorted(self.dirty):
            c = self.canon_of(p)
            problems += self.check_copy(p, c)
        self.dirty = set()
        assert not problems, "\n".join(problems)
        if self.exchanged:
            self.exchanged = False
            self.resolve_pending()

    def resolve_pending(self):
        """S1 formed: the same thing changed on two copies, then exchanged (a clash formed, for a note or a code)."""
        for kind, key in list(self.pending):
            seen = False
            for p in range(3):
                c = self.canon_of(p)
                if kind == "check" and len(c["K2"]["versions"].get(key, [])) >= 2:
                    seen = True
                elif kind == "code" and any(key in cb["clashes"] or any(e[1] == key for e in cb["events"]) for cb in c["K5"].values()):
                    seen = True
                elif kind == "judge":
                    seen = True
            if seen:
                self.pending.remove((kind, key))
                self.formed("S1")

    # -- the properties that need several copies ------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.n_steps >= 5 and self.orders < 2 and self.room("order")
                  and self.afford("order"))
    @rule(r=st.integers(0, 2), k=st.sampled_from((2, 3)), perm=st.permutations([0, 1, 2]))
    def order(self, r, k, perm):
        """P1 (HARD, the owner's "order must not matter"): a copy of r's project brings the same files in one order, r itself
        in sorted order: they must then agree on everything, titles and statuses too."""
        self._begin(r)
        self._order(r, k, perm)

    def _order(self, r, k, perm):
        from enlens_claims import home

        t0 = time.perf_counter()
        self.orders += 1
        self.spend("order")
        others = [x for x in range(3) if x != r]
        files = [(s, self.export(s)) for s in others]
        if k == 3:
            s = others[perm[0] % 2]
            files.append((s, 0 if len(self.zips[s]) > 2 else len(self.zips[s]) - 1))
        seq = [files[i] for i in perm if i < k]
        srt = sorted(files)
        # the files share an item (O)?
        a, b = others
        if set(self.held(a)) & set(self.held(b)):
            self.formed("O")
        self.as_(r)
        path = home.project_path(PROJECT)
        home.close_project(path)
        name = "Team order1"
        shutil.copytree(path, path.parent / name)    # (a copy of r's folder: it takes the files in the drawn order; r itself, in sorted order)
        self.call(r, "DELETE", self.pq(name) + "/shared-folder", ok=(200, 400, 404))
        for s_, idx in seq:
            self.call(r, "POST", self.pq(name) + "/bring-in", raw=self.zips[s_][idx].read_bytes())
        for s_, idx in srt:
            self.bring(r, s_, idx)
        c1, c2 = self.canon(r, name), self.canon(r)
        problems = self.diff(c1, c2, soft=True, same_person=r)
        problems += self.i6(c1, c2)
        for doc in c1["K1"]["titles"]:     # titles: every one is the same in both orders
            if c1["K1"]["titles"][doc] != c2["K1"]["titles"].get(doc):
                problems.append(f"titles: {doc} is {c1['K1']['titles'][doc]!r} in one order, {c2['K1']['titles'].get(doc)!r} in the other")
        bag = lambda c: sorted(  # noqa: E731
            ((self._base(c, hid), pg["status"], tuple(x["status"] for x in pg["parts"]),
              tuple((it["passage_id"], it.get("user_verdict")) for part in pg["parts"] for it in part["passages"]))
             for hid, pg in c["K2"]["pages"].items() if not self._gone(self._base(c, hid))), key=repr)
        if bag(c1) != bag(c2):
            problems.append(f"statuses and shown verdicts differ: {bag(c1)} / {bag(c2)}")
        self.as_(r)
        home.close_project(home.project_path(name))
        shutil.rmtree(path.parent / name, ignore_errors=True)
        assert not problems, f"P1 {NAMES[r]} took {[(NAMES[s_], i) for s_, i in seq]} (a copy) and {[(NAMES[s_], i) for s_, i in srt]}:\n  " + "\n  ".join(problems)
        SyncJourney.where["order"] += int(1000 * (time.perf_counter() - t0))

    @staticmethod
    def _base(c: dict, hid: str) -> str:
        return c["K2"]["copies"].get(hid, hid)

    @precondition(lambda self: self.ok() and self.free_turn() and self.n_steps >= 4 and self.trips < 2 and self.room("round_trip")
                  and self.afford("round_trip"))
    @rule(a=st.integers(0, 2), shift=st.integers(1, 2))
    def round_trip(self, a, shift):
        """P2 (HARD): a's file to b, b's to a, once more each way: nothing changes the second time, and reports say zero."""
        self._begin(a)
        t0 = time.perf_counter()
        self.trips += 1
        self.spend("round_trip")
        b = (a + shift) % 3
        key = frozenset((a, b))
        quiet = self.synced.get(key) == (self.mod[a], self.mod[b])
        first = self.snap(self.canon_of(a))
        self.zip_to(a, b)
        self.zip_to(b, a)
        if quiet:
            now = self.snap(self.canon(a))
            assert now == first, f"{NAMES[b]} had no news for {NAMES[a]} and {NAMES[a]}'s copy changed:\n{self.snap_diff(first, now)}"
        ca, cb_ = self.snap(self.canon(a)), self.snap(self.canon(b))
        r1 = self.zip_to(a, b)
        r2 = self.zip_to(b, a)
        for who, rep in ((b, r1), (a, r2)):
            assert not self.report_total(rep), f"the second round trip told {NAMES[who]} {self.report_total(rep)}"
        assert self.snap(self.canon(a)) == ca, f"{NAMES[a]} changed on the second round trip:\n{self.snap_diff(ca, self.snap(self.canon(a)))}"
        assert self.snap(self.canon(b)) == cb_, f"{NAMES[b]} changed on the second round trip:\n{self.snap_diff(cb_, self.snap(self.canon(b)))}"
        self.synced[key] = (self.mod[a], self.mod[b])
        SyncJourney.where["trip"] += int(1000 * (time.perf_counter() - t0))

    @precondition(lambda self: self.ok() and self.free_turn() and self.n_since_conv >= 3 and self.convs < (1 if "S7" not in self.shapes else 2)
                  and self.room("converge")
                  and self.afford("converge"))
    @rule()
    def converge(self):
        """P3: rounds until none writes (at most six passes), then the copies agree, nothing is lost, and a pass more and
        every copy taking its last file again change nothing."""
        self._begin()
        self._converge()

    def _converge(self):
        t0 = time.perf_counter()
        self.convs += 1
        self.spend("converge")
        self.rounds_quiet()
        cs = self._converged_check("convergence")
        snaps = [self.snap(c) for c in cs]
        for p in range(3):
            self.touch(p)
        self.second += 1
        for p in sorted(range(3), key=lambda i: self.pid[i]):
            res = self.sync_round(p)
            assert not (res["wrote"] or {}).get("seq") if isinstance(res.get("wrote"), dict) or res.get("wrote") is None else True, res
        for p in range(3):
            assert self.snap(self.canon(p)) == snaps[p], f"a pass more changed {NAMES[p]}:\n{self.snap_diff(snaps[p], self.snap(self.canon(p)))}"
        # (X4 was planned on each copy; one copy a pass, in turn, costs a third as much: 2.6 MB a file)
        for r in [(self.convs - 1) % 3]:
            if self.last_in[r] is not None:
                s, idx = self.last_in[r]
                rep = self.bring(r, s, idx)
                total = set(self.report_total(rep))
                assert not total, f"{NAMES[r]} took {NAMES[s]}'s last file again after convergence: {self.report_total(rep)}"
                assert self.snap(self.canon(r)) == snaps[r], f"{NAMES[r]} changed on taking its last file again:\n{self.snap_diff(snaps[r], self.snap(self.canon(r)))}"
        for a in range(3):
            for b in range(a + 1, 3):
                self.synced[frozenset((a, b))] = (self.mod[a], self.mod[b])
        self.n_since_conv = 0
        if self.fault_stage == 2:
            self.formed("S7")
            self.fault_stage = 0
        self.exchanged = True
        SyncJourney.versions.append(max(len(v) for c in cs for v in c["K2"]["versions"].values()) if cs[0]["K2"]["versions"] else 0)
        SyncJourney.where["converge"] += int(1000 * (time.perf_counter() - t0))


# ---------------------------------------------------------------------------------------------------------------------
# The tests
# ---------------------------------------------------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _sync_clean_up():
    """A pasted program that fails halfway never reaches `state.teardown()`: its server, its folders and its patches are
    put away after the test, as the printed program would have done at its end."""
    yield
    for machine in list(SyncJourney.alive):
        machine.teardown()


def _report(name: str):
    n = max(SyncJourney.steps, 1)
    mb = (writemeter.written() - SyncJourney.wrote_before) / 1e6
    p = settings.get_profile(name)
    print(f"\nsync journey ({name}: max_examples={p.max_examples}, steps up to {p.stateful_step_count}; Hypothesis ran "
          f"{SyncJourney.examples} machines): {SyncJourney.examples} examples, {SyncJourney.steps} steps, "
          f"{SyncJourney.seconds:.1f} s ({SyncJourney.seconds / n:.2f} s per step), {mb:.0f} MB written "
          f"({mb / max(SyncJourney.examples, 1):.0f} MB per example)")
    print("MB written by rule: " + ", ".join(f"{k} {v / 1e6:.0f}" for k, v in sorted(SyncJourney.megabytes.items())))
    print("seconds in set-up / P1 / P2 / P3: " + " / ".join(f"{SyncJourney.where[k] / 1000:.1f}" for k in ("setup", "order", "trip", "converge")))
    print("rules run: " + ", ".join(f"{k} {v}" for k, v in sorted(SyncJourney.ran.items())))
    print("steps per example: " + " ".join(str(n) for n in sorted(SyncJourney.lengths)))
    print("versions per base key at the end of a P3: " + " ".join(str(n) for n in SyncJourney.versions))
    print("input shapes formed (examples): " + ", ".join(
        f"{k} {SyncJourney.shape_hits[k]}/{SyncJourney.examples}" for k in SHAPES) +
        f" (of {sum(1 for n in SyncJourney.lengths if n > 1)} examples that took a step)")


def _begin():
    SyncJourney.examples = SyncJourney.steps = 0
    SyncJourney.ran = Counter()
    SyncJourney.shape_hits = Counter()
    SyncJourney.rows_chosen = {}
    SyncJourney.lengths = []
    SyncJourney.versions = []
    SyncJourney.where = Counter()
    SyncJourney.megabytes = Counter()
    SyncJourney.seconds = 0.0
    SyncJourney.wrote_before = writemeter.written()


def _enough_shapes(name: str):
    """From `sync-ci` up: each input shape must have formed in its share of the examples, so that a later change to a
    strategy cannot drop a situation without anyone noticing."""
    short = []
    # (Hypothesis runs about as many trivial examples, of one step, as real ones: a share is of the examples that took a step
    # beyond the team's set-up; the report prints both)
    real = sum(1 for n in SyncJourney.lengths if n > 1) or SyncJourney.examples
    for k, (a, b, what) in SHAPES.items():
        need = math.ceil(real * a / b)
        if SyncJourney.shape_hits[k] < need:
            short.append(f"{k} ({what}): {SyncJourney.shape_hits[k]} of {real} examples that took a step, at least {need} wanted")
    assert not short, "input shapes below their minimum share:\n  " + "\n  ".join(short)


def _run(name: str):
    _begin()
    with pytest.MonkeyPatch.context() as mp:
        _cap_shrinking(mp)
        same_programs_alone(mp, settings.get_profile(name))
        run_state_machine_as_test(SyncJourney, settings=settings.get_profile(name))
    _report(name)
    if name in ("sync-ci", "sync-win", "sync-long", "sync-custom"):
        _enough_shapes(name)


@pytest.mark.random
@pytest.mark.skipif(LONG, reason="ENLENS_LONG_RANDOM=1 runs test_sync_journey_long")
def test_sync_journey():
    """Three copies of a project, in any order of edits and exchanges: they agree, nothing is lost, the manual's rules hold."""
    _run(PROFILE_NAME)


@pytest.mark.heavy
@pytest.mark.random
@pytest.mark.skipif(not LONG, reason="the long, exploring run: ENLENS_LONG_RANDOM=1")
def test_sync_journey_long():
    """The bug-finding run (the nightly job): random seeds; a failure prints the program and its @reproduce_failure blob. In a new process
    the blob can try other rows (`_row_to_try`): there, paste the program with the rows its notes name, and run it with ENLENS_LONG_RANDOM=1 (`ROWS_TRIED`)."""
    _run("sync-long")


def test_a_pasted_program_runs_outside_hypothesis():
    """The pattern for a regression test: the lines Hypothesis printed for a failing run, pasted as they were (this one is
    built from a passing run: two copies change one check's note and meet, a third takes both files, a judgement)."""
    state = SyncJourney()
    state.team(channel='folder', order=[0, 1, 2])
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=0, perm=[0, 1, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.edit(a=0, b=1, p=2, same_second=False, verdict='refutes', what='judge')
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.round(p=1, same_second=False)
    state.inv_copies()
    state.teardown()


def test_a_program_played_again_tries_the_same_rows(monkeypatch):
    """Hypothesis plays some programs twice. The rows the machine tries went by what every program before had formed, so the second time
    went another way (the nightly run then ended with "Inconsistent data generation", and no fault to show)."""
    monkeypatch.setattr(SyncJourney, "shape_hits", Counter())
    monkeypatch.setattr(SyncJourney, "rows_chosen", {})

    def play() -> list[str]:
        state, rows = SyncJourney(), []
        for kind_i in (4, 0, 17):
            rows.append(state._row_to_try([r for r in T_ROWS if r not in rows], kind_i))
            state.n_steps += 1
        state.teardown()
        return rows

    first = play()
    SyncJourney.shape_hits.update({f"T:{r}": 3 for r in first})      # (what the first time formed counts from now on)
    assert play() == first
    monkeypatch.setattr(SyncJourney, "rows_chosen", {})
    assert not set(play()) & set(first)                              # another program goes for the rows formed least


def test_sync_every_change_travels():
    """Amendment 1 (the fixed second test): every row of the table of changes that travel after the thing first travelled,
    once, in three batches (a pasted program, no Hypothesis draw): first values, one pass, second changes, one pass, then T:
    every copy shows its author's last value, and what an author removed or took back shows nowhere."""
    state = SyncJourney()
    t0 = writemeter.written()
    state.team(channel='folder', order=[0, 1, 2])
    for batch in (0, 1, 2):
        mark = writemeter.written()
        state.tour(batch=batch)
        state.inv_copies()
        print(f"\ntour batch {batch}: {(writemeter.written() - mark) / 1e6:.0f} MB")
    state.converge()
    state.inv_copies()
    print(f"every change travels: {(writemeter.written() - t0) / 1e6:.0f} MB, the table's rows T:" + " ".join(
        r for r in T_ROWS if f"T:{r}" in state.shapes))
    state.teardown()


def test_found_p1_a_code_removed_comes_back_when_a_merge_of_it_is_undone():
    """P1 (the long run): Ben removed a code (K2) that Carol reworded and later merged into K1, while Anna had merged K1
    into K2 earlier (opposite merges: Anna's stands, Carol's is undone). A copy of Ben's project that took Carol's file
    before Anna's brought K2 back, though Ben had removed it himself; Ben's copy, taking Anna's first, kept it removed.
    Undoing a merge gives back only what that merge took away (sync/codebook_merge.py, `back_here`)."""
    state = SyncJourney()
    state.team(channel='folder', order=[0, 2, 1])
    state.inv_copies()
    state.macro(k=2, kind_i=18, p=0, perm=[1, 2, 0], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=0, p=1, perm=[1, 0, 2], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.check(claim_i=3, p=1, same_second=False)
    state.inv_copies()
    state.macro(k=2, kind_i=13, p=1, perm=[2, 1, 0], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=9, p=0, perm=[1, 2, 0], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro(k=3, kind_i=14, p=2, perm=[1, 2, 0], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=20, p=0, perm=[1, 0, 2], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=14, p=1, perm=[2, 1, 0], same_second=True, shift=2, third_first=False)
    state.teardown()


def test_found_x5_a_colleagues_judgement_belongs_to_the_excerpt():
    """X5 (the long run): Ben holds his own version of a check and Carol's, which clashes with it, as a clash copy. Carol's
    newest file brought her judgement of an excerpt onto her version only; her older file, taken after it, brought the same
    judgement onto Ben's own version (in it, hers was older than his), so an older file changed the copy. Next to it, a
    later change or take-back of hers reached only the version she holds. A person's judgement belongs to the excerpt,
    whatever the version of the check: their newest one applies to every version that has the excerpt
    (sync/merge.py, `_by_excerpt`)."""
    state = SyncJourney()
    state.team(channel='folder', order=[2, 0, 1])
    state.inv_copies()
    state.macro_more(k=2, kind_i=11, p=0, perm=[1, 0, 2], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=0, perm=[2, 1, 0], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=17, p=0, perm=[2, 0, 1], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.replay(kind_i=1, s=2, shift=2)
    state.teardown()


def test_found_f5_a_rename_after_the_reading_was_written_stays_in_the_renamers_copy():
    """F5 (the long run): Anna added a document and sent it (its reading went into the shared folder then), renamed it
    and sent again. Carol took the document in with Anna's stub, which carried Anna's own title, and kept it: the reading,
    written before the rename, said nothing of one. A title a person gave a document is in their copy only (the manual,
    Rename): what leaves a copy carries the title the document would have without it (`sharing.shared_title`)."""
    state = SyncJourney()
    state.team(order=[1, 2, 0], channel='folder')
    state.inv_copies()
    state.add_document(p=0, key_i=0, same_second=False, twice=False)
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.edit(a=1, b=0, p=0, same_second=False, verdict=None, what='rename')
    state.inv_copies()
    state.round(p=0, same_second=False)
    state.inv_copies()
    state.round(p=2, same_second=False)
    state.inv_copies()
    state.teardown()


def test_found_s17_an_older_file_brings_no_judgement_again():
    """S17: Ben took Anna's older file after her newest, and the report said a judgement came in. An older file changes
    nothing, whichever version of the check it holds."""
    state = SyncJourney()
    state.team(channel='folder', order=[0, 2, 1])
    state.inv_copies()
    state.macro_more(k=2, kind_i=20, p=2, perm=[2, 1, 0], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=11, p=2, perm=[2, 0, 1], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.add_document(key_i=2, p=1, same_second=False, twice=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=1, perm=[2, 1, 0], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=14, p=2, perm=[2, 0, 1], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=2, p=0, perm=[2, 0, 1], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=5, p=1, perm=[2, 0, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=2, p=2, perm=[0, 1, 2], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=2, kind_i=12, p=0, perm=[2, 0, 1], same_second=True, shift=1, third_first=False)
    state.teardown()


def test_found_p1_which_version_is_the_check_does_not_depend_on_the_order_of_the_files():
    """P1: Anna made a check and Carol changed it. Ben, who changed nothing, had Carol's version as the check when her files
    came first, and Anna's when hers did. It is Anna's, its maker's, in every order, and Carol's waits beside it."""
    state = SyncJourney()
    state.team(channel='folder', order=[0, 2, 1])
    state.inv_copies()
    state.macro_more(k=2, kind_i=18, p=0, perm=[0, 1, 2], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=0, p=0, perm=[0, 2, 1], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.remove_check(a=3, p=0)
    state.inv_copies()
    state.macro_more(k=2, kind_i=16, p=0, perm=[1, 0, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=1, p=2, perm=[2, 0, 1], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.check(claim_i=4, p=1, same_second=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=1, perm=[1, 2, 0], same_second=True, shift=2, third_first=True)
    state.teardown()


def test_found_d4_the_row_is_not_chosen_when_every_pool_document_is_held():
    """Found by sync-long (phase 2, PC, lane B round pc2): `add_document` can use up the whole POOL, and the `again` macro
    could still choose row D4, which needs a document new to every copy; `tour_rows` then found none and failed with an
    IndexError. D4 is now chosen only while `_pool_free()` is not empty, and the macro declines otherwise."""
    state = SyncJourney()
    state.team(channel='folder', order=[0, 1, 2])
    for _ in range(len(POOL_KEYS)):          # Anna adds each POOL document, Ben and Cleo add the same text (one document)
        state.add_document(p=0, key_i=0, twice=False, same_second=False)
        state.add_document(p=1, key_i=0, twice=True, same_second=False)
        state.add_document(p=2, key_i=0, twice=True, same_second=False)
    assert not state._pool_free()
    state.shapes |= {f"T:{r}" for r in T_ROWS if r != "D4"}
    assert state._macro_kind("again", 0, 0, 1, 2, 1, False, False, 2, [0, 1, 2]) is False   # nothing to form: it declines
    state.teardown()


def test_found_k5_a_code_you_merged_away_stays_merged_when_a_colleague_who_removed_it_sends_their_file():
    """K5: Anna removes K2; Carol rewords it; Anna takes Carol's file (Carol's wording
    waits beside her removal); Ben takes Carol's wording and merges K2 into another code; Carol and Anna take Ben's
    file. Ben's next round reads Anna's file: his merge stands and Carol's wording, which he took and merged away, does
    not wait in his copy. A code both copies hold removed, with another note of its removal or another version waiting,
    made `_merge_codes` take their codebook as one it had had whole (`whole`), so the next exchange took it over his."""
    from enlens_claims import frameworks

    s = SyncJourney()
    s.team(channel="folder", order=[0, 1, 2])
    codes = s.code_state(0)["codes"]
    uid, into = codes[1]["uid"], codes[0]["uid"]
    s._code_by_uid(0, uid, "remove")
    s._code_by_uid(2, uid, "describe")
    s.zip_to(2, 0)
    s.zip_to(2, 1)
    s._merge(1, uid, into)
    s.zip_to(1, 2)
    s.zip_to(1, 0)
    s.round_(0)
    s.round_(1)
    try:
        ben = s.code_state(1)
        assert [c for c in ben.get("clashes") or [] if c["uid"] == uid] == []
        assert ((frameworks.get(CB, s.ws(1)).meta or {}).get("removed") or {})[uid].get("merged_into_uid") == into
    finally:
        s.teardown()



def test_found_k5_a_waiting_removed_here_question_retires_when_its_author_later_holds_the_code_removed():
    """K5 (the owner's decision of 25 November): the machine's own sequence that found it (rr5). Anna removed a code and
    Carol reworded it, so Carol's wording waits in Anna's copy; Ben took the wording and merged it; Carol took the
    merge. Carol's own file then holds the code removed, so the question goes from Anna's copy and the copies agree
    (the S10r/R3-9 check is unchanged)."""
    state = SyncJourney()
    state.team(channel='folder', order=[0, 2, 1])
    state.inv_copies()
    state.macro_more(k=3, kind_i=1, p=1, perm=[2, 0, 1], same_second=True, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=13, p=0, perm=[1, 0, 2], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=18, p=0, perm=[0, 2, 1], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=2, kind_i=1, p=1, perm=[0, 1, 2], same_second=True, shift=1, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=15, p=1, perm=[0, 2, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.replay(kind_i=0, s=1, shift=2)
    state.inv_copies()
    state.macro(k=3, kind_i=9, p=0, perm=[0, 1, 2], same_second=True, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=2, kind_i=16, p=2, perm=[0, 1, 2], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.order(k=2, perm=[2, 0, 1], r=0)
    state.inv_copies()
    state.macro_more(k=2, kind_i=19, p=2, perm=[1, 0, 2], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro_more(k=3, kind_i=9, p=2, perm=[1, 0, 2], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro_more(k=3, kind_i=3, p=2, perm=[2, 0, 1], same_second=False, shift=1, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=1, p=0, perm=[2, 1, 0], same_second=False, shift=2, third_first=True)
    state.inv_copies()
    state.macro(k=3, kind_i=19, p=2, perm=[0, 1, 2], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.converge()
    state.teardown()


def test_found_k5_a_waiting_removed_here_question_retires_when_its_author_later_file_shows_the_code_merged_away_with_its_old_definition():
    """K5 (the owner's decision of 26 November; the sync long run's "cedar 2"): Anna rewords K1 but Carol's earlier
    merge of it stands, so Anna's own copy drops her wording and her next file holds K1 merged away with its old
    definition. Ben's waiting question about "cedar 2" goes, since that file's own record shows K1 once held it, and the
    copies agree (the S10r/R3-9 check is unchanged)."""
    state = SyncJourney()
    state.team(channel='folder', order=[1, 0, 2])
    state.inv_copies()
    state.macro(k=3, kind_i=11, p=0, perm=[0, 1, 2], same_second=False, shift=2, third_first=False)
    state.inv_copies()
    state.macro(k=3, kind_i=18, p=0, perm=[2, 0, 1], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.add_document(key_i=0, p=0, same_second=False, twice=True)
    state.inv_copies()
    state.macro(k=2, kind_i=12, p=2, perm=[0, 2, 1], same_second=False, shift=1, third_first=True)
    state.inv_copies()
    state.macro(k=2, kind_i=18, p=1, perm=[0, 1, 2], same_second=True, shift=2, third_first=False)
    state.inv_copies()
    state.converge()
    state.teardown()


def _k5_waiting(s):
    """Anna (0) removed K2, Carol (2) reworded it, and Anna took Carol's file: Carol's wording waits in Anna's copy."""
    from enlens_claims import frameworks

    s.team(channel="folder", order=[0, 1, 2])
    codes = s.code_state(0)["codes"]
    uid, into = codes[1]["uid"], codes[0]["uid"]
    s._code_by_uid(0, uid, "remove")
    s._code_by_uid(2, uid, "describe")
    s.zip_to(2, 0)
    s.round_(0)
    waiting = lambda p: [c for c in s.code_state(p).get("clashes") or [] if c["uid"] == uid]  # noqa: E731
    assert len(waiting(0)) == 1 and waiting(0)[0]["removed_here"]
    return uid, into, waiting, frameworks


def test_found_k5_a_waiting_removed_here_question_stays_when_only_a_third_persons_file_holds_the_removal():
    """K5: Ben took Carol's wording and merged it away; Carol has not taken it. Anna reads Ben's file: Carol's
    question stays (the question is Carol's to answer by her own file, not Ben's)."""
    s = SyncJourney()
    try:
        uid, into, waiting, _fw = _k5_waiting(s)
        s.zip_to(2, 1)
        s._merge(1, uid, into)
        s.zip_to(1, 0)
        s.round_(0)
        assert len(waiting(0)) == 1
    finally:
        s.teardown()


def test_found_k5_a_waiting_removed_here_question_stays_when_its_author_still_holds_the_wording():
    """K5: Carol's later file still holds her wording (she changed it again, or has not taken the merge): the question
    stays in Anna's copy."""
    s = SyncJourney()
    try:
        uid, _into, waiting, _fw = _k5_waiting(s)
        s._code_by_uid(2, uid, "describe")
        s.zip_to(2, 0)
        s.round_(0)
        assert len(waiting(0)) == 1
    finally:
        s.teardown()


def test_found_k5_a_waiting_removed_here_question_stays_when_its_author_file_does_not_show_the_wording():
    """K5 (the owner's decision of 26 November): the author's later file holds the code removed with another
    definition, but its own record of the code does not show the waiting wording (it was written before the
    rewording): the question stays. The same file with the wording in its record retires it."""
    from enlens_claims.sync.codebook_merge import CodebookRules
    from enlens_claims.sync.fingerprints import code_fp

    wording = {"code": "cedar 2", "description": "the second cedar", "group": "g1", "group_name": "Trees",
               "include": "", "exclude": "", "keywords": [], "examples": []}
    clash = {**wording, "removed_here": True, "person_id": "p-anna"}
    old = {"code": "cedar", "description": "cedar", "group": "g1", "include": "", "exclude": "", "keywords": [],
           "examples": []}
    args = dict(sender_id="p-anna", clashes={"k1": clash}, m_removed={"k1": {"code": "cedar 2"}},
                t_removed={"k1": old}, m_codes={}, t_codes={})
    fp = code_fp({**wording, "examples": []}, {"g1": "Trees"})
    assert CodebookRules._retired(**args, seen_there={}, name="cb") == []
    assert CodebookRules._retired(**args, seen_there={"cb/k2": {fp}}, name="cb") == []
    # (K5 review fix 3) a record that holds only the code's old state, not the wording asked about: the question
    # stays. "Any record of the code" would retire it, and every real file has one (the original state)
    fp_old = code_fp({**old, "group_name": "Trees", "examples": []}, {"g1": "Trees"})
    assert fp_old != fp
    assert CodebookRules._retired(**args, seen_there={"cb/k1": {fp_old}}, name="cb") == []
    assert CodebookRules._retired(**args, seen_there={"cb/k1": {fp}}, name="cb") == ["k1"]


def _k5_tick(s):
    s.second += 1


def _k5_bring_back(s, p, uid):
    """Put a removed code back from its removal note (the author brings her code back with the wording it had)."""
    from enlens_claims import frameworks

    st_ = s.code_state(p)
    d = (frameworks.get(CB, s.ws(p)).meta or {})["removed"][uid]
    code = {"uid": uid, "code": d["code"], "description": d["description"], "group": d.get("group") or "",
            "include": d.get("include") or "", "exclude": d.get("exclude") or "",
            "keywords": ", ".join(d.get("keywords") or []), "examples": []}
    s._code_put(p, st_, [dict(c) for c in st_["codes"]] + [code])


def _k5_carol_files(s, rewording_after_back):
    """Anna removes K2; Carol rewords it, removes it (her older file) and brings it back (her later file, with her
    wording live or, with `rewording_after_back`, reworded again). Anna takes Carol's later file, then the older one."""
    s.team(channel="folder", order=[0, 1, 2])
    uid = s.code_state(0)["codes"][1]["uid"]
    waiting = lambda p: [c for c in s.code_state(p).get("clashes") or [] if c["uid"] == uid]  # noqa: E731
    _k5_tick(s); s._code_by_uid(0, uid, "remove")
    _k5_tick(s); s._code_by_uid(2, uid, "describe")
    _k5_tick(s); s._code_by_uid(2, uid, "remove")
    _k5_tick(s); old = s.export(2)
    _k5_tick(s); _k5_bring_back(s, 2, uid)
    if rewording_after_back:
        _k5_tick(s); s._code_by_uid(2, uid, "describe")
    _k5_tick(s); new = s.export(2)
    _k5_tick(s); s.bring(0, 2, new)
    assert len(waiting(0)) == 1
    return uid, waiting, old


def test_found_k5_a_waiting_removed_here_question_stays_when_its_authors_older_file_is_taken_after_her_later_one():
    """K5 review fix 1 (the owners' decisions: "later file", "not while the author still holds the wording", and an
    older file changes nothing): Carol's later file holds her wording live, so her question waits in Anna's copy.
    Anna then takes Carol's OLDER file (the code removed with that wording): it changes nothing, the question stays,
    and Carol's next file does not lose it."""
    s = SyncJourney()
    try:
        uid, waiting, old = _k5_carol_files(s, rewording_after_back=False)
        before = s.snap(s.canon(0))
        _k5_tick(s); s.bring(0, 2, old)
        assert len(waiting(0)) == 1
        assert before == s.snap(s.canon(0)), s.snap_diff(before, s.snap(s.canon(0)))
    finally:
        s.teardown()


def _k5_groups(s, p, name):
    st_ = s.code_state(p)
    codes = [dict(c) for c in st_["codes"]]
    for c in codes:
        if c["code"] in ("K1", "K3"):
            c["group"] = "T"
    s._code_put(p, {**st_, "groups": [{"group": "T", "group_name": name}]}, codes)


def _k5_group_names(s, ps):
    return [[(g["group"], g["group_name"]) for g in s.code_state(p)["groups"]] for p in ps]


@pytest.mark.parametrize("both", [True, False])
def test_found_k5_a_group_rename_travels_after_two_copies_removed_the_same_code_in_other_seconds(both):
    """K5 review fix 2: Anna (and, with `both`, Ben) removed K2 on their own, so the removal notes differ only by their
    time. The copies agree on the codebook, so each takes the other's whole again, and Anna's later group rename
    reaches Ben and Carol."""
    s = SyncJourney()
    try:
        s.team(channel="folder", order=[0, 1, 2])
        uid = s.code_state(0)["codes"][1]["uid"]
        _k5_tick(s); _k5_groups(s, 0, "Trees")
        s.converge()
        _k5_tick(s); s._code_by_uid(0, uid, "remove")
        if both:
            _k5_tick(s); s._code_by_uid(1, uid, "remove")
        s.converge()
        _k5_tick(s); _k5_groups(s, 0, "Woods")
        s.converge()
        assert all(n == [("T", "Woods")] for n in _k5_group_names(s, range(3))), _k5_group_names(s, range(3))
    finally:
        s.teardown()


def test_found_k5_a_group_rename_travels_after_two_copies_met_the_same_wording_at_other_times():
    """K5 review fix 2: both copies removed K2 in the same second; Carol reworded it; Anna and Ben each met her wording
    at another time, so their waiting entries differ only by `at`. The copies agree, so Anna's later group rename
    reaches Ben."""
    s = SyncJourney()
    try:
        s.team(channel="folder", order=[0, 1, 2])
        uid = s.code_state(0)["codes"][1]["uid"]
        _k5_tick(s); _k5_groups(s, 0, "Trees")
        s.converge()
        _k5_tick(s); s._code_by_uid(0, uid, "remove"); s._code_by_uid(1, uid, "remove")
        s._code_by_uid(2, uid, "describe")
        _k5_tick(s); s.zip_to(2, 0)
        _k5_tick(s); s.zip_to(2, 1)
        _k5_tick(s); s.zip_to(0, 1); _k5_tick(s); s.zip_to(1, 0)
        _k5_tick(s); _k5_groups(s, 0, "Woods")
        _k5_tick(s); s.zip_to(0, 1); _k5_tick(s); s.zip_to(1, 0); _k5_tick(s); s.zip_to(0, 1)
        assert _k5_group_names(s, [1]) == [[("T", "Woods")]], _k5_group_names(s, range(2))
    finally:
        s.teardown()


def test_found_k5_a_waiting_removed_here_question_stays_when_its_authors_older_file_predates_her_second_wording():
    """K5 review fix 3: Carol's older file holds the code removed, and its record shows her first wording but not
    the second, which is the one waiting in Anna's copy. The record of the code must show the wording asked about,
    not just any state of the code: the question stays when Anna takes that older file."""
    s = SyncJourney()
    try:
        uid, waiting, old = _k5_carol_files(s, rewording_after_back=True)
        _k5_tick(s); s.bring(0, 2, old)
        assert len(waiting(0)) == 1
    finally:
        s.teardown()


