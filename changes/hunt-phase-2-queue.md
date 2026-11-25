### Fixed

- **A check prepared on the command line or in Claude Code no longer waits for ever when one of its documents is marked
  *Only a local AI* or *No AI* while it waits.** Its excerpts from that document go to you to judge, and the check
  finishes. This was done only for a check started in the app; now every program that moves checks on does it,
  and `enlens queue` looks too. Nothing is sent anywhere by it: the excerpts are taken out of reach of every AI.
- ***Stop* on a job that waits for Claude Code takes out only that job's own tasks.** Stopping one label run no longer
  empties another codebook's run that was waiting beside it (that run ended "done" with nothing labelled), and stopping
  *Look before checking* or one *Read this excerpt again* no longer takes a task of another job.
- **After *Judge it myself* or *Read them now*, the check's job in the sidebar stops saying that excerpts wait for the
  local model, and ends.**

### Tests

- A fourth state machine for a mixed run (the queue, the app's own backend, a local model, the person, over documents
  that carry who may read them with AI) checks that nothing restricted leaves, that the queue's books balance and that
  the same work by another route gives the same results; the three faults above are plain tests in
  `tests/test_hunt2_queue.py`.
