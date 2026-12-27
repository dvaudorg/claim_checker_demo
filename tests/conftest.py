from __future__ import annotations

import os
import socketserver
import sqlite3
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
sys.path.insert(1, str(Path(__file__).parent.parent / "tools"))

import shards  # noqa: E402  (the split over several machines, and each test's seconds)
# 2026-11-12: bytes written per test, a warning over ENLENS_WRITE_BUDGET_MB, ENLENS_WRITES=15 for the top 15 (writemeter.py)
import writemeter  # noqa: E402
from writemeter import pytest_runtest_logreport, pytest_runtest_makereport, pytest_runtest_setup  # noqa: E402,F401

from addon_fixtures import addon, local_addon  # noqa: E402,F401  (0.13.5: add-on fixtures)
from helpers import PAPER_A_PAGES, REPORT_B_TEXT, UNRELATED_HTML, make_pdf, make_vca_workbook  # noqa: E402

import enlens_claims  # noqa: E402

UNTAGGED: list[str] = []
if enlens_claims.__version__.startswith("0.0.0"):
    # The version is made from the git tags (pyproject.toml). A clone without them is "0.0.0.postN", older than every
    # release, and the tests that compare this version with released ones would fail for that alone. There it counts as
    # the changelog's newest release, for the copies the tests start as well: the installed package's own record with
    # that version, found first.
    import atexit
    import re
    import shutil
    from importlib import metadata

    import release

    newest = next(v for v in release.changelog_versions() if not release.is_prerelease(v))
    try:
        dist = metadata.distribution("enlens-claims")
    except metadata.PackageNotFoundError:   # a copy run from its sources, without an install
        dist = None
    if dist is not None:
        site = Path(tempfile.mkdtemp(prefix="enlens-untagged-"))
        atexit.register(shutil.rmtree, site, ignore_errors=True)
        info = site / f"enlens_claims-{newest}.dist-info"
        info.mkdir()
        about = dist.read_text("METADATA") or dist.read_text("PKG-INFO") or "Name: enlens-claims\nVersion: 0\n"
        (info / "METADATA").write_text(re.sub(r"(?m)^Version: .*$", f"Version: {newest}", about, count=1), encoding="utf-8")
        (info / "entry_points.txt").write_text(dist.read_text("entry_points.txt") or "", encoding="utf-8")
        sys.path.insert(0, str(site))
        UNTAGGED.append(str(site))   # (pytest_configure puts it on the path of the programs a test starts)
        metadata.MetadataPathFinder.invalidate_caches()
    enlens_claims.__version__ = newest

from enlens_claims.store import Workspace  # noqa: E402


@pytest.fixture
def corpus(tmp_path: Path) -> Path:
    d = tmp_path / "corpus"
    d.mkdir()
    make_pdf(d / "paper_a.pdf", PAPER_A_PAGES, title="Water footprint of electrolytic hydrogen in arid export regions")
    (d / "irena_jobs_report.txt").write_text(REPORT_B_TEXT)
    (d / "birds.html").write_text(UNRELATED_HTML)
    return d


@pytest.fixture
def vca_xlsx(tmp_path: Path) -> Path:
    return make_vca_workbook(tmp_path / "vca.xlsx")


@pytest.fixture
def ws(tmp_path: Path) -> Workspace:
    return Workspace.create(tmp_path / "ws")


@pytest.fixture
def loaded(ws: Workspace, corpus: Path, vca_xlsx: Path) -> Workspace:
    from enlens_claims import ingest, sources, vca

    vca.load_into(ws, vca_xlsx)
    ingest.ingest(ws, [corpus])
    sources.match(ws)
    return ws


@pytest.fixture(autouse=True)
def _no_real_claude_code(tmp_path, monkeypatch):
    """0.9: ENLENS finds and sets up Claude Code by itself. Tests never touch a real Claude Code: the `claude` program
    is "not found" unless a test points ENLENS_CLAUDE at the stand-in (tests/fake_claude_cli.py).

    The runs started from the app (`claude_setup._RUNS`) live in the process's memory, keyed by project name, and many
    tests name their project "Q": a run one test stopped was still there for the next test of "Q" in the same worker,
    whose fresh queue then reported that stopped run (a macOS CI failure, 2026-11-13). Each test starts with none and
    leaves none behind, stopping any stand-in still at work."""
    monkeypatch.setenv("ENLENS_CLAUDE", str(tmp_path / "no-claude-here"))
    from enlens_claims import claude_setup

    claude_setup._STATUS.update(at=0.0, value=None)
    with claude_setup._RUNS_LOCK:
        claude_setup._RUNS.clear()
        claude_setup._START_LOCKS.clear()
    yield
    with claude_setup._RUNS_LOCK:
        left = list(claude_setup._RUNS.values())
        claude_setup._RUNS.clear()
        claude_setup._START_LOCKS.clear()
    for r in left:
        proc = r.get("proc")
        if proc is not None and proc.poll() is None:
            claude_setup._end_process(proc.pid, proc, wait=5.0)


@pytest.fixture(autouse=True)
def _no_real_agent_clis(tmp_path, monkeypatch):
    """Stage 2 of other cloud providers: as for Claude Code, tests never touch a real Codex or Antigravity (`codex`,
    `agy` are "not found" unless a test points ENLENS_CODEX / ENLENS_AGY at the stand-ins), never write into the
    person's own ~/.codex, ~/.agents or ~/.gemini (ENLENS_AGENT_HOME), and leave no runner of agentcli.py behind."""
    monkeypatch.setenv("ENLENS_CODEX", str(tmp_path / "no-codex-here"))
    monkeypatch.setenv("ENLENS_AGY", str(tmp_path / "no-agy-here"))
    monkeypatch.setenv("ENLENS_AGENT_HOME", str(tmp_path / "agent-home"))
    monkeypatch.delenv("ENLENS_ROUTE", raising=False)
    from enlens_claims import agentcli

    agentcli.reset_for_tests()
    yield
    agentcli.reset_for_tests()


@pytest.fixture(autouse=True)
def _no_real_enlens_home(tmp_path, monkeypatch):
    """0.13.11: tests never read the researcher's own ENLENS folder (~/enlens). Without this, a test that did not set
    ENLENS_HOME read the real settings, so the models recommended for the plan Claude Code found there (Max: Opus)
    replaced the ones the test expects (Pro). A test that sets ENLENS_HOME itself still gets its own."""
    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "enlens-home"))
    # 0.18.0rc2: secrets (a storage space's keys) go to files in that folder, never the computer's own keychain
    monkeypatch.setenv("ENLENS_KEYCHAIN", "file")
    # which providers have a key, and the server chosen last, are remembered for as long as the app runs; here every test has a folder of its own
    from enlens_claims import access, home

    home._KEY_STORED.clear()
    access._AUTO["url"] = None
    # after 0.19.7: no test shows a notification on the screen (tests/test_notify.py switches it on with stand-ins)
    monkeypatch.setenv("ENLENS_NO_NOTIFY", "1")


@pytest.fixture(autouse=True)
def _no_real_ollama_start(monkeypatch):
    """0.19.15: Ollama starts at the first request of a model a person started (`ollama_setup.wake`). No test ever
    starts the real Ollama of the computer it runs on: `start` refuses, as when Ollama is not installed, and `let_go`
    unloads nothing, unless a test puts a stand-in of its own in their place."""
    from enlens_claims import ollama_setup

    def refuse(sys_name=None):
        raise ValueError("A test never starts the real Ollama.")

    monkeypatch.setattr(ollama_setup, "start", refuse)
    monkeypatch.setitem(ollama_setup._STARTED, "at", 0.0)
    # nor lets go of a model the real Ollama holds (a test that stops a job asks its own stand-in, if any)
    from enlens_claims import llm

    monkeypatch.setattr(llm, "let_go", lambda models, runner=None: [])


@pytest.fixture(autouse=True)
def _read_one_file_at_a_time(monkeypatch):
    """0.16: adding documents reads several files at once in reading processes (`ingest.read_workers`). Tests read
    them here, one at a time, so what a test changes in this process (a stand-in for OCR, say) is what reading sees;
    tests/test_speed.py reads at once on purpose and compares."""
    monkeypatch.setenv("ENLENS_READ_WORKERS", "1")
    monkeypatch.setenv("ENLENS_READ_HERE", "1")   # hunt phase 1.5: also in a job with Stop (else a reading process)


@pytest.fixture(autouse=True)
def _queue_looks_often(monkeypatch):
    """2026-11-12: the app looks at tasks waiting for Claude Code every 1.5 s (`taskqueue.QUEUE_POLL`) and at checks
    waiting for it every 2 s (`server.FOLLOW_POLL`). The stand-ins of Claude Code in tests answer at once, so each
    wait cost a test up to two seconds of nothing (13 s of test_queue's every-AI-button test); here they look
    every 0.1 s."""
    from enlens_claims import taskqueue
    from enlens_claims.gui import server

    monkeypatch.setattr(taskqueue, "QUEUE_POLL", 0.1)
    monkeypatch.setattr(server, "FOLLOW_POLL", 0.1)


RAM_DISK = "/Volumes/ENLENS-TESTS"


def pytest_configure(config):
    """2026-11-12: test files go to a RAM disk when there is one, so test runs stop wearing the SSD:
    `ENLENS_TEST_TMP=<folder>`, or a volume named ENLENS-TESTS (docs/DEVELOPING.md says how to make one). This sets
    TMPDIR, so pytest's tmp_path and every temporary file ENLENS makes in a test (scratch projects of a sync round,
    unpacked zips) land there; pytest-xdist's workers inherit it."""
    # 2026-11-12: programs a test starts (`python -m enlens_claims.gui.launch`, the dev server, reading processes) import
    # this copy's ENLENS too. pytest's `pythonpath` reaches only this process, so in a git worktree they imported the
    # copy the virtual environment was installed from (another version: three launcher tests failed in worktrees).
    src = str(Path(__file__).resolve().parent.parent / "src")
    paths = [p for p in os.environ.get("PYTHONPATH", "").split(os.pathsep) if p and p != src]
    os.environ["PYTHONPATH"] = os.pathsep.join([*UNTAGGED, src, *paths])
    tmp = os.environ.get("ENLENS_TEST_TMP") or (RAM_DISK if os.path.isdir(RAM_DISK) else "")
    if tmp and os.path.isdir(tmp):
        for name in ("TMPDIR", "TEMP", "TMP"):
            os.environ[name] = tmp
        tempfile.tempdir = None
    config.pluginmanager.register(shards, "enlens-shards")
    if os.environ.get("CI") and not hasattr(config, "workerinput"):
        config.pluginmanager.register(NamedAtOnce(config), "enlens-named-at-once")


class NamedAtOnce:
    """CI: a test that fails is named in the log as it fails. pytest names them at the end, which a job stopped at its
    time limit never reaches: its log said that something had failed, not what."""

    def __init__(self, config):
        self.config = config

    def pytest_runtest_logreport(self, report):
        terminal = self.config.pluginmanager.get_plugin("terminalreporter")
        if not report.failed or terminal is None:
            return
        crash = getattr(report.longrepr, "reprcrash", None)
        why = (str(getattr(crash, "message", "")).splitlines() or [""])[0][:300]
        terminal.ensure_newline()
        terminal.write_line(f"FAILED just now: {report.nodeid} ({report.when}) {why}".rstrip())
        terminal.flush()    # (a job that is stopped writes nothing more)


def _leaves_out_heavy(config) -> bool:
    """2026-11-12: a local run of the whole suite (no test file named, no -m) leaves out the tests marked `heavy`; CI
    (`CI` set) and `ENLENS_ALL_TESTS=1` run them, and naming their file runs them too."""
    if os.environ.get("CI") or os.environ.get("ENLENS_ALL_TESTS") == "1" or config.option.markexpr:
        return False
    here = config.invocation_params.dir
    return all((here / a.split("::")[0]).is_dir() for a in config.args)


_CONNECT = sqlite3.connect


def _connect_without_flushes(*args, **kwargs):
    """`sqlite3.connect` for tests that are not `durable`: a connection that never waits for the disk.
    (The setting reads the database: with another connection holding it locked, this waits as long as its `timeout`.)"""
    cx = _CONNECT(*args, **kwargs)
    try:
        sqlite3.Connection.execute(cx, "PRAGMA synchronous=OFF").close()
    except sqlite3.Error:   # a damaged or a locked database: the code under test meets that itself, at its own statement
        pass
    return cx


@pytest.fixture(autouse=True)
def _fast_sqlite(request, monkeypatch):
    """2026-11-12: tests use SQLite without forced flushes or an on-disk rollback journal (store.py reads
    ENLENS_TEST_FAST_SQLITE), which halves what a test writes. A test marked `durable` gets the real settings.
    2026-12-23: that covered the connections `store.tune` sets up; the ones opened for a zip, a backup before a merge or
    a look into a colleague's file still flushed, about 200 times per test with three people, a quarter of its time."""
    if request.node.get_closest_marker("durable") is None:
        monkeypatch.setenv("ENLENS_TEST_FAST_SQLITE", "1")
        monkeypatch.setattr(sqlite3, "connect", _connect_without_flushes)


# A server a test starts looks every 0.02 s whether it was asked to stop, not every 0.5 s (the standard library's default):
# `shutdown()` waits for that look, so each test with a server ended with up to half a second of nothing.
socketserver.BaseServer.serve_forever.__defaults__ = (0.02,)


def pytest_collection_modifyitems(config, items):
    """2026-11-12, CI (tests.yml): ENLENS_TEST_SHARD=k/n keeps this machine's part of the suite, so n machines share it (Windows,
    the slowest system, is split in four). 2026-12-23: even by time, not by number (tools/shards.py): every machine and
    every pytest-xdist worker collects the same tests and works out the same split. Unset (as on this computer): every
    test runs. Before the split, a local run of the whole suite leaves out the tests marked `heavy` (`_leaves_out_heavy`)."""
    if _leaves_out_heavy(config):
        heavy = [item for item in items if item.get_closest_marker("heavy") is not None]
        if heavy:
            config.hook.pytest_deselected(items=heavy)
            items[:] = [item for item in items if item.get_closest_marker("heavy") is None]
    shard = os.environ.get("ENLENS_TEST_SHARD", "").strip()
    if not shard:
        return
    try:
        k, n = (int(x) for x in shard.split("/"))
        assert 1 <= k <= n
    except (ValueError, AssertionError):
        raise pytest.UsageError(f"ENLENS_TEST_SHARD={shard!r}: expected k/n with 1 <= k <= n, such as 2/3") from None
    whose = shards.split([item.nodeid for item in items], n)
    keep = [item for item, j in zip(items, whose) if j == k - 1]
    drop = [item for item, j in zip(items, whose) if j != k - 1]
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep



def pytest_terminal_summary(terminalreporter, config):
    writemeter.pytest_terminal_summary(terminalreporter)
    if not hasattr(config, "workerinput") and _leaves_out_heavy(config):
        terminalreporter.write_line("Tests marked heavy were left out (CI runs them; ENLENS_ALL_TESTS=1, or naming "
                                    "their file, runs them here).")
