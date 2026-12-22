"""Check hypotheses and claims, typed by a person, against the documents of a project.

A hypothesis is checked in these steps:

0. (optional) A model splits the hypothesis into the claims that must all hold for it to be true ("decompose"),
   so each part is searched and graded on its own. Without this step the hypothesis is one claim.
1. (optional) For each claim, a model writes search terms: synonyms, related technical words and the words a source
   would use to state the opposite. Keyword ranking misses evidence worded differently; this narrows that gap.
2. The best passages are picked by BM25 on the claim and its terms (fused with semantic search when the project
   has embeddings), at most `per_doc` from one document first so one long report cannot crowd out the others.
3. A model grades each passage that bears on the claim: supports, partially supports or refutes, with a quote.
   Quotes are checked against the passage like every other answer.
4. Each claim gets a status from its grades; a decomposed hypothesis gets one from its parts (see `aggregate`).

Everything is stored like any other task (tasks, results, verifications), so a check can be audited later.
A check started by a model outside this program (Claude in a chat, through the connector) uses `open_check`,
`submit_grades` and `more_passages` instead of a backend.
"""
from __future__ import annotations

import csv
import inspect
import io
import json
import os
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager, suppress
from typing import Any, Callable

from . import __version__, access, frameworks, routing, schema, tasks
from .reread import is_tombstone  # noqa: F401  (still importable from here)
from .review import csv_uncell
from .search import neighbours, passage_index, rank_passages  # noqa: F401  (re-exported for callers)
from .store import DOC_MARK, Workspace, doc_mark, doc_mark_sql, now, set_doc_mark
from .textutil import find_quote, find_selection  # noqa: F401  (still importable from here)

# the statuses live in verdicts.py (pure, imports nothing from here); every name stays importable from here
from .verdicts import (  # noqa: F401
    PERSON, STATUS_TEXT, WAITING_LOCAL, WAITING_YOU, STATUS_HELP, STATUS_NEXT, GRADES, USER_VERDICTS,
    SET_ASIDE, UNSUPPORTED_NONSCI, set_aside, nonsci_text,
    effective, changed_by_person, first_reading, stronger_eligible, _before_stronger, _graded,
    _waits_for_person, claim_status, balance, who_says_what, aggregate, _queued_open, _status_of_rounds,
)

Progress = Callable[..., None]  # progress(step, message) or progress(step, message, info)

CHAT_MODEL = "claude (chat)"


def _new_id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:12]


def _adapt(progress: Progress | None) -> Callable[[str, str, dict], None]:
    """Accept both progress(step, message) and progress(step, message, info)."""
    if progress is None:
        return lambda step, msg, info: None
    try:
        params = inspect.signature(progress).parameters.values()
        three = sum(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD) for p in params) >= 3 or \
            any(p.kind == p.VAR_POSITIONAL for p in params)
    except (TypeError, ValueError):
        three = False
    def call(s: str, m: str, i: dict) -> None:
        try:
            progress(s, m, i) if three else progress(s, m)
        except Exception:  # a display problem must never stop a check
            pass

    return call


# ---------------------------------------------------------------------------------------------
# creating checks
# ---------------------------------------------------------------------------------------------
def _clean(text: str) -> str:
    text = " ".join((text or "").split())
    if len(text) < 10:
        raise ValueError("Write the claim as a sentence (at least 10 characters).")
    if len(text) > 2000:
        raise ValueError("Keep the hypothesis under 2,000 characters; split a longer text into several hypotheses.")
    return text


def create_hypothesis(ws: Workspace, text: str, framework: str | None = None, code: str | None = None,
                      options: dict | None = None, batch_id: str | None = None, hyp_id: str | None = None,
                      origin: str | None = None, origin_id: str | None = None) -> str:
    """A hypothesis record (not checked yet); returns its id. 0.13.6: `origin` says where it comes from ("batch" for
    Check several, or an add-on's own kind) and `origin_id` the id of what it comes from there, so an add-on that
    makes hypotheses needs no column or argument of its own."""
    text = _clean(text)
    fw, code, _desc, _label = frameworks.resolve(ws, framework, code)
    hid = hyp_id or _new_id("h")
    if origin is None and batch_id:
        origin, origin_id = "batch", batch_id
    with ws.connect() as cx:
        cx.execute("INSERT INTO hypotheses(hyp_id, text, framework, code, options_json, decomposed, created_at, batch_id, "
                   "origin, origin_id, app_version) VALUES (?,?,?,?,?,0,?,?,?,?,?)",
                   (hid, text, fw, code, json.dumps(options or {}), now(), batch_id, origin, origin_id, __version__))
        set_doc_mark(cx, "h:" + hid)
        from . import researchlog  # 0.16

        researchlog.record(cx, "check-added", f"Checked the hypothesis {researchlog.quoted(text, 200)}"
                                              + (" (one of a set)." if batch_id else "."), "check", hid, text,
                           data={"batch_id": batch_id} if batch_id else None)
    return hid


new_hypothesis = create_hypothesis  # the name before 0.13.6


def new_claim(ws: Workspace, text: str, target: str | None = None, options: dict | None = None,
              hyp_id: str | None = None, part: int = 0, role: str | None = None, framework: str | None = None,
              claim_id: str | None = None) -> str:
    """One claim to check. Without `hyp_id` it is a hypothesis of its own (same id), as in 0.4."""
    text = _clean(text)
    fw, code, _desc, _label = frameworks.resolve(ws, framework or ("sdg" if target else None), target)
    cid = claim_id or _new_id("u")
    with ws.connect() as cx:
        if hyp_id is None:
            cx.execute("INSERT INTO hypotheses(hyp_id, text, framework, code, options_json, decomposed, created_at, "
                       "app_version) VALUES (?,?,?,?,?,0,?,?)",
                       (cid, text, fw, code, json.dumps(options or {}), now(), __version__))
            set_doc_mark(cx, "h:" + cid)
            hyp_id = cid
        cx.execute("INSERT INTO user_claims(claim_id, text, target, options_json, created_at, hyp_id, part, role, framework) "
                   "VALUES (?,?,?,?,?,?,?,?,?)", (cid, text, code, json.dumps(options or {}), now(), hyp_id, part, role, fw))
    return cid


def _add_task(ws: Workspace, task_id: str, kind: str, model: str, payload: dict) -> None:
    with ws.connect() as cx:
        tasks._insert_task(cx, task_id, kind, model, payload)


# ---------------------------------------------------------------------------------------------
# 0.11: a round of excerpts split by who may read them. The excerpts of a round are grouped by their documents'
# AI settings: those the main model may read go into the round's task (`check:{cid}` or `check:{cid}:r{n}`), those
# only a local AI may read (when the main model is Claude) into `…:local` for the local model, and those no AI may
# read (or local ones without a local model) into `…:person`, which no model answers: they wait for a person's
# judgement. The round is still shown as one; each excerpt says who read it.
# ---------------------------------------------------------------------------------------------
PART_SUFFIXES = tasks.PART_SUFFIXES
round_base = tasks.round_base
ROUTE_NAMES = routing.ROUTE_NAMES


def _rounds(ws: Workspace, cid: str) -> list[list]:
    """The check's rounds in order, each the list of its parts (task rows)."""
    return _group_rounds(_check_tasks(ws, cid))


def _main_part(parts: list):
    return next((t for t in parts if t["task_id"] == round_base(t["task_id"])), None)


def _group_rounds(task_rows: list) -> list[list]:
    """Task rows of one claim grouped into rounds (each the list of its parts), in order."""
    groups: dict[str, list] = {}
    for t in task_rows:
        groups.setdefault(round_base(t["task_id"]), []).append(t)
    return list(groups.values())


def _round_waiting(parts: list) -> bool:
    """Whether a round still waits: in the queue for Claude Code, or a `:local` part not read yet (the same rule for
    the result page, the Results list and the map, 0.11.1)."""
    return any(_queued_open(t) or (t["task_id"].endswith(":local") and t["status"] in ("pending", "retry"))
               for t in parts)


def _answered_again(t) -> bool:
    """Whether a part refused with tries left will be answered again by someone other than a job of the app: a
    Claude chat's round (it sends its grades again; hunt phase 1.5: not once it has ended, `_left`), a part in the
    queue, or a `:local` part (Read them now)."""
    try:
        model = t["model"]
    except (IndexError, KeyError):
        model = None
    return (model == CHAT_MODEL and not _left(t)) or _queued_open(t) or t["task_id"].endswith(":local")


def _col(t, key: str):
    """A column of a task row (a dict or a database row), None when the row has none."""
    try:
        return t[key]
    except (IndexError, KeyError):
        return None


# hunt phase 1.5 (review wave 3): the proof that the app's own part of a round is answered by nobody: it was made
# before this program started, and no job of it answers the part now (`_run_round` names the part while it asks it)
_STARTED = now()
_ANSWERING: set[str] = set()
_ANSWERING_LOCK = threading.Lock()


def _left(t) -> bool:
    """Hunt phase 1.5 (CHECKS-5): an open part (pending, retry) of a round that nobody answers any more, so the round
    has ended and the app may read its excerpts itself (`continue_check` takes it back first).

    - A Claude chat's part untouched (made, or last answered) for as long as a claim on the queue lasts
      (taskqueue.CLAIM_MINUTES): a chat refused once and then abandoned, or one that never sent grades.
    - The app's own part only on its own sign, never by time (a slow model may read for longer): left at "retry"
      (the app retries at once, so it was closed between two tries), or still "pending" though it was made before
      this program started; in both cases only when no job of this program asks it now (`_ANSWERING`).
    Never one that another program of ENLENS is reading (`_read_elsewhere`: a check on the command line, say),
    a part in the queue, one a program has claimed (a live claim), a `:local` part (Read them now), a person's,
    a part of a check by queue still under way (one held out of the queue until the person allows its provider: its
    claim's stage is still "judge"), or a part whose documents no longer allow the cloud (it waits for a model that
    may read it, or the person). Review wave 3: the time lapse made such waiting rounds "ended" after 30 minutes, and
    `continue_check` then deleted them."""
    if t["status"] not in ("pending", "retry") or _is_person(t) or _queued_open(t) or t["task_id"].endswith(":local"):
        return False
    if _col(t, "claim_stage") in ("terms", "rank", "judge") or (_col(t, "access") or "cloud") != "cloud":
        return False
    from .taskqueue import _cutoff

    cutoff = _cutoff()
    if _col(t, "claimed_by") and (_col(t, "claimed_at") or "") >= cutoff:
        return False
    touched = _col(t, "touched")
    if (t["model"] or "") == CHAT_MODEL:
        return bool(touched) and touched < cutoff
    with _ANSWERING_LOCK:
        if t["task_id"] in _ANSWERING:
            return False
    return (t["status"] == "retry" or (bool(touched) and touched < _STARTED)) and not _read_elsewhere(t)


READING = "reading:"   # + a task's id, in `meta`: the number of the process whose AI reads that part now (`_answering`)


def being_made(h) -> bool:
    """Whether a check (its row, with `reader`) is being made now, by this program or another."""
    with _ANSWERING_LOCK:
        return h["hyp_id"] in _ANSWERING or _read_elsewhere(h)


def _read_elsewhere(t) -> bool:
    """Whether another program of ENLENS reads this part now: the process that said so still runs, and is ENLENS's by its
    command line (a number alone may be another program's by now)."""
    try:
        pid = int(_col(t, "reader") or 0)
    except ValueError:
        return False
    if not pid or pid == os.getpid():   # (this program's own: `_ANSWERING` knows)
        return False
    from .procs import command_line

    return "enlens" in (command_line(pid) or "").lower()


@contextmanager
def _answering(ws: Workspace, task_id: str):
    """While the app's own AI reads the main part of a round: it is no round nobody answers (`_left`), here and in every
    other program that has the project open. Killed meanwhile, the note stays and its process is gone. So too for a whole
    check while it is made (`task_id`: the check's id; `check_ends.note_cut_off`)."""
    with _ANSWERING_LOCK:
        _ANSWERING.add(task_id)
    try:
        ws.set_meta(READING + task_id, os.getpid())
        yield
    finally:
        with _ANSWERING_LOCK:
            _ANSWERING.discard(task_id)
        with suppress(sqlite3.Error):   # (a busy database: the note says no more than that this program runs)
            with ws.connect() as cx:
                cx.execute("DELETE FROM meta WHERE key=?", (READING + task_id,))


def _round_status(parts: list) -> str:
    """A round's status from the parts a model answers. 0.14.3: a part no model answers (`:person`, born done) is
    neutral; it made a round whose main part failed count as done, which hid the failure ("No evidence found"). A
    model part still waiting makes the round wait; otherwise the main part decides (a `:local` part that failed
    beside an answered main part is shown on its own, see `local_failed`); a round without a main part is done when
    one of its model parts is. A round of person parts only is done: nothing is left for a model.

    Hunt phase 1 (CHECKS-5): a part whose answer was refused but that has tries left ("retry") is still open work
    when someone will answer it again: a Claude chat (the connector's submit_grades says "fix exactly these
    problems"), the queue, or the local model. The round then reads as pending ("Not finished yet"), not as a check
    that did not work. Only a part the app itself was answering stays "retry" (failed, `_status_of_rounds`): the app
    retries at once, and a backend error or Stop takes the round back, so such a part is left only when the app was
    closed between two tries, and nobody will try again; "did not work, try again" is then the answer a person can
    act on. Hunt phase 1.5: a round whose main part nobody answers any more (`_left`) has ended in the same way."""
    sts = [t["status"] for t in parts if not _is_person(t)]
    if not sts:
        return "done" if parts else "pending"
    main = _main_part(parts)
    if main is not None and _left(main):
        return "retry"  # hunt phase 1.5 (CHECKS-5): ended, nobody answers it any more (did not work; read it again)
    for s in ("retry", "pending"):
        if s in sts:
            if s == "retry" and all(_answered_again(t) for t in parts if not _is_person(t) and t["status"] == "retry"):
                return "pending"
            return s
    main = _main_part(parts)
    if main is not None and not _is_person(main):
        return main["status"]
    if "done" in sts:
        return "done"
    return "failed" if "failed" in sts else sts[-1]


def _counting(groups: list[list], statuses: list[str] | None = None) -> tuple[Callable, set[str]]:
    """0.14.3: which judgements of a check may count as evidence, as (counts(verification row) -> bool, the excerpts
    of rounds that failed). In a round whose check failed none of the AI's judgements count, a local model's for the
    same round neither: the answer says the check did not work, and the evidence must not say otherwise. A person's
    own judgement there counts when another round of the check was answered (when every round failed, nothing counts:
    the check did not work). Rows need `passage_id` and `user_verdict`; task rows need `payload_json`."""
    sts = statuses if statuses is not None else [_round_status(g) for g in groups]
    failed: set[str] = set()
    for g, st in zip(groups, sts):
        if st == "failed":
            for t in g:
                failed.update(x[0] for x in _excerpts(t))
    if not failed:
        return (lambda v: True), failed
    people_count = "done" in sts
    return (lambda v: v["passage_id"] not in failed or (people_count and bool(v["user_verdict"]))), failed


def _excerpts(t) -> list[tuple]:
    """(passage id, document id, …) of each excerpt a check task shows: from a light row (`_light_checks`), else from
    its payload."""
    if isinstance(t, dict) and "excerpts" in t:
        return t["excerpts"]
    return [(p["passage_id"], p["doc_id"]) for p in json.loads(t["payload_json"])["passages"]]


def _light_checks(ws: Workspace, claim_ids: list[str] | None = None, titles: bool = False) -> dict[str, list[dict]]:
    """The check tasks of these claims (of every claim, with None) by claim, each in the order they were made, as
    light rows: task_id, status, queued, model, `excerpts`, the (passage id, document id[, title]) of each excerpt,
    and `n`, its place among them all.
    SQLite reads the payloads (json_each) and hands over only those ids: a list of every check held each check's
    whole text in memory to count its excerpts."""
    cols = "json_extract(j.value, '$.passage_id'), json_extract(j.value, '$.doc_id')" + (
        ", json_extract(j.value, '$.title')" if titles else "")
    sql = (f"SELECT t.task_id, t.status, t.queued, t.model, t.access, t.claimed_by, t.claimed_at, t.created_at, "
           f"{_TOUCHED.format(t='t')} AS touched, {_READER.format(t='t')} AS reader, "
           f"{doc_mark_sql('t.task_id')} AS doc_mark, CASE WHEN "
           f"json_valid(t.payload_json) THEN (SELECT json_group_array(json_array({cols})) FROM "
           "json_each(t.payload_json, '$.passages') j) END AS ex FROM tasks t WHERE ")
    if claim_ids is None:
        rows = ws.query(sql + "t.kind='check' ORDER BY t.created_at, t.rowid")
    else:
        rows = []
        for cid in claim_ids:
            cond, args = tasks.check_task_ids_sql(cid)
            rows += ws.query(sql + f"+t.kind='check' AND {cond.replace('task_id', 't.task_id')} "
                             "ORDER BY t.created_at, t.rowid", args)
    stage = {r[0]: r[1] for r in ws.query("SELECT claim_id, stage FROM user_claims")} if rows else {}
    out: dict[str, list[dict]] = {}
    for n, r in enumerate(rows):
        if r["ex"] is None:  # a payload SQLite cannot read: read (and fail) as before
            ex = [tuple(x) for x in _excerpts(ws.query("SELECT payload_json FROM tasks WHERE task_id=?",
                                                       (r["task_id"],))[0])]
        else:
            ex = [tuple(x) for x in json.loads(r["ex"])]
        out.setdefault(r["task_id"].split(":")[1], []).append(
            {"task_id": r["task_id"], "status": r["status"], "queued": r["queued"], "model": r["model"], "excerpts": ex,
             "n": n, "touched": r["touched"], "reader": r["reader"], "access": r["access"], "claimed_by": r["claimed_by"],
             "claimed_at": r["claimed_at"], "created_at": r["created_at"], "doc_mark": r["doc_mark"], "claim_stage": stage.get(r["task_id"].split(":")[1])})
    return out


def _only_local(claims: list, rounds_of: Callable[[str], list]) -> bool:
    """`only_local_waits` from a hypothesis's claims ({claim_id, stage}) and their check tasks (`rounds_of`)."""
    if not claims or any(c["stage"] not in ("judge", "done", None) for c in claims):
        return False
    open_ = [t for c in claims for t in rounds_of(c["claim_id"]) if t["status"] in ("pending", "retry")]
    return bool(open_) and all(t["task_id"].endswith(":local") for t in open_)


def _is_person(t) -> bool:
    return (t["model"] or "") == PERSON


def person_only(task_rows) -> bool:
    """Whether no model read, or will read, any excerpt of these check tasks: all are for the person. Such a part names no
    model. The row may hold the name of the model chosen for the check: it is left as stored (a shared copy made by
    another ENLENS holds the same row), and passed over wherever a model is shown or exported."""
    rows = list(task_rows)
    return bool(rows) and all(_is_person(t) for t in rows)


BY_CHOICE = "by-choice"  # 0.19.8: the prompt_version of a person's row the person chose over the local model


def _person_rows(cx, task_id: str, cid: str, passages: list[dict], by_choice: bool = False) -> None:
    """The excerpts of a part no model reads: each waits for a person's judgement (no AI verdict). `by_choice`: the
    person chose to judge them instead of starting the local model (0.19.8: "Awaiting manual review").

    Hunt phase 1 (CHECKS-2): a row the person judged or commented on is kept as it is, only marked as theirs to judge
    again. `local_again` keeps such a row ("the judgement stays"), and Judge it myself pressed again wrote it anew
    without the judgement, so the excerpt lost it and it no longer counted."""
    for p in passages:
        vid = f"v{tasks._h(task_id, p['passage_id'])}"
        if cx.execute("SELECT 1 FROM verifications WHERE ver_id=? AND (COALESCE(user_verdict, '') != '' OR "
                      "COALESCE(user_note, '') != '')", (vid,)).fetchone():
            cx.execute("UPDATE verifications SET model=?, prompt_version=? WHERE ver_id=?",
                       (PERSON, BY_CHOICE if by_choice else None, vid))
            continue
        cx.execute("INSERT OR REPLACE INTO verifications(ver_id, subject_kind, subject_id, passage_id, doc_id, verdict, "
                   "confidence, quote, start, end, page, model, prompt_version) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (vid, "user_claim", cid, p["passage_id"], p["doc_id"], "not_enough_info", None, None, None, None,
                    p.get("page"), PERSON, BY_CHOICE if by_choice else None))
    from . import people

    people.refresh(cx, [cid])   # a colleague's judgement that came before the row it stands on


def _unread_row(cx, task_id: str, cid: str, p: dict) -> None:
    """The row of an excerpt a person judges that no model has read (yet): no AI judgement."""
    cx.execute("INSERT OR IGNORE INTO verifications(ver_id, subject_kind, subject_id, passage_id, doc_id, verdict, page, "
               "model) VALUES (?,?,?,?,?,?,?,?)", (f"v{tasks._h(task_id, p['passage_id'])}", "user_claim", cid,
                                                   p["passage_id"], p["doc_id"], "not_enough_info", p.get("page"), PERSON))


def _add_round(ws: Workspace, cid: str, base: str, payload: dict, model: str, main_levels=("cloud",),
               local_reader: bool = False, cx=None, provider: str | None = access.ANTHROPIC,
               hold: bool = False) -> dict[str, str]:
    """Create the parts of one round (see above). Returns {"main"|"local"|"person": task id} for the parts made.

    Stage 2 (`hold`, a check by queue): excerpts of documents marked for cloud AI that do not allow the queue's
    provider (the project allows Anthropic only, and Codex answers) wait in the round's main task when no excerpt of
    the round may go to that provider: the task is held out of the queue, the check says why, and once the person
    allows the provider the same task goes to the queue (advance_queued). When some excerpts may go, the others are
    read by the local model or the person, as before.

    Where a round of the check ended before it was read (stopped, failed), this one takes its place: what the person
    judged there and this search does not find stays in the `:person` part, and what the local model read stays."""
    if cx is None:
        with ws.connect() as c:
            return _add_round(ws, cid, base, payload, model, main_levels, local_reader, c, provider, hold)
    found = payload["passages"]
    todo, kept = take_over(ws, cx, cid, base, found)
    payload = {**payload, "passages": todo}
    if cx.execute("SELECT 1 FROM tasks WHERE task_id=?", (base + ":local",)).fetchone():
        local_reader = False   # that part is answered, or waits: further excerpts only a local AI may read are the person's
    # stage 1 of other cloud providers: for the main model's provider (Claude's routes: Anthropic)
    lv = access.levels(cx, [p["doc_id"] for p in payload["passages"]], provider=provider)
    # 0.13.7: an add-on's floor for the check's own text (access.register_floor) goes with every excerpt, so each is
    # read by a model allowed to read both, and not by the main model on its document's setting alone
    beside = access.floor(cx, payload, provider=provider)
    chosen = beside0 = None
    if hold and provider is not None:
        chosen = access.levels(cx, [p["doc_id"] for p in payload["passages"]], provider=None)
        beside0 = access.floor(cx, payload, provider=None)
    main, local, person, held = [], [], [], []
    for p in payload["passages"]:
        level = access.most([lv.get(p["doc_id"], "none"), beside])
        if level in main_levels:
            main.append(p)
        elif chosen is not None and access.most([chosen.get(p["doc_id"], "none"), beside0]) == "cloud":
            held.append(p)   # the provider is not allowed yet (stage 2): see above
        elif level == "local" and local_reader:
            local.append(p)
        else:
            person.append(p)
    if held:
        if main:
            (local if local_reader else person).extend(held)
        else:
            main = held
    person += kept
    total = len(found) + len(kept)
    out: dict[str, str] = {}
    for key, tid, ps in (("main", base, main), ("local", base + ":local", local), ("person", base + ":person", person)):
        if not ps:
            continue
        pl = {**payload, "passages": ps}
        if len(ps) < total and key != "person":
            pl["read_elsewhere"] = total - len(ps)  # told to the model, so a summary does not speak for them
        if key == "person":
            if cx.execute("SELECT 1 FROM tasks WHERE task_id=?", (tid,)).fetchone():
                continue
            _for_person(cx, cid, tid, pl)
        else:
            tasks._insert_task(cx, tid, "check", model, pl)
            carry(cx, cid, tid, ps)
        out[key] = tid
    return out


def _for_person(cx, cid: str, task_id: str, payload: dict) -> None:
    """Give these excerpts to the person: a round's `:person` part, made, or with them added to it."""
    ps, there = payload["passages"], cx.execute("SELECT payload_json FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    if there:
        old = json.loads(there[0])
        have = {p["passage_id"] for p in old["passages"]}
        ps = [p for p in ps if p["passage_id"] not in have]
        cx.execute("UPDATE tasks SET payload_json=? WHERE task_id=?",
                   (json.dumps({**old, "passages": old["passages"] + ps}, ensure_ascii=False), task_id))
    else:
        cx.execute("INSERT INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, created_at, "
                   "queued, access) VALUES (?,?,?,?,?,'done',0,?,0,'none')",
                   (task_id, "check", PERSON, None, json.dumps(payload, ensure_ascii=False), now()))
        set_doc_mark(cx, task_id)
    _person_rows(cx, task_id, cid, ps)
    carry(cx, cid, task_id, ps)


def _to_person(ws: Workspace, task_id: str, by_choice: bool = False) -> None:
    """A local part whose local model is not there (or, `by_choice`, that the person chose to judge rather than start
    the local model): its excerpts wait for a person's judgement instead."""
    with ws.connect() as cx:
        t = cx.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        if t is None or t["status"] == "done":
            return
        payload = json.loads(t["payload_json"])
        cid = payload["subject_id"]
        cx.execute("DELETE FROM results WHERE task_id=?", (task_id,))
        cx.execute("UPDATE tasks SET status='done', model=?, attempts=0, queued=0, claimed_by=NULL WHERE task_id=?",
                   (PERSON, task_id))
        _person_rows(cx, task_id, cid, payload["passages"], by_choice)


def moved_words(m: dict, who: str) -> str:
    """The note for one move of `_split_held` (bug hunt, phase 2, QR-2, QR-4)."""
    def n(k: int) -> str:
        return f"{k} {'excerpt' if k == 1 else 'excerpts'}"
    said = []
    if m.get("local"):
        said.append(f"{n(m['local'])} {'waits' if m['local'] == 1 else 'wait'} for your local model (its Start)")
    if m.get("person"):
        said.append(f"{n(m['person'])} {'waits' if m['person'] == 1 else 'wait'} for your judgement")
    text = "A document's AI setting changed while this check waited: " + " and ".join(said)
    if m.get("whole") and m.get("person"):
        text += " (all the excerpts of this part, also those the cloud may still read)"
    if m.get("kept"):
        text += f"; the other {n(m['kept'])} {'stays' if m['kept'] == 1 else 'stay'} with {who}"
    return text


def _split_held(ws: Workspace, task_id: str, prov) -> dict | str | None:
    """Bug hunt, phase 2 (QR-2): an open main part of a round of a check by queue, out of the queue because a document's
    own setting (or cap) now keeps some of its excerpts from every cloud AI (held_parts: "setting"). Its excerpts are
    sorted again as `_add_round` sorts a new round, by who may read them NOW, in one write transaction: those the queue's
    provider may read stay in the part, which goes back to the queue (`replace_task`); the others go to the round's
    `:local` part when a local model is chosen and their documents allow it (it waits for the local model's own Start),
    else to the person (the round's `:person` part, or the main part itself when nothing is left for the cloud). The
    move is recorded on the part (`moved_out`: counts only, for the follower and the page). Returns the move, "whole"
    when the round already has an answered `:person` part (or an answered `:local` one) that would have to grow (the
    caller then hands the whole part to the person, as before), or None when the part is no longer open and free."""
    base = task_id
    with ws.connect() as cx:   # BEGIN IMMEDIATE: a setting change (set_documents and its relabel: one transaction) is
        t = cx.execute("SELECT * FROM tasks WHERE task_id=?", (base,)).fetchone()   # wholly before or after this
        if t is None or t["status"] not in ("pending", "retry") or t["queued"] or (t["claimed_by"] or ""):
            return None
        payload = json.loads(t["payload_json"])
        ps, cid = payload["passages"], payload["subject_id"]
        docs = [p["doc_id"] for p in ps]
        now_q = access.levels(cx, docs, provider=prov)          # as the queue reads them now, each cap counted
        beside = access.floor(cx, payload, provider=prov)       # the hypothesis's own words (a check from a document)
        cloud = {p["passage_id"] for p in ps if access.most([now_q.get(p["doc_id"], "none"), beside]) == "cloud"}
        keep = [p for p in ps if p["passage_id"] in cloud]
        rest = [p for p in ps if p["passage_id"] not in cloud]
        if not rest:
            return None   # readable again: `back` puts it in the queue at the next look
        mine = access.levels(cx, docs, provider=None, budget=False)   # as the person chose them: for the local model
        beside0 = access.floor(cx, payload, provider=None)
        loc = cx.execute("SELECT status, model, claimed_by FROM tasks WHERE task_id=?", (base + ":local",)).fetchone()
        per = cx.execute("SELECT 1 FROM tasks WHERE task_id=?", (base + ":person",)).fetchone()
        local_ok = _local_configured()
        to_local = [p for p in rest if local_ok and access.most([mine.get(p["doc_id"], "none"), beside0]) != "none"]
        if to_local and loc is not None and (loc["status"] not in ("pending", "retry") or loc["claimed_by"]):
            to_local = []   # QR2-1: a `:local` part that is answered, or that the local model is reading now, is not grown
        to_person = [p for p in rest if p not in to_local]   # (its newcomers go to the person: stricter, never looser)
        if keep and to_person and per is not None and _person_judged(cx, cid, base + ":person"):
            return "whole"   # a `:person` part the person judged in is never written again (it may have travelled to a colleague)
        total = len(ps) + int(payload.get("read_elsewhere") or 0)
        move = {"kept": len(keep), "local": len(to_local), "person": len(to_person), "at": now()}
        marks = list(payload.get("moved_out") or []) + [move]
        plain = {k: v for k, v in payload.items() if k not in ("moved_out", "read_elsewhere")}
        if to_local:
            tid = base + ":local"
            with tasks.queueing(False):   # a `:local` part never enters the queue
                if loc is None:
                    tasks._insert_task(cx, tid, "check", t["model"],
                                       {**plain, "passages": to_local, "read_elsewhere": total - len(to_local)})
                else:
                    old = json.loads(cx.execute("SELECT payload_json FROM tasks WHERE task_id=?", (tid,)).fetchone()[0])
                    seen = {p["passage_id"] for p in old["passages"]}
                    both = old["passages"] + [p for p in to_local if p["passage_id"] not in seen]
                    tasks.replace_task(cx, tid, "check", loc["model"],
                                       {**old, "passages": both, "read_elsewhere": total - len(both)})
        if keep:
            pl = {**plain, "passages": keep, "moved_out": marks}
            if len(keep) < total:
                pl["read_elsewhere"] = total - len(keep)
            tasks.replace_task(cx, base, "check", t["model"], pl)   # relabelled; back in the queue if the queue may read it
            if to_person and per is None:
                cx.execute("INSERT INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, "
                           "created_at, queued, access) VALUES (?,?,?,?,?,'done',0,?,0,'none')",
                           (base + ":person", "check", PERSON, None,
                            json.dumps({**plain, "passages": to_person}, ensure_ascii=False), now()))
                _person_rows(cx, base + ":person", cid, to_person)
                set_doc_mark(cx, base + ":person")
            elif to_person:   # QR2-2: the round's `:person` part nobody judged in grows with the newcomers
                old = json.loads(cx.execute("SELECT payload_json FROM tasks WHERE task_id=?", (base + ":person",)).fetchone()[0])
                seen = {p["passage_id"] for p in old["passages"]}
                new_p = [p for p in to_person if p["passage_id"] not in seen]
                cx.execute("UPDATE tasks SET payload_json=? WHERE task_id=?",
                           (json.dumps({**old, "passages": old["passages"] + new_p}, ensure_ascii=False), base + ":person"))
                _person_rows(cx, base + ":person", cid, new_p)
        else:   # nothing left for the cloud: the part itself waits for the person, with the excerpts no local model reads
            cx.execute("DELETE FROM results WHERE task_id=?", (base,))
            cx.execute("UPDATE tasks SET payload_json=?, status='done', model=?, attempts=0, queued=0, queued_at=NULL, "
                       "claimed_by=NULL, claimed_at=NULL, access='none' WHERE task_id=?",
                       (json.dumps({**plain, "passages": to_person, "moved_out": marks}, ensure_ascii=False), PERSON, base))
            _person_rows(cx, base, cid, to_person)
        # an excerpt somebody judged takes the judgement with it into the part it went to
        for tid, moved in ((base + ":local", to_local), (base + ":person" if keep else None, to_person)):
            if tid:
                cx.executemany("DELETE FROM verifications WHERE ver_id=?",
                               [(f"v{tasks._h(base, p['passage_id'])}",) for p in moved])
                carry(cx, cid, tid, moved)
    return move


def _whole_to_person(ws: Workspace, task_id: str) -> None:
    """The old hand-over, said truly (bug hunt, phase 2, QR-2): a part whose round already holds an answered part that would
    have to grow goes whole to the person, and its `moved_out` says so (all its excerpts, also those the cloud may read)."""
    n = len(json.loads(ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (task_id,)) or "{}").get("passages") or [])
    _to_person(ws, task_id)
    with ws.connect() as cx:
        row = cx.execute("SELECT payload_json FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        if row is not None:
            pl = json.loads(row[0])
            pl["moved_out"] = list(pl.get("moved_out") or []) + [{"kept": 0, "local": 0, "person": n, "whole": True, "at": now()}]
            cx.execute("UPDATE tasks SET payload_json=? WHERE task_id=?", (json.dumps(pl, ensure_ascii=False), task_id))


def judge_local_yourself(ws: Workspace, hyp_id: str) -> int:
    """0.19.8: the excerpts of a check that wait for the local model (documents marked Only a local AI) wait for the
    person instead: they would rather judge them than start the model ("Judge it myself"). Still no model reads them.
    Returns the number of excerpts handed over. The tasks of the AI mix that wait for the local model are left alone:
    they are not excerpts of such documents, and Claude Code answers them when no local model does."""
    rows = [r for r in local_waiting(ws, [hyp_id], retry_failed=True) if not r.get("mix")]
    for r in rows:
        _to_person(ws, r["task_id"], by_choice=True)
    return sum(r["passages"] for r in rows)


def local_again(ws: Workspace, hyp_id: str) -> int:
    """0.19.12: the way back from `judge_local_yourself` ("I changed my mind"): the parts the person chose to judge
    instead of starting the local model wait for the local model again. An excerpt the person judged or commented on
    keeps its row, so the judgement stays and still counts over the model's; the others lose their empty row, as
    before they were handed over. Returns the number of excerpts handed back (0 when none were by choice)."""
    claims = [r["claim_id"] for r in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hyp_id,))]
    n = 0
    with ws.connect() as cx:
        for cid in claims:
            for t in _check_tasks(ws, cid):
                if not (t["task_id"].endswith(":local") and _is_person(t)):
                    continue
                rows = cx.execute("SELECT ver_id, passage_id, prompt_version, user_verdict, user_note FROM "
                                  "verifications WHERE subject_kind='user_claim' AND subject_id=? AND model=?",
                                  (cid, PERSON)).fetchall()
                ids = {p["passage_id"] for p in json.loads(t["payload_json"])["passages"]}
                mine = [r for r in rows if r["passage_id"] in ids]
                if not mine or any(r["prompt_version"] != BY_CHOICE for r in mine):
                    continue  # no model may read these (or a part from before 0.19.8): not the person's choice
                for r in mine:
                    judged = r["user_verdict"] or r["user_note"] or cx.execute(
                        "SELECT 1 FROM judgements WHERE claim_id=? AND passage_id=?", (cid, r["passage_id"])).fetchone()
                    if not judged:
                        cx.execute("DELETE FROM verifications WHERE ver_id=?", (r["ver_id"],))
                main = cx.execute("SELECT model FROM tasks WHERE task_id=?", (t["task_id"][:-len(":local")],)).fetchone()
                cx.execute("UPDATE tasks SET status='pending', model=?, attempts=0, queued=0, claimed_by=NULL "
                           "WHERE task_id=?", (main[0] if main and main[0] != PERSON else "local", t["task_id"]))
                n += len(ids)
    return n


def _part_counts(ws: Workspace, parts: dict[str, str]) -> dict[str, int]:
    out = {}
    for key, tid in parts.items():
        pl = ws.scalar("SELECT payload_json FROM tasks WHERE task_id=?", (tid,))
        out[key] = len(json.loads(pl)["passages"]) if pl else 0
    return out


def _grade_text(n: dict[str, int], main_is_claude: bool) -> str:
    who = "Claude" if main_is_claude else "The AI"
    bits = []
    if n.get("main"):
        bits.append(f"{who} is reading the {n['main']} excerpts" if not (n.get("local") or n.get("person"))
                    else f"{who} is reading {n['main']} {'excerpt' if n['main'] == 1 else 'excerpts'}")
    if n.get("local"):
        bits.append(f"the local model reads {n['local']} from documents marked Only a local AI")
    if n.get("person"):
        bits.append(f"{n['person']} {'waits' if n['person'] == 1 else 'wait'} for your judgement")
    text = "; ".join(bits)
    return text[:1].upper() + text[1:] if text else ""


def _run_round(ws: Workspace, parts: dict[str, str], backend, model: str, readers, say=lambda *a, **k: None) -> bool:
    """Answer the parts of a round: the main one with the main model, the local one with the local model (or, when
    it cannot be reached, it waits for a person). Returns whether the main part's answer was accepted (True when
    there is none). Backend errors of the main model propagate."""
    ok = True
    if "main" in parts:
        with _answering(ws, parts["main"]):
            ok, _errs = tasks.run_one(ws, parts["main"], backend, model)
    if "local" in parts:
        if readers is not None and readers.defers():
            # 0.19.13: in a job of the app the local part waits for the local model's own Start, and is read beside
            # Claude's once it is pressed (the job waits for it at its end: `_local_after`). A check under Claude is
            # Claude's work too, so its local part never starts by itself.
            tid = parts["local"]
            # bug hunt, phase 2 (Q3): `still` is the very test `_read_local_part` makes first: a part done elsewhere (Judge it
            # myself, Read them now) is no longer waited for, so the job's count goes to 0 and the job ends
            readers.later(lambda: _read_local_part(ws, tid, readers, say),
                          n=_part_counts(ws, {"local": tid})["local"], noun="excerpt", mixed=True, ws=ws,
                          still=lambda: ws.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,)) not in (None, "done"))
        else:
            _read_local_part(ws, parts["local"], readers, say)
    return ok


def _shared_in_job(backend, model: str):
    """0.19.13: one Readers for every part of a further round in a job of the app (its local parts wait for one Start
    and are read after Claude's); None outside the app, where each part has its own, as before."""
    from .localgate import GATE

    return access.Readers(backend, model) if GATE.get() is not None else None


def _local_after(readers) -> None:
    """0.19.13: wait for the local parts a check handed to the job's local gate (read once the person starts the local
    model). Stopped meanwhile, the first round of a check keeps them waiting for the local model, and the check keeps
    what Claude read; a further round is reset instead (`_undo_unread`)."""
    if readers is not None:
        readers.drain()


def _was_stopped(should_stop: Callable[[], bool] | None, readers=None) -> bool:
    """Whether the job was stopped (its own Stop, or the Stop the backend was wired to)."""
    try:
        if should_stop is not None and should_stop():
            return True
    except Exception:  # noqa: BLE001
        pass
    return readers is not None and readers.stopped()


def _drop_parts(cx, tids: list[str]) -> None:
    """Remove parts of a round: their tasks, answers, excerpts and document marks, and a second opinion of them."""
    tids = [t for t in tids if t]
    for tid in tids:
        pl = cx.execute("SELECT payload_json FROM tasks WHERE task_id=?", (tid,)).fetchone()
        for p in (json.loads(pl[0])["passages"] if pl else []):
            cx.execute("DELETE FROM verifications WHERE ver_id=?", (f"v{tasks._h(tid, p['passage_id'])}",))
        # second:<part>:<model>; the main part's prefix also starts its local and person parts' ids, kept unless dropped
        head = f"second:{tid}:"
        seconds = [r[0] for r in cx.execute("SELECT task_id FROM tasks WHERE substr(task_id, 1, ?) = ?", (len(head), head))
                   if not any(r[0].startswith(f"{head}{s}:") for s in ("local", "person"))
                   or any(r[0].startswith(f"second:{o}:") for o in tids if o != tid)]
        for t in [tid, *seconds]:
            cx.execute("DELETE FROM results WHERE task_id=?", (t,))
            cx.execute("DELETE FROM tasks WHERE task_id=?", (t,))
            cx.execute("DELETE FROM meta WHERE key=?", (DOC_MARK + t,))   # made again under this id: a new mark (added_since)


def _person_judged(cx, cid: str, tid: str) -> bool:
    """Whether the person judged or commented on an excerpt of a part that waits for them."""
    pl = cx.execute("SELECT payload_json FROM tasks WHERE task_id=?", (tid,)).fetchone()
    for p in (json.loads(pl[0])["passages"] if pl else []):
        row = cx.execute("SELECT user_verdict, user_note FROM verifications WHERE ver_id=?",
                         (f"v{tasks._h(tid, p['passage_id'])}",)).fetchone()
        if (row is not None and (row[0] or row[1])) or cx.execute(
                "SELECT 1 FROM judgements WHERE claim_id=? AND passage_id=?", (cid, p["passage_id"])).fetchone():
            return True
    return False


def _undo_unread(ws: Workspace, cid: str, parts: dict[str, str], terms_before: str | None = None) -> bool:
    """0.19.17: Stop resets a further round of a check (Read it, Read these, Read more excerpts, Search with other
    words): what no model read is taken back, as if it had not been asked, so the page shows the button that asked it
    again instead of a panel that waits for a model (the owner's rule: after Stop, start again by its own click; a
    document's AI setting changed meanwhile then decides who reads it). Nothing read: the whole round goes, and the
    search words it added with it. Claude read its part: that stays, and only the local part that waits goes. A
    judgement of the person stays. Returns whether anything was taken back."""
    with ws.connect() as cx:
        st = {}
        for key, tid in parts.items():
            row = cx.execute("SELECT status FROM tasks WHERE task_id=?", (tid,)).fetchone()
            if row is not None:
                st[key] = row[0]
        if not st or st.get("local") in ("done", "failed"):
            return False   # gone already, or the local model has read it: kept
        if st.get("main") in ("done", "failed"):
            if st.get("local") not in ("pending", "retry"):
                return False
            take_back_parts(cx, cid, [parts["local"]])
            return True
        if "person" in st and _person_judged(cx, cid, parts["person"]):
            drop = [parts[k] for k in ("main", "local") if k in st]
        else:
            drop = [parts[k] for k in st]
            if terms_before is not None:
                cx.execute("UPDATE user_claims SET terms_json=? WHERE claim_id=?", (terms_before, cid))
        if not drop:
            return False
        take_back_parts(cx, cid, drop)
        return True


def _undo_rounds(ws: Workspace, made: list[tuple[str, dict]]) -> bool:
    """`_undo_unread` for every round a job made; whether anything was taken back."""
    undone = False
    for cid, parts in made:
        try:
            undone = _undo_unread(ws, cid, parts) or undone
        except Exception:  # noqa: BLE001 - one round that cannot be reset never keeps the others waiting
            pass
    return undone


@contextmanager
def _reading(ws: Workspace, task_id: str):
    """Bug hunt, phase 2 (QR2-1): a `:local` part is taken (its `claimed_by`) while the local model reads it. `replace_task`
    takes the claim away when the part's text changes, and `tasks.run_one(claim=…)` then stores no answer: the model's answer
    for the text it saw is never written against another text. `_split_held` does not grow a part that is taken."""
    claim = _new_id("l")
    with ws.connect() as cx:
        cx.execute("UPDATE tasks SET claimed_by=?, claimed_at=? WHERE task_id=? AND status IN ('pending', 'retry')",
                   (claim, now(), task_id))
    try:
        yield claim
    finally:
        with ws.connect() as cx:
            cx.execute("UPDATE tasks SET claimed_by=NULL, claimed_at=NULL WHERE task_id=? AND claimed_by=?", (task_id, claim))


def _read_local_part(ws: Workspace, task_id: str, readers, say=lambda *a, **k: None) -> None:
    """The local part of a round, with the local model (or, when it cannot be reached, it waits for a person)."""
    from .llm import BackendError, MemoryShort

    if ws.scalar("SELECT status FROM tasks WHERE task_id=?", (task_id,)) in (None, "done"):
        return  # removed with its check (stopped by a problem), or read meanwhile ("Read them now")
    with ws.connect() as cx:   # bug hunt, phase 2 (QR-5): its documents' settings of now, as run_local_parts (before any model)
        access.relabel(cx, [task_id])
        lv = cx.execute("SELECT access FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    if lv and lv[0] == "none":
        _to_person(ws, task_id)
        say("note", "A document of these excerpts is marked No AI now: they wait for your judgement", {"keep": True})
        return
    got = readers.local() if readers is not None else None
    if got is not None and readers.memory_short:
        return  # 0.13.11: no room for the local model earlier in this check: these excerpts wait as well
    if got is None:
        _to_person(ws, task_id)
        if readers is not None and readers.local_problem:
            say("note", f"The local model could not be used ({readers.local_problem}); those excerpts wait for "
                        "your judgement", {})
        return
    n = _part_counts(ws, {"local": task_id})["local"]
    try:
        with _reading(ws, task_id) as claim:
            lok, _errs = tasks.run_one(ws, task_id, got[0], got[1], claim=claim)
        readers.read += 1
        if not lok:  # 0.11.1: said on the progress and the result, instead of passing in silence
            say("note", "The local model's answers for the excerpts of documents marked Only a local AI could "
                        "not be used; they are shown without a judgement", {})
    except MemoryShort as e:
        # 0.13.11: not loaded on a computer without room for it; the excerpts wait ("Read them now"; 0.19.13: or
        # the local side's Start it anyway, in a job of the app)
        readers.memory_short = e
        say("note", f"{e} {_waiting_words(n)}", {"keep": True})
    except tasks.NotHeld:   # the part's text changed while the model read it (QR2-1): its answer is not stored; it is read again
        say("note", "These excerpts changed while the local model read them: it reads them again", {"keep": True})
    except access.AccessError:   # the guard stopped it: no model may read these excerpts now (QR-5)
        _to_person(ws, task_id)
        say("note", "No model may read these excerpts now: they wait for your judgement", {"keep": True})
    except BackendError as e:
        if readers.stopped():
            raise
        _to_person(ws, task_id)
        say("note", f"The local model could not be reached ({e}); those excerpts wait for your judgement", {})


def _waiting_words(n: int) -> str:
    return (f"The {n} {'excerpt' if n == 1 else 'excerpts'} from documents marked Only a local AI "
            f"{'waits' if n == 1 else 'wait'}: the result has Read them now, or judge {'it' if n == 1 else 'them'} "
            "yourself.")


def local_waiting(ws: Workspace, hyp_ids: list[str] | None = None, retry_failed: bool = False) -> list[dict]:
    """The local parts of rounds that wait for the local model ({"task_id", "status", "passages"}): made by a check
    by queue or in a Claude chat, or left waiting when the computer had no room for the model (0.13.11). With
    `retry_failed`, also those whose answers could not be used."""
    # the open check tasks (the index on kind and status finds them), each with its hypothesis in the same query and
    # its excerpts counted by SQLite, not one parse and one query per part
    sts = "'pending', 'retry'" + (", 'failed'" if retry_failed else "")
    rows = ws.query("SELECT t.task_id, t.status, json_array_length(t.payload_json, '$.passages') AS n, u.hyp_id "
                    "FROM tasks t LEFT JOIN user_claims u ON u.claim_id=json_extract(t.payload_json, '$.subject_id') "
                    f"WHERE t.kind='check' AND t.status IN ({sts}) AND substr(t.task_id, -6) = ':local'")
    out = [{"task_id": r["task_id"], "status": r["status"], "passages": int(r["n"] or 0)} for r in rows
           if hyp_ids is None or r["hyp_id"] in hyp_ids]
    return out + _mix_waiting(ws, hyp_ids)


def _mix_waiting(ws: Workspace, hyp_ids: list[str] | None = None) -> list[dict]:
    """0.18.1 (I1): the tasks of these checks the AI mix gives the local model first (search words, splitting, or
    judging excerpts under Mostly local) and that wait for it, as `local_waiting` rows ("mix": True)."""
    from .home import load_settings

    kinds = sorted(routing.mix_kinds(load_settings()) & {"decompose", "expand", "check"})
    if not kinds:
        return []
    rows = ws.query(f"SELECT t.task_id, t.status, t.kind, json_array_length(t.payload_json, '$.passages') AS n, "
                    "COALESCE(u.hyp_id, h.hyp_id) AS hyp_id FROM tasks t "
                    "LEFT JOIN user_claims u ON u.claim_id=COALESCE(json_extract(t.payload_json, '$.subject_id'), "
                    "json_extract(t.payload_json, '$.claim_id')) "   # (search words name their claim as `claim_id`)
                    "LEFT JOIN hypotheses h ON t.task_id='decompose:' || h.hyp_id "
                    f"WHERE t.kind IN ({','.join('?' * len(kinds))}) AND t.status IN ('pending', 'retry') "
                    "AND COALESCE(t.step, 0)=0 AND t.forced_model IS NULL AND COALESCE(t.access, 'cloud')='cloud' "
                    "AND (t.claimed_by IS NULL OR t.claimed_by='') AND substr(t.task_id, -6) NOT IN (':local', 'person')",
                    kinds)
    if hyp_ids is not None:
        wanted = set(hyp_ids)
        rows = [r for r in rows if r["hyp_id"] in wanted]
    return [{"task_id": r["task_id"], "status": r["status"], "passages": max(1, int(r["n"] or 0)), "mix": True}
            for r in rows]


def run_local_parts(ws: Workspace, hyp_ids: list[str] | None = None, readers=None, retry_failed: bool = False,
                    on_start: Callable[[str, int], None] | None = None) -> int:
    """Answer the local parts of rounds that wait (made by a check by queue or in a Claude chat), with the local model
    for restricted documents; without one they wait for a person. With `retry_failed` ("Read them now" on the
    result, 0.11.1) a local part whose answers could not be used is tried again. Returns the number of parts handled.

    0.13.11: the model is not loaded when this computer has clearly too little memory free for it: the parts keep
    waiting, and `readers.memory_short` says why. `on_start(model, excerpts)` is called before the model starts."""
    from .llm import BackendError, MemoryShort

    if readers is None:
        readers = access.Readers(None, "")
    rows = local_waiting(ws, hyp_ids, retry_failed)
    if not rows:
        return 0
    got = readers.local()
    if got is not None:
        try:
            if hasattr(got[0], "check_memory"):
                got[0].check_memory(got[1])
        except MemoryShort as e:
            readers.memory_short = e
            return 0
        except BackendError:
            pass  # said by the task itself, below
        if on_start is not None:
            on_start(got[1], sum(r["passages"] for r in rows))
    n = 0
    gate = getattr(readers, "gate", None)
    # 0.19.13: the job's local side counts down what is left as it is read (excerpts, or tasks of the AI mix), so a
    # finished read says none wait any more
    excerpts_left = any(not r.get("mix") for r in rows)   # (QR2 note: the excerpt count does not hold the mix's tasks: not two kinds as one number)
    left = sum(r["passages"] for r in rows if not r.get("mix")) or sum(1 for r in rows if r.get("mix"))
    if gate is not None and got is not None:
        gate.involve(waiting=left, noun="task" if all(r.get("mix") for r in rows) else "excerpt")

    def counted(r) -> None:
        nonlocal left
        left = max(0, left - (1 if r.get("mix") else r["passages"])) if not (excerpts_left and r.get("mix")) else left
        if gate is not None and got is not None:
            gate.involve(waiting=left)

    for r in rows:
        if got is not None and gate is not None and not gate.is_open and gate.state != "auto":
            break  # 0.19.13: the local side's Stop: the rest waits for its Start again
        if r.get("mix"):  # 0.18.1 (I1, I2): the local model first; Claude when it is unsure, or when there is none
            if got is None:
                with ws.connect() as cx:
                    cx.execute("UPDATE tasks SET step=1 WHERE task_id=? AND COALESCE(step, 0)=0", (r["task_id"],))
                    tasks.mark_queued(cx, [r["task_id"]])
                readers.to_claude += 1
            else:
                try:
                    how = tasks.answer_locally_first(ws, r["task_id"], got[0], got[1])
                    if how == "retry":  # no answer of the local model passed: Claude Code answers it
                        readers.to_claude += 1
                    else:  # it stands, or counts until Claude has read it again
                        readers.mix_read += 1
                except MemoryShort as e:
                    readers.memory_short = e
                    return n
            n += 1
            counted(r)
            continue
        with ws.connect() as cx:
            if r["status"] == "failed":
                cx.execute("UPDATE tasks SET status='pending', attempts=0 WHERE task_id=?", (r["task_id"],))
            # the setting of its documents now: one marked No AI since it was made goes to the person, not the model
            access.relabel(cx, [r["task_id"]])
            lv = cx.execute("SELECT access FROM tasks WHERE task_id=?", (r["task_id"],)).fetchone()
        if got is None or (lv and lv[0] == "none"):
            _to_person(ws, r["task_id"])
        else:
            try:
                with _reading(ws, r["task_id"]) as claim:
                    tasks.run_one(ws, r["task_id"], got[0], got[1], claim=claim)
                readers.read += 1
            except tasks.NotHeld:   # its text changed while the model read it (QR2-1): not stored, read again at the next Start
                pass
            except MemoryShort as e:
                readers.memory_short = e
                return n
            except access.AccessError:  # the guard stopped this part: no model may read it; the others go on
                _to_person(ws, r["task_id"])
            except BackendError as e:
                if readers.stopped():
                    raise  # 0.13.11: stopped, the part keeps waiting for the local model
                readers.local_problem = str(e)  # said on the progress
                _to_person(ws, r["task_id"])
        n += 1
        counted(r)
    return n


def only_local_waits(ws: Workspace, hyp_id: str) -> bool:
    """0.13.11: whether all a check still waits for is the local model (the excerpts of documents marked Only a local
    AI): Claude (Code) has done its part. A check by queue counts once its parts are past choosing excerpts."""
    claims = ws.query("SELECT claim_id, stage FROM user_claims WHERE hyp_id=?", (hyp_id,))
    return _only_local(claims, lambda cid: _check_tasks(ws, cid))


def _held_in(ws: Workspace, rows: list, prov) -> list[dict]:
    """`held_parts` for the check tasks of one claim at the stage `judge` (`rows`: `_check_tasks`); `prov`: the queue's
    provider (tasks.queue_provider())."""
    out = []
    for t in rows:
        if t["status"] not in ("pending", "retry") or t["queued"] or t["task_id"] != round_base(t["task_id"]) \
                or (t["claimed_by"] or ""):
            continue
        docs = sorted({p["doc_id"] for p in json.loads(t["payload_json"])["passages"]})
        cx = ws._conn()   # (a read: no write transaction, N-e)
        mine = access.levels(cx, docs, provider=prov, budget=False)
        chosen = access.levels(cx, docs, provider=None, budget=False)
        now = access.levels(cx, docs, provider=prov)   # with each document's cap, as the queue reads it
        if all(now.get(d) == "cloud" for d in docs):
            # allowed since the queue last looked (the person allowed the provider a moment ago): not held, it
            # goes to the queue at the next advance. Read as "setting", it went to the person for good
            continue
        why = "provider" if any(chosen.get(d) == "cloud" and mine.get(d) != "cloud" for d in docs) else "setting"
        if why == "provider" and prov is not None:
            from .teamproviders import allows as team_allows

            try:
                if not team_allows(ws._conn(), prov):
                    why = "limit"
            except Exception:  # noqa: BLE001 - read as the person's own consent
                pass
        out.append({"task_id": t["task_id"], "passages": len(json.loads(t["payload_json"])["passages"]),
                    "why": why})
    return out


def held_parts(ws: Workspace, hyp_ids: list[str]) -> list[dict]:
    """Stage 2: the parts of these checks by queue held out of the queue: open main parts of a round not in the queue
    because a document in them may not be read by the queue's provider now. Each {"task_id", "passages", "why"}:
    "provider" (its documents are marked for cloud AI but do not allow that provider: allowing it lets the check go
    on), "limit" (I7 stage 3: they would, but the owner's limit of the providers the team may use leaves that provider
    out: the note says so, teamproviders.note), or "setting" (a document's setting or cap keeps it from any cloud AI
    now); and a split or search-words task held the same way (`step`: "split" or "terms", `passages` 0)."""
    if not hyp_ids:
        return []
    prov = tasks.queue_provider()
    out = []
    for (cid,) in ws.query(f"SELECT claim_id FROM user_claims WHERE stage='judge' AND hyp_id IN "
                           f"({','.join('?' * len(hyp_ids))})", list(hyp_ids)):
        out += _held_in(ws, _check_tasks(ws, cid), prov)
    for hid in hyp_ids:   # (QR-3) a split or search words held the same way; one a person's own setting keeps is skipped by `advance`
        steps = [f"decompose:{hid}"] + [f"expand:{c}" for (c,) in ws.query(
            "SELECT claim_id FROM user_claims WHERE hyp_id=? AND stage='terms'", (hid,))]
        for tid in steps:
            h = _held_step(ws, tid, prov)
            if h is not None and h["why"] in ("provider", "limit"):
                out.append(h)
    return out


def _readers(backend, model: str, readers=None):
    return readers if readers is not None else access.Readers(backend, model)


_MAIN = object()  # _run_check: the hypothesis's own words go to the main model


def _own_level(ws: Workspace, hyp_id: str, provider: str | None = None) -> str:
    """0.19.0 (N3): how far the hypothesis's own words may go, by the floors for its text (`access.floor`): a check
    started from a document's text keeps that document's AI setting, an add-on's draft its own; `cloud` otherwise."""
    return access.floor(ws._conn(), {"hyp_id": hyp_id}, provider=provider)


def _own_reader(ws: Workspace, hyp_id: str, readers):
    """0.19.0 (N3): (backend, model) that may read the hypothesis's own words to split it or to propose search words:
    the main model, the local model for restricted documents, or None (no model may: it is checked as written, with
    its own words)."""
    lv = _own_level(ws, hyp_id, readers.provider)
    if lv in readers.main_levels:
        return readers.backend, readers.model
    return readers.for_level(lv)


NO_MODEL_SPLIT = "Checked as written: no model you have may read words from its document"
NO_MODEL_TERMS = "Searching with the words of the hypothesis only: no model you have may read words from its document"


def _used(backend, model: str) -> str:
    return "baseline" if getattr(backend, "name", "") == "baseline" else model


def _stopper(should_stop: Callable[[], bool] | None) -> Callable[[], None]:
    def check() -> None:
        if should_stop and should_stop():
            from .llm import BackendError

            raise BackendError("Stopped.")
    return check


MAX_PARTS = 6


clean_terms = schema.clean_terms


def _given_parts(parts, text: str) -> list[dict]:
    """Parts a person reviewed before the check ("Look before checking"): each a sentence of its own."""
    out = []
    for i, p in enumerate(parts or []):
        t = p.get("text") if isinstance(p, dict) else p
        t = " ".join(str(t or "").split())
        if not t:
            continue
        try:
            t = _clean(t)
        except ValueError:
            raise ValueError(f"Part {i + 1} is too short: write each part as a sentence (at least 10 characters).") from None
        role = p.get("role") if isinstance(p, dict) else None
        from .schema import PART_ROLES

        out.append({"text": t, "role": role if role in PART_ROLES else None})
    if not out:
        raise ValueError("Give at least one part to check.")
    if len(out) > MAX_PARTS:
        raise ValueError(f"At most {MAX_PARTS} parts.")
    if len(out) == 1:
        return [{"text": out[0]["text"], "role": None, "part": 0}]
    return [{**p, "part": i} for i, p in enumerate(out, 1)]


def check_hypothesis(ws: Workspace, text: str, backend, model: str, framework: str | None = None,
                     code: str | None = None, k: int = 8, per_doc: int = 2, expand: bool = True,
                     decompose: bool = False, doc_ids: list[str] | None = None, progress: Progress | None = None,
                     embedder=None, batch_id: str | None = None, should_stop: Callable[[], bool] | None = None,
                     parts: list | None = None, terms: list | None = None, edited: dict | None = None,
                     second_pass: bool = False, origin: str | None = None, origin_id: str | None = None,
                     readers=None) -> str:
    """Run a full check and return the hypothesis id; read the outcome with `hypothesis_result`.

    `parts` (sentences, or {"text", "role"}) are the parts to check, as a person saw and edited them with
    `prepare_check`: the model does not split the hypothesis then. `terms` (one list of search words per part; a
    flat list for a hypothesis checked as one claim) replace the model's extra search words; an empty list
    searches with the hypothesis's own words only. `edited` ({"parts": bool, "terms": bool}) records whether the
    person changed what the AI proposed. `second_pass` sorts the best candidates again (see search.rerank).

    Errors propagate. A check ended by one, or stopped by `should_stop` (looked at before every model call), before it
    holds anything (`check_ends.holds`) leaves nothing behind; else it is kept, the parts not read marked failed or stopped,
    and the error raised says so (`kept`: the hypothesis id, `stopped_parts`: how many).
    """
    say = _adapt(progress)
    stop = _stopper(should_stop)
    if not ws.scalar("SELECT COUNT(*) FROM passages WHERE section='body'"):
        raise ValueError("This project has no readable documents yet. Add sources first.")
    text = _clean(text)
    fw, code, _desc, _label = frameworks.resolve(ws, framework, code)
    given = _given_parts(parts, text) if parts is not None else None
    if terms is not None and terms and not isinstance(terms[0], (list, tuple)):
        terms = [terms]  # one flat list: the words of a hypothesis checked as one claim
    given_terms = [clean_terms(t) if t is not None else None for t in terms] if terms is not None else None
    used = _used(backend, model)
    options = {"k": k, "per_doc": per_doc, "expand": expand, "decompose": decompose, "doc_ids": doc_ids or [],
               "backend": getattr(backend, "name", ""), "model": used,
               "search": "keywords+meaning" if embedder is not None else "keywords",
               "embed_model": getattr(embedder, "model", None), "second_pass": bool(second_pass)}
    if given is not None or given_terms is not None:  # "Look before checking": what the person saw and chose
        options["prepared"] = {"parts": given is not None, "terms": given_terms is not None,
                               "edited_parts": bool((edited or {}).get("parts")),
                               "edited_terms": bool((edited or {}).get("terms"))}
        if given is not None:
            options["decompose"] = len(given) > 1
    hid = _new_id("h")
    with _answering(ws, hid):   # (being made: no check that ENLENS was closed in)
        create_hypothesis(ws, text, fw, code, options, batch_id, hyp_id=hid, origin=origin, origin_id=origin_id)
        own = readers is None  # 0.13.11: a batch shares one, so the local model is loaded once for all its checks
        readers = access.Readers(backend, model) if own else readers
        plan, cids, read = [], [], 0
        try:
            words_by = _own_reader(ws, hid, readers)  # 0.19.0 (N3): who may read the hypothesis's own words
            if words_by is not None and words_by[0] is not backend:
                readers.mixed()  # 0.19.13: the local model reads its words, Claude its excerpts: two Starts
            plan = [{"text": text, "role": None, "part": 0}]
            if given is not None:
                plan = given
                if len(plan) > 1:
                    with ws.connect() as cx:
                        cx.execute("UPDATE hypotheses SET parts_json=?, decomposed=1 WHERE hyp_id=?",
                                   (json.dumps([{"text": p["text"], "role": p["role"]} for p in plan], ensure_ascii=False), hid))
                say("decompose_done", f"Checked in the {len(plan)} parts you chose" if len(plan) > 1
                    else "Checked as written, as you chose", {"parts": [p["text"] for p in plan]})
            elif decompose and words_by is None:
                say("decompose_done", NO_MODEL_SPLIT, {"parts": [text]})
            elif decompose:
                stop()
                say("decompose", "Splitting your hypothesis into parts that can be checked one by one", {})
                got = _decompose(ws, hid, text, words_by[0], words_by[1], _used(*words_by))
                if got and len(got) > 1:   # (None when the answers failed: then it is checked as written)
                    plan = [{"text": p["text"], "role": p.get("role"), "part": i} for i, p in enumerate(got, 1)]
                    say("decompose_done", f"Split into {len(plan)} parts", {"parts": [p["text"] for p in plan]})
                else:
                    say("decompose_done", "It is already one simple statement, so it is checked as written" if got is not None
                        else "It could not be split, so it is checked as written", {"parts": [text]})
            for i, p in enumerate(plan):
                cid = new_claim(ws, p["text"], code, options, hyp_id=hid, part=p["part"], role=p["role"], framework=fw,
                                claim_id=hid if p["part"] == 0 else None)
                cids.append(cid)
                info = {"part": p["part"], "parts": len(plan), "claim": p["text"]} if len(plan) > 1 else {}
                mine = given_terms[i] if given_terms is not None and i < len(given_terms) else None
                _run_check(ws, cid, backend, model, used, k, per_doc, expand, doc_ids,
                           lambda s, m, extra=None, _i=info: say(s, m, {**_i, **(extra or {})}), embedder,
                           context=text if p["part"] else None, stop=stop, given_terms=mine, second_pass=second_pass,
                           readers=readers, own=words_by)
                read += 1
            stop()
            with ws.connect() as cx:
                cx.execute("UPDATE hypotheses SET model=? WHERE hyp_id=?", (used, hid))
        except BaseException as e:
            if holds(ws, hid):
                with ws.connect() as cx:   # what was answered is kept, the rest can be run again
                    for p in plan[len(cids):]:
                        cids.append(new_claim(ws, p["text"], code, options, hyp_id=hid, part=p["part"], role=p["role"],
                                              framework=fw, claim_id=hid if p["part"] == 0 else None))
                    cx.execute("UPDATE hypotheses SET model=? WHERE hyp_id=?", (used, hid))
                    e.kept, e.stopped_parts = hid, end_unread(ws, cx, hid, cids[read:], None if _was_stopped(
                        should_stop, readers) else e)
            else:
                delete_hypothesis(ws, hid, unmade=True)  # a check stopped by a connection or key problem should not linger in the history
            if own:
                _let_go(readers)
            raise
    try:
        if own:
            _local_after(readers)  # 0.19.13: after Claude's part, outside the clean-up: a stop now keeps the check
    finally:
        if own:
            _let_go(readers)
    return hid


def _let_go(readers) -> None:
    """0.13.11: free the memory of the local model for restricted documents once it has read (see Readers)."""
    try:
        readers.free_memory()
    except Exception:  # noqa: BLE001 - freeing memory early is a kindness, never a reason to fail
        pass


def _decompose(ws: Workspace, hid: str, text: str, backend, model: str, used: str) -> list[dict] | None:
    """The parts the model splits a hypothesis into ([] when it gives one part); None when its answers failed."""
    tid = f"decompose:{hid}"
    _add_task(ws, tid, "decompose", used, {"hyp_id": hid, "hypothesis": text})
    ok, _errs = tasks.run_one(ws, tid, backend, model)
    if not ok:
        return None
    got = json.loads(ws.scalar("SELECT parts_json FROM hypotheses WHERE hyp_id=?", (hid,)) or "[]")
    return got if len(got) > 1 else []


def _expand(ws: Workspace, cid: str, claim: str, backend, model: str, used: str, context: str | None) -> list[str]:
    payload = {"claim_id": cid, "claim": claim}
    if context:
        payload["context"] = context
    _add_task(ws, f"expand:{cid}", "expand", used, payload)
    ok, _errs = tasks.run_one(ws, f"expand:{cid}", backend, model)
    return json.loads(ws.scalar("SELECT terms_json FROM user_claims WHERE claim_id=?", (cid,)) or "[]") if ok else []


def prepare_check(ws: Workspace, text: str, backend, model: str, decompose: bool = False, expand: bool = True,
                  framework: str | None = None, code: str | None = None, progress: Progress | None = None,
                  should_stop: Callable[[], bool] | None = None, origin: str | None = None,
                  origin_id: str | None = None) -> dict:
    """What a check would do before it reads anything ("Look before checking"): the parts the model splits the
    hypothesis into and the extra search words it proposes for each, for a person to edit and pass to
    `check_hypothesis` as `parts` and `terms`. Nothing is kept in the project. 0.19.0 (N3): `origin`, `origin_id` as
    for `check_hypothesis`: words from a document's text are read only by a model that document's AI setting allows.

    Returns {"parts": [{"text", "role"}], "terms": [[...] per part], "split": bool}.
    """
    say = _adapt(progress)
    stop = _stopper(should_stop)
    text = _clean(text)
    frameworks.resolve(ws, framework, code)
    used = _used(backend, model)
    for (old,) in ws.query("SELECT hyp_id FROM hypotheses WHERE hyp_id LIKE 'prep%'"):
        delete_hypothesis(ws, old, unmade=True)  # left by an earlier one that was interrupted
    hid = _new_id("prep")
    new_hypothesis(ws, text, None, None, {"prepare": True}, None, hyp_id=hid, origin=origin, origin_id=origin_id)
    readers = access.Readers(backend, model)
    try:
        words_by = _own_reader(ws, hid, readers)  # 0.19.0 (N3): who may read these words
        if words_by is not None:
            backend, model = words_by
            used = _used(backend, model)
        parts = [{"text": text, "role": None}]
        split = False
        if decompose and words_by is None:
            say("decompose_done", NO_MODEL_SPLIT, {"parts": [text]})
        elif decompose:
            stop()
            say("decompose", "Splitting your hypothesis into parts that can be checked one by one", {})
            got = _decompose(ws, hid, text, backend, model, used)
            if got:
                parts, split = [{"text": p["text"], "role": p.get("role")} for p in got], True
            say("decompose_done", f"Split into {len(parts)} parts" if split else "It is one simple statement",
                {"parts": [p["text"] for p in parts]})
        terms: list[list[str]] = []
        for i, p in enumerate(parts, 1):
            if not expand or words_by is None:
                terms.append([])
                if expand:
                    say("terms_done", NO_MODEL_TERMS, {"terms": [], "new_terms": []})
                continue
            stop()
            info = {"part": i, "parts": len(parts), "claim": p["text"]} if split else {}
            say("terms", "Thinking of other words your documents might use", info)
            cid = new_claim(ws, p["text"], None, {"prepare": True}, hyp_id=hid, part=i if split else 0)
            got = _expand(ws, cid, p["text"], backend, model, used, text if split else None)
            new = [t for t in got if t.lower() not in p["text"].lower()]
            terms.append(new)
            say("terms_done", f"Proposed: {', '.join(new[:8])}{'…' if len(new) > 8 else ''}" if new
                else "No other words proposed", {**info, "terms": got, "new_terms": new})
        return {"parts": parts, "terms": terms, "split": split}
    finally:
        delete_hypothesis(ws, hid, unmade=True)
        _let_go(readers)


# ---------------------------------------------------------------------------------------------
# 0.8: a check by queue. The search and the choice of excerpts run here at once; only the model's steps wait in the
# queue (the split into parts, the search words, the judging), for Claude Code. Each step is taken whenever the
# answer before it arrives (`advance_queued`), in whichever program stores it: the app, or the connector Claude
# Code talks to. Nothing is lost when the app is closed meanwhile.
# ---------------------------------------------------------------------------------------------
def queue_check(ws: Workspace, text: str, router, framework: str | None = None, code: str | None = None, k: int = 8,
                per_doc: int = 2, expand: bool = True, decompose: bool = False, doc_ids: list[str] | None = None,
                embed_model: str | None = None, batch_id: str | None = None, parts: list | None = None,
                terms: list | None = None, edited: dict | None = None, second_pass: bool = False,
                origin: str | None = None, origin_id: str | None = None) -> str:
    """Prepare a check whose model steps Claude Code answers through the queue; returns the hypothesis id. Its
    status is "waiting" until the excerpts are judged; read it with `hypothesis_result` as any other check."""
    if not ws.scalar("SELECT COUNT(*) FROM passages WHERE section='body'"):
        raise ValueError("This project has no readable documents yet. Add sources first.")
    text = _clean(text)
    fw, code, _desc, _label = frameworks.resolve(ws, framework, code)
    given = _given_parts(parts, text) if parts is not None else None
    if terms is not None and terms and not isinstance(terms[0], (list, tuple)):
        terms = [terms]
    given_terms = [clean_terms(t) if t is not None else None for t in terms] if terms is not None else None
    model = (router.model("check") if router is not None else None) or "opus"
    options = {"k": k, "per_doc": per_doc, "expand": expand, "decompose": decompose, "doc_ids": doc_ids or [],
               "backend": router.route if router is not None and router.route in routing.AGENT_ROUTES
               else "claude_code", "model": model, "queue": True,
               "search": "keywords+meaning" if embed_model else "keywords", "embed_model": embed_model,
               "second_pass": bool(second_pass)}
    if given is not None or given_terms is not None:
        options["prepared"] = {"parts": given is not None, "terms": given_terms is not None,
                               "edited_parts": bool((edited or {}).get("parts")),
                               "edited_terms": bool((edited or {}).get("terms"))}
        if given is not None:
            options["decompose"] = len(given) > 1
    if given_terms is not None:
        options["queue_terms"] = given_terms
    hid = _new_id("h")
    create_hypothesis(ws, text, fw, code, options, batch_id, hyp_id=hid, origin=origin, origin_id=origin_id)
    # 0.19.0 (N3): no cloud AI may read words a floor keeps on this computer (a check started from a document marked Only a
    # local AI or No AI): the hypothesis is checked as written, with its own words, and its excerpts are judged by the local
    # model or by the person (_add_round). Bug hunt, phase 2 (QR-3): by the person's own setting (no provider): a document
    # that only allows another company is not "kept on this computer"; its split waits for the allowance (`_held_step`)
    if _own_level(ws, hid, None) != "cloud":
        options.update(expand=options["expand"] and given_terms is not None, decompose=bool(given and len(given) > 1))
        decompose = False
        with ws.connect() as cx:
            cx.execute("UPDATE hypotheses SET options_json=? WHERE hyp_id=?", (json.dumps(options), hid))
    with ws.connect() as cx:
        cx.execute("UPDATE hypotheses SET queue='waiting', model=? WHERE hyp_id=?", (model, hid))
        if given is not None:  # also one part, which a person may have reworded (0.11.1: that edit was lost)
            cx.execute("UPDATE hypotheses SET parts_json=?, decomposed=? WHERE hyp_id=?",
                       (json.dumps([{"text": p["text"], "role": p["role"]} for p in given], ensure_ascii=False),
                        int(len(given) > 1), hid))
    if given is None and decompose:
        with tasks.queueing():
            _add_task(ws, f"decompose:{hid}", "decompose", (router.model("decompose") if router else None) or "sonnet",
                      {"hyp_id": hid, "hypothesis": text})
    advance_queued(ws, [hid])
    return hid


# A look at the queue waits for the server of search by meaning, and Stop, the queue page and a helper's answer wait for the
# look: a minute at most for the one question a search asks (time for a computer to load the model; the 300 seconds of an
# embedder are for documents being set up). A server that did not answer is left alone for SEARCH_AGAIN seconds, or
# for as long as the try took when that was longer, so a silent one never holds more than half of the time.
QUERY_WAIT = 60.0
SEARCH_AGAIN = 15.0
_SEARCH_OFF: dict[str, float] = {}   # a server's address: when it may be asked again


def _queue_embedder(ws: Workspace, model: str | None):
    """The embedder a check by queue was prepared with; None (it searches by words alone) when search by meaning has been
    turned off since, or given another model, or this project has no vectors. Whether its server answers is seen only at
    the search (`_search`)."""
    if not model:
        return None
    try:
        from . import embed
        from .home import load_settings, make_embedder

        emb = make_embedder(load_settings())
        if emb is None or emb.model != model or not embed.status(ws, model)["embedded"]:
            return None
        emb.timeout = QUERY_WAIT   # (this one asks one question and is thrown away)
        return emb
    except Exception:  # noqa: BLE001 - settings that cannot be read: by words alone
        return None


def _search(ws: Workspace, c, opts: dict, terms: list[str]) -> list[dict] | None:
    """The excerpts for a part of a check by queue; None when the server of search by meaning does not answer: as in the
    app's own checks nothing is searched by words instead, which would give another answer without a word. The part goes
    on waiting and is searched for at a later look. What only the person can mend (`embed.NeedsSetup`) is raised."""
    from .embed import NeedsSetup
    from .llm import BackendError

    emb = _queue_embedder(ws, opts.get("embed_model"))
    at = getattr(emb, "base_url", "") or ""
    began = time.monotonic()
    if emb is not None and began < _SEARCH_OFF.get(at, float("-inf")):
        return None
    try:
        return rank_passages(ws, c["text"], terms, k=int(opts.get("k", 8)), per_doc=int(opts.get("per_doc", 2)),
                             doc_ids=opts.get("doc_ids") or None, embedder=emb, second_pass=bool(opts.get("second_pass")))
    except NeedsSetup:
        raise
    except BackendError:
        _SEARCH_OFF[at] = time.monotonic() + max(SEARCH_AGAIN, time.monotonic() - began)
        return None


def advance_queued(ws: Workspace, hyp_ids: list[str] | None = None) -> list[str]:
    """Take every next step of the checks by queue that their answers allow. Returns the ids still waiting.

    Steps per part: `terms` (search words waiting), `rank` (search and choose the excerpts, here and now), `judge`
    (the judging waits), `done`. A step is taken by one program only: the change of stage and the task it creates
    are written together, and a program that finds the stage already changed leaves it.

    A busy or unwritable database ends the look at once (the error is raised): it is no fault of a check, and every
    further one would wait for it as long again."""
    sql = "SELECT * FROM hypotheses WHERE queue='waiting'"
    args: list = []
    if hyp_ids:
        sql += f" AND hyp_id IN ({','.join('?' * len(hyp_ids))})"
        args = list(hyp_ids)
    waiting = []
    rows = ws.query(sql, args)
    r = _queue_router() if rows else None  # once per call (0.11.1: the settings were read per hypothesis per poll)
    with tasks.queueing():
        for h in rows:
            try:
                if _advance_one(ws, dict(h), r):
                    waiting.append(h["hyp_id"])
            except sqlite3.OperationalError:
                raise
            except Exception as e:  # noqa: BLE001 - one check that fails never keeps the others waiting
                step_failed(ws, h, None, e)   # (nothing when it was deleted meanwhile)
    return waiting


def _queue_router():
    """The router of the Claude Code route from the settings (None when they cannot be read)."""
    from .routing import from_settings

    try:
        from .home import load_settings

        from .taskqueue import queue_route

        s = load_settings()
        return from_settings(s, route=queue_route(s))
    except Exception:  # noqa: BLE001
        return None


def _held_step(ws: Workspace, task_id: str, prov) -> dict | None:
    """Bug hunt, phase 2 (S1, QR-1, QR-3): a split or search-words task of a check by queue that is open, not in the queue
    and not claimed, and that the queue's provider may not read now: {"task_id", "passages": 0, "why", "step"}. `why`:
    "setting" (the person's own setting of a document its words come from, or its cap, keeps them from every cloud AI),
    "provider" or "limit" (as `held_parts`). None otherwise (in the queue, claimed, answered, or readable now)."""
    rows = ws.query("SELECT status, queued, claimed_by, payload_json FROM tasks WHERE task_id=?", (task_id,))
    if not rows or rows[0]["status"] not in ("pending", "retry") or rows[0]["queued"] or (rows[0]["claimed_by"] or ""):
        return None
    payload = json.loads(rows[0]["payload_json"] or "{}")
    cx = ws._conn()   # (a read: no write transaction, N-e)
    if access.label_payload(cx, payload, provider=prov) == "cloud":
        return None
    why = "setting" if access.label_payload(cx, payload, provider=None) != "cloud" else "provider"
    if why == "provider" and prov is not None:
        from .teamproviders import allows as team_allows

        try:
            if not team_allows(cx, prov):
                why = "limit"
        except Exception:  # noqa: BLE001 - read as the person's own consent
            pass
    return {"task_id": task_id, "passages": 0, "why": why,
            "step": "split" if task_id.startswith("decompose:") else "terms"}


def _step_waits(ws: Workspace, task_id: str, prov) -> bool:
    """Bug hunt, phase 2 (S1, QR-1, QR-3): whether an open split or search-words task of a check by queue still waits. One
    the person's own setting keeps from every cloud AI is skipped for good (failed, its payload marked `skipped`: the
    check runs as written, as `queue_check` does, and the follower says so); one the queue's provider may read now goes
    (back) to the queue (a document set back to cloud, a provider allowed: it waited for ever, QR-1); one held for a
    provider or the owner's limit waits (`held_parts` names it, the follower says why)."""
    held = _held_step(ws, task_id, prov)
    if held is not None and held["why"] == "setting":
        with ws.connect() as cx:
            if cx.execute("UPDATE tasks SET status='failed', payload_json=json_set(payload_json, '$.skipped', 'setting') "
                          "WHERE task_id=? AND status IN ('pending', 'retry') AND COALESCE(queued, 0)=0 AND "
                          "COALESCE(claimed_by, '')=''", (task_id,)).rowcount:
                return False
    if ws.scalar("SELECT status FROM tasks WHERE task_id=?", (task_id,)) not in ("pending", "retry"):
        return False
    if held is None:
        with ws.connect() as cx:   # (no change when it is queued; mark_queued refuses one not `cloud` for the queue)
            tasks.mark_queued(cx, [task_id])
    return True


def _planned(h: dict, opts: dict) -> list[dict]:
    """The parts of a check as far as they are known without asking a model: those the person chose, else the
    hypothesis as written."""
    if opts.get("prepared", {}).get("parts") and h.get("parts_json"):
        got = json.loads(h["parts_json"])
        if len(got) > 1:
            return [{"text": p["text"], "role": p.get("role"), "part": i} for i, p in enumerate(got, 1)]
        return [{"text": got[0]["text"], "role": None, "part": 0}]
    return [{"text": h["text"], "role": None, "part": 0}]


def _make_claims(ws: Workspace, h: dict, opts: dict, plan: list[dict]) -> list[str]:
    """The claims of a check, one per part of its plan, with the search words the person chose for them."""
    given_terms, out = opts.get("queue_terms"), []
    with ws.connect() as cx:
        for i, p in enumerate(plan):
            cid = new_claim(ws, p["text"], h["code"], opts, hyp_id=h["hyp_id"], part=p["part"], role=p["role"],
                            framework=h["framework"], claim_id=h["hyp_id"] if p["part"] == 0 else None)
            mine = given_terms[i] if given_terms is not None and i < len(given_terms) else None
            if mine is not None:
                cx.execute("UPDATE user_claims SET terms_json=? WHERE claim_id=?", (json.dumps(mine, ensure_ascii=False), cid))
            out.append(cid)
    return out


def _advance_one(ws: Workspace, h: dict, r=None) -> bool:
    hid = h["hyp_id"]
    opts = json.loads(h["options_json"] or "{}")
    prov = tasks.queue_provider()
    claims = ws.query("SELECT * FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hid,))
    marked = claims[0]["claim_id"] if len(claims) == 1 and unplanned(ws, claims[0]["claim_id"]) else None
    if not claims or marked:   # (marked: a check run again that had ended before its parts were made)
        plan = _planned(h, opts)
        if opts.get("decompose") and not opts.get("prepared", {}).get("parts"):
            t = ws.query("SELECT status FROM tasks WHERE task_id=?", (f"decompose:{hid}",))
            if t and t[0]["status"] in ("pending", "retry") and not _step_waits(ws, f"decompose:{hid}", prov):
                t = ws.query("SELECT status FROM tasks WHERE task_id=?", (f"decompose:{hid}",))
            if t and t[0]["status"] in ("pending", "retry"):
                return True
            got = json.loads(ws.scalar("SELECT parts_json FROM hypotheses WHERE hyp_id=?", (hid,)) or "[]")
            if t and t[0]["status"] == "done" and len(got) > 1:
                plan = [{"text": p["text"], "role": p.get("role"), "part": i} for i, p in enumerate(got, 1)]
        with ws.connect() as cx:
            if marked and unplanned(ws, marked):
                drop_plan(ws, cx, marked)
            if cx.execute("SELECT 1 FROM user_claims WHERE hyp_id=?", (hid,)).fetchone():
                return True  # another program made the parts just now
            for cid in _make_claims(ws, h, opts, plan):
                cx.execute("UPDATE user_claims SET stage=? WHERE claim_id=?", (
                    "terms" if opts.get("expand", True) and ws.scalar("SELECT terms_json FROM user_claims WHERE claim_id=?",
                                                                      (cid,)) is None else "rank", cid))
        claims = ws.query("SELECT * FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hid,))
    open_ = False
    for c in claims:
        try:
            open_ = _advance_part(ws, h, c, opts, r, prov) or open_
        except sqlite3.OperationalError:
            raise
        except Exception as e:  # noqa: BLE001 - this part has failed (said with the reason); the others go on
            step_failed(ws, h, c["claim_id"], e)
    if not open_:
        with ws.connect() as cx:
            cx.execute("UPDATE hypotheses SET queue='done' WHERE hyp_id=? AND queue='waiting'", (hid,))
    return open_


def _advance_part(ws: Workspace, h: dict, c, opts: dict, r, prov) -> bool:
    """Move one part of a check by queue on as far as its answers allow; whether it still waits."""
    cid, stage = c["claim_id"], c["stage"]
    if stage == "terms":
        tid = f"expand:{cid}"
        st = ws.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,))
        if st is None:
            payload = {"claim_id": cid, "claim": c["text"]}
            if c["part"]:
                payload["context"] = h["text"]
            _add_task(ws, tid, "expand", (r.model("expand") if r else None) or "sonnet", payload)
            return True
        if st in ("pending", "retry") and not _step_waits(ws, tid, prov):
            st = ws.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,))
        if st in ("pending", "retry"):
            return True
        with ws.connect() as cx:
            if st == "failed":
                cx.execute("UPDATE user_claims SET terms_json=COALESCE(terms_json, '[]') WHERE claim_id=?", (cid,))
            cx.execute("UPDATE user_claims SET stage='rank' WHERE claim_id=? AND stage='terms'", (cid,))
        stage = "rank"
    if stage == "rank":
        terms = json.loads(ws.scalar("SELECT terms_json FROM user_claims WHERE claim_id=?", (cid,)) or "[]")
        picked = _search(ws, c, opts, terms)
        if picked is None:
            return True
        with ws.connect() as cx:
            moved = cx.execute("UPDATE user_claims SET stage=? WHERE claim_id=? AND stage='rank'",
                               ("judge" if picked else "done", cid)).rowcount
            if moved and (picked or _check_tasks(ws, cid)):   # (nothing found: a round that had ended gives way too)
                payload = _payload(ws, cid, c["text"], c["target"], c["framework"], picked, terms)
                _add_round(ws, cid, f"check:{cid}", payload, (r.model("check") if r else None) or "opus",
                           ("cloud",), _local_configured(), cx, provider=tasks.queue_provider(), hold=True)
        if picked:
            return True
    if stage == "judge":
        rows = _check_tasks(ws, cid)
        sts = [t["status"] for t in rows]
        if any(st in ("pending", "retry") for st in sts):  # the local part too (the app reads it, see _follow)
            # stage 2: a part held out of the queue (its provider not allowed yet) goes to it once its documents
            # allow the queue's provider (the person allowed it, or the main route changed): the check goes on
            back = [t["task_id"] for t in rows if t["status"] in ("pending", "retry") and not t["queued"]
                    and (t["access"] or "cloud") == "cloud" and t["task_id"] == round_base(t["task_id"])]
            if back:
                with ws.connect() as cx:
                    tasks.mark_queued(cx, back)
            # bug hunt, phase 2 (Q1, QR-2): a part a document's setting (or cap) now keeps from every cloud AI is split, in
            # every program that moves the check on (it was the app's follower only: a check prepared on the command
            # line, or whose job had ended, said waiting for ever): the excerpts of that document go to the local model
            # (after its Start) or the person, the others stay in the queue. Held for a provider or the owner's limit, it
            # keeps waiting (held_parts). Nothing is queued or sent here that the queue's provider may not read
            gone = [p for p in _held_in(ws, _check_tasks(ws, cid), prov) if p["why"] == "setting"]
            for p in gone:
                if _split_held(ws, p["task_id"], prov) == "whole":
                    _whole_to_person(ws, p["task_id"])
            if gone:   # the parts changed (a kept part is back in the queue, a `:local` part may wait)
                sts = [t["status"] for t in _check_tasks(ws, cid)]
            if any(st in ("pending", "retry") for st in sts):
                return True
        with ws.connect() as cx:
            cx.execute("UPDATE user_claims SET stage='done', model=COALESCE(model, ?) WHERE claim_id=? AND "
                       "stage='judge'", (opts.get("model"), cid))
    return False


def _local_configured() -> bool:
    """Whether a local model is chosen for restricted documents (a check by queue or in a chat: Claude reads the rest)."""
    try:
        from .home import load_settings, restricted_choice

        return bool(restricted_choice(load_settings()))
    except Exception:  # noqa: BLE001 - without settings, a person judges them
        return False


def queue_stage(ws: Workspace, hyp_id: str) -> dict:
    """Where a check by queue stands, for its progress line: the step that waits and for how many parts."""
    h = ws.query("SELECT queue, options_json FROM hypotheses WHERE hyp_id=?", (hyp_id,))
    if not h:
        return {"state": "gone"}
    claims = ws.query("SELECT part, stage, text FROM user_claims WHERE hyp_id=? ORDER BY part", (hyp_id,))
    if h[0]["queue"] != "waiting":
        return {"state": "done", "parts": len(claims)}
    if not claims:
        return {"state": "waiting", "step": "decompose", "parts": 0}
    stages = [c["stage"] for c in claims]
    step = "terms" if "terms" in stages else "grade" if "judge" in stages else "rank"
    return {"state": "waiting", "step": step, "parts": len(claims), "stages": stages,
            "texts": [c["text"] for c in claims]}


def check_claim(ws: Workspace, text: str, backend, model: str, target: str | None = None, k: int = 8, per_doc: int = 2,
                expand: bool = True, doc_ids: list[str] | None = None, progress: Progress | None = None,
                framework: str | None = None, embedder=None) -> str:
    """Check one claim as written (no decomposition) and return its id; read the outcome with `result`."""
    return check_hypothesis(ws, text, backend, model, framework=framework or ("sdg" if target else None), code=target,
                            k=k, per_doc=per_doc, expand=expand, doc_ids=doc_ids, progress=progress, embedder=embedder)


def _run_check(ws, cid, backend, model, used, k, per_doc, expand, doc_ids, say, embedder=None, context=None,
               stop=lambda: None, given_terms: list[str] | None = None, second_pass: bool = False,
               readers=None, own=_MAIN) -> None:
    """One part of a check. `own` (0.19.0, N3): (backend, model) that may read the part's own words for its search
    words, or None (no model may: it is searched with its own words); the main model by default."""
    uc = ws.query("SELECT text, target, framework FROM user_claims WHERE claim_id=?", (cid,))[0]
    claim = uc["text"]
    terms: list[str] = []
    if given_terms is not None:  # the words a person chose before the check
        terms = list(given_terms)
        with ws.connect() as cx:
            cx.execute("UPDATE user_claims SET terms_json=? WHERE claim_id=?", (json.dumps(terms, ensure_ascii=False), cid))
        new = [t for t in terms if t.lower() not in claim.lower()]
        say("terms_done", f"Also searching for the words you chose: {', '.join(new[:8])}{'…' if len(new) > 8 else ''}"
            if new else "Searching with the words of the hypothesis only, as you chose", {"terms": terms, "new_terms": new})
    elif expand and own is None:
        say("terms_done", NO_MODEL_TERMS, {"terms": [], "new_terms": []})
    elif expand:
        stop()
        say("terms", "Thinking of other words your documents might use")
        eb, em, eu = (backend, model, used) if own is _MAIN else (own[0], own[1], _used(*own))
        terms = _expand(ws, cid, claim, eb, em, eu, context)
        new = [t for t in terms if t.lower() not in claim.lower()]  # the hypothesis's own words are searched anyway
        say("terms_done", f"Also searching for: {', '.join(new[:8])}{'…' if len(new) > 8 else ''}" if new
            else "Searching with the words of the hypothesis only", {"terms": terms, "new_terms": new})
    say("rank", "Looking through your documents for relevant excerpts")
    picked = rank_passages(ws, claim, terms, k=k, per_doc=per_doc, doc_ids=doc_ids, embedder=embedder,
                           second_pass=second_pass)
    if not picked:
        say("rank_done", "No excerpt in your documents matches this hypothesis", {"passages": 0, "documents": 0})
        if _check_tasks(ws, cid):   # run again: the round that had ended gives way, but for what was judged there
            _add_round(ws, cid, f"check:{cid}", _payload(ws, cid, claim, uc["target"], uc["framework"], [], terms), used)
        return
    n_docs = len({p["doc_id"] for p in picked})
    say("rank_done", f"Found {len(picked)} excerpts in {n_docs} {'document' if n_docs == 1 else 'documents'}", {"passages": len(picked), "documents": n_docs})
    stop()
    readers = _readers(backend, model, readers)
    parts = _add_round(ws, cid, f"check:{cid}", _payload(ws, cid, claim, uc["target"], uc["framework"], picked, terms),
                       used, tuple(readers.main_levels), readers.local_configured(), provider=readers.provider)
    n = _part_counts(ws, parts)
    say("grade", _grade_text(n, access.provider_of(backend) == access.ANTHROPIC), {"split": n} if len(n) > 1 else {})
    ok = _run_round(ws, parts, backend, model, readers, say)
    graded = ws.scalar("SELECT COUNT(*) FROM verifications WHERE subject_kind='user_claim' AND subject_id=? "
                       "AND verdict != 'not_enough_info'", (cid,)) or 0
    attempts = ws.scalar("SELECT attempts FROM tasks WHERE task_id=?", (f"check:{cid}",)) or 1
    # I6: with the local model's suggestions, which wait for the person's judgement too
    waiting = ws.scalar("SELECT COUNT(*) FROM verifications WHERE subject_kind='user_claim' AND subject_id=? AND "
                        "(model=? OR suggestion_json IS NOT NULL) AND user_verdict IS NULL", (cid, PERSON)) or 0
    graded -= ws.scalar("SELECT COUNT(*) FROM verifications WHERE subject_kind='user_claim' AND subject_id=? AND "
                        "suggestion_json IS NOT NULL AND verdict != 'not_enough_info'", (cid,)) or 0
    say("grade_done", (f"{graded} of {len(picked)} excerpts are about the hypothesis; every quote was checked against "
                       "the document" if ok else "The AI's answers could not be used, even after three tries")
        + (f" ({attempts} tries)" if attempts > 1 and ok else "")
        + (f"; {waiting} {'waits' if waiting == 1 else 'wait'} for your judgement" if waiting else ""),
        {"graded": graded, "ok": ok, "waiting_for_you": waiting})


def _payload(ws: Workspace, cid: str, claim: str, code: str | None, framework: str | None, picked: list[dict],
             terms: list[str] | None = None) -> dict:
    desc = label = None
    if code:
        _fw, code, desc, label = frameworks.resolve(ws, framework or "sdg", code)
    from .references import context_before

    passages = []
    for p in picked:
        item = {"passage_id": p["passage_id"], "doc_id": p["doc_id"], "title": p["title"], "page": p["page"],
                "text": p["text"], **({"found_by": p["found_by"]} if p.get("found_by") else {}),
                **({"matched": p["matched"]} if p.get("matched") else {}),
                # 0.15: an excerpt kept from an earlier reading, read again: where it is in the document now
                **({"anchor": p["anchor"]} if p.get("anchor") else {})}
        ctx, ctx_start = context_before(ws, p["passage_id"])  # check-v4: the text before, for refers_to
        if ctx:
            item.update(context=ctx, context_start=ctx_start)
        passages.append(item)
    out = {"subject_kind": "user_claim", "subject_id": cid, "claim": claim, "target": code or None,
           "target_description": desc, "passages": passages}
    if label and label != "SDG target":
        out["framework_label"] = label
    if terms is not None:
        out["terms"] = list(terms)  # the words this round searched for (shown with the round's excerpts)
    return out


def continue_check(ws: Workspace, cid: str, backend, model: str, k: int = 8, terms: list[str] | None = None,
                   embedder=None, progress: Progress | None = None, should_stop: Callable[[], bool] | None = None,
                   doc_ids: list[str] | None = None, readers=None) -> dict:
    """Read the next best passages for a claim (none shown before) and grade them, as a new round of its check.
    `doc_ids` limits the round to those documents (see `more_passages`)."""
    say = _adapt(progress)
    _stopper(should_stop)()
    # hunt phase 1.5: the app's way to a further round says, in the person's words, why it cannot start yet
    # (`more_passages` says it in the connector's, naming the tool a Claude chat calls)
    groups = _rounds(ws, cid)
    last = _main_part(groups[-1]) if groups else None
    if last is not None and last["status"] not in ("done", "failed", STOPPED):
        if not _left(last):
            raise ValueError(ROUND_WAITS)
        # hunt phase 1.5 (CHECKS-5): a round nobody answers any more (the app closed between two tries, a chat that
        # stopped) has ended, so this round takes its place and reads its excerpts again; the judgements in it stay, and
        # so does what the local model read (`take_over`)
        with ws.connect() as cx:
            end_part(ws, cx, cid, "failed", LEFT_WHY)
        groups = _rounds(ws, cid)
    early = bool(groups) and ended(groups[-1]) is not None
    used = _used(backend, model)
    say("rank", "Looking for further excerpts not read yet", {})
    own = readers is None
    readers = _readers(backend, model, readers)
    terms_before = ws.scalar("SELECT terms_json FROM user_claims WHERE claim_id=?", (cid,)) if terms else None
    r = more_passages(ws, cid, k=k, model=used, terms=terms, embedder=embedder, doc_ids=doc_ids,
                      main_levels=tuple(readers.main_levels), local_reader=readers.local_configured(),
                      provider=readers.provider)
    if not r["passages"]:
        say("rank_done", "No further excerpts match", {"passages": 0})
        return r
    say("rank_done", f"Found {len(r['passages'])} more excerpts", {"passages": len(r["passages"])})
    parts = r.pop("parts", {})
    say("grade", _grade_text(_part_counts(ws, parts), access.provider_of(backend) == access.ANTHROPIC), {})
    try:
        ok = _run_round(ws, parts, backend, model, readers, say)
    except BaseException as e:
        with ws.connect() as cx:  # a round stopped by a backend problem is removed, so it can be asked again
            if early:   # the round it took the place of is gone: this one is marked as that was
                end_unread(ws, cx, None, [cid], None if _was_stopped(should_stop, readers) else e)
            else:
                take_back_parts(cx, cid, list(parts.values()))
        raise
    if own:
        _local_after(readers)  # 0.19.13: its local part, once the local model is started
        # 0.19.17: stopped while its local part waited: the round is reset, and the job ends as stopped
        if early and "main" not in parts and _was_stopped(should_stop, readers):
            with ws.connect() as cx:   # (a round that took the place of an ended one, and nothing of it was read)
                end_part(ws, cx, cid, STOPPED, STOPPED_WHY)
            _stopper(lambda: True)()
        if _was_stopped(should_stop, readers) and _undo_unread(ws, cid, parts, terms_before):
            _stopper(lambda: True)()
    say("grade_done", "Read; every quote was checked against the document" if ok else "The AI's answers could not be used, even after three tries", {"ok": ok})
    return {**r, "ok": ok, "parts": parts}


# ---------------------------------------------------------------------------------------------
# a check graded step by step by a model outside this program (Claude in a chat, through the connector)
# ---------------------------------------------------------------------------------------------
def chat_rules() -> str:
    """The grading rules of the `check` prompt, without its answer format (the connector's tool defines that)."""
    from . import prompts

    return prompts.system_prompt("check").split("\nOutput format")[0].strip()


def _check_tasks(ws: Workspace, cid: str) -> list:
    cond, args = tasks.check_task_ids_sql(cid)  # on the key: called per part on every look at the queue
    return ws.query(f"SELECT *, {_TOUCHED.format(t='tasks')} AS touched, {_READER.format(t='tasks')} AS reader, "
                    f"{doc_mark_sql('tasks.task_id')} AS doc_mark, (SELECT stage FROM user_claims WHERE "
                    f"claim_id=?) AS claim_stage FROM tasks WHERE +kind='check' AND {cond} ORDER BY created_at, rowid",
                    [cid, *args])


# hunt phase 1.5 (CHECKS-5): when a part was last touched (its latest answer, else when it was made), for `_left`
_TOUCHED = "COALESCE((SELECT MAX(r.received_at) FROM results r WHERE r.task_id={t}.task_id), {t}.created_at)"
_READER = f"(SELECT value FROM meta WHERE key='{READING}' || {{t}}.task_id)"   # for `_read_elsewhere`


def _shown(payload: dict) -> list[dict]:
    return [{"n": i, "document": p["title"] or "untitled", "page": p["page"], "text": p["text"]}
            for i, p in enumerate(payload["passages"], 1)]


def open_check(ws: Workspace, text: str, terms: list[str] | None = None, target: str | None = None, k: int = 8,
               per_doc: int = 2, doc_ids: list[str] | None = None, model: str = CHAT_MODEL,
               framework: str | None = None, provider: str | None = access.ANTHROPIC,
               route: str | None = None) -> dict:
    """Pick the passages for a claim and return them; the grades come back through `submit_grades`. I7 stage 3:
    `provider` is the connector's (Codex's: OpenAI), for the split and the ledger; `route` the name the ledger
    gives it (mcp_server.sent_route)."""
    if not ws.scalar("SELECT COUNT(*) FROM passages WHERE section='body'"):
        raise ValueError("This project has no readable documents yet. Add sources first.")
    terms = clean_terms(terms)
    cid = new_claim(ws, text, target, {"k": k, "per_doc": per_doc, "expand": bool(terms), "doc_ids": doc_ids or [],
                                       "backend": "chat", "model": model}, framework=framework)
    with ws.connect() as cx:
        cx.execute("UPDATE user_claims SET terms_json=?, model=? WHERE claim_id=?", (json.dumps(terms), model, cid))
        cx.execute("UPDATE hypotheses SET model=? WHERE hyp_id=?", (model, cid))
    uc = ws.query("SELECT text, target, framework FROM user_claims WHERE claim_id=?", (cid,))[0]
    picked = rank_passages(ws, uc["text"], terms, k=k, per_doc=per_doc, doc_ids=doc_ids)
    if not picked:
        return {"check_id": cid, "round": 1, "passages": []}
    payload = _payload(ws, cid, uc["text"], uc["target"], uc["framework"], picked, terms)
    parts = _add_round(ws, cid, f"check:{cid}", payload, model, ("cloud",), _local_configured(), provider=provider)
    return {"check_id": cid, "round": 1, **_chat_round(ws, parts, provider, route)}


def _chat_round(ws: Workspace, parts: dict[str, str], provider: str | None = access.ANTHROPIC,
                route: str | None = None) -> dict:
    """The excerpts of a round a Claude chat may read (the main part), and how many others there are (0.11)."""
    row = ws.query("SELECT payload_json, model FROM tasks WHERE task_id=?", (parts["main"],)) if "main" in parts else []
    main = row[0]["payload_json"] if row else None
    shown = _shown(json.loads(main)) if main else []
    if main:
        with ws.connect() as cx:
            # the chat sees the excerpts alone (`_shown`): no context passage enters the ledger (0.11.1); its model is
            # the chat's, which ENLENS knows only by the name the task was made with (CHAT_MODEL)
            access.record_sent(cx, parts["main"], json.loads(main), route or access.ROUTE_NAMES["chat"], "check",
                               context=False, provider=provider, model=row[0]["model"])
    n = _part_counts(ws, {k: v for k, v in parts.items() if k != "main"})
    out: dict = {"passages": shown}
    if n:
        out["restricted_passages"] = sum(n.values())
        out["restricted_note"] = (f"{sum(n.values())} further excerpts come from documents the user keeps on this "
                                  "computer: " + ", ".join(
                                      ([f"{n['local']} are read by the local model"] if n.get("local") else []) +
                                      ([f"{n['person']} wait for the user's own judgement"] if n.get("person") else []))
                                  + ". They are not shown to you; say so when you report the result.")
    return out


def more_passages(ws: Workspace, cid: str, k: int = 8, model: str = CHAT_MODEL, terms: list[str] | None = None,
                  embedder=None, doc_ids: list[str] | None = None, main_levels=("cloud",),
                  local_reader: bool | None = None, provider: str | None = access.ANTHROPIC,
                  route: str | None = None) -> dict:
    """The next best passages, none of them shown before, as a new round of the same check.

    With `terms`, the ranking uses these new search terms (with the claim) instead of the earlier ones, and only
    passages containing at least one of them qualify, so a person or a model can reformulate the search; the terms
    are added to the check's record. With `doc_ids`, only those documents are read (for example the documents
    added since the check); otherwise the documents the check was limited to, if any.
    """
    uc = ws.query("SELECT * FROM user_claims WHERE claim_id=?", (cid,))
    if not uc:
        raise KeyError(cid)
    uc = dict(uc[0])
    groups = _rounds(ws, cid)
    last_main = _main_part(groups[-1]) if groups else None
    if last_main is not None and last_main["status"] not in ("done", "failed", STOPPED):
        raise ValueError("Grade the passages already shown first (submit_grades), then ask for more.")
    # a last round that ended before it was read gives way to this one (`take_over`): its excerpts were seen by nobody
    early = bool(groups) and ended(groups[-1]) is not None
    if early and unplanned(ws, cid):   # (its one part stands for all: read now, the check would never get the others)
        raise ValueError("This check was stopped before its parts were made. Press Run it again on its result in ENLENS.")
    rounds = [t for g in (groups[:-1] if early else groups) for t in g] + (
        [t for t in groups[-1] if t["status"] == "done" and not _is_person(t)] if early else [])
    seen = {p["passage_id"] for r in rounds for p in json.loads(r["payload_json"])["passages"]}
    opts = json.loads(uc["options_json"] or "{}")
    old_terms = json.loads(uc["terms_json"] or "[]")
    new_terms = clean_terms(terms)
    if new_terms:
        with ws.connect() as cx:
            merged = old_terms + [t for t in new_terms if t not in old_terms]
            cx.execute("UPDATE user_claims SET terms_json=? WHERE claim_id=?", (json.dumps(merged), cid))
    picked = rank_passages(ws, uc["text"], new_terms or old_terms, k=k, per_doc=int(opts.get("per_doc", 2)),
                           doc_ids=(doc_ids if doc_ids is not None else opts.get("doc_ids")) or None, exclude=seen,
                           embedder=embedder, require_terms=bool(new_terms), second_pass=bool(opts.get("second_pass")))
    n = len(groups) + (not early)
    if not picked:
        return {"check_id": cid, "round": n, "passages": []}
    base = round_base(groups[-1][0]["task_id"]) if early else f"check:{cid}:r{n}" if groups else f"check:{cid}"
    payload = _payload(ws, cid, uc["text"], uc["target"], uc.get("framework"), picked, new_terms or old_terms)
    parts = _add_round(ws, cid, base, payload, model, tuple(main_levels),
                       _local_configured() if local_reader is None else local_reader, provider=provider)
    if model == CHAT_MODEL:  # a Claude chat (the connector): it is shown the excerpts it may read
        return {"check_id": cid, "round": n, **_chat_round(ws, parts, provider, route)}
    return {"check_id": cid, "round": n, "passages": _shown(payload), "parts": parts}


_HELPER_HOLDS = ("This round waits in ENLENS's queue for a helper of Claude Code (/enlens-run), or a helper is "
                 "grading it now: its grades will be stored from there, so they are not taken from this chat. Read "
                 "the result later with get_check.")


def submit_grades(ws: Workspace, cid: str, grades: list[dict], summary: str | None = None,
                  model: str = CHAT_MODEL) -> dict:
    """Validate and store the grades for the open round. Problems come back so they can be fixed and resent."""
    groups = _rounds(ws, cid)
    if not groups:
        if not ws.query("SELECT 1 FROM user_claims WHERE claim_id=?", (cid,)):
            raise KeyError(cid)
        raise ValueError("This check has no passages to grade.")
    t = _main_part(groups[-1])
    if t is None:
        raise ValueError("The excerpts of this round all come from documents kept on this computer, so there is "
                         "nothing for you to grade. Ask for more_passages to read further.")
    if model == CHAT_MODEL and (t["model"] or "") != CHAT_MODEL:
        # hunt phase 1.5 (review wave 3): the round now open is not the one this chat was shown: the chat's round
        # ended unanswered and ENLENS read its excerpts itself (`_left`, `continue_check`), or the person asked for more
        # in the app. Its grades would be stored for excerpts the chat never saw
        raise ValueError("ENLENS read these excerpts itself after this chat left them unanswered (or the person read "
                         "further in the app), so these grades were not stored. Read the result with get_check, or "
                         "ask for more_passages to read further.")
    if t["status"] == "done":
        raise ValueError("These passages are already graded. Ask for more_passages to read further.")
    if t["status"] == "failed":
        raise ValueError("This round failed three times. Start a new check.")
    try:  # whether a helper holds the round is checked where the grades are written, so none takes it in between
        ok, errors = tasks.ingest_result(ws, t["task_id"], {"evidence": grades, "rationale": summary}, model=model,
                                         free=True)
    except tasks.NotHeld as e:
        raise ValueError(_HELPER_HOLDS if e.reason == "queued" else
                         "These passages are already graded. Ask for more_passages to read further.") from None
    if not ok:
        left = tasks.MAX_ATTEMPTS - int(ws.scalar("SELECT attempts FROM tasks WHERE task_id=?", (t["task_id"],)) or 0)
        return {"accepted": False, "problems": errors, "attempts_left": max(0, left)}
    return {"accepted": True}


def read_new_documents(ws: Workspace, hyp_id: str, backend, model: str, k: int = 8, embedder=None,
                       progress: Progress | None = None, should_stop: Callable[[], bool] | None = None) -> dict:
    """Read the documents added since a check, for every part, as a further round restricted to them (the check
    is not run again, so a person's reviews are kept). Documents without a matching excerpt are only marked as
    looked at. Returns {"hyp_id", "documents", "matching", "passages", "rounds", "before", "after", "changed"}:
    `before`/`after` the answer and its counts (`_answer_now`), `changed` what differs (`_what_changed`). `failed`:
    the AI's answers for a part could not be used, so what was read is taken back and the documents wait for Read it
    again (`passages` and `rounds` then say what was shown and did not work)."""
    say = _adapt(progress)
    first = run_again_first(ws, hyp_id)
    if first:
        raise ValueError(first)
    again = _ended_early(ws, hyp_id)   # these parts are read when they are run again, the new documents with them
    with ws.connect() as cx:
        began = doc_mark(cx)  # a document added while this reads is no part of it: it stays among the new ones
    new = new_documents(ws, hyp_id)
    docs = [d["doc_id"] for d in new if d["matching"]]
    total, rounds, made = 0, [], []
    before = _answer_now(ws, hyp_id) if docs else None
    if docs:
        readers = _shared_in_job(backend, model)  # 0.19.13: in the app, every part's local part at one Start
        try:
            try:
                for c in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hyp_id,)):
                    if c["claim_id"] in again:
                        continue
                    r = continue_check(ws, c["claim_id"], backend, model, k=k, embedder=embedder,
                                       should_stop=should_stop, doc_ids=docs,
                                       progress=lambda s, m, i=None: say(s, m, i or {}), readers=readers)
                    made.append((c["claim_id"], r.get("parts") or {}))
                    total += len(r["passages"])
                    rounds.append({"claim_id": c["claim_id"], "round": r["round"], "passages": len(r["passages"]),
                                   "ok": r.get("ok")})
                _local_after(readers)
            finally:
                if readers is not None:
                    _let_go(readers)
        except BaseException:
            _undo_rounds(ws, made)   # 0.19.17: stopped or failed half-way: the documents wait for Read it again
            raise
        # 0.19.17: stopped while a local part waited: reset to before Read it (the documents still count as added
        # since the check, so the card and its button come back), and the job ends as stopped
        if _was_stopped(should_stop, readers) and _undo_rounds(ws, made):
            _stopper(lambda: True)()
    # Hunt phase 1 (CHECKS-3): a round whose AI answers could not be used (three tries) comes back as ok False, not
    # as an error, and it was kept and the documents marked as looked at: its excerpts counted nowhere, yet the
    # documents were no longer "added since" and no further round could show them again. As when the reading is
    # stopped or fails half-way (above), what this reading made is taken back and the documents wait for Read it
    # again. Every round of it, not only the failed ones: the documents a part read count as read for all parts
    # (`new_documents`), so a part whose reading failed would never get them again. The answers that passed are
    # kept by the AI's answer store and are not asked again. A round the person judged an excerpt of meanwhile stays.
    failed = any(r["ok"] is False for r in rounds)
    if failed:
        _drop_failed_reading(ws, made)
    else:
        with ws.connect() as cx:
            cx.execute("UPDATE hypotheses SET docs_checked_at=? WHERE hyp_id=?", (now(), hyp_id))
            set_doc_mark(cx, "r:" + hyp_id, began, keep=False)
    after = _answer_now(ws, hyp_id) if docs else None
    return {"hyp_id": hyp_id, "documents": len(new), "matching": len(docs), "passages": total, "rounds": rounds,
            "before": before, "after": after, "changed": _what_changed(before, after), "failed": failed}


def _drop_failed_reading(ws: Workspace, made: list[tuple[str, dict]]) -> None:
    """Take back the rounds of a reading of new documents that did not work (`read_new_documents`), each whole,
    except one with an excerpt the person judged or commented on (their judgement stays, as in `_undo_unread`)."""
    with ws.connect() as cx:
        for cid, parts in made:
            tids = [t for t in parts.values() if t]
            if not tids or any(_person_judged(cx, cid, t) for t in tids):
                continue
            _drop_parts(cx, tids)


def _answer_now(ws: Workspace, hyp_id: str) -> dict | None:
    """A hypothesis's answer and its counts of excerpts that count, as the Hypotheses list shows them."""
    rows = history(ws, limit=1, hyp_id=hyp_id)
    if not rows:
        return None
    r = rows[0]
    return {k: r[k] for k in ("status", "supports", "partly", "refutes")}


def _what_changed(before: dict | None, after: dict | None) -> str:
    """0.20.3: what reading the new documents changed: "answer" (the answer is another), "evidence" (the same
    answer, other counts of excerpts that count) or "" (nothing the list shows)."""
    if not before or not after:
        return ""
    if before["status"] != after["status"]:
        return "answer"
    return "evidence" if any(before[k] != after[k] for k in ("supports", "partly", "refutes")) else ""


UNREAD_ROUND_MAX = 40   # N5: the most excerpts one press of *Read these* reads per part


def _ended_early(ws: Workspace, hyp_id: str) -> set[str]:
    """The parts to run again because they were stopped or left, or a step failed: never read. (One whose
    answers could not be used three times is not among them: its excerpts were read, and a further round goes on after it,
    as before.)"""
    return {c for c in to_run_again(ws, hyp_id) if ended(_check_tasks(ws, c)) is not None}


def run_again_first(ws: Workspace, hyp_id: str) -> str | None:
    """Why a further round limited to some documents cannot start: no part of the check was read (each was stopped or left,
    or a step of it failed). Such a round would stand where the check's own reading should. Running it again reads them too."""
    parts = [r[0] for r in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hyp_id,))]
    again = _ended_early(ws, hyp_id)
    if parts and again.issuperset(parts):
        return "This check was not read yet. Press Run it again: that searches these documents too."
    return None


def further_round_waits(ws: Workspace, hyp_id: str) -> str | None:
    """Why a further round of this check cannot start yet, or None: a part still choosing its excerpts, or a round
    not graded yet (by a helper, a Claude chat or the queue). A further round then would take the place of that
    part's first round, or fail half-way (review of N5, 0.18.7)."""
    for c in ws.query("SELECT claim_id, stage FROM user_claims WHERE hyp_id=?", (hyp_id,)):
        if c["stage"] in ("terms", "rank"):
            return "This check is still choosing its excerpts: read further once it has finished."
        groups = _rounds(ws, c["claim_id"])
        last = _main_part(groups[-1]) if groups else None
        if last is not None and last["status"] not in ("done", "failed", STOPPED) and not _left(last):
            return ROUND_WAITS  # (hunt phase 1.5: a round that has ended is read again by the further round)
    return run_again_first(ws, hyp_id)


ROUND_WAITS = "This check still has excerpts waiting to be judged: read further once they are judged."


def read_unread_documents(ws: Workspace, hyp_id: str, backend, model: str, k: int = 8, embedder=None,
                          progress: Progress | None = None, should_stop: Callable[[], bool] | None = None) -> dict:
    """Roadmap N5 (0.18.7), *Read these*: the documents with the check's search words that it never read
    (`unread_documents`, its `matching` group), read for every part as a further round limited to them, as for the
    documents added since (the check is not run again, so a person's reviews are kept). A part limited to some
    documents reads only those of them. Returns {"hyp_id", "documents", "passages", "rounds"}."""
    say = _adapt(progress)
    from .check_results import UNREAD_MIN_WORDS, _unread_split
    from .search import docs_matching

    wait = further_round_waits(ws, hyp_id)
    if wait:
        raise ValueError(wait)
    split = _unread_split(ws, hyp_id)
    docs = split[1] if split else set()
    hyp_limit = set(json.loads(ws.scalar("SELECT options_json FROM hypotheses WHERE hyp_id=?", (hyp_id,)) or "{}")
                    .get("doc_ids") or [])
    total, rounds, made = 0, [], []
    again = _ended_early(ws, hyp_id)   # (as for the new documents: read when the part is run again)
    readers = _shared_in_job(backend, model)  # 0.19.13: in the app, every part's local part at one Start
    try:
        try:
            for c in ws.query("SELECT claim_id, text, terms_json, options_json FROM user_claims WHERE hyp_id=? "
                              "ORDER BY part, rowid", (hyp_id,)) if docs else []:
                if c["claim_id"] in again:
                    continue
                limit = set(json.loads(c["options_json"] or "{}").get("doc_ids") or []) or hyp_limit
                # each part reads the documents that hold its own words, within its limit
                mine = sorted(docs_matching(ws, c["text"], json.loads(c["terms_json"] or "[]"),
                                            docs & limit if limit else docs, min_words=UNREAD_MIN_WORDS))
                if not mine:   # never an empty list: that would mean every document
                    continue
                # one excerpt per document if need be (up to UNREAD_ROUND_MAX), not only the check's usual k: the
                # button says "Read these"; what is left over stays on the card for the next press
                r = continue_check(ws, c["claim_id"], backend, model, k=max(k, min(len(mine), UNREAD_ROUND_MAX)),
                                   embedder=embedder, should_stop=should_stop, doc_ids=mine,
                                   progress=lambda s, m, i=None: say(s, m, i or {}), readers=readers)
                made.append((c["claim_id"], r.get("parts") or {}))
                total += len(r["passages"])
                rounds.append({"claim_id": c["claim_id"], "round": r["round"], "passages": len(r["passages"]),
                               "ok": r.get("ok")})
            _local_after(readers)
        finally:
            if readers is not None:
                _let_go(readers)
    except BaseException:
        _undo_rounds(ws, made)   # 0.19.17: stopped or failed half-way: the documents wait for Read these again
        raise
    if _was_stopped(should_stop, readers) and _undo_rounds(ws, made):
        _stopper(lambda: True)()   # 0.19.17: reset to before Read these, and the job ends as stopped
    # Hunt phase 1 (CHECKS-3, the same shape): a round whose AI answers could not be used made its documents "read in
    # this check" (`_unread_split` counts every excerpt shown) though nothing of them counted; it is taken back, as
    # for the documents added since (`read_new_documents`), and the documents wait for Read these again
    failed = any(r["ok"] is False for r in rounds)
    if failed:
        _drop_failed_reading(ws, made)
    after = _unread_split(ws, hyp_id) if rounds else None
    left = after[1] if after else docs
    return {"hyp_id": hyp_id, "documents": len(docs), "documents_read": len(docs - left), "left": len(left & docs),
            "passages": total, "rounds": rounds, "failed": failed}


def second_opinion(ws: Workspace, hyp_ids: list[str], backend, main_model: str, second_model: str,
                   progress: Progress | None = None, should_stop: Callable[[], bool] | None = None) -> dict:
    """Let a second model grade every excerpt the checks of these hypotheses already read, with the same prompt,
    to see where two models disagree. The answers are kept apart (they never change an answer).

    Only one model is in memory at a time: the main model is unloaded first (where the server allows it: Ollama),
    and the second model when it is done. Excerpts the second model already graded are not asked again.
    Returns {"hypotheses", "rounds", "graded", "skipped", "failed", "unloaded": [...]}.
    """
    say = _adapt(progress)
    stop = _stopper(should_stop)
    if not second_model:
        raise ValueError("Choose a model for second opinions in Settings first.")
    if second_model == main_model and getattr(backend, "name", "") not in routing.AUDITOR_ROUTES:
        # on Claude the auditor gives the second opinion; it may run on the same model as the checker (Opus)
        raise ValueError("The model for second opinions must be another model than the main one.")
    todo = []
    restricted = 0
    may = access.backend_levels(backend)
    for hid in hyp_ids:
        for c in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part, rowid", (hid,)):
            for t in _check_tasks(ws, c["claim_id"]):
                if _is_person(t):
                    continue  # no model may read these excerpts
                if t["status"] != "done":
                    continue  # 0.19.17: not read yet (waits for the local model, Claude Code, or failed): no first
                    # reading to compare with, and the excerpts are not shown as cards to find the difference on
                with ws.connect() as cx:  # the setting of its documents now (it may have changed since)
                    lv = access.label_payload(cx, json.loads(t["payload_json"]), provider=access.provider_of(backend))
                if lv not in may:  # 0.11: a local excerpt has a second opinion only from a second local model
                    restricted += len(json.loads(t["payload_json"])["passages"])
                    continue
                todo.append((hid, t))
    out = {"hypotheses": len(hyp_ids), "rounds": len(todo), "graded": 0, "skipped": 0, "failed": 0, "unloaded": [],
           "restricted": restricted}
    if not todo:
        return out
    unload = getattr(backend, "unload", None)
    if unload and main_model and unload(main_model):  # free its memory before the second model loads
        out["unloaded"].append(main_model)
    # every task first (0.8): with Claude Code they all wait in the queue at once
    plan = []
    for hid, t in todo:
        tid = f"second:{t['task_id']}:{second_model}"
        st = ws.scalar("SELECT status FROM tasks WHERE task_id=?", (tid,))
        if st == "done":
            out["skipped"] += 1
            continue
        payload = json.loads(t["payload_json"])
        payload["second_model"] = second_model
        with ws.connect() as cx:
            if st is not None:  # asked again after a failure: three new attempts
                cx.execute("UPDATE tasks SET status='pending', attempts=0 WHERE task_id=?", (tid,))
                access.relabel(cx, [tid])  # with its documents' settings of now, not of its first try
                if tasks.queue_mode():
                    tasks.mark_queued(cx, [tid])
            else:
                tasks._insert_task(cx, tid, "second", second_model, payload)
        plan.append((tid, payload))
    try:
        for n, (tid, payload) in enumerate(plan, 1):
            stop()
            say("grade", f"The second opinion is reading {len(payload['passages'])} excerpts ({n} of {len(plan)})",
                {"index": n, "total": len(plan)})
            ok, _errs = tasks.run_one(ws, tid, backend, second_model)
            out["graded" if ok else "failed"] += 1
    finally:
        if unload and unload(second_model):
            out["unloaded"].append(second_model)
    say("grade_done", f"The second opinion read the excerpts of {len(hyp_ids)} "
        f"{'hypothesis' if len(hyp_ids) == 1 else 'hypotheses'}", {"ok": not out["failed"]})
    return out


def history(ws: Workspace, threshold: float | None = None, limit: int | None = None, query: str | None = None,
            status: str | None = None, batch_id: str | None = None, _checks: dict | None = None,
            hyp_id: str | None = None) -> list[dict]:
    """Every hypothesis checked in the project, newest first, with its status (computed in a few queries).

    `supports`, `partly`, `refutes` count the excerpts whose judgement counts at this threshold; `uncounted` the
    judged excerpts below it; `docs_*` count documents as on the result page. With `limit`, the checks and
    judgements of each hypothesis are read as it is reached, so a short list does not read every check.
    `_checks`: every claim's check tasks already read (`_light_checks`, by `evidence_map`). `hyp_id`: only that one.
    """
    thr = _threshold(ws, threshold)
    away = note_cut_off(ws)   # (not finished in the copy they came from)
    hyps = ws.query("SELECT * FROM hypotheses ORDER BY created_at DESC, rowid DESC")
    claims: dict[str, list] = {}
    for r in ws.query("SELECT claim_id, hyp_id, part, model, options_json, stage FROM user_claims ORDER BY part, rowid"):
        claims.setdefault(r["hyp_id"] or r["claim_id"], []).append(r)
    rounds: dict[str, list] = _checks if _checks is not None else {}
    ver: dict[str, list] = {}
    ai_of: dict[tuple[str, str], str | None] = {}
    first_of: dict[str, list] = {}  # 0.11.2: the excerpts as the first model judged them, where a stronger one read again
    from .docrole import nonscientific_docs
    from .people import me as _me

    me = _me()
    nonsci = nonscientific_docs(ws)  # 0.18.6: their judgements are shown, never counted (verdicts.set_aside)
    ver_all: dict[str, list] = {}    # with them counted, for the status text (only when there are any)
    # 0.19.0 (K3): the hypotheses that count them in their own check, and their parts (nothing is set aside there)
    from .nonscientific import counting_hyps

    counting_all = counting_hyps(ws)
    counting = counting_all if nonsci else set()
    counting_cids = {c["claim_id"] for hid in counting for c in claims.get(hid, [])}

    def load(cids: list[str] | None) -> None:
        """The check tasks and judgements of these claims (of all, with None)."""
        if _checks is None:
            rounds.update(_light_checks(ws, cids))
        sql = ("SELECT subject_id, passage_id, verdict, confidence, doc_id, user_verdict, model, ai_history_json, "
               "user_by, suggestion_json FROM verifications WHERE subject_kind='user_claim'")
        if cids is None:
            vs = ws.query(sql)
        else:
            vs = [v for cid in cids for v in ws.query(sql + " AND subject_id=?", (cid,))]
        for v in vs:
            ns = nonsci if v["subject_id"] not in counting_cids else None
            f = first_reading(v)
            if f is not None:
                ef = effective(f)
                first_of.setdefault(v["subject_id"], []).append(
                    {**set_aside([ef], ns)[0], "_counts_as": ef} if ns else ef)
            e = effective(v)
            if ns:
                ver_all.setdefault(v["subject_id"], []).append(e)
                e = set_aside([e], ns)[0]
                e["_counts_as"] = v  # the row as it was: whether it counts is asked of it (_counting needs user_verdict)
            # 0.14.3: "changed by you" counts your own changes only (a colleague's judgement counts where you made none)
            e["_mine"] = bool(v["user_verdict"]) and (v["user_by"] or me) == me
            e["_changed"] = changed_by_person(v) and e["_mine"]
            e["_ai_judged"] = v["verdict"] in ("supports", "partially_supports", "refutes")
            ver.setdefault(v["subject_id"], []).append(e)
            if v["model"] != PERSON:  # 0.19.17: a second opinion differs only from a model's first reading
                ai_of[(v["subject_id"], v["passage_id"])] = v["verdict"] if v["verdict"] in GRADES else None

    if not limit:
        load(None)
    second: dict[tuple[str, str], str | None] = {}  # the latest second-model grade of each excerpt
    for r in ws.query("SELECT subject_id, passage_id, verdict FROM second_opinions ORDER BY at, rowid"):
        second[(r["subject_id"], r["passage_id"])] = r["verdict"] if r["verdict"] in GRADES else None
    from .check_results import added_since, check_mark, evidence_added, part_read

    marks = {r[0]: r[1] for r in ws.query(
        "SELECT substr(key, ?), CAST(value AS INT) FROM meta WHERE key LIKE ? OR key LIKE ?",
        (len(DOC_MARK) + 1, DOC_MARK + "h:%", DOC_MARK + "r:%"))}
    added = evidence_added(ws)  # the result page's own (new_documents): theory and working documents are no evidence
    q = (query or "").lower().strip()
    labels: dict[str, str] = {}

    def label(fw: str | None) -> str:
        if fw not in labels:
            try:
                f = frameworks.get(fw or "sdg", ws)
                labels[fw] = f.label if f else ""
            except ValueError:
                labels[fw] = ""
        return labels[fw]

    out = []
    for h in hyps:
        if h["hyp_id"].startswith("prep"):  # a "Look before checking" in progress, not a check
            continue
        if q and q not in (h["text"] or "").lower():
            continue
        if batch_id and h["batch_id"] != batch_id:
            continue
        if hyp_id and h["hyp_id"] != hyp_id:
            continue
        parts = claims.get(h["hyp_id"], [])
        if limit:
            load([c["claim_id"] for c in parts])
        st, st_any, st_first, counts, read = [], [], [], {"supports": 0, "partially_supports": 0, "refutes": 0}, 0
        st_all: list[str] = []  # 0.18.6: counting the Non-scientific documents too
        all_vs = []
        uncounted = corrected = reviewed = to_review = disagree = 0
        part_reads: list = []  # per part (hunt phase 1.5: a document is read for the parts that read it, `added_since`)
        limited = False
        for_you: list[bool] = []  # 0.14.3: per part, whether all it waits for is your own judgement
        for c in parts:
            rs = rounds.get(c["claim_id"], [])
            groups = _group_rounds(rs)  # by round, as the result page does (0.11.1: the two disagreed on "waiting")
            sts = [_round_status(g) for g in groups]
            counts_, _failed = _counting(groups, sts)  # 0.14.3: not the AI's judgements of a round that failed
            vs = [v for v in ver.get(c["claim_id"], []) if counts_(v.get("_counts_as", v))]
            all_vs += vs
            wt = bool(groups) and _round_waiting(groups[-1])
            sts = sts or (["failed"] if h["hyp_id"] in away else [])
            st.append(_status_of_rounds(sts, vs, thr, c["stage"], wt))
            st_all.append(_status_of_rounds(sts, [v for v in ver_all.get(c["claim_id"], []) if counts_(v)], thr,
                                            c["stage"], wt) if c["claim_id"] in ver_all else st[-1])
            for_you.append(st[-1] == "not_checked" and "done" in sts and any(_waits_for_person(v) for v in vs))
            st_any.append(_status_of_rounds(sts, vs, 0.0, c["stage"], wt))
            if c["claim_id"] in first_of:  # the stepped-up excerpts as first judged, the others as they are
                firsts = {(x["passage_id"]) for x in first_of[c["claim_id"]]}
                vf = [x for x in first_of[c["claim_id"]] if counts_(x.get("_counts_as", x))] + \
                     [x for x in vs if x["passage_id"] not in firsts]
                st_first.append(_status_of_rounds(sts, vf, thr, c["stage"], wt))
            else:
                st_first.append(st[-1])
            part_reads.append(part_read(rs))
            for r in rs:
                shown = _excerpts(r)
                read += len(shown)
                for pid, did, *_title in shown:
                    key = (c["claim_id"], pid)
                    if key in second and key in ai_of and second[key] != ai_of[key]:
                        disagree += 1
            limited = limited or bool(json.loads(c["options_json"] or "{}").get("doc_ids"))
            for v in ver.get(c["claim_id"], []):
                corrected += v["_changed"]
                reviewed += v["_mine"]  # 0.14.3: your own judgements, as on the result and in Excel
                if v["verdict"] in counts and counts_(v.get("_counts_as", v)):
                    if (v["confidence"] or 0) >= thr:
                        counts[v["verdict"]] += 1
                    else:
                        uncounted += 1
        if not parts and h["queue"] != "waiting":
            continue
        if not parts:  # a check by queue waiting for its parts (0.8)
            st, st_any = ["waiting"], ["waiting"]
        to_review = max(0, read - reviewed)
        s = st[0] if len(st) == 1 else aggregate(st)
        s_first = (st_first[0] if len(st_first) == 1 else aggregate(st_first)) if st_first else s
        if status and s != status:
            continue
        first = parts[0] if parts else {"claim_id": h["hyp_id"], "model": None, "options_json": h["options_json"]}
        model = h["model"] or first["model"] or json.loads(first["options_json"] or "{}").get("model", "")
        asked = [rs for rs in (rounds.get(c["claim_id"], []) for c in parts) if rs]
        if asked and h["queue"] != "waiting" and all(person_only(rs) for rs in asked):
            model = ""   # only a person judged it
        bal = balance(all_vs, thr)
        cutoff = max(h["created_at"] or "", h["docs_checked_at"] or "")
        since = 0 if limited else len(added_since(added, cutoff, part_reads, check_mark(ws, h, marks)))
        st_text = None
        if s == "waiting" and _only_local([c for c in parts if c["hyp_id"] == h["hyp_id"]],
                                          lambda cid: rounds.get(cid, [])):  # only_local_waits, from what is read
            st_text = WAITING_LOCAL
        elif s == "not_checked" and any(for_you) and all(y for y, x in zip(for_you, st) if x == "not_checked"):
            st_text = WAITING_YOU
        elif st_all and nonsci_text(s, st_all[0] if len(st_all) == 1 else aggregate(st_all)):
            st_text = UNSUPPORTED_NONSCI  # 0.18.6: only Non-scientific documents speak to it
        out.append({"hyp_id": h["hyp_id"], "claim_id": first["claim_id"], "created_at": h["created_at"],
                    "claim": h["text"], "text": h["text"], "framework": h["framework"] or "", "target": h["code"] or "",
                    "code": h["code"] or "", "code_label": label(h["framework"]) if h["code"] else "", "status": s,
                    "status_text": st_text,
                    # why a part failed at a step, or that it was stopped (check_ends.py), under the status
                    "ended_why": ELSEWHERE_WHY if h["hyp_id"] in away else ended_why(ws, h["hyp_id"]) if any(x in ("failed", "not_checked") for x in st) else None,
                    # 0.18.6: the answer counting the Non-scientific documents too
                    "status_all_sources": (st_all[0] if len(st_all) == 1 else aggregate(st_all)) if st_all else s,
                    "count_nonscientific": h["hyp_id"] in counting_all,  # 0.19.0 (K3): its own setting
                    "status_any": st_any[0] if len(st_any) == 1 else aggregate(st_any),
                    "supports": counts["supports"], "partly": counts["partially_supports"], "refutes": counts["refutes"],
                    "uncounted": uncounted, "corrected": corrected, "reviewed": reviewed, "to_review": to_review,
                    "docs_supporting": bal["docs_supporting"],
                    "docs_partly": bal["docs_partly"], "docs_refuting": bal["docs_refuting"],
                    "passages_read": read, "parts": len(parts), "model": model, "batch_id": h["batch_id"] or "",
                    "origin": h["origin"] or "", "origin_id": h["origin_id"] or "",
                    "lean": bal["lean"], "note": h["note"] or "", "docs_added_since": since,
                    "disagreements": disagree,
                    "status_before_stronger": s_first if s_first != s else None})
        if limit and len(out) >= limit:
            break
    if batch_id:
        out.reverse()  # a set reads in the order it was typed
    return out


# ---------------------------------------------------------------------------------------------
# frameworks and batches
# ---------------------------------------------------------------------------------------------
def suggest_targets(text: str, n: int = 5, framework: str = "sdg", ws: Workspace | None = None) -> list[dict]:
    """Codes of a framework (by default the SDG targets) whose wording is closest to the claim: a starting point."""
    fw = frameworks.get(framework, ws)
    out = fw.suggest(text, n) if fw else []
    for x in out:
        x["goal"] = int(x["group"]) if framework == "sdg" and str(x.get("group", "")).isdigit() else x.get("group")
    return out


BATCH_COLUMNS = ("hypothesis", "claim", "text", "statement")


def parse_batch(text: str) -> list[dict]:
    """Hypotheses from CSV text (a column hypothesis, claim, text or statement; optional framework and code or
    target; comma, semicolon or tab separated, as spreadsheets save them) or from plain text, one hypothesis per
    line (blank lines and lines starting with # are skipped)."""
    text = (text or "").lstrip("\ufeff")
    lines = text.splitlines()
    first = lines[0] if lines else ""
    delim = max(",;\t", key=first.count) if first else ","
    head = [x.strip().strip('"').lower() for x in first.split(delim)] if first.count(delim) else []
    # A spreadsheet of one column has no separator in its header: a first line that is exactly a column name
    # ("hypothesis", any case, in quotes or not) is that header, so the word is no hypothesis and quoted cells
    # (a hypothesis with a comma) lose their quotes. A plain list, one hypothesis per line, is read as before.
    # Its cells are whole lines (a comma typed in a cell left unquoted stays in the hypothesis), so no separator.
    if not head and first.strip().strip('"').strip().lower() in BATCH_COLUMNS:
        head, delim = [first.strip().strip('"').strip().lower()], "\x1f"
    items: list[dict] = []
    if any(c in head for c in BATCH_COLUMNS):
        reader = csv.DictReader(io.StringIO(text), delimiter=delim)
        cols = {c.strip().lower(): c for c in (reader.fieldnames or []) if c}
        col = next(cols[c] for c in BATCH_COLUMNS if c in cols)
        for r in reader:
            # hunt phase 1.5: ENLENS's own CSV protects a cell a spreadsheet could take for a formula with an
            # apostrophe (review.csv_cell); read back, the hypothesis is the text without it
            t = " ".join(csv_uncell(r.get(col) or "").split())
            if not t:
                continue
            code = (r.get(cols.get("code", ""), "") or r.get(cols.get("target", ""), "") or "").strip()
            fw = (r.get(cols.get("framework", ""), "") or "").strip()
            items.append({"text": t, "framework": fw or ("sdg" if code else None), "code": code or None})
    else:
        for line in lines:
            t = " ".join(line.split())
            if t and not t.startswith("#"):
                items.append({"text": t, "framework": None, "code": None})
    if len(items) > 500:
        raise ValueError("At most 500 hypotheses per batch.")
    return items


def check_batch(ws: Workspace, items: list[dict], backend, model: str, progress: Progress | None = None,
                should_stop: Callable[[], bool] | None = None, **options: Any) -> dict:
    """Check several hypotheses one after the other. A problem with one is recorded and the next is checked; a
    problem with the model service stops the batch (what was done is kept)."""
    readers = access.Readers(backend, model)  # 0.13.11: one local model for the whole batch, let go at its end
    try:
        out = _check_each(ws, items, backend, model, _adapt(progress), should_stop, readers, options)
        _local_after(readers)  # 0.19.13: the local parts of every check, once the local model is started
        return out
    finally:
        _let_go(readers)


def _check_each(ws, items, backend, model, say, should_stop, readers, options) -> dict:
    from .llm import BackendError

    batch_id = _new_id("b")
    done: list[str] = []
    errors: list[dict] = []
    stopped = None
    for i, it in enumerate(items, 1):
        if should_stop and should_stop():
            stopped = "Stopped."
            break
        say("item", f"Hypothesis {i} of {len(items)}", {"index": i, "total": len(items), "text": it["text"]})
        try:
            hid = check_hypothesis(ws, it["text"], backend, model, framework=it.get("framework"), code=it.get("code"),
                                   batch_id=batch_id, progress=lambda s, m, info=None, _i=i: say(s, m, {**(info or {}),
                                                                                                    "index": _i}),
                                   should_stop=should_stop, readers=readers, **options)
            done.append(hid)
        except BackendError as e:
            stopped = str(e)
            if getattr(e, "kept", None):
                done.append(e.kept)
            break
        except ValueError as e:
            errors.append({"index": i, "text": it["text"], "error": str(e)})
    return {"batch_id": batch_id, "checked": done, "errors": errors, "stopped": stopped, "total": len(items)}


# ---------------------------------------------------------------------------------------------
# moved to their own modules (roadmap H6); imported last, so they can reach everything above through `_cc.`
# ---------------------------------------------------------------------------------------------
from .check_results import (  # noqa: E402,F401
    _threshold, certainty_word, _locations, locate, _breaks, _round_notes, _readers_of, _opens_with_pronoun,
    _reference_locations, _in_excerpt, _place_kept, result, _result, hypothesis_result, MODEL_ROLES,
    models_used, models_text, _second_opinions, _shown_docs, new_documents, unread_documents,
)
from .check_exports import (  # noqa: E402,F401
    evidence_map, document_answers, MAP_SYMBOL, map_table, CALIBRATION_BINS, calibration, export_rows, hypothesis_rows,
    _assessment_text, JUDGEMENT_TEXT, _local_dt, ResultCache, export_table, not_read_text, _part_text,
    _earlier, strictness_text, summary_table, write_xlsx,
)
from .check_ends import (  # noqa: E402,F401
    ELSEWHERE_WHY, LEFT_WHY, STOPPED, STOPPED_WHY, answered, answered_round, carry, drop_plan, end_part, end_unread, ended, ended_why, holds, read_through, reopen, run_again, step_failed, stop_check,
    note_cut_off, take_back_parts, take_over, to_run_again, unplanned,
)
from .judgements import (  # noqa: E402,F401
    _KEEP, set_judgement, _set_judgement, reread_excerpt, more_available, delete_claim, delete_hypothesis,
    _note_removed, _log_removed, set_note,
)
