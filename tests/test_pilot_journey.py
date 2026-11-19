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
from hypothesis import strategies as st  # noqa: E402
from hypothesis.database import DirectoryBasedExampleDatabase  # noqa: E402
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule, run_state_machine_as_test  # noqa: E402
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
settings.register_profile("pilot-ci", max_examples=9, stateful_step_count=20, derandomize=True, database=None,
                          **_common)
settings.register_profile("pilot-25", max_examples=25, stateful_step_count=20, derandomize=True, database=None,
                          **_common)   # the size the spec first asked for: 49 s and 322 MB here
settings.register_profile("pilot-long", max_examples=300, stateful_step_count=40, derandomize=False, database=DB,
                          **_common)
PROFILE = settings.get_profile("pilot-long" if LONG else os.environ.get("ENLENS_PILOT_PROFILE")
                               or ("pilot-ci" if os.environ.get("CI") else "pilot-here"))

# ---------------------------------------------------------------------------------------------------------------------
# The words of the journey and the stand-in grader (plain Python: no ENLENS code)
# ---------------------------------------------------------------------------------------------------------------------
TOPICS = ("kelp", "gull", "café")
WORDS = {"S": "rose clearly", "P": "rose slightly", "R": "fell clearly", "W": "rose perhaps"}
PHRASE = {(topic, kind): f"{topic} numbers {words}" for topic in TOPICS for kind, words in WORDS.items()}
OUTCOME = {"R": ("refutes", 0.9), "S": ("supports", 0.9), "P": ("partially_supports", 0.9), "W": ("supports", 0.4)}
NOISE = ("", "\U0001D518 ", "\U0001F600\U0001F600 ", "Café ", "Café ", "naïve, \"quoted\" ")
TITLES = ("Notes from the bay side", 'Harbour report, "north" pier', "Café survey of the coast",
          "\U0001D518nicode field notes", "Notes from the bay side")
RENAMES = (*TITLES, 'Renamed, "with" a comma', "")
FILL = " The survey team walked the coast every morning and wrote down what they saw in plain words."
THRESHOLD = 0.6            # Settings' Strictness the machine sets: a grade of less than this does not count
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


def marker_in(text: str, topic: str):
    """The first kind (R, S, P, W) of this topic's words that stands in `text`: its NFC words and where it stands."""
    for kind in "RSPW":
        got = places(text, PHRASE[(topic, kind)])
        if got:
            return PHRASE[(topic, kind)], got
    return None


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
sentence = st.tuples(st.sampled_from(TOPICS), st.sampled_from("SPRW"), st.sampled_from(NOISE), st.booleans(),
                     st.booleans())   # topic, kind, noise, written twice, decomposed (NFD)
doc_s = st.tuples(st.sampled_from(TITLES), st.lists(sentence, max_size=3).map(tuple),
                  st.sampled_from(("txt-lf", "txt-crlf", "empty")))
via3 = st.sampled_from(("server", "cli", "connector"))
via2 = st.sampled_from(("server", "cli"))
topic_kind = st.tuples(st.sampled_from(TOPICS), st.sampled_from("SPRW"))
CODES = ("K1", "Kelp 2", "6.4", "Café")
DESCRIPTIONS = ("Kelp beds, gulls and rocks", 'Said "kelp" twice, with a comma', "Café culture by the harbour",
                "Naïve first notes")
code_s = st.tuples(st.sampled_from(CODES), st.sampled_from(DESCRIPTIONS), st.sampled_from(("", "G1", "Sea 2")),
                   st.sampled_from(("Sea life", "Port")))


class PilotJourney(RuleBasedStateMachine):
    """One example = one fresh project. `__init__` takes no argument and no fixture: it makes its own folders, guards
    and server; `teardown` closes the databases before it removes them."""

    made = 0          # projects made (a counter on the class: "Pilot n")
    examples = 0
    steps = 0
    seconds = 0.0
    wrote_before = 0
    ran: Counter = Counter()   # how often each rule ran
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
        self.tmp = Path(tempfile.mkdtemp(prefix="enlens-pilot-"))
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
        self.replayed = False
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

    def _stale(self):
        PilotJourney.steps += 1
        PilotJourney.ran[sys._getframe(1).f_code.co_name] += 1
        self._seen = None
        self.dirty = True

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

    def part_status(self, chk: Check, part: int) -> str:
        return part_status_of([e for d, e in self.eff(chk, part).items() if not self.docs[d].nonsci])

    def check_status(self, chk: Check) -> str:
        return check_status_of([self.part_status(chk, i) for i in range(len(chk.parts))], chk.queued)

    def finished(self) -> list[Check]:
        return [c for c in self.checks if c.queued is None]

    def new_hyp(self, before: set) -> dict:
        rows = [r for r in self.get("/hypotheses")["hypotheses"] if r["hyp_id"] not in before]
        assert len(rows) == 1, f"one new check expected, found {[r['text'] for r in rows]}"
        return rows[0]

    def hyp_ids(self) -> set:
        return {r["hyp_id"] for r in self.get("/hypotheses")["hypotheses"]}

    # -- R1 -------------------------------------------------------------------------------------------------------
    def make_offer(self, title, sentences, kind) -> Offer:
        self.file_n += 1
        name = f"f{self.file_n}.txt"
        if kind == "empty":
            return Offer(name, b"" if self.file_n % 2 else b"  \n", "", "")
        bits, decomposed = [], False
        for topic, k, noise, twice, nfd in sentences:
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

    @precondition(lambda self: len(self.docs) < MAX_DOCS)
    @rule(docs=st.lists(doc_s, min_size=1, max_size=3), via=via3)
    def add_documents(self, docs, via):
        """A person adds one to three small documents: through the app, the command line or Claude's connector."""
        self._stale()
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
        row = self.new_hyp(before) if proj == self.project else None
        if row is None:
            rows = [r for r in self.get("/hypotheses", proj=proj)["hypotheses"] if r["hyp_id"] not in before]
            assert len(rows) == 1
            row = rows[0]
        return Check(row["hyp_id"], row["claim_id"], text, tuple(parts), via, tuple(self.docs))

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

    @rule(topic=st.sampled_from(TOPICS), kind=st.sampled_from("SPRW"), via=via3)
    def check(self, topic, kind, via):
        """A person checks one claim."""
        self._stale()
        parts = [claim_text(topic, kind)]
        if not self.docs:
            return self.refused(parts, via)
        self.checks.append(self.make_check(parts, via))

    @precondition(lambda self: bool(self.docs))
    @rule(parts=st.lists(topic_kind, min_size=2, max_size=3))
    def check_split(self, parts):
        """A hypothesis in two or three parts, each one claim."""
        self._stale()
        texts = list(dict.fromkeys(claim_text(t, k) for t, k in parts))
        self.checks.append(self.make_check(texts, "server"))

    @precondition(lambda self: bool(self.docs) and not any(c.queued for c in self.checks))
    @rule(parts=st.lists(topic_kind, min_size=1, max_size=3), answer_now=st.integers(0, 3))
    def check_queued(self, parts, answer_now):
        """A check that waits for Claude Code (its parts are tasks in the queue); some parts are answered at once."""
        self._stale()
        texts = list(dict.fromkeys(claim_text(t, k) for t, k in parts))
        before = self.hyp_ids()
        self.call("PUT", "/api/settings", {"backend": "claude_code"})
        try:
            body = {"text": " ".join(texts), "k": 15, "per_doc": 5, "expand": False, "semantic": False,
                    "second_pass": False, "decompose": False, "parts": texts, "terms": [[] for _ in texts]}
            r = self.call("POST", self.pq() + "/checks", body)
        finally:
            self.call("PUT", "/api/settings", {"backend": "baseline"})
        end = time.time() + 15
        row = None
        while time.time() < end and row is None:
            rows = [x for x in self.get("/hypotheses")["hypotheses"] if x["hyp_id"] not in before]
            row = rows[0] if rows else None
            time.sleep(0.05)
        assert row is not None, "the waiting check was never listed"
        chk = Check(row["hyp_id"], row["claim_id"], " ".join(texts), tuple(texts), "queue", tuple(self.docs),
                    queued=len(texts), job_id=r["job"]["id"])
        self.checks.append(chk)
        if row["status"] != "waiting":
            # no excerpt shares a word with any part: nothing is queued, the check is finished at once
            assert row["status"] in ("unsupported", "no_passages"), row["status"]
            self.finish(chk.job_id)
            chk.queued = chk.job_id = None
            return
        self.answer(min(answer_now, len(texts)))

    # -- R5, R6 --------------------------------------------------------------------------------------------------
    def waiting(self) -> Check | None:
        return next((c for c in self.checks if c.queued), None)

    def answer(self, n: int):
        """Claude Code answers `n` of the waiting check's parts. The queue may hand over, first, the stronger-model
        re-read (`again`) of a part of a finished check that read uncertainly (a "rose perhaps" grade): the stand-in
        answers it as it answered before, and it does not count for this check."""
        from enlens_claims import home, mcp_server

        chk = self.waiting()
        if n <= 0 or chk is None:
            return
        n = min(n, chk.queued)
        ws = home.open_project(self.project)
        own = {f"check:{p['claim_id']}" for p in self.get(f"/hypotheses/{chk.hyp_id}")["parts"]}
        done, rounds = 0, 0
        while done < n:
            rounds += 1
            assert rounds <= 8, "the queue never handed over the waiting check's parts"
            got = mcp_server.queue_next_tasks(self.project, "check", n - done)
            assert got["tasks"], got
            answers = []
            for t in got["tasks"]:
                payload = json.loads(ws.query("SELECT payload_json FROM tasks WHERE task_id=?", (t["task_id"],))[0][0])
                answers.append({"task_id": t["task_id"],
                                "answer": {"evidence": evidence_for(payload["claim"], [p["text"] for p in payload["passages"]]),
                                           "rationale": "stand-in"}})
            res = mcp_server.queue_submit(got["claim"], answers)
            assert res["stored"] == len(answers) and not res["with_problems"], res
            done += sum(1 for t in got["tasks"] if t["task_id"] in own)
        chk.queued -= n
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
            time.sleep(0.05)
        assert self.api("GET", f"/api/jobs/{chk.job_id}")[1]["state"] not in ("queued", "running")
        self.checks.remove(chk)
        assert chk.hyp_id not in self.hyp_ids(), "a stopped check must leave nothing behind"

    # -- R7 ------------------------------------------------------------------------------------------------------
    def candidates(self):
        """(check, part, doc_id, topic) where a finished check can have been read and the words of its topic stand."""
        out = []
        for chk in self.finished():
            for i, claim in enumerate(chk.parts):
                topic = next(t for t in TOPICS if t in nfc(claim).lower())
                for did in chk.docs_then:
                    if marker_in(self.docs[did].text, topic):
                        out.append((chk, i, did, topic))
        return out

    @precondition(lambda self: bool(self.candidates()))
    @rule(item_i=st.integers(0, 9), verdict=st.sampled_from(("supports", "refutes", "not_relevant")),
          occurrence=st.integers(0, 1))
    def judge_myself(self, item_i, verdict, occurrence):
        """A person judges one excerpt themselves, pointing at the sentence (the place of the words they chose)."""
        self._stale()
        options = self.candidates()
        chk, i, did, topic = options[item_i % len(options)]
        page = self.get(f"/hypotheses/{chk.hyp_id}")
        part = page["parts"][i]
        item = next(it for it in part["passages"] if it["doc_id"] == did)
        found = marker_in(item["text"], topic)
        assert found, f"the words of {topic} are not in the excerpt of {did}"
        words, spots = found
        start, form = spots[min(occurrence, len(spots) - 1)]
        body = {"verdict": verdict}
        if verdict != "not_relevant":
            body.update(quote=item["text"][start:start + len(form)], quote_start=start)
        self.call("PUT", f"{self.pq()}/claims/{part['claim_id']}/judgements/{item['passage_id']}", body)
        chk.person[(i, did)] = (verdict, None if verdict == "not_relevant" else start,
                                None if verdict == "not_relevant" else words)

    # -- R8, R9 --------------------------------------------------------------------------------------------------
    @precondition(lambda self: bool(self.docs))
    @rule(doc_i=st.integers(0, 9), title=st.sampled_from(RENAMES))
    def rename_document(self, doc_i, title):
        """A person renames a document ("" gives back the title it had)."""
        self._stale()
        did = sorted(self.docs)[doc_i % len(self.docs)]
        self.call("PUT", f"{self.pq()}/documents/{did}/title", {"title": title})
        self.docs[did].title = title or self.docs[did].original

    @precondition(lambda self: bool(self.docs))
    @rule(doc_i=st.integers(0, 9), on=st.booleans())
    def mark_nonscientific(self, doc_i, on):
        """A person marks a document non-scientific (read and shown, never counted), or counts it again."""
        self._stale()
        did = sorted(self.docs)[doc_i % len(self.docs)]
        self.call("PUT", f"{self.pq()}/documents/{did}/nonscientific", {"nonscientific": on})
        self.docs[did].nonsci = on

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

    @precondition(lambda self: not any(c.queued for c in self.checks))
    @rule(via=via2, go_on_in_copy=st.booleans())
    def zip_round_trip(self, via, go_on_in_copy):
        """The project as a zip comes back in as a new project: everything the person can see is the same (and the
        copy can be the one they go on in: the project rename)."""
        self._stale()
        from enlens_claims import home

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

    # -- R11 -----------------------------------------------------------------------------------------------------
    @precondition(lambda self: bool(self.finished()))
    @rule(via=via2)
    def export_qdpx(self, via):
        """The project for NVivo, ATLAS.ti and MAXQDA: the selections are the words of the counted excerpts."""
        self._stale()
        if via == "server":
            st_, data = self.api("GET", self.pq() + "/export.qdpx")
            assert st_ == 200 and isinstance(data, bytes)
        else:
            out = self.tmp / f"out{self.batch_n}-{self.file_n}.qdpx"
            self.cli(self.project, "export-qdpx", str(out))
            data = out.read_bytes()
        self.read_qdpx(data)

    def read_qdpx(self, data: bytes):
        ns = {"q": "urn:QDA-XML:project:1.0"}
        zf = zipfile.ZipFile(io.BytesIO(data))
        root = ET.fromstring(zf.read("project.qde"))
        sources = root.findall("q:Sources/q:TextSource", ns)
        assert len(sources) == len(self.docs), (len(sources), len(self.docs))
        verdict_of = {}   # code guid -> (hypothesis code name, verdict word)
        top = [c for c in root.findall("q:CodeBook/q:Codes/q:Code", ns) if c.get("name") == "Hypotheses (ENLENS)"]
        for hyp in (top[0].findall("q:Code", ns) if top else []):
            for code in hyp.findall("q:Code", ns):
                verdict_of[code.get("guid")] = (hyp.get("name"), code.get("name"))
        got = Counter()
        for src in sources:
            body = zf.read("sources/" + src.get("plainTextPath").split("//")[-1]).decode("utf-8")
            for sel in src.findall("q:PlainTextSelection", ns):
                for ref in sel.findall("q:Coding/q:CodeRef", ns):
                    if ref.get("targetGUID") in verdict_of:
                        a, b = int(sel.get("startPosition")), int(sel.get("endPosition"))
                        hyp, word = verdict_of[ref.get("targetGUID")]
                        # (a source is found by the document id in its Description: two documents with one title
                        # are named "Title" and "Title (2)" in the file)
                        did = src.find("q:Description", ns).text.split()[-1]
                        got[(hyp, word, did, nfc(body[a:b]), a)] += 1
        want = Counter()
        listing, pages = self.rows_and_pages()
        for page in pages.values():
            for part in page["parts"]:
                for it in part["passages"]:
                    if it["counted"] and it["verdict"] in GRADES:
                        name = " ".join(page["text"].split())
                        name = name if len(name) <= 90 else name[:89].rstrip() + "…"
                        want[(name, VERDICT_WORD[it["verdict"]], it["doc_id"], nfc(it["quote"]),
                              it["doc_start"] + it["quote_start"])] += 1
        assert got == want, f"the .qdpx selections are not the counted excerpts:\n got  {got}\n want {want}"

    # -- R12 -----------------------------------------------------------------------------------------------------
    @precondition(lambda self: len(self.codebooks) < 2)
    @rule(codes=st.lists(code_s, min_size=1, max_size=4), via=st.sampled_from(("qdc", "qdpx")))
    def codebook_round_trip(self, codes, via):
        """A codebook goes out as .qdc (or inside a .qdpx) and comes back in under another name: the same codes,
        descriptions and groups."""
        self._stale()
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
    @precondition(lambda self: not self.replayed and bool(self.finished()) and bool(self.docs))
    @rule(seed=st.integers(0, 1000))
    def replay_in_other_order(self, seed):
        """The same files in another order, in a second project, and the same checks again: the same readings."""
        self._stale()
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
    @precondition(lambda self: bool(self.finished()))
    @rule(check_i=st.integers(0, 9), via=via3)
    def repeat_check(self, check_i, via):
        """The same check twice: the same readings of the same excerpts."""
        self._stale()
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

    # -----------------------------------------------------------------------------------------------------------
    # Invariants (after every step; one method each, so that a printed program calls the same ones)
    # -----------------------------------------------------------------------------------------------------------
    @invariant()
    def inv1_page_matches_model(self):
        """I1: the result page says what the model says: status, part statuses, verdicts, what counts, the words."""
        listing, pages = self.rows_and_pages()
        for chk in self.checks:
            page = pages[chk.hyp_id]
            want = self.check_status(chk)
            assert same_status(want, page["status"]), f"{chk.text!r}: the page says {page['status']}, the model {want}"
            if chk.queued:
                continue
            assert len(page["parts"]) == len(chk.parts), (chk.text, len(page["parts"]))
            for i, part in enumerate(page["parts"]):
                assert same_status(self.part_status(chk, i), part["status"]), \
                    f"{chk.text!r} part {i}: the page says {part['status']}, the model {self.part_status(chk, i)}"
                eff = self.eff(chk, i)
                shown = {it["doc_id"]: it for it in part["passages"]}
                assert set(shown) <= set(chk.docs_then), (set(shown), chk.docs_then)
                for did, e in eff.items():
                    assert did in shown, f"{chk.text!r} part {i}: the excerpt of {did} was not read"
                for did, it in shown.items():
                    e = eff.get(did)
                    assert it["verdict"] == (e.verdict if e else None), \
                        f"{chk.text!r} part {i} {did}: verdict {it['verdict']!r}, the model {e and e.verdict!r}"
                    counted = bool(e and e.confidence >= THRESHOLD and not self.docs[did].nonsci)
                    assert bool(it["counted"]) == counted, f"{chk.text!r} part {i} {did}: counted {it['counted']}, model {counted}"
                    assert nfc(it["title"]) == nfc(self.docs[did].title), (it["title"], self.docs[did].title)
                    if e:
                        assert it["quote_start"] is not None and it["quote_end"] is not None, (chk.text, did, it)
                        assert nfc(it["text"][it["quote_start"]:it["quote_end"]]) == e.phrase == nfc(it["quote"]), \
                            f"{chk.text!r} part {i} {did}: the quote is {it['quote']!r} at {it['quote_start']}"
                        if e.by_person:
                            assert it["quote_start"] == e.start, f"{chk.text!r}: chosen place {e.start}, kept {it['quote_start']}"

    @invariant()
    def inv2_list_matches_page(self):
        """I2: the list has one row per check and says what each page says."""
        listing, pages = self.rows_and_pages()
        rows = listing["hypotheses"]
        assert sorted(r["hyp_id"] for r in rows) == sorted(c.hyp_id for c in self.checks)
        for r in rows:
            page = pages[r["hyp_id"]]
            assert r["status"] == page["status"], (r["text"], r["status"], page["status"])
            counted = Counter(it["verdict"] for p in page["parts"] for it in p["passages"] if it["counted"])
            assert (r["supports"], r["partly"], r["refutes"]) == (counted["supports"], counted["partially_supports"],
                                                                 counted["refutes"]), (r["text"], r, counted)
            b = page["balance"]
            assert (r["docs_supporting"], r["docs_partly"], r["docs_refuting"]) == (
                b["docs_supporting"], b["docs_partly"], b["docs_refuting"]), (r["text"], r, b)
        assert listing["counts"] == dict(Counter(r["status"] for r in rows)), listing["counts"]

    @invariant()
    def inv3_connector_list(self):
        """I3: what Claude is told in `list_checks` is what the list says."""
        listing, pages = self.rows_and_pages()
        [(err, res)] = connector([("list_checks", {"project": self.project, "limit": 100})])
        assert not err, res
        assert Counter((c["claim"], c["status"]) for c in res["checks"]) == Counter(
            (r["text"], r["status"]) for r in listing["hypotheses"]), res["checks"]

    @invariant()
    def inv4_other_views(self):
        """I4 to I10 (after a step that changed results): get_check, the map, the CSV, `history`, the Excel summary,
        the per-hypothesis exports, the documents and their titles."""
        if not self.dirty:
            return
        listing, pages = self.rows_and_pages()
        done = [r for r in listing["hypotheses"] if r["status"] != "waiting"]
        titles = {nfc(d.title) for d in self.docs.values()}

        # I10 documents
        shown = {d["doc_id"]: nfc(d["title"]) for d in self.get("/documents")["documents"]}
        assert shown == {k: nfc(d.title) for k, d in self.docs.items()}, (shown, {k: d.title for k, d in self.docs.items()})
        assert set(self.get("/document-roles")["nonscientific"]) == {k for k, d in self.docs.items() if d.nonsci}

        # I4 connector get_check, and list_documents
        calls = [("list_documents", {"project": self.project})]
        calls += [("get_check", {"check_id": c["claim_id"]}) for c in done]
        results = connector(calls)
        (err, docs), rest = results[0], results[1:]
        assert not err, docs
        assert {d["id"]: nfc(d["title"]) for d in docs["documents"]} == shown
        for r, (err, res) in zip(done, rest):
            assert not err, res
            page = pages[r["hyp_id"]]
            assert res["status"] == page["status"], (r["text"], res["status"], page["status"])
            counted = Counter((it["verdict"], nfc(it["quote"]), nfc(it["title"]))
                              for p in page["parts"] for it in p["passages"] if it["counted"])
            seen = Counter((e["grade"], nfc(e["quote"]), nfc(e["document"])) for e in res["evidence"] if e["counted"])
            assert seen == counted, (r["text"], seen, counted)
            assert all(nfc(e["document"]) in titles for e in res["evidence"])
            if len(page["parts"]) > 1:
                assert [p["status"] for p in res["parts"]] == [p["status"] for p in page["parts"]], r["text"]

        # I5 the evidence map
        m = self.get("/map")
        rows = {r["hyp_id"]: r for r in m["hypotheses"]}
        for r in done:
            if r["hyp_id"] not in rows:
                continue
            page, row = pages[r["hyp_id"]], rows[r["hyp_id"]]
            assert row["status"] == r["status"], (r["text"], row["status"], r["status"])
            assert row["docs_counted"] == page["balance"]["docs_counted"], (r["text"], row["docs_counted"])
            per_doc: dict = {}
            for p in page["parts"]:
                for it in p["passages"]:
                    if it["counted"]:
                        per_doc.setdefault(it["doc_id"], set()).add(it["verdict"])
            cells = m["cells"].get(r["hyp_id"], {})
            for did, verdicts in per_doc.items():
                assert cells.get(did, {}).get("side") == side_of(verdicts), (r["text"], did, cells.get(did), verdicts)
            for did in set(cells) - set(per_doc):
                assert self.docs[did].nonsci, f"{r['text']!r}: the map shows {did} though nothing of it counts"

        # I6 CSV, and the command line's history
        text = self.api("GET", self.pq() + "/export.csv")[1].decode("utf-8-sig")
        got = Counter((x["hyp_id"], x["claim_id"], x["verdict"], x["counted"] == "1", nfc(x["quote"]), nfc(x["source"]))
                      for x in csv.DictReader(io.StringIO(text)))
        want = Counter()
        for page in pages.values():
            for p in page["parts"]:
                graded = [it for it in p["passages"] if it["verdict"] or it["user_verdict"]]
                for it in graded:
                    want[(page["hyp_id"], p["claim_id"], it["verdict"] or "", bool(it["counted"]),
                          nfc(it["quote"]), nfc(it["title"]))] += 1
                if not graded:   # (a part with no judged excerpt has one blank row: `check_exports.export_rows`)
                    want[(page["hyp_id"], p["claim_id"], "", False, "", "")] += 1
        assert got == want, f"the CSV differs:\n got  {got - want}\n want {want - got}"
        _, out, _ = self.cli(self.project, "history", "--limit", "1000")
        for h in json.loads(out):
            r = next(x for x in listing["hypotheses"] if x["hyp_id"] == h["hyp_id"])
            assert (h["status"], h["supports"], h["partly"], h["refutes"]) == (r["status"], r["supports"], r["partly"],
                                                                              r["refutes"]), (h, r)

        # I8 Excel summary and map
        st_, data = self.api("GET", self.pq() + "/export.xlsx")
        assert st_ == 200
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True)
        rows = list(wb["Summary"].iter_rows(values_only=True))
        head = list(rows[0])
        sheet = [dict(zip(head, r)) for r in rows[1:] if r[1]]
        got = Counter((nfc(x["Hypothesis"]), x["Answer"], x["Documents that support it"], x["Documents that partly support it"],
                       x["Documents that contradict it"], x["Excerpts that count"]) for x in sheet)
        want = Counter()
        for page in pages.values():
            b = page["balance"]
            n = sum(1 for p in page["parts"] for it in p["passages"] if it["counted"])
            want[(nfc(page["text"]), page["status_text"], b["docs_supporting"], b["docs_partly"], b["docs_refuting"], n)] += 1
        assert got == want, f"the Excel summary differs:\n got  {got - want}\n want {want - got}"
        mrows = list(wb["Map"].iter_rows(values_only=True))
        mhead = list(mrows[0])
        got = Counter()
        for r in mrows[1:]:
            if r[0] and not str(r[0]).startswith("Key:"):
                got[(nfc(r[0]), str(r[mhead.index("Documents it rests on")]))] += 1
        want = Counter()
        for page in pages.values():
            n = page["balance"]["docs_counted"]
            want[(nfc(page["text"]), "1 (only one document)" if n == 1 else str(n))] += 1
        assert got == want, f"the Excel map differs:\n got  {got - want}\n want {want - got}"

        # I9 the per-hypothesis exports
        for r in done:
            page = pages[r["hyp_id"]]
            exp = self.get(f"/hypotheses/{r['hyp_id']}/export.json")
            assert exp["status"] == page["status"] and [p["status"] for p in exp["parts"]] == [p["status"] for p in page["parts"]]
            rows = list(csv.DictReader(io.StringIO(self.api("GET", f"{self.pq()}/hypotheses/{r['hyp_id']}/export.csv")[1]
                                                  .decode("utf-8-sig"))))
            assert len(rows) == sum(len(p["passages"]) for p in page["parts"]), (r["text"], len(rows))
        self.dirty = False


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


def _begin():
    PilotJourney.examples = PilotJourney.steps = 0
    PilotJourney.ran = Counter()
    PilotJourney.seconds = 0.0
    PilotJourney.wrote_before = writemeter.written()


@pytest.mark.random
def test_pilot_journey():
    """A person's journey in any order: add documents, check, judge, rename, export, bring back in. Every view agrees."""
    _begin()
    run_state_machine_as_test(PilotJourney, settings=PROFILE)
    _report("pilot-long" if LONG else "profile")


@pytest.mark.heavy
@pytest.mark.random
@pytest.mark.skipif(not LONG, reason="the long, exploring run: ENLENS_LONG_RANDOM=1")
def test_pilot_journey_long():
    _begin()
    run_state_machine_as_test(PilotJourney, settings=settings.get_profile("pilot-long"))
    _report("long")


def test_a_pasted_program_runs_outside_hypothesis():
    """The pattern for a regression test: the lines Hypothesis printed for a failing run, pasted as they were (this one
    is built from a passing run: a document through the app, a claim checked on the command line, a `.qdpx`)."""
    state = PilotJourney()
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.add_documents(docs=[('Notes from the bay side', (('kelp', 'S', '', False, False),), 'txt-lf')], via='server')
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.check(topic='kelp', kind='S', via='cli')
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.export_qdpx(via='cli')
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.teardown()
