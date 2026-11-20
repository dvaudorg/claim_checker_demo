"""What the endpoints of the web app share: the errors, the background jobs, the readers of query strings and
bodies, and the small helpers that write exports (split out of server.py in 0.16)."""
from __future__ import annotations

import io
import json
import math
import re
import threading
import time
import traceback
import uuid
from pathlib import Path
from contextlib import contextmanager
from typing import Any, Callable, Iterable

from .progress import Tracker
from .. import claimcheck, llm
from ..localgate import LocalGate
from ..llm import BackendError

MAX_UPLOAD = 2 * 1024 ** 3   # bytes per file
MAX_JSON = 20 * 1024 ** 2    # bytes per JSON body (a batch of hypotheses, a codebook)
UPLOAD_BATCH_MAX = 100       # characters of an upload batch's name (the page's are about 20; a folder: 255 bytes)


class ApiError(Exception):
    def __init__(self, status: int, message: str, kind: str = "request", extra: dict | None = None):
        super().__init__(message)
        self.status, self.message, self.kind, self.extra = status, message, kind, extra or {}


class Cancelled(Exception):
    pass


# ---------------------------------------------------------------------------------------------
# jobs
# ---------------------------------------------------------------------------------------------
class Job:
    def __init__(self, kind: str, title: str, project: str | None):
        self.id = uuid.uuid4().hex[:12]
        self.kind, self.title, self.project = kind, title, project
        self.state = "queued"
        self.created = time.time()
        self.started: float | None = None
        self.finished: float | None = None
        self.progress: Any = {}
        self.tracker: Tracker | None = None
        self.result: Any = None
        self.error: str | None = None
        self.error_kind: str | None = None
        self.scope: str | None = None   # 0.7: what a job is about within its project (a document id), to find it again
        self.queue = False              # 0.8: its tasks wait in the queue for Claude Code
        self.cancel = threading.Event()
        # 0.18 (M6): its turn in its project (see Jobs and LANES)
        self.lane: str | None = None    # what it changes in the project, if more than its own results
        self.serial: str | None = None  # jobs with the same serial run one after the other
        self.order = (0.0, 0)           # its place in the project's queue (lower: earlier)
        self.admitted = False           # it has had its turn in the project (it runs, or waits only for the model)
        self.blocker: Job | None = None  # the job it waits for, while it waits for its turn
        self.background = False         # started by the app itself (the shared folder's poller), not the person
        # 0.19.4: the local model was refused for memory ({"need", "free", "short"}); how to run the job again
        # (Jobs.again), and whether this run starts the local model whatever memory is free ("Start it anyway")
        self.memory: dict | None = None
        self.again_args: tuple | None = None
        self.force_local = False
        # 0.19.13: whether the local model may start in this job (localgate): it waits for its own Start when the job
        # also has work for Claude
        self.gate = LocalGate()
        self.used_models: set[tuple[str, str]] = set()   # 0.19.15: (address, model) of the local models it asked
        # hunt phase 1.5: the title a notification gives a job about a document marked Only a local AI or No AI (its
        # own title, or its error, would name it on a lock screen: notify.note_for); None: its title
        self.note_title: str | None = None
        # hunt phase 1.5: the job's `ended` listeners have run (Jobs.start sets it False until then). Its state says
        # "done" at once for the page; whoever waits for a project's jobs to end (a removal, quitting) waits for this,
        # as a listener still reads the project (a removal closed its connection under it, and the app crashed)
        self.settled = True
        # triage VIEWS1: what `Jobs.start(unique=<key>)` compares: the same work (a check's words, a list's), None: any
        self.unique: str | None = None

    def view(self, full: bool = True) -> dict:
        end = self.finished or time.time()
        out = {"id": self.id, "kind": self.kind, "title": self.title, "project": self.project, "state": self.state,
               "created_at": self.created, "started_at": self.started, "finished_at": self.finished,
               "seconds": round(end - (self.started or end), 1), "error": self.error, "error_kind": self.error_kind,
               "scope": self.scope, "queue": self.queue, "waiting_for": self.waiting_for(),
               "background": self.background, "where": job_where(self),
               # 0.19.15: the person pressed Stop (many jobs then end "done" with what they had): its panel goes
               "stopped": self.cancel.is_set()}
        local = local_reader(self)
        if local is not None:   # 0.19.6: the local model reads for it now, whatever Settings' AI is
            out["local_model"] = local
        # 0.19.13: its local part: whether it waits for its Start, how much waits, the model and its memory
        out["local"] = self.gate.view()
        if self.error_kind == "memory":   # 0.19.4: the numbers for the local panel, and whether it can run again
            out["memory"] = self.memory
            out["can_run_again"] = self.again_args is not None
        if full:
            out["progress"] = self.tracker.state() if self.tracker else self.progress
            out["result"] = self.result
        return out

    def waiting_for(self) -> dict | None:
        """0.18 (M6): the job of the same project this one waits for, in words, while it waits for its turn."""
        b = self.blocker
        if b is None or self.admitted or self.state != "queued":
            return None
        return {"id": b.id, "kind": b.kind, "title": b.title, "message": f"Queued: starts when “{b.title}” has finished"}

    def waits_on_queue(self) -> bool:
        """0.12: its work waits in the queue for Claude Code right now (not its own steps on this computer)."""
        if not self.queue or self.state not in ("queued", "running"):
            return False
        return (latest_report(self) or {}).get("phase") == "queue"


# 0.18 (M6): jobs wait their turn. Jobs of one project that change the same things do not run at the same time: the
# later one waits in the project's queue (state "queued", `waiting_for` says for which job) and starts when its turn
# comes, first come first served; it can be cancelled while it waits. A job's lane says what it changes besides its own results; a job in no
# lane (a check, labels, themes, the glossary, a codebook tried out …) reads the documents and writes its own results,
# so such jobs run beside each other (and the chat model still serves one at a time: `model_lock`).
#   reader  the new reader: it replaces a document's passages and moves every result on them, in one step. A job that
#           holds passage ids from before would write its results onto passages that are gone, so it runs alone in
#           its project: it waits until no other job of the project runs, and while it runs every other job waits
#           for it. While it waits, it and the jobs waiting behind it hold back only search by meaning and other
#           moves (WAITING_HOLDS): the rest of the project's work goes on, so a move waiting behind a check that waits
#           for Claude Code never stalls the whole project (it takes the first moment nothing else runs).
#   corpus  adding documents: new documents and passages, their vectors for search by meaning, the glossary and codes.
#   index   setting up search by meaning: vectors for every passage without one (adding documents makes them too, so
#           the two would prepare the same passages twice).
#   sync    a round of the shared folder: it brings colleagues' documents and work in (a merge); never while documents
#           are being added or read again, and never two at once. It runs beside checks, as a colleague's zip does.
LANES: dict[str, set[str]] = {
    "corpus": {"corpus", "index", "sync"},
    "index": {"corpus", "index"},
    "sync": {"corpus", "sync"},
}
ALONE = "reader"
WAITING_HOLDS = {ALONE, "index"}  # a move still waiting, and what waits behind it, hold back only jobs of these lanes
ONE_START = threading.Lock()  # a look for the same job already there, then the start of a new one, as one step
LANE_OF_KIND = {"ingest": "corpus", "new_reader": "reader", "index": "index", "folder-sync": "sync"}
# (one document read with the new reader is a job of kind "reread", as reading one excerpt again is: its start names
# the lane.) The project's jobs in the second lanes that still wait move behind a new job of the first: search by
# meaning after the new reader, so no passage is prepared twice.
BEHIND = {ALONE: {"index"}}

# 0.19: where a job's work goes, for the sidebar's work box ("where" in the job's view): "here" (this computer only:
# the reader, the embedding model, the local model), "crossref" (only DOIs, or a title, first author's family name and
# year, go online), "none" (it reads no document:
# installs and downloads). A kind not named uses the AI of Settings, so the box names that AI.
WHERE_OF_KIND = {
    **dict.fromkeys(("ingest", "index", "new_reader", "new_reader_preview", "folder-sync", "keywords", "terms",
                     "themes", "theme-new", "codebook-try", "bibliography", "read-local", "queue-local-mix",
                     "queue-local-limit"), "here"),
    "retractions": "crossref",
    **dict.fromkeys(("ollama-install", "model-pull", "claude-install", "space-setup"), "none"),
}


_START_LOCKS: dict[str, threading.Lock] = {}
_START_LOCKS_GUARD = threading.Lock()


def start_lock(project: str) -> threading.Lock:
    """Hunt phase 1.5: the project's own lock for the look for the same work already there and the start of a new job,
    as one step (two presses at one moment). Per project, so no other project waits for it; held for the look and the
    start only, never across the work."""
    with _START_LOCKS_GUARD:
        return _START_LOCKS.setdefault(project, threading.Lock())


_STARTING: dict[tuple, dict] = {}   # (project, kind, key) -> {"done": Event, "job"}: a start under way (`once`)


def once(app, project: str, kind: str, key, start: Callable[[], "Job"], clash: Callable[["Job"], bool] | None = None,
         words: str = "") -> "Job":
    """Hunt phase 1.5 (the owner's rule): the server, not only the page's buttons, guards against a double start. A
    second start of the same work (`key`) in the same project gets the job already queued or running back; one of
    other work of the same kind that would clash with a live one (`clash`) is a 409 in `words`. `start()` makes the
    job (its plain mistakes are still reported at once). The project's lock covers the look and the mark of a start
    under way only: `start()` itself (which may wake a local model for half a minute) runs outside it, and a second
    press meanwhile waits for that start alone and gets its job."""
    from types import SimpleNamespace

    mark = (project, kind, key)
    while True:
        with start_lock(project):
            live = [j for j in app.jobs.all() if j.project == project and j.kind == kind
                    and j.state in ("queued", "running")]
            for j in live:
                if getattr(j, "start_key", None) == key:
                    return j
            pending = _STARTING.get(mark)
            if pending is None:
                others = [SimpleNamespace(kind=kind, start_key=m[2]) for m in _STARTING
                          if m[0] == project and m[1] == kind]
                if clash is not None and any(clash(j) for j in live + others):
                    raise ApiError(409, words)
                mine = _STARTING[mark] = {"done": threading.Event(), "job": None}
                break
        pending["done"].wait(120)
        if pending["job"] is not None:
            return pending["job"]
        # (that start failed, in words to its own request: this one tries for itself)
    try:
        job = start()
        job.start_key = key
        mine["job"] = job
        return job
    finally:
        with start_lock(project):
            _STARTING.pop(mark, None)
        mine["done"].set()


def restricted(ws, doc_ids) -> bool:
    """Hunt phase 1.5: whether any of these documents is marked Only a local AI or No AI (a notification about a job
    of them then names none: `Job.note_title`)."""
    from .. import access

    ids = [d for d in doc_ids if d]
    return bool(ids) and any(v in ("local", "none") for v in
                             access.levels(ws, ids, budget=False, provider=None).values())


def job_where(job: Job) -> str | None:
    """Where a job's work goes (WHERE_OF_KIND); None: the AI of Settings. One document read with the new reader is a
    job of kind "reread", as reading one excerpt again with the AI is: its lane tells them apart. 0.19.6: "here" while
    the local model reads for a job that otherwise uses the AI of Settings (themes from documents marked Only a local
    AI are named by it, and the local panel's Start runs a job again on it): the sidebar said "to Claude"."""
    if job.kind == "reread" and job.lane == ALONE:
        return "here"
    where = WHERE_OF_KIND.get(job.kind)
    if where is None and local_reader(job) is not None:
        return "here"
    return where


def latest_report(job: Job) -> dict | None:
    """0.19.6: the latest report of the model at work for a job: the local model's (or a local main model's), or
    Claude Code's queue (phase "queue"); None before the first. A Tracker keeps one; a job of start_queued_job keeps
    the model's and the queue's apart, each stamped with its time ("at"), so the later one is the one at work now."""
    if job.tracker is not None:
        return job.tracker.model
    p = job.progress if isinstance(job.progress, dict) else {}
    m = p.get("model") if isinstance(p.get("model"), dict) else None
    q = p.get("queue") if isinstance(p.get("queue"), dict) else None
    newer = (m if (m.get("at") or 0) > (q.get("at") or 0) else q) if m and q else m or q
    if newer is None or newer is m:
        return newer
    return None if q.get("phase") == "queue_end" else {**q, "phase": "queue"}  # 0.19.14: the wait is over


def local_reader(job: Job) -> str | None:
    """0.19.6: the name of the local model (for documents marked Only a local AI) while it reads for a running job,
    else None ("" when its name is not known). Its "done" between two passages counts only by Claude Code, whose
    queue reports as soon as it has work again: the Claude API reports nothing, so after the local model's "done" it
    may be Claude that reads."""
    if job.state != "running":
        return None
    r = latest_report(job)
    if not r or r.get("who") != "local" or r.get("phase") in ("queue", "refused", "ready"):
        return None
    if r.get("phase") == "done" and not job.queue:
        return None
    return str(r.get("model") or "")


def conflicts(a: Job, b: Job) -> bool:
    """0.18 (M6): whether two jobs may not run at the same time: the same project, and lanes that clash (or the same
    `serial`, such as new themes for one set of themes, which would take the same passages)."""
    if a.project is None or a.project != b.project:
        return False
    if a.serial is not None and a.serial == b.serial:
        return True
    if a.lane == ALONE or b.lane == ALONE:
        return True
    return a.lane is not None and b.lane is not None and b.lane in LANES.get(a.lane, ())


class Jobs:
    """Background work. Jobs that use the chat model run one at a time (a local model serves one request well);
    the others (adding sources, embeddings) run beside them. 0.18 (M6): jobs of one project that change the same
    things wait their turn (LANES), first come first served, except that search by meaning still waiting moves behind
    the new reader (BEHIND), and a move still waiting holds back little (WAITING_HOLDS)."""

    KEEP = 50
    WAKE = 0.25  # seconds: how often a job that waits for its turn looks again (it is also woken when a job ends)

    def __init__(self):
        self.jobs: dict[str, Job] = {}
        self.lock = threading.Lock()
        self.turns = threading.Condition(self.lock)  # 0.18: woken whenever a job ends or is cancelled
        self.model_lock = threading.Lock()
        self.ended: list[Callable[[Job], Any]] = []   # 0.18: called with every job that ends (the poller listens)
        self._seq = 0
        self.removing: set[str] = set()   # hunt phase 1: projects being removed: no job starts in them (`removal`)

    def start(self, kind: str, title: str, project: str | None, fn: Callable[[Job], Any], uses_model: bool,
              unique: bool | str = False, lane: str | None = None, serial: str | None = None, background: bool = False,
              if_free: bool = False, scope: str | None = None, force_local: bool = False,
              local_start: str | None = None) -> Job | None:
        """`unique`: when a job of this kind is already queued or running for the project, that one is returned and
        nothing starts (a second press of a button, or a second tab, must not do the same work twice). A string
        (triage VIEWS1) narrows that to a job started with the same string: the same check, or the same list, of the
        project, while other checks start beside it; a job of it that was stopped is not returned (it is ending).

        0.18 (M6): `lane` (default: by kind, LANE_OF_KIND) and `serial` say which jobs of the project this one may not
        run beside (see LANES); it waits for them in the queue. `background`: started by the app, not the person.
        `if_free`: start only when it would not have to wait; None (nothing started) otherwise.

        0.19.13: `local_start` the job's local gate at the start ("go": the person's own Start of the local model,
        "force": Start it anyway); by default it waits for that Start (0.20.1: also in a job whose work is all the
        local model's)."""
        job = Job(kind, title, project)
        job.again_args = (kind, title, project, fn, uses_model, lane, serial, scope)
        job.force_local = force_local
        if force_local or local_start in ("go", "force"):
            job.gate.state = "force" if force_local or local_start == "force" else "go"
        job.gate.should_stop = job.cancel.is_set
        job.lane = lane if lane is not None else LANE_OF_KIND.get(kind)
        job.serial, job.background, job.scope = serial, background, scope
        job.unique = unique if isinstance(unique, str) else None
        with self.lock:
            if project is not None and project in self.removing:   # hunt phase 1: see `removal`
                if if_free:
                    return None
                raise ApiError(409, f"The project “{project}” is being removed: nothing more can start in it.")
            if unique:
                same = [j for j in self.jobs.values() if j.kind == kind and j.project == project
                        and j.state in ("queued", "running")
                        and (unique is True or (j.unique == unique and not j.cancel.is_set()))]
                if same:
                    return same[0]
            self._seq += 1
            job.order = (float(self._seq), self._seq)
            behind = BEHIND.get(job.lane or "")
            moved = {}
            if behind and project is not None:  # the jobs that still wait and go after it now come after it
                for j in self.jobs.values():
                    if j.project == project and j.lane in behind and j.state == "queued" and not j.admitted:
                        moved[j] = j.order
                        j.order = (job.order[0] + 0.5, j.order[1])
            job.blocker = self._blocker(job)
            if if_free and job.blocker is not None:
                for j, order in moved.items():  # nothing started: they keep their places
                    j.order = order
                return None
            self.jobs[job.id] = job
            done = [j for j in self.jobs.values() if j.state in ("done", "error", "cancelled")]
            for j in sorted(done, key=lambda j: j.created)[:-self.KEEP or None] if len(done) > self.KEEP else []:
                self.jobs.pop(j.id, None)

        def run():
            lock = self.model_lock if uses_model else None
            held = {"thread": None}   # the job's turn at the model: let go while its local gate waits for the person

            def release() -> bool:
                if lock is None or held["thread"] != threading.get_ident():
                    return False
                held["thread"] = None
                lock.release()
                return True

            def take() -> None:
                if lock is None or held["thread"] is not None:
                    return
                while not lock.acquire(timeout=0.5):
                    if job.cancel.is_set():
                        return
                held["thread"] = threading.get_ident()

            try:
                self._wait_turn(job)
                if lock:
                    while not lock.acquire(timeout=0.5):
                        if job.cancel.is_set():
                            raise Cancelled()
                    held["thread"] = threading.get_ident()
                job.gate.hold = (release, take, lambda: lock is None or held["thread"] is not None)
                try:
                    if job.cancel.is_set():
                        raise Cancelled()
                    job.state, job.started = "running", time.time()
                    from .. import access
                    from ..localgate import GATE

                    token = access.FORCE_LOCAL.set(job.force_local)   # 0.19.4: Start it anyway, for this job only
                    gate_token = GATE.set(job.gate)                   # 0.19.13: the local model waits for its Start
                    used_token = llm.USED.set(job.used_models)        # 0.19.15: the local models it asks, for Stop
                    try:
                        job.result = fn(job)
                        job.gate.drain(job.cancel.is_set)   # local items a feature handed over and did not wait for
                    finally:
                        llm.USED.reset(used_token)
                        GATE.reset(gate_token)
                        access.FORCE_LOCAL.reset(token)
                    with self.lock:   # hunt phase 1: as one step with Stop's look at the state (Jobs.cancel)
                        job.state = "cancelled" if job.cancel.is_set() and job.result is None else "done"
                finally:
                    if lock and held["thread"] is not None:
                        held["thread"] = None
                        lock.release()
            except Cancelled:
                job.state = "cancelled"
            except llm.MemoryShort as e:  # 0.13.11: in plain words, not as "the AI model is not answering"
                job.state, job.error, job.error_kind = "error", str(e), "memory"
                job.memory = {"need": e.need, "free": e.free, "short": True, "model": e.model}
                if not job.gate.memory:   # 0.19.13: the same numbers on its local part, which waits again
                    job.gate.refused(e)
            except BackendError as e:
                stopped = job.cancel.is_set() and str(e).startswith("Stopped")
                job.state, job.error, job.error_kind = ("cancelled", None, None) if stopped else ("error", str(e), "backend")
            except (ValueError, KeyError, FileNotFoundError) as e:
                job.state, job.error, job.error_kind = "error", (e.args[0] if isinstance(e, KeyError) and e.args
                                                                 else str(e)), "request"
            except Exception as e:  # pragma: no cover - a bug: keep the app running and show it
                traceback.print_exc()
                job.state, job.error, job.error_kind = "error", f"Unexpected problem: {e}", "internal"
            finally:
                job.gate.end()   # 0.19.13: its local part reads nothing more once the job has ended (an error, say)
                if job.cancel.is_set() and job.used_models:
                    # 0.19.15: Stop lets go of the local models this job loaded, at once (not after Ollama's 15
                    # minutes): nothing stays in memory that the person did not ask to keep working. A model another
                    # job of the app still waits for or reads with is kept (it would only be loaded again)
                    with self.lock:
                        busy = set().union(*(j.used_models for j in self.jobs.values()
                                             if j is not job and j.state in ("queued", "running")))
                    free = set(job.used_models) - busy
                    if free:
                        threading.Thread(target=llm.let_go, args=(free,), daemon=True,
                                         name=f"let-go-{job.id}").start()
                elif job.used_models:
                    # I6: a job that ended by itself lets go of an MLX model at once too: Ollama's MLX runner holds its
                    # prompt cache (up to 8 GiB) for the 15 minutes the model is kept; a llama.cpp model stays, as it
                    # does not grow. Nothing is loaded to unload it, and a model another job uses is kept
                    with self.lock:
                        busy = set().union(*(j.used_models for j in self.jobs.values()
                                             if j is not job and j.state in ("queued", "running")))
                    free = set(job.used_models) - busy
                    if free:
                        threading.Thread(target=llm.let_go, args=(free,), kwargs={"runner": "mlx"}, daemon=True,
                                         name=f"let-go-mlx-{job.id}").start()
                job.finished = time.time()
                if job.tracker is not None:
                    job.tracker.finish()
                with self.turns:  # 0.18: the jobs that wait for this one look again now
                    self.turns.notify_all()
                try:
                    for listener in list(self.ended):
                        try:
                            listener(job)
                        except Exception:  # noqa: BLE001 - a listener never stops the job's thread from ending well
                            traceback.print_exc()
                finally:
                    with self.turns:   # (hunt phase 1.5: now it has ended for those who wait on it: `settled`)
                        job.settled = True
                        self.turns.notify_all()

        job.settled = False
        threading.Thread(target=run, daemon=True, name=f"job-{kind}-{job.id}").start()
        return job

    def again(self, job: Job, force_local: bool = False) -> Job:
        """0.19.4: run a job the local model was refused in for memory again, the same work from the start (what it
        had done is kept, as each kind resumes where it stopped); `force_local` starts the local model whatever memory
        is free (the person chose "Start it anyway")."""
        if job.error_kind != "memory" or job.again_args is None:
            raise ValueError("Only a job the local model was not started in can run again from here.")
        kind, title, project, fn, uses_model, lane, serial, scope = job.again_args
        # triage VIEWS1: the same work (a check's words) started again meanwhile and still running is the one returned
        new = self.start(kind, title, project, fn, uses_model, lane=lane, serial=serial, scope=scope,
                         force_local=force_local, local_start="go",  # 0.19.13: the person's own Start
                         unique=job.unique or False)
        if new.again_args[3] is not fn:
            return new
        new.queue = job.queue   # 0.19.6: still Claude Code's work (start_job sets it after Jobs.start): on hold, where
        return new

    # -- 0.18 (M6): the project's queue --------------------------------------------------------------------------
    def _blocker(self, job: Job) -> Job | None:
        """The job `job` waits for (call with the lock held), among the jobs of its project it may not run beside: the
        one just ahead of it in the queue that still waits (it finishes last, so "starts when … has finished" holds),
        else one that has had its turn (the one longest at it)."""
        if job.project is None:
            return None
        parked = set() if job.lane in WAITING_HOLDS else self._parked(job.project)
        running = ahead = None
        for o in self.jobs.values():
            if o is job or o.project != job.project or o.state not in ("queued", "running") or not conflicts(job, o):
                continue
            if o.admitted:
                if running is None or o.order < running.order:
                    running = o
            elif o.order < job.order and not o.cancel.is_set() and o.id not in parked:
                if ahead is None or o.order > ahead.order:
                    ahead = o
        return ahead or running

    def _parked(self, project: str) -> set[str]:
        """The jobs of the project that wait behind a move to the new reader still waiting (the move itself, and the
        moves and search by meaning waiting behind it, directly or through each other): they hold back only jobs of
        their own lanes (WAITING_HOLDS), so a move that waits long never stalls the rest of the project. Call with
        the lock held."""
        waiting = sorted((o for o in self.jobs.values() if o.project == project and o.state == "queued"
                          and not o.admitted and not o.cancel.is_set()), key=lambda o: o.order)
        parked: set[str] = set()
        for i, o in enumerate(waiting):
            if o.lane == ALONE or (o.lane in WAITING_HOLDS and any(p.id in parked and conflicts(o, p)
                                                                   for p in waiting[:i])):
                parked.add(o.id)
        return parked

    def _wait_turn(self, job: Job) -> None:
        """Wait until it is the job's turn in its project (raises Cancelled when it is cancelled meanwhile)."""
        with self.turns:
            while True:
                if job.cancel.is_set():
                    job.blocker = None
                    raise Cancelled()
                job.blocker = self._blocker(job)
                if job.blocker is None:
                    job.admitted = True
                    return
                self.turns.wait(self.WAKE)

    def cancel(self, job: Job) -> None:
        """Stop a job; one that waits for its turn leaves the queue at once (and the jobs behind it move up).

        Hunt phase 1: a job that has already ended is left as it is. Stop that reaches the app just after the end (a
        second tab, a click as the job finishes) set the flag anyway, and the finished job's view said "stopped" from
        then on, so the pages took its whole result for a stopped one (a drafted definition was dropped). The look and
        the flag are one step under the lock, as is the job's own end state (Jobs.start), so a Stop lands either while
        the job still runs (it sees it) or after it ended (nothing changes)."""
        with self.lock:
            if job.state not in ("queued", "running"):
                return
            job.cancel.set()
        with self.turns:
            self.turns.notify_all()

    def busy(self, project: str) -> Job | None:
        """Hunt phase 1: a job of the project that is queued or running (the earliest), if any. A project is not
        removed while one is: the job keeps the Workspace it opened, and its next connection opens the database by its
        path, which after a new project of the same name is made is that project's (it wrote the old project's
        documents into the new one). Call it with the lock held when the removal must not race a new job. Hunt phase
        1.5: a job that has ended but whose `ended` listeners still run (they read the project) counts too."""
        mine = [j for j in self.jobs.values() if j.project == project
                and (j.state in ("queued", "running") or not getattr(j, "settled", True))]
        return min(mine, key=lambda j: j.created) if mine else None

    @contextmanager
    def removal(self, projects: Iterable[str], refuse: Callable[[Job], None] | None = None):
        """Hunt phase 1 (after review): the projects of `projects` that no job of is queued or running, marked as being
        removed for the time of the `with` (yielded as a set): `start` refuses a job in them, so none can start between
        this look and the end of the removal. `refuse(job)`, when given, is called with a busy project's job (it raises,
        to refuse the removal in words); else a busy project is left out. The look and the mark are one step under the
        lock, and the removal itself runs after it: it takes home.LOCK and moves a folder (seconds on Windows, or a
        copy to another disk), and with the lock held the job list, every job start and every finishing job waited."""
        with self.lock:
            free = set()
            for name in projects:
                job = self.busy(name)
                if job is not None:
                    if refuse is not None:
                        refuse(job)
                    continue
                if name not in self.removing:
                    free.add(name)
            self.removing |= free
        try:
            yield free
        finally:
            with self.lock:
                self.removing -= free

    def holder(self, project: str, kind: str, lane: str | None = None) -> Job | None:
        """0.18: the job a new job of `kind` (and `lane`) in `project` would wait for now, if any (the poller asks)."""
        probe = Job(kind, "", project)
        probe.lane = lane if lane is not None else LANE_OF_KIND.get(kind)
        with self.lock:
            probe.order = (float(self._seq + 1), self._seq + 1)
            return self._blocker(probe)

    def all(self) -> list[Job]:
        with self.lock:
            return sorted(self.jobs.values(), key=lambda j: -j.created)

    def get(self, job_id: str) -> Job:
        job = self.jobs.get(job_id)
        if job is None:
            raise ApiError(404, "No such job (jobs are kept until the app is closed).")
        return job


def benchmark_table(res: dict) -> list[dict]:
    """Measures as rows, task kinds as columns, in words."""
    rows = [("Tasks run", "tasks", "n"), ("Failed to answer (errors)", "errors", "n"),
            ("Usable answers on the first try", "usable", "%"), ("Valid JSON", "valid_json", "%"),
            ("Answers with a quote not in the text", "quote_problems", "%"),
            ("Same status as the reference", "same_status", "%"),
            ("Grounded or not: agreement beyond chance (κ)", "grounded_kappa", "k"),
            ("Same grade per passage", "same_passage_grade", "%"),
            ("Has a claim or not: agreement beyond chance (κ)", "claims_kappa", "k"),
            ("Code present or not: agreement beyond chance (κ)", "codes_kappa", "k"),
            ("Passages with exactly the same codes", "same_codes", "%"),
            ("Overlap of SDG targets named", "target_overlap", "%"), ("Same direction on shared targets", "same_direction", "%"),
            ("Median seconds per task", "seconds_median", "n")]
    names = {"verify_set": "Checking claims", "extract": "Extracting claims", "split": "Splitting justifications",
             "label": "Labelling with codes"}
    out = []
    for label, key, fmt in rows:
        vals = {names.get(k, k): v.get(key) for k, v in res["kinds"].items()}
        if all(v is None for v in vals.values()):
            continue
        out.append({"measure": label, **{k: ("–" if v is None else f"{v:.0%}" if fmt == "%" else f"{v:.2f}" if fmt == "k"
                                              else f"{v:g}") for k, v in vals.items()}})
    return out


def _text_with_quote(path: Path, quote: str, name: str) -> bytes | None:
    """A text file as it is, in a page that marks the quote (found as quotes are: line breaks and typography do not
    matter) with the id "quote", so a link to …#quote scrolls to it. None when the quote is not in the file."""
    import html

    from ..ingest import decode_text
    from ..textutil import find_quote

    # 0.14.3: read as the document was read when it was added (a Windows-1250 file kept its accented letters there,
    # so its quotes are found here too)
    data = path.read_bytes()
    html_file = path.suffix.lower() in (".html", ".htm")
    # 0.14.3: a quote accepted earlier is placed, not checked again (the whole-word rule is for new answers; a long
    # quote cut at 2,000 characters may end inside a word). Hunt phase 1: reader 7 reads a file saved as ISO-8859-2
    # otherwise than readers 1 to 6, so a quote of a document they read is looked for in their reading too
    for reader in (None, 6):
        raw = decode_text(data, html=html_file, reader=reader)
        hit = find_quote(raw, quote[:2000], whole_words=False)
        if hit:
            break
    if not hit:
        return None
    a, b = hit[0], hit[1]
    body = (html.escape(raw[:a]) + '<mark id="quote">' + html.escape(raw[a:b]) + "</mark>" + html.escape(raw[b:]))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" "
            "content=\"width=device-width, initial-scale=1\"><meta name=\"color-scheme\" content=\"light dark\">"
            f"<title>{html.escape(name)}</title><style>"
            "body{margin:0;font:15px/1.55 ui-serif,Georgia,serif;background:#fbfaf6;color:#1d1d1b}"
            "header{position:sticky;top:0;padding:10px 16px;font:13px/1.4 system-ui,sans-serif;background:#efece3;"
            "border-bottom:1px solid #ddd8cc}"
            "pre{white-space:pre-wrap;word-wrap:break-word;font:inherit;margin:0;padding:16px;max-width:46rem}"
            "mark{background:#ffe08a;color:inherit;padding:1px 0;scroll-margin-top:30vh}"
            "@media (prefers-color-scheme: dark){body{background:#1b1c1a;color:#e8e6df}"
            "header{background:#262724;border-color:#3a3b37}mark{background:#7a6215}}"
            f"</style></head><body><header>{html.escape(name)} · the original file; the quote from ENLENS is "
            f"highlighted</header><pre>{body}</pre></body></html>").encode()


def _usable_embedder(ws, emb):
    """Use semantic search only when the project has vectors from this model."""
    if emb is None:
        return None
    # one row is enough (0.11.1: the full status, three counts over the embeddings, ran per check and per result page)
    return emb if ws.scalar("SELECT 1 FROM embeddings WHERE model=? LIMIT 1", (emb.model,)) else None


def _check_options(body: dict, s: dict) -> dict:
    def num(key, lo, hi):
        try:
            v = int(body.get(key) if body.get(key) is not None else s[key])
        except (TypeError, ValueError, OverflowError):
            raise ApiError(400, f"{key} must be a whole number.") from None
        return max(lo, min(v, hi))

    doc_ids = body.get("doc_ids") or None
    if doc_ids is not None and not (isinstance(doc_ids, list) and all(isinstance(d, str) for d in doc_ids)):
        raise ApiError(400, "doc_ids must be a list of document ids.")
    return {"k": num("k", 1, 20), "per_doc": num("per_doc", 1, 10),
            "expand": bool(body["expand"]) if "expand" in body else bool(s["expand"]),
            "decompose": bool(body["decompose"]) if "decompose" in body else bool(s["decompose"]),
            "doc_ids": doc_ids, "semantic": bool(body.get("semantic", True)),
            "second_pass": bool(body["second_pass"]) if "second_pass" in body else bool(s.get("second_pass"))}


def _list(q: dict, key: str) -> list[str] | None:
    """A list from a query parameter: repeated (?docs=a&docs=b) or comma-separated (?docs=a,b)."""
    v = q.get(key)
    if not v:
        return None
    items = [x.strip() for part in (v if isinstance(v, list) else [v]) for x in str(part).split(",") if x.strip()]
    return items or None


def _bool(q: dict, key: str) -> bool:
    return (_str(q, key) or "").lower() in ("1", "true", "yes", "on")


def _body_int(body: dict, key: str, default: int | None, lo: int, hi: int) -> int | None:
    """A whole number from a JSON body, in plain language when it is not one (0.11.1: Python's own message was
    shown). `default` when the key is absent or empty (None stays None)."""
    v = body.get(key)
    if v is None or v == "":
        return default
    try:
        v = int(v)
    except (TypeError, ValueError, OverflowError):   # (OverflowError: a JSON 1e400 is float infinity)
        raise ApiError(400, f"{key} must be a whole number.") from None
    return max(lo, min(v, hi))


def _body_text(body: dict, key: str) -> str | None:
    """Hunt phase 1: a text field of a JSON body, None when absent or empty; a number, list or object in its place is
    a 400 in words (it reached the database or a dict lookup and came back as a 500 "Unexpected problem")."""
    v = body.get(key)
    if v is None or v == "":
        return None
    if not isinstance(v, str):
        raise ApiError(400, f"{key} must be text.")
    return v


def _path_text(text: str) -> str:
    """Hunt phase 1: a path a person typed, refused in words when no file system could hold it (a part over 255
    bytes, or 4,096 in all): looking for it raised OSError "File name too long", a 500 "Unexpected problem"."""
    if len(text.encode("utf-8", "surrogateescape")) > 4096 or any(
            len(part.encode("utf-8", "surrogateescape")) > 255 for part in re.split(r"[/\\]", text)):
        raise ApiError(400, "That path is too long for a folder or file on this computer. Check it and try again.")
    return text


def _int(q: dict, key: str, default: int, lo: int, hi: int) -> int:
    try:
        v = int(_float(q, key, default))
    except (TypeError, ValueError):
        v = default
    return max(lo, min(v, hi))


def _xlsx_with_provenance(ws, sheets: list[tuple[str, list[dict]]], task_ids=None, kinds=None) -> bytes:
    """An Excel file of these sheets with "How these results were made" at the end (models, digests, prompts, seeds)."""
    from ..runs import provenance_table

    buf = io.BytesIO()
    first_name, first_rows = sheets[0]
    claimcheck.write_xlsx(first_rows, buf, first_name,
                          extra=list(sheets[1:]) + [("How these results were made", provenance_table(ws, task_ids, kinds))])
    return buf.getvalue()


def _str(q: dict, key: str) -> str | None:
    v = q.get(key)
    return (v[0] if isinstance(v, list) else v) or None


def _float(q: dict, key: str, default: float) -> float:
    v = _str(q, key)
    try:
        f = float(v) if v not in (None, "") else float(default)
    except ValueError:
        raise ApiError(400, f"{key} must be a number.") from None
    # hunt phase 1: float() also reads "1e400", "inf" and "nan", and int() of infinity raised OverflowError, which every
    # caller's int(_float(...)) passed on as a 500 "Unexpected problem" (an address edited to ?offset=1e400 did it)
    if not math.isfinite(f):
        raise ApiError(400, f"{key} must be a number (infinity, and numbers that large, are not accepted).")
    return f


XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _cell(text: str):
    """A table cell for Excel: a number when it reads as one ("1.9", "34%" stays text), else the text."""
    t = (text or "").strip()
    if re.fullmatch(r"-?\d+(\.\d+)?", t):
        try:
            return float(t) if "." in t else int(t)
        except ValueError:
            return t
    return t


def reading_report(ws, doc_id: str, raw: str | None, reader: int) -> dict:
    """0.15 (A5): how a document was read: the new reader's report, or what is known about an older reading."""
    try:
        rep = json.loads(raw) if raw else {}
    except ValueError:
        rep = {}
    if rep:
        from .. import reader as reader2

        rep["places"] = [reader2.warning_place(w) for w in rep.get("warnings") or []]  # 0.15.7: not stored
        return rep
    n = ws.query("SELECT n_pages, ocr_pages, scanned_pages FROM documents WHERE doc_id=?", (doc_id,))[0]
    sec = {r[0]: r[1] for r in ws.query("SELECT section, COUNT(*) FROM passages WHERE doc_id=? GROUP BY section",
                                        (doc_id,))}
    return {"reader": reader, "older": True, "pages": n["n_pages"], "ocr_pages": n["ocr_pages"] or 0,
            "scanned_pages": n["scanned_pages"] or 0, "passages": sum(sec.values()), "body_passages": sec.get("body", 0),
            "unreadable_passages": sec.get("unreadable", 0), "warnings": [], "quality": None}


_PDFIUM_LOCK = threading.Lock()  # pdfium may be used by one thread at a time


def page_images_available() -> bool:
    try:
        import PIL  # noqa: F401
        import pypdfium2  # noqa: F401
    except Exception:  # noqa: BLE001 - missing or broken: no pictures of pages
        return False
    return True


def render_page(path: Path, page: int, scale: float = 1.5) -> bytes | None:
    """One page of a PDF as PNG bytes (1-based page number), or None when there is no such page."""
    import pypdfium2 as pdfium

    with _PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(str(path))
        try:
            if not 1 <= page <= len(pdf):
                return None
            img = pdf[page - 1].render(scale=scale).to_pil()
            buf = io.BytesIO()
            img.save(buf, "PNG", optimize=True)
            return buf.getvalue()
        finally:
            pdf.close()


def _filename(stem: str, ext: str) -> str:
    """A readable file name: the words of the stem, without characters file systems refuse."""
    clean = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', " ", stem)
    return re.sub(r"\s+", " ", clean).strip(" .")[:120] + "." + ext


def _disposition(fname: str) -> str:
    from urllib.parse import quote

    fname = re.sub(r"[\x00-\x1f\x7f]+", " ", fname)  # a line break in a name from someone's zip: no header of its own
    # (hunt phase 1.5: and no backslash: in the quoted name it escapes the next character, the closing quote at the
    # end of "notes\", and the browser then lost the name)
    ascii_name = fname.encode("ascii", "replace").decode().replace("?", "_").replace('"', "").replace("\\", "_")
    return f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(fname)}"


def _installation() -> dict:
    """0.10: how this ENLENS was installed (installation.py), for Settings → Technical and the help text."""
    from .. import installation

    try:
        i = installation.info()  # one description of the installation (0.11.1: the app kept its own copy)
        return {"kind": i["kind"], "system": installation.system(), "line": i["install_line"],
                "releases": i["releases"], "updates": i["updates"]}
    except Exception:  # noqa: BLE001
        return {"kind": "pip", "system": installation.system(), "line": "", "releases": ""}


def _csv(rows: list[dict]) -> bytes:
    from ..review import write_csv

    buf = io.StringIO()
    write_csv(buf, rows)  # text a spreadsheet would run as a formula is written as text (review.csv_cell)
    return buf.getvalue().encode("utf-8-sig")
