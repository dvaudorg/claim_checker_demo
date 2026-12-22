"""Random programs of everything that can end a check before it was read, and of what follows: Stop, a failed step, answers
that cannot be used, ENLENS killed at the search or while the AI reads, a document's AI setting that changes, the local
model, *Run it again* by both routes, *Read more excerpts*, the queue emptied, judgements by the person and by a colleague.

After every step (`_look`): no judged excerpt is lost, shown twice or hidden; no excerpt stops waiting for the local model
without being read, given to the person, or part of a round that says it ended; no part with excerpts nobody read says that
nothing matched; a notice that names *Run it again* has that button; no task in the queue holds text the cloud may not read.

2 seeds on this computer, 40 in CI (`CI` set), 500 with `ENLENS_LONG_RANDOM=1`; `ENLENS_ENDS_SEEDS`, `ENLENS_ENDS_STEPS` and
`ENLENS_ENDS_FIRST_SEED` set each. A failure names its seed and prints its steps."""
from __future__ import annotations

import json
import os
import random

import pytest

from enlens_claims.llm import BackendError, BaselineBackend
from test_app import CLAIM, home  # noqa: F401  (fixture)
from test_hunt3_stopped_checks import PARTS, ws  # noqa: F401

LONG = os.environ.get("ENLENS_LONG_RANDOM") == "1"
SEEDS = int(os.environ.get("ENLENS_ENDS_SEEDS") or (500 if LONG else 40 if os.environ.get("CI") else 2))
STEPS = int(os.environ.get("ENLENS_ENDS_STEPS") or 22)
FIRST = int(os.environ.get("ENLENS_ENDS_FIRST_SEED") or 0)
AT = "2026-01-01T00:00:00+00:00"


class Killed(BaseException):
    """ENLENS is gone: nothing after this is written down."""


class Machine:
    def __init__(self, ws, seed, mp):  # noqa: F811
        from enlens_claims import claimcheck, taskqueue

        self.ws, self.rnd, self.mp, self.log = ws, random.Random(seed), mp, []
        self.judged: dict[tuple, str] = {}    # (part, excerpt): who judged it, "me" or a colleague
        self.waits: dict[tuple, str] = {}     # (part, excerpt): the task it waits for the local model in
        self.last: dict[str, str] = {}        # a part: its last round
        self.local = self.rnd.random() < 0.7  # a local model is chosen
        real = claimcheck.rank_passages
        mp.setattr(claimcheck, "rank_passages", lambda *a, **kw: [
            p for p in real(*a, **{**kw, "k": 12, "per_doc": 3}) if self.rnd.random() < 0.45][:4])
        mp.setattr(claimcheck, "_local_configured", lambda: self.local)
        self.hid = claimcheck.queue_check(ws, CLAIM, None, k=3, expand=False, parts=self.rnd.choice([None, PARTS]))
        taskqueue.advance(ws)
        claimcheck.set_note(ws, self.hid, "a note")
        self.docs = [d for (d,) in ws.query("SELECT doc_id FROM documents")]
        # a part answered already (or whose answers could not be used), one of its excerpts waiting for the local model, and a
        # further round of it left
        for at in (self.rnd.choice(["cloud done", "cloud failed"]), "local waits", "left")[:self.rnd.choice([0, 0, 1, 2, 3, 3])]:
            self.log.append(f"[{at}]")
            if at == "local waits":
                self.give_local()
            elif at == "left":
                self.leave()
            elif at == "cloud failed":
                self.unusable_answers()
            else:
                self.answer()

    def give_local(self):
        """One more excerpt of a round that is over is the local model's to read (its document's setting said so)."""
        from enlens_claims import claimcheck
        from enlens_claims.search import rank_passages

        t = next((t for t in self.ws.query("SELECT * FROM tasks WHERE kind='check' AND status IN ('done', 'failed') AND "
                                           "model NOT IN ('local', 'person')")), None)
        if t is None or not self.local:
            return
        pl = json.loads(t["payload_json"])
        got = [p for p in rank_passages(self.ws, pl["claim"], [], k=20, per_doc=9)
               if p["passage_id"] not in {x["passage_id"] for x in pl["passages"]}][:1]
        if got:
            new = claimcheck._payload(self.ws, t["task_id"].split(":")[1], pl["claim"], None, None, got)
            self.sql("INSERT INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, created_at, "
                     "queued, access) VALUES (?, 'check', 'local', ?, ?, 'pending', 0, ?, 0, 'local')", t["task_id"] + ":local",
                     t["prompt_version"], json.dumps(new), t["created_at"])

    def leave(self):
        """A further round of a part whose first is over, and ENLENS was closed while it was read."""
        from enlens_claims import claimcheck

        for cid in self.cids():
            if all(t["status"] in ("done", "failed") or t["task_id"].endswith(":local") for t in claimcheck._check_tasks(self.ws, cid)):
                parts = claimcheck.more_passages(self.ws, cid, k=3, model="opus").get("parts") or {}
                if "main" in parts:
                    self.sql("UPDATE tasks SET status='retry', queued=0 WHERE task_id=?", parts["main"])
                    self.sql("UPDATE user_claims SET stage='done' WHERE claim_id=?", cid)

    def cids(self):
        return [c for (c,) in self.ws.query("SELECT claim_id FROM user_claims WHERE hyp_id=? ORDER BY part", (self.hid,))]

    def sql(self, q, *args):
        with self.ws.connect() as cx:
            cx.execute(q, args)

    def open_task(self, cond):
        rows = self.ws.query("SELECT task_id, payload_json FROM tasks WHERE kind='check' AND status IN ('pending', 'retry') "
                             f"AND {cond} ORDER BY rowid")
        return self.rnd.choice(rows) if rows else None

    # ---- the steps ------------------------------------------------------------------------------------------------
    def stop(self):
        from enlens_claims import claimcheck

        assert claimcheck.stop_check(self.ws, self.hid)["kept"]

    def again_by_queue(self):
        from enlens_claims import claimcheck

        claimcheck.reopen(self.ws, self.hid, queue=True)

    def again_here(self):
        from enlens_claims import claimcheck

        self.reading(lambda: claimcheck.run_again(self.ws, self.hid, BaselineBackend(), "baseline"))

    def more(self):
        from enlens_claims import claimcheck

        cid = self.rnd.choice(self.cids())
        if claimcheck.further_round_waits(self.ws, self.hid) in (None, claimcheck.run_again_first(self.ws, self.hid)):
            self.reading(lambda: claimcheck.continue_check(self.ws, cid, BaselineBackend(), "baseline", k=2))

    def reading(self, go):
        """The app's own AI reads: it works, has no connection, cannot be used, or ENLENS is killed at some point."""
        from enlens_claims import check_ends, claimcheck, tasks

        how = self.rnd.choice(["works", "works", "no connection", "unusable", "killed at the search", "killed reading",
                               "killed between two tries"])
        self.log.append(f"({how})")
        with self.mp.context() as m:
            def die(*a, **kw):
                if how == "killed between two tries" and str(a[1]).startswith("check:"):
                    self.sql("UPDATE tasks SET status='retry', attempts=1 WHERE task_id=?", a[1])
                m.setattr(check_ends, "end_part", lambda *a, **kw: None)
                m.setattr(claimcheck, "_drop_parts", lambda *a, **kw: None)
                raise Killed

            def lost(*a, **kw):
                if self.rnd.random() < 0.6:   # (somebody judges while the AI reads)
                    self.judge()
                    self.colleague()
                raise BackendError("no connection")

            def unusable(w, tid, *a, **kw):
                self.sql("UPDATE tasks SET status='failed', attempts=3 WHERE task_id=?", tid)
                return False, []

            if how == "killed at the search":
                m.setattr(claimcheck, "rank_passages", die)
            elif how != "works":
                m.setattr(tasks, "run_one", {"no connection": lost, "unusable": unusable}.get(how, die))
            try:
                go()
            except (Killed, BackendError, ValueError) as e:
                self.log.append(type(e).__name__)
        if how.startswith("killed"):
            self.mp.setattr(claimcheck, "_STARTED", "2999-01-01T00:00:00+00:00")   # and opened again

    def look_at_queue(self):
        from enlens_claims import taskqueue

        taskqueue.advance(self.ws)

    def answer(self):
        from enlens_claims import tasks

        t = self.open_task("queued=1")
        if t:
            words = json.loads(t["payload_json"])["passages"][0]["text"].split()
            ok, problems = tasks.ingest_result(self.ws, t["task_id"], {"evidence": [
                {"passage": 1, "verdict": "supports", "confidence": 0.8, "quote": " ".join(words[:8])}], "rationale": "x"},
                "sonnet", unheld=True)
            assert ok, problems

    def unusable_answers(self):
        t = self.open_task("queued=1")
        if t:
            self.sql("UPDATE tasks SET status='failed', attempts=3, queued=0 WHERE task_id=?", t["task_id"])

    def local_model(self):
        from enlens_claims import access, claimcheck, tasks

        t = self.open_task("task_id LIKE '%:local'")
        if t:
            try:
                tasks.run_one(self.ws, t["task_id"], BaselineBackend(), "small")
            except access.AccessError:   # as the app does with a document marked No AI meanwhile
                claimcheck._to_person(self.ws, t["task_id"])

    def setting(self):
        from enlens_claims import access

        access.set_documents(self.ws, [self.rnd.choice(self.docs)], self.rnd.choice(["cloud", "cloud", "local", "none"]))

    def withdraw(self):
        from enlens_claims import taskqueue

        taskqueue.withdraw(self.ws, ["check"])

    def shown(self):
        from enlens_claims import claimcheck

        return [(p["claim_id"], x["passage_id"]) for p in claimcheck.hypothesis_result(self.ws, self.hid)["parts"]
                for x in p.get("passages") or []]

    def judge(self):
        from enlens_claims import claimcheck

        ps = self.shown()
        if ps:
            key = self.rnd.choice(ps)
            try:
                claimcheck.set_judgement(self.ws, *key, "refutes", "mine")
                self.judged[key] = "me"
            except KeyError:   # nothing can be judged while its AI may still answer
                self.log.append("(not yet)")

    def colleague(self):
        from enlens_claims import people

        ps = self.shown()
        if ps:
            key = self.rnd.choice(ps)
            with self.ws.connect() as cx:
                cx.execute("INSERT OR REPLACE INTO judgements(claim_id, passage_id, person_id, verdict, note, at) VALUES "
                           "(?, ?, 'colleague', 'supports', 'theirs', ?)", (*key, AT))
                people.refresh(cx, [key[0]])
            self.judged.setdefault(key, "colleague")

    OPS = ("stop", "stop", "again_by_queue", "again_here", "again_here", "more", "more", "look_at_queue", "look_at_queue",
           "answer", "answer", "unusable_answers", "local_model", "setting", "withdraw", "judge", "judge", "colleague")

    # ---- what is always true --------------------------------------------------------------------------------------
    def look(self):
        from enlens_claims import access, claimcheck

        ws, r = self.ws, claimcheck.hypothesis_result(self.ws, self.hid)
        row = claimcheck.history(ws)[0]
        waits = {}
        for p in r["parts"]:
            cid = p["claim_id"]
            pids = [x["passage_id"] for x in p.get("passages") or []]
            assert len(pids) == len(set(pids)), "an excerpt is shown twice"
            by = {x["passage_id"]: x for x in p.get("passages") or []}
            for (c, pid), who in self.judged.items():
                if c != cid:
                    continue
                assert pid in by, "a judged excerpt is lost"
                assert ws.scalar("SELECT COUNT(*) FROM verifications WHERE subject_id=? AND passage_id=?", (c, pid)) <= 1
                if p.get("round_status") == "done" and (
                        who == "me" or by[pid]["ai_read"] or by[pid]["read_by"] == "you"):
                    # (a colleague's, on an excerpt nothing was stored for yet: listed beside it, `others`)
                    assert by[pid]["user_verdict"] == ("refutes" if who == "me" else "supports"), "a judgement is hidden"
                    assert by[pid]["counted"], "a judgement does not count"
                elif who == "me":
                    assert by[pid]["user_verdict"] == "refutes", "a judgement is hidden"
            rows = claimcheck._check_tasks(ws, cid)
            unread = [t for t in rows if t["status"] != "done"]
            assert not unread or p["status"] != "no_passages", "excerpts nobody read, and it says nothing matched"
            for t in rows:
                if t["task_id"].endswith(":local") and t["status"] in ("pending", "retry"):
                    waits.update({(cid, x["passage_id"]): t["task_id"] for x in json.loads(t["payload_json"])["passages"]})
            last, self.last[cid] = self.last.get(cid), claimcheck.round_base(
                claimcheck._rounds(ws, cid)[-1][0]["task_id"]) if rows else None
            for (c, pid), tid in self.waits.items():
                if c == cid and (c, pid) not in waits:
                    base = claimcheck.round_base(tid)
                    self.gave_up(p, by.get(pid), base == last, base == self.last[cid])
            if p.get("ended") and ("Run it again" in p["ended"]["why"] or r["queue"] != "waiting"):
                assert r["can_run_again"], "a notice has no button"
        self.waits = waits
        if row["ended_why"] and "Run it again" in row["ended_why"]:
            assert r["can_run_again"], "the list names a button that is not there"
        if r["can_run_again"]:
            assert r["status"] not in ("no_passages",)
        for t in ws.query("SELECT payload_json FROM tasks WHERE kind='check' AND queued=1 AND status IN ('pending', 'retry')"):
            with ws.connect() as cx:
                lv = access.levels(cx, [x["doc_id"] for x in json.loads(t["payload_json"])["passages"]])
            assert set(lv.values()) <= {"cloud"}, "the queue holds text the cloud may not read"

    def gave_up(self, part, x, last, now_last):
        """An excerpt that waited for the local model does not any more: it was read, it is with the person or with Claude (its
        document's setting changed), or the round it was in is the last one and says that it ended, or was
        the last one and is read anew."""
        if x is not None and (x["ai_read"] or x["read_by"] == "you" or x["user_verdict"] or x["suggestion"]):
            return
        if x is not None and x["read_by"] != "local" and not part.get("ended"):
            return   # its document's setting changed: Claude's to read now
        if now_last and part.get("ended"):
            return
        if last and ({"again_here", "again_by_queue", "more", "look_at_queue"} & set(self.log[-4:])):
            return   # searched for anew, with the rest of its round
        raise AssertionError("an excerpt for the local model is given up")


def _more_documents(ws, folder):  # noqa: F811
    """Enough excerpts about the claim for several rounds."""
    from enlens_claims import ingest

    files = []
    for n, place in enumerate(("Chile", "Oman", "Namibia", "Spain")):
        paras = [f"Report {n}, section {i}. " + " ".join(
            f"In {place} the hydrogen production of plant {i}{j} uses large amounts of fresh water, and water stress rises in the "
            f"arid region around it by {i + j} percent." for j in range(9)) for i in range(5)]
        files.append(folder / f"report{n}.txt")
        files[-1].write_text("\n\n".join(paras))
    ingest.ingest(ws, files)


@pytest.mark.parametrize("seed", range(FIRST, FIRST + SEEDS))
def test_a_check_that_ends_early_and_is_taken_up_again(ws, seed, monkeypatch, tmp_path):  # noqa: F811
    _more_documents(ws, tmp_path)
    m = Machine(ws, seed, monkeypatch)
    try:
        m.look()
        for _ in range(STEPS):
            op = m.rnd.choice(m.OPS)
            m.log.append(op)
            getattr(m, op)()
            m.look()
    except Exception:
        print(f"seed {seed}:", " ".join(m.log))
        for t in ws.query("SELECT task_id, status, queued, model FROM tasks WHERE kind='check'"):
            print("  ", *tuple(t))
        raise
