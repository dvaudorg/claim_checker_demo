"""The checks of the app: the list of hypotheses, and every job that starts, follows or continues a check.

Split out of server.py: `App` takes this class as a base; the public methods are the same."""
from __future__ import annotations

import json
import time

from .api_common import (ApiError, Cancelled, Job, _body_int, _body_text, _check_options, _float, _str,
                         _usable_embedder, once)
from .progress import LOCAL_PHASE, Tracker
from .. import access, claimcheck, frameworks, home, sync, taskqueue
from ..llm import BackendError

# 0.19.13: the head of a job whose local model was refused for memory (its side has the numbers and the Starts)
LOCAL_SHORT = "Your local model was not started: too little memory is free"
SEARCH_OFF = "Waiting for the server of search by meaning: it does not answer now. The check goes on once it does"


def _same_work(items: list[dict], opts: dict, prepared: dict | None = None, reader: dict | None = None) -> str:
    """Triage VIEWS1: the key under which a second start of the same check or list, while the first runs in the
    project, gets the running job (`Jobs.start(unique=…)`): only the very same work, so each hypothesis's words (spaces
    aside), framework and code, the check options as they will be used (documents, k, per_doc, expand, decompose,
    semantic, second_pass), what "Look before checking" set and the document it was started from (`prepared`), and
    who reads it (`reader`: the AI chosen in Settings, its model, the queue)."""
    return json.dumps({"items": [[" ".join(str(i.get("text") or "").split()), i.get("framework"), i.get("code")]
                                 for i in items],
                       "options": {**opts, **({"doc_ids": sorted(set(opts["doc_ids"]))} if opts.get("doc_ids") else {})},
                       "prepared": prepared or {}, "reader": reader or {}}, sort_keys=True, default=str)


def _status_now(ws, hyp_id: str, threshold: float) -> str:
    """The status of a hypothesis a job has just checked. Hunt phase 1.5: one removed meanwhile (while its check waited
    for the queue) is said in words; the job's error was the bare id of the KeyError."""
    try:
        return claimcheck.hypothesis_result(ws, hyp_id, threshold)["status"]
    except KeyError:
        raise ValueError("The hypothesis was removed while it was being checked: there is no result to show.") from None


class ChecksMixin:
    def hypotheses(self, name: str, q: dict) -> dict:
        ws = self.ws(name)
        thr = _float(q, "threshold", self.settings()["threshold"])
        # one pass over the project (0.11.1: a filtered list ran the five whole-table reads of history twice), the
        # counts over every hypothesis, the rows filtered here by the same rules
        text, status, batch = (_str(q, "q") or "").lower().strip(), _str(q, "status"), _str(q, "batch")
        rows = claimcheck.history(ws, thr)
        counts: dict[str, int] = {}
        waiting_local = 0   # 0.19.13: the "waiting" answers whose last part waits for the local model, not Claude Code
        for r in rows:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
            waiting_local += r["status"] == "waiting" and r.get("status_text") == claimcheck.WAITING_LOCAL
        if text or status or batch:
            rows = [r for r in rows if (not text or text in (r["text"] or "").lower())
                    and (not status or r["status"] == status) and (not batch or r["batch_id"] == batch)]
            if batch:
                rows.reverse()  # a set reads in the order it was typed
        limit = int(_float(q, "limit", 0))
        rows = rows[:limit] if limit else rows
        clash = sync.copies_of(ws, "check")  # 0.14: another version of a check, beside it
        for r in rows:
            r["clash"] = clash.get(r["hyp_id"])
        return {"hypotheses": rows, "counts": counts, "waiting_local": waiting_local, "threshold": thr}

    @staticmethod
    def _from_doc(ws, body: dict) -> dict:
        """0.19.0 (N3): a check started from a document's text (a working document's *Check against the corpus*)
        remembers the document (`from_doc`): its page lists the checks started from it, the result links back, and
        the words keep the document's AI setting (docrole.origin_floor). {} without one."""
        if body.get("from_doc") is None:
            return {}
        from_doc = str(body["from_doc"])
        if not ws.scalar("SELECT 1 FROM documents WHERE doc_id=?", (from_doc,)):
            raise ApiError(400, "from_doc is not a document of this project.")
        from ..docrole import ORIGIN

        return {"origin": ORIGIN, "origin_id": from_doc}

    def start_check(self, name: str, body: dict) -> Job:
        ws = self.ws(name)
        s = self.settings()
        text = str(body.get("text") or "")
        claimcheck._clean(text)  # the plain mistakes are reported at once, not as a failed job
        fw, code = _body_text(body, "framework"), _body_text(body, "code")   # (a list here was a 500: unhashable)
        frameworks.resolve(ws, fw, code)
        opts = _check_options(body, s)
        prepared = {}
        if body.get("parts") is not None:  # "Look before checking": the parts and words the person chose
            if not isinstance(body["parts"], list):
                raise ApiError(400, "parts must be a list of sentences.")
            claimcheck._given_parts(body["parts"], text)  # plain mistakes are reported at once
            prepared["parts"] = body["parts"]
        if body.get("terms") is not None:
            if not isinstance(body["terms"], list):
                raise ApiError(400, "terms must be a list (one list of words per part).")
            prepared["terms"] = body["terms"]
        if prepared:
            prepared["edited"] = body.get("edited") if isinstance(body.get("edited"), dict) else {}
        prepared.update(self._from_doc(ws, body))
        # triage VIEWS1: the same check (words, options, parts) started again while it runs (a page drawn again, a
        # second tab) gets the running check, not a second one
        be, model = self.backend(k=opts["k"], wake=True)
        # (PC, pilot-long: and the same reader: a check that waits for Claude Code is not the check started after
        # switching to another AI)
        same = _same_work([{"text": text, "framework": fw, "code": code}], opts, prepared, self._reader(model))
        emb = home.make_embedder(s) if opts.pop("semantic", True) else None
        if self.queue_mode():
            def qrun(job: Job):
                tracker = Tracker(expand=opts["expand"] and "terms" not in prepared)
                job.tracker = tracker
                hid = claimcheck.queue_check(ws, text, getattr(be, "router", None), framework=fw, code=code,
                                             embed_model=getattr(_usable_embedder(ws, emb), "model", None),
                                             **opts, **prepared)
                self._follow_queued(job, ws, [hid], tracker)
                return {"hyp_id": hid, "status": _status_now(ws, hid, s["threshold"])}

            return self._job("check", text[:120], name, qrun, unique=same)

        def run(job: Job):
            tracker = Tracker(expand=opts["expand"] and "terms" not in prepared)
            job.tracker = tracker
            self._wire(job, be, tracker)
            try:
                hid = claimcheck.check_hypothesis(ws, text, be, model, framework=fw, code=code, progress=tracker.step,
                                                  embedder=_usable_embedder(ws, emb), should_stop=job.cancel.is_set,
                                                  **opts, **prepared)
            except BackendError as e:
                if getattr(e, "kept", None):
                    self.say_kept(job, ws, [e.kept], e.stopped_parts)
                raise
            if job.cancel.is_set() and claimcheck.only_local_waits(ws, hid):   # stopped with its local part unread
                self.say_kept(job, ws, [hid], 0)
                raise Cancelled()
            return {"hyp_id": hid, "status": _status_now(ws, hid, s["threshold"])}

        return self.jobs.start("check", text[:120], name, run, uses_model=True, unique=same)

    def follow_queued(self, job: Job, ws, hyp_ids: list[str], tracker: Tracker, poll: float | None = None) -> None:
        """Follow checks by queue until Claude Code has answered their steps; their steps are taken as the answers
        arrive (here, or in the connector). Stop withdraws the checks that are still waiting. (0.13.6: public;
        `_follow_queued` before.) It looks every `App.follow_poll` seconds (2026-11-12: tests shorten it)."""
        poll = self.follow_poll if poll is None else poll
        shown: dict[str, str] = {}
        said: dict = {"moved": {}, "skipped": set()}   # bug hunt, phase 2 (QR-3, QR-4): what the job has said of moves and skipped steps
        t0 = time.time()
        # 0.11: the local model for restricted documents (Claude reads the rest). 0.13.11: it shows what it does and
        # sees Stop; it is not started when the computer has no room for it; and its memory is freed at the end.
        readers = access.Readers(None, "", progress=tracker.model_report, should_stop=job.cancel.is_set)
        try:
            self._follow_loop(job, ws, hyp_ids, tracker, readers, shown, t0, poll, said)
        finally:
            claimcheck._let_go(readers)

    def _read_local_now(self, ws, hyp_ids: list[str], tracker: Tracker, readers) -> bool:
        """0.13.11: read the excerpts that wait for the local model, saying so (they were read in silence, under
        "Waiting for Claude Code"). 0.19.13: only once the person has started the local model (the job's local
        gate): until then they wait, and the job says how many."""
        waiting = claimcheck.local_waiting(ws, hyp_ids)
        gate = readers.gate
        if readers.memory_short:
            # QR2-3: the gate's count is refreshed before this return too: Judge it myself or a split meanwhile changed
            # what waits, and the job kept saying the old number while the page said the new one
            if gate is not None and gate.involved:
                gate.involve(waiting=(sum(w["passages"] for w in waiting if not w.get("mix"))
                                      or sum(1 for w in waiting if w.get("mix"))))
            return False  # said once; they wait for Start (Start it anyway), or "Read them now"
        if not waiting:
            if gate is not None and gate.involved:
                gate.involve(waiting=0)
            return False

        # 0.18.1: besides the excerpts of documents marked Only a local AI, the AI mix's share of a check (I1, I2):
        # search words, splitting, judging excerpts. Each is said apart, as each ends apart
        n = sum(w["passages"] for w in waiting if not w.get("mix"))
        n_mix = sum(1 for w in waiting if w.get("mix"))
        if gate is not None and not gate.is_open and readers.local() is not None:
            gate.mixed()  # a check by queue is Claude Code's work too: the local part waits for its own Start
            gate.involve(waiting=n or n_mix, noun="excerpt" if n else "task", look=readers.look,
                         report=tracker.model_report)
            return False
        what = " and ".join(x for x in (f"{n} {'excerpt' if n == 1 else 'excerpts'}" if n else "",
                                         f"{n_mix} {'task' if n_mix == 1 else 'tasks'} of the AI mix" if n_mix else "")
                            if x)

        def started(model: str, _n: int) -> None:
            tracker.say(f"Your local model ({model}) is reading {what} on this computer", step="grade")

        before, mix_before, claude_before = readers.read, readers.mix_read, readers.to_claude
        try:
            done = claimcheck.run_local_parts(ws, hyp_ids, readers, on_start=started)
        except BackendError:
            if readers.stopped():
                return False  # Stop: the follower withdraws the checks
            raise
        mixed, to_claude = readers.mix_read - mix_before, readers.to_claude - claude_before
        if readers.memory_short:
            if gate is not None:   # 0.19.13: the local side says why and carries Start / Start it anyway: a short head
                tracker.say(LOCAL_SHORT, step="grade")
                return True
            tracker.step("note", f"{readers.memory_short} {claimcheck._waiting_words(max(n, n_mix))}", {"keep": True})
            return True
        if done and readers.read > before:
            tracker.step("note", f"Your local model read {n} {'excerpt' if n == 1 else 'excerpts'} from documents "
                                 "marked Only a local AI, on this computer", {})
        elif done and n:
            tracker.step("note", (f"The local model could not be used ({readers.local_problem}); " if
                                  readers.local_problem else "No local model read them; ") +
                         f"the {n} {'excerpt' if n == 1 else 'excerpts'} from documents marked Only a local AI "
                         f"{'waits' if n == 1 else 'wait'} for your judgement", {})
        if mixed:
            tracker.step("note", f"Your local model answered {mixed} {'task' if mixed == 1 else 'tasks'} of the AI "
                                 "mix on this computer", {})
        if to_claude:
            tracker.step("note", f"{to_claude} {'task' if to_claude == 1 else 'tasks'} of the AI mix went to Claude "
                                 "Code" + (f" (the local model could not be used: {readers.local_problem})"
                                           if readers.local_problem and not mixed else ""), {})
        return True

    def _follow_loop(self, job: Job, ws, hyp_ids: list[str], tracker: Tracker, readers, shown: dict, t0: float,
                     poll: float, said: dict) -> None:
        gate = readers.gate
        while True:
            waited = {h for (h,) in ws.query("SELECT hyp_id FROM hypotheses WHERE queue='waiting'")}
            left = taskqueue.advance(ws, hyp_ids)
            self._say_moved(ws, hyp_ids, tracker, said["moved"])
            self._say_skipped(ws, hyp_ids, tracker, said["skipped"])
            self._show_stages(ws, hyp_ids, tracker, shown)
            # 0.13.11: the steps are shown first, so the page says which excerpts the local model reads
            if self._read_local_now(ws, hyp_ids, tracker, readers):
                left = taskqueue.advance(ws, hyp_ids)
                self._say_moved(ws, hyp_ids, tracker, said["moved"])
                self._say_skipped(ws, hyp_ids, tracker, said["skipped"])
                self._show_stages(ws, hyp_ids, tracker, shown)
            if job.cancel.is_set():
                self._stopped(job, ws, hyp_ids, left, waited | set(left))
                return
            if not left:
                return
            if self._held_now(ws, left, tracker, t0):
                time.sleep(poll)
                continue
            look = readers.memory_short or (gate is not None and gate.involved)
            only_local = [hid for hid in left if claimcheck.only_local_waits(ws, hid)] if look else []
            if readers.memory_short and gate is None and len(only_local) == len(left):
                return  # 0.13.11: Claude Code is done; the local excerpts wait for "Read them now" on the result
            if gate is not None and not gate.is_open and gate.involved and len(only_local) == len(left):
                gate.say_ready()  # 0.19.13: Claude Code is done; the local part waits for its Start
                # the head and the step say so, not "Waiting for Claude Code" (short: the side says the rest)
                tracker.say(LOCAL_SHORT if (gate.memory or {}).get("short") else LOCAL_PHASE["ready"], step="grade")
            elif all(claimcheck.queue_stage(ws, hid).get("step") == "rank" for hid in left):
                tracker.say(SEARCH_OFF)   # nothing waits for the queue
            else:
                kind = {"decompose": "decompose", "terms": "expand"}.get(
                    claimcheck.queue_stage(ws, left[0]).get("step"), "check")
                tracker.model_report({"phase": "queue", "seconds": time.time() - t0,
                                      **taskqueue.queue_info(ws, kind)})
            time.sleep(poll)

    def _stopped(self, job: Job, ws, hyp_ids: list[str], left: list[str], waited: set[str]) -> None:
        """Stop of checks by queue. Only those that waited when this look began (`waited`) are asked, not only those that
        still do (`left`): a document's setting changed in the same moment can end a check with nothing in it answered. A
        check that had ended before is not touched; claimcheck.stop_check says which of the others stay. The job ends as
        stopped, and its result says what is kept, the checks that had ended among them; it ends as done only when none
        waits and an AI had read every part of those asked by then."""
        there = [h for h in hyp_ids if ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (h,))]
        ends = {hid: claimcheck.stop_check(ws, hid) for hid in there if hid in waited}
        if there and not left and all(claimcheck.read_through(ws, h) for h in ends):
            return
        self.say_kept(job, ws, [h for h in there if h not in ends or ends[h]["kept"]],
                      sum(e["stopped"] for e in ends.values()))
        raise Cancelled()

    @staticmethod
    def say_kept(job: Job, ws, kept: list[str], stopped: int) -> None:
        """The result of a stopped job that keeps checks: which, the excerpts that wait for the local model there, and how
        many parts were not read (run again on the result). Nothing without one ("Nothing was saved")."""
        if kept:
            job.result = {**(job.result or {}), "kept": kept, "stopped_parts": stopped, "waiting_local": sum(
                w["passages"] for w in claimcheck.local_waiting(ws, kept) if not w.get("mix"))}

    def _say_moved(self, ws, hyp_ids: list[str], tracker: Tracker, said: dict) -> None:
        """Bug hunt, phase 2 (QR-4): what a document's setting changed in these checks while they waited, whichever program
        moved the excerpts (the part's `moved_out`, claimcheck._split_held): said once per move."""
        who = taskqueue.route_title(taskqueue.queue_route())
        for hid in hyp_ids:
            for (cid,) in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,)):
                for t in claimcheck._check_tasks(ws, cid):
                    if t["task_id"] != claimcheck.round_base(t["task_id"]):
                        continue
                    moves = json.loads(t["payload_json"] or "{}").get("moved_out") or []
                    for m in moves[said.get(t["task_id"], 0):]:
                        tracker.step("note", claimcheck.moved_words(m, who), {"keep": True})
                    said[t["task_id"]] = len(moves)

    def _say_skipped(self, ws, hyp_ids: list[str], tracker: Tracker, said: set) -> None:
        """Bug hunt, phase 2 (QR-3): a split or search words skipped because the hypothesis's words come from a document the
        person keeps from every cloud AI (claimcheck._step_waits): said once, in the words of a check by the app's own AI."""
        for hid in hyp_ids:
            ids = [f"decompose:{hid}"] + [f"expand:{c}" for (c,) in ws.query(
                "SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,))]
            marks = ",".join("?" * len(ids))
            for (tid,) in ws.query(f"SELECT task_id FROM tasks WHERE task_id IN ({marks}) AND "
                                   "json_extract(payload_json, '$.skipped')='setting'", ids):
                if tid in said:
                    continue
                said.add(tid)
                if tid.startswith("decompose:"):
                    tracker.step("decompose_done", claimcheck.NO_MODEL_SPLIT, {})
                else:
                    tracker.step("terms_done", claimcheck.NO_MODEL_TERMS, {"terms": [], "new_terms": []})

    def _held_now(self, ws, left: list[str], tracker: Tracker, t0: float) -> bool:
        """Stage 2: whether these checks wait only because the agent's company may not read their documents (the
        project allows Anthropic only, and Codex answers): the job then says so, in plain words, instead of waiting
        silently for an agent that is never handed the excerpts; once the person allows the company, the excerpts go
        to the queue (claimcheck.advance_queued) and the job goes on. I7 stage 3: the owner's limit of the providers
        the team may use holds them the same way, with a note naming the limit and who set it (they go on when the
        owner widens it). True while it waits. (Where a document's own setting keeps them from every cloud AI, the excerpts
        wait for the person's judgement instead and the check finishes: `taskqueue.advance` does that.)"""
        held = claimcheck.held_parts(ws, left)
        if not held:
            return False
        from .. import providers, teamproviders

        route = taskqueue.queue_route()
        prov = taskqueue.route_provider(route)
        title, company = taskqueue.route_title(route), providers.company(prov)
        # (bug hunt, phase 2, Q1: a part a document's own setting keeps from every cloud AI is split by `taskqueue.advance` in
        # every program, not here; `_say_moved` tells the job)
        # I7 stage 3: in a shared project too, the person's own consent; the owner's limit holds the work as well,
        # with a note that names it and who set it (the person cannot allow it: the owner can, or another route)
        waiting = [h for h in held if h["why"] in ("provider", "limit")]
        if not waiting:
            return False
        n = sum(h["passages"] for h in waiting)
        limit = teamproviders.note(ws._conn(), prov) if any(h["why"] == "limit" for h in waiting) else None
        text = limit or (f"{title} reads only documents that allow {company}, and this project's do not: allow "
                         f"{company} for this project and the check goes on by itself" if n else
                         f"{title} reads only documents that allow {company}, and the document this hypothesis comes from does "
                         f"not: allow {company} for this project and the check goes on by itself")
        reset = ws.meta(access.PROVIDERS_RESET)
        if not limit and reset:  # I7 stage 3: the ticks that came from colleagues went
            text += (". When this project was opened from a zip, its provider ticks were narrowed to what this copy "
                     "allows: tick again the ones you want" if isinstance(reset, dict) and reset.get("from") == "import"
                     else ". Your provider ticks that had come with a colleague's copy were cleared: each person now "
                     "chooses their own")
        tracker.model_report({"phase": "held", "seconds": time.time() - t0, "text": text, "agent": route,
                              "agent_title": title, "provider": prov, "company": company, "excerpts": n,
                              "limit": bool(limit)})
        tracker.say(f"{n} {'excerpt waits' if n == 1 else 'excerpts wait'}: {title} may not read them yet" if n else
                    f"{title} may not read the words of this hypothesis yet (they come from a document that does not allow "
                    f"{company})", step="grade")
        return True

    def _show_stages(self, ws, hyp_ids: list[str], tracker: Tracker, shown: dict) -> None:
        """The steps of checks by queue, as far as they have come (said once per change). Stage 2: named after the
        agent that answers the queue (Claude Code, Codex, Antigravity)."""
        who = taskqueue.route_title(taskqueue.queue_route())
        for i, hid in enumerate(hyp_ids, 1):
            st = claimcheck.queue_stage(ws, hid)
            info = {"index": i, "total": len(hyp_ids)} if len(hyp_ids) > 1 else {}
            key = f"{st.get('state')}:{st.get('step')}:{st.get('stages')}"
            if shown.get(hid) == key:
                continue
            shown[hid] = key
            if len(hyp_ids) > 1 and st.get("state") == "waiting":
                tracker.step("item", f"Hypothesis {i} of {len(hyp_ids)}",
                             {**info, "text": ws.scalar("SELECT text FROM hypotheses WHERE hyp_id=?", (hid,))})
            if st.get("step") == "decompose":
                tracker.step("decompose", f"Waiting for {who} to split the hypothesis into parts", info)
            for n, (stage, text) in enumerate(zip(st.get("stages") or [], st.get("texts") or [])):
                pinfo = {**info, **({"part": n + 1, "parts": len(st["stages"]), "claim": text}
                                    if len(st["stages"]) > 1 else {})}
                if stage == "terms":
                    tracker.step("terms", f"Waiting for {who} to propose other words", pinfo)
                elif stage == "rank":   # still there after a look: only this keeps a part at its search
                    tracker.step("rank", SEARCH_OFF, pinfo)
                elif stage in ("judge", "done"):
                    tracker.step("terms_done", "Search words ready", pinfo)
                    tracker.step("rank_done", "Excerpts chosen in your documents", pinfo)
                    if stage == "judge":
                        tracker.step("grade", f"Waiting for {who} to read the excerpts", pinfo)
                    else:
                        tracker.step("grade_done", "Read; every quote was checked against the document", pinfo)

    _follow_queued = follow_queued

    def start_prepare(self, name: str, body: dict) -> Job:
        """The parts and extra search words a check would use, for the person to look at and edit first."""
        ws = self.ws(name)
        s = self.settings()
        text = str(body.get("text") or "")
        claimcheck._clean(text)
        fw, code = _body_text(body, "framework"), _body_text(body, "code")   # (a list here was a 500: unhashable)
        frameworks.resolve(ws, fw, code)
        decompose = bool(body["decompose"]) if "decompose" in body else bool(s["decompose"])
        expand = bool(body["expand"]) if "expand" in body else bool(s["expand"])
        origin = self._from_doc(ws, body)  # 0.19.0 (N3): words from a document keep its AI setting here too
        be, model = self.backend(wake=True)

        def run(job: Job):
            tracker = Tracker(expand=expand, steps=("terms",))
            job.tracker = tracker
            self._wire(job, be, tracker)
            return claimcheck.prepare_check(ws, text, be, model, decompose=decompose, expand=expand, framework=fw,
                                            code=code, progress=tracker.step, should_stop=job.cancel.is_set, **origin)

        return self._job("prepare", text[:120], name, run, withdraw=("decompose", "expand"), ws=ws)

    def start_reread(self, name: str, claim_id: str, passage_id: str, body: dict) -> Job:
        ws = self.ws(name)
        if not ws.scalar("SELECT 1 FROM user_claims WHERE claim_id=?", (claim_id,)):
            raise ApiError(404, "No such claim.")
        if not any(p["passage_id"] == passage_id for t in claimcheck._check_tasks(ws, claim_id)
                   for p in json.loads(t["payload_json"])["passages"]):
            raise ApiError(404, "This excerpt was not read for this claim.")
        note = body.get("note") if "note" in body else None
        if note is not None and not isinstance(note, str):
            raise ApiError(400, "note must be text.")
        be, model = self.backend(wake=True)
        doc = ws.scalar("SELECT doc_id FROM passages WHERE passage_id=?", (passage_id,))
        level = access.levels(ws, [doc]).get(doc, "none") if doc else "none"
        if level == "none" or (level == "local" and not access.Readers(be, model).local_configured()):
            raise ApiError(409, "This excerpt's document is marked No AI: no model may read it. Give your own "
                                "judgement instead." if level == "none" else
                                "This excerpt's document is marked Only a local AI, and no local model is chosen for "
                                "such documents. Choose one in Settings → AI, or give your own judgement.")
        # 0.19.0 (N3): and the setting of the document the hypothesis's words come from
        own = claimcheck._own_level(ws, ws.scalar("SELECT hyp_id FROM user_claims WHERE claim_id=?", (claim_id,))
                                    or claim_id)
        if own == "none" or (own == "local" and not access.Readers(be, model).local_configured()):
            from ..judgements import cannot_reread

            raise ApiError(409, cannot_reread(level, own))

        def run(job: Job):
            tracker = Tracker(expand=False, steps=("grade",))
            job.tracker = tracker
            self._wire(job, be, tracker)
            r = claimcheck.reread_excerpt(ws, claim_id, passage_id, be, model, note=note, progress=tracker.step,
                                          should_stop=job.cancel.is_set)
            r["hyp_id"] = ws.scalar("SELECT hyp_id FROM user_claims WHERE claim_id=?", (claim_id,))
            return r

        # hunt phase 1.5: pressed twice (or in two tabs), the same excerpt read again is the job already there (two
        # would make one task id, judgements.reread_excerpt); with another note it waits for that one's answer
        key = ("excerpt", claim_id, passage_id, note)
        return once(self, name, "reread", key,
                    lambda: self._job("reread", "Reading one excerpt again", name, run, withdraw=("reread",), ws=ws),
                    clash=lambda j: (getattr(j, "start_key", None) or ())[:3] == key[:3],
                    words="This excerpt is being read again already: wait for its answer, then ask again.")

    def start_read_local(self, name: str, hyp_id: str, force: bool = False) -> Job:
        """0.11: read the excerpts of a check that wait for the local model (made in a Claude chat, or while the app
        was closed), with the local model for restricted documents; without one they wait for a person. 0.13.11:
        `force` starts the model even when this computer seems to have too little memory free for it (the person
        chose "Start it anyway")."""
        ws = self.ws(name)
        if not ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (hyp_id,)):
            raise ApiError(404, "No such hypothesis.")
        be, model = self.backend(wake=True)

        def run(job: Job):
            # 0.13.11: with progress and Stop, and not started when the computer has no room for the model
            tracker = Tracker(expand=False, steps=("grade",))
            job.tracker = tracker
            self._wire(job, be, tracker)  # a local main model reads them itself
            readers = access.Readers(be, model, progress=tracker.model_report, should_stop=job.cancel.is_set,
                                     check_memory=False if force else None)
            try:
                n = claimcheck.run_local_parts(
                    ws, [hyp_id], readers, retry_failed=True,
                    on_start=lambda m, k: tracker.say(f"Your local model ({m}) is reading {k} "
                                                      f"{'excerpt' if k == 1 else 'excerpts'} on this computer"))
            finally:
                claimcheck._let_go(readers)
            if readers.memory_short:
                raise readers.memory_short
            taskqueue.advance(ws, [hyp_id])
            return {"hyp_id": hyp_id, "parts": n,
                    "status": _status_now(ws, hyp_id, self.settings()["threshold"])}

        # 0.19.13: its own button, all the local model's work: no second Start ("force": Start it anyway)
        job = self.jobs.start("read-local", "Reading excerpts with the local model", name, run, uses_model=True,
                              local_start="force" if force else "go")
        job.scope = hyp_id  # 0.13.11: the result page that started it follows it again after a reload
        return job

    def judge_local_yourself(self, name: str, hyp_id: str) -> dict:
        """0.19.8: "Judge it myself": the excerpts of a check that wait for the local model wait for the person
        instead, without starting the model (not while the local model reads them)."""
        ws = self.ws(name)
        if not ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (hyp_id,)):
            raise ApiError(404, "No such hypothesis.")
        with self.jobs.lock:
            busy = any(j.kind == "read-local" and j.project == name and getattr(j, "scope", None) == hyp_id
                       and j.state in ("queued", "running") for j in self.jobs.jobs.values())
        if busy:
            raise ApiError(409, "Your local model is reading these excerpts now. Stop it first to judge them yourself.")
        n = claimcheck.judge_local_yourself(ws, hyp_id)
        taskqueue.advance(ws, [hyp_id])
        return {"hyp_id": hyp_id, "excerpts": n}

    def local_again(self, name: str, hyp_id: str) -> dict:
        """0.19.12: the way back from "Judge it myself": the excerpts the person chose to judge wait for the local
        model again (those already judged keep the person's judgement). The page then starts the model."""
        ws = self.ws(name)
        if not ws.scalar("SELECT 1 FROM hypotheses WHERE hyp_id=?", (hyp_id,)):
            raise ApiError(404, "No such hypothesis.")
        if not home.restricted_choice(self.settings()):
            raise ApiError(400, "No local model is chosen: choose one under Settings → AI first.")
        n = claimcheck.local_again(ws, hyp_id)
        return {"hyp_id": hyp_id, "excerpts": n}

    def start_run_again(self, name: str, hyp_id: str) -> Job:
        """Run the parts of a check that failed or were stopped again, from their search on (claimcheck.to_run_again), with
        the AI of Settings as it is now. The parts already answered, and the person's judgements, stay."""
        ws = self.ws(name)
        s = self.settings()
        rows = ws.query("SELECT text, framework, code, options_json FROM hypotheses WHERE hyp_id=?", (hyp_id,))
        if not rows:
            raise ApiError(404, "No such hypothesis.")
        h, opts = dict(rows[0]), json.loads(rows[0]["options_json"] or "{}")
        with self.jobs.lock:   # a second press, or a second tab: the same job
            for j in self.jobs.jobs.values():
                if j.kind == "run-again" and j.project == name and j.scope == hyp_id and j.state in ("queued", "running"):
                    return j
        if not claimcheck.to_run_again(ws, hyp_id):
            raise ApiError(400, "Nothing in this check failed or was stopped, so there is nothing to run again.")
        frameworks.resolve(ws, h["framework"], h["code"])   # still gone: said at once, and nothing is taken away
        be, model = self.backend(k=int(opts.get("k", 8)), wake=True)
        emb = home.make_embedder(s) if opts.get("embed_model") else None
        queued = self.queue_mode()

        def run(job: Job):
            tracker = Tracker(expand=bool(opts.get("expand", True)))
            job.tracker = tracker
            if queued:
                claimcheck.reopen(ws, hyp_id, queue=True)
                self._follow_queued(job, ws, [hyp_id], tracker)
            else:
                self._wire(job, be, tracker)
                claimcheck.run_again(ws, hyp_id, be, model, progress=tracker.step, embedder=_usable_embedder(ws, emb),
                                     should_stop=job.cancel.is_set)
            return {"hyp_id": hyp_id, "status": _status_now(ws, hyp_id, s["threshold"])}

        job = self._job("run-again", "Running the check again", name, run) if queued else \
            self.jobs.start("run-again", "Running the check again", name, run, uses_model=True)
        job.scope = hyp_id  # the result page that started it follows it again after a reload
        return job

    def start_batch(self, name: str, body: dict) -> Job:
        ws = self.ws(name)
        s = self.settings()
        items = body.get("items")
        if items and not isinstance(items, list):   # hunt phase 1: a number here was a 500 ("not iterable")
            raise ApiError(400, "items must be a list of hypotheses, each {\"text\": …}.")
        if not items:
            items = claimcheck.parse_batch(str(body.get("text") or ""))
        items = [{"text": str(i.get("text") or ""), "framework": _body_text(i, "framework"),
                  "code": _body_text(i, "code")}
                 for i in items if isinstance(i, dict)]
        if not items:
            raise ApiError(400, "No hypotheses found. Give one per line, or a CSV with a 'hypothesis' column.")
        opts = _check_options(body, s)
        be, model = self.backend(k=opts["k"], wake=True)
        # triage VIEWS1: the same list started again while it runs (with the same reader) gets the running job
        same = _same_work(items, opts, None, self._reader(model))
        emb = home.make_embedder(s) if opts.pop("semantic", True) else None
        if self.queue_mode():
            def qrun(job: Job):
                tracker = Tracker(expand=opts["expand"])
                job.tracker = tracker
                batch_id = claimcheck._new_id("b")
                done, errors = [], []
                for i, it in enumerate(items, 1):  # every check prepared at once; Claude Code reads them in turn
                    try:
                        done.append(claimcheck.queue_check(ws, it["text"], getattr(be, "router", None),
                                                           framework=it.get("framework"),
                                                           code=it.get("code"), batch_id=batch_id,
                                                           embed_model=getattr(_usable_embedder(ws, emb), "model", None),
                                                           **opts))
                    except ValueError as e:
                        errors.append({"index": i, "text": it["text"], "error": str(e)})
                try:
                    self._follow_queued(job, ws, done, tracker)
                except Cancelled:
                    job.result = {**(job.result or {}), "batch_id": batch_id, "checked": (job.result or {}).get("kept") or [],
                                  "errors": errors, "stopped": "Stopped.", "total": len(items)}
                    raise
                return {"batch_id": batch_id, "checked": done, "errors": errors, "stopped": None, "total": len(items)}

            return self._job("batch", f"{len(items)} hypotheses", name, qrun, unique=same)

        def run(job: Job):
            tracker = Tracker(expand=opts["expand"])
            job.tracker = tracker
            self._wire(job, be, tracker)
            r = claimcheck.check_batch(ws, items, be, model, progress=tracker.step, should_stop=job.cancel.is_set,
                                       embedder=_usable_embedder(ws, emb), **opts)
            if job.cancel.is_set() and (r["stopped"] or any(claimcheck.only_local_waits(ws, h) for h in r["checked"])):
                job.result = r
                raise Cancelled()
            return r

        return self.jobs.start("batch", f"{len(items)} hypotheses", name, run, uses_model=True, unique=same)

    def start_more(self, name: str, claim_id: str, body: dict) -> Job:
        ws = self.ws(name)
        s = self.settings()
        if not ws.scalar("SELECT 1 FROM user_claims WHERE claim_id=?", (claim_id,)):
            raise ApiError(404, "No such claim.")
        k = _body_int(body, "k", int(s["k"]), 1, 100)
        terms = [str(t) for t in (body.get("terms") or []) if str(t).strip()] or None
        if isinstance(body.get("terms"), str):
            terms = [t.strip() for t in body["terms"].split(",") if t.strip()] or None
        be, model = self.backend(k=max(1, min(k, 20)), wake=True)
        emb = home.make_embedder(s)

        def run(job: Job):
            tracker = Tracker(expand=False)
            job.tracker = tracker
            self._wire(job, be, tracker)
            r = claimcheck.continue_check(ws, claim_id, be, model, k=max(1, min(k, 20)), terms=terms,
                                          embedder=_usable_embedder(ws, emb), progress=tracker.step,
                                          should_stop=job.cancel.is_set)
            hyp = ws.scalar("SELECT hyp_id FROM user_claims WHERE claim_id=?", (claim_id,))
            return {"claim_id": claim_id, "hyp_id": hyp, "round": r["round"], "passages": len(r["passages"]),
                    "ok": r.get("ok")}

        return self._job("more", "Reading more passages", name, run)

    def _hyp_ids(self, ws, body: dict) -> list[str]:
        """The hypotheses a request is about: `hyp_ids`, or every hypothesis of one set (`batch`)."""
        if body.get("hyp_ids") is not None:
            ids = body["hyp_ids"]
            if not (isinstance(ids, list) and all(isinstance(i, str) for i in ids)):
                raise ApiError(400, "hyp_ids must be a list of hypothesis ids.")
            known = {r[0] for r in ws.query("SELECT hyp_id FROM hypotheses")}
            missing = [i for i in ids if i not in known]
            if missing:
                raise ApiError(404, f"No hypothesis {missing[0]!r}.")
            return list(dict.fromkeys(ids))
        if body.get("batch"):
            ids = [h["hyp_id"] for h in claimcheck.history(ws, batch_id=str(body["batch"]))]
            if not ids:
                raise ApiError(404, "No such set of hypotheses.")
            return ids
        raise ApiError(400, "Say which hypotheses: hyp_ids, or batch.")

    def start_read_new(self, name: str, hyp_ids: list[str]) -> Job:
        """Read the documents added since each check, one hypothesis after the other (their reviews are kept)."""
        ws = self.ws(name)
        s = self.settings()
        be, model = self.backend(wake=True)
        emb = home.make_embedder(s)

        def run(job: Job):
            tracker = Tracker(expand=False)
            job.tracker = tracker
            self._wire(job, be, tracker)
            done = []
            for i, hid in enumerate(hyp_ids, 1):
                if job.cancel.is_set():
                    break
                tracker.step("item", f"Hypothesis {i} of {len(hyp_ids)}", {"index": i, "total": len(hyp_ids),
                                                                            "text": ws.scalar("SELECT text FROM hypotheses WHERE hyp_id=?", (hid,))})
                if claimcheck.run_again_first(ws, hid):   # (one asked for alone is refused with the reason)
                    continue
                done.append(claimcheck.read_new_documents(ws, hid, be, model, k=int(s["k"]),
                                                          embedder=_usable_embedder(ws, emb),
                                                          progress=lambda st, m, info=None, _i=i: tracker.step(
                                                              st, m, {**(info or {}), "index": _i}),
                                                          should_stop=job.cancel.is_set))
            # hunt phase 1.5: "N of M brought up to date" counts those whose reading worked (`checked`, as the
            # progress panel reads it for Check several), not the one that could not be read
            return {"hypotheses": done, "passages": sum(d["passages"] for d in done),
                    "checked": [d["hyp_id"] for d in done if not d.get("failed")], "total": len(hyp_ids),
                    # 0.20.3: how many answers the new documents changed, and how many only got other counts
                    "answers_changed": sum(d["changed"] == "answer" for d in done),
                    "evidence_changed": sum(d["changed"] == "evidence" for d in done)}

        title = "Reading the new documents" + (f" for {len(hyp_ids)} hypotheses" if len(hyp_ids) > 1 else "")
        return self._job("read-new", title, name, run)

    def start_read_unread(self, name: str, hyp_id: str) -> Job:
        """Roadmap N5: read the documents with the check's search words that it never read, as a further round
        limited to them (the check is not run again, so the reviews are kept)."""
        ws = self.ws(name)
        s = self.settings()
        be, model = self.backend(wake=True)
        emb = home.make_embedder(s)

        def run(job: Job):
            tracker = Tracker(expand=False)
            job.tracker = tracker
            self._wire(job, be, tracker)
            return claimcheck.read_unread_documents(ws, hyp_id, be, model, k=int(s["k"]),
                                                    embedder=_usable_embedder(ws, emb),
                                                    progress=lambda st, m, info=None: tracker.step(st, m, info or {}),
                                                    should_stop=job.cancel.is_set)

        job = self._job("read-unread", "Reading the documents not read yet", name, run)
        job.scope = hyp_id  # the result page that started it follows it again after a reload
        return job

    def start_second_opinion(self, name: str, body: dict) -> Job:
        """A second model grades the excerpts already read, keeping only one model in memory at a time."""
        from .. import prompts
        from ..llm import OUTPUT_CAP, THINK_ALLOWANCE, estimate_tokens, fit_context

        ws = self.ws(name)
        s = self.settings()
        ids = self._hyp_ids(ws, body)
        _be, main = self.backend(wake=True)
        be, second = home.make_second_backend(s, self.api_key())
        if second == main and not getattr(be, "router", None):
            raise ApiError(400, "The model for second opinions is the same as the main model. Choose another one in Settings.")
        if str(s.get("num_ctx", "auto")).lower() == "auto" and hasattr(be, "num_ctx"):
            # just long enough for the longest set of excerpts these checks read
            system = estimate_tokens(prompts.system_prompt("second"))
            need = 0
            for hid in ids:
                for c in ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=?", (hid,)):
                    for t in claimcheck._check_tasks(ws, c["claim_id"]):
                        need = max(need, system + estimate_tokens(prompts.user_prompt("second", json.loads(t["payload_json"])))
                                   + 1600 // 3)
            thinks = s.get("think") != "off"
            budget = int(getattr(be, "think_budget", 0) or 0)
            room = (2 * budget + 64 if budget else THINK_ALLOWANCE) if thinks else 0
            be.num_ctx = max(fit_context(need + OUTPUT_CAP["second"] + room), 8192)

        def run(job: Job):
            tracker = Tracker(expand=False, steps=("grade",))
            job.tracker = tracker
            self._wire(job, be, tracker)
            return claimcheck.second_opinion(ws, ids, be, main, second, progress=tracker.step,
                                             should_stop=job.cancel.is_set)

        return self._job("second-opinion", f"Second opinion from {second} on {len(ids)} "
                         f"{'hypothesis' if len(ids) == 1 else 'hypotheses'}", name, run, withdraw=("second",), ws=ws)
