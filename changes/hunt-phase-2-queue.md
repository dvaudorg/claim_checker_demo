### Fixed

- **The connector check in Claude Code setup no longer fails with "I/O operation on closed file".** It used the error
  output that was current when the connector library was first loaded, which could have been closed since; it now
  hands the connector the error output of the moment it starts.
- ***Stop* on a job that waits for Claude Code takes out only that job's own tasks.** Stopping one label run no longer
  empties another codebook's run that was waiting beside it (that run ended "done" with nothing labelled); stopping
  *Look before checking* no longer takes away the split of a check waiting beside it (which was then checked as one
  part); stopping one *Read this excerpt again* no longer stops another.
- **A check that waits for Claude Code no longer waits for ever when a document of it is marked *Only a local AI* or
  *No AI* meanwhile.** Only that document's excerpts leave the check (each document that changes moves its own, whenever it changes): they wait for your local model (for its *Start*)
  when one is chosen and the document allows it, otherwise for your judgement; the other excerpts stay with Claude
  Code. This was done only while the check's job in the app was running; now it is done for a check prepared with
  `enlens prepare check`, for one whose job had ended or whose app was closed, and by every program that moves checks
  on. The job says what moved. Nothing is sent by it. One case stays whole: when you have already judged or commented on an
  excerpt of a document that was *No AI* from the start of that round, the round's part for your judgement is not
  written again, and a later change then hands the whole part to you, also the excerpts Claude Code could still read
  (the job says so). A moved excerpt stays moved when its document turns cloud again: it waits where it went.
- **A check started from a document's text no longer waits for ever at its split or its search words** when that
  document is marked *Only a local AI* or *No AI* and back to cloud before the check moved on: they go back to Claude
  Code. If the document is marked *Only a local AI* or *No AI* when the check first looks at it after the change, the
  split and the search words are skipped and the check goes on as written, with its own words (even if you change the
  document back later), and the job says so. When only the AI company is not allowed (Codex in a project that allows Anthropic only) the split and search
  words wait, the job says why, and they go on once you allow it.
- **After *Judge it myself* or *Read them now*, the check's job in the sidebar stops saying that excerpts wait for the
  local model, and ends.** Excerpts that waited for the local model and whose document became *No AI* go to you when
  the local model starts, instead of ending the job with an unexpected problem.
- **A label run whose waiting tasks you took out of the queue says so** ("not read: taken out of the queue"), instead of
  ending as if it had read them.
- **The connector's reply to a late answer names the right reason**: a batch taken back because a document's setting or
  the task's text changed is no longer said to have gone to another session.
- **A local model never stores an answer for text it did not read.** Excerpts added to the local model's part while
  it was reading it (a second document turned *Only a local AI* meanwhile) used to get a row from the model that never
  saw them; now such excerpts go to you, and an answer for a part whose text changed meanwhile is not stored (the part
  is read again).
- **The sidebar job's count of waiting excerpts is refreshed when the local model was refused for memory**, and counts
  excerpts only (the AI mix's tasks are counted only when no excerpt waits), as the page does.
- `enlens queue status` moves checks by queue on, as the queue panel does; it used only to show what waits.
- **`enlens check-results` reports a line it cannot process instead of stopping with an error.** An answer that
  made ENLENS raise something unexpected was a rejected line in `enlens import-results` ("the answer could not be
  processed") but ended `check-results` on that line, which says it checks exactly as import-results does; the
  lines after it were never checked.

### Tests

- A fourth state machine for a mixed run (the queue, the app's own backend, a local model, the person, over documents
  that carry who may read them with AI) checks that nothing restricted leaves, that the queue's books balance and that
  the same work by another route gives the same results; each fault above is a plain test in
  `tests/test_hunt2_queue.py`.
