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
import functools
import hashlib
import io
import json
import math
import os
import random
import re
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

from helpers import same_programs_alone  # noqa: E402
from hypothesis import HealthCheck, Phase, settings  # noqa: E402
from hypothesis import event, strategies as st  # noqa: E402
from hypothesis.database import DirectoryBasedExampleDatabase  # noqa: E402
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, precondition, rule, run_state_machine_as_test  # noqa: E402
from mcp import Client  # noqa: E402

import writemeter  # noqa: E402  (tools/, on the path through conftest)
from test_app import Api  # noqa: E402

# ---------------------------------------------------------------------------------------------------------------------
# Settings. Four sizes, by where the test runs and what it is for:
#   pilot-ci    the CI run on Linux and macOS (about 20 s here): derandomised, so the same programs every run: a fixed
#               regression test. Never shrinks (a failure prints the program and its @reproduce_failure blob as found).
#   pilot-win   the CI run on Windows (runners are about 11 times slower than this Mac): the same, smaller.
#   pilot-long  the bug-finding run (`ENLENS_LONG_RANDOM=1`, the nightly job): random seeds, never derandomised, about
#               8 minutes here. On a failure the output holds the program and the @reproduce_failure blob (no seed is
#               set by this file: the blob is what reproduces it). Never shrinks on CI.
#   pilot-here / pilot-tiny / pilot-25   a person's local runs and measuring (`ENLENS_PILOT_PROFILE=<name>`);
#               `pilot-custom` is sized by `ENLENS_PILOT_SIZE=<max_examples>,<steps>`.
# Locally a failure is shrunk, for at most ENLENS_PILOT_SHRINK_SECONDS (60) and ENLENS_PILOT_SHRINK_MB (300) of writes
# (`_cap_shrinking`); the best failing program found by then is printed.
# ---------------------------------------------------------------------------------------------------------------------
LONG = "1" in (os.environ.get("ENLENS_LONG_RANDOM"), os.environ.get("ENLENS_L2_LONG"))  # as tests/test_roles_random.py
CI = bool(os.environ.get("CI"))
DB = DirectoryBasedExampleDatabase(str(Path(__file__).resolve().parent.parent / ".pytest_cache" / "hypothesis"))
# ENLENS_PILOT_NO_SHRINK=1, or CI: stop at the first failing program (CI is a fixed regression test and a nightly hunt:
# the program is wanted as found, and shrinking costs minutes and gigabytes on a slow runner)
SHRINKS = not (CI or os.environ.get("ENLENS_PILOT_NO_SHRINK"))
# (no `explain` phase: it traces every line of every library the test touches, and a step here takes seconds under it)
_phases = (Phase.explicit, Phase.reuse, Phase.generate, Phase.target) + ((Phase.shrink,) if SHRINKS else ())
_common = dict(deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large], print_blob=True,
               phases=_phases)
_custom = [int(x) for x in (os.environ.get("ENLENS_PILOT_SIZE") or "2,30").split(",")]
settings.register_profile("pilot-tiny", max_examples=3, stateful_step_count=8, derandomize=True, database=None, **_common)
settings.register_profile("pilot-here", max_examples=6, stateful_step_count=15, derandomize=True, database=None, **_common)
settings.register_profile("pilot-ci", max_examples=3, stateful_step_count=30, derandomize=True, database=None, **_common)
settings.register_profile("pilot-win", max_examples=3, stateful_step_count=12, derandomize=True, database=None, **_common)
settings.register_profile("pilot-25", max_examples=25, stateful_step_count=25, derandomize=True, database=None, **_common)
settings.register_profile("pilot-custom", max_examples=_custom[0], stateful_step_count=_custom[1], derandomize=True,
                          database=None, **_common)
settings.register_profile("pilot-long", max_examples=70, stateful_step_count=25, derandomize=False, database=DB, **_common)
PROFILE_NAME = ("pilot-long" if LONG else os.environ.get("ENLENS_PILOT_PROFILE")
                or (("pilot-win" if os.name == "nt" else "pilot-ci") if CI else "pilot-here"))
PROFILE = settings.get_profile(PROFILE_NAME)

# ---------------------------------------------------------------------------------------------------------------------
# The words of the journey and the stand-in grader (plain Python: no ENLENS code)
# ---------------------------------------------------------------------------------------------------------------------
TOPICS = ("kelp", "gull", "café")
WORDS = {"S": "rose clearly", "P": "rose slightly", "R": "fell clearly", "W": "rose perhaps"}
PHRASE = {(topic, kind): f"{topic} numbers {words}" for topic in TOPICS for kind, words in WORDS.items()}
# (the certainties stand on the edges of the three bands, high from 0.8, medium from 0.6, and a grade counts from the
# strictness 0.6: "S" is high, "R" just high, "P" just medium and just counting, "W" low and not counting)
OUTCOME = {"R": ("refutes", 0.8), "S": ("supports", 0.9), "P": ("partially_supports", 0.6), "W": ("supports", 0.4)}
# (the first of each list is what Hypothesis tries first: the ones that matter come first, a character outside the basic
# plane in half the noise and in two titles of six; written twice in two of three marker sentences)
NOISE = ("\U0001D518 ", "", "\U0001F600\U0001F600 ", "Caf\u00e9 ", "\U0001D518 ", "na\u00efve, \"quoted\" ")
TITLES = ("\U0001D518nicode field notes", "Notes from the bay side", 'Harbour report, "north" pier',
          "Caf\u00e9 survey of the coast", "\U0001D518 harbour log, north pier", "Notes from the bay side",
          # (more than 60 characters: the Excel map cuts a column heading at 60)
          "A long field survey of the bay and the harbour coast, with the kelp counts and the gull notes of the pier")
RENAMES = (*TITLES, 'Renamed, "with" a comma', "")
TWICE = (True, True, False)
FILL = " The survey team walked the coast every morning and wrote down what they saw in plain words."
THRESHOLD = 0.6            # Settings' Strictness the machine sets: a grade of less than this does not count
MAX_CHECKS = 8             # (a check is a page, a row, a CSV row...: the views get dearer with each; the 8th is the corpus's claim that finds nothing)
MAX_DOCS = 12              # under k=15: every document's one passage is read (retrieval cut-offs are not in this pilot)
# what a person reads for a judgement (check_exports.JUDGEMENT_TEXT)
JT = {"supports": "Supports", "partially_supports": "Partly supports", "refutes": "Contradicts",
      None: "Not about the hypothesis", "not_relevant": "Not about the hypothesis"}
GRADES = ("supports", "partially_supports", "refutes")
# the words of an answer (verdicts.STATUS_TEXT), for the Excel Summary's "Answer counting non-scientific documents"
STATUS_WORDS = {"supported": "Supported by your documents", "partially_supported": "Partly supported",
                "contested": "Mixed evidence", "contradicted": "Contradicted by your documents",
                "unsupported": "No evidence found", "uncertain": "Only uncertain evidence",
                "not_checked": "Not finished yet", "no_passages": "Nothing in your documents matched",
                "failed": "The check did not work", "waiting": "Waiting for Claude Code"}
# the columns of the two CSV files, in order (A3.2): what a person finds in the header row
HYPOTHESIS_CSV = ("hypothesis", "status", "part", "claim", "part_status", "verdict", "ai_verdict", "confidence", "counted",
                  "user_verdict", "user_note", "quote", "source", "page", "location", "found_by", "note", "assessment")
RESULTS_CSV = ("hyp_id", "claim_id", "checked_at", "hypothesis", "part", "claim", "framework", "target", "status",
               "part_status", "model", "verdict", "ai_verdict", "confidence", "counted", "user_verdict", "user_note", "quote",
               "source", "page", "location", "found_by", "note")
# what the Key row of the Excel Map calls each side: its symbols are read from the sheet (a cell is "", "+ 2", or
# "[+ 2]" when it does not count)
MAP_KEY_WORDS = {"supports": "supports", "partly": "partly supports", "refutes": "contradicts", "both": "both"}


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


# a claim whose words no document holds (none of the topics, none of the words of the others): its part finds no excerpt
NO_EXCERPT = "Seals vanished offshore."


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
# REFI-QDA files, checked by hand (A3.10): no schema is vendored; these are the tags and attributes of the standard that
# the export writes, and the children each may hold, in order
# ---------------------------------------------------------------------------------------------------------------------
QDA = "urn:QDA-XML:project:1.0"
QDC = "urn:QDA-XML:codebook:1.0"
#           tag: (attributes it must have, attributes it may have, the children it may hold, in this order)
REFI = {"Project": ({"name", "origin", "creatingUserGUID", "creationDateTime"}, set(), ("Users", "CodeBook", "Sources", "Notes")),
        "Users": (set(), set(), ("User",)),
        "User": ({"guid", "name"}, set(), ()),
        "CodeBook": (set(), {"origin"}, ("Codes",)),
        "Codes": (set(), set(), ("Code",)),
        "Code": ({"guid", "name", "isCodable"}, {"color"}, ("Description", "NoteRef", "Code")),
        "Description": (set(), set(), ()),
        "Sources": (set(), set(), ("TextSource",)),
        "TextSource": ({"guid", "name", "plainTextPath", "creatingUser", "creationDateTime"}, set(),
                       ("Description", "PlainTextSelection", "NoteRef")),
        "PlainTextSelection": ({"guid", "name", "startPosition", "endPosition", "creatingUser", "creationDateTime"}, set(),
                               ("Description", "Coding", "NoteRef")),
        "Coding": ({"guid", "creatingUser", "creationDateTime"}, set(), ("CodeRef",)),
        "CodeRef": ({"targetGUID"}, set(), ()),
        "NoteRef": ({"targetGUID"}, set(), ()),
        "Notes": (set(), set(), ("Note",)),
        "Note": ({"guid", "name", "creatingUser", "creationDateTime"}, set(), ("PlainTextContent",)),
        "PlainTextContent": (set(), set(), ())}
XSD_DATETIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d+)?(Z|[+-]\d\d:\d\d)?")


def refi_structure(root: ET.Element, ns: str, texts: dict | None = None) -> dict:
    """A REFI-QDA file is well formed as far as an importer needs: the namespace and root, only the tags and attributes
    the standard has, in its order, unique guids, every user and target a reference resolves to, dates as xsd:dateTime,
    positions inside the source text. Returns what the file holds, by kind of element, for the CLI summary."""
    assert root.tag == f"{{{ns}}}" + ("Project" if ns == QDA else "CodeBook"), root.tag
    guids: list = []
    held = Counter()

    def walk(el, path):
        tag = el.tag.split("}")[-1]
        assert el.tag == f"{{{ns}}}{tag}", f"{path}: {el.tag} is not in the namespace {ns}"
        if ns == QDC and tag == "CodeBook":
            need, may, kids = set(), {"origin"}, ("Codes",)
        else:
            assert tag in REFI, f"{path}: the tag {tag} is not one of the standard's"
            need, may, kids = REFI[tag]
        assert need <= set(el.attrib) <= need | may, f"{path}: {tag} has the attributes {sorted(el.attrib)}, wants {sorted(need)} (and {sorted(may)})"
        if "guid" in el.attrib:
            guids.append(el.get("guid"))
        for key in ("creationDateTime",):
            assert key not in el.attrib or XSD_DATETIME.fullmatch(el.get(key)), (path, el.get(key))
        order = [kids.index(c.tag.split("}")[-1]) for c in el if c.tag.split("}")[-1] in kids]
        assert len(order) == len(el) and order == sorted(order), f"{path}: {tag} holds {[c.tag.split('}')[-1] for c in el]}, may hold {kids} in that order"
        held[tag] += 1
        for c in el:
            walk(c, f"{path}/{c.tag.split('}')[-1]}")

    walk(root, "")
    assert len(guids) == len(set(guids)), f"guids used twice: {sorted(g for g, n in Counter(guids).items() if n > 1)}"
    q = lambda t: f"{{{ns}}}{t}"  # noqa: E731
    codes = {c.get("guid"): c for c in root.iter(q("Code"))}
    for c in codes.values():   # a code that holds codes is not codable, one that holds none is
        assert c.get("isCodable") == ("false" if c.find(q("Code")) is not None else "true"), (c.get("name"), c.get("isCodable"))
    if ns == QDC:
        return held
    users = {u.get("guid") for u in root.iter(q("User"))}
    notes = {n.get("guid") for n in root.iter(q("Note"))}
    assert users, "no users: nothing says who made what"
    assert root.get("creatingUserGUID") in users
    for el in root.iter():
        for key in ("creatingUser",):
            assert key not in el.attrib or el.get(key) in users, f"{el.tag} says it was made by {el.get(key)}, who is no user"
    for ref in root.iter(q("CodeRef")):
        assert ref.get("targetGUID") in codes, "a coding of a code that is not there"
        assert codes[ref.get("targetGUID")].get("isCodable") == "true", "a coding of a code that cannot be coded"
    for ref in root.iter(q("NoteRef")):
        assert ref.get("targetGUID") in notes, "a reference to a note that is not there"
    for sel in root.iter(q("PlainTextSelection")):
        a, b = int(sel.get("startPosition")), int(sel.get("endPosition"))
        assert 0 <= a < b, (sel.get("name"), a, b)
        if texts is not None:
            src = next(t for t in root.iter(q("TextSource")) if sel in list(t))
            assert b <= len(texts[src.get("guid")]), (sel.get("name"), b, len(texts[src.get("guid")]))
    for n in root.iter(q("Note")):
        assert (n.find(q("PlainTextContent")).text or "").strip(), "a note without words"
    for c in root.iter(q("Code")):
        if c.get("color") is not None:
            assert re.fullmatch(r"#[0-9A-Fa-f]{6}", c.get("color")), c.get("color")
    return held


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
@functools.lru_cache(maxsize=1)
def _connector_server():
    """The connector's server, made once per process, as the one Claude starts and keeps: it holds no project and no
    settings (each call reads them), and describing its tools again for each group of calls was a tenth of a journey."""
    from enlens_claims.mcp_server import build_server

    return build_server()


def connector(calls: list[tuple[str, dict]]) -> list[tuple[bool, object]]:
    async def run():
        out = []
        async with Client(_connector_server()) as c:
            for tool, args in calls:
                r = await c.call_tool(tool, args)
                text = r.content[0].text if r.content else ""
                out.append((bool(r.is_error), text if r.is_error else json.loads(text)))
        return out

    return asyncio.run(run())


def connector_check(project: str, claim: str):
    """`start_check`, the stand-in's grades, `submit_grades`: one session. Returns (error?, start answer, submit answer)."""
    async def run():
        async with Client(_connector_server()) as c:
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
    """What the model says the result page shows for one check: its statuses and which excerpts count (the page is the
    one place no other view shows these: every view shares one combining rule)."""
    status: str
    parts: list
    counted: list       # (part, doc_id, Eff)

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
        self.expect = None
        self.prev = None
        self.loo = False
        self.added: dict[str, str] = {}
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

    def _stale(self, dirty: bool = True, expect=None):
        """A step begins: the views are looked at afresh; `dirty` when it changes results or titles (the dear views run)."""
        PilotJourney.steps += 1
        self.n_steps += 1
        self.count[sys._getframe(1).f_code.co_name] += 1
        PilotJourney.ran[sys._getframe(1).f_code.co_name] += 1
        self._seen = None
        self.dirty = self.dirty or dirty
        self.expect = expect   # what the step must leave as it was (A2.7): "same", ("rename", doc, title), "judge"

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
        counted = [(i, d, e) for i, eff in enumerate(effs) for d, e in eff.items()
                   if e.confidence >= THRESHOLD and not self.docs[d].nonsci]
        return Pred(check_status_of(parts, chk.queued), parts, counted)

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

    def note_shapes(self):
        """Which input shapes have formed in this example (counted when the views are compared with them present)."""
        found = set()
        listing, pages = self.rows_and_pages()
        for chk in self.finished():
            page = pages[chk.hyp_id]
            pred = self.predict(chk)
            for part in page["parts"]:
                for it in part["passages"]:
                    if it["counted"] and it["verdict"] in GRADES:
                        if any(ord(c) > 0xFFFF for c in it["text"][:it["quote_start"]]):
                            found.add("H1")
                        doc = self.docs[it["doc_id"]]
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
        self.checks.append(self.make_check([NO_EXCERPT], refusal_via))   # A3.12: a part that finds no excerpt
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
        """A person stops the waiting check half-way: with nothing answered it leaves nothing behind; with a part answered it
        is kept, the parts not read marked stopped (the person deletes it here, so that the journey goes on without it)."""
        self._stale()
        chk = self.waiting()
        answered = [p["claim_id"] for p in self.get(f"/hypotheses/{chk.hyp_id}")["parts"] if any(x["ai_read"] for x in p.get("passages") or [])]
        self.call("POST", f"/api/jobs/{chk.job_id}/cancel", {})
        end = time.time() + 15
        while time.time() < end and self.api("GET", f"/api/jobs/{chk.job_id}")[1]["state"] in ("queued", "running"):
            time.sleep(0.02)
        assert self.api("GET", f"/api/jobs/{chk.job_id}")[1]["state"] not in ("queued", "running")
        self.checks.remove(chk)
        if answered:
            parts = {p["claim_id"]: p for p in self.get(f"/hypotheses/{chk.hyp_id}")["parts"]}
            assert all(parts[c]["round_status"] == "done" for c in answered), "Stop took an answer away"
            assert any((p.get("ended") or {}).get("how") == "stopped" for p in parts.values()), "no part says it was stopped"
            self.call("DELETE", self.pq() + f"/hypotheses/{chk.hyp_id}")
        assert chk.hyp_id not in self.hyp_ids(), "a stopped check nobody answered must leave nothing behind"

    # -- R7 ------------------------------------------------------------------------------------------------------
    def candidates(self):
        """(check, part, doc_id, topic, twice) where a finished check can have been read and the words of its topic
        stand (twice: they stand more than once in the document)."""
        out = []
        for chk in self.finished():
            for i, claim in enumerate(chk.parts):
                topic = next((t for t in TOPICS if t in nfc(claim).lower()), None)
                if topic is None:   # (a claim that finds no excerpt: nothing to judge)
                    continue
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
        self._stale(expect="judge")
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
        self.expect = ("rename", did, self.docs[did].title)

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

        self._stale(dirty=go_on_in_copy, expect="same")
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
    def read_qdpx(self, data: bytes, pages: dict, roles: set):
        """The project for NVivo, ATLAS.ti and MAXQDA agrees with the result pages (A2.3): every counted excerpt has one
        selection on its verdict code, at the place and with the words the page says, described as the page words it;
        each hypothesis code says the answer; a Non-scientific document says so; nothing else is coded under the
        hypotheses' codes."""
        ns = {"q": "urn:QDA-XML:project:1.0"}
        zf = zipfile.ZipFile(io.BytesIO(data))
        raw = zf.read("project.qde")
        assert raw.startswith(b"<?xml"), raw[:20]
        root = ET.fromstring(raw)
        assert all(c.get("guid") for c in root.iter("{urn:QDA-XML:project:1.0}Code")), "a code without a guid"
        sources = root.findall("q:Sources/q:TextSource", ns)
        assert len(sources) == len(self.docs), (len(sources), len(self.docs))
        texts = {s.get("guid"): zf.read("sources/" + s.get("plainTextPath").split("//")[-1]).decode("utf-8") for s in sources}
        assert sorted(zf.namelist()) == sorted(["project.qde"] + [f"sources/{g}.txt" for g in texts]), zf.namelist()
        refi_structure(root, QDA, texts)   # A3.10
        self.check_qdpx_extras(root, ns)
        verdict_of, branch, answers = {}, set(), Counter()   # code guid -> (hypothesis code name, verdict word)
        top = [c for c in root.findall("q:CodeBook/q:Codes/q:Code", ns) if c.get("name") == "Hypotheses (ENLENS)"]
        for hyp in (top[0].findall("q:Code", ns) if top else []):
            branch.add(hyp.get("guid"))
            lines = (hyp.find("q:Description", ns).text or "").splitlines()
            answers[(hyp.get("name"), next((ln for ln in lines if ln.startswith("Answer: ")), None))] += 1
            for code in hyp.findall("q:Code", ns):
                verdict_of[code.get("guid")] = (hyp.get("name"), code.get("name"))
                branch.add(code.get("guid"))

        def short(text: str) -> str:
            text = " ".join(text.split())
            return text if len(text) <= 90 else text[:89].rstrip() + "…"

        want_answers = Counter((short(pg["text"]), f"Answer: {pg['status_text']}") for pg in pages.values())
        assert answers == want_answers, f"the hypothesis codes do not say the pages' answers:\n got  {answers - want_answers}\n want {want_answers - answers}"
        got = Counter()
        for src in sources:
            body = zf.read("sources/" + src.get("plainTextPath").split("//")[-1]).decode("utf-8")
            lines = src.find("q:Description", ns).text.splitlines()
            did = lines[0].split()[-1]   # (two documents of one title are "Title" and "Title (2)")
            assert src.get("creationDateTime") == self.added_at(did), (did, src.get("creationDateTime"))   # A3.10
            assert any(ln.startswith("Non-scientific") for ln in lines) == (did in roles), (did, lines)
            for sel in src.findall("q:PlainTextSelection", ns):
                for ref in sel.findall("q:Coding/q:CodeRef", ns):
                    target = ref.get("targetGUID")
                    assert target not in branch or target in verdict_of, "something other than a verdict is coded under a hypothesis"
                    if target not in verdict_of:
                        continue
                    a, b = int(sel.get("startPosition")), int(sel.get("endPosition"))
                    hyp, word = verdict_of[target]
                    text = sel.find("q:Description", ns).text.splitlines()
                    said = re.fullmatch(r"([^,]+), judged by (.+?)(?: \(certainty (\w+)\))?", text[0])
                    assert said, text
                    by = "you" if said.group(2) == "you" else "the AI" if said.group(2).startswith("the AI") else said.group(2)
                    got[(hyp, word, did, nfc(body[a:b]), a, said.group(1), by, said.group(3),
                         text[1] if len(text) > 1 else None)] += 1
        want = Counter()
        for pg in pages.values():
            n = len(pg["parts"])
            for part in pg["parts"]:
                for it in part["passages"]:
                    if not (it["counted"] and it["verdict"] in GRADES):
                        continue
                    mine = bool(it["user_verdict"])
                    want[(short(pg["text"]), JT[it["verdict"]], it["doc_id"], nfc(it["quote"]),
                          it["doc_start"] + it["quote_start"], JT[it["verdict"]], "you" if mine else "the AI",
                          None if mine else it["certainty"],
                          f"Part {part['part']} of {n}: {part['claim']}" if n > 1 else None)] += 1
        assert got == want, f"the .qdpx selections are not the pages' counted excerpts:\n got  {got - want}\n want {want - got}"

    def check_qdpx_summary(self, said: dict, path: Path):
        """A3.10: what `export-qdpx` says it wrote is what the file holds."""
        zf = zipfile.ZipFile(path)
        root = ET.fromstring(zf.read("project.qde"))
        texts = {s.get("guid"): zf.read("sources/" + s.get("plainTextPath").split("//")[-1]).decode("utf-8")
                 for s in root.iter(f"{{{QDA}}}TextSource")}
        held = refi_structure(root, QDA, texts)
        verdicts = {c.get("guid") for top in root.iter(f"{{{QDA}}}Code") if top.get("name") == "Hypotheses (ENLENS)"
                    for hyp in top.findall(f"{{{QDA}}}Code") for c in hyp.findall(f"{{{QDA}}}Code")}
        coded = [ref.get("targetGUID") for ref in root.iter(f"{{{QDA}}}CodeRef")]
        assert said["path"] == str(path), said
        assert (said["documents"], said["codes"], said["codings"], said["users"], said["notes"]) == \
            (held["TextSource"], held["Code"], held["Coding"], held["User"], held["Note"]), (said, held)
        assert said["judgements"] == sum(1 for g in coded if g in verdicts), (said, len(coded))
        assert said["labels"] == sum(1 for g in coded if g not in verdicts), (said, len(coded))
        assert said["codings"] == said["judgements"] + said["labels"] and said["not_placed"] >= 0, said

    def added_at(self, did: str) -> str:
        """When a document was added, as its own page says (once per document: it does not change)."""
        if did not in self.added:
            self.added[did] = self.get(f"/documents/{did}")["added_at"]
        return self.added[did]

    def check_qdpx_extras(self, root, ns: dict):
        """A3.11, A3.12: the research log goes in as one memo, as the app exports it; the codebooks of the project all
        go in (a project made without `--framework`), each with the codes it was written with."""
        log = self.api("GET", self.pq() + "/log.md")[1].decode("utf-8")
        memos = [n for n in root.findall("q:Notes/q:Note", ns) if n.get("name") == "Research log (ENLENS)"]
        if "Nothing in the log yet." in log:
            assert not memos, "a research log memo, and no log"
        else:
            assert len(memos) == 1, f"{len(memos)} memos of the research log"
            assert memos[0].find("q:PlainTextContent", ns).text == log, "the research log memo is not the log the app exports"
        self.check_project_codebooks(root)

    def check_project_codebooks(self, root):
        """A3.12: a project made without `--framework` holds every codebook of the project (and those with labels), each
        with the codes it has."""
        ns = {"q": QDA}
        info = self.get("/frameworks")["frameworks"]
        title = lambda f: f"{f['title'] or f['name']} (codebook)"  # noqa: E731
        books = {c.get("name"): c for c in root.findall("q:CodeBook/q:Codes/q:Code", ns) if c.get("name") != "Hypotheses (ENLENS)"}
        mine = {title(f): f for f in info if f["source"] == "project"}
        assert set(mine) <= set(books) <= {title(f) for f in info}, (sorted(mine), sorted(books))
        for name, f in mine.items():
            codes = [c for c in books[name].iter(f"{{{QDA}}}Code") if c.get("isCodable") == "true"]
            assert len(codes) == f["codes"], (name, len(codes), f["codes"])

    # -- R12 -----------------------------------------------------------------------------------------------------
    @precondition(lambda self: not self.codebooks and bool(self.finished()))
    @rule(codes=st.lists(code_s, min_size=1, max_size=4), via=st.sampled_from(("qdc", "qdpx")), second=st.booleans())
    def codebook_round_trip(self, codes, via, second):
        """A codebook (sometimes two) goes out as .qdc and inside a .qdpx, with the same guid for each code and no other
        codebook's codes in it, and comes back in under another name: the same codes, descriptions and groups."""
        self._stale(dirty=False, expect="same")
        rows, seen, names = [], set(), {}
        for code, desc, group, gname in codes:
            if code in seen:
                continue
            seen.add(code)
            names.setdefault(group, gname if group else "")
            rows.append((code, desc, group, names[group]))
        books = {"cb1": rows}
        if second:   # (the same codes under other names: one codebook's codes must not turn up in another's .qdpx)
            books["cb2"] = [(f"{c} II", d, f"{g} II" if g else "", n) for c, d, g, n in rows]
        for name, book in books.items():
            buf = io.StringIO()
            w = csv.writer(buf)
            w.writerow(["code", "description", "group", "group_name"])
            w.writerows(book)
            self.call("POST", self.pq() + "/frameworks", {"name": name, "csv": buf.getvalue(), "title": name})
            self.codebooks[name] = book

        def read(n):
            items = self.get(f"/frameworks/{n}")["framework"]["items"]
            return sorted((c["code"], c["description"], c["group"], c["group_name"]) for c in items)

        def guids(xml: bytes) -> dict:
            out = {}

            def walk(el):
                for c in el:
                    if c.tag.endswith("}Code"):
                        if c.get("name") == "Hypotheses (ENLENS)":   # (the checks: not a codebook)
                            continue
                        out[c.get("name")] = c.get("guid")
                    walk(c)

            walk(ET.fromstring(xml))
            return out

        # A3.12: a project made without `--framework` holds every codebook of the project, each as it was written
        every = self.tmp / "every.qdpx"
        self.check_qdpx_summary(json.loads(self.cli(self.project, "export-qdpx", str(every))[1]), every)
        root = ET.fromstring(zipfile.ZipFile(every).read("project.qde"))
        self.check_project_codebooks(root)
        whole = guids(zipfile.ZipFile(every).read("project.qde"))
        for name in books:
            qdc = self.tmp / f"{name}.qdc"
            self.cli(self.project, "export-qdc", name, str(qdc))
            assert all(whole.get(c) == g for c, g in guids(qdc.read_bytes()).items()), f"the project without --framework lacks codes of {name}"

        for name, book in books.items():
            qdc, qdpx = self.tmp / f"{name}.qdc", self.tmp / f"{name}.qdpx"
            said_c = json.loads(self.cli(self.project, "export-qdc", name, str(qdc))[1])
            said_p = json.loads(self.cli(self.project, "export-qdpx", str(qdpx), "--framework", name)[1])
            one = guids(qdc.read_bytes())
            two = guids(zipfile.ZipFile(qdpx).read("project.qde"))
            held_c = refi_structure(ET.fromstring(qdc.read_bytes()), QDC)   # A3.10
            assert said_c["path"] == str(qdc) and said_c["codes"] == len(book), (said_c, len(book))
            assert said_c["codes"] == sum(1 for c in ET.fromstring(qdc.read_bytes()).iter(f"{{{QDC}}}Code") if c.get("isCodable") == "true")
            assert len(one) == held_c["Code"] and len(set(one.values())) == len(one), "two codes of a codebook share a guid"
            self.check_qdpx_summary(said_p, qdpx)
            for code, guid in one.items():
                assert two.get(code) == guid, f"{code!r} has the guid {guid} in the .qdc and {two.get(code)} in the .qdpx"
            extra = set(two) - set(one) - {f"{name} (codebook)"}
            assert not extra, f"the .qdpx of {name} holds codes that are not in it: {sorted(extra)}"
            back = f"{name}b"
            self.cli(self.project, "import-qdc", str(qdc if via == "qdc" else qdpx), back)
            assert read(back) == read(name), "the codebook that came back is not the one that went out"
            assert read(name) == sorted(book), "the codebook is not as it was written"

    # -- A2.6 ----------------------------------------------------------------------------------------------------
    @precondition(lambda self: not self.loo and bool(self.finished()) and not any(c.queued for c in self.checks)
                  and any(not d.nonsci for d in self.docs.values()))
    @rule(doc_i=st.integers(0, 9))
    def leave_one_out(self, doc_i):
        """A person marks a document non-scientific to see what rests on it, then counts it again: the map said which
        answers it decided, the answers that moved among those it counts in are those, outside them only uncertain evidence
        falls to none, and the list is as it was."""
        self._stale(dirty=False, expect="same")
        self.loo = True
        pool = sorted(d for d, x in self.docs.items() if not x.nonsci)
        pages = self.rows_and_pages()[1]
        # A3.6: one that counts in a hypothesis of several parts when there is one (an answer put together from parts)
        split = sorted({it["doc_id"] for pg in pages.values() if len(pg["parts"]) > 1 for p in pg["parts"]
                        for it in p["passages"] if it["counted"]} & set(pool))
        did = (split or pool)[doc_i % len(split or pool)]
        first = self.get("/hypotheses")
        # the answers it counts in, from the map's own cells, must be those whose pages hold a counted excerpt of it (the map
        # has no column for a document that counts nowhere, and flags `decides` among the answers a document counts in:
        # manual, review.md)
        self._seen = None
        m = self.get("/map")
        behind = {hid for hid, cells in m["cells"].items() if did in cells and cells[did].get("counted") is not False}
        on_pages = {hid for hid, pg in pages.items()
                    if any(it["counted"] and it["doc_id"] == did for p in pg["parts"] for it in p["passages"])}
        assert behind == on_pages, f"the map has {did} counting in {len(behind)} answers, the pages in {len(on_pages)}"
        decides = next((d["decides"] for d in m["documents"] if d["doc_id"] == did), 0)
        self.call("PUT", f"{self.pq()}/documents/{did}/nonscientific", {"nonscientific": True})
        second = self.get("/hypotheses")
        self.call("PUT", f"{self.pq()}/documents/{did}/nonscientific", {"nonscientific": False})
        third = self.get("/hypotheses")
        before = {r["hyp_id"]: r["status"] for r in first["hypotheses"]}
        changed = {r["hyp_id"]: (before[r["hyp_id"]], r["status"]) for r in second["hypotheses"] if r["status"] != before[r["hyp_id"]]}
        moved = sum(1 for hid in changed if hid in behind)
        assert moved == decides, f"the map says {did} decides {decides} answers; marking it moved {moved} of those it counts in"
        for hid, (was, now) in changed.items():   # outside them only "Only uncertain evidence" may fall to "No evidence found"
            assert hid in behind or (was == "uncertain" and now in ("unsupported", "no_passages")), \
                f"marking {did} changed an answer it counts in nowhere: {was} to {now}"
        assert third == first, "counting the document again did not give back the list as it was"

    # -- R13 -----------------------------------------------------------------------------------------------------
    @precondition(lambda self: not self.replayed and bool(self.finished()))
    @rule(seed=st.integers(0, 1000))
    def replay_in_other_order(self, seed):
        """The same files in another order, in a second project, and the same checks again: the same readings."""
        self._stale(dirty=False, expect="same")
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
        self._stale(dirty=False, expect="same")
        self.get("/hypotheses")

    # -----------------------------------------------------------------------------------------------------------
    # Invariants (after every step; one method each, so that a printed program calls the same ones). The MODEL is
    # compared with the result page alone (statuses, verdicts and what counts, the places of quotes: no second view
    # shows these); every other view is compared with the page, row by row and field by field (amendment 2).
    # -----------------------------------------------------------------------------------------------------------
    def snapshot(self, pages: dict) -> dict:
        """What the finished checks show, as one value per hypothesis (a check that waits is left out: it moves by itself)."""
        snap = {}
        for chk in self.finished():
            pg = pages[chk.hyp_id]
            # (the page orders the excerpts of a part by what they say: a judgement moves one, so they are told apart by passage)
            items = tuple(sorted(((i, it["passage_id"], it["doc_id"], it["title"], it["verdict"] or "", it["ai_verdict"] or "",
                                   it.get("confidence") or 0, nfc(it.get("quote")), nfc(it.get("ai_quote")), bool(it["counted"]),
                                   it["user_verdict"] or "", it["location"] or "") for i, p in enumerate(pg["parts"])
                                  for it in p["passages"])))
            snap[chk.hyp_id] = (pg["status"], tuple(p["status"] for p in pg["parts"]), items, tuple(sorted(pg["balance"].items())))
        return snap

    def same_as_before(self, now: dict):
        """A2.7: a step that must not change answers leaves every row as it was (a rename: with the new title); a person's
        judgement leaves what the AI said as it was."""
        before, how = self.prev, self.expect
        self.expect = None
        if before is None or how is None:
            return
        assert set(before) == set(now), f"the checks changed: {sorted(set(before) ^ set(now))}"
        for hid, was in before.items():
            if how == "judge":
                keep = lambda items: [(i, p, a, b, c) for (i, p, _d, _t, _v, a, b, _q, c, *_r) in items]  # noqa: E731
                assert keep(was[2]) == keep(now[hid][2]), "a person's judgement changed what the AI had said"
                continue
            expected = was
            if how != "same":   # ("rename", doc id, new title)
                _tag, did, title = how
                expected = (was[0], was[1], tuple((i, p, d, title if d == did else t, *rest) for (i, p, d, t, *rest) in was[2]),
                            was[3])
            assert now[hid] == expected, f"a step that must not change answers changed {hid}:\n was {expected}\n now {now[hid]}"

    @invariant()
    def inv1_page_matches_model(self):
        """I1: the result page says what the model says: status, part statuses, verdicts, what counts, the places; and
        what A2.7 asks of every page (an excerpt judged by the AI alone has its judgement and quote as the AI gave them)."""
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
                    if not it["user_verdict"]:   # A2.7: judged by the AI alone
                        assert it["ai_verdict"] == it["verdict"] and nfc(it.get("ai_quote")) == nfc(it.get("quote")), \
                            f"{chk.text!r} part {i} {did}: the AI said {it['ai_verdict']!r} {it.get('ai_quote')!r}, the page {it['verdict']!r} {it.get('quote')!r}"
        self.note_shapes()
        now = self.snapshot(pages)
        self.same_as_before(now)
        self.prev = now

    @invariant()
    def inv2_list_matches_page(self):
        """I2: the list has one row per check and says what its page says (A2.4, A2.8)."""
        listing, pages = self.rows_and_pages()
        rows = listing["hypotheses"]
        assert sorted(r["hyp_id"] for r in rows) == sorted(c.hyp_id for c in self.checks)
        for r in rows:
            page = pages[r["hyp_id"]]
            assert r["status"] == page["status"], (r["text"], r["status"], page["status"])
            shown = Counter(it["verdict"] for p in page["parts"] for it in p["passages"] if it["counted"])
            assert (r["supports"], r["partly"], r["refutes"]) == (shown["supports"], shown["partially_supports"], shown["refutes"]), \
                (r["text"], r, shown)
            assert (r["docs_supporting"], r["docs_partly"], r["docs_refuting"]) == tuple(
                page["balance"][k] for k in ("docs_supporting", "docs_partly", "docs_refuting")), (r["text"], r, page["balance"])
            assert r["docs_added_since"] == len(page["docs_added_since"]), (r["text"], r["docs_added_since"])
        assert listing["counts"] == dict(Counter(r["status"] for r in rows)), listing["counts"]

    @invariant()
    def inv3_connector_list(self):
        """I3: what Claude is told in `list_checks` is what the list says."""
        if not self.dirty:
            return
        listing, pages = self.rows_and_pages()
        [(err, res)] = connector([("list_checks", {"project": self.project, "limit": 100})])
        assert not err, res
        assert Counter((c["claim"], c["status"]) for c in res["checks"]) == Counter(
            (r["text"], r["status"]) for r in listing["hypotheses"]), res["checks"]

    # -- the views, one by one (inv4 runs them after a step that changed results) ---------------------------------
    @staticmethod
    def balance_of(items: list) -> dict:
        """The balance of counted items, by the who-says-what rule (verdicts.balance), written out here."""
        sup = {it["doc_id"] for it in items if it["verdict"] == "supports"}
        part = {it["doc_id"] for it in items if it["verdict"] == "partially_supports"}
        ref = {it["doc_id"] for it in items if it["verdict"] == "refutes"}
        return {"docs_supporting": len(sup), "docs_partly": len(part - sup), "docs_refuting": len(ref),
                "docs_both": len((sup | part) & ref), "docs_counted": len(sup | part | ref)}

    def check_balances(self, pages: dict):
        """A2.4: a part's and a page's balance are what its counted items say."""
        for pg in pages.values():
            every = []
            for part in pg["parts"]:
                counted = [it for it in part["passages"] if it["counted"]]
                every += counted
                got = {k: part["balance"][k] for k in ("docs_supporting", "docs_partly", "docs_refuting", "docs_both", "docs_counted")}
                assert got == self.balance_of(counted), (pg["text"], part["part"], got, self.balance_of(counted))
            got = {k: pg["balance"][k] for k in ("docs_supporting", "docs_partly", "docs_refuting", "docs_both", "docs_counted")}
            assert got == self.balance_of(every), (pg["text"], got, self.balance_of(every))
            if len(pg["parts"]) == 1:
                assert pg["parts"][0]["balance"] == pg["balance"], pg["text"]

    def check_page_facts(self, pages: dict, shown: dict):
        """A2.8: what a page says once it says the same wherever it is said."""
        for pg in pages.values():
            waits = [p["status"] in ("waiting", "failed", "not_checked") and p.get("status_text") != "Waiting for your judgement"
                     for p in pg["parts"]]
            assert pg["incomplete"] == any(waits), (pg["text"], pg["incomplete"], waits)
            assert pg["docs_added_since_matching"] == sum(1 for d in pg["docs_added_since"] if d["matching"]), pg["text"]
            for d in pg["docs_added_since"]:
                assert nfc(d["title"]) == shown[d["doc_id"]], (pg["text"], d)
            self.check_page_words(pg)

    # words that stand in every claim of the journey (they say nothing about what a document holds)
    COMMON = {"in", "the"}

    def check_page_words(self, pg: dict):
        """A3.7, A3.8, A3.9: the page's own facts against what the machine put in: documents added since the check,
        the claim words they hold, the certainty bands, where a quote stands, who read what."""
        where = pg["text"]
        n = len(pg["parts"])
        assert pg["decomposed"] == (n > 1), (where, pg["decomposed"], n)
        assert pg["status_before_stronger"] is None and all(p["status_before_stronger"] is None for p in pg["parts"]), where
        # (a stand-in answers every round it is asked about; a round nobody has answered has no note)
        notes = []
        for part in pg["parts"]:
            for ri in part["rounds_info"]:
                assert ri["ai_note"] == ("stand-in" if ri["status"] == "done" and ri["passages"] else None), (where, ri)
                notes.append(ri["ai_note"])
            assert part["rationale"] == ("stand-in" if "stand-in" in [ri["ai_note"] for ri in part["rounds_info"]] else None), \
                (where, part["rationale"])
        assert pg["rationale"] == (pg["parts"][0]["rationale"] if n == 1 else None), (where, pg["rationale"])
        # the documents added since the check, and which of them hold a word of its claims
        chk = next((c for c in self.checks if c.hyp_id == pg["hyp_id"]), None)
        if chk is not None:
            # exactly the documents added after the check, in whatever second
            assert {d["doc_id"] for d in pg["docs_added_since"]} == set(self.docs) - set(chk.docs_then), where
            claim_words = {w for part in pg["parts"] for w in re.findall(r"\w+", nfc(part["claim"]).lower())} - self.COMMON
            for d in pg["docs_added_since"]:
                holds = bool(claim_words & set(re.findall(r"\w+", nfc(self.docs[d["doc_id"]].text).lower())))
                assert d["matching"] == holds, (where, d, sorted(claim_words))
                assert d["added_at"] == self.added_at(d["doc_id"]), (where, d)
        for part in pg["parts"]:
            for it in part["passages"]:
                at = f"{where!r} {it['title']!r}"
                conf = it["confidence"]   # A3.9: the bands of the AI's certainty
                band = "" if conf is None else "high" if conf >= 0.8 else "medium" if conf >= 0.6 else "low"
                assert it["certainty"] == band, (at, conf, it["certainty"])
                assert it["reread"] == bool(it["ai_history"]), (at, it["reread"], it["ai_history"])
                assert it["access"] == "cloud", (at, it["access"])   # (every document was added with the cloud's access)
                assert it["read_by"] in ("claude", "local", "ai", "you", "waiting"), (at, it["read_by"])
                assert (it["read_by"] == "waiting") == bool(part["waiting"]), (at, it["read_by"], part["waiting"])
                # where the quote stands: each paragraph of these documents is one line
                paras = [ln for ln in self.docs[it["doc_id"]].text.splitlines() if ln.strip()]
                assert it["span"] == ("paragraph 1 of 1" if len(paras) == 1 else f"paragraphs 1\u2013{len(paras)} of {len(paras)}"), \
                    (at, it["span"], len(paras))
                if it["quote"] and it["quote_start"] is not None:
                    k = 1 + it["text"][:it["quote_start"]].count("\n")
                    assert it["location"] == f"paragraph {k} of {len(paras)}", (at, it["location"], k, len(paras))
                else:
                    assert it["location"] == it["span"], (at, it["location"], it["span"])

    def check_map(self, listing: dict, pages: dict, shown: dict, roles: set, excel_map: list):
        """A2.4, A2.5, A3.4, A3.5: the map agrees with the pages, the list of documents and the Excel map."""
        excel_heads = [str(h) for h in excel_map[0][3:] if h is not None]
        m = self.get("/map")
        rows = {r["hyp_id"]: r for r in m["hypotheses"]}
        cells_of_doc = Counter()
        for r in listing["hypotheses"]:
            if r["hyp_id"] not in rows:
                continue
            pg, row = pages[r["hyp_id"]], rows[r["hyp_id"]]
            assert row["status"] == r["status"], (r["text"], row["status"], r["status"])
            assert row["docs_counted"] == pg["balance"]["docs_counted"], (r["text"], row["docs_counted"], pg["balance"])
            per_doc: dict = {}
            for p in pg["parts"]:
                for it in p["passages"]:
                    if it["counted"]:
                        per_doc.setdefault(it["doc_id"], []).append(it["verdict"])
            cells = m["cells"].get(r["hyp_id"], {})
            for did, verdicts in per_doc.items():
                cell = cells.get(did, {})
                assert cell.get("side") == side_of(set(verdicts)) and cell.get("excerpts") == len(verdicts), \
                    (r["text"], did, cell, verdicts)
            for did, cell in cells.items():
                if cell.get("counted") is not False:
                    cells_of_doc[did] += 1
                if did not in per_doc:
                    assert cell.get("counted") is False and did in roles, f"{r['text']!r}: the map shows {did} though nothing of it counts"
        for d in m["documents"]:
            assert nfc(d["title"]) == shown[d["doc_id"]], d
            assert d["nonscientific"] == (d["doc_id"] in roles), d
            assert d["in_project"] is True, d
            assert d["answers"] == cells_of_doc[d["doc_id"]], (d, cells_of_doc[d["doc_id"]])
        md = self.get("/map/documents")
        behind = md["answers"]
        assert behind == {k: v for k, v in cells_of_doc.items() if v}, (behind, cells_of_doc)
        # A3.5: what the Documents list says besides the counts
        assert md["hypotheses"] == len(listing["hypotheses"]) and md["threshold"] == m["threshold"], (md, m["threshold"])
        assert bool(md["last_check"]) == bool(listing["hypotheses"]), md["last_check"]
        bare_ns = sum(1 for d in m["documents"] if d["nonscientific"] and not d["answers"])
        assert m["nonscientific_shown"] == bare_ns == m["nonscientific_shown_in_project"], (m["nonscientific_shown"], bare_ns)
        assert m["documents_without_evidence"] == len(shown) - len(behind), (m["documents_without_evidence"], len(shown), len(behind))
        for hid, cells in m["cells"].items():   # a cell that does not count says why: its document is non-scientific
            for did, cell in cells.items():
                assert cell.get("counted") is not False or cell.get("nonscientific") is True, (hid, did, cell)
        for row in m["hypotheses"]:
            assert row["single_document"] == (row["docs_counted"] == 1), row
        # A3.4: the Excel Map says what the map says, cell by cell
        assert str(excel_map[-1][0]).startswith("Key:"), excel_map[-1][0]
        key = {words: sym for sym, words in (e.strip().split(" ", 1) for e in excel_map[-1][0][4:].split(";")[0].split(","))}
        MAP_SYMBOLS = {side: key[words] for side, words in MAP_KEY_WORDS.items()}   # the symbols as the sheet's Key says
        assert len(excel_map) - 2 == len(m["hypotheses"]), (len(excel_map), len(m["hypotheses"]))
        for xl, row in zip(excel_map[1:-1], m["hypotheses"]):
            assert xl[0] == row["text"] and xl[1] == row["status_text"], (xl[:2], row["text"])
            assert xl[2] == ("1 (only one document)" if row["docs_counted"] == 1 else row["docs_counted"]), (xl[2], row)
            for d, got in zip(m["documents"], xl[3:]):
                c = m["cells"].get(row["hyp_id"], {}).get(d["doc_id"])
                want = ("" if not c else f"[{MAP_SYMBOLS[c['side']]} {c['excerpts']}]" if c.get("counted") is False
                        else f"{MAP_SYMBOLS[c['side']]} {c['excerpts']}")
                assert (got or "") == want, (row["text"], d["title"], got, want)
        assert Counter(nfc(h).rstrip() for h in excel_heads) == Counter(shown[d["doc_id"]][:60].rstrip() for d in m["documents"]), \
            (excel_heads, [shown[d["doc_id"]] for d in m["documents"]])

    @staticmethod
    def csv_rows(data: bytes) -> list:
        return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))

    @staticmethod
    def csv_header(data: bytes) -> tuple:
        return tuple(next(csv.reader(io.StringIO(data.decode("utf-8-sig"))), ()))   # (a check with no excerpt: an empty file)

    def check_csvs(self, listing: dict, pages: dict) -> dict:
        """A2.1: the per-hypothesis CSVs and the results CSV say what the pages say, row by row. Returns the own CSV rows of each hypothesis."""
        own = {}
        for r in listing["hypotheses"]:
            pg = pages[r["hyp_id"]]
            data = self.api("GET", f"{self.pq()}/hypotheses/{r['hyp_id']}/export.csv")[1]
            # a check with no excerpt: an empty file or just the header row (which of the two is the owner's to say)
            heads = (HYPOTHESIS_CSV,) if any(p["passages"] for p in pg["parts"]) else ((), HYPOTHESIS_CSV)
            assert self.csv_header(data) in heads, (pg["text"], self.csv_header(data))   # A3.2
            rows = self.csv_rows(data)
            items = [(part, it) for part in pg["parts"] for it in part["passages"]]
            assert len(rows) == len(items), (pg["text"], len(rows), len(items))
            for row, (part, it) in zip(rows, items):
                want = {"verdict": it["verdict"] or "", "ai_verdict": it["ai_verdict"] or "", "user_verdict": it["user_verdict"] or "",
                        "quote": it["quote"] or "", "location": it["location"] or "", "counted": str(int(bool(it["counted"]))),
                        "source": it["title"], "part": str(part["part"]), "claim": part["claim"],
                        "part_status": part["status"], "status": pg["status"], "hypothesis": pg["text"],
                        "page": it["page"] or "", "user_note": it["user_note"] or "", "found_by": it["found_by"],
                        "note": pg["note"] or ""}
                assert {k: row[k] for k in want} == want, f"{pg['text']!r}: the CSV row of {it['title']!r} is not the page's:\n {row}\n {want}"
                assert (row["confidence"] == "") == (it["confidence"] is None) and (
                    it["confidence"] is None or float(row["confidence"]) == it["confidence"]), (row["confidence"], it["confidence"])
            own[r["hyp_id"]] = rows
        got, want = Counter(), Counter()
        data = self.api("GET", self.pq() + "/export.csv")[1]
        assert self.csv_header(data) == RESULTS_CSV, self.csv_header(data)   # A3.2
        for row in self.csv_rows(data):
            got[tuple(row[k] for k in ("hyp_id", "claim_id", "hypothesis", "part", "claim", "status", "part_status", "verdict",
                                       "ai_verdict", "confidence", "counted", "user_verdict", "quote", "source", "location",
                                       "model", "page", "found_by", "user_note", "note", "framework", "target"))] += 1
        for r in listing["hypotheses"]:
            pg = pages[r["hyp_id"]]
            for part in pg["parts"]:
                graded = [it for it in part["passages"] if it["verdict"] or it["user_verdict"]]
                for it in graded or [None]:
                    conf = "" if not it or it["confidence"] is None else it["confidence"]
                    want[(pg["hyp_id"], part["claim_id"], pg["text"], str(part["part"]), part["claim"], pg["status"], part["status"],
                          *(("", "", "", "", "", "", "", "") if not it else
                            (it["verdict"] or "", it["ai_verdict"] or "", conf, str(int(bool(it["counted"]))),
                             it["user_verdict"] or "", it["quote"] or "", it["title"], it["location"] or "")),
                          pg["model"], *(("", "", "") if not it else (it["page"] or "", it["found_by"], it["user_note"] or "")),
                          pg["note"] or "", pg["framework"] or "", pg["code"] or "")] += 1
        norm = lambda c: Counter({k[:9] + (float(k[9]) if k[9] != "" else "",) + k[10:]: v for k, v in c.items()})  # noqa: E731
        assert norm(got) == norm(want), f"the results CSV is not the pages':\n got  {norm(got) - norm(want)}\n want {norm(want) - norm(got)}"
        return own

    @staticmethod
    def sheet(wb, name: str) -> list:
        rows = list(wb[name].iter_rows(values_only=True))
        head = list(rows[0])
        return [{h: ("" if v is None else v) for h, v in zip(head, r)} for r in rows[1:]]

    def check_excel(self, listing: dict, pages: dict, own_csv: dict, part_texts: dict, shown: dict) -> list:
        """A2.2, A2.4, A2.8, A2.9, A3.1, A3.3: the Excel file says what the pages say (the excerpts, the summary); returns
        the rows of its Map sheet (`check_map` compares them with the map)."""
        st_, data = self.api("GET", self.pq() + "/export.xlsx")
        assert st_ == 200
        wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True)
        # -- the excerpts: one row per item, in history order, then page order
        got = self.sheet(wb, "Excerpts")
        want = []
        for r in listing["hypotheses"]:
            pg = pages[r["hyp_id"]]
            n = len(pg["parts"])
            for k, part in enumerate(pg["parts"]):
                for it in part["passages"] or [None]:
                    want.append((pg, part, n, k, it))
        assert len(got) == len(want), (len(got), len(want))
        for row, (pg, part, n, k, it) in zip(got, want):
            where = f"{pg['text']!r} part {part['part']} {it and it['title']!r}"
            assert row["Hypothesis"] == pg["text"] and row["Answer"] == pg["status_text"], (where, row["Hypothesis"], row["Answer"])
            if n > 1:
                assert row["Part"] == f"{part['part']} of {n}" and row["Part checked"] == part["claim"], (where, row["Part"])
                if pg["hyp_id"] in part_texts:
                    assert row["Answer for this part"] == part_texts[pg["hyp_id"]][k], (where, row["Answer for this part"])
            else:
                assert row["Part"] == "" and row["Part checked"] == "", where
            if it is None:
                assert row["Judgement"] == "" and row["Document"] == "" and row["Quote"] == "", where
                continue
            if it["verdict"]:
                assert row["Judgement"] == JT[it["verdict"]], (where, row["Judgement"])
            else:
                assert row["Judgement"].startswith("Not"), (where, row["Judgement"])
            if it["ai_verdict"]:
                assert row["AI's own judgement"] == JT[it["ai_verdict"]], (where, row["AI's own judgement"])
            elif it["ai_read"]:   # (read, and found not about it)
                assert row["AI's own judgement"] == JT[None], (where, row["AI's own judgement"])
            if it["ai_verdict"] and it["confidence"] is not None:
                assert row["AI certainty"] == f"{it['certainty']} ({round(100 * it['confidence'])}%)", (where, row["AI certainty"])
            else:
                assert row["AI certainty"] == "", (where, row["AI certainty"])
            assert row["Counted in the answer"].startswith("yes") == bool(it["counted"]), (where, row["Counted in the answer"])
            if it.get("nonscientific") and it["verdict"] and not it["counted"]:
                assert row["Counted in the answer"] == "no: a non-scientific document", (where, row["Counted in the answer"])
            elif not it["counted"]:   # A3.1: the other way round, every other uncounted row says exactly "no"
                assert row["Counted in the answer"] == "no", (where, row["Counted in the answer"])
            if it["user_verdict"]:   # A3.1: who judged it
                assert row["Judged by"] == (it["judged_by"] or "you"), (where, row["Judged by"], it["judged_by"])
            elif it["ai_read"]:
                assert row["Judged by"] == "the AI", (where, row["Judged by"])
            else:
                assert row["Judged by"].startswith("nobody"), (where, row["Judged by"])
            if not it["ai_read"]:   # A3.1: an excerpt no AI has read yet says it waits exactly when its check waits
                assert row["AI's own judgement"].startswith("Not read yet: it waits") == (part["status"] == "waiting"), \
                    (where, row["AI's own judgement"], part["status"])
            assert nfc(row["Quote"]) == nfc(it["quote"] or ""), (where, row["Quote"], it["quote"])
            assert row["Quote chosen by"] == ((it.get("quote_by_name") or it["quote_by"] or "") if it["quote"] else ""), \
                (where, row["Quote chosen by"], it["quote_by"])
            assert nfc(row["Document"]) == nfc(it["title"]) and row["Where"] == (it["location"] or ""), (where, row["Document"], row["Where"])
            assert row["Words that found this excerpt"] == ", ".join(it.get("matched") or []), (where, row["Words that found this excerpt"])
        # -- the summary: one row per hypothesis, in list order
        summary = self.sheet(wb, "Summary")
        assert len(summary) == len(listing["hypotheses"]), (len(summary), len(listing["hypotheses"]))
        for row, r in zip(summary, listing["hypotheses"]):
            pg = pages[r["hyp_id"]]
            where = repr(pg["text"])
            b = pg["balance"]
            assert row["Hypothesis"] == pg["text"] and row["Answer"] == pg["status_text"], (where, row["Answer"])
            assert (row["Documents that support it"], row["Documents that partly support it"],
                    row["Documents that contradict it"]) == (b["docs_supporting"], b["docs_partly"], b["docs_refuting"]), (where, row)
            counted = sum(1 for p in pg["parts"] for it in p["passages"] if it["counted"])
            assert row["Excerpts that count"] == counted, (where, row["Excerpts that count"], counted)
            assert row["Excerpts too uncertain to count"] == r["uncounted"] and row["Excerpts read"] == r["passages_read"], (where, row)
            assert row["Documents added since the check"] == len(pg["docs_added_since"]) == r["docs_added_since"], (where, row)
            if len(pg["parts"]) > 1 and pg["hyp_id"] in part_texts:
                assert row["Answer for each part"] == "; ".join(
                    f"{k}. {p['claim']}: {part_texts[pg['hyp_id']][k - 1]}" for k, p in enumerate(pg["parts"], 1)), (where, row["Answer for each part"])
            assert bool(row["Assessment"]) == bool(pg["assessment"]), (where, row["Assessment"], pg["assessment"])
            if own_csv[pg["hyp_id"]]:
                assert row["Assessment"] == own_csv[pg["hyp_id"]][0]["assessment"], (where, row["Assessment"])
            model = row["AI model used (for a methods section)"]
            assert model, where
            if not pg["models_used"]:
                assert model == pg["model"], (where, model, pg["model"])
            else:   # A3.3: every model the check used, with what it did
                assert model == "; ".join(f"{m['model']} ({', '.join(m['roles'])})" if m["roles"] else m["model"]
                                          for m in pg["models_used"]), (where, model, pg["models_used"])
            # A3.3: the answer counting the non-scientific documents, where it differs; how much you reviewed
            ns = row["Answer counting non-scientific documents"]
            assert ns == (STATUS_WORDS[pg["status_all_sources"]] if pg["status_all_sources"] != pg["status"] else ""), (where, ns)
            assert (row["Judgements you reviewed"], row["Judgements you changed"], row["Excerpts not reviewed by you yet"]) == \
                (pg["reviewed"], pg["corrected"], pg["to_review"]), (where, row)
        return [list(r) for r in wb["Map"].iter_rows(values_only=True)]

    def check_connector(self, listing: dict, pages: dict, shown: dict) -> dict:
        """I4: `list_documents` and `get_check` say what the list of documents and the pages say. Returns each part's
        answer in words for the hypotheses of several parts."""
        titles = set(shown.values())
        done = [r for r in listing["hypotheses"] if r["status"] != "waiting"]
        results = connector([("list_documents", {"project": self.project})] +
                            [("get_check", {"check_id": r["claim_id"]}) for r in done])
        (err, docs), rest = results[0], results[1:]
        assert not err, docs
        assert {d["id"]: nfc(d["title"]) for d in docs["documents"]} == shown
        texts = {}
        for r, (err, res) in zip(done, rest):
            assert not err, res
            pg = pages[r["hyp_id"]]
            assert res["status"] == pg["status"], (r["text"], res["status"], pg["status"])
            want = Counter((it["verdict"], nfc(it["quote"]), nfc(it["title"])) for p in pg["parts"] for it in p["passages"] if it["counted"])
            seen = Counter((e["grade"], nfc(e["quote"]), nfc(e["document"])) for e in res["evidence"] if e["counted"])
            assert seen == want, (r["text"], seen, want)
            assert all(nfc(e["document"]) in titles for e in res["evidence"])
            if len(pg["parts"]) > 1:
                assert [p["status"] for p in res["parts"]] == [p["status"] for p in pg["parts"]], r["text"]
                texts[pg["hyp_id"]] = [p["status_text"] for p in res["parts"]]
        return texts

    @invariant()
    def inv4_other_views(self):
        """I4 to I11 (after a step that changed results): every view against the pages (amendment 2)."""
        if not self.dirty:
            return
        listing, pages = self.rows_and_pages()
        waiting = [c for c in self.checks if c.queued]
        shown = {d["doc_id"]: nfc(d["title"]) for d in self.get("/documents")["documents"]}
        assert shown == {k: nfc(d.title) for k, d in self.docs.items()}, (shown, {k: d.title for k, d in self.docs.items()})
        roles = set(self.get("/document-roles")["nonscientific"])
        assert roles == {k for k, d in self.docs.items() if d.nonsci}
        part_texts = self.check_connector(listing, pages, shown)
        self.check_balances(pages)
        self.check_page_facts(pages, shown)
        own_csv = self.check_csvs(listing, pages)
        heads = self.check_excel(listing, pages, own_csv, part_texts, shown)
        self.check_map(listing, pages, shown, roles, heads)
        _, out, _ = self.cli(self.project, "history", "--limit", "1000")
        rows = {r["hyp_id"]: r for r in listing["hypotheses"]}
        for h in json.loads(out):   # the command line says what the list says
            r = rows[h["hyp_id"]]
            assert (h["status"], h["supports"], h["partly"], h["refutes"]) == (r["status"], r["supports"], r["partly"], r["refutes"]), (h, r)
        for r in listing["hypotheses"]:   # the per-hypothesis JSON is the page
            exp = self.get(f"/hypotheses/{r['hyp_id']}/export.json")
            pg = pages[r["hyp_id"]]
            assert exp["status"] == pg["status"] and [p["status"] for p in exp["parts"]] == [p["status"] for p in pg["parts"]], r["text"]
        if not waiting:   # (the parts a waiting check has answered so far are not told apart)
            st_, data = self.api("GET", self.pq() + "/export.qdpx")
            assert st_ == 200 and isinstance(data, bytes)
            self.read_qdpx(data, pages, roles)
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


def _report(name: str):
    n = max(PilotJourney.steps, 1)
    mb = (writemeter.written() - PilotJourney.wrote_before) / 1e6
    p = settings.get_profile(name)
    print(f"\npilot journey ({name}: max_examples={p.max_examples}, steps up to {p.stateful_step_count}; Hypothesis ran "
          f"{PilotJourney.examples} machines): {PilotJourney.examples} examples, {PilotJourney.steps} steps, "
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


def _enough_shapes(name: str):
    """From `pilot-ci` up: each input shape must have formed in its share of the examples, so that a later change to a
    strategy cannot drop a situation without anyone noticing."""
    short = []
    for k, (a, b, what) in SHAPES.items():
        if name == "pilot-win" and k == "H4":
            # (the Windows profile is 37 steps in 4 machines: only one of them forms two different decided statuses in a
            # split hypothesis; its minimum is a quarter instead of a half, so the others still hold at the full share)
            a, b = 1, 4
        if name == "pilot-long" and k == "H4":
            # (random seeds, and short machines and database replays count in the denominator, so half sits too close to
            # H4's true rate, about 0.6: one round in 27 of the long run on lane B missed with 87 of 176, under the 88
            # wanted; three eighths still catches a strategy that stops forming the shape. The CI shares are unchanged)
            a, b = 3, 8
        need = math.ceil(PilotJourney.examples * a / b)
        if PilotJourney.shape_hits[k] < need:
            short.append(f"{k} ({what}): {PilotJourney.shape_hits[k]} of {PilotJourney.examples} examples, at least {need} wanted")
    assert not short, "input shapes below their minimum share:\n  " + "\n  ".join(short)


def _cap_shrinking(mp):
    """Locally, shrinking a failure is capped in time and in what it writes (a failure of this machine took 316 s and a
    gigabyte to shrink). Hypothesis (pinned below 6.169) has no public setting for either, so, as documented in its
    engine: the module constant `engine.MAX_SHRINKING_SECONDS` (the time) and, for the disk, a wrapper of
    `ConjectureRunner.test_function` that brings the shrinking deadline forward to now once the writes since shrinking began pass
    the cap. Either way the best failing program found so far is printed, as for any end of shrinking (Hypothesis's own
    "five minutes" warning is worded for its default). Both caps are changed by environment variables."""
    if not SHRINKS:
        return
    from hypothesis.internal.conjecture import engine

    seconds = int(os.environ.get("ENLENS_PILOT_SHRINK_SECONDS") or 60)
    cap = int(os.environ.get("ENLENS_PILOT_SHRINK_MB") or 300) * 1e6
    mp.setattr(engine, "MAX_SHRINKING_SECONDS", seconds)
    orig = engine.ConjectureRunner.test_function

    def capped(self, data):
        if self.finish_shrinking_deadline is not None:
            began = getattr(self, "_pilot_wrote_at_start", None)
            if began is None:
                self._pilot_wrote_at_start = writemeter.written()
            elif writemeter.written() - began > cap:
                self.finish_shrinking_deadline = 0.0
        return orig(self, data)

    mp.setattr(engine.ConjectureRunner, "test_function", capped)


def _run(name: str):
    _begin()
    with pytest.MonkeyPatch.context() as mp:
        _cap_shrinking(mp)
        same_programs_alone(mp, settings.get_profile(name))
        run_state_machine_as_test(PilotJourney, settings=settings.get_profile(name))
    _report(name)
    if name in ("pilot-ci", "pilot-win", "pilot-25", "pilot-long", "pilot-custom"):
        _enough_shapes(name)


@pytest.mark.random
@pytest.mark.skipif(LONG, reason="ENLENS_LONG_RANDOM=1 runs test_pilot_journey_long")
def test_pilot_journey():
    """A person's journey in any order: add documents, check, judge, rename, export, bring back in. Every view agrees."""
    _run(PROFILE_NAME)


@pytest.mark.heavy
@pytest.mark.random
@pytest.mark.skipif(not LONG, reason="the long, exploring run: ENLENS_LONG_RANDOM=1")
def test_pilot_journey_long():
    """The bug-finding run (the nightly job): random seeds; a failure prints the program and its @reproduce_failure blob."""
    _run("pilot-long")


def test_a_pasted_program_runs_outside_hypothesis():
    """The pattern for a regression test: the lines Hypothesis printed for a failing run, pasted as they were (this one
    is built from a passing run: a corpus, a claim checked on the command line, a split hypothesis)."""
    state = PilotJourney()
    state.corpus(stances=('for', 'against', 'silent'),
                 first_docs=[('Notes from the bay side', (('kelp', '', True, False, 5), ('gull', '', False, False, 5)), 'txt-lf'),
                             ('Harbour report, "north" pier', (('gull', '\U0001D518 ', True, True, 7),), 'txt-lf')],
                 refusal_via='cli', via='server', verdict='supports', place='last', mark=False)
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.check(topics=('kelp', 'gull', 'caf\u00e9'), n=1, via='cli')
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.check(topics=('gull', 'kelp', 'caf\u00e9'), n=2, via='cli')
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.teardown()


def test_found_pc_a_check_repeated_after_a_queued_one_runs():
    """Found by pilot-long on the PC (round 8): the same check started again after a check that waits for Claude Code,
    with Settings back on another AI, was answered with the waiting job (the server's same-work guard did not count the
    reader), so it never finished. The program as Hypothesis printed it."""
    state = PilotJourney()
    state.corpus(refusal_via='cli', place='last', first_docs=[('𝔘 harbour log, north pier', (('kelp', '', False, False, 4),), 'empty'),
     ('𝔘 harbour log, north pier',
         (('kelp', '𝔘 ', True, False, 15), ('kelp', '', False, True, 6), ('kelp', '', True, False, 8)),
         'txt-crlf'),
     ('Café survey of the coast',
         (('gull', 'naïve, "quoted" ', True, True, 9),),
         'txt-crlf'),
     ('𝔘 harbour log, north pier',
         (('gull', '😀😀 ', True, False, 17), ('gull', '𝔘 ', False, True, 8)),
         'txt-lf')], verdict='supports', stances=('against', 'partly', 'against'), mark=True, via='connector')
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.codebook_round_trip(codes=[('K1', 'Kelp beds, gulls and rocks', 'Sea 2', 'Port')], second=False, via='qdpx')
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.check_queued(answer_now=1, n=3, topics=('kelp', 'gull', 'café'))
    state.inv1_page_matches_model()
    state.inv2_list_matches_page()
    state.inv3_connector_list()
    state.inv4_other_views()
    state.repeat_check(check_i=6, via='server')
    state.teardown()
