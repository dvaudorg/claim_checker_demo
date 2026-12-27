"""Things ENLENS did in two places, one of which had been mended and the other not: each is one function now, and these
tests hold what the forgotten place got wrong."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from test_code_definition_ai import FakeModel, _draft, project  # noqa: F401  (fixture)
from test_shared_projects import anna_and_ben  # noqa: F401  (fixture)

from enlens_claims import acceptance, agentcli, evaluation, judgements, runs, validation
from enlens_claims.store import Workspace
from enlens_claims.sync import folder, formats


# ---- a process that was a helper's --------------------------------------------------------------------------------------
def _no_ps(monkeypatch):
    real = subprocess.run

    def run(args, *a, **kw):
        if args and args[0] == "ps":
            raise FileNotFoundError(2, "No such file or directory", "ps")
        return real(args, *a, **kw)

    monkeypatch.setattr(subprocess, "run", run)


@pytest.mark.skipif(os.name == "nt", reason="Windows never asks ps")
def test_without_ps_stop_ends_no_program_that_only_has_a_helpers_old_number(monkeypatch):
    """A record of an earlier app's run names a number the system has since given to another program (here: this one)."""
    _no_ps(monkeypatch)
    ended = []
    monkeypatch.setattr(agentcli, "_end_process", lambda pid, *a, **kw: ended.append(pid))
    f = agentcli._record_path("codex", "Water")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"project": "Water", "route": "codex", "pid": os.getpid(), "pids": [os.getpid()],
                             "started_at": "2026-01-01T00:00:00", "t0": 0, "plan": {}}), encoding="utf-8")
    assert not agentcli.run_state("codex", "Water").get("running")
    agentcli.stop_run("codex", "Water")
    assert ended == []


@pytest.mark.skipif(not Path("/proc/self/cmdline").exists(), reason="needs Linux's /proc")
def test_without_ps_a_helper_is_still_known_by_its_command_line(monkeypatch):
    _no_ps(monkeypatch)
    p = subprocess.Popen([sys.executable, "-c", "input()", agentcli.MARKER], stdin=subprocess.PIPE)
    try:
        # Linux shows a program that has only just started with an empty command line for a moment
        until = time.monotonic() + 10
        while not Path(f"/proc/{p.pid}/cmdline").read_bytes() and time.monotonic() < until:
            time.sleep(0.001)
        assert agentcli._pid_is_helper(p.pid)
    finally:
        p.communicate(b"\n")
    assert not agentcli._pid_is_helper(p.pid)


# ---- which tasks are a check's --------------------------------------------------------------------------------------------
KINDS = ("expand:{}", "check:{}", "check:{}:r2", "check:{}:r2:local", "reread:{}:d1:0001:1", "second:check:{}:r1:0")


def _two_copies(ws: Workspace) -> None:
    """A check and the copy of it that a sync clash left beside it: the copy's ids begin with the original's."""
    with ws.connect() as cx:
        for mark in ("", "-0c5ab4"):
            cx.execute("INSERT INTO hypotheses(hyp_id, text, created_at) VALUES (?,?,?)", (f"h1{mark}", "x", "2026-01-01"))
            cx.execute("INSERT INTO user_claims(claim_id, text, hyp_id, part) VALUES (?,?,?,0)", (f"u1{mark}", "x", f"h1{mark}"))
            for tid in (f"decompose:h1{mark}", *(k.format(f"u1{mark}") for k in KINDS)):
                kind = tid.split(":")[0]
                cx.execute("INSERT INTO tasks(task_id, kind, model, prompt_version, payload_json, status, attempts, created_at) "
                           "VALUES (?,?,'m','1','{}','done',1,'2026-01-01')", (tid, kind))
                cx.execute("INSERT INTO results(task_id, attempt, kind, model, raw_json, valid, received_at) "
                           "VALUES (?,1,?,'m','{}',1,'2026-01-01')", (tid, kind))


def test_a_checks_sheet_and_report_leave_out_the_second_opinions_of_its_copy(ws):
    _two_copies(ws)
    own = ["decompose:h1", *(k.format("u1") for k in KINDS)]
    copy = ["decompose:h1-0c5ab4", *(k.format("u1-0c5ab4") for k in KINDS)]
    assert sorted(runs.hypothesis_task_ids(ws, ["h1"])) == sorted(own)
    assert sorted(runs.hypothesis_task_ids(ws, ["h1-0c5ab4"])) == sorted(copy)
    # the validation report names every answer but the excerpts read again, in this order
    assert validation._hyp_tasks(ws, "h1") == ["decompose:h1", "check:u1", "check:u1:r2", "check:u1:r2:local", "expand:u1",
                                               "second:check:u1:r1:0"]


def test_removing_a_check_leaves_its_copys_tasks_and_answers(ws):
    _two_copies(ws)
    judgements.delete_hypothesis(ws, "h1")
    left = sorted(["decompose:h1-0c5ab4", *(k.format("u1-0c5ab4") for k in KINDS)])
    assert [r[0] for r in ws.query("SELECT task_id FROM tasks ORDER BY task_id")] == left
    assert [r[0] for r in ws.query("SELECT task_id FROM results ORDER BY task_id")] == left


# ---- a sheet a person filled in --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("read", [acceptance._read, evaluation._read_csv])
@pytest.mark.parametrize("sep,coding", [(",", "utf-8-sig"), (";", "utf-8-sig"), (";", "cp1252"), ("\t", "utf-8"), ("\t", "utf-16")])
def test_a_filled_in_sheet_reads_the_same_however_the_spreadsheet_saved_it(tmp_path, read, sep, coding):
    f = tmp_path / "f4_themes.csv"
    rows = [["theme_id", "name", "fitting"], ["1", '"Café, water; more"', "yes"]]
    f.write_bytes("".join(sep.join(r) + "\r\n" for r in rows).encode(coding))     # (one mark, at the file's start)
    assert read(f) == [{"theme_id": "1", "name": "Café, water; more", "fitting": "yes"}]


def test_a_sheet_that_is_not_there_has_no_rows(tmp_path):
    assert acceptance._read(tmp_path / "none.csv") == []


# ---- a whole number in a colleague's file ---------------------------------------------------------------------------------
@pytest.mark.parametrize("text,want", [('{"sync_format": 1e999}', (1, 1)), ('{"sync_format": 5, "sync_needs": 1e999}', (5, 5)),
                                       ('{"sync_format": "x"}', (1, 1)), ('{"sync_format": 7, "sync_needs": 6}', (7, 6))])
def test_a_files_format_that_is_no_number_reads_as_not_said(text, want):
    assert formats.of(json.loads(text)) == want


# ---- a file of the shared folder held open for a moment ---------------------------------------------------------------------
def test_a_round_waits_for_every_file_that_another_program_holds_open_for_a_moment(anna_and_ben, tmp_path, monkeypatch):  # noqa: F811
    """On Windows a file that is being read cannot be replaced. Every file is refused once here, on every system."""
    from enlens_claims import sharing

    anna, ben = anna_and_ben
    team = tmp_path / "team"
    team.mkdir()
    for p in (anna, ben):
        with p:
            folder.set_folder(p.ws, str(team))
    with anna:
        sharing.share(anna.ws, [{"kind": "check", "key": anna.hid}])
    real, refused = os.replace, set()

    def once(src, dst, *a, **kw):
        if str(dst) not in refused and (team in Path(dst).parents or "originals" in Path(dst).parts):
            refused.add(str(dst))
            raise PermissionError(13, "The process cannot access the file because it is being used by another process")
        return real(src, dst, *a, **kw)

    monkeypatch.setattr(os, "replace", once)
    with anna:
        assert folder.sync_now(anna.ws)["problems"] == []
    assert {Path(d).parent.name for d in refused} >= {"docs", "bundles"}

    # an original file this copy does not have yet
    doc = anna.ws.query("SELECT doc_id, sha1, path FROM documents WHERE path LIKE '%.txt'")[0]
    files = team / "project" / anna.id / "files"
    files.mkdir(parents=True)
    sha = doc["sha1"].split("~")[0]
    (files / f"{sha}.txt").write_bytes(Path(doc["path"]).read_bytes())
    with ben.ws.connect() as cx:
        cx.execute("UPDATE documents SET path=NULL WHERE doc_id=?", (doc["doc_id"],))
    with ben:
        assert folder.fetch_files(ben.ws, team / "project") == 1
        assert Path(ben.ws.scalar("SELECT path FROM documents WHERE doc_id=?", (doc["doc_id"],))).exists()
    assert any("originals" in Path(d).parts for d in refused)


# ---- a job stopped while the model was answering ----------------------------------------------------------------------------
@pytest.mark.parametrize("answered", [0, 1])
def test_a_naming_of_themes_stopped_during_an_answer_closes_its_record(tmp_path, answered):
    from enlens_claims import ingest, themes
    from enlens_claims.llm import BackendError, BaselineBackend

    class StopsDuring(BaselineBackend):
        asked = 0

        def complete(self, *a, **kw):
            self.asked += 1
            if self.asked > answered:
                raise BackendError("Stopped.")
            return super().complete(*a, **kw)

    ws = Workspace.create(tmp_path / "ws")
    ingest.ingest(ws, [Path(__file__).resolve().parents[1] / "tools" / "demo_corpus"])
    rid = themes.run(ws, k=3, mode="words")
    be = StopsDuring()
    with pytest.raises(BackendError, match="Stopped"):      # (the job then ends as stopped)
        themes.name_with_model(ws, rid, be, "a-model", should_stop=lambda: be.asked > answered)
    [run] = ws.query("SELECT finished_at, tasks FROM runs WHERE kind='theme'")
    assert run["finished_at"] and run["tasks"] == answered
    assert ws.scalar("SELECT chat_model FROM theme_runs WHERE run_id=?", (rid,)) == ("a-model" if answered else None)


@pytest.mark.parametrize("answered", [0, 1])
def test_a_naming_of_groups_whose_model_fails_closes_its_record(tmp_path, monkeypatch, answered):
    """The model fails, and nobody pressed Stop: the job ends with the error, and what was drafted before it counts."""
    from concept_corpus import write
    from test_concept_group_names import FakeModel

    from enlens_claims import groupnames, home, ingest, terms
    from enlens_claims.conceptmap import Filters
    from enlens_claims.llm import BackendError

    class FailsAfter(FakeModel):
        def complete(self, *a, **kw):
            if self.calls >= answered:
                raise BackendError("The model server is not answering.")
            return super().complete(*a, **kw)

    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "home"))
    home.save_settings({**home.load_settings(), "backend": "anthropic", "allow_cloud": True, "embed_backend": "off"})
    ws = home.create_project("T")
    ingest.ingest(ws, [write(tmp_path / "docs")["solar"].parent])
    terms.build(ws)
    with pytest.raises(BackendError, match="not answering"):
        groupnames.name_groups(ws, Filters(), 30, "unnamed", FailsAfter(), "a-model", should_stop=lambda: False)
    [run] = ws.query("SELECT finished_at, tasks FROM runs WHERE kind='group_name'")
    assert run["finished_at"] and run["tasks"] == answered
    log = ws.query("SELECT text FROM research_log WHERE kind='concept-groups-named'")
    assert [r["text"].startswith("The AI (a-model) drafted names for 1 group of") for r in log] == [True] * answered
    ws.close_all()


# ---- the model fails in a job of its own kind ----------------------------------------------------------------------------------
@pytest.mark.parametrize("kind,answered", [("resolve", 0), ("resolve", 1), ("label", 0), ("label", 1), ("code_definition", 0)])
def test_a_run_whose_model_fails_closes_with_what_it_read(project, monkeypatch, kind, answered):  # noqa: F811
    from enlens_claims import profile, references, tasks
    from enlens_claims.llm import BackendError

    asked = []

    def one(*a, **kw):
        asked.append(a)
        if len(asked) > answered:
            raise BackendError("The model server is not answering.")
        return True, []

    monkeypatch.setattr(tasks, "run_one", one)
    ws, doc, _b = project
    if kind == "resolve":
        monkeypatch.setattr(references, "make_tasks", lambda ws, *a, **kw: _waiting(ws, 3))
    with pytest.raises(BackendError, match="not answering"):
        if kind == "resolve":
            references.resolve_document(ws, doc, FakeModel(), "a-model")
        elif kind == "label":
            profile.run_labels(ws, "sdg", FakeModel(), "a-model", all_passages=True)
        else:
            _draft(ws)
    [run] = ws.query("SELECT finished_at, tasks FROM runs WHERE kind=?", (kind,))
    assert run["finished_at"] and run["tasks"] == answered
    assert answered or runs.last(ws, kind) is None      # (the next run is not compared with one that read nothing)


def _waiting(ws, n: int) -> list[str]:
    ids = [f"resolve:x:{i}" for i in range(n)]
    with ws.connect() as cx:
        cx.executemany("INSERT INTO tasks(task_id, kind, status, created_at) VALUES (?, 'resolve', 'pending', '2026-01-01')",
                       [(t,) for t in ids])
    return ids


def test_quitting_finds_a_run_whose_record_is_replaced_at_that_moment(tmp_path, monkeypatch):
    from enlens_claims import claude_setup, home

    monkeypatch.setenv("ENLENS_HOME", str(tmp_path))
    f = tmp_path / "claude-runs" / "one.run.json"
    f.parent.mkdir()
    f.write_text(json.dumps({"project": "One", "pid": 1}), encoding="utf-8")
    real, refused, looked = Path.read_text, [], []

    def once(self, *a, **kw):
        if self == f and not refused:
            refused.append(self)
            raise PermissionError(13, "The process cannot access the file because it is being used by another process")
        return real(self, *a, **kw)

    monkeypatch.setattr(Path, "read_text", once)
    monkeypatch.setattr(claude_setup, "run_state", lambda name: looked.append(name) or {})
    assert claude_setup.stop_all_runs() == [] and looked == ["One"] and refused
    assert home.home() == tmp_path
