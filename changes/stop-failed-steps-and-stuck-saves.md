### Safer

- ***Stop* never throws an answer away.** A check is removed only when nothing in it was answered yet and you wrote
  nothing on it. Otherwise it is kept with its answers, your judgements and your note; the parts nobody read say
  *Stopped before it was read*, and *Run it again* on the result reads them. This holds for *Stop* on the page, *Remove*
  in the queue panel and `enlens queue withdraw`, also when a document's AI setting changes at the same moment. *Stop*
  on a list leaves its finished checks alone. A check with an answer is also kept when the connection to the AI fails
  half-way. A stopped job now ends as "cancelled" whichever way it was stopped (some ended as "done"), unless everything
  had been read by then.
- **A save that gets stuck no longer holds up the saves behind it.** When the app does not answer within 90 seconds, the
  page says *Not saved*, what you typed stays, and later saves go on; a note has *Save again*. An answer that still
  comes later does not put the older words back on the page. Before, nothing you wrote after it was saved, and nothing
  said so.

### Fixed

- **A check whose next step fails says so instead of waiting for ever.** When ENLENS cannot take the next step of a
  check that waits for Claude Code (its codebook is gone, for example), the check is marked *failed* with the reason in
  the list and on the result, and *Run it again* tries it afresh. The other checks go on; one such check could hold them
  up. When the server of search by meaning is off, or does not answer within a minute, the check waits and goes on once
  the server answers.
- **A part that ENLENS was closed in while the AI read it has *Run it again* too,** with the reason. New documents are no
  longer read in its place: the answer could then rest on them alone, or say that nothing matched. A check of several
  parts, one of them not read, no longer says that nothing matched because nothing matched the others.
- **A check that ENLENS was closed in before its excerpts were chosen says that it was not finished, and has *Run it
  again*.** It said *Nothing in your documents matched*. A check that is being made, in this window or by another ENLENS, is
  left alone.
- **What you judge while more excerpts are being read stays in view, and counts, when that reading fails** (the connection to
  the AI is lost, say). The judgement was kept but not shown.
- **A colleague's judgement that arrives while a check waits counts as soon as the check is answered,** not only after the
  next sync.
- ***Run it again* keeps your judgements and comments in view,** and they count as soon as the part is read, also on an
  excerpt the new search does not find.
- **Judging an excerpt of a colleague's stopped or failed check no longer makes a second copy of the check.** The judgement
  reaches the check in every copy, and stays when it is run again. A colleague with an older ENLENS can still see a second
  copy.
- **A part that only you judged no longer names an AI model** on its result, in the list, in the exports or to Claude's
  connector: every excerpt was yours to judge, and the model chosen for the check stood there. Results you already have
  show it right too.
- **Themes named on this computer from the queue name the model that named them,** not "Claude Code". Sets named before
  this version keep what they say.
- ***See what is sent* names every document of a task,** also when it holds more than 200 passages.
