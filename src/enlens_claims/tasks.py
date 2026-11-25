"""Model tasks: create, export to files, run against a backend, and validate + store results.

Every result is validated before it is stored. Quotes must be found in the text the model was given
(exact match after typography and whitespace normalisation); claims whose main quote is not found are
rejected, and a task whose output cannot be used is marked failed so it can be retried with the errors.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable

from pydantic import ValidationError

from .docrole import evidence_sql
from . import __version__, access, prompts, providers, taskkinds
from .retrieve import BM25, H2_RE
from .schema import (CheckOut, DecomposeOut, ExpandOut, ExtractOut, ImpactClaimOut, InteractionOut, SplitOut,
                     VerifyOut, VerifySetOut)
from .sources import docs_for_target
from .store import Workspace, now
from .taxonomy import targets
from .textutil import find_quote, grade_quote_problem, normalise, partial_word_hint
from .textutil import tokens_v1 as tokens  # the SDG pack keeps the 0.4 tokenizer, so its selections do not change

KINDS = taskkinds.Names(lambda k: k.task)  # 0.13.6: a view of the registry (taskkinds.py)
# 0.7: the kinds whose passages are the user's own corpus at large (not a check they started): handing them to an
# outside worker through the file queue sends those passages off this computer, so the command line says so
CORPUS_KINDS = taskkinds.Names(lambda k: k.corpus)
MAX_ATTEMPTS = 3


def _h(*parts: str) -> str:
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:12]


def doc_span(cx, passage_id: str, text: str, a: int, b: int, missing: int | None = None,
             anchor: list | None = None) -> tuple:
    """Where characters a..b of `text`, the passage text a task showed for `passage_id`, are in the document: the
    passage's start plus the offsets. 0.15: an excerpt kept from an earlier reading of its document (*Read with the
    new reader*, reread.py; `anchor`: the point of it tied to the document) is not the passage's text any more: its
    words are found again where the excerpt now is in the document, or placed nowhere (None, None); so is a passage
    of that earlier reading that has no place now (its id is a tombstone). `missing`: the start counted from when no
    passage has the id (a document removed since), as before."""
    from .reread import find_near, is_tombstone

    row = cx.execute("SELECT start, end, text, doc_id FROM passages WHERE passage_id=?", (passage_id,)).fetchone()
    if row is None:
        if missing is None or is_tombstone(passage_id):
            return None, None
        return missing + a, missing + b
    if row[2] == text:
        return row[0] + a, row[0] + b
    got = find_near(cx, row[3], text, a, b, row[0], row[1], anchor)
    return got if got else (None, None)


# 0.8: while a thread works "by queue" (Claude Code answers the tasks, see taskqueue), every task it creates or
# puts back to pending is handed to the queue: queued=1 and the time. Set with `queueing()`.
_QUEUE = threading.local()


@contextmanager
def queueing(on: bool = True):
    """Within this block, tasks this thread creates (or sends back to pending) wait in the queue for an outside AI."""
    before = getattr(_QUEUE, "on", False)
    _QUEUE.on = bool(on)
    try:
        yield
    finally:
        _QUEUE.on = before


def queue_mode() -> bool:
    return bool(getattr(_QUEUE, "on", False))


def queue_provider() -> str:
    """The provider of the agent route that answers the queue (taskqueue.queue_provider): Anthropic for Claude Code,
    OpenAI for Codex, Google for Antigravity."""
    from .taskqueue import queue_provider as qp

    try:
        return qp()
    except Exception:  # noqa: BLE001 - settings that cannot be read this moment: the queue as before stage 2
        return access.ANTHROPIC


def mark_queued(cx, task_ids: Iterable[str]) -> int:
    """Hand these tasks to the queue (no change for tasks already in it). 0.11: only tasks whose documents Claude
    may read (`access` cloud) ever enter it; stage 1 of other cloud providers: and the queue's provider may read them
    (stage 2: the provider of the agent route that answers it, Anthropic for Claude Code), whatever provider the
    stored settings are for."""
    from .claudegate import current_hold, current_open

    n = 0
    labels = access.labels_provider(cx)
    qp = queue_provider()
    hold = current_hold()   # 2026-11-25: a job whose Claude part waits for its own Start keeps its tasks out
    started = current_open()
    for tid in task_ids:
        if labels != qp and access.recheck(cx, tid, budget=False, provider=qp) != "cloud":
            continue
        if hold:
            # also one still marked as in the queue (a failed task asked for again, a stopped run's): out of it now,
            # unless a helper holds it this moment (it is being answered)
            from .taskqueue import OPEN, _cutoff

            cx.execute(f"UPDATE tasks SET wait_start=?, queued=0, queued_at=NULL WHERE task_id=? AND wait_start IS NULL "
                       f"AND COALESCE(access, 'cloud')='cloud' AND {OPEN} AND (COALESCE(claimed_by, '')='' OR "
                       f"COALESCE(claimed_at, '') < ?)", (hold, tid, _cutoff()))
            continue
        if started:   # a job whose Claude part was started asks for it: whoever else kept it out, it goes now
            cx.execute("UPDATE tasks SET wait_start=NULL WHERE task_id=? AND wait_start IS NOT NULL", (tid,))
        # a task kept for a job's Start never enters the queue here (also not from the connector, which moves checks on)
        n += cx.execute("UPDATE tasks SET queued=1, queued_at=COALESCE(queued_at, ?) WHERE task_id=? AND "
                        "COALESCE(queued, 0)=0 AND COALESCE(access, 'cloud')='cloud' AND wait_start IS NULL",
                        (now(), tid)).rowcount
    return n


def held_for(ws, job_id: str) -> int:
    """How many tasks are kept out of the queue for this job's Start (claudegate)."""
    return int(ws.scalar("SELECT COUNT(*) FROM tasks WHERE wait_start=?", (job_id,)) or 0)


def release_held(ws, job_ids: Iterable[str] | None = None) -> int:
    """The person pressed Start: the tasks kept for these jobs (None: for any job, the Start of the whole project)
    enter the queue. Returns how many did."""
    with ws.connect() as cx:
        if job_ids is None:
            cx.execute("DELETE FROM check_holds")
            ids = [r[0] for r in cx.execute("SELECT task_id FROM tasks WHERE wait_start IS NOT NULL")]
        else:
            ids = []
            for j in job_ids:
                cx.execute("DELETE FROM check_holds WHERE job_id=?", (j,))
                ids += [r[0] for r in cx.execute("SELECT task_id FROM tasks WHERE wait_start=?", (j,))]
        open_ids = []
        for i in range(0, len(ids), 500):
            chunk = ids[i:i + 500]
            marks = ",".join("?" * len(chunk))
            cx.execute(f"UPDATE tasks SET wait_start=NULL WHERE task_id IN ({marks})", chunk)
            # those still open enter the queue; an answered one stays as it is
            open_ids += [r[0] for r in cx.execute(f"SELECT task_id FROM tasks WHERE (status IN ('pending', 'retry') "
                                                  f"OR (status='done' AND again=1)) AND task_id IN ({marks})", chunk)]
        return mark_queued(cx, open_ids) if open_ids else 0


def stale_held(ws, live: set[str]) -> list[str]:
    """The jobs tasks or checks are kept for that no app runs any more (it ended with an error, or the app was closed
    while it waited)."""
    ids = {r[0] for r in ws.query("SELECT DISTINCT wait_start FROM tasks WHERE wait_start IS NOT NULL")}
    ids |= {r[0] for r in ws.query("SELECT DISTINCT job_id FROM check_holds")}
    return sorted(j for j in ids if j and j not in live)


def drop_held(ws, job_id: str) -> int:
    """The person stopped the job: the tasks it kept out of the queue and nobody answered go, as `taskqueue.withdraw`
    takes a stopped job's waiting tasks out (a later run makes them anew, with its own text)."""
    with ws.connect() as cx:
        cx.execute("DELETE FROM check_holds WHERE job_id=?", (job_id,))
        n = cx.execute("DELETE FROM tasks WHERE wait_start=? AND status IN ('pending', 'retry') AND attempts=0 AND "
                       "task_id NOT IN (SELECT task_id FROM results)", (job_id,)).rowcount
        cx.execute("UPDATE tasks SET wait_start=NULL WHERE wait_start=?", (job_id,))
    return n


def _insert_task(cx, task_id: str, kind: str, model: str, payload: dict) -> bool:
    """Create a task (no change when it exists). 0.11: every task is labelled with the most restricted setting of the
    documents its payload names (`tasks.access`, see access.py); only `cloud` tasks are handed to the queue."""
    if cx.execute("SELECT 1 FROM tasks WHERE task_id=?", (task_id,)).fetchone():
        if queue_mode() and cx.execute("SELECT 1 FROM tasks WHERE task_id=? AND status IN ('pending', 'retry')",
                                       (task_id,)).fetchone():
            mark_queued(cx, [task_id])  # an existing task asked for again (a stopped run started anew): into the queue
        return False
    # stage 1 of other cloud providers: the setting for the provider the project's tasks are labelled for; the queue
    # takes it only when the queue's provider may read it (Anthropic for Claude Code; stage 2: OpenAI for Codex, ...)
    labels = access.labels_provider(cx)
    level = access.label_payload(cx, payload, provider=labels)
    qp = queue_provider() if queue_mode() and level == "cloud" else labels
    q = queue_mode() and level == "cloud" and (labels == qp or access.label_payload(
        cx, payload, budget=False, provider=qp) == "cloud")
    hold = None
    if q:
        from .claudegate import current_hold

        hold = current_hold()   # 2026-11-25: kept out of the queue until the job's own Start
        q = q and hold is None
    cx.execute("INSERT INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, created_at, "
               "queued, queued_at, access, wait_start) VALUES (?,?,?,?,?,?,0,?,?,?,?,?)",
               (task_id, kind, model, prompts.VERSIONS[kind], json.dumps(payload, ensure_ascii=False), "pending", now(),
                int(q), now() if q else None, level, hold))
    return True


def replace_task(cx, task_id: str, kind: str, model: str, payload: dict) -> bool:
    """Create a task, or give a task not answered yet this payload (and the setting that goes with it): a feature
    that chose its passages again for another reader (0.11). An answered task is left as it is."""
    row = cx.execute("SELECT status, payload_json FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    if row is None:
        return _insert_task(cx, task_id, kind, model, payload)
    if row[0] == "done":
        return False
    level = access.label_payload(cx, payload, provider=access.labels_provider(cx))
    text = json.dumps(payload, ensure_ascii=False)
    cx.execute("UPDATE tasks SET payload_json=?, model=?, access=?, status='pending', attempts=0 WHERE task_id=?",
               (text, model, level, task_id))
    if text != row[1]:
        # hunt phase 1.5: a helper holding the task was given the old text; its answer would be checked against the
        # new one (quotes refused, attempts used up). The task is taken from it and handed out again with this text
        cx.execute("UPDATE tasks SET claimed_by=NULL, claimed_at=NULL WHERE task_id=?", (task_id,))
    if level != "cloud":
        cx.execute("UPDATE tasks SET queued=0, queued_at=NULL, claimed_by=NULL WHERE task_id=?", (task_id,))
    elif queue_mode():
        mark_queued(cx, [task_id])
    return True


def _send(ws: Workspace, t, backend, model: str | None) -> None:
    """Before a backend is asked: the guard (0.11), and the ledger when the text leaves this computer. `model` is the
    model about to be asked (hunt phase 1: the router's choice or the stronger model after a step up, which the
    task's own `model` column does not follow), so the AI log names the model that really reads the text."""
    access.require(backend, t, ws)
    if access.is_cloud(backend) and getattr(backend, "name", "") not in providers.AGENT_ROUTES:
        with ws.connect() as cx:
            access.record_sent(cx, t["task_id"], json.loads(t["payload_json"]), access.route_name(backend), t["kind"],
                               provider=access.provider_of(backend), model=model)


# ---------------------------------------------------------------------------------------------
# creating tasks
# ---------------------------------------------------------------------------------------------
def make_split(ws: Workspace, model: str | None = None) -> int:
    model = model or ws.config["models"]["split"]
    n = 0
    with ws.connect() as cx:
        for r in cx.execute("SELECT * FROM vca_targets WHERE justification != ''"):
            payload = {"target": r["target"], "description": r["description"], "justification": r["justification"],
                       "horizon": r["horizon"], "cells": {"production": r["production"], "transportation": r["transportation"],
                                                         "end_use": r["end_use"]}}
            n += _insert_task(cx, f"split:{r['target']}", "split", model, payload)
    return n


def select_per_target(ws: Workspace, n: int, only_screened: bool = True, hydrogen_only: bool = True) -> list[str]:
    """Passage ids: the top-n passages for each of the 169 SDG targets (BM25 on the target text).

    Bounds extraction cost on a large corpus while giving every target, not only the VCA's, the same chance.
    hydrogen_only keeps passages that name hydrogen or a derivative themselves or at the end of the passage
    before (which the task shows as CONTEXT); without it, general energy passages crowd out the value chain.
    """
    sql = ("SELECT p.passage_id, p.text, q.text AS prev FROM passages p LEFT JOIN passages q "
           "ON q.doc_id = p.doc_id AND q.seq = p.seq - 1 WHERE p.section='body' AND "
           + evidence_sql("p.doc_id")  # 0.18.1 (K2): a theory document is no evidence for the SDG pack either
           + (" AND p.screened=1" if only_screened else ""))
    rows = ws.query(sql)
    if hydrogen_only:
        rows = [r for r in rows if H2_RE.search(r["text"]) or H2_RE.search((r["prev"] or "")[-500:])]
    if not rows:
        return []
    bm = BM25([tokens(r["text"]) for r in rows])
    chosen: dict[str, None] = {}
    for t in targets().values():
        for i, _s in bm.top(tokens(f"{t.description} {t.goal_name}"), n):
            chosen.setdefault(rows[i]["passage_id"], None)
    return list(chosen)


def make_extract(ws: Workspace, model: str | None = None, doc_ids: Iterable[str] | None = None,
                 only_screened: bool = True, limit: int | None = None, per_target: int | None = None,
                 hydrogen_only: bool = True) -> int:
    """Extraction tasks for screened passages; with per_target, only the top passages for each SDG target."""
    model = model or ws.config["models"]["extract"]
    keep = set(select_per_target(ws, per_target, only_screened, hydrogen_only)) if per_target else None
    sql = ("SELECT p.*, d.title, d.doi, q.text AS prev FROM passages p JOIN documents d ON d.doc_id=p.doc_id "
           "LEFT JOIN passages q ON q.doc_id=p.doc_id AND q.seq=p.seq - 1 WHERE p.section='body'")
    args: list[Any] = []
    if only_screened:
        sql += " AND p.screened=1"
    if doc_ids:
        ids = list(doc_ids)
        sql += f" AND p.doc_id IN ({','.join('?' * len(ids))})"
        args += ids
    sql += " ORDER BY p.doc_id, p.seq"
    n = 0
    with ws.connect() as cx:
        rows = list(cx.execute(sql, args))
        for r in rows:
            if limit is not None and n >= limit:
                break
            if keep is not None and r["passage_id"] not in keep:
                continue
            payload = {"passage_id": r["passage_id"], "doc_id": r["doc_id"], "title": r["title"], "doi": r["doi"],
                       "page": r["page"], "text": r["text"], "context": (r["prev"] or "")[-500:]}
            n += _insert_task(cx, f"extract:{r['passage_id']}", "extract", model, payload)
    return n


def _diverse_top(bm: BM25, q: list[str], doc_of: list[str], k: int, per_doc: int) -> list[int]:
    """Top-k passage indexes, at most per_doc from one document before the rest are filled by score."""
    ranked = bm.top(q, max(k * 6, 40))
    picked: list[int] = []
    count: dict[str, int] = {}
    for i, _s in ranked:
        if len(picked) >= k:
            break
        if count.get(doc_of[i], 0) < per_doc:
            picked.append(i)
            count[doc_of[i]] = count.get(doc_of[i], 0) + 1
    for i, _s in ranked:
        if len(picked) >= k:
            break
        if i not in picked:
            picked.append(i)
    return picked


def make_verify_vca(ws: Workspace, model: str | None = None, k: int | None = None, beyond_cited: bool = False,
                    pairwise: bool = False, per_doc: int = 2) -> dict[str, int]:
    """Check each VCA claim against the top-k passages from the sources cited for its target.

    Default: one 'verify_set' task per claim showing all k passages (at most per_doc from one document first),
    graded supports / partially_supports / refutes. pairwise=True makes one 'verify' task per claim and passage.
    """
    model = model or ws.config["models"]["verify"]
    k = k or int(ws.config["thresholds"]["verify_top_k"])
    made, missing, no_ai = 0, 0, 0
    tdesc = targets()
    vcs = ws.query("SELECT * FROM vca_claims ORDER BY target, seq")
    # 0.18.1 (K2): beyond the cited sources, only evidence documents (a cited one is kept, as one named by hand)
    all_docs = [r["doc_id"] for r in ws.query(f"SELECT doc_id FROM documents WHERE {evidence_sql()}")]
    docs_by_target = {t: (all_docs if beyond_cited else docs_for_target(ws, t)) for t in {vc["target"] for vc in vcs}}
    # the passages of a set of sources and their index, built once per set (every target, with --beyond-cited)
    indexes: dict[tuple, tuple[list, BM25 | None]] = {}
    for docs in {tuple(sorted(d)) for d in docs_by_target.values() if d}:
        rows = ws.query(f"SELECT p.*, d.title FROM passages p JOIN documents d ON d.doc_id=p.doc_id "
                        f"WHERE p.section='body' AND p.doc_id IN ({','.join('?' * len(docs))}) ORDER BY p.passage_id",
                        docs)
        indexes[docs] = (rows, BM25([tokens(p["text"]) for p in rows]) if rows else None)
    with ws.connect() as cx:
        for vc in vcs:
            doc_ids = docs_by_target[vc["target"]]
            if not doc_ids:
                missing += 1
                continue
            ps, bm = indexes[tuple(sorted(doc_ids))]
            if not ps:
                missing += 1
                continue
            base = {"subject_kind": "vca_claim", "subject_id": vc["vca_claim_id"], "target": vc["target"],
                    "target_description": tdesc[vc["target"]].description, "claim": vc["text"]}
            if pairwise:
                q = tokens(f"{vc['text']} {vc['quote']} {tdesc[vc['target']].description}")
                for i, _s in bm.top(q, k):
                    p = ps[i]
                    payload = {**base, "passage_id": p["passage_id"], "doc_id": p["doc_id"], "title": p["title"],
                               "page": p["page"], "text": p["text"]}
                    made += _insert_task(cx, f"verify:{vc['vca_claim_id']}:{p['passage_id']}", "verify", model, payload)
                continue
            picked = _diverse_top(bm, tokens(f"{vc['text']} {vc['quote']}"), [p["doc_id"] for p in ps], k, per_doc)
            payload = {**base, "passages": [{"passage_id": ps[i]["passage_id"], "doc_id": ps[i]["doc_id"],
                                             "title": ps[i]["title"], "page": ps[i]["page"], "text": ps[i]["text"]}
                                            for i in picked]}
            # After new documents are added the best passages can change: then the claim gets a further task
            # for the new set (earlier answers are kept); an unchanged set is not asked again.
            tid = f"verify_set:{vc['vca_claim_id']}"
            ids = sorted(p["passage_id"] for p in payload["passages"])
            earlier = cx.execute("SELECT task_id, payload_json FROM tasks WHERE +kind='verify_set' AND (task_id=? OR "
                                 "(task_id >= ? AND task_id < ?)) AND task_id NOT LIKE '%:audit:%'",
                                 (tid, *id_range(tid + ":"))).fetchall()
            sets: dict[str, list[str]] = {}
            for r in earlier:  # 0.11: a set split by AI setting is one set (its cloud part and its `:local` part)
                b = r["task_id"][:-6] if r["task_id"].endswith(":local") else r["task_id"]
                sets.setdefault(b, []).extend(x["passage_id"] for x in json.loads(r["payload_json"])["passages"])
            if any(sorted(v) == ids for v in sets.values()):
                continue
            if earlier:
                tid = f"{tid}:set:{_h(*ids)}"
            # 0.11: split like a check's round: what Claude may read, what only a local AI may read; passages of
            # documents marked No AI are left out (the SDG pack has no person's judgement of a single passage)
            lv = access.levels(cx, [p["doc_id"] for p in payload["passages"]], provider=access.labels_provider(cx))
            total = len(payload["passages"])
            for suffix, keep in (("", "cloud"), (":local", "local")):
                ps = [p for p in payload["passages"] if lv.get(p["doc_id"]) == keep]
                if not ps:
                    continue
                part = {**payload, "passages": ps, **({"read_elsewhere": total - len(ps)} if len(ps) < total else {})}
                made += _insert_task(cx, tid + suffix, "verify_set", model, part)
            no_ai += sum(1 for p in payload["passages"] if lv.get(p["doc_id"]) == "none")
    return {"tasks": made, "vca_claims_without_sources": missing, **({"passages_no_ai": no_ai} if no_ai else {})}


def make_verify_claims(ws: Workspace, model: str | None = None, sample: float = 1.0, seed: int = 0) -> int:
    """Second check of extracted claims against their own passage (for example with a different model)."""
    model = model or ws.config["models"]["verify"]
    rng = random.Random(seed)
    tdesc = targets()
    n = 0
    with ws.connect() as cx:
        rows = list(cx.execute(
            "SELECT c.*, p.text AS ptext, p.page, d.title FROM claims c JOIN passages p ON p.passage_id=c.passage_id "
            "JOIN documents d ON d.doc_id=c.doc_id WHERE c.status IN ('auto','needs_review') ORDER BY c.claim_id"))
        for c in rows:
            if rng.random() > sample:
                continue
            t = cx.execute("SELECT target FROM claim_targets WHERE claim_id=? ORDER BY target LIMIT 1", (c["claim_id"],)).fetchone()
            if not t:
                continue
            payload = {"subject_kind": "claim", "subject_id": c["claim_id"], "target": t[0],
                       "target_description": tdesc[t[0]].description, "claim": c["claim"], "passage_id": c["passage_id"],
                       "doc_id": c["doc_id"], "title": c["title"], "page": c["page"], "text": c["ptext"]}
            n += _insert_task(cx, f"verify:{c['claim_id']}:{model}", "verify", model, payload)
    return n


def make_audit_vca(ws: Workspace, model: str, sample: float = 0.1, seed: int = 0) -> int:
    """Second opinion on a sample of answered VCA checks: the same claim and passages, another model.

    Audit answers are stored under subject_kind 'vca_claim_audit', so they never change a claim's status;
    analysis.audit_summary compares them with the first answers.
    """
    rng = random.Random(seed)
    n = 0
    with ws.connect() as cx:
        rows = list(cx.execute("SELECT task_id, payload_json FROM tasks WHERE kind='verify_set' AND status='done' "
                               "AND task_id NOT LIKE '%:audit:%' ORDER BY task_id"))
        for r in rows:
            if rng.random() > sample:
                continue
            payload = json.loads(r["payload_json"])
            payload["subject_kind"] = "vca_claim_audit"
            n += _insert_task(cx, f"{r['task_id']}:audit:{model}", "verify_set", model, payload)
    return n


# ---------------------------------------------------------------------------------------------
# 0.8.1: the SDG pack through the queue (Claude Code, or `enlens queue run` with the routed models)
# ---------------------------------------------------------------------------------------------
SDG_PREPARE = ("split", "extract", "verify-vca", "verify-claims", "audit-vca")


def _alias(model: str | None) -> str | None:
    """A Claude model as the alias Claude Code takes (haiku, sonnet, opus, fable); a full API id is mapped back."""
    from .routing import ALIASES, API_IDS

    if not model:
        return None
    m = str(model).strip()
    if m in ALIASES:
        return m
    for a, full in API_IDS.items():
        if m == full:
            return a
    raise ValueError(f"For Claude Code choose haiku, sonnet, opus or fable (not {m!r}).")


def prepare_sdg(ws: Workspace, what: str, router, model: str | None = None, **opts) -> dict:
    """Make the SDG pack's tasks of `what` (as `make-tasks` does) and put them, with any of that kind still waiting,
    in the queue. The router names the model of each kind (extract on Sonnet, split and the checks on Opus); a task
    records the Claude API id of that model, so `enlens run --backend anthropic` can answer it as well.

    The audits (audit-vca: a second model on answered VCA checks; verify-claims: a second check of extracted
    claims) get the role "audit": the auditor answers them (Opus, or Fable when switched on), or `model` when given;
    that model is kept (no stepping up), so the audit stays a second model's reading.
    Returns {"tasks": new tasks, "queued": tasks of that kind now waiting in the queue, "model": ...}."""
    if what not in SDG_PREPARE:
        raise ValueError(f"Choose one of {', '.join(SDG_PREPARE)}.")
    _sync_thresholds(ws)
    kind = {"verify-vca": "verify_set" if not opts.get("pairwise") else "verify", "verify-claims": "verify",
            "audit-vca": "verify_set"}.get(what, what)
    out: dict = {"what": what, "kind": kind}
    with queueing():
        if what in ("audit-vca", "verify-claims"):
            alias = _alias(model) or router.first("audit")
            if what == "audit-vca":
                out["tasks"] = make_audit_vca(ws, alias, float(opts.get("sample") or 0.1), int(opts.get("seed") or 0))
                ids = [r[0] for r in ws.query("SELECT task_id FROM tasks WHERE kind='verify_set' AND task_id LIKE ? "
                                              "AND status != 'done'", (f"%:audit:{alias}",))]
            else:
                out["tasks"] = make_verify_claims(ws, alias, float(opts.get("sample") or 1.0), int(opts.get("seed") or 0))
                ids = [r[0] for r in ws.query("SELECT task_id FROM tasks WHERE kind='verify' AND task_id LIKE ? AND "
                                              "json_extract(payload_json, '$.subject_kind')='claim' AND status != 'done'",
                                              (f"verify:%:{alias}",))]
            with ws.connect() as cx:
                for tid in ids:
                    cx.execute("UPDATE tasks SET role='audit', forced_model=? WHERE task_id=?", (alias, tid))
                mark_queued(cx, ids)
            out["model"] = alias
        else:
            alias = _alias(model) or router.first(kind)
            mid = router.api_id(alias)
            if what == "split":
                out["tasks"] = make_split(ws, mid)
            elif what == "extract":
                out["tasks"] = make_extract(ws, mid, opts.get("docs"), only_screened=not opts.get("all_passages"),
                                            limit=opts.get("limit"), per_target=opts.get("per_target"),
                                            hydrogen_only=not opts.get("any_passage"))
            else:
                r = make_verify_vca(ws, mid, opts.get("k"), bool(opts.get("beyond_cited")), bool(opts.get("pairwise")),
                                    int(opts.get("per_doc") or 2))
                out["tasks"], out["vca_claims_without_sources"] = r["tasks"], r["vca_claims_without_sources"]
            # tasks of this kind made earlier (make-tasks) and not answered yet wait in the queue too; audits keep
            # their own role
            ids = [r[0] for r in ws.query("SELECT task_id FROM tasks WHERE kind=? AND status IN ('pending', 'retry') "
                                          "AND role IS NULL AND (? = 0 OR json_extract(payload_json, '$.subject_kind')"
                                          " = 'vca_claim')", (kind, int(what == "verify-vca")))]
            with ws.connect() as cx:
                if model:  # a model chosen for this run: kept, as an acceptance run keeps its model
                    for tid in ids:
                        cx.execute("UPDATE tasks SET forced_model=? WHERE task_id=?", (alias, tid))
                mark_queued(cx, ids)
            out["model"] = alias
    out["queued"] = int(ws.scalar("SELECT COUNT(*) FROM tasks WHERE kind=? AND COALESCE(queued, 0)=1 AND status IN "
                                  "('pending', 'retry')", (kind,)) or 0)
    return out


# ---------------------------------------------------------------------------------------------
# parsing and validation
# ---------------------------------------------------------------------------------------------
_THINK_RE = re.compile(r"<(think|thinking|reasoning)>.*?</\1>", re.S | re.I)


def parse_json(raw: Any) -> dict:
    if isinstance(raw, dict):
        return raw
    s = str(raw).strip()
    s = _THINK_RE.sub("", s).strip()  # local reasoning models may put their reasoning before the answer
    if "</think>" in s:                 # an opening tag cut off by the server
        s = s.split("</think>", 1)[1].strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    try:
        obj = json.loads(s)
    except json.JSONDecodeError:
        a, b = s.find("{"), s.rfind("}")
        if a < 0 or b <= a:
            raise ValueError("no JSON object in the response")
        obj = json.loads(s[a:b + 1])
    if not isinstance(obj, dict):
        raise ValueError("the response must be a JSON object")
    return obj


def _errs(e: ValidationError) -> list[str]:
    return [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]


LOCAL_ROUTE = "local model server"   # routing.ROUTE_NAMES of a model on this computer (Ollama, LM Studio…)


def is_local_route(route: str | None) -> bool:
    """I6: an answer of a model on this computer, asked now or kept from before ("local model server (kept answer)")."""
    return (route or "").startswith(LOCAL_ROUTE)
SUGGESTING_KINDS = ("check", "reread")  # the kinds whose answer judges excerpts of a check (`point` keeps its own)


def mark_suggestions(cx, t, payload: dict, route: str | None) -> None:
    """I6, suggestions only: the judgements a local model on this computer stored for a check's excerpts are its
    suggestions (`verifications.suggestion_json`): they wait for the person's judgement and set no status
    (verdicts.effective). Read again by another model (Claude, a stronger cloud model) they are its judgements again.
    Only rows of hypothesis checks; the SDG pack's VCA claims keep their own rules."""
    from .verdicts import PERSON

    if t["kind"] not in SUGGESTING_KINDS or payload.get("subject_kind") != "user_claim":
        return
    ids = [p["passage_id"] for p in payload.get("passages") or []]
    if not ids:
        return
    sug = json.dumps({"by": "local", "form": "check"}) if is_local_route(route) else None
    q = ",".join("?" * len(ids))
    cx.execute(f"UPDATE verifications SET suggestion_json=? WHERE subject_kind='user_claim' AND subject_id=? AND "
               f"passage_id IN ({q}) AND COALESCE(model, '') != ?", [sug, payload["subject_id"], *ids, PERSON])


def ingest_result(ws: Workspace, task_id: str, raw: Any, model: str | None = None,
                  provenance: dict | None = None, route: str | None = None, helper: str | None = None,
                  claimed_at: str | None = None, problem: str | None = None, claim: str | None = None,
                  free: bool = False, cached: bool = False, as_kind: str | None = None,
                  unheld: bool = False) -> tuple[bool, list[str]]:
    """Validate and store one answer. `provenance` (0.7): the model's digest, the seed and the settings that
    produced it (`llm.provenance`), kept with the raw answer. 0.8: `route` (Claude Code, Claude API, local model
    server, file queue), the plugin's `helper` agent and when its batch was claimed, kept with it too.

    A task that was already answered and is read again by the stronger model (`again`, see routing) keeps its first
    answer when the new one is not accepted: it stays done, and the step-up is given up after the last attempt.

    0.14.3: `problem` stores an answer the model could not finish (`llm.AnswerError`: cut off, stuck, context full)
    as a rejected attempt with that problem, so it is asked again like any answer that fails the checks. The prompt
    version recorded (on the task, with the answer and with what it stores) is the one of the instructions the model
    was given: those of now (a task made before an update is answered under the new instructions), or for a task in
    the file queue, those written beside it when it was exported.

    `claim`: the answer comes from that claim of the queue, and is stored only while the claim holds the task and
    the task waits for an answer; `free`: the answer comes from outside the queue (a Claude chat), and is stored only
    while the task is neither in the queue nor held by a claim. Both are checked in the transaction that stores the
    answer, so two callers never both store one; otherwise `NotHeld` is raised and nothing is stored. `unheld` (hunt
    phase 1.5): the answer comes from a file brought back for a task no longer out in the file queue, and is stored
    only while no claim of the queue holds the task (a helper answering it now).

    I6: `as_kind` ("point"): the answer is in another kind's form than the task's (the small local model answers a check
    by pointing at sentences); it is stored, versioned and recorded as that kind. An excerpt judgement a local model on
    this computer makes is a suggestion only (`mark_suggestions`)."""
    with ws.connect() as cx:
        t = cx.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        if not t:
            return False, [f"unknown task {task_id}"]
        if as_kind:
            t = {**dict(t), "kind": as_kind}
        again = t["status"] == "done" and bool(t["again"])
        if claim is not None or free or unheld:
            _check_holder(t, again, claim, free, unheld)
        payload = json.loads(t["payload_json"])
        model = model or t["model"]
        attempt = int(t["attempts"]) + 1
        # the instructions of now; a task written to the file queue keeps those of when it was written (`export`)
        version = t["prompt_version"] if t["status"] == "exported" else (prompts.VERSIONS.get(t["kind"])
                                                                         or t["prompt_version"])
        version_before = t["prompt_version"]
        if version != version_before:
            t = {**dict(t), "prompt_version": version}  # what the store functions write with the answer
        errors: list[str] = []
        ok = False
        cx.execute("SAVEPOINT handler")  # an answer that is not accepted changes nothing that was stored before
        try:
            if problem:
                raise ValueError(problem)
            obj = parse_json(raw)
            ok, errors = _store_answer(cx, t, payload, obj, model)
            if ok:
                mark_suggestions(cx, t, payload, route or (provenance or {}).get("settings", {}).get("route"))
        except (ValueError, ValidationError) as e:
            errors = _errs(e) if isinstance(e, ValidationError) else [str(e)]
            ok = False
        except sqlite3.Error:
            raise  # a database problem (locked, disk full) is not a problem of the answer
        except Exception as e:  # an answer shaped in a way nothing expected must not stop a whole run
            errors, ok = [f"the answer could not be processed ({type(e).__name__}: {e})"], False
        if not ok:
            cx.execute("ROLLBACK TO handler")
        cx.execute("RELEASE handler")
        if ok and not problem and not as_kind:  # 0.18.1 (H4): kept by the question asked, or counted as a task avoided
            _cache_store(cx, t, payload, model, version, raw, cached)
        if again:  # a second reading by the stronger model: the first answer stays unless this one is accepted
            status = "done"
            keep_again = 0 if ok or attempt >= MAX_ATTEMPTS else 1
            # the task's version stays the one of the answer in force until the stronger model's is accepted
            cx.execute("UPDATE tasks SET status=?, attempts=?, again=?, prompt_version=? WHERE task_id=?",
                       (status, attempt, keep_again, version if ok else version_before, task_id))
        else:
            status = "done" if ok else ("failed" if attempt >= MAX_ATTEMPTS else "retry")
            cx.execute("UPDATE tasks SET status=?, attempts=?, prompt_version=? WHERE task_id=?",
                       (status, attempt, version, task_id))
        seq = cx.execute("SELECT COALESCE(MAX(attempt), 0) + 1 FROM results WHERE task_id=?", (task_id,)).fetchone()[0]
        prov = provenance or {}
        cx.execute("INSERT INTO results(task_id, attempt, kind, model, prompt_version, raw_json, valid, errors_json, "
                   "received_at, digest, seed, settings_json, route, helper, step, claimed_at, app_version) "
                   "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (task_id, seq, t["kind"], model, version,
                    raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False), int(ok), json.dumps(errors), now(),
                    prov.get("digest"), prov.get("seed"),
                    json.dumps(prov["settings"]) if prov.get("settings") else None,
                    route or (prov.get("settings") or {}).get("route"), helper, int(t["step"] or 0), claimed_at,
                    __version__))
    return ok, errors


class NotHeld(Exception):
    """An answer that is not stored because its caller does not hold the task (`ingest_result` with `claim` or
    `free`). `reason`: "answered" (it has its answer), "lapsed" (another claim holds it, or none), "queued" (it
    waits in the queue, or a claim holds it, and the caller is outside the queue)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _check_holder(t, again: bool, claim: str | None, free: bool, unheld: bool = False) -> None:
    open_ = t["status"] in ("pending", "retry") or again
    if unheld:
        from .taskqueue import _cutoff

        if t["claimed_by"] and (t["claimed_at"] or "") >= _cutoff():
            raise NotHeld("queued")
    if claim is not None:
        if t["claimed_by"] != claim:
            raise NotHeld("answered" if t["status"] == "done" and not again else "lapsed")
        if not open_:
            raise NotHeld("answered")
    if free:
        from .taskqueue import _cutoff

        if t["queued"] or (t["claimed_by"] is not None and (t["claimed_at"] or "") >= _cutoff()):
            raise NotHeld("queued")
        if not open_:
            raise NotHeld("answered")


def _store_answer(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    """Store an answer with its kind's store function. 0.13.6: an add-on's kind is checked first by ENLENS: its schema,
    then every quote against the text the kind names (`quote_from`); the store function sees only what passed."""
    kind = taskkinds.get(t["kind"])
    if kind is None or kind.store is None:
        raise ValueError(f"unknown task kind {t['kind']!r}")
    problems = taskkinds.long_quote_problems(obj, kind.quote_fields)  # 0.17.2: too long is as good as not found
    if problems:
        return False, problems
    if not kind.core:
        from .addons import kind_left_out  # hunt phase 1.5: not in a project its add-on is left out of

        why = kind_left_out(cx, kind)
        if why:
            return False, [why]
        if kind.schema is not None:
            obj = kind.schema.model_validate(obj).model_dump()
        problems = taskkinds.check_quotes(kind, payload, obj)
        if problems:
            return False, problems
        obj = taskkinds.own_words(kind, payload, obj)   # hunt phase 1.5: each quote as the passage writes it
    return kind.store(cx, t, payload, obj, model)


def _store_extract(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    out = ExtractOut.model_validate(obj)
    text = payload["text"]
    base = cx.execute("SELECT start, page FROM passages WHERE passage_id=?", (payload["passage_id"],)).fetchone()
    p_page = base["page"] if base else payload.get("page")
    thr = _meta_float(cx, "accept_confidence", 0.8)
    # claims a reviewer decided on: a new answer must not silently undo the decision (see _keep_reviews)
    reviewed = {r["claim_id"]: dict(r) for r in cx.execute(
        "SELECT claim_id, claim, status, status_reason, segment, horizon FROM claims WHERE task_id=? "
        "AND status IN ('accepted', 'changed', 'rejected')", (t["task_id"],))}
    for cid in reviewed:
        reviewed[cid]["targets"] = [tuple(r) for r in cx.execute(
            "SELECT target, direction, influence FROM claim_targets WHERE claim_id=?", (cid,))]
    # replace anything stored from an earlier attempt of this task
    old = [r[0] for r in cx.execute("SELECT claim_id FROM claims WHERE task_id=?", (t["task_id"],))]
    for cid in old:
        for tbl in ("claim_targets", "evidence"):
            cx.execute(f"DELETE FROM {tbl} WHERE claim_id=?", (cid,))
    cx.execute("DELETE FROM claims WHERE task_id=?", (t["task_id"],))
    # interactions of this task are stored as '<task_id>#<n>'; compare the prefix exactly (LIKE would also match
    # 'extract:d…:1000' for 'extract:d…:100', and treats '_' in ids as a wildcard)
    prefix = t["task_id"] + "#"
    cx.execute("DELETE FROM interactions WHERE kind='stated' AND substr(claim_id, 1, ?) = ?", (len(prefix), prefix))
    errors: list[str] = []
    stored = 0
    for i, raw_claim in enumerate(out.claims):
        try:
            c = ImpactClaimOut.model_validate(raw_claim)
        except ValidationError as e:
            errors += [f"claims[{i}].{m}" for m in _errs(e)]
            continue
        found = []
        for ev in c.evidence:
            hit = find_quote(text, ev.quote)
            if hit:
                found.append((ev, hit))
            else:
                errors.append(f"claims[{i}]: quote not found in the passage: {ev.quote[:80]!r}"
                              f"{partial_word_hint(text, ev.quote)}")
        if not any(ev.field == "claim" for ev, _ in found):
            errors.append(f"claims[{i}]: no 'claim' quote was found in the passage; claim dropped")
            continue
        cid = f"c{_h(t['task_id'], str(i))}"
        status = "auto" if c.confidence >= thr else "needs_review"
        reason = "" if status == "auto" else f"confidence {c.confidence:.2f} below {thr:.2f}"
        cx.execute("INSERT INTO claims VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (cid, t["task_id"], payload["doc_id"], payload["passage_id"], c.claim, c.activity, c.segment, c.place,
                    json.dumps(c.countries, ensure_ascii=False), c.scale, c.side, c.horizon, c.condition, c.policy_lever,
                    c.confidence, model, t["prompt_version"], status, reason))
        for te in c.targets:
            cx.execute("INSERT OR REPLACE INTO claim_targets VALUES (?,?,?,?)", (cid, te.target, te.direction, te.influence))
        for ev, (s, e, kind) in found:
            ds, de = doc_span(cx, payload["passage_id"], text, s, e, missing=0)
            cx.execute("INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?)",
                       (cid, ev.field, text[s:e], payload["doc_id"], ds, de, p_page, kind))
        stored += 1
    for j, raw_i in enumerate(out.interactions):
        try:
            it = InteractionOut.model_validate(raw_i)
        except ValidationError as e:
            errors += [f"interactions[{j}].{m}" for m in _errs(e)]
            continue
        hit = find_quote(text, it.quote)
        if not hit:
            errors.append(f"interactions[{j}]: quote not found in the passage")
            continue
        s, e, _k = hit
        ds, de = doc_span(cx, payload["passage_id"], text, s, e, missing=0)
        cx.execute("INSERT OR REPLACE INTO interactions VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (f"i{_h(t['task_id'], str(j))}", f"{t['task_id']}#{j}", payload["doc_id"], it.from_target, it.to_target,
                    it.score, text[s:e], ds, de, p_page, "stated"))
    ok = stored > 0 or not out.claims  # an empty answer is valid; all claims failing is not
    if ok and reviewed:
        _keep_reviews(cx, reviewed)
    return ok, errors


def _keep_reviews(cx, reviewed: dict[str, dict]) -> None:
    """After a task is answered again: a claim with the same id and the same text keeps the reviewer's decision
    (and correction); a reviewed claim that changed or disappeared has its review marked superseded, so it comes
    back to the review queue and is not exported as gold."""
    for cid, r in reviewed.items():
        now_row = cx.execute("SELECT claim FROM claims WHERE claim_id=?", (cid,)).fetchone()
        if now_row and " ".join(now_row[0].split()) == " ".join((r["claim"] or "").split()):
            cx.execute("UPDATE claims SET status=?, status_reason=?, segment=?, horizon=? WHERE claim_id=?",
                       (r["status"], r["status_reason"], r["segment"], r["horizon"], cid))
            if r["status"] == "changed":
                cx.execute("DELETE FROM claim_targets WHERE claim_id=?", (cid,))
                cx.executemany("INSERT INTO claim_targets VALUES (?,?,?,?)", [(cid, *x) for x in r["targets"]])
        else:
            cx.execute("UPDATE reviews SET field='superseded' WHERE item_kind='claim' AND item_id=?", (cid,))


def _store_split(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    out = SplitOut.model_validate(obj)
    just = payload["justification"]
    errors = []
    rows = []
    for i, c in enumerate(out.claims):
        if not find_quote(just, c.quote):
            errors.append(f"claims[{i}]: quote not found in the justification: {c.quote[:80]!r}"
                          f"{partial_word_hint(just, c.quote)}")
            continue
        rows.append((f"{payload['target']}#{i + 1}", payload["target"], i + 1, c.text, c.quote, c.segment, c.direction,
                     c.place, c.horizon, c.condition, model, t["prompt_version"]))
    if not rows:
        return False, errors or ["no usable claims"]
    if errors:
        return False, errors  # partial splits distort the evaluation; ask again
    # VCA claim ids are positions ('6.4#1'): when a new split puts another claim at a position, the grades of the
    # old claim must not be read as grades of the new one
    new_text = {r[0]: r[3] for r in rows}
    for cid, text in cx.execute("SELECT vca_claim_id, text FROM vca_claims WHERE target=?", (payload["target"],)).fetchall():
        if new_text.get(cid) != text:
            _forget_vca_claim(cx, cid)
    cx.execute("DELETE FROM vca_claims WHERE target=?", (payload["target"],))
    cx.executemany("INSERT INTO vca_claims VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    return True, []


def _forget_vca_claim(cx, cid: str) -> None:
    cx.execute("DELETE FROM verifications WHERE subject_kind IN ('vca_claim', 'vca_claim_audit') AND subject_id=?", (cid,))
    cx.execute("UPDATE reviews SET field='superseded' WHERE item_kind='vca_claim' AND item_id=?", (cid,))
    for prefix in (f"verify_set:{cid}:", f"verify:{cid}:"):
        for tbl in ("results", "tasks"):
            cx.execute(f"DELETE FROM {tbl} WHERE substr(task_id, 1, ?) = ?", (len(prefix), prefix))
    for tbl in ("results", "tasks"):
        cx.execute(f"DELETE FROM {tbl} WHERE task_id = ?", (f"verify_set:{cid}",))


def _store_verify(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    v = VerifyOut.model_validate(obj)
    text = payload["text"]
    s = e = None
    quote = None
    if v.verdict != "not_enough_info":
        if not v.quote:
            return False, [f"verdict {v.verdict} needs a quote from the passage"]
        short = grade_quote_problem(v.quote)
        if short:
            return False, [short]
        hit = find_quote(text, v.quote)
        if not hit:
            return False, [f"quote not found in the passage: {v.quote[:80]!r}{partial_word_hint(text, v.quote)}"]
        s, e = doc_span(cx, payload["passage_id"], text, hit[0], hit[1], missing=0, anchor=payload.get("anchor"))
        quote = text[hit[0]:hit[1]]
    vid = f"v{_h(t['task_id'])}"
    cx.execute("INSERT OR REPLACE INTO verifications(ver_id, subject_kind, subject_id, passage_id, doc_id, verdict, confidence, quote, start, end, page, model, prompt_version, scope_note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               (vid, payload["subject_kind"], payload["subject_id"], payload["passage_id"], payload["doc_id"], v.verdict,
                v.confidence, quote, s, e, payload.get("page"), model, t["prompt_version"], None))
    if payload["subject_kind"] == "claim":
        thr = _meta_float(cx, "support_confidence", 0.6)
        if not (v.verdict == "supports" and v.confidence >= thr):
            cx.execute("UPDATE claims SET status='needs_review', status_reason=? WHERE claim_id=? AND status IN ('auto','needs_review')",
                       (f"second check ({model}): {v.verdict} {v.confidence:.2f}", payload["subject_id"]))
    return True, []


def _graded_passages(v, passages: list[dict]) -> tuple[dict[int, tuple], list[str]]:
    """The grades of a set answer by passage number, each with its quote found in that passage; or the problems."""
    errors: list[str] = []
    graded: dict[int, tuple] = {}
    for j, ev in enumerate(v.evidence):
        if ev.passage > len(passages):
            errors.append(f"evidence[{j}]: there is no passage P{ev.passage} (P1 to P{len(passages)} were shown)")
            continue
        p = passages[ev.passage - 1]
        short = grade_quote_problem(ev.quote)  # 0.14.3: a judgement's quote must show it (a few words at least)
        if short:
            errors.append(f"evidence[{j}]: {short}")
            continue
        hit = find_quote(p["text"], ev.quote)
        if not hit:
            errors.append(f"evidence[{j}]: quote not found in passage P{ev.passage}: {ev.quote[:80]!r}"
                          f"{partial_word_hint(p['text'], ev.quote)}")
            continue
        if ev.passage in graded:
            errors.append(f"evidence[{j}]: passage P{ev.passage} is listed twice; give one grade per passage")
            continue
        ref = getattr(ev, "refers_to", None)
        if ref:
            from .references import locate_reference

            if not locate_reference(p, ref):
                errors.append(f"evidence[{j}]: refers_to not found in passage P{ev.passage} or the text before it: "
                              f"{ref[:80]!r}")
                continue
        graded[ev.passage] = (ev, hit)
    return graded, errors


def _refers(cx, p: dict, ev) -> tuple:
    """(refers_to, start, end, where) in document offsets, for a grade that names what its quote refers to."""
    ref = getattr(ev, "refers_to", None)
    if not ref:
        return (None, None, None, None)
    from .references import locate_reference

    got = locate_reference(p, ref)
    if not got:
        return (None, None, None, None)
    text, a, b, where = got
    if where == "excerpt":
        s, e = doc_span(cx, p["passage_id"], p["text"], a, b, anchor=p.get("anchor"))
        return (text, s, e, where)
    base = p.get("context_start")
    return (text, base + a if base is not None else None, base + b if base is not None else None, where)


def capped(verdict: str, scope_note: str | None) -> str:
    """check-v3's rule: an excerpt about another group or setting than the claim's supports it at most partly."""
    return "partially_supports" if scope_note and verdict == "supports" else verdict


_NOT_GRADED = ("not_enough_info", None, None, None, None, None)


def _graded_row(cx, p: dict, graded: tuple, missing: int | None = None) -> tuple:
    """(verdict, confidence, quote, start, end, scope_note) of a graded excerpt, as the three paths that store a
    grade (a set of excerpts, one read again, a second opinion) keep it. `missing`: see doc_span."""
    ev, hit = graded
    note = getattr(ev, "scope_note", None)  # a set's grades carry none
    return (capped(ev.verdict, note), ev.confidence, p["text"][hit[0]:hit[1]],
            *doc_span(cx, p["passage_id"], p["text"], hit[0], hit[1], missing=missing, anchor=p.get("anchor")), note)


def _history_entry(b, at: str | None = None, why: str | None = None) -> dict:
    """The AI's earlier grade of an excerpt (a row of `verifications`) as one entry of `ai_history_json`."""
    e = {"verdict": b["verdict"], "confidence": b["confidence"], "quote": b["quote"], "scope_note": b["scope_note"],
         "model": b["model"], "prompt_version": b["prompt_version"], "at": at, "replaced_at": now()}
    try:
        sug = b["suggestion_json"]
    except (KeyError, IndexError):
        sug = None
    if sug:   # I6: that reading was a local model's suggestion: it never counted, nor does it as a first reading
        e["suggestion"] = sug
    if why is not None:
        e["why"] = why
    return e


def _store_verify_set(cx, t, payload, obj, model, schema=VerifySetOut) -> tuple[bool, list[str]]:
    v = schema.model_validate(obj)
    passages = payload["passages"]
    graded, errors = _graded_passages(v, passages)
    if errors:
        return False, errors
    # answered before (a second reading by the stronger model, 0.8; or queued again under a new prompt by `refresh`,
    # 0.11.1): a person's own judgement stays and the AI's earlier one joins its history
    why = "stepped up" if t["status"] == "done" else "answered again"
    for n, p in enumerate(passages, 1):
        vid = f"v{_h(t['task_id'], p['passage_id'])}"
        before = cx.execute("SELECT * FROM verifications WHERE ver_id=?", (vid,)).fetchone()
        ref = (None, None, None, None)
        if n in graded:
            row = _graded_row(cx, p, graded[n], missing=0)
            ref = _refers(cx, p, graded[n][0])
        else:
            row = _NOT_GRADED
        note = row[5]
        cx.execute("INSERT OR REPLACE INTO verifications(ver_id, subject_kind, subject_id, passage_id, doc_id, verdict, "
                   "confidence, quote, start, end, page, model, prompt_version, scope_note, refers_to, refers_start, "
                   "refers_end, refers_where) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (vid, payload["subject_kind"], payload["subject_id"],
                    p["passage_id"], p["doc_id"], *row[:5], p.get("page"), model, t["prompt_version"],
                    note, *ref))
        if before is not None:
            _keep_person_and_history(cx, vid, before, why)
    return True, []


def _keep_person_and_history(cx, vid: str, before, why: str) -> None:
    """After an excerpt's judgement is stored again (a stronger model read it): a person's own judgement stays, and
    the AI's earlier judgement joins its history (shown on the result, as for an excerpt read again)."""
    from .verdicts import PERSON

    b = dict(before)
    hist = json.loads(b.get("ai_history_json") or "[]")
    if b.get("model") != PERSON:  # 0.19.12: a row that waited for a person is no earlier reading by the AI
        hist.append(_history_entry(b, why=why))
    cx.execute("UPDATE verifications SET user_verdict=?, user_note=?, user_at=?, user_quote=?, user_start=?, user_end=?, "
               "user_by=?, ai_history_json=?, reread_json=? WHERE ver_id=?",
               (b.get("user_verdict"), b.get("user_note"), b.get("user_at"), b.get("user_quote"), b.get("user_start"),
                b.get("user_end"), b.get("user_by"), json.dumps(hist, ensure_ascii=False), b.get("reread_json"), vid))


def _store_reread(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    """One excerpt read again: its new grade replaces the AI's, the earlier ones are kept in ai_history_json.
    A person's own judgement (user_*) is not touched, so it still counts."""
    v = CheckOut.model_validate(obj)
    p = payload["passages"][0]
    graded, errors = _graded_passages(v, payload["passages"])
    if errors:
        return False, errors
    ref = (None, None, None, None)
    if 1 in graded:
        row = _graded_row(cx, p, graded[1])
        ref = _refers(cx, p, graded[1][0])
    else:
        row = _NOT_GRADED
    old = cx.execute("SELECT * FROM verifications WHERE subject_kind=? AND subject_id=? AND passage_id=?",
                     (payload["subject_kind"], payload["subject_id"], p["passage_id"])).fetchone()
    info = json.dumps({"hint": payload.get("reader_note"), "rationale": (v.rationale or "").strip() or None,
                       "model": model, "at": now()}, ensure_ascii=False)
    history = []
    if old is not None:
        history = json.loads(old["ai_history_json"] or "[]")
        history.append(_history_entry(old, at=payload.get("previous_at")))
        cx.execute("UPDATE verifications SET verdict=?, confidence=?, quote=?, start=?, end=?, scope_note=?, model=?, "
                   "prompt_version=?, ai_history_json=?, reread_json=?, refers_to=?, refers_start=?, refers_end=?, "
                   "refers_where=? WHERE ver_id=?",
                   (*row[:5], row[5], model, t["prompt_version"], json.dumps(history, ensure_ascii=False), info,
                    *ref, old["ver_id"]))
    else:
        cx.execute("INSERT INTO verifications(ver_id, subject_kind, subject_id, passage_id, doc_id, verdict, confidence, "
                   "quote, start, end, page, model, prompt_version, scope_note, ai_history_json, reread_json) "
                   "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (f"v{_h(t['task_id'], p['passage_id'])}", payload["subject_kind"], payload["subject_id"],
                    p["passage_id"], p["doc_id"], *row[:5], p.get("page"), model, t["prompt_version"], row[5], "[]",
                    info))
    return True, []


def _store_expand(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    out = ExpandOut.model_validate(obj)
    if not out.terms:
        return False, ["give at least one search term"]
    if payload.get("concept"):  # 0.7: other wordings of a concept (F3), kept for the concept card
        cx.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (f"concept_wordings:{payload['concept']}",
                                                               json.dumps(out.terms, ensure_ascii=False)))
        return True, []
    cx.execute("UPDATE user_claims SET terms_json=? WHERE claim_id=?", (json.dumps(out.terms, ensure_ascii=False), payload["claim_id"]))
    return True, []


def _store_decompose(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    out = DecomposeOut.model_validate(obj)
    parts, seen = [], set()
    for p in out.parts:
        key = normalise(p.text).strip(" .")
        if key and key not in seen:
            seen.add(key)
            parts.append({"text": " ".join(p.text.split()), "role": p.role})
    if not parts:
        return False, ["give at least one part"]
    cx.execute("UPDATE hypotheses SET parts_json=?, decomposed=? WHERE hyp_id=?",
               (json.dumps(parts, ensure_ascii=False), int(len(parts) > 1), payload["hyp_id"]))
    return True, []


def _store_second(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    """A second model's grades of the excerpts a check already read: kept apart (table second_opinions), so they
    never change an answer; the app shows where the two models disagree."""
    v = CheckOut.model_validate(obj)
    passages = payload["passages"]
    graded, errors = _graded_passages(v, passages)
    if errors:
        return False, errors
    second = payload.get("second_model") or model
    for n, p in enumerate(passages, 1):
        row = _graded_row(cx, p, graded[n]) if n in graded else _NOT_GRADED
        cx.execute("INSERT OR REPLACE INTO second_opinions(subject_id, passage_id, model, verdict, confidence, quote, "
                   "start, end, scope_note, at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (payload["subject_id"], p["passage_id"], second, *row, now()))
    return True, []


PART_SUFFIXES = (":local", ":person")  # the parts of a check's round that other readers answer (0.11)


def round_base(task_id: str) -> str:
    """The round's main task id: `check:<id>:local` and `…:person` belong to the round `check:<id>`."""
    for suf in PART_SUFFIXES:
        if task_id.endswith(suf):
            return task_id[: -len(suf)]
    return task_id


def id_range(prefix: str) -> tuple[str, str]:
    """The bounds of the task ids that start with `prefix`, for `task_id >= ? AND task_id < ?`: the prefix, and the
    prefix with its last character one higher (`check:<id>:` → `check:<id>;`). A range on the primary key finds them
    directly; `LIKE 'prefix%'` cannot use the key (SQLite's LIKE ignores case), so it read every task of the kind.
    Put a `+` before a `kind=` beside it (`+kind='check'`), or SQLite takes the index on the kind instead."""
    return prefix, prefix[:-1] + chr(ord(prefix[-1]) + 1)


def check_task_ids_sql(claim_id: str) -> tuple[str, list[str]]:
    """The condition (and its arguments) for every task of one claim's check: `check:<claim>` and its further rounds
    and parts (`check:<claim>:r2`, `…:local`, `…:person`), as a lookup and a range on the primary key."""
    lo, hi = id_range(f"check:{claim_id}:")
    return "(task_id=? OR (task_id >= ? AND task_id < ?))", [f"check:{claim_id}", lo, hi]


def _store_check(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    ok, errors = _store_verify_set(cx, t, payload, obj, model, schema=CheckOut)
    if ok and t["task_id"] == round_base(t["task_id"]):
        # the claim's summary and model are the main part's (0.11.1): a `:local` part answered after it (its note
        # may paraphrase a restricted document) must not replace them, since the summary is shown to a Claude chat
        cx.execute("UPDATE user_claims SET rationale=?, model=? WHERE claim_id=?",
                   ((obj.get("rationale") if isinstance(obj, dict) else None), model, payload["subject_id"]))
    return ok, errors


def _store_label(cx, t, payload, obj, model):
    from .profile import store_labels

    return store_labels(cx, t, payload, obj, model)


def _store_link(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    """How two (or more) terms relate (link-v2, D1's last part: also needs, shapes and clashes with): each quote must
    come from the passages shown for its term. Stored from the smaller term id, the relation turned round with it (as
    the text patterns and a person's links are), as the AI's proposal (source `model`): a person accepts, changes or
    rejects it on the Concepts page."""
    from .schema import LinkOut
    from .terms import _INVERSE as inverse

    out = LinkOut.model_validate(obj)
    terms = {x["n"]: x for x in payload["terms"]}
    errors, rows = [], []
    for i, r in enumerate(out.relations):
        if r.a not in terms or r.b not in terms or r.a == r.b:
            errors.append(f"relations[{i}]: a and b must be two different term numbers shown (1 to {len(terms)})")
            continue
        # hunt phase 1.5: each quote as its passage holds it (the match ignores case, quote marks and the like), not as
        # the AI wrote it: the Concepts page shows the words the document holds, as every other stored quote does
        qa = next((sn["text"][h[0]:h[1]] for sn in terms[r.a]["snippets"] if (h := find_quote(sn["text"], r.quote_a))), None)
        qb = next((sn["text"][h[0]:h[1]] for sn in terms[r.b]["snippets"] if (h := find_quote(sn["text"], r.quote_b))), None)

        if not qa:
            errors.append(f"relations[{i}]: quote_a not found in the passages of term {r.a}: {r.quote_a[:80]!r}")
        if not qb:
            errors.append(f"relations[{i}]: quote_b not found in the passages of term {r.b}: {r.quote_b[:80]!r}")
        if not (qa and qb):
            continue
        a, b = terms[r.a]["term_id"], terms[r.b]["term_id"]
        rel, qa_t, qb_t = r.relation, qa, qb
        if a > b:
            a, b, rel, qa_t, qb_t = b, a, inverse.get(rel, rel), qb_t, qa_t
        rows.append((a, b, rel, "model", r.confidence, qa_t, qb_t, model, now()))
    if errors:
        return False, errors
    cx.executemany("INSERT OR REPLACE INTO concept_links VALUES (?,?,?,?,?,?,?,?,?)", rows)
    return True, []


def _store_theme(cx, t, payload, obj, model):
    from .themes import store_theme

    return store_theme(cx, t, payload, obj, model)


def _store_resolve(cx, t, payload, obj, model):
    from .references import store_resolve

    return store_resolve(cx, t, payload, obj, model)


def _store_point(cx, t, payload, obj, model) -> tuple[bool, list[str]]:
    """I6: the small local model's answer to a check in the `point` form (pointing.py): for each excerpt it marked, the
    sentence ENLENS cuts from the excerpt as its quote; no judgement (verdict not_enough_info) for any excerpt. Every
    excerpt is kept as a suggestion (`suggestion_json`: the form, its rank in the model's reading order), so all of them
    wait for the person's judgement. A person's own judgement stays, as for any answer."""
    from .pointing import marks, reading_order

    if not isinstance(obj, dict) or not isinstance(obj.get("marks"), list):
        return False, ['give "marks": a list of {"p": passage number, "s": sentence number}']
    passages = payload["passages"]
    got = marks(obj, payload)
    by = {m["passage"]: m for m in got}
    order = {i: n for n, i in enumerate(reading_order(len(passages), got), 1)}
    why = "stepped up" if t["status"] == "done" else "answered again"
    for i, p in enumerate(passages):
        vid = f"v{_h(t['task_id'], p['passage_id'])}"
        before = cx.execute("SELECT * FROM verifications WHERE ver_id=?", (vid,)).fetchone()
        m = by.get(i)
        quote, start, end = None, None, None
        if m is not None:
            quote = m["quote"]
            start, end = doc_span(cx, p["passage_id"], p["text"], m["start"], m["end"], missing=0, anchor=p.get("anchor"))
        sug = {"by": "local", "form": "point", "rank": m["rank"] if m else None, "order": order[i]}
        cx.execute("INSERT OR REPLACE INTO verifications(ver_id, subject_kind, subject_id, passage_id, doc_id, verdict, "
                   "confidence, quote, start, end, page, model, prompt_version, suggestion_json) "
                   "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (vid, payload["subject_kind"], payload["subject_id"], p["passage_id"], p["doc_id"], "not_enough_info",
                    None, quote, start, end, p.get("page"), model, t["prompt_version"], json.dumps(sug)))
        if before is not None:
            _keep_person_and_history(cx, vid, before, why)
    if t["task_id"] == round_base(t["task_id"]):
        cx.execute("UPDATE user_claims SET rationale=NULL, model=? WHERE claim_id=?", (model, payload["subject_id"]))
    return True, []


for _kind, _store in {"extract": _store_extract, "split": _store_split, "verify": _store_verify,
                     "verify_set": _store_verify_set, "expand": _store_expand, "check": _store_check,
                     "decompose": _store_decompose, "reread": _store_reread, "second": _store_second,
                     "label": _store_label, "link": _store_link, "theme": _store_theme,
                     "resolve": _store_resolve, "point": _store_point}.items():
    taskkinds.attach(_kind, store=_store)
# 0.18.4 (K2 part 2): the AI's draft of a theory document's concepts (theorycodes.py), its offline answer and size
from . import theorycodes as _theorycodes  # noqa: E402 - after the store functions it may import


def _store_theory_codes(cx, t, payload, obj, model):
    return _theorycodes.store_ai_draft(cx, t, payload, obj, model)


taskkinds.attach("theory_codes", store=_store_theory_codes, demo=_theorycodes.demo_answer, size=_theorycodes.prompt_size)
# K2, the framework draft: the drafts of several theory documents joined into one framework (theoryframe.py)
from . import theoryframe as _theoryframe  # noqa: E402 - after the store functions it may import


def _store_theory_frame(cx, t, payload, obj, model):
    return _theoryframe.store_frame(cx, t, payload, obj, model)


taskkinds.attach("theory_frame", store=_store_theory_frame, demo=_theoryframe.demo_answer,
                 size=_theoryframe.prompt_size)
# K1 (the optional AI part): a code's definition drafted from its examples (codedefine.py)
from . import codedefine as _codedefine  # noqa: E402 - after the store functions it may import


def _store_code_definition(cx, t, payload, obj, model):
    return _codedefine.store_answer(cx, t, payload, obj, model)


taskkinds.attach("code_definition", store=_store_code_definition, demo=_codedefine.demo_answer,
                 size=_codedefine.prompt_size)
# D1 rest (the optional AI part): a group of the concept map named from passages where its concepts meet (groupnames.py)
from . import groupnames as _groupnames  # noqa: E402 - after the store functions it may import


def _store_group_name(cx, t, payload, obj, model):
    return _groupnames.store_answer(cx, t, payload, obj, model)


taskkinds.attach("group_name", store=_store_group_name, demo=_groupnames.demo_answer, size=_groupnames.prompt_size)
# 0.13.6: the store function of each kind, ENLENS's and the add-ons', from the registry
HANDLERS = taskkinds.Table("store")


# ---------------------------------------------------------------------------------------------
# running: a backend directly, or files for an outside worker
# ---------------------------------------------------------------------------------------------
def _meta_float(cx, key: str, default: float) -> float:
    row = cx.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    try:
        return float(json.loads(row[0])) if row else default
    except (TypeError, ValueError):
        return default


def _sync_thresholds(ws: Workspace) -> None:
    th = ws.config["thresholds"]
    with ws.connect() as cx:
        for key in ("accept_confidence", "support_confidence"):
            cx.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (key, json.dumps(float(th[key]))))


def pending(ws: Workspace, kind: str, limit: int | None = None, statuses=("pending", "retry"),
            free: bool = False) -> list:
    """The tasks of a kind not answered yet, in order; with `free`, only those no live claim of the queue holds (so
    a `limit` counts tasks that can be taken, not those a helper is answering)."""
    args: list = [kind, *statuses]
    q = f"SELECT * FROM tasks WHERE kind=? AND status IN ({','.join('?' * len(statuses))})"
    if free:
        from .taskqueue import _cutoff

        q += " AND (claimed_by IS NULL OR claimed_by='' OR claimed_at < ?)"
        args.append(_cutoff())
    q += " ORDER BY task_id"
    if limit and limit > 0:  # cut in SQL: every payload is not read to keep the first few
        return ws.query(q + " LIMIT ?", (*args, int(limit)))
    rows = ws.query(q, args)
    return rows[:limit] if limit else rows


def _last_errors(ws: Workspace, task_id: str) -> list[str]:
    r = ws.query("SELECT errors_json, valid FROM results WHERE task_id=? ORDER BY attempt DESC LIMIT 1", (task_id,))
    return json.loads(r[0][0]) if r and not r[0][1] else []


def render(ws: Workspace, task) -> tuple[str, str]:
    payload = json.loads(task["payload_json"])
    user = prompts.user_prompt(task["kind"], payload)
    errs = _last_errors(ws, task["task_id"]) if task["attempts"] else []
    if errs:
        user += "\n\nYOUR PREVIOUS ANSWER HAD THESE PROBLEMS. Fix them:\n- " + "\n- ".join(errs[:10])
    return prompts.system_prompt(task["kind"]), user


def model_for(t, backend, model: str | None = None) -> str:
    """The model that answers this task: the one it must keep (an acceptance run), else the backend's router (0.8,
    by kind and step), else the model given, else the one the task was made for."""
    if t["forced_model"]:
        return t["forced_model"]
    router = getattr(backend, "router", None)
    if router is not None:
        from .routing import task_kind

        m = router.call_model(task_kind(t), int(t["step"] or 0))
        if m:
            return m
    return model or t["model"]


def _step_up(ws: Workspace, t, backend, ok: bool, raw: Any) -> str | None:
    """After an answer: does the task go up to the stronger model (routing, once at most)? Returns "again" (an
    accepted answer read again: it counts meanwhile), "retry" (the last attempt goes to the stronger model) or None."""
    return step_up(ws, t, getattr(backend, "router", None), ok, raw)[0]


def step_up(ws: Workspace, t, router, ok: bool, raw: Any) -> tuple[str | None, float | None]:
    """The step-up rule, decided and written (the app's runs and the queue's answers both go through it): after an
    answer to task `t` (its row from before the answer), with `router`'s choice of a stronger model for its kind.
    An accepted answer less sure than STEP_UP_BELOW is read again ("again": step=1, again=1, its attempts start
    anew; the answer counts meanwhile); a second rejected answer leaves the last attempt to the stronger model
    ("retry": step=1). Never for a task a person forced onto a model, nor one that stepped up already. Returns (what
    was decided or None, the answer's certainty when it was worked out). The queue then lets go of the claim."""
    from .routing import STEP_UP_BELOW, certainty, task_kind

    if router is None or t["forced_model"] or int(t["step"] or 0) or not router.step_up(task_kind(t)):
        return None, None
    if ok:
        try:
            c = certainty(t["kind"], parse_json(raw))
        except ValueError:
            c = None
        if c is not None and c < STEP_UP_BELOW:
            with ws.connect() as cx:
                cx.execute("UPDATE tasks SET step=1, again=1, attempts=0 WHERE task_id=?", (t["task_id"],))
            return "again", c
        return None, c
    cur = ws.query("SELECT status, attempts FROM tasks WHERE task_id=?", (t["task_id"],))[0]
    if cur["status"] == "retry" and int(cur["attempts"]) >= MAX_ATTEMPTS - 1:
        with ws.connect() as cx:
            cx.execute("UPDATE tasks SET step=1 WHERE task_id=?", (t["task_id"],))
        return "retry", None
    return None, None


def answer_form(t, backend, model: str | None) -> str | None:
    """I6: the form a check is answered in when it is not its own: "point" when a local model on this computer whose
    tier answers by pointing (the small tier, modeladvice.answer_form) answers a check; else None."""
    if t["kind"] != "check" or _route_name(backend) != LOCAL_ROUTE:
        return None
    from .modeladvice import answer_form as form_of

    return "point" if form_of(model) == "point" else None


def run_one(ws: Workspace, task_id: str, backend, model: str | None = None) -> tuple[bool, list[str]]:
    """Answer one task now, retrying with the problems listed, up to three attempts. Backend errors (connection,
    settings, Stop) propagate; an answer the model could not finish (0.14.3: `llm.AnswerError`) is a rejected
    attempt like an answer that fails the checks. Returns (True, …) whenever an accepted answer is in force.

    0.8: with a router on the backend, the task's kind picks its model, and a hard task steps up once (see
    routing): on the Claude API at once; with local models the second readings wait for `run_stepups`, so each
    model is loaded once per run. With the Claude Code backend nothing is asked here: the task waits in the queue
    until Claude Code has answered it (`taskqueue.wait_for`); stage 2: so with Codex and Antigravity."""
    if getattr(backend, "name", "") in providers.AGENT_ROUTES:
        from .taskqueue import wait_for

        t = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))
        if t:
            access.require(backend, t[0], ws)  # a task the queue would never hand out must not be waited for
            if lent_to_local(t[0]):  # 0.18.1 (I1): a kind the AI mix gives the local model first
                from .taskqueue import wait_while_held

                # hunt phase 1.5: the local first read is a hand-out too: a kind on Hold waits for *Go on*
                wait_while_held(ws, t[0]["kind"], getattr(backend, "should_stop", None),
                                getattr(backend, "progress", None))
                local = mix_local()
                if local is not None:
                    with _mix_gate(ws, t[0], backend, local):  # 0.19.13: only once the local model is started
                        answer_locally_first(ws, task_id, local[0], local[1])
                else:
                    to_claude(ws, [task_id])
        return wait_for(ws, task_id, backend)
    errors: list[str] = []
    # 0.14.3: each phase has its own attempts (the first model's, then the stronger model's: `attempts` starts again
    # at 0 when a task steps up), so the stronger model always gets its three; the database says when a phase ends
    for _ in range(2 * MAX_ATTEMPTS + 1):
        found = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))
        if not found:
            raise KeyError(f"unknown task {task_id}")
        t = found[0]
        if t["status"] == "done" and not (t["again"] and _answers_again_now(backend)):
            return True, errors
        if t["status"] == "failed":
            break
        call = model_for(t, backend, model)
        form = answer_form(t, backend, call)   # I6: "point" for the small local model
        # a kept answer only where this backend may read the task (the guard first: a document marked No AI, or one
        # whose setting changed, is never answered from an AI's answer to the same text)
        if not t["attempts"] and t["status"] != "done" and access.require(backend, t, ws) is None \
                and not form and answer_from_cache(ws, task_id, call, _route_name(backend)):
            return True, []  # 0.18.1 (H4): the same question was answered before, and the answer fits this text
        asked = {**dict(t), "kind": form} if form else t
        system, user = render(ws, asked)
        _send(ws, t, backend, call)
        raw, problem = _complete(backend, asked, system, user, call)
        used = "baseline" if getattr(backend, "name", "") == "baseline" else call
        was_again = t["status"] == "done"
        ok, errors = ingest_result(ws, task_id, raw, model=used, provenance=_provenance(backend, used),
                                   route=_route_name(backend), problem=problem, as_kind=form)
        if form and ok:
            return True, errors   # a pointer has no certainty to step up on: the person judges every excerpt
        if was_again:
            if ok or ws.scalar("SELECT again FROM tasks WHERE task_id=?", (task_id,)) == 0:
                return True, errors  # the first answer is kept when the stronger model's does not pass
            continue
        step = _step_up(ws, t, backend, ok, raw)
        if ok and step != "again":
            return True, errors
        if ok and step == "again" and not _answers_again_now(backend):
            return True, errors  # read again later, with the other second readings of this run (run_stepups)
    else:  # never reached by the rules above; should it be, the step-up is given up and the accepted answer counts
        with ws.connect() as cx:
            cx.execute("UPDATE tasks SET again=0 WHERE task_id=? AND status='done'", (task_id,))
    if ws.scalar("SELECT status FROM tasks WHERE task_id=?", (task_id,)) == "done":
        return True, errors
    return False, errors


# ---------------------------------------------------------------------------------------------
# 0.18.1 (H4): fewer AI tasks. An accepted answer is kept by the question asked: the kind, its prompt version, the
# model and the prompt's own text (the passage, the codebook, the claim; not the task id). A task that asks the same
# question again, under another id (a check run again, a document read again by a new reader, the same text in two
# documents), is answered from it instead of a model, and the answer is checked against its own passage like any other
# (a cached answer that fails the check is not used: the model is asked). Never for a reading asked again on purpose
# (`again`, a reread, a second opinion), nor for a task forced onto a model (a model test), nor for the demo model.
# ---------------------------------------------------------------------------------------------
NO_CACHE_KINDS = frozenset({"reread", "second", "audit"})


def cache_key(kind: str, version: str | None, model: str | None, payload: dict) -> str:
    text = "\x1f".join([kind, version or "", model or "", prompts.system_prompt(kind), prompts.user_prompt(kind, payload)])
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _cacheable(t, model: str | None) -> bool:
    try:
        forced = t["forced_model"]
    except (KeyError, IndexError):
        forced = None
    return bool(model) and model != "baseline" and t["kind"] not in NO_CACHE_KINDS and not forced and not (
        t["status"] == "done" and t["again"])


def cached_answer(ws: Workspace, t, model: str | None) -> str | None:
    """The kept answer to the question task `t` asks of `model`, or None."""
    if not _cacheable(t, model):
        return None
    key = cache_key(t["kind"], prompts.VERSIONS.get(t["kind"]) or t["prompt_version"], model,
                    json.loads(t["payload_json"]))
    r = ws.query("SELECT raw_json FROM ai_cache WHERE key=?", (key,))
    return r[0][0] if r and not _unsure(t["kind"], r[0][0]) else None


def _unsure(kind: str, raw: Any) -> bool:
    """An answer a fresh run would hand to a stronger model (certainty under routing.STEP_UP_BELOW): never kept nor
    used as a kept answer, so a kept answer never stands where a stronger model would have read again."""
    from .routing import STEP_UP_BELOW, certainty

    try:
        c = certainty(kind, parse_json(raw))
    except ValueError:
        return True
    return c is not None and c < STEP_UP_BELOW


def _cache_store(cx, t, payload: dict, model: str | None, version: str | None, raw: Any, cached: bool) -> None:
    if not _cacheable(t, model) or (not cached and _unsure(t["kind"], raw)):
        return
    key = cache_key(t["kind"], version, model, payload)
    if cached:
        cx.execute("UPDATE ai_cache SET hits=hits+1 WHERE key=?", (key,))
    else:
        cx.execute("INSERT OR IGNORE INTO ai_cache(key, kind, prompt_version, model, raw_json, at) VALUES (?,?,?,?,?,?)",
                   (key, t["kind"], version, model, raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False),
                    now()))


def answer_from_cache(ws: Workspace, task_id: str, model: str | None, route: str | None = None) -> bool:
    """Answer a task from the kept answer to the same question, when there is one and it passes the checks against
    this task's own text. True when it did (the task is done); nothing changes otherwise."""
    t = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))
    if not t or t[0]["status"] not in ("pending", "retry") or int(t[0]["attempts"] or 0):
        return False
    raw = cached_answer(ws, t[0], model)
    if raw is None:
        return False
    ok, _e = ingest_result(ws, task_id, raw, model=model, provenance={"settings": {"from_cache": True}},
                           route=(route or "") + " (kept answer)" if route else "kept answer", cached=True)
    if not ok:  # a kept answer that does not fit this text: as if it had not been tried
        _forget_cache_try(ws, task_id)
    return ok


def _forget_cache_try(ws: Workspace, task_id: str) -> None:
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET status='pending', attempts=0 WHERE task_id=? AND status IN ('retry', 'failed')",
                   (task_id,))
        cx.execute("DELETE FROM results WHERE task_id=? AND valid=0 AND attempt=(SELECT MAX(attempt) FROM results "
                   "WHERE task_id=?)", (task_id, task_id))


def avoided(ws: Workspace) -> dict[str, int]:
    """The AI tasks answered from kept answers instead of a model, per kind (`enlens measure`, the validation report)."""
    try:
        return {r[0]: int(r[1]) for r in ws.query("SELECT kind, SUM(hits) FROM ai_cache GROUP BY kind HAVING SUM(hits)>0")}
    except sqlite3.Error:
        return {}


# ---------------------------------------------------------------------------------------------
# 0.18.1 (I1, I2): the AI mix. With Claude Code as the main route and a local model chosen, the kinds of task the
# chosen mix gives the local model (routing.mix_kinds) are answered by it first, here, and Claude Code's helpers leave
# them alone (taskqueue.next_tasks). An answer goes up to Claude (the queue, as a step up: the stronger model of the
# kind) when the local model is unsure (certainty under routing.STEP_UP_BELOW), when its answers fail the quote check
# three times, or when it would change a decision (an excerpt judged as contradicting); only tasks of documents Claude
# may read are in the queue at all. An accepted local answer counts meanwhile. Without a local model that answers,
# the task goes to Claude as before.
# ---------------------------------------------------------------------------------------------
_MIX_LOCAL: dict = {}
_MIX_LOCK = threading.Lock()


def mix_local(settings: dict | None = None):
    """(backend, model) of the local model the AI mix lends work to (Settings' local model for restricted documents),
    or None. Made once per choice and kept (each task would otherwise ask the model server again)."""
    from .home import load_settings, make_restricted_backend
    from .llm import BackendError

    s = settings if settings is not None else load_settings()
    key = (s.get("restricted_server"), s.get("restricted_model"), s.get("ollama_url"), s.get("openai_url"))
    with _MIX_LOCK:
        if key in _MIX_LOCAL:
            return _MIX_LOCAL[key]
    try:
        got = make_restricted_backend(s)
    except BackendError:
        got = None
    if got is not None:  # a model not there now is asked about again next time (it may be installed meanwhile)
        with _MIX_LOCK:
            _MIX_LOCAL.clear()
            _MIX_LOCAL[key] = got
    return got


@contextmanager
def _mix_gate(ws: Workspace, t, backend, local):
    """0.19.13: in a job of the app, the AI mix's share waits for the local model's own Start (the job is Claude
    Code's work too): nothing loads the model before. Too little memory free puts the job's gate back to waiting with
    the numbers (the task is not handed to Claude for that); Start it anyway answers it whatever memory is free.
    Raises "Stopped." when the job is stopped meanwhile."""
    from .llm import BackendError, MemoryShort
    from .localgate import GATE

    gate = GATE.get()
    if gate is None:
        yield  # the command line, the connector: read at once, as before
        return
    be, model = local
    n = ws.scalar("SELECT COUNT(*) FROM tasks WHERE kind=? AND status IN ('pending', 'retry') AND COALESCE(step, 0)=0 "
                  "AND forced_model IS NULL AND COALESCE(access, 'cloud')='cloud'", (t["kind"],)) or 1

    def look() -> dict:
        st = be.memory_status(model) if hasattr(be, "memory_status") else None
        mem = st if st and "need" in st else None
        return {"model": model, "memory": {k: mem[k] for k in ("need", "free", "short")} if mem else None}

    gate.mixed()
    gate.involve(waiting=int(n), noun="task", look=look, report=getattr(backend, "progress", None))
    while True:
        if not gate.wait_open():
            raise BackendError("Stopped.")
        if gate.state == "force" or not hasattr(be, "check_memory"):
            break
        try:
            be.check_memory(model)
            break
        except MemoryShort as e:
            gate.refused(e)   # waits for Start (or Start it anyway) again
    gate.involve(waiting=max(0, int(n) - 1))
    forced = gate.state == "force" and bool(getattr(be, "memory_guard", False))
    if forced:
        be.memory_guard = False   # this answer only: the model is shared by every job of the mix
    # 0.19.15: in hand, so Stop on the local side lets go of the model once it is put down (only Ollama on its real
    # connection)
    from .llm import local_urlopen

    url = getattr(be, "base_url", None) if (hasattr(be, "unload") and getattr(be, "opener", None) is local_urlopen) else None
    gate.hand(url, model)
    try:
        yield
    finally:
        gate.put_down()
        if forced:
            be.memory_guard = True


def to_claude(ws: Workspace, task_ids: Iterable[str]) -> int:
    """Tasks the AI mix lent to the local model, handed to Claude Code when no local model can answer them (it is not
    on this computer, or not installed): as a step up, so its helpers take them."""
    n = 0
    with ws.connect() as cx:
        for tid in task_ids:
            n += cx.execute("UPDATE tasks SET step=1 WHERE task_id=? AND COALESCE(step, 0)=0 AND status IN ('pending', "
                            "'retry')", (tid,)).rowcount
            mark_queued(cx, [tid])
    return n


def lent_to_local(t, settings: dict | None = None) -> bool:
    """Whether the AI mix gives task `t` to the local model first (a kind it lends, not stepped up, answered or forced
    onto a model, of documents Claude may read)."""
    from .home import load_settings
    from .routing import mix_kinds, task_kind

    if t["forced_model"] or int(t["step"] or 0) or t["status"] == "done" or (t["access"] or "cloud") != "cloud":
        return False
    return task_kind(t) in mix_kinds(settings if settings is not None else load_settings())


def answer_locally_first(ws: Workspace, task_id: str, backend, model: str) -> str | None:
    """The local model's answer to a task of the AI mix (up to three attempts), and the step up to Claude it may need.
    Returns None (the local answer stands), "again" (accepted but unsure, or it would change a decision: Claude reads
    it again, the local answer counts meanwhile) or "retry" (no answer passed: Claude answers it). A backend error
    (the model server is down, Stop) hands the task to Claude the same way, except Stop, which propagates."""
    from .llm import BackendError
    from .routing import STEP_UP_BELOW, certainty, judging_changes, task_kind

    from .taskqueue import wait_while_held

    # hunt phase 1.5: Hold keeps a kind from the local model's share too (a check's round in a job reads its mix
    # tasks here): the task waits for *Go on*, or the job's Stop
    kind = ws.scalar("SELECT kind FROM tasks WHERE task_id=?", (task_id,))
    if kind:
        wait_while_held(ws, kind, getattr(backend, "should_stop", None), getattr(backend, "progress", None))
    raw, ok = None, False
    # held while it answers, as a batch of Claude Code is: Claude Code (and a second local run) leave it alone, and an
    # answer is stored only while this claim holds the task (a mix changed meanwhile hands it to Claude Code)
    claim = "local-" + uuid.uuid4().hex[:12]
    from .taskqueue import _cutoff

    with ws.connect() as cx:
        got = cx.execute("UPDATE tasks SET claimed_by=?, claimed_at=? WHERE task_id=? AND status IN ('pending', 'retry') "
                         "AND (claimed_by IS NULL OR claimed_by='' OR claimed_at < ?)",
                         (claim, now(), task_id, _cutoff())).rowcount
    if not got:
        return None  # answered, or held by Claude Code or another local run
    try:
        t0 = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))[0]
        form = answer_form(t0, backend, model)   # I6: the small tier answers a check by pointing, here too
        kept = cached_answer(ws, t0, model) if not t0["attempts"] and not form else None
        if kept is not None:
            ok, _e = ingest_result(ws, task_id, kept, model=model, provenance={"settings": {"from_cache": True}},
                                   route=f"{_route_name(backend)} (kept answer)", claim=claim, cached=True)
            raw = kept if ok else None  # 0.18.1 (H4): answered before by this model; it steps up as it would then
            if not ok:  # a kept answer that does not fit this text: as if it had not been tried
                _forget_cache_try(ws, task_id)
        for _ in range(0 if ok else MAX_ATTEMPTS):
            t = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))[0]
            if t["status"] in ("done", "failed") or t["claimed_by"] != claim:
                break
            asked = {**dict(t), "kind": form} if form else t
            system, user = render(ws, asked)
            _send(ws, t, backend, model)
            raw, problem = _complete(backend, asked, system, user, model)
            ok, _e = ingest_result(ws, task_id, raw, model=model, provenance=_provenance(backend, model),
                                   route=_route_name(backend), problem=problem, claim=claim, as_kind=form)
            if ok:
                break
    except NotHeld:
        return None  # handed to Claude Code meanwhile: its answer counts
    except BackendError as e:
        if str(e).startswith("Stopped"):
            _unclaim(ws, task_id, claim)
            raise
        ok = False
    except BaseException:
        _unclaim(ws, task_id, claim)  # any other failure (a locked database, a bad task) gives the task back too
        raise
    _unclaim(ws, task_id, claim)
    t = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))[0]
    how = None
    if ok:
        try:
            obj = parse_json(raw)
        except ValueError:
            obj = None
        c = certainty(t["kind"], obj)
        if (c is not None and c < STEP_UP_BELOW) or judging_changes(task_kind(t), obj):
            how = "again"
        elif t["kind"] == "check" and is_local_route(_route_name(backend)):
            # I6: a local model's judgements of excerpts are suggestions only, so a check of documents Claude may read
            # always goes up to Claude, who reads it again; the local reading stays a suggestion meanwhile (and in the
            # excerpt's history once Claude has read it)
            how = "again"
    elif t["status"] != "done":
        how = "retry"
    if how:
        with ws.connect() as cx:
            if how == "again":
                cx.execute("UPDATE tasks SET step=1, again=1, attempts=0 WHERE task_id=?", (task_id,))
            else:
                cx.execute("UPDATE tasks SET step=1, status='pending', attempts=0 WHERE task_id=?", (task_id,))
            mark_queued(cx, [task_id])
    return how


def _unclaim(ws: Workspace, task_id: str, claim: str) -> None:
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET claimed_by=NULL, claimed_at=NULL WHERE task_id=? AND claimed_by=?", (task_id, claim))


def answer_mix_waiting(ws: Workspace, backend=None, model: str | None = None, task_ids: Iterable[str] | None = None,
                       should_stop=None, progress=None) -> dict:
    """Answer, with the local model, the tasks of the AI mix that wait for it (made by a check by queue, a profile or
    themes while Claude Code works, or left when the app closed). `task_ids` limits it to these tasks."""
    from .home import load_settings
    from .routing import mix_kinds

    from .taskqueue import order

    s = load_settings()
    # hunt phase 1.5: a kind on Hold is handed to no one, the local model's share included (*Go on* releases it)
    held = set(order(ws)[1])
    kinds = sorted(k for k in mix_kinds(s) if k not in held)
    out = {"answered": 0, "to_claude": 0}
    if not kinds:
        return out
    got = (backend, model) if backend is not None else mix_local(s)
    q = (f"SELECT task_id FROM tasks WHERE kind IN ({','.join('?' * len(kinds))}) AND status IN ('pending', 'retry') "
         "AND COALESCE(step, 0)=0 AND forced_model IS NULL AND COALESCE(access, 'cloud')='cloud' "
         "AND (claimed_by IS NULL OR claimed_by='' OR claimed_at < ?) ORDER BY kind, task_id")
    # a claim that lapsed counts as none, as in answer_locally_first: a local answer cut off when the app closed
    # held its task for good otherwise (Claude Code does not take a mix task that has not stepped up)
    from .taskqueue import _cutoff

    ids = [r[0] for r in ws.query(q, [*kinds, _cutoff()])]
    if task_ids is not None:
        wanted = set(task_ids)
        ids = [i for i in ids if i in wanted]
    if got is None:  # no local model answers: Claude Code does
        out["to_claude"] = to_claude(ws, ids)
        return out
    backend, model = got
    for i, tid in enumerate(ids, 1):
        if should_stop and should_stop():
            break
        if progress:
            progress(i, len(ids))
        how = answer_locally_first(ws, tid, backend, model)
        out["to_claude" if how else "answered"] += 1
    return out


def _complete(backend, t, system: str, user: str, model: str) -> tuple[Any, str | None]:
    """Ask the backend for an answer to task `t`: (raw answer, None), or (what it wrote, the problem) when the model
    answered but could not finish (0.14.3: `llm.AnswerError`, a rejected attempt). Other backend errors propagate."""
    from .llm import AnswerError

    try:
        return backend.complete(t["kind"], system, user, model, json.loads(t["payload_json"])), None
    except AnswerError as e:
        return e.text, str(e)


def _answers_again_now(backend) -> bool:
    """Whether a second reading by the stronger model is asked at once (the Claude API) or after the run (a local
    server: the other model is loaded once, see run_stepups)."""
    router = getattr(backend, "router", None)
    return router is not None and router.route != "local"


def _route_name(backend) -> str:
    return access.route_name(backend)


def run_stepups(ws: Workspace, backend, kinds: Iterable[str] | None = None,
                should_stop=None, progress=None, queued: bool = False) -> dict:
    """Answer the second readings a run left for the stronger model (local servers: after the run, so each model
    is loaded once). Tasks waiting in the queue for Claude Code are left to it, unless `queued` (the queue is being
    answered here, see taskqueue.run_here)."""
    q = "SELECT task_id FROM tasks WHERE status='done' AND again=1" + ("" if queued else " AND COALESCE(queued, 0)=0")
    args: list = []
    if kinds:
        ks = list(kinds)
        q += f" AND kind IN ({','.join('?' * len(ks))})"
        args += ks
    ids = [r[0] for r in ws.query(q + " ORDER BY kind, task_id", args)]
    out = {"stepped_up": 0, "kept_first": 0}
    for i, tid in enumerate(ids, 1):
        if should_stop and should_stop():
            break
        if progress:
            progress(i, len(ids))
        ok = answer_again(ws, tid, backend)
        out["stepped_up" if ok else "kept_first"] += 1
    return out


def answer_again(ws: Workspace, task_id: str, backend) -> bool:
    """The stronger model's reading of an answered task (`again`): up to three attempts; the first answer stays when
    none is accepted. With the Claude Code backend: wait for it in the queue. Returns whether the new answer counts.

    A task whose documents this backend may no longer read (a setting changed since it was answered) is not read
    again: the first answer stays, and the request is given up, so it does not wait for a reading no one here may
    give (a person can ask again on a route that may read it)."""
    with ws.connect() as cx:
        lv = access.recheck(cx, task_id, budget=False, provider=access.provider_of(backend))
        if lv is not None and lv not in access.backend_levels(backend):
            cx.execute("UPDATE tasks SET again=0, step=0, claimed_by=NULL, claimed_at=NULL WHERE task_id=? AND "
                       "status='done' AND again=1", (task_id,))
            return False
    if getattr(backend, "name", "") in providers.AGENT_ROUTES:
        from .taskqueue import wait_for

        access.require(backend, ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))[0], ws)
        wait_for(ws, task_id, backend)
        return int(ws.scalar("SELECT step FROM tasks WHERE task_id=?", (task_id,)) or 0) == 1 and \
            bool(ws.scalar("SELECT valid FROM results WHERE task_id=? ORDER BY attempt DESC LIMIT 1", (task_id,)))
    t = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))[0]
    for _ in range(MAX_ATTEMPTS):
        if not (t["status"] == "done" and t["again"]):
            return False
        system, user = render(ws, t)
        call = model_for(t, backend)
        _send(ws, t, backend, call)
        raw, problem = _complete(backend, t, system, user, call)
        ok, _e = ingest_result(ws, task_id, raw, model=call, provenance=_provenance(backend, call),
                               route=_route_name(backend), problem=problem)
        if ok:
            return True
        t = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))[0]
    return False


def ask_stronger(ws: Workspace, task_id: str) -> dict:
    """A person asks for a stronger model on an answered task ("Ask a stronger model"): it is read again once by
    the model the task steps up to. Raises ValueError when it already was, or has no answer yet."""
    t = ws.query("SELECT * FROM tasks WHERE task_id=?", (task_id,))
    if not t:
        raise KeyError(task_id)
    t = t[0]
    if t["status"] != "done":
        raise ValueError("This has no answer yet to read again.")
    if int(t["step"] or 0):
        raise ValueError("A stronger model has already read this; a task steps up once at most.")
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET step=1, again=1, attempts=0, claimed_by=NULL WHERE task_id=?", (task_id,))
        # its documents' settings of now, not of when it was answered: a document restricted since keeps it from
        # Claude (and out of the queue)
        access.relabel(cx, [task_id])
        if queue_mode():
            mark_queued(cx, [task_id])
    return {"task_id": task_id, "kind": t["kind"]}


def _provenance(backend, model: str) -> dict:
    from .llm import provenance

    try:
        return provenance(backend, model)
    except Exception:  # never lose an answer over a missing detail
        return {}


def run(ws: Workspace, kind: str, backend, limit: int | None = None, model: str | None = None) -> dict[str, int]:
    from .taskqueue import refuse_held

    refuse_held(ws, kind)   # hunt phase 1.5: a kind the person put on Hold is asked of no model, here either
    _sync_thresholds(ws)
    stats = {"done": 0, "retry": 0, "failed": 0}
    left: set[str] = set()   # tasks this backend may not read: they wait for a model that may, or the person
    held: set[str] = set()   # tasks a helper of the queue (Claude Code) is answering now: its answer counts
    may = access.backend_levels(backend)
    prov = access.provider_of(backend)
    dflt = access.default(ws)
    # hunt phase 1 (QUEUE-6): each task is taken by this run while it is asked, as `taskqueue.run_here` and
    # `answer_locally_first` take theirs: a task a live claim of the queue holds is left to its helper (asking it here
    # too asked it twice, and the helper's answer was then refused), and the answer is stored only while this run
    # still holds the task. A task never queued (the SDG pack, acceptance runs) is free, as before.
    from .taskqueue import _cutoff

    claim = "here-" + uuid.uuid4().hex[:12]
    for _round in range(MAX_ATTEMPTS):
        # the first `limit` FREE tasks (a helper holding the first ones would leave the run with nothing to do)
        todo = [t for t in pending(ws, kind, limit, free=True) if t["task_id"] not in held]
        if not todo:
            break
        for t in todo:
            if (t["access"] or "cloud") not in may:
                left.add(t["task_id"])
                continue  # 0.11: a task of a restricted document is left for a model that may read it
            # worked out again per task: a document's cap counts what the tasks before this one sent, and a setting
            # changed since the task was labelled leaves it for a model that may read it (instead of the guard
            # stopping the run)
            with ws.connect() as cx:
                # (for the provider the tasks are labelled for, a stricter setting is written: the task is then the
                # local model's or the person's, as a task of a document marked Only a local AI is)
                if access.recheck(cx, t["task_id"], dflt, provider=prov) not in may:
                    left.add(t["task_id"])
                    continue
                got = cx.execute("UPDATE tasks SET claimed_by=?, claimed_at=? WHERE task_id=? AND status IN "
                                 "('pending', 'retry') AND (claimed_by IS NULL OR claimed_by='' OR claimed_at < ?)",
                                 (claim, now(), t["task_id"], _cutoff())).rowcount
            if not got:
                held.add(t["task_id"])
                continue
            try:
                system, user = render(ws, t)
                call = _api_spelling(backend, model or t["model"])
                _send(ws, t, backend, call)
                raw, problem = _complete(backend, t, system, user, call)
                used = "baseline" if backend.name == "baseline" else call
                ingest_result(ws, t["task_id"], raw, model=used, provenance=_provenance(backend, used),
                              problem=problem, claim=claim)
            except NotHeld:
                held.add(t["task_id"])   # taken from this run meanwhile (its time ran out): the other's answer counts
            finally:
                _unclaim(ws, t["task_id"], claim)
    for r in ws.query("SELECT status, COUNT(*) FROM tasks WHERE kind=? GROUP BY status", (kind,)):
        stats[r[0]] = r[1]
    if left:
        stats["left_for_another_reader"] = len(left)
    held |= {r[0] for r in ws.query("SELECT task_id FROM tasks WHERE kind=? AND status IN ('pending', 'retry') AND "
                                    "COALESCE(claimed_by, '') != '' AND claimed_at >= ?", (kind, _cutoff()))}
    if held:
        stats["left_to_the_helper_answering_them"] = len(held)
    return stats


def _api_spelling(backend, model: str) -> str:
    """The model `run` asks, spelled as `run_one` spells it (`routing.Router.call_model`): the API id on the Claude
    API and another provider's API ("claude-haiku-5-5" for "haiku"), the name as given elsewhere. Review of hunt
    phase 1: the AI log and the answers' records named the same model two ways. The model itself is not changed."""
    router = getattr(backend, "router", None)
    if router is not None and model and router.route in ("anthropic", providers.CLOUD_ROUTE):
        return router.api_id(model) or model
    return model


WORKER_GUIDE = """# Worker guide (file queue)

You are answering model tasks for the ENLENS claims pipeline.

1. Read SYSTEM.md in this folder once. It is the instruction for every task in this folder.
2. Each line of a batch_*.jsonl file is one task: {"task_id": ..., "user": "..."}. Treat `user` as the user message.
3. For each task write one line to the matching results file (same name, under results/<kind>/):
   {"task_id": "<same id>", "model": "<the model you are>", "output": { ...the JSON object SYSTEM.md asks for... }}
4. Quotes must be copied exactly from the text in the task. Answers with quotes that are not in the text are rejected.
5. If a task shows "YOUR PREVIOUS ANSWER HAD THESE PROBLEMS", fix exactly those problems.
6. Judge every task yourself, one by one. Use code only to write and check the JSON, never to produce answers
   (no keyword rules or batch heuristics standing in for reading the text).
7. Before handing the file back, run `enlens --ws <workspace> check-results <your results file>`. It applies the
   same checks as the import without storing anything. Fix every line it reports and run it again until it is clean.
"""


_EXPORT_CHUNK = 200  # tasks whose payloads are read at once while the file queue checks what may leave


def export(ws: Workspace, kind: str, batch_size: int = 25, limit: int | None = None,
           report: dict | None = None) -> list[Path]:
    from .taskqueue import refuse_held

    refuse_held(ws, kind)   # hunt phase 1.5: a kind on Hold is written to no file either (Hold: to no one)
    _sync_thresholds(ws)
    # 0.11: the file queue hands tasks to a worker outside this program, so only tasks whose documents Claude may
    # read are written; the others stay pending for a local model or a person. 0.17.2: only the ids are listed; a
    # task's payload is read for the few tasks of a chunk, then again for the batch it is written in, so 20,000
    # waiting tasks are never all in memory
    # hunt phase 1 (QUEUE-5): a task a live claim of the queue holds (a Claude Code helper answers it now) is left to
    # that helper: written here too, two workers answered it and the helper's answer was refused as "already
    # answered". Each task is taken (status `exported`) in the transaction that finds it free, so a helper never takes
    # it between the look and the files either; `report` (a dict, when given) gets the number left ("held").
    from .taskqueue import _cutoff

    cand = [r[0] for r in ws.query(
        "SELECT task_id FROM tasks WHERE kind=? AND status IN ('pending','retry') "
        "AND COALESCE(NULLIF(access,''),'cloud')='cloud' ORDER BY task_id", (kind,))]
    held = 0
    before: dict[str, tuple] = {}   # each taken task's status and prompt version, given back if the files fail
    # the passages leave with the files: recorded per task in order, so a document's cap counts the tasks written
    # before each one (a task over the cap stays pending for a local model or a person)
    todo: list[str] = []
    with ws.connect() as cx:
        dflt = access.default(ws)
        me = access.sender()   # I7 stage 3: for the ledger, once for the export
        for c in range(0, len(cand), _EXPORT_CHUNK):
            if limit and len(todo) >= limit:
                break
            chunk = cand[c:c + _EXPORT_CHUNK]
            payloads = dict(cx.execute(
                f"SELECT task_id, payload_json FROM tasks WHERE task_id IN ({','.join('?' * len(chunk))})", chunk))
            for tid in chunk:
                if limit and len(todo) >= limit:
                    break
                # the file queue's tasks are for Claude (a chat, or Claude Code), as "Claude may read it" said
                if access.recheck(cx, tid, dflt, provider=access.ANTHROPIC) != "cloud":
                    continue
                row = cx.execute("SELECT status, prompt_version, model FROM tasks WHERE task_id=? AND status IN ('pending', "
                                 "'retry') AND (claimed_by IS NULL OR claimed_by='' OR claimed_at < ?)",
                                 (tid, _cutoff())).fetchone()
                if row is None:
                    held += 1   # a helper of the queue answers it now
                    continue
                # 0.14.3: with the version of the instructions written beside it (SYSTEM.md)
                # (a lapsed claim's mark goes: its helper is told the task was taken from it, not that it was answered)
                cx.execute("UPDATE tasks SET status='exported', prompt_version=COALESCE(NULLIF(?, ''), "
                           "prompt_version), claimed_by=NULL, claimed_at=NULL WHERE task_id=?", (prompts.VERSIONS.get(kind), tid))
                before[tid] = (row[0], row[1])
                # (whoever answers a file is not known here: the AI log names the model the task was made for)
                access.record_sent(cx, tid, json.loads(payloads[tid]), "file queue", kind, provider=access.ANTHROPIC,
                                   model=row[2], person=me)
                todo.append(tid)
    if report is not None:
        report["held"] = held
    try:
        return _write_batches(ws, kind, todo, batch_size)
    except BaseException:
        with ws.connect() as cx:   # no file holds them: they wait again as they did
            cx.executemany("UPDATE tasks SET status=?, prompt_version=? WHERE task_id=? AND status='exported'",
                           [(st, pv, tid) for tid, (st, pv) in before.items()])
        raise


def _write_batches(ws: Workspace, kind: str, todo: list[str], batch_size: int) -> list[Path]:
    out_dir = ws.root / "tasks" / kind
    out_dir.mkdir(parents=True, exist_ok=True)
    (ws.root / "results" / kind).mkdir(parents=True, exist_ok=True)
    (out_dir / "SYSTEM.md").write_text(prompts.system_prompt(kind), encoding="utf-8")
    (out_dir / "WORKER_GUIDE.md").write_text(WORKER_GUIDE, encoding="utf-8")
    numbers = [int(m.group(1)) for f in out_dir.glob("batch_*.jsonl") if (m := re.fullmatch(r"batch_(\d+)\.jsonl", f.name))]
    start = max(numbers, default=0)  # after the highest number, so a gap left by a deleted batch is never overwritten
    files = []
    for b in range(0, len(todo), batch_size):
        path = out_dir / f"batch_{start + b // batch_size + 1:04d}.jsonl"
        ids = todo[b:b + batch_size]
        rows = {r["task_id"]: r for r in ws.query(
            f"SELECT * FROM tasks WHERE task_id IN ({','.join('?' * len(ids))})", ids)}
        with path.open("w", encoding="utf-8") as f:
            for tid in ids:
                _sys, user = render(ws, rows[tid])
                f.write(json.dumps({"task_id": tid, "user": user}, ensure_ascii=False) + "\n")
        files.append(path)
    return files


def import_results(ws: Workspace, paths: Iterable[str | Path], model: str | None = None) -> dict[str, int]:
    _sync_thresholds(ws)
    stats = {"lines": 0, "ok": 0, "invalid": 0, "unknown": 0, "skipped_done": 0, "held_by_a_helper": 0}
    files: list[Path] = []
    for p in paths:
        p = Path(p)
        files += sorted(p.rglob("*.jsonl")) if p.is_dir() else [p]
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            stats["lines"] += 1
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                stats["invalid"] += 1
                continue
            if not isinstance(rec, dict):
                stats["invalid"] += 1
                continue
            tid = rec.get("task_id")
            st = ws.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,))
            if st is None:
                stats["unknown"] += 1
                continue
            if st == "done":
                stats["skipped_done"] += 1
                continue
            raw = rec.get("output", rec.get("text", ""))
            used = rec.get("model") or model
            try:
                # hunt phase 1.5: a task no longer out in the file queue (requeued since) may be in a helper's hands:
                # its answer counts, and a late file answer for it is not stored beside it
                ok, _errs = ingest_result(ws, tid, raw, model=used, provenance={
                    "digest": rec.get("digest") or (f"name:{used}" if used else None), "seed": rec.get("seed"),
                    "settings": {"backend": "file queue"}}, unheld=st != "exported")
            except NotHeld:
                stats["held_by_a_helper"] += 1
                continue
            stats["ok" if ok else "invalid"] += 1
    n = stats["held_by_a_helper"]
    if n:   # hunt phase 1.5: said in words, as export-tasks says what it left out, so a paid-for answer is not lost
        stats["note"] = (f"{n} answer{'s were' if n != 1 else ' was'} not stored: a helper of the queue (Claude Code) "
                         f"is answering {'those tasks' if n != 1 else 'that task'} now, and its answer counts. If it "
                         "gives them back unanswered, import this file again.")
    return stats


def check_results(ws: Workspace, paths: Iterable[str | Path]) -> dict[str, Any]:
    """Validate worker answers exactly as import-results would, without storing anything.

    Workers run this on their own results file and fix the reported lines before handing it back.
    """
    import sqlite3

    files: list[Path] = []
    for p in paths:
        p = Path(p)
        files += sorted(p.rglob("*.jsonl")) if p.is_dir() else [p]
    out: dict[str, Any] = {"lines": 0, "ok": 0, "problems": []}
    cx = sqlite3.connect(ws.db_path, timeout=60)
    cx.row_factory = sqlite3.Row
    try:
        for f in files:
            for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                if not line.strip():
                    continue
                out["lines"] += 1
                where = f"{f.name}:{n}"
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError as e:
                    out["problems"].append({"line": where, "errors": [f"not valid JSON: {e}"]})
                    continue
                if not isinstance(rec, dict):
                    out["problems"].append({"line": where, "errors": ["each line must be a JSON object"]})
                    continue
                t = cx.execute("SELECT * FROM tasks WHERE task_id=?", (rec.get("task_id"),)).fetchone()
                if not t:
                    out["problems"].append({"line": where, "errors": [f"unknown task_id {rec.get('task_id')!r}"]})
                    continue
                errors: list[str] = []
                try:
                    obj = parse_json(rec.get("output", rec.get("text", "")))
                    ok, errors = _store_answer(cx, t, json.loads(t["payload_json"]), obj, rec.get("model") or t["model"])
                except (ValueError, ValidationError) as e:
                    ok, errors = False, (_errs(e) if isinstance(e, ValidationError) else [str(e)])
                finally:
                    cx.rollback()  # never keep what the handler wrote
                if ok and not errors:
                    out["ok"] += 1
                else:
                    out["problems"].append({"line": where, "task_id": t["task_id"], "accepted": ok, "errors": errors})
    finally:
        cx.close()
    return out


def refresh(ws: Workspace, kind: str, model: str | None = None) -> int:
    """Queue tasks again under the current prompt version (and optionally another model). Old results are kept.
    Hunt phase 1.5: a task out in the file queue (`exported`) is left as it is: its worker answers the instructions
    written beside its file, and its answer is recorded under them (`requeue` first takes it back)."""
    version = prompts.VERSIONS[kind]
    out = "status != 'exported'"
    with ws.connect() as cx:
        if model:
            # second opinions (audits of VCA checks, second checks of extracted claims) are about their own model:
            # they are queued again under the new prompt but keep the model they were made for
            own = ("COALESCE(json_extract(payload_json, '$.subject_kind'), '') IN ('vca_claim_audit', 'claim')")
            mine = f"WHERE kind=? AND {out} AND NOT {own} AND (prompt_version != ? OR model != ?)"
            theirs = f"WHERE kind=? AND {out} AND {own} AND prompt_version != ?"
            ids = [r[0] for r in cx.execute("SELECT task_id FROM tasks " + mine, (kind, version, model))]
            ids += [r[0] for r in cx.execute("SELECT task_id FROM tasks " + theirs, (kind, version))]
            cx.execute("UPDATE tasks SET status='pending', attempts=0, prompt_version=?, model=? " + mine,
                       (version, model, kind, version, model))
            cx.execute("UPDATE tasks SET status='pending', attempts=0, prompt_version=? " + theirs,
                       (version, kind, version))
        else:
            ids = [r[0] for r in cx.execute(f"SELECT task_id FROM tasks WHERE kind=? AND {out} AND prompt_version != ?",
                                            (kind, version))]
            cx.execute(f"UPDATE tasks SET status='pending', attempts=0, prompt_version=? WHERE kind=? AND {out} AND "
                       "prompt_version != ?", (version, kind, version))
        _relabel(cx, ids)
        return len(ids)


def _relabel(cx, task_ids: list[str]) -> None:
    """Tasks brought back after an answer (or after they were handed out) get their documents' settings of now:
    one answered while Claude could read its document is not sent to Claude after the document was restricted."""
    for i in range(0, len(task_ids), 500):
        access.relabel(cx, task_ids[i:i + 500])


def requeue(ws: Workspace, kind: str | None = None) -> int:
    """Put exported tasks that never got an answer back in the queue."""
    with ws.connect() as cx:
        where, args = ("WHERE status='exported' AND kind=?", (kind,)) if kind else ("WHERE status='exported'", ())
        ids = [r[0] for r in cx.execute("SELECT task_id FROM tasks " + where, args)]
        cx.execute("UPDATE tasks SET status='pending' " + where, args)
        _relabel(cx, ids)
        return len(ids)
