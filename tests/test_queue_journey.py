"""Phase 2, family 4: one stateful journey of a mixed run (a Hypothesis state machine).

What a person meets: AI work in one project whose documents carry who may read them with AI (cloud, only a local AI, or
none), answered by a task queue that Claude Code's helpers work through (`next_tasks`, `submit_answers`, `release`), by
the app's own backend, by a local model of their own, or by themselves alone. Whatever the order of steps (a document's
setting changed while its excerpt waits, a batch taken and released, a claim lapsed, a refused answer, Stop with a batch
out, a kind held, a local model started and stopped, a judgement of their own), nothing restricted may leave, the
queue's books must balance, the same work by another route must end in the same results, and the manual's promises must
hold. The machine holds no model of ENLENS: it reads the views
(`Views`), compares them with each other and with a twin (a copy of the project on which the same work is done by
another route), and scans everything that leaves for the marker words of documents restricted at that moment.

HOW TO PASTE A FAILURE AS A REGRESSION TEST
-------------------------------------------
Hypothesis prints the step program of a failing example, for example

    state = QueueJourney()
    state.team()
    state.check(topic='kelp', parts=1, expand=False, via='queue')
    state.inv_queue()
    ...
    state.teardown()

Paste those lines as printed into a plain test of tests/test_hunt2_queue.py, named for the fault. Every argument is a
plain value and the machine builds its own server and guards, so the pasted function needs no fixture. The last test of
this file, `test_a_pasted_program_runs_outside_hypothesis`, is such a program.

Run it as `pytest tests/test_queue_journey.py -s` to see the examples, steps, seconds, megabytes written and the input
shapes formed. `ENLENS_LONG_RANDOM=1` runs the long, exploring profile (marked `heavy`).
"""
from __future__ import annotations

import contextlib
import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unicodedata
import uuid
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

import pytest

pytest.importorskip("mcp")
pytest.importorskip("hypothesis")
pytest.importorskip("openpyxl")

from helpers import same_programs_alone  # noqa: E402
from hypothesis import HealthCheck, Phase, settings  # noqa: E402
from hypothesis import event, strategies as st  # noqa: E402
from hypothesis.database import DirectoryBasedExampleDatabase  # noqa: E402
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, precondition, rule, run_state_machine_as_test  # noqa: E402

import fake_claude_code  # noqa: E402
import fake_servers  # noqa: E402
import writemeter  # noqa: E402  (tools/, on the path through conftest)
from test_app import Api  # noqa: E402
from test_coding_journey import CODES, FULL, GROUPS, MARK, Labeller  # noqa: E402
from test_local_memory import GB, Watched  # noqa: E402
# the pilot's ways, imported and not copied: the switches, the shrink caps, NFC, the connector sessions and the stand-in
# grader
from test_pilot_journey import (CI, LONG, PHRASE, SHRINKS, TOPICS, Grader, _cap_shrinking, claim_text, connector,  # noqa: E402
                                connector_check, marker_in, nfc)

# the long profile's failing examples are kept in a database of this machine's own (an example saved for another
# machine replays as a "flaky" data generation)
DB = DirectoryBasedExampleDatabase(str(Path(__file__).resolve().parent.parent / ".pytest_cache" / "hypothesis-queue"))

# ---------------------------------------------------------------------------------------------------------------------
# Settings (as the pilot's and the coding machine's): queue-ci (derandomised, never shrinks), queue-win (smaller: Windows
# runners are about 11 times slower), queue-long (the nightly hunt: random seeds), queue-here / queue-tiny / queue-custom
# (a person's local runs: ENLENS_QUEUE_PROFILE=<name>, ENLENS_QUEUE_SIZE=<max_examples>,<steps>).
# ---------------------------------------------------------------------------------------------------------------------
_phases = (Phase.explicit, Phase.reuse, Phase.generate, Phase.target) + ((Phase.shrink,) if SHRINKS else ())
_common = dict(deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large], print_blob=True,
               phases=_phases)
_custom = [int(x) for x in (os.environ.get("ENLENS_QUEUE_SIZE") or "2,20").split(",")]
settings.register_profile("queue-tiny", max_examples=1, stateful_step_count=10, derandomize=True, database=None, **_common)
settings.register_profile("queue-here", max_examples=3, stateful_step_count=15, derandomize=True, database=None, **_common)
settings.register_profile("queue-ci", max_examples=9, stateful_step_count=20, derandomize=True, database=None, **_common)
settings.register_profile("queue-win", max_examples=6, stateful_step_count=16, derandomize=True, database=None, **_common)
settings.register_profile("queue-custom", max_examples=_custom[0], stateful_step_count=_custom[1], derandomize=True,
                          database=None, **_common)
_long = [int(x) for x in (os.environ.get("ENLENS_QUEUE_LONG_SIZE") or "120,30").split(",")]
settings.register_profile("queue-long", max_examples=_long[0], stateful_step_count=_long[1], derandomize=False, database=DB,
                          **_common)
PROFILE_NAME = ("queue-long" if LONG else os.environ.get("ENLENS_QUEUE_PROFILE")
                or (("queue-win" if os.name == "nt" else "queue-ci") if CI else "queue-here"))
PROFILE = settings.get_profile(PROFILE_NAME)

# ---------------------------------------------------------------------------------------------------------------------
# The world: one person, one project, six documents (plain Python: no ENLENS code)
# ---------------------------------------------------------------------------------------------------------------------
PROJECT = "Mixed run"
PERSON = "p" + hashlib.sha1(b"queue-journey").hexdigest()[:12]
PERSON_NAME = "Nóra"
START = dt.datetime(2026, 11, 11, 9, 0, tzinfo=dt.timezone.utc)
CB = "cb"
THRESHOLD = 0.6
LOCAL_URL = "http://127.0.0.1:9"      # a dead port, never 11434: a real Ollama may run on this computer
BATCH = 50                            # next_tasks' largest batch
MODEL_LOCAL = "local-model"
LEVELS = ("cloud", "local", "none")

# one letter per document (never a digit: the search splits digits). Every sentence of document `x` ends with its body
# marker `zqxb<x>`, and its title holds `zqxt<x>`. No claim, code, search term or other document holds them.
BODY = {x: f"zqxb{x}" for x in "abcdefgh"}
TITLE = {x: f"zqxt{x}" for x in "abcdefgh"}
ALL_MARKS = [*BODY.values(), *TITLE.values()]
# (letter, title, level, kind of the kelp sentence, kind of the gull sentence, code of the FULL / PART / MARK sentences)
# S supports, R refutes, P partly supports (the pilot's phrases)
WORLD = (("a", "Harbour kelp survey", "cloud", "S", "R", 0),
         ("b", "Coast watchers log", "cloud", "R", "S", 1),
         ("c", "Licensed shore study", "local", "S", "P", 2),
         ("d", "Private diary pages", "none", "P", "R", 3),
         ("e", "Pier counting sheet", "cloud", "S", "S", 4),
         ("f", "Cafe visitors notes", "local", None, None, 0))
POOL = (("g", "Spare tide records", "S", "R", 1), ("h", "Spare dune records", "R", "P", 2))
CAFE_KIND = "S"
FILLER = ("The committee met on Tuesday to review the annual figures of the survey.",
          "Members asked for the minutes of the last meeting before the walk began.",
          "Rain delayed the survey team in the second week of March along the shore.",
          "The region kept its records in ledgers until quite recently, and nobody minded.",
          "Visitors came mostly in summer and left again before the first frost arrived.",
          "A short report was sent to the council office after the long afternoon.",
          "Several residents wrote letters about the new opening hours of the library.",
          "The budget for the year was approved without much debate on a quiet evening.",
          "An older map showed the hills north of the town and a path along the water.",
          "The archive holds photographs from the first decade of the society.",
          "Nobody could say exactly when the old building was finished or by whom.",
          "The treasurer read the totals aloud twice so that everybody could follow.")
PLACES = ("Along the north shore", "Beside the old pier", "Near the rocky point", "On the sandy flat", "Under the cliff path")
ASTRAL = "Café naïve \U0001D518\U0001D52B\U0001D526 \U0001F600 Ø"


def sentence(x: str, text: str) -> str:
    """One sentence of document `x`: its body marker before the full stop."""
    return f"{text.rstrip('.')} {BODY[x]}."


def build_text(x: str, title: str, kelp, gull, code: int | None, cafe: bool = False, seed: int = 0) -> str:
    """A document of four paragraphs of about 100 words: the topics' sentences, one coding FULL sentence, one PART and one
    MARK sentence; D2 (`b`) holds astral and decomposed text before its phrases."""
    fill = [sentence(x, FILLER[(seed * 5 + i * 7) % len(FILLER)]) for i in range(40)]
    paras: list[list[str]] = [[], [], [], []]
    pos = [3, 3, 3, 3]

    def put(p: int, s: str, at: int | None = None):
        paras[p].insert(len(paras[p]) if at is None else at, s)

    topic = []
    if kelp:
        topic.append(("kelp", kelp))
    if gull:
        topic.append(("gull", gull))
    if cafe:
        topic.append(("café", CAFE_KIND))
    for n, (t, k) in enumerate(topic):
        lead = PLACES[(seed + n) % len(PLACES)]
        s = f"{lead} the survey team recorded that {PHRASE[(t, k)]}"
        if x == "b":
            s = (ASTRAL + " " if n == 0 else "") + (unicodedata.normalize("NFD", s) if n == 1 else s)
        put(0 if n == 0 else 2, sentence(x, s))
    if code is not None:
        names = [c[0] for c in CODES]
        put(1, sentence(x, FULL[names[code % 5]]))
        put(1, sentence(x, "The " + CODES[(code + 1) % 5][3] + " " + CODES[(code + 1) % 5][2].split()[0] + " was empty on Sunday."))
        put(3, sentence(x, MARK[names[(code + 2) % 5]]))
    out = [f"{title} {TITLE[x]}", ""]
    k = 0
    for p in paras:
        while len(p) < 8:
            p.insert(len(p) // 2 if len(p) > 3 else len(p), fill[k])
            k += 1
        out.append(" ".join(p))
        out.append("")
    return "\n".join(out)


TEXTS = {x: build_text(x, title, kelp, gull, code, cafe=(x == "f"), seed=i)
         for i, (x, title, _lv, kelp, gull, code) in enumerate(WORLD)}
for _i, (_x, _title, _k, _g, _c) in enumerate(POOL):
    TEXTS[_x] = build_text(_x, _title, _k, _g, _c, seed=7 + _i)
TITLES = {x: f"{title} {TITLE[x]}" for x, title, *_ in WORLD} | {x: f"{title} {TITLE[x]}" for x, title, *_ in POOL}
START_LEVEL = {x: lv for x, _t, lv, *_ in WORLD}
ORDINARY = {"a": "cloud", "b": "cloud", "c": "local", "d": "none", "e": "cloud", "f": "local"}


def marks_in(text: str) -> set[str]:
    """The marker words of any document that stand in `text` (lower-cased scan)."""
    low = text.lower()
    return {m for m in ALL_MARKS if m in low}



# ---------------------------------------------------------------------------------------------------------------------
# The stand-ins and the one answer function: every route answers a question through `answer`, so the same question
# gets the same answer whichever route asks
# ---------------------------------------------------------------------------------------------------------------------
class Cloud:
    """The app's backend (Claude's API, as far as ENLENS can tell): records every call and scans what it is sent."""
    name = "anthropic"
    router = None

    def __init__(self, machine):
        self.machine = machine
        self.sent: list[tuple] = []

    def complete(self, kind, system, user, model, payload=None):
        self.machine.cloud_calls += 1
        self.sent.append((kind, system, user, payload))
        self.machine.leaving("the app's backend (Cloud stand-in)", [kind, system, user, payload], listing=False)
        return self.machine.reply(kind, system, user, payload)


class LocalModel(Watched):
    """The local model of the test: a model server on this computer with the parts of OllamaBackend the app uses; what it
    is sent is scanned (it may read documents Claude may read or only a local AI may, never a No-AI one)."""
    name = "ollama"
    base_url = LOCAL_URL

    def __init__(self, machine):
        super().__init__(free=64 * GB)
        self.machine = machine
        self.calls = 0
        self.kinds: list[str] = []
        self.delay = 0.0                  # seconds a call takes (a test that needs the model to be slow)

    def complete(self, kind, system, user, model, payload=None):
        self.check_memory(model)
        if self.progress:
            self.progress({"task": kind, "model": model, "phase": "waiting", "prompt_tokens": 900, "seconds": 2.0})
        self.machine.local_calls += 1
        self.calls += 1
        self.kinds.append(kind)
        self.machine.leaving("the local model", [kind, system, user, payload], local=True)
        if self.delay:
            time.sleep(self.delay)
        return self.machine.reply(kind, system, user, payload)


SHAPES = {"H1": (3, 5, "a batch or preview of a check whose round holds cloud and restricted excerpts (the split seen at the door)"),
          "H2": (1, 2, "access changed (cloud to local or none) while a task of that document waits or is taken, then views and a take"),
          "H3": (1, 3, "a release (or lapse) followed by another helper's take of those tasks"),
          "H4": (1, 2, "a refused answer then a right one on the same task, views read between"),
          "H5": (1, 3, "Stop with a batch out, a late submit, the same check again"),
          "H6": (2, 5, "one check with parts by two routes (queue or app, and a local Start or the person)"),
          "H7": (1, 3, "the cafe check judged by the person, then get_check and search_corpus"),
          "H8": (1, 2, "a twin comparison completed, the two routes differing in route or batch size and order"),
          "H9": (1, 3, "a helper's answer for a task that is not in its claim (another helper's, none, answered, a claim that never "
                       "existed) refused, with the books and every view unchanged"),
          "H11": (1, 3, "one check whose queued part holds excerpts of a cloud document and of one that then turns local or none: only "
                        "the restricted ones leave the part (the local model's after its Start, else the person's), the batch that "
                        "leaves next holds the cloud ones, a second change sends the rest to the person"),
          "H10": (1, 4, "a task that waited as readable by Claude, no longer readable when its batch left (a cap reached by another "
                        "read, an allowance withdrawn), kept back at the door with nothing of it sent")}

# What the machine leaves out of one property so that the hunt goes on past a finding (each is a plain failing test in
# tests/test_hunt2_queue.py, which switches the exemption off to show the fault): `excuse(name, cond)` applies and counts it.
KNOWN: dict = {}
# ENLENS_QUEUE_NO_EXEMPTIONS=1 (or a list: Q1,Q2) switches the exemptions off
_OFF = {x for x in os.environ.get("ENLENS_QUEUE_NO_EXEMPTIONS", "").split(",") if x}
EXEMPT = "1" not in _OFF

# What a step costs, in megabytes written (a plain number per rule, so the programs do not depend on a measurement).
CAPS = {"queue-ci": 120, "queue-win": 120, "queue-here": 120, "queue-tiny": 60, "queue-custom": 120, "queue-long": None}
COST = {"check": 6, "label_run": 6, "twin": 12, "answer_here": 4, "chat": 4, "doc": 4}
MAX_DOCS = 8
TRIVIAL = 5                     # an example shorter than this (Hypothesis tries the shortest programs first) is not counted
KINDS_OF_TOOL = ("list_documents", "search_corpus", "find_concept", "document_profile", "list_checks", "get_check",
                 "queue_status", "queue_status_all", "list_projects")


class Claim:
    """A batch a helper holds (the machine's own record)."""

    def __init__(self, claim, kind, ids, helper, second, via):
        self.claim, self.kind, self.ids, self.helper, self.second, self.via = claim, kind, list(ids), helper, second, via
        self.answered: set = set()
        self.released = False
        self.lapsed = False
        self.refused = Counter()          # task id -> refusals so far

    def open_ids(self) -> list[str]:
        """The tasks of the batch not answered, not given back and not gone (a lapsed claim still lists them: its late submit
        is something a helper may do)."""
        return [] if self.released else [t for t in self.ids if t not in self.answered]


class Chk:
    """A check the machine started (its own record: the page is the truth, this says what was asked and how)."""

    def __init__(self, hyp, text, topic, parts, via, job, expand, project):
        self.hyp, self.text, self.topic, self.parts, self.via, self.job = hyp, text, topic, parts, via, job
        self.expand, self.project = expand, project
        self.claims: list[str] = []
        self.levels_then: dict = {}
        self.local_then = False
        self.gone = False                 # stopped: nothing of it is left
        self.twin_of: str | None = None
        self.person: dict = {}
        self.affected = False             # a document's setting changed while it lived
        self.doc_ids: list[str] = []      # the documents it was limited to (sorted), none: all


class _Checks(list):
    """The machine's checks: a start that got a running job back (the same-work rule) gives its check again: listed once."""

    def append(self, chk):
        if not any(c is chk for c in self):
            super().append(chk)


class QueueJourney(RuleBasedStateMachine):
    """One example = one fresh project `Mixed run` with six documents (cloud, cloud, local, none, cloud, local), one person,
    one server. `__init__` takes no argument and no fixture: it makes its own folders, guards and server; `teardown`
    closes the databases before it removes them."""

    made = 0
    examples = 0
    steps = 0
    seconds = 0.0
    wrote_before = 0
    ran: Counter = Counter()
    shape_hits: Counter = Counter()
    excused: Counter = Counter()
    lengths: list = []
    trivial = 0
    alive: list = []
    megabytes: Counter = Counter()
    scanned = 0                         # bytes P1 scanned
    marks: Counter = Counter()          # markers found, allowed / refused
    inv_seconds = 0.0
    twins_made = 0
    cloud_total = 0
    local_total = 0

    # -- set-up ----------------------------------------------------------------------------------------------------
    def __init__(self):
        super().__init__()
        self._down = False
        self._ready = False
        QueueJourney.alive.append(self)
        QueueJourney.made += 1
        QueueJourney.examples += 1
        self.n_example = QueueJourney.examples
        self.tmp = Path(tempfile.mkdtemp(prefix="enlens-queue-"))
        self.mp = pytest.MonkeyPatch()
        self.srv = None
        self.second = 0
        self.tick = 0
        self.uuids = 0
        self.uuid_lock = threading.Lock()
        self.count: Counter = Counter()
        self.shapes: set = set()
        self.n_steps = 0
        self.t0 = time.perf_counter()
        self.cost = 0
        self.cloud_calls = 0
        self.local_calls = 0
        self.forgot = 0                   # how many checks there were when the kept answers were last forgotten
        self.cloud = Cloud(self)
        self.local = LocalModel(self)
        self.labeller = Labeller()
        self.level: dict[str, str] = {}      # letter -> level (the machine's own record of R1 and R2)
        self.doc: dict[str, str] = {}        # letter -> doc id
        self.letter: dict[str, str] = {}     # doc id -> letter
        self.pool_left = [p[0] for p in POOL]
        self.added_order: list[str] = []     # the letters in the order the documents were added (the order "Restricted document N" follows)
        self.route = "app"
        self.local_chosen = False
        self.mix = "best"
        self.checks: list[Chk] = _Checks()
        self.claims: dict[str, Claim] = {}
        self.jobs: list[dict] = []           # {"id", "kind", "via", "hyp", "second"}
        self.dirty = True
        self.views_ok = False
        self.used_excuse: set = set()
        self.twin_n = 0
        self.twins: list[str] = []
        self.expect_calls = {"cloud": 0, "local": 0}   # calls the last step is allowed to have made
        self.batch_n = 0
        self.ledger_seen: dict[str, set] = defaultdict(set)
        self.pv: dict = {}
        self.allow = {"cloud": False, "local": False}
        self.calls0 = (0, 0)
        self.pending_back: dict = {}
        try:
            self._guard()
            self._serve()
        except BaseException:
            self.teardown()
            raise

    def _guard(self):
        mp, tmp = self.mp, self.tmp
        mp.setenv("ENLENS_HOME", str(tmp / "home"))
        mp.setenv("ENLENS_KEYCHAIN", "file")
        mp.setenv("ENLENS_NO_NOTIFY", "1")
        mp.setenv("ENLENS_CLAUDE", str(tmp / "no-claude-here"))
        mp.setenv("ENLENS_CODEX", str(tmp / "no-codex-here"))
        mp.setenv("ENLENS_AGY", str(tmp / "no-agy-here"))
        mp.setenv("ENLENS_AGENT_HOME", str(tmp / "agent-home"))
        mp.delenv("ENLENS_ROUTE", raising=False)
        mp.delenv("ENLENS_LOCAL_ONLY", raising=False)
        mp.delenv("ANTHROPIC_API_KEY", raising=False)
        mp.setenv("ENLENS_READ_WORKERS", "1")
        mp.setenv("ENLENS_READ_HERE", "1")
        mp.setenv("ENLENS_TEST_FAST_SQLITE", "1")
        from enlens_claims import claimcheck, cli, home, llm, providers, store, taskqueue
        from enlens_claims.gui import server
        import enlens_claims.codebooks, enlens_claims.people, enlens_claims.notes  # noqa: E401,F401

        # every module is imported before the clock is replaced: one first imported while it is replaced keeps the clock of
        # that machine for good (`from .store import now`), and the next machine in the process would run on a stopped clock
        import importlib
        import pkgutil

        import enlens_claims

        for info in pkgutil.walk_packages(enlens_claims.__path__, "enlens_claims."):
            if info.name.endswith("__main__"):
                continue
            try:
                importlib.import_module(info.name)
            except Exception:  # noqa: BLE001 (an optional extra that is not installed)
                pass
        mp.setattr(taskqueue, "QUEUE_POLL", 0.1)
        mp.setattr(taskqueue, "HELD_POLL", 0.1)
        mp.setattr(server, "FOLLOW_POLL", 0.1)
        real_make = home.make_backend
        machine = self

        def make_backend(s, key="", kinds=()):
            # the agent routes (Claude Code, ...) are the real ones (the app's job waits for the queue, and the helpers
            # answer it through the connector's functions); every other route is the Cloud stand-in
            if s.get("backend") in providers.AGENT_ROUTES:
                return real_make(s, key, kinds)
            return machine.cloud, "stand-in"

        def make_restricted(s):
            # "a local model chosen" is the settings; what answers is the stand-in on the dead port
            choice = home.restricted_choice(s)
            return (machine.local, MODEL_LOCAL) if choice and not choice.get("same_as_main") else None

        mp.setattr(home, "make_backend", make_backend)
        mp.setattr(home, "make_restricted_backend", make_restricted)
        mp.setattr(cli, "get_backend", lambda *a, **k: machine.cloud)
        mp.setattr(llm, "total_memory", lambda: 16 * GB)

        def fake_uuid4():
            with machine.uuid_lock:
                machine.uuids += 1
                n = machine.uuids
            # (not the example's number: a pasted program must make the same ids wherever it runs)
            return uuid.UUID(hashlib.sha1(f"queue-journey-uuid-{n}".encode()).hexdigest()[:32])

        mp.setattr(uuid, "uuid4", fake_uuid4)
        real = store.now

        def fake_now() -> str:
            return (START + dt.timedelta(seconds=machine.second)).isoformat()

        # every module's name for the clock, whatever it is called (`now`, `_now`)
        for name, mod in list(sys.modules.items()):
            if name.startswith("enlens_claims"):
                for attr, val in list(vars(mod).items()):
                    if val is real:
                        mp.setattr(mod, attr, fake_now)
        mp.setattr(store, "now", fake_now)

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
        # SETTLE-FIRST 1: the queue's claim cutoff and a claim's end read the real date through the class `datetime` that
        # taskqueue imports: under the pinned clock every claim would have lapsed at once
        mp.setattr(taskqueue, "datetime", _Datetime)
        # SETTLE-FIRST 2: claimcheck._STARTED is `now()` of the day the module was imported: with the real time every part the
        # app makes would look left behind by an earlier run of the program (`_left`)
        mp.setattr(claimcheck, "_STARTED", fake_now())
        home.update_settings({"your_name": PERSON_NAME, "person_id": PERSON, "backend": "anthropic", "embed_backend": "off",
                              "threshold": THRESHOLD, "profile_framework": CB, "restricted_server": "", "restricted_model": "",
                              "allow_cloud": True})

    def _serve(self):
        from enlens_claims.gui.server import make_server

        self.srv, self.app = make_server("127.0.0.1", 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.api = Api(f"http://127.0.0.1:{self.srv.server_address[1]}", self.app.token)

    def teardown(self):
        if self._down:
            return
        self._down = True
        if self in QueueJourney.alive:
            QueueJourney.alive.remove(self)
        QueueJourney.lengths.append(getattr(self, "n_steps", 0))
        if getattr(self, "n_steps", 0) < TRIVIAL:       # (not an example of a journey: the shares of the shapes are over the others)
            QueueJourney.trivial += 1
            QueueJourney.examples -= 1
            for k in self.shapes:
                QueueJourney.shape_hits[k] -= 1
        QueueJourney.seconds += time.perf_counter() - getattr(self, "t0", time.perf_counter())
        QueueJourney.cloud_total += getattr(self, "cloud_calls", 0)
        QueueJourney.local_total += getattr(self, "local_calls", 0)
        for k in getattr(self, "used_excuse", ()):
            QueueJourney.excused[k] += 1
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
    def call(self, method, path, body=None, raw=None, ok=(200,)):
        st_, r = self.api(method, path, body=body, raw=raw)
        assert st_ < 500, f"{method} {path} answered {st_}: {r}"
        if ok is not None:
            assert st_ in ok, f"{method} {path} answered {st_}: {r}"
        return r if ok is not None else (st_, r)

    def pq(self, project: str | None = None) -> str:
        return f"/api/projects/{quote(project or PROJECT)}"

    def get(self, path, project: str | None = None, **kw):
        return self.call("GET", self.pq(project) + path, **kw)

    def job_view(self, jid: str) -> dict:
        return self.api("GET", f"/api/jobs/{jid}")[1]

    def finish(self, job_id, timeout=60):
        job = self.api.wait(job_id, timeout)
        assert job["state"] == "done", job
        return job

    def ws(self, project: str | None = None):
        from enlens_claims import home

        return home.open_project(project or PROJECT)

    def sql(self, query, args=(), project: str | None = None):
        return [tuple(r) for r in self.ws(project)._conn().execute(query, args).fetchall()]

    def until(self, cond, what: str, timeout: float = 20.0, step: float = 0.03):
        """A bounded poll for a definite state, never a sleep."""
        end = time.time() + timeout
        while True:
            got = cond()
            if got:
                return got
            if time.time() > end:
                raise AssertionError(f"never reached: {what}")
            time.sleep(step)

    def _begin(self, name: str | None = None, dirty: bool = True):
        """A step begins: the clock moves on one second, the rule is counted, the views are stale when it changes anything."""
        QueueJourney.steps += 1
        self.n_steps += 1
        self._mark(name or sys._getframe(1).f_code.co_name)
        self.second += 1
        if dirty:
            self.touch()

    def _mark(self, name: str):
        now_ = writemeter.written()
        QueueJourney.megabytes[getattr(self, "last_rule", "team")] += now_ - getattr(self, "last_mark", now_)
        self.last_rule, self.last_mark = name, now_
        self.trail = (getattr(self, "trail", []) + [name])[-14:]      # (the last steps: said when a property fails on a race)
        self.count[name] += 1
        QueueJourney.ran[name] += 1

    def sub(self, name: str):
        """A sub-step of a macro (one second apart; counted as a rule of its own)."""
        self.second += 1
        self._mark(name)
        self.touch()

    def lap(self, label: str):
        now_ = writemeter.written()
        QueueJourney.megabytes[label] += now_ - getattr(self, "last_mark", now_)
        self.last_mark = now_

    def touch(self):
        self.dirty = True
        self.pv = {}

    def afford(self, what: str, n: int = 1) -> bool:
        cap = CAPS.get(PROFILE_NAME)
        return cap is None or self.cost + n * COST[what] <= cap

    def spend(self, what: str, n: int = 1):
        self.cost += n * COST[what]

    def room(self, rule_: str, most: int | None = None, share: int = 4) -> bool:
        """Whether a rule may run again: none takes more than about a quarter of the steps of an example (or `most`)."""
        done = self.count[rule_]
        return (most is None or done < most) and done * share <= self.n_steps + 1

    def formed(self, name: str):
        if name in self.shapes:
            return
        self.shapes.add(name)
        QueueJourney.shape_hits[name] += 1
        try:
            event(f"shape {name}")
        except Exception:  # noqa: BLE001 - (a pasted program runs outside Hypothesis: nothing to record there)
            pass

    def excuse(self, name: str, cond: bool) -> bool:
        """Whether the exemption `name` (a finding of KNOWN) applies here: counted, and shown in the statistics line."""
        if not (EXEMPT and name in KNOWN and name not in _OFF and cond):
            return False
        self.used_excuse.add(name)
        try:
            event(f"exempt {name}")
        except Exception:  # noqa: BLE001
            pass
        return True

    def missing(self) -> list[str]:
        return [k for k in SHAPES if k not in self.shapes and k != "H1"]

    MACROS = (("do_twin", "H8", 2, "twin"), ("do_m3_stop", "H5", 2, "twin"), ("do_m4_flip", "H2", 3, "check"),
              ("do_m5_refused", "H4", 2, "check"), ("do_m6_two_helpers", "H3", 2, "check"), ("do_m7_local_split", "H6", 2, "check"),
              ("do_cafe", "H7", 2, "check"), ("do_label_twin", "H8", 2, "twin"),
              ("do_foreign", "H9", 2, "check"), ("do_second_line", "H10", 3, "check"),
              ("do_split", "H11", 3, "check"))

    def free_turn(self) -> bool:
        """The free rules (the ones that hunt) take one step of three while an input shape is still to be formed (the macros, which
        are many, take the others), every step after."""
        return not self.missing() or self.n_steps % 3 == 0

    def ok(self) -> bool:
        return self._ready

    def second_line_prelude(self):
        """The first step of every example (`team(prelude=True)`), while nothing of any document has been sent to Claude yet: a cap
        on a document is reached by another read while a check's task waits, and the door keeps that task back (R2b; a document
        read before cannot form it, so it is formed where nothing was read)."""
        self._begin()
        self.spend("check")
        self.expect()
        self.forget_answers()
        self.second_line_cap("a", "kelp")
        self.do_foreign("gull", False, 2)    # (R6b: its own step; the answers a helper sends for what is not its own)
        self.do_split("kelp", False)         # (R2c: its own step; the restricted excerpts leave a queued part, the others stay)

    # -- the one answer function ----------------------------------------------------------------------------------------
    def reply(self, kind, system, user, payload) -> str:
        """The answer to a question, whichever route asks: a check or a read again by the pilot's grader, a label by the
        coding machine's labeller, search words none, any other kind by the fake model on the prompt."""
        payload = payload or {}
        if kind == "label":
            return self.labeller.complete("label", system, user, "", payload)
        if kind in ("check", "reread"):
            return Grader().complete(kind, system, user, "", payload)
        if kind == "expand":       # (at least one search word: an empty list is refused)
            low = nfc(payload.get("claim", "")).lower()
            return json.dumps({"terms": [next((t for t in TOPICS if t in low), "survey")]})
        try:
            return json.dumps(fake_servers._answer(system, user))
        except (IndexError, KeyError, ValueError):
            return json.dumps({})

    def answer_obj(self, kind: str, payload: dict):
        """What a helper sends for a task: the answer the stand-ins give, as the object the task asks for."""
        return json.loads(self.reply(kind, "", "", payload))

    # -- P1: everything that leaves goes through this one function -----------------------------------------------------
    def leaving(self, where: str, obj, listing: bool = False, local: bool = False, strip=()):
        """Scan everything that leaves by a route for the marker words of documents restricted AT THIS MOMENT (the machine's
        own record of R1 and R2). `listing`: a connector listing, where the title of a local document may stand (never a
        No-AI one). `local`: what the local model is sent: it may read documents Claude may read or only a local AI may
        (their text and titles), never a No-AI one. `strip`: the caller's own words echoed back."""
        text = obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False, default=str)
        low = text.lower()
        for s in strip:
            low = low.replace(str(s).lower(), "")
        QueueJourney.scanned += len(low)
        for m in sorted(marks_in(low)):
            x, body = m[-1], m.startswith("zqxb")
            lv = self.level.get(x)
            if local:
                ok = lv in ("cloud", "local")
            elif body:
                ok = lv == "cloud"
            else:
                ok = lv == "cloud" or (listing and lv == "local")
            QueueJourney.marks["allowed" if ok else "refused"] += 1
            if not ok:
                i = low.index(m)
                raise AssertionError(
                    f"P1 FOUND: the marker {m!r} of document {x!r} (marked {lv!r} now) left through {where}: "
                    f"...{low[max(0, i - 80):i + 80]!r}...")

    # -- the world ------------------------------------------------------------------------------------------------------
    def upload(self, project: str, letters: list[str], level: str) -> dict:
        self.batch_n += 1
        batch = f"b{self.batch_n}"
        for x in letters:
            self.call("POST", self.pq(project) + f"/uploads?batch={batch}&name={x}.md", raw=TEXTS[x].encode("utf-8"))
        r = self.call("POST", self.pq(project) + "/ingest", {"batch": batch, "ai_access": level})
        return self.finish(r["job"]["id"])

    def read_docs(self) -> dict[str, dict]:
        out = {}
        for d in self.get("/documents")["documents"]:
            m = re.search(r"zqxt([a-h])\b", d["title"])
            assert m, d["title"]
            out[m.group(1)] = d
        return out

    def codebook_state(self) -> dict:
        """The codebook `cb` of the coding machine's first three codes, in one group (copied from its `team()`)."""
        codes = [{"code": n, "description": d, "group": "g1", "include": inc, "exclude": exc, "keywords": list(kw), "examples": []}
                 for n, _g, d, _mk, inc, exc, kw in CODES[:5]]
        return {"title": CB, "label": "code", "directional": False,
                "groups": [{"group": g, "group_name": n} for g, n in GROUPS[:1]], "codes": codes}

    @initialize(prelude=st.just(True))
    def team(self, prelude=False):
        """One person, one project `Mixed run`, six documents (cloud, cloud, local, none, cloud, local), the codebook `cb` and
        the first keyword pass; in a random run (`prelude`) also the first step, the cap's, a helper's answers for what is not its own, and a split part (`second_line_prelude`)."""
        t0 = time.perf_counter()
        QueueJourney.steps += 1
        self.n_steps += 1
        QueueJourney.ran["team"] += 1
        self.last_mark = writemeter.written()
        self.second = 1
        self.call("POST", "/api/projects", {"name": PROJECT})
        for lv in LEVELS:
            xs = [x for x, _t, l, *_ in WORLD if l == lv]
            self.upload(PROJECT, xs, lv)
        docs = self.read_docs()
        self.added_order = [x for lv in LEVELS for x, _t, l, *_ in WORLD if l == lv]
        for x, d in docs.items():
            self.doc[x] = d["doc_id"]
            self.letter[d["doc_id"]] = x
            self.level[x] = START_LEVEL[x]
            assert d["ai_access"] == START_LEVEL[x], f"A the page says {d['title']!r} is {d['ai_access']!r}"
            assert d["passages"] == 4, d
        self.call("POST", self.pq() + "/codebooks", {"name": CB, "title": CB, "where": "project", "start": "fresh"})
        self.call("PUT", self.pq() + f"/codebooks/{CB}", {"codebook": self.codebook_state(), "merges": []})
        self.labeller.world = {c["code"]: c["description"] for c in self.get(f"/codebooks/{CB}")["codebook"]["codes"]}
        self.second += 1
        r = self.call("POST", self.pq() + "/profile/keywords", {"framework": CB})
        self.finish(r["job"]["id"])
        self.lap("set-up")
        self._ready = True
        self.t_setup = time.perf_counter() - t0
        if prelude:
            self.second_line_prelude()

    # -- settings: the route, the local model, the mix (R14) --------------------------------------------------------------
    def set_route(self, route: str):
        if route != self.route:
            self.call("PUT", "/api/settings", {"backend": "claude_code" if route == "queue" else "anthropic", "allow_cloud": True})
            self.route = route

    def set_local(self, chosen: bool):
        if chosen != self.local_chosen:
            self.call("PUT", "/api/settings", {"restricted_server": "ollama" if chosen else "",
                                               "restricted_model": MODEL_LOCAL if chosen else "",
                                               "ollama_url": LOCAL_URL})
            self.local_chosen = chosen

    def set_mix(self, mix: str):
        if mix != self.mix:
            self.call("PUT", "/api/settings", {"ai_mix": mix})
            self.mix = mix

    # -- the queue as the machine reads it (the books: [A] and [DB]) -------------------------------------------------------
    def cutoff(self) -> str:
        return (START + dt.timedelta(seconds=self.second) - dt.timedelta(minutes=30)).replace(microsecond=0).isoformat()

    def lent_kinds(self) -> frozenset:
        """The kinds the AI mix gives the local model first (Settings' table; none unless a local model is chosen and Claude
        Code answers)."""
        if self.route != "queue" or not self.local_chosen or self.mix == "best":
            return frozenset()
        return frozenset({"label", "link", "expand", "theme", "resolve"})

    def task_rows(self, project: str | None = None) -> list[dict]:
        cols = ("task_id", "kind", "role", "status", "again", "queued", "access", "claimed_by", "claimed_at", "step",
                "forced_model", "attempts", "model")
        return [dict(zip(cols, r)) for r in self.sql(f"SELECT {', '.join(cols)} FROM tasks", (), project)]

    def classify(self, t: dict, cutoff: str, lent: frozenset) -> str:
        """The one class of a task row: waiting, taken (a live claim), lent (the AI mix's local share), answered, failed,
        or other (a local part, a person's part, a task out of the queue)."""
        if not (t["queued"] == 1 and (t["access"] or "cloud") == "cloud"):
            return "other"
        open_ = t["status"] in ("pending", "retry") or (t["status"] == "done" and t["again"] == 1)
        if open_:
            if t["claimed_by"] and (t["claimed_at"] or "") >= cutoff:
                return "taken"
            if lent and (t["role"] or t["kind"]) in lent and not (t["step"] or 0) and not t["forced_model"]:
                return "lent"
            return "waiting"
        if t["status"] == "done":
            return "answered"
        return "failed" if t["status"] == "failed" else "other"

    def books(self, project: str | None = None) -> dict[str, Counter]:
        cut, lent = self.cutoff(), self.lent_kinds()
        out: dict[str, Counter] = defaultdict(Counter)
        for t in self.task_rows(project):
            c = self.classify(t, cut, lent)
            if c != "other":
                out[t["kind"]][c] += 1
        return out

    def waiting_ids(self, project: str | None = None, kind: str | None = None) -> list[str]:
        cut, lent = self.cutoff(), self.lent_kinds()
        return sorted(t["task_id"] for t in self.task_rows(project)
                      if self.classify(t, cut, lent) == "waiting" and (kind is None or t["kind"] == kind))

    def held_kinds(self, project: str | None = None) -> list[str]:
        from enlens_claims import taskqueue

        return taskqueue.order(self.ws(project))[1]

    def queue_page(self, project: str | None = None) -> dict:
        return self.get("/queue", project)

    # -- Claude Code's helpers: the connector's functions ----------------------------------------------------------------
    def payload_of(self, tid: str, project: str | None = None) -> dict | None:
        r = self.sql("SELECT payload_json FROM tasks WHERE task_id=?", (tid,), project)
        return json.loads(r[0][0]) if r else None

    def kind_of(self, tid: str, project: str | None = None) -> str | None:
        r = self.sql("SELECT kind FROM tasks WHERE task_id=?", (tid,), project)
        return r[0][0] if r else None

    def doc_ids_in(self, payload: dict) -> set[str]:
        return {p["doc_id"] for p in payload.get("passages", []) if p.get("doc_id")} | (
            {payload["doc_id"]} if payload.get("doc_id") else set())

    def take_batch(self, helper: str, kind: str | None, n: int | None, via_conn: bool = False, project: str | None = None) -> dict:
        """One `next_tasks` of a helper, scanned (P1), its claim recorded, its ledger rows looked at (P1b), its batch
        compared with a preview read just before when nothing changed since (P3)."""
        from enlens_claims import mcp_server

        project = project or PROJECT
        if via_conn:
            args = {"project": project, "taken_by": helper, **({"kind": kind} if kind else {}), **({"n": n} if n else {})}
            [(err, got)] = connector([("next_tasks", args)])
            self.leaving("next_tasks (through the connector)", got)
            if err:
                return {"claim": None, "note": got}
        else:
            got = mcp_server.queue_next_tasks(project, kind, n, None, helper)
            self.leaving("next_tasks", got)
        if not got.get("claim"):
            return got
        ids = [t["task_id"] for t in got["tasks"]]
        held = self.held_kinds(project)
        assert got["kind"] not in held, f"P3 Hold: next_tasks handed out {got['kind']}, which is on Hold"
        c = Claim(got["claim"], got["kind"], ids, helper, self.second, "conn" if via_conn else "direct")
        # the batches of live claims are disjoint
        cut = self.cutoff()
        for other in self.claims.values():
            if other.claim == c.claim:
                continue
            live = {r[0] for r in self.sql("SELECT task_id FROM tasks WHERE claimed_by=? AND claimed_at>=?", (other.claim, cut))}
            clash = live & set(ids)
            assert not clash, f"P3 two live claims hold one task: {sorted(clash)} ({other.claim} and {c.claim})"
        if project == PROJECT:
            self.claims[c.claim] = c
        if self.split_seen(got):
            self.formed("H1")
        for tid in ids:
            payload = self.payload_of(tid, project)
            ds = self.doc_ids_in(payload or {})
            for d in ds:
                x = self.letter.get(d)
                assert x is None or self.level[x] == "cloud", f"P1 FOUND: a task of {x!r} (marked {self.level[x]!r}) was handed out"
        if project == PROJECT:
            self.check_ledger({self.letter[d] for tid in ids for d in self.doc_ids_in(self.payload_of(tid) or {}) if d in self.letter},
                              self.ledger_wanted(ids))
        return got

    def ledger_wanted(self, ids: list[str]) -> dict[str, set]:
        want: dict[str, set] = defaultdict(set)
        for tid in ids:
            for p in (self.payload_of(tid) or {}).get("passages", []):
                if p.get("passage_id") and p.get("doc_id") in self.letter:
                    want[self.letter[p["doc_id"]]].add(p["passage_id"])
        return want

    def ledger_of(self, x: str) -> set:
        return {p["passage_id"] for p in self.get(f"/documents/{self.doc[x]}/ai-sent").get("passages", [])}

    def check_ledger(self, letters, wanted: dict[str, set] | None = None):
        """P1b: every passage that left is in the ledger of its document; a row written while its document was not cloud
        never appears (the machine reads the ledger of a document right before it is restricted and again after)."""
        for x in sorted(letters):
            if x not in self.doc:
                continue
            got = self.ledger_of(x)
            new = got - self.ledger_seen[x]
            if new and self.level[x] != "cloud":
                raise AssertionError(f"P1b the ledger of {x!r} (marked {self.level[x]!r} now) gained rows: {sorted(new)[:3]}")
            if wanted and x in wanted:
                missing = wanted[x] - got
                assert not missing, f"P1b the passages {sorted(missing)[:3]} of {x!r} left and are not in its ledger"
            self.ledger_seen[x] |= got

    def compose(self, tids: list[str], how: str, project: str | None = None) -> list[dict]:
        """The answers of a helper to these tasks, each from the task's own database payload (as the connector shows it):
        every task, or a prefix, all in reverse order, or the first with a quote that is not in the text."""
        tids = sorted(tids)
        if how == "reverse":
            tids = tids[::-1]
        if how == "prefix":
            tids = tids[:max(1, len(tids) // 2)]
        out = []
        for tid in tids:
            payload = self.payload_of(tid, project)
            if payload is None:
                continue
            out.append({"task_id": tid, "answer": self.answer_obj(self.kind_of(tid, project), payload)})
        self.last_spoiled = None
        if how == "garbage" and out:      # an answer that is no JSON at all: refused like a wrong quote, and changes nothing
            out[0]["answer"] = "}{ this is not an answer"
            self.last_spoiled = out[0]["task_id"]
        if how == "spoiled":
            for a in out:
                bad = fake_claude_code._spoil(a["answer"])
                if bad is not None:
                    a["answer"] = bad
                    self.last_spoiled = a["task_id"]
                    break
        return out

    def submit(self, claim: Claim, how: str = "all", via_conn: bool = False, answers: list | None = None) -> dict:
        from enlens_claims import mcp_server

        ids = claim.open_ids() if answers is None else [a["task_id"] for a in answers]
        answers = answers if answers is not None else self.compose(ids, how)
        if via_conn:
            [(err, res)] = connector([("submit_answers", {"claim": claim.claim, "answers": answers})])
            self.leaving("submit_answers (through the connector)", res)
            assert not err, f"submit_answers answered an error: {res}"
        else:
            res = mcp_server.queue_submit(claim.claim, answers)
        self.touch()
        for r in res["results"]:
            tid = r["task_id"]
            if r["stored"]:
                claim.answered.add(tid)
            elif r.get("problems") and any("lapsed" in p or "already answered" in p or "withdrawn" in p for p in r["problems"]):
                claim.answered.add(tid)         # no longer this claim's
            elif r.get("problems"):
                claim.refused[tid] += 1
            if r.get("read_again_by") or r.get("moved_to"):
                claim.answered.add(tid)         # "it is no longer yours": the stronger model has it
        return res

    def release(self, claim: Claim, via_conn: bool = False) -> dict:
        from enlens_claims import mcp_server

        if via_conn:
            [(err, res)] = connector([("release", {"claim": claim.claim})])
            assert not err, res
        else:
            res = mcp_server.queue_release(claim.claim)
        claim.released = True
        self.touch()
        return res

    def open_claims(self) -> list[Claim]:
        return [c for c in self.claims.values() if c.open_ids()]

    # -- jobs ---------------------------------------------------------------------------------------------------------------
    def job_idle(self, rec: dict) -> bool:
        """A definite state of a job: it ended, or what it waits for is not the app's to do (its local part waits for its own
        Start, a kind is held, or the queue holds its tasks for a helper)."""
        v = self.job_view(rec["id"])
        if v["state"] not in ("queued", "running"):
            return True
        loc = v.get("local")
        if loc and loc.get("gate") == "wait" and loc.get("waiting", 0) > 0:
            return True
        if rec["via"] == "queue":
            return self.queue_work_open(rec) > 0
        return False

    def queue_work_open(self, rec: dict) -> int:
        """How many tasks (open, in the queue, cloud) the job's own work still holds; held kinds count (nobody takes them)."""
        proj = rec.get("project")
        rows = self.task_rows(proj)
        if rec["kind"] == "label":
            return sum(1 for t in rows if t["task_id"].startswith(f"label:{rec.get('fw', CB)}:") and t["queued"] == 1 and
                       (t["access"] or "cloud") == "cloud" and t["status"] in ("pending", "retry"))
        chk = rec.get("chk")
        if chk is None:
            return 0
        n = 0
        for cid in self.claim_ids(chk.hyp, chk.project):
            n += sum(1 for t in rows if (t["task_id"] == f"expand:{cid}" or t["task_id"].startswith(f"check:{cid}"))
                     and t["queued"] == 1 and (t["access"] or "cloud") == "cloud" and t["status"] in ("pending", "retry"))
        return n

    def settle(self, timeout: float = 25.0):
        """Wait until every job of the machine is at a definite state (twice in a row: a job moves on at its next look)."""
        end = time.time() + timeout
        calm = 0
        while calm < 2:
            if all(self.job_idle(r) for r in self.jobs):
                calm += 1
            else:
                calm = 0
            if time.time() > end:
                stuck = [(r["kind"], r["id"], self.job_view(r["id"])["state"]) for r in self.jobs if not self.job_idle(r)]
                raise AssertionError(f"jobs never reached a definite state: {stuck}")
            time.sleep(0.04)

    def job_rec(self, jid: str, kind: str, via: str, chk: Chk | None = None) -> dict:
        rec = {"id": jid, "kind": kind, "via": via, "chk": chk, "second": self.second}
        self.jobs.append(rec)
        return rec

    # -- checks -------------------------------------------------------------------------------------------------------------
    def hyp_ids(self, project: str | None = None) -> set[str]:
        return {h["hyp_id"] for h in self.get("/hypotheses", project)["hypotheses"]}

    def claim_ids(self, hyp: str, project: str | None = None) -> list[str]:
        return [r[0] for r in self.sql("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hyp,), project)]

    def running_same(self, body: dict, via: str, project: str) -> "Chk | None":
        """The check of this machine whose job is still queued or running (and not stopped) and is the very same work as `body`
        (same project, words, documents, options, reader: the route), else None. One place for the same-work rule."""
        for rec in self.jobs:
            c = rec.get("chk")
            if rec["kind"] != "check" or c is None or c.gone or c.job is None or c.project != project or c.via != via:
                continue
            if (c.text, c.parts, c.expand, c.doc_ids) != (body["text"], len(body.get("parts") or [0]), body["expand"],
                                                          sorted(set(body.get("doc_ids") or []))):
                continue
            v = self.job_view(rec["id"])
            if v["state"] in ("queued", "running") and not v.get("stopped"):
                return c
        return None

    def start_check(self, topic: str, parts: int, expand: bool, via: str, project: str | None = None, wait: bool = True,
                    doc_ids: list[str] | None = None) -> Chk:
        """R3: a hypothesis (one claim, or two parts) through the route; waits for a definite state, never a fixed time."""
        project = project or PROJECT
        other = TOPICS[(TOPICS.index(topic) + 1) % len(TOPICS)]
        texts = [claim_text(topic, "S")] + ([claim_text(other, "R")] if parts == 2 else [])
        if via == "cli":
            # a check by queue made on the command line has no job of the app to follow it (`enlens prepare check`)
            assert parts == 1
            self.set_route("queue")
            before = self.hyp_ids(project)
            self.cli(project, "prepare", "check", texts[0], "--k", "15", "--per-doc", "5", *([] if expand else ["--no-expand"]))
            hyp = self.until(lambda: next(iter(self.hyp_ids(project) - before), None), "the check is listed")
            chk = Chk(hyp, texts[0], topic, 1, "cli", None, bool(expand), project)
            chk.levels_then, chk.local_then = dict(self.level), self.local_chosen
            chk.claims = self.claim_ids(hyp, project)
            return chk
        self.set_route(via)
        before = self.hyp_ids(project)
        body = {"text": " ".join(texts), "k": 15, "per_doc": 5, "expand": bool(expand and parts == 1), "semantic": False,
                "second_pass": False, "decompose": False}
        if parts == 2:
            body.update(parts=texts, terms=[[] for _ in texts])
        if doc_ids:
            body["doc_ids"] = list(doc_ids)
        running = self.running_same(body, via, project)
        r = self.call("POST", self.pq(project) + "/checks", body)
        jid = r["job"]["id"]
        if running is not None:
            # the owner's rule (20 Nov): the very same work (project, words, documents, options, reader) started while its job is
            # still running gets that job back, and no second check is made
            assert jid == running.job, f"P3 a second start of the very same check ({running.job}) made another job ({jid})"
            assert self.hyp_ids(project) == before, "P3 a second start of the very same check, while it ran, listed another check"
            return running
        hyp = self.until(lambda: next(iter(self.hyp_ids(project) - before), None), "the check is listed")
        chk = Chk(hyp, body["text"], topic, parts, via, jid, bool(expand and parts == 1), project)
        chk.doc_ids = sorted(set(doc_ids or []))
        chk.levels_then = dict(self.level)
        chk.local_then = self.local_chosen
        rec = self.job_rec(jid, "check", via, chk)
        rec["project"] = project
        if not wait:
            return chk
        if via == "queue":
            def started():
                ids = self.claim_ids(hyp, project)
                st_ = [self.sql("SELECT stage FROM user_claims WHERE claim_id=?", (c,), project)[0][0] for c in ids]
                over = self.job_view(jid)["state"] not in ("queued", "running")
                return (ids and all(s in ("terms", "judge", "done") for s in st_)) or over
            self.until(started, "the queued check's parts have been through rank")
        else:
            self.until(lambda: self.job_idle(rec), "the app's check is at a definite state")
        chk.claims = self.claim_ids(hyp, project)
        if not self.local_chosen:      # (no local model chosen: no excerpt waits for one; they wait for the person)
            assert not any(t["task_id"].endswith(":local") for t in self.task_rows(project) if any(
                t["task_id"].startswith(f"check:{c}") for c in chk.claims)), "P3 a check has a part for the local model though none is chosen"
        return chk

    def live_checks(self) -> list[Chk]:
        return [c for c in self.checks if not c.gone and c.project == PROJECT]

    def status_of(self, hyp: str, project: str | None = None) -> str | None:
        return next((h["status"] for h in self.get("/hypotheses", project)["hypotheses"] if h["hyp_id"] == hyp), None)

    def cli(self, project: str, *argv, ok=0):
        from enlens_claims import cli, home

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cli.main(["--ws", str(home.project_path(project)), *argv])
        assert "Traceback" not in err.getvalue(), err.getvalue()
        if ok is not None:
            assert rc == ok, f"enlens {argv[:2]} exited {rc}: {err.getvalue()} {out.getvalue()[:300]}"
        return rc, out.getvalue(), err.getvalue()

    # -- connector reads (R15) ------------------------------------------------------------------------------------------------
    def conn(self, calls: list[tuple[str, dict]], listing: bool = True, strip=()):
        """The connector's tools in one session; every reply and every error text is scanned (P1)."""
        got = connector(calls)
        for (tool, args), (err, res) in zip(calls, got):
            self.leaving(f"connector {tool}" + (" (error)" if err else ""), res, listing=listing and tool in (
                "list_documents", "search_corpus", "find_concept", "document_profile", "list_checks", "list_projects"),
                strip=[*strip, *(str(v) for k, v in args.items() if k in ("query", "name"))])
        return got

    # -- the rules ------------------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and len(self.pool_left) > 0 and self.room("add_document", 2, 4)
                  and self.afford("doc"))
    @rule(i=st.integers(0, 1), level=st.sampled_from(("local", "none")))
    def add_document(self, i, level):
        """R1: a person adds a document marked only a local AI, or no AI (the pilot's upload route)."""
        x = self.pool_left.pop(i % len(self.pool_left))
        self._begin()
        self.spend("doc")
        self.upload(PROJECT, [x], level)
        d = self.read_docs()[x]
        self.doc[x], self.letter[d["doc_id"]], self.level[x] = d["doc_id"], x, level
        self.added_order.append(x)
        assert d["ai_access"] == level, f"A the page says {d['title']!r} is {d['ai_access']!r}, not {level!r}"
        self.check_ledger([x])

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("set_access", None, 3))
    @rule(i=st.integers(0, 9), level=st.sampled_from(("cloud", "local", "none", "local", "none", "cloud")))
    def set_access(self, i, level):
        """R2: who may read a document with AI changes (any level to any level, back to cloud included)."""
        xs = sorted(self.doc)
        x = xs[i % len(xs)]
        if self.level[x] == level:
            return
        self._begin()
        self.change_access(x, level)

    def change_access(self, x: str, level: str, probe: bool = True):
        """The change, and P5 right after it (no other step in between)."""
        from enlens_claims import mcp_server

        old = self.level[x]
        d = self.doc[x]
        for c in self.checks:
            c.affected = True
        if old == "cloud":
            self.check_ledger([x])          # the rows of the cloud time, read before it is restricted
        holders = [t for t in self.task_rows() if t["queued"] == 1 and (t["access"] or "cloud") == "cloud"
                   and t["status"] in ("pending", "retry") and d in self.doc_ids_in(self.payload_of(t["task_id"]) or {})]
        waiting_before = sum(c["waiting"] + c["taken"] for c in self.books().values())
        held_ids = {t["task_id"] for t in holders if t["claimed_by"] and t["claimed_at"] >= self.cutoff()}
        before = {c.hyp: self.canon_page(self.page(c.hyp)) for c in self.live_checks() if self.status_of(c.hyp) != "waiting"}
        self.call("PUT", self.pq() + "/documents/ai-access", {"doc_ids": [d], "ai_access": level})
        self.level[x] = level
        self.touch()
        shown = {r["doc_id"]: r for r in self.get("/documents")["documents"]}
        assert shown[d]["ai_access"] == level, f"A the page says {x!r} is {shown[d]['ai_access']!r}, not {level!r}"
        if level != "cloud":
            # P5: no waiting or taken task holds the document any more
            for t in self.task_rows():
                if t["queued"] == 1 and (t["access"] or "cloud") == "cloud" and t["status"] in ("pending", "retry"):
                    assert d not in self.doc_ids_in(self.payload_of(t["task_id"]) or {}), \
                        f"P5 {t['task_id']} still waits in the queue with the text of {x!r}, which is marked {level!r} now"
            after = sum(c["waiting"] + c["taken"] for c in self.books().values())
            # (the part that held the document leaves the queue at once; the next look of a job or of the page puts back the
            # part's other excerpts: it stays in the queue without the document's. So the count
            # of what waits never grows, and what waits holds no text of the document, which is checked above)
            assert after <= waiting_before, \
                f"P5 the queue held {waiting_before} tasks, {len(holders)} of them with {x!r}, and holds {after} now"
            for c in self.claims.values():
                c.revoked = getattr(c, "revoked", set()) | (set(c.ids) & held_ids)
            # the connector says so at once
            [(err, res)] = self.conn([("list_documents", {"project": PROJECT})])
            row = next(r for r in res["documents"] if r["id"] == d)
            assert row["ai_access"] == level, f"P5 the connector says {x!r} is {row['ai_access']!r}, not {level!r}"
            if level == "none":
                assert TITLE[x] not in row["title"].lower() and row["title"].startswith("Restricted document"), row
            pv = self.get("/queue/preview")
            self.leaving("the queue preview (right after a document was restricted)", pv)
            assert not any(d in self.doc_ids_in(self.payload_of(t["task_id"]) or {}) for t in pv.get("tasks", [])), \
                f"P5 the preview still shows a task with the text of {x!r}, which is marked {level!r} now"
            # verdicts already stored stay on the page unchanged
            for hyp, was in before.items():
                now_ = self.canon_page(self.page(hyp))
                assert now_ == was, f"P5 a stored verdict of {hyp} changed when {x!r} became {level!r}: {was} -> {now_}"
            # the next take hands none of it (the scan finds any marker, and the take checks every task's documents)
            if probe and holders:
                self.formed("H2")
                got = self.take_batch("P", None, BATCH)
                if got.get("claim"):
                    self.release(self.claims[got["claim"]])
        else:
            self.check_ledger([x])
        self.check_ledger([x])

    def page(self, hyp: str, project: str | None = None) -> dict:
        return self.get(f"/hypotheses/{hyp}", project)

    def canon_page(self, page: dict) -> dict:
        """What a check says, from the page or its JSON export, with model names, routes, ids and times left out."""
        parts = []
        for p in page["parts"]:
            items = []
            for it in p["passages"]:
                cls = ("wait-you" if it.get("waiting_for_you") else "wait-local" if it.get("waiting_local") else
                       "person" if it.get("user_verdict") else "ai" if it.get("ai_verdict") else "none")
                items.append((it["passage_id"], it.get("verdict"), bool(it.get("counted")), nfc(it.get("quote") or ""), cls))
            parts.append({"status": p["status"], "items": sorted(items, key=lambda t: (t[0], str(t[1])))})
        return {"status": page["status"], "status_any": page["status_any"], "parts": parts}

    MAX_CHECKS = 8

    def macro_ok(self, name: str, shape: str, most: int, what: str) -> bool:
        """A macro (the rules that form the input shapes) runs while its shape is still to be formed in this example, then as
        often as `most` and the sizes allow."""
        return (self.ok() and (shape not in self.shapes or (not self.missing() and self.room(name, most, 4)))
                and self.afford(what) and len(self.live_checks()) < self.MAX_CHECKS - 1)

    @precondition(lambda self: self.ok() and self.free_turn() and len(self.live_checks()) < self.MAX_CHECKS
                  and self.room("check", None, 3) and self.afford("check"))
    @rule(topic=st.sampled_from(TOPICS), parts=st.sampled_from((1, 1, 2)), expand=st.booleans(),
          via=st.sampled_from(("queue", "queue", "app", "cli")))
    def check(self, topic, parts, expand, via):
        """R3: a hypothesis (one claim, or two parts) checked by the queue, by the app's own backend, or prepared for the queue
        on the command line (no job of the app follows that one)."""
        self._begin()
        parts = 1 if via == "cli" else parts
        self.spend("check")
        self.expect(cloud=(via == "app"))
        chk = self.start_check(topic, parts, expand, via)
        self.checks.append(chk)

    def expect(self, cloud: bool = False, local: bool = False):
        """What the step that begins may make the stand-ins do (P4: no model without its own Start)."""
        self.allow = {"cloud": cloud, "local": local}
        self.calls0 = (self.cloud_calls, self.local_calls)

    # -- M1: take-all -------------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("take_all", None, 3))
    @rule(helper=st.sampled_from(("A", "B")), desc=st.booleans(), via_conn=st.booleans(), n=st.sampled_from((1, 3, BATCH)))
    def take_all(self, helper, desc, via_conn, n):
        """M1: read the queue, take batches until there is none, answer each (sorted by task id), and wait until every queued
        job is past its queue part."""
        self._begin()
        self.expect()
        self.do_take_all(helper, n, desc, via_conn and n == BATCH)

    def do_take_all(self, helper: str = "A", n: int = BATCH, desc: bool = False, via_conn: bool = False):
        from enlens_claims import mcp_server

        held = set(self.held_kinds())
        cut, lent = self.cutoff(), self.lent_kinds()
        initial = {t["task_id"]: t["kind"] for t in self.task_rows() if self.classify(t, cut, lent) == "waiting"
                   and t["kind"] not in held}
        qs = mcp_server.queue_run_status(PROJECT)
        self.leaving("queue_status", qs)
        handed: list[str] = []
        end = time.time() + 40
        while True:
            assert time.time() < end, "P3 take-all never ended"
            got = self.take_batch(helper, None, n, via_conn)
            if got.get("claim"):
                c = self.claims[got["claim"]]
                handed += c.ids
                res = self.submit(c, "reverse" if desc else "all", via_conn)
                for r in res["results"]:
                    assert r["stored"] or r["problems"] == ["already answered"] or r.get("note"), \
                        f"P3 an answer of take-all was not stored: {r}"
                self.note_released(c)
                continue
            if all(self.job_idle(r) for r in self.jobs):
                time.sleep(0.05)
                if all(self.job_idle(r) for r in self.jobs):
                    break
            else:
                time.sleep(0.04)
        now_waiting = set(self.waiting_ids())
        for tid, k in initial.items():
            if tid not in handed and tid in now_waiting and k not in set(self.held_kinds()):
                raise AssertionError(f"P3 take-all: {tid} was waiting before, was not handed out, and still waits")
        self.settled_strict()

    def note_released(self, claim: Claim):
        pend = getattr(self, "pending_back", {})
        for tid in claim.ids:
            if tid in pend and pend[tid] != claim.helper:
                self.formed("H3")
            pend.pop(tid, None)
        self.pending_back = pend

    def settled_strict(self):
        """P3 every check settles: nothing is left for a model, yet a check by queue still says waiting."""
        self.queue_page()           # (the page advances the checks by queue, as when the person looks)
        if self.held_kinds():
            return
        cut = self.cutoff()
        for chk in self.live_checks():
            if chk.via not in ("queue", "cli") or self.status_of(chk.hyp) != "waiting":
                continue
            rows = [t for t in self.task_rows() if (t["task_id"] == f"decompose:{chk.hyp}" or any(
                t["task_id"] == f"expand:{c}" or t["task_id"].startswith(f"check:{c}") for c in self.claim_ids(chk.hyp)))
                and t["status"] in ("pending", "retry")]
            if rows and not any(t["task_id"].endswith(":local") or (t["queued"] == 1 and (t["access"] or "cloud") == "cloud")
                                for t in rows):
                raise AssertionError(f"P3 every check settles: {chk.hyp} says waiting, nothing waits anywhere "
                                     f"(its open tasks: {[(t['task_id'], t['access'], t['queued']) for t in rows]})")
            if not rows and chk.job and self.job_view(chk.job)["state"] in ("queued", "running"):
                continue

    # -- the invariant ----------------------------------------------------------------------------------------------------------
    @invariant()
    def inv_queue(self):
        """After every step: the queue's books balance (P3), no model started that its own Start did not start (P4), and
        what leaves is in the ledger (P1b)."""
        if not self._ready:
            return
        t0 = time.perf_counter()
        self.books_agree()
        self.jobs_vs_pages()
        self.calls_allowed()
        self.check_ledger({x for x in self.doc if self.level[x] != "cloud"})
        QueueJourney.inv_seconds += time.perf_counter() - t0

    def books_agree(self):
        """The tasks of each class, read from the table, are what the queue page and the connector say. A job that is making
        tasks at this moment moves the table between two reads: a definite state is looked for (the table the same before and
        after the page was read), never a fixed time."""
        why = None
        for _attempt in range(40):
            page = self.queue_page()       # (first: the page moves the checks by queue on, as when the person looks)
            mine = self.books()
            again = self.books()
            why = self.books_diff(page, mine)
            if why is None:
                return
            if mine == again:
                time.sleep(0.05)
                again2 = self.books()
                if again2 == mine:
                    break
            time.sleep(0.05)
        raise AssertionError(why)

    def books_diff(self, page: dict, mine: dict) -> str | None:
        by_kind = {k["kind"]: k for k in page["kinds"]}
        for kind, cnt in mine.items():
            row = by_kind.get(kind)
            want = (cnt["waiting"], cnt["taken"], cnt["answered"], cnt["failed"], cnt["lent"])
            got = (row["waiting"], row["being_answered"], row["done"], row["failed"], row["for_local"]) if row else (0,) * 5
            if got != want:
                return (f"P3 the queue page says {kind}: (waiting, being answered, done, failed, for local) = {got}, "
                        f"the tasks are {want} ({dict(cnt)})")
        for kind, row in by_kind.items():
            if kind not in mine and (row["waiting"], row["being_answered"], row["done"], row["failed"], row["for_local"]) != (0,) * 5:
                return f"P3 the queue page lists {kind} with {row} though no task of it is in the queue"
        if page["route"] != ("claude_code" if self.route == "queue" else "anthropic"):
            return f"P3 the queue page says the route is {page['route']!r}, the machine set {self.route!r}"
        waiting = sum(c["waiting"] for c in mine.values())
        if page["waiting"] != waiting or page["being_answered"] != sum(c["taken"] for c in mine.values()):
            return f"P3 the queue page says {page['waiting']} waiting, {page['being_answered']} being answered; the tasks are {waiting}"
        return None

    def jobs_vs_pages(self):
        """A job's local gate says how many excerpts wait for the local model, and the page says it too: the same fact (the
        table's row "a local gate")."""
        for rec in self.jobs:
            chk = rec.get("chk")
            if chk is None or chk.gone or chk.project != PROJECT or rec["kind"] != "check":
                continue
            v = self.job_view(rec["id"])
            loc = v.get("local")
            if v["state"] not in ("queued", "running") or not loc or loc.get("noun") != "excerpt":
                continue
            page = self.page(chk.hyp)["waiting_local"]
            # (a job looks at the page's facts at its next poll: a definite state is waited for, never a fixed time)
            end = time.time() + 3
            while loc["waiting"] != page and time.time() < end:
                time.sleep(0.05)
                v = self.job_view(rec["id"])
                loc = v.get("local")
                if v["state"] not in ("queued", "running") or not loc:
                    break
                page = self.page(chk.hyp)["waiting_local"]
            if v["state"] in ("queued", "running") and loc and loc["waiting"] != page:
                raise AssertionError(f"A job {rec['id']} ({rec['via']}) says {loc['waiting']} excerpts wait for the local model "
                                     f"(gate {loc['gate']!r}), the page of {chk.hyp} says {page}; local model chosen: "
                                     f"{self.local_chosen}; the last steps: {getattr(self, 'trail', [])}")

    def calls_allowed(self):
        c0, l0 = getattr(self, "calls0", (0, 0))
        allow = getattr(self, "allow", {"cloud": False, "local": False})
        assert self.cloud_calls == c0 or allow["cloud"], \
            f"P4 the Cloud stand-in was called {self.cloud_calls - c0} times in a step that starts no cloud work"
        assert self.local_calls == l0 or allow["local"], \
            f"P4 the local model was called {self.local_calls - l0} times in a step that is not its own Start"
        self.calls0 = (self.cloud_calls, self.local_calls)

    # -- R4: a label run -----------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("label_run", None, 3) and self.afford("label_run"))
    @rule(docs=st.sampled_from((None, ("a",), ("c",), ("e", "f"), ("b",))), via=st.sampled_from(("queue", "queue", "app")),
          fw=st.sampled_from((CB, CB, "cb2")))
    def label_run(self, docs, via, fw):
        """R4: the AI labels the passages of a codebook that have a candidate: by the queue, or by the app's own backend (a
        second codebook, `cb2`, is there so that two runs can overlap: the server refuses two runs of one codebook)."""
        self._begin()
        self.spend("label_run")
        self.expect(cloud=(via == "app"))
        self.start_labels(docs, via, fw=fw)

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("two_label_runs", 1, 6) and self.afford("label_run"))
    @rule(flag=st.booleans())
    def two_label_runs(self, flag):
        """Two label runs of two codebooks are queued (the server refuses two of one) and Stop is pressed on one: the other's
        waiting tasks must be untouched (P3 Stop: "its tasks")."""
        self._begin()
        self.spend("label_run")
        self.expect()
        self.ensure_cb2()
        fresh = {fw: [x for x in "abe" if self.level[x] == "cloud" and not self.sql(
            "SELECT 1 FROM labels WHERE framework=? AND source='model' AND doc_id=? LIMIT 1", (fw, self.doc[x]))] for fw in (CB, "cb2")}
        if not fresh[CB] or not fresh["cb2"]:
            return
        a = self.start_labels((fresh[CB][0],), "queue", fw=CB)
        b = self.start_labels((fresh["cb2"][-1],), "queue", fw="cb2")
        if a and b:
            self.stop_job(a if flag else b)

    def ensure_cb2(self):
        if "cb2" in {c["name"] for c in self.call("GET", self.pq() + "/codebooks")["codebooks"]}:
            return
        cb2 = {**self.codebook_state(), "title": "cb2"}
        self.call("POST", self.pq() + "/codebooks", {"name": "cb2", "title": "cb2", "where": "project", "start": "fresh"})
        self.call("PUT", self.pq() + "/codebooks/cb2", {"codebook": cb2, "merges": []})
        r = self.call("POST", self.pq() + "/profile/keywords", {"framework": "cb2"})
        self.finish(r["job"]["id"])

    def start_labels(self, docs, via, wait: bool = True, project: str | None = None, fw: str = CB):
        self.set_route(via)
        if fw != CB:
            self.ensure_cb2()
        body = {"framework": fw}
        if docs:
            body["doc_ids"] = [self.doc[x] for x in docs if x in self.doc]
        st_, r = self.call("POST", self.pq(project) + "/profile/label", body, ok=None)
        if st_ == 409:                  # the same codebook is being labelled already (one at a time: the server says so)
            return None
        assert st_ == 200, (st_, r)
        if any(j["id"] == r["job"]["id"] for j in self.jobs):
            return None                 # the same run is the job already there (the server gives it back when pressed twice)
        rec = self.job_rec(r["job"]["id"], "label", via)
        rec["project"] = project or PROJECT
        rec["fw"] = fw
        if wait:
            self.until(lambda: self.job_idle(rec), "the label run is at a definite state")
        return rec

    # -- R5: a helper takes ----------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok())
    @rule(helper=st.sampled_from(("A", "B")), kind=st.sampled_from((None, None, "check", "label", "expand")),
          n=st.sampled_from((1, 3, BATCH, None)), via_conn=st.booleans())
    def take(self, helper, kind, n, via_conn):
        """R5: a helper takes a batch (`next_tasks`: all of a kind or of the first kind, 1, 3 or 50 of them); one call in
        four through the connector's own session."""
        self._begin(dirty=False)
        self.expect()
        pv = self.pv.get(kind) if n is None else None
        got = self.take_batch(helper, kind, n, via_conn and n == BATCH and kind is None)
        self.touch()
        if got.get("claim"):
            c = self.claims[got["claim"]]
            self.note_released(c)
        if pv is not None and pv.get("tasks") and got.get("claim") and not pv.get("answering"):
            same = [t["task_id"] for t in pv["tasks"]] == [t["task_id"] for t in got["tasks"]]
            if not same:
                done = [t["task_id"] for t in pv["tasks"] if self.sql("SELECT status FROM tasks WHERE task_id=?", (t["task_id"],))[0][0] == "done"
                        and t["task_id"] not in [x["task_id"] for x in got["tasks"]]]
                assert done or not pv["tasks"], (f"P3 the preview's batch {[t['task_id'] for t in pv['tasks']]} is not the batch "
                                                 f"next_tasks handed out {[t['task_id'] for t in got['tasks']]}")
            else:
                assert pv["system"] == got["system"] and [t["prompt"] for t in pv["tasks"]] == [t["prompt"] for t in got["tasks"]], \
                    "P3 the preview's prompts are not the batch's"
                raw = json.loads(pv["raw"])
                assert [t["task_id"] for t in raw["tasks"]] == [t["task_id"] for t in got["tasks"]] and raw["system"] == got["system"]
                assert (pv["model"], pv["helper"], pv["kind"]) == (got["model"], got["helper"], got["kind"]), "P3 preview and batch name other models"
                self.formed("H1") if self.split_seen(got) else None

    def split_seen(self, got: dict) -> bool:
        """The split seen at the door: a check's round holds cloud excerpts only, because the restricted ones were kept back
        (the batch's task names fewer passages than the check found)."""
        if got.get("kind") != "check":
            return False
        for t in got["tasks"]:
            pl = self.payload_of(t["task_id"]) or {}
            if pl.get("read_elsewhere"):
                return True
        return False

    # -- R6: a helper answers ---------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and bool(self.open_claims()))
    @rule(i=st.integers(0, 9), how=st.sampled_from(("all", "all", "prefix", "reverse", "spoiled", "garbage")),
          via_conn=st.booleans())
    def answer(self, i, how, via_conn):
        """R6: a helper answers a batch it holds (all, a prefix, all in reverse order, or with the first answer's quote not in
        the text: that one is refused and changes nothing)."""
        cs = self.open_claims()
        c = cs[i % len(cs)]
        self._begin()
        self.expect()
        self.answer_claim(c, how, via_conn and len(c.open_ids()) <= 5)

    def answer_claim(self, c: Claim, how: str, via_conn: bool = False):
        ids = c.open_ids()
        revoked = getattr(c, "revoked", set())
        cut = self.cutoff()
        # a task another claim holds now (a lapsed claim's task handed again): the late answer must not be stored. One no
        # other session took stays open to the lapsed claim, and its answer is stored (the table says the claim holds it)
        taken_since = {r[0] for r in self.sql("SELECT task_id FROM tasks WHERE claimed_by IS NOT NULL AND claimed_by != ? AND claimed_at>=?",
                                              (c.claim, cut)) if r[0] in ids}
        snap = None
        answers = None
        if how in ("spoiled", "garbage"):
            answers = self.compose(ids, how)
            snap = self.snapshot_of(self.last_spoiled)
        res = self.submit(c, how, via_conn, answers=answers)
        out = {r["task_id"]: r for r in res["results"]}
        for tid, r in out.items():
            if tid in taken_since:
                assert not r["stored"], f"P3 a late answer of a claim that lapsed was stored for {tid}, which another claim holds: {r}"
                if tid not in revoked:
                    assert any("lapsed" in p or "already" in p for p in r["problems"]), f"P3 the late answer for {tid} was refused without saying why: {r}"
            if tid in revoked:
                row = self.sql("SELECT status, again FROM tasks WHERE task_id=?", (tid,))
                answered = bool(row) and row[0][0] == "done" and not row[0][1]
                assert not r["stored"] and r["problems"] and (answered or not row or any("lapsed" in p for p in r["problems"])), \
                    f"P5 a claim that held {tid} (its document restricted since) was not told it lapsed: {r}"
        if how in ("spoiled", "garbage") and ids:
            gone_words = ("lapsed", "already answered", "withdrawn", "not in this claim", "no longer exists")
            first = [r for r in res["results"] if r.get("problems") and r["task_id"] not in revoked and not r["stored"]
                     and not any(w in p for p in r["problems"] for w in gone_words)]
            if first:
                r0 = first[0]
                tid = r0["task_id"]
                if tid == self.last_spoiled:
                    now_snap = self.snapshot_of(tid)
                    assert now_snap == snap, f"P3 a refused answer changed the results: {snap} -> {now_snap}"
                if "moved_to" in r0:
                    c.stronger = getattr(c, "stronger", set()) | {tid}
                    self.formed("H4")
                else:
                    row = self.sql("SELECT claimed_by FROM tasks WHERE task_id=?", (tid,))
                    assert row and row[0][0] == c.claim, f"P3 a refused answer for {tid} left its claim ({row})"
                    c.spoiled = getattr(c, "spoiled", set()) | {tid}
        elif ids:
            spoiled = getattr(c, "spoiled", set())
            if spoiled & {tid for tid, r in out.items() if r["stored"]}:
                self.formed("H4")

    def snapshot_of(self, tid: str | None):
        """What the views say about the one thing a task is for: the check a check task belongs to, the profile of the
        document a label task is about (P3: a refused answer changes nothing)."""
        if not tid:
            return None
        if tid.startswith("check:"):
            cid = tid.split(":")[1]
            hyp = self.sql("SELECT hyp_id FROM user_claims WHERE claim_id=?", (cid,))
            if not hyp:
                return None
            mine = {p["passage_id"] for p in (self.payload_of(tid) or {}).get("passages", [])}
            page = self.page(hyp[0][0])
            # (the excerpts of this task only: another task of the same hypothesis in the batch may rightly be stored)
            return sorted(it for p_ in self.canon_page({**page, "parts": [q for q in page["parts"] if q["claim_id"] == cid]})["parts"]
                          for it in p_["items"] if it[0] in mine)
        if tid.startswith("label:"):
            did = tid.split(":")[2]
            return json.dumps(self.get(f"/documents/{did}/profile?framework={tid.split(':')[1]}"), sort_keys=True, default=str)
        return None

    # -- R7, R8: release and lapse ------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and bool(self.open_claims()))
    @rule(i=st.integers(0, 9), via_conn=st.booleans())
    def release_claim(self, i, via_conn):
        """R7: a helper gives a batch back."""
        cs = self.open_claims()
        c = cs[i % len(cs)]
        self._begin()
        self.expect()
        held = [r[0] for r in self.sql("SELECT task_id FROM tasks WHERE claimed_by=?", (c.claim,))]
        res = self.release(c, via_conn)
        assert res["returned"] == len(held), f"P3 release returned {res['returned']} tasks, the claim held {len(held)}"
        assert not self.sql("SELECT 1 FROM tasks WHERE claimed_by=?", (c.claim,)), "P3 release left tasks with the claim"
        pend = getattr(self, "pending_back", {})
        for tid in held:
            pend[tid] = c.helper
        self.pending_back = pend

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("lapse", 2, 4))
    @rule()
    def lapse(self):
        """R8: thirty-one minutes go by: every claim that is still open lapses."""
        self._begin()
        self.expect()
        pend = getattr(self, "pending_back", {})
        for c in self.claims.values():
            if c.open_ids():
                for tid in c.open_ids():
                    pend[tid] = c.helper
                c.lapsed = True
        self.pending_back = pend
        self.second += 31 * 60

    # -- R9: the app's backend answers part of the queue -----------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("answer_here", 3, 4) and self.afford("answer_here"))
    @rule(kind=st.sampled_from((None, "check", "label")), local=st.booleans())
    def answer_here(self, kind, local):
        """R9: the app's own backend answers what waits in the queue (a kind or all of them); with a local model chosen and the
        AI mix on, the local model answers its share."""
        self._begin()
        self.spend("answer_here")
        held = self.held_kinds()
        if kind in held:
            return
        local = bool(local and self.local_chosen and self.mix != "best")
        if local:
            self.set_route("queue")
            self.expect(local=True)
            c0, l0 = len(self.cloud.sent), len(self.local.kinds)
            st_, r = self.call("POST", self.pq() + "/queue/run", {"local": "mix"}, ok=None)
            if st_ != 200:
                return
            self.until(lambda: self.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the local model's share is answered")
            for k in self.local.kinds[l0:]:
                assert k not in held, f"P3 Hold: the local model answered a task of {k}, which is on Hold"
        else:
            self.set_route("app")
            self.expect(cloud=True)
            c0 = len(self.cloud.sent)
            r = self.call("POST", self.pq() + "/queue/run", {"kinds": [kind]} if kind else {})
            self.until(lambda: self.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the app's backend has answered")
            for k, *_x in self.cloud.sent[c0:]:
                assert k not in held, f"P3 Hold: the app's backend answered a task of {k}, which is on Hold"
        self.touch()

    # -- R12: the order of the kinds, Hold ---------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("order", None, 4))
    @rule(kind=st.sampled_from(("check", "label", "expand")), action=st.sampled_from(("first", "hold", "go", "hold", "go", "reset")))
    def order(self, kind, action):
        """R12: a kind is handed out first, put on Hold, or goes on; Hold keeps it from every helper, the preview and R9."""
        from enlens_claims import mcp_server

        self._begin()
        self.expect()
        self.call("POST", self.pq() + "/queue/order", {"kind": kind, "action": action})
        held = self.held_kinds()
        for k in held:
            got = mcp_server.queue_next_tasks(PROJECT, k, None, None, "A")
            assert not got.get("claim"), f"P3 Hold: next_tasks handed out {k}, which is on Hold"
            self.leaving("next_tasks (held)", got)
            pv = self.get(f"/queue/preview?kind={k}")
            assert not pv.get("tasks"), f"P3 Hold: the preview shows tasks of {k}, which is on Hold"
            self.leaving("preview (held)", pv)
        qs = mcp_server.queue_run_status(PROJECT)
        assert sorted(qs["held"]) == sorted(held) and not [g for g in qs["groups"] if g["kind"] in held], \
            f"P3 Hold: queue_status lists a held kind among its groups: {qs['groups']} (held {held})"
        if action == "first":
            first = mcp_server.queue_next_tasks(PROJECT, None, None, None, "A") if kind not in held else {}
            if first.get("claim") and self.kind_of(first["tasks"][0]["task_id"]) != kind and self.books().get(kind, Counter())["waiting"]:
                raise AssertionError(f"P3 Do first: next_tasks handed out {first['kind']} before {kind}, which was put first")
            if first.get("claim"):
                mcp_server.queue_release(first["claim"])
            self.touch()

    # -- R14: the route, the local model, the mix ----------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("settings_rule", None, 4))
    @rule(route=st.sampled_from(("queue", "app")), local=st.booleans(), mix=st.sampled_from(("best", "best", "balanced")))
    def settings_rule(self, route, local, mix):
        """R14: Settings change: the route that answers (Claude Code's queue or the app's own backend), whether a local model is
        chosen for documents marked only a local AI, and the AI mix."""
        self._begin()
        self.expect()
        self.set_route(route)
        self.set_local(local)
        self.set_mix(mix if local else "best")

    # -- R15, R16: connector reads, the preview ----------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("connector_read", None, 3))
    @rule(tool=st.sampled_from(KINDS_OF_TOOL), x=st.integers(0, 7), word=st.sampled_from(("kelp", "gull", "zqxbc", "zqxbd", "zqxbf",
                                                                                        "zqxba", "cafe")))
    def connector_read(self, tool, x, word):
        """R15: the connector's read tools (a topic, a restricted document's own marker, a concept, a profile, the checks, the
        queue): every reply is scanned, and the counts of what is restricted are those of the page."""
        self._begin(dirty=False)
        self.expect()
        self.read_tool(tool, x, word)

    def read_tool(self, tool: str, x: int, word: str):
        xs = sorted(self.doc)
        letter = xs[x % len(xs)]
        if tool == "list_documents":
            [(err, res)] = self.conn([("list_documents", {"project": PROJECT})])
            assert not err, res
            lv = {r["id"]: r["ai_access"] for r in res["documents"]}
            for k, d in self.doc.items():
                assert lv[d] == self.level[k], f"P1 the connector says {k!r} is {lv[d]!r}, it is marked {self.level[k]!r}"
            # P1c: "Restricted document N" names the same document in every tool at one moment, N by the order the documents
            # were added among the ones marked no AI
            names = {r["id"]: r["title"] for r in res["documents"]}
            none = [k for k in self.added_order if self.level[k] == "none"]
            for n, k in enumerate(none, 1):
                assert names[self.doc[k]] == f"Restricted document {n}", \
                    f"P1c list_documents calls {k!r} {names[self.doc[k]]!r}, the machine's order of the documents marked No AI says 'Restricted document {n}'"
            [(err2, res2)] = self.conn([("search_corpus", {"query": "kelp", "project": PROJECT})])
            assert not err2, res2
            known = set(names.values())
            for d in res2["documents"]:
                if d["document"].startswith("Restricted document"):
                    assert d["document"] in known, f"P1c search_corpus names {d['document']!r}, list_documents knows {sorted(known)}"
        elif tool == "search_corpus":
            [(err, res)] = self.conn([("search_corpus", {"query": word, "project": PROJECT})])
            assert not err, res
            page = self.get(f"/search?q={quote(word)}&limit=1")
            assert res["hits"] == page["total"], f"P1c search_corpus says {res['hits']} hits for {word!r}, the page {page['total']}"
            restricted = sum(d["hits"] for d in page["per_doc"] if self.level.get(self.letter.get(d["doc_id"], ""), "cloud") != "cloud")
            assert res.get("restricted_hits", 0) == restricted, \
                f"P1c search_corpus says {res.get('restricted_hits', 0)} restricted hits for {word!r}, the page's per-document counts {restricted}"
            want: dict[str, set] = defaultdict(set)
            for ln in res.get("lines", []):
                if ln.get("passage_id") and ln["passage_id"].split(":")[0] in self.letter:
                    want[self.letter[ln["passage_id"].split(":")[0]]].add(ln["passage_id"])
            self.check_ledger({k for k in self.doc if self.level[k] == "cloud"}, want)
        elif tool == "find_concept":
            self.conn([("find_concept", {"name": "kelp" if word in ("kelp", "cafe") else "gull", "project": PROJECT})])
        elif tool == "document_profile":
            [(err, res)] = self.conn([("document_profile", {"document_id": self.doc[letter], "project": PROJECT, "framework": CB})])
            if self.level[letter] != "cloud":
                assert not err and "restricted_note" in res and all("examples" not in c for c in res["codes"]), res
            self.check_ledger({letter})
        elif tool == "list_checks":
            [(err, res)] = self.conn([("list_checks", {"project": PROJECT, "limit": 200})])
            assert not err, res
            page = {h["claim_id"]: h["status"] for h in self.get("/hypotheses")["hypotheses"]}
            got = {c["check_id"]: c["status"] for c in res["checks"]}
            for h, s_ in page.items():
                assert got.get(h) == s_, f"P2 list_checks says {got.get(h)!r} for {h}, the page {s_!r}"
        elif tool == "get_check":
            chks = [c for c in self.live_checks() if self.status_of(c.hyp) != "waiting"]
            if chks:
                c = chks[x % len(chks)]
                self.same_check_views(c)
        elif tool == "queue_status":
            [(err, res)] = self.conn([("queue_status", {"project": PROJECT})])
            assert not err, res
            self.books_agree()
        elif tool == "queue_status_all":
            [(err, res)] = self.conn([("queue_status", {})])
            assert not err, res
            names = {r["project"] for r in res["projects_with_work"]}
            for p in [PROJECT, *self.twins]:
                n = sum(c["waiting"] for c in self.books(p).values())
                assert (p in names) == (n > 0), f"P3 queue_status without a project {'names' if p in names else 'omits'} {p!r}, which has {n} tasks waiting"
        elif tool == "list_projects":
            [(err, res)] = self.conn([("list_projects", {})])
            assert not err, res
            names = {r["project"] for r in res["projects"]}
            assert PROJECT in names and names - {PROJECT} == set(self.twins), f"the connector lists {names}, the machine's twins are {self.twins}"

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("preview", None, 4))
    @rule(kind=st.sampled_from((None, "check", "label", "expand")), start=st.integers(0, 1))
    def preview(self, kind, start):
        """R16: the page's preview of the next batch; scanned (P1); kept for the next take, which must hand out the same."""
        self._begin(dirty=False)
        self.expect()
        pv = self.get(f"/queue/preview?start={start}" + (f"&kind={kind}" if kind else ""))
        self.leaving("the queue preview", pv)
        if not start:
            self.pv[kind] = pv
        if pv.get("tasks"):
            ids = [t["task_id"] for t in pv["tasks"]]
            for tid in ids:
                for d in self.doc_ids_in(self.payload_of(tid) or {}):
                    assert self.level[self.letter[d]] == "cloud", f"P1 the preview shows a task of {self.letter[d]!r}, marked {self.level[self.letter[d]]!r}"
            if pv.get("kind") == "check" and self.split_seen({"kind": "check", "tasks": pv["tasks"]}):
                self.formed("H1")

    # -- the views of a check, and P2 inside one project --------------------------------------------------------------------------
    def views_of(self, chk: Chk) -> dict:
        proj = chk.project
        page = self.page(chk.hyp, proj)
        js = self.get(f"/hypotheses/{chk.hyp}/export.json", proj)
        rows = list(csv.DictReader(io.StringIO(self.get(f"/hypotheses/{chk.hyp}/export.csv", proj).decode("utf-8-sig"))))
        listing = next(h for h in self.get("/hypotheses", proj)["hypotheses"] if h["hyp_id"] == chk.hyp)
        return {"page": page, "json": js, "csv": rows, "list": listing}

    def same_check_views(self, chk: Chk, with_connector: bool = True) -> dict:
        """P2 inside one project: the page, its JSON and CSV exports, the list and the connector's get_check say the same
        about the status, and about every judged excerpt (who judged it, what, whether it counts)."""
        v = self.views_of(chk)
        page, js, rows, listing = v["page"], v["json"], v["csv"], v["list"]
        canon = self.canon_page(page)
        assert self.canon_page(js) == canon, f"P2 the JSON export of {chk.hyp} is not the page: {self.canon_page(js)} / {canon}"
        assert listing["status"] == page["status"], f"P2 the list says {listing['status']!r} for {chk.hyp}, the page {page['status']!r}"
        assert {r["status"] for r in rows} <= {page["status"]}, f"P2 the CSV says {sorted({r['status'] for r in rows})}, the page {page['status']!r}"
        by_part = {p["part"]: p for p in page["parts"]}
        want = Counter()
        for p in page["parts"]:
            for it in p["passages"]:
                want[(str(p["part"]), it.get("verdict") or "", int(bool(it.get("counted"))), nfc(it.get("quote") or ""), nfc(it["title"]))] += 1
        got = Counter((r["part"], r["verdict"], int(r["counted"] or 0), nfc(r["quote"]), nfc(r["source"])) for r in rows)
        assert got == want, f"P2 the CSV of {chk.hyp} is not the page: only in the page {dict(want - got)}; only in the CSV {dict(got - want)}"
        for p in page["parts"]:
            for r in rows:
                if r["part"] == str(p["part"]):
                    assert r["part_status"] == p["status"], f"P2 the CSV says part {p['part']} is {r['part_status']!r}, the page {p['status']!r}"
        # items that wait for a local model or a person count for nothing; a local model's suggestion counts for nothing
        for p in page["parts"]:
            for it in p["passages"]:
                if it.get("suggestion") and not it.get("user_verdict"):
                    assert not it.get("counted") and not it.get("verdict"), \
                        f"P6 a local model's suggestion counts before the person agreed: {it['passage_id']}"
        if with_connector:
            [(err, res)] = self.conn([("get_check", {"check_id": self.claim_ids(chk.hyp, chk.project)[0]})])
            assert not err, res
            assert res["status"] == page["status"], f"P2 get_check says {res['status']!r} for {chk.hyp}, the page {page['status']!r}"
            ev, rest = Counter(), Counter()
            for p in page["parts"]:
                for it in p["passages"]:
                    lv = self.level.get(self.letter.get(it["doc_id"], ""), "none")
                    if lv != "cloud":
                        if it.get("verdict"):
                            rest[it["verdict"] if it.get("counted") else "not_counted"] += 1
                        rest["waiting_for_the_user"] += bool(it.get("waiting_for_you"))
                        rest["waiting_for_the_local_model"] += bool(it.get("waiting_local"))
                    elif it.get("verdict"):
                        ev[(it["verdict"], nfc(it.get("quote") or ""), bool(it.get("counted")), nfc(it["title"]))] += 1
            got_ev = Counter((e["grade"], nfc(e["quote"] or ""), bool(e["counted"]), nfc(e["document"])) for e in res["evidence"])
            assert got_ev == ev, f"P2 get_check's evidence of {chk.hyp} is not the page's cloud judgements: {dict(got_ev - ev)} / {dict(ev - got_ev)}"
            got_rest: Counter = Counter()
            for blk in ([res["restricted_evidence"]] if "restricted_evidence" in res else []) + [p.get("restricted_evidence", {}) for p in res.get("parts", [])]:
                got_rest.update(blk)
            assert {k: v_ for k, v_ in rest.items() if v_} == dict(got_rest), \
                f"P1c get_check's restricted evidence of {chk.hyp} is {dict(got_rest)}, the page's restricted excerpts {dict(rest)}"
        return canon

    def fingerprint(self, chk: Chk) -> str:
        cids = self.claim_ids(chk.hyp, chk.project)
        if not cids:
            return f"none:{self.status_of(chk.hyp, chk.project)}"
        q = ",".join("?" * len(cids))
        tasks = sorted((t["task_id"], t["status"], t["access"], t["queued"], t["again"], t["step"], t["model"])
                       for t in self.task_rows(chk.project) if any(t["task_id"] == f"expand:{c}" or t["task_id"].startswith(f"check:{c}") for c in cids))
        ver = self.sql(f"SELECT passage_id, model, verdict, user_verdict, confidence, quote FROM verifications WHERE subject_id IN ({q}) ORDER BY ver_id", cids, chk.project)
        jud = self.sql(f"SELECT claim_id, passage_id, verdict, quote FROM judgements WHERE claim_id IN ({q})", cids, chk.project)
        return hashlib.sha1(repr((tasks, ver, jud, sorted(self.level.items()), self.status_of(chk.hyp, chk.project))).encode()).hexdigest()

    @invariant()
    def inv_views(self):
        """After a step that changed what a check says: its views agree (P2 inside the project, P1c, P6)."""
        if not self._ready:
            return
        t0 = time.perf_counter()
        for chk in self.live_checks():
            if chk.gone:
                continue
            fp = self.fingerprint(chk)
            if getattr(chk, "fp", None) == fp:
                continue
            self.same_check_views(chk)
            chk.fp = fp
            QueueJourney.view_reads += 1
        QueueJourney.inv_seconds += time.perf_counter() - t0

    view_reads = 0

    # -- R10: the local model's own Start and Stop ----------------------------------------------------------------------------------------
    def gated_jobs(self) -> list[dict]:
        out = []
        for rec in self.jobs:
            v = self.job_view(rec["id"])
            if v["state"] in ("queued", "running") and v.get("local") and v["local"].get("waiting", 0) > 0:
                out.append(rec)
        return out

    @precondition(lambda self: self.ok() and self.free_turn() and self.local_chosen and self.room("local_start", None, 3))
    @rule(i=st.integers(0, 4), stop_after=st.booleans())
    def local_start(self, i, stop_after):
        """R10: the person presses the local side's own Start (and, one time in two, Stop on that side again)."""
        gated = self.gated_jobs()
        if not gated:
            return
        rec = gated[i % len(gated)]
        self._begin()
        self.expect(local=True)
        self.call("POST", f"/api/jobs/{rec['id']}/local/start", {})
        self.until(lambda: (self.job_view(rec["id"])["state"] not in ("queued", "running")
                            or (self.job_view(rec["id"]).get("local") or {}).get("waiting", 1) == 0
                            or (self.job_view(rec["id"]).get("local") or {}).get("gate") == "wait"), "the local model has read its part")
        if rec["chk"] is not None:
            self.formed("H6")
        if stop_after and self.job_view(rec["id"])["state"] in ("queued", "running"):
            # the job may end between that look and the Stop (its local part read): the app then says so and changes nothing
            st_, r = self.call("POST", f"/api/jobs/{rec['id']}/local/stop", {}, ok=None)
            assert st_ == 200 or (st_ == 409 and "has ended" in r.get("error", "")
                                  and self.job_view(rec["id"])["state"] not in ("queued", "running")), \
                f"POST /api/jobs/{rec['id']}/local/stop answered {st_}: {r}"
            self.until(lambda: (self.job_view(rec["id"]).get("local") or {}).get("gate") == "wait"
                       or self.job_view(rec["id"])["state"] not in ("queued", "running"), "the local gate is back at wait")
            time.sleep(0.15)
            self.calls0 = (self.cloud_calls, self.local_calls)
            self.expect()

    # -- R11: Stop -------------------------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("stop", None, 3) and bool(self.jobs))
    @rule(i=st.integers(0, 9))
    def stop(self, i):
        """R11: Stop on a job that is still running."""
        live = [r for r in self.jobs if self.job_view(r["id"])["state"] in ("queued", "running") and r["kind"] in ("check", "label")]
        if not live:
            return
        rec = live[i % len(live)]
        self._begin()
        self.expect()
        self.stop_job(rec)

    def stop_job(self, rec: dict):
        """Stop, and what it must leave: no part of a stopped check is in any view (unless only its local part waits), the
        tasks of a stopped label run that no helper holds are gone, and another job's tasks are untouched."""
        from enlens_claims import mcp_server

        chk: Chk | None = rec.get("chk")
        proj = (chk.project if chk else PROJECT)
        if self.job_view(rec["id"])["state"] not in ("queued", "running"):
            return                  # (a job that has ended is not stopped: nothing to look at)
        cut, lent = self.cutoff(), self.lent_kinds()
        own = lambda t: ((chk is not None and (t["task_id"] == f"decompose:{chk.hyp}" or any(  # noqa: E731
            t["task_id"] == f"expand:{c}" or t["task_id"].startswith(f"check:{c}") for c in self.claim_ids(chk.hyp, proj))))
            or (chk is None and rec["kind"] == "label" and t["task_id"].startswith(f"label:{rec.get('fw', CB)}:")))
        rows = self.task_rows(proj)
        others = {t["task_id"] for t in rows if self.classify(t, cut, lent) == "waiting" and not own(t)}
        batch = {c.claim: set(c.open_ids()) for c in self.claims.values()}
        self.call("POST", f"/api/jobs/{rec['id']}/cancel", {})
        self.until(lambda: self.job_view(rec["id"])["state"] not in ("queued", "running"), "the stopped job has ended", 20)
        v = self.job_view(rec["id"])
        assert v["state"] in ("cancelled", "done", "error"), v
        after = {t["task_id"]: t for t in self.task_rows(proj)}
        lost = [t for t in others if t not in after or self.classify(after[t], cut, lent) != "waiting"]
        assert not lost, f"P3 Stop on a {rec['kind']} job took other work out of the queue: {lost[:3]}"
        if chk is not None:
            chk.gone_by_stop = True
            kept = (v.get("result") or {}).get("kept") if isinstance(v.get("result"), dict) else None
            left = self.hyp_ids(proj)
            if chk.hyp in left and not kept:
                # kept on purpose: Claude's part is done and only the local part waits (not a finding)
                open_ = [t["task_id"] for t in self.task_rows(proj) if t["status"] in ("pending", "retry") and (
                    t["task_id"].startswith("check:" + chk.claims[0]) if chk.claims else False)]
                if open_ and not all(t.endswith(":local") for t in open_):
                    raise AssertionError(f"P3 Stop: the stopped check {chk.hyp} is still on the page ({self.status_of(chk.hyp, proj)}; "
                                         f"open: {open_})")
            if chk.hyp not in left:
                chk.gone = True
                [(err, res)] = self.conn([("list_checks", {"project": proj, "limit": 200})])
                assert not set(chk.claims) & {c["check_id"] for c in res["checks"]}, "P3 Stop: list_checks still names the stopped check"
                leftover = [t["task_id"] for t in self.task_rows(proj) if own(t) and t["status"] in ("pending", "retry") and t["queued"] == 1]
                assert not leftover, f"P3 Stop: the stopped check left tasks in the queue: {leftover}"
        else:
            gone = [t for t in rows if own(t) and self.classify(t, cut, lent) == "waiting"
                    and t["task_id"] in after and self.classify(after[t["task_id"]], cut, lent) == "waiting"]
            assert not gone, f"P3 Stop: the stopped label run's waiting tasks are still in the queue: {[t['task_id'] for t in gone][:3]}"
        pv = self.get("/queue/preview", proj)
        self.leaving("the queue preview (after Stop)", pv)
        if chk is not None and chk.gone:
            gone_ids = {t["task_id"] for t in pv.get("tasks", [])}
            assert not any(t == f"expand:{c}" or t.startswith(f"check:{c}") for t in gone_ids for c in chk.claims), \
                "P3 Stop: the preview still shows a task of the stopped check"
        self.touch()
        if batch and any(batch.values()):
            self.formed("H5") if chk is not None and any(c.open_ids() for c in self.claims.values()) else None

    # -- R13: the person's judgement, and the local part's two ways ----------------------------------------------------------------------------
    def restricted_items(self, chk: Chk) -> list[tuple]:
        """(part, passage, topic, claim id) of the excerpts that wait for the person or hold a local model's suggestion."""
        out = []
        page = self.page(chk.hyp, chk.project)
        for p in page["parts"]:
            topic = next(t for t in TOPICS if t in nfc(p["claim"]).lower())
            for it in p["passages"]:
                if (it.get("waiting_for_you") or it.get("suggestion") or it.get("user_verdict")) and marker_in(it["text"], topic):
                    out.append((p, it, topic, p["claim_id"]))
        return out

    def judge_item(self, chk: Chk, p: dict, it: dict, topic: str, verdict: str, place: str = "first") -> dict:
        found = marker_in(it["text"], topic, many=True)
        assert found, f"the words of {topic} are not in the excerpt {it['passage_id']}"
        words, spots = found
        start, form = spots[0 if place == "first" else -1]
        body = {"verdict": verdict}
        if verdict != "not_relevant":
            body.update(quote=it["text"][start:start + len(form)], quote_start=start)
        r = self.call("PUT", f"{self.pq(chk.project)}/claims/{p['claim_id']}/judgements/{it['passage_id']}", body)
        assert r["saved"], r
        self.touch()
        return r

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("judge", None, 3) and bool(self.live_checks()))
    @rule(i=st.integers(0, 9), verdict=st.sampled_from(("supports", "refutes", "partially_supports", "supports", "not_relevant")),
          place=st.sampled_from(("first", "last")))
    def judge(self, i, verdict, place):
        """R13: the person judges an excerpt of a restricted document (or of one the local model suggested for) themselves."""
        cands = [(c, *x) for c in self.live_checks() for x in self.restricted_items(c) if self.status_of(c.hyp) != "waiting"
                 or x[1].get("waiting_for_you")]
        if not cands:
            return
        self._begin()
        self.expect()
        chk, p, it, topic, _cid = cands[i % len(cands)]
        before = it.get("user_verdict")
        self.judge_item(chk, p, it, topic, verdict, place)
        page = self.page(chk.hyp, chk.project)
        now_ = next(x for q in page["parts"] if q["claim_id"] == p["claim_id"] for x in q["passages"] if x["passage_id"] == it["passage_id"])
        if verdict == "not_relevant":
            assert not now_.get("counted"), f"P6 an excerpt the person judged not relevant counts: {now_}"
        else:
            assert now_["user_verdict"] == verdict and now_["verdict"] == verdict and now_["counted"], \
                f"P6 the person's judgement {verdict!r} of {it['passage_id']} does not count as it stands: {now_['user_verdict']!r} {now_['verdict']!r} {now_['counted']}"
        chk.person[(p["claim_id"], it["passage_id"])] = verdict

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("local_part", None, 3) and bool(self.live_checks()))
    @rule(i=st.integers(0, 4), action=st.sampled_from(("myself", "myself", "again", "read")))
    def local_part(self, i, action):
        """R13: *Judge it myself*, *back to the local model* (what was judged stays), or *Read them now* with the local model."""
        chks = [c for c in self.live_checks() if self.page(c.hyp)["waiting_local"] or self.page(c.hyp)["waiting_for_you"]]
        if not chks:
            return
        chk = chks[i % len(chks)]
        self._begin()
        self.local_action(chk, action)

    def local_action(self, chk: Chk, action: str):
        page0 = self.page(chk.hyp, chk.project)
        if action == "myself":
            self.expect()
            self.call("POST", f"{self.pq(chk.project)}/hypotheses/{chk.hyp}/judge-local", {})
            page = self.page(chk.hyp, chk.project)
            assert page["waiting_local"] == 0, f"P6 Judge it myself left {page['waiting_local']} excerpts waiting for the local model"
            self.formed("H6") if chk.via in ("queue", "cli", "app") and page0["waiting_local"] else None
        elif action == "again":
            self.expect()
            if not self.local_chosen:
                return
            judged = {(p["claim_id"], it["passage_id"]): it.get("user_verdict") for p in page0["parts"] for it in p["passages"]
                      if it.get("user_verdict")}
            st_, r = self.call("POST", f"{self.pq(chk.project)}/hypotheses/{chk.hyp}/local-again", {}, ok=None)
            if st_ != 200:
                return
            page = self.page(chk.hyp, chk.project)
            now_ = {(p["claim_id"], it["passage_id"]): it.get("user_verdict") for p in page["parts"] for it in p["passages"]
                    if it.get("user_verdict")}
            assert now_ == judged, f"P6 back to the local model changed what the person judged: {judged} -> {now_}"
        else:
            if not self.local_chosen or not page0["waiting_local"]:
                return
            self.expect(local=True)
            r = self.call("POST", f"{self.pq(chk.project)}/hypotheses/{chk.hyp}/read-local", {})
            self.until(lambda: self.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the local model has read the excerpts")
            self.formed("H6")
        self.touch()

    # -- R17: a check in a chat -----------------------------------------------------------------------------------------------------------------
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("chat_check", None, 4) and self.afford("chat"))
    @rule(topic=st.sampled_from(TOPICS), more=st.booleans())
    def chat_check(self, topic, more):
        """R17: a check made in a Claude chat through the connector (`start_check`, `submit_grades`, one in three
        `more_passages`): what it is shown is scanned, and its restricted-passage count is the page's."""
        self._begin()
        self.spend("chat")
        self.expect()
        self.do_chat(topic, more)

    def do_chat(self, topic: str, more: bool = False, project: str | None = None) -> str | None:
        project = project or PROJECT
        before = self.hyp_ids(project)
        claim = claim_text(topic, "S")
        err, start, done = connector_check(project, claim)
        self.leaving("start_check", start if not err else start, listing=False)
        if done is not None:
            self.leaving("submit_grades", done)
        assert not err, start
        self.touch()
        new = self.hyp_ids(project) - before
        assert len(new) == 1, f"one new check expected, found {new}"
        hyp = next(iter(new))
        if project == PROJECT:
            chk = Chk(hyp, claim, topic, 1, "chat", "", False, project)
            chk.claims = self.claim_ids(hyp, project)
            self.checks.append(chk)
        page = self.page(hyp, project)
        n = sum(r_["passages"] for p in page["parts"] for rd in p["rounds_info"] for r_ in rd["parts"] if r_["read_by"] in ("you", "waiting") or r_["task_id"].endswith((":local", ":person")))
        if "restricted_passages" in start:
            assert start["restricted_passages"] == n, f"P1c start_check says {start['restricted_passages']} restricted passages, the page's :local and :person parts hold {n}"
        if more and start.get("passages"):
            [(err2, res)] = self.conn([("more_passages", {"check_id": start["check_id"], "passages": 5})], listing=False)
            assert not err2, res
        return hyp

    # -- the twin: the same work by another route (M2) ---------------------------------------------------------------------------------------------
    def make_twin(self) -> str:
        """A copy of the project (documents, their settings, the codebook: no tasks, no answers) with nothing kept from earlier
        answers, so that the other route has to ask again."""
        from enlens_claims import evaluation

        self.twin_n += 1
        name = f"Twin {self.twin_n}"
        evaluation._copy(self.ws(), name)
        with self.ws(name).connect() as cx:
            cx.execute("DELETE FROM ai_cache")
        from enlens_claims import taskqueue

        taskqueue.set_order(self.ws(name), "", "reset")      # (a Hold of the project is not the copy's: the two routes are compared)
        self.twins.append(name)
        QueueJourney.twins_made += 1
        return name

    def forget_answers(self):
        """Nothing kept from earlier answers in the project itself: a helper's batch is really handed out and answered (a
        question answered before is answered from the kept answer when its task is handed out)."""
        self.forgot = len(self.checks)
        with self.ws().connect() as cx:
            cx.execute("DELETE FROM ai_cache")

    def drop_twin(self, name: str):
        from enlens_claims import home, taskqueue

        ws = self.ws(name)
        for r in [r for r in self.jobs if r.get("project") == name]:
            if self.job_view(r["id"])["state"] in ("queued", "running"):
                self.call("POST", f"/api/jobs/{r['id']}/cancel", {})
                self.until(lambda: self.job_view(r["id"])["state"] not in ("queued", "running"), "the twin's job has ended", 15)
        assert taskqueue.remove_copy(ws), f"the twin {name!r} could not be removed"
        self.twins.remove(name)
        self.jobs = [r for r in self.jobs if r.get("project") != name]
        [(err, res)] = self.conn([("list_projects", {})])
        assert name not in {r["project"] for r in res["projects"]}, f"the connector still lists the removed twin {name!r}"
        assert name not in home.list_projects()

    def drain(self, project: str, n: int = BATCH, desc: bool = False, half: bool = False):
        """The helper answers everything waiting in `project` (a twin has no claims of the machine's own)."""
        guard = 0
        end = time.time() + 40
        while guard < 60:
            guard += 1
            assert time.time() < end, "the helper never finished the twin's queue"
            got = self.take_batch("T", None, n, project=project)
            if got.get("claim"):
                c = Claim(got["claim"], got["kind"], [t["task_id"] for t in got["tasks"]], "T", self.second, "direct")
                answers = self.compose(c.ids, "reverse" if desc else "all", project)
                if half:
                    answers = answers[:max(1, len(answers) // 2)]
                self.submit(c, answers=answers)
                if half:
                    from enlens_claims import mcp_server

                    mcp_server.queue_release(c.claim)
                continue
            if all(self.job_idle(r) for r in self.jobs if r.get("project", PROJECT) == project):
                time.sleep(0.05)
                if all(self.job_idle(r) for r in self.jobs if r.get("project", PROJECT) == project):
                    break
            else:
                time.sleep(0.04)

    def finish_local(self, chk: Chk, how: str):
        """The local parts of a check by the same way in both projects: the local model's own Start and *Agree* with each
        suggestion, or *Judge it myself* and the grader's verdict. The excerpts that wait for the person (No AI) are
        judged with the grader's verdict in both."""
        proj = chk.project
        rec = next((r for r in self.jobs if r.get("chk") is chk), None)
        page = self.page(chk.hyp, proj)
        if page["waiting_local"]:
            if how == "agree" and self.local_chosen:
                self.expect(local=True)
                jid = chk.job
                if rec is not None and self.job_view(jid)["state"] in ("queued", "running"):
                    self.call("POST", f"/api/jobs/{jid}/local/start", {})
                    self.until(lambda: self.job_view(jid)["state"] not in ("queued", "running")
                               or (self.job_view(jid).get("local") or {}).get("waiting", 1) == 0, "the local model has read")
                else:
                    r = self.call("POST", f"{self.pq(proj)}/hypotheses/{chk.hyp}/read-local", {})
                    self.until(lambda: self.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "read locally")
                self.expect()
            else:
                self.call("POST", f"{self.pq(proj)}/hypotheses/{chk.hyp}/judge-local", {})
        self.touch()
        page = self.page(chk.hyp, proj)
        for p in page["parts"]:
            topic = next(t for t in TOPICS if t in nfc(p["claim"]).lower())
            for it in p["passages"]:
                if it.get("user_verdict") or not (it.get("waiting_for_you") or it.get("suggestion")):
                    continue
                g = Grader().complete("check", "", "", "", {"claim": p["claim"], "passages": [{"text": it["text"]}]})
                ev = json.loads(g)["evidence"]
                if how == "agree" and it.get("suggestion"):
                    lean = it["suggestion"].get("lean")
                    if lean and ev:
                        self.judge_item(chk, p, it, topic, lean)
                elif ev:
                    self.judge_item(chk, p, it, topic, ev[0]["verdict"])
                elif it.get("suggestion") is None:
                    pass

    def run_route(self, project: str, topic: str, parts: int, route: str, how: str) -> Chk:
        """One check completed by one route: "app", "queue" (all at once, ascending), "queue1" (one task a batch, descending), "split"
        (the queue's half, the app's backend the rest) or "chat" (one claim, cloud parts)."""
        if route == "chat":
            hyp = self.do_chat(topic, False, project)
            chk = Chk(hyp, claim_text(topic, "S"), topic, 1, "chat", "", False, project)
            chk.claims = self.claim_ids(hyp, project)
            return chk
        via = "app" if route == "app" else "queue"
        chk = self.start_check(topic, parts, False, via, project=project)
        if route == "queue":
            self.drain(project, BATCH, False)
        elif route == "queue1":
            self.drain(project, 1, True)
        elif route == "split":
            self.drain(project, BATCH, False, half=True)
            self.set_route("app")
            r = self.call("POST", self.pq(project) + "/queue/run", {})
            self.expect(cloud=True)
            self.until(lambda: self.job_view(r["job"]["id"])["state"] not in ("queued", "running"), "the app's backend has answered the rest")
            self.expect()
            self.set_route("queue")
            self.drain(project, BATCH, False)
        else:
            self.expect(cloud=True)
        self.touch()
        return chk

    def same_work(self, chk_a: Chk, chk_b: Chk):
        """P2: the same answers by two routes give the same results (status, status at any confidence, every part, every
        excerpt: passage, verdict, counted, quote in NFC, who judged it), in the two projects."""
        a = self.same_check_views(chk_a)
        b = self.same_check_views(chk_b)
        assert a == b, (f"P2 the same work by two routes ({chk_a.via}/{chk_b.via}) gives other results:\n  {chk_a.project}: {a}\n"
                        f"  {chk_b.project}: {b}")

    ROUTES = ("app", "queue", "queue1", "split", "chat")

    def do_twin(self, topic, parts, x, y, how):
        """M2: a copy of the project is made; the same check is made on the project by route X and on the copy by route Y, the
        local parts in both by the same way, and the two results are compared (P2). The copy is removed again."""
        self._begin()
        self.spend("twin")
        if x == y:
            y = self.ROUTES[(self.ROUTES.index(x) + 1) % len(self.ROUTES)]
        if "chat" in (x, y):
            parts = 1
        name = self.make_twin()
        self.expect(cloud=True, local=True)
        self.sub("twin_x")
        a = self.run_route(PROJECT, topic, parts, x, how)
        self.checks.append(a)
        self.finish_local(a, how)
        self.sub("twin_y")
        b = self.run_route(name, topic, parts, y, how)
        self.finish_local(b, how)
        self.settle_project(name)
        self.settle_project(PROJECT)
        self.same_work(a, b)
        self.formed("H8") if (x, y) not in (("queue", "queue"),) else None
        self.drop_twin(name)
        self.touch()

    def settle_project(self, project: str):
        end = time.time() + 25
        recs = [r for r in self.jobs if r.get("project", PROJECT) == project]
        while time.time() < end:
            if all(self.job_idle(r) for r in recs):
                return
            time.sleep(0.04)

    # -- the other macros ------------------------------------------------------------------------------------------------------------------------
    def do_m3_stop(self, topic, late):
        """M3: Stop with a batch out: a check by queue, a helper's batch, Stop, the late submit of that batch, then the same
        check again and everything answered: it equals a twin made before, which ran without the stop (P2, P3 Stop)."""
        self._begin()
        self.spend("twin")
        self.expect()
        self.forget_answers()
        name = self.make_twin()
        ref = self.run_route(name, topic, 1, "queue", "myself")
        self.finish_local(ref, "myself")
        self.settle_project(name)
        self.sub("m3_check")
        first = self.start_check(topic, 1, False, "queue")
        self.checks.append(first)
        got = self.take_batch("A", None, BATCH)
        c = self.claims.get(got.get("claim", ""))
        rec = next(r for r in self.jobs if r.get("chk") is first)
        self.sub("m3_stop")
        self.stop_job(rec)
        if c is not None:
            self.sub("m3_late")
            res = self.submit(c, "all", answers=self.compose(c.open_ids(), "all")) if late else None
            if res is not None and first.gone:
                mine = [t["task_id"] for t in res["results"] if any(
                    t["task_id"] == f"expand:{x}" or t["task_id"].startswith(f"check:{x}") for x in first.claims)]
                assert not any(r["stored"] for r in res["results"] if r["task_id"] in mine), \
                    f"P3 Stop: a late submit stored answers for a check that was stopped and removed: {res}"
        self.sub("m3_again")
        second = self.start_check(topic, 1, False, "queue")
        self.checks.append(second)
        self.do_take_all("A", BATCH, False, False)
        self.finish_local(second, "myself")
        self.settle_project(PROJECT)
        self.same_work(second, ref)
        self.formed("H5")
        self.drop_twin(name)
        self.touch()

    def do_m4_flip(self, topic, via, taken, to, back):
        """M4: a document turns local or none while a check by queue waits for it (a batch taken or not): the views, a take,
        everything answered; half the time it turns back to cloud and everything is answered again."""
        self._begin()
        self.spend("check")
        self.expect()
        self.forget_answers()
        if self.level["e"] != "cloud":
            self.change_access("e", "cloud")
        chk = self.start_check(topic, 1, False, via)
        self.checks.append(chk)
        if taken:
            self.sub("m4_take")
            self.take_batch("A", None, BATCH)
        self.sub("m4_flip")
        self.change_access("e", to)
        self.sub("m4_all")
        self.do_take_all("B", BATCH, False, False)
        if back:
            self.sub("m4_back")
            self.change_access("e", "cloud")
            self.do_take_all("A", BATCH, True, False)

    def do_m5_refused(self, topic, twice):
        """M5: an answer refused, then right: nothing changed by the refused one (P3), and an answer refused twice goes to the
        stronger model, which the next take is handed."""
        self._begin()
        self.spend("check")
        self.expect()
        self.forget_answers()
        chk = self.start_check(topic, 1, False, "queue")
        self.checks.append(chk)
        got = self.take_batch("A", "check", BATCH)
        if not got.get("claim"):
            return
        c = self.claims[got["claim"]]
        self.sub("m5_refuse")
        self.answer_claim(c, "spoiled")
        if twice:
            self.sub("m5_refuse2")
            self.answer_claim(c, "spoiled")
            stronger = getattr(c, "stronger", set())
            if stronger:
                got2 = self.take_batch("B", "check", BATCH)
                assert got2.get("claim") and set(stronger) <= {t["task_id"] for t in got2["tasks"]}, \
                    f"P3 a task refused twice was not handed again to the stronger model: {got2.get('note')}"
                assert got2["model"] != got["model"], f"P3 the stronger model's batch names the same model {got2['model']!r}"
                c2 = self.claims[got2["claim"]]
                self.sub("m5_right")
                self.answer_claim(c2, "all")
        self.sub("m5_right")
        self.answer_claim(c, "all") if c.open_ids() else None
        self.do_take_all("A", BATCH, False, False)

    def do_m6_two_helpers(self, topic, lapse):
        """M6: two helpers: A takes three, B takes three, A gives its batch back, B answers, B takes again and is handed A's
        tasks, and A's stale claim submits (one time in two after a lapse): nothing of A's late answer is stored."""
        self._begin()
        self.spend("check")
        self.expect()
        self.forget_answers()
        chk = self.start_check(topic, 1, True, "queue")
        self.checks.append(chk)
        a = self.take_batch("A", None, 3)
        b = self.take_batch("B", None, 3)
        if not a.get("claim"):
            return
        ca = self.claims[a["claim"]]
        self.sub("m6_release")
        self.release(ca)
        for tid in ca.ids:
            self.pending_back[tid] = "A"
        if b.get("claim"):
            self.sub("m6_b_answers")
            self.answer_claim(self.claims[b["claim"]], "all")
        self.sub("m6_b_again")
        b2 = self.take_batch("B", None, 3)
        if b2.get("claim"):
            cb2 = self.claims[b2["claim"]]
            self.note_released(cb2)
            if lapse:
                self.second += 31 * 60
                ca.lapsed = True
            self.sub("m6_stale")
            held_by_b = [t for t in ca.ids if t in cb2.ids]
            stale = self.compose(ca.ids, "all")
            res = self.submit(ca, answers=stale)
            for r in res["results"]:
                if r["task_id"] in held_by_b:
                    assert not r["stored"], f"P3 the stale claim of A stored an answer for {r['task_id']}, which B holds now: {r}"
            self.answer_claim(cb2, "all") if cb2.open_ids() else None
        self.do_take_all("B", BATCH, False, False)

    def do_m7_local_split(self, how):
        """M7: a local model chosen, a check by queue on kelp (cloud and restricted excerpts): the helpers answer their part,
        then the local model's own Start and *Agree* (or *Judge it myself*)."""
        self._begin()
        self.spend("check")
        self.set_route("queue")
        self.set_local(True)
        self.expect()
        chk = self.start_check("kelp", 1, False, "queue")
        self.checks.append(chk)
        self.sub("m7_take_all")
        self.do_take_all("A", BATCH, False, False)
        self.sub("m7_local")
        self.expect(local=True)
        self.finish_local(chk, how)
        self.settle()
        self.formed("H6")

    def do_cafe(self, via, verdict):
        """H7: the café check (its only evidence is in a document only a local AI may read) is judged by the person, then
        get_check and search_corpus say the same as the page."""
        self._begin()
        self.spend("check")
        self.expect(cloud=(via == "app"))
        chk = self.start_check("café", 1, False, via)
        self.checks.append(chk)
        if via == "queue":
            self.sub("cafe_take_all")
            self.do_take_all("A", BATCH, False, False)
        self.sub("cafe_judge")
        for p, it, topic, _cid in self.restricted_items(chk):
            if it["doc_id"] == self.doc.get("f") and not it.get("user_verdict"):
                self.judge_item(chk, p, it, topic, verdict)
                chk.person[(p["claim_id"], it["passage_id"])] = verdict
        self.settle()
        page = self.page(chk.hyp)
        # (a local part that still waits for the local model's Start leaves the check waiting: nothing to say yet)
        if self.level["f"] != "cloud" and self.level.get("f") and not page["waiting_local"] and not any(i.get("waiting_for_you") for p in page["parts"] for i in p["passages"]
                                                                          if i["doc_id"] == self.doc["f"]):
            want = {"supports": "supported", "refutes": "contradicted", "partially_supports": "partially_supported"}[verdict]
            counted = [i for p in page["parts"] for i in p["passages"] if i.get("counted")]
            if all(self.level.get(self.letter.get(i["doc_id"], ""), "cloud") != "cloud" for i in counted) and counted:
                assert page["status"] == want, f"P6 the person's only counted judgement was {verdict!r}, the page says {page['status']!r}"
        self.same_check_views(chk)
        if any(it.get("ai_verdict") and self.level.get(self.letter.get(it["doc_id"], ""), "cloud") == "cloud"
               for p_ in self.page(chk.hyp)["parts"] for it in p_["passages"]) or via == "app":
            self.formed("H6")     # (Claude read its excerpts, the person judged the restricted ones: one check, two readers)
        self.read_tool("search_corpus", 0, "cafe")
        self.read_tool("search_corpus", 0, "zqxbf")
        self.formed("H7")

    MACRO_ARGS = dict(which=st.integers(0, 6), topic=st.sampled_from(("kelp", "gull")), flag=st.booleans(),
                      how=st.sampled_from(("agree", "myself")), x=st.sampled_from(ROUTES), y=st.sampled_from(ROUTES),
                      to=st.sampled_from(("local", "none")), via=st.sampled_from(("queue", "cli", "app")),
                      verdict=st.sampled_from(("supports", "refutes", "partially_supports")))

    def run_macro(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the planned macros (M2 to M7, H7, R6b, R2b): the ones whose input shape is still to be formed in this example
        first, then any, as often as the sizes allow; while three or more shapes are still to be formed, two of them in one step
        (examples are short: Hypothesis draws about ten steps). A step that finds none left does nothing."""
        for turn in range(2):
            avail = [m for m in self.MACROS if self.macro_ok(*m)]
            missing = [m for m in avail if m[1] not in self.shapes]
            pool = missing or avail
            if not pool or (turn and len(missing) < 2):
                return
            name = pool[(which + turn * 3) % len(pool)][0]
            if self.held_kinds():   # (a macro compares routes, or drains the queue: a kind on Hold would only stop it; R12 is its own rule)
                from enlens_claims import taskqueue

                taskqueue.set_order(self.ws(), "", "reset")
            self.dispatch_macro(name, topic, flag, how, x, y, to, via, verdict)

    def dispatch_macro(self, name, topic, flag, how, x, y, to, via, verdict):
        if name == "do_twin":
            self.do_twin(topic if flag else "café", 2 if how == "agree" and flag else 1, x, y, how)
        elif name == "do_m3_stop":
            self.do_m3_stop(topic, flag)
        elif name == "do_m4_flip":
            self.do_m4_flip(topic, "cli" if via == "cli" else "queue", flag, to, how == "agree")
        elif name == "do_m5_refused":
            self.do_m5_refused(topic, flag)
        elif name == "do_m6_two_helpers":
            self.do_m6_two_helpers(topic, flag)
        elif name == "do_m7_local_split":
            self.do_m7_local_split(how)
        elif name == "do_label_twin":
            self.do_label_twin(flag)
        elif name == "do_foreign":
            self.do_foreign(topic, flag)
        elif name == "do_second_line":
            self.do_second_line(topic, flag)
        elif name == "do_split":
            self.do_split(topic, flag)
        else:
            self.do_cafe("app" if via == "app" else "queue", verdict)

    @rule(**MACRO_ARGS)
    def macro_a(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_b(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_c(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_d(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_e(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_f(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_g(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_h(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("repeat_check", 2, 4) and self.afford("check")
                  and len(self.live_checks()) < self.MAX_CHECKS)
    @rule(i=st.integers(0, 9))
    def repeat_check(self, i):
        """P2 inside one project: the same check made again by the app, answered from the kept answers, says the same."""
        cands = []
        for c in self.live_checks():
            if c.via == "chat" or c.expand or c.affected or c.levels_then != self.level or c.local_then != self.local_chosen:
                continue
            if self.status_of(c.hyp) in ("waiting", None):
                continue
            canon = self.canon_page(self.page(c.hyp))
            if all(it[4] in ("ai", "wait-you", "none") for p_ in canon["parts"] for it in p_["items"]):
                cands.append((c, canon))
        if not cands:
            return
        c, canon = cands[i % len(cands)]
        self._begin()
        self.spend("check")
        self.expect(cloud=True)
        new = self.start_check(c.topic, c.parts, False, "app")
        self.checks.append(new)
        self.touch()
        if (self.job_view(new.job).get("local") or {}).get("waiting", 0) > 0:
            # The first check's local part was read after its own Start (its suggestions wait for the person), so the
            # repeat's own `:local` part waits for its own Start too (R10, P4: no model without its own Start). The model
            # presses that Start, then the part is answered from the kept answers, with no new local model call.
            # (A check from before `forget_answers` has no kept answers any more: the local model is asked again.)
            n0 = self.local_calls
            self.allow["local"] = True
            self.call("POST", f"/api/jobs/{new.job}/local/start", {})
            self.until(lambda: self.job_view(new.job)["state"] not in ("queued", "running"), "the repeat's local part is read")
            assert self.local_calls == n0 or c in self.checks[:self.forgot], "P2 the repeat's local part was not answered from the kept answers"
        again = self.canon_page(self.page(new.hyp))
        assert again == canon, f"P2 the same check made again (kept answers) says another thing:\n  first {canon}\n  again {again}"

    def profile_items(self, project: str, x: str) -> list:
        out = []
        prof = self.get(f"/documents/{self.doc[x]}/profile?framework={CB}", project)
        for c in prof["codes"]:
            for it in c["items"]:
                out.append((c["code"], it["source"], bool(it["provisional"]), it.get("decision") or "", it.get("relevance") or "",
                            nfc(it.get("quote") or ""), it["passage_id"]))
        return sorted(out)

    @rule(**MACRO_ARGS)
    def macro_i(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_j(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_k(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_l(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_m(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_n(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    # -- R6b: a helper acts on what is not its own ---------------------------------------------------------------------------------
    def world_sig(self) -> tuple:
        """Everything a refused act must leave as it was: every task row, what has been stored, the books, and every check's page."""
        rows = sorted((repr(sorted(t.items())) for t in self.task_rows()))
        counts = tuple(self.sql(f"SELECT COUNT(*) FROM {t}")[0][0] for t in ("results", "verifications", "judgements", "ai_sent"))
        books = {k: dict(v) for k, v in self.books().items()}
        pages = {c.hyp: self.canon_page(self.page(c.hyp)) for c in self.live_checks()}
        return (rows, counts, books, pages)

    def do_foreign(self, topic, flag, checks: int = 3):
        """R6b: a helper sends answers for tasks that are not in its claim (another helper's, nobody's, one already answered), and
        for a claim that never existed; it also asks for a kind that does not exist and gives back a claim that never existed.
        Every one is refused, and the tasks, what is stored, the books and every result are as they were."""
        from enlens_claims import mcp_server

        self._begin()
        self.spend("check")
        self.expect()
        self.forget_answers()
        for t in (topic, "gull" if topic == "kelp" else "kelp", topic)[:checks]:
            self.checks.append(self.start_check(t, 1, False, "queue"))
        a = self.take_batch("A", "check", 1)
        b = self.take_batch("B", "check", 1)
        if not (a.get("claim") and b.get("claim")):
            return
        ca, cb = self.claims[a["claim"]], self.claims[b["claim"]]
        t_a, t_b = ca.ids[0], cb.ids[0]
        self.sub("foreign_own")
        self.answer_claim(cb, "garbage")               # B's first answer is no JSON: refused, nothing changes (and B's task stays its own)
        self.answer_claim(cb, "all")                   # B's own right answer is stored: its task is answered now
        waiting = self.waiting_ids(kind="check")
        cases = [("another helper's claim", t_a), ("a task already answered", t_b)] + (
            [("a task in no claim", waiting[0])] if waiting else [])
        self.sub("foreign_submit")
        before = self.world_sig()
        for why, tid in cases:
            answers = [{"task_id": tid, "answer": self.answer_obj("check", self.payload_of(tid))}]
            if flag:
                [(err, res)] = connector([("submit_answers", {"claim": cb.claim, "answers": answers})])
                assert not err, res
            else:
                res = mcp_server.queue_submit(cb.claim, answers)
            self.leaving("submit_answers (a task that is not the claim's)", res)
            r = res["results"][0]
            assert not r["stored"] and r["problems"] and res["stored"] == 0, f"P3 an answer for {why} ({tid}) was not refused: {res}"
            assert self.world_sig() == before, f"P3 an answer for {why} ({tid}) changed the books or a result"
        # a claim that never existed, a kind that does not exist: an error in words, and nothing changes
        answers = [{"task_id": t_a, "answer": self.answer_obj("check", self.payload_of(t_a))}]
        for what, call, args in (("submit", "submit_answers", {"claim": "qnever000000", "answers": answers}),
                                 ("release", "release", {"claim": "qnever000000"}),
                                 ("next_tasks", "next_tasks", {"project": PROJECT, "kind": "nonsense"})):
            [(err, res)] = connector([(call, args)])
            self.leaving(f"{what} (an error)", res)
            assert err and isinstance(res, str) and res, f"P3 {what} for a claim or kind that never existed was not an error: {res}"
        for fn, args in ((mcp_server.queue_submit, ("qnever000000", answers)), (mcp_server.queue_release, ("qnever000000",)),
                         (mcp_server.queue_next_tasks, (PROJECT, "nonsense", None, None, "A"))):
            try:
                got = fn(*args)
            except (ValueError, KeyError):
                continue
            raise AssertionError(f"P3 {fn.__name__} for a claim or kind that never existed answered {got}")
        assert self.world_sig() == before, "P3 an act on a claim or kind that never existed changed the books or a result"
        self.formed("H9")

    # -- R2b: a task's standing changes without the access route touching its row ---------------------------------------------------------
    def do_second_line(self, topic, flag):
        """R2b: a task that waits as readable by Claude is no longer readable when its batch leaves, and the door (`next_tasks`:
        `access.recheck` as the text leaves) keeps it back: a cap reached by another read of the document (`flag` False), or a
        provider's allowance withdrawn (`flag` True: the document allows OpenAI only, for Claude Code it is as local)."""
        self._begin()
        self.spend("check")
        self.expect()
        x = next((k for k in ("a", "b", "e") if self.level[k] == "cloud"), None)
        if x is None:
            self.change_access("e", "cloud")
            x = "e"
        self.forget_answers()
        if flag:
            self.second_line_allowance(x, topic)
            self.second_line_codex(x, topic)
        else:
            self.second_line_cap(x, topic)

    def doc_row(self, x: str) -> dict:
        return next(r for r in self.get("/documents")["documents"] if r["doc_id"] == self.doc[x])

    def passages_of(self, tid: str, x: str) -> set[str]:
        return {p["passage_id"] for p in (self.payload_of(tid) or {}).get("passages", []) if p.get("doc_id") == self.doc[x]}

    def second_line_cap(self, x: str, topic: str):
        d = self.doc[x]
        chk = self.start_check(topic, 1, False, "queue")
        chk.affected = True               # (its standing is changed under it: not a check to repeat)
        self.checks.append(chk)
        main = f"check:{chk.claims[0]}"
        row = self.doc_row(x)
        if row["sent"] >= 0.99 or not self.passages_of(main, x):
            return
        cap = int(row["sent"] * 100) + 1
        self.sub("cap_set")
        self.call("PUT", self.pq() + "/documents/ai-access", {"doc_ids": [d], "budget": cap})
        row = self.doc_row(x)
        assert row["budget"] == cap and not row["budget_reached"], f"A the page says the cap of {x!r} is {row['budget']} and reached: {row['budget_reached']}"
        task = next(t for t in self.task_rows() if t["task_id"] == main)
        assert task["queued"] == 1 and task["access"] == "cloud", f"P5 a cap not reached took {main} out of the queue: {task}"
        # other reads of the document send other passages (the ones of its coding sentences), which no task of the check holds
        code = next(w[5] for w in WORLD if w[0] == x)
        for word in (CODES[code][3], CODES[(code + 2) % 5][3]):
            self.sub("cap_read")
            self.read_tool("search_corpus", 0, word)
            if self.doc_row(x)["budget_reached"]:
                break
        before = self.ledger_of(x)
        fresh = self.passages_of(main, x) - before
        if self.doc_row(x)["budget_reached"] and fresh:
            self.formed("H10")
            self.sub("cap_take")
            got = self.take_batch("A", None, BATCH)
            for t in got.get("tasks", []):
                new = self.passages_of(t["task_id"], x) - before
                assert not new, f"P1 FOUND: the cap of {x!r} was reached, and a task with the unsent passages {sorted(new)} was handed out"
            # it left the queue; the job that follows the queue may have put it back since, without this document's excerpts
            row_ = next(t for t in self.task_rows() if t["task_id"] == main)
            left = row_["queued"] == 0 and row_["access"] != "cloud"
            assert (left or not self.passages_of(main, x) - before) and not row_["claimed_by"], \
                f"P5 the task {main} with unsent passages of {x!r} (cap reached) did not leave the queue: {row_}"
            assert self.ledger_of(x) <= before, f"P1b the ledger of {x!r} gained rows after its cap was reached"
            pv = self.get("/queue/preview")
            self.leaving("the queue preview (cap reached)", pv)
            assert not any(self.passages_of(t["task_id"], x) - before for t in pv.get("tasks", [])), "P1 the preview shows unsent passages of a capped document"
            if got.get("claim"):
                self.release(self.claims[got["claim"]])
            self.queue_page()           # the page moves the check on: its part is for the person now
            queued_ = [t for t in self.task_rows() if t["kind"] == "check" and t["queued"] == 1 and t["status"] in ("pending", "retry")
                       and t["task_id"].startswith(main)]
            assert not any(self.passages_of(t["task_id"], x) - before for t in queued_), f"P5 a queued part of {main} still holds unsent passages of {x!r}"
            # (QR2-2: the other documents' excerpts stay with Claude Code, so the check waits only while some of them is queued)
            assert queued_ or self.status_of(chk.hyp) != "waiting", f"P3 every check settles: {chk.hyp} still waits after its part was kept back by a cap"
        self.sub("cap_clear")
        self.call("PUT", self.pq() + "/documents/ai-access", {"doc_ids": [d], "budget": ""})
        self.touch()

    def second_line_allowance(self, x: str, topic: str):
        d = self.doc[x]
        chk = self.start_check(topic, 1, False, "queue")
        chk.affected = True
        self.checks.append(chk)
        main = f"check:{chk.claims[0]}"
        if not self.passages_of(main, x):
            return
        was = next(t for t in self.task_rows() if t["task_id"] == main)["status"]   # (the same-work rule may give back a running check whose task is answered)
        before = self.ledger_of(x)
        self.sub("allow_withdrawn")
        self.call("PUT", self.pq() + "/documents/ai-access", {"doc_ids": [d], "providers": ["openai"]})
        self.level[x] = "local"           # for Claude Code and the connector it is as Only a local AI now
        try:
            for t in self.task_rows():
                if t["queued"] == 1 and (t["access"] or "cloud") == "cloud" and t["status"] in ("pending", "retry"):
                    assert d not in self.doc_ids_in(self.payload_of(t["task_id"]) or {}), \
                        f"P5 {t['task_id']} still waits in the queue with the text of {x!r}, which Claude may not read now"
            [(err, res)] = self.conn([("list_documents", {"project": PROJECT})])
            assert next(r for r in res["documents"] if r["id"] == d)["ai_access"] == "local", "P5 the connector still shows the document as readable"
            self.formed("H10")
            got = self.take_batch("A", None, BATCH)
            assert not any(d in self.doc_ids_in(self.payload_of(t["task_id"]) or {}) for t in got.get("tasks", [])), \
                f"P1 FOUND: a task with the text of {x!r} was handed out after its providers were set to OpenAI only"
            pv = self.get("/queue/preview")
            self.leaving("the queue preview (allowance withdrawn)", pv)
            assert self.ledger_of(x) <= before, f"P1b the ledger of {x!r} gained rows after its allowance was withdrawn"
            if got.get("claim"):
                self.release(self.claims[got["claim"]])
            self.queue_page()
            assert self.status_of(chk.hyp) == "waiting", "P3 a part held for a provider's allowance was given to the person (it waits for the allowance)"
        finally:
            self.sub("allow_back")
            self.call("PUT", self.pq() + "/documents/ai-access", {"doc_ids": [d], "providers": None})
            self.level[x] = "cloud"
        self.queue_page()
        task = next(t for t in self.task_rows() if t["task_id"] == main)
        assert task["queued"] == 1 and task["access"] == "cloud" and task["status"] == was, \
            f"P3 the allowance given back did not put {main} back in the queue as it was ({was}): {task}"
        self.touch()

    def second_line_codex(self, x: str, topic: str):
        """The allowance a person gave to another company, while Codex answers the queue: the check waits, labelled readable (for
        OpenAI), and a Claude Code helper takes: `next_tasks` works the setting out again for Claude and keeps the task where it is."""
        d = self.doc[x]
        self.sub("route_codex")
        self.call("PUT", "/api/settings", {"backend": "codex", "allow_codex": True})
        try:
            self.call("PUT", self.pq() + "/documents/ai-access", {"doc_ids": [d], "providers": ["openai"]})
            self.level[x] = "local"           # for Claude Code and the connector it is as Only a local AI
            before_h = self.hyp_ids()
            text = claim_text(topic, "S")
            self.cli(PROJECT, "prepare", "check", text, "--k", "15", "--per-doc", "5", "--no-expand")   # waits in Codex's queue
            hyp = next(iter(self.hyp_ids() - before_h))
            chk = Chk(hyp, text, topic, 1, "cli", None, False, PROJECT)
            chk.levels_then, chk.local_then = dict(self.level), self.local_chosen
            chk.claims = self.claim_ids(hyp)
            chk.affected = True
            self.checks.append(chk)
            main = f"check:{chk.claims[0]}"
            task = next(t for t in self.task_rows() if t["task_id"] == main)
            if not self.passages_of(main, x) or task["queued"] != 1:
                return
            self.formed("H10")
            before = self.ledger_of(x)
            self.sub("codex_take")
            got = self.take_batch("A", None, BATCH)
            assert not any(self.passages_of(t["task_id"], x) for t in got.get("tasks", [])), \
                f"P1 FOUND: a Claude Code helper was handed text of {x!r}, which allows OpenAI only, from Codex's queue"
            task = next(t for t in self.task_rows() if t["task_id"] == main)
            assert task["queued"] == 1 and task["access"] == "cloud" and not task["claimed_by"], \
                f"P3 the task {main} that Claude may not read did not stay in Codex's queue: {task}"
            assert self.ledger_of(x) <= before, f"P1b the ledger of {x!r} gained rows from a take that handed none of it"
            if got.get("claim"):
                self.release(self.claims[got["claim"]])
        finally:
            self.sub("route_claude_back")
            self.call("PUT", self.pq() + "/documents/ai-access", {"doc_ids": [d], "providers": None})
            self.call("PUT", "/api/settings", {"backend": "claude_code"})
            self.level[x] = "cloud"
            self.route = "queue"
            self.touch()

    @rule(**MACRO_ARGS)
    def macro_o(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_p(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_q(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_r(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_s(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_t(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_u(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_v(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_w(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_x(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_aa(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ab(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ac(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ad(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ae(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_af(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ag(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ah(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ai(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_aj(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ak(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_al(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_am(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_an(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ao(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ap(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_aq(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ar(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_as_(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_at(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_au(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_av(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_aw(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    @rule(**MACRO_ARGS)
    def macro_ax(self, which, topic, flag, how, x, y, to, via, verdict):
        """One of the macros (see `run_macro`)."""
        self.run_macro(which, topic, flag, how, x, y, to, via, verdict)

    def do_split(self, topic, flag):
        """R2c: one check by queue whose queued part holds excerpts of three cloud documents (a, b, e) and, then, one turns
        local (`flag`, with a local model chosen) or none. Only its excerpts leave the part: to the `:local` part (never queued;
        it waits for the local model's own Start) or to the person; the part, back in the queue, holds the others, and the batch
        that leaves next holds nothing else (P1 scans it); a second document's change moves only its own excerpts (QR2-2), and when the last cloud document turns none the rest goes to the person."""
        self._begin()
        self.spend("check")
        self.expect()
        self.forget_answers()
        was_local = self.local_chosen
        self.set_route("queue")
        self.set_local(bool(flag))
        for x in "abe":
            if self.level[x] != "cloud":
                self.change_access(x, "cloud", probe=False)
        chk = self.start_check(topic, 1, False, "queue", doc_ids=[self.doc[x] for x in "abe"])
        self.checks.append(chk)
        chk.affected = True
        base = f"check:{chk.claims[0]}"
        docs = {p["doc_id"] for p in (self.payload_of(base) or {}).get("passages", [])}
        if {self.doc["a"], self.doc["b"], self.doc["e"]} - docs or self.sql("SELECT 1 FROM tasks WHERE task_id=?", (base + ":person",)):
            self.set_local(was_local)
            return
        self.sub("split_first")
        first = "local" if flag else "none"
        self.change_access("e", first, probe=False)
        calls0 = self.local_calls
        for _ in range(3):
            self.queue_page()                       # (the page moves the check on, as when the person looks)
        main = next(t for t in self.task_rows() if t["task_id"] == base)
        kept = self.passages_of(base, "a") | self.passages_of(base, "b")
        assert main["queued"] == 1 and main["status"] == "pending" and not self.passages_of(base, "e") and kept, \
            f"P5 the part {base} did not keep exactly the cloud documents' excerpts in the queue: {main}"
        away = base + (":local" if flag else ":person")
        gone = self.payload_of(away)
        assert gone and {p["doc_id"] for p in gone["passages"]} == {self.doc["e"]}, f"P5 the excerpts of the restricted document are not alone in {away}"
        if flag:
            row = next(t for t in self.task_rows() if t["task_id"] == away)
            assert row["status"] == "pending" and row["queued"] == 0, f"P4 the local part is queued or read: {row}"
            from enlens_claims import claimcheck

            assert away in {w["task_id"] for w in claimcheck.local_waiting(self.ws(), [chk.hyp])}
            assert self.local_calls == calls0, "P4 the local model was asked before its own Start"
        self.sub("split_take")
        got = self.take_batch("A", None, BATCH)         # (P1: the scan finds any marker of e; every task's documents are cloud)
        for t in got.get("tasks", []):
            if t["task_id"] == base:
                assert {p["doc_id"] for p in self.payload_of(base)["passages"]} == {self.doc["a"], self.doc["b"]}
        if got.get("claim"):
            c1 = self.claims[got["claim"]]
            self.release(c1)
            for tid in c1.ids:
                self.pending_back[tid] = c1.helper
            again = self.take_batch("Q", None, BATCH)    # another helper takes what the first gave back (the same batch: nothing else is in it)
            if again.get("claim"):
                self.note_released(self.claims[again["claim"]])
                self.release(self.claims[again["claim"]])
        self.formed("H11")
        self.formed("H2")      # (a document turned restricted while a task with its excerpts waited; then views and a take)
        self.sub("split_second")
        self.change_access("a", "none", probe=False)   # QR2-2: a second document changes: only ITS excerpts move
        for _ in range(3):
            self.queue_page()
        main = next(t for t in self.task_rows() if t["task_id"] == base)
        assert main["queued"] == 1 and main["status"] == "pending" and not self.passages_of(base, "a") and self.passages_of(base, "b"), \
            f"P5 the second changed document moved more than its own excerpts out of {base}: {main}"
        assert self.passages_of(base + (":local" if flag else ":person"), "e") and \
            self.sql("SELECT 1 FROM tasks WHERE task_id=?", (base + ":person",)), "P5 the first move's excerpts were lost"
        again2 = self.take_batch("A", None, BATCH)      # (P1: the batch that leaves holds no excerpt of a or e)
        if again2.get("claim"):
            self.release(self.claims[again2["claim"]])
            for tid in self.claims[again2["claim"]].ids:
                self.pending_back[tid] = "A"
        self.change_access("b", "none", probe=False)
        self.queue_page()
        main = next(t for t in self.task_rows() if t["task_id"] == base)
        assert main["model"] == "person" and main["status"] == "done" and main["access"] == "none" and main["queued"] == 0, \
            f"P5 the rest of {base} did not go to the person after a second change: {main}"
        moves = self.payload_of(base)["moved_out"]      # (each change may be looked at by its own advance: two or three moves)
        assert len(moves) >= 2 and moves[-1]["kept"] == 0 and sum(m["person"] for m in moves[1:]) >= 2, moves
        if flag:
            assert next(t for t in self.task_rows() if t["task_id"] == away)["status"] == "pending"
            self.sub("split_start")
            self.expect(local=True)
            self.call("POST", f"/api/jobs/{chk.job}/local/start", {})
            self.until(lambda: self.sql("SELECT status FROM tasks WHERE task_id=?", (away,))[0][0] == "done", "the local part is read after its Start", 15)
        for x in "abe":
            self.change_access(x, "cloud", probe=False)
        self.set_local(was_local)
        self.touch()

    def do_label_twin(self, flag):
        """M2 on a label run: the AI labels a document by the app's backend, and the same document of a copy by the queue, one
        task a batch, in reverse; the document's labels are the same (P2)."""
        x = next((k for k in ("a", "b", "e") if self.level[k] == "cloud" and not self.sql(
            "SELECT 1 FROM labels WHERE framework=? AND source='model' AND doc_id=? LIMIT 1", (CB, self.doc[k]))), None)
        if x is None:
            return
        self._begin()
        self.spend("twin")
        self.expect(cloud=True)
        name = self.make_twin()
        self.sub("label_x")
        rec = self.start_labels((x,), "app")
        self.until(lambda: self.job_view(rec["id"])["state"] not in ("queued", "running"), "the app's label run has ended") if rec else None
        self.sub("label_y")
        recb = self.start_labels((x,), "queue", project=name)
        self.drain(name, 1, True)
        self.settle_project(name)
        if rec and recb:
            a, b = self.profile_items(PROJECT, x), self.profile_items(name, x)
            assert a == b, f"P2 the same labels by two routes (the app / the queue) differ for {x!r}: only here {sorted(set(a) - set(b))[:2]}, only in the copy {sorted(set(b) - set(a))[:2]}"
            self.formed("H8")
        self.drop_twin(name)
        self.touch()

    # <<MORE9>>


# ---------------------------------------------------------------------------------------------------------------------
# The tests
# ---------------------------------------------------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _queue_clean_up():
    """A pasted program that fails halfway never reaches `state.teardown()`: its server, its folders and its patches are
    put away after the test, as the printed program would have done at its end."""
    yield
    for machine in list(QueueJourney.alive):
        machine.teardown()


def _report(name: str):
    n = max(QueueJourney.steps, 1)
    mb = (writemeter.written() - QueueJourney.wrote_before) / 1e6
    p = settings.get_profile(name)
    print(f"\nqueue journey ({name}: max_examples={p.max_examples}, steps up to {p.stateful_step_count}; Hypothesis ran "
          f"{QueueJourney.examples + QueueJourney.trivial} machines, {QueueJourney.trivial} of them under {TRIVIAL} steps): "
          f"{QueueJourney.examples} examples, {QueueJourney.steps} steps, "
          f"{QueueJourney.seconds:.1f} s ({QueueJourney.seconds / n:.2f} s per step), {mb:.0f} MB written "
          f"({mb / max(QueueJourney.examples, 1):.0f} MB per example)")
    print("MB written by rule: " + ", ".join(f"{k} {v / 1e6:.0f}" for k, v in sorted(QueueJourney.megabytes.items())))
    print("rules run: " + ", ".join(f"{k} {v}" for k, v in sorted(QueueJourney.ran.items())))
    print("steps per example: " + " ".join(str(n) for n in sorted(QueueJourney.lengths)))
    print(f"seconds in inv_queue and inv_views: {QueueJourney.inv_seconds:.1f} of {QueueJourney.seconds:.1f} "
          f"({QueueJourney.view_reads} reads of a check's views); twins made: {QueueJourney.twins_made}; "
          f"Cloud stand-in calls: {QueueJourney.cloud_total}, local model calls: {QueueJourney.local_total}")
    print(f"P1 scanned {QueueJourney.scanned / 1e6:.1f} MB; markers found: allowed {QueueJourney.marks['allowed']}, "
          f"refused {QueueJourney.marks['refused']}")
    print("exemptions used (examples): " + (", ".join(f"{k} {v}" for k, v in sorted(QueueJourney.excused.items())) or "none"))
    print("input shapes formed (examples): " + ", ".join(
        f"{k} {QueueJourney.shape_hits[k]}/{QueueJourney.examples}" for k in SHAPES))


def _begin_run():
    QueueJourney.examples = QueueJourney.steps = QueueJourney.trivial = 0
    QueueJourney.ran = Counter()
    QueueJourney.shape_hits = Counter()
    QueueJourney.excused = Counter()
    QueueJourney.lengths = []
    QueueJourney.megabytes = Counter()
    QueueJourney.seconds = 0.0
    QueueJourney.inv_seconds = 0.0
    QueueJourney.view_reads = 0
    QueueJourney.twins_made = 0
    QueueJourney.scanned = 0
    QueueJourney.marks = Counter()
    QueueJourney.cloud_total = QueueJourney.local_total = 0
    QueueJourney.wrote_before = writemeter.written()


def _enough_shapes(name: str):
    """From `queue-ci` up: each input shape must have formed in its share of the examples, so that a later change to a
    strategy cannot drop a situation without anyone noticing."""
    short = []
    for k, (a, b, what) in SHAPES.items():
        if name == "queue-win":
            a, b = 1, 4                   # (the Windows profile is about 5 examples of up to 16 steps: each shape in at least one in four)
        need = math.ceil(QueueJourney.examples * a / b)
        if QueueJourney.shape_hits[k] < need:
            short.append(f"{k} ({what}): {QueueJourney.shape_hits[k]} of {QueueJourney.examples} examples, at least {need} wanted")
    assert not short, "input shapes below their minimum share:\n  " + "\n  ".join(short)


def _run(name: str):
    _begin_run()
    with pytest.MonkeyPatch.context() as mp:
        _cap_shrinking(mp)
        same_programs_alone(mp, settings.get_profile(name))
        run_state_machine_as_test(QueueJourney, settings=settings.get_profile(name))
    _report(name)
    if name in ("queue-ci", "queue-win", "queue-long", "queue-custom"):
        _enough_shapes(name)


@pytest.mark.random
@pytest.mark.skipif(LONG, reason="ENLENS_LONG_RANDOM=1 runs test_queue_journey_long")
def test_queue_journey():
    """A mixed run in any order: documents' settings change while work waits, helpers take, answer, release and lapse, the app's
    backend and a local model answer a part, the person judges: nothing restricted leaves, the books balance, the same work by
    another route gives the same results."""
    _run(PROFILE_NAME)


@pytest.mark.heavy
@pytest.mark.random
@pytest.mark.skipif(not LONG, reason="the long, exploring run: ENLENS_LONG_RANDOM=1")
def test_queue_journey_long():
    """The bug-finding run (the nightly job): random seeds; a failure prints the program and its @reproduce_failure blob."""
    _run("queue-long")


def test_queue_every_row():
    """The fixed program: every row of the plan's table once, in a set order (R1 and R2 a document added and its setting
    changed, M7 and M4 to local, M4 to none and back, M5 twice refused, M6 with a lapse, R12 hold, go and first, R16 the
    preview, R10 the local model's own Start and Stop, R11 Stop, R9 the app's backend, M3, M2 on a check and on a label run,
    H7, R13 the person's judgement, R15 on every tool, R17, R6b a helper's answers for what is not its own, R2b a task that
    stops being readable between the queue and the door: a cap, an allowance), the invariants after each step."""
    state = QueueJourney()
    inv = lambda: (state.inv_queue(), state.inv_views())  # noqa: E731
    state.team()
    inv()
    state.second_line_prelude()                                                    # R2b a cap, where nothing was read yet
    inv()
    state.check(topic="kelp", parts=1, expand=False, via="app")                    # R3 by the app's backend
    state.repeat_check(i=0)                                                        # P2 the same check from the kept answers
    inv()
    state.add_document(i=0, level="local")                                         # R1
    inv()
    state.set_access(i=2, level="none")                                            # R2 (c)
    state.set_access(i=2, level="local")
    inv()
    state.do_m7_local_split(how="agree")                                           # M7, R10 (through finish_local)
    inv()
    state.do_m4_flip(topic="kelp", via="cli", taken=True, to="local", back=True)   # M4 to local and back (the command line's check)
    inv()
    state.do_m4_flip(topic="gull", via="queue", taken=False, to="none", back=True)  # M4 to none and back
    inv()
    state.do_m5_refused(topic="kelp", twice=True)                                  # M5, R5, R6
    inv()
    state.do_m6_two_helpers(topic="gull", lapse=True)                              # M6, R7, R8
    inv()
    state.preview(kind=None, start=0)                                              # R16
    state.take(helper="A", kind=None, n=None, via_conn=False)                      # R5 against the preview
    state.release_claim(i=0, via_conn=True)                                        # R7
    state.lapse()                                                                  # R8
    inv()
    for action in ("first", "hold", "go", "reset"):                                # R12
        state.order(kind="check", action=action)
        inv()
    state.settings_rule(route="queue", local=True, mix="balanced")                 # R14
    state.check(topic="kelp", parts=2, expand=False, via="queue")                  # R3
    state.local_part(action="myself", i=0)                                         # R13
    state.local_part(action="again", i=0)
    state.local_start(i=0, stop_after=True)                                        # R10 start and stop
    state.take_all(helper="B", desc=True, via_conn=False, n=3)                     # M1
    state.answer_here(kind=None, local=True)                                       # R9 (the local model's share)
    state.judge(i=0, verdict="supports", place="first")                            # R13
    inv()
    state.settings_rule(route="app", local=True, mix="best")
    state.check(topic="gull", parts=1, expand=True, via="app")                     # R3 by the app's backend (its local part waits)
    state.answer_here(kind="label", local=False)                                   # R9
    state.local_part(action="myself", i=0)                                         # R13 (its job's local gate then still counts)
    inv()
    state.stop(i=0)                                                                # R11
    inv()
    state.forget_answers()
    state.check(topic="kelp", parts=1, expand=False, via="queue")
    state.take(helper="B", kind="check", n=None, via_conn=False)                   # R5
    state.answer(i=0, how="garbage", via_conn=False)                               # R6 an answer that is no JSON: refused, nothing changes
    state.answer(i=0, how="prefix", via_conn=False)                                # R6
    inv()
    state.do_m3_stop(topic="kelp", late=True)                                      # M3
    inv()
    state.do_twin(topic="kelp", parts=1, x="app", y="queue1", how="myself")        # M2 on a check
    inv()
    state.do_twin(topic="gull", parts=1, x="split", y="chat", how="agree")
    inv()
    state.do_label_twin(flag=True)                                                 # M2 on a label run
    inv()
    state.do_cafe(via="queue", verdict="supports")                                 # H7
    inv()
    state.do_foreign(topic="kelp", flag=False)                                     # R6b answers for what is not the helper's own
    inv()
    state.do_foreign(topic="gull", flag=True)                                      # (through the connector's own session)
    inv()
    state.do_second_line(topic="kelp", flag=False)                                 # R2b a cap reached by another read, at the door
    inv()
    state.do_second_line(topic="gull", flag=True)                                  # R2b a provider's allowance withdrawn, at the door
    inv()
    state.do_split(topic="kelp", flag=False)                                       # R2c the restricted excerpts leave a queued part (to the person)
    inv()
    state.do_split(topic="gull", flag=True)                                        # R2c ... (to the local model, after its Start)
    inv()
    for tool in KINDS_OF_TOOL:                                                     # R15
        state.connector_read(tool=tool, x=2, word="kelp")
        inv()
    state.connector_read(tool="search_corpus", x=0, word="zqxbc")
    state.connector_read(tool="search_corpus", x=0, word="zqxbd")
    state.chat_check(topic="kelp", more=True)                                      # R17
    inv()
    state.label_run(docs=("a",), via="queue", fw="cb")                             # R4 and M1 on a label run
    state.take_all(helper="A", desc=False, via_conn=False, n=BATCH)
    inv()
    state.two_label_runs(flag=True)                                                # R4 twice, R11 on one of two label runs
    inv()
    for rule_ in ("add_document", "set_access", "do_m7_local_split", "do_m4_flip", "do_m5_refused", "do_m6_two_helpers", "preview",
                  "take", "answer", "release_claim", "lapse", "order", "settings_rule", "check", "local_part", "local_start",
                  "take_all", "answer_here", "judge", "stop", "do_m3_stop", "do_twin", "do_label_twin", "do_cafe",
                  "connector_read", "chat_check", "label_run", "repeat_check", "two_label_runs", "do_foreign", "do_second_line", "second_line_prelude", "do_split"):
        assert state.count[rule_], f"the fixed program never ran {rule_}"
    state.teardown()


def test_queue_every_row_when_the_other_check_is_answered_first(monkeypatch):
    """R2b's P3 must hold whichever of R6b's two checks (kelp, gull) helper B answers. Found by the fixed program failing about
    one run in four, alone: claim ids come from one counter (fake_uuid4) that the job threads also draw from, and the queue gives
    ties out in task_id order, so a different draw order before R6b swaps the two ids. When helper B answers the gull check, its
    job keeps running (the local part waits), and R2b's start_check("gull") gets that running job back by the same-work rule,
    its main task already answered. The product is right to keep the answer; the check expected 'pending'. Forced here, with no
    sleeps: one id more is drawn just before the first R6b step, as a job thread's own draw would be."""
    real = QueueJourney.do_foreign
    drawn = []

    def do_foreign(self, topic, flag, checks: int = 3):
        if not drawn:
            drawn.append(uuid.uuid4())      # (the counter's next id goes to nobody: kelp and gull then swap their order)
        return real(self, topic, flag, checks)

    monkeypatch.setattr(QueueJourney, "do_foreign", do_foreign)
    test_queue_every_row()
    assert drawn, "the extra id was never drawn"


def test_the_scan_catches_a_leak(monkeypatch):
    """P1 is only worth its scan if the scan can fail: one tool is made to leak on purpose (a task of the queue is handed out
    with the text of a document marked only a local AI added to it) and the machine must say so; then the leak is put back
    and the same steps pass."""
    from enlens_claims import mcp_server

    state = QueueJourney()
    state.team()
    state.check(topic="kelp", parts=1, expand=False, via="queue")
    real = mcp_server.queue_next_tasks

    def leaking(*a, **k):
        got = real(*a, **k)
        if got.get("tasks"):
            row = state.sql("SELECT text FROM passages WHERE doc_id=? LIMIT 1", (state.doc["c"],))[0][0]
            got["tasks"][0]["prompt"] += "\n" + row
        return got

    monkeypatch.setattr(mcp_server, "queue_next_tasks", leaking)
    with pytest.raises(AssertionError, match=r"P1 FOUND: the marker 'zqxb[ac]' of document 'c' \(marked 'local' now\)"):
        state.take(helper="A", kind=None, n=BATCH, via_conn=False)
    monkeypatch.setattr(mcp_server, "queue_next_tasks", real)
    state.take(helper="A", kind=None, n=BATCH, via_conn=False)
    state.teardown()


def test_a_pasted_program_runs_outside_hypothesis():
    """The pattern for a regression test: the lines Hypothesis printed for a failing run, pasted as they were (this one
    is built from a passing run: a check by the queue, a helper takes and answers, a document turns local)."""
    state = QueueJourney()
    state.team()
    state.inv_queue()
    state.check(topic='kelp', parts=1, expand=False, via='queue')
    state.inv_queue()
    state.inv_views()
    state.take(helper='A', kind=None, n=None, via_conn=False)
    state.inv_queue()
    state.answer(i=0, how='all', via_conn=False)
    state.inv_queue()
    state.inv_views()
    state.set_access(i=2, level='none')
    state.inv_queue()
    state.inv_views()
    state.teardown()


def test_found_p2_a_check_made_again_waits_for_its_own_local_start():
    """Found by queue-long (phase 2, lane B round pc2): the first check's local part was started and read, so its
    suggestions waited for Agree; the repeat's own `:local` part then reads "waiting for the local side" until its own Start
    (R10, P4), which the model did not press. The model now presses it and asserts no new local model call (the answers
    come from the kept answers). The program as Hypothesis printed it."""
    state = QueueJourney()
    state.team(prelude=True)
    state.inv_queue()
    state.inv_views()
    state.macro_ak(flag=False, how='agree', to='local', topic='kelp', verdict='supports', via='queue', which=0, x='app', y='app')
    state.inv_queue()
    state.inv_views()
    state.macro_g(flag=True, how='agree', to='local', topic='kelp', verdict='refutes', via='cli', which=0, x='queue1', y='chat')
    state.inv_queue()
    state.inv_views()
    state.macro_aw(flag=True, how='agree', to='local', topic='kelp', verdict='partially_supports', via='cli', which=5, x='app', y='queue1')
    state.inv_queue()
    state.inv_views()
    state.repeat_check(i=9)
    state.inv_queue()
    state.inv_views()
    state.macro_g(flag=True, how='agree', to='none', topic='kelp', verdict='supports', via='queue', which=6, x='queue', y='split')
    state.inv_queue()
    state.inv_views()
    state.macro_at(flag=False, how='agree', to='local', topic='gull', verdict='supports', via='cli', which=3, x='app', y='split')
    state.inv_queue()
    state.inv_views()
    state.connector_read(tool='find_concept', word='zqxbf', x=7)
    state.inv_queue()
    state.inv_views()
    state.macro_aj(flag=False, how='agree', to='none', topic='gull', verdict='refutes', via='cli', which=6, x='queue', y='split')
    state.inv_queue()
    state.inv_views()
    state.local_start(i=0, stop_after=False)
    state.inv_queue()
    state.inv_views()
    state.macro_aj(flag=True, how='agree', to='none', topic='kelp', verdict='partially_supports', via='app', which=4, x='queue', y='queue1')
    state.inv_queue()
    state.inv_views()
    state.connector_read(tool='document_profile', word='gull', x=5)
    state.inv_queue()
    state.inv_views()
    state.local_start(i=2, stop_after=False)
    state.inv_queue()
    state.inv_views()
    state.repeat_check(i=3)
    state.teardown()


def test_a_stop_on_the_local_side_after_the_job_ended_is_answered_with_a_409_and_changes_nothing():
    """Found by queue-long (phase 2, PC, port/models-pc2 long run): the job may end between the model's look and its Stop on the
    local side; the app then answers 409 "This job has ended" and changes nothing (as for Start, test_local_gate.py). The
    model accepts that. Forced here: the look is taken while the job runs and the Stop is sent only once it has ended."""
    state = QueueJourney()
    state.team()
    state.inv_queue()
    state.inv_views()
    state.settings_rule(route="app", local=True, mix="best")
    state.check(topic="gull", parts=1, expand=True, via="app")       # its local part waits for its own Start
    state.inv_queue()
    state.inv_views()
    assert state.gated_jobs(), "no job waits for the local side's Start"
    real = state.call

    def late(method, path, *a, **kw):       # the job ends between the look and the Stop
        if path.endswith("/local/stop"):
            jid = path.split("/")[3]
            state.until(lambda: state.job_view(jid)["state"] not in ("queued", "running"), "the job has ended")
        return real(method, path, *a, **kw)

    real_until = state.until

    def look_early(cond, what, *a, **kw):   # the look is taken while the job still runs
        if what == "the local model has read its part":
            return None
        return real_until(cond, what, *a, **kw)

    state.call, state.until = late, look_early
    state.local_start(i=0, stop_after=True)
    state.call, state.until = real, real_until
    state.inv_queue()
    state.inv_views()
    state.teardown()
