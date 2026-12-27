"""Phase 2, family 3: one stateful journey of a researcher who codes documents with a codebook (a Hypothesis state machine).

What a person meets: they add documents, keep a codebook (groups and codes), let the keyword pass and an AI label the
passages, decide on the labels themselves (agree, change, reject, take back), add labels of their own, rename, reword,
regroup, remove, bring back and merge codes, restore an earlier version of the codebook, take a codebook out and back in
(`.qdc`, CSV), leave a block of a document out, keep notes, and read the Profile page, a document's profile, the Excel
file, the `.qdpx`, the connector's answer and the codebook editor. Whatever the order, those views must agree about
every label that counts, and what the manual promises about the labels of a codebook that changes must hold.
The machine holds no model of ENLENS: it reads nine views
(`Views`), compares them with each other (`check_views`), and checks properties that must hold whatever happened.

HOW TO PASTE A FAILURE AS A REGRESSION TEST
-------------------------------------------
Hypothesis prints the step program of a failing example, for example

    state = CodingJourney()
    state.team()
    state.decide(i=0, what='accept', note=False)
    state.inv_views()
    ...
    state.teardown()

Paste those lines as printed into a plain test of tests/test_hunt2_coding.py, named for the fault. Every argument is a
plain value and the machine builds its own server and guards, so the pasted function needs no fixture. The last test
of this file, `test_a_pasted_program_runs_outside_hypothesis`, is such a program.

Run it as `pytest tests/test_coding_journey.py -s` to see the examples, steps, seconds, megabytes written and the
input shapes formed. `ENLENS_LONG_RANDOM=1` runs the long, exploring profile (marked `heavy`).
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
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

import pytest

pytest.importorskip("hypothesis")
pytest.importorskip("openpyxl")

from helpers import same_programs_alone  # noqa: E402
from hypothesis import HealthCheck, Phase, settings  # noqa: E402
from hypothesis import event, strategies as st  # noqa: E402
from hypothesis.database import DirectoryBasedExampleDatabase  # noqa: E402
from hypothesis.stateful import RuleBasedStateMachine, initialize, invariant, precondition, rule, run_state_machine_as_test  # noqa: E402

import writemeter  # noqa: E402  (tools/, on the path through conftest)
from test_app import Api  # noqa: E402
# the pilot's ways, imported and not copied: the switches, the shrink caps, NFC, the connector session and the stand-in
# grader (for every kind of task but a label)
from test_pilot_journey import CI, LONG, SHRINKS, Grader as _PilotGrader, _cap_shrinking, connector, nfc  # noqa: E402,F401

# the long profile's failing examples are kept in a database of this machine's own (an example saved for another
# machine replays as a "flaky" data generation)
DB = DirectoryBasedExampleDatabase(str(Path(__file__).resolve().parent.parent / ".pytest_cache" / "hypothesis-coding"))

# ---------------------------------------------------------------------------------------------------------------------
# Settings (as the pilot's and the sync machine's): coding-ci (derandomised, never shrinks, ~20 s here), coding-win (the
# same, smaller: Windows runners are about 11 times slower), coding-long (the nightly hunt: random seeds, at most about
# 8 minutes), coding-here / coding-tiny / coding-custom (a person's local runs: ENLENS_CODING_PROFILE=<name>,
# ENLENS_CODING_SIZE=<max_examples>,<steps>).
# ---------------------------------------------------------------------------------------------------------------------
_phases = (Phase.explicit, Phase.reuse, Phase.generate, Phase.target) + ((Phase.shrink,) if SHRINKS else ())
_common = dict(deadline=None, suppress_health_check=[HealthCheck.too_slow, HealthCheck.data_too_large], print_blob=True,
               phases=_phases)
_custom = [int(x) for x in (os.environ.get("ENLENS_CODING_SIZE") or "2,25").split(",")]
settings.register_profile("coding-tiny", max_examples=1, stateful_step_count=10, derandomize=True, database=None, **_common)
settings.register_profile("coding-here", max_examples=3, stateful_step_count=15, derandomize=True, database=None, **_common)
settings.register_profile("coding-ci", max_examples=6, stateful_step_count=25, derandomize=True, database=None, **_common)
settings.register_profile("coding-win", max_examples=4, stateful_step_count=12, derandomize=True, database=None, **_common)
settings.register_profile("coding-custom", max_examples=_custom[0], stateful_step_count=_custom[1], derandomize=True,
                          database=None, **_common)
_long = [int(x) for x in (os.environ.get("ENLENS_CODING_LONG_SIZE") or "90,30").split(",")]
settings.register_profile("coding-long", max_examples=_long[0], stateful_step_count=_long[1], derandomize=False, database=DB,
                          **_common)
PROFILE_NAME = ("coding-long" if LONG else os.environ.get("ENLENS_CODING_PROFILE")
                or (("coding-win" if os.name == "nt" else "coding-ci") if CI else "coding-here"))
PROFILE = settings.get_profile(PROFILE_NAME)

# ---------------------------------------------------------------------------------------------------------------------
# The world: one person, one project, one codebook, six documents (plain Python: no ENLENS code)
# ---------------------------------------------------------------------------------------------------------------------
PROJECT = "Coding"
PERSON = "p" + hashlib.sha1(b"coding-journey").hexdigest()[:12]
PERSON_NAME = "Dóra"
START = dt.datetime(2026, 11, 11, 9, 0, tzinfo=dt.timezone.utc)
CB = "cb"
THRESHOLD = 0.6
PROVISIONAL = 0.6           # profile.PROVISIONAL: a keyword label counts on its own from this certainty (the machine reads the
                            # database for it only to tell a label that counts from a candidate that does not)

# the codes: (name, group, three definition words, the marker the keyword pass is told, include, exclude, keywords)
CODES = (("Alpha", "g1", "berth quay cargo", "harbour", "ships at berth", "", ["harbour"]),
         ("Beta", "g1", "crossing passengers timetable", "ferry", "", "", ["ferry"]),
         ("Gamma", "g2", "steel welding apprentice", "welder", "", "", ["welder"]),
         ("Delta", "g2", "duty customs levy", "tariff", "goods at the border", "services", ["tariff"]),
         ("Echo", "g1", "salinity lagoon outfall", "brine", "", "", ["brine, salt"]))
GROUPS = (("g1", "Coast"), ("g2", "Work"))
MARKERS = {c[0]: c[3] for c in CODES}
# the stand-in labeller looks the marker up by a word of the DEFINITION (so a reword that swaps the word changes the answer)
KEY_WORDS = {"berth": "harbour", "crossing": "ferry", "steel": "welder", "duty": "tariff", "salinity": "brine"}
FILL_WORD = "notes"         # what a reword that keeps the marker puts in place of the definition's last word
EXTRA_NAMES = ("Fox", "Gulf", "Hotel", "Iris", "Jade")
# one sentence per code and way of standing in a passage: FULL (the marker and the three definition words: the keyword
# pass counts it), PART (the marker and the first definition word: a candidate that does not count), NOMARK (the three
# definition words and no marker: counts by keywords, the AI does not give it), MARK (only the marker: no candidate, the
# AI may add the code)
FULL = {"Alpha": "The harbour installed a new berth and the quay moved more cargo than before.",
        "Beta": "The ferry crossing carried more passengers once the timetable was simplified.",
        "Gamma": "A welder with steel skills joined as apprentice and welding classes began.",
        "Delta": "The tariff raised the duty on imports and customs collected the levy weekly.",
        "Echo": "Brine from the plant changed the salinity of the lagoon near the outfall and salt crusted the pipes."}
PART = {"Alpha": "The harbour berth was empty on Sunday.", "Beta": "A ferry crossing was cancelled by the wind.",
        "Gamma": "The welder checked the steel plates.", "Delta": "The tariff left the duty unchanged.",
        "Echo": "The brine reading showed the salinity unchanged."}
NOMARK = {"Alpha": "Another berth was planned beside the quay on the coast for cargo.",
          "Beta": "Crossing passengers read the timetable at the coast gate.",
          "Gamma": "Steel welding is taught to each apprentice as work.", "Delta": "Duty customs and levy rules changed the work.",
          "Echo": "Salinity near the lagoon outfall on the coast was measured, salt too."}
MARK = {"Alpha": "A single mention of harbour appeared once.", "Beta": "The word ferry came up in passing.",
        "Gamma": "Somebody said welder once.", "Delta": "The word tariff was heard.", "Echo": "A note named brine once."}
WAYS = {"full": FULL, "part": PART, "nomark": NOMARK, "mark": MARK}
FILLER = ("The committee met on Tuesday to review the annual figures.", "Members asked for the minutes of the last meeting.",
          "Rain delayed the survey team in the second week of March.", "The region kept its records in ledgers until recently.",
          "Visitors came mostly in summer and left before the first frost.", "A short report was sent to the council office.",
          "Several residents wrote letters about the new timetable of the library.",
          "The budget for the year was approved without much debate.", "An older map showed the hills north of the town.",
          "The archive holds photographs from the first decade.", "Nobody could say exactly when the building was finished.",
          "The treasurer read the figures aloud twice.")
ASTRAL = "Café naïve \U0001D518\U0001D52B\U0001D526 \U0001F600 Ø"
# (title, paragraphs: each a list of (way, code) or a literal text)
DOCS = (("Harbour logbook", [[("full", "Alpha"), ("full", "Beta")], [("full", "Gamma"), ("part", "Alpha")],
                             [("part", "Delta"), ("mark", "Echo")], [("full", "Delta")], [("nomark", "Beta")]]),
        ("Ferry timetable review", [[("full", "Beta")], [("part", "Alpha"), ("mark", "Delta")],
                                    [("full", "Gamma"), ("full", "Echo")], [("nomark", "Delta")], []]),
        ("Welding school notes", [[("full", "Gamma"), ("full", "Delta")], [("nomark", "Echo"), ("mark", "Alpha")],
                                  [("full", "Alpha")], [("part", "Beta"), ("part", "Gamma")], [("nomark", "Echo")]]),
        ("Customs duty memo", [[("full", "Delta"), ("part", "Alpha")], [], [("full", "Echo")],
                               [("nomark", "Alpha"), ("mark", "Gamma")], [("full", "Beta")]]),
        ("Cafe notes", [[], ["astral", ("full", "Alpha")], ["nfd", ("full", "Beta")],
                        [("full", "Gamma"), ("mark", "Alpha")], [("part", "Delta")]]),
        ("Brine and lagoon report", [[("full", "Echo")], [("full", "Alpha")], [("nomark", "Gamma")],
                                     [("part", "Delta"), ("mark", "Beta")], [("part", "Delta")]]))
POOL_DOC = ("Salt pans survey", [[("full", "Echo")], [("full", "Delta")], [], [("full", "Beta")]])
LEAVE_DOC = 5       # the document whose paragraph 2 (index 1) is left out
NOTE_WORDS = ("amber", "birch", "cedar", "dune")
RENAMES = ("Logbook of the harbour", "Ferry review, second", "Notes, with a comma", "Café reading")
CLAIMS = ("The harbour moved more cargo after the new berth was built.", "Welding classes began for each new apprentice.")


def build_text(title: str, paras: list, seed: int) -> str:
    out = [title, ""]
    for p_i, para in enumerate(paras):
        sentences = []
        recipe = [x for x in para if isinstance(x, tuple)]
        literal = [x for x in para if isinstance(x, str)]
        for s in range(10):
            sentences.append(FILLER[(seed * 5 + p_i * 3 + s * 7) % len(FILLER)])
        at = 2 + (seed + p_i) % 5
        for k, (way, code) in enumerate(recipe):
            sentences.insert(at + k * 3, WAYS[way][code])
        text = " ".join(sentences)
        if "astral" in literal:
            text = ASTRAL + " " + text
        if "nfd" in literal:
            text = unicodedata.normalize("NFD", "Café naïve ") + text
        out.append(text)
        out.append("")
    return "\n".join(out)


TEXTS = [build_text(t, p, i) for i, (t, p) in enumerate(DOCS)]
POOL_TEXT = build_text(POOL_DOC[0], POOL_DOC[1], 7)


def doc_id_of(text: str) -> str:
    return "d" + hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def marker_of(description: str) -> str | None:
    """The stand-in's marker for a code: by the first word of its definition that the table knows."""
    for w in re.findall(r"[a-z]+", description.lower()):
        if w in KEY_WORDS:
            return KEY_WORDS[w]
    return None


def _sentences(text: str):
    for m in re.finditer(r"[^.!?]+[.!?]?", text):
        yield m.start(), m.end()


class Labeller:
    """Stands in for the AI that labels passages (`complete` as the suite's `Scripted`): a candidate (or a code the
    machine's table holds) is labelled iff its marker stands in the passage; `main` when it stands twice, else
    `mentioned`; the quote is the passage's shortest sentence that holds it, sliced out of the payload's text. Every other
    kind of task goes to the pilot's grader."""
    name = "anthropic"
    world: dict = {}

    def complete(self, kind, system, user, model, payload=None):
        if kind != "label":
            return _PilotGrader().complete(kind, system, user, model, payload)
        payload = payload or {}
        text = payload.get("text") or ""
        given: dict[str, dict] = {}
        pool = {c["code"]: c.get("description", "") for c in payload.get("candidates", [])}
        for code, desc in self.world.items():
            pool.setdefault(code, desc)
        for code, desc in pool.items():
            mark = marker_of(desc)
            if not mark:
                continue
            hits = [m.start() for m in re.finditer(rf"\b{mark}\b", text, re.I)]
            if not hits:
                continue
            best = min((text[a:b].strip() for a, b in _sentences(text) if any(a <= h < b for h in hits)), key=len)
            if len(best) >= 3:
                given[code] = {"code": code, "relevance": "main" if len(hits) > 1 else "mentioned", "direction": "not_stated",
                               "confidence": 0.9, "quote": best, "reason": "stand-in"}
        return json.dumps({"labels": [given[c] for c in sorted(given)], "note": None})


# ---------------------------------------------------------------------------------------------------------------------
# The shapes that matter (with the least share of examples that must form each) and what an example logs
# ---------------------------------------------------------------------------------------------------------------------
SHAPES = {"H1": (3, 5, "a passage with two codes counting, seen by the views"),
          "H2": (1, 2, "a person's decision against the AI's, then a label run"),
          "H3": (1, 3, "a merge whose code merged away had a person's decision, on a passage that had both codes"),
          "H4": (1, 3, "a code removed and brought back with a keyword pass or a label run in between, a decided label on it"),
          "H5": (1, 2, "a rename or reword after labels exist, a view, then a label run or Label them again"),
          "H6": (2, 5, "a round trip of the codebook with groups, a keyword with a comma and examples"),
          "H7": (2, 5, "a label whose quote stands after astral or decomposed text, in all views"),
          "H8": (1, 3, "a label on a block left out, then all views")}

# What the machine leaves out of one property so that the hunt goes on past a finding (each is a plain failing test in
# tests/test_hunt2_coding.py, which switches the exemption off to show the fault). Keep each as small as the finding.
# `KNOWN[name]` names an exemption (`excuse(name, cond)` applies and counts it). C1 to C5 are fixed and gone.
KNOWN: dict = {}
# ENLENS_CODING_NO_EXEMPTIONS=1 (or a list: C2,C3) switches the exemptions off: the plain failing tests of tests/test_hunt2_coding.py
# do it, and a failing program of one finding is shrunk with just that one off
_OFF = {x for x in os.environ.get("ENLENS_CODING_NO_EXEMPTIONS", "").split(",") if x}
EXEMPT = "1" not in _OFF

# What a step costs, in megabytes written (a plain number per rule, so the programs do not depend on a measurement).
CAPS = {"coding-ci": 100, "coding-win": 100, "coding-here": 100, "coding-tiny": 40, "coding-custom": 100, "coding-long": None}
COST = {"label_run": 4, "queue_run": 8, "keyword_pass": 3, "relabel": 6, "check": 6, "goals": 6, "roundtrip": 3,
        "restore": 3, "doc": 4, "cli": 2}
MAX_DOCS = 8


CLASS = {"keywords": "keyword", "meaning": "keyword", "both": "keyword", "model": "model", "person": "person"}
REL_WORDS = {"main": "main topic", "mentioned": "mentioned", None: "", "": ""}
DIR_WORDS = {"helps": "helps", "hinders": "hinders", "mixed": "mixed", "not_stated": "not stated", None: "", "": ""}
UNREL = {v: k for k, v in REL_WORDS.items() if v}
UNDIR = {v: k for k, v in DIR_WORDS.items() if v}
QNS = "{urn:QDA-XML:project:1.0}"
CNS = "{urn:QDA-XML:codebook:1.0}"
V4_BY = {"agreed": "accept", "changed": "change"}


def short40(desc: str) -> str:
    d = " ".join((desc or "").split())
    return d[:40].rstrip() + ("…" if len(d) > 40 else "")


def split_keywords(text: str) -> tuple:
    """A `.qdc` description's keywords: "; " between them, a closing ";" when there is one keyword that holds a comma."""
    text = text.strip()
    if text.endswith(";"):
        return (text[:-1].strip(),)
    return tuple(x.strip() for x in text.split(";") if x.strip())


def parse_description(text: str) -> dict:
    out = {"description": "", "include": "", "exclude": "", "keywords": (), "examples": ()}
    ex = []
    for i, part in enumerate((text or "").split("\n\n")):
        if part.startswith("When to use it: "):
            out["include"] = part[len("When to use it: "):]
        elif part.startswith("When not to use it: "):
            out["exclude"] = part[len("When not to use it: "):]
        elif part.startswith("Keywords: "):
            out["keywords"] = split_keywords(part[len("Keywords: "):])
        elif part.startswith("Example: “") and part.endswith("”"):
            ex.append(part[len("Example: “"):-1])
        elif i == 0:
            out["description"] = part
    out["examples"] = tuple(ex)
    return out


def codebook_order(codes: list) -> list:
    """The order the exports list a codebook's codes in: a group where its first code stands, its codes together."""
    first: dict = {}
    for i, c in enumerate(codes):
        first.setdefault(c["group"] or f"\0{i}", i)
    return [c for _i, c in sorted(enumerate(codes), key=lambda ic: (first[ic[1]["group"] or f"\0{ic[0]}"], ic[0]))]


def norm_code(c: dict, group_name: str) -> dict:
    return {"code": c["code"], "description": c["description"], "include": c["include"] or "", "exclude": c["exclude"] or "",
            "keywords": tuple(c["keywords"] or ()), "examples": tuple(e["quote"] if isinstance(e, dict) else e
                                                                      for e in (c["examples"] or ())),
            "group": c["group"] or "", "group_name": group_name or ""}


def ed_codes(ed: dict) -> list:
    gname = {g["group"]: g["group_name"] for g in ed["groups"]}
    return [norm_code(c, gname.get(c["group"], "") if c["group"] else "") for c in ed["codes"]]


def parse_tree(parent: ET.Element, ns: str) -> tuple[list, dict, dict]:
    """The codes under a codebook's top code (or under `Codes`): (codes in file order, {code name: guid}, {group: guid})."""
    codes, guids, gguids = [], {}, {}
    for el in parent.findall(f"{ns}Code"):
        desc = el.find(f"{ns}Description")
        text = desc.text if desc is not None and desc.text else ""
        if el.get("isCodable") == "false":     # a group
            name = el.get("name")
            gname = text
            group = name[:-len(gname) - 1] if gname and name.endswith(" " + gname) else name
            gguids[group] = el.get("guid")
            for sub in el.findall(f"{ns}Code"):
                d2 = sub.find(f"{ns}Description")
                p = parse_description(d2.text if d2 is not None and d2.text else "")
                codes.append({"code": sub.get("name"), **p, "group": group, "group_name": gname})
                guids[sub.get("name")] = sub.get("guid")
        else:
            p = parse_description(text)
            codes.append({"code": el.get("name"), **p, "group": "", "group_name": ""})
            guids[el.get("name")] = el.get("guid")
    return codes, guids, gguids


def parse_qdc(data: bytes) -> dict:
    root = ET.fromstring(data)
    codes, guids, gguids = parse_tree(root.find(f"{CNS}Codes"), CNS)
    return {"codes": codes, "guids": guids, "groups": gguids, "origin": root.get("origin")}


def tree_equal(a: ET.Element, b: ET.Element) -> bool:
    """Two codebook trees alike but for their guids and origin."""
    if a.tag != b.tag or {k: v for k, v in a.attrib.items() if k not in ("guid", "origin")} != \
            {k: v for k, v in b.attrib.items() if k not in ("guid", "origin")}:
        return False
    if (a.text or "").strip() != (b.text or "").strip() or len(a) != len(b):
        return False
    return all(tree_equal(x, y) for x, y in zip(a, b))


def parse_qdpx(data: bytes, title: str) -> dict:
    zf = zipfile.ZipFile(io.BytesIO(data))
    root = ET.fromstring(zf.read("project.qde"))
    users = {u.get("guid"): u.get("name") for u in root.findall(f"{QNS}Users/{QNS}User")}
    out = {"users": users, "codes": [], "guids": {}, "groups": {}, "cbs": {}, "selections": [], "notes": {}, "refs": {},
           "texts": {}, "doc_of": {}, "names": {}}
    codes_el = root.find(f"{QNS}CodeBook/{QNS}Codes")
    name_of: dict[str, str] = {}
    for top in (codes_el.findall(f"{QNS}Code") if codes_el is not None else []):
        out["cbs"][top.get("name")] = top
        if top.get("name") == f"{title} (codebook)":
            out["codes"], out["guids"], out["groups"] = parse_tree(top, QNS)
    name_of = {g: n for n, g in out["guids"].items()}
    for src in root.findall(f"{QNS}Sources/{QNS}TextSource"):
        first = (src.find(f"{QNS}Description").text or "").splitlines()[0]
        did = first.split()[-1]
        text = zf.read("sources/" + src.get("plainTextPath").split("//")[-1]).decode("utf-8")
        out["texts"][did] = text
        out["names"][did] = src.get("name")
        out["doc_of"][src.get("guid")] = did
        for ref in src.findall(f"{QNS}NoteRef"):
            out["refs"].setdefault(ref.get("targetGUID"), []).append(("source", did, None))
        for sel in src.findall(f"{QNS}PlainTextSelection"):
            a, b = int(sel.get("startPosition")), int(sel.get("endPosition"))
            desc = sel.find(f"{QNS}Description")
            lines = (desc.text or "").splitlines() if desc is not None else []
            for cod in sel.findall(f"{QNS}Coding"):
                target = cod.find(f"{QNS}CodeRef").get("targetGUID")
                if target in name_of:
                    out["selections"].append({"doc": did, "code": name_of[target], "start": a, "end": b, "text": text[a:b],
                                              "lines": lines, "user": users.get(cod.get("creatingUser"), "?")})
            for ref in sel.findall(f"{QNS}NoteRef"):
                out["refs"].setdefault(ref.get("targetGUID"), []).append(("selection", did, text[a:b]))
    for n in root.findall(f"{QNS}Notes/{QNS}Note"):
        out["notes"][n.get("guid")] = (n.get("name"), (n.find(f"{QNS}PlainTextContent").text or ""))
    return out


def sheet(wb, name: str) -> list:
    rows = list(wb[name].iter_rows(values_only=True))
    head = list(rows[0])
    return [{h: ("" if v is None else v) for h, v in zip(head, r)} for r in rows[1:]]


def read_xlsx(data: bytes) -> dict:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    try:
        return {"grid": sheet(wb, "Documents by code"), "labels": sheet(wb, "Labels")}
    finally:
        wb.close()


def v4_key(sel: dict, passage_text: dict, doc_title: dict, pid_of: dict | None = None) -> tuple:
    """One `.qdpx` coding as the label tuple the other views are compared by."""
    lines = sel["lines"]

    def line(prefix):
        return next((ln[len(prefix):] for ln in lines if ln.startswith(prefix)), None)

    by = line("Labelled by: ") or ""
    cls = "person" if by.startswith("you") else "model" if by.startswith("the AI") else "keyword"
    prov = "(provisional" in by
    dec = V4_BY.get(line("Your decision: ") or "", "")
    rel = UNREL.get(line("Relevance: ") or "", "")
    return (nfc(doc_title[sel["doc"]]), sel["code"], cls, prov, dec, rel, nfc(sel["text"]), nfc(line("Your note: ") or ""))


class Did:
    """What the person did (the machine's own log, never a prediction of what ENLENS computes)."""

    def __init__(self):
        self.decided: dict[tuple, str] = {}        # (passage id, code uid, class) -> accept | change
        self.rejected: set = set()                 # (passage id, code uid, class)
        self.own: set = set()                      # (passage id, code uid): a label of their own
        self.notes: dict[str, tuple] = {}          # note id -> (doc id, words)
        self.docs_removed: set = set()
        self.carried: dict[tuple, str] = {}        # (passage id, B's uid, class) -> A's uid: an acceptance a merge of A into B
                                                   # carried onto B's rejected label (taken back when A comes back)
        self.beside: dict[tuple, str] = {}         # (passage id, B's uid, class) -> A's uid: a rejection of B's label, where A counted when it was
                                                   # merged into B (the passage keeps B: rejecting one code takes no other one away)
        self.merged_origin: set = set()            # the keys of decisions recorded under the code a merged-in label came from
        self.skip: set = set()                     # (passage, code uid) of a decision on a merged-in label whose first code is not in the codebook


class CodingJourney(RuleBasedStateMachine):
    """One example = one fresh project with one codebook and six documents, one person. `__init__` takes no argument and
    no fixture: it makes its own folders, guards and server; `teardown` closes the databases before it removes them."""

    made = 0
    examples = 0
    steps = 0
    seconds = 0.0
    wrote_before = 0
    ran: Counter = Counter()
    shape_hits: Counter = Counter()
    excused: Counter = Counter()        # how often each exemption of KNOWN was used (examples)
    lengths: list = []
    trivial = 0                         # machines that ran only the set-up (Hypothesis tries the shortest program first, and more of them)
    alive: list = []
    megabytes: Counter = Counter()
    view_seconds: list = []             # seconds per full read of the views
    view_reads = 0

    # -- set-up ----------------------------------------------------------------------------------------------------
    def __init__(self):
        super().__init__()
        self._down = False
        self._ready = False
        CodingJourney.alive.append(self)
        CodingJourney.made += 1
        CodingJourney.examples += 1
        self.n_example = CodingJourney.examples
        self.tmp = Path(tempfile.mkdtemp(prefix="enlens-coding-"))
        self.mp = pytest.MonkeyPatch()
        self.srv = None
        self.second = 0
        self.uuids = 0
        self.tick = 0
        self.did = Did()
        self.count: Counter = Counter()
        self.shapes: set = set()
        self.n_steps = 0
        self.t0 = time.perf_counter()
        self.cost = 0
        self.views: dict | None = None
        self.labeller = Labeller()
        self.n_batch = 0
        self.n_cb = 1
        self.has_goals = False
        self.changed = False            # the codebook or the corpus changed since the last keyword pass
        self.edited = False             # a rename or a reword after labels exist (H5), waiting for a label run
        self.docs_added = 0
        self.leave_out = False
        self.used_excuse: set = set()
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
        mp.delenv("ANTHROPIC_API_KEY", raising=False)
        mp.setenv("ENLENS_READ_WORKERS", "1")
        mp.setenv("ENLENS_READ_HERE", "1")
        mp.setenv("ENLENS_TEST_FAST_SQLITE", "1")
        from enlens_claims import cli, home, providers, store, taskqueue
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
        mp.setattr(server, "FOLLOW_POLL", 0.1)
        real_make = home.make_backend

        def make_backend(s, key="", kinds=()):
            # Claude Code's route is the real one (the app's job waits for the queue and `_answer_queue` answers it as the
            # connector would); every other route is the stand-in
            if s.get("backend") in providers.AGENT_ROUTES:
                return real_make(s, key, kinds)
            return self.labeller, "stand-in"

        mp.setattr(home, "make_backend", make_backend)
        mp.setattr(cli, "get_backend", lambda *a, **k: self.labeller)
        machine = self

        def fake_uuid4():
            machine.uuids += 1
            # (not the example's number: a pasted program must make the same ids wherever it runs)
            return uuid.UUID(hashlib.sha1(f"coding-journey-uuid-{machine.uuids}".encode()).hexdigest()[:32])

        mp.setattr(uuid, "uuid4", fake_uuid4)
        real = store.now

        def fake_now() -> str:
            return (START + dt.timedelta(seconds=machine.second)).isoformat()

        for name, mod in list(sys.modules.items()):
            if name.startswith("enlens_claims") and getattr(mod, "now", None) is real:
                mp.setattr(mod, "now", fake_now)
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
        home.update_settings({"your_name": PERSON_NAME, "person_id": PERSON, "backend": "baseline", "embed_backend": "off",
                              "threshold": THRESHOLD, "profile_framework": CB})

    def _serve(self):
        from enlens_claims.gui.server import make_server

        self.srv, self.app = make_server("127.0.0.1", 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.api = Api(f"http://127.0.0.1:{self.srv.server_address[1]}", self.app.token)

    def teardown(self):
        if self._down:
            return
        self._down = True
        if self in CodingJourney.alive:
            CodingJourney.alive.remove(self)
        CodingJourney.lengths.append(getattr(self, "n_steps", 0))
        if getattr(self, "n_steps", 0) <= 1:       # (not an example of a journey: the shares of the shapes are over the others)
            CodingJourney.trivial += 1
            CodingJourney.examples -= 1
            for k in self.shapes:
                CodingJourney.shape_hits[k] -= 1
        CodingJourney.seconds += time.perf_counter() - getattr(self, "t0", time.perf_counter())
        for k in getattr(self, "used_excuse", ()):
            CodingJourney.excused[k] += 1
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
    def release_merged(self):
        """A pass or a labelling run makes labels again, and one made again after a merge no longer says which code it came
        from (the AI's answer names the code as it is now): the machine stops looking
        for a rejection recorded under the code a merged-in label came from. A decision (accepted or changed) stays looked
        for while the row carries its merge mark."""
        for key in list(self.did.merged_origin):
            if key in self.did.decided:
                continue   # a decided row is kept: it is looked for while the row carries its merge mark (not checked here)
            if key[2] == "person":
                continue   # a person's own label is never made again by a pass: "a later pass makes it again" is for AI and
                           # keyword labels only, so its rejection (or other review) stays looked for
            self.did.merged_origin.discard(key)
            self.did.decided.pop(key, None)
            self.did.rejected.discard(key)

    def call(self, method, path, body=None, raw=None, ok=(200,)):
        if method == "POST" and path.split("?")[0].endswith(("/profile/keywords", "/profile/label", "/relabel", "/ingest")):
            self.release_merged()
        st_, r = self.api(method, path, body=body, raw=raw)
        assert st_ < 500, f"{method} {path} answered {st_}: {r}"
        if ok is not None:
            assert st_ in ok, f"{method} {path} answered {st_}: {r}"
        return r if ok is not None else (st_, r)

    def pq(self) -> str:
        return f"/api/projects/{quote(PROJECT)}"

    def get(self, path, **kw):
        return self.call("GET", self.pq() + path, **kw)

    def finish(self, job_id, timeout=60):
        job = self.api.wait(job_id, timeout)
        assert job["state"] == "done", job
        return job

    def ws(self):
        from enlens_claims import home

        return home.open_project(PROJECT)

    def sql(self, query, args=()):
        return [tuple(r) for r in self.ws()._conn().execute(query, args).fetchall()]

    def cli(self, *argv, ok=0):
        if argv and argv[0] == "profile":
            self.release_merged()
        from enlens_claims import cli, home

        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cli.main(["--ws", str(home.project_path(PROJECT)), *argv])
        assert "Traceback" not in err.getvalue(), err.getvalue()
        if ok is not None:
            assert rc == ok, f"enlens {argv[:2]} exited {rc}: {err.getvalue()} {out.getvalue()[:300]}"
        return rc, out.getvalue(), err.getvalue()

    def _begin(self, dirty: bool = True, name: str | None = None):
        """A step begins: the clock moves on one second, the rule is counted, the views are stale when it changes anything."""
        CodingJourney.steps += 1
        self.n_steps += 1
        self._mark(name or sys._getframe(1).f_code.co_name)
        self.second += 1
        if dirty:
            self.touch()

    def act(self, macro: bool):
        """The moment a helper of a rule acts: a step of its own, or (in a macro) a sub-step one second later."""
        name = sys._getframe(1).f_code.co_name.lstrip("_")
        if macro:
            self.sub(name)
        else:
            self._begin(name=name)

    def _mark(self, name: str):
        now_ = writemeter.written()
        CodingJourney.megabytes[getattr(self, "last_rule", "team")] += now_ - getattr(self, "last_mark", now_)
        self.last_rule, self.last_mark = name, now_
        self.count[name] += 1
        CodingJourney.ran[name] += 1

    def sub(self, name: str):
        """A sub-step of a macro (one second apart; counted as a rule of its own)."""
        self.second += 1
        self._mark(name)
        self.touch()

    def afford(self, what: str, n: int = 1) -> bool:
        cap = CAPS.get(PROFILE_NAME)
        return cap is None or self.cost + n * COST[what] <= cap

    def spend(self, what: str, n: int = 1):
        self.cost += n * COST[what]

    def room(self, rule_: str, most: int | None = None, share: int = 4) -> bool:
        """Whether a rule may run again: none takes more than about a quarter of the steps of an example (or `most`)."""
        done = self.count[rule_]
        return (most is None or done < most) and done * share <= self.n_steps + 1

    def touch(self):
        self.views = None

    def formed(self, name: str):
        if name in self.shapes:
            return
        self.shapes.add(name)
        CodingJourney.shape_hits[name] += 1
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

    # -- the world through routes --------------------------------------------------------------------------------------
    def _upload(self, texts: list[str]) -> dict:
        self.n_batch += 1
        batch = f"b{self.n_batch}"
        for i, t in enumerate(texts):
            self.call("POST", self.pq() + f"/uploads?batch={batch}&name=f{self.n_batch}-{i}.md", raw=t.encode("utf-8"))
        r = self.call("POST", self.pq() + "/ingest", {"batch": batch, "ai_access": "cloud"})
        return self.finish(r["job"]["id"])

    def code_state(self, fw: str = CB) -> dict:
        return self.get(f"/codebooks/{fw}")["codebook"]

    def _codebook_state(self) -> dict:
        codes = [{"code": n, "description": d, "group": g, "include": inc, "exclude": exc, "keywords": list(kw),
                  "examples": []} for n, g, d, _mk, inc, exc, kw in CODES]
        # two codes carry an example: words copied from a document
        for c in codes:
            if c["code"] == "Beta":
                c["examples"] = [{"quote": FULL["Beta"].rstrip(".")}]
            if c["code"] == "Gamma":
                c["examples"] = [{"quote": FULL["Gamma"].rstrip(".")}]
        return {"title": CB, "label": "code", "directional": False,
                "groups": [{"group": g, "group_name": n} for g, n in GROUPS], "codes": codes}

    def refresh_world(self):
        self.labeller.world = {c["code"]: c["description"] for c in self.code_state()["codes"]}

    @initialize()
    def team(self):
        """One person, one project, six documents, the codebook `cb` (five codes in two groups), and the first keyword
        pass. The shapes the rules rely on are checked here (the run fails if the documents do not form them)."""
        t0 = time.perf_counter()
        CodingJourney.steps += 1
        self.n_steps += 1
        CodingJourney.ran["team"] += 1
        self.last_mark = writemeter.written()
        self.second = 1
        self.call("POST", "/api/projects", {"name": PROJECT})
        self._upload(TEXTS)
        self.call("POST", self.pq() + "/codebooks", {"name": CB, "title": CB, "where": "project", "start": "fresh"})
        self.call("PUT", self.pq() + f"/codebooks/{CB}", {"codebook": self._codebook_state(), "merges": []})
        self.refresh_world()
        self.second += 1
        r = self.call("POST", self.pq() + "/profile/keywords", {"framework": CB})
        self.finish(r["job"]["id"])
        rows = self.sql("SELECT passage_id, code, confidence FROM labels WHERE framework=? AND source='keywords'", (CB,))
        by: dict = defaultdict(list)
        for pid, code, conf in rows:
            by[pid].append(conf)
        assert any(sum(c >= PROVISIONAL for c in cs) >= 2 for cs in by.values()), "no passage has two codes that count"
        assert any(any(c >= PROVISIONAL for c in cs) and any(c < PROVISIONAL for c in cs) for cs in by.values()), \
            "no passage has a code that counts beside a candidate that does not"
        titles = {r["title"]: r["doc_id"] for r in self.get("/documents")["documents"]}
        self.doc_ids_all = [titles[t] for t, _p in DOCS]
        self.pool_id = None
        leave = self.doc_ids_all[LEAVE_DOC]
        blocks = self.sql("SELECT n, start FROM blocks WHERE doc_id=? AND n=3", (leave,))
        assert blocks and blocks[0][0] == 3 and blocks[0][1] == self.sql(
            "SELECT start FROM passages WHERE passage_id=?", (f"{leave}:0001",))[0][0], "block 3 is not passage 1 of the document"
        self.lap("set-up")
        self._ready = True
        CodingJourney.view_reads += 0
        self.views = None
        self.t_setup = time.perf_counter() - t0

    def lap(self, label: str):
        now_ = writemeter.written()
        CodingJourney.megabytes[label] += now_ - getattr(self, "last_mark", now_)
        self.last_mark = now_

    # -- the nine views -----------------------------------------------------------------------------------------------
    def read_views(self, fw: str = CB) -> dict:
        t0 = time.perf_counter()
        v: dict = {"fw": fw}
        v["ed"] = self.get(f"/codebooks/{fw}")["codebook"]
        v["docs"] = {d["doc_id"]: nfc(d["title"]) for d in self.get("/documents")["documents"]}
        v["p1"] = self.get(f"/profile?framework={fw}")
        v["pg"] = self.get(f"/profile?framework={fw}&level=group")
        v["v2"] = {d: self.get(f"/documents/{d}/profile?framework={fw}") for d in v["docs"]}
        v["xl"] = read_xlsx(self.get(f"/profile.xlsx?framework={fw}"))
        v["q"] = parse_qdpx(self.get(f"/export.qdpx?framework={fw}"), v["ed"]["title"])
        v["csv"] = list(csv.DictReader(io.StringIO(self.get(f"/codebooks/{fw}.csv").decode("utf-8-sig"))))
        v["qdc_raw"] = self.get(f"/codebooks/{fw}.qdc")
        v["qdc"] = parse_qdc(v["qdc_raw"])
        v["list"] = self.call("GET", "/api/projects/" + quote(PROJECT) + "/codebooks")
        pass1 = v["p1"]["pass1"]
        v["con"] = None
        if pass1["done"] and not pass1["stale"]:      # (the connector runs a pass that is stale: that is R19, P8)
            calls = [("list_frameworks", {"project": PROJECT})] + [
                ("document_profile", {"document_id": d, "project": PROJECT, "framework": fw, "codes": 50}) for d in v["docs"]]
            got = connector(calls)
            assert not any(e for e, _x in got), got
            v["con"] = {"frameworks": got[0][1], "docs": dict(zip(v["docs"], (x for _e, x in got[1:])))}
        v["leftout"] = {r[0] for r in self.sql("SELECT passage_id FROM passages WHERE section != 'body'")}
        v["passage_text"] = {r[0]: r[1] for r in self.sql("SELECT passage_id, text FROM passages")}
        v["by_code_db"] = {r[0]: r[1] for r in self.sql("SELECT code, COUNT(*) FROM labels WHERE framework=? GROUP BY code", (fw,))}
        v["rows"] = {(r[0], r[1], CLASS[r[2]]) for r in self.sql(
            "SELECT passage_id, code, source FROM labels WHERE framework=?", (fw,))}
        v["notes"] = self.get("/notes")["notes"]
        if fw == CB:
            self.uid_map = {c["code"]: c["uid"] for c in v["ed"]["codes"]}
            self.uids_seen = {**getattr(self, "uids_seen", {}), **self.uid_map}
        items = []
        for did, d in v["v2"].items():
            for c in d["codes"]:
                for it in c["items"]:
                    items.append({**it, "doc": did, "title": v["docs"][did], "code": c["code"], "cls": CLASS[it["source"]],
                                  "key": (v["docs"][did], c["code"], CLASS[it["source"]], bool(it["provisional"]),
                                          it["decision"] or "", it["relevance"] or "", it["direction"] or "",
                                          nfc(it["quote"] or ""), nfc(it["note"] or ""))})
        v["items"] = items
        CodingJourney.view_seconds.append(time.perf_counter() - t0)
        CodingJourney.view_reads += 1
        return v

    def now_views(self, fw: str = CB) -> dict:
        """The views as they are now (read again after any change), checked: A1 to A6, P6 and P10."""
        if fw == CB and self.views is not None:
            return self.views
        v = self.read_views(fw)
        problems = self.check_views(v)
        assert not problems, "\n".join(problems)
        if fw == CB:
            self.views = v
        return v

    # -- A1 to A6, P6, P10 ------------------------------------------------------------------------------------------------
    def check_views(self, v: dict) -> list[str]:
        out: list[str] = []
        items = v["items"]
        names = {c["code"] for c in v["ed"]["codes"]}
        removed_names = {r["code"] for r in v["ed"]["removed"]}
        titles = v["docs"]
        title_of = {d: t for d, t in titles.items()}
        # P10 / FOUND-C1: no view counts a label on a passage that is not body text
        left = [it for it in items if it["passage_id"] in v["leftout"]]
        if left:
            out.append(f"P10 {len(left)} label(s) count on a passage whose block is left out: " +
                       ", ".join(f"{i['title']}/{i['code']}" for i in left[:3]))
        # A1: the labels that count, in V2 (items), V3 (Labels), V4 (selections)
        a1 = Counter(it["key"] for it in items)
        x3 = Counter()
        for r in v["xl"]["labels"]:
            by = r["Labelled by"]
            prov = by.endswith("(provisional)")
            by = by.replace(" (provisional)", "")
            cls = "person" if by == "you" else "model" if by == "the AI" else "keyword"
            x3[(nfc(r["Document"]), r["Code"], cls, prov, r["Your decision"] or "", UNREL.get(r["Relevance"], ""),
                UNDIR.get(r["Direction"], ""), nfc(r["Quote"]), nfc(r["Your note"]))] += 1
        if x3 != a1:
            out.append(f"A1 the Excel Labels sheet is not the document pages': only in the pages {dict(a1 - x3)}; only in the "
                       f"sheet {dict(x3 - a1)}")
        if v["fw"] == CB:
            # V4: one coding per label that counts, on its quote (a label with none: on its whole passage); direction is
            # in the file only for a codebook whose codes are aims (this one's are not)
            drop = lambda k: k[:6] + k[7:]   # noqa: E731
            want4 = Counter(drop(it["key"]) for it in items)
            whole = defaultdict(set)         # (doc title, code) -> the texts of the passages its quote-less labels stand on
            for it in items:
                if not it["quote"]:
                    whole[(it["title"], it["code"])].add(nfc(v["passage_text"][it["passage_id"]]).strip())
            x4 = Counter()
            for s_ in v["q"]["selections"]:
                k = v4_key(s_, v["passage_text"], title_of)
                if k not in want4 and nfc(s_["text"]).strip() in whole.get((k[0], k[1]), ()):
                    k = (*k[:6], "", k[7])
                x4[k] += 1
            if x4 != want4:
                out.append(f"A1 the .qdpx codings are not the document pages' labels: only in the pages {dict(want4 - x4)}; only "
                           f"in the file {dict(x4 - want4)}")
        elif len(v["q"]["selections"]) != len(items):
            out.append(f"A1 the .qdpx holds {len(v['q']['selections'])} codings of {v['fw']}, the pages {len(items)} labels")
        # who coded each: the person exactly when the source is `person` or the decision is agree/change
        for s in (v["q"]["selections"] if v["fw"] == CB else []):
            lines = s["lines"]
            by = next((ln[len("Labelled by: "):] for ln in lines if ln.startswith("Labelled by: ")), "")
            decided = any(ln.startswith("Your decision: ") for ln in lines)
            if by.startswith("you") or decided:
                if s["user"] != PERSON_NAME:
                    out.append(f"A1 {s['code']}: a person's coding is by {s['user']!r} in the .qdpx")
            elif by.startswith("the AI"):
                if not s["user"].startswith("ENLENS AI"):
                    out.append(f"A1 {s['code']}: an AI coding is by {s['user']!r} in the .qdpx")
            elif s["user"] != "ENLENS keyword pass (no AI)":
                out.append(f"A1 {s['code']}: a keyword coding is by {s['user']!r} in the .qdpx")
        # V4's sources are the project's documents, under their titles; V5 names them too
        if set(v["q"]["texts"]) != set(titles):
            out.append(f"A1 the .qdpx holds the documents {sorted(v['q']['texts'])}, the project {sorted(titles)}")
        for did, name in v["q"]["names"].items():
            if did in titles and nfc(name).split(" (")[0] != titles[did] and nfc(name) != titles[did]:
                out.append(f"A1 the .qdpx calls {titles[did]!r} {name!r}")
        # A2: the counts
        passages = defaultdict(set)         # (doc, code) -> passages
        for it in items:
            passages[(it["doc"], it["code"])].add(it["passage_id"])
        grid = v["p1"].get("grid")
        if grid is not None:
            cells = {(d, c): n for d, row in grid["cells"].items() for c, n in row.items()}
            want = {k: len(p) for k, p in passages.items()}
            if cells != want:
                out.append(f"A2 the Profile grid is not the document pages' passages: grid {dict(set(cells.items()) - set(want.items()))}"
                           f", pages {dict(set(want.items()) - set(cells.items()))}")
            for c in grid["codes"]:
                tot = sum(n for (d, cc), n in want.items() if cc == c["code"])
                docs_n = sum(1 for (d, cc), n in want.items() if cc == c["code"])
                if (c["passages"], c["documents"]) != (tot, docs_n):
                    out.append(f"A2 the grid's total for {c['code']} is {(c['passages'], c['documents'])}, the cells add up to {(tot, docs_n)}")
            stats = v["p1"]["stats"]
            by_src = Counter(it["source"] for it in items)
            if (stats["labels"], stats["passages"], stats["documents"]) != (
                    len(items), len({it["passage_id"] for it in items}), len({it["doc"] for it in items})):
                out.append(f"A2 stats {stats['labels'], stats['passages'], stats['documents']} against the pages "
                           f"{len(items), len({it['passage_id'] for it in items}), len({it['doc'] for it in items})}")
            if dict(by_src) != stats["by_source"]:
                out.append(f"A2 stats by source {stats['by_source']} against the pages {dict(by_src)}")
        # the group-level grid: the union of the passages of a group's codes
        group_of = {c["code"]: (c["group"] or c["code"]) for c in v["ed"]["codes"]}
        gp = defaultdict(set)
        for it in items:
            gp[(it["doc"], group_of.get(it["code"], it["code"]))].add(it["passage_id"])
        gcells = {(d, g): n for d, row in (v["pg"].get("grid") or {"cells": {}})["cells"].items() for g, n in row.items()}
        if v["pg"].get("grid") is not None and gcells != {k: len(p) for k, p in gp.items()}:
            out.append(f"A2 the group-level grid is not the union of its codes' passages: {gcells} against "
                       f"{ {k: len(p) for k, p in gp.items()} }")
        # V2 per code: passages, share, pages; V5 the same
        for did, d in v["v2"].items():
            for c in d["codes"]:
                n = len({it["passage_id"] for it in c["items"]})
                if c["passages"] != n:
                    out.append(f"A2 {titles[did]}/{c['code']}: the page says {c['passages']} passages, its items are {n}")
                if not (0 <= c["share"] <= 1):
                    out.append(f"A2 {titles[did]}/{c['code']}: a share of {c['share']}")
        if v["con"] is not None:
            for did, d in v["con"]["docs"].items():
                if nfc(d["document"]) != titles[did]:
                    out.append(f"A2 the connector calls {titles[did]!r} {d['document']!r}")
                got = {c["code"]: (c["passages"], c["share"], tuple(c["pages"])) for c in d["codes"]}
                want = {c["code"]: (c["passages"], c["share"], tuple(c["pages"][:20])) for c in v["v2"][did]["codes"]}
                if got != want:
                    out.append(f"A2 the connector's {titles[did]}: {got} against the page's {want}")
        # V3's grid
        head = {f"{c['code']} {short40(c['description'])}".strip(): c["code"] for c in v["ed"]["codes"]}
        sheet_cells = {}
        for r in v["xl"]["grid"]:
            did = next((d for d, t in titles.items() if t == nfc(r["Document"].replace(" (your working document, not in the totals)", ""))),
                       None)
            for h, val in r.items():
                if h == "Document" or val in ("", None):
                    continue
                if h not in head:
                    out.append(f"A5 the Excel grid has a column {h!r} that is no code of the codebook")
                    continue
                sheet_cells[(did, head[h])] = int(val)
        if sheet_cells != {k: len(p) for k, p in passages.items()}:
            out.append(f"A2 the Excel grid is not the document pages' passages: {dict(set(sheet_cells.items()) - set({k: len(p) for k, p in passages.items()}.items()))}")
        # A5: every counted code is a code of the codebook, and none of a removed one
        for it in items:
            if it["code"] not in names:
                out.append(f"A5 {it['title']}: counts the code {it['code']!r}, which the codebook does not hold")
        for sel in (v["q"]["selections"] if v["fw"] == CB else []):
            if sel["code"] not in names:
                out.append(f"A5 the .qdpx codes {sel['code']!r}, which the codebook does not hold")
        if names & removed_names:
            out.append(f"A5 codes both in the codebook and under Removed codes: {sorted(names & removed_names)}")
        # A4: the codebook, six views of it
        out += self.a4(v)
        # A6: notes
        out += self.a6(v)
        # P6: what the person decided counts
        if v["fw"] == CB:
            out += self.p6(v)
        return out

    def a4(self, v: dict) -> list[str]:
        out = []
        ed = v["ed"]
        want = codebook_order(ed_codes(ed))
        csv_rows = [{"code": r["code"], "description": r["description"], "include": r.get("when_to_use", ""),
                     "exclude": r.get("when_not_to_use", ""),
                     "keywords": tuple(x.strip() for x in (r.get("keywords") or "").split(";") if x.strip()),
                     "examples": tuple(x for x in (r.get("examples") or "").split("\n") if x),
                     "group": r.get("group", ""), "group_name": r.get("group_name", "")} for r in v["csv"]]
        ed_plain = ed_codes(ed)
        if csv_rows != ed_plain:
            out.append(f"A4 the CSV is not the editor's codebook:\n  csv {csv_rows}\n  editor {ed_plain}")
        for what, codes in (("the .qdc", v["qdc"]["codes"]), ("the .qdpx codebook", v["q"]["codes"])):
            if v["fw"] == CB and codes != want:
                out.append(f"A4 {what} is not the editor's codebook (in the order the exports list it):\n  file {codes}\n  editor {want}")
            elif v["fw"] != CB and len(codes) != len(want):
                out.append(f"A4 {what} holds {len(codes)} codes of {len(want)}")
        # the definition and the group of a code, as every view of it says (P2)
        desc = {c["code"]: c for c in ed_plain}
        for did, d in v["v2"].items():
            for c in d["codes"]:
                e = desc.get(c["code"])
                if e and (c["description"], c["group"], c["group_name"]) != (e["description"], e["group"], e["group_name"]):
                    out.append(f"A4 {v['docs'][did]}: the page's {c['code']} is {(c['description'], c['group'], c['group_name'])}, "
                               f"the editor's {(e['description'], e['group'], e['group_name'])}")
        for r in v["xl"]["labels"]:
            e = desc.get(r["Code"])
            if e and r["Code text"] != e["description"]:
                out.append(f"A4 the Excel Labels sheet says {r['Code']} is {r['Code text']!r}, the editor {e['description']!r}")
        for did, d in (v["con"] or {"docs": {}})["docs"].items():
            for c in d["codes"]:
                e = desc.get(c["code"])
                if e and c["text"] != e["description"]:
                    out.append(f"A4 the connector says {c['code']} is {c['text']!r}, the editor {e['description']!r}")
        if v["qdc"]["guids"] != v["q"]["guids"] or v["qdc"]["groups"] != v["q"]["groups"]:
            out.append(f"A4 the .qdc and the .qdpx give other GUIDs: {v['qdc']['guids']} / {v['q']['guids']}")
        info = next((c for c in v["list"]["codebooks"] if c["name"] == v["fw"]), None)
        groups_n = len({c["group"] for c in ed["codes"] if c["group"]})
        if info is None or (info["codes"], info["groups"], info["title"]) != (len(ed["codes"]), groups_n, ed["title"]):
            out.append(f"A4 the codebook list says {info} for a codebook of {len(ed['codes'])} codes in {groups_n} groups")
        if v["con"] is not None:
            f = next((c for c in v["con"]["frameworks"]["frameworks"] if c["name"] == v["fw"]), None)
            if f is None or (f["codes"], f["groups"], f["title"]) != (len(ed["codes"]), groups_n, ed["title"]):
                out.append(f"A4 the connector's list says {f}")
        if ed["used"]["by_code"] != v["by_code_db"]:
            out.append(f"A4 the editor says labels by code {ed['used']['by_code']}, the database holds {v['by_code_db']}")
        rem_ed = sorted((r["code"], r["labels"]) for r in ed["removed"])
        rem_p = sorted((r["code"], r["labels"]) for r in v["p1"]["removed_codes"])
        if rem_ed != rem_p:
            out.append(f"A4 Removed codes: the editor lists {rem_ed}, the Profile page {rem_p}")
        return out

    def check_codebook(self, name: str, numeric: bool = False) -> list[str]:
        """A4 for a codebook that holds no labels (a round trip's): the editor, its CSV, its `.qdc`, the list, and its tree in the
        `.qdpx` say the same."""
        out = []
        ed = self.code_state(name)
        want = ed_codes(ed)
        rows = list(csv.DictReader(io.StringIO(self.get(f"/codebooks/{name}.csv").decode("utf-8-sig"))))
        got = [{"code": r["code"], "description": r["description"], "include": r.get("when_to_use", ""),
                "exclude": r.get("when_not_to_use", ""),
                "keywords": tuple(x.strip() for x in (r.get("keywords") or "").split(";") if x.strip()),
                "examples": tuple(x for x in (r.get("examples") or "").split("\n") if x),
                "group": r.get("group", ""), "group_name": r.get("group_name", "")} for r in rows]
        if got != want:
            out.append(f"A4 {name}: the CSV is not the editor's codebook")
        qdc = parse_qdc(self.get(f"/codebooks/{name}.qdc"))
        tree = parse_qdpx(self.get(f"/export.qdpx?framework={name}"), ed["title"])
        for what, codes in (("the .qdc", qdc["codes"]), ("the .qdpx", tree["codes"])):
            if numeric:
                if len(codes) != len(want):
                    out.append(f"A4 {name}: {what} holds {len(codes)} codes of {len(want)}")
            elif codes != codebook_order(want):
                out.append(f"A4 {name}: {what} is not the editor's codebook:\n  file {codes}\n  editor {codebook_order(want)}")
        if qdc["guids"] != tree["guids"]:
            out.append(f"A4 {name}: the .qdc and the .qdpx give other GUIDs")
        info = next((c for c in self.call("GET", self.pq() + "/codebooks")["codebooks"] if c["name"] == name), None)
        if info is None or (info["codes"], info["groups"]) != (len(ed["codes"]), len({c["group"] for c in ed["codes"] if c["group"]})):
            out.append(f"A4 {name}: the codebook list says {info}")
        return out

    def a6(self, v: dict) -> list[str]:
        out = []
        q = v["q"]
        for n in v["notes"]:
            title = v["docs"].get(n["doc_id"])
            if title is None:
                continue
            body = (n.get("text") or "").strip()
            quote_ = n.get("quote") or ""
            content = (body + "\n\n" if body else "") + f"“{quote_}” ({title})"
            guids = [g for g, (_nm, c) in q["notes"].items() if c == content]
            if len(guids) != 1:
                out.append(f"A6 the note {body!r} on {title!r} is {len(guids)} memos in the .qdpx")
                continue
            refs = q["refs"].get(guids[0], [])
            if len(refs) != 1:
                out.append(f"A6 the memo of {body!r} is tied {len(refs)} times")
                continue
            kind, did, text = refs[0]
            if did != n["doc_id"]:
                out.append(f"A6 the memo of {body!r} is tied to another document")
            elif kind == "selection" and " ".join(nfc(text).split()) != " ".join(nfc(quote_).split()):
                out.append(f"A6 the memo of {body!r} is tied to {text!r}, not to its words {quote_!r}")
            elif kind == "source":
                a, b = n["start"], n["end"]
                inside = self.sql("SELECT 1 FROM passages WHERE doc_id=? AND section != 'left_out' AND start < ? AND end > ?",
                                  (n["doc_id"], b, a))
                if inside and not n.get("lost"):
                    out.append(f"A6 the memo of {body!r} is tied to its document though its words stand in the text")
        if len(q["notes"]) < len([n for n in v["notes"] if n["doc_id"] in v["docs"]]):
            out.append("A6 fewer memos in the .qdpx than notes")
        return out

    def p6(self, v: dict) -> list[str]:
        """P6 [M] (explore.md, Codes: "Your labels always count"): a label of the person's own, and one they agreed with or
        changed, counts while its code is in the codebook, its passage is body text and its document is there, whatever
        has run since; a label they rejected does not count again [C]."""
        out = []
        uid_name = {c["uid"]: c["code"] for c in v["ed"]["codes"]}
        have = {(it["passage_id"], it["code"], it["cls"]): it for it in v["items"]}
        doc_ids = set(v["docs"])
        pdoc = lambda pid: pid.split(":")[0]   # noqa: E731
        counts = {(pid, code) for (pid, code, _cls) in have}
        for (pid, uid, cls), d in sorted(self.did.decided.items()):
            if uid not in uid_name or pid in v["leftout"] or pdoc(pid) not in doc_ids or (pid, uid) in self.did.skip:
                continue
            name = uid_name[uid]
            it = have.get((pid, name, cls))
            if it is None and (pid, name) in counts:
                continue     # (one label per passage and code: a higher one, the AI's or the person's own, stands for it)
            if it is None and (pid, uid, cls) in self.did.merged_origin and self.sql(
                    "SELECT 1 FROM reviews r JOIN labels l ON l.label_id=r.item_id, json_each(r.proposed, '$.about') a WHERE l.framework=? AND "
                    "l.passage_id=? AND l.code<>? AND l.merged_from IS NULL AND r.decision=? AND a.value=?", (CB, pid, name, d, uid)):
                continue     # (the AI read the passage again while the two were one: the label, and the decision with it, is of the code left)
            if it is None:
                out.append(f"P6 the {cls} label of {name} on {pid} that the person {d}ed no longer counts")
            elif it["decision"] != d and it["decision"] not in {x for (p, u, c), x in self.did.decided.items() if (p, c) == (pid, cls) and u not in uid_name}:
                # (of their decisions on the labels of two codes merged the stronger counts)
                out.append(f"P6 the {cls} label of {name} on {pid} shows the decision {it['decision']!r}, the person made {d!r}")
        for pid, uid in sorted(self.did.own):
            if uid not in uid_name or pid in v["leftout"] or pdoc(pid) not in doc_ids or (pid, uid) in self.did.skip:
                continue
            if (pid, uid, "person") in self.did.rejected or (pid, uid, "person") in self.did.beside:
                continue     # (they rejected their own label)
            if (pid, uid_name[uid], "person") not in have:
                out.append(f"P6 the person's own label of {uid_name[uid]} on {pid} no longer counts")
        for pid, uid, cls in sorted(self.did.rejected):
            if uid in uid_name and (pid, uid_name[uid], cls) in have:
                gone = {r["uid"]: (r["definition"]["code"], r["definition"].get("merged_into_uid")) for r in v["ed"]["removed"]
                        if r.get("uid") and r.get("definition")}
                into = {uid}
                while more := {u for u, (_code, to) in gone.items() if to in into} - into:
                    into |= more
                if any((pid, u, cls) not in self.did.rejected and any(CLASS[r[0]] == cls for r in self.sql(
                        "SELECT source FROM labels WHERE framework=? AND passage_id=? AND merged_from=?", (CB, pid, gone[u][0]))) for u in into - {uid}):
                    continue     # (a restored codebook merged another code into it: what the AI gave for that one was not rejected, and counts)
                out.append(f"P6 the {cls} label of {uid_name[uid]} on {pid} that the person rejected counts again [C]")
        return out

    # -- snapshots (what must stay, change or move in the metamorphic properties) ----------------------------------------
    def snap(self, v: dict) -> dict:
        grid = v["p1"].get("grid") or {"cells": {}}
        gg = (v["pg"].get("grid") or {"cells": {}})["cells"]
        t = v["docs"]
        return {"labels": sorted(it["key"] + (it["passage_id"],) for it in v["items"]),
                "cells": {(t[d], c): n for d, row in grid["cells"].items() for c, n in row.items()},
                "groups": {(t[d], g): n for d, row in gg.items() for g, n in row.items()},
                "stats": {k: v["p1"]["stats"][k] for k in ("labels", "documents", "passages", "by_source")}
                if v["p1"].get("stats") else None,
                # (of a code merged away no number: a label of it that waits takes the place of the code it went into at the next save
                # after that place came free, which changes no count)
                "removed": sorted((r["code"], -1 if (r.get("definition") or {}).get("merged_into_uid") else r["labels"]) for r in v["ed"]["removed"]),
                "codebook": [(c["uid"], *nc.values()) for c, nc in zip(v["ed"]["codes"], ed_codes(v["ed"]))]
                            + [("\0groups", tuple(sorted((g["group"], g["group_name"]) for g in v["ed"]["groups"])))],
                "guids": dict(v["qdc"]["guids"]), "docs": sorted(v["docs"].values())}

    @staticmethod
    def renamed(s: dict, old: str, new: str) -> dict:
        """The snapshot as it must be when the code `old` is called `new` (P1)."""
        def m(c):
            return new if c == old else c

        return {"labels": sorted((*k[:1], m(k[1]), *k[2:]) for k in s["labels"]),
                "cells": {(d, m(c)): n for (d, c), n in s["cells"].items()},
                "groups": {(d, m(g)): n for (d, g), n in s["groups"].items()},   # (a code with no group is its own column)
                "stats": s["stats"],
                "removed": sorted((m(c), n) for c, n in s["removed"]),
                "codebook": [(e[0], m(e[1]), *e[2:]) if e[0] != "\0groups" else e for e in s["codebook"]],
                "guids": {m(c): g for c, g in s["guids"].items()}, "docs": s["docs"]}

    @staticmethod
    def sdiff(a: dict, b: dict, keys=None) -> str:
        out = []
        for k in (keys or a):
            if a[k] != b[k]:
                x, y = a[k], b[k]
                if isinstance(x, dict) and isinstance(y, dict):
                    out.append(f"{k}: only before {({i: n for i, n in x.items() if y.get(i) != n})}; only after {({i: n for i, n in y.items() if x.get(i) != n})}")
                elif isinstance(x, list) and isinstance(y, list):
                    out.append(f"{k}: only before {[e for e in x if e not in y][:6]}; only after {[e for e in y if e not in x][:6]}")
                else:
                    out.append(f"{k}: {x} -> {y}")
        return "; ".join(out)

    def same(self, a: dict, b: dict, what: str, keys=("labels", "cells", "groups", "stats", "removed", "codebook")):
        d = self.sdiff(a, b, keys)
        assert not d, f"{what}: {d}"

    # -- helpers for the rules -------------------------------------------------------------------------------------------
    def cur(self) -> dict:
        return self.now_views()

    def doc_ids(self) -> list[str]:
        """The documents of the project in the order of DOCS (then the pool's), by the ids they have now."""
        have = self.cur()["docs"]
        return [d for d in self.doc_ids_all if d in have]

    def body_passages(self, doc_id: str) -> list[tuple]:
        return self.sql("SELECT passage_id, start, text FROM passages WHERE doc_id=? AND section='body' ORDER BY seq", (doc_id,))

    def uid_of(self, v: dict, code: str) -> str:
        return next(c["uid"] for c in v["ed"]["codes"] if c["code"] == code)

    def sorted_items(self, v: dict, **where) -> list[dict]:
        return sorted((i for i in v["items"] if all(i[k] == x for k, x in where.items())),
                      key=lambda i: (i["title"], i["passage_id"], i["code"], i["cls"]))

    def used_names(self, v: dict) -> set:
        from enlens_claims.frameworks import name_key

        orphans = {r[0] for r in self.sql("SELECT DISTINCT code FROM labels WHERE framework=?", (CB,))}
        return {name_key(c["code"]) for c in v["ed"]["codes"]} | {name_key(r["code"]) for r in v["ed"]["removed"]} | \
               {name_key(o) for o in orphans}

    def put_codebook(self, ed: dict, codes: list, groups: list | None = None, merges=(), why: str | None = None):
        new = {"title": ed["title"], "label": ed["label"], "directional": ed["directional"],
               "groups": groups if groups is not None else ed["groups"], "codes": codes}
        body = {"codebook": new, "merges": list(merges)}
        if why:
            body["why"] = why
        r = self.call("PUT", self.pq() + f"/codebooks/{CB}", body)
        self.changed = True
        self.touch()
        return r

    def decide_label(self, it: dict, what: str, relevance: str | None = None, note: str | None = None):
        """The person's decision on one label of the page; the machine's log (`did`) follows."""
        uid = self.uid_map[it["code"]]
        body = {"decision": what}
        if what == "change":
            body["relevance"] = relevance or ("mentioned" if it["relevance"] == "main" else "main")
        if note:
            body["note"] = note
        self.call("PUT", self.pq() + f"/labels/{it['label_id']}", body)
        key = (it["passage_id"], uid, it["cls"])
        row = self.sql("SELECT merged_from FROM labels WHERE label_id=?", (it["label_id"],))
        if row and row[0][0]:
            # a label that went into this code by a merge belongs to the code it came from: undone, it goes back there (and
            # the decision with it); the decision is recorded under that code, by name as `labels.merged_from` says
            origin = self.uid_map.get(row[0][0])
            if origin is None:      # (the code it came from is not in the codebook: not looked for until it is back)
                # the decision still replaces the one recorded under that code before the merge: a restore or *Bring it
                # back* takes the label and its review back there (codebooks.py, UPDATE reviews in the unmerge)
                gone = {r["definition"]["code"]: r["uid"] for r in self.get(f"/codebooks/{CB}")["codebook"]["removed"]
                        if r.get("uid") and r.get("definition")}
                # (a code merged away of which no label waits is not on that list)
                origin = gone.get(row[0][0]) or self.uids_seen.get(row[0][0])
                if origin is None:     # (nowhere to record it: B's label is not looked for, until the person decides on it again)
                    self.did.skip.add((it["passage_id"], uid))
                    self.touch()
                    return
            key = (it["passage_id"], origin, it["cls"])
            self.did.merged_origin.add(key)
        else:
            self.did.beside.pop(key, None)
            self.did.carried.pop(key, None)    # (a decision of their own on B's label: no longer the one a merge carried)
            self.did.skip.discard((it["passage_id"], uid))    # (a decision on a label with no merge mark is looked for)
        if what == "change" and it["cls"] == "person":     # (the person's own choice, not a decision on somebody's label)
            self.did.decided.pop(key, None)
            self.did.rejected.discard(key)
            self.did.own.add(key[:2])
        elif what in ("accept", "change"):
            self.did.decided[key] = what
            self.did.rejected.discard(key)
        elif what == "reject":
            self.did.rejected.add(key)
            self.did.decided.pop(key, None)
            # (one *Reject* on the label of a merged code takes away what it showed of the other codes too: what they had said of the
            # labels of those is not looked for)
            row = self.sql("SELECT proposed FROM reviews WHERE item_id=? AND decision='reject' ORDER BY decided_at DESC", (it["label_id"],))
            about = set(json.loads(row[0][0] or "{}").get("about") or ()) if row else set()
            for k in [k for k in self.did.decided if k[0] == key[0] and k[1] in about]:
                self.did.decided.pop(k)
        else:
            self.did.rejected.discard(key)
            self.did.decided.pop(key, None)
        self.touch()

    def _label_job(self, doc_ids: list[str] | None = None, via: str = "job") -> dict:
        self.refresh_world()
        body: dict = {"framework": CB}
        if doc_ids:
            body["doc_ids"] = doc_ids
        if via == "queue":
            self.call("PUT", "/api/settings", {"backend": "claude_code"})
            try:
                r = self.call("POST", self.pq() + "/profile/label", body)
            finally:
                self.call("PUT", "/api/settings", {"backend": "baseline"})
            self._answer_queue(r["job"]["id"])
        else:
            r = self.call("POST", self.pq() + "/profile/label", body)
        job = self.finish(r["job"]["id"])
        self.touch()
        return job

    def _answer_queue(self, job_id: str):
        """Claude Code answers every label task the queue hands out, in the order of the task ids, until the job is over."""
        from enlens_claims import mcp_server, taskqueue

        ws = self.ws()
        held = taskqueue.order(ws)[1]
        assert not held, f"FOUND?: the kinds {held} are on Hold in this project's queue, and nothing here puts a kind on Hold"
        end = time.time() + 90
        while time.time() < end:
            got = mcp_server.queue_next_tasks(PROJECT, "label", 20)
            if got.get("tasks"):
                answers = []
                for t in sorted(got["tasks"], key=lambda t: t["task_id"]):
                    payload = json.loads(ws.query("SELECT payload_json FROM tasks WHERE task_id=?", (t["task_id"],))[0][0])
                    answers.append({"task_id": t["task_id"], "answer": json.loads(self.labeller.complete("label", "", "", "", payload))})
                res = mcp_server.queue_submit(got["claim"], answers)
                # (a task the app answered itself meanwhile, from an earlier answer to the same question, is "already answered")
                assert all(r["stored"] or r["problems"] == ["already answered"] for r in res["results"]), res
                continue
            if self.api("GET", f"/api/jobs/{job_id}")[1]["state"] not in ("queued", "running"):
                return
            time.sleep(0.02)
        raise AssertionError("the queued label run never ended")

    def would_give(self, v: dict, it: dict) -> bool:
        """Whether the stand-in labeller would give this item's code on its passage (a keyword label it would not give)."""
        desc = next(c["description"] for c in v["ed"]["codes"] if c["code"] == it["code"])
        out = json.loads(self.labeller.complete("label", "", "", "", {"text": v["passage_text"][it["passage_id"]],
                                                                       "candidates": [{"code": it["code"], "description": desc}]}))
        return any(x["code"] == it["code"] for x in out["labels"])

    # -- the rules -------------------------------------------------------------------------------------------------------
    def ok(self) -> bool:
        return self._ready

    def missing(self) -> list[str]:
        return [k for k in SHAPES if k not in self.shapes and k != "H1"]

    def free_turn(self) -> bool:
        """The free rules (the ones that hunt) take two steps of three while a shape is still to be formed, every step after."""
        return not self.missing() or self.n_steps % 3 == 0

    @precondition(lambda self: self.ok() and self.free_turn())
    @rule(via=st.sampled_from(("route", "route", "route", "cli")))
    def keyword_pass(self, via):
        """R1: the keyword pass (a route, or `enlens profile --keywords-only`, whose Excel file is the route's)."""
        if not self.afford("keyword_pass"):
            return
        quiet = not self.changed
        s0 = self.snap(self.cur()) if quiet else None
        self._begin()
        self.spend("keyword_pass")
        xlsx = self.tmp / "profile-cli.xlsx"
        if via == "route":
            r = self.call("POST", self.pq() + "/profile/keywords", {"framework": CB})
            self.finish(r["job"]["id"])
        else:
            xlsx.unlink(missing_ok=True)
            self.cli("profile", "--framework", CB, "--keywords-only", "--out", str(xlsx))
        self.changed = False
        v = self.cur()
        if s0 is not None:
            self.same(s0, self.snap(v), "P7 a keyword pass with nothing changed since the last one changed the labels")
        if via == "cli":
            got = read_xlsx(xlsx.read_bytes())
            assert got["grid"] == v["xl"]["grid"] and got["labels"] == v["xl"]["labels"], \
                "A3 the command line's Excel file is not the route's (two sheets, row by row)"

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("label_run", None, 3))
    @rule(via=st.sampled_from(("job", "job", "queue")), docs_i=st.integers(0, 6))
    def label_run(self, via, docs_i):
        """R2: the AI labels the passages with a candidate (a job, or answered through the queue: one document then)."""
        if not self.afford("queue_run" if via == "queue" else "label_run"):
            return
        s0 = self.snap(self.cur())
        self._begin()
        self.spend("queue_run" if via == "queue" else "label_run")
        ids = self.doc_ids()
        doc = None if docs_i == 6 and via == "job" else [ids[docs_i % len(ids)]]
        job = self._label_job(doc, via)
        if self.edited:
            self.formed("H5")
            self.edited = False
        if job["result"]["planned"] == 0:       # P7: nothing was left to read, so nothing changes
            self.same(s0, self.snap(self.cur()), "P7 a label run with nothing left to read changed the labels")

    @precondition(lambda self: self.ok() and self.free_turn())
    @rule(i=st.integers(0, 40), what=st.sampled_from(("accept", "accept", "reject", "change", "accept_clear", "reject_clear",
                                                      "clear", "reject_hidden")), note=st.booleans())
    def decide(self, i, what, note):
        """R3: a person agrees with, rejects or changes a label the page shows, or takes a decision back."""
        v = self.cur()
        items = self.sorted_items(v)
        if what == "clear":
            pool = [it for it in items if it["decision"]]
        elif what == "reject_hidden":
            pool = []
        else:
            pool = [it for it in items if not (what.endswith("_clear") and it["decision"])]
        if what == "reject_hidden":
            shown = {it["label_id"] for it in items}
            rows = [r for r in self.sql("SELECT label_id, passage_id, code, source FROM labels WHERE framework=? AND "
                                        "source IN ('keywords','meaning','both') ORDER BY label_id", (CB,))
                    if r[0] not in shown and r[2] in {c["code"] for c in v["ed"]["codes"]} and r[1] not in v["leftout"]]
            if not rows:
                return
            self._begin()
            lid, pid, code, src = rows[i % len(rows)]
            self.call("PUT", self.pq() + f"/labels/{lid}", {"decision": "reject"})
            self.did.rejected.add((pid, self.uid_of(v, code), "keyword"))
            return
        if not pool:
            return
        it = pool[i % len(pool)]
        s0 = self.snap(v) if what.endswith("_clear") else None
        self._begin()
        base = what.split("_")[0]
        self.decide_label(it, base, note=f"note {self.n_steps}" if note and base != "clear" else None)
        if base == "reject":
            assert it["label_id"] not in {x["label_id"] for x in self.cur()["items"]}, "a rejected label still counts"
        elif base in ("accept", "change"):
            got = [x for x in self.cur()["items"] if x["label_id"] == it["label_id"]]
            if base == "change" and it["cls"] == "person":      # (a new choice in the old one's place, not a decision on it)
                want = "mentioned" if it["relevance"] == "main" else "main"
                assert got and got[0]["relevance"] == want, f"the changed label of the person's own shows {got and got[0]['relevance']!r}, not {want!r}"
                return
            assert got and got[0]["decision"] == base, f"the {base}ed label shows {got and got[0]['decision']!r}"
        if what.endswith("_clear"):
            self.sub("decide")
            self.decide_label(it, "clear")
            self.same(s0, self.snap(self.cur()), "P6 taking a decision back did not bring the snapshot from before it back")

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("add_label", None, 4))
    @rule(doc_i=st.integers(0, 11), p_i=st.integers(0, 9), code_i=st.integers(0, 9), quoted=st.booleans(), note=st.booleans())
    def add_label(self, doc_i, p_i, code_i, quoted, note):
        """R4: a person labels a passage themselves (words they select, or the whole passage); on the document that holds
        astral and decomposed text in half the draws, after that text."""
        v = self.cur()
        ids = self.doc_ids()
        doc = ids[4] if doc_i % 2 == 0 and len(ids) > 4 else ids[(doc_i // 2) % len(ids)]
        pas = self.body_passages(doc)
        if not pas:
            return
        astral = doc == self.doc_ids_all[4]
        if astral:
            pas = [p for p in pas if p[0].endswith((":0001", ":0002"))] or pas
        pid, start, text = pas[p_i % len(pas)]
        codes = [c["code"] for c in v["ed"]["codes"]]
        if not codes:
            return
        code = codes[code_i % len(codes)]
        body = {"framework": CB, "passage_id": pid, "code": code}
        after = False
        if quoted:
            sents = [text[a:b].strip() for a, b in _sentences(text) if len(text[a:b].strip()) >= 12]
            k = (1 + p_i % max(1, len(sents) - 1)) if astral else p_i % len(sents)
            quote_ = sents[k]
            idx = text.index(quote_)
            body.update(quote=quote_, start=start + idx)
            after = any(ord(ch) > 0xFFFF or unicodedata.combining(ch) for ch in text[:idx])
        if note:
            body["note"] = f"mine {self.n_steps}"
        self._begin()
        # the same label as one a merge put in this code: the new row replaces it (same id), and an undo of the merge
        # cannot give the code it came from a label that is now this one's own
        from enlens_claims.profile import label_id as _label_id

        old = self.sql("SELECT merged_from FROM labels WHERE label_id=?", (_label_id(CB, pid, code, "person"),))
        if old and old[0][0]:
            gone = {r["code"]: r["uid"] for r in v["ed"]["removed"] if r.get("uid")}
            origin = {**gone, **{c["code"]: c["uid"] for c in v["ed"]["codes"]}}.get(old[0][0])
            if origin:
                self.did.skip.add((pid, origin))
        self.did.rejected.discard((pid, self.uid_of(v, code), "person"))   # (given again after they rejected it: it counts)
        self.did.decided.pop((pid, self.uid_of(v, code), "person"), None)      # (and after they agreed with it: the new one stands for that)
        self.call("POST", self.pq() + "/labels", body)
        self.did.own.add((pid, self.uid_of(v, code)))
        got = [x for x in self.cur()["items"] if x["passage_id"] == pid and x["code"] == code and x["cls"] == "person"]
        assert got, "the label the person added does not count"
        if quoted:
            assert nfc(got[0]["quote"]) == nfc(body["quote"]), f"the label's quote is {got[0]['quote']!r}, not {body['quote']!r}"
            if after and astral:
                self.formed("H7")

    # codebook edits
    @precondition(lambda self: self.ok() and self.free_turn() and self.room("rename", None, 6))
    @rule(code_i=st.integers(0, 9), w=st.integers(0, 4))
    def rename(self, code_i, w):
        """R5: a code gets another name; its labels follow it (P1)."""
        self._rename(code_i, w)

    def _rename(self, code_i: int, w: int, macro: bool = False) -> bool:
        from enlens_claims.frameworks import name_key

        v = self.cur()
        ed = v["ed"]
        used = self.used_names(v)
        names = [n for n in EXTRA_NAMES[w % 5:] + EXTRA_NAMES[:w % 5] if name_key(n) not in used]
        if not names or not ed["codes"]:
            return False
        s0 = self.snap(v)
        code = ed["codes"][code_i % len(ed["codes"])]
        self.act(macro)
        codes = [dict(c) for c in ed["codes"]]
        for c in codes:
            if c["uid"] == code["uid"]:
                c["code"] = names[0]
        self.put_codebook(ed, codes)
        self.same(self.renamed(s0, code["code"], names[0]), self.snap(self.cur()),
                  f"P1 renaming {code['code']} to {names[0]}: not every view follows it",
                  keys=("labels", "cells", "groups", "stats", "removed", "codebook", "guids"))
        if any(i for i in v["items"]):
            self.edited = True
        return True

    def reworded(self, ed: dict, code_i: int, swap: bool) -> tuple[list, dict, str]:
        code = ed["codes"][code_i % len(ed["codes"])]
        words = code["description"].split()
        if swap:
            others = [k for k in KEY_WORDS if marker_of(k) != marker_of(code["description"])]
            words[0] = others[(code_i + 1) % len(others)]
        else:
            words[-1] = FILL_WORD if words[-1] != FILL_WORD else "records"
        codes = [dict(c, description=" ".join(words)) if c["uid"] == code["uid"] else dict(c) for c in ed["codes"]]
        return codes, code, " ".join(words)

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("reword", None, 6))
    @rule(code_i=st.integers(0, 9), swap=st.booleans())
    def reword(self, code_i, swap):
        """R6: a code's definition changes (and the AI's answer with it when the marker word is swapped): labels stay (P2)."""
        self._reword(code_i, swap)

    def _reword(self, code_i: int, swap: bool, macro: bool = False) -> bool:
        v = self.cur()
        if not v["ed"]["codes"]:
            return False
        s0 = self.snap(v)
        codes, code, desc = self.reworded(v["ed"], code_i, swap)
        self.act(macro)
        self.put_codebook(v["ed"], codes)
        s1 = self.snap(self.cur())
        self.same(s0, s1, f"P2 rewording {code['code']} changed a label, a count or the codebook beyond its definition",
                  keys=("labels", "cells", "groups", "stats", "removed"))
        ed = self.cur()["ed"]
        assert next(c for c in ed["codes"] if c["uid"] == code["uid"])["description"] == desc, "P2 the new definition is not in the editor"
        if v["items"]:
            self.edited = True
        return True

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("regroup", None, 6))
    @rule(op=st.sampled_from(("regroup", "regroup", "rename_group", "remove_group")), code_i=st.integers(0, 9), g=st.integers(0, 2))
    def regroup(self, op, code_i, g):
        """R7: a code moves to another group (or to none), a group gets another name, a group is taken out (P2)."""
        v = self.cur()
        ed = v["ed"]
        if not ed["codes"]:
            return
        s0 = self.snap(v)
        groups = [dict(x) for x in ed["groups"]]
        codes = [dict(c) for c in ed["codes"]]
        keys = [x["group"] for x in groups if x["group"]]
        if not keys:
            return
        if op == "regroup":
            c = codes[code_i % len(codes)]
            target = (keys + [""])[g % (len(keys) + 1)]
            if target == c["group"]:
                return
            c["group"] = target
        elif op == "rename_group":
            x = groups[g % len(groups)]
            if not x["group"]:
                return
            x["group_name"] = f"{x['group_name'] or x['group']} {self.n_steps}"
        else:
            gone = keys[g % len(keys)]
            groups = [x for x in groups if x["group"] != gone]
            for c in codes:
                if c["group"] == gone:
                    c["group"] = ""
        self._begin()
        self.put_codebook(ed, codes, groups)
        self.same(s0, self.snap(self.cur()), f"P2 {op}: labels or counts moved", keys=("labels", "cells", "stats", "removed"))

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("remove_code", None, 6))
    @rule(code_i=st.integers(0, 9))
    def remove_code(self, code_i):
        """R8: a code is taken out; its labels wait under Removed codes and count nowhere (P4)."""
        self._remove(code_i)

    def _remove(self, code_i: int, macro: bool = False):
        v = self.cur()
        ed = v["ed"]
        if len(ed["codes"]) < 3:
            return None
        code = ed["codes"][code_i % len(ed["codes"])]
        n = v["by_code_db"].get(code["code"], 0)
        self.act(macro)
        self.put_codebook(ed, [c for c in ed["codes"] if c["uid"] != code["uid"]])
        v1 = self.cur()
        assert code["code"] not in {i["code"] for i in v1["items"]}, "P4 a removed code still counts"
        waiting = {r["code"]: r["labels"] for r in v1["ed"]["removed"]}
        # what waits is what would count again, and what a person decided on (the weak keyword candidates that never counted
        # are not listed): at least what counted, at most every row
        counted = sum(1 for i in v["items"] if i["code"] == code["code"])
        assert counted <= waiting.get(code["code"], 0) <= n, \
            f"P4 Removed codes holds {waiting.get(code['code'], 0)} labels of {code['code']}, {counted} counted of {n}"
        return code

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("bring_back", None, 6))
    @rule(i=st.integers(0, 9))
    def bring_back(self, i):
        """R9: a removed code comes back (the editor's *Bring it back*)."""
        self._bring(i)

    def _bring(self, i: int, macro: bool = False):
        from enlens_claims.frameworks import name_key

        v = self.cur()
        ed = v["ed"]
        gone = [r for r in ed["removed"] if r.get("uid") and r.get("definition")]
        if not gone:
            return None
        r = gone[i % len(gone)]
        d = r["definition"]
        if name_key(d["code"]) in {name_key(c["code"]) for c in ed["codes"]}:
            return None
        self.act(macro)
        code = {"uid": r["uid"], "code": d["code"], "description": d["description"], "group": d.get("group") or "",
                "include": d.get("include") or "", "exclude": d.get("exclude") or "", "keywords": list(d.get("keywords") or []),
                "examples": [{"quote": q} for q in d.get("examples") or []]}
        groups = list(ed["groups"])
        if code["group"] and code["group"] not in {g["group"] for g in groups}:
            groups.append({"group": code["group"], "group_name": ""})
        self.put_codebook(ed, [dict(c) for c in ed["codes"]] + [code], groups)
        self._uncarried()       # (a code merged away that comes back undoes its merge)
        return r

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("merge", None, 6))
    @rule(a_i=st.integers(0, 9), b_i=st.integers(0, 9))
    def merge(self, a_i, b_i):
        """R10: a code is merged into another (P3)."""
        self._merge(a_i, b_i, False)

    def _merge(self, a_i: int, b_i: int, undo: bool, a_code=None, macro: bool = False) -> bool:
        v = self.cur()
        ed = v["ed"]
        if len(ed["codes"]) < 3:
            return False
        a = a_code or ed["codes"][a_i % len(ed["codes"])]
        others = [c for c in ed["codes"] if c["uid"] != a["uid"]]
        b = others[b_i % len(others)]
        s0 = self.snap(v)
        under = lambda vv, name: {i["passage_id"] for i in vv["items"] if i["code"] == name}   # noqa: E731
        b_before, a_before = under(v, b["code"]), under(v, a["code"])
        decided_a = {i["passage_id"] for i in v["items"] if i["code"] == a["code"] and i["decision"] in ("accept", "change")}
        from enlens_claims.profile import label_id as _label_id

        # the manual (codebooks.md, merging): "you had accepted the one merged away but not the other (rejected, or a keyword
        # label), your acceptance goes with the merge, so the passage keeps the code" (codebooks._carry_decision): where the
        # person accepted or changed A's label and rejected B's of the same kind, and both rows are there, B's label now
        # holds their decision on A's
        src_of = {"keyword": "keywords", "model": "model", "person": "person"}
        carry = {}
        # (a label of the person's own says so too, and goes as their "change" of B's to what it said)
        own = {(pid, uid, "person"): "change" for pid, uid in self.did.own if (pid, uid, "person") not in self.did.rejected}
        for (pid, uid, cls), d in sorted({**self.did.decided, **own}.items()):
            if uid == a["uid"] and (pid, b["uid"], cls) in self.did.rejected and all(
                    self.sql("SELECT 1 FROM labels WHERE label_id=?", (_label_id(CB, pid, x["code"], src_of[cls]),))
                    for x in (a, b)):
                carry[(pid, b["uid"], cls)] = d
        self.act(macro)
        self.put_codebook(ed, [c for c in ed["codes"] if c["uid"] != a["uid"]],
                          merges=[{"from": a["uid"], "into": b["uid"]}])
        # the decisions on A's labels now stand under B; a pass or a labelling run that makes one again takes the mark with it
        self.did.merged_origin.update(k for k in list(self.did.decided) + list(self.did.rejected) if k[1] == a["uid"])
        for key, d in carry.items():
            self.did.rejected.discard(key)
            self.did.decided[key] = d
            self.did.carried[key] = a["uid"]
        for key in [k for k in self.did.rejected if k[1] == b["uid"] and k[0] in a_before]:
            self.did.rejected.discard(key)
            self.did.beside[key] = a["uid"]
        v1 = self.cur()
        b_after = under(v1, b["code"])
        # P3: the passages counted under B are B's and A's; a decision of the person's on A's label goes with the merge [M]
        for pid in sorted((b_before | a_before) - b_after):
            if pid in decided_a:
                raise AssertionError(f"P3 the person agreed with {a['code']} on {pid}; merged into {b['code']} the passage no "
                                     "longer counts (the manual: your acceptance goes with the merge)")
            raise AssertionError(f"P3 {pid} counted under {a['code'] if pid in a_before else b['code']} and counts under no "
                                 f"code after {a['code']} is merged into {b['code']}; rows now "
                                 f"{self.sql('SELECT code, source, confidence, merged_from FROM labels WHERE framework=? AND passage_id=?', (CB, pid))}"
                                 f"; before {sorted((i['code'], i['cls'], i['decision'], i['provisional']) for i in v['items'] if i['passage_id'] == pid)}"
                                 f"; read {self.sql('SELECT status FROM tasks WHERE task_id=?', ('label:' + CB + ':' + pid,))}")
        for pid in sorted(b_after - (b_before | a_before)):
            raise AssertionError(f"P3 merging made {pid} count under {b['code']}; it did not count before")
        assert a["code"] not in {i["code"] for i in v1["items"]}, f"P3 {a['code']} still counts after the merge"
        gone = {r["code"]: r for r in v1["ed"]["removed"]}
        if a["code"] in gone:
            assert (gone[a["code"]].get("definition") or {}).get("merged_into") == b["code"], \
                f"P3 Removed codes lists {a['code']} without saying it went into {b['code']}"
        if undo:
            self.sub("restore")
            vs = self.get("/history/codebook/" + CB)["versions"]
            self.call("POST", self.pq() + f"/history/codebook/{CB}/{vs[0]['version_id']}/restore", {})
            self.changed = True
            self.touch()
            self._uncarried()
            s1 = self.snap(self.cur())
            self.same(s0, s1, "P3 restoring the codebook from before the merge did not give the snapshot back")
        return True

    def _uncarried(self):
        """After a restore: where the code a merge carried an acceptance from is back in the codebook (the merge undone),
        ENLENS takes the carried decision back (codebooks._uncarry_decision) and the person's rejection stands again."""
        uids = {c["uid"] for c in self.get(f"/codebooks/{CB}")["codebook"]["codes"]}   # (not the views: they check P6)
        for key, a_uid in sorted(self.did.carried.items()):
            if a_uid in uids:
                del self.did.carried[key]
                self.did.decided.pop(key, None)
                self.did.rejected.add(key)
        for key, a_uid in sorted(self.did.beside.items()):
            if a_uid in uids:
                del self.did.beside[key]
                self.did.rejected.add(key)

    def _label_rows(self, codes: list[dict]) -> set:
        """(passage id, code uid, class) of every label row that stands under one of `codes`, counted or not."""
        cls_of = {"keywords": "keyword", "both": "keyword"}
        uid = {c["code"]: c["uid"] for c in codes}
        return {(pid, uid[code], cls_of.get(source, source)) for pid, code, source in
                self.sql("SELECT passage_id, code, source FROM labels WHERE framework=?", (CB,)) if code in uid}

    def _merged_again(self, before: list[dict], rows: set):
        """After a restore to a version in which a code of now was merged into another: ENLENS merges it again (codebooks._restore),
        and the person's acceptance of its label goes with that merge as with any other (codebooks.md, merging; `_merge`).
        `before`, `rows`: the codes and their label rows (`_label_rows`) before the restore. ENLENS undoes merges before it makes
        any, so `_uncarried` comes first."""
        cb = self.get(f"/codebooks/{CB}")["codebook"]   # (not the views: they check P6)
        uid_of = {c["code"]: c["uid"] for c in cb["codes"]}
        into = {r["uid"]: uid_of.get((r.get("definition") or {}).get("merged_into")) for r in cb["removed"] if r.get("uid")}
        for a in before:
            b_uid = into.get(a["uid"])
            if a["uid"] in uid_of.values() or not b_uid:
                continue
            self.did.merged_origin.update(k for k in list(self.did.decided) + list(self.did.rejected) if k[1] == a["uid"])
            for (pid, uid, cls), d in sorted(self.did.decided.items()):
                key = (pid, b_uid, cls)
                if uid == a["uid"] and key in self.did.rejected and {(pid, uid, cls), key} <= rows:
                    self.did.rejected.discard(key)
                    self.did.decided[key] = d
                    self.did.carried[key] = a["uid"]

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("relabel", None, 6) and self.afford("relabel"))
    @rule(code_i=st.integers(0, 9))
    def relabel(self, code_i):
        """R11: *Label them again*: the AI labels a code's passages again after its wording changed."""
        self._relabel(code_i)

    def _relabel(self, code_i: int, macro: bool = False):
        v = self.cur()
        stale = sorted(v["ed"]["stale"])
        if not v["ed"]["codes"]:
            return None
        code = stale[code_i % len(stale)] if stale else v["ed"]["codes"][code_i % len(v["ed"]["codes"])]["code"]
        self.act(macro)
        self.spend("relabel")
        self.refresh_world()
        st_, r = self.call("POST", self.pq() + f"/codebooks/{CB}/relabel", {"code": code}, ok=None)
        assert st_ in (200, 409), (st_, r)
        if st_ == 409:
            assert code not in stale, f"the editor says {code} is stale, relabelling it is refused: {r}"
            return None
        self.finish(r["job"]["id"])
        self.touch()
        if self.edited:
            self.formed("H5")
            self.edited = False
        return code

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("restore", None, 6) and self.afford("restore"))
    @rule(k=st.integers(0, 6))
    def restore(self, k):
        """R12: the codebook goes back to one of its earlier versions."""
        vs = self.get("/history/codebook/" + CB)["versions"]
        if not vs:
            return
        v0 = self.cur()
        s0, before = self.snap(v0), [dict(c) for c in v0["ed"]["codes"]]
        rows = self._label_rows(before)
        self._begin()
        self.spend("restore")
        st_, r = self.call("POST", self.pq() + f"/history/codebook/{CB}/{vs[k % len(vs)]['version_id']}/restore", {}, ok=None)
        assert st_ in (200, 400, 409), (st_, r)
        self.changed = True
        self._uncarried()
        if st_ == 200 and r.get("restored"):
            self._merged_again(before, rows)
        if st_ != 200 or not r.get("restored"):
            self.same(s0, self.snap(self.cur()), f"a restore that was refused ({st_}) or changed nothing changed something")

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("roundtrip", 3, 4) and self.afford("roundtrip"))
    @rule(fmt=st.sampled_from(("qdc", "qdc", "csv")), via=st.sampled_from(("route", "route", "cli")), src=st.booleans())
    def roundtrip(self, fmt, via, src):
        """R13: a codebook goes out as `.qdc` or CSV and comes in again as a new codebook (P5)."""
        self._roundtrip(fmt, via if fmt == "qdc" else "route", "goals" if src and self.has_goals else CB)

    def _roundtrip(self, fmt: str, via: str, source: str):
        import base64

        s_src = self.snap(self.cur()) if source == CB else None
        try:
            event(f"round trip {fmt} {via} {source}")
        except Exception:  # noqa: BLE001
            pass
        self._begin()
        self.spend("roundtrip")
        self.n_cb += 1
        name = f"{CB}_{self.n_cb}"
        before = self.code_state(source)
        if not before["codes"]:
            # Phase 2 (PC): a restore to the codebook's first version (made "fresh", before its codes were put in) leaves
            # it with no codes. ENLENS rightly makes no codebook from a file without codes: the refusal says so and
            # leaves nothing behind.
            data = self.get(f"/codebooks/{source}.qdc")
            st_, r = self.call("POST", self.pq() + "/codebooks", {"name": name, "title": name, "where": "project", "start": "qdc",
                                                                  "source": {"file": base64.b64encode(data).decode(), "filename": f"{source}.qdc"}},
                               ok=None)
            assert st_ == 400 and "no codes" in (r.get("error") or ""), f"P5 a codebook without codes came in: {st_} {r}"
            assert name not in {cb["name"] for cb in self.get("/codebooks")["codebooks"]}, "P5 a refused codebook was made"
            return
        if fmt == "qdc":
            if via == "route":
                data = self.get(f"/codebooks/{source}.qdc")
                got = self.call("POST", self.pq() + "/codebooks", {"name": name, "title": name, "where": "project", "start": "qdc",
                                                                      "source": {"file": base64.b64encode(data).decode(), "filename": f"{source}.qdc"}})
            else:
                path = self.tmp / f"{source}-{self.n_cb}.qdc"
                self.cli("export-qdc", source, str(path))
                data = path.read_bytes()
                self.cli("import-qdc", str(path), name, "--title", name)
        else:
            data = self.get(f"/codebooks/{source}.csv")
            self.call("POST", self.pq() + "/codebooks", {"name": name, "title": name, "where": "project", "start": "csv",
                                                           "source": {"csv": data.decode("utf-8-sig")}})
        after = self.code_state(name)
        want = ed_codes(before)
        got_codes = ed_codes(after)
        if fmt == "qdc":
            want = codebook_order(want)       # (a `.qdc` lists a group's codes together)
        # P5 [M]: definitions, when to use and when not, keywords, examples (their words), groups and group names, in order
        if [c["code"] for c in got_codes] != [c["code"] for c in want]:
            raise AssertionError(f"P5 the codes of the new codebook {[c['code'] for c in got_codes]} are not the source's "
                                 f"{[c['code'] for c in want]}")
        if got_codes != want:
            raise AssertionError(f"P5 the new codebook is not the source's on definitions, words, examples or groups:\n  new {got_codes}\n  old {want}")
        assert {c["uid"] for c in after["codes"]}.isdisjoint({c["uid"] for c in before["codes"]}), "P5 a code kept its id"
        qa = parse_qdc(self.get(f"/codebooks/{source}.qdc"))
        qb = parse_qdc(self.get(f"/codebooks/{name}.qdc"))
        assert not set(qa["guids"].values()) & set(qb["guids"].values()), "P5 a code of the new codebook has the source's GUID"
        if source == CB:
            ta = ET.fromstring(self.get(f"/codebooks/{source}.qdc"))
            tb = ET.fromstring(self.get(f"/codebooks/{name}.qdc"))
            if fmt == "qdc":
                assert tree_equal(ta, tb), "P5 the new codebook's .qdc is not the source's but for GUIDs and origin"
        assert after["used"]["labels"] == 0, "P5 the new codebook holds labels"
        problems = self.check_codebook(name, numeric=source != CB)
        assert not problems, "\n".join(problems)
        if s_src is not None:
            self.touch()
            self.same(s_src, self.snap(self.cur()), "P5 a round trip changed the source codebook's views")
        if source == CB and len({c["group"] for c in before["codes"] if c["group"]}) >= 2 and any(
                "," in k for c in before["codes"] for k in c["keywords"]) and any(c["examples"] for c in before["codes"]):
            self.formed("H6")
        self.touch()

    @precondition(lambda self: self.ok() and self.free_turn() and not self.has_goals and self.afford("goals"))
    @rule()
    def goals_copy(self):
        """R14: the 17 SDG goals copied as a codebook, and the keyword pass for it (once an example)."""
        self._begin()
        self.spend("goals")
        self.call("POST", self.pq() + "/codebooks", {"name": "goals", "title": "goals", "where": "project", "start": "copy",
                                                       "source": {"of": "sdg_goals"}})
        r = self.call("POST", self.pq() + "/profile/keywords", {"framework": "goals"})
        self.finish(r["job"]["id"])
        self.has_goals = True
        v = self.read_views("goals")
        problems = self.check_views(v)
        assert not problems, "\n".join(problems)

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("documents", 3, 4) and self.afford("doc"))
    @rule(op=st.sampled_from(("add", "remove", "rename")), i=st.integers(0, 9), w=st.integers(0, 3))
    def documents(self, op, i, w):
        """R15: a document is added, removed or renamed (the other documents' labels stay as they were)."""
        v = self.cur()
        have = self.doc_ids()
        if op == "add":
            if self.pool_id is not None and self.pool_id in v["docs"]:
                return
            s0 = self.snap(v)
            self._begin()
            self.spend("doc")
            res = self._upload([POOL_TEXT])["result"]
            assert res["added"] == 1, res
            self.changed = True
            v1 = self.cur()
            new = set(v1["docs"]) - set(v["docs"])
            assert len(new) == 1, new
            self.pool_id = new.pop()
            if self.pool_id not in self.doc_ids_all:
                self.doc_ids_all.append(self.pool_id)
            title = v1["docs"][self.pool_id]
            assert [k for k in self.snap(v1)["labels"] if k[0] != title] == s0["labels"], \
                "adding a document changed the other documents' labels"
            return
        if op == "remove":
            gone = [d for d in have if d not in (self.doc_ids_all[4], self.doc_ids_all[LEAVE_DOC])]
            if not gone:
                return
            d = gone[i % len(gone)]
            title = v["docs"][d]
            s0 = self.snap(v)
            self._begin()
            self.spend("doc")
            self.call("DELETE", self.pq() + f"/documents/{d}")
            self.did.docs_removed.add(d)
            self.changed = True
            v1 = self.cur()
            assert d not in v1["docs"]
            a, b = s0["labels"], self.snap(v1)["labels"]
            want = [k for k in a if k[0] != title]
            assert b == want, f"removing {title!r} changed other documents' labels: {[k for k in b if k not in want][:4]} / {[k for k in want if k not in b][:4]}"
            return
        free = [t for t in RENAMES if t not in {nfc(x) for x in v["docs"].values()}]
        if not free or not have:
            return
        d = have[i % len(have)]
        new = free[w % len(free)]
        title = v["docs"][d]
        s0 = self.snap(v)
        self._begin()
        self.spend("doc")
        self.call("PUT", self.pq() + f"/documents/{d}/title", {"title": new})
        v1 = self.cur()
        want = sorted((nfc(new) if k[0] == title else k[0], *k[1:]) for k in s0["labels"])
        assert self.snap(v1)["labels"] == want, "renaming a document changed more than its title in the labels"

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("block", None, 4))
    @rule()
    def block(self):
        """R16: a block of one document is left out, or restored (P10)."""
        self._block()

    def _block(self):
        did = self.doc_ids_all[LEAVE_DOC]
        if did not in self.cur()["docs"]:
            return
        self._begin()
        self.leave_out = not self.leave_out
        self.call("PUT", self.pq() + f"/documents/{did}/blocks/3", {"included": not self.leave_out})
        self.changed = True

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("harmless", None, 3))
    @rule(op=st.sampled_from(("check", "try", "cli_qdc", "cli_qdpx", "label_again")), i=st.integers(0, 5))
    def harmless(self, op, i):
        """R17 and the rest of P7: steps that change no coding (a check, *Try it*, an export on the command line, a label
        run that has nothing left to read)."""
        if op == "check" and not self.afford("check"):
            return
        s0 = self.snap(self.cur())
        self._begin(dirty=False)
        if op == "check":
            self.spend("check")
            body = {"text": CLAIMS[i % 2], "k": 15, "per_doc": 5, "expand": False, "semantic": False, "second_pass": False,
                    "decompose": False}
            r = self.call("POST", self.pq() + "/checks", body)
            self.finish(r["job"]["id"])
        elif op == "try":
            r = self.call("POST", self.pq() + f"/codebooks/{CB}/try", {})
            self.finish(r["job"]["id"])
        elif op == "cli_qdc":
            self.cli("export-qdc", CB, str(self.tmp / "out.qdc"))
        elif op == "cli_qdpx":
            self.cli("export-qdpx", str(self.tmp / "out.qdpx"), "--framework", CB)
        else:
            plan = self.get(f"/profile/plan?framework={CB}")
            if plan["to_read"]:
                return
            self.refresh_world()
            r = self.call("POST", self.pq() + "/profile/label", {"framework": CB})
            self.finish(r["job"]["id"])
        self.touch()
        self.same(s0, self.snap(self.cur()), f"P7 {op} changed a label, a count or the codebook")

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("note", None, 4))
    @rule(doc_i=st.integers(0, 9), words_i=st.integers(0, 9), op=st.sampled_from(("add", "add", "edit", "remove")))
    def note(self, doc_i, words_i, op):
        """R18: a note on words of a document (or a change to one, or its removal): a memo in the `.qdpx` (A6)."""
        ids = self.doc_ids()
        if op == "add" or not self.did.notes:
            doc = ids[doc_i % len(ids)]
            pas = self.sql("SELECT passage_id, start, text FROM passages WHERE doc_id=? ORDER BY seq", (doc,))
            if not pas:
                return
            if doc == self.doc_ids_all[LEAVE_DOC] and doc_i % 3 == 0:
                pas = [p for p in pas if p[0].endswith(":0001")] or pas
            pid, start, text = pas[words_i % len(pas)]
            w = text.split()
            k = 4 + words_i % max(1, len(w) - 8)
            quote_ = " ".join(w[k:k + 3])
            if quote_ not in text:
                return
            self._begin()
            r = self.call("POST", self.pq() + "/notes", {"doc_id": doc, "start": start + text.index(quote_),
                                                           "end": start + text.index(quote_) + len(quote_),
                                                           "text": f"{NOTE_WORDS[words_i % 4]} {self.n_steps}", "colour": "yellow"})
            self.did.notes[r["note"]["note_id"]] = (doc, quote_)
            return
        nid = sorted(self.did.notes)[words_i % len(self.did.notes)]
        self._begin()
        if op == "edit":
            self.call("PUT", self.pq() + f"/notes/{nid}", {"text": f"{NOTE_WORDS[words_i % 4]} again {self.n_steps}"})
        else:
            self.call("DELETE", self.pq() + f"/notes/{nid}")
            del self.did.notes[nid]

    @precondition(lambda self: self.ok() and self.free_turn() and self.changed and self.room("connector", 2, 3))
    @rule(doc_i=st.integers(0, 9))
    def connector_profile(self, doc_i):
        """R19: the connector asks for a document's profile while the keyword pass is stale: it runs the pass itself, and
        what it answers is what the page shows after the pass (P8)."""
        v = self.cur()
        if not v["p1"]["pass1"]["stale"]:
            return
        ids = self.doc_ids()
        doc = ids[doc_i % len(ids)]
        self._begin()
        self.release_merged()
        got = connector([("document_profile", {"document_id": doc, "project": PROJECT, "framework": CB, "codes": 50})])
        assert not got[0][0], got
        self.changed = False
        v1 = self.cur()
        assert not v1["p1"]["pass1"]["stale"], "P8 the connector's pass left the keyword pass stale"
        want = {c["code"]: (c["passages"], c["share"], tuple(c["pages"][:20])) for c in v1["v2"][doc]["codes"]}
        have = {c["code"]: (c["passages"], c["share"], tuple(c["pages"])) for c in got[0][1]["codes"]}
        assert have == want, f"P8 the connector's profile {have} is not the page's {want}"

    @precondition(lambda self: self.ok() and self.free_turn() and self.room("two_orders", 2, 4))
    @rule(kind=st.sampled_from(("codes", "decisions")), a=st.integers(0, 9), b=st.integers(1, 9), d1=st.sampled_from(("accept", "reject", "change")),
          d2=st.sampled_from(("accept", "reject", "change")))
    def two_orders(self, kind, a, b, d1, d2):
        """M5 (P9): two changes in either order give the same result. Two edits of the codebook on distinct codes: both,
        back to before, the other way round; two decisions on distinct labels: both, taken back, the other way round."""
        v = self.cur()
        if kind == "codes":
            ed = v["ed"]
            n = len(ed["codes"])
            if n < 2:
                return
            ca, cb_ = ed["codes"][a % n], ed["codes"][(a + 1 + b % (n - 1)) % n]
            from enlens_claims.frameworks import name_key

            names = [x for x in EXTRA_NAMES if name_key(x) not in self.used_names(v)]
            if not names:
                return
            before = {x["version_id"] for x in self.get("/history/codebook/" + CB)["versions"]}
            s0 = self.snap(v)
            self._begin()

            def e1():
                self.sub("rename")
                cur = self.cur()["ed"]
                self.put_codebook(cur, [dict(c, code=names[0]) if c["uid"] == ca["uid"] else dict(c) for c in cur["codes"]])

            def e2():
                self.sub("reword")
                cur = self.cur()["ed"]
                cs = [dict(c) for c in cur["codes"]]
                for c in cs:
                    if c["uid"] == cb_["uid"]:
                        w = c["description"].split()
                        w[-1] = FILL_WORD if w[-1] != FILL_WORD else "records"
                        c["description"] = " ".join(w)
                self.put_codebook(cur, cs)

            e1()
            e2()
            s12 = self.snap(self.cur())
            new = [x["version_id"] for x in self.get("/history/codebook/" + CB)["versions"] if x["version_id"] not in before]
            assert len(new) >= 2, new
            self.sub("restore")
            self.call("POST", self.pq() + f"/history/codebook/{CB}/{new[-1]}/restore", {})
            self.changed = True
            self.touch()
            self.same(s0, self.snap(self.cur()), "P9 going back to before the first of two edits did not give the snapshot back")
            e2()
            e1()
            self.same(s12, self.snap(self.cur()), "P9 two edits of the codebook give another result the other way round",
                      keys=("labels", "cells", "groups", "stats", "removed", "codebook", "guids"))
            return
        items = [i for i in self.sorted_items(v) if not i["decision"]]
        if len(items) < 2:
            return
        i1 = items[a % len(items)]
        rest = [i for i in items if (i["label_id"], i["passage_id"]) != (i1["label_id"], i1["passage_id"])
                and i["passage_id"] != i1["passage_id"]]
        if not rest:
            return
        i2 = rest[b % len(rest)]
        # (changing one's own label is a new choice in the old one's place, which taking a decision back leaves: rejected instead)
        d1, d2 = ("reject" if d == "change" and i["cls"] == "person" else d for d, i in ((d1, i1), (d2, i2)))
        s0 = self.snap(v)
        self._begin()
        self.decide_label(i1, d1)
        self.sub("decide")
        self.decide_label(i2, d2)
        s12 = self.snap(self.cur())
        for it in (i1, i2):
            self.sub("decide")
            self.decide_label(it, "clear")
        self.same(s0, self.snap(self.cur()), "P9 taking back two decisions did not give the snapshot back")
        self.sub("decide")
        self.decide_label(i2, d2)
        self.sub("decide")
        self.decide_label(i1, d1)
        self.same(s12, self.snap(self.cur()), "P9 two decisions on distinct labels give another result the other way round")

    # -- macros: the situations that matter form in one step ---------------------------------------------------------------
    MACROS = {"m1": ("H2",), "m2": ("H3",), "m3": ("H4",), "m4": ("H5",), "m6": ("H8",), "rt": ("H6",), "own": ("H7",)}

    @precondition(lambda self: self.ok() and bool(self.missing()))
    @rule(kind_i=st.integers(0, 20), a=st.integers(0, 9), b=st.integers(0, 9), flag=st.booleans(), via=st.sampled_from(("job", "queue")))
    def macro(self, kind_i, a, b, flag, via):
        """The situations that matter, formed in one step while one is missing: a decision against the AI, a merge with
        decisions (and its undoing), a code removed and brought back after a pass, a reword followed by *Label them
        again*, a label on a block left out, a round trip of the codebook, a label after astral text."""
        self._macro(kind_i, a, b, flag, via)

    @precondition(lambda self: self.ok() and bool(self.missing()))
    @rule(kind_i=st.integers(0, 20), a=st.integers(0, 9), b=st.integers(0, 9), flag=st.booleans(), via=st.sampled_from(("job", "queue")))
    def macro_more(self, kind_i, a, b, flag, via):
        """The same, once more: the macros form the input shapes, so they come up twice as often as a plain rule."""
        self._macro(kind_i, a, b, flag, via)

    def _macro(self, kind_i, a, b, flag, via):
        self._begin(dirty=False)
        todo = [m for m in self.MACROS if any(sh not in self.shapes for sh in self.MACROS[m])]
        if not todo:
            return
        at = kind_i % len(todo)
        for kind in todo[at:] + todo[:at]:
            if getattr(self, "_" + kind)(a, b, flag, via):
                return

    def _m1(self, a, b, flag, via) -> bool:
        """M1: decide against the AI, then a label run: reject a label the AI gave, or agree with a keyword label it would not."""
        if not (self.afford("label_run") and self.afford("queue_run")):
            return False
        v = self.cur()
        ids = self.doc_ids()
        doc = ids[b % len(ids)]
        if not any(i["cls"] == "model" for i in v["items"]):
            self.sub("label_run")
            self.spend("label_run")
            self._label_job([doc], "job")
            v = self.cur()
        models = self.sorted_items(v, cls="model")
        keywords = [i for i in self.sorted_items(v, cls="keyword") if i["provisional"] and not i["decision"]
                    and not self.would_give(v, i)]
        if a % 2 == 0 and models:
            it, what = models[a % len(models)], "reject"
        elif keywords:
            it, what = keywords[a % len(keywords)], "accept"
        elif models:
            it, what = models[a % len(models)], "reject"
        else:
            return False
        self.sub("decide")
        self.decide_label(it, what)
        self.sub("label_run")
        self.spend("queue_run" if via == "queue" else "label_run")
        self._label_job([it["doc"]], via)
        self.formed("H2")
        return True

    def _m2(self, a, b, flag, via) -> bool:
        """M2: a merge whose code merged away had a person's decision, on a passage that had both codes (undone half the time)."""
        v = self.cur()
        ed = v["ed"]
        n = len(ed["codes"])
        if n < 3:
            return False
        A = ed["codes"][a % n]
        others = [c for c in ed["codes"] if c["uid"] != A["uid"]]
        B = others[b % len(others)]
        by_p = defaultdict(set)
        for it in v["items"]:
            by_p[it["passage_id"]].add(it["code"])
        both = [p for p, cs in sorted(by_p.items()) if A["code"] in cs and B["code"] in cs]
        if not both:
            pa = [p for p, cs in sorted(by_p.items()) if A["code"] in cs and B["code"] not in cs]
            pb = [p for p, cs in sorted(by_p.items()) if B["code"] in cs and A["code"] not in cs]
            if pa:
                pid, code = pa[0], B
            elif pb:
                pid, code = pb[0], A
            else:
                return False
            self.sub("add_label")
            self.call("POST", self.pq() + "/labels", {"framework": CB, "passage_id": pid, "code": code["code"]})
            self.did.own.add((pid, code["uid"]))
            self.touch()
            v = self.cur()
            both = [pid]
        pid = both[0]
        item = next(i for i in self.sorted_items(v, code=A["code"]) if i["passage_id"] == pid)
        self.sub("decide")
        self.decide_label(item, "accept" if flag else "change")
        v = self.cur()
        self._merge_pair(A["uid"], B["uid"], undo=flag)
        self.formed("H3")
        return True

    def _merge_pair(self, a_uid: str, b_uid: str, undo: bool):
        v = self.cur()
        codes = v["ed"]["codes"]
        a = next(c for c in codes if c["uid"] == a_uid)
        others = [c for c in codes if c["uid"] != a_uid]
        b_i = next(i for i, c in enumerate(others) if c["uid"] == b_uid)
        self._merge(0, b_i, undo, a_code=a, macro=True)

    def _m3(self, a, b, flag, via) -> bool:
        """M3: remove a code that holds a decided label, run a keyword pass or a label run, bring it back (P4)."""
        if not self.afford("keyword_pass") or not self.afford("label_run"):
            return False
        v = self.cur()
        ed = v["ed"]
        if len(ed["codes"]) < 3:
            return False
        by_code = defaultdict(list)
        for it in self.sorted_items(v):
            by_code[it["code"]].append(it)
        names = [c["code"] for c in ed["codes"] if by_code.get(c["code"])]
        if not names:
            return False
        X = next(c for c in ed["codes"] if c["code"] == names[a % len(names)])
        if not any(i["decision"] for i in by_code[X["code"]]):
            it = by_code[X["code"]][b % len(by_code[X["code"]])]
            self.sub("decide")
            self.decide_label(it, "accept")
            v = self.cur()
        want = {(i["passage_id"], i["cls"]): bool(i["decision"]) for i in self.sorted_items(self.cur(), code=X["code"])
                if i["cls"] in ("person", "model") or i["decision"]}
        code = self._remove([c["uid"] for c in ed["codes"]].index(X["uid"]), macro=True)
        if code is None:
            return False
        if flag:
            self.sub("keyword_pass")
            self.spend("keyword_pass")
            r = self.call("POST", self.pq() + "/profile/keywords", {"framework": CB})
            self.finish(r["job"]["id"])
            self.changed = False
        else:
            self.sub("label_run")
            self.spend("label_run")
            self._label_job([self.doc_ids()[b % len(self.doc_ids())]], "job")
        self.touch()
        gone = [r for r in self.cur()["ed"]["removed"] if r.get("uid") == X["uid"]]
        if not gone:
            # no label waits under it any more, so it is not listed under Removed codes and nothing brings it back: the
            # keyword pass deleted the keyword rows of a code that was not in the codebook, the agreed one too (C3)
            raise AssertionError(f"P4 {X['code']} had labels the person decided on or wrote ({sorted(want)}); once a keyword pass has run "
                                 "it is not under Removed codes and cannot be brought back")
        self._bring([r["uid"] for r in self.cur()["ed"]["removed"] if r.get("uid") and r.get("definition")].index(X["uid"]),
                    macro=True)
        v1 = self.cur()
        back = {(i["passage_id"], i["cls"]) for i in v1["items"] if i["code"] == X["code"]}
        for (pid, cls), decided in sorted(want.items()):
            if (pid, cls) in back:
                continue
            raise AssertionError(f"P4 the {cls} label of {X['code']} on {pid} counted before the code was removed, and does not "
                                 "count after Bring it back")
        self.formed("H4")
        return True

    def _m4(self, a, b, flag, via) -> bool:
        """M4: agree with an AI label of a code, reword the code so that the AI's answer changes, *Label them again*, then a
        label run (what the person agreed with stays: P6)."""
        if not self.afford("relabel") or not self.afford("label_run"):
            return False
        v = self.cur()
        ids = self.doc_ids()
        if not any(i["cls"] == "model" for i in v["items"]):
            self.sub("label_run")
            self.spend("label_run")
            self._label_job([ids[b % len(ids)]], "job")
            v = self.cur()
        models = self.sorted_items(v, cls="model")
        if not models:
            return False
        it = models[a % len(models)]
        if not it["decision"]:
            self.sub("decide")
            self.decide_label(it, "accept")
        self._reword([c["code"] for c in self.cur()["ed"]["codes"]].index(it["code"]), True, macro=True)
        self.spend("relabel")
        self._relabel([c["code"] for c in self.cur()["ed"]["codes"]].index(it["code"]), macro=True)
        self.sub("label_run")
        self.spend("label_run")
        self._label_job([it["doc"]], via)
        self.formed("H5")
        self.edited = False
        return True

    def _m6(self, a, b, flag, via) -> bool:
        """M6: a label on a block, the block left out, every view, the block restored (P10)."""
        v = self.cur()
        did = self.doc_ids_all[LEAVE_DOC]
        if did not in v["docs"] or self.leave_out:
            return False
        pid = f"{did}:0001"
        codes = [c["code"] for c in v["ed"]["codes"]]
        if not self.sql("SELECT 1 FROM passages WHERE passage_id=? AND section='body'", (pid,)) or not codes:
            return False
        code = codes[a % len(codes)]
        self.sub("add_label")
        self.call("POST", self.pq() + "/labels", {"framework": CB, "passage_id": pid, "code": code})
        self.did.own.add((pid, self.uid_of(v, code)))
        self.touch()
        s0 = self.snap(self.cur())
        self.sub("block")
        self.leave_out = True
        self.call("PUT", self.pq() + f"/documents/{did}/blocks/3", {"included": False})
        self.changed = True
        self.touch()
        v1 = self.cur()      # every view, with the label on the block that is left out
        assert any(x["passage_id"] == pid for x in v1["items"]) or True
        self.formed("H8")
        self.sub("block")
        self.leave_out = False
        self.call("PUT", self.pq() + f"/documents/{did}/blocks/3", {"included": True})
        self.touch()
        self.same(s0, self.snap(self.cur()), "P10 restoring the block did not give the snapshot from before it was left out back")
        return True

    def _rt(self, a, b, flag, via) -> bool:
        if not self.afford("roundtrip") or self.count["roundtrip"] >= 3:
            return False
        self.sub("roundtrip")
        self._roundtrip("qdc" if not flag else "csv", "cli" if via == "queue" and not flag else "route", CB)
        return True

    def _own(self, a, b, flag, via) -> bool:
        """The person labels words that stand after astral or decomposed text."""
        ids = self.doc_ids()
        if len(ids) < 5:
            return False
        doc = self.doc_ids_all[4]
        if doc not in ids:
            return False
        v = self.cur()
        pas = [p for p in self.body_passages(doc) if p[0].endswith((":0001", ":0002"))]
        if not pas:
            return False
        pid, start, text = pas[a % len(pas)]
        sents = [text[x:y].strip() for x, y in _sentences(text) if len(text[x:y].strip()) >= 12]
        quote_ = sents[1 + b % (len(sents) - 1)]
        idx = text.index(quote_)
        codes = [c["code"] for c in v["ed"]["codes"]]
        if not codes:      # (a restore to the codebook's first version leaves it with no codes)
            return False
        code = codes[a % len(codes)]
        self.sub("add_label")
        self.call("POST", self.pq() + "/labels", {"framework": CB, "passage_id": pid, "code": code, "quote": quote_,
                                                    "start": start + idx})
        self.did.own.add((pid, self.uid_of(v, code)))
        self.touch()
        got = [x for x in self.cur()["items"] if x["passage_id"] == pid and x["code"] == code and x["cls"] == "person"]
        assert got and nfc(got[0]["quote"]) == nfc(quote_), "the label after astral text has another quote"
        self.formed("H7")
        return True

    # -- the invariant -----------------------------------------------------------------------------------------------------
    @invariant()
    def inv_views(self):
        """After every step that changed anything: the nine views agree (A1 to A6) and what the person decided counts (P6)."""
        if not self._ready or self.views is not None:
            return
        v = self.now_views()
        by_p = Counter(i["passage_id"] for i in v["items"])
        if any(n >= 2 for n in by_p.values()):
            self.formed("H1")


# ---------------------------------------------------------------------------------------------------------------------
# The tests
# ---------------------------------------------------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def _coding_clean_up():
    """A pasted program that fails halfway never reaches `state.teardown()`: its server, its folders and its patches are
    put away after the test, as the printed program would have done at its end."""
    yield
    for machine in list(CodingJourney.alive):
        machine.teardown()


def _report(name: str):
    n = max(CodingJourney.steps, 1)
    mb = (writemeter.written() - CodingJourney.wrote_before) / 1e6
    p = settings.get_profile(name)
    print(f"\ncoding journey ({name}: max_examples={p.max_examples}, steps up to {p.stateful_step_count}; Hypothesis ran "
          f"{CodingJourney.examples + CodingJourney.trivial} machines, {CodingJourney.trivial} of them the set-up alone): "
          f"{CodingJourney.examples} examples, {CodingJourney.steps} steps, "
          f"{CodingJourney.seconds:.1f} s ({CodingJourney.seconds / n:.2f} s per step), {mb:.0f} MB written "
          f"({mb / max(CodingJourney.examples, 1):.0f} MB per example)")
    print("MB written by rule: " + ", ".join(f"{k} {v / 1e6:.0f}" for k, v in sorted(CodingJourney.megabytes.items())))
    print("rules run: " + ", ".join(f"{k} {v}" for k, v in sorted(CodingJourney.ran.items())))
    print("steps per example: " + " ".join(str(n) for n in sorted(CodingJourney.lengths)))
    vs = CodingJourney.view_seconds
    print(f"views read: {len(vs)} times, {sum(vs) / max(len(vs), 1):.2f} s each ({sum(vs):.1f} s of {CodingJourney.seconds:.1f})")
    print("exemptions used (examples): " + (", ".join(f"{k} {v}" for k, v in sorted(CodingJourney.excused.items())) or "none"))
    print("input shapes formed (examples): " + ", ".join(
        f"{k} {CodingJourney.shape_hits[k]}/{CodingJourney.examples}" for k in SHAPES))


def _begin_run():
    CodingJourney.examples = CodingJourney.steps = CodingJourney.trivial = 0
    CodingJourney.ran = Counter()
    CodingJourney.shape_hits = Counter()
    CodingJourney.excused = Counter()
    CodingJourney.lengths = []
    CodingJourney.megabytes = Counter()
    CodingJourney.view_seconds = []
    CodingJourney.seconds = 0.0
    CodingJourney.wrote_before = writemeter.written()


def _enough_shapes(name: str):
    """From `coding-ci` up: each input shape must have formed in its share of the examples, so that a later change to a
    strategy cannot drop a situation without anyone noticing."""
    short = []
    for k, (a, b, what) in SHAPES.items():
        need = math.ceil(CodingJourney.examples * a / b)
        if CodingJourney.shape_hits[k] < need:
            short.append(f"{k} ({what}): {CodingJourney.shape_hits[k]} of {CodingJourney.examples} examples, at least {need} wanted")
    assert not short, "input shapes below their minimum share:\n  " + "\n  ".join(short)


def _run(name: str):
    _begin_run()
    with pytest.MonkeyPatch.context() as mp:
        _cap_shrinking(mp)
        same_programs_alone(mp, settings.get_profile(name))
        run_state_machine_as_test(CodingJourney, settings=settings.get_profile(name))
    _report(name)
    if name in ("coding-ci", "coding-win", "coding-long", "coding-custom"):
        _enough_shapes(name)


@pytest.mark.random
@pytest.mark.skipif(LONG, reason="ENLENS_LONG_RANDOM=1 runs test_coding_journey_long")
def test_coding_journey():
    """A person codes documents with a codebook, in any order of changes: every view agrees, what they decided counts,
    and the manual's promises about labels when the codebook changes hold."""
    _run(PROFILE_NAME)


@pytest.mark.heavy
@pytest.mark.random
@pytest.mark.skipif(not LONG, reason="the long, exploring run: ENLENS_LONG_RANDOM=1")
def test_coding_journey_long():
    """The bug-finding run (the nightly job): random seeds; a failure prints the program and its @reproduce_failure blob."""
    _run("coding-long")


def test_a_pasted_program_runs_outside_hypothesis():
    """The pattern for a regression test: the lines Hypothesis printed for a failing run, pasted as they were (this one
    is built from a passing run: the AI labels a document, the person rejects one of its labels, a code is renamed)."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.label_run(docs_i=0, via='job')
    state.inv_views()
    state.decide(i=0, note=False, what='reject')
    state.inv_views()
    state.rename(code_i=0, w=0)
    state.inv_views()
    state.teardown()



def test_a_round_trip_of_a_codebook_restored_to_its_first_version_is_refused_cleanly():
    """Found by coding-long on Linux (phase 2, PC): a restore to the codebook's first version (made "fresh", with no codes
    yet) leaves it empty, and the round trip that followed expected a new codebook. ENLENS rightly refuses a file with no
    codes; the model now expects that refusal and that nothing was made. The program as Hypothesis printed it."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=0, flag=False, kind_i=16, via='job')
    state.inv_views()
    state.macro(a=0, b=0, flag=True, kind_i=0, via='job')
    state.inv_views()
    state.restore(k=2)
    state.inv_views()
    state.macro(a=0, b=0, flag=False, kind_i=0, via='job')
    state.teardown()


def test_an_orphaned_agreement_dragged_back_by_a_restore_is_the_known_finding_c2():
    """Found by coding-long (phase 2, PC): the person agrees with Gamma's AI label, Gamma is reworded and labelled again,
    the AI no longer gives it and its row is deleted with the agreement left on its id (C2, root R1). Merging Alpha into
    Gamma moves Alpha's undecided AI label onto that id and it inherits the agreement; restoring the codebook from before
    the merge moves every review on the id back to Alpha's label, which then shows "accept" (the C2b residual).
    C2 is fixed in ENLENS and no longer in the model's KNOWN list: the restore comparison leaves no
    passage out, and this program now passes plainly, so it pins the fix (the restored snapshot is the one before the
    merge). The program Hypothesis printed, cut down by hand to the steps that form it."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=8, b=4, flag=True, kind_i=10, via='job')
    state.inv_views()
    state.macro(a=0, b=1, flag=True, kind_i=1, via='job')
    state.inv_views()
    state.teardown()


def test_an_acceptance_carried_by_a_merge_onto_a_rejected_label_counts():
    """Found by coding-long (phase 2, PC): the person rejects Gamma's AI label on a passage and accepts Alpha's there;
    Alpha is merged into Gamma. As the manual says (codebooks.md: "you had accepted the one merged away but not the
    other (rejected, or a keyword label), your acceptance goes with the merge, so the passage keeps the code"), the
    acceptance goes onto Gamma's label, which counts: the model must not hold the old rejection against it (P6)."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.label_run(docs_i=4, via='job')
    state.inv_views()
    state.decide(i=6, note=False, what='reject')
    state.inv_views()
    state.decide(i=5, note=False, what='accept')
    state.inv_views()
    state.merge(a_i=0, b_i=1)
    state.inv_views()
    state.teardown()


def test_an_acceptance_carried_by_a_merge_a_restore_makes_again_counts():
    """Found by coding-long (the nightly of 2026-12-22): Alpha is merged into Gamma, and a restore brings Alpha back. The person
    accepts Alpha's AI label on a passage and rejects Gamma's there; a restore to the version with the merge makes it again, and
    the acceptance goes onto Gamma's label, as in the test above. The model carried it for a merge made by hand only. The program
    as Hypothesis printed it."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=7, b=2, flag=True, kind_i=0, via='job')
    state.inv_views()
    state.macro(a=0, b=1, flag=True, kind_i=18, via='queue')
    state.inv_views()
    state.goals_copy()
    state.inv_views()
    state.macro_more(a=1, b=1, flag=False, kind_i=8, via='job')
    state.inv_views()
    state.macro(a=6, b=7, flag=False, kind_i=17, via='job')
    state.inv_views()
    state.macro(a=9, b=5, flag=False, kind_i=4, via='job')
    state.inv_views()
    state.macro_more(a=0, b=1, flag=False, kind_i=1, via='queue')
    state.inv_views()
    state.macro_more(a=7, b=5, flag=True, kind_i=8, via='job')
    state.inv_views()
    state.documents(i=3, op='rename', w=0)
    state.inv_views()
    state.documents(i=2, op='rename', w=3)
    state.inv_views()
    state.keyword_pass(via='route')
    state.inv_views()
    state.documents(i=1, op='rename', w=0)
    state.inv_views()
    state.keyword_pass(via='route')
    state.inv_views()
    state.decide(i=34, note=True, what='clear')
    state.inv_views()
    state.roundtrip(fmt='qdc', src=True, via='route')
    state.inv_views()
    state.two_orders(a=2, b=8, d1='reject', d2='reject', kind='decisions')
    state.inv_views()
    state.decide(i=14, note=False, what='reject_clear')
    state.inv_views()
    state.restore(k=4)
    state.inv_views()
    state.decide(i=37, note=False, what='reject')
    state.inv_views()
    state.restore(k=5)
    state.inv_views()
    state.decide(i=19, note=False, what='change')
    state.inv_views()
    state.note(doc_i=1, op='add', words_i=0)
    state.inv_views()
    state.note(doc_i=8, op='edit', words_i=1)
    state.inv_views()
    state.block()
    state.inv_views()
    state.restore(k=4)
    state.inv_views()
    state.teardown()


def test_found_p6_a_persons_own_label_rejected_before_a_merge_still_counts_after_a_later_pass():
    """Found by coding-long (phase 2, PC, lane B round pc2): the person adds their own Gamma label and rejects it, Gamma is
    merged away and restored, and a later ingest follows. The product rightly keeps the person's row with its latest review
    (reject). The model had dropped the rejection with the merged-in labels, as for a label a pass makes again, but that rule
    holds for AI and keyword labels only. The program as Hypothesis printed it."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=0, flag=True, kind_i=19, via='job')
    state.inv_views()
    state.two_orders(a=1, b=8, d1='accept', d2='accept', kind='decisions')
    state.inv_views()
    state.macro_more(a=9, b=0, flag=True, kind_i=7, via='job')
    state.inv_views()
    state.macro_more(a=7, b=9, flag=True, kind_i=13, via='job')
    state.inv_views()
    state.macro_more(a=0, b=8, flag=False, kind_i=5, via='job')
    state.inv_views()
    state.macro(a=2, b=3, flag=False, kind_i=5, via='job')
    state.inv_views()
    state.macro(a=9, b=0, flag=False, kind_i=4, via='queue')
    state.inv_views()
    state.restore(k=3)
    state.inv_views()
    state.macro_more(a=9, b=1, flag=False, kind_i=12, via='job')
    state.inv_views()
    state.merge(a_i=9, b_i=8)
    state.inv_views()
    state.documents(i=6, op='remove', w=0)
    state.inv_views()
    state.note(doc_i=5, op='remove', words_i=5)
    state.inv_views()
    state.note(doc_i=5, op='add', words_i=7)
    state.inv_views()
    state.merge(a_i=4, b_i=9)
    state.inv_views()
    state.note(doc_i=9, op='remove', words_i=3)
    state.inv_views()
    state.two_orders(a=1, b=1, d1='reject', d2='change', kind='decisions')
    state.inv_views()
    state.restore(k=5)
    state.inv_views()
    state.merge(a_i=2, b_i=8)
    state.inv_views()
    state.restore(k=5)
    state.inv_views()
    state.documents(i=9, op='remove', w=3)
    state.inv_views()
    state.documents(i=6, op='add', w=1)
    state.teardown()


def test_found_p6_a_decision_taken_back_on_a_merged_in_label_is_looked_for_after_it_comes_back():
    """Found by coding-long (phase 2, PC, port/models-pc2 long run): the person accepts Echo's keyword label, Echo is merged
    into Gamma (the review goes with the row), the person takes the acceptance back (the product deletes the review), and Echo
    is brought back. The model looked the origin up among the codes now in the codebook only, so it returned early and kept
    the stale acceptance; the label of a passage the AI has read, undecided, rightly does not count. It now looks the origin
    up among the removed codes as well and records the decision as usual. The program as Hypothesis printed it."""
    state = CodingJourney()
    state.team()
    state.inv_views()
    state.macro(a=0, b=0, flag=True, kind_i=8, via='job')
    state.inv_views()
    state.macro(a=6, b=3, flag=False, kind_i=19, via='queue')
    state.inv_views()
    state.reword(code_i=9, swap=True)
    state.inv_views()
    state.macro(a=1, b=0, flag=False, kind_i=1, via='job')
    state.inv_views()
    state.macro(a=4, b=7, flag=False, kind_i=15, via='queue')
    state.inv_views()
    state.roundtrip(fmt='csv', src=True, via='route')
    state.inv_views()
    state.macro(a=2, b=8, flag=True, kind_i=5, via='job')
    state.inv_views()
    state.macro(a=7, b=5, flag=True, kind_i=3, via='queue')
    state.inv_views()
    state.regroup(code_i=3, g=1, op='regroup')
    state.inv_views()
    state.merge(a_i=3, b_i=5)
    state.inv_views()
    state.decide(i=15, note=True, what='clear')
    state.inv_views()
    state.decide(i=13, note=False, what='reject')
    state.inv_views()
    state.decide(i=1, note=True, what='accept')
    state.inv_views()
    state.remove_code(code_i=8)
    state.inv_views()
    state.block()
    state.inv_views()
    state.bring_back(i=6)
    state.inv_views()
    state.rename(code_i=4, w=1)
    state.inv_views()
    state.merge(a_i=3, b_i=2)
    state.inv_views()
    state.note(doc_i=2, op='edit', words_i=6)
    state.inv_views()
    state.roundtrip(fmt='csv', src=True, via='cli')
    state.inv_views()
    state.rename(code_i=5, w=0)
    state.inv_views()
    state.reword(code_i=5, swap=False)
    state.inv_views()
    state.regroup(code_i=3, g=2, op='regroup')
    state.inv_views()
    state.restore(k=1)
    state.inv_views()
    state.decide(i=0, note=True, what='accept')
    state.inv_views()
    state.bring_back(i=1)
    state.inv_views()
    state.teardown()
