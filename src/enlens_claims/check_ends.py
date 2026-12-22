"""How a check ends before everything in it was read, and how it is run again.

Two ways lead here. *Stop* (of the job, of the queue panel, of `enlens queue withdraw`): a check that holds nothing yet
(`holds`) is removed; any other is kept, and its parts nobody read are marked stopped. And a step that
fails (`claimcheck.advance_queued`): the part is marked failed with the reason, where it waited for ever without a word.

A part that ended so has its check tasks at "stopped" or "failed", and `ended` ({"why", "plan"?}) in their payload; a
part whose excerpts were not chosen yet gets a check task without excerpts to carry the mark. `reopen` lets it be searched
for and read as in a new check. The marked round stays until the new one is made and takes its place in the same
transaction (`take_over`): whenever the app is closed, the part reads as ended or as waiting, never as "nothing matched",
and what the person judged, or the local model read, in the old round goes on into the new one."""
from __future__ import annotations

import json
import sqlite3
from contextlib import suppress
from datetime import datetime

from . import frameworks
from .llm import BackendError
from .store import Workspace, now

STOPPED = "stopped"   # a check task's status: not answered, and nobody is asked any more
STOPPED_WHY = "Stopped before it was read."
LEFT_WHY = "The reading was not finished: ENLENS was closed, or whoever read it stopped answering."
ELSEWHERE_WHY = ("This check was not finished in the copy it came from. When it is, a later file brings its answer. Or run it "
                 "again here.")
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


def _payload_of(t) -> dict:
    return json.loads(t["payload_json"] or "{}")


def end_part(ws: Workspace, cx, cid: str, status: str, why: str, plan: bool = False) -> None:
    """Mark a part ended (see above): the open check tasks of its last round; else that round when it had ended before (it
    was to be run again); else, when it has no task at all, one without excerpts. What an earlier round has for the local
    model goes on waiting for it. A part that was answered meanwhile, or that only the person reads, has not ended early:
    nothing is marked. Nor is one an earlier round answered: it has its answer, and the further round is taken back."""
    groups = _cc._rounds(ws, cid)
    if any(answered_round(g) for g in groups[:-1]):
        _take_back(ws, cx, cid, groups[-1])
        return
    rows = groups[-1] if groups else []
    marked = [t for t in rows if t["status"] in OPEN]
    if not marked and not any(t["status"] == "done" and not _cc._is_person(t) and t["task_id"] == _cc.round_base(t["task_id"])
                              for t in rows):
        marked = [t for t in rows if t["status"] in (STOPPED, "failed")]
    for t in marked:
        payload = _payload_of(t)
        plan = plan or bool((payload.get("ended") or {}).get("plan"))
        payload["ended"] = {"why": why, **({"plan": True} if plan else {})}
        cx.execute("UPDATE tasks SET status=?, payload_json=?, queued=0, claimed_by=NULL, claimed_at=NULL WHERE task_id=?",
                   (status, json.dumps(payload, ensure_ascii=False), t["task_id"]))
    if not rows:
        c = cx.execute("SELECT text, target FROM user_claims WHERE claim_id=?", (cid,)).fetchone()
        payload = {"subject_kind": "user_claim", "subject_id": cid, "claim": c[0], "target": c[1], "target_description": None,
                   "passages": [], "ended": {"why": why, **({"plan": True} if plan else {})}}
        cx.execute("INSERT INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, created_at, "
                   "queued, access) VALUES (?, 'check', NULL, NULL, ?, ?, 0, ?, 0, 'cloud')",
                   (f"check:{cid}", json.dumps(payload, ensure_ascii=False), status, now()))
    _drop_open(cx, [f"expand:{cid}"])
    cx.execute("UPDATE user_claims SET stage='done' WHERE claim_id=?", (cid,))


def unplanned(ws: Workspace, cid: str) -> bool:
    """Whether a part only carries the mark of a check whose parts were not made yet (`_end_plan`)."""
    return any((_payload_of(t).get("ended") or {}).get("plan") for t in _cc._check_tasks(ws, cid))


def drop_plan(ws: Workspace, cx, cid: str) -> None:
    """Take that mark away; the parts themselves are made in the same transaction."""
    _cc._drop_parts(cx, [t["task_id"] for t in _cc._check_tasks(ws, cid)])
    cx.execute("DELETE FROM user_claims WHERE claim_id=?", (cid,))


# ---- the new round takes the place of the one that had ended ---------------------------------------------------------
def _judged(cx, cid: str) -> set[str]:
    return {r[0] for r in cx.execute("SELECT passage_id FROM judgements WHERE claim_id=? AND (verdict IS NOT NULL OR note IS "
                                     "NOT NULL)", (cid,))}


def carry(cx, cid: str, task_id: str, passages: list[dict]) -> None:
    """Give the excerpts of a part that somebody judged their rows now, not only once a model has answered: the judgement
    is shown all the time, counts as soon as the round does, and the answer keeps it (`tasks._store_verify_set`)."""
    judged = _judged(cx, cid)
    mine = [p for p in passages if p["passage_id"] in judged]
    for p in mine:
        _cc._unread_row(cx, task_id, cid, p)
    if mine:
        from . import people

        people.refresh(cx, [cid])


def take_over(ws: Workspace, cx, cid: str, base: str, passages: list[dict]) -> tuple[list[dict], list[dict]]:
    """Before the round `base` is made with these excerpts: remove what is left there of a round that ended early (for a
    part's first round: of all its rounds, none of which was answered). Returns (the excerpts still to be read, those of
    the old round that somebody judged and this search did not find: they stay, with the person's). A part of the old
    round that the local model answered, or that still waits for it, stays as it is, and its excerpts are not read again.
    No old round: no change."""
    old = [t for t in _cc._check_tasks(ws, cid) if base == f"check:{cid}" or _cc.round_base(t["task_id"]) == base]
    local = [t for t in old if t["status"] in OPEN and t["task_id"].endswith(":local")]
    if not old or any(t["status"] in OPEN and t not in local for t in old):
        return passages, []
    from . import people

    people.adopt(cx, people.me())   # a judgement from before 0.14 stands on its row alone
    judged = _judged(cx, cid)
    read = [t for t in old if t["status"] == "done" and not _cc._is_person(t)] + local
    have = {p["passage_id"] for t in read for p in _payload_of(t)["passages"]}
    ended_ = [t for t in old if t not in read]
    shown = {p["passage_id"]: p for t in ended_ for p in _payload_of(t)["passages"]}
    _cc._drop_parts(cx, [t["task_id"] for t in ended_])
    found = {p["passage_id"] for p in passages} | have
    return ([p for p in passages if p["passage_id"] not in have],
            [p for pid, p in shown.items() if pid in judged and pid not in found])


def _take_back(ws: Workspace, cx, cid: str, parts: list) -> None:
    """A further round of a part that has its answer ended before it was read: its excerpts are to read again, as if they
    had not been asked for. Those somebody judged stay, with the person's; so does what is with the person already, or
    with the local model."""
    from . import people

    main = _cc._main_part(parts)
    cx.execute("UPDATE user_claims SET stage='done' WHERE claim_id=?", (cid,))
    if main is None or _cc._is_person(main) or main["status"] == "done":
        return
    people.adopt(cx, people.me())   # as in `take_over`
    judged = _judged(cx, cid)
    payload = _payload_of(main)
    kept = [p for p in payload["passages"] if p["passage_id"] in judged]
    _cc._drop_parts(cx, [main["task_id"]])
    if kept:
        _cc._for_person(cx, cid, main["task_id"] + ":person", {**payload, "passages": kept})


def take_back_parts(cx, cid: str, tids: list[str]) -> None:
    """Take back these parts of a further round that nobody read, so that it can be asked for again. What somebody judged
    meanwhile stays in view and counts: the excerpts for the person stay whole once one of them is judged, and a judged one
    of another part becomes the person's."""
    from . import people

    people.adopt(cx, people.me())   # as in `take_over`
    tids = [t for t in tids if t and not (t.endswith(":person") and _cc._person_judged(cx, cid, t))]
    judged, kept, payload = _judged(cx, cid), [], {}
    for t in tids:
        r = cx.execute("SELECT payload_json FROM tasks WHERE task_id=?", (t,)).fetchone()
        payload = json.loads(r[0]) if r else payload
        kept += [p for p in payload.get("passages", []) if r and p["passage_id"] in judged]
    _cc._drop_parts(cx, tids)
    if kept:
        _cc._for_person(cx, cid, _cc.round_base(tids[0]) + ":person", {**payload, "passages": kept})


def _drop_open(cx, tids: list[str]) -> None:
    for tid in tids:
        if cx.execute("DELETE FROM tasks WHERE task_id=? AND status IN ('pending', 'retry')", (tid,)).rowcount:
            cx.execute("DELETE FROM results WHERE task_id=?", (tid,))


def _unread(ws: Workspace, c) -> bool:
    """Whether a part of a check still waits for something else than the local model alone (a round nobody answers any more
    does not wait)."""
    if c["stage"] in ("terms", "rank"):
        return True
    open_ = [t for t in _cc._check_tasks(ws, c["claim_id"]) if t["status"] in OPEN]
    return any(not t["task_id"].endswith(":local") and not _cc._left(t) for t in open_)


def _just_moved(ws: Workspace, hyp_id: str) -> bool:
    """Whether a check ended only because a document's setting took its excerpts from the AI that was to read them (that
    mark stays on a part for good, so it says nothing of a check with a part that failed or was stopped)."""
    rows = [t for (c,) in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hyp_id,))
            for t in _cc._check_tasks(ws, c)]
    return any(_payload_of(t).get("moved_out") for t in rows) and not any(t["status"] in (STOPPED, "failed") for t in rows)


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
            end_part(ws, cx, cid, STOPPED, STOPPED_WHY)
        if not rows:
            _end_plan(ws, cx, h, STOPPED, STOPPED_WHY)
        if not _cc.only_local_waits(ws, hyp_id):
            cx.execute("UPDATE hypotheses SET queue='done' WHERE hyp_id=? AND queue='waiting'", (hyp_id,))
        return {"kept": True, "stopped": len(parts) or int(not rows)}


def _end_plan(ws: Workspace, cx, h, status: str, why: str) -> None:
    """A check whose parts were not made yet ends: one part, the check as written, carries the mark (`plan`)."""
    hid = h["hyp_id"]
    cx.execute("INSERT OR IGNORE INTO user_claims(claim_id, text, target, options_json, created_at, hyp_id, part, framework) "
               "VALUES (?,?,?,?,?,?,0,?)", (hid, h["text"], h["code"], h["options_json"], now(), hid, h["framework"]))
    _drop_open(cx, [f"decompose:{hid}"])
    cx.execute("UPDATE hypotheses SET queue='done' WHERE hyp_id=? AND queue='waiting'", (hid,))
    end_part(ws, cx, hid, status, why, plan=True)


def why_failed(ws: Workspace, h, e: Exception) -> str:
    """Why a check, or a step of it, failed, in words for the person. Never the error's own text, which may quote a document
    (or the hypothesis's words, which may come from one kept from the cloud): the check, with this reason, may travel to
    colleagues. The one cause a person can act on, a framework or code that is gone, is looked up and named."""
    try:
        frameworks.resolve(ws, h["framework"], h["code"])
    except ValueError as gone:
        return str(gone)
    except Exception:  # noqa: BLE001 - the framework itself cannot be read: the general words
        pass
    from .embed import NeedsSetup

    if isinstance(e, NeedsSetup):
        return (f"Search by meaning did not work: {e.said} Put that right, or turn search by meaning off (Settings, "
                "Documents). Then press Run it again.")
    if isinstance(e, BackendError):
        return "ENLENS could not reach the AI, or the AI gave an error. Run it again once the AI works."
    return f"ENLENS could not take the next step of this check ({type(e).__name__})."


def step_failed(ws: Workspace, h, cid: str | None, e: Exception) -> None:
    """A step of a check by queue failed: the part (`cid`), or the whole check when its parts were not made yet, is
    marked failed with the reason. Nothing happens when the check, or the part, was removed meanwhile."""
    why = why_failed(ws, h, e)
    with ws.connect() as cx:
        if not cx.execute("SELECT 1 FROM hypotheses WHERE hyp_id=? AND queue='waiting'", (h["hyp_id"],)).fetchone():
            return
        if cid is None:
            there = cx.execute("SELECT claim_id FROM user_claims WHERE hyp_id=?", (h["hyp_id"],)).fetchone()
            if there is None or unplanned(ws, there[0]):
                _end_plan(ws, cx, h, "failed", why)   # (else another program made the parts: the next look goes on)
        elif cx.execute("SELECT 1 FROM user_claims WHERE claim_id=?", (cid,)).fetchone():
            end_part(ws, cx, cid, "failed", why)


def end_unread(ws: Workspace, cx, hyp_id: str | None, cids: list[str], e: Exception | None) -> int:
    """A check by the app's own AI (`hyp_id`, None: that of the parts) that ends before it was read, and is kept: these
    parts of it are marked stopped, or failed by `e`. One whose excerpts wait for the local model alone goes on waiting.
    Returns how many were marked."""
    h = cx.execute("SELECT * FROM hypotheses WHERE hyp_id=COALESCE(?, (SELECT hyp_id FROM user_claims WHERE claim_id=?))",
                   (hyp_id, cids[0] if cids else None)).fetchone()
    how, why = (STOPPED, STOPPED_WHY) if e is None else ("failed", why_failed(ws, h, e))
    n = 0
    for cid in cids:
        rows = _cc._check_tasks(ws, cid)
        if not rows or any(t["status"] in OPEN and not t["task_id"].endswith(":local") for t in rows):
            end_part(ws, cx, cid, how, why)
            n += 1
    return n


ELSEWHERE = "made_elsewhere:"   # + a check's id, in `meta`: since when this copy, brought from another computer of this
#                                 person's, has a check that was being made there
_A_DAY = 24 * 3600


def cut_off_in(cx) -> None:
    """A project this person brought from another computer: its checks that were being made there may still be."""
    cx.execute("INSERT OR IGNORE INTO meta(key, value) SELECT ? || hyp_id, json_quote(?) FROM hypotheses WHERE model IS NULL AND "
               "queue IS NULL AND app_version IS NOT NULL AND substr(hyp_id, 1, 4) != 'prep'", (ELSEWHERE, now()))
    cx.execute("DELETE FROM meta WHERE substr(key, 1, ?) = ?", (len(_cc.READING), _cc.READING))


def _elsewhere(ws: Workspace, h) -> bool:
    """Whether a check without its end was begun in another copy, which says how it ends: a colleague's; or this person's on
    another computer, for a day (choosing excerpts takes minutes, so by then nothing can still be making it)."""
    if ws.scalar("SELECT 1 FROM sync_from WHERE kind='check' AND key=?", (h["hyp_id"],)):
        return True
    since = ws.meta(ELSEWHERE + h["hyp_id"])
    if not isinstance(since, str):
        return False
    try:
        return (datetime.fromisoformat(now()) - datetime.fromisoformat(since)).total_seconds() < _A_DAY
    except (TypeError, ValueError):
        return False


def note_cut_off(ws: Workspace) -> set[str]:
    """Checks by the app's own AI that ENLENS was closed in before their excerpts were chosen: nothing is stored that says
    so, and a part without a reading reads as "nothing matched". Their parts without one are marked failed now, as when a
    step fails; called where checks are read.

    Such a check has no model yet (`check_hypothesis` writes it at its end) and never waited in the queue. It is being made
    while the process that said so runs (`claimcheck._answering`, by the check's id), here or elsewhere. Without that
    process's word (made by an ENLENS version that left none) only a check with a part counts, made before this program
    started. One that another copy makes (`_elsewhere`) is not marked: the mark would be this person's change of it, and the
    finished check would come in beside it. Returns those: they are shown as not finished, and why, and can be run again."""
    away: set[str] = set()
    for h in map(dict, ws.query("SELECT h.*, (SELECT value FROM meta WHERE key=? || h.hyp_id) AS reader FROM hypotheses h "
                                "WHERE model IS NULL AND queue IS NULL AND app_version IS NOT NULL AND "
                                "substr(hyp_id, 1, 4) != 'prep'", (_cc.READING,))):
        hid = h["hyp_id"]
        if _cc.being_made(h):
            continue
        if _elsewhere(ws, h):
            away.add(hid)
            continue
        parts = [r[0] for r in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part", (hid,))]
        if h["reader"] is None and not (parts and (h["created_at"] or "") < _cc._STARTED):
            continue
        with suppress(sqlite3.Error), ws.connect() as cx:   # (a busy database: the next look does it)
            _cut_off(ws, cx, h, parts)
    return away


def _cut_off(ws: Workspace, cx, h, parts: list[str]) -> None:
    """Mark the parts of a check that was not finished, those it had not come to included."""
    hid, opts = h["hyp_id"], json.loads(h["options_json"] or "{}")
    if not cx.execute("UPDATE hypotheses SET model=? WHERE hyp_id=? AND model IS NULL", (opts.get("model") or "", hid)).rowcount:
        return
    plan = json.loads(h["parts_json"] or "[]")
    have = {r[0] for r in cx.execute("SELECT part FROM user_claims WHERE hyp_id=?", (hid,))}
    if parts and len(plan) > 1:   # (the parts it had not come to)
        parts = parts + [_cc.new_claim(ws, p["text"], h["code"], opts, hyp_id=hid, part=i, role=p.get("role"),
                                       framework=h["framework"]) for i, p in enumerate(plan, 1) if i not in have]
    for cid in parts:
        if not _cc._check_tasks(ws, cid):
            end_part(ws, cx, cid, "failed", LEFT_WHY)
    if not parts:
        _end_plan(ws, cx, h, "failed", LEFT_WHY)
    cx.execute("DELETE FROM meta WHERE key IN (?, ?)", (_cc.READING + hid, ELSEWHERE + hid))


def _take_on(ws: Workspace, hyp_id: str) -> None:
    """A check another copy did not finish, before this person runs it again here: marked as one cut off here is."""
    if hyp_id in note_cut_off(ws):
        with ws.connect() as cx:
            _cut_off(ws, cx, dict(cx.execute("SELECT * FROM hypotheses WHERE hyp_id=?", (hyp_id,)).fetchone()),
                     [r[0] for r in cx.execute("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part", (hyp_id,))])


def answered_round(parts: list) -> bool:
    """Whether a round of a part is answered: its main part is, whatever still waits for the local model beside it."""
    main = _cc._main_part(parts)
    return _cc._round_status(parts) == "done" or (main is not None and main["status"] == "done")


def ended(task_rows) -> dict | None:
    """How a part ended early, from its check tasks: {"how": "stopped" | "failed", "why"}, or None. A round nobody
    answers any more (`claimcheck._left`: ENLENS was closed while it was read) has ended so too, though nobody marked it."""
    for t in reversed(list(task_rows)):
        if _cc._left(t):
            return {"how": "failed", "why": LEFT_WHY}
        if t["status"] in (STOPPED, "failed"):
            e = _payload_of(t).get("ended")
            if isinstance(e, dict):
                return {"how": t["status"], "why": str(e.get("why") or "")}
    return None


def ended_why(ws: Workspace, hyp_id: str) -> str | None:
    """The reason of the first part of a check that ended early, for the Results list."""
    for cid, stage in ws.query("SELECT claim_id, stage FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hyp_id,)):
        groups = _cc._rounds(ws, cid)
        if not groups or stage in ("terms", "rank") or any(answered_round(g) for g in groups):   # (run again: it waits)
            continue
        e = ended(groups[-1])
        if e and e["why"]:
            return e["why"]
    return None


def to_run_again(ws: Workspace, hyp_id: str) -> list[str]:
    """The parts of a check that can be run again: none of their rounds was answered, and the last one failed, was stopped
    or was left (`ended`). None while the check waits for more than the local model."""
    claims = ws.query("SELECT claim_id, stage FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hyp_id,))
    if ws.scalar("SELECT queue FROM hypotheses WHERE hyp_id=?", (hyp_id,)) == "waiting" and any(_unread(ws, c) for c in claims):
        return []
    if hyp_id in note_cut_off(ws):   # (`_take_on`)
        return [c["claim_id"] for c in claims if not _cc._check_tasks(ws, c["claim_id"])]
    out = []
    for cid in (c["claim_id"] for c in claims):
        groups = _cc._rounds(ws, cid)
        if groups and not any(answered_round(g) for g in groups) and (
                ended(groups[-1]) or _cc._round_status(groups[-1]) in (STOPPED, "failed")):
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
    """Let `to_run_again`'s parts be read from the start: with `queue` the check waits in the queue again
    (`advance_queued` goes on with it). Their marks stay until each part's new round is made (`take_over`); parts that
    had still to be made are made now without `queue`, each marked as the check was. Returns the parts."""
    _take_on(ws, hyp_id)
    with ws.connect() as cx:
        cids = to_run_again(ws, hyp_id)
        out = []
        if cids:
            cx.execute("UPDATE hypotheses SET options_json=json_set(COALESCE(options_json, '{}'), '$.' || ?, json('true')) "
                       "WHERE hyp_id=?", (AGAIN, hyp_id))
        for cid in cids:
            if any(_cc._left(t) for t in _cc._check_tasks(ws, cid)):
                end_part(ws, cx, cid, "failed", LEFT_WHY)
            if unplanned(ws, cid) and queue:
                _ask_split(ws, hyp_id)
                cx.execute("UPDATE user_claims SET stage='terms' WHERE claim_id=?", (cid,))
            elif unplanned(ws, cid):
                e = ended(_cc._check_tasks(ws, cid))
                h = dict(cx.execute("SELECT * FROM hypotheses WHERE hyp_id=?", (hyp_id,)).fetchone())
                opts = json.loads(h["options_json"] or "{}")
                drop_plan(ws, cx, cid)
                made = _cc._make_claims(ws, h, opts, _cc._planned(h, opts))
                for c in made:
                    end_part(ws, cx, c, e["how"], e["why"])
                out += made
                continue
            else:
                expand = json.loads(ws.scalar("SELECT options_json FROM user_claims WHERE claim_id=?", (cid,)) or "{}").get(
                    "expand", True)
                cx.execute("UPDATE user_claims SET stage=CASE WHEN ? THEN CASE WHEN ? AND terms_json IS NULL THEN 'terms' "
                           "ELSE 'rank' END END WHERE claim_id=?", (int(queue), int(bool(expand)), cid))
            out.append(cid)
        if cids and queue:
            cx.execute("UPDATE hypotheses SET queue='waiting' WHERE hyp_id=?", (hyp_id,))
        return out


def run_again(ws: Workspace, hyp_id: str, backend, model: str, progress=None, embedder=None, should_stop=None,
              readers=None) -> int:
    """Run the parts of a check that failed or were stopped again, with the app's own AI (a check by queue: `reopen`,
    then the queue). Returns how many were read. Stopped or failed again, the part it was at says so, and the parts
    after it keep the mark they had."""
    rows = ws.query("SELECT * FROM hypotheses WHERE hyp_id=?", (hyp_id,))
    if not rows:
        raise KeyError(hyp_id)
    h, opts = dict(rows[0]), json.loads(rows[0]["options_json"] or "{}")
    say, stop, used = _cc._adapt(progress), _cc._stopper(should_stop), _cc._used(backend, model)
    frameworks.resolve(ws, h["framework"], h["code"])   # still gone: said before anything is taken away
    _take_on(ws, hyp_id)
    again = to_run_again(ws, hyp_id)
    own = readers is None
    readers = _cc._readers(backend, model, readers)
    todo, done = [], 0
    try:
        words_by = _cc._own_reader(ws, hyp_id, readers)
        if (again and unplanned(ws, again[0]) and opts.get("decompose") and not opts.get("prepared", {}).get("parts")
                and not json.loads(h["parts_json"] or "[]") and words_by is not None):
            stop()   # the split that was asked for was never made
            say("decompose", "Splitting your hypothesis into parts that can be checked one by one", {})
            _cc._decompose(ws, hyp_id, h["text"], words_by[0], words_by[1], _cc._used(*words_by))
        todo = reopen(ws, hyp_id, queue=False)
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
            for cid in todo[done:done + 1] or again[:0 if todo else 1]:
                if cx.execute("SELECT 1 FROM user_claims WHERE claim_id=?", (cid,)).fetchone():
                    end_part(ws, cx, cid, STOPPED if stopped else "failed", STOPPED_WHY if stopped else why_failed(ws, h, e))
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
