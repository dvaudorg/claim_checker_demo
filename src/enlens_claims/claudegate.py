"""Claude's own Start in a job (2026-11-25): work never goes to an agent already at work without its own click.

Claude Code (or Codex, Antigravity) started from the app answers its project's whole queue until nothing waits. A job
whose work reached the queue while such a run was already answering it was
therefore read at once: the person had pressed Check, never Start Claude Code, for it. The owner's rule (2026-11-17):
no model starts on work until its own Start.

Each job of the app that works by queue has a `ClaudeGate`:

- ``auto`` undecided: nothing of the job has reached the queue yet;
- ``wait`` an agent the app started already answered the project's queue when the job's first task was to enter it
           (a session typed in Claude Code is the person's own loop, and is not asked): the job's tasks
           are kept out of the queue (`tasks.wait_start` names the job) until the person presses the job's own Start
           (`open`, POST /api/projects/<name>/queue/agent with {"job": id}) or a Start for the whole project;
- ``go``   its tasks enter the queue as before (nothing answered it then, so the Start that later starts a run, or
           the command typed in Claude Code, is the person's own act; or its Start was pressed).

The mark is in the project's database, not only here: the connector, in Claude Code's own program, moves checks on
(`taskqueue.after_store`) and would otherwise hand the job's next tasks out. A task with `wait_start` set never enters
the queue (`tasks.mark_queued`). Outside a job (the command line, the connector) there is no gate.
"""
from __future__ import annotations

import contextvars
import threading
from typing import Callable

AUTO, WAIT, GO = "auto", "wait", "go"

GATE: contextvars.ContextVar["ClaudeGate | None"] = contextvars.ContextVar("enlens_claude_gate", default=None)


class ClaudeGate:
    def __init__(self, job_id: str, answering: Callable[[], bool] | None = None):
        self.job_id = job_id
        self.state = AUTO
        self.answering = answering     # whether something answers the project's queue now (the app's queue_answering)
        self.lock = threading.Lock()

    def holds(self) -> bool:
        """Whether the job's tasks are kept out of the queue now. Decided once, when the first task would enter it."""
        if self.state == AUTO:
            busy = False
            try:
                busy = bool(self.answering()) if self.answering is not None else False
            except Exception:  # noqa: BLE001 - when it cannot be told, as before: the work enters the queue
                busy = False
            with self.lock:
                if self.state == AUTO:
                    self.state = WAIT if busy else GO
        return self.state == WAIT

    @property
    def waits(self) -> bool:
        return self.state == WAIT

    def open(self) -> None:
        with self.lock:
            self.state = GO

    def view(self) -> dict:
        return {"gate": self.state}


def current_hold() -> str | None:
    """The job id the tasks this thread queues are kept for (its gate waits), else None."""
    g = GATE.get()
    return g.job_id if g is not None and g.holds() else None


def current_open() -> bool:
    """Whether this thread works for a job whose Claude part was started (its gate is open)."""
    g = GATE.get()
    return g is not None and not g.holds()
