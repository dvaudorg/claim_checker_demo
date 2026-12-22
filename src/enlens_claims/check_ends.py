"""How a check ends before everything in it was read, and how it is run again.

Two ways lead here. *Stop* (of the job, of the queue panel, of `enlens queue withdraw`): a check that holds nothing yet
(`holds`) is removed; any other is kept, and its parts nobody read are marked stopped. And a step that
fails (`claimcheck.advance_queued`): the part is marked failed with the reason, where it waited for ever without a word.

A part that ended so has its check tasks at "stopped" or "failed", and `ended` ({"why", "plan"?}) in their payload; a
part whose excerpts were not chosen yet gets a check task without excerpts to carry the mark. `reopen` takes the mark
away, so that the part is searched for and read as in a new check."""
from __future__ import annotations

import json

from . import frameworks
from .store import Workspace, now

STOPPED = "stopped"   # a check task's status: not answered, and nobody is asked any more
STOPPED_WHY = "Stopped before it was read."
OPEN = ("pending", "retry")
AGAIN = "run_again"   # in a check's options: it was run again


def answered(ws: Workspace, hyp_id: str) -> bool:
    """Whether a check holds an answer: a part a model has read (Claude, the local model), or an excerpt the person
    judged or commented on. Search words and a split are steps towards an answer, not one."""
    for (cid,) in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hyp_id,)):
        if any(t["status"] == "done" and not _cc._is_person(t) for t in _cc._check_tasks(ws, cid)):
            return True
        if ws.scalar("SELECT 1 FROM judgements WHERE claim_id=? LIMIT 1", (cid,)) or ws.scalar(
                "SELECT 1 FROM verifications WHERE subject_kind='user_claim' AND subject_id=? AND "
                "(user_verdict IS NOT NULL OR COALESCE(user_note, '')<>'') LIMIT 1", (cid,)):
            return True
    return False


def holds(ws: Workspace, hyp_id: str) -> bool:
    """Whether a check holds something Stop must not throw away: an answer (`answered`), something the person wrote on it
    (a note, an entry of the research log, their choice to count its non-scientific documents), or that it was run again
    (`reopen` writes that on the check, so it is known by every route and after a restart). A check just asked for, with
    its words, parts and settings, holds nothing."""
    from .nonscientific import COUNT_AT

    row = ws.query("SELECT note, options_json FROM hypotheses WHERE hyp_id=?", (hyp_id,))
    opts = json.loads(row[0]["options_json"] or "{}") if row else {}
    return bool(row and ((row[0]["note"] or "").strip() or opts.get(AGAIN) or opts.get(COUNT_AT)) or answered(ws, hyp_id)
                or ws.scalar("SELECT 1 FROM research_log WHERE kind='entry' AND subject_kind='check' AND subject_id=? LIMIT 1",
                             (hyp_id,)))


def read_through(ws: Workspace, hyp_id: str) -> bool:
    """Whether a model has read every part of a check that has excerpts (none is stopped, or left to the person whole)."""
    parts = [_cc._check_tasks(ws, c) for (c,) in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hyp_id,))]
    return bool(parts) and all(any(t["status"] == "done" and not _cc._is_person(t) for t in p) for p in parts if p)


def _end_part(ws: Workspace, cx, cid: str, status: str, why: str, plan: bool = False) -> None:
    """Mark a part ended (see above): its open check tasks, or a task without excerpts when it has none."""
    ended = {"why": why, **({"plan": True} if plan else {})}
    rows = [t for t in _cc._check_tasks(ws, cid) if t["status"] in OPEN]
    for t in rows:
        payload = {**json.loads(t["payload_json"] or "{}"), "ended": ended}
        cx.execute("UPDATE tasks SET status=?, payload_json=?, queued=0, claimed_by=NULL, claimed_at=NULL WHERE task_id=?",
                   (status, json.dumps(payload, ensure_ascii=False), t["task_id"]))
    if not rows:
        c = cx.execute("SELECT text, target FROM user_claims WHERE claim_id=?", (cid,)).fetchone()
        payload = {"subject_kind": "user_claim", "subject_id": cid, "claim": c[0], "target": c[1], "target_description": None,
                   "passages": [], "ended": ended}
        tid = f"check:{cid}"
        cx.execute("DELETE FROM results WHERE task_id=?", (tid,))
        cx.execute("INSERT OR REPLACE INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, "
                   "created_at, queued, access) VALUES (?, 'check', NULL, NULL, ?, ?, 0, ?, 0, 'cloud')",
                   (tid, json.dumps(payload, ensure_ascii=False), status, now()))
    _drop_open(cx, [f"expand:{cid}"])
    cx.execute("UPDATE user_claims SET stage='done' WHERE claim_id=?", (cid,))


def _drop_open(cx, tids: list[str]) -> None:
    for tid in tids:
        if cx.execute("DELETE FROM tasks WHERE task_id=? AND status IN ('pending', 'retry')", (tid,)).rowcount:
            cx.execute("DELETE FROM results WHERE task_id=?", (tid,))


def _unread(ws: Workspace, c) -> bool:
    """Whether a part of a check still waits for something else than the local model alone."""
    if c["stage"] in ("terms", "rank"):
        return True
    open_ = [t for t in _cc._check_tasks(ws, c["claim_id"]) if t["status"] in OPEN]
    return any(not t["task_id"].endswith(":local") for t in open_)


def _just_moved(ws: Workspace, hyp_id: str) -> bool:
    """Whether a check ended only because a document's setting took its excerpts from the AI that was to read them."""
    return any(json.loads(t["payload_json"] or "{}").get("moved_out") for (c,) in ws.query(
        "SELECT claim_id FROM user_claims WHERE hyp_id=?", (hyp_id,)) for t in _cc._check_tasks(ws, c))


def stop_check(ws: Workspace, hyp_id: str) -> dict:
    """Stop a check that waits, or waited a moment ago, whoever asks (the job, the queue panel, the command line) and
    wherever it stands. One that holds nothing yet (`holds`) is removed; any other is kept, its parts nobody read marked
    stopped. What waits only for the local model goes on waiting for it. A check that has ended (nothing matched, a step
    failed) is left as it is, unless a document's setting changed at that moment is all that ended it. Returns {"kept",
    "stopped": the parts marked}. One transaction: an answer stored at the same moment is either in the check, and kept,
    or refused by the queue."""
    with ws.connect() as cx:
        h = cx.execute("SELECT * FROM hypotheses WHERE hyp_id=?", (hyp_id,)).fetchone()
        if h is None:
            return {"kept": False, "stopped": 0}
        if h["queue"] == "done" and not _just_moved(ws, hyp_id):
            return {"kept": True, "stopped": 0}
        if not _cc.only_local_waits(ws, hyp_id) and not holds(ws, hyp_id):
            _cc.delete_hypothesis(ws, hyp_id, unmade=True)
            return {"kept": False, "stopped": 0}
        rows = ws.query("SELECT claim_id, stage FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hyp_id,))
        parts = [c["claim_id"] for c in rows if _unread(ws, c)]
        for cid in parts:
            _end_part(ws, cx, cid, STOPPED, STOPPED_WHY)
        if not rows:
            _end_plan(ws, cx, h, STOPPED, STOPPED_WHY)
        if not _cc.only_local_waits(ws, hyp_id):
            cx.execute("UPDATE hypotheses SET queue='done' WHERE hyp_id=? AND queue='waiting'", (hyp_id,))
        return {"kept": True, "stopped": len(parts) or int(not rows)}


def _end_plan(ws: Workspace, cx, h, status: str, why: str) -> None:
    """A check whose parts were not made yet ends: one part, the check as written, carries the mark (`plan`)."""
    hid = h["hyp_id"]
    cx.execute("INSERT INTO user_claims(claim_id, text, target, options_json, created_at, hyp_id, part, framework) "
               "VALUES (?,?,?,?,?,?,0,?)", (hid, h["text"], h["code"], h["options_json"], now(), hid, h["framework"]))
    _drop_open(cx, [f"decompose:{hid}"])
    cx.execute("UPDATE hypotheses SET queue='done' WHERE hyp_id=? AND queue='waiting'", (hid,))
    _end_part(ws, cx, hid, status, why, plan=True)


def why_failed(ws: Workspace, h, e: Exception) -> str:
    """Why a step of a check failed, in words for the person. Never the error's own text, which may quote a document
    (or the hypothesis's words, which may come from one kept from the cloud): the check, with this reason, may travel to
    colleagues. The one cause a person can act on, a framework or code that is gone, is looked up and named."""
    try:
        frameworks.resolve(ws, h["framework"], h["code"])
    except ValueError as gone:
        return str(gone)
    except Exception:  # noqa: BLE001 - the framework itself cannot be read: the general words
        pass
    return f"ENLENS could not take the next step of this check ({type(e).__name__})."


def step_failed(ws: Workspace, h, cid: str | None, e: Exception) -> None:
    """A step of a check by queue failed: the part (`cid`), or the whole check when its parts were not made yet, is
    marked failed with the reason. Nothing happens when the check, or the part, was removed meanwhile."""
    why = why_failed(ws, h, e)
    with ws.connect() as cx:
        if not cx.execute("SELECT 1 FROM hypotheses WHERE hyp_id=? AND queue='waiting'", (h["hyp_id"],)).fetchone():
            return
        if cid is None:
            if not cx.execute("SELECT 1 FROM user_claims WHERE hyp_id=?", (h["hyp_id"],)).fetchone():
                _end_plan(ws, cx, h, "failed", why)   # (else another program made the parts: the next look goes on)
        elif cx.execute("SELECT 1 FROM user_claims WHERE claim_id=?", (cid,)).fetchone():
            _end_part(ws, cx, cid, "failed", why)


def ended(task_rows) -> dict | None:
    """How a part ended early, from its check tasks: {"how": "stopped" | "failed", "why"}, or None."""
    for t in reversed(list(task_rows)):
        if t["status"] in (STOPPED, "failed"):
            e = json.loads(t["payload_json"] or "{}").get("ended")
            if isinstance(e, dict):
                return {"how": t["status"], "why": str(e.get("why") or "")}
    return None


def ended_why(ws: Workspace, hyp_id: str) -> str | None:
    """The reason of the first part of a check that ended early, for the Results list."""
    for (cid,) in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hyp_id,)):
        e = ended(_cc._check_tasks(ws, cid))
        if e and e["why"]:
            return e["why"]
    return None


def to_run_again(ws: Workspace, hyp_id: str) -> list[str]:
    """The parts of a check that can be run again: none of their rounds was answered, and the last one failed or was
    stopped. None while the check waits."""
    if ws.scalar("SELECT queue FROM hypotheses WHERE hyp_id=?", (hyp_id,)) == "waiting":
        return []
    out = []
    for (cid,) in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hyp_id,)):
        sts = [_cc._round_status(g) for g in _cc._rounds(ws, cid)]
        if sts and "done" not in sts and sts[-1] in (STOPPED, "failed"):
            out.append(cid)
    return out


def _ask_split(ws: Workspace, hyp_id: str) -> None:
    """The split a person asked for, taken out of the queue when the check was stopped, is asked for again."""
    from . import tasks

    h = ws.query("SELECT text, options_json FROM hypotheses WHERE hyp_id=?", (hyp_id,))[0]
    opts = json.loads(h["options_json"] or "{}")
    if opts.get("decompose") and not opts.get("prepared", {}).get("parts"):
        r = _cc._queue_router()
        with tasks.queueing():   # (no change when it is there, answered or failed)
            _cc._add_task(ws, f"decompose:{hyp_id}", "decompose", (r.model("decompose") if r else None) or "sonnet",
                          {"hyp_id": hyp_id, "hypothesis": h["text"]})


def reopen(ws: Workspace, hyp_id: str, queue: bool) -> list[str]:
    """Take the marks of `to_run_again`'s parts away, so that they are read from the start: with `queue` the check
    waits in the queue again (`advance_queued` goes on with it). The person's judgements stay. Returns the parts (the
    check's own id when its parts have still to be made)."""
    with ws.connect() as cx:
        cids = to_run_again(ws, hyp_id)
        out = []
        if cids:
            cx.execute("UPDATE hypotheses SET options_json=json_set(COALESCE(options_json, '{}'), '$.' || ?, json('true')) "
                       "WHERE hyp_id=?", (AGAIN, hyp_id))
        for cid in cids:
            rows = _cc._check_tasks(ws, cid)
            planned = any((json.loads(t["payload_json"] or "{}").get("ended") or {}).get("plan") for t in rows)
            _cc._drop_parts(cx, [t["task_id"] for t in rows
                                 if not _cc._is_person(t) or not _cc._person_judged(cx, cid, t["task_id"])])
            if planned:   # the parts were never made
                cx.execute("DELETE FROM user_claims WHERE claim_id=?", (cid,))
                if queue:
                    _ask_split(ws, hyp_id)
                out.append(cid)
                continue
            expand = json.loads(ws.scalar("SELECT options_json FROM user_claims WHERE claim_id=?", (cid,)) or "{}").get("expand", True)
            cx.execute("UPDATE user_claims SET stage=CASE WHEN ? THEN CASE WHEN ? AND terms_json IS NULL THEN 'terms' ELSE "
                       "'rank' END END WHERE claim_id=?", (int(queue), int(bool(expand)), cid))
            out.append(cid)
        if cids and queue:
            cx.execute("UPDATE hypotheses SET queue='waiting' WHERE hyp_id=?", (hyp_id,))
        return out


def run_again(ws: Workspace, hyp_id: str, backend, model: str, progress=None, embedder=None, should_stop=None,
              readers=None) -> int:
    """Run the parts of a check that failed or were stopped again, with the app's own AI (a check by queue: `reopen`,
    then the queue). Returns how many were read. Stopped or failed again, a part is marked as before."""
    rows = ws.query("SELECT * FROM hypotheses WHERE hyp_id=?", (hyp_id,))
    if not rows:
        raise KeyError(hyp_id)
    h, opts = dict(rows[0]), json.loads(rows[0]["options_json"] or "{}")
    say, stop, used = _cc._adapt(progress), _cc._stopper(should_stop), _cc._used(backend, model)
    frameworks.resolve(ws, h["framework"], h["code"])   # still gone: said before anything is taken away
    before = {c: ended(_cc._check_tasks(ws, c)) for c in to_run_again(ws, hyp_id)}
    own = readers is None
    readers = _cc._readers(backend, model, readers)
    todo = reopen(ws, hyp_id, queue=False)
    if before and not ws.scalar("SELECT 1 FROM user_claims WHERE hyp_id=?", (hyp_id,)):
        todo = _cc._make_claims(ws, h, opts, _cc._planned(h, opts))
    done = 0
    try:
        words_by = _cc._own_reader(ws, hyp_id, readers)
        parts = int(ws.scalar("SELECT COUNT(*) FROM user_claims WHERE hyp_id=?", (hyp_id,)) or 0)
        for cid in todo:
            c = ws.query("SELECT part, text, terms_json FROM user_claims WHERE claim_id=?", (cid,))[0]
            info = {"part": c["part"], "parts": parts, "claim": c["text"]} if parts > 1 else {}
            stop()
            _cc._run_check(ws, cid, backend, model, used, int(opts.get("k", 8)), int(opts.get("per_doc", 2)),
                           bool(opts.get("expand", True)), opts.get("doc_ids") or None,
                           lambda s, m, extra=None, _i=info: say(s, m, {**_i, **(extra or {})}), embedder,
                           context=h["text"] if c["part"] else None, stop=stop,
                           given_terms=json.loads(c["terms_json"]) if c["terms_json"] else None,
                           second_pass=bool(opts.get("second_pass")), readers=readers, own=words_by)
            done += 1
        with ws.connect() as cx:
            cx.execute("UPDATE hypotheses SET model=? WHERE hyp_id=?", (used, hyp_id))
    except BaseException as e:
        stopped = _cc._was_stopped(should_stop, readers)
        with ws.connect() as cx:
            for cid in todo[done:]:
                if cx.execute("SELECT 1 FROM user_claims WHERE claim_id=?", (cid,)).fetchone():
                    was = before.get(cid) or {}
                    _end_part(ws, cx, cid, STOPPED if stopped else "failed",
                              STOPPED_WHY if stopped else was.get("why") or why_failed(ws, h, e))
        if own:
            _cc._let_go(readers)
        raise
    try:
        if own:
            _cc._local_after(readers)
    finally:
        if own:
            _cc._let_go(readers)
    return done


from . import claimcheck as _cc  # noqa: E402  (they refer to each other; both are read at call time)
