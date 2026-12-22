### Safer

- ***Stop* never throws an answer away.** A check is removed only when nothing in it was answered yet. Otherwise it is
  kept with its answers and your judgements; the parts nobody read say *Stopped before it was read*, and *Run it again*
  on the result reads them. This holds for *Stop* on the page, *Remove* in the queue panel and `enlens queue withdraw`,
  also when a document's AI setting changes at the same moment. A stopped job now ends as "cancelled" whichever
  way it was stopped (some ended as "done"), unless everything had been read by then.
- **A save that gets stuck no longer holds up the saves behind it.** When the app does not answer within 90 seconds, the
  page says *Not saved*, what you typed stays, and later saves go on; a note has *Save again*. An answer that still
  comes later does not put the older words back on the page. Before, nothing you wrote after it was saved, and nothing
  said so.

### Fixed

- **A check whose next step fails says so instead of waiting for ever.** When ENLENS cannot take the next step of a check
  that waits for Claude Code (its codebook is gone, for example), the check is marked *failed* with the reason in the
  list and on the result, and *Run it again* tries it afresh. The other checks go on; one such check could hold them up.
- **A part that only you judged no longer names an AI model** on its result, in the list, in the exports or to Claude's
  connector: every excerpt was yours to judge, and the model chosen for the check stood there. Results you already have
  show it right too.
- **Themes named on this computer from the queue name the model that named them,** not "Claude Code". Sets named before
  this version keep what they say.
- ***See what is sent* names every document of a task,** also when it holds more than 200 passages.
