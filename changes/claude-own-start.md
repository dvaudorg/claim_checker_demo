### Fixed

- **Work you start while Claude Code is already at work waits for its own Start.** Claude Code, started from ENLENS,
  answers everything that waits in its project's queue, so a hypothesis you checked while it worked on other work
  (another check, say) went to it at once, though you had pressed only Check. Now that work stays out of the queue:
  its Claude panel says *Waits for you to start Claude Code* and has its own Start, the sidebar says *Not running* and
  opens it, and the run at work does not see it. Pressing that Start sends only that job's work; the Start at the foot
  of the sidebar or on the queue page sends every job's. Work started while no run of ENLENS is at work goes into the
  queue as before, and so does work started while a session you typed in Claude Code yourself (`/enlens-run`) works:
  that loop is your own. The same holds for Codex and Antigravity. It does not change results.

### For developers

- `claudegate.py`: a job by queue has a `ClaudeGate` (`job.claude_gate`, `job.view()["claude"]`), decided when its
  first task would enter the queue. `tasks.wait_start` (a new column, index `ix_tasks_wait_start`) names the job a
  task is kept for, and `tasks.mark_queued` never queues such a task (one already marked as queued is taken out). A
  check by queue kept for a job is in the new table `check_holds`, written with its `queue='waiting'`, so the tasks it
  makes are kept whichever program moves it on (the connector in Claude Code's own program, the queue page). POST
  `/api/projects/<name>/queue/agent` takes `{"job": id}`. Stop before the Start removes the kept tasks; work kept for a
  job that ended otherwise (or whose app was closed) enters the queue once no run of the app is at work. Neither
  `wait_start` nor `check_holds` travels to colleagues.

### Not yet done

- *Ask a stronger model* queues its tasks before its job starts, so while Claude Code is at work it still takes them
  at once.
- Two jobs that both waited while nothing ran still both go to Claude Code when you press the Start of either one
  (as before): Start answers everything waiting in the queue.
