"""Things ENLENS did in two places, one of which had been mended and the other not: each is one function now, and these
tests hold what the forgotten place got wrong."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from enlens_claims import agentcli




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
        assert agentcli._pid_is_helper(p.pid)
    finally:
        p.communicate(b"\n")
    assert not agentcli._pid_is_helper(p.pid)
