"""Phase 2 pilot: one stateful journey, "add documents, check, export, bring back in" (a Hypothesis state machine).

What a person meets: they add small text documents (through the app, the command line or Claude's connector), check
hypotheses against them (one claim, or a hypothesis in parts, or a check that waits for Claude Code and is stopped
half-way), judge excerpts themselves, rename documents, mark one non-scientific, and export the project (a zip that
comes back in as a copy, a `.qdpx`, a codebook as `.qdc`, results as CSV and Excel). After EVERY step the views the
person can look at (the result page, the list, the map, the CSV, the Excel summary, the connector, `history`) must say
what a plain model of the journey says; the model never imports ENLENS's status code (spec: .claude/audits/
2026-11-19-phase2/pilot-spec.md).

HOW TO PASTE A FAILURE AS A REGRESSION TEST
-------------------------------------------
When a run fails, Hypothesis prints the shrunk step program, for example

    state = PilotJourney()
    state.inv1_page_matches_model()
    ...
    state.add_documents(docs=[('Notes from the bay side', (), 'txt-lf')], via='server')
    state.inv1_page_matches_model()
    ...
    state.teardown()

Paste those lines, as printed, into a plain test function of this file and give it the name of the fault. Every
argument is a plain value and the machine sets up its own folders and guards, so the pasted function needs no fixture
of its own (the suite's autouse fixtures apply as to any test, and this file's own puts the machine away if the program
fails halfway) and fails the same way. The last test of this file, `test_a_pasted_program_runs_outside_hypothesis`, is
such a program, built from a passing run.

The machine is one example = one fresh project in its own ENLENS_HOME; the claims and the stand-in grader are in the
plain Python below. Run it as `pytest tests/test_pilot_journey.py -s` to see the examples, steps, seconds per step and
megabytes written. `ENLENS_LONG_RANDOM=1` runs the long, exploring profile (marked `heavy`).
"""
from __future__ import annotations

import asyncio
import contextlib
import csv
import hashlib
import io
import json
import math
import os
import random
import shutil
import sys
import tempfile
import threading
import time
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

import pytest

pytest.importorskip("mcp")
pytest.importorskip("hypothesis")
openpyxl = pytest.importorskip("openpyxl")

from hypothesis import HealthCheck, Phase, settings  # noqa: E402
from hypothesis import event, strategies as st  # noqa: E402
from hypothesis.database import DirectoryBasedExampleDatabase  # noqa: E402
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, precondition, rule, run_state_machine_as_test  # noqa: E402
from mcp import Client  # noqa: E402

import writemeter  # noqa: E402  (tools/, on the path through conftest)
from test_app import Api  # noqa: E402

# ---------------------------------------------------------------------------------------------------------------------
# Settings: the same programs every run here and in CI (derandomize); the long run explores and keeps its failures
# ---------------------------------------------------------------------------------------------------------------------
LONG = "1" in (os.environ.get("ENLENS_LONG_RANDOM"), os.environ.get("ENLENS_L2_LONG"))  # as tests/test_roles_random.py
DB = DirectoryBasedExampleDatabase(str(Path(__file__).resolve().parent.parent / ".pytest_cache" / "hypothesis"))
# (no `explain` phase: it traces every line of every library the test touches, and a step here takes seconds under it)
# ENLENS_PILOT_NO_SHRINK=1: stop at the first failing program (measuring what a run catches, e.g. against mutants,
# where the shrunk program is not wanted and shrinking would cost minutes per failure)
_phases = (Phase.explicit, Phase.reuse, Phase.generate, Phase.target, Phase.shrink)
if os.environ.get("ENLENS_PILOT_NO_SHRINK"):
    _phases = _phases[:-1]
_common = dict(deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large], print_blob=True,
               phases=_phases)
settings.register_profile("pilot-tiny", max_examples=3, stateful_step_count=8, derandomize=True, database=None,
                          **_common)
settings.register_profile("pilot-here", max_examples=6, stateful_step_count=15, derandomize=True, database=None,
                          **_common)
# (the spec asked for 25 examples; 25 wrote 322 MB and took 49 s here, over its 200 MB and 30 s: cut before marking heavy)
# (8 richer examples of 25 steps: the `corpus` initialize rule makes every step count; about 30 s and under 200 MB here)
settings.register_profile("pilot-ci", max_examples=2, stateful_step_count=30, derandomize=True, database=None,
                          **_common)
settings.register_profile("pilot-25", max_examples=25, stateful_step_count=25, derandomize=True, database=None,
                          **_common)   # for measuring
settings.register_profile("pilot-long", max_examples=300, stateful_step_count=40, derandomize=False, database=DB,
                          **_common)
PROFILE_NAME = "pilot-long" if LONG else os.environ.get("ENLENS_PILOT_PROFILE") or ("pilot-ci" if os.environ.get("CI") else "pilot-here")
PROFILE = settings.get_profile(PROFILE_NAME)

# ---------------------------------------------------------------------------------------------------------------------
# The words of the journey and the stand-in grader (plain Python: no ENLENS code)
# ---------------------------------------------------------------------------------------------------------------------
TOPICS = ("kelp", "gull", "café")
WORDS = {"S": "rose clearly", "P": "rose slightly", "R": "fell clearly", "W": "rose perhaps"}
PHRASE = {(topic, kind): f"{topic} numbers {words}" for topic in TOPICS for kind, words in WORDS.items()}
OUTCOME = {"R": ("refutes", 0.9), "S": ("supports", 0.9), "P": ("partially_supports", 0.9), "W": ("supports", 0.4)}
# (the first of each list is what Hypothesis tries first: the ones that matter come first, a character outside the basic
# plane in half the noise and in two titles of six; written twice in two of three marker sentences)
NOISE = ("\U0001D518 ", "", "\U0001F600\U0001F600 ", "Caf\u00e9 ", "\U0001D518 ", "na\u00efve, \"quoted\" ")
TITLES = ("\U0001D518nicode field notes", "Notes from the bay side", 'Harbour report, "north" pier',
          "Caf\u00e9 survey of the coast", "\U0001D518 harbour log, north pier", "Notes from the bay side")
RENAMES = (*TITLES, 'Renamed, "with" a comma', "")
TWICE = (True, True, False)
FILL = " The survey team walked the coast every morning and wrote down what they saw in plain words."
THRESHOLD = 0.6            # Settings' Strictness the machine sets: a grade of less than this does not count
MAX_CHECKS = 7             # (a check is a page, a row, a CSV row...: the views get dearer with each)
MAX_DOCS = 12              # under k=15: every document's one passage is read (retrieval cut-offs are not in this pilot)
VERDICT_WORD = {"supports": "Supports", "partially_supports": "Partly supports", "refutes": "Contradicts"}
GRADES = ("supports", "partially_supports", "refutes")


def nfc(s) -> str:
    return unicodedata.normalize("NFC", s or "")


def grade(claim: str, text: str):
    """The stand-in's one judgement of one passage for one claim: (verdict, confidence, quote in NFC) or None."""
    low = nfc(claim).lower()
    topic = next((t for t in TOPICS if t in low), None)
    if topic is None:
        return None
    body = nfc(text)
    for kind in "RSPW":
        if PHRASE[(topic, kind)] in body:
            return (*OUTCOME[kind], PHRASE[(topic, kind)])
    return None


def claim_text(topic: str, kind: str) -> str:
    return f"{topic.capitalize()} numbers {WORDS[kind]} in the bay."


def evidence_for(claim: str, passages: list[str]) -> list[dict]:
    out = []
    for i, text in enumerate(passages, 1):
        g = grade(claim, text)
        if g:
            out.append({"passage": i, "verdict": g[0], "confidence": g[1], "quote": g[2]})
    return out


class Grader:
    """Stands in for Claude on the server's and the command line's routes (`complete` as the suite's `Scripted`)."""
    name = "anthropic"

    def complete(self, kind, system, user, model, payload=None):
        if kind not in ("check", "reread"):
            return json.dumps({"terms": []})
        payload = payload or {}
        return json.dumps({"evidence": evidence_for(payload.get("claim", ""), [p["text"] for p in payload.get("passages", [])]),
                           "rationale": "stand-in"})


def places(text: str, phrase: str) -> list[tuple[int, str]]:
    """Where the words stand in `text` (an excerpt as the page shows it: composed or decomposed), by place."""
    found = []
    for form in dict.fromkeys((phrase, unicodedata.normalize("NFD", phrase))):
        i = text.find(form)
        while i >= 0:
            found.append((i, form))
            i = text.find(form, i + 1)
    return sorted(found)


def marker_in(text: str, topic: str, many: bool = False):
    """The first kind (R, S, P, W) of this topic's words that stands in `text`: its NFC words and where it stands
    (`many`: one that stands more than once, when there is one)."""
    first = None
    for kind in "RSPW":
        got = places(text, PHRASE[(topic, kind)])
        if got and (not many or len(got) > 1):
            return PHRASE[(topic, kind)], got
        if got and first is None:
            first = (PHRASE[(topic, kind)], got)
    return first


# ---------------------------------------------------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class Doc:
    text: str
    title: str
    original: str
    nonsci: bool = False


@dataclass
class Offer:
    name: str
    data: bytes
    text: str          # "" for a file with no text
    title: str

    @property
    def doc_id(self) -> str:
        return "d" + hashlib.sha1(self.data).hexdigest()[:10]


@dataclass
class Check:
    hyp_id: str
    claim_id: str
    text: str
    parts: tuple
    via: str
    docs_then: tuple
    person: dict = field(default_factory=dict)   # (part, doc_id) -> (verdict, chosen start | None, words in NFC | None)
    queued: int | None = None                    # parts not answered yet (None: finished)
    job_id: str | None = None


@dataclass
class Eff:
    verdict: str
    confidence: float
    phrase: str
    start: int | None
    by_person: bool


def part_status_of(grades: list[Eff]) -> str:
    """The plan's rule for one part, from the grades of the documents that count for the status (written out here)."""
    counted = [g for g in grades if g.confidence >= THRESHOLD]
    pro = any(g.verdict in ("supports", "partially_supports") for g in counted)
    sup = any(g.verdict == "supports" for g in counted)
    con = any(g.verdict == "refutes" for g in counted)
    if pro and con:
        return "contested"
    if sup:
        return "supported"
    if pro:
        return "partially_supported"
    if con:
        return "contradicted"
    return "uncertain" if grades else "nothing"


def check_status_of(parts: list[str], queued: int | None) -> str:
    """The plan's combining rule for a hypothesis in parts (not `verdicts.aggregate`)."""
    if queued:
        return "waiting"
    if "contradicted" in parts:
        return "contradicted"
    if "contested" in parts:
        return "contested"
    if all(p == "supported" for p in parts):
        return "supported"
    if any(p in ("supported", "partially_supported") for p in parts):
        return "partially_supported"
    if "uncertain" in parts:
        return "uncertain"
    return "nothing"


def same_status(expected: str, shown: str) -> bool:
    return shown in ("unsupported", "no_passages") if expected == "nothing" else shown == expected


def side_of(verdicts: set) -> str:
    pro, con = bool(verdicts & {"supports", "partially_supports"}), "refutes" in verdicts
    return "both" if pro and con else "refutes" if con else "supports" if "supports" in verdicts else "partly"


def bare(it: dict) -> tuple:
    """What one excerpt's AI reading was, as pages of two checks can be compared."""
    return (it.get("ai_verdict"), it.get("confidence") if it.get("ai_verdict") else None, nfc(it.get("ai_quote")))


# ---------------------------------------------------------------------------------------------------------------------
# Talking to the connector, in one session per group of calls (as tests/test_hunt1_install.py `_connector`)
# ---------------------------------------------------------------------------------------------------------------------
def connector(calls: list[tuple[str, dict]]) -> list[tuple[bool, object]]:
    from enlens_claims.mcp_server import build_server

    async def run():
        out = []
        async with Client(build_server()) as c:
            for tool, args in calls:
                r = await c.call_tool(tool, args)
                text = r.content[0].text if r.content else ""
                out.append((bool(r.is_error), text if r.is_error else json.loads(text)))
        return out

    return asyncio.run(run())


def connector_check(project: str, claim: str):
    """`start_check`, the stand-in's grades, `submit_grades`: one session. Returns (error?, start answer, submit answer)."""
    from enlens_claims.mcp_server import build_server

    async def run():
        async with Client(build_server()) as c:
            s = await c.call_tool("start_check", {"claim": claim, "search_terms": [], "project": project,
                                                  "passages": 15, "per_document": 5})
            if s.is_error:
                return True, s.content[0].text, None
            start = json.loads(s.content[0].text)
            if not start["passages"]:   # no passage shares a word with the claim: the check is recorded, nothing to grade
                return False, start, None
            grades = evidence_for(claim, [p["text"] for p in start["passages"]])
            for g in grades:
                g["passage"] = start["passages"][g["passage"] - 1]["n"]
            r = await c.call_tool("submit_grades", {"check_id": start["check_id"], "grades": grades, "summary": "stand-in"})
            if r.is_error:
                return True, r.content[0].text, None
            return False, start, json.loads(r.content[0].text)

    return asyncio.run(run())


# ---------------------------------------------------------------------------------------------------------------------
# Strategies: plain values only (a printed program pastes as it is)
# ---------------------------------------------------------------------------------------------------------------------
# (the stances most often decide something; "weak" and "silent" are for the excerpts below the threshold and for no excerpt)
STANCES = ("for", "partly", "against", "mixed", "weak", "against", "for", "partly")
KIND_OF = {"for": "S", "partly": "P", "against": "R", "weak": "W"}


def kind_for(stance: str, roll: int):
    """The kind of a marker sentence: its topic's stance decides, with a stray kind one time in five; None: no sentence."""
    if stance == "silent":
        return None
    if roll < 4:
        return "WSRW"[roll]   # (half of the stray ones are read below the threshold)
    return ("S" if roll % 2 == 0 else "R") if stance == "mixed" else KIND_OF[stance]


# (topic, noise, written twice, decomposed, roll): the kind follows the topic's stance and the roll
sentence = st.tuples(st.sampled_from(TOPICS), st.sampled_from(NOISE), st.sampled_from(TWICE), st.booleans(),
                     st.integers(0, 19))
doc_s = st.tuples(st.sampled_from(TITLES), st.lists(sentence, min_size=1, max_size=3).map(tuple),
                  st.sampled_from(("txt-lf", "txt-crlf", "empty")))
JUDGEMENTS = st.sampled_from(("supports", "refutes", "partially_supports", "supports", "refutes", "not_relevant"))
PLACES = st.sampled_from(("first", "last", "last"))
via3 = st.sampled_from(("server", "cli", "connector"))
via2 = st.sampled_from(("server", "cli"))
topics_s = st.permutations(TOPICS).map(tuple)
CODES = ("K1", "Kelp 2", "6.4", "Caf\u00e9")
DESCRIPTIONS = ("Kelp beds, gulls and rocks", 'Said "kelp" twice, with a comma', "Caf\u00e9 culture by the harbour",
                "Na\u00efve first notes")
code_s = st.tuples(st.sampled_from(CODES), st.sampled_from(DESCRIPTIONS), st.sampled_from(("", "G1", "Sea 2")),
                   st.sampled_from(("Sea life", "Port")))

DECIDED = ("supported", "partially_supported", "contested", "contradicted")
TEXT_OF = {"supported": "Supported by your documents", "partially_supported": "Partly supported",
           "contested": "Mixed evidence", "contradicted": "Contradicted by your documents",
           "uncertain": "Only uncertain evidence", "waiting": "Waiting for Claude Code"}
NO_EVIDENCE = ("No evidence found", "Nothing in your documents matched")
ONLY_NONSCI = "No scientific evidence found"
# the input shapes that matter for a research tool, with the least share of examples that must form each (a, b: a/b)
SHAPES = {"H1": (1, 3, "a counted quote with a character outside the basic plane before it"),
          "H2": (1, 4, "the same words twice, a person's judgement at a place other than the first"),
          "H3": (1, 3, "a non-scientific document holding a grade that would otherwise count"),
          "H4": (1, 2, "a split hypothesis whose parts have two different decided statuses"),
          "H5": (1, 4, "a split hypothesis with a contradicted part beside a supported or partly supported one"),
          "H6": (1, 4, "a person's grade on an excerpt whose AI grade was below the threshold"),
          "H7": (1, 4, "a decomposed (NFD) document with a counted quote")}


@dataclass
class Pred:
    """What the model says one finished check shows, in every view."""
    status: str
    parts: list
    counted: list       # (part, doc_id, Eff)
    verdicts: Counter   # counted excerpts per verdict
    docs: tuple         # documents: supporting, only partly supporting, contradicting, on both sides
    n_docs: int
    answers: tuple      # the words the Answer may be in

    def says(self, shown: str) -> bool:
        return same_status(self.status, shown)


class PilotJourney(RuleBasedStateMachine):
    """One example = one fresh project. `__init__` takes no argument and no fixture: it makes its own folders, guards
    and server; `teardown` closes the databases before it removes them."""

    made = 0          # projects made (a counter on the class: "Pilot n")
    examples = 0
    steps = 0
    seconds = 0.0
    wrote_before = 0
    ran: Counter = Counter()   # how often each rule ran
    shape_hits: Counter = Counter()   # examples that formed each input shape
    lengths: list = []         # steps taken in each example
    alive: list = []           # machines not torn down yet (a pasted program that failed halfway leaves one)

    # -- set-up ----------------------------------------------------------------------------------------------------
    def __init__(self):
        super().__init__()
        self._up = False
        self._down = False
        PilotJourney.alive.append(self)
        PilotJourney.made += 1
        PilotJourney.examples += 1
        self.base = f"Pilot {PilotJourney.made}"
        self.project = self.base
        self.tmp = Path(tempfile.mkdtemp(prefix="enlens-pilot-"))   # (TMPDIR: conftest points it to a RAM disk when there is one)
        self.mp = pytest.MonkeyPatch()
        self.srv = None
        try:
            self._guard()
            self._serve()
            self._up = True
        except BaseException:
            self.teardown()
            raise
        # the model
        self.files: list[tuple[str, bytes]] = []
        self.docs: dict[str, Doc] = {}
        self.checks: list[Check] = []
        self.codebooks: dict[str, list] = {}
        self.stances: dict[str, str] = {t: "silent" for t in TOPICS}
        self.replayed = self.zipped = False
        self.n_rename = self.n_mark = self.n_repeat = self.n_add = self.n_judge = self.n_steps = 0
        self.count: Counter = Counter()
        self.shapes: set = set()
        self.add_uses = Counter()
        self.batch_n = self.file_n = self.copy_n = 0
        self.dirty = True
        self._seen = None
        self.t0 = time.perf_counter()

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
        mp.delenv("ANTHROPIC_API_KEY", raising=False)
        mp.setenv("ENLENS_READ_WORKERS", "1")
        mp.setenv("ENLENS_READ_HERE", "1")
        mp.setenv("ENLENS_TEST_FAST_SQLITE", "1")
        from enlens_claims import cli, home, taskqueue
        from enlens_claims.gui import server

        mp.setattr(taskqueue, "QUEUE_POLL", 0.1)
        mp.setattr(server, "FOLLOW_POLL", 0.1)
        mp.setattr(home, "make_backend", lambda s, key="", kinds=(): (Grader(), "stand-in"))
        mp.setattr(cli, "get_backend", lambda *a, **k: Grader())
        home.update_settings({"backend": "baseline", "embed_backend": "off", "threshold": THRESHOLD})

    def _serve(self):
        from enlens_claims.gui.server import make_server

        self.srv, self.app = make_server("127.0.0.1", 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.api = Api(f"http://127.0.0.1:{self.srv.server_address[1]}", self.app.token)
        self.call("POST", "/api/projects", {"name": self.base})

    def teardown(self):
        if self._down:
            return
        self._down = True
        if self in PilotJourney.alive:
            PilotJourney.alive.remove(self)
        PilotJourney.lengths.append(getattr(self, "n_steps", 0))
        PilotJourney.seconds += time.perf_counter() - getattr(self, "t0", time.perf_counter())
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
                # (shutdown() waits for the serving thread to end: bounded, so a stuck handler never hangs a run)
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
        assert st_ in ok, f"{method} {path} answered {st_}: {r}"
        return r

    def pq(self, proj=None) -> str:
        return f"/api/projects/{quote(proj or self.project)}"

    def get(self, path, proj=None, **kw):
        return self.call("GET", self.pq(proj) + path, **kw)

    def finish(self, job_id, timeout=60):
        job = self.api.wait(job_id, timeout)
        assert job["state"] == "done", job
        return job

    def cli(self, proj, *argv, ok=0):
        from enlens_claims import cli, home

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cli.main(["--ws", str(home.project_path(proj)), *argv])
        assert "Traceback" not in err.getvalue(), err.getvalue()
        if ok is not None:
            assert rc == ok, f"enlens {argv[:2]} exited {rc}: {err.getvalue()} {out.getvalue()[:300]}"
        return rc, out.getvalue(), err.getvalue()

    def _stale(self, dirty: bool = True):
        """A step begins: the views are looked at afresh; `dirty` when it changes results or titles (the dear views run)."""
        PilotJourney.steps += 1
        self.n_steps += 1
        self.count[sys._getframe(1).f_code.co_name] += 1
        PilotJourney.ran[sys._getframe(1).f_code.co_name] += 1
        self._seen = None
        self.dirty = self.dirty or dirty

    def room(self, rule: str, most: int | None = None) -> bool:
        """Whether a rule may run again: none takes more than about a fifth of the steps of an example (or `most` times)."""
        done = self.count[rule]
        return (most is None or done < most) and done * 5 <= self.n_steps + 1

    def rows_and_pages(self):
        """The list and every result page once per step."""
        if self._seen is None:
            listing = self.get("/hypotheses")
            self._seen = (listing, {r["hyp_id"]: self.get(f"/hypotheses/{r['hyp_id']}") for r in listing["hypotheses"]})
        return self._seen

    # -- what the model expects --------------------------------------------------------------------------------------
    def eff(self, chk: Check, part: int) -> dict:
        out = {}
        for did in chk.docs_then:
            mine = chk.person.get((part, did))
            if mine:
                if mine[0] != "not_relevant":
                    out[did] = Eff(mine[0], 1.0, mine[2], mine[1], True)
                continue
            g = grade(chk.parts[part], self.docs[did].text)
            if g:
                out[did] = Eff(g[0], g[1], g[2], None, False)
        return out

    def predict(self, chk: Check) -> Pred:
        effs = [self.eff(chk, i) for i in range(len(chk.parts))]
        live = [{d: e for d, e in eff.items() if not self.docs[d].nonsci} for eff in effs]
        parts = [part_status_of(list(x.values())) for x in live]
        status = check_status_of(parts, chk.queued)
        counted = [(i, d, e) for i, eff in enumerate(effs) for d, e in eff.items()
                   if e.confidence >= THRESHOLD and not self.docs[d].nonsci]
        per_doc: dict = {}
        for _i, d, e in counted:
            per_doc.setdefault(d, set()).add(e.verdict)
        everything = check_status_of([part_status_of(list(eff.values())) for eff in effs], None)
        if status == "waiting":
            answers = (TEXT_OF["waiting"],)
        elif status == "nothing":
            answers = (ONLY_NONSCI,) if everything in DECIDED else NO_EVIDENCE
        else:
            answers = (TEXT_OF[status],)
        pro = lambda v: bool(v & {"supports", "partially_supports"})  # noqa: E731
        docs = (sum("supports" in v for v in per_doc.values()),
                sum("partially_supports" in v and "supports" not in v for v in per_doc.values()),
                sum("refutes" in v for v in per_doc.values()),
                sum(pro(v) and "refutes" in v for v in per_doc.values()))
        return Pred(status, parts, counted, Counter(e.verdict for _, _, e in counted), docs, len(per_doc), answers)

    def finished(self) -> list[Check]:
        return [c for c in self.checks if c.queued is None]

    def new_hyp(self, before: set) -> dict:
        rows = [r for r in self.get("/hypotheses")["hypotheses"] if r["hyp_id"] not in before]
        assert len(rows) == 1, f"one new check expected, found {[r['text'] for r in rows]}"
        return rows[0]

    def hyp_ids(self) -> set:
        return {r["hyp_id"] for r in self.get("/hypotheses")["hypotheses"]}

    def place_of(self, e: Eff, text: str) -> int:
        """Where a counted quote stands in its excerpt: a person's chosen place, else the first place of the words."""
        return e.start if e.by_person else places(text, e.phrase)[0][0]

    def expected_items(self, chk: Check, page: dict) -> list[dict]:
        """The counted excerpts of a finished check, as the model says them, with the page's text and `doc_start`."""
        out = []
        pred = self.predict(chk)
        for i, did, e in pred.counted:
            it = next((x for x in page["parts"][i]["passages"] if x["doc_id"] == did), None)
            assert it is not None, f"{chk.text!r} part {i}: the excerpt of {did} was not read"
            out.append({"part": i, "doc": did, "verdict": e.verdict, "phrase": e.phrase, "place": self.place_of(e, it["text"]),
                        "text": it["text"], "doc_start": it["doc_start"], "claim_id": page["parts"][i]["claim_id"],
                        "title": nfc(self.docs[did].title), "eff": e})
        return out

    def note_shapes(self):
        """Which input shapes have formed in this example (counted when the views are compared with them present)."""
        found = set()
        listing, pages = self.rows_and_pages()
        for chk in self.finished():
            page = pages[chk.hyp_id]
            pred = self.predict(chk)
            for x in self.expected_items(chk, page):
                if any(ord(c) > 0xFFFF for c in x["text"][:x["place"]]):
                    found.add("H1")
                doc = self.docs[x["doc"]]
                if doc.text != nfc(doc.text):
                    found.add("H7")
            for i in range(len(chk.parts)):
                for did, e in self.eff(chk, i).items():
                    if e.by_person:
                        text = next(x for x in page["parts"][i]["passages"] if x["doc_id"] == did)["text"]
                        spots = places(text, e.phrase)
                        if len(spots) > 1 and e.start != spots[0][0]:
                            found.add("H2")
                    if self.docs[did].nonsci and e.confidence >= THRESHOLD:
                        found.add("H3")
                    ai = grade(chk.parts[i], self.docs[did].text)
                    if e.by_person and ai and ai[1] < THRESHOLD:
                        found.add("H6")
            if len(chk.parts) > 1:
                if len({s for s in pred.parts if s in DECIDED}) >= 2:
                    found.add("H4")
                if "contradicted" in pred.parts and ({"supported", "partially_supported"} & set(pred.parts)):
                    found.add("H5")
        for name in sorted(found - self.shapes):
            self.shapes.add(name)
            PilotJourney.shape_hits[name] += 1
            try:
                event(f"shape {name}")
            except Exception:  # noqa: BLE001 - (a pasted program runs outside Hypothesis: nothing to record there)
                pass

    # -- the corpus (once, first) and R1 ----------------------------------------------------------------------------
    def make_offer(self, title, sentences, kind) -> Offer | None:
        self.file_n += 1
        name = f"f{self.file_n}.txt"
        if kind == "empty":
            return Offer(name, b"" if self.file_n % 2 else b"  \n", "", "")
        bits, decomposed = [], False
        for topic, noise, twice, nfd, roll in sentences:
            k = kind_for(self.stances[topic], roll)
            if k is None:   # a topic nobody writes about
                continue
            s = f"{noise}{PHRASE[(topic, k)]}."
            bits.append(s + " " + s if twice else s)
            decomposed = decomposed or nfd
        text = title + "\n\n" + " ".join(bits) + FILL * 2
        if decomposed:
            text = unicodedata.normalize("NFD", text)
        written = text.replace("\n", "\r\n") if kind == "txt-crlf" else text
        first = next(ln.strip() for ln in text.splitlines() if ln.strip())
        return Offer(name, written.encode("utf-8"), text, first)

    def add_files(self, proj: str, offers: list[Offer], via: str) -> tuple[int, int, int]:
        """The files through one interface; the counts it reports: (added, already in the project, without text)."""
        self.add_uses[via] += 1
        if via == "server":
            batch = f"b{self.batch_n}"
            self.batch_n += 1
            for o in offers:
                self.call("POST", self.pq(proj) + f"/uploads?batch={batch}&name={quote(o.name)}", raw=o.data)
            r = self.call("POST", self.pq(proj) + "/ingest", {"batch": batch, "ai_access": "cloud"})
            res = self.finish(r["job"]["id"])["result"]
            return res["added"], res["duplicates"], res["empty"]
        self.batch_n += 1
        folder = self.tmp / f"in{self.batch_n}"
        folder.mkdir()
        for o in offers:
            (folder / o.name).write_bytes(o.data)
        if via == "cli":
            _, out, _ = self.cli(proj, "ingest", str(folder), "--ai-access", "cloud")
            res = json.loads(out)
            return res["added"], res["duplicates"], res["empty"]
        [(err, res)] = connector([("add_sources", {"project": proj, "sources_path": str(folder), "ai_access": "cloud"})])
        assert not err, res
        return res["documents_added"], res["already_in_project"], res["without_text"]

    def _add(self, docs, via):
        offers = [self.make_offer(*d) for d in docs[:MAX_DOCS - len(self.docs)]]
        added = dup = empty = 0
        for o in offers:
            self.files.append((o.name, o.data))
            if not o.data.strip():
                empty += 1
            elif o.doc_id in self.docs:   # the same bytes as a document of the project (or earlier in this batch)
                dup += 1
            else:
                self.docs[o.doc_id] = Doc(o.text, o.title, o.title)
                added += 1
        got = self.add_files(self.project, offers, via)
        assert got == (added, dup, empty), f"{via} reported (added, duplicates, empty) = {got}, expected {(added, dup, empty)}"
        shown = {d["doc_id"]: d for d in self.get("/documents")["documents"]}
        assert set(shown) == set(self.docs), (sorted(shown), sorted(self.docs))
        for did, d in shown.items():
            assert d["passages"] == 1, f"the model assumed one passage: {d['title']!r} has {d['passages']}"

    @initialize(stances=st.tuples(st.sampled_from(STANCES), st.sampled_from(STANCES), st.sampled_from(STANCES)),
                first_docs=st.lists(doc_s, min_size=2, max_size=4), via=via3, refusal_via=via3, verdict=JUDGEMENTS,
                place=PLACES, mark=st.booleans())
    def corpus(self, stances, first_docs, via, refusal_via, verdict, place, mark):
        """What the documents say about each topic (a stance per topic, for the whole example), asked first for a check
        with no document at all (refused in words), then two to four documents added through one interface, one
        hypothesis in three parts checked, an excerpt judged by the person and, perhaps, a document marked non-scientific:
        so that every example, however short, holds the situations the views are compared in."""
        self._stale()
        self.stances = dict(zip(TOPICS, stances))
        self.refused([claim_text(TOPICS[0], "S")], refusal_via)
        first = (first_docs[0][0], first_docs[0][1], "txt-lf" if first_docs[0][2] == "empty" else first_docs[0][2])
        self._add([first, *first_docs[1:]], via)   # (the first is never a file without text: every example has a document)
        self.checks.append(self.make_check([claim_text(t, "S") for t in TOPICS], "server"))
        if self.candidates():
            self._judge(0, verdict, place)
        if mark:
            self._mark(0, True)

    @precondition(lambda self: len(self.docs) < MAX_DOCS and self.room("add_documents", 3))
    @rule(docs=st.lists(doc_s, min_size=1, max_size=3), via=via3)
    def add_documents(self, docs, via):
        """A person adds one to three small documents: through the app, the command line or Claude's connector."""
        self._stale()
        self.n_add += 1
        self._add(docs, via)

    # -- R2, R3, R4 ----------------------------------------------------------------------------------------------
    def make_check(self, parts: list[str], via: str, proj: str | None = None) -> Check:
        """A hypothesis (one claim, or its parts) through one interface; the Check the model records."""
        proj = proj or self.project
        text = " ".join(parts)
        before = {r["hyp_id"] for r in self.get("/hypotheses", proj=proj)["hypotheses"]}
        if via == "server":
            body = {"text": text, "k": 15, "per_doc": 5, "expand": False, "semantic": False, "second_pass": False,
                    "decompose": False}
            if len(parts) > 1:
                body.update(parts=list(parts), terms=[[] for _ in parts])
            r = self.call("POST", self.pq(proj) + "/checks", body)
            self.finish(r["job"]["id"])
        elif via == "cli":
            assert len(parts) == 1
            self.cli(proj, "check", text, "--no-expand", "--k", "15", "--per-doc", "5", "--backend", "baseline",
                     "--model", "stand-in")
        else:
            assert len(parts) == 1
            err, start, done = connector_check(proj, text)
            assert not err, start
            if done is None:
                assert not start["passages"] and "No passage shares words" in start["note"], start
            else:
                assert done["accepted"] is True, done
        rows = [r for r in self.get("/hypotheses", proj=proj)["hypotheses"] if r["hyp_id"] not in before]
        assert len(rows) == 1, f"one new check expected, found {[r['text'] for r in rows]}"
        return Check(rows[0]["hyp_id"], rows[0]["claim_id"], text, tuple(parts), via, tuple(self.docs))

    def refused(self, parts: list[str], via: str):
        """With no readable document a check is refused in words (a job that ends in an error, a command that exits 1,
        a connector error), never a crash, and leaves nothing behind."""
        text = " ".join(parts)
        before = self.hyp_ids()
        if via == "server":
            body = {"text": text, "k": 15, "per_doc": 5, "expand": False, "semantic": False, "second_pass": False,
                    "decompose": False}
            r = self.call("POST", self.pq() + "/checks", body)
            job = self.api.wait(r["job"]["id"])
            assert job["state"] == "error" and "no readable documents" in (job["error"] or ""), job
        elif via == "cli":
            rc, _, err = self.cli(self.project, "check", text, "--no-expand", "--k", "15", "--per-doc", "5",
                                  "--backend", "baseline", "--model", "stand-in", ok=None)
            assert rc == 1 and "Problem:" in err, (rc, err)
        else:
            err, start, _ = connector_check(self.project, text)
            assert err and "readable" in start.lower(), (err, start)
        assert self.hyp_ids() == before

    @precondition(lambda self: len(self.checks) < MAX_CHECKS and self.room("check"))
    @rule(topics=topics_s, n=st.sampled_from((1, 2, 3, 3, 3)), via=via3)
    def check(self, topics, n, via):
        """A person checks one claim, or a hypothesis in two or three parts (each one claim about another topic): the
        parts only through the app, which is where a person splits a hypothesis."""
        self._stale()
        parts = [claim_text(t, "S") for t in topics[:n]]
        self.checks.append(self.make_check(parts, via if n == 1 else "server"))

    @precondition(lambda self: not any(c.queued for c in self.checks) and len(self.checks) < MAX_CHECKS
                  and self.room("check_queued"))
    @rule(topics=topics_s, n=st.integers(1, 3), answer_now=st.sampled_from((0, 0, 1, 1, 2)))
    def check_queued(self, topics, n, answer_now):
        """A check that waits for Claude Code (a part that has excerpts is a task in the queue); some are answered at once."""
        from enlens_claims import home

        self._stale()
        texts = [claim_text(t, "S") for t in topics[:n]]
        before = self.hyp_ids()
        self.call("PUT", "/api/settings", {"backend": "claude_code"})
        try:
            body = {"text": " ".join(texts), "k": 15, "per_doc": 5, "expand": False, "semantic": False,
                    "second_pass": False, "decompose": False, "parts": texts, "terms": [[] for _ in texts]}
            r = self.call("POST", self.pq() + "/checks", body)
        finally:
            self.call("PUT", "/api/settings", {"backend": "baseline"})
        job_id = r["job"]["id"]
        # a definite state, never a fixed time: the row is listed, and every part has been through `rank` (it waits
        # for its answer, `judge`, or has no excerpt and is `done`), or the job has ended
        ws = home.open_project(self.project)
        end = time.time() + 30
        row, stages = None, []
        while time.time() < end:
            rows = [x for x in self.get("/hypotheses")["hypotheses"] if x["hyp_id"] not in before]
            if rows:
                row = rows[0]
                stages = [c["stage"] for c in ws.query("SELECT stage FROM user_claims WHERE hyp_id=? ORDER BY part",
                                                       (row["hyp_id"],))]
                over = self.api("GET", f"/api/jobs/{job_id}")[1]["state"] not in ("queued", "running")
                if over or (len(stages) == len(texts) and all(s in ("judge", "done") for s in stages)):
                    break
            time.sleep(0.02)
        assert row is not None and len(stages) == len(texts) and all(s in ("judge", "done") for s in stages), \
            f"the queued check never settled: {row and row['status']} {stages}"
        waits = sum(1 for s in stages if s == "judge")
        chk = Check(row["hyp_id"], row["claim_id"], " ".join(texts), tuple(texts), "queue", tuple(self.docs),
                    queued=waits, job_id=job_id)
        self.checks.append(chk)
        if not waits:   # no part has an excerpt: nothing is queued, the check is finished
            self.finish(job_id)
            chk.queued = chk.job_id = None
            return
        assert row["status"] == "waiting", (row["status"], stages)
        self.answer(min(answer_now, waits))

    # -- R5, R6 --------------------------------------------------------------------------------------------------
    def waiting(self) -> Check | None:
        return next((c for c in self.checks if c.queued), None)

    def answer(self, n: int):
        """Claude Code answers `n` of the waiting check's parts, the same ones every run. The queue hands tasks out in
        the order of their (random) ids, and may hand over, among them, the stronger-model re-read (`again`) of a part of
        a finished check that read uncertainly (a "rose perhaps" grade): so every task that waits is taken first, the
        stronger re-reads are answered as the stand-in answered before, the waiting check's parts are answered in the
        order of the parts, and the rest of what was taken is given back. A part whose question was answered before is
        answered by the queue itself, from that answer, when it hands tasks out (`taskqueue.next_tasks`, H4: it depends
        on what was asked, never on the order): so the parts left are counted from the tasks."""
        from enlens_claims import home, mcp_server, taskqueue

        chk = self.waiting()
        if n <= 0 or chk is None:
            return
        n = min(n, chk.queued)
        ws = home.open_project(self.project)
        held = taskqueue.order(ws)[1]
        assert not held, (f"FOUND?: the kinds {held} are on Hold in this project's queue, and nothing in the journey "
                          "puts a kind on Hold")
        parts = [(c["part"], f"check:{c['claim_id']}") for c in
                 ws.query("SELECT part, claim_id FROM user_claims WHERE hyp_id=? ORDER BY part", (chk.hyp_id,))]
        own = {t for _p, t in parts}
        order = {t: p for p, t in parts}

        def open_own() -> int:
            return sum(1 for t in own if ws.scalar("SELECT status FROM tasks WHERE task_id=?", (t,)) not in (None, "done"))

        start = open_own()
        assert start == chk.queued, f"the model counts {chk.queued} parts waiting, the queue holds {start}"
        taken = []   # (claim, [task ids]) of everything that waits for Claude Code
        while len(taken) < 40:
            got = mcp_server.queue_next_tasks(self.project, "check", 20)
            if not got.get("tasks"):
                assert "Nothing of kind check is waiting" in (got.get("note") or ""), got
                break
            taken.append((got["claim"], [t["task_id"] for t in got["tasks"]]))
        assert len(taken) < 40, "the queue never ran dry"
        wanted = max(0, n - (start - open_own()))   # (what the queue answered itself from earlier answers counts)
        mine = sorted((t for _c, ids in taken for t in ids if t in own), key=lambda t: order[t])[:wanted]
        for claim, ids in taken:
            answers = []
            for t in ids:
                if t in own and t not in mine:
                    continue
                payload = json.loads(ws.query("SELECT payload_json FROM tasks WHERE task_id=?", (t,))[0][0])
                answers.append({"task_id": t, "answer": {"evidence": evidence_for(
                    payload["claim"], [p["text"] for p in payload["passages"]]), "rationale": "stand-in"}})
            if answers:
                res = mcp_server.queue_submit(claim, answers)
                assert res["stored"] == len(answers) and not res["with_problems"], res
            if len(answers) < len(ids):
                mcp_server.queue_release(claim)   # the parts not answered wait again
        chk.queued = open_own()
        if chk.queued == 0:
            job = self.finish(chk.job_id)
            assert job["result"]["hyp_id"] == chk.hyp_id, (job["result"], chk.hyp_id)
            chk.queued = None
            chk.job_id = None

    @precondition(lambda self: self.waiting() is not None)
    @rule(n=st.integers(1, 3))
    def answer_queue(self, n):
        """Claude Code answers some of the waiting parts (which part comes first is not predicted: only how many are left)."""
        self._stale()
        self.answer(n)

    @precondition(lambda self: self.waiting() is not None)
    @rule()
    def stop_queued(self):
        """A person stops the waiting check half-way: it leaves nothing behind."""
        self._stale()
        chk = self.waiting()
        self.call("POST", f"/api/jobs/{chk.job_id}/cancel", {})
        end = time.time() + 15
        while time.time() < end and self.api("GET", f"/api/jobs/{chk.job_id}")[1]["state"] in ("queued", "running"):
            time.sleep(0.02)
        assert self.api("GET", f"/api/jobs/{chk.job_id}")[1]["state"] not in ("queued", "running")
        self.checks.remove(chk)
        assert chk.hyp_id not in self.hyp_ids(), "a stopped check must leave nothing behind"

    # -- R7 ------------------------------------------------------------------------------------------------------
    def candidates(self):
        """(check, part, doc_id, topic, twice) where a finished check can have been read and the words of its topic
        stand (twice: they stand more than once in the document)."""
        out = []
        for chk in self.finished():
            for i, claim in enumerate(chk.parts):
                topic = next(t for t in TOPICS if t in nfc(claim).lower())
                for did in chk.docs_then:
                    found = marker_in(self.docs[did].text, topic, many=True)
                    if found:
                        g = grade(claim, self.docs[did].text)
                        out.append((chk, i, did, topic, len(found[1]) > 1, bool(g and g[1] < THRESHOLD)))
        return out

    def _judge(self, item_i, verdict, place):
        options = self.candidates()
        # (an excerpt the AI read below the threshold first, then one that says its words twice, that the person has
        # not judged yet; `item_i` turns among those that rank alike)
        def rank(o):
            mine = o[0].person.get((o[1], o[2]))
            return 0 if mine and mine[0] != "not_relevant" else 2 if o[5] else 1 if o[4] else 0
        best = max(rank(o) for o in options)
        options = [o for o in options if rank(o) == best]
        chk, i, did, topic, _twice, _weak = options[item_i % len(options)]
        page = self.get(f"/hypotheses/{chk.hyp_id}")
        part = page["parts"][i]
        item = next(it for it in part["passages"] if it["doc_id"] == did)
        found = marker_in(item["text"], topic, many=True)
        assert found, f"the words of {topic} are not in the excerpt of {did}"
        words, spots = found
        start, form = spots[0 if place == "first" else -1]
        body = {"verdict": verdict}
        if verdict != "not_relevant":
            body.update(quote=item["text"][start:start + len(form)], quote_start=start)
        self.call("PUT", f"{self.pq()}/claims/{part['claim_id']}/judgements/{item['passage_id']}", body)
        chk.person[(i, did)] = (verdict, None if verdict == "not_relevant" else start,
                                None if verdict == "not_relevant" else words)

    @precondition(lambda self: self.room("judge_myself") and bool(self.finished()) and bool(self.candidates()))
    @rule(item_i=st.integers(0, 9), verdict=JUDGEMENTS, place=PLACES)
    def judge_myself(self, item_i, verdict, place):
        """A person judges one excerpt themselves, pointing at the sentence: the first or the last place of the words."""
        self._stale()
        self.n_judge += 1
        self._judge(item_i, verdict, place)

    # -- R8, R9 --------------------------------------------------------------------------------------------------
    @precondition(lambda self: bool(self.finished()) and self.n_rename < 2 and self.room("rename_document"))
    @rule(doc_i=st.integers(0, 9), title=st.sampled_from(RENAMES))
    def rename_document(self, doc_i, title):
        """A person renames a document ("" gives back the title it had)."""
        self._stale()
        self.n_rename += 1
        did = sorted(self.docs)[doc_i % len(self.docs)]
        self.call("PUT", f"{self.pq()}/documents/{did}/title", {"title": title})
        self.docs[did].title = title or self.docs[did].original

    def _mark(self, doc_i, on):
        self.n_mark += 1
        marked = sorted(d for d, x in self.docs.items() if x.nonsci)
        if not on and marked:
            pool = marked
        else:
            on = True
            graded = sorted({d for c in self.finished() for _i, d, _e in self.predict(c).counted})
            pool = [d for d in graded if not self.docs[d].nonsci] or sorted(d for d, x in self.docs.items() if not x.nonsci) \
                or sorted(self.docs)
        did = pool[doc_i % len(pool)]
        self.call("PUT", f"{self.pq()}/documents/{did}/nonscientific", {"nonscientific": on})
        self.docs[did].nonsci = on

    @precondition(lambda self: bool(self.finished()) and self.n_mark < 3 and self.room("mark_nonscientific"))
    @rule(doc_i=st.integers(0, 9), on=st.booleans())
    def mark_nonscientific(self, doc_i, on):
        """A person marks a document non-scientific (read and shown, never counted), or counts it again (only one that is
        marked). A document that holds a counted grade of a finished check is the one they mark, when there is one."""
        self._stale()
        self._mark(doc_i, on)

    # -- R10 -----------------------------------------------------------------------------------------------------
    def fingerprint(self, proj: str) -> tuple:
        """Everything a person can see of a project that a copy of it must say again."""
        hyps = []
        for r in self.get("/hypotheses", proj=proj)["hypotheses"]:
            page = self.get(f"/hypotheses/{r['hyp_id']}", proj=proj)
            items = tuple(sorted((i, it["doc_id"], it["verdict"] or "", it["ai_verdict"] or "", bool(it["counted"]),
                                  nfc(it.get("quote")), -1 if it.get("quote_start") is None else it["quote_start"],
                                  it["user_verdict"] or "", nfc(it["title"]))
                                 for i, p in enumerate(page["parts"]) for it in p["passages"]))
            hyps.append((nfc(page["text"]), page["created_at"], page["hyp_id"], page["status"],
                         tuple(p["status"] for p in page["parts"]), items))
        roles = self.get("/document-roles", proj=proj)["nonscientific"]
        docs = tuple(sorted((d["doc_id"], nfc(d["title"]), d["doc_id"] in roles)
                            for d in self.get("/documents", proj=proj)["documents"]))
        return tuple(sorted(hyps)), docs

    @precondition(lambda self: not self.zipped and bool(self.finished()) and not any(c.queued for c in self.checks))
    @rule(via=via2, go_on_in_copy=st.booleans())
    def zip_round_trip(self, via, go_on_in_copy):
        """The project as a zip comes back in as a new project (once per example, after a check has finished):
        everything the person can see is the same (and the copy can be the one they go on in: the project rename)."""
        from enlens_claims import home

        self._stale(dirty=go_on_in_copy)
        self.zipped = True
        self.copy_n += 1
        new = f"{self.base} copy {self.copy_n}"
        if via == "server":
            z = self.api("GET", self.pq() + "/export.zip")
            assert z[0] == 200 and isinstance(z[1], bytes), z[0]
            self.call("POST", f"/api/projects/import?name={quote(new)}", raw=z[1])
        else:
            archive = self.tmp / f"project{self.copy_n}.zip"
            self.cli(self.project, "export-project", str(archive))
            from enlens_claims import cli

            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = cli.main(["--ws", str(home.project_path(new)), "import-project", str(archive)])
            assert rc == 0 and "Traceback" not in err.getvalue(), err.getvalue()
        old_print, new_print = self.fingerprint(self.project), self.fingerprint(new)
        assert old_print == new_print, "the copy does not say what the project said"
        # the connector finds a check by its id in any project: only one copy of the work is kept
        gone, keep = (self.project, new) if go_on_in_copy else (new, self.project)
        self.call("DELETE", f"/api/projects/{quote(gone)}", {"confirm": gone})
        self.project = keep

    # -- the .qdpx is read with the other views (see `views`) ------------------------------------------------------
    def read_qdpx(self, data: bytes, finished: list[Check], pages: dict):
        """The project for NVivo, ATLAS.ti and MAXQDA: every counted excerpt has one selection on its verdict code, at
        the model's place and with the model's words, and nothing else is coded under the hypotheses' codes."""
        ns = {"q": "urn:QDA-XML:project:1.0"}
        zf = zipfile.ZipFile(io.BytesIO(data))
        root = ET.fromstring(zf.read("project.qde"))
        sources = root.findall("q:Sources/q:TextSource", ns)
        assert len(sources) == len(self.docs), (len(sources), len(self.docs))
        verdict_of, branch = {}, set()   # code guid -> (hypothesis code name, verdict word); every guid of the branch
        top = [c for c in root.findall("q:CodeBook/q:Codes/q:Code", ns) if c.get("name") == "Hypotheses (ENLENS)"]
        for hyp in (top[0].findall("q:Code", ns) if top else []):
            branch.add(hyp.get("guid"))
            for code in hyp.findall("q:Code", ns):
                verdict_of[code.get("guid")] = (hyp.get("name"), code.get("name"))
                branch.add(code.get("guid"))
        got = Counter()
        for src in sources:
            body = zf.read("sources/" + src.get("plainTextPath").split("//")[-1]).decode("utf-8")
            did = src.find("q:Description", ns).text.split()[-1]   # (two documents of one title are "Title (2)")
            for sel in src.findall("q:PlainTextSelection", ns):
                for ref in sel.findall("q:Coding/q:CodeRef", ns):
                    target = ref.get("targetGUID")
                    assert target not in branch or target in verdict_of, "something other than a verdict is coded under a hypothesis"
                    if target in verdict_of:
                        a, b = int(sel.get("startPosition")), int(sel.get("endPosition"))
                        hyp, word = verdict_of[target]
                        got[(hyp, word, did, nfc(body[a:b]), a)] += 1
        want = Counter()
        for chk in finished:
            page = pages[chk.hyp_id]
            name = " ".join(page["text"].split())
            name = name if len(name) <= 90 else name[:89].rstrip() + "\u2026"
            for x in self.expected_items(chk, page):
                want[(name, VERDICT_WORD[x["verdict"]], x["doc"], x["phrase"], x["doc_start"] + x["place"])] += 1
        assert got == want, f"the .qdpx selections are not the model's counted excerpts:\n got  {got - want}\n want {want - got}"

    # -- R12 -----------------------------------------------------------------------------------------------------
    @precondition(lambda self: not self.codebooks and bool(self.finished()))
    @rule(codes=st.lists(code_s, min_size=1, max_size=4), via=st.sampled_from(("qdc", "qdpx")))
    def codebook_round_trip(self, codes, via):
        """A codebook goes out as .qdc (or inside a .qdpx) and comes back in under another name: the same codes,
        descriptions and groups."""
        self._stale(dirty=False)
        rows, seen, names = [], set(), {}
        for code, desc, group, gname in codes:
            if code in seen:
                continue
            seen.add(code)
            names.setdefault(group, gname if group else "")
            rows.append((code, desc, group, names[group]))
        name = f"cb{len(self.codebooks) + 1}"
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["code", "description", "group", "group_name"])
        w.writerows(rows)
        self.call("POST", self.pq() + "/frameworks", {"name": name, "csv": buf.getvalue(), "title": name})
        self.codebooks[name] = rows
        out = self.tmp / f"{name}.{via}"
        back = f"{name}b"
        if via == "qdc":
            self.cli(self.project, "export-qdc", name, str(out))
        else:
            self.cli(self.project, "export-qdpx", str(out), "--framework", name)
        self.cli(self.project, "import-qdc", str(out), back)

        def read(n):
            items = self.get(f"/frameworks/{n}")["framework"]["items"]
            return sorted((c["code"], c["description"], c["group"], c["group_name"]) for c in items)

        assert read(back) == read(name), "the codebook that came back is not the one that went out"
        assert read(name) == sorted(rows), "the codebook is not as it was written"

    # -- R13 -----------------------------------------------------------------------------------------------------
    @precondition(lambda self: not self.replayed and bool(self.finished()))
    @rule(seed=st.integers(0, 1000))
    def replay_in_other_order(self, seed):
        """The same files in another order, in a second project, and the same checks again: the same readings."""
        self._stale(dirty=False)
        self.replayed = True
        other = f"{self.base} replay"
        self.call("POST", "/api/projects", {"name": other})
        offers = [Offer(n, d, "", "") for n, d in self.files]
        random.Random(seed).shuffle(offers)
        via = min(("server", "cli", "connector"), key=lambda v: self.add_uses[v])
        self.add_files(other, offers, via)
        shown = {d["doc_id"]: nfc(d["title"]) for d in self.get("/documents", proj=other)["documents"]}
        assert shown == {k: nfc(d.original) for k, d in self.docs.items()}, "another order adds other documents"
        listing, pages = self.rows_and_pages()
        everything = set(self.docs)
        for chk in self.finished():
            again = self.make_check(list(chk.parts), "cli" if len(chk.parts) == 1 else "server", proj=other)
            old, new = pages[chk.hyp_id], self.get(f"/hypotheses/{again.hyp_id}", proj=other)
            for i, (po, pn) in enumerate(zip(old["parts"], new["parts"])):
                fresh = {it["doc_id"]: it for it in pn["passages"]}
                for it in po["passages"]:
                    assert it["doc_id"] in fresh, f"another order did not read {it['title']!r}"
                    assert bare(fresh[it["doc_id"]]) == bare(it), (chk.text, i, it["doc_id"])
            if (not chk.person and set(chk.docs_then) == everything and not any(d.nonsci for d in self.docs.values())):
                assert new["status"] == old["status"] and ([p["status"] for p in new["parts"]]
                                                           == [p["status"] for p in old["parts"]]), chk.text

    # -- R14 -----------------------------------------------------------------------------------------------------
    @precondition(lambda self: bool(self.finished()) and self.n_repeat < 2 and len(self.checks) < MAX_CHECKS and self.room("repeat_check"))
    @rule(check_i=st.integers(0, 9), via=via3)
    def repeat_check(self, check_i, via):
        """The same check twice: the same readings of the same excerpts."""
        self._stale()
        self.n_repeat += 1
        done = self.finished()
        old = done[check_i % len(done)]
        via = "server" if len(old.parts) > 1 else via
        new = self.make_check(list(old.parts), via)
        self.checks.append(new)
        listing, pages = self.rows_and_pages()
        po, pn = pages[old.hyp_id], pages[new.hyp_id]
        for i, (a, b) in enumerate(zip(po["parts"], pn["parts"])):
            fresh = {it["doc_id"]: it for it in b["passages"]}
            for it in a["passages"]:
                assert it["doc_id"] in fresh and bare(fresh[it["doc_id"]]) == bare(it), (old.text, i, it["doc_id"])
        if set(old.docs_then) == set(new.docs_then) and not old.person:
            assert po["status"] == pn["status"], "the same check twice gave two answers"

    def nothing_else_to_do(self) -> bool:
        """Whether every other rule is out of turn (a rule that has had its share, or has no ground): then, and only then,
        a step of looking is taken, so that an example never runs out of rules."""
        return not any(all(p(self) for p in r.preconditions) for r in self.rules
                       if r.function.__name__ != "look_at_results")

    @precondition(lambda self: self.nothing_else_to_do())
    @rule()
    def look_at_results(self):
        """A person reads the list again and changes nothing."""
        self._stale(dirty=False)
        self.get("/hypotheses")

    # -----------------------------------------------------------------------------------------------------------
    # Invariants (after every step; one method each, so that a printed program calls the same ones). Each view is
    # compared with the MODEL's own prediction (Pred), not with another view; view against view only where the model
    # says nothing (which of "unsupported" and "no_passages", the page's own `balance` text...).
    # -----------------------------------------------------------------------------------------------------------
    @invariant()
    def inv1_page_matches_model(self):
        """I1: the result page says what the model says: status, part statuses, verdicts, what counts, the places."""
        listing, pages = self.rows_and_pages()
        for chk in self.checks:
            page = pages[chk.hyp_id]
            pred = self.predict(chk)
            assert pred.says(page["status"]), f"{chk.text!r}: the page says {page['status']}, the model {pred.status}"
            if chk.queued:
                continue
            assert len(page["parts"]) == len(chk.parts), (chk.text, len(page["parts"]))
            for i, part in enumerate(page["parts"]):
                assert same_status(pred.parts[i], part["status"]), \
                    f"{chk.text!r} part {i}: the page says {part['status']}, the model {pred.parts[i]}"
                eff = self.eff(chk, i)
                shown = {it["doc_id"]: it for it in part["passages"]}
                assert set(shown) <= set(chk.docs_then), (set(shown), chk.docs_then)
                for did in eff:
                    assert did in shown, f"{chk.text!r} part {i}: the excerpt of {did} was not read"
                for did, it in shown.items():
                    e = eff.get(did)
                    assert it["verdict"] == (e.verdict if e else None), \
                        f"{chk.text!r} part {i} {did}: verdict {it['verdict']!r}, the model {e and e.verdict!r}"
                    counted = bool(e and e.confidence >= THRESHOLD and not self.docs[did].nonsci)
                    assert bool(it["counted"]) == counted, f"{chk.text!r} part {i} {did}: counted {it['counted']}, model {counted}"
                    assert nfc(it["title"]) == nfc(self.docs[did].title), (it["title"], self.docs[did].title)
                    if e:
                        place = self.place_of(e, it["text"])
                        assert it["quote_start"] == place and it["quote_end"] is not None, \
                            f"{chk.text!r} part {i} {did}: the quote stands at {it['quote_start']}, the model says {place}"
                        assert nfc(it["text"][it["quote_start"]:it["quote_end"]]) == e.phrase == nfc(it["quote"]), \
                            f"{chk.text!r} part {i} {did}: the quote is {it['quote']!r} at {it['quote_start']}"
            b = page["balance"]
            assert (b["docs_supporting"], b["docs_partly"], b["docs_refuting"], b["docs_both"], b["docs_counted"]) == (
                *pred.docs, pred.n_docs), (chk.text, b, pred.docs)
        self.note_shapes()

    @invariant()
    def inv2_list_matches_model(self):
        """I2: the list has one row per check and says what the model says."""
        listing, pages = self.rows_and_pages()
        rows = listing["hypotheses"]
        assert sorted(r["hyp_id"] for r in rows) == sorted(c.hyp_id for c in self.checks)
        by = {c.hyp_id: c for c in self.checks}
        for r in rows:
            chk = by[r["hyp_id"]]
            pred = self.predict(chk)
            assert pred.says(r["status"]), (r["text"], r["status"], pred.status)
            if chk.queued:
                continue
            assert (r["supports"], r["partly"], r["refutes"]) == (
                pred.verdicts["supports"], pred.verdicts["partially_supports"], pred.verdicts["refutes"]), (r["text"], r, pred.verdicts)
            assert (r["docs_supporting"], r["docs_partly"], r["docs_refuting"]) == (
                *pred.docs[:3],), (r["text"], r, pred.docs)
        want = Counter("unsupported" if p.status == "nothing" else p.status for p in (self.predict(c) for c in self.checks))
        shown = Counter("unsupported" if k == "no_passages" else k for k in
                        (r["status"] for r in rows))
        assert shown == want, (shown, want)

    @invariant()
    def inv3_connector_list(self):
        """I3: what Claude is told in `list_checks` is what the model says (the statuses)."""
        if not self.dirty:
            return
        [(err, res)] = connector([("list_checks", {"project": self.project, "limit": 100})])
        assert not err, res
        shown = Counter((c["claim"], "unsupported" if c["status"] == "no_passages" else c["status"]) for c in res["checks"])
        want = Counter((c.text, "unsupported" if self.predict(c).status == "nothing" else self.predict(c).status)
                       for c in self.checks)
        assert shown == want, (shown, want)

    @invariant()
    def inv4_other_views(self):
        """I4 to I10 (after a step that changed results): get_check, the map, the CSV, `history`, the Excel summary, the
        per-hypothesis exports, the .qdpx, the documents and their titles, each against the model."""
        if not self.dirty:
            return
        listing, pages = self.rows_and_pages()
        finished = self.finished()
        preds = {c.hyp_id: self.predict(c) for c in finished}
        titles = {nfc(d.title) for d in self.docs.values()}
        waiting = [c for c in self.checks if c.queued]

        # I10 documents
        shown = {d["doc_id"]: nfc(d["title"]) for d in self.get("/documents")["documents"]}
        assert shown == {k: nfc(d.title) for k, d in self.docs.items()}, (shown, {k: d.title for k, d in self.docs.items()})
        assert set(self.get("/document-roles")["nonscientific"]) == {k for k, d in self.docs.items() if d.nonsci}

        # I4 connector get_check, and list_documents
        claim_of = {r["hyp_id"]: r["claim_id"] for r in listing["hypotheses"]}
        calls = [("list_documents", {"project": self.project})]
        calls += [("get_check", {"check_id": claim_of[c.hyp_id]}) for c in finished]
        results = connector(calls)
        (err, docs), rest = results[0], results[1:]
        assert not err, docs
        assert {d["id"]: nfc(d["title"]) for d in docs["documents"]} == shown
        for chk, (err, res) in zip(finished, rest):
            assert not err, res
            pred = preds[chk.hyp_id]
            assert pred.says(res["status"]), (chk.text, res["status"], pred.status)
            want = Counter((VERDICT_OF_GRADE[e.verdict], e.phrase, nfc(self.docs[d].title)) for _i, d, e in pred.counted)
            seen = Counter((e["grade"], nfc(e["quote"]), nfc(e["document"])) for e in res["evidence"] if e["counted"])
            assert seen == want, (chk.text, seen, want)
            assert all(nfc(e["document"]) in titles for e in res["evidence"])
            if len(chk.parts) > 1:
                assert all(same_status(a, p["status"]) for a, p in zip(pred.parts, res["parts"])), chk.text

        # I5 the evidence map
        m = self.get("/map")
        rows = {r["hyp_id"]: r for r in m["hypotheses"]}
        for chk in finished:
            if chk.hyp_id not in rows:
                continue
            pred, row = preds[chk.hyp_id], rows[chk.hyp_id]
            assert pred.says(row["status"]), (chk.text, row["status"], pred.status)
            assert row["docs_counted"] == pred.n_docs, (chk.text, row["docs_counted"], pred.n_docs)
            per_doc: dict = {}
            for _i, d, e in pred.counted:
                per_doc.setdefault(d, []).append(e.verdict)
            cells = m["cells"].get(chk.hyp_id, {})
            for did, verdicts in per_doc.items():
                cell = cells.get(did, {})
                assert cell.get("side") == side_of(set(verdicts)) and cell.get("excerpts") == len(verdicts), \
                    (chk.text, did, cell, verdicts)
            for did in set(cells) - set(per_doc):
                assert self.docs[did].nonsci, f"{chk.text!r}: the map shows {did} though nothing of it counts"

        # I6 CSV, and the command line's history
        text = self.api("GET", self.pq() + "/export.csv")[1].decode("utf-8-sig")
        done_ids = {c.hyp_id for c in finished}
        got = Counter((x["hyp_id"], x["claim_id"], x["verdict"], nfc(x["quote"]), nfc(x["source"]))
                      for x in csv.DictReader(io.StringIO(text)) if x["counted"] == "1" and x["hyp_id"] in done_ids)
        want = Counter()
        for chk in finished:
            page = pages[chk.hyp_id]
            for x in self.expected_items(chk, page):
                want[(chk.hyp_id, x["claim_id"], x["verdict"], x["phrase"], x["title"])] += 1
        assert got == want, f"the CSV's counted rows differ from the model's:\n got  {got - want}\n want {want - got}"
        every = Counter((x["hyp_id"], x["claim_id"], x["verdict"], x["counted"] == "1", nfc(x["quote"]), nfc(x["source"]))
                        for x in csv.DictReader(io.StringIO(text)) if x["hyp_id"] in done_ids)
        shown_rows = Counter()
        for chk in finished:
            page = pages[chk.hyp_id]
            for p in page["parts"]:
                graded = [it for it in p["passages"] if it["verdict"] or it["user_verdict"]]
                for it in graded:
                    shown_rows[(chk.hyp_id, p["claim_id"], it["verdict"] or "", bool(it["counted"]), nfc(it["quote"]),
                                nfc(self.docs[it["doc_id"]].title))] += 1
                if not graded:   # (a part with no judged excerpt has one blank row: `check_exports.export_rows`)
                    shown_rows[(chk.hyp_id, p["claim_id"], "", False, "", "")] += 1
        assert every == shown_rows, f"the CSV differs from the page:\n got  {every - shown_rows}\n want {shown_rows - every}"
        _, out, _ = self.cli(self.project, "history", "--limit", "1000")
        for h in json.loads(out):
            chk = next((c for c in finished if c.hyp_id == h["hyp_id"]), None)
            if chk is None:
                continue
            pred = preds[chk.hyp_id]
            assert pred.says(h["status"]) and (h["supports"], h["partly"], h["refutes"]) == (
                pred.verdicts["supports"], pred.verdicts["partially_supports"], pred.verdicts["refutes"]), (h, pred.verdicts)

        # I8 Excel summary and map
        st_, data = self.api("GET", self.pq() + "/export.xlsx")
        assert st_ == 200
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True)
        rows = list(wb["Summary"].iter_rows(values_only=True))
        head = list(rows[0])
        sheet = [dict(zip(head, r)) for r in rows[1:] if r[1]]
        got, waits = Counter(), 0
        for x in sheet:
            if x["Answer"] == TEXT_OF["waiting"]:
                waits += 1
                continue
            got[(nfc(x["Hypothesis"]), x["Answer"], x["Documents that support it"], x["Documents that partly support it"],
                 x["Documents that contradict it"], x["Excerpts that count"])] += 1
        assert waits == len(waiting), (waits, len(waiting))
        for chk in finished:
            pred = preds[chk.hyp_id]
            hit = next((k for k in got if k[0] == nfc(chk.text) and k[1] in pred.answers and k[2:] == (
                *pred.docs[:3], sum(pred.verdicts.values()))
                and got[k] > 0), None)
            assert hit, f"the Excel summary has no row for {chk.text!r} as the model says ({pred.answers}, {pred.docs}, {pred.verdicts})"
            got[hit] -= 1
        assert not +got, f"the Excel summary has rows the model does not say: {+got}"
        mrows = list(wb["Map"].iter_rows(values_only=True))
        mhead = list(mrows[0])
        got = Counter()
        for r in mrows[1:]:
            if r[0] and not str(r[0]).startswith("Key:") and r[1] != TEXT_OF["waiting"]:
                got[(nfc(r[0]), str(r[mhead.index("Documents it rests on")]))] += 1
        want = Counter((nfc(c.text), "1 (only one document)" if preds[c.hyp_id].n_docs == 1 else str(preds[c.hyp_id].n_docs))
                       for c in finished)
        assert got == want, f"the Excel map differs from the model:\n got  {got - want}\n want {want - got}"

        # I9 the per-hypothesis exports
        for chk in finished:
            page = pages[chk.hyp_id]
            pred = preds[chk.hyp_id]
            exp = self.get(f"/hypotheses/{chk.hyp_id}/export.json")
            assert pred.says(exp["status"]) and [same_status(a, p["status"]) for a, p in zip(pred.parts, exp["parts"])] \
                == [True] * len(pred.parts), (chk.text, exp["status"])
            rows = list(csv.DictReader(io.StringIO(self.api("GET", f"{self.pq()}/hypotheses/{chk.hyp_id}/export.csv")[1]
                                                  .decode("utf-8-sig"))))
            assert len(rows) == sum(len(p["passages"]) for p in page["parts"]), (chk.text, len(rows))

        # I11 the .qdpx (when no check waits: the parts answered so far are not predicted)
        if not waiting:
            st_, data = self.api("GET", self.pq() + "/export.qdpx")
            assert st_ == 200 and isinstance(data, bytes)
            self.read_qdpx(data, finished, pages)
        self.dirty = False


VERDICT_OF_GRADE = {"supports": "supports", "partially_supports": "partially_supports", "refutes": "refutes"}


# ---------------------------------------------------------------------------------------------------------------------
# The tests
# ---------------------------------------------------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _pilot_clean_up():
    """A pasted program that fails halfway never reaches `state.teardown()`: its server, its stand-ins and its folders
    are put away after the test, as the printed program would have done at its end."""
    yield
    for machine in list(PilotJourney.alive):
        machine.teardown()


def _report(label: str):
    n = max(PilotJourney.steps, 1)
    mb = (writemeter.written() - PilotJourney.wrote_before) / 1e6
    print(f"\npilot journey ({label}): {PilotJourney.examples} examples, {PilotJourney.steps} steps, "
          f"{PilotJourney.seconds:.1f} s ({PilotJourney.seconds / n:.2f} s per step), {mb:.0f} MB written")
    print("rules run: " + ", ".join(f"{k} {v}" for k, v in sorted(PilotJourney.ran.items())))
    print("steps per example: " + " ".join(str(n) for n in sorted(PilotJourney.lengths)))
    print("input shapes formed (examples): " + ", ".join(
        f"{k} {PilotJourney.shape_hits[k]}/{PilotJourney.examples}" for k in SHAPES))


def _begin():
    PilotJourney.examples = PilotJourney.steps = 0
    PilotJourney.ran = Counter()
    PilotJourney.shape_hits = Counter()
    PilotJourney.lengths = []
    PilotJourney.seconds = 0.0
    PilotJourney.wrote_before = writemeter.written()


def _enough_shapes():
    """From `pilot-ci` up: each input shape must have formed in its share of the examples, so that a later change to a
    strategy cannot drop a situation without anyone noticing."""
    short = []
    for k, (a, b, what) in SHAPES.items():
        need = math.ceil(PilotJourney.examples * a / b)
        if PilotJourney.shape_hits[k] < need:
            short.append(f"{k} ({what}): {PilotJourney.shape_hits[k]} of {PilotJourney.examples} examples, at least {need} wanted")
    assert not short, "input shapes below their minimum share:\n  " + "\n  ".join(short)


@pytest.mark.random
def test_pilot_journey():
    """A person's journey in any order: add documents, check, judge, rename, export, bring back in. Every view agrees."""
    _begin()
    run_state_machine_as_test(PilotJourney, settings=PROFILE)
    _report("pilot-long" if LONG else PROFILE_NAME)
    if PROFILE_NAME in ("pilot-ci", "pilot-25", "pilot-long"):
        _enough_shapes()


@pytest.mark.heavy
@pytest.mark.random
@pytest.mark.skipif(not LONG, reason="the long, exploring run: ENLENS_LONG_RANDOM=1")
def test_pilot_journey_long():
    _begin()
    run_state_machine_as_test(PilotJourney, settings=settings.get_profile("pilot-long"))
    _report("long")


def test_a_pasted_program_runs_outside_hypothesis():
    """The pattern for a regression test: the lines Hypothesis printed for a failing run, pasted as they were (this one
    is built from a passing run: a corpus, a claim checked on the command line, a split hypothesis)."""
    state = PilotJourney()
    state.corpus(stances=('for', 'against', 'silent'),
                 first_docs=[('Notes from the bay side', (('kelp', '', True, False, 5), ('gull', '', False, False, 5)), 'txt-lf'),
                             ('Harbour report, "north" pier', (('gull', '\U0001D518 ', True, True, 7),), 'txt-lf')],
                 refusal_via='cli', via='server', verdict='supports', place='last', mark=False)
    state.inv1_page_matches_model()
    state.inv2_list_matches_model()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.check(topics=('kelp', 'gull', 'caf\u00e9'), n=1, via='cli')
    state.inv1_page_matches_model()
    state.inv2_list_matches_model()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.check(topics=('gull', 'kelp', 'caf\u00e9'), n=2, via='cli')
    state.inv1_page_matches_model()
    state.inv2_list_matches_model()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.teardown()
