# Changelog

## 0.21.0rc5 (December 2026): Labels follow their codes in every copy

When a colleague renames, merges or swaps codes, or undoes that, everybody's labels go along. When two people change
the codebook at the same time, far fewer end in the wrong place. Counts of codes in a shared project can differ from before; *Changes that can alter
your results* says why. Removing a note you had shared now asks whether it also goes from your colleagues' copies. Two faults of 0.21.0rc4
are put right: a merge you undid did not reach your colleagues, and a check a colleague was still making could be marked
as failed in your copy. It is a pre-release, for trying out: the install line and *Update* do not take it. A team that
shares a project does best to try it on a copy, or to have everybody take it.

### New

- **Removing a note or log entry you had shared, you choose whether it goes from colleagues' copies too.** The same for a
  highlight. *Also remove it from colleagues' copies* is ticked at first, as it always worked for what is
  shared. Without the tick they keep it, marked as withdrawn by you, and no longer send it with their shared work (a zip of
  their whole project still holds it, with that mark). One you had unshared
  before can now be removed from their copies too. A colleague's entry that was taken back says so in the research log.

### Changes that can alter your results

- **After a colleague renames, merges or swaps codes, labels end under the right code in every copy.** The computers' clocks no
  longer matter. Before, a label made on a computer whose clock was ahead could stay behind under the old name,
  where it was not counted, or count under another code that had taken the name. New exchanges put labels where they
  belong, so counts of codes can differ from before. A label an earlier version left behind stays where it is.
- **A merge that is undone is undone in every copy.** Before, a colleague's copy could keep the code merged away, with your
  labels counted under the other code or not at all. The same for a rename that is taken back.
- **When a colleague gives another code the name your labels stand under, your labels go along at once.** You are no
  longer asked. Before, they counted for that other code until you answered, and a colleague's rejection of a label of that code
  could land on yours. The report of what came in says how many labels went from which name to which.
- **A colleague's new code no longer takes labels that wait under its name** in your copy, of a code that was removed or
  merged. It comes in with their name added, as *K3 (Ben)*, and their labels with it.
- **Following a rename moves only the labels it is about.** After names were swapped or turned round, a label that was right
  already could be taken along to a code nobody gave it.
- **When two people change the codebook at the same time, far fewer labels end under the wrong code.** If you both give a
  different code the same name, the labels stay apart as the codes do. If one of you renames a code the other renamed or
  reworded, each copy counts everyone's labels under the name the code has there; before, some were not counted. After several such
  changes at once a label can still count for the wrong code, or not at all: exchange files between changes.

### Fixed

- **A colleague's label that has no code to go to in your copy is no longer left out without a word.** The report says how many
  there are and in whose file.
- **After a colleague renamed a code, your label no longer stands in your copy twice,** under the old name and the new,
  and the old one no longer travels back to them. Pairs from before this version stay: ENLENS cannot tell them from a
  label someone chose to keep. The one under the old name is not counted; it waits under *Removed codes*.
- ***Follow* on a colleague's rename takes your labels to the name the code has now,** also when it was renamed again
  while the question waited; they went to a name no code had any more. Where your label had come back to you in a
  colleague's file under the new name, the two become one, with everyone's reviews.
- **While a rename waits for your answer, your colleagues' copies count your labels under the new name,** and your answer
  reaches them through the shared folder too.
- **A review you took back before a rename is now taken back in your colleagues' copies as well.** Before, they kept
  it for good.
- **A copy of a project made from a colleague's file no longer asks you a question that was put to them:** its labels go
  by the codebook that came with them.
- **A merged code that comes back under another name has all its labels again,** also those on passages that had both
  codes.
- **After a swap and a merge, a label no longer ends under a made-up name such as *~k1a2b3*.** It stood there under
  *Removed codes*. After several changes by several people at once it can still happen.
- **A colleague's check that was still choosing its excerpts no longer looks as though it stopped** in your copy. It
  comes in once it is done. One that came in unfinished before says so, and gives way to the finished one. So does a check of your own that your other computer was still making when you copied the project.
- **Your other computer now shows the question about a colleague's rename** when you open your own shared zip there.
- **Following a rename is much faster** in a project with thousands of labels.
- **A check tagged with a code whose name was swapped with another's keeps the right code** when the check and the swap
  come in the same file.

### Not yet done

- A removed code you bring back with *Bring it back* does not come back in the copy of a colleague who had taken the removal. Each
  of you brings it back in your own copy.

## 0.21.0rc4 (December 2026): Stopping checks, coding and shared projects put right

Many faults put right in stopping checks, coding and sharing projects. *Stop* never throws an answer away, a check that
fails says why and can be run again, and which version of a shared check counts no longer depends on whose file came
first. Some counts of codes can go down after this update; the first point below says why. It is a pre-release, for
trying out: the install line and *Update* do not take it. A team that shares a project does best to try it on a copy, or
to have everybody take it.

### Changes that can alter your results

- **Some counts of codes can go down: a code only counts on text that is read.** A code on a passage you left out, on a reference list, or on text a new
  reading found unreadable no longer counts on the Profile, a document's page, the Excel file, the `.qdpx` file or
  Claude's connector, and *earlier wording* no longer counts such a passage. Until now such text was
  counted although no one reads it, so a number you have already seen or reported can be lower now. *Restore* on a block
  you left out brings its codes back with your decisions. Nothing is deleted.
  You can no longer add a code to text that is left out: restore it first.
- **Merging a code into another no longer loses passages.** A passage where only the merged code's keywords counted
  keeps the code after the merge, so counts after a merge can be higher than before this version. Restoring the
  codebook from before the merge gives the earlier view back. The next *Find the codes again* goes by the words of the
  code that is left: add the merged code's words to it to keep such passages.
- **A code you and a colleague both changed stays as you worded it in your own copy until you choose.** Before, one
  exchange each way replaced your wording with theirs, silently. Now each of you keeps your own wording and sees the
  other's waiting in the codebook editor (*Keep mine*, *Keep theirs*), so you may see more of these cards than before.
  *Keep mine* holds when your colleague changes other codes. A wording replaced this way before this version is not put
  back; where your colleague's copy kept it, it waits in the codebook editor under your own name. When you both rename
  the codebook itself, each keeps your own title, and nothing is shown.
- **When colleagues merge codes into each other, every copy ends with the same one code.** So also when one copy had
  settled it first and also for three codes merged in a ring. A codebook that already holds neither code of a merged
  pair is not mended; the labels wait under *Removed codes*, where *Bring it back* is the way.
- **A colleague's wording of a code you removed stops waiting once they removed that code too.** When their own file
  shows the code removed or merged away, it goes from your codebook editor without your answering, and the copies agree. This includes a colleague
  whose own copy let their wording go, because another colleague's earlier merge of the code stood, once their file
  shows they held it. It does not go on a third person's file, on a file of theirs that still holds the wording, or on
  an older file of theirs that you take after a newer one.

### Safer

- **A label of the AI's you agreed with, changed or rejected stays when you reword its code and press *Label them
  again*,** even when the AI no longer gives it. If you then take your decision back (*Undo*), the label goes, as the AI
  no longer gives it.
- ***Find the codes again* keeps every keyword label you agreed with, changed or rejected,** and the same: taken back,
  it goes. A removed code's labels that counted wait under *Removed codes* and come back with *Bring it back*; while they
  wait, its name stays taken. A removed code whose keyword matches never counted is no longer listed, and its name is
  free.
- **After a merge, a label you rejected no longer counts as one you agreed with** because of an agreement you gave
  this version. An agreement left from an earlier version, on a label that is gone, can still attach to a label merged
  into its place.
- **A colleague's decision on a label now brings the label with it** when your copy does not have it, so the same label
  counts in both copies.
- A decision already lost before this version is not put back; it comes back when the same label is made again.
- **Result page: a comment you go on typing while the earlier one is being saved is kept.** The save's answer used to
  put the older saved words back into the box. A comment box you are typing in also keeps its focus when a save
  fails or the page is drawn again, so the next key no longer lands on the excerpt's Agree button and saves an
  agreement you did not choose. When you press Agree (or Not about this, or Take back) with a comment typed in that
  excerpt's box, the comment goes with the judgement and the keyboard goes on from the excerpt's buttons, not from a
  comment box that may be out of sight.
- **Result page: an Agree pressed again with other words while the first is still being saved now sends those words.** It
  used to be taken for a double click, so the second words were not saved with it (only later, when the box lost the
  focus). Pressing Agree again with the same words still sends one save. Words you go on typing in the comment box after
  pressing Agree stay in it, and an older judgement whose save is answered late no longer moves the screen to its excerpt
  after your newer press has been drawn.
- **Result page: two quick saves of your notes can no longer leave the older note kept.** The notes are saved one
  after the other, in the order you typed them, and a note saved just before you leave the page is not sent a second
  time. When you come back to the page while a note saved just before you left is still on its way, what you write
  there is saved after it, so the older note can no longer be the one kept.
- **Which versions of a colleague's check a copy holds no longer depends on the order the files were brought in.** A
  state-machine test of the merge (the nightly hunt) checks this on every run, without the exceptions it needed until
  now.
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

- **Two merges in a row (A into B, then B into C) are undone in any order**: restoring the codebook from before the
  second gives B back with the passages it had from A, restoring from before both gives back A and B with their own,
  and *Bring it back* on A gives A its labels from C.
- Restoring a codebook to before a merge, after the code it was merged into had been renamed (once or more, or swapped
  names with another), or later removed or merged on, gives the merged code its own labels back (they stayed under the
  later name).
- *Bring it back* on a merged code gives it its own labels back, and the person's agreements on them, when the code it
  was merged into had since been renamed and then removed (they stayed under the removed code).
- *Removed codes* says how many labels wait that would count again (it counted every keyword match).
- **Hypotheses: leaving the page just after pressing Check no longer takes you to the check's result later, from
  another page.** The page you had left went on to start the check and follow it, and moved you to its result when it
  ended. A Check pressed a moment before leaving, while the near-duplicates or the count of a list were still being
  looked for, now starts nothing (the words stay in the box for when you return); a check already started goes on and
  is listed under Hypotheses and in the work box.
- **Hypotheses: pressing Check twice on a list that was still being counted no longer checks the list twice.** Check
  stays disabled from the first press until the list is started.
- **Hypotheses: a list typed twice no longer says the app is not answering when its newer count arrived.**
- **Hypotheses: a check that is still running when the page is opened again blocks Check for the same words,
  however long the hypothesis is, also when it was started just before you left.** Check no longer invites the same
  check twice, and the draft is cleared when that check ends.
- **Hypotheses: a check or list started just before you left, whose start the app confirmed only after you came back,
  is followed on your return and no longer offered by Check a second time.** This also holds when you went to another
  project meanwhile, the app confirmed it there, and you started a check there too.
- **Hypotheses: a list that is still running when you come back to the page blocks Check for the same list.** Check
  offered it again, and a second press checked the whole list twice. Nor is a running list sent again when the box,
  changed while a list was being counted or compared, holds that list once more. The app itself now answers a second
  start of the very same check or list in a project (the same words and the same options), while the first still
  runs, with the one already running (also from a second tab); a stopped one does not count.
- **Hypotheses: a list's words stay in the box after the list has been checked.** Leaving and coming back emptied
  the box once the list had finished; a finished check still clears it, as its result opens.
- **Hypotheses: opening the page from a link to a check and going elsewhere before it answers no longer takes you
  to that check's result.**
- **Hypotheses: a page you have left no longer asks for code suggestions or near-duplicates, follows a look before
  checking, or writes your draft when a code is chosen in a dialog that was still open.**
- **Documents: the list no longer turns into “could not be read” when an older read failed after a newer one
  worked, and its marks (theory, working, non-scientific) are not taken from a read that was already out of date.**
- **Documents: a role or non-scientific mark you change while the list is being read again stays as you set it.**
  The older read could put the previous mark back.
- **Documents: a document's AI setting changed while the list was being read again is no longer shown as it was
  before.** A loosened document could look protected until the next reload.
- **Result page: an excerpt no longer says Saving… for good** after two quick judgements when the page could not be
  read again; its comment box saves again. While a second judgement of the same excerpt is still being read back,
  Saving… stays.
- **Result page: after a moment when the app did not answer, a check waiting for Claude Code is looked at again** and
  shows its answers when they come.
- **Result page: a page you have left no longer reads the result again** after a judgement that was saved just before,
  and leaving it with the app down no longer logs an error in the browser's console. A change of strictness that
  could not be read back no longer leaves the page ready to jump to an excerpt at the next redraw.
- **Settings: two quick changes of one setting are saved in the order you made them.**
- **Settings › Basics: a change that could not be saved puts the control back to the value kept** (the strictness
  slider, the two counts and the two switches), and so do the notification choice, the text recognition switch, the
  auditor and meaning-search switches, the model-per-task switch, the second sorting switch, the number of themes,
  the Claude plan and the update channel. A strictness chosen while an earlier one was failing is saved, not dropped.
  Words you are typing in the scanned-document languages box are not wiped when an earlier save of it fails.
- **Settings: a change saved after you left Settings and came back now shows on the page,** also when you changed
  something else in between, and a slider you are holding is not moved. An older answer of the app, arriving after a
  save, no longer puts the old settings back, and what another window changed meanwhile is kept. This now also holds
  for a strictness picked just before you left and saved after you came back, and a strictness you pick after coming
  back is no longer replaced by the one you picked before leaving.
- **Settings and the run panels: a speed or thought you picked again after coming back goes back to the right value when
  its save fails.** The choice shows what the app keeps (for example Slower), not the older Normal.
- **The page you are on no longer draws the old project after you switch project** when a finished job asked the app
  for its state at the same moment.
- **Result page: "New answers came in while you were writing. Show them" no longer stays on screen after you stop
  typing** when a save's answer was drawn in the meantime. Pressing it also drew an older answer over your latest
  judgement.
- **Result page: a comment you leave while an earlier save of the same excerpt is still on its way is now saved** when
  that save answers, if you stay on the page until then. Before, the words stayed in the box but were never sent unless
  you went back into it and left it again; leaving the page lost them. A judgement you press meanwhile is not taken back.
- **Result page: after you press Agree with the mouse, the cursor no longer stays in the comment box of the card you
  just judged** when a comment you had left on another card was sent just afterwards. Before, the next words you typed
  went into that comment, and the screen kept the place of the card you had left earlier.
- **Result page: "New answers came in while you were writing. Show them" no longer stays on screen when the only thing
  that differed was a note you had not yet saved.** Once the note was saved and nothing else was new, the bar stayed
  with nothing behind it, and pressing it drew the same page again.
- **The `.qdpx` numbers the parts of a split hypothesis as the result page does.** In NVivo, ATLAS.ti and MAXQDA the
  coded excerpts of a hypothesis checked in two parts said "Part 2 of 2" and "Part 3 of 2"; they now say "Part 1 of 2"
  and "Part 2 of 2", as the result page, the CSV and the Excel file do. Nothing else in the file changes.
- **A document added in the same second as a check is now listed as added since it.** The result page's "documents
  added since" card and its *Read it* button, the *Results* list tag and the Excel Summary's "Documents added since the
  check" left it out, and *Read new documents* said there were none; a document that came in while *Read it* was
  running was lost the same way. The documents you added before the check, in that same second, are still not counted.
  Checks made before this version keep the old rule.
- **A document added just after removing the newest one is now listed as added since a check.** If you removed the
  newest document and added another in the same second as a check, the new one took the removed one's place in the
  count and was left out of the "documents added since" card, the *Read it* button and the *Results* list. Documents now
  keep a count of their own that only goes up, in each copy, also across a copy made from a zip.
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
- **Under *Mostly local*, a check the app follows no longer waits at its search words.** That step was left out of what
  the local model reads for the check (it was counted only when every check was looked at together), and Claude Code
  leaves it to the local model, so nobody read it until the local model was started from the queue page. The local model
  now reads it first, as it does the check's other steps.
- **`enlens refresh second --model …` no longer changes the model a check's second opinions were made for.** A second
  opinion is about its own model, as the audits of a VCA check are; the command put the new model on a hypothesis
  check's second opinions, so the next *Second opinion* asked that model instead of the one chosen for it. They are now
  queued again under the new prompt and keep their model.
- **A colleague's version of a check is kept once in a third person's copy.** A copy no longer holds the same version
  twice (the check and a *sync clash* copy that says the same), an older version beside the newer one, or a copy of a
  copy. A version a colleague has replaced is dropped when their newer one is brought in, in whichever order the
  files come. Such copies already in a project go when their colleague's next file is brought in. Your own check is
  never replaced; a colleague's version of it still comes in beside it.
- **An older file brought in after a newer one no longer puts the older version back, and reports no sync clash.**
  This holds also for a file in between the first and the last.
- **A sync-clash copy you removed stays removed, whatever file carries its version, until your colleague changes it
  again.**
- **Which version of a check or a set of themes is the check no longer depends on whose file came first.** It is its
  maker's version, or your own once you changed it, and a colleague's version of someone else's check waits beside it
  (*sync clash*). Before, a colleague's version could take the place of the maker's in a third person's copy. Where a
  colleague's version came first, it stands in until the maker's comes; that one then becomes the check, and the
  colleague's waits beside it with its excerpts, judgements and answers. What you judged there is on both. When more than
  three change place, the report counts them in one line.
- **Every version of a check or a set of themes says whose it is**, also when it came through someone else's file.
  Before, a version you passed on unchanged could arrive as yours. It stays its author's when a codebook renames the code a
  check is tagged with, and in a zip of a project whose shared folder leaves the check's document out. A waiting version you
  changed is named as yours in your own copy too, and one that came without a word on whose it is gets its author's name with
  the first file that says it.
- **What the maker of a check makes of a version that waits beside it no longer takes the check's place in a colleague's
  copy.** It waits there too: the check is what its maker has as the check.
- **A version no longer stays away from you because a colleague, or the check's maker, removed their copy of it.** Nor does
  what someone makes of it later.
- **A file no longer stops a merge when a task in it has instructions that name no excerpts.**
- **Bringing in a file, and sending one, is several times faster in a project with thousands of checks.** The time grew with
  the square of their number.
- **Of the versions kept beside a check, one goes only when another was built on it, or when its author sent their next
  one.** A colleague's version built on a third colleague's takes its place; one that was not comes in beside it, each
  under its own name.
- **A newer version that came while a check was still running in your copy takes its place with the next round or file
  after it is done**, whoever's that is. Before, it waited until its author sent it again.
- **The report of what came in no longer says "1 judgement came in" every time a file with a judgement its author took
  back is brought in again.** Nothing changed in the copy; only the count was wrong.
- **A colleague's changed or taken-back judgement now reaches every version of the check in your copy.** Where you
  kept their version of a check beside yours (*sync clash*), a judgement they later changed or took back changed only on
  their version, and yours kept the old one (or showed none until their older file came). Their latest judgement of an
  excerpt now counts on every version that has it, in whichever order their files come, and the report says when a
  file brought one onto another version; yours (and those of your other account, where the owner marked it as you)
  still count over theirs and stay on the version you judged.
- **A document that is new to your copy comes with the title read from its file (or its work's), not with a title a
  colleague gave it.** A new title stays in the copy of whoever made it, as the manual says; a third copy's title no
  longer depends on whose file came first. A title that already travelled is left; the document's page offers *Use the
  title it had before*.
- **A title you give a document stays in your copy, whenever you rename it.** Through a shared folder a colleague no
  longer got it as the document's title (hunt-phase-2-sync-later-changes.md), but your copy still wrote it into what
  it put in the folder or a storage space, and into the other routes below. What leaves your copy now names such a
  document by the title it would have without your rename (its work's in the bibliography, else the one read from its
  file): the document itself, proposals to the owner and the note of its removal, in the shared folder, in a zip of what
  you shared and in a copy a colleague makes of your whole project. The research log's entries about a document, and a
  codebook made from theory documents (its groups, the places of its examples and the description of a code drafted
  from a theory document), name the document by its id: what is stored holds the title it has outside your copy, and
  each copy shows the title the document has in it, so you see yours and a colleague sees theirs. The note of the
  rename stays in your copy, and a colleague's copy of your project does not keep it. What you make and send yourself
  (the log as Markdown or Excel, a codebook downloaded as CSV, the REFI-QDA and check exports) carries your own titles.
  The first time a project is opened with this version, entries, codebook files and the versions a codebook kept (what
  Restore brings back) written before it that quote a title you gave are tidied in the same way, silently, and look as
  they did (a file that cannot be read is left as it is, and so is a group or place in one that is not what ENLENS
  writes, the rest of the file being tidied); a whole copy of a project that an older version of a
  colleague's made is read the same way. A colleague's entry that reached you with their title in it is replaced when
  their own file brings it again, corrected, if nothing else in it changed. A title that reached a colleague's copy
  before this version in the shared folder, or in a zip of what was shared, stays there: nothing in that file says which
  title it was.
  Your own words (notes, your own log entries) and the excerpts a check showed go as they are.
- **A folder that another program has open is no longer linked as an ordinary project when a newer ENLENS saved it.**
  Linking an existing folder first checks that no newer ENLENS saved it. When the folder's database was held by another
  program for the whole of that check, the check was passed over without a word: if the program let go just afterwards,
  the folder was linked and cleaned (while it held on, linking said the database was damaged). It now stops, says that
  another program may be using the project, changes nothing, and links once the other program has let go.

- **When the owner raises how much of a document Claude may read, the other copies are offered it.** Before, the
  colleagues' old, smaller cap came back into the owner's copy with their next file, and nobody was told of the raise. Now
  each copy asks (*Allow here* / *Keep it stricter here*), as for who may read a document with AI. A smaller cap still holds
  in every copy at once.
- **A code you removed no longer comes back when the colleague who had changed it sends their file.**
- **A code you removed stays removed when a colleague's merge of it is undone:** before, it came back or not
  depending on which colleague's file you took first.
- **A codebook you change right after it came in is merged rightly in your colleague's copy:** no sync clash for a
  code only you changed, and a code you removed is removed there.
- **A codebook brought up to date with a colleague's version keeps the version it had in *History*.**
- **A colleague's merge of a reworded code is no longer undone by a third person's file:** before, the merge was
  undone in that colleague's copy, and the Codebooks page offered the old wording again as a version to keep or take.
- **A link between two terms that you change, say from *the same* to *related*, now changes in your colleagues' copies
  too.** Before, they kept the first one.
- **A work and a document that you linked and later marked as different, or the other way round, now reach your
  colleagues as you last decided.**
- **A code you put on a passage again with another relevance, direction or quote now replaces the earlier one in your
  colleagues' copies.**
- **An older file of a colleague no longer puts their earlier name back.**
- **A codebook's new title now reaches your colleagues also when nothing else in the codebook changed.** The same goes
  for what its codes are called and whether they have a direction.
- **Through a shared folder, a title you gave a document yourself no longer reaches a colleague as the document's
  title.**
- **An older file of a colleague no longer adds their earlier judgement to your version of a check** when their own
  version stands beside it.
- **A code a colleague added stands in your list where it stands in theirs,** and two copies that merged each other's
  codebooks no longer report the codebook as updated when only the order differed. An older file no longer shows an
  earlier wording of a code in place of the newer one that waits for your decision.
- **An older file of a colleague, taken after their newest, no longer brings an earlier version of a result in as a
  second sync clash, nor brings back a version you removed.**
- **A code you put on a passage, a link you made between two terms and your decision on a work and a document are
  never replaced by a colleague's file.** What your copy took from a colleague's file follows that same colleague's
  later change, whatever the two computers' clocks say, also after the code is renamed or the work gets a new key.
  Two limits, which also bound the first three entries above: what reached you through a third person's file follows
  that third person, not whoever made it (a link between two terms follows its owner as well); and what your copy
  took before this version follows no one.
- **A time that is not text in a colleague's file no longer stops a merge,** nor your own next change of that label,
  link or decision.
- **Bringing a colleague's check up to date no longer empties one of its tasks in your copy.** When the check had
  handed the AI a passage from a document kept out of the shared folder, and that task's instructions were stored as
  plain text (older or hand-made tasks), the folder carried them as nothing, and your copy's own instructions for the
  task were replaced by nothing. They now stay as they were.
- **A colleague's file no longer stops the merge when an add-on's table holds the same unique value as yours.** Before,
  when a table of an add-on had a column that must be unique (and no key of its own) and a colleague's row carried a
  value your copy already held with something else beside it, the merge stopped with an error and none of that file
  came in. Your own row stays as it is, and the rest of the file comes in.
- **Repeatable results no longer offers a test that asks nothing on Claude Code, Codex or Antigravity.** These tools
  take no seed and no temperature, so the button answered at once with the same box each time, which looked like
  nothing happened, and on Antigravity it named Claude Code and "sonnet". Settings › Technical › Repeatable results
  now says plainly that their answers are not guaranteed to repeat, names the tool, and points to Test a model before
  trusting it, which does send tasks to them. Does not change results.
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
- **The update check no longer runs into GitHub's hourly limit on the Early channel.** With *Early* chosen, ENLENS
  asked GitHub's API for release candidates every two minutes, and GitHub answers only 60 such questions an hour
  from one internet connection: two computers at home were enough to use them up, and Settings said *Could not look
  for updates … rate limit exceeded. Are you online?* Now ENLENS looks for release candidates only when you press
  *Check for updates*; its own look every two minutes finds new stable versions, through GitHub's release page,
  which the limit does not count. A candidate you found stays offered.
- **A failed update check says what went wrong.** GitHub's hourly limit now reads as that, with the time to check
  again; a problem on GitHub's side says so; only a missing connection asks whether you are online.

### Tests

- A fourth state machine for a mixed run (the queue, the app's own backend, a local model, the person, over documents
  that carry who may read them with AI) checks that nothing restricted leaves, that the queue's books balance and that
  the same work by another route gives the same results; each fault above is a plain test in
  `tests/test_hunt2_queue.py`.

### Not yet done

- After a colleague renames a code, a label can still stand under the old name beside the new one.
- When the maker of a check still uses 0.21.0rc3 or earlier and colleagues use this version, the maker can get one
  version of the check twice. Nothing is lost, and one of the two can be deleted.
- Tried by tests with stand-ins for the AI and for a colleague's computer, not yet by a team on a real shared project.

## 0.21.0rc3 (November 2026): Two columns read in order (reader 8)

Reader 8 reads two columns in order where their lines do not line up, such as a thesis printed with two book pages
side by side on one PDF page: earlier readers mixed the two columns line by line. Only PDFs with such pages read
otherwise, and documents already in a project keep their reading until you move them to the new reader. The Settings
line about the network and some outdated wording on the pages are put right too. It is a pre-release: the install line
and *Update* do not take it.

### Changes that can alter your results

- **Reader 8: two columns whose lines do not line up are read one after the other.** Where the lines of one column
  stand between those of the other, as on a book's two facing pages printed side by side on one PDF page (many
  theses are made this way), the reader found no gap between the columns and read straight across both, so a
  paragraph came out as the two columns' lines mixed one by one. Reader 8 reads one column, then the other. It
  changes PDFs only, and only such pages: in a 102-page thesis, 6 pages read otherwise, all of them now in order.
  Documents already in a project keep their reading until you move them (*Read with the new reader*: PDFs read by
  reader 7 are offered it, and the preview shows which pages change). Can change results, for PDFs you move to it.

### Fixed

- **Settings › This installation says truthfully what goes online.** The Network line still said "This computer only ·
  nothing is loaded from the internet", which stopped being true long ago. It now says who can open the app (only
  this computer, unless it was started with `--host`) and lists what ENLENS reaches over the internet: GitHub for
  updates, the cloud AI you choose (left out under local-only), your team storage space (Backblaze B2, Cloudflare R2,
  WebDAV), Crossref when you look up retractions, and ollama.com or Anthropic's installer when you press their
  buttons. Does not change results.
- **Outdated words on the pages, put right.** The sidebar no longer says your documents never leave this computer
  when the model runs on another one. Notes, the list of what was sent, the *Only a local AI* level and the two-part
  run now speak of the cloud, not only of Claude or Anthropic. "Profile" is called Codes everywhere, and a few other
  stale lines (Backblaze in the EU, nothing stored, when the local model starts) say what the app does now. Does not
  change results.

### Not yet done

- Reader 8 was tried on 108 PDFs on one Mac (a thesis and journal papers); every page it changed reads in order now,
  but a page whose columns' lines overlap in other ways (three columns of other widths, a figure beside the text) may
  still be read across.
- Two faults seen in the same thesis are left for later: a heading set in a font without a map of its characters reads
  as "soci(cid:73)(cid:84)", and one journal article did not finish reading in 15 minutes (with reader 7 too).

## 0.21.0rc2 (November 2026): The bug hunt: about 400 fixes and Reader 7

This release candidate is the result of a bug hunt with no new features: about 400 faults are fixed, each with a test
that failed first, and the test suite grew from 3,400 to 4,700 tests on Windows, macOS and Linux. The most important
fixes keep documents marked *Only a local AI* or *No AI* away from cloud AIs and proxies, stop a team member from
doing what only the owner may, and stop work being lost when a save fails or a move is cut off. Reader 7 reads Word
text boxes, interview turns and one-line paragraphs properly, so most projects will offer to move their documents to
it; moving can change results for those documents. Several fixes below can change results too: read *Changes that
can alter your results* first. It is a pre-release: the install line and *Update* do not take it.

### Changes that can alter your results

- **The codebook you choose on the Codes page is the one the AI uses.** *Let the AI read the passages* kept the first
  codebook after you chose another, so Start labelled the passages with the earlier one. If you switched codebooks
  on that page and then started the AI, look at which codebook those labels went to. Changing the codebook while the
  AI is labelling no longer hides the run either.
- **A second change of strictness is no longer lost.** Two quick changes (two presses of an arrow key on the slider,
  or *Back to normal* during a save) stored the first value while the slider showed the second. Results were then
  counted at the stored value. Look at Settings → Basics once to see that it shows the strictness you mean.
- **The validation report never counts a passage without an answer as a right code decision.** A passage the model
  left unanswered was read as "no code", so it was right for every code the gold set does not give it, as an
  unfinished check never is. Its decisions now count as "no answer"; a model that fails passages scores lower, and
  repeatability no longer counts an unanswered passage as agreeing with an empty one.
- **An acceptance theme sheet written before the model answered is not scored.** A `g6_theme_names_<model>.csv`
  written by an earlier version before the model had named its themes holds the reference project's own names; your
  "fitting" for those was scored as the model's. Only rows holding the model's own name count, and `acceptance score`
  says when a sheet holds other names (move it away and score again: it is written anew).
- **Judgements of checks removed by an earlier version stop counting in "how often you agreed".** Removing a check
  used to leave every person's judgements of its excerpts behind; the agreement with a colleague still counted
  them. When a project opens, judgements of checks that no longer exist are now removed. Can change the agreement
  figures.
- **A judgement lost by pressing *Judge it myself* twice comes back.** An earlier version wrote the excerpt again
  without your judgement, though ENLENS still had it. When a project opens, such an excerpt gets its judgement back,
  and it counts in the answer again. Can change results.
- **The excerpts of a round whose AI answers failed can be judged.** The result says that such an excerpt counts
  once you judge it yourself, and that the excerpts the local model could not read can be judged by you, but saving
  the judgement was refused. It is saved now, and counts. Can change results, once you judge them.
- **A document added since a check is read for every part.** When *Read it* failed for one part of a hypothesis
  while you judged an excerpt of another part, that part's reading was kept, and the document then no longer counted
  as added since: the part whose reading failed never got it. It now stays listed until every part that searched
  before it was added has read it. The same holds when *Read more excerpts* on one part read a new document: *Read
  it* still reads it for the others.
- **Merging two codes keeps your own decision on a passage.** Where a passage had both codes and you had accepted the
  code you merged away but rejected the other (or the other was a keyword label the AI had read past), the merge left
  the passage with no code at all. Your acceptance now goes with the merge, so the passage keeps the code it merged
  into; the research log entry of the change says how many passages, and restoring the codebook from before the merge
  takes it back. This holds in every project that uses a codebook kept with all projects, when it is opened, and in a
  colleague's copy that follows your merge.
- **Two people who merge the same two codes into each other no longer lose both.** One merged A into B, the other B
  into A: after exchanging their work, both copies held neither code and every label waited under *Removed codes*. The
  earlier merge now stands and the later one is undone, the same in every copy, and the research log says so.
- **"Earlier wording" no longer depends on the clock.** A code reworded in the same second a label task was asked
  was not marked as labelled with its earlier wording, so *Label them again* could not reach the passage. Tasks asked
  from now on remember which wordings they showed.
- **Accepting a proposed relation between two terms accepts that relation only.** When the glossary was made again
  and the sentences now stated another relation for the pair (new documents), your acceptance confirmed the new one,
  which you never saw. It is proposed again instead.
- **Groups whose names differ only in capitals stay two groups.** A save could fold "water" into "Water" and move its
  codes without a word. Only a name whose accents are written another way (the same on screen) is one group.
- **A decision about a work in the bibliography follows only that work.** When the bibliography is brought in again
  from another source (a BibTeX file in place of Zotero, say), a work whose key changed keeps what you confirmed or
  rejected about it, found by its title and year. Two works of the same title and year (the annual reports of two
  bodies) both took the decisions of either, so a document could be confirmed as the other body's report. The first
  author's name now counts too, and a decision that still names more than one work is not carried over: that work is
  matched again for you to decide.
- **Retractions looked up by title no longer stumble on a reply.** A reply or comment titled after the work ("Reply
  to: …", "Comment on …") by the same authors counted as the work itself for long titles, so the work had two matches
  and was looked up by neither. Such a record is no longer taken for the work.
- **Adding documents from a Claude chat or the command line asks who may read them with AI.** The app asks when you
  add documents, with nothing preselected; the connector (`create_project`, `add_sources`) and `enlens ingest` took
  *Claude may read it* when nobody said. Now, until a project's default is chosen, they add nothing without an answer
  and say how to give one: Claude asks you and passes `ai_access` (cloud, local or none), and `enlens ingest` takes
  `--ai-access cloud|local|none`. This holds for every project whose default was never chosen, which includes every
  project made with `enlens ingest` or the connector so far: scripts that add documents to one need `--ai-access`
  now. On a project without documents, the first answer becomes its default; on one whose earlier documents follow a
  default nobody chose, the answer is only the new documents' own, the earlier ones stay as they were, and you are
  told how many there are, so you can choose the default in the app. Once a default is chosen, it applies.
- **Claude cannot open documents wider than you chose.** Through the connector, a setting looser than the project's
  default (*Claude may read it* where you chose *Only a local AI* or *No AI*) is refused in words; the same or a
  stricter one is taken. You can still open a document or the project wider yourself, in the Documents page (or with
  `enlens ingest --ai-access`). Linking a folder made with the command line (`use_folder_as_project`) asks who may
  read its documents first.
- **A sentence you mark is kept where you marked it.** On a result page, a sentence (or words) you selected to quote
  that stands more than once in the excerpt was saved at its first place, which could be another sentence of the
  excerpt. The page now sends where you selected it, and the sentence is kept there; the same holds for a sentence
  picked from the list. Can change results only where such words stand twice in one excerpt.
- **A label on words selected partly inside a word lands where you selected.** Selecting "art of repair" out of
  "start of repair" and choosing *Label it with a code* placed the label on "art of repair" standing whole elsewhere
  in the passage. It now goes on the words you selected, widened to whole words ("start of repair"), as such a
  selection always is.
- **Reader 7 also reads a text file saved as UTF-16 without its mark.** Such a file (rare: Windows writes the mark)
  was read with an empty character between every two letters, so none of its words could be searched or quoted.
  Reader 7 reads it as UTF-16. Documents already in a project keep their reading until you choose *Read with the new
  reader*.
- ***Read with the new reader* keeps the blocks you left out.** *Leave out*, *Restore*, *Text starts here* and *Text
  ends here* are kept by the block's words. When the new reader cut the text into other blocks (reader 7 reads each
  short line of a text file as a block of its own, and a Word text box as a paragraph of its own), no block had those
  words, and the text you had left out counted again in searches, codes, themes and checks, without a word. Your
  choice now holds for the new blocks that hold the old block's text; one that cannot be found again is listed in the
  preview with the results that have no place. Can change results, for documents you move from now on.
- **A model you chose for checks steps up only to a stronger one.** With Fable chosen for checks (or Opus, with *Let
  the auditor use Fable* off), *Ask a stronger model* and an unsure answer read the check again on Opus, a weaker
  model or the same one, and recorded that reading as the stronger model's. Fable now has no stronger model, nor has
  Opus while the Fable switch is off: the result page says so, and nothing is read again. If you chose Fable or Opus
  for checks, a result marked as read again by a stronger model may rest on Opus's reading.
- **An acceptance run scores only what the model under test answered.** `enlens acceptance score` scored the
  reference project's own AI labels, links, theme names and chains wherever the model had not answered (not run yet,
  failed or rejected), so a model that answered nothing got the reference's score and could pass, and `--apply` could
  make it a default. A run with nothing answered now has no score and never passes. Score your acceptance runs
  again if you used them to choose models.
- **The validation report's repeatability leaves out a check or a passage unanswered in both passes**, as the
  acceptance runs do, and says how many it left out. Two failures counted as the same answer twice, so a model that
  failed looked more repeatable.
- **A judgement you made by hand survives changing your mind twice.** After *Judge it myself*, a judgement, *Let the
  local model read them* and *Judge it myself* again, the excerpt lost your judgement and no longer counted in the
  answer. It now keeps it. If you went back and forth like this before, look at those excerpts once and judge again
  any that shows no judgement of yours. Can change results.
- **Documents added since a check whose reading did not work can be read again.** When the AI's answers for them
  could not be used (three tries), *Read it* marked them as looked at: they left the card, the answer did not say it
  was incomplete, and they could never be read for that check. Now nothing of such a reading is kept, the page says
  that the reading did not work, and the documents stay listed for *Read it* again. *Read these* (documents with the
  search words never read) does the same. Can change results, once the documents are read.
- **A removed check no longer counts in "how often you agreed".** Removing a check (or every document) left every
  person's judgements of its excerpts behind, and the agreement with a colleague still counted them. Can change the
  agreement figures; judgements of checks removed before this version still count there.
- **A new codebook no longer takes over the work of a removed one of the same name.** Removing a codebook keeps its
  labels, the passages the AI read for it and its earlier versions under its name, so it can be brought back from
  History. A new codebook made under that name counted the old labels, listed them under *Removed codes* (which then
  blocked those code names), skipped every passage the old one's AI had read, and showed the old versions as its own.
  Now the name is refused while that work remains, with a sentence saying to restore the codebook from History or to
  choose another name. This holds for every way of making a codebook (fresh, copy, CSV, .qdc, themes, theory), for
  one kept with all projects (another project's removed codebook of the name counts too, and the message names that
  project; a project's own codebook still in use there does not), and for a colleague's
  codebook that arrives under such a name: it comes in beside yours, marked as their version. A codebook made before
  this version under a removed one's name keeps what it took over. Can change results.
- **An answer to a label task that waited while you changed the codebook is no longer lost.** The AI answers with the
  code names its task showed; after a rename the answer was refused three times and the passage was never labelled,
  after a merge likewise, and after removing a code the whole answer (the passage's other codes too) was refused.
  Now the label lands on the renamed code, on the code it was merged into, or under *Removed codes*. Tasks that failed
  this way before, or while their codebook was removed, are asked again by the next labelling run. A task knows which
  changes it already showed, so a change made in the same second, or a colleague's dated by a clock that is off, never
  sends a label to the wrong code; for a task made before this version, an answer that could mean two codes is
  refused, as before. Can change results.
- **A label task asked before a code was reworded counts as labelled with the earlier wording.** The code shows
  *earlier wording* and *Label them again* reaches those passages too.
- **Label them again reads every passage it names.** After a run that read every passage, a passage the AI labelled
  without a keyword candidate was not read again (its task was taken back all the same), and the AI was not shown the
  reworded code. Now it is read, with the code's new wording among its candidates, and the message after the run says
  how many passages were really read. Can change results.
- **Try it leaves out theory documents, as the keyword pass and the labels do.** Its counts, examples and shares now
  match what the Profile shows; working documents stay in.
- **Making the keyword pass again leaves out a document marked as theory since.** The earlier pass's candidates in it
  stayed and counted on the Profile page. A candidate you accepted or changed stays.
- **A rename made in another project reaches every page of this one at once.** For a codebook kept with all projects,
  Search by code, the concept map, the themes' code grid and the reading view found none of a renamed code's labels
  until the Profile or Codebooks page had been opened. Labels now follow when the project is opened in the app, by the
  connector or by the command line.
- **A project's settings survive a crash while one of them is saved.** The project's settings file (`config.json`)
  was written in place, so if the app was quit, the computer went off or the disk was full during a save (who may
  read new documents with AI, the banner, a shared folder, a project brought in), the file could be left empty. The
  next save then kept only its own change: the project's strictness, AI default, models and shared folder went back
  to ENLENS's defaults, which can change results. The file is now written whole or not at all. A settings file that
  cannot be read is no longer written over: ENLENS says so in words, and you can put back a copy from a backup or
  move the file out of the project folder to start from ENLENS's own settings.
- **Opening a project from an earlier version finishes its one-time update even when the first opening was cut
  off.** If ENLENS was quit or the computer stopped while it first opened a project from before 0.18 that you had
  exchanged with a colleague, the project counted as never sent from then on: every check, note and codebook was
  private, and the colleague got none of them. A project from before 0.11 likewise lost its record of what Claude
  had read before (the AI log, and the share of a document Claude may read). The next opening now does the update.
  A project already caught this way cannot be told apart from one that was never exchanged: if your colleague stopped
  getting your work after you updated to 0.18, share those items again (*Shared with your team* under a check's or
  codebook's title, *Share* in a note's card).
- **A check made in a Claude chat is reported at your Strictness.** The connector (`get_check`, `submit_grades`,
  `list_checks`) counted a judgement from 60%, the value in the project's own file, while the app used the Strictness
  you set in Settings. With Strictness at 80% and a grade 70% sure, the app showed *Only uncertain evidence* and Claude
  told you the claim was supported. The connector now reads your Strictness at every call, as the app does, and says
  which value it used (`confidence_threshold`). Can change results: the status Claude reports for a check, when your
  Strictness is not 60% (or a project came from a colleague with another value in its file).
- **The command line counts at your Strictness too.** `enlens check`, `batch`, `history` and `annotate` used the
  project file's value; they now use the Strictness of Settings (`--threshold` still sets another), and the first
  three print the value used. The SDG pack's pipeline (`report`, `evaluate`) keeps the project file's value, as its
  manual says. Can change results: the statuses these commands print.
- **A review relayed in a colleague's name no longer overrules that colleague's own review.** When Carol's file
  carried a later review "by Anna" of a label, it counted over the review Anna sent herself, and Anna's own files
  never ended it. Now a relayed review does not come in beside the author's own, and the author's own file ends one
  that came first. Can change which labels count, where a review came only through a third person.
- **A colleague who removed their copy of your check no longer keeps it from others.** When Carol removed her copy
  of Anna's shared check (or set of themes, note or research-log entry) before Ben had it, Ben never got Anna's own
  either. Now only its author's removal keeps it out. Ben gets the work at Anna's next file.
- **Marking a sentence never makes a colleague's judgement yours.** In a shared project, where a colleague's
  judgement counts in your copy and you have not judged the excerpt, choosing a sentence to quote saved it with the
  colleague's verdict as your own judgement, which you never chose; from then on theirs no longer counted for you. The
  sentence now waits on the card until you choose your own judgement, and the card says whose judgement counts until
  then. The same card no longer offers *Take back* for a judgement that is not yours, no longer starts the comment
  field (or the hint of *Read this again…*) from the colleague's comment, and lets you choose the colleague's verdict
  as your own. Can change results, where a sentence was marked this way before: look at those excerpts once.
- **A label you give to selected words lands on those words.** Where the same words stand twice in a passage and you
  selected the second place, *Label it with a code* put the label on the first: the reading view marked the wrong
  words, and the REFI-QDA export (.qdpx) coded them there. The label now goes where you selected. It counts for the
  same passage and code as before, so the counts do not change; labels given this way before keep their place, so
  look again at any you gave to words that occur twice in their passage.
- **Reader 7 reads text files, Word files and web pages more faithfully: an interview's repeated question, short
  paragraphs one per line, Word text boxes and Latin-2 text.** In an interview typed with a blank line between turns
  (or a Word file or web page whose paragraphs are one line each), a question the interviewer asked now and then was
  taken for a running head and left out of searches, codes, themes and checks; it now stays. A text file of short
  paragraphs, one per line (survey answers or notes saved by Word as plain text), was read as one paragraph, so every
  quote in it was cited as paragraph 1; each line is now a paragraph. A Word file's text box was read twice (Word
  keeps the box and an older copy of it), glued to the last word of the paragraph that holds it, so searches and code
  counts found its words twice; it is now read once, as a paragraph of its own after that paragraph. A Polish, Czech or
  Slovak text file or web page saved as ISO-8859-2 lost its ą, ś, ź, š and ž (they came out as ±, ¶, Ľ and the like)
  without a word; it now keeps them. PDFs read as before. **Can change results, for documents you move to it**: a
  Word file with a text box counts that box's words once instead of twice, a transcript keeps its repeated question,
  and quotes in a file of short lines are cited by their own paragraph. New documents are read by reader 7; text
  files, Word files and web pages already in a project keep their reading until you choose *Read with the new reader*
  (the preview says whether anything changes). In text copied out of a PDF whose every paragraph is one line, a
  running head that never falls in the middle of a sentence can now stay in the text, and so can a header line
  repeated in an interview typed with a blank line between turns.

### Safer

- **A file brought in by hand can no longer change your own notes or research-log entries by naming your other
  account as its sender.** Only your private sync between your own accounts may do that.
- **A colleague's file can no longer reach files outside the project.** A share mark for a codebook that held a path
  in place of the codebook's name could delete `.csv` and `.json` files elsewhere on your computer when you brought
  the file in (as a zip, through a shared folder or a storage space), and a label naming a codebook by a path could
  put a file from outside the codebook folder into a zip you send. Such keys are now ignored everywhere. Found by
  CodeQL's path rule and a reading of the code around it.
- **A codebook's name cannot end in a line break** (the name rule let one through).
- **A Word file with a document type declaration is refused.** Such a file of a few hundred bytes could grow to
  gigabytes of text while it was read. Word never writes one, so your documents read as before.
- **Codex or Antigravity installed with npm on Windows gets the helper's instructions whole.** npm installs them as
  `.cmd` files, which Windows runs through its command line: it cut the instructions at the first line break, and a
  project named with `&` could run a command. ENLENS now starts the program the `.cmd` file starts (a real `node.exe`,
  never a `node.cmd` a version manager put first); a command file of another kind is refused at *Start*, with a line
  saying to use the maker's installer. Where both are on the computer, the maker's program is used.
- **The Antigravity sign-in line works pasted into PowerShell.** It set the home folder inside double quotes, which
  PowerShell fills in before the line runs, so Antigravity signed in under your own home folder instead of ENLENS's.
  The line now carries its commands encoded, so it reads the same in PowerShell and in the Command Prompt, whatever
  your folders are called.
- **A copy made for an acceptance run or a model test leaves the team's settings behind.** It carried the project's
  shared folder and storage space, so a round run in it would have acted in the team's place.
- **Quit ends a Codex sign-in still waiting for the browser.** It went on running after ENLENS had closed.
- **A codebook removed while its label tasks wait takes them back.** The AI answered them, each answer was refused
  three times, and the work was wasted. The removal takes back the tasks still waiting, in every project for a
  codebook kept with all projects (each project's research log says how many; a project with none is not touched);
  after bringing the codebook back, a labelling run asks them again.
- **Opening a project never waits behind a sync round** to follow a codebook's renames and merges: the labels follow
  at the next opening. It could wait up to a minute, and every page of the project with it.
- **Keeping a codebook with all your projects checks its name first.** If another project keeps a removed codebook's
  labels or versions under that name, the move is refused, as making a new codebook of that name already was:
  otherwise it took that work over there.
- **A removal through the API is a removal like the editor's.** `DELETE /api/projects/<project>/frameworks/<name>`
  deleted a codebook with no version kept and no research log entry. It now keeps both, so it can be brought back.
- **A project saved by a newer ENLENS is not opened.** An older ENLENS opened a project a newer one had changed (a
  folder you share, or going back from an early version) and wrote to it. From now on a project says which ENLENS it
  needs; one that needs a newer version is shown on the Projects page as *cannot be opened*, with what to do (update
  ENLENS), and nothing in it is changed. Projects made so far open as before.
- **A project's settings are changed by one program at a time.** The app, Claude Code's connection to ENLENS and the
  command line could each change a project's settings at the same moment, and one change was then lost. They now
  take turns.
- **A codebook uploaded again is written whole**, as its other files are: a save cut off by a crash or a full disk
  could leave the codebook empty and unreadable. A colleague's version of a codebook whose details file arrived
  damaged is kept as it came rather than written over.
- **A broken add-on no longer stops every project from opening.** An add-on whose tables could not be set up (a
  mistake in its `SCHEMA`, `INDEXES` or `MIGRATIONS`) made every project fail to open, with a database error that did
  not name the add-on. That add-on is now left out of the project where it failed (what it set up there is taken
  back): the project opens, the add-on's pages there say in words that it is left out, its other projects are not
  affected, and the failure is part of what the app's page reads (`addon_problems`), with the add-on, the project and
  why. An add-on whose SQL manages its own transaction (`BEGIN`, `COMMIT`, `VACUUM`, `PRAGMA journal_mode`) is
  refused, naming the statement: such statements ran before and now cannot.
- **Claude Code installed with npm gets the plugin folder whole on Windows.** Windows runs npm's `claude.cmd` through
  cmd.exe, which read a data folder such as `D:\R&D\enlens` as two commands at the `&`, and a folder name holding
  `%PATH%` as that variable. Every part of the line is now quoted for cmd.exe, for *Set up Claude*, the plugin's repair
  and *Start Claude Code*.
- **The install line works for a Windows user name with brackets.** With a user folder such as `C:\Users\Anna [Lab]`
  (so the temporary folder too), the install stopped at "Cannot find path": PowerShell read the brackets as a pattern.
  Every path in the install script is now taken as written.
- **The icon does not start a second ENLENS beside a busy or starting one.** When the running ENLENS was too busy to
  answer in a second and a half, or was still starting, the icon took its note for a stale one, removed it and
  started a second copy of the same data folder. The note is now removed only when the ENLENS it names has ended;
  while it runs, the icon opens it.
- **A Claude Code run left going is recognised on a computer without `ps`.** On such a computer (a small Linux) a run
  an earlier ENLENS started was forgotten and went on unseen; its command line is now read from `/proc`.
- **Stable updates never offer a release candidate.** A candidate published by mistake as a full release (it happened
  once) was offered on the stable channel; stable now takes the newest full release.
- **A "taken back" mark dated in the future no longer outlasts its owner's own word.** A colleague's file could say,
  in the name of an item's owner, that the owner took a shared note, check or codebook back, dated years ahead: the
  item then stayed out of your copy, and the owner's own later *Share* lost to it. A mark from the future now counts
  as made when it arrived, also in a zip a copy is made from, and such a mark a project already holds is mended once
  when the project opens; the owner's next *Share* or *Unshare* decides.
- **In a storage space, a member's *Unshare* counts only from their own files.** Every file in a storage space is
  signed by the member who wrote it; a withdrawal (or any change of a mark you hold) in a member's name that came in
  someone else's file is no longer taken (the member's own files always carry their marks). An item shared with you
  through a colleague still comes in shared. A zip brought by hand into such a project says, when it brings in, that
  its members' marks wait for their own files. A zip brought by hand and a plain shared folder carry no
  signature: there the mark is still taken as before, now with the date rule above (the roadmap's *Signed share
  marks* says what is left).
- **A file that says it is yours can no longer remove or rename your name of a concept-map group.** Every other part
  of a project already refused rows in your name from any file; the group names took them from a file that named you
  as its sender.
- **A note or research-log entry its author removed stays removed, whoever else said they removed it first.** When a
  colleague's file said first that they had removed someone else's note, the author's own removal that came after was
  not recorded, and a copy of the note relayed by a third person came back in until the author sent another file.
  Both are kept now; each still keeps out only its own remover's note.
- **A model just downloaded on the first page waits for its own Start.** After *Download …* on the first-run page,
  the model was tested at once, which loaded it without a press of yours. The page now says which model is there,
  and *Save and test* loads it when you press it.
- **The warning before quitting, updating or restarting is not dropped when the app cannot say what runs.** When the
  look at the work in progress failed, the dialog said nothing of a check or an add that might be running. It now says
  that this could not be checked, and that quitting or restarting stops whatever runs.
- **A consent dialog in a shared project keeps its line about the team.** When the project could not be looked at,
  the dialog that lets a cloud AI read the excerpts left out that the project is shared with a team. It now says it
  could not check, and what holds if the project is shared.
- **After you hand a project over, your copy no longer offers to remove colleagues.** Your computer keeps the storage
  space's keys until its next round hands them to the new owner; meanwhile *People and settings* offered *Remove
  from the team…* to you as a Member, and ENLENS carried it out. Only the owner (or a Co-owner) removes a colleague
  now, in the app and in ENLENS itself, and *People* says that your computer still keeps the keys and where they go.
  The same holds for inviting a colleague, withdrawing an invite and moving the team: your copy offered and did all
  three, so a former owner could let someone into the new owner's team. When the new owner is not in the storage space
  yet, your copy offers one invite only they can use; once they have joined, the keys go to their copy and none stay
  on your computer (before, the keys stayed with you for good).
- **Hold keeps a kind of task back from everyone.** A Claude Code helper started before you pressed *Hold* went on
  asking for its kind by name and was handed it all the same. A kind on Hold is now handed to no helper, read by
  your local model neither as its share of the AI mix nor by *Answer them here instead*, shown as about to be sent
  by none of *See what is sent*, written to no file by `enlens export-tasks` and asked of no model by `enlens run` or
  `enlens queue run` until you press *Go on*; a page that waits on such a task says it is on Hold.
- **A task given a new text while a helper held it is taken from that helper.** The helper had been given the old
  text, and its answer was checked against the new one: its quotes were refused and its attempts used up. The task
  is handed out again with its new text.
- **An answer from the file queue no longer lands beside a helper's.** `enlens import-results` stored a late file
  answer for a task put back with `enlens requeue` that a Claude Code helper was answering, whose answer was then
  refused; it is now left to the helper, and the command says how many it did not store and to import the file
  again if the helper gives them back. `enlens refresh` leaves tasks still out in
  the file queue as they are, so their answers are recorded under the instructions written beside their files.
- **One file that cannot be made into passages no longer stops the whole add.** A file that was read but whose
  passages could not be made (a fault in ENLENS) stopped every file after it. It is now listed under the files that
  could not be read, and the others are added.
- **A project zip keeps two files whose names differ only by capital letters or by how an accent is written.** A zip
  made on Linux could hold "Report.pdf" and "report.pdf"; opened on a Mac or a Windows computer, one overwrote the
  other, and one document then showed the other's original. The second is now unpacked as "report (2).pdf", and its
  document points at it.
- **Your notes and highlights are counted in the preview of *Read with the new reader*.** The preview counted checks,
  judgements, codes and themes, and said nothing of notes: a note whose words the new reader no longer has was found
  out only afterwards, and *Move the ones that move cleanly* moved such a document as clean. Notes are now counted and
  listed like your other results.
- **A note never moves to the same words in another part of the text.** A note whose words were no longer where they
  had been was put on the same words wherever else they stood (a summary that repeats a sentence), when the document
  was read again and later whenever notes were shown. It now follows its words where they now are, as a check's quote
  does, and otherwise says that its words are not in the text and keeps them.
- **A button pressed twice starts its work once, also from two tabs.** Labelling passages, finding themes, naming the
  themes, naming the groups of the concept map, reading one excerpt again and reading documents with the new reader
  now give the work already under way back to a second press; other work of the same kind that would clash with it
  (the same codebook labelled with other choices, other themes, the same excerpt with another note, a document
  already being read) is refused with a sentence saying to wait for it. Installing Claude Code, downloading a model
  and answering a move zip's question were likewise started twice by two presses at the same moment.
- **Removing a project waits a moment for a round of the shared folder.** A round the app started by itself cannot
  be stopped by you, so *Remove* (and a quick look's *Discard now*) waits a few seconds for it to end; if it is still
  running, it says the project is being brought up to date with your team and to try again in a moment. For work you
  can stop, it says which work and to stop it in the sidebar, as before.
- **A request whose body stops coming no longer holds the app.** A connection waits two minutes at most for a
  client, and a body sent in chunks, without its length, is refused in words instead of being stored as an empty
  file. A request refused while its body is still being sent (a file too large, a wrong address) now gets its answer
  in words on Windows too, instead of a dropped connection.
- **An invite whose secret is gone from this computer lets nobody in.** When an invite's secret was no longer in the
  keychain, any member of the team could write a key file that passed for it and join a second time under any name.
  Such a key file is now set aside, and the Team tab says to withdraw the invite and make a new one; when the keychain
  only did not answer for a moment (locked), it says that instead, and the colleague is let in at the next round.
- **A list of members from before a removal, put back in the storage space, is written over.** The owner's copy wrote
  the newest list again only when the list was missing, so a colleague joining later could take the old one, removed
  colleague and all, until the owner's copy let them in. The owner's copy now writes the newest list again at its next
  round.
- **Choosing a shared folder no longer forgets the storage space's keys by a side door.** Choosing a shared folder for a
  project that works through a storage space (possible through ENLENS's local interface, not offered on the page)
  left the space and deleted its keys, the owner's master key or token included, with no way back. It is now refused,
  in words: *Stop using the storage space here* on the Team page, which asks first, stays the one way to leave.
- **Two projects in one storage space on one computer stop spoiling the team's work.** Before such joins were refused,
  a second project on the same computer could join a space (your own invite link, tried on your own computer); it
  replaced the first project's keys, so colleagues set aside everything the first one sent. A project folder duplicated
  by hand did the same with the same keys. Both wrote into one copy of the space. Now only the project that last
  connected to the space on this computer runs, and the Team tab of the other says what to do.
- **The record of a storage space on this computer is written whole.** Withdrawing an invite rewrote it in place: a
  write cut off there (a full disk, the computer turned off) made the copy forget the team's list of members and what
  it had already taken of each colleague, so an older file put back could be taken again.
- **A damaged list of linked projects is set aside, not written over.** If `links.json` in ENLENS's data folder was
  cut short (a power cut, a sync or backup tool), linking, making or removing one project saved a list with that
  one alone, and every other linked project was dropped for good. ENLENS now keeps the damaged file as
  `links.json.damaged`, says so, and starts a new list when you try again. The projects themselves were never
  touched. The list of quick looks and the model test's speeds are set aside the same way.
- **The ENLENS icon opens only this data folder's ENLENS.** After ENLENS ended without *Quit* (a crash, a logout or a
  restart), the icon trusted the address it had noted, so when another account's ENLENS (or the one of another data
  folder) had taken that address meanwhile, it opened that one and never started yours. The icon now asks the app
  there to prove it is yours (with your own access token); a note that proves nothing is removed, and ENLENS starts.
  An older ENLENS still running is quit only when it proves the same.
- **Stop ends only this project's Claude Code run.** A run an earlier ENLENS started is recognised by its command
  line, and now by the project named in it: a run of another project that had been given the same process number was
  stopped too, and on a computer without `ps` the number alone was enough to end any program.
- **The Claude app's settings file survives a full disk.** Adding the connector (`enlens-mcp --install-claude-desktop`,
  or the repair at a start after ENLENS moved) wrote `claude_desktop_config.json` in place: a full disk or a stop part
  way left it cut short, and the Claude app lost every connector in it. It is now written beside and put in place
  whole (the `.bak` copy is still kept), keeps every setting ENLENS does not know, and a file that is not valid JSON
  is left as it is, with a message that says so (it was a traceback). A file saved with a byte order mark is read.
- **The Windows command file keeps a data folder whole.** When neither the Shell nor PowerShell could make the ENLENS
  icon, the command file ENLENS.cmd cut a data folder such as `D:\R&D\enlens` at the `&`: the icon started ENLENS on
  an empty `D:\R` and ran the rest as a command. Every part of the line is now quoted for cmd.exe (`%` and `!` too).
- **A file that says it comes from you cannot act in your name.** A colleague's zip that named you as its sender
  could remove a document from the project, take back your review or remove your note as if you had done it. Such a
  file now changes nothing of yours; a removal of a document in your name is listed on the Team tab, like any other
  row a file brings in your name.
- **Only the person who made a proposal can take it back.** A colleague's file could mark a third person's proposal
  as taken back, so the owner no longer saw it waiting. It now keeps waiting until its maker's own file says so,
  and the report says once that such a file came. A proposal the owner has not seen yet that comes through a
  colleague already taken back is shown only when its maker's own file arrives, so the owner is never asked to
  decide one its maker withdrew.
- **A colleague's file can no longer take back your review by naming only its key.**
- **A document whose id differs from one of yours only in capitals is not brought in.** On a Mac or on Windows its
  original file replaced the original file of your document with the same name. ENLENS never makes such ids: only a
  changed file has them.
- **`enlens export-tasks` and `enlens run` leave alone the tasks a Claude Code helper is answering.** Both took every
  waiting task of the kind, also those a helper had just taken, so the same task was asked twice and the helper's
  answer was then refused as "already answered". They now leave those tasks to the helper and say how many they left
  (`left_to_the_helper_answering_them`). `run` still answers tasks that were never in the queue, as before. Answers
  already stored are not changed.
- **Adding a newer zip from the same place no longer replaces the originals of documents added from the older one.**
  Both zips were unpacked into one folder, so the first document's original file was overwritten: it was then
  reported as changed since it was added, and could no longer be opened beside its text or read with the new reader.
  Each zip now unpacks into a folder named after its place and its contents, so a newer zip gets a folder of its own
  and the same zip added again unpacks onto its own copy. A zip first added with an earlier version is unpacked once
  more, into a new folder, when it is added again (its documents are not added twice). Documents added before keep
  the files they recorded.
- **Two files in one zip whose names differ only by capital letters or by how an accent is written** ("Report.pdf"
  and "report.pdf") were written to one file on a Mac or a Windows computer, and one document was lost. The second is
  now unpacked as "report (2).pdf".
- **A project is not removed while work of it runs.** Removing a project while documents were being added to it, and
  then making a new project of the same name, put the old project's remaining documents into the new one. *Remove*
  (and a quick look's *Discard now*) now says which work is still running or waiting in that project and asks you to
  stop it in the sidebar or wait until it has finished. A quick look whose week is up also stays until its work has
  ended. Cannot change results.
- **"Read the new documents" pressed twice reads them once.** With Claude Code answering (or while the local model
  waited for its Start), a second press started a second job that ended in an error meant for Claude Code's chat
  ("Grade the passages already shown first"), and two presses at the same moment could read the same documents
  twice. A second press now follows the job already at it.
- **Trying your own invite link on your own computer no longer breaks your team.** *Join a team* with a link for a
  storage space that another project on the computer already works in replaced that project's keys, so its new work
  was set aside by every colleague and it could no longer let anyone in. Such a join is now refused, in both *Join a
  team* routes, and ENLENS names the project to open instead. Where two projects on one computer already share a
  space, *Stop using the storage space here* in one of them no longer deletes the keys the other still uses.
- **A colleague's work from before they started afresh, put back in the storage space, is set aside.** Every copy
  used to wait for "work number 1" that had long gone, until that colleague wrote again.

### Reading

- **Reader 6 needs pdfminer.six 20250506 or newer, and ENLENS now asks for it.** With an older one its rule for text
  a form crops away could not run, and PDFs were read without it and without a word. A normal install already has a
  newer one.

### Fixed

- **Moving a team to Cloudflare R2 with a token that reaches several accounts.** The move said it was done without
  moving anything, listed every colleague twice (which dropped them from the team), and after an error could remove
  the owner's keys for the storage space. It now asks which account to use and moves there. A first set-up at R2
  with such a token failed before it could ask; it asks now.
- **A hypothesis the AI could not split is checked as written.** The check used to fail and the hypothesis was
  removed.
- **Look before checking** drops its parts when you changed the hypothesis or an option while the AI was looking,
  and says so. It used to show the parts of the old wording and then check without them.
- **Add my label** on a document offers the codes of the codebook you chose, also after you change it, and asks
  again when the codes could not be loaded.
- **Choose a code…** says when the codebook cannot be loaded; it used to do nothing.
- **The research log** adds an entry once when Ctrl+Enter is pressed twice, and keeps what you typed while an entry
  was being saved. The same holds for a code's examples and the reason for a codebook change.
- **A theory draft that changed elsewhere** is saved again with the new version, not once more with the old one.
- **Removing an API key says when the key is still there.** A keychain that is locked, or whose prompt was refused,
  kept the key while ENLENS showed none stored and went on using it.
- **Plain messages in place of errors:** *Try again* for a drive on a project with no storage space, a new codebook
  as a copy with no codebook named, and a profile asked for with an empty codebook name. The storage space set-up
  asks for its help links again after a failed try.
- **A local model typed as `ollama.localhost` or `localhost.localdomain` says how to fix it.** Such an address counts
  as another computer, so documents marked *Only a local AI* waited with only "is another computer" said. The local
  panel and *Settings › AI* now add: type `localhost` or `127.0.0.1` instead.
- ***How these results were made* says "not recorded" for an answer from before ENLENS recorded how answers were
  made**, instead of a blank that read as "no temperature sent".
- **A Codex or Antigravity helper whose message says "design in" no longer ends the run as "not signed in".**
- **The AI log names the model of a Codex or Antigravity helper ENLENS started, every time.** A helper that took
  its first batch at the moment ENLENS rewrote its record of the run was logged as "not known (its own choice)".
- **A helper started before you put its kind on *Hold* is not counted as failing**, so three of them no longer end
  the run with "did not answer the queue".
- **A refused Antigravity helper is said in plain words** in the run's report, without Python's name for the error,
  and takes no helper number.
- **A local server's answer piece of an unexpected shape is skipped**, as an unreadable line is: Ollama's stopped the
  task with an internal error, and an OpenAI-compatible server's was said as "Could not reach the local server".
- **A check left half-done can be finished from its result.** When the app was closed while it was checking, or a
  Claude chat stopped answering after its grades were refused (or never sent any), the check said *The check did
  not work* or *Not finished yet* for good, and *Read more excerpts* refused to start ("still has excerpts waiting to
  be judged"). Such a reading now ends: a chat's after 30 minutes without an answer, the app's own once the app has
  been started again. The check then says it did not work, and *Read more excerpts* reads its excerpts again in the
  app; a chat that sends its grades after that is told the app read them. What you judged in it stays. A check by
  queue that waits for you to allow its AI provider keeps waiting, however long.
- **"N of M hypotheses brought up to date" counts only those brought up to date.** After *Read the new documents*
  for several hypotheses, one whose reading did not work was counted among them as well as in "1 could not be read".
- **A colleague's sentence is no longer called yours.** Where a colleague's judgement counts on an excerpt and they
  chose its sentence, the result and Excel's *Quote chosen by* said it was yours. They now name the colleague.
- **Check several reads ENLENS's own spreadsheet back as written.** A hypothesis starting with "+", "-", "=" or "@"
  came back with the apostrophe ENLENS puts before such a cell so that a spreadsheet does not run it as a formula.
- **An unfinished *Look before checking* is not offered as an earlier check.** A look stopped half-way could show up
  as "checked before" beside a hypothesis close to it.
- **Claude's report of a check counts a kept document's grades as the app does.** For a document you keep on this
  computer, Claude was told every grade as counting in the answer, those below your strictness too; these are now
  given apart (`not_counted`).
- **The refusal of a removed codebook's name says how to bring it back, and only where that is possible.** It sent
  you to the codebook's *History*, which a removed codebook does not have. It now names the research log entry of the
  removal (*Compare with before*, then *Restore*), in the project where it was removed, and says only *choose another
  name* when that entry or its project is gone. There is no way yet to delete a removed codebook for good (it is on the roadmap).
- **A folder named like a codebook file in a colleague's project no longer stops bringing in their work.**
- **A codebook made from a CSV file keeps the file's order of codes.** A codebook downloaded as CSV and brought back
  in came back sorted by name.
- **A group name you gave stays with its group when one of its concepts is named by another wording** (new documents,
  or two wordings linked as the same). A name of a group of two concepts went to *Names elsewhere* for good.
- **A theme's own page shows the size the themes page shows** when the run names a passage this copy does not have.
- **A codebook drafted from theory marks a definition taken from the AI's *when to use it* as the AI's draft.**
- **A codebook file named with capitals (`Mine.csv`) opens in the editor on Linux too.**
- **An old label task whose code was renamed in the second it was asked is asked again.** Its answer was stored
  under the old name as a removed code's label, which no code could bring back.
- **The Projects page says why a project cannot be opened.** A project whose settings file (`config.json`) is damaged
  was listed as if all was well, and every page of it then failed. It is now marked *cannot be opened*, with what to
  do: put back a copy from a backup, or move `config.json` out of the folder to start again from ENLENS's own
  settings. ENLENS still never writes over the damaged file.
- **The highlighted PDF of a document marked Non-scientific says that its judgements are not counted** (unless the
  hypothesis counts such documents), as the evidence map does.
- **A label that a colleague's newer ENLENS made no longer stops the codes pages or the FlexiConc file.** A label of a
  kind this version does not know made them fail; it now ranks after the kinds it knows.
- **An evaluation copy is no longer made under the name of a linked project, or trashed as a vanished quick look of
  the same name.**
- **A Zotero library or key that ends in a line break is refused** before Zotero is asked.
- **Removing a project whose folder was replaced** closes ENLENS's connections to the old database first, so Windows
  does not say the folder is still in use.
- **On Windows, an update no longer rewrites the Claude Code plugin at the first start after it.** The installer
  names `python.exe`, the app from its icon `pythonw.exe`; each found the other's plugin out of date, so every update
  was followed by a second rewrite and four `claude plugin` commands. The plugin and the Claude app's entry now name
  `python.exe` (the connector talks through its console streams), and both count as this ENLENS.
- **When Claude Code keeps refusing the plugin, ENLENS asks it once a day.** Every start rewrote the plugin and ran up
  to four `claude plugin` commands, two minutes each at most, in the background. ENLENS now waits a day, unless ENLENS
  or Claude Code was updated meanwhile; the installer, *Set up Claude* and `enlens claude-setup` still try at once. An
  answer that the marketplace is already there counts only when Claude Code has it from this data folder; one it
  has from another folder (the data folder moved) is registered again from this one.
- **The command line gives clearer answers.** `enlens --ws Pilot …` with the name of an app's project said to run
  `init`, which would make an empty project in the current folder; it now names the project's folder.
  `enlens --ws P measure` measures P (it was ignored). `enlens prepare` for a copied project folder whose name the data
  folder already uses queued its tasks and then stopped with a traceback; it now says why and queues nothing.
  `reset-corpus` names everything it deletes (hypotheses with their judgements, labels, themes and concepts too).
- **A data folder with `%` in its name keeps it in the Linux menu entry.** The `.desktop` file's command line read
  `%` as one of its own codes.
- **A connector project is no longer left empty on an installation without cloud models.** Asking to add documents
  as *Claude may read it* there made the project and then refused the documents; it is refused before anything is
  made.
- **Removing a second reading of a file no longer takes the file from the first.** When a colleague's word removed a
  document that shared its original file with another (a sync-clash reading, or a colleague's reading of a file you
  hold), the file was moved into the 30-day archive and the document that stayed lost its original. The file now
  stays where it is.
- **Your own old backup's removal says what to do.** Bringing in an old file of your own that still says you removed
  a document, check or set of themes keeps it, as before; *Team* › *Activity* no longer says "You did not", but that a
  file never removes your work in your name and, when you hold the item, where you remove it yourself.
- **Archiving many removed documents at once** no longer looks at every other document's file for each one.
- **A short text typed in a dialog is kept when its save fails.** Renaming a theme (in the list and on the theme's
  page), the *Why?* of removing a theme, deleting a result or a set of themes, and the hint of *Read this again…*
  closed their dialog before saving, so a failed save lost what you had typed. The dialog now stays open with your
  words, and a hint saved as your comment on a first try is not saved twice.
- **A dialog waits for the save it started.** While a save sent from a dialog runs, *Cancel*, Escape, the x and the
  dialog's other buttons wait for it, so what follows a save that went through (its message, the page drawn again)
  is never skipped, and *Remove a theme* cannot send two removals.
- **The codes of the themes follow the codebook chosen last.** Two codebooks picked quickly on the themes' code grid
  could show the second's name over the first's codes.
- **A failed choice no longer undoes a later one.** The speed of Claude Code, how much thought it gives the tasks, and
  in Settings *Sharing the work* and *At your plan's usage limit*: a first choice whose save failed after a second
  choice was saved put the control back to the value before both. It now goes back only to what was saved last.
- **The queue in Settings shows the newest state.** A look at the work waiting, answered late, could draw over what
  *Hold*, *Go on* or *Do first* had just shown, for a few seconds. And a failed look no longer takes away the start of
  your local model's part of a check.
- **The start of a local model is nudged again after a few seconds**, also on a panel drawn again meanwhile (the queue
  looks every few seconds, and the nudge started over each time).
- **A result page does not show another project's retraction notices**, and says so when the notices of retracted or
  corrected works could not be read (no excerpt was marked, without a word).
- **Failures that left something out now say so, or try again.** The result page asks again for the link to an
  original file after a passing failure, and looks again for a second opinion or another reading still running when
  its first look failed. *How often you agree* in Settings says when it could not be worked out. The sidebar keeps the
  work waiting for Claude Code when one look at it failed.
- **New answers while you write.** While a check waits for Claude Code, a cursor left in a comment box stopped the
  page from looking for new answers. The page now goes on looking, says *New answers came in* with *Show them*
  (without moving the field you are in), and draws them when you ask or a few seconds after you leave the field.
- **A judgement is saved once and said to be saved.** A double click on *Agree*, *Not about this* or a judgement sent
  it twice; and when the page could not be drawn again after a save, only the error showed, though the judgement was
  saved. The toast now says it was saved, and that the page could not show it yet.
- **Stop that was refused is not taken as stopped.** When the app refused to stop an AI run, the panel acted as if it
  had stopped.
- **Numbers are written in English** (1,234), as dates are, whatever the browser's language.
- **One wording for a check not finished.** The window's title said *Not finished* beside a badge saying *Not
  finished yet*; it now uses the badge's words.
- **An address typed with a bare % opens a page.** It left an empty page.
- **Settings › Technical › This installation lists the add-ons that could not be loaded**, one line each, with the
  project when it is one project's.
- **The connector's refusal of a looser AI setting names what the Documents page offers**: adding the documents there
  with another setting, and changing one document's setting in its details (it promised a change for the whole
  project that the page does not offer).
- **A reason or a name you type is not lost when it cannot be saved.** The *Why?* of removing a document or a
  codebook and of *Unshare*, the reason of *Hand over*, *Take over*, *Accept* and *Decline*, and a group's new name on
  the concept map closed their dialog first and saved after: when the save was refused, the words were gone. The
  dialog now stays open with your words and says why. While it saves, *Cancel*, Escape and the × wait for the save, so
  a save that went through is never left half said.
- **New codebook "From the themes" keeps your choices after a refusal.** When the name was refused, the themes were
  asked again with the first set ticked and the names as first offered; the themes you ticked and the longer or
  shorter names you chose now stay.
- **Fields keep the focus when the page is drawn again.** A tick in the list of documents after documents are added
  or search by meaning is set up; *Read at most* on *Let the AI read the passages* when a comparison ends (with what
  you had typed); the Bibliography's Zotero chooser (its search, ticks and collection) when a check for retractions
  ends.
- **A labelling run is followed once.** When the page found the run it had just started, it said its end twice.
- **The summary after adding documents says when earlier documents still follow a setting nobody chose.**
- **Accepting a proposed relation between two terms records the relation the card showed you.**
- **Two files of one name and size from two folders are both listed for adding.** One was dropped from the list
  without a word; the same file picked twice is still listed once.
- **The glossary list no longer shows an error over newer results.** An older request that failed after a newer one
  had been drawn put its error in place of the list.
- **A copy of a project no longer takes the place kept for the original.** After moving a document to the new reader,
  the same document opened in a copy of the project could open on the original's tab and scroll position.
- **An add-on's kind of task is handed each quote as the passage writes it.** The quote check reads "10³ tonnes" and
  "103 tonnes" alike; ENLENS's own kinds always kept the passage's own words, an add-on's store function was handed
  the model's, a different number.
- **Reading further while a round waits to be judged says what to do.** *Read the new documents* and *Read more
  passages* on a check whose excerpts still wait to be judged ended in words meant for a Claude chat ("Grade the
  passages already shown first (submit_grades)"); they now say to read further once the excerpts are judged.
- **Answering the queue here with a local model counts each second reading once.** A task waiting for the stronger
  model was counted as answered before any model read it, and again when it was read after the run.
- **Stop ends a file whose reading never ends, also in a small batch, and says which file it was.** A file whose
  reading never ends is waited for until you press *Stop* (a long scanned book can rightly take a long time). In a
  batch under half a megabyte, the usual case, the files were read inside the app itself, where *Stop* could not end
  such a reading, so the add went on for ever. Every file added from the app is now read in a reading process of its
  own, which *Stop* ends at once. The list then said only how many documents were added; it now says that the add was
  stopped, which file was being read, how many were not added, and how to add them again leaving that file out.
- **The reading of a text file that names no encoding says which one was guessed** (*Read as: Windows-1250, a
  guess*), so a wrong guess can be seen and the file saved as UTF-8.
- **The preview of *Read with the new reader* says whether anything changes.** Reader 7 is offered to every text,
  Word and web document reader 6 read, because whether one reads otherwise is known only by reading it again. The
  preview now says when the new reader reads a document exactly as before, so moving it changes nothing but the
  reader's number.
- **An AI's link between two concepts keeps the documents' own words.** Its two quotes were stored as the AI wrote
  them (another case, straight quotation marks), so the Concepts page could show words the documents do not hold.
- **A theory code's, a code definition's and a concept group name's quotes keep the document's own characters.** A
  non-breaking space in them was stored as a plain one (and so were the quotes of a theory framework, the links the
  text patterns find and a theory document's examples), so the quote shown was not exactly the document's words.
- **A project folder zipped on a Mac or Linux and opened on Windows (or the other way round) finds its documents'
  files.** Paths written on the other kind of computer were not taken for full paths, so no document of such a
  folder pointed at its file in the imported project.
- **A colleague's notes placed on your reading keep their page.** When a colleague's results on another reading of a
  document were placed on yours, each of their notes lost its page.
- **A run of codes, a reference run or *Read again* of an excerpt no longer fails when the document is read again
  meanwhile** (a round of the shared folder can move a document whose new reading the owner accepted). The run ends
  and skips the passages that were read again (they are asked again for the new reading); *Read again* says in words
  that the AI's answer was not kept, instead of "unknown task".
  The run's closing message says how many passages (or stretches) it did not read for that reason.
- **A *Leave out* of text the new reader no longer has does not hold a document back.** Nothing is left to leave
  out, so it is not counted as work without a place, and *Move the ones that move cleanly* moves the document.
- **A *Leave out* follows only the new blocks that hold its text together.** When one sentence of a left-out
  paragraph now stands far away, the blocks in between are no longer left out with it.
- **A note that lost its place cites no page.** The notes export gave it the earlier reading's page; it now says
  *(place lost)*.
- **The preview and the message after a move name notes and blocks as what they are** (*2 notes and highlights find
  their place*), instead of counting them as results.
- **Removing a project just as work of it ends no longer closes ENLENS.** Removing a project (or a quick look's week
  running out) at the moment a job of it finished, while what follows its end still read the project, could crash
  the app. A removal now waits for that to finish (or says to try again in a moment), nothing of the app opens a
  project being removed, and a project's database connections are closed only between two of their steps and outside
  a change being saved: a change is saved whole or not at all, and a project still being written to is not moved to
  the trash (you are asked to try again in a moment).
- **A model test leaves no "… model test" project behind.** On Windows its scratch copy could stay in the list of
  projects when a helper was still reading it. Nothing of the app reads a project while its folder is removed now,
  and a copy that still could not be removed goes at the app's next look instead of a week later.
- **A hypothesis removed while its check waited says so.** The check ended with the hypothesis's bare id as its
  problem.
- **Downloaded file names stay whole.** A hypothesis exported from a colleague's copy, whose id holds a quote, or a
  name ending in a backslash, lost its name in some browsers.
- **A second computer is not named "['Anna']".** *Use both computers* took a name sent as a list (or a number) as
  the name; such a request is now refused in words.
- **A round no longer fails when the Team tab reads a colleague's file at the moment the round replaces it** (Windows).
  The round now waits a moment for the file and tries again; if another program holds it open longer, the round says
  so in words and takes the file at the next round.
- **Handing the space's keys to a new owner works when the old owner's copy wrote its list of invites in another
  shape.** The new owner's copy stopped reading the storage space at that step, every round, and never took the keys.
- **An invite at Backblaze that fails says why.** When the second key for a colleague could not be made and removing
  the first failed too, the second failure hid the first, and the invite ended with an error instead of the reason.
- ***How these results were made* no longer says Temperature 0** for answers from the Claude API, Codex, Antigravity
  or a cloud model that refused a temperature: none was sent, and none is shown. Answers that recorded one keep it.
- **A cloud provider or local server that keeps streaming is given up at its time limit** (10 minutes for a cloud
  provider), as an answer that goes silent already was.
- **Codex and Antigravity runs count each helper's batches once.** With two helpers of one kind at work, the report
  counted each other's batches too ("Done: 2 batches" for one), and a helper that found its colleague had taken the
  work, or one that took nothing, was counted wrongly as working or as failed. "Batches answered" now counts only
  batches with an answer stored, not those given back or left to lapse.
- **Settings › Repeatable results says what is really sent**: a seed and temperature 0 to a model on your computer
  (and to a cloud provider's API that takes them), neither to Claude Code, the Claude API, Codex or Antigravity.
- **A gold set saved with semicolons** (as Excel does in most of Europe) is read as one saved with commas; a row
  with more cells than its header is said plainly instead of stopping `enlens validate` with an error.
- **The connector's `get_check` answers for the whole hypothesis that `list_checks` lists.** For a hypothesis the
  app checked in parts, `list_checks` gave the combined answer (say, *contradicted*) and `get_check` with the same id
  answered for the first part alone (*supported*, with that part's evidence only). It now gives the combined answer,
  each part with its own answer, and every part's evidence. A check made in a chat is answered as before.
- **A Claude chat whose grades were refused once is *Not finished yet*, not *The check did not work*.** The chat
  still had two tries to fix them; the app, the Results list and `get_check` said the check had failed.
- **The Results list counts documents added since a check as the result page does.** A theory or working document
  added after a check showed as *1 document added since* in the list, and *Read the new documents* picked that
  hypothesis, while the result page and the Excel summary said none.
- **"Changed by you" in the Results list matches the result page and Excel.** Judging an excerpt the small local
  model only pointed at (it judged nothing) counted as a change of an AI judgement in the list only.
- **The review spreadsheet is read back when Excel saved it with semicolons.** Excel in most European languages puts
  ";" between cells; `review-import` then applied no decision and reported every row as skipped.
- ***Check several* reads a spreadsheet with the one column `hypothesis`.** The word "hypothesis" became a
  hypothesis to check, and a hypothesis with a comma kept the spreadsheet's quotes.
- **A codebook file saved with old Mac line endings no longer breaks every page.** Excel for Mac's "CSV (Macintosh)"
  ends lines with a carriage return alone; listing the codebooks then answered "Unexpected problem" on every page.
  Such a file is now read (its download too), and a CSV that still cannot be read is listed with its reason.
- **Moving a codebook keeps its history when the other place holds old versions of that name.** Its versions went
  one folder down and vanished from History. They now join the folder there; versions moved that way before are
  found again, and restore to the right place.
- **Two codes, groups or imported names that differ only in how an accent is written are one name.** "Kő" typed and
  "Kő" from a Mac file (the accent as a separate character) are refused as two codes in the editor and a CSV import,
  named apart in a .qdc import and in a merge with a colleague's codebook, and found by the AI's answers either way.
  Names stay as written. A codebook's name keeps the letter of an accented one ("kőzet" is "kozet"), however written.
  "Maße" and "Masse" stay two names. A codebook saved before with such a pair still saves any other change; only
  adding or renaming a code into such a pair is refused.
- **A colleague's version of a codebook with a long name is listed.** When both changed a codebook whose name had 35
  characters or more, their version came in under a name too long to be listed, so it could not be opened.
- **A project made with the name of a quick look you deleted outside ENLENS is no longer moved to the trash.** A
  quick look whose folder you removed in the Finder or Explorer stayed on the list of quick looks for its week; a
  project you made, linked or brought in under that name in that week went to the trash in its place. If a project
  went missing this way, it is in the `trash` folder of ENLENS's data folder.
- **A BibTeX DOI with an escaped underscore is read as the DOI.** `10.1016/j.wat\_res…` (and Mendeley's
  `{\_}`) kept the backslash: the work was not linked to its document by DOI, and Retractions looked up a DOI that
  does not exist and showed the work as checked with no notice. Bring the BibTeX file in again (*Use an exported
  file instead*) to correct such works. A DOI in the note field and links in the url field are read the same way.
- **A colleague's version of a codebook kept beside yours** is written whole: a cut-off write could leave its codes'
  ids, groups and history empty.
- **After an update on Windows, ENLENS started from a terminal is seen coming back.** The update recognised only a
  copy started from the icon, so about 90 seconds after a terminal-started ENLENS had come back, a PowerShell window
  said it had not and installed ENLENS again over it. Every copy is now recognised by its own access token.
- **"The Claude Code plugin now uses this installation" only when it does.** After an install or update, the line
  was printed (and the app's log said "brought up to date") although Claude Code had refused the new plugin and kept
  the old one; nothing tried again. It now says that Claude Code refused, with its answer, and ENLENS tries again at
  its next start (*Set up Claude* or `enlens claude-setup` try at once). `enlens claude-setup` ends with an error
  when Claude Code refuses.
- **The command line says when something failed.** `enlens ingest` with a path that does not exist printed
  `{"files": 0, …}` and ended as a success; it now names the path and adds nothing. `measure --folder` / `--ws` with
  a missing folder, `annotate` and `resolve` with an unknown document, and refusals such as an unknown kind of task
  for `queue first` ended in a traceback or as a success; they now end with a message and an error code.
- **An add-on's column is added once.** A column name ending in a line break, or written in other capitals than the
  table's own (`AI_Note` beside `ai_note`), made every later opening of a project fail with "duplicate column name";
  the first is refused with a message that names the add-on, the second is recognised as the same column.
- **What you type stays in its field when the result page is drawn again.** When a second opinion, a reading of new
  documents or *Read more excerpts* ended while you typed in *Your notes*, the box showed the old note, and typing on
  saved the old note with the new words over what you had written. A comment being typed on an excerpt lost the
  focus in the same way, also when a check waiting for Claude Code found more excerpts. The field now keeps what is
  typed, the cursor and the focus.
- **A colleague's judgement is no longer called yours.** On the result page of a shared project, a colleague's
  sentence read *highlighted by you*, their comment *Your comment*, a re-read said *Your judgement counts*, and other
  people's judgements *differ from yours*, where the judgement in force was the colleague's. Each now names them.
- **Work the app no longer reports on does not stay running on the page.** After ENLENS started again (or stopped
  answering), a second opinion, *Read more excerpts*, a check followed on the *Hypotheses* page or *Read the new
  documents* under the answers kept its panel with *Stop*, and its button stayed disabled, until a reload. The page
  now says how it ended is not known and shows what the app has.
- **A page that could not be loaded says so.** When the app could not answer, the evidence map said *Nothing to map
  yet* and the *Hypotheses* page said the project had no documents. Both now say the page could not be loaded.
- **The Hypotheses page follows only this project's check.** A check started in one project, followed by a switch to
  another project, showed as *Checking* there and then opened a result the project does not hold.
- **A reading of new documents that did not work says so wherever it is followed.** Followed on a result page after
  being started elsewhere, it said *The new documents were read.* though nothing was kept. Pressing *Read the new
  documents* twice while it ran also said it was done twice.
- **Settings no longer say a model is not installed when no model server answered.** *Settings › Technical* said
  *not installed now* beside the model for second opinions, and *None installed yet* for search by meaning.
- **Smaller wording.** An excerpt not counted at the strictness tried on one result page says it is below that
  strictness (it said its round of reading did not finish); a split hypothesis with one excerpt says *1 of 1
  judgement counts*; a result's and a theme's window title name the app as its maker set it.
- **A note, a log entry or a title you write is not lost when it cannot be saved.** *Add a note*, editing a note,
  editing your research-log entry or its *Why?*, renaming a document and the comment of *Use as evidence* closed their
  dialog first and saved after: when the save was refused (the note was removed from your other account, the words
  are no longer in the document's text, ENLENS had started again), what you had written was gone and only a message
  was left. The dialog now stays open with your words and says why, and closes once the save worked.
- **New codebook stays open when its name is refused.** A name a removed codebook still holds (its labels and versions
  are kept under it), a CSV file that cannot be read and the like came back as a message after the dialog had gone,
  so the title and choices had to be made again. The dialog now opens again with everything as you left it and the
  reason in it, also after the theory documents step of *From theory documents* (with the question you typed there).
- **What you type in the codebook editor while it saves stays.** Words typed in a code's fields after you pressed
  *Save* vanished when the save answered, and the editor said nothing was unsaved. They now stay, and the bar still
  says there are unsaved changes. When *Try it* or a save ends while you type, the field keeps the focus and the
  cursor instead of the next keys going nowhere.
- **Fields stay as you typed them when a page is drawn again after work in the background.** Your own words under
  *Words the glossary leaves out* while the glossary is made; a short name, title or question in a theory framework
  draft when the AI's reading of the theory ends; a note and choice under a label's *Change how it applies* when the
  codes of a document are read again; a filter of the Bibliography's lists when a check for retractions ends. Each
  was emptied or reset; each now keeps what you typed, and the focus.
- **A file you take off the list while the others are copied is not added.** After *Add*, its × removed it from the
  list, but it was copied and read in all the same, with the AI setting chosen for the others. It is now left out; a
  file already copied shows its × switched off. When two files of one name are added together, both are added and the
  summary says under which name the second one was kept.
- **The offer of the new reader says what it changes for that kind of file.** A text file read by reader 4 was told
  reader 5's news (tables and figures in PDFs, "Other text reads the same") although the offer is there because reader
  7 reads text files otherwise. The notice on Documents and the *Reading* panel now give the news of every reader since
  the document's that changes its kind of file.
- **The Concepts page names the app as the app is called** in its window title and two sentences.
- **The line of a job waiting for Claude Code counts only what Claude Code will be handed.** With the AI mix, the
  tasks the local model answers first were counted as "Waiting for Claude Code"; the line now leaves them out, and
  says "Waiting for your local model" when only those wait. The same holds for the app's own count of what waits, for `/enlens-run` without a project (it no longer lists a project where only the local model's tasks wait),
  and for the "still waiting" a Claude Code helper is told after a batch (an app's helper run no longer ends a helper
  as failed because of tasks it was never meant to take). Results are not changed.
- **`enlens run <kind> --limit N` answers N tasks a helper is not answering.** When a Claude Code helper held the
  first N tasks, the run stopped with nothing done. On the Claude API it now names the model in the AI log and the
  answers' records as the app's own runs do ("claude-haiku-5-5", not "haiku"); the model asked is the same.
- **Changing a document's AI setting stays quick with many waiting *Name the groups* tasks.** The check of their
  concepts read every place each concept occurs, once per task, while the project was locked for writing; it now
  looks at each concept once, and stops at the first document the AI may read.
- **A zip that cannot be opened is named.** A zip cut off in a download was passed over without a word, so the add
  reported nothing and added nothing. It is now listed under the files that could not be read ("damaged zip: copy or
  download it again"), and the other files are added.
- **Documents of a kind ENLENS does not read are named.** An older Word file (.doc), rich text (.rtf, .odt) or slides
  (.pptx) in a folder or zip were passed over without a word. They are now listed under the files that could not be
  read, with what to do (save them as .docx or PDF). Pictures, spreadsheets and other files that are not documents
  are still passed over.
- **A quote is found in text with an invisible right-to-left or left-to-right mark.** Arabic, Hebrew and mixed text
  from Word, web pages and PDFs keeps these marks; a quote of the words as you see them was not found and was
  rejected. Quotes that were found before are found as before.
- **The original of a text file marks a quote of a document read by reader 6** also when the file is saved as
  ISO-8859-2.
- **Two files of the same name added in one go are both added.** Two different files called `report.txt` (chosen in
  two folders) became one document, and the summary counted one. The second now gets a name of its own
  (`report (2).txt`), as it does when the names differ only by capital letters or accents, or by a `:`, `?` or `*`
  that cannot be in a file name. A file called like a Windows device (`CON.txt`) gets a `_` in front, and a name too
  long for the disk is shortened. Can change results: documents that were missing are added.
- **Stop pressed just after work has finished no longer marks it as stopped.** A finished result (a drafted code
  definition, for example) was then put aside as if you had stopped it.
- **Odd requests are answered in words.** A number such as `1e400` in the page's address (`?offset=1e400`), a value of
  the wrong kind sent by a script, a path too long for any disk, or a token with an accented letter got "Unexpected
  problem" from the app; it now says what was wrong (or, for the token, how to open ENLENS).
- **One colleague's odd file no longer stops everyone's rounds.** A bundle whose description named its writer as plain
  text, held a number where a list belongs, or said it needs a format of 1e999; a head or roster file with such a
  number; a database without a column ENLENS reads; or a note on what a colleague waits for with a number in place of
  its list: each made every copy's round (and, for some, the Team tab) fail with an error. Now such a bundle is set
  aside as damaged and stops that colleague's work only, and the other files are read as saying nothing. No results
  change.
- **An invite link of an unexpected shape is refused in words.** A link that was whole but lacked the project's id,
  or named its sender in an odd way, answered "Not found: 'uid'" or failed; it now says the link is cut off, damaged
  or made by a newer ENLENS.
- **A drive whose sharing answer has an unexpected shape** gives a message in words instead of an error.

### Privacy

- **A codebook's text that may carry words of documents an embedding server on another computer may not read stays
  off it.** Search by meaning sent every code's text to the embedding server set up, wherever it was: a codebook made
  from theory documents marked *Only a local AI* or *No AI* (or not allowed to that server) quotes them, and an AI's
  draft of a definition is its reading of documents. Such codes, and any definition quoting six words in a row of a
  document that server may not read, are now matched by their words only, judged by the documents' settings now. A
  codebook made from theory before this version is recognised by its research-log entry in its own project, and
  elsewhere by its definitions' quotations with their source; a definition you have reworded without its quotation
  is sent as your own words. A server on this computer still gets them all.
- **A check started from a document is hidden from the AI that may not read that document.** The connector kept such
  a check out of a Claude chat when Claude may not read the document; started for Codex or Antigravity, it asked about
  Claude too. It now asks about the AI the connector answers.
- **The concepts the AI drafts from a theory document stay on your computer.** Its tasks and answers (the document's
  passages, the draft concepts) went into a zip of what you shared and into the shared folder, though they belong to
  no item. They stay here now, as the draft definitions of codes and the framework drafts already did; the codebook
  you make from them, with its quoted definitions, travels when you share it.
- **A copy made from a colleague's whole-project zip keeps none of their AI drafts.** A zip from a colleague on an
  older version held their draft names of groups, draft definitions of codes and theory drafts, and a new copy made
  from it kept them (with their focus and passages). They are left out now; your own backup keeps yours.
- **No project zip adds consent for a cloud provider.** Which providers may read each document is your own consent,
  and a zip that said it was yours brought the sender's lists in as yours: nothing in a zip proves whose it is. A copy
  made from any zip, your own backup or a move to another computer too, now keeps of each list only what the new
  copy's default allows: a document you kept from Anthropic stays kept from it, a provider the zip adds is not taken,
  and the Documents page (in every project, shared or not) asks you to tick again what was narrowed.
- **"Name the groups again" no longer sends an earlier name made from documents the AI may not read now.** The name
  the AI drafted before goes with the request ("give another"), and it holds words of the documents it was drafted
  from: it now goes only when the AI may still read every one of them, and a document made stricter while the request
  waits takes the request out of Claude Code's queue. A colleague's draft name, whose documents this copy cannot
  tell, is not sent.
- **A concept named after an abbreviation goes to the AI only when all its wordings may.** Such a concept is named
  "long form (SHORT)", none of its wordings, and *Name the groups* judged the name by one wording alone: the long form,
  written only in documents marked *No AI*, could be sent.
- **A quick look's document is for a local AI only.** Nobody is asked who may read the one document of a quick look,
  so no cloud AI may: it is marked *Only a local AI*, and the Claude connector cannot read its text. Keep it as a
  project and ENLENS asks who may read it, as for a new project; your answer then applies to that document too,
  unless you gave it a setting of its own meanwhile. Until you answer, the question says so.
- **Documents are never added for Claude without anyone choosing.** A request to add documents (or the
  bibliography's files) to a project whose AI setting was never chosen, without saying who may read them, took
  *Claude may read it*; it now adds nothing and says to choose. The Documents page always asked first, so adding
  documents there is unchanged. When earlier documents follow a setting nobody chose, the answer is the new
  documents' own, and the result says how many still follow it.
- **Notifications name no document marked *Only a local AI* or *No AI*.** A notification shows on the lock screen,
  and its text could hold such a document's title (reading it with the new reader, drafting its concepts), a person
  named in it (following references) or its file name (in a problem's message, or as the name of a quick look). It
  now says "a document" (or "a quick look") instead. A hypothesis's text and the project's name are always shown
  whole.
- **A label or references run that met a document read again says so in its notification.** The passages of that
  document wait for the next run; the notification says how many.
- **A colleague on an older ENLENS whose clock went back can still turn *Keep … out* on.** An older ENLENS dates its
  description of a colleague by the computer's clock alone. When that clock had been put back, their switch *Keep
  documents marked Only a local AI or No AI out*, turned on afterwards, looked older than what the other copies had
  and was set aside, so they went on writing those documents' words into the storage space. A switch turned on is now
  always taken from such a copy (the stricter setting wins, as it does everywhere); an older description with the
  switch off, put back in the space, still changes nothing. Once a colleague runs a version that counts its
  descriptions, an uncounted one of theirs is older by definition and is set aside, so an old file with the switch on,
  put back, no longer turns it on again.
- **Text for a model on your computer never goes through a proxy.** With a web proxy set on the computer (the
  `http_proxy` setting, or a proxy in the system's network settings without an exception for 127.0.0.1), every
  request to Ollama, LM Studio or another model or embedding server on this computer, with the passages of documents
  marked *Only a local AI*, went to the proxy, another computer. ENLENS now opens this computer's addresses without a
  proxy, as it already did for Zotero and the team's storage space.
- **Only `localhost` and loopback addresses count as this computer.** A local server typed as
  `localhost.localdomain` or as a name ending in `.localhost` counted as this computer, though some computers ask the
  network's name server for such names. It is now a server on another computer, as the privacy page says: it reads
  only documents you allow it. If you used such an address, type `localhost` or `127.0.0.1` instead.
- **The AI log names the model that really read the text.** With the Claude API it named the model the task was made
  for (Opus) where Haiku read it, or the first model after a step up; with Codex and Antigravity it named Claude's
  "haiku" for text sent to OpenAI or Google. It now names the model asked: on Codex and Antigravity the model on the
  command line ENLENS started the helper with (the same in each answer's record), Claude's own name for Claude Code.
  Where you start the helpers yourself in Codex or Antigravity, the model is that program's own choice, and the log
  says it is not known rather than guess. A model test or label comparison answered by Codex or Antigravity
  is no longer recorded as sent to Anthropic.
- **The AI's drafts stay on the computer that made them.** *Send what you shared* and the shared folder carried the
  task behind a code's draft definition (the code's name, its group and the passages of its examples) even when the
  codebook was private, and the task behind a framework drafted from theory documents (with the focus you wrote).
  They now stay on your computer, as the draft names of the concept map's groups already did, and none comes in from
  a colleague. The search words the AI suggested for a concept of the glossary stay too. What you take from a draft
  goes with the codebook once you share it.
- **Naming the groups of the concept map sends no concept found only in documents the AI may not read.** The task
  listed every concept of a group, also a word found only in documents marked *No AI* or *Only a local AI*. It now
  names only the concepts found in documents its reader may read; a group with none is left for you to name.
- **A document made stricter while an AI task waits takes the task away from the AI, also when the task names a
  concept or a title rather than a passage.** *Other wordings* of a concept, *Name the groups* and a framework from
  theory documents (the titles of your own documents) kept such words in tasks waiting for Claude Code after you
  marked their documents *No AI*. Such a task now leaves the queue, as a task of passages always did, including tasks
  made by an earlier version that are still waiting. The answers AI gave before are not changed.
- **An old file put back in the storage space no longer turns a colleague's *Keep … out* switch off.** When a
  colleague turned on *Keep documents marked Only a local AI or No AI out*, an older copy of their description put
  back in the space (by the storage service, a member who can write there, or a drive's version history) made the
  switch read as off again, and the other copies wrote the kept-out documents' words into the space once more. Each
  copy now remembers the latest description it took of each colleague and sets an older one aside; the Team tab lists
  it, as it already did for work that went back. A colleague who really turns the switch off still turns it off.

### For developers

- Model evaluation: a link pair no AI may read is no longer counted as a task (`evaluation.prepare`).
- The first tool sweep of the bug hunt (ruff's bug rules, pyright, semgrep, eslint, `tsc --checkJs`, CodeQL, coverage): 26
  faults, each fixed with a test that failed first.
- CI lints the page's JavaScript (`tools/lint_js.py`: eslint's `no-undef` and `no-async-promise-executor`, both
  without a finding today).

### Tests

- `tests/test_views_stale_state.py`: views whose state went stale after a select changed or while a request ran.

### Not yet done

- **Tried only by tests, not by hand on Windows:** Update started from a terminal (no rescue window), pasting the
  Antigravity sign-in line into PowerShell, and a sync round while the Team tab has a colleague's file open.
- **Mutation testing of the largest modules** (`store.py`, `sync/merge.py`, `claimcheck.py`, `check_results.py`) is
  still to run; it takes hours and waits for a dedicated test computer.
- **Old data is not repaired where it cannot be told apart from honest data:** sentences saved earlier with a
  colleague's verdict as your own, judgements wiped by the old *Judge it myself* fault, and a few projects whose first
  opening was cut off before 0.18. The points above say how to check your own projects.
- **Signed share marks for zips brought by hand and plain shared folders,** and deleting a removed codebook for good,
  are on the roadmap.

## 0.20.3 (November 2026): Antigravity in a home of its own, and what new documents changed

Antigravity now runs for ENLENS in a home folder of its own. The permissions, connectors and credits of your own
Antigravity never reach ENLENS's runs, and ENLENS offers to take back what 0.20.0–0.20.1 wrote into your settings.
Reading the documents added since a check now says what that changed, answer by answer; the AI run panel and the
sidebar show only the engine at work; and a task the local model was answering when the app closed is no longer held
for good. Nothing about how checks are graded changes: this release cannot change results.

### Safer

- **A file name cannot add headers to the app's answers.** A source whose file name held a line break (possible in a
  zip someone hands you) could, when you opened its original, add headers of its own to the app's answer, such as one
  that shows a "PDF" as a page of the app. Line breaks and other control characters are now left out of every header.

### Changed

- **Reading the new documents says what it changed.** When the documents added since a check are read, the progress
  line ends with what that did (*1 answer changed, 1 with new evidence*, or *nothing changed*), and each hypothesis it
  changed gets a small *answer changed* or *new evidence* mark; its tooltip gives the answer and the counts before and
  after.
- **A re-read excerpt names its model.** The note on an excerpt the AI read again says which model read it again and
  which read it first, in one line; the reminder that a re-read is still an AI's reading is in its tooltip.
- **The second opinion's mark is shorter.** It reads *2nd opinion differs: N*; its tooltip says how many excerpts.
- **Only the AI that works in a job shows.** The sidebar's work box and the AI run panel showed both the house (this
  computer) and the cloud (Claude) for every AI job, the one with no work in it as a dashed empty tile; it read as if
  both were at work. Now only the engine at work shows, and its half of the bar takes the whole width; a job for both
  still shows both, this computer on the left and Claude on the right.

### Fixed

- **A task the local model was answering when the app closed is answered after all.** It stayed held for good: neither
  the local model nor Claude Code took it again. Now its hold lapses after 30 minutes, as any other does. A failure of
  the local model's run other than Stop (a locked database, say) also lets its task go at once.
- **Stop and Remove in the queue panel leave alone a task a helper has just taken.** The tasks to remove were chosen
  before the removal began, so one that Claude Code took in between could be deleted under it.
- **A click on the sidebar's work box opens the work again.** *Reading excerpts with the local model* had no place of
  its own, so its box linked to the Overview: from the Overview, the click did nothing. It now opens the result it
  reads for. The same was true of a stronger model's second reading (now its result), *Answering the queue here*
  (Settings › AI), the comparison of the local model with Claude (Settings › AI), *Trying the codebook* (Codebooks),
  *Checking for retractions* (Bibliography) and the new reader's check of documents (Documents). A test now asks
  every kind of job the app starts for a place of its own.

### Privacy

- **Antigravity runs with a home folder and settings of its own.** ENLENS starts Antigravity with its own settings, in
  its data folder, never with yours: a permission you gave your own Antigravity, "run every tool without asking", your
  connectors and your AI credits no longer reach ENLENS's runs, and ENLENS no longer writes into your own Antigravity
  settings. Its settings allow only ENLENS's connector, and your telemetry choice is carried over. The set-up lists
  the permission line and work folder ENLENS 0.20.0–0.20.1 wrote into your own settings and offers **Remove them**
  (a copy is kept). On a Mac the sign-in is found where it is; where Antigravity keeps it in the home folder, it asks
  for one sign-in for ENLENS. Cannot change results.
- **ENLENS refuses to start an Antigravity without its sandbox switch** (or whose options it cannot read), rather than
  start it less closed in, and says so.
- **A tool Antigravity refused a helper is written in the run's report.** A helper only needs ENLENS's own tools, so
  an attempt to read a file or run a command suggests that text in a passage told it to (prompt injection). It did not
  run, and the run goes on.

### For developers

- Removed two functions nothing used (`tasks.mix_local_for`, `textrelations.as_json`) and a copy of
  `verdicts._graded` in `analysis`. A failed COMMIT now rolls back, so the thread's connection is not left inside a
  transaction. Invisible characters in `reader.py` and `textutil.py` are written as escapes.

### Not yet done

- The separate Antigravity home is tried on Windows only; a whole run in it, macOS, Linux and an account with bought
  AI credits are still to try.

## 0.20.2 (November 2026): Settings in one shape: five tabs, four cards for the AI, and every change saved as you make it

Settings follows one shape now. Its tabs are *AI*, *Checking*, *Documents*, *General* and *Technical*; which AI reads
your documents is four cards in two rows, the cloud above and this computer below, with one *API key* card for Claude
and the other providers; and every change saves as you make it, so there is no Save button left. Each setting keeps at
most one short line of help, with the rest behind the (?) beside its label, and what only an installer needs (model
names, server addresses, measuring tools) sits under *Technical*, folded to one line a card. Nothing about how checks
run changes.

### New

- **Settings › AI is four choices and only what the one you chose needs.** The picker is two rows: in the cloud,
  *Subscription* (Claude Code, Codex or Antigravity on your plan) and *API key*; on this computer, *Local model* and
  *No AI (demo)*. *API key* is one card for the Claude API and the other providers (OpenAI, Google Gemini, Mistral,
  Azure OpenAI, OpenRouter), with Claude first and marked *Recommended*. Under the picker you see only the chosen
  route's set-up, then *How the AI works* (how much thought, helpers at once, Fable), *Documents only a local AI may
  read* (with *Sharing the work* and the usage limit once a local model is chosen there), *Your Claude account and your
  documents*, and the work waiting, which now shows only with an agent on a plan or while work waits.
- **Every AI setting saves as you change it.** *Save* and *Save and test* are gone. Picking an API key, or another
  provider inside it, asks once, naming the company the excerpts go to and that the use is billed to the key; the yes
  is the choice (the *Allow cloud models* switch is gone with it). A local model and *No AI* save at once. *Test the
  connection* says in plain words whether the AI answers.
- **The technical parts moved to Settings › Technical**: the local model's server, addresses, model and reasoning
  (*The local model*), the models of a provider or an agent per kind of task and the Claude API's stronger model (*The
  provider's models*), and *Agreement between routes*.

### Settings

- **Settings has a tab for everyday things: General.** Notifications, updates (your version, *Check for updates*,
  *What's new*, which new versions to offer, *Quit ENLENS*), your data (the data folder, your projects, the list of
  what was sent to Claude) and help (*Copy technical details*, *Report a problem*) moved there from *Checking* and
  *Technical*. *Exploring* joined *Documents*. Old links to a section still open it.
- **Every change saves as you make it, and the page says so once.** The Save buttons and the "Saved as soon as you
  change something" lines are gone: a choice saves when you make it, a field when you leave it, and the right end of
  the tabs says *Saving…*, then *Saved*.
- **Shorter help.** Each setting has at most one short line under it; the longer explanation is behind the (?) beside
  its label.
- **Technical is a list of what is set.** Each card is one line, its name and its current value (*Seed 42*, *The
  recommended models*), until you open it; *AI model per task* is a table again on a computer screen, and search by
  meaning's server and model have their own card there, while *Documents* keeps its on/off switch and the download.
  Nothing about how checks run changes.
- **Which new versions to offer** is now *Stable* or *Early*.

### For developers

- `field()`, `switchControl()` and `rangeControl()` take `about: [title, text]`: a help mark beside the label
  (`.setting-head`). A table of a few short columns can be `.table-responsive-sm` (stacks under 600 px of its frame).

## 0.20.1 (November 2026): Local models that suggest, your own cloud provider in a team, and the concept map's names for everyone

A model on your computer now suggests, and you decide. ENLENS chooses the local model that fits your computer and
downloads it when you set it up; what it reads waits for your judgement with its suggestion beside it, instead of
counting by itself, and it starts only with its own *Start*, also when all the work is its own. In a shared project
each person reads with their own cloud provider (Claude Code, Codex, Antigravity or an API key), the owner may limit
the providers the team uses, and a new AI log says who ran which AI work. The concept map's group names now travel
with your team, and the map zooms.

### New

- **The concept map's group names go to your team.** Names you give the groups (and the AI's drafts and the names
  you used) now travel with the project, in a copy for a colleague, through the shared folder and a team's storage
  space, like the rest of its work. Each copy still finds its groups from its own counts, so a name goes to the group
  there that holds most of its concepts; one that fits no group is kept under *names kept for groups that are not on
  this map*. When two people name the same group, every copy shows the later name, and the group says *Also named “…”
  by …, date*, with *Use this one* in *Rename* and *Remove* beside it. A rename made after seeing a colleague's name
  replaces it; two changes made at the same time on two copies keep the later, and the other stays as a name of its
  own, so nothing a person typed is lost. Between two names for one group a person's comes before an AI draft. A name
  removed on one copy is removed on the others, unless someone changed it afterwards. A group named by a colleague says
  *named by* and their name; *Keep the name* keeps it theirs. A wrong clock cannot win for ever: a change made after
  seeing another is always dated after it, and a name dated more than ten minutes ahead waits.
- **Zoom on the concept map.** *Zoom in*, *Zoom out* and *Whole map* over the map; Ctrl or ⌘ and the wheel, a
  trackpad's pinch, and the keys **+**, **−** and **0**. Zoomed in, drag the map (or use the arrow keys) to move
  around it. Words grow more slowly than the map, and from twice the size on every concept's name shows. A downloaded
  picture is still the whole map.
- **The local model is chosen for your computer.** ENLENS reads the computer's memory, graphics card and free disk
  space and picks one of three tiers: the small K2 Horizon model (about 8 GB, or no graphics card), Qwen 3.5 4B (16 GB)
  or Qwen 3.5 9B (about 24 GB or more). One button, *Set up the local model*, downloads it; nothing is downloaded or
  started before. ENLENS sets its context length, switches reasoning off for checks and sends a fixed seed. The names
  show only under *Settings → Technical → The local model*, which also offers the tier's model to whoever set up an
  older one (that one keeps working; nothing is downloaded unasked).
- **A short answer form for the small model.** The small model could not finish a check (its quotes ran past the
  length limit). It now names the sentence of each excerpt that bears on the hypothesis, and ENLENS cuts the quote
  itself, so it is always in the excerpt.
- **Each person chooses their own cloud provider in a shared project.** Until now a shared project let Anthropic read
  only. Now a member's own Codex, Antigravity or API key reads the project's documents marked for cloud AI on their
  copy, for the providers they tick there. Those ticks are their own consent: they stay in their copy and never reach a
  colleague's (a colleague's new document or project file arrives without them). Which documents may go to cloud AI
  at all stays the team's, as before; the research log tells the team which providers a person allowed.
- **The owner may limit the providers the team may use.** Team › People and settings › *AI providers*: off by default;
  on, the owner ticks the providers (Anthropic only, say). The limit travels with the owner's other settings; a
  provider outside it reads none of the project's documents in anyone's copy, and work waiting for it says *The team
  uses Anthropic only (set by Anna): OpenAI reads none of this project's documents.* The app offers it to the owner
  alone; it is not signed yet, so a change in the owner's name that came in someone else's file is named as such in
  the research log.
- **The AI log.** From the research log's line under its title: one row each time AI work sent excerpts to a cloud
  provider, saying who sent them, to which provider, through which route and on which model, what kind of task, when,
  how many excerpts from how many documents, and what it was about (a link to the hypothesis, codebook, themes or
  document). Filter by person and provider. A colleague's rows arrive with the sync.

### Changes that can alter your results

- **The AI's link tasks propose *needs*, *shapes* and *clashes with*** (prompt `link-v2`), the kinds the text
  patterns and you could already give, each with a quote from both terms' passages, marked as the AI's and yours to
  accept, change or reject. Pairs judged again may get one of these kinds where they had *related* before; links
  judged earlier are not asked again.
- **Two names for one map group: the later is shown.** Before, the name that fitted the group best was shown; now a
  person's name comes before an AI draft, then the later one, so every copy of a shared project shows the same name.
- **A local model only suggests.** Every excerpt a model on this computer reads waits under *Awaiting manual review*,
  with the sentence it marked and the judgement it suggests (no certainty shown); only your judgements, and Claude's
  for documents Claude may read, set an answer. A check read only by a local model says *Waiting for your judgement*
  until you judge its excerpts; *Agree* takes a suggestion in one press. The checks list, the evidence map and the
  Excel rows agree. Checks made before keep their answers; the result says how many of the local model's judgements
  still count unreviewed. Under the AI mix *Mostly local*, Claude now reads every check of documents it may read after
  the local model, whose reading stays a suggestion. Can change results, for new checks with a local model.
- **Long local runs no longer fill the memory.** On a Mac, Ollama's MLX engine grew the 4B model from about 5 GB to
  12.7 GB over a long run. ENLENS now frees the model's memory when it has grown by about 1.6 GB, or when less than a
  fifth of the memory is free (it reloads in about 3 seconds), and lets go of an MLX model when the work ends.
- **Provider ticks a shared project brought from colleagues are cleared once.** In 0.19.19 and 0.20.0 a member's copy
  kept the ticks of whoever sent the project; they now count as consent, so on the first opening after the update
  ENLENS clears, once, the ticks in a shared project that you did not set yourself, and the Documents page says so:
  tick again what you allow. A colleague still on an older ENLENS allows Anthropic only in a shared project.

### Fixed

- **On Windows, *Read the theory* could answer "not allowed".** The draft of a codebook from theory was put in place
  while its reading looked at it, which Windows refuses; it is now written as the settings are, trying again for a
  moment.
- **A check could miss Codex or Antigravity when you allowed their company.** Allowing OpenAI or Google for a
  project while a check by queue looked again could take its excerpts for ones a document's setting keeps from every
  cloud AI and hand them to you for judgement for good, instead of to the agent. They now go to the queue.
- The search-word answer is bounded (at most 20 words of at most 60 characters), so a small model cannot write until
  its answer is cut off.
- The memory ENLENS reckons for a local model counts the memory it needs beyond its file and, on a Mac, what it grows
  by over a long run, so the advice no longer offers a model the computer cannot hold.
- **The connector chose excerpts for Anthropic whatever agent asked.** When Codex or Antigravity used ENLENS's
  connector in a chat (`open_check`, `more_passages`), the excerpts were chosen for Anthropic, so a document that
  allows Anthropic only could reach OpenAI or Google that way. They are now chosen for the agent's own company, and the
  ledger names it.
- **The local model no longer starts on a button that is not its own.** *Name the themes*, when every theme came from
  documents marked *Only a local AI*, started the local model at once; so did any other work only the local model may
  do (labels, links, group names of such documents) when another button asked for it. That work now waits for the
  local model's own *Start*, as it already did beside Claude's work, and nothing is loaded before. Work started by the
  local model's own button (*Read them now on this computer*, or *Start* in the Profile page's local panel) still needs
  no second click.
- **The Themes page says which AI names the themes.** It said "Claude, on your plan, reads the passages of each
  theme" even when their documents may only be read on this computer. It now names the local model when it is the one
  that reads them, and counts the themes each AI names, and those no AI may read, when they differ. The lines of the
  codebook from theory, a code's AI definition and the concept map's group names say the local model starts with its
  own *Start* too.

### Privacy

- **The ledger of what was sent now names who sent it and on which model**, so a team can trace AI results. A row a
  colleague's file says you sent, which your copy does not hold, is kept as read but names nobody. A colleague's work
  they have not shared shows only as *work not shared with the team*.

### For developers

- `concept_group_names` and `concept_group_quotes` left `sync.common.LOCAL_ONLY` for `OWN_RULES`, merged by
  `groupnames.merge` (new columns `person_id`, `changed_by`, `history_json`; removals as `sync_removed` rows of kind
  `group_name`; incoming rows checked by `groupnames.valid_row`; local changes dated by `groupnames.clock`).
- `evaluation` compares two runs' link answers pair by pair, a pair turned round read from its smaller term. The AI's
  `group_name` tasks stay local (`sharing.LOCAL_TASK_KINDS`).
- `pointing.py`, task kind `point` (prompt `point-v1`, local only: `tasks.answer_form` answers a check in it for the
  small tier); `schema.output_schema(kind, payload)`; `verifications.suggestion_json` (`verdicts.is_suggestion`,
  `tasks.mark_suggestions`); `OllamaBackend._guard`, `details`, `engine_version`, `p_yes`; `llm.let_go(runner=)`;
  provenance `runner`, `quantization`, `ollama`; `runs.engine_text`, the *Engine* column; `modeladvice.SMALL_MODEL`,
  `MEDIUM_MODEL`, `LARGE_MODEL`, `answer_form`, `older_model`.
- `teamproviders.py` (the owner's limit, key `team_providers` in `team_settings`), `ailog.py` (the AI log), new
  columns `ai_sent.person_id` and `ai_sent.model`; `GET/PUT …/owner/providers` and `GET …/ai-log` (docs/API.md).
  `access._Allow` applies the owner's limit where it applied the shared-project rule.

### Tests

- `tests/test_provider_allow.py`: allowing the company between two looks of the queue never hands the excerpts to
  the person.
- `tests/test_local_tiers.py` (no model loaded): the pointer form, K2's real answers from the bench replayed
  (`tests/data/k2_pointer_replay.json`), suggestions only in the result, the list and Excel, old checks, the memory
  guard on made-up `/api/ps` readings, the engine in provenance, and the result card in Node.
  `tests/test_model_advice.py` covers the tiers on made-up computers.
- `tests/test_local_gate.py`: an all-local gate waits for its Start; labels of local documents and theme naming wait
  until it is pressed; `themes.readers` counts who names the themes. `tests/test_views_codebooks_and_themes.py`: the
  Themes page's AI line for each case. The Profile page's local panel starts its job as the local model's own Start.

### Not yet done

- Group names' sync is tested with the same merge a project file goes through, not end to end through a real shared
  folder or storage space. A colleague's file may carry a third person's names (as it may carry their reviews), but it
  never changes a name you changed last.
- A downloaded picture of the map is always light, and the links found in the text are English only.
- A colleague on an older version of ENLENS counts the local model's readings in a shared project until they update
  (their copy does not know the mark that makes them suggestions).
- The lean the small model may suggest (from its probability of "yes") stays off until it is measured with opposites
  it writes itself; the GGUF builds of Qwen 3.5 are not benched yet; the AI run panel still names the local model.
- Not tried with a real team on two providers, nor through a real storage space or shared folder: only with two copies
  exchanging files on one computer.
- The sidebar offers the local model's *Start* only while no other job runs; otherwise it is on the job's own page.
- Work that asks the local model one request at a time (comparing the routes, following references) says "1 task
  waits" before its *Start*, whatever the number.

## 0.20.0 (November 2026): Codex and Antigravity, set up like Claude Code

You can now use Codex on a ChatGPT plan, or Antigravity on a Google account (free or paid), the way you use Claude
Code: ENLENS installs it, opens its sign-in and connects itself, and *Start Codex* or *Start Antigravity* answers the
work wherever it waits. Every set-up of something outside ENLENS, the agents and the API keys of every provider, now
goes step by step like the storage space's, and each provider's recommended models are applied by themselves. Claude
Code stays the recommendation; passages still go only to a company your documents allow. (The number 0.20.0 was used
for an hour on 15 November for the release now called 0.19.3; a copy installed in that hour is offered the next one,
0.20.1, instead.)

### New

- **Codex and Antigravity answer the queue on your own plan, as Claude Code does.** *Settings → AI → Subscription*
  now offers three agents: Claude Code (your Claude plan, still the recommendation), Codex (OpenAI, on a ChatGPT plan)
  and Antigravity (Google, on a personal Google account, free or paid: the recommendation without a paid plan). ENLENS
  installs the one you choose with its maker's own installer (after showing you the command), opens its sign-in (Codex
  signs in through your browser without a terminal; Antigravity opens one window, as Claude Code does), and adds ENLENS
  to it. Then *Start Codex* or *Start Antigravity* wherever work waits works like *Start Claude Code*: ENLENS starts
  the helpers in the background, each on its model, checks every quote, and stops them with *Stop* or when you quit.
  You can also type `$enlens-run <project>` in Codex or `/enlens-run <project>` in Antigravity yourself. Neither is
  measured with ENLENS yet, nor tried with real accounts: Settings says so. The first-run page offers them too.
- **Every set-up of something outside ENLENS works the same way.** The API keys (OpenAI, Google Gemini, Mistral, Azure
  OpenAI, OpenRouter and the Claude API) and the three agents are set up step by step in a dialog, like the storage
  space: one thing at a time, the address to open with a Copy button, the button waiting for the last step. A key the
  provider refuses is said so at once and not kept; the done step lists the models ENLENS applied and switches the
  route on in one press.
- **Work a provider may not read says so, and goes on once you allow it.** With Codex (or another provider) as the AI
  and documents that allow Anthropic only, a check no longer waits silently: it says "Codex reads only documents that
  allow OpenAI: 0 of 3 do", with *Allow OpenAI for this project*, and the same check continues after the press.
- **Recommended models, applied by themselves.** Every provider now gets ENLENS's three tiers (small tasks such as
  labels and links; judging excerpts; second opinions and hard cases) from its own current line-up: for example
  GPT-6 Luna, GPT-6.2 Sol and GPT-6.2 Astra on OpenAI, Gemini 3.5 Flash-Lite, Gemini 4 Hydrogen and Gemini 4 Carbon on
  Google's API, Mistral Small and Mistral Large on Mistral. The one in use follows the route you chose and
  the models your key or plan offers; a model you pick for a tier comes first. *How much thought* (Energy efficient,
  Balanced, Intelligence) now works for every provider: one tier lower or higher, and less or more reasoning effort
  where the model takes it. On a free Google account Antigravity offers Gemini 3.8 Flash only, so every task uses it.

### Changes that can alter your results

- **Another cloud provider no longer uses one model for everything.** Labels and links go to the provider's smaller
  model, second opinions and hard cases to its strongest, as on Claude. Can change results for projects that used
  *Another cloud provider (API key)* in 0.19.19.

### Privacy

- **The queue hands passages only to the company of the agent that takes them.** A document that allows OpenAI but
  not Anthropic reaches Codex and never Claude Code, and the reverse; *What was sent* records the provider and the
  agent for every passage. Choosing Codex or Antigravity asks you first, naming the company, as Claude Code did.
- **Each agent is closed in as far as it allows.** Codex runs read-only, without its command, web search and image
  tools, with only ENLENS's three queue tools and none of your own Codex settings. Antigravity's own tools cannot be
  switched off from outside: ENLENS starts it in an empty folder of its own, in its sandbox, adds one permission line
  (`mcp(enlens/*)`, after keeping a copy of your settings), marks its own empty work folder as trusted, and refuses
  to start it while it is set to run every tool without asking.
- **Each agent's consent says what its maker does with the text on that kind of account:** ChatGPT Plus and Pro may
  be used to train OpenAI's models unless *Improve the model for everyone* is off; Antigravity on a personal Google
  account while its *Enable Telemetry* setting is on. In a shared project only Anthropic reads, as before.

### Tests

- `tests/test_agent_cli.py`: the provider-gated queue both ways and after a change of route, set-up, sign-in and
  repair of both agents, the runner (start, stop, a reached limit, Antigravity's always-proceed refusal, stopping
  every run at quit), and the API, against stand-in `codex` and `agy` programs (`tests/fake_codex_cli.py`,
  `tests/fake_agy_cli.py`). `tests/test_providers.py`: the three tiers and the recommendations per provider, a
  refused key. `tests/test_provider_allow.py`: a held check waits with its reason and continues once OpenAI is
  allowed; a shared project ends with the reason. `tests/test_outside_setup_views.py`: the set-up dialogs in Node.

### Not yet done

- Codex and Antigravity are built against stand-ins that follow their documentation; neither has been tried with a
  real account (see the roadmap's *Left to try with real accounts*).

## 0.19.19 (November 2026): Other cloud providers, with your consent per provider

You can now use OpenAI, Google Gemini, Mistral, Azure OpenAI or OpenRouter with your own API key instead of
Claude. Each document says which cloud providers may read it, and by default that is still only Anthropic, so nothing
you have reaches another provider until you tick it. A model server on another computer now counts as a cloud
provider too: before, it could read every document that Claude may read.

### New

- **Another cloud provider, with an API key.** *Settings → AI* has a new main choice, *Another cloud provider (API
  key)*: OpenAI, Google Gemini, Mistral, Azure OpenAI or OpenRouter, each through its OpenAI-compatible chat API over
  HTTPS. It needs *Allow cloud models* and is refused on a local-only installation. The key is kept in the system's
  keychain (or a file only you can read), never in settings, a log, an error message, the record of how an answer was
  made or a *Move ENLENS to another computer* file. You pick the model from the provider's list (for Azure you type
  the deployment name and give the resource address), and may add a smaller model for labels and links. These
  providers are marked *not yet measured*: ENLENS's default models and routing were measured on Claude only.
- **Consent per document and per provider.** A document marked *Claude may read it* now lists which cloud providers
  may read it, **by default only Anthropic**, so every existing project means what it did. Set it for the project
  (on the Documents page) or per document (its AI setting), as tick boxes. Once another provider is set up, the page says *Cloud AI
  may read it*. A document that does not allow the main route's provider is read by the local model for restricted
  documents, or waits for your judgement. The ledger, the Documents page and the CSV (a new *Provider* column) say
  which provider read what. In a shared project only Anthropic may read such documents for now, and the app says why.

### Changes that can alter your results

- **A model server on another computer no longer reads *Claude may read it* documents until you allow it.** It counts
  as a cloud provider now (a known one by its address, otherwise *a server on another computer*). If you used one,
  its documents wait for the local model for restricted documents or for your judgement, until you allow it. Settings
  → AI and the Documents page say so in one line, with *Allow it for this project*. A server on this computer is
  unchanged. An embedding server on another computer embeds only the documents that allow it, in the same way.

### Fixed

- **A model server on another computer could read *Claude may read it* documents.** An address typed into the local
  server field that was not this computer (an OpenAI address, a lab's GPU server) was read as a local model and got
  every such document. It is now a cloud provider that each document must allow.

### Tests

- `tests/test_providers.py`: the hole above, existing projects unchanged, the work split per provider, relabelling,
  shared projects, the cloud backend's fields, keys and errors against an OpenAI-compatible stand-in in
  `tests/fake_servers.py`, and settings. `tests/test_providers_fixes.py`: a team merge keeps the stored settings, a
  remote embedder, the working-document floor, no redirect carries the key, labels follow a change of route. Node
  view tests for the wording switch, the provider tick boxes and the line about a server on another computer.

### Not yet done

- Codex CLI and Antigravity CLI through the task queue.
- Routing ladders and *Energy efficient / Balanced / Intelligence* per provider; measured defaults for other
  providers.
- The allowance does not travel with a team: shared projects allow Anthropic only.
- Tried only against stand-ins, not the real providers' APIs.

## 0.19.18 (November 2026): See what is sent while Claude Code works

*See what is sent* now shows what Claude Code is working on. Once Claude Code had taken every task that waited, the
window said that nothing was about to be sent, as if Claude Code were idle; it now shows the tasks it is answering,
word for word as they were sent, and says when a Claude Code started from ENLENS is still running with nothing in hand.

### Fixed

- **See what is sent no longer says nothing is sent while Claude Code is working.** Once Claude Code had taken every
  task that waited, the window said *Nothing waits for Claude Code now, so nothing is about to be sent*, which read as
  if Claude Code had nothing to do. It now shows the tasks Claude Code is answering, word for word as its helper
  received them, and says that nothing more waits. While a Claude Code started from ENLENS is still running with no
  task in hand, the window says so. Does not change results.

### Tests

- `tests/test_queue.py`: the preview shows the tasks Claude Code holds when nothing more waits, and the app's note
  while Claude Code still runs with no task. `tests/test_lib_see_what_is_sent.py`: the window's wording for tasks
  being answered.

### Not yet done

- The window does not refresh by itself while it is open: it shows the queue as it was when you opened it.
- Tried with the stand-ins of the tests only, not yet with a real Claude Code run open beside the window.

## 0.19.17 (November 2026): Stop starts over, and second opinions you can find

Stopping a reading now starts it over. When you stop *Read it*, *Read these*, *Read more excerpts* or *Search
with other words* before every model has read, the button comes back and nothing is left waiting for the local model,
so a document whose AI setting you changed meanwhile is read the way you now allow. And a second opinion is compared
only with a first reading: it no longer counts differences on excerpts nobody has read, and *Show them* takes you to
each excerpt where it differs.

### Fixed

- **A second opinion differs only from a first reading, and Show them finds it.** *Get a second opinion* also read
  excerpts no model had read yet (for instance those of a document still waiting for the local model, once it was
  switched to *Claude may read it*). With no first reading to compare with, each counted as a difference: the
  Hypotheses list said "second opinion differs on 7" and the result "judged 7 differently", yet no card on the page
  showed one, as such excerpts are not drawn as cards. A second opinion is now asked only of excerpts already read,
  and a second reading already made of an excerpt not read yet is no longer counted. Beside "judged N differently"
  under *Ask another AI model*, **Show them** now goes to each excerpt where the second opinion differs, one per click,
  including those you have already judged (which *Next to review* passes over). Cannot change results: a second
  opinion never changes an answer.
- **Stop puts a further reading back as it was.** When you stopped *Read it* (documents added since a check), *Read
  these*, *Read more excerpts* or *Search with other words* while its local model still waited for its Start, the
  excerpts of documents marked Only a local AI kept waiting on the result, with the local model's Start and *Judge
  them myself*, and the button that asked for them did not come back. Switching such a document to *Claude may read
  it* then changed nothing: only the local model could read its excerpts. Stop now takes back whatever no model has
  read in that reading, and the search words it added: the result shows *Read it* (or the button you used) again, and
  the next click follows each document's setting at that moment. What Claude has already read stays, and so does a
  judgement of your own. The first reading of a check is unchanged: stopped, its local excerpts still wait under the
  local model's Start. Cannot change results.

### Tests

- `tests/test_stop_resets_round.py`: a stopped *Read it* leaves no round behind and brings the card back; read again
  after the document is switched to *Claude may read it*, Claude reads it; the local Start still reads; Claude's part
  stays when only the local part waited; *Search with other words* stopped takes its words back.
- `tests/test_second_opinion_unread.py`: no second opinion of a part not read yet; an earlier second reading of such
  excerpts is no difference on the result or the Hypotheses list.
- `tests/test_views_result_and_documents.py`: *Show them* goes to each differing card in turn, judged or not.

### Not yet done

- Stopping a check's first reading still leaves its local excerpts waiting under the local model's Start (that panel
  is the only way to start them). A first reading whose documents were switched to *Claude may read it* meanwhile is
  still offered to the local model only.

## 0.19.16 (November 2026): The concept map's links and named groups, and roles for many documents

The concept map says more, and keeps what you give it. Links say that a concept *needs*, *shapes* or *clashes with*
another, each kind with its own line end; groups have names that stay between visits (drawn from their concepts, your
own, or drafted by the AI when you ask); and the map downloads as a picture. The Documents list sets the role of many
documents at once, retractions are found for works without a DOI, a comparison of your local model with Claude is kept,
and the validation report adds a person's judgements on a real project and the first runs of two local models.

### New

- **The concept map's links say more kinds.** Besides *leads to* and *is used instead of*, ENLENS now proposes links
  that say one concept *needs*, *shapes* or *clashes with* another, found in the text without AI ("X requires Y", "X
  depends on Y", "X influences Y", "X determines Y", "X conflicts with Y", "X is at odds with Y"), each marked *found in
  the text* until you accept it. A concept's card lists them under *What it shapes*, *What shapes it*, *What it needs*,
  *What needs it* and *What it clashes with*, and *Add a link yourself* offers them too. "X undermines Y" is now read
  as *leads to*.
- **The end of a link's line on the map says its kind.** A diamond for *is part of*, a filled arrow for *leads to*, an
  open arrow for *shapes*, a ring for *needs*, a cross for *is used instead of*, a bar across each end for *clashes
  with*, and a plain line for *is related to*. The legend shows each kind on the map with its line. *Is part of* and
  *is used instead of* no longer end in an arrow.
- **Groups have names, and keep them.** Each group of the concept map is named by its two most central concepts until
  you rename it, in the legend, on the map and in the new *Groups* section under the map. A name stays with its group
  between visits and when the groups are found again, as long as the group holds most of the same concepts; a group
  that changed by a third since it was named is marked *changed since it was named*, with *Keep the name*.
- **The AI can draft the groups' names, on request.** *Name the groups* only queues the work: nothing runs until you
  press *Start Claude Code* (or your local model's start) in its panel. The AI reads a few passages of each group, only
  from documents it may read, and gives a short name with a quote that is checked. Its name shows at once, marked *AI
  draft*, until you use it (*Use this name*, *Use all 4 names*) or rename it. Names you gave are never touched.
- **Download the map.** *PNG* (2,400 pixels wide) and *SVG* at the top of the Map tab save the map as a picture for
  slides and papers: title, what was counted, filters, the legend, the map and a foot that says what its marks mean.
  Always light on white; made in the page, nothing is sent anywhere.
- **Set the role of many documents at once.** In *Documents*, tick the documents and choose *Role* in the bar at the
  foot of the window: evidence, theory or your working documents. ENLENS asks once, marks them all and offers *Undo*,
  which gives each document the role it had. The research log keeps one entry for the batch, naming the documents.
  A *Non-scientific* mark stays as it is; in a shared project a Member's marks are proposals, as one document's are.
  Theory and working documents are left out of what counts, as before: can change results made from now on.
- **Retractions are found for works without a DOI too.** *Check for retractions* now looks a work of your bibliography
  up by its title, first author's family name and year when it has no DOI (a published kind of work with a title of
  three words or more). A match is accepted only when the title is (all but) the same, the year is within one, the
  first author is the same and no other work fits. Its notice shows with *Found by title*, the matched work and its DOI,
  and a quiet *Not this work* button (with Undo): a rejected match is hidden and not proposed again. The claim card says
  *found by title* beside such a notice. A lookup changes no result and no judgement.
- **Agreement between routes is kept.** Each comparison of your local model with Claude that runs to its end is now
  saved, with its date, in the project on this computer. Under *Settings → AI → Agreement between routes*, *Earlier
  comparisons* lists them (the kind of task, how many were compared, kappa, the share that agree, the two models and the
  ENLENS version), and a new result shows kappa beside the last one of the same kind. The list stays on this computer:
  it does not travel to colleagues. Cannot change results.
- **The validation report: right answers from a real project, labelled by a person.** `enlens validate person
  --project <name>` takes what you decided in one of your projects as the right answers: each excerpt an AI judged
  that you then judged yourself, and each code an AI gave that you accepted, changed or rejected (with the codes you
  added where the AI had labelled). The AI's answers in that project are scored against them, by model, and `enlens
  validate report` shows them beside the invented gold set, labelled as a person's judgements on a real project, with
  how many and the date. Only what you decided counts: an answer you left alone, or a comment without a judgement, is
  not a right answer. No AI is used, and the file holds no document text. Cannot change results.
- **A local model's run beside Claude's.** A validation run answered by a model on this computer is now named after
  that model (not "local model server"), and `enlens validate report --latest` sets the newest run of each route side
  by side before giving each in full.
- **Two local models measured on the gold set (17 November 2026).** Each answered the same 30 hypotheses and 110
  passages twice, through the app's own queue, reasoning off. **Qwen 3.5 4B**: the right verdict for 47% of the
  hypotheses (26 of 30 finished; kappa 0.35), 93% of code decisions right (kappa 0.65), and the same verdict in both
  runs for 87%. **K2 Horizon 0.9B** finished none of its checks: on every passage it wrote a whole-sentence quote,
  so each answer ran past ENLENS's length limit and was refused; 89% of its code decisions were right (kappa 0.40).
  Claude Code's run of 13 November: 93% and 99%. So a small local model labels passages fairly well, but should not
  decide a check on its own (roadmap I6). The report is attached to the release.

### Changes that can alter your results

- **More links are proposed from the text.** Making the glossary again proposes *needs*, *shapes* and *clashes with*
  links where the sentences state them, and proposes *leads to* for "undermines". They count only once you accept
  them.

### Fixed

- **The validation report no longer counts an unfinished check as finding nothing.** *Found evidence or not* is now
  over the finished checks only, and the routes side by side say how many were finished.

### Privacy

- **What leaves the computer in a retraction lookup grows by one thing.** Besides DOIs, the title, the first author's
  family name and the year of each bibliography work without a DOI go to Crossref, one request per work, only when you
  press *Check for retractions* (or run `enlens retractions --check`), and never under local-only. A work whose
  document is marked *No AI*, or is one of your own drafts (a *working* document), is left out, and so is every document
  that is not a work of the bibliography: its title may be a file name or a private draft. No name, email address or
  project name is sent.
- **Group names stay on this computer.** They are not shared with a team or sent in a copy for a colleague. The
  passages the AI reads to name a group follow each document's AI setting: a document marked *No AI* is never sent, one
  marked *Only a local AI* only to the local model.

### For developers

- New task kind `group_name` (prompt `group-name-v1`, Haiku then Sonnet, helper `enlens-namer`), new module
  `groupnames.py`, tables `concept_group_names` and `concept_group_quotes` (in `sync.common.LOCAL_ONLY`), routes `POST
  …/concept-map/names` and `POST …/concept-map/name-groups` (job `group-names`); link relations `needs`, `needed_by`,
  `shapes`, `shaped_by`, `clashes`.
- `validation.collect_person`, `write_person`, `latest_person`, `score_person`, `person_markdown`, `latest_runs` and
  `to_markdown_many`; run files carry `"local"`; person files live in `tools/validation/runs/person/`.
- `docrole.set_roles` and `PUT /api/projects/<p>/document-roles` (`{doc_ids, role, why?}`): one role for many
  documents, by the rules of one, with one research-log entry (`subject_kind` "documents", `data.was` per document).

### Not yet done

- Group names are not shared with a team in this release: each person's names stay on their own computer.
- The links found in the text are English only, as before.
- The downloaded picture is always light; there is no dark version.

## 0.19.15 (November 2026): No model starts without your click, and Team back under the project

No AI model starts, or even loads into memory, until you press its own Start: ENLENS no longer starts Ollama
when it opens or when the Settings card is drawn, and Stop frees the model's memory at once instead of 15 minutes
later. Team is back under the project's name, as a small line with the team's state that opens the Team page. The AI
run panel's split bar lies along its top edge, and a stopped job's panel goes. No change alters your results.

### Changed

- **No AI model starts, or even loads, until you press its Start.** ENLENS no longer starts Ollama when it opens,
  and the *Settings → AI* card no longer starts it by itself when it is drawn: *Start Ollama* does, and so does the
  first Start of a local model, which starts Ollama first when it is not running. Search by meaning still starts
  Ollama when it needs it. Results do not change.
- **Stop frees the model's memory at once.** A job's *Stop* lets go of the local models it loaded, and *Stop* on the
  local side lets go of the local model once the item in hand is done, instead of Ollama keeping them in memory for
  15 more minutes. Only models Ollama holds are let go of; nothing is loaded to be unloaded. A job that ends by itself
  keeps its model, so the next one starts quickly.
- **Team is back under the project's name.** The sidebar's *Team* entry in the *Project* group is gone again: as
  before 0.19.7, a small line joined under the project switch says *Team* and, in a project with a team, its state
  (*synced 15:44*, *3 new*, *syncing now…*, *offline*). It works as the entry did: it is always there while a project
  is open, it opens the Team page (the set-up without a team; *Activity* and *People and settings* with one), and it
  turns soft teal while you are on that page. Nothing opens in the right-hand panel, which stays the research log's.
- **The AI panel's split bar runs along its top edge, and a stopped job's panel goes.** The thin bar over the two
  sides (this computer on the left, Claude on the right) was drawn as a pale band inside the frame, and its halves
  followed the two sides' columns, so an empty seat threw it off. It now lies along the very top edge, 3 px thick like
  the bar in the sidebar, its two halves over the two halves of the panel at every size. When you press Stop, the
  panel disappears (both sides and the bar) instead of staying on screen saying *Stopped*; the page says it once,
  quietly. This holds also for a job stopped between two items, which keeps what it had done (a job's view now says
  `stopped`). Does not change results.

### For developers

- `ollama_setup.wake(url)` starts Ollama for model work a person asked for; `OllamaBackend.wake()` and
  `OllamaEmbedder.embed` call it once, only on the real connection. `llm.USED` is the job's set of local models
  asked (`note_used`), `llm.let_go(models)` unloads those Ollama holds. `launcher.start_ollama` is gone;
  `--no-start-ollama` is still accepted and does nothing. Tests never start the real Ollama (`conftest.py`).
- `lib.js` `teamLine({ id })` takes the place of `teamEntry()`; `views/team-entry.js` is now `views/team-line.js`
  (`initTeamLine()`). `index.html` keeps the plain line inside `#project-switch`, and `renderProjectSwitch()` keeps it
  across redraws and hides it while no project is open. The router marks it current like an entry (`setNav`).
  docs/DESIGN.md 5.1 and the design reference page show it under the project switch.

### Not yet done

- Tried with stand-ins only: that Stop removes the model from Ollama's list (`/api/ps`) was not checked against the
  real Ollama, and the panel bar's teal, amber and grey states were not looked at in the real app.
- The sidebar's work box offers a plain *Start* when only the local side waits; it looks like Claude Code's Start.
  Whether it should name the model (*Start K2*) is left open.
- "Name the themes", when every theme may only be read by the local model, still starts the local model on that one
  click, as designed in 0.19.13; search by meaning still loads its embedding model by itself.

## 0.19.14 (November 2026): Claude Code is asked for once, and Enter confirms once

Two fixes you notice: once Claude Code has answered its part of a check, the AI run panel and the sidebar stop
offering Start Claude Code while the local model reads its own part; and pressing Enter to confirm removing a project
no longer opens the dialog again. Behind them: many new tests (the pages now run in Node), a much shorter roadmap, and
a bench that measured local models against Claude. No change alters your results.

### Fixed

- **Once Claude Code has answered its part, nothing asks for Claude Code again.** Reading more excerpts of a check
  that also has excerpts marked Only a local AI: Claude Code answered its part in seconds, then the local model read
  its own for a few minutes. All that time the AI run panel still said one task waited for Claude Code and offered
  Start Claude Code. The sidebar could offer it too, until the local model began. Each press started a run that found
  nothing to do. The cause: the job's last "waiting for Claude Code" report stayed its newest word. The wait in the
  queue now says when it is over, and the panel lets the project's queue decide whether anything still waits for
  Claude Code.
  Tests: `tests/test_answered_queue_not_asked_again.py` (the panel runs in Node).
- **Enter in a "type the name to confirm" box no longer opens the box again.** Removing a project (or emptying one)
  with Enter instead of the button did remove it, but the same key press then reopened the dialog, empty, as if it
  had not worked. The same key press no longer reaches the page behind the dialog, here or in ⌘/Ctrl+Enter of a
  dialog's text box.

### For developers

- **A bench for local models (`tools/localbench`).** It measures how well a local model reads evidence before ENLENS
  gives it a role: 45 checks from the green hydrogen pilot, each answered several times through the app's own prompt,
  scored against Fable's review of the 30 real claims. Qwen 3.5 4B got 57% of statuses right, Opus 52%, Sonnet 35%
  and K2 Horizon 0.9B 27%; the local models' mistakes are confident ones. The roadmap's new item I6 (local model
  tiers chosen for you, suggestions only) rests on it. Not part of the app; its data stays out of git.
- **The roadmap keeps only what is left.** `docs/ROADMAP.md` is cut back from about 1,000 lines to 100: what is still
  to build (the rest of the concept map, the role in the Documents bulk bar, a validation run on a local model, kept
  agreement between routes, retractions without a DOI), what is still to try with real accounts and a real team, and
  what was parked or decided against. Every built item is described in this changelog and the manual; the full
  earlier roadmap is in the git history.
- **`docs/MODEL_CHOICE.md` says how good the defaults are.** It no longer waits for runs that were never made: it gives
  the defaults (with the theory and code-definition kinds, the thought setting and the AI mix), the first validation
  run's figures, what is not measured yet, and the ways to measure a model on your own documents.

### Tests

- `tests/test_local_gate.py::test_local_start_and_stop_endpoints` no longer fails now and then on a slow runner: it
  waited only until the first of a job's two local parts was queued, and could read 2 waiting instead of 3.
- **A fixed test for each of four 0.19.0 sync defects, and views run in Node.** The sync defects have a test that pins their fix, and the 0.19 features are tried across two copies of a project. A small helper (`tests/_views.py`) runs the front end's views and `lib.js` in Node, so the 0.19 pages, the AI run panel and the local model's panel are tested as a person sees them. New tests also cover the 0.19 routes, local-only documents and the theory framework draft; stale skips and assertions that could not fail were removed.

## 0.19.13 (November 2026): The AI run panel: two sides, and the local model's own Start

Wherever AI works for you, you now see the same panel, and you can tell at a glance who is working: this computer on
the left, Claude on the right. Until now each page showed AI work its own way (a panel here, a line there, a toast or
a spinning button elsewhere), and a check that also read documents marked *Only a local AI* started your local model
by itself. Now Claude and the local model each wait for their own Start, so you decide when each one runs.

### New

- **One panel for every place where AI runs: this computer on the left, Claude on the right.** A check, reading
  more, a second opinion, naming themes, judging pairs, labelling, following references, reading a theory, drafting a
  definition and the tests in Settings all show the same AI run panel, in full, in a card or as the sidebar's row.
  Each engine has its seat: the house on a solid tile at the left, the cloud on a hollow tile at the right, and one
  split bar along their top shows how far each has got. A seat whose engine has no work in this job stays empty and
  dashed, so you can see at a glance that nothing in it goes to Claude (or that no model on this computer reads it).
  Each side says its state once (*Waits for you*, *At work*, *Paused*, *Needs you*, *Done*), and the panel's head
  breathes slowly while it waits for you and flows once in 15 seconds while something works. Nothing of the Claude
  Code panel or the local-model panel is lost: Start Claude Code, Thought, the helpers, the command to type and See
  what is sent are in one fold that names your choices; the memory the model needs against what is free, Start it
  anyway and Judge it myself are where they were. The running model's figures are one quiet line with a small graph
  of its last 30 seconds.
- **Two parts, two starts.** When a job has work for both engines, both sides wait with their own Start: the model
  on this computer starts only when you press its Start (one press covers the job), and it has its own Stop beside
  the job's. The sidebar's row shows both engines; when both wait, it offers Open, which takes you to the panel.
- **The local model starts only when you press its own Start.** In work that Claude also does (a check, labelling
  passages, naming themes, judging pairs of terms, reading theory documents), the documents marked *Only a local AI*
  and the AI mix's share used to be read by your local model as soon as the work began. Now starting Claude and
  starting the local model are two separate clicks: the local part waits beside Claude's, says how much waits and
  whether this computer has the memory for the model, and nothing loads the model until you press its Start. One
  Start covers the whole job; the local model then reads beside Claude, and its own Stop lets it finish the item in
  hand and wait again. Work only the local model does, started by its own button, still needs one click.
- **At your plan's usage limit, "Carry on with the local model" offers its Start** instead of starting the local model
  by itself.

### Changes

- **Every button that asks the AI for work follows one rule.** The play icon first, a verb and what it works on, and
  *Uses the AI* after it: *Check* (no more flask), *Name the themes*, *Judge the proposed pairs*, *Judge this pair*,
  *Propose other wordings*, *Label 33 passages*, *Read this again…*. Only a panel's own *Start Claude Code* or
  *Start qwen3.5:9b* names an engine. Labelling a code again, drafting a definition and answering the queue's share
  for your local model now show their progress and a Stop in the panel, where a toast or a button's spinner was.
- **Settings › Technical › Test a model** says in one sentence where the test tasks go (it said both that nothing is
  sent and that the Claude API is billed).

### Fixed

- **A check stopped while only its local excerpts were left is kept**: Claude Code's part is no longer thrown away;
  the excerpts wait for *Read them now* on the result.
- **Too little memory no longer ends the local part.** It waits, with the numbers, for *Start it anyway*, in the same
  job.

### For developers

- `aiRun()` (views/progress.js) with `aiSide()`, `aiSides()`, `aiSeat()`, `aiStart()`, `aiButton()` and `inStep()`
  (lib.js) draw the panel; `ProgressPanel`, `MiniJob`, `jobCard({ ai: true })`, `queueNotice()`, `localPanel()` and
  `memoryRefused()` keep their names on top of them. `startClaude()` is gone (Claude's live side replaces it). The
  classes `.queue-notice`, `.notice-local` (the notice kind `"local"`), `.lp-*`, `.mini-job`, `.model-line`,
  `.work-rail`, `.work-cloud`, `.start-claude`, `.sc-start`, `.sc-running` and `.sc-nudge` are retired (the nudge is
  `.ar-nudge`). The panel reads `job.local` (the local part's gate) when the server sends it, and works without it.
- Each job has a local gate (`localgate.py`): `job.local` in the job's view (`gate` wait/go/force, `waiting`, `noun`,
  `model`, `memory`, `problem`), `POST /api/jobs/<id>/local/start` (`{"force"}`) and `/local/stop`, and
  `progress.model = {"who": "local", "phase": "ready"}` while it waits. `GET …/queue`'s `at_limit` gains
  `offer_local`; `POST …/queue/run` takes `{"local": "limit"}`. The command line and the connector have no gate.

### Tests

- `tests/test_local_gate.py`: the gate waits for its Start, Start it anyway, the local Stop after the item in hand, a
  memory refusal that waits again, labels and a check by queue in real jobs, an all-local job in one click, the
  endpoints, and the offer at the plan's limit; also that local items are counted from the start, a read counts
  down, the head says what waits, and what a stopped check kept.
- `tests/test_ai_run_panel_fixes.py`: the real panel, run in Node: no button replaced while both engines run, the
  local count, the Stop of the local model mid-read, the start-button rule, and *Run the test* enabled again.

### Not yet done

- Tried with stand-ins only, not with a real signed-in Claude Code or a real local model.
- With both seats waiting, the panel's head still says *Waiting for Claude Code…*.
- While Claude Code works on other tasks of the project, a local seat short of memory may say *Waits for you* for a
  while before *Needs you*.

## 0.19.12 (November 2026): Highlight what matters when you judge by hand

When you judge an excerpt yourself, you can now mark the words that matter just by selecting them, as the AI marks
its quote. A user judging excerpts by hand wanted the same highlight the AI gives; until now the way to it was hidden
in a tool made for replacing the AI's quote. And if you chose *Judge it myself* rather than start your local model,
you can now change your mind: *Let the local model read them* hands the excerpts you have not judged back to it.

### New

- **Highlight the words that matter on an excerpt you judge yourself.** On a card under *Awaiting manual review*,
  selecting words in the excerpt highlights them at once, as the AI's quote is highlighted: dashed until you choose a
  judgement, then saved with it and marked *Highlighted by you*; it goes into the exports and the highlighted copies
  as your quote. A selection that cuts a word keeps the whole word, and one that crosses a line end is found too.
  *Pick from a list* still offers the sentences for the keyboard; *Remove the highlight* takes it off. Before, the way
  was *Quote another sentence … Use it*, made for replacing the AI's quote. Changes no results.
- **Changed your mind: let the local model read them after all.** When you chose *Judge it myself* rather than start
  the local model, *Awaiting manual review* now offers *Let the local model read them*: the excerpts you have not judged
  wait for the local model again and it starts at once (with too little memory free, the usual *Start it anyway*
  question comes, and *Judge it myself* is offered again). What you judged meanwhile stays and still counts over the
  model's judgement. Excerpts no model may read are not offered. Can change results: the local model's judgements
  count for the excerpts you had not judged.

### Fixed

- **A card no AI read no longer says "You agreed with the AI".** Your judgement of an excerpt awaiting manual review is
  shown as *Your judgement*. Changes no results.
- An excerpt that waited for you and is then read by a model no longer shows a "read again" note with an empty earlier
  reading.

### For developers

- `POST /api/projects/<p>/hypotheses/<hyp_id>/local-again` (`claimcheck.local_again`): the parts handed to the person
  by *Judge it myself* (rows with `prompt_version = "by-choice"`) wait for the local model again; rows the person judged
  or commented on are kept. Refused (400) without a local model. `views/result.js` `selectionPlace(text, q)`: where a
  selection is in an excerpt, widened to whole words.

### Tests

- `tests/test_manual_highlight.py`: the way back and the model's reading after it (your judgement and quote kept, no
  "read again"), excerpts no model may read stay with you, a highlight that cuts a word, the page's wiring and
  `selectionPlace` in node.

## 0.19.11 (November 2026): Your private work on both of your accounts, and codebooks for the whole team

If you work on two computers, each is an account of its own in a team, and until now your private hypotheses,
themes, codebooks and notes stayed on the computer where you made them. With a storage space, the two accounts can now
send each other their private work, once each has agreed on its own computer; nobody else can read it. Codebooks made in
a team project are now shared with the team as they are made, and the owner can set a default codebook for the whole
project on the Team page.

### New

- **Your private work on both of your computers.** If you use two computers, each is an account of its own in the
  team, and the owner can mark both as you. With a storage space, *Team* › *People and settings* now has a card
  *Your other account*: press *Send my private work…* on one computer and then on the other, and your private checks,
  sets of themes, codebooks, notes, research log entries and links between terms go between the two from the next
  rounds, while staying private. Either computer can then share or take back what the other made (the computer that
  made it carries it out at its next round, so colleagues see it shared by its maker). Each computer can
  stop it at any time (*Stop…*); what already arrived stays. On a plain shared folder it is not offered. Does not
  change results.
- **A team's codebooks are shared as they are made.** In a team project, the owner's new setting *Codebooks made in this
  project are shared with the team* (Team › People and settings, *Codebooks* card; on by default) shares a codebook kept
  in the project as soon as anyone makes it (fresh, from themes or theory, a copy, a CSV or REFI-QDA file), from their
  own copy; the research log says it was the team's setting. Codebooks made before stay private: their maker sees one
  quiet line on the Codebooks page, *2 of your codebooks in this project are private:* with *Share them*. Anyone can
  still unshare one of their own. Turned off, nothing is taken back and new codebooks are private again. Codebooks kept
  with all projects are not covered.
- **A default codebook for the whole project.** On the same card the owner can choose the *Default codebook for this
  project*: a codebook that ships with ENLENS, or one of the project's shared codebooks (the owner's own private one is
  shared when chosen). It reaches every copy with the next round or file and takes the place of each computer's own
  setting in this project: the Profile page, a document's Codes panel and the codes new documents get. A page's own
  codebook picker still lets anyone look with another one. Settings › Exploring says *This project uses the team's
  default*; your own setting still holds in your other projects, and wherever the team's codebook has not arrived yet.
  Can change results: new documents get the codes of the team's default codebook, not of your own setting.

### Safer

- Only the owner of the time can set either setting: a copy counts a setting only when its writer owned the project
  when they wrote it, as with roles. A file that carries a setting in the owner's name, which the owner never wrote, is
  refused in the owner's copy and answered there, so the other copies follow the owner again.

### Privacy

- **Your private work reaches only your other account, and only with its own consent.** The owner's mark that two
  accounts are one person sends nothing: each account must turn it on itself, on its own computer, and both must be
  in the team. Before turning it on, both computers show a check code made of the two accounts' keys: the same code on
  both means the account is really your other one. The work is locked with a key made for each file, which only your
  other account's own key opens: colleagues cannot read it, and the storage company sees only that a file was written
  and its size. What arrives stays private there and is never sent to colleagues, in the shared folder, the storage
  space or a zip. It stops by itself when either account leaves or is removed, or the owner no longer marks both as
  you. A private item of someone else's in your copy is shared only by a mark in its owner's own file, so no member can
  publish it by writing a mark in theirs. If the team's list of members gives your account other keys than your
  computer's own, nothing goes, and the card says so.

### For developers

- `sync/selfsync.py` (its docstring has the threat model): statements in `parts/<part>/m/pair.json`, private bundles in
  `parts/<part>/p/<stream>.<number>` sealed to the other account's X25519 key; `PUT`/`DELETE
  /api/projects/<p>/space/self-sync`, and `"self_sync"` in `GET …/shared-folder`. `sharing.state`, `sharing._may`,
  `sharing.receive`, `merge._may_replace` and the note and research log rules treat the two accounts as one maker
  while the pair holds. Older copies leave the new files aside (`formats.py`).
- `teamcodebooks.py`; the table `team_settings` (one row per setting and writer, merged like `roles` in
  `sync/owner_merge.py`); `GET`/`PUT /api/projects/<p>/owner/codebooks`; `frameworks.chosen` asks for the project's
  default first; `/api/state` has `profile_framework_team`, and `GET …/codebooks` a `team` line. A copy of an older
  ENLENS leaves the new table aside, so the sync format is unchanged.

### Not yet done

- A codebook or a link between terms removed on one computer is not removed on the other.

## 0.19.10 (November 2026): ENLENS sees Ollama on Windows

ENLENS now notices Ollama on Windows as soon as it runs. A user installed Ollama from the local-model card, and
the card stayed on "Starting Ollama…" while Ollama was running and answering all along. The card now moves on to
downloading a model, and every request to a local model on Windows is about two seconds quicker.

### Fixed

- **On Windows, ENLENS sees Ollama when it runs.** After *Install Ollama* the card stayed on "Starting Ollama…", and
  after a reload on "Ollama is starting…" until its minute ran out, although Ollama was running. Windows looks
  "localhost" up as IPv6 first, Ollama listens on IPv4 only, and Windows takes about two seconds to say nothing
  listens there: longer than ENLENS's quick look for a running model server. ENLENS now asks 127.0.0.1 first for
  any model server on this computer, which also takes about two seconds off every request to a local model on
  Windows. When Ollama answers already, the card no longer leaves the install's "Starting Ollama…" bar in place.

### Tests

- `tests/test_localhost_ipv4_first.py`: localhost goes to 127.0.0.1 first with the request kept whole, a server on
  IPv6 alone is still reached, a timeout is not tried twice, other addresses are untouched, and the quick look finds
  a stand-in Ollama listening on 127.0.0.1 only.

### Not yet done

- The cause was confirmed on a real Windows PC (Ollama 0.40.16 answered at 127.0.0.1 while the card said it was
  starting); the fixed card has not yet been tried there.

## 0.19.9 (November 2026): Hear when your work has finished

ENLENS now tells you, in your computer's own notifications, when work you started has finished. A user found that
closing the browser while a local model works leaves it a good deal more memory, but then had no way to know when it
was done. ENLENS keeps working with the browser closed, and a click on the notification opens it again.

### New

- **ENLENS tells you when work has finished.** Work you started that took more than 20 seconds (a check, documents
  being added, your local model answering the queue) sends a notification from your computer when it has finished,
  or stopped with a problem. So you can close the browser while a local model works, which leaves it more memory:
  ENLENS keeps working, and a click on the notification opens it again. By default it comes only when no ENLENS tab is
  the one you are looking at; Settings › Checking › *When work has finished* also offers *Always* and *Never*, and
  *Send a test notification*. On a Mac it comes from ENLENS itself (a small notifier app ENLENS makes once, in
  ~/Library/Application Support/ENLENS/Notifier), and the first one asks whether ENLENS may send notifications; on
  Windows it is a toast under ENLENS's name; on Linux it goes through notify-send. Does not change results.

### For developers

- `gui/notify.py`: the job listener and the senders. `POST /api/notify/test`; the setting `notify` (`away`, `always`,
  `off`); the page sends `X-Enlens-Seen: 1` while its tab is visible and focused. `ENLENS_NO_NOTIFY=1` switches them off
  for the process (`tests/conftest.py` and `tools/dev_server.py` set it). On macOS the notifier app holds only a few
  lines, since macOS asks for permission again whenever it is made anew; `notes.sh` beside it decides what to show,
  and a `.wake` mark tells ENLENS's own openings from a click. On Windows a click opens `enlens-open:`, registered for
  this account, which runs the icon's command.

### Tests

- `tests/test_notify.py`: which work tells the person (stopped work never says *Finished*, time waiting for its turn
  does not count), a tab in front, the test button, the macOS notifier made for real on macOS and its `notes.sh`, the
  Windows toast script run for real on Windows without showing anything, and the Linux fallbacks.
- Tried by hand on macOS 27 and on Windows: the notification shows under ENLENS, two close together both show without
  ENLENS opening by itself, and a click opens ENLENS.

### Not yet done

- On Linux, a click on the notification does not open ENLENS, and it has not been tried on a real Linux desktop.

## 0.19.8 (November 2026): Judge it yourself instead of starting the local model

When a few excerpts wait for your local model, you no longer have to start it: *Judge it myself* hands them to you,
and they wait under *Awaiting manual review* while no model reads them. A user did not want to load a model that needed
more memory than was free for a single excerpt, and the panel offered only *Start* and *Start it anyway*. This release
also keeps the result page where you were as you judge, keeps the local model's thinking line inside its card, and
drops a *more…* that showed nothing more.

### New

- **Judge it myself, instead of starting the local model.** When excerpts of documents marked Only a local AI wait for
  your local model, the panel on the result now offers *Judge it myself* first, then *Start <model>*, in place of
  *Start it anyway* (two Starts side by side read oddly; *Start it anyway* is still offered if Start is refused for
  memory). The excerpts then wait for you under *Awaiting manual review*, each tagged so and saying you chose it; no
  model reads them. Every excerpt that waits for your judgement now carries the *Awaiting manual review* tag, with its
  reason. Can change results only through the judgements you give.

### Fixed

- **The local model's thinking line stays inside its card.** The latest words it streams wrap onto a second line at
  most, then end in an ellipsis; on one long line they pushed the box out past the card's edge.
- **No "more…" or "less" on an excerpt the card already shows whole.** It changed nothing but the links under it;
  such a card's ways into its document (open it at this place, the original file, a highlighted copy) are under
  *Details* now.
- **Judging an excerpt no longer takes you up the page.** The result page sorts its excerpts by judgement, and after
  you judged one the page used to follow the card to its new place, so you had to scroll back down to the ones still
  to review. Now the screen stays where you were: the card's old place says where it went (with *Show it*), and the
  next excerpt comes up right under it. *Undo* and *Show it* still take you to the card. Changes no results.

### For developers

- `POST /api/projects/<p>/hypotheses/<hyp_id>/judge-local` (`claimcheck.judge_local_yourself`): the local parts of a
  check go to the person, their rows marked `prompt_version = "by-choice"`; results carry `by_choice`.

### Tests

- `tests/test_judge_local_yourself.py`: the excerpts go to the person and stay out of every later local read, the
  judgement counts, excerpts no model may read are not `by_choice`, and the page's buttons, tag, "more…" rule and the
  two-line thinking line.

### Not yet done

- Once handed to you, the excerpts cannot be given back to the local model from the page.

## 0.19.7 (November 2026): A team you can find and set up step by step, and a calmer research log

Working together now has a place of its own. *Team* is in the sidebar and opens the Team page from anywhere; without
a team, that page asks what you came to do (start a team, join a colleague's, or send the project once as a file)
and sets up a storage space one step at a time. The research log is a place of its own too, with a calmer page, and
the panel beside the page holds the log only. A new user who was asked to share a project could not find where,
nor tell which of the choices was theirs: this release is the answer to that.

### New

- **Team and Research log are places in the sidebar.** The sidebar now reads *Overview*, then *Project* (*Documents*,
  *Research log*, *Team*), *Explore* and *Check*. *Team* opens the Team page from anywhere, also in a project that has
  no team yet; in a project with one, its entry says the team's state at its end (*synced 15:44*, *3 new*, *offline*).
  The research log is no longer a tab of the Overview, and the Team is no longer a tab behind the *Research log*
  button: the panel beside the page holds the research log only, and its button is now called *Write in the log*. The
  project menu no longer has *Manage the team*. Changes no results.
- **The Team page says what you came to do.** Without a team it has three cards: *Start a team for this project*,
  *Join a colleague's team* and *Send it once, as a file*. Where the team's shared work is kept is four choices named
  by what they are (*A storage space at Backblaze*, recommended; *Your institution's drive*; *A storage space at
  Cloudflare*; *A folder you already share*), with one button that says what it starts (*Set up at Backblaze…*). A
  colleague's shared folder that is already on your computer is offered first. Joining from the Team page asks where
  the team's project goes: a new project (the usual answer) or this one.
- **A storage space is set up one step at a time.** The dialog shows the whole way as numbered steps, opens one at a
  time, and each goes on in your own words (*I have an account*, *I see the key*). What cannot be changed later
  (Backblaze's region) and what an app password opens are notices, not small print. The main button waits for the last
  step and says so. Escape or a click beside the dialog asks before it closes once you have begun, and the dialog opens
  again at the step you left (never with what you pasted). After a Backblaze set-up a last step says how to cancel the
  key you pasted.
- **With a team, the Team page has two views.** *Activity*: what waits for your word, the sync state with *Sync now*
  and *Pause*, what came in, what you shared; while you are the only one, a card with *Invite a colleague…*.
  *People and settings*: the people with the invites not used yet and *Invite a colleague…*, where the shared work is
  kept, the owner, the switches, the downloads and leaving.
- **A calmer Research log page.** A one-line box to write an entry, one *Show* list in place of the row of filter
  buttons, the downloads at the top right, entries in a readable column. What can be done to an entry (*Say why*,
  *Edit*, *Share*, *Compare with before*, *Remove…*) is in one menu at the end of its row, not in buttons under it.

### Fixed

- **A colleague's shared entry is no longer listed under *Your own entries*.** The research log's *Show* list has
  *Your own entries* (yours only) and *Your colleagues' entries*; in the Excel download both are *Entry*, and *Who*
  says whose. Changes no results.
- **The sidebar no longer says *no round yet* for a team that was in step before ENLENS started.** Until the first
  round it says when the next one comes (*round in 2 min*).

### For developers

- `guidedSteps()` (lib.js, docs/DESIGN.md 4.28): a task done one step at a time. `dialog({ onDismiss })`: asked before
  a dialog is dismissed without an answer. `menu({ iconOnly })`: the more icon alone, for a list where every row has a
  menu. `teamEntry()` replaces `teamLine()`; the window event `enlens-drawer` is gone (`#/team?at=<section>` brings a
  section of the Team page into view). `GET …/log` has the group `colleagues` beside `entries`.
- The Team page's set-up is `views/team-setup.js`; `views/team-entry.js` keeps the sidebar's Team entry.

### Tests

- `tests/test_team_setup.py` (new): the set-up's cards and choices, where the team's project goes when joining, each
  service's steps, the dialog that keeps its place, and the guided steps walked in Node. The tests of the sidebar, the
  panel beside the page, the Team page and the research log follow the new places (`test_sidebar.py`,
  `test_navigation.py`, `test_log_drawer.py`, `test_team_tab.py`, `test_research_log.py`, `test_design.py`).
- Looked at in a browser in the light and dark themes, at 390 px wide and 640 px high, and the Backblaze set-up walked
  to its end against a storage space kept in a folder.

### Not yet done

- The set-up at Backblaze, Cloudflare and an institution's drive was walked with stand-in answers and against a
  storage space kept in a folder, not with real accounts at the services.
- The words *Sync* and *round* are still both used for the same thing, and *Keep documents … out of the shared folder*
  says "folder" in a team that uses a storage space.
- *Say why* is one press further away than before (in the entry's menu).

## 0.19.6 (November 2026): The local model shows its work, and names themes again

Your local model can name themes again: it was never allowed to write a theme's description, so every answer
was turned down. While it works, the sidebar now says This computer instead of Claude, and the job's line shows
what it has written so far, how fast, and how long is left. Themes from documents marked Only a local AI can get
the AI's name and description in place of their key terms.

### New

- **A slow local model shows that it keeps working.** The line of a short AI job (naming themes, judging pairs of
  terms, other wordings, reading an excerpt again) names your local model and adds a second line: the tokens it has
  written so far and how fast, how long it has been reading the prompt, and when it has gone quiet for a while. While it
  reasons, its latest words run along under it. Naming themes also says about how long is left once the first theme is
  done. Does not change results.

### Fixed

- **The sidebar says "This computer" while your local model reads.** With Claude Code as your AI, work your local
  model does (naming themes from documents marked Only a local AI, or a job run again from the local model's panel)
  was labelled "to Claude" in the sidebar. It now says "This computer", and its tooltip names the model. While the
  local model reads, that work no longer shows as waiting for Claude Code either. Does not change results.
- **Your local model can name themes again.** A local model (Ollama, LM Studio) could never give a theme a name:
  ENLENS told it the form of its answer but left out the description, so the model could not write one and every
  answer was turned down three times. Its quotes were fine; the message after naming wrongly said they "did not check
  out". Themes from documents marked Only a local AI are now named and described by your local model. Can change
  results: those themes get the AI's name and description in place of their key terms.
- **Let the AI name the themes asks the AI again.** After the AI could not name a theme, pressing the button again
  ended at once and named nothing. Each press now asks the model again, with what was wrong last time.
- **A theme the AI could not name says so on the Themes page.** Above the themes, a notice says how many themes the AI
  could not name and why, in plain words, with *Try again*; each such theme's card says it too, with the technical
  details folded away, and so does the theme's own page. The message after naming no longer has to be caught before it
  goes. Does not change results.

### Tests

- The JSON schema sent to a local model keeps every field of each kind of answer; a stand-in local model that writes
  only what the schema allows names themes; a failed naming is shown and asked again.

### Not yet done

- Not tried with a real local model in the app: the fix and the progress line were tested with stand-ins and the
  answers stored in a real project.
- *Try again* names every theme still unnamed, not one at a time.

## 0.19.5 (November 2026): Start your local model from any page

Your local model can now be started from any page where it was held back for lack of memory. Its panel takes the place
of the error message, and Start it anyway runs the same work again with the model started. Nothing in this release
changes a result.

### Fixed

- **A local model refused for memory gets its panel everywhere, with Start it anyway.** In 0.19.4 the local model's
  panel came to the Codes page and a hypothesis's result; elsewhere (naming themes, judging concept links, other
  wordings, and the other AI jobs), a run the local model was refused in still ended with the memory message in a
  toast, and nothing on the page could start the model. Now that run shows the local panel in its place (on the
  Themes page under its buttons, elsewhere in a small window): the memory the model needs against what is free,
  *Start <model>* (the memory is checked again) and *Start it anyway*, which runs the same work again with the model
  started whatever memory is free, for that run only. What was done before is kept. Does not change results.

### Tests

- `tests/test_local_panel.py`: a job the local model was refused in keeps the numbers and runs again, checked again
  or with the model started whatever memory is free, for that run only; *Start it anyway* turns the memory check off
  for the local model of documents marked Only a local AI; the pages show the panel, not a toast.

### Not yet done

- Tried with stand-ins for Ollama and for a computer short of memory, not with a real local model under memory
  pressure.
- When the local model is refused, naming themes stops for the themes Claude could name too; labelling on the Codes
  page already goes on with Claude.

## 0.19.4 (November 2026): Your local model's own panel, and labelling that goes on without it

Your local model now has its own panel, like Claude Code's. It says what waits for the model, how much memory it needs
against what this computer has free, and lets you start it. Labelling on the Codes page no longer stops when the local
model cannot start: Claude labels the rest, and the local model's passages wait. Nothing in this release changes a
result.

### New

- **Your local model has its own panel, like Claude Code's.** Wherever work waits for the local model (passages of
  documents marked Only a local AI on the Codes page, excerpts on a hypothesis's result), a panel says so, built like
  the Claude Code panel so the two read as one family: what waits, the model, *Start*, and where the text goes. It is
  told apart by its white ground and *On this computer* with the house over it, and it shows what Claude Code's panel
  has no need of: how much memory the model needs against what this computer has free now. While the model reads, the
  panel says what it is doing, above Claude Code's panel when both work.

### Fixed

- **Labelling no longer stops when the local model cannot start.** On the Codes page with Claude as the AI, a project
  whose documents fell back to "Only a local AI" stopped the whole run with "qwen3.5:9b was not started: it needs
  about 8.1 GB of memory…" after a passage or two, although Claude could read every other passage; the page had said
  only that Claude reads them. Now the local model's passages are read first, and when it cannot start (too little
  memory free, or it does not answer) they wait while Claude labels the rest. The panel says why, with *Start it
  anyway*, and the page says beforehand how many passages the local model reads. Does not change results.
- **The codes addressed most: a code's name no longer runs over its description.** On the Codes page, the list kept a
  narrow column for the code, made for a short mark such as "8.5". With a codebook whose codes are names (your own, or
  one drafted from theory: "Practice-arrangement bundle"), the name was printed over the description beside it and
  neither could be read. A name now has the room it asks: it is set in the interface's face, as in the grid below, and
  wraps in a column the rows share, so the bars and counts line up; the description beside a name takes two lines, and
  hovering it shows the whole text. Short marks look as before. Does not change results.

### Tests

- `tests/test_local_panel.py`: with too little memory the local model's passages wait and Claude labels the rest;
  *Start it anyway* reads them; the local model reads first; a local model that does not answer leaves its passages
  waiting; the memory the panel shows; the page hears when the local model was refused or has ended; the panel is
  built like Claude Code's.
- A Stop test of the theory draft accepts both ways a stop is honoured (inside the wait, or between two parts): it
  failed by timing on Linux.

### Not yet done

- Tried with stand-ins for Ollama and for a computer short of memory, not with a real local model under memory
  pressure.
- The panel is on the Codes page and a hypothesis's result; other places where the local model reads (themes, a
  theory draft) still show only the job's line.

## 0.19.3 (November 2026): See what is sent, code names that fit the grid, and leaving out a figure

You can now see, word for word, what Claude Code would send to Anthropic before it takes the next batch of work. A
grid of named codes shows many more of them at once, a picture in the reading view can be left out like the text
around it, and a codebook's buttons are back in one row. Nothing in this release changes a result.

### New

- **See what is sent.** Wherever work waits for Claude Code, the line "Claude Code sends the passages inside the tasks
  it takes to Anthropic" now has a *See what is sent* button. It opens the next batch word for word as Claude Code's
  helper receives it: the instruction once, then each task's text with its document and pages, and the connector's
  whole reply to copy. *Show the batch after* goes on through the queue. Looking takes no task and records nothing as
  sent; a document marked *Only a local AI* or *No AI* never appears in it, as it never leaves.

### Reading

- **Leave out a figure.** A picture shown in the reading view (from reader 5) now has *Leave out* beside it, like the
  text around it: an advert, a logo or another picture that is no part of the document folds away under “Left out of
  the text”, with a small picture of it, and *Restore* brings it back. The choice is kept by the figure's page and
  place, so it holds when the document is read again. A figure is never
  read, so this cannot change results.

### Improved

- **A grid of codes with names shows many of them at once.** On Themes (*Themes by code*) and on Codes (*Documents by
  code*), a codebook whose codes are names ("Public trust in medical AI") had each name on one line in typewriter
  letters, so every column was as wide as its name and four of thirty-two codes showed at a time. Now the names are
  in the interface's own letters: wrapped, a column each, while the grid fits the page; and once it would not, set at
  a slant over narrow columns, on two lines at most, so that about thirteen codes show on the page and twenty-two in
  *Full screen* (on a 1,400-pixel window). The column under the pointer has its name darkened, and hovering a name
  still says the whole code with its description. Codebooks whose codes are short marks ("3.4") look as they did.
  Changes no result.

### Fixed

- **A codebook's head is in order again.** While codes still held the AI's draft, the line saying so stood among the
  buttons at the top of a codebook: it pushed *More* to a row of its own and lifted *Try it*, *History* and the
  downloads above *All codebooks*. The line is now under the codebook's title, and the buttons sit in one row beside
  *All codebooks*.

### Tests

- The heat grid's column heads: one helper on both pages, names never on one unbroken line, and the header row held
  as a whole in *Full screen* (`tests/test_update_and_grid.py`).
- `test_queue.py`: the preview is the batch `next_tasks` then hands over (same instruction, same texts, same order),
  claims nothing, writes no ledger row, leaves out a document marked No AI, and pages on; the route answers 400 for an
  unknown kind.

### Not yet done

- Claude Code's own part of what it sends (the helper's instructions from the ENLENS plugin, the same for every
  project, and its own working) is named in the dialog but not shown.

## 0.19.2 (November 2026): A framework from theory, and codebooks that stay in their project

A codebook from theory documents is now a framework you shape on a page of its own: the AI joins what the authors
share into concepts in groups, each with the theory's own sentences and passages from your documents, and you choose
what goes into the codebook. A codebook kept in one project no longer leaves the other projects without one. A
codebook from theory offers fewer, better terms; codebooks made earlier are unchanged.

### New

- **A codebook from theory is now a framework you shape on a page of its own.** *New codebook* › *From theory
  documents* asks which theory documents you read your documents through, and, if you like, what you want to find
  out; a draft page then opens. Without AI it holds the terms the documents define outright (a start, not a
  framework). *Read the theory* lets the AI read the documents whole and put one framework together from all the
  authors: concepts in groups, each with the theory's own sentences (quoted with document and page, every quote
  checked), its meaning in plain words, when to use it in *your* documents and when not, and the words your documents
  use for it. Open a concept to change any of this, look for more sentences in the theory, and see passages of your
  own documents that may show it, found by its words without AI: *Keep as an example* keeps one. *Add* and *Take out*
  choose what goes into the codebook; *Add a concept by name* finds a term's sentences in the theory without AI; the
  drafts the AI set aside wait in a fold to add. *Make the codebook* makes the codes, with the framework's groups, and
  marks the fields still in the AI's words *AI draft*. The draft is kept as you work, and the Codebooks list says when
  one is waiting. Reading again keeps every concept you changed, marked as done, added or kept examples for. Each
  row says in how many of your own documents the concept's words are found, so a concept your documents never speak
  of shows before you open it.

### Changes that can alter your results

- **A codebook from theory offers fewer, better terms.** It no longer offers words a text merely uses often, nor a
  heading's single word without a sentence that defines it. Codebooks made earlier are unchanged.

### Fixed

- **A codebook kept in one project no longer breaks the others.** The codebook chosen for document profiles is one
  setting for the whole app, but a codebook kept with a project is only in that project. Choose one there, open
  another project, and Themes, Codes and a document's codes said the codebook was not available until you picked
  another one by hand. Now each project uses the chosen codebook when it has it and the SDG targets when it does not;
  the first project keeps your choice, and Settings shows the codebook the open project uses. Documents added to the
  other project get the SDG targets' keyword codes again (that step had failed quietly). No other result changes.

### Not yet done

- The framework from theory has been read only by stand-in helpers answering through the app's own checks, not by a
  real Claude Code queue run or a local model. No new AI validation run was recorded for its prompt.
- Its page was scored 6.0 of 10 by a design reviewer; what it named was fixed, not scored again. Redrafting one
  concept with AI and counter-examples per concept wait.

## 0.19.1 (November 2026): Rename a document, and a calmer document page

You can now give a document a title of your own, from its row on the Documents page or from its page. A document's
page opens with less on it, the sidebar shows which work goes to Claude and which stays on this computer, and *Draft
with AI* in *Codebook from theory* can be started from the dialog itself. No result changes.

### New

- **Rename a document.** Open a document's row on the Documents page, or its page, and press *Rename…* to give it a
  title of your own. It is used everywhere in the project (the Documents list, results, Search, the bibliography and
  exports), and it stays when the bibliography links the document to a work or a new reading would find another title.
  *Use the title it had before* gives back the work's title, or the one read from the file, which the page still
  shows as *Title in the file*. The research log notes each rename. In a shared project the title is in your copy
  only. Changes no result.
- **Work that sends passages to Claude looks different in the sidebar.** While it runs, the work box has a grey rail
  with the cloud on its left edge and says *to Claude*; work on this computer keeps the plain box with the house. The
  difference is the box's shape, not a new colour, so it shows at a glance, also in greyscale. Does not change results.

### Easier to read

- **A document's page opens with less on it.** Under the title stand its facts and *Open the original* in one line,
  then the bibliography's line. The file's name, and the work's name in the bibliography, show only when they say
  more than the title does. *Download a highlighted copy* stands at the right of the title, and beside it *More*
  holds the marks: *Mark as theory…*, *Mark as my working document…*, *Mark as non-scientific…* (and the ways back,
  *Mark as evidence…* and *Count as scientific…*). A document with no mark shows no row of mark buttons any more; a
  marked one still says so in its box, with the one button that takes the mark back. The bibliography's suggestion
  (*Your bibliography lists this as a blog post…*) keeps its line, its *Mark* and *No* now set apart, here and in the
  Documents list. Changes no result.
- **On a page that is one thing, the buttons stand on the back link's line.** A document's, a theme's and a
  codebook's buttons (*Download a highlighted copy*, *Rename…*, *Try it*…) stood beside the title and broke a long
  title a line early. They now stand at the right of *← All documents* (*All themes*, *All codebooks*), and the title
  and its lines have the page's whole width. On a narrow window nothing changes: the title first, the buttons under
  its lines. The design guide's page heads (`docs/DESIGN.md` 4.14) say so.
- **A menu is as wide as its longest row**, so a row such as *Mark as my working document…* stays on one line while
  the page has the room.

### Documents

- **Search by meaning takes one line on the Documents page once it is on.** While it is on and covers every excerpt,
  the page says so in one quiet line above the list, in place of a card. The card still shows when there is something
  to do or to wait for: search by meaning is off, not set up yet, set up for part of the documents, or being set up.
  Does not change results.

### Fixed

- **Draft with AI in *Codebook from theory* could not be started.** The draft waited for Claude Code, but the dialog
  covered the sidebar, so its *Start* could not be pressed. The dialog now has its own *Start Claude Code* under the
  AI line while the draft waits, and it goes once the draft is back.
- **The sidebar no longer says "Claude" for work that runs on this computer.** While ENLENS checked where your results
  would go before a new reading, the work box in the sidebar showed Claude's cloud icon, though nothing was sent to
  Anthropic. It now says *This computer*, as it does for the reading itself. The same was wrong for adding documents,
  the glossary, themes, codes by keywords, trying a codebook, bringing in the bibliography and work done by your local
  model. *Check for retractions* now says *Crossref*, where only the DOIs go, and installs and downloads show neither.
  Does not change results.
- **A codebook's group can be removed.** Each group in the codebook editor now has *Remove group*. Its codes stay, with
  their labels, under *Codes without a group*; the research log says which group went. An empty group, made by *Add a
  group* and not needed, goes the same way. Does not change results.

### For developers

- `pageHead()` gives a head with a back link and actions the class `page-head-item` and makes its back link's line
  (`.eyebrow`) a child of the head, before `.page-head-main`; every other head is unchanged. `doc-shared.js` has
  `repeatsTitle(name, title)`; `roleBox()` takes the head's element it fills with *More* as its fifth argument.
- `documents.own_title` (a new column; NULL: none) holds the person's title; `bibliography.set_title()` sets or
  clears it and `_sync_titles()` lets it win, keeping the replaced title in `file_title`. `PUT
  /api/projects/<p>/documents/<id>/title` `{"title"}`; the list and the document carry `named`.
- A job's view carries `where` (`here`, `crossref`, `none`, or `null` for the AI of Settings), from `WHERE_OF_KIND` and
  `job_where()` in `gui/api_common.py`; the sidebar follows it instead of its own list of kinds. A new job that never
  sends text to the AI should be named there.

### Tests

- `tests/test_document_head.py`: the document page's head says the title once, puts the marks in *More* and leaves a
  notice one action; a menu takes the width of its rows and the project switch keeps the sidebar's; one item's head
  draws its back link's line first with the actions beside it, stacks when narrow, and a head without actions (a
  result) or of a place is as it was.
- `tests/test_document_rename.py`: a title of one's own wins over the bibliography's and comes back off with *Use the
  title it had before*; the search index follows it; the research log says so; the API, the list's opened row and the
  page offer it; the theory dialog carries its own *Start Claude Code*.

### Not yet done

- A renamed title stays in your copy of a shared project; colleagues keep the title they have. It was not tried in a
  real shared folder.
- The theory dialog's *Start Claude Code* was tried with the stand-in Claude Code only, not a real signed-in one.

## 0.19.0 (November 2026): Your own drafts, a concept map, codebooks from other programs and from theory, and reader 6

Your own drafts beside the corpus, a concept map, codebooks from other programs and from theory, and cleaner
reading. This is the stable 0.19: everything the two release candidates brought, and, since the second one, a codebook
from a theory document that finds the theory's concepts. You can keep your own drafts in the project and check them a
sentence at a time, see the concepts your documents mention together as a map, bring a codebook in from NVivo,
ATLAS.ti or MAXQDA or start one from the theories your research is read through, let the AI draft a code's
definition from its examples, count non-scientific documents in the one check where they are the material, and use a
folder in your institution's drive as the team's storage space. Reader 6 reads PDFs more cleanly and keeps the two
languages of a side-by-side translation apart. Documents already in a project keep their reading until you choose
*Read with the new reader*, and codebooks you made are not changed. In a team everyone needs this version: an older
ENLENS reads a working document as evidence and does not apply a kept language.

### New in 0.19, in short

- **Your own working documents.** Keep your drafts and notes beside the corpus (*Documents* → *Role* → *Mark as my
  working document*): they are read, searched and coded like any document but are never a source, their codes are
  counted apart, and *Check against the corpus* checks a sentence you select. Details under the first candidate.
- **A concept map.** *Concepts* → *Map* draws the concepts your documents mention together more often than by chance,
  in groups and with the links you accepted, filtered by document, theme, code or year. No AI, the same map every
  time. Details under the first candidate.
- **Codebooks from NVivo, ATLAS.ti or MAXQDA, and from theory.** *New codebook* takes a REFI-QDA codebook (`.qdc` or
  `.qdpx`), or every theory document the research is read through: their own glossaries first, and *Draft with AI*
  reads the whole document. In the codebook editor, *Draft from the examples* lets the AI draft a code's definition,
  marked as an AI draft until you rewrite it. Details since the second candidate, and under both candidates.
- **Reader 6.** PDFs are read more cleanly (text a figure hides, publishing details on the first page, the title,
  running heads), and a document printed in two languages can keep one: *Keep only English* leaves the other out of
  searches, codes, themes and checks. Documents already in a project keep their reading until you choose *Read with
  the new reader*, so it can change results only when you do. Details under the second candidate.
- **Your institution's drive as the team's storage space.** Besides Backblaze and Cloudflare, the Team page offers a
  folder in SURFdrive, SURF Research Drive or a university's Nextcloud (any drive that speaks WebDAV), locked and
  signed as the others, with nobody signing up anywhere new. Details under the first candidate.
- **Non-scientific documents counted in one check.** When newspapers, blogs or company brochures are the material a
  hypothesis is about, *Count non-scientific documents in this check* counts them in that check only, and says so
  wherever its answer is shown. Off by default. Details under the first candidate.

### Changes that can alter your results since 0.19.0rc2

- **A codebook from a theory document now finds the theory's concepts.** The first version offered every sentence
  that starts "X is a …" as a definition and ticked it, so a book gave "Takes" (from "All it takes is a click"),
  "Say", "Tree" and its printer's marks as concepts, and the AI draft read only twelve passages of it. Now, without
  AI, the entries of the document's own glossary come first, each with its definition (*Stock: an accumulation of
  material or information …*), then the terms its text defines, the terms its headings name ("Stocks, Flows, and
  Dynamic Equilibrium" gives three) and the phrases it uses far more than your evidence documents do. Running heads,
  printer's marks, tables of contents, equations and figure labels are left out, a definition is the sentence that
  best says what the term means and never a heading, and only the glossary's entries are ticked (the defined terms
  where there is no glossary, and nothing in a long text that defines fewer than three). *Draft with AI* reads **the whole document**, a part at a time, and puts the parts'
  drafts together: a concept found in several parts is offered once with its best definition, the most central first,
  and the AI is told to leave out the theory's own examples and cases. It can change results: the concepts offered
  for a theory document are different ones, so a codebook started from it again will differ. Codebooks you already
  made are not changed.

- **Terms in any alphabet are found whole.** The words of a theory document were read with Western European letters
  only, so a Hungarian term with "ő" or "ű" was cut at that letter and a Cyrillic or Greek one was not seen at all.
  Can change results, for the concepts offered from such a document.

### Under the hood since 0.19.0rc2

- Prompt `theory-codes-v2` (was `-v1`): one `theory_codes` task for each part of the document (`theorycodes._ai_parts`,
  at most 22,000 characters a part and 60 parts), so answers kept from `-v1` are not reused. A model on this computer
  with the automatic context length gets 16,384 tokens for the draft (the app sized it for a check's excerpts, 8,192,
  so the first version's draft failed on a long document with "This task needs about … tokens of context"); with a
  context length you set, the parts are made to fit it (`theorycodes._part_chars`). The job's result carries
  `parts`, `parts_read` and `task_ids`; `GET …/codebook-theory/<doc>/ai` says `parts`; a candidate says `ticked` and
  may be `"how": "glossary"`. With Claude Code as the AI every part waits in the queue at once.
- The documents, code and tests name no particular app built on ENLENS (the example add-on app is "Fieldnotes", as
  in `docs/EXTENDING.md`); four mentions in older changelog entries were made neutral. No behaviour changes.

### Not yet done since 0.19.0rc2

- The rules that find defined terms are English. A theory in another language still gives its glossary, headings and
  frequent phrases, and the AI draft reads any language.
- Tried on two books of one project (a primer with a glossary, and one chapter of a book that argues instead of
  defining). The AI draft of the second leaves out its case study; without AI a term of its case study is still
  offered, unticked.
- The AI validation report was not measured again for `theory-codes-v2`: the release attaches the last run's
  report, made before the prompt changed. The new prompt was tried on a copy of one project with Claude Sonnet
  answering (19 of 19 parts accepted first time), and with a local model only through the dev server's stand-in.

### From the release candidates

### The second candidate (0.19.0rc2): Reader 6 and documents in two languages, a codebook from several theories, and sync that settles

A second candidate for 0.19.0. Reader 6 reads PDFs more cleanly (text a figure hides, publishing details at the foot
of the first page, the journal's name, running heads) and keeps the two languages of a side-by-side translation
apart, so *Keep only English* can leave the other language out of everything you search, code and check. *New
codebook from theory documents* now takes every theory you read through at once. Four defects in working together,
found by the long random runs of four copies syncing, are fixed: a new reading that did not reach colleagues, and
sync-clash copies of a check made at every round. Documents already in a project keep their reading until you choose
*Read with the new reader*. *Update* offers a candidate only when you chose *Try new versions early*. In a team
everyone needs this version, so try it on a project you do not share, or with the whole team at once.

#### New

- **A codebook from several theory documents at once.** *New codebook*, *From theory documents* now lets you tick
  every theory the research is read through (those marked as theory are ticked to begin with), not just one. Each
  document's concepts are listed in a section of their own, with its own *Draft with AI*, and become a group of codes
  named after the document. A concept two documents both define is offered once for each, with each author's own
  definition quoted; if you keep both, each gets its document's title after its name. No example comes from any
  of the chosen documents, even one not marked as theory. The research log names every document. Does not change
  existing codebooks or results.
- **Keep one language of a document in two.** A journal that prints each article in two languages, column beside
  column, gave every finding twice: search by meaning found both, a check could quote the translation, codes and
  themes counted each point twice. When at least a fifth of a document is in a second language, its *Reading* panel
  now says *In two languages: English 52 %, Spanish 48 %* and offers **Keep only English** (or the other one): the
  other language's paragraphs stay in the text, folded and marked *left out: Spanish (you kept English)*, but
  searches, codes, themes and checks no longer read them. A paragraph in both languages (a title printed twice) and
  one whose language cannot be told still count; your own *Restore* or *Leave out* of a paragraph wins. The choice
  is kept with the document, holds when it is read again and travels to colleagues as *Leave out* does. Changes
  results only for the documents you choose it for.
- **Settings → Updates links to ENLENS's code on GitHub.** Beside *Report a problem*, a *Source code* link opens
  the repository, with its releases and the roadmap. Changes no result.

#### Changes that can alter your results

- **Reader 6 reads PDFs more cleanly: hidden text, publishing details, the title and running heads.** Some publishers
  (MDPI among them) make a figure by showing a window onto a whole draft page; reader 5 read the hidden rest of that
  page too, as dozens of one-line "figures" that broke the paragraphs around them in pieces. Reader 6 reads only what
  the figure shows, so it is one figure with its caption and the paragraphs are whole. The e-mail addresses, the DOI
  and the dates ("Received …", "Available online …") that Elsevier and others print at the foot of the first page,
  after the introduction has begun, are set aside as front matter instead of read as text, as is a paragraph that is
  only a link or a DOI. A journal's name printed larger than the title is no longer taken for the title when the name
  begins the running head (as at Elsevier), and a title over two lines is kept whole. A running head with the page
  number at the other end of its line is found on every page, not every other one. So it no longer reads as a heading
  that cuts a reference list or the end notes in two: a reference list that runs over a page is now left out of the
  passages as a whole, and a document can count noticeably fewer words (one Elsevier paper went from 10,605 to 9,003).
  A byline or a date before the text, as in a newspaper article ("By …", "May 8, 2012"), is now set aside with the
  front matter too. Word files, web pages and text files read as before, except one in two languages (below). **Can
  change results, for documents you move to it.** New documents are read by reader 6; PDFs already in a project keep
  their reading until you choose *Read with the new reader*.
- **Reader 6 also keeps the two languages of a document apart.** Reader 5 sometimes put a paragraph of each
  language into one passage, where a column ended without a full stop and the next started in lower case. Reader 6
  never does, in a document in two languages of any kind (besides what it changes in PDFs, above). A document reader
  5 read is offered *Read with the new reader* only when reader 6 reads it otherwise: a PDF, or a document in two
  languages one of whose passages held both. New documents get reader 6. Can change results, for documents you move
  to it.

#### Fixed

- **The reading view's Leave out card: one at a time, beside the text, and it says what goes with it.** After a
  click, the card of the block you had clicked stayed open while you pointed at another block, so two cards showed at
  once; now only the block you point at (or the one the keyboard is on) shows its card. The card is no wider than the
  column of paragraph numbers, so it no longer hides the first words of the next block. And when a block shares a
  passage with others (a heading and the text under it, or a web page's menu of short lines read together with its
  first paragraph), *Leave out* and *Restore* say how many blocks go together (*17 together*) before you press them:
  before, *Leave out* on a menu line such as "Search" took seventeen blocks, the page's first paragraph among them,
  without a word beforehand. Changes no result by itself.
- **Working together: four defects the long random runs found, fixed.** The nightly runs of four copies of a project
  syncing at random (30 seeds of 80 rounds) failed in 7 seeds since 14 November. (1) After the owner accepted a
  colleague's *Read with the new reader*, then removed the document and added it again, the owner's own new reading
  of it never reached the project: the colleagues kept the older reading. (2) In the same case a collaborator's new
  reading was neither proposed nor sent, because their earlier proposal of it, accepted before, still counted. (3)
  When one person had removed a document (their removal waiting for the owner) that the others read with a newer
  reader, a check with an excerpt on it was copied as a sync clash at every round, a copy of the copy each time,
  and the team never went quiet. (4) Reading a document again could stop with a database error when a colleague's
  results on it already named the new reading's passages; now an excerpt already there keeps its place, the same
  excerpt's judgements join it, and nothing is lost. Changes no result of yours; colleagues' copies now agree where
  they did not.

#### Tests

- `test_codebook_from_theory.py`: a codebook from two theory documents (a group per document, examples from either
  dropped, the log naming both; one document still makes no groups).
- `tests/test_bilingual.py`: a two-page Spanish and English PDF made for the test; the two languages and each
  paragraph's; reader 5's passage in both languages and reader 6 without one; one-language documents read the same by
  both readers; *Keep only English*, a restored paragraph, *Count both again* and the research log through the API;
  the choice held through *Read with the new reader*; a one-language reader-5 PDF offered the new reader, a text
  file not; one language kept between copies, never two.
- `tests/test_owner_random.py`: a judgement that moves with its excerpt when a copy reads a document again (reader 1
  reads a short report as one passage, reader 5 as three) counts as kept, one left as a record where it had a place
  as lost. All 30 seeds of the long run pass.

#### Not yet done

- A journal's name on a cover page (Taylor & Francis) can still be taken for the title, and a title set beside a
  column of other text can still come out in pieces.
- An appendix after the end notes is left out with them when its heading is not recognised ("Appendix B.
  Description …"); in one Elsevier paper this now leaves out the appendix's second page as well as its first.
- A colleague on an ENLENS older than 0.19 keeps the choice but does not apply it, so their copy still reads both
  languages until they update (as with marking a document as theory).
- A document in three languages: only its two main ones are told apart, so paragraphs of the third may still count.

### The first candidate (0.19.0rc1): Your own drafts, a concept map, codebooks from other programs, and a university drive for the team

A candidate for 0.19.0, with six new features to try before the release. You can keep your own drafts beside the
corpus and check them a sentence at a time, see the concepts your documents mention together as a map, bring a
codebook in from NVivo, ATLAS.ti or MAXQDA, let the AI draft a code's definition from its examples, let one check
count non-scientific documents when they are its material, and use a folder in your institution's drive as the
team's storage space. Each of these was audited on 14 November 2026, and what the audit found was fixed before this
candidate. No answer changes by itself. *Update* offers a candidate only when you chose *Try new versions early*. In
a team everyone needs this version, so try it on a project you do not share, or with the whole team at once.

#### New

- **Your own working documents.** Keep your drafts and notes in the project beside the corpus: in *Documents*, open
  a row → *Role* → *Mark as my working document*, or use the same button on the document's page. A working document
  is read, searched, opened, noted and labelled with your codebooks as any other, but it is never a source: themes,
  the excerpts a check reads, key terms, the glossary, a code's examples and the documents behind no answer leave it
  out. Its codes show on its own page and as its own row at the foot of the *Codes* grid, never in the corpus's
  counts, so you see what your draft covers beside what the corpus does. Select any sentence of it and choose *Check
  against the corpus* to check that claim: the document's page lists every check started from it with its answer (the
  first eight, the others folded), and each such check's page links back to the document. The words keep the
  document's AI setting, and the line above the box says who will read them before you press *Check*: from a document
  marked *Only a local AI* only a local model reads them and the excerpts they are checked against, from one marked
  *No AI* no model does and you judge the excerpts; a Claude chat connected to ENLENS is not shown such a check. A
  document has one role: evidence, theory or your working document. Grouping *Documents* by *Role* shows them apart.
  Travels in a shared project as the theory mark does: everyone in the team needs this version, since an older ENLENS
  reads a working document as evidence. Changes no result by itself: the document's page lists what was made with it
  in. The manual explains it under *Explore your documents → Working documents*.
- **A concept map.** *Concepts* has a second tab, *Map*: the concepts mentioned in the most passages, joined by a line
  when the documents mention two together more often than by chance (pointwise mutual information, not a raw count),
  in groups, and with the links you accepted or added, the AI's confident ones and the abbreviations drawn in their
  types (*is part of*, *leads to*, *is used instead of*, *is related to*; two types between the same two concepts are
  both named). Groups 1 to 5 are filled shapes, each in its own colour; groups 6 to 10 the same shapes outlined; the
  smaller groups after them grey stars; a concept in no group a grey dashed circle, so no mark is told apart by colour
  alone. Choose a concept to open it, or a line to see the passages that join the two; the map is given as lists too.
  Filter it by document, theme, code or year of publication; theory and working documents are left out. A line says
  when the map is being counted, and the page says when it rests on fewer than 30 passages. Made on this computer
  without AI, the same map every time. Also `enlens concept-map`. Does not change results.
- **Bring in a codebook from NVivo, ATLAS.ti or MAXQDA.** *Codes* › *Codebooks* › *New codebook* › *From NVivo,
  ATLAS.ti or MAXQDA* takes a REFI-QDA codebook (`.qdc`), or the codebook of a REFI-QDA project (`.qdpx`), and makes
  it a codebook of your own, still a CSV file. Top codes with codes under them become groups; deeper levels fold into
  their top group, each code keeping its place in the tree at the end of its definition; a code without a description
  gets its place in the tree as a stand-in definition. Sets of codes over flat codes (ATLAS.ti's code groups) become
  groups. A summary says what came in and what was folded or left out (colours, sets, codes that cannot be coded,
  descriptions of headings). A codebook ENLENS exported comes back with its definitions, when to use and when not,
  keywords, examples (their words) and groups; from a project file ENLENS wrote with several codebooks you choose one.
  No AI. On the command line: `enlens import-qdc FILE [NAME] [--codebook TITLE]`. Changes no result by itself: it is a
  new codebook.
- **A code's definition drafted from its examples.** In the codebook editor, open a code with two examples or more and
  press *Draft from the examples*: the AI reads only the passages that hold those examples (with the code's name and
  group) and drafts a definition, *when to use it* and *when not to use it*. The definition and *when to use it* each
  come with a quote from those passages that shows them, checked like every quote. The draft waits under the examples
  until you take a part of it, all of it, or put it aside; what you take is marked *AI draft* until you rewrite it in
  your own words, and the research log says the wording came from the AI. The mark goes with the words when you copy
  the codebook, split the code, remove it and bring it back, or keep a colleague's version of it in a sync clash; a
  `.qdc` or CSV sent out and brought back holds the words alone, so while codes still hold the AI's draft, one quiet
  line beside the editor's downloads says how many and that a downloaded file does not carry the mark;
  `export-qdc` and `export-qdpx` print the same sentence. Each document's AI setting decides whether its
  passage is read and by whom (Claude, only the local model, or not at all); each example is read in the document it
  was added from, and asking again with the same examples reuses the answer. Several drafts may be asked at once, and
  stopping one leaves the others waiting. With Claude Code, its helpers answer these as *Code definitions from
  examples*. Changes no result by itself: a label changes only when a code you saved is used to label again. Roadmap
  K1, its optional AI part.
- **Count non-scientific documents in one check.** When newspapers, blogs or company brochures are the material a
  hypothesis is about, they are its evidence. Under the answer of such a hypothesis, turn on *Count non-scientific
  documents in this check*: its answer then counts them as any document, for every part, and changes at once. Every
  other check still reads them without counting them. The page, the assessment under the answer, the excerpts and the
  Excel download say plainly that they count here and why, with the answer the check would have without them. While
  it is on, you can give your reason in the field under the switch, change it, or empty it for the usual one. The
  research log keeps each change with the answers before and after, and the setting travels with the check in a shared
  project, as its note does; on a colleague's check, a line under the switch says your change reaches them as a
  sync-clash copy. Everyone in the team needs this version: an older ENLENS reads the check without the exception.
  When a colleague's change reaches your copy, *What came in* on the *Team* tab (and the report of a zip brought in)
  says it first: who set which check to count them or to no longer count them, with their reason, and its answer here
  now beside the one it would have the other way, or that the answer is the same either way. A document marked
  non-scientific, or counted as scientific again, by the Owner or a Co-owner is said there too, by whom and with the
  answers it changed in your copy. A change you already have says nothing, and no pop-up is added.
  The document's page marks the checks that count it. Off by default: no answer changes until you turn it on.
- **Your institution's drive as the team's storage space.** Besides Backblaze and Cloudflare, the Team page offers
  *Your institution's drive…*: a folder in SURFdrive, SURF Research Drive or a university's Nextcloud (any drive that
  speaks WebDAV), with nobody signing up anywhere new. The owner gives the drive's WebDAV address (a button fills in
  SURFdrive's), their user name and an app password made for ENLENS in the drive's settings (never their main
  password; it stays in the keychain). ENLENS makes a folder *ENLENS - <project>* there and tries it. Everyone in the
  team needs an account at the same drive: *Invite a colleague…* asks for their user name there and shares the folder
  with them, where the drive lets a program share (Nextcloud and ownCloud do); otherwise it says to share it in the
  drive's website. Joining asks the colleague for their own user name and app password and finds the shared folder in
  their drive, or lets them choose it. Removing a colleague stops sharing the folder with them where ENLENS can (it
  shared the folder, or knows their account and the drive lets a program share); where it cannot, a note on the card
  *The storage space* says what is left to do in the drive's website until it is done. Everything in the
  folder is locked and signed as at Backblaze and Cloudflare; as at Cloudflare, the drive cannot keep a colleague to
  their own part, so the signatures do. *A new app password for the drive* on the card *The storage space* replaces one
  the drive no longer accepts. *Move to another storage space* works to and from a drive. Changes no result.
- **A suggestion from your bibliography.** A document your bibliography lists as a newspaper or magazine article, a
  press release, a blog or forum post, a web page, a podcast or a broadcast shows one quiet line on its page and in its
  *Documents* row: *Your bibliography lists this as a newspaper article. Mark it as non-scientific?* *Mark* opens the
  usual dialog; *No* is kept in the research log. The Owner's or a Co-owner's *No* holds in every copy, a Member's in
  their own copy only; *Suggest again* on the document's page takes a *No* back. Nothing is marked by itself, and
  theory and working documents are never suggested. Group *Documents* by *Scientific or not* to see the suggested ones
  together. A document linked to several works is suggested from the first, the one *Documents* shows.
- **Non-scientific documents on the evidence map.** They have a column again, their cells drawn with the symbol
  unfilled and a dashed edge (*Non-scientific: read, not counted*). They change no answer or count of the map; in a
  hypothesis that counts them, they are drawn as any other. In the Excel map they stand in brackets.
- **Claude through the connector** is told which excerpts count by the exception and what the answer would be
  without them.
- **The Excel summary** has two new columns: *Answer counting non-scientific documents* (filled where it differs from
  the answer) and *Non-scientific documents counted here*.
- **Safety and economy in the drive** (review of 14 November 2026): an invite link whose drive name and address differ
  is refused; joining shows the drive's full address and, for a drive not used on this computer before (and not
  SURF's), asks the colleague to confirm it is their institution's before the app password is sent. The folder is
  shared once per user name, and stops being shared only when nobody staying uses that account. After a hand-over the
  dialogs name the person whose drive holds the folder, and the Team tab suggests moving to a folder in the new
  owner's own drive (the user names go along, so that move shares by itself). Sharing works when the WebDAV address
  points deeper than the drive's top folder; when ENLENS cannot tell where the folder is, it says to share by hand. A
  drive's answer about another folder is reported, never read as an empty folder; a name no storage takes is left out
  of a listing; a replaced file whose answer was lost counts as written; the owner's round removes old half-written
  files once a day; a copy waiting to follow a move to a drive looks for the folder by its name each round and through
  the whole drive at most every half hour. The manual says how the drive's trash bin fills with replaced files.
- **What the audit of 14 November 2026 changed in the drive.**
  - *A removal that cannot stop the sharing is not forgotten.* The removal dialog says beforehand what will happen to
    the sharing. When ENLENS cannot stop it (shared by hand with an account it does not know, a drive without a
    sharing interface, a folder in someone else's drive), a note stays on the card *The storage space* until you
    choose *It is done*, or until ENLENS sees the share gone (it looks about once an hour where it can, and stops a
    share it could not stop at first). The research log says it too. A share made in the drive's website is stopped
    by ENLENS when it knows the colleague's user name. Removing the person whose drive holds the folder now says the
    truth: the folder stays theirs, so move the team to a folder in your own drive first.
  - *A refused app password is not tried again and again.* After the drive refuses it, ENLENS asks the drive nothing
    until you enter a new one, and the card says so (*Try the same one again* lets one round try). When the drive asks
    ENLENS to slow down, the round stops and the next one tries again, or waits as long as the drive asks when that is
    short.
  - *Whose account?* Where the drive says whose account a user name is, the invite dialog shows the name (*shared with
    Carol de Vries (cdevries)*), with *Not them: withdraw the invite*; where it does not, the dialog says so.
  - *A renamed or moved folder is found again* by what it holds, every half hour, and the words for the owner's own
    folder are the owner's.
  - *An address with a user name or password in it is refused*, and never shown back.
  - *A drive without ETags*: a file written again with the same size is still seen as new.
  - The set-up form says where the app password is kept on this computer (the keychain, or a file only you can read),
    and that it opens your whole account at the drive. The manual and the privacy pages now say that ENLENS reads the
    names of the folders at the top of your drive, and what the drive's administrators see (the folder's name, with
    the project's name, and the accounts it is shared with).
- **Files deleted from a storage space are written again** (every kind: Backblaze, Cloudflare, a drive). The owner's
  copy writes the team's list of members, keys and project file again at its next round when they are missing (no
  extra requests: it reads them anyway), and each copy writes its own files again within a day; the card *The storage
  space* says files were missing and were written again. The manual asks to change nothing in the drive's folder by
  hand and to leave it out of the drive's desktop program.
- **Safer reading of a storage service's answers** (every kind): an XML answer with a DOCTYPE is refused (as the
  `.qdc` import does), and every answer is read up to a limit. An idle round of a storage space now writes nothing on
  this computer.

#### Safer

- A REFI-QDA file that declares a DOCTYPE or an ENTITY is refused, whatever its encoding, and a `.qdpx` is read no
  further than its `project.qde` (at most 64 MB unpacked, 5,000 files). A file with more than 10,000 codes is refused
  as it is read, and long names and descriptions cost time only in step with their length.

#### Fixed

- **After *Move to another storage space*, the owner's copy could wait for ever** when a colleague's copy followed
  before the owner's next round ("The shared folder has not brought this project's own file … yet"). The project's own
  file now goes along with the move.

#### Privacy

- A draft definition sends the passages that hold the code's examples, with the code's name and group; never a
  passage of a document marked *No AI*, and one marked *Only a local AI* only to the local model (`docs/PRIVACY.md`).
  A definition you keep goes with later label tasks, as every definition does: when the local model drafted it, the
  draft says so and asks you to rewrite it if it gives away what those documents say.

#### For developers

- `conceptmap.py` (D1) builds on `conceptpaths._Graph`; routes `GET /api/projects/{p}/concept-map`, `…/options` and
  `…/edge` (docs/API.md); `views/concept-map.js`. New tokens `--group-1` to `--group-5` (docs/DESIGN.md 3.1), each at
  3:1 or more against `--surface` in both themes. The map's temporary tables are kept in memory
  (`PRAGMA temp_store=MEMORY` on the connection), so a request writes no temporary file.
- *Download as .qdc* writes a code's keywords separated by `; ` (was `, `), as the CSV does, and a single keyword that
  holds a comma ends with `;`, so a keyword holding a comma comes back whole.

#### Tests

- `tests/test_webdav_storage.py` with a stand-in drive (`tests/fake_webdav.py`: WebDAV, the OCS Share API, several
  users and shares): the storage, refusals in plain words, a file written whole or not at all, set-up, invite, join,
  working together, removal, a new app password, the hand-over, and moves to and from a drive; since the review, also
  answers from another address (never followed), forged invites, unknown drives, one share per user name, the share
  path, the holder after a hand-over, the waiting copy's requests, old temporary files, and a move that puts
  `project.json` in the new space before the old one is told (also for a folder space and Backblaze); since the audit,
  removals that leave a share (by hand, after a failure, the holder), files deleted in the folder (also in a folder
  space), a refused password across rounds, a slow-down, display names, a DOCTYPE in a listing, read caps, a renamed
  folder, an address with a password, no ETags, an href as a whole address or in another Unicode form, a share for
  reading only, and an idle round's requests and writes. The stand-in now keeps a share's rights and display names.

#### Not yet done

- The concept map has no "needs", "shapes" or "clashes with" links (ENLENS has no such link types yet), does not name
  its groups with the AI, and cannot be saved as a picture.
- A working document's claims are not found by themselves (no rule finds them well enough without AI). A check
  remembers the document it was started from, not the sentence: the words may be changed into the claim first.
- The drive support has not been tried with a real SURFdrive, SURF Research Drive or Nextcloud account: it was built
  against a stand-in that follows the WebDAV standard and Nextcloud's documents. Not seen on a real drive in
  particular: how it counts refused sign-ins and whether it answers a slow-down with Retry-After, whether it gives the
  account's display name when sharing, and how it names a folder with accents.
- A colleague cannot follow a move to a drive from Backblaze, Cloudflare or another drive by themselves (ENLENS knows
  no account of theirs there): their Team tab asks them for a new invite. A colleague who becomes the owner cannot
  share the drive's folder with new colleagues through ENLENS (a shared folder cannot be shared on); the person whose
  drive holds it shares it in the drive's website, or the new owner moves the team to a folder in their own drive.
- The codebook import has not been tried with a file written by NVivo, ATLAS.ti or MAXQDA themselves: it was built
  against the REFI-QDA standard, ENLENS's own export and hand-made files.
- The pages this release adds or changes were loaded in a browser, in light and dark and at a phone's width, with no
  error. The storage space's new notes, the reason under the exception's switch and the codebook editor's draft were
  not clicked through there: they rest on their tests.
- None of this has been used by a real team yet.

## 0.18.7 (November 2026): Your project in NVivo, ATLAS.ti and MAXQDA, and the documents a check never read

A project can now be opened in NVivo, ATLAS.ti or MAXQDA, with your codes, quotes, judgements and notes, and a codebook
can go on its own. Each hypothesis also shows which documents its check never read, and can read those that hold its
words. No answer changes unless you press *Read these*.

### New

- **Your project for NVivo, ATLAS.ti and MAXQDA (roadmap G5).** *NVivo, ATLAS.ti, MAXQDA (.qdpx)* on the Hypotheses
  page, the Codes page and a result's downloads saves the project in the REFI-QDA exchange format these programs open:
  every document as text (without the blocks you left out), your codebooks as codes with their definitions, each
  hypothesis as a code with *Supports*, *Partly supports* and *Contradicts*, the labels and judgements that count as
  codings on their quotes, and your notes, highlights and research log as memos. Each coding says whose decision it
  was: yours (your name from Settings), a colleague's, or "ENLENS AI" with the model's name. Two downloads of the same
  project give its items the same ids, so the other program can tell them apart. No AI; changes no result.
- **A codebook for NVivo, ATLAS.ti and MAXQDA.** *Download as .qdc* on a codebook's page saves it as a REFI-QDA
  codebook: its groups, and each code with its definition, when to use it and when not, keywords and examples. Its
  codes keep the same ids as in the project file. On the command line: `enlens export-qdpx` and `enlens export-qdc`.
- **See which documents a check never read.** A check reads only the excerpts it picks, so many documents never come
  up. Under the evidence of a hypothesis, a small card *Documents not read in this check* now says how many documents
  no excerpt was read from, in two groups: those with the search words (an excerpt holds at least two different words
  of the hypothesis or its search words), with *Read these*, a further search limited to them that keeps your
  reviews, as for documents added since (up to one excerpt a document, at most 40 at a press; the card then says how
  many are left, and it waits while excerpts of the check still wait to be judged); and those that share no word with
  the hypothesis, with *Search with other words*. *Which ones* lists them, each opening the document. Theory
  documents, documents added since the check and documents the check was limited away from are left out. A document never read may be off your topic, or say it in
  other words: the count says nothing about how good it is. No AI reads anything until you press *Read these*. The
  Excel summary has a new column, *Documents with the search words never read*. Changes no result.

### Tests

- `test_g5_qdpx.py`: the project file is read as a strict program would (namespace, the schema's order of elements,
  every code and memo a coding or a reference points at exists, every selection inside its text and on the exact words
  of its quote, whose decision each coding is); left-out text stays out, a note on left-out words sits on its
  document, a document no AI may read still goes, the ids are the same in two downloads, the codebook alone shares
  them; the two downloads through the app and the command line. After review: control characters from PDF text in a
  title or a note no longer make the file unreadable; a hypothesis's memo comes before its *Supports* … codes, as the
  schema asks; a judgement on an excerpt read before its document was read again is left out (counted as not placed)
  instead of landing on other words; two passages cut inside a long word join without a blank line.
- `test_n5_unread_documents.py`: the split by the check's own words; one shared word is not enough; theory, unreadable,
  late and limited-away documents left out, a non-scientific one kept; a check that read nothing has none; *Read
  these* adds one round limited to exactly those documents, keeps your reviews and reads every listed document even
  with a small number of excerpts per search; it waits while a round waits to be judged, and a second press gets the
  running job back; the routes, the Excel column and the page.

### Not yet done

- The `.qdpx` has not yet been opened in NVivo, ATLAS.ti or MAXQDA themselves. An export of the test project, and its
  codebook, were checked once against the official REFI-QDA 1.0 schema files (`Project.xsd`, `Codebook.xsd`) with
  `xmllint`, and pass; the tests check the schema's order of elements without the schema file.
- Nothing comes back the other way yet: a project or codebook from those programs cannot be brought into ENLENS.

## 0.18.6 (November 2026): Non-scientific documents, and the documents your answers rest on

News articles and company brochures can be marked as non-scientific, so they never decide an answer on their own.
They are still read and judged. The Documents list also shows which documents your answers rest on. Answers change only
for the documents you mark.

### New

- **See which documents your answers rest on.** The Documents list can now be grouped by the answers behind each
  document (*Behind no answer*, *Behind answers*, *Theory*) or sorted by them (*Most answers*), and a document's panel
  says how many of your answers an excerpt of it counts in. Once five hypotheses are checked, one quiet line above the
  list says how many documents are behind none of them, with *Show them*; the evidence map's line on documents with
  no excerpt that counts now links there too. A document behind no answer may be off your topic, or say it in other
  words: the count says nothing about how good it is. Counted as the evidence map counts, at your strictness setting.
  Changes no result.

### Changes that can alter your results

- **Mark a document as non-scientific.** A news article, a press release, a company brochure or a blog reports no
  method or data of its own. In *Documents* (open a row → *Scientific*) or on the document's page, *Mark as
  non-scientific*. It stays in themes, codebook labels, the excerpts a check reads and key terms, and its excerpts are
  still judged, shown with *Not counted: non-scientific*, but no judgement of them counts in an answer, on either
  side. A hypothesis only non-scientific documents support reads *No scientific evidence found*; a newspaper that
  contradicts a study makes nothing *Mixed evidence*. The assessment under the answer says what they say, and what the
  answer would be counting them. A document can be theory and non-scientific at once. Marking changes the answers of
  the checks that read the document at once: the dialog says how many, and the document's page lists them. Travels
  in a shared project as *Leave out* does. Can change results, only for documents you mark.

### Tests

- **Each test starts with no Claude Code runs in memory.** A run of project "Q" that one test had stopped was still
  remembered by the next test of "Q" in the same worker, which then saw a stopped run instead of an idle queue (a
  macOS CI failure). The tests now clear the runs before and after each test and stop any stand-in still at work.

## 0.18.5 (November 2026): Documents, grouped as you choose

The Documents page groups its list as you choose and stays easy to use with hundreds of documents: calm one-line
documents with small marks, every fact in words when a line opens, and a bar for many at once that can be undone.
Nothing in this release changes results.

### New

- **Documents, grouped as you choose, with a filter.** The Documents page now groups its list: by who may read the
  documents with AI (the first time), by their role (evidence or theory), by what needs a look, or not at all, and
  sorts it by title or newest first. Each group has a head that stays in view while it scrolls, with a count and
  *Select these N*, which becomes *Clear these N* once they are all ticked, and one sentence under it on what the
  group means. A box above the list keeps the documents whose title or file name holds the words you type. A long
  title ends in "…" on its line and shows whole when the line is opened. A closed line shows its marks as small
  icons (a warning, something to check in its reading, read by an earlier reader, theory, a wait for the owner),
  each named when you point at it and said in words in the panel the line opens; it shows its file name only when
  another document has the same title. When a document's setting changes it moves to its new group without the
  page jumping, and glows where it lands. *3 documents need a look* now has *Show them*.
- **Made for long lists.** Under the filter, each group's count takes you to it ("Claude: 266 documents · Local AI:
  27 documents · No AI: 14 documents"); a group's head stays under the page's top while its documents scroll, and
  folds away (remembered per project). The bar for the ticked documents stays at the bottom of the window and says
  how many of them the filter or a fold hides; a line above the list leads to it; after a change the ticks are
  cleared and the message has *Undo*, which asks first when it would let Claude read documents again. Once a
  project has documents, *Add documents* is one line that opens.

Nothing here changes results.

### Tests

- The design tests know the Documents list's own tick (DESIGN 9.5) and its title room; source tests follow the
  owner's word in the panel. Checked in Chromium on a project of 307 documents: grouping, folding, the jumps, the
  filter, moves that open a folded group and keep the focus, the bar's change and its Undo (with the question before
  Claude may read again), phone, dark and the drawer open.

## 0.18.4 (November 2026): A theory's concepts drafted by the AI, and how often the AI is right

The AI can now draft a theory's concepts for a codebook, each definition quoted from the theory and checked, and each
release says how often the AI's answers are right on a set of invented documents whose right answers are known. The
manual is arranged by what you need, starting with a walk-through of a first project. Nothing in this release changes
results.

### New

- **A codebook from a theory document: the AI can draft the concepts.** In *New codebook*, *From a theory document*,
  the list of concepts found without AI now has a **Draft with AI** button. The AI reads the passages of the theory
  where those concepts are defined or used most, and drafts the theory's own concepts: each with a short name, its
  definition quoted exactly from the theory with its page, and one line on why it is a concept of the theory. Every
  quote is checked against the document, and a quote that is not there, is shorter than three words or only repeats
  the concept's name goes back to the AI to be fixed. The AI's concepts join the end of the list **unticked and marked
  *AI draft***; a concept already on the list is not offered twice. Their examples still come only from your evidence
  documents, never from the theory and never from the AI, and only when you tick them. The document's own AI setting
  decides who reads it: Claude, only a local AI on this computer, or none (then the button is not offered, and the
  dialog says why). The draft waits its turn like any AI job, goes to Claude Code's queue when Claude Code is your AI,
  is written in the research log, and asking again for the same document reuses the answer; closing the dialog stops
  a draft still running. Nothing changes until you tick a concept and make the codebook, so nothing here changes
  results.
- **The validation report's AI half.** Each release now carries `validation-report-ai.md` beside
  `validation-report.md`: how often ENLENS's AI gives the right answer on a small gold set of invented documents on
  remote work, whose right answers are known (about 30 hypotheses to check and 100 passages to label with a codebook
  made for it). Per kind it gives the share of right answers and Cohen's kappa, how many answers were first rejected
  for a quote that is not in the text, and how often a second run gave the same answer. It is made from a recorded,
  dated run, and says its limits: invented, tidy documents, a small set, English only. The first run (Claude through
  Claude Code, 13 November 2026) gave the right verdict for 93% of the hypotheses and the right decision for 99% of
  the codes, and a second run gave the same verdict for 97%. Changes no result.
- **The manual is arranged by what you need.** *Start here* has a new walk-through, *Your first project, start to
  finish*: six invented documents, from adding them to the Excel file. *How to…* holds the steps for each task,
  *Look it up* the settings, glossary and command line, and *How it works* the explanations, which have moved out of the
  task pages: how a check reaches its answer, how documents are read, how two copies of a project come together, and how
  the AI is used and limited. Every old page keeps its place. Cannot change results.

### Fixed

- **A theory's concepts read top to bottom.** In *From a theory document*, a concept with examples showed its
  definition and its examples side by side, which squeezed the definition into a narrow column on a phone. The
  examples now sit under the definition.

### For developers

- **Rules on GitHub** (roadmap J1.2). A change reaches `main` through a pull request whose seven *Tests* jobs are
  green, `main` cannot be force-pushed or deleted, and a release tag `v…` is never moved or deleted. Repository admins
  may bypass both rules, so the owner's release order is unchanged. See *Rules on GitHub* in `docs/DEVELOPING.md`.
- **`views/sources.js` is split along the pages it serves** (roadmap H6, tidier code). The Documents list stays in `sources.js`, which still exports `renderSources` and `renderDocument`. A document's page is `views/doc-page.js`, with its parts beside it: `doc-leave-out.js` (Restore and Leave out in place), `doc-reading.js` (the Reading and Page panels), `doc-codes.js` (Codes), `doc-lookup.js` (Key terms, References and Search) and `doc-shared.js` (what the list and the page share). The page hands its panels one `ctx` object instead of sharing a closure. Nothing changes on screen.
- A new kind of AI task, `theory_codes` (prompt `theory-codes-v1`; Sonnet stepping up to Opus, the large local model;
  the `enlens-namer` helper, whose instructions now cover it): one task per draft, its payload the document's Level-0
  candidates and up to 12 of its passages (24,000 characters). `theorycodes.ai_offer`, `make_ai_task`, `draft_with_ai`
  and `ai_drafts`; the answer stays with the task (`results`), and the drafts are read from it. Routes:
  `GET` and `POST /api/projects/<p>/codebook-theory/<doc>/ai` (the second starts a `theory-codes` job). Settings'
  table of models per task has a new row, *Codes from a theory document*. The research log's new kind is
  `codebook-drafted` (group Codebooks).
- **`enlens validate prepare | score | report`** (`validation.py`): a new project from the gold set in
  `tools/validation/` with its checks and labels queued; the answered project (and a second pass, `--again`) scored
  into `tools/validation/runs/<date>-<route>.json`, every answer with its model, prompt version, ENLENS version and
  date; and the report made from the newest run file with no AI, as the release workflow does. When to record a new
  run, and how: docs/DEVELOPING.md.

### Not yet done

- The AI drafts concepts from at most 12 passages of the theory: in a long book, concepts defined only in passages it
  is not given are left to the list found without AI, or to you.
- No reference set of real documents filled in by a person: the gold set is invented, small and in English only.
- The recorded run is on Claude only. A run on a local model (Ollama) is not recorded yet: it needs a computer with
  memory to spare for the model.

## 0.18.3 (November 2026): Nothing off to the side

Wide grids tell you what is out of sight and open full screen, and the Documents page becomes a list of one-line
documents that open, so no important information sits off to the right. Nothing in this release changes results.

### New

- **Wide grids say what is out of sight, and open full screen.** A grid wider than the page (the Evidence map, Codes
  by document, Themes) now says which columns it shows, with arrows and a **Full screen** button. The line reads, for
  example, "Documents 1–6 of 23", and the arrows move the grid one view at a time. In full screen the grid fills the window and scrolls every way like a
  spreadsheet, and its header row and first column stay in place. Escape or *Exit full screen* returns to the page;
  following a link from the grid also closes it.
- **Themes: documents run down the page.** In *Documents by theme* the documents are now the rows and the themes the
  columns, so a project with many documents runs down the page instead of off to the right.
- **Tables in the reading view fit the column.** A table taken from a document wraps its words to the reading column;
  only cells that are figures stay on one line.
- **Less scrolling sideways elsewhere.** Settings' table of models per task and a model test's results stack into
  labelled rows when space is short, like the other tables. In search results, a long phrase found is cut with "…".
  Long names no longer widen the tables that compare versions or pick groups. The drawer's tabs no longer run under
  its close button.
- **The Documents page is a list of one-line documents that open.** Each document is one line: its title, who may
  read it with AI, its role, a wait for the owner and anything that needs a look. The arrow at the end of a line, or a
  click on the line, opens a panel under it that names every fact and holds its controls: the file, who may read it
  with AI (three buttons, plus the note on why), how much Claude has read and *See what it read*, how it was read, its
  role, its place in the bibliography, *Open the document* and *Remove…*. The bare "text", "—" and "0%" of the old
  table are gone, and nothing hides in a column off to the side. Ticking documents shows a bar that stays in view, with
  one button per setting instead of a select and *Apply*.

Nothing here changes results.

### For developers

- `heatGrid(table, { label, unit })` (lib.js) draws every heat grid in its frame, with the bar, the arrows and Full
  screen (a native `<dialog class="grid-full">` the same frame moves into and back). `accessSelect` is gone: the
  Documents list sets a document's AI access with `choice()` in its panel. DESIGN.md 4.20, 4.24, 4.25 and 9 say how.

### Tests

- The design tests know `heatGrid` (it is on the reference page), the new soft-teal state of an open document, and the
  Documents list instead of its table; source tests follow the citation, the marked lines and the panel's actions.
- Checked in Chromium: a 30-column grid's bar, its arrows (no column stepped over), Full screen (header row held,
  scroll kept, closed by Escape and by a followed link); the Documents list at 1440 and 539 px, a setting changed,
  the question before loosening one and its Cancel, the bulk bar. The whole suite passes.

### Not yet done

- Themes, documents by theme, was not seen with a real theme run (the demo project has none).
- Tilted column heads would let narrow count columns fit, so a grid of a dozen themes would not scroll at all.

## 0.18.2 (November 2026): Sharing you can find, and a team you can see

Share an item with one press and see where it goes, find your team without opening the research log, and read more of
an excerpt where the excerpt ends. Nothing in this release changes results.

### New

- **More of an excerpt is *more…* at its end.** On a check's result page, the *In context* button in each excerpt
  card's row of actions is gone: the excerpt now ends in *more…*, which shows the whole excerpt the AI read with the
  ways into the document under it (the document at this place, the original file, a highlighted copy), and then reads
  *less*. The row keeps *Agree*, *Not about this*, *Judge differently…* and *Details*. Selecting a sentence to quote
  never takes *more…* along. Cannot change results.
- **Sharing is a choice you can see.** Under the title of a check, a set of themes or a codebook of your own, the
  small *Private* tag and *Share* button are now one choice: *Private* or *Shared with your team* (*Shared* while the
  project has no team). The one that holds is highlighted; press the other to change it, and taking a shared item
  back still asks first. While an item is shared, a line under the choice says where it goes (*Goes to Ben and Chloé
  at the next round*, then *Sent to your team today at 15:44*) and *See what you shared* opens the Team tab. A
  colleague's item shows whose it is and has no choice. Notes, log entries and links between terms keep *Share* and
  *Unshare* in their cards. Cannot change results.
- **The team has its own row under the project's name.** In a project with a team, the sidebar shows *Team* and its
  state (*synced 15:44*, *syncing now…*, *3 new*, or in amber *offline*). Press it to open the Team tab beside the
  page. The *Research log* button now always opens the research log. On a phone the row is in the menu, and the
  button in the top bar says *3 new* when work came in. A project without a team looks as before. Cannot change
  results.

### For developers

- `tools/manual_screenshots.py`: a picture of one element clips the page where the element is (after scrolling,
  `excerpt-card.png` showed the Evidence heading above the card). The picture is taken again, with *more…*.
- `briefOf()` and `forgetBrief()` (views/team-state.js): the sharing line's words from the folder's state and the
  poller, and a fresh look after each share or unshare.
- `teamLine()` (lib.js, DESIGN.md 5.1), `shareChoice()` and `shareWhere()` (views/share.js), `teamBrief()`
  (views/team-state.js); the window event `enlens-sync-state` carries the poller's state after each look, and
  `enlens-drawer` takes `detail.section`.

### Not yet done

- The team line does not yet turn amber for a question that waits for your word: it counts it in *N new*, as the
  Team tab does.

## 0.18.1 (November 2026): theory documents, the assessment in words, and a mix of local and Claude

Keep your theory out of the evidence, read each answer in words, and share the AI's work with a local model. Theory
documents (the books your research is read through) can be kept out of the evidence and turned into a codebook; each
answer gets a short assessment in words, made by rules; a local model can take a share of the AI's work beside
Claude, and *How much thought* replaces the speed choice; concepts gain links found in the text, paths and change over time;
reader 5 finds ruled tables and figures; the bibliography can be checked for retractions; long lists load as you
scroll. **Reader 5, the mix of local and Claude, *How much thought* and kept answers can change results**: see below.

### New

- **Mark a document as theory: the lens, not the evidence.** A book or paper your research is read through (a theory
  of practice, a systems text) can be marked *Theory*, in the Documents list (each row's menu) or on the document's
  page. It is still read, searched, opened and noted as before, but it is left out of themes, labelling with
  codebooks, the excerpts a check reads, key terms and the glossary's counts (and so of the evidence map). You set
  it; ENLENS never guesses: a study that *uses* a theory is still evidence. Marking or unmarking changes no result by
  itself: the document's page lists the themes, codebook labels and checks made with it in, with links to make them
  again without it. In a shared project the mark travels like *Leave out*: the Owner's or a Co-owner's holds at once,
  a Member's is a proposal for the owner to accept. Cannot change results by itself; what you make afterwards
  leaves the theory out. (Roadmap K2, part 1.)
- **A codebook from a theory document.** The codebook editor has a third way to start, beside *Start fresh* and
  *From the themes*: *From a theory document*. ENLENS offers the theory's own concepts as draft codes: the terms it
  defines ("a stock is …", "by a reinforcing loop we mean …", "X is defined as …"), its headings and the words it
  uses often, each with its **definition quoted from the theory, with its page**. Examples come **only from the
  evidence documents**, offered by their words and kept only when you tick them, so the labeller learns what the
  concept looks like in your field, not in the theory's own examples. Tick the concepts to keep; it is then an
  ordinary codebook, to edit, try and use. No AI. Cannot change results. (Roadmap K2, part 2.)
- **The assessment in words.** Under a hypothesis's answer, a few sentences say what it rests on: how many documents
  stand on each side, the contradicting side quoted (and both sides when the evidence is mixed), a warning when one
  document, one year or one kind of document carries most of the support, what holds for each part, and what is not
  counted (below your strictness, or waiting for your judgement or the local model). They are made by fixed rules
  from the judgements, never written by an AI, so they read the same each time. When your own judgements give another
  answer than the AI's alone, it names the judgement that moved it ("Your judgement on Jones 2022, page 12 turned
  this from Supported to Mixed evidence"), and the research log records each such change. The Excel summary, CSV and
  JSON carry it too. Excerpts of documents no AI may read, or only a local one, are counted, never quoted. Cannot
  change results.
- **The mix of local and Claude.** With Claude Code and a local model both set, *Settings → AI → The mix of local and
  Claude* shares the work: *Mostly local* (the local model answers every kind of task but second opinions),
  *Balanced* (labels, concept links, search words, theme names and references on the local model; Claude judges
  excerpts) or *Best quality* (Claude for everything, as before: the default). The local model answers first, on this
  computer; an answer it is unsure of, that fails the quote check, or that judges an excerpt as contradicting goes
  up to Claude, only for documents Claude may read, and the local answer counts meanwhile. Claude Code's helpers leave
  the local model's share alone while it answers (the queue lists it *for your local model*); when the chosen local
  model cannot be used (it is not installed, or its server is off), Claude Code answers instead. Can change results.
- **How much thought, not how fast.** Beside every *Start Claude Code*, *Energy efficient · Balanced · Intelligence*
  replaces *Slower · Normal · Faster*: it says which Claude models answer each kind of task, and how hard they think.
  Balanced is the recommended table; Energy efficient starts each kind one model lower (judging excerpts never below
  Sonnet), Intelligence one higher, with low or high effort asked of the helpers. The choice is kept, and is the same
  one as in *Settings → AI*. How many helpers work at once is now chosen only in *Settings → AI* (*Helpers at once*).
  *Let the auditor use Fable* stays its own switch. Can change results, as any change of model can: each answer
  records its model.
- **At your plan's usage limit.** When Claude Code stops at your plan's usage limit, the queue page says so (and when
  it resets, if Claude Code said), and *Settings → AI → At your plan's usage limit* chooses what happens: wait and
  continue later (the default), or let the local model answer what waits, where it may. Can change results, when the
  local model answers.
- **See whether your local model is good enough for a kind of task.** *Settings → AI → Agreement between routes*
  has your local model and Claude answer the same sample of your own tasks of one kind (checks, second readings,
  labels or links), and shows how often they decide the same, with Cohen's kappa and a plain sentence: from 0.8 good
  enough, from 0.6 fair, below that poor. Before it starts, the box says how many tasks are asked of each route (an
  answer a task already has is reused, so only what is missing is asked), and how many are left out because Claude may
  not read their documents. It runs only when you press the button, as it uses your plan (or API credit). Nothing is
  stored in the project's results; what is sent to Claude is noted in the list of what left your computer.
  Cannot change results.
- **Relations found from the text.** When the glossary is made, ENLENS now proposes links between concepts from the
  sentences themselves, without AI: "X such as Y" and "Y and other X" (broader and narrower), "X, also called Y" and
  "X (also known as Y)" (the same), "X leads to / causes / reduces Y" (*leads to*, a new kind of link) and "X instead
  of Y" (*replaces*, also new). Only between terms the glossary knows, and only when the connecting words alone stand
  between them; words inside quotation marks are passed by. Each proposal shows the sentences it was found in, each
  with its document and page, and waits for you to accept or reject it, as links from search by meaning do. English
  sentences only, for now. Cannot change results until you accept a link. (Roadmap D2.)
- **Paths between two concepts.** A concept's page has a new card, *Paths to another concept*: type another concept
  and ENLENS lists the shortest chains between them, through the links you accepted and the concepts the documents
  mention together more often than by chance (by PMI). Each step shows the passages that join its two concepts, so
  you can follow an argument the corpus already makes. A list, not a drawn map. Cannot change results. (Roadmap D3.)
- **A concept over time and across groups.** A second card, *Over time and across groups*, shows how the concept is
  worded and what it is mentioned with, by publication year (from the works in your bibliography; documents without
  a year are counted apart), or in two sets of documents you pick on the page (policy against academic, one country
  against another; not kept). Theory documents are left out of both cards. Cannot change results. (Roadmap D3, D4.)
- **Check the bibliography for retractions and corrections.** *Check for retractions* on the Bibliography page
  asks Crossref, which carries Retraction Watch's list, whether the works of your bibliography and your documents
  have been retracted, corrected or flagged with an expression of concern. A warning stands under the title of each
  affected work (a retraction is the serious one), and an excerpt from a document whose work has a notice shows a small
  warning in a check's results. The page keeps the date of the last check. It runs only when you press the button
  (or `enlens retractions <project> --check`), sends only DOIs (no name, no email address, no project name), leaves
  out works whose document is marked No AI, and sends nothing under local-only. Cannot change results.
- **A result made by an earlier ENLENS says so on its own page.** A check, a set of themes and the Codes page now
  name the earlier version behind them in the line under their title ("Made with ENLENS 0.17.2", or "12 labels made
  with ENLENS 0.16.1" for a codebook's labels), with what that means in its tooltip. Results made by this version
  show nothing new. The Overview kept its summary of every result. Cannot change results.
- **Long lists open at once and fill in as you scroll.** The Search page shows the first 100 lines of a search and
  loads the next ones when you come near the end, instead of Previous and Next. A line under the list says how many
  are shown (*100 of 1,400 lines*), and *Show more* does the same from the keyboard. If a page cannot be loaded, the
  line says so and *Try again* asks for it again. The answers on the Hypotheses page and the excerpt cards of a long
  check (more than 40 in a list) are drawn the same way, and so is the Documents list. *Next to review*, the *Show*
  buttons of the answer's
  sentences and the jumps back from a document draw the card they go to first, and printing draws every card. Cannot
  change results.
- **Judging an excerpt no longer draws the whole result again.** Only its card (or its row in the table), the answer,
  the counts and the part's own summary change; the scroll position, the open folds and the cards already drawn stay
  as they are. A judgement that changed the answer says so once under the answer (*Just now: Your judgement on …
  turned this from Supported to Mixed evidence*). An excerpt that moves to another list, such as *Not about this*,
  still draws the page again, with its note where the card went. Cannot change results.
- ***Become the owner* says what becomes a proposal.** Its dialog now says that what colleagues removed or left out
  in their own copies before becomes their proposals, all at once; and each colleague's Team tab says so once when
  it happens ("2 documents you removed … are now your proposals to Anna"). Cannot change results.

### Changes that can alter your results

- **Reader 5 finds tables from their ruled lines, joins a table that runs over a page, and keeps figures as blocks of
  their own.** A table whose cells hold sentences, or whose numbers are aligned on the right, was read as paragraphs,
  because reader 2 found tables only where their columns have clear gaps. Reader 5 also uses the lines and boxes a PDF
  draws: a table ruled in a grid, or set with a rule above, under the header and below, is found with its rows and
  cells, left out of what searches, codes and checks read, and shown as a table in the reading view (and for Excel).
  A table at the foot of a page and the table at the head of the next, with the same number of columns and width, are
  one table (its header row once, if the next page repeats it). A chart drawn in lines and boxes, and an image, become
  one block each: its page, where it stands on the page, the words inside it (left out of passages, as before) and its
  caption (*Figure 3. …*), which stays a block of its own and still counts for checks. The picture itself is never
  stored and never sent to an AI: the reading view draws it from the original PDF when it is shown (`GET
  …/figures/<n>.png`), so a figure costs a page number, a box and its caption, and a large corpus does not grow. A
  Word file or web page keeps an image's alternative text as a block that is left out of passages, without the
  picture. **Can change results, for documents you move to it.** New documents are read by reader 5; documents already
  in a project keep their reading, and every result in them stays where it is, until you press *Read with the new
  reader*. A box round one paragraph is not a table, a logo repeated on every page, an icon and a scanned page are not
  figures, and a table or figure in a page that has no text layer (a scan, read by OCR) is not found.
- **Measured before it ships** (`enlens measure --reader 4 5`, four new documents of known text added to the reading
  test, the six of 0.15 unchanged). Reader 5 reads every old document as reader 4 does and the new ones better:

  | Document | Reader 4: words that belong · left-over table or figure text · tables (rows) · figures | Reader 5 |
  |---|---|---|
  | (g) table ruled in a grid, sentences in its cells | 84.2% · 0 of 5 · 1 (4) · 0 | 100% · 0 of 5 · 1 (4) · 0 |
  | (h) rules above, under the header, below | 100% · 0 of 6 · 1 (5) · 0 | 100% · 0 of 6 · 1 (5) · 0 |
  | (i) ruled table over two pages, header repeated | 97.3% · 1 of 42 · 1 (7 of 41) · 0 | 100% · 0 of 42 · 1 (41) · 0 |
  | (j) a chart with labels, and a picture, each with a caption | 93.0% · 5 of 6 · 0 · 0 | 100% · 0 of 6 · 0 · 2 |

  Average over the ten documents, reader 4 → reader 5: words kept 99.97% → 99.97%, words that belong 97.4% → 99.97%,
  reading order 99.97% → 99.97%, words run together 0.1 → 0.1, words broken apart 0 → 0, left-over running heads,
  notes and table or figure text 0.6 → 0. Reader 4 already finds table (h) and part of (g) by the gaps between its
  columns, so there reader 5 changes the words that belong (g) and the box (h: the rules' width), not the table.
- **The same question is not asked twice.** An AI answer that passed the checks is kept by the question asked: the
  kind of task, its instructions, the model and the text it read (not the task's name). When a task asks the same
  question again, of the same model (a check run again on the same excerpts, a document read again by a new reader,
  the same passage in two documents), it is answered from the kept answer, after the quote check against its own
  text; one that does not fit is not used and the model is asked. An unsure answer (one a stronger model would
  read again) is never kept, so a kept answer never stands where a stronger model would have read; a document's AI
  setting is checked first, so a document no AI may read is never answered by an AI's answer to the same text.
  Readings asked again on purpose (*Read again*, *Ask a stronger model*, second opinions) and model tests are always
  asked fresh. Each such answer says so in *How
  these results were made* (its route ends in *(kept answer)*). Faster, cheaper and more private; can change results,
  as a kept answer stands where the model, asked again, might have answered otherwise.
- **A small codebook once per batch.** When Claude Code takes a batch of passages to label whose candidate codes are
  40 or fewer in all, the codes' descriptions come once with the batch, and each passage names only its codes. Fewer
  tokens of your plan; can change results, as the model reads the same codes laid out differently.

### Releases

- **One version number, from the release tag, and a release made by merging a pull request.** Nothing is typed in three
  places any more: the version of ENLENS is made from the tag of its release, and `enlens update` in a git copy installs
  it again when a new release comes. A release now starts with one command, which joins the changes, writes the README's
  *New in* and the app's *What's new* from them and opens a pull request; merging it tags the release. Every release
  file carries a signed note of which workflow and commit built it (`gh attestation verify`), the packages the tests
  install are pinned in a lock file, Dependabot proposes updates, every GitHub Action is pinned by its commit, and the
  install line of each published release is tried again on Linux, macOS and Windows, then every Monday. Cannot change
  results.

### Fixed

- **An answer from the Claude API no longer says it was made at temperature 0.** ENLENS sends the Claude API no
  temperature (nor a seed), but recorded *temperature 0* with each of its answers in *How these results were made*.
  It now records none, as for Claude Code. Answers made before keep their record. Cannot change results.
- **What is new is a short note in the corner again.** 0.18.0rc1 moved it to a *What's new* button above *Settings*.
  Now, after an update, the note is back in the bottom right corner, in the same quiet style as before, but it holds
  only the version, its title and subtitle, and *Read what's new*, which opens the list of points in a dialog. Reading
  it or closing it (x or Escape) marks it read, so it comes once. Settings and Find still have it always.
- **A colleague's removal is no longer undone without a word.** When a Member removed a document and the owner,
  not yet knowing of it, took the same document out and in again, the Member's removal was quietly undone in their
  copy. Now it is undone only when the project went on *knowing* of it (its card then says the document was removed
  and added again since); otherwise it stays out of the Member's copy and their proposal waits for the owner.
  Cannot change results.
- **A former owner's late answer no longer shows as *Accepted*.** After a take-over, an answer the former owner gave
  offline to a proposal the new owner had not answered showed as *Accepted* on its card, although it changed no
  document. It now waits for the new owner, as their late changes to the documents already did. Cannot change
  results.
- ***Not now* on a take-over holds in every browser.** It was kept only in the browser where you clicked it; it is
  now kept for you in the project. Cannot change results.
- **A project zip from a newer ENLENS is refused in words.** Opening such a zip as a new project now says to update
  ENLENS first and changes nothing, as bringing it into a project and the shared folder already did. (ENLENS 0.17.0
  to 0.18.0 still open such a zip without a warning: that cannot be changed after the fact.) Cannot change results.
- **Taking a project back never loosens an AI setting.** After *Take the project back*, a looser setting that your
  copy had gone on from (by your own stricter setting) could be put into force again without your click. It is now
  only offered, as every looser setting is. Cannot change results. (Found by the randomised roles test.)
- **A second take-over at the same point is refused in words.** Taking a project over twice at the same point of its
  history, after two different owners, left the copies disagreeing about the owner without a word (a copy keeps the
  first record it holds). ENLENS now refuses the second and says what to do: ask the owner to hand it over, or follow
  your earlier take-over. Cannot change results.
- **Copies agree again after two take-overs at once.** When two colleagues took a project over at the same time and
  the team then settled on the earlier one, what that owner did next (a removal, a role) never reached the other
  copies: their older rows of the later take-over, which no longer counted, kept the new ones out. Now the newest row
  of each person always comes through. Can change results: copies then hold the owner's removals and roles, as the
  owner's copy does. (Found by the randomised roles test.)
- **A removal is noted as the word of whoever keeps it.** A document a former owner removed, kept removed by the new
  owner's copy, was noted as removed "by" the former owner, who may be a Member in your copy by then; it is now the
  owner's word that is noted. Cannot change results.

### For developers

- `docs/METHODS.md` (how a check, labels, concepts and themes work, with references, for a methods section) and
  `docs/PRIVACY.md` (what leaves the computer, when and to whom, for an ethics application or a data protection
  assessment), linked from the README, the manual's hub and its privacy page (roadmap J4.4).
- The test files are named by topic, not by version (roadmap J1.11): 170 files renamed once.
- `runs.made_with_one(app_version)` and `runs.labels_made_with(ws, framework)`; `made_with` in the answers of
  `GET …/hypotheses/<id>`, `GET …/themes/<run>` and `GET …/profile`; `lib.js` `madeWithFact(m)` for a page head's
  facts. Tests: `tests/test_version_on_each_result.py`.
- `conceptpaths.py` (`paths`, `over_time`, `compare_groups`); routes `GET /api/projects/{p}/concept-paths?from&to`,
  `GET /api/projects/{p}/concept-time/{term}`, `POST /api/projects/{p}/concept-groups/{term}`.
- `reader5.py` (new): `record` (pdfminer's lines, boxes and pictures per page, `reader._pdfminer_pages(path, shapes)`
  for version 5 only), `ruled_tables`, `figures`, `place`, `join_tables`, `link_captions`, `mark_text_figures`.
  `reader.Block` has an optional `box` that `bbox` uses when set (readers 2 to 4 never set it); a figure's
  `Block.caption`
  holds its caption. `READER` is 5 in `reader.py` and `ingest.py`; `RawDoc` has `before_5` (what readers 2 to 4 read of
  a Word file or web page) and `figures` (their images' alternative texts); `ingest._read_docx` returns six values.
  A figure without words is a block with `start == end` (no passage, a row in `blocks` with its box); the reading
  report has `figures` and `tables_joined`. `pdfmake.Page.rule/box/image` draw ruled lines, boxes and grey pictures for
  test PDFs. `measure.make_table_figure_texts` makes the four new documents; `measure.run` adds them when reader 5 is
  among the readers; `measure_case` gives `tables_found`, `table_rows` and `figures_found`.
  The fingerprints of readers 2 to 4 are unchanged (`tools/reader_fingerprints.py` on the demo corpus and the known
  texts: 0 differ). Tests: `tests/test_reader5_tables_figures.py`.
- `canon.hist_json` gains `seen`: the removals proposed for the document that its writer had seen when it last
  changed the document's state (`ownership.removal_spent`). A new owner writes, once, a mark in `decisions`
  (`proposal` `~restamped:<place>`, `knew_json` the former owners' answers it held); a former owner's answer not in
  it no longer counts. Both are ignored by ENLENS 0.18.0, so the sync format stays 4. `canon` and `roles` rows are
  merged by their writer's number alone (`sync/owner_merge.py`), as `decisions` were; a copy still on 0.18.0 ranks
  them by place first, so after two take-overs at once it may keep the older row until it is updated.
- `concept_links` rows with source `pattern` (`textrelations.py`), their sentences in the new table
  `concept_link_sentences`; `terms.LINK_RELATIONS` gains `effect`, `effect_of`, `replaces`, `replaced_by`.
- `documents.role` (`NULL` evidence, `"theory"`; room for N3's `"working"`) is read from the block choice
  `role:theory` (`docrole.py`), so the mark syncs, merges and is proposed as block choices are, with no new sync
  format. Every filter goes through `docrole.evidence_sql()` / `theory_docs()`. `search.rank_passages` gained
  `evidence_only` (default true; the Search page's search by meaning passes false; documents named in `doc_ids` are
  kept). Routes: `GET /api/projects/{p}/document-roles`, `GET`/`PUT /api/projects/{p}/documents/{d}/role`.
- `benchmark.agreement`, `agreement_plan`, `agreement_kinds`, `kappa`; `GET …/agreement/plan` and
  `POST …/agreement`. Tests: `tests/test_agreement_between_routes.py`.
- `routing.THOUGHTS`, `Router.thought`, `Router.effort(kind)`; `routing.MIXES`, `mix_kinds(settings)`,
  `judging_changes`; `tasks.mix_local`, `answer_locally_first`, `answer_mix_waiting`; `taskqueue.limit_reached`,
  `status()["for_local"]`, `["thought"]`, `["effort"]`, each kind's `effort`; settings `claude_thought`, `ai_mix`,
  `at_limit`; `tasks.lent_to_local`, `to_claude` (the local model holds a task it answers: `claimed_by` `local-…`);
  `POST …/queue/run` with Claude Code answers the mix's share here (`{"local": "all"}`: everything it
  may). Tests: `tests/test_ai_mix.py`.
- `assessment.assess(ws, hyp_id, res)` → `{"sentences": [{"text", "rule", "refs"}], "moved_by"}`, in
  `hypothesis_result(...)["assessment"]`; `claimcheck.set_judgement` now returns
  `{"hyp_id", "before", "after", "moved"}` and logs `verdict-moved`, at the strictness the page shows
  (`threshold`, also in the body of `PUT …/judgements/…`). Tests: `tests/test_assessment.py`.
- Table `ai_cache` (key = SHA-256 of the kind, prompt version, model, system and user prompt); `tasks.cache_key`,
  `cached_answer`, `answer_from_cache`, `avoided(ws)` (tasks answered from kept answers, per kind);
  `ingest_result(..., cached=True)`; `prompts.shared_codebook`, `user_prompt(..., codes_once=True)`; a batch of
  `next_tasks` says `codebook_once`. Tests: `tests/test_fewer_ai_tasks.py`.
- `lazyList()` in `lib.js` (documented there): the first page, the next ones from an `IntersectionObserver` on a
  footer or from *Show more*, `reveal()` for a card that is not drawn yet, `reset()`, one request per page. It takes
  the whole list (`items`) or pages from the API (`fetchPage`, with `first` when the first page is known).
- `GET …/hypotheses` takes `offset` and `limit` (100 when not given) and answers `total`, `offset` and `limit`; without
  `offset` it answers as before.
- The result page's `applyJudgement()` fetches the result again and `patchInPlace()` makes only the changed parts
  again; `inPlacePlan()` says when it cannot and the page is drawn whole.
- `pyproject.toml` has `dynamic = ["version"]` and `[tool.setuptools_scm]` (`post-release` versions, no local part,
  `0.0.0` without git); `enlens_claims.__version__` reads the package's metadata, then `git describe`, then `0.0.0`;
  `update.version_in` reads a git copy's newest release tag; `server._installed_version` reads the metadata afresh.
- `tools/release.py`: `check` compares the tag and the changelog's top entry, `assets --expect vX.Y.Z` the wheel's
  version, `prepare X.Y.Z "title" [--go]` (a dry run unless `--go`), `sync-notes [--check]`.
  `.github/workflows/tag-release.yml`, `published-install.yml`, `dependabot.yml`, `uv.lock` (with a `ci` extra),
  `actions/attest-build-provenance` in `release.yml`. `docs/DEVELOPING.md` has the steps.
- The README's *New in* stands between `<!-- new-in:start -->` and `<!-- new-in:end -->` and is written by `release.py`.
- `retractions.lookup`, `status`, `for_docs`, `for_items`; the table `retractions`; `GET …/retractions` and
  `POST …/retractions/check`; `notices` on each work of `GET …/bibliography`; `ENLENS_CROSSREF_URL` sets another
  address. Tests: `tests/test_retractions.py`.
- `claimcheck.py` split into `verdicts.py`, `check_results.py`, `check_exports.py`, `judgements.py`; `claimcheck`
  re-exports every name, so add-ons and imports keep working. Cannot change results.

### Tests

- The randomised roles test now also takes the project over, answers the question (follow, keep, *Not now*), sends
  zips after a take-over, turns the documents switch on and off and opens the Team tab without a round, and checks
  that no document leaves a copy without its person's own removal or the word of its current Owner or a Co-owner.
- `tests/test_release_pipeline.py`, `tests/test_release_prepare.py`, `tests/test_doc_links.py`: the version flow, the
  workflows' shape (with PyYAML), pinned actions, the lock, links between documents, a manual section for every feature,
  and *New in* matching the changelog.

### Not yet done

- The optional AI draft of a theory's concepts and definitions (Level 2 or 3, roadmap K2 part 2) is not built: only
  the Level 0 candidates are offered.
- Words set in italics are not offered as concepts: the readers keep boldness but not slant.
- The concept map (roadmap D1) that would draw these paths.
- **Text inside figures is not read (no OCR of figures)** and **no picture is stored**: both would make a large corpus
  heavy, so the picture is drawn from the original PDF each time it is shown.
- **Tables in scanned pages stay unfound** without GROBID or Docling (roadmap A1).
- A table set with rules above and under its header but no rule below its last row, and a table that has no rules
  and no clear gaps between its columns, are not found from their rules. A table that runs over a page is joined only
  when it is the last block of one page and the first of the next (a *Table 1 (continued)* line in between stays a
  caption of its own).
- Merged cells are read as one cell of the first column they start in; a cell whose words run across a rule is
  read as its first column's.
- A chart whose labels are in the body's type size and stand far from it, or whose axes are far from its drawn
  area, may leave some of its words in the text. A drawing with more than 900 characters of text in it, or a page laid
  out with boxes (a slide), is not taken for a figure.
- Images in Word files and web pages: the alternative text of an image inside a table cell, and of an image in a
  header or footnote, is not kept. A picture's own caption is the text Word or the page already holds.
- Relations in other languages than English.
- Themes, search words, hypothesis splits and term resolutions have no decision to compare, so they are left out.
- Only the sample's agreement is shown; it is not kept between visits.
- The mix lends work from Claude Code only. With the Claude API as the main route, one route still answers every
  task (and the local model reads only documents marked *Only a local AI*).
- An unsure answer of the local model for a document marked *Only a local AI* is not passed to a larger local model
  or to you; it counts, as before.
- The Claude Code plugin's `/enlens-run` does not yet pass the effort the queue names to its helpers (the models it
  does).
- The words of an AI are not offered beside the rules' sentences (the roadmap keeps that for later, marked as the
  AI's).
- `enlens measure` and the validation report do not show the tasks avoided yet (`tasks.avoided` is ready).
- Passages are not screened further on this computer before the AI reads them (H4's first half): the keyword and
  meaning passes already choose what a label or a check reads.
- The Hypotheses page pages its answers in the browser, not by the server's `offset`: the buttons above the list act on
  every answer shown, so the page needs all rows. The server paging is there for other callers.
- The table view of a check's evidence is not drawn in pages.
- The release pull request and its tagging (`tag-release.yml`) and the weekly try of the published install have not run
  on GitHub yet: this release was tagged by hand. The build's own requirements (`setuptools-scm`) are not in the lock
  file.
- Works without a DOI are not looked up (matching by title would send titles).
- A link found in the text that comes from a colleague arrives without its sentences: they are made again with your
  own glossary, the next time it is made.
- A lookup is not repeated by itself: press the button again to see new notices.
- **The AI half of the validation report** (roadmap J4.3) is not made: it needs a set of right answers to score
  against and a recorded run on Claude. The report still holds the half that needs no AI.
- Under local-only, the check for a new version on GitHub still runs, and a Claude chat's connector is not refused
  (it shows project names and the titles of documents not marked *No AI*, never their text). `docs/PRIVACY.md` says so.
- `enlens update` in a git copy on Windows, which now installs again when a release comes, has been tried only
  against stand-in repositories.

## 0.18.0 (November 2026): working together as a team

The stable 0.18: everything the three release candidates brought (Owner, Co-owner and Member roles; a storage space of
your team's own at Backblaze or Cloudflare; an easier shared folder), and, since the last candidate, joining a team
from the project menu, a Team page for the team itself, a much shorter Team tab, a fix that kept colleagues from
getting the team's documents, and near-duplicate hypotheses (roadmap N1). Nothing in it changes results: the
near-duplicate offers never merge or skip a check by themselves.

### New since 0.18.0rc3

- **Join a team… in the project menu**, under *New project…*: paste the invite link a colleague sent, and a new
  project fills in by itself. A new user also finds *Invited to a team?* on the first screen. (*Join a team* under
  *Projects* stays.)
- **A Team page for the team itself** (*Manage the team* in the project menu, or the link at the foot of the Team tab):
  where the team works (storage space or shared folder, with *Technical details*), the people with their roles and
  *Remove from the team…*, invites waiting, *Invite a colleague…*, the owner's switches, *Move to another storage
  space*, how often ENLENS looks, documents that stay on this computer, the downloads as a file, and *Stop using it
  here*. With no team yet, the set-up: a storage space (recommended), an invite link, or a folder your team shares.
- **The Team tab keeps the day-to-day, in few words**: what waits for your word (only when something does), the sync
  state in one line with *Sync now* and *Pause*, what needs your attention, what came in and what you shared. Empty
  lists say *Nothing yet.*; explanations moved behind help marks, folds and tooltips, or to the Team page.
- **Near-duplicate hypotheses** (roadmap N1). Under the Hypotheses box, as a list is typed: *Lines 1 and 2 are very
  close: check them as one?*, with *Check as one*, a menu that keeps the line you pick and takes the others out (a
  toast can put them back), or keeps them all. Lines whose words are close but that claim something different (one
  says *observable*, another *indicates* or *predicts*; one *increases*, the other *reduces*; one is negated) are said
  to be close, and both are checked: no merge is offered. Before a check, a hypothesis checked before in the project
  that says nearly the same is pointed out: *You checked a very similar one on 3 Nov: “…”*, or *Anna checked…* for a
  colleague's check that came in through the shared folder or the storage space, with *Open its answer*; *Check*
  then reads *Check anyway*. A colleague's check they took back is not offered. Offers only: nothing is merged and no
  check waits, except once when Check was pressed before the offer was on screen. Key words only, no AI.

### Defects fixed since 0.18.0rc3

- **A colleague who joined a Backblaze storage space never got the team's documents.** Backblaze answers a
  colleague's key (which may read only the team's files) with *access denied* instead of *not found* for a file that
  is not there, and every round first looks for one that is usually not there (whether the team moved). So each of the
  colleague's rounds stopped at once with *This key is not allowed to read space/moved.json*: nothing came in and
  nothing of theirs went out, even with *Sync now*. The owner's key, which may do more, got *not found*, so the owner
  saw nothing wrong. ENLENS now asks the storage's list, which the colleague's key may read, whether the file is there.
  Found on a real team's bucket; a colleague who joined before keeps their invite: after updating, their next round
  brings the documents in.

### For developers

- `sync/storage.py` `S3Storage.get`: a 403 *AccessDenied* on a read is checked against `list(name)`; not listed →
  `NOT_FOUND`. `tests/fake_s3.py` answers a prefix-limited key's GET of a missing file with 403, as Backblaze does.
- `views/team.js`: the tab's sections (`TEAM_SECTIONS`) and the page's (`renderTeam`, route `#/team`) are drawn from
  the same data; the project menu (`app.js`) has *Join a team…* (`team-space.js` `joinDialog(null)`) and *Manage the
  team*.
- `nearduplicates.py`: key words (`textutil` stop words and stemmer, cut once more to a root by `root`), Jaccard index
  at least 0.6 when one line's key words are all in the other's, 0.75 when each has words the other lacks, and at least
  two in common; strength, direction and negation words are compared on their own (`differ`). Whose a check is: the
  item's owner in `shares` (sharing.py), else the research log's *check-added* entry; the name from `people.names`.
- `POST /api/projects/<p>/hypotheses/similar` `{"lines": [...]}` → `{"pairs", "before"}` (docs/API.md).
- `views/near.js`: the offers under the box (`nearNotices`, `clusters`, `dropLines`).

### Tests

- `tests/test_0_18_0_s3_storage.py`: a prefix-limited key's GET of a missing file is *not found*; outside its prefix
  it is still refused. `tests/test_0_18_0_storage_space_services.py` (Backblaze set-up, invite and join) failed with
  the stand-in's new answer before the fix.
- `tests/test_0_18_0_team_tab.py` and the owner, roles, folder and sharing UI tests follow the tab and the new page:
  the project menu, the section hidden when nothing waits, the help marks, the one-line sync state and the page route.
- `tests/test_0_18_0_near_duplicates.py`: near-duplicate pairs are close and same-topic hypotheses are not; the
  owner's dementia list is pointed out as close but kept apart by strength; a direction or a negation keeps lines
  apart; the endpoint; a colleague's shared check is offered with their name in a storage-space team, and no longer
  once they take it back; the offers' words, the groups and taking lines out of the box, run in Node.

### Not yet done

- Not tried with two people on real accounts since the fix: the fix was checked on the owner's real Backblaze bucket
  with a temporary key of the colleague's kind (removed afterwards), and through the stand-ins.
- Near-duplicate hypotheses know no synonyms (*teenagers*, *adolescents*), and their strength, direction and negation
  words are English only. A check still running counts as checked before.

### From the release candidates

### The third candidate (0.18.0rc3): signing up at Backblaze in any browser

A release candidate with one fix from use: making the Backblaze account for a team's storage space could get stuck on
Backblaze's robot check. Nothing in it changes results.

- **Backblaze's robot check that never ends.** On some browsers (strict tracking protection, privacy browsers such as
  Zen or Brave, a VPN) Backblaze's sign-up page shows *Not so fast!* and asks again each time the *I'm not a robot*
  box is ticked. The set-up dialog opened the sign-up page as a link, so always in the default browser. It now gives
  Backblaze's and Cloudflare's sign-up addresses with a *Copy* button, to paste in the browser you choose, and says to
  use another browser, such as Safari, Chrome or Edge, if Backblaze keeps asking. The *Application Keys* step names
  the page in Backblaze's menu instead of linking to it, so it is opened where you are signed in. The manual's *A
  storage space of your team's own* page says the same.

#### For developers

- `lib.copyLine(text, label, where, lead)` takes the icon before the text (`"terminal"` by default; `"link"` for a web
  address). `team-space.js`'s `typeAddress` shows a service's address that way; `GET /api/space/links` still gives
  `b2_keys`, which the dialog no longer links to.
- A test on `main` after 0.18.0rc2 (a8f26b2) names the computer it means: GitHub's Mac runner has 7 GB, so it was
  offered a smaller model.

#### Tests

- `tests/test_0_18_0_signup_addresses.py`: the set-up dialog gives both sign-up addresses to copy, with no link to a
  sign-up page, and says what to do about Backblaze's robot check.

#### Not yet done

- Not tried with a real Backblaze account in another browser: whether Backblaze's check passes in Safari or Chrome
  where it loops in Zen was not seen here.

### The second candidate (0.18.0rc2): a storage space of your team's own

A release candidate. Working together through a shared folder means everyone needs the folder's app, finds the folder
on their computer and pastes its path. This candidate adds the way the roadmap recommends: a private storage space
online that ENLENS fills and reads by itself, set up once by the owner, which colleagues join from a link; everything
in it is locked and signed before it leaves the computer. It also makes the shared folder easier to choose, and brings
the rest of the small fixes from use (roadmap M3, M5, M7, M8). Nothing in it changes results.

#### A storage space of your team's own (roadmap L6)

- **Set up once, by the owner, in about five minutes**, in the *Team* tab: *Backblaze…* (for most research groups: no
  card, storage in the EU) or *Cloudflare…* (for large teams that grow quickly: fetching is always free, it asks for a
  card). The dialog says each step: make an account (at Backblaze, choose *EU Central* on the sign-up form), then paste
  Backblaze's master key or Cloudflare's token. ENLENS checks where the storage is and says so when it is not in the
  EU, makes a key of its own with only the rights it needs and forgets the pasted one, makes a private storage space
  and tries it. Both are free up to 10 GB.
- **Colleagues join from a link.** *Invite a colleague…* makes a message to send; the colleague chooses **Join a team**
  under *Projects* (new) and pastes the link: a new project fills in by itself with the documents and everything
  shared. The owner's ENLENS lets them in at its next round. A link works once, and *Withdraw* takes back one not used.
- **Nobody installs anything or looks for a folder**: ENLENS looks at the space about every ten minutes, and soon
  after you share something.
- **The storage company cannot read your work.** Every file is encrypted on your computer with the project's key and
  signed with your own key; the project's key travels only inside invite links (after the `#`) and sealed to each
  member. The company sees how many files there are and how large, not their words, nor people's or documents' names.
- **A file in someone else's name is set aside**: your copy takes a file only when the member whose part it is in
  signed it, as the members' list signed by the owner says; at Backblaze each colleague's key can write only in their
  own part in the first place. The Team tab says when something was set aside.
- **Removing a colleague** deletes their keys and replaces the project's key for those who stay. **Moving to another
  storage space** sets up a new one, and colleagues' copies follow by themselves. The space's keys follow the
  project's owner: when the owner hands the project over, the new owner's copy takes them.
- The keys are kept in this computer's keychain, never in a project, a zip or the space.

#### An easier shared folder (roadmap L7)

- **Choose the folder without typing its path.** The Team tab lists the cloud folders this computer has (OneDrive,
  Google Drive, Box, Dropbox) by name: one click fills the path. *Choose folder…* opens the system's own folder window.
- **A colleague is offered the team's folder.** Their ENLENS looks for this project's folder among their cloud folders
  and says *Your colleague's shared folder is here* with *Use it*. When it is not there yet, one line says what to do:
  on OneDrive, *Add shortcut to My files* on its website and *Always keep on this device*; on Google Drive and
  Dropbox, accept the share and keep it available offline.
- The steps for a colleague to join name the shared folder as they will see it. A new manual page,
  [Choosing the shared folder](docs/manual/shared-folder.md).
- Secrets (a storage space's keys) are kept in the system's keychain: macOS's, Windows' Credential Manager, or a
  Linux keyring when there is one; otherwise in a file only you can read. A secret the keychain refuses is kept in the
  file, never lost. *Settings › Technical* says where.

#### The rest of the small fixes from use (roadmap M3, M5, M7, M8)

- **Search by meaning set up from the Search page (M3).** With a model for search by meaning chosen in Settings but
  the project not (or only partly) set up, the Search page offers *Set up search by meaning for this project*, says how
  much is covered and shows the progress; the tick box can be used as soon as it ends. With no model chosen, it links
  to *Settings › Documents*. Settings now says "the project's Documents page", not "under Documents".
- **Moving many documents to the new reader says what will happen first (M7).** *Read all with the new reader* first
  looks at the documents without changing anything, and says how many move cleanly and how many results would lose
  their place, in one line and a small table. Then: move the clean ones; review every result that would lose its place
  in one list and *Move anyway* (those results are kept as records that point at no words, as a one-document move does);
  or *Review next*, one document at a time. The 34 sentences of one long note are gone.
- **A local model needs nothing to open or type (M8).** On the owner's Windows PC, *Install Ollama* left Ollama not
  running: ENLENS took for granted that Ollama's installer starts it, and nothing else did. ENLENS now starts Ollama
  itself after installing it, and whenever it is installed but not answering, then offers a model. **The model offered
  fits this computer**: one recommended, a smaller and quicker one and a larger and more careful one, each with its
  download size, how quick it will be here and what it is good for, and one line on what a model is (a 16 GB Mac is
  offered qwen3:8b, an 8 GB PC qwen3:4b, 32 GB qwen3:14b). Search by meaning gets a small English model and a
  multilingual one.
- **Marks to try (M5)** were all built in 0.17.0 (the active tab as an underline, a document icon in *Mostly from*,
  *reviewed by you* as a badge): checked on screen, nothing to change.

#### Also

- **A shared-folder round, and a new project, start faster, most of all on Windows.** Each round brings colleagues'
  work in through one to three scratch projects, and each scratch project's database was set up table by table, with
  59 columns added one at a time, each making the database read its whole layout again. ENLENS now sets up an empty
  database once per start and copies it (about 3 ms instead of 21 on a Mac, and many times more on Windows); the copy is
  the same database, and a newer layout makes a new one.
- **For developers:** two test stand-in servers waited 35 s each on GitHub's Mac for its own name; every stand-in
  server is now a `QuickServer`, and a test sees to it.

#### Defects found and fixed before this candidate

An independent review of the storage space, which proved each finding with a failing test first, found:
- a colleague with an invite could join under another member's person id, the owner's too, and write in their name;
- a keeper who had handed the space over could still write the project's own file there, and kept the keys that make
  invites;
- a keeper whose copy of the space was lost could, at the next join, write a list of members holding one person;
- a damaged or oversized file in the space could stop every round of every copy;
- a removal that failed halfway sealed the keeper's later work with a key no colleague had been given;
- a move that failed halfway left the project on a broken new space;
- opening a large file held several copies of it in memory, and an original over 2 GB stopped this copy's sending;
- a file put back in the space could take a copy back to an older state, and a name one folder deeper could remove a
  colleague's bundle from every copy;
- the keeper sent the project's own file again at every round; an invite link could unpack to any size; a secret too
  long for the Windows Credential Manager was not kept.
All are fixed, with the proofs kept as tests (`tests/test_0_18_0_storage_space_review.py`).

#### For developers

- New modules: `sync/space.py` (the space: set-up, invites, joining, the members' list and its keeper, removal, new
  keys, moving; a round brings the space into a copy of it on this computer, `<ENLENS folder>/spaces/<id>/`, runs the
  shared folder's round there unchanged, and sends the copy's own part back), `sync/seal.py`, `sync/storage.py` (a
  storage: a folder, or S3 with Signature V4 over the standard library), `sync/b2.py`, `sync/r2.py`, `sync/_web.py`,
  `keychain.py`, `gui/api_space.py`, `views/team-space.js`. New endpoints under `/api/projects/<p>/space/…` and
  `POST /api/join-team` ([docs/API.md](docs/API.md)).
- `cryptography` is now a direct dependency (AES-GCM, Ed25519, X25519); every one-line install had it already, through
  `pdfminer.six`.
- Tests keep secrets in files (`ENLENS_KEYCHAIN=file` in `tests/conftest.py`), and so does `tools/dev_server.py`;
  `tools/dev_server.py --space` shows the Demo project with a space kept in a folder and an invite waiting.

#### Tests

New: `tests/test_0_18_0_storage_space.py` (a colleague joins from a link and gets every document and the shared work;
the storage holds only sealed files, with no names or words readable; a file put in someone else's part, a join
without the invite's secret and a members' list not signed by the keeper are set aside; removing a colleague replaces
the project's key; the keys follow the owner; moving takes the team along), `_storage_space_services.py` (Backblaze
and Cloudflare set-ups against stand-ins: a colleague's key cannot write outside their part, a removed colleague is
refused, the EU warning, the master key kept when ENLENS's own key may not make keys), `_storage_space_api.py`,
`_s3_storage.py` (Signature V4 against AWS's published examples, pagination, retries, each problem's words),
`_b2.py`, `_r2.py`, with stand-ins `tests/fake_s3.py`, `fake_b2.py`, `fake_cloudflare.py`. Also `_keychain.py` (the secret never on a command line; a refused secret kept in the file; Windows'
Credential Manager for real on Windows only), `_easier_folder.py` (cloud folders found on made-up computers, the
team's folder found, the folder window's programs, the endpoints), `_search_meaning_setup.py`, `_new_reader_many.py`
(the dry run's counts, *Move anyway* keeping the results as records, the report's shape) and `_model_advice.py`
(8, 16 and 32 GB, little disk, Windows with and without a graphics card, starting Ollama once).

#### Not yet done

- **Not tried with real accounts.** Everything was built against stand-ins that follow Backblaze's and Cloudflare's
  documents. Still to see with a real account: Backblaze's newer interface (v4) and a key limited to one part, whether
  a key ENLENS makes may make keys (if not, the master key is kept, with a warning), Cloudflare's token link with the
  right to make tokens, and the exact words of a cap, a billing problem or maintenance. Please try a test project
  first.
- Old files in the space stay sealed with the key they were written with; a removed colleague who kept a copy of them
  can still read those, as with *Unshare*.
- A project copied to another computer (Move ENLENS, a whole-project zip) has no keys to its space there: the Team tab
  says so; ask the owner for a new invite.
- When the owner who keeps the space's keys leaves without handing the project over, nobody can invite or remove
  colleagues any more: the new owner moves the team to a new storage space.
- A hand-over moves the space's keys to the new owner, but the storage account stays the person's who made it: they
  can still reach the space through the service's own website. For a hand-over in full, the new owner moves the team to
  a storage space of their own.
- **Never run on a real computer:** the Windows Credential Manager (a Windows-only test writes, reads and removes a
  secret on GitHub's Windows machine), the folder windows of Windows and Linux, real OneDrive, Google Drive and Dropbox
  folders, and a real Windows install of Ollama with its first model. Please try them.
- How quick each model will be is estimated from the computer's kind, not measured. *Review next* does not go on by
  itself after you move a document from its own page.
- A OneDrive folder is named as macOS names it ("OneDrive – UniversityofAmsterdam"), without the spaces.

### The first candidate (0.18.0rc1): Co-owners, and a project no file can take from you

A release candidate. 0.17 let colleagues work through a shared folder, but its files are not signed: someone who could
write in the folder could make themselves the owner, open a document kept from AI to Claude in everyone's copy, or
remove documents and notes in another person's name. 0.18 gives the owner Co-owners, and makes such files unable to
do the things that cannot be undone. **Everyone in a shared project must update**: a copy on 0.17 says "update
ENLENS first" in the shared folder and when a newer zip is brought into a project.

#### Roles

- **The owner can make a colleague a Co-owner** (Team tab, beside each person). A Co-owner's changes to the documents
  hold for everyone at once, and a Co-owner accepts or declines proposals. Everyone else is a Member, as before. Only
  the owner sets roles and hands the project over. A Co-owner made a Member again keeps nothing back: what they had
  not sent comes as their proposals.
- **Waiting for your word** is the first thing in the Team tab, most serious first: a change of owner you did not
  expect, a looser AI setting offered to you, something a file tried to do in your name, and the proposals to answer.

#### What a file can no longer do

- **Let more AI read a document on your computer without your click.** When the owner or a Co-owner loosens a
  setting, your Team tab offers it: tick the documents, then *Allow here* or *Keep stricter here*. A stricter setting
  still holds everywhere at once. Your own accepted proposal sets the level once; anything later is an offer.
- **Change the owner without asking you.** A hand-over by the owner you follow just happens, with a notice; another
  first owner or a take-over is a question (*Follow* or *Stay*). A record of who owns the project that your copy
  holds is never replaced by a file's.
- **Act in your name.** Rows a file says you wrote, and changes it says you made inside someone else's row, are not
  taken; the Team tab lists them and your copy answers with its own. A file can no longer take back your judgement.
- **Destroy a document for good.** A document removed by the owner or a Co-owner leaves your copy at once and can be
  restored for 30 days with one click (*Removed in the last 30 days*).

#### When two people do things at the same time

- **Nothing is lost by chance.** Changes made without each other's version are merged part by part: the document
  stays, the stricter AI setting holds, the newer reading counts, and both people are told.
- **A proposal answered both ways counts for neither answer.** When one person accepts and another declines without
  the other's answer, every owner's and Co-owner's copy says so, what the accept had changed goes back, and one of you
  decides again. Making the decliner or the accepter a Member does not decide it.

#### Your own work, and two computers

- **A colleague's file no longer replaces your own check** or set of themes: their version comes in beside it.
- **Codebooks:** renames and merges by the person who made the codebook still move everyone's labels; anyone else's
  are offered for yours (*Follow* / *Keep mine*). None can delete a label any more.
- **Work of a third person** that reaches you in someone else's file is marked *via* that person, and cannot remove
  that person's notes, log entries or reviews.
- **Two computers:** *Move ENLENS to another computer* now asks whether you are moving or will use both, and shows the
  settings and the model addresses it would take (an address of another computer is taken only when you tick it). A
  second computer is a second person in your projects, whom the owner can make a Co-owner and mark as you. A copy of
  your ENLENS folder on another computer no longer writes over your work in the shared folder: it stops and says why.
- **A folder opened as a project** that another person made is cleaned like a project brought in from a file, after
  you say so.

#### Also

- **What is new waits until you ask for it.** After an update, a note of what the version brings no longer appears in
  the corner by itself. *What's new in 0.X.Y* waits above *Settings* at the foot of the sidebar instead: it opens the
  same note in a dialog, with a link to every change on GitHub, and goes once you have read it. Settings has it always
  (*What's new* beside the version on every tab, and in *Technical › Updates*), and Find has it (*changelog*, *what's
  new*). The note of an update on Windows that did not finish still shows by itself: it says what to do.
  `GET /api/whats-new` now serves the note every time without marking it (`changes`, `unread`), and the new
  `POST /api/whats-new/read` marks it read (docs/API.md). Tests: `test_0_15_1_whats_new.py` (offered until read, a
  reload still offers it, never on a new installation; the sidebar, Settings and Find), `test_0_17_0_finder.py`
  (*changelog* and *what's new* find it).

#### Defects found and fixed before this candidate

An independent review of the built roles, which proved each finding with a failing test, found two critical, three high,
two medium and two low problems, all fixed with those tests kept:
- a forged record of who owns the project could replace a real one and was followed without a question;
- a row in someone else's name that said a change was yours could loosen your AI setting;
- an old accepted request to loosen could allow a later loosening (also when a forged row named it);
- a number at the top of the range could stop the project, or keep a forged removal from being answered;
- a forged "you removed it" note could make the owner's copy remove a document;
- a former owner's late row still counted for documents only Co-owners had added;
- making someone a Member decided a proposal answered both ways;
- a document restored from the archive was briefly looser than the project;
- a file could take back your own judgement.

#### For developers

Sync format 4 (`formats.FORMAT`, `folder.NEEDS`, `formats.zip_needs`). `canon` is merged per part by what each writer
knew (`hist_json`, `*_by`); who owns the project follows each copy's pins (`owner_pins`, keyed `(seq, by, owner)`),
never a clock. New tables `roles`, `owner_pins`, `removed_docs`, `sync_via`, `sync_from`, `sync_refused`, and nullable
`sig` columns for later signatures; `removed.py` keeps the 30-day archive; `bundle.import_all` needs a `mode`;
`home.installation_id` guards the shared folder's subfolder (`head.json`). A row numbered more than 2**32 above every
number held is not taken. The Team tab's new card is `decisionCard()` in `lib.js`. New manual page:
[Roles](docs/manual/roles.md).

#### Tests

New: `tests/test_0_18_0_roles_schema.py`, `_roles_invariants.py` (I1–I7), `_roles_answers.py`, `_roles_random.py`
(5 copies, 60 steps, 10 seeds; 30 with `ENLENS_L2_LONG=1`, clocks shifted per copy), `_roles_proofs.py` (the proofs of
the weaknesses of 0.17, turned round), `_roles_review.py` (the review's 12 proofs), `_formats.py`, `_authorship.py`,
`_h5_h8.py`, `_removed.py`, `_second_computer.py`, `_move_and_link.py`, `_roles_api.py`, `_roles_ui.py`.

#### Not yet done

- **Files are still not signed.** Someone who can write in the shared folder can still write in a colleague's name.
  It is now visible and cannot loosen, destroy or change the owner, but a forged hand-over in the owner's name is
  followed by a third colleague's copy until the owner takes the project back. Signatures would refuse it.
- An older ENLENS opens a newer zip as a new project without a warning.
- Not yet tried by a team on real computers and a real shared folder: please use this candidate on a test project
  first.
- *Not now* on a take-over hides it from the tab's count in this browser only.

## 0.17.2 (November 2026): a new reader, smaller project files, and your key off the page

The rest of the review that gave 0.17.1: a new reader for text and Word files, project files about a quarter smaller,
a shared folder that costs almost nothing when nothing changed, and ENLENS's key no longer handed to anyone on the
computer who asks.

### Reading (can change results, for documents you move to the new reader)

- **Reader 4: text files with one paragraph per line, and Word files read in full.** A text file with no blank line
  between its paragraphs, each paragraph one long line (what Word saves as "plain text"), was read as a single
  paragraph: every quote in it was cited as paragraph 1. Reader 4 takes each line of such a file as a paragraph. In a
  Word file, a table inside a table's cell was read three times and is now read once (after the row that holds it),
  and text inside content controls (a cover page, a contents box, form fields) was left out without a word and is now
  read; Word's own table of contents is set aside, as a book's is. PDFs, web pages and all other text files read
  exactly as before. New documents get reader 4; documents already in a project keep their reading until you choose
  *Read with the new reader*, which the Documents page now offers only to text and Word files of reader 3.
- **A PDF with a page that holds only its running head is added.** A page with nothing on it but the short line
  repeated at the top of every page ("Draft for comment") stopped the whole add with an error. It is read now, and
  every other PDF reads exactly as before, so this needs no new reader.
- **Marking a large PDF is quick.** A PDF downloaded with its quotes highlighted is now marked in 0.3 seconds instead
  of 17 for 1,000 pages: only the pages the quotes are on are read. A quote of unknown page is still looked for
  everywhere.

### Smaller and quicker

- **Project files are about a quarter smaller.** The glossary keeps where its terms occur in a third less space. The
  first time you open a project made with an earlier ENLENS, its glossary shows *No glossary yet*: press *Make the
  glossary* (it is also made again when you add documents or find themes by words). Your links between terms and your
  concepts stay. On that first opening the file is also made smaller once, when the disk has room: on a project of
  152 documents it went from 460 MB to 93 MB at once, and to 335 MB once the glossary was made again. The glossary,
  key terms, concepts, the concordance and the FlexiConc export show exactly what they did; the glossary page opens in
  0.04 seconds instead of 0.27.
- **A look at the shared folder that finds nothing new costs almost nothing.** ENLENS looks in a project's shared
  folder every couple of minutes, and each look went over every shared check and every row of the project, even when
  nothing had changed: about 3 seconds of work each time on a project of 1,000 documents. It now looks only at what
  changed: 0.22 seconds. Nothing changes in what is written to the folder or brought in.
- **Themes by words are about twice as quick** when numpy is installed (12 themes on 152 documents: 10.4 s, now 4.5 s),
  with the same themes to the last decimal; a theme's page builds only that theme.
- `enlens search … --out` and the connector's `search_corpus` run their search once; making a file for a worker with
  20,000 waiting tasks needs a tenth of the memory; the Claude Code queue finds its newest answer without reading
  every answer.

### Safer

- **No one else on this computer can open your ENLENS.** The page ENLENS serves used to carry its key (the access
  token), so another account on a shared computer could open the address and use ENLENS with all your projects. The
  key is now only in the link ENLENS opens itself, from its icon or with `enlens-gui`; the browser keeps it for that
  tab and takes it out of the address bar, and a new tab finds it by itself while ENLENS is open. The address on its
  own, or a bookmark of it, now shows *Open ENLENS from its icon*. For a bookmark: *Settings → Technical → Your link to
  ENLENS → Copy my link* (it works until ENLENS stops, and opens ENLENS for whoever has it). **Once, just after
  updating to this version, the open tab cannot follow the restart: open ENLENS from its icon.** Later updates keep
  the open tabs working.
- **Proven: "Only a local AI" stays on this computer** for search by meaning, the second model, *auto* with addresses
  you gave, and the local model for restricted documents (new tests; nothing needed changing).
- **A quote an AI gives can be at most 600 characters.** A longer one is sent back like a quote that was not found.
  This also stops a colleague's hypothesis from steering your local model into quoting pages of a document that stays
  on this computer.
- **The codebook CSV is safe in a spreadsheet**, like every other download since 0.17.1: a cell that starts like a
  formula gets an apostrophe, and ENLENS takes exactly that apostrophe off when it reads the file back.

### Other fixes

- After a document is read again, each of your notes also takes the page it is now on; looking at your notes no
  longer writes to the project.
- A click on a letter such as 𝑥 or 𠀁 in *Search in this document* picks its word; a word with such a letter in it
  is no longer cut in two.

### For developers

- `reader.READER` and `ingest.READER` are 4 (`reader4.py`); readers 2 and 3 read byte for byte as before, also from a
  Word file read for reader 4 (`RawDoc.before_4`). `tools/reader_fingerprints.py` and
  `tools/reader_fingerprints_pytest.py` check that a reader change leaves the frozen readers alone.
- `term_mentions` is WITHOUT ROWID, key `(term_id, passage_id, start, end)`, one index
  `ix_term_mentions_at(passage_id, start, end, term_id)`; `doc_id` stays empty for older versions; a document's places
  are `store.passage_range(doc_id)`.
- `sync/changes.py`: triggers (only in projects with a shared folder) stamp change counters in `sync_changes` (this
  copy's own, dropped from every zip); a round reads only what changed, `sync_written` is read in slices and pruned at
  a snapshot. Bulk inserts into labels, tasks, verifications and the research log cost about 20 µs more a row while
  the triggers are there. A merge counts its own rows (`rowcount`), not what triggers write.
- `GET /` never carries the token: clients read `app-token-<port>.json` (mode 0600) or get `/#token=…`; a restart
  after an update hands it on in `ENLENS_RESTART_TOKEN`; the page has `enlens-run` instead of `enlens-token`.
- `review.csv_uncell` is the inverse of `review.csv_cell`; `themes.kmeans_sparse` picks a numpy path that adds in the
  same order as the Python one; `llm._read_lines`, `llm.ollama_version`, `tasks._graded_row`,
  `textutil.spacing_matches` replace code that was written two or three times; an index `ix_results_route`.

### Tests

New: `tests/test_0_17_2_reader4.py`, `_reader_offer.py`, `_db_size.py`, `_idle_rounds.py`, `_token.py`,
`_local_servers.py`, `_codebook_csv_safe.py`, `_themes_speed.py`, `_export_searches.py`, `_small_leftovers.py`,
`_last_leftovers.py`. Each fix's test fails on 0.17.1; the reader tests also hold readers 2 and 3 to their old output
on every document the suite reads and on a corpus of 152 documents.

### Not yet done

- Owner, Co-owner and Member roles, and files that can no longer loosen your AI setting, remove a document for good
  or change the owner without your click: built and reviewed, coming as 0.18.0rc1. Until then, share a folder only
  with people you trust.
- The results page still redraws whole when one judgement changes (it redraws only on a change).
- Opening a project with an earlier ENLENS after this version is not supported: it works, but that version's
  *Read with the new reader* and *remove document* leave the glossary wrong until it is made again.

## 0.17.1 (November 2026): faster and sturdier, and safer with colleagues' files

0.17.0 was the first version in which work from other people comes into a project, through a shared folder or a zip.
0.17.1 comes from a review of all of ENLENS after it: defects, speed, memory, and above all what a colleague's file
can do. Nothing here changes how a check is answered or how a document reads.

### Faster, and lighter on memory

- **Adding many documents is up to 70 times faster.** 152 long text documents took 550 seconds to add and now take
  7.4 seconds; they read exactly as before, byte for byte. Adding a file that is already in the project is instant
  (its checksum is compared first), and a document being added no longer holds up others that write to the project
  (the longest wait went from 7 seconds to 0.3).
- **Themes, the glossary and long lists need far less.** Themes by words used 1.3 GB on that project and now use
  160 MB; making the glossary went from 880 MB to 385 MB. The next page of a search opens in milliseconds instead of
  1.2 seconds; the list of answers of a project with 20,000 check tasks in 0.9 seconds instead of 28; the counts of
  the Claude Code queue and the sidebar in a few milliseconds.

### Safer with what comes from colleagues

- **A colleague's file never acts in your name.** A note, log entry, judgement or record of who owns the project
  that a file says you wrote, but that your copy does not hold, is not taken.
- **Files that are too large are refused**, with the problem *too large* in the Team tab: 64 MB for a bundle's
  description, 4 GB for its database, 256 MB per reading, 64 MB per codebook file. Each bundle is unpacked once per
  round, and never its `cache/` or `backups/` folder. The paths of your bibliography files are left out of what
  comes in, and a project's settings that only make sense on one computer are cleaned.
- **With *Keep documents marked Only a local AI or No AI out of the shared folder* on**, such a document also leaves
  the folder after you remove it from the project. Records that 0.17.0 wrote count as restricted, so the first round
  after such a removal makes one extra fresh start for colleagues.
- **"The owner has left" needs the owner's subfolder to have been seen** in this folder before.

### Who may read with AI

- **The setting is checked again when a task is sent**, never looser than when the task was made. A task brought back
  after its answer waits for the local model when its document was made stricter since; theme names, the glossary's
  links and keyword profiles now check each passage too. A chat can no longer grade a round a helper holds.

### Downloads

- **Spreadsheet downloads no longer run anything.** A cell that starts like a formula (`=`, `+`, `-`, `@`) gets a
  leading apostrophe in every CSV and Excel download, so a spreadsheet shows it as text. Plain numbers stay numbers.
  (The codebook CSV, which is also a file you can bring back in, follows in a later release.)
- **A changed original outside the project folder is no longer served or exported** as if it were the one added.

### Other defects fixed

- Settings, links and other small files are written whole: two saves at the same moment can no longer leave half a
  file, and twelve first starts at once make one person id, not eleven.
- A merge or move of themes no longer touches a theme of another run with the same number.
- The research log download is no longer cut at 2,000 entries; searching notes and the log ignores case in every
  language.
- A file that makes its reading process crash is listed as unreadable instead of stopping the add.
- Highlights and quotes place letters outside the basic set (emoji, maths letters) correctly, and links that come with
  documents or bibliographies open only web addresses. More than twenty smaller page defects were fixed.
- **ENLENS starts without waiting for this computer's name.** Python's built-in web server, which ENLENS uses, looks
  up the computer's full name when it starts, and ENLENS never uses that name. On a Mac whose name the network does
  not answer for, the lookup waited 35 seconds (70 in network mode) at every start; GitHub's Mac test machines are
  such Macs. ENLENS's server now skips it.
- **A model test or a label comparison with Claude Code removes its scratch copy of the project more reliably.**
  When Claude Code's connector opened the copy just as it was removed, the copy could stay and wait for the trash:
  on Windows, where ENLENS tried again for about 3.6 seconds, a busy computer needed longer, and on macOS and Linux
  ENLENS did not try again at all. It now tries for about 8 seconds on Windows and about a second elsewhere.
- **Stop on Windows says at once that Claude Code has stopped.** Stopping a run ended its processes but did not wait
  for them, so on a busy computer the run could still show as working just after Stop.

### For developers

- **The test suite runs side by side**, with pytest-xdist and pytest-timeout in the `dev` extra
  (`python -m pytest -n auto`). On GitHub the tests of each system run side by side, Windows on four machines, and
  a test that hangs fails after 10 minutes with its stack. The Tests run went from about 35 minutes to about 8 (macOS
  from 19 to under 6, each Windows part 6 to 8). A release no longer runs the suite again: it takes the result of the
  Tests run of its commit, waiting for it when the tag came with the commit, and a failed run stops the draft. On a
  commit whose Tests run is green, the release takes about 2 minutes instead of 8 to 15.

### Tests

Nine new files `tests/test_0_17_1_*.py` (184 tests: deep_dive, ai_guard, reading_speed, adding_and_rereading,
sync_hardening, queue_speed_and_exports, front_end, front_end_views, explore). Each fix's test fails on 0.17.0; the few
that pass there are controls.

### Not yet done

- **Files are still not signed.** Someone who can write in the shared folder can still write rows in the owner's name
  that the other copies follow, and work in a third person's name. The next release adds Owner, Co-owner and Member
  roles and makes such rows unable to loosen an AI setting, remove a document for good or change the owner without
  your click. Until then, share a folder only with people you trust.
- A colleague's version of a check can still replace your own, their renames of a shared codebook's codes move your
  labels, and a file can still clear one of your judgements: fixed in the next release.
- Four reading defects need a new reader (next release): a `.txt` with one paragraph per line reads as one block;
  a table nested in a Word table is read three times; Word content controls are skipped; a PDF that repeats one short
  line at the top of every page can stop the add.

## 0.17.0 (November 2026): working together through a shared folder, and one look on every page

0.17 has two big parts. The first is working with colleagues. Until now, colleagues exchanged a project as a zip file
by hand, and everything in it went to them. Now a team can work through a folder it already shares (OneDrive, Dropbox,
a university network drive): each copy writes what its person shared there and brings in the others' by itself, every
couple of minutes. There is no server and nothing new to run, and the project's database never goes into the folder.
What you make is private until you share it, item by item, so you can try five hypotheses and show your colleagues only
the one worth showing. A shared project has one owner, who decides which documents it holds: a colleague's change to
the documents is a proposal, answered according to how much it matters. A *Team* tab beside the research log brings
this together, and jobs of a project now wait their turn instead of being refused (roadmap L1 to L5, and M6). The
second part is how ENLENS looks and is reached: a sidebar of seven places, a design guide
([`docs/DESIGN.md`](https://github.com/dvaud/claim_checker_demo/blob/main/docs/DESIGN.md)) that says which element to
use for what, a reference page for it in the app (`#/design`), and every page built from those elements, so the same
thing looks and behaves the same everywhere. It also brings the glossary and the key terms of themes without each
language's common words, and a set of small fixes from use. It replaces the release candidates of 0.17
(0.17.0rc1 to rc5).

Nothing here changes how a check is answered, and no check, reading or code is made differently by the new pages. Two
things can change what you see. In a shared project, what the owner accepts (a new reading, a passage left out, a
document removed) changes the documents in your copy, as the same change of your own would. And the glossary and the
key terms of themes found from now on leave out each language's common words, so they differ from those made before;
search still finds every word, and themes found before keep their key terms until you find them again.

### New

#### Working together

- **What you make is private until you share it** (roadmap L1). Checks, sets of themes, your own codebooks, notes and
  highlights, the entries you write in the research log, and the links you decide between terms are yours alone until
  you choose *Share*. A check, a set of themes and a codebook show a small tag under their title (*Private*, *Shared*
  or *Withdrawn by …*) with *Share* or *Unshare* beside it; each note and highlight, each entry you wrote and each link
  you decided has the same in its card. Sharing a check also shares the codebook it is tagged with, since a colleague
  could not read the check without it, and ENLENS says so. *Unshare* asks first, with room for why: the item is no
  longer sent, it leaves what your copy and your colleagues' copies wrote into the shared folder, and a colleague who
  already has it keeps it, marked as withdrawn, without passing it on to anyone else. A shared check or set of themes
  you remove is treated the same way. Only the person who made an item can share it or take it back; a colleague's
  item says whose it is ("by Ben Okafor"). Both are written in the research log, with your reason if you give one.
  What is not anyone's own stays shared as before: the documents, who may read each with AI (the stricter setting
  still wins), the bibliography, and the AI's work on the documents.
- **Work together through a folder your team already shares** (roadmap L5). Choose, once per project, a folder the
  team shares. Each round brings in what your colleagues wrote, then writes what you shared that changed into a folder
  of your own inside it, with the same rules as bringing in a colleague's zip: what is new comes in, the newer version
  of what only one of you changed is kept, what you both changed is kept twice (a sync clash, nothing lost), each
  person's judgements stay under their name, the stricter AI setting wins, and what you removed does not come back.
  Bringing in first means your copy writes with your colleagues' decisions already in force (a stricter AI setting,
  something taken back). Each colleague's work brought in is in the research log, as from a zip. ENLENS refuses a
  shared folder that holds the project itself or ENLENS's own folder, since the cloud service would then copy your
  database, with everything you keep private, to the team.
- **Only what you shared goes into the folder.** A shared item goes there whole, and again whenever it changes; what
  you take back goes as a mark that it was taken back, without its words. Nothing private goes, not even a colleague's
  private item that reached you in their whole-project zip; neither does a check still being read (no queued work ever
  travels), the earlier versions you keep, your search index or glossary, nor any path on your computer (also not
  where your Zotero attachments are). Before writing, ENLENS checks what it is about to write: a round that would
  carry anything not shared writes nothing. The documents go as they go in a zip: each document's text and original
  file are stored once for the whole team, and only new documents are copied, so a large corpus is not copied every
  round. A file changed since you added it is not copied under its old name.
- **Keep documents marked *Only a local AI* or *No AI* out of the shared folder.** A switch per project, off by
  default. With it on, the text and files of those documents, the AI's work on them (also your reviews of the SDG
  pack's claims and of labels on them, and the links ENLENS found between terms whose quote comes from them), and the
  passages of them a check handed to the AI stay on your computer; colleagues add those files themselves. Your shared
  checks that read them still reach your colleagues, with the words their excerpts quote, kept as records until the
  file is added, and nothing clashes because a colleague has the document and you do not. A document's title still
  goes, so colleagues know which file to add. Once anyone in the team has the switch on, every copy keeps those
  documents out, as the stricter AI setting wins too. Turning it on later (or marking a document so while it is on)
  takes out of your part of the folder, at the next round, what your copy had written of those documents; your
  colleagues' copies do the same, and no copy puts back what a colleague has just taken out. What a colleague had
  already brought into their own project stays with them, and a cloud service may keep earlier versions of files for
  a while. The switch also holds for a document you once had and removed, and does not lapse for a round when a
  colleague's file in the folder cannot be read at that moment. When a colleague keeps a document out and you add its
  file yourself, or it reaches you in another colleague's zip, it takes their setting at once, and the research log
  says so.
- **Your colleagues' shared work comes in by itself** (roadmap L3). Once a project has a shared folder, ENLENS looks in
  it every couple of minutes, as if you pressed *Sync now*. It looks soon after ENLENS starts, and about 20 seconds
  after you change something in the project (sharing an item, taking it back, editing a shared note), so what you
  share reaches your colleagues soon; while you keep working it waits until you pause, never at every keystroke. It is
  light: nothing runs between two looks, no connection is kept open, and a look when nothing changed writes nothing.
  A project without a shared folder is left alone. A small note says when something came in by itself, and the
  project keeps what came in since you last looked, also across a restart, until you mark it seen.
- **Pause it, or look less often.** How often it looks is a setting (2 minutes unless you change it, from 1 to 60, for
  all projects). You can pause it for one project or for the whole app; *Sync now* still works while it is paused,
  and when you resume, it looks soon.
- **Offline is not a problem.** When the shared folder cannot be reached (a network drive not connected, a laptop away
  from the office), ENLENS says it is offline and looks less and less often (after 2, 4, 8, 16, then every 30
  minutes) instead of trying again and again; the first look that reaches the folder brings the usual rhythm back,
  and so does a *Sync now* that works. Offline, the Team tab still names the colleagues who had the documents switch
  on when the folder could last be reached.
- **The Team tab, beside the research log** (roadmap L4). The panel on the right of every page has two tabs now,
  *Research log* and *Team*. Without a shared folder, the Team tab is where you choose one: a few sentences on what
  working together does, the path of the folder your team shares (with an example for a Mac and for Windows, and how
  to copy a folder's path), your name if colleagues do not know it yet, and the documents switch. It says plainly that
  the folder will hold the documents' text and files, and only what you share of your own work. If ENLENS cannot use
  the folder you typed, it says why, under the field. With a folder, the tab shows when the last round ran and when
  the next one runs (or that it is offline, paused, or waiting for other work to finish), *Sync now*, *Pause* and
  *Resume*, and how often ENLENS looks; anything in the folder that needs your attention, in plain words; **what came
  in** since you last looked, by colleague, with *Mark as seen* (the tab shows how many things are new); the people in
  the folder, with their ENLENS version and whether their newest work is in; **what you shared**, by kind, each with
  *Unshare*; documents a colleague's work names that are not on this computer (they keep them out of the folder),
  with where to add the file; the switch, saying so when it is on because a colleague turned it on; and *Stop using
  this folder*. The tab works with the keyboard (arrow keys move between the two tabs) and with a screen reader.
- **Whose is what, at a glance.** A colleague's judgement of an excerpt, their notes and their research log entries
  carry a small mark with their initials beside their name.
- **Codes you and a colleague both changed, side by side.** Where you both changed the same code of a codebook since
  you last exchanged it, the codebook editor shows the two versions next to each other (name, definition, when to use
  it and when not, the words it is matched by, examples), marks in words what differs, and offers *Keep mine* or
  *Keep theirs*. The codebook as it was before is kept in History, and the research log says whose version was kept.
  A code you had removed shows as removed, and *Keep theirs* brings it back as they have it.
- **One owner, several collaborators** (roadmap L2). A project that people work on together has one owner: the person
  who made it. Everyone still works in their own copy, and a colleague may still add a document, read one again with
  the new reader, leave passages out, remove a document or change who may read one with AI. But what the project's
  documents *are* is now the owner's decision: a colleague's change to the documents is a **proposal**, and the owner
  accepts or declines it. Checks, themes, codes, notes and the research log are not affected: they are shared as
  above.
- **How much a proposal matters decides how it is answered.**
  - *Adding a document* (low): it reaches every copy at once, so the team can go on working while the owner is away,
    and the owner's copy accepts it at once. The owner can switch that off (*Accept documents collaborators add, at
    once*); each added document then waits for one click. A declined document stays in the copy of whoever added it
    and leaves the others.
  - *Reading a document again with the new reader* and *Leave out / Restore* (medium): nothing changes in the other
    copies until the owner accepts. Then every copy reads the document the same way, and each copy's results move
    with it. Where some of your results would find no place in the new reading, your copy waits and tells you; *Move
    it anyway* keeps those results as records.
  - *Removing a document* and *letting more AI read a document* (high): always the owner's decision. An accepted
    removal takes the document out of every copy, after a backup; checks keep what they read of it.
- **Privacy first.** Making a document stricter (*Only a local AI*, *No AI*) is never a proposal: it holds in every
  copy at once, as before. A looser setting takes effect nowhere, not even in the copy of the person who asked for
  it, until the owner accepts it. If a colleague made the document stricter in the meantime, the stricter setting
  stays. Accepting a looser setting for a document the switch keeps out of the folder asks first, and says that its
  text and file will then go into the folder too.
- **What the owner sees.** The Team tab has a section *Waiting for you*: one card for each proposal, saying who proposes
  what and when, with a tag *Low*, *Medium* or *High*, what accepting would do, and *Accept* and *Decline…*. *Decline…*
  asks for an optional reason; accepting a removal or a looser AI setting asks first and can take one too. Two proposals
  for the same document say so on each other's card. Answered proposals are listed underneath.
- **What a collaborator sees.** The same section is called *Waiting for the owner*: your own proposals with *Take
  back*, and the owner's answer when it comes (*Declined: …* with the reason, shown until you have read it). On the
  Documents page a document that is only proposed carries the mark *Waiting for the owner*, and one the owner
  declined *In your copy only*. Removing a document, or choosing a looser AI setting, tells you that it is a proposal.
- **Who the owner is, and handing over.** The people list marks the owner. The owner can hand the project over to a
  colleague (*Make owner…*); proposals that wait are then theirs to answer. If the owner has left the shared folder,
  or nothing was heard of them for 14 days, a colleague can take the project over. A project that was exchanged with
  earlier ENLENS (0.17.0rc5 or older) has no owner and works as before, until someone chooses *Become the owner* in the
  Team tab.
- **In the research log.** Every proposal, every acceptance and decline with its reason, every proposal taken back
  and every change of owner is an entry, in every copy.

#### The rest of 0.17

- **One look on every page, and a guide that says why.**
  [`docs/DESIGN.md`](https://github.com/dvaud/claim_checker_demo/blob/main/docs/DESIGN.md)
  says which element to use for what: every entry has what it means, when to use it, when not, how it looks, how to
  make it and where it lives in the code. The reference page `#/design` draws each element in the guide's order, in
  light and dark, with the person marks, proposal cards, tabs and work states the team pages use. Every page is built
  from those elements, and a test fails when a page restyles one, draws a box of its own, paints an amber or red of
  its own, or uses a reserved icon outside its meaning.
- **A seven-place sidebar** (*Overview*, *Documents*, then *Explore*: *Search*, *Codes*, *Concepts*, *Themes*, then
  *Check*: *Hypotheses*), with each place's other views as tabs under its title. Every old address still opens its new
  home.
- **Find** (a button under the project switch, Ctrl+K or ⌘K on a Mac, and a box on the Overview) finds any page, view
  or setting by name, without AI, and copes with typos. It is hidden where there is likely no keyboard (a phone).
- **The research log beside every page**, in a panel on the right with *This page* and *All* (and *Team*, above).
- **Words the glossary leaves out** (Concepts page): the languages found, with their passages, each of which can be
  switched off (its passages are then read as English), and a box for your own words, such as a speaker label
  ("Interviewer", "R1"). Saving updates the glossary and is written in the research log. The Themes page names the key
  terms now left out.
- **`docs/ROADMAP.md`**: what each release builds and what waits, with the small fixes still to do (M) and ideas for
  later (N).
- **Update gets the new version when GitHub's download links are busy.** Each file is fetched from the download link,
  else through GitHub's API, and both are tried again a few seconds later; if it still cannot be downloaded, the app
  says so in plain words and changes nothing. This works from the version that has it on.

### Changed

#### Working together

- **Jobs wait their turn instead of being refused** (roadmap M6). Reading documents with the new reader while another
  job of the project runs no longer says "Wait until … has finished": it waits in the project's queue, says plainly
  "Queued: starts when … has finished", and starts by itself when its turn comes. You can cancel it while it waits.
  The same holds for finding a new theme in place of a removed one while another is being found for the same set of
  themes, and for *Sync now* while documents are being added or read again.
- **Which work waits for which.** Reading documents with the new reader runs on its own in the project, because it
  moves every result onto the new passages: it starts at the first moment nothing else of the project runs, and while
  it runs, other work of the project waits for it. While it waits, your other work goes on as usual. Adding
  documents, setting up search by meaning and rounds of the shared folder wait for each other where they would get in
  each other's way (the same passages prepared twice, colleagues' documents merged while yours are being added).
  Checks, codes, themes and the glossary run beside each other, as before. When you ask for both, the new reader goes
  before search by meaning, so no passage is prepared twice; setting up search by meaning while the new reader waits
  or runs now waits for it. A job that waits for another job of its project no longer holds the AI model: work in
  your other projects goes on.
- **Two downloads of a project, each saying what it is for.** *Send what you shared* gives a colleague the documents
  and the work you shared, nothing private: not even in the parts of the database a program could still read after a
  deletion, and not the names of the folders your documents' files are in. *Download the whole project* is for moving
  the project to another computer of yours: everything, your private work too, and it says whose each check, note or
  codebook in it is: a colleague's private item that reaches you that way stays theirs, and is never passed on from
  your copy. Before the whole project downloads, ENLENS asks, and warns that a colleague who opens it with earlier
  ENLENS (0.17.0rc5 or older) would see all your private work (that version cannot keep it private). Both are on the
  Projects page
  (where *Download as a zip* was), under *Download* on a check's page and in the Team tab. *Work together* on the
  Projects page now starts with the shared folder (*Open the Team tab*), then the file by hand as before. (The command
  line has `enlens export-project --shared`.)
- **Projects you already share keep working as before.** A project you shared with colleagues with earlier ENLENS
  (0.17.0rc5 or older) (you
  brought in a colleague's work, or it came to you from a colleague) counts as shared, item by item, the first time
  this version opens it; a project you only kept to yourself starts private, even if you made zips of it to back it up
  or
  move it.
- **A codebook you both changed is merged code by code.** Before, a codebook changed in two copies came in whole, as a
  sync-clash copy beside yours. Now, for a codebook you have exchanged before, each code is looked at on its own: a
  code only your colleague changed comes in, one only you changed stays as it is, a new code comes in, and a code
  removed in one copy and left alone in the other is removed. Where you both changed the same code, yours stays and
  your colleague's version is kept beside it (*Keep mine* / *Keep theirs*, above). Two codes you each added under the
  same name both stay: your colleague's gets their name added to it, and their labels go with it. Labels follow
  renames and merges made in either copy. Your codebook as it was before is kept, so you can compare and restore it.
  Two codebooks that only share a name (made separately in each copy) are still kept side by side, as before.
- **A document read with the new reader stays one document when you work together.** When you or a colleague had
  moved a document to the new reader, the other's next file brought their older (or newer) reading in as a second
  document, marked "sync clash". Now the two readings are known as one document. Each of you keeps the reading you
  have, and your colleague's results (checks, judgements, notes) are placed on your reading by their words. A result
  whose words are not in your reading is kept as a record, with its excerpt and judgement, and the report says how
  many. Your own results never lose their place because of a colleague's reading: when their version of a check could
  not be placed in full, it comes in beside yours instead of replacing it. What Claude had read of the other reading
  still counts toward what Claude has read of the document in your copy, once.
- **A file from a newer ENLENS is refused in plain words.** What copies exchange now says which format it is written
  in. A copy refuses, with a message to update, a file that a newer ENLENS made in a way it would merge wrongly,
  instead of merging it badly; it reads every older file. The ENLENS version itself never decides, so a release
  candidate and the stable release sync with each other. Through the shared folder, a colleague on a newer ENLENS
  stops only their own work, while the others' comes in.
- **Bringing in from the folder copes with a cloud service.** A file still arriving, one the cloud has not brought
  yet, or one of a colleague's later files before an earlier one: their work waits for the next round, and the rest
  comes in. A colleague's file that is damaged, or whose work cannot be brought in, holds up only that colleague. When
  a colleague cannot read one of your files because it is damaged or missing on your computer too, or it names a
  document's text that no copy can write again, your copy notices at its next round and writes everything you share
  once more, in one file: nobody waits for ever, and nobody has to remove a folder by hand. Copies the cloud service
  makes when two computers write at once (`000041 (1).zip`) and files not finished are never read. A folder that
  cannot be reached changes nothing and is tried again; so does one that goes away in the middle of a round. Paths
  with spaces and accents work (`C:\Users\Dávid\OneDrive - …`), and every name ENLENS writes in the folder is short,
  in lower case, and never differs from another only in letter case. Files nobody reads again are removed from your
  part of the folder when your copy starts afresh there.
- **Quitting or updating ENLENS during a round no longer waits for the round.** The round stops between two of its
  steps: what already came in from a colleague stays, nothing half-written is counted as sent, and the next round
  carries on from there.
- **A round shows in the sidebar as *Working together*** and opens the Team tab. A round ENLENS starts by itself stays
  out of the way for its first 20 seconds, and shows at 20 seconds if it takes longer.
- **One definition of what sharing an item covers.** A zip for a colleague and the shared folder read which parts of
  the project belong to a check, a set of themes, a codebook, a note, an entry or a link from one place, so the two
  ways of sending can never disagree about what is private.
- **A project's zip no longer carries the path of a shared folder**, and a copy made from a colleague's whole-project
  zip starts with no record of what they wrote to or read from the folder. A zip for a colleague no longer says where
  your Zotero attachments are on your computer.
- **A document the owner removes now leaves every copy.** Before, a removal stayed in the copy of whoever removed it.
  A collaborator's removal still stays in their own copy, as a proposal to the owner.
- **Leave out and Restore no longer travel on their own.** They reach colleagues when the owner makes them or accepts
  them. In a project without an owner they stay in your copy.
- **Colleagues who exchange zips get the same rules:** proposals and the owner's answers travel in the zip. A zip from
  earlier ENLENS (0.17.0rc5 or older) still comes in; a document it adds becomes a proposal by whoever brought the file
  in (in the owner's
  copy, the owner's own addition).
- A document that cannot be moved to the new reader once its turn comes (because it was moved meanwhile, say) now
  says why in plain words, instead of "Unexpected problem".

#### One look on every page

- **One look for each kind of element, in light and dark.** Every quiet button has an edge. Names in lists are teal
  links, all in one weight. Filters, *Cards | Table*, the speed, the judging options, *Count by* and a document's side
  panels are one kind of choice, and the chosen one shows. *Stop* is one small quiet button everywhere.
- **Colours keep one meaning each.** Amber with the warning triangle means only that something needs you (an
  unfinished set-up, no AI that can run, Demo mode, a sync clash, a code that matches nothing, a poor reading), and the
  triangle and the alert circle come only with that look. Information and done notices are grey. Only a judgement is a
  coloured pill, so the answers' counts read as grey words, one grade a line. The quote's yellow is the quote's only.
  A dashed edge means only "not counted, or not in force": a judgement that does not count, an empty frame, a proposed
  link, a removed theme. Reserved icons (the circle family for judgements, the chip for the AI) appear only in their
  own meaning; a tick means done.
- **Every AI action says so.** Each button that sends text to the AI has the *Uses the AI* mark beside it (one mark for
  a row of such buttons), and each card with AI actions ends with a line saying where the text goes: Claude, a model on
  this computer, or the Claude API. Codebooks' AI value is *AI on request*.
- **Messages are notices.** What comes of an action is announced to a screen reader once; a notice that stands with its
  page is read with the page, and only a failure of something you did interrupts.
- **A check's result page.** *Next to review* is the main button. *In context*, *Details* and *Judge differently…* are
  toggles. Counts say what they count (*4 passages*). A judged excerpt offers one way back, named by where it goes
  (*Back to "Not about this"*), and only where its row does not already give it; focus lands on the way back. The
  result's foot is one
  column on a phone.
- **Heads and rows.** The result, a document, a theme, a concept and the first screen share one page head with its facts
  line; a head's actions start from the left on a narrow page, with the AI line last, and a head holds no next-step
  link. List rows share columns, with a column for who, and names of research items in the serif. Headings no longer
  carry counts in parentheses: the count follows in words (*The documents it comes from · 4 documents*).
- **Tables stack by their frame, not by the window.** A table turns to rows when its frame is under 900 px, which is
  what an open research log panel or a window of 861 to about 1,250 px gives. Short facts stay on one line.
- **Documents.** *Sent to Claude* is a fact with *See what it read*. *Remove…* is in the row's *More* menu. A list of
  documents that need a look is one notice, the title column keeps room for two lines, and a file name breaks after
  `_` or `-` only. *Add to the project* says beside it why it cannot be pressed yet.
- **Menus.** A menu in a scrolling frame floats over the page instead of being cut by it, and the project switch is as
  wide as the sidebar.
- **Fields** are as tall as a button of their size (36 and 29 px, were 40 and 33): one line height for all fields.
- **Claude Code's speed.** One control, in *Settings › AI*; each *Start Claude Code* says the speed in use and links
  there.
- **Smaller changes.** The Bibliography's lists are a filter with counts. Set-up's steps are numbers and words, the
  first screen's head is a page head. The codebook editor's groups are cards with their codes as rows, and the open
  code is on the soft teal ground. A quick look's banner sits in the page's column. A theme's card has *Rename* and a
  *More* menu (*Merge into…*, *Remove…*). Start from the themes shows each run as a group. A sticky band keeps scrolled
  content from running under the *Research log* button. Corners come from the guide's tokens (small corners are 4 px,
  the Overview's icon tile 10 px). Page spacing moved onto the guide's steps (by up to 4 px). Labels: *Check this*
  (Search), *Pick from a list*, *Download a highlighted copy*, *2 tasks waiting*, *6 documents · 3 answers* in the
  project menu, *Theme 5*, *Look at its reading*.
- **Names and the AI line.** *A model on this computer* and *Claude, through an API key*;
  a set-up step still to do shows the triangle; *Next to review* with an arrow.

#### The sidebar, Find and the research log panel

- **Seven places.** No counts and no tagline. *Hypotheses* is one page: one box takes one hypothesis or a list, one per
  line, and the button counts them (*Check 3*); the answers are listed under it, the running checks at the top.
- **One AI mark.** The chip icon with *Uses the AI*, *AI on request* or *No AI* stands on the sidebar's groups, on each
  page's top line and beside actions.
- **The sidebar's foot stays in the window, at a fixed size.** Work that runs takes the AI line's place; work that
  waits with nothing answering turns the box amber with a *Start* button. *Update* takes Quit's place. The queue
  panel's controls moved to *Settings › AI › Work waiting for Claude Code*. Only the list of places scrolls, and a
  wheel turn over the sidebar never scrolls the page behind it.
- **The research log panel makes room for the page.** From 1,000 pixels (at any zoom) the open panel is a column of
  its own, flush right; only smaller windows show it over the page.
- **The research log, on its page and in the panel.** An entry ENLENS wrote is itself the link to its item; your own
  entry about an item names it after *About:*. The filters show which one is on.

#### Search, themes and key terms

- **Search marks every word you searched for**, in a lighter tint for the others, endings included unless *exact words
  only* is on; passages found by meaning mark their matching words too. A line's title is the one link that opens the
  document at those words, shown in full on up to two lines.
- **The glossary and the key terms of themes leave out each language's common words.** Lists for 58 languages come
  with ENLENS (stopwords-iso 1.1.0, MIT licence); English and Dutch are edited by hand. A passage's language is told by
  its common words; a Dutch word that is also English ("net") is left out only in Dutch passages, so "net zero" stays
  a term. A glossary made before is made again when next needed, or with *Update the glossary*.
- **The Overview, tidied.** Every card has the same height and footer. The AI box at the top is gone: the sidebar's line
  says which AI is in use. The evidence map's download is a small arrow beside each document.
- **A quick look uses its project's codebooks**, read-only.

### Fixed

- **Windows: a new project is set up quickly.** Setting up a project wrote each of its database's set-up steps to
  disk on its own, about a second each on Windows. Every round of a shared folder sets up one to three scratch
  projects, so rounds there were far slower than on a Mac. It now writes them as every other change is written.
- **A shared check could lose an excerpt.** When a colleague's newer reading of a file had come in as a sync-clash
  copy and you then read your own document again with the new reader, a check of yours with an excerpt on both the
  document and its copy could come back from a third colleague with one excerpt fewer. Every copy now keeps both
  excerpts.
- Found and fixed while building, each proved by a test that failed before its fix: removed and withdrawn
  items left words in a zip for a colleague; a colleague's file from earlier ENLENS could make a third person's
  withdrawn or private
  items shared; a round trip between two readings could replace your check with one that lost places; codes of one
  name added in both copies mixed their labels; the switch let the passages of kept-out documents into shared work and
  the SDG pack's tasks; a damaged file or a failing merge stopped every colleague instead of only its writer; a
  colleague's edit could take the text out of the writer's own check; a former owner's late changes after a take-over
  could still spread, and a former owner's late answer could count over the new owner's.
- **Search by meaning was set up twice** after a reload during set-up: pressing the button again started a second job
  on the same passages. Now the card shows the running job and a second press gets the job already running.
- **"Unknown framework" in a document's Codes tab** for a codebook kept in another project or with no project open: the
  tab shows the SDG targets with a one-line note.
- **The research log panel covered the page at 90% zoom** and cut the *Research log* button in half.
- Interface defects: *Settings* cut to *Settin…* while an update waited; Search not fitting a 390-pixel window; the
  page overflowing sideways at 312 px (a long project name, a long file name in a notice, a long title, long button
  labels); the project switch shrinking to its words; columns hidden behind a sideways scroll with the log panel open;
  titles cut to 20 characters in Documents; a select taller than the buttons beside it; a menu cut by its table and a
  long project list that closed when scrolled; focus lost after judging an excerpt, and hidden by the codebook's save
  bar; the speed's three Tab stops; four undo controls on one judged card; a stale `?batch=` address; notices read
  twice, or never, by a screen reader; the Claude Code set-up's error read as a status; a link inside a tag; amber text
  on the evidence map's note; the Bibliography's naming words in the quote's yellow; initials *AD* for *Anna de Vries*
  (now *AV*); a theme's document titles in the text colour.
- `tools/dev_server.py --update` failed on a release candidate.

### For developers

- **The design guide.** ENLENS's sixteen per-release stylesheets are folded into `tokens.css`, `app.css`,
  `components.css` (one numbered section per component, as in `docs/DESIGN.md`) and `views.css` (each page's
  placement), with `site.css` last; about 160 dead rules are gone. `docs/DEVELOPING.md` has a table, *Where new CSS
  goes*. Pages place components and never restyle them; the guard tests in `tests/test_0_17_0_design.py` say how.
  `docs/DESIGN.md` 9.5 lists the few named exceptions (boxes a page draws, soft teal in a page's block, dashed edges),
  held equal to the tests' lists.
- **Helpers** (`lib.js`, one table of classes). New: `listRow({ serif })`, `listGroup({ text, action })`,
  `shareState()`,
  `absentDocument()`, `noticeList()`, `optionCards()`, `withAI()` (one wrapping group of buttons and one AI mark),
  `readsLine()`, `aiWhere()`, `aiTag()` (now in `lib.js`), `judgementIcon()`, `tabs({ label, items, current, onTab,
  panel })` (the whole tab pattern: ids, roving focus, arrows, Home and End; items take `count`), `setButtonKind()`,
  `stopButton()`, `inset({ as, tentative })`, `proposalCard()`, `foundWords()`, `initials()`, `personMark(…, { name:
  "short" | "full", prefix })`, `switchControl({ disabled, help })`, `workState()` with `"paused"` and `"ended"`,
  `iconButton({ sm })`, `downloadLinks()` as one wrapping group. New options: `card({ titleId, level, help, action,
  sm, as })`, `pageHead({ eyebrow | back, display, facts, sub, meta, actions, ai })`, `menu({ trigger, listClass, items:
  [{ href, meta, title }] })` (its list floats out of a scrolling frame, `data-float`), `drawer().tabs`,
  `fold({ sm })`. Small cards, small folds and cards that fold exist too.
- **`notice({ live })`** takes `"status"`, `"alert"` or `false`. **A notice no longer announces itself unless asked:**
  an error is still an alert by default, but an attention notice is not (`role="alert"` went). A fork that relied on
  that passes `live: "alert"`. A notice inside a live container passes `live: false`. `noticeList()` rows are silent
  by default.
- **Page spacing and corners.** About 230 inline margins moved into `views.css`; the only inline styles left are values
  computed at run time (a string style is refused). Margins and gaps in `views.css` are on the guide's six steps (6, 2
  and 1 px stay, and the guide says so). Every `border-radius` is a token, `0` or `50%`. `.input, .select` have line
  height 1.2 and a select's height is set to match.
- **A fork's `site.css` may need changes** (the promise in `docs/DESIGN.md`, 9.4: changed values and removed classes are
  named here, and `docs/EXTENDING.md` keeps the list of removed classes, which a test reads).
  - **Tokens added:** `--attention`, `--attention-soft`, `--attention-line`, `--danger`, `--danger-soft`,
    `--danger-line`, `--on-danger`, `--quote-ok`, `--quote-partly`, `--quote-bad`, `--quote-none`, `--radius-xs`,
    `--radius-ctl`, `--radius-lg`, `--radius-pill`, `--fs-display`, `--fs-title`, `--fs-title-sm`, `--fs-lead`,
    `--fs-section`, `--fs-body`, `--fs-doc`, `--fs-small`, `--fs-xs`, `--fs-label`, `--fw-regular`, `--fw-strong`,
    `--space-1` to `--space-6`, `--drawer-w` and `--paper`. `--logdrawer-w` is now set in `tokens.css` (as
    `var(--drawer-w)`).
  - **Values changed:** light `--muted` #736e64 to #6b665c. `--sidebar-w` 248px to 264px, the width everyone already
    saw. Font sizes moved to the nearest step of the scale, and weights 500 to 400 and 550/650/700 to 600. The
    Overview's icon tile and the Bibliography's source icon use `--surface-3` instead of `--accent-soft`. No token was
    added or changed after these.
  - **Classes removed** (a rule gone and the class no longer set): `.link-btn`, `.danger-link`, `.btn-lg`, `.seg-on`,
    `.chip-btn`, `.seg-pick`, `.seg-choice`, `.so-seg`, `.nav-ai`, `.nav-ai-uses`, `.nav-ai-optional`, `.nav-legend`,
    `.badge-accent`, `.badge-warn`, `.badge-provisional`, `.badge-job`, `.status-prefix`, `.chip-weak`,
    `.chip-counted`, `.chip-yours`, `.chip-scope`, `.chip-second`, `.chip-agrees`, `.chip-disagrees`, `.chip-flag`,
    `.chip-wait-you`, `.chip-term`, `.cert*`, `.new-badge`, `.term`, `.access-option*`, `.rc-*`, `.cb-start-opt`,
    `.note-pick-item`, `.card-plain`, `.card-verdict` (and its `.v-*` edges), `.person-mark-partly`, `.basis*`,
    `.bc-sup`, `.bc-part`, `.bc-ref`, `.ev-words`, `.map-key-doc`, `.option-card-text`, `.update-ready`,
    `.res-code-line`, `.th-title-meta`, `.dv-file-meta`, `.card-title`, `.hero`, `.th-num`, `.pf-where-note`,
    `.batch-banner`, `.map-batch-banner`, `.run-summary`, `.moved-note`, `.user-note`, `.whats-new`, `.dv-prov`,
    `.ct-proposed`, `.cb-drop-group`, `.round-new`, `.round-tried`, `.round-row`, `.answer-next`, `.qp-privacy`,
    `.tag-disagree`, `.hyp-list-warn`, `.map-note-attention`, `.cb-unsaved`, `.dv-q-good`, `.dv-q-fair`, `.dv-q-poor`,
    `.tag-clash`, `.warn-text`, `.batch-error`, `.bib-tiles`, `.bib-tile`, `.bib-tile-n`, `.bib-tile-label`, and the
    modifiers `.terms-result.ok` and `.terms-result.none`.
  - **Classes renamed:** `.ps-item`, `.ps-sep` to `.menu-item`, `.menu-sep`. `.logdrawer*` to `.drawer`,
    `.drawer-head`, `.drawer-title`, `.drawer-body`, `.drawer-section`, `.drawer-foot`, `.drawer-btn`.
    `body.logdrawer-open` to `body[data-drawer="open"]`. `.logdrawer-entry*` to the log's own `.log-entries`.
    `.th-l*`/`.pf-l*` to `.heat-l1` to `.heat-l4`. `details.fold.small` to `.fold-sm`. The `.note-card` look to
    `.card.card-sm`. `.log-day` to `.list-head`. `.jobs*`, `.job-row` to `.work-*`. `.result-meta` to `.page-facts`.
    States as attributes: `.finder-row.is-active` to `[aria-selected]`, `.sidebar.open` to
    `.sidebar[data-open="true"]`, `.dropzone.over` to `[data-over]`, `.passage-row.hit` to `[data-found]`,
    `.setup-step.done` and `.active` to `[data-state]`, `.cc-step.ok` and `.bad` to `[data-state="done"]` and
    `[data-state="todo"]`, and a drop target to `data-drop="true"` on an `inset()` or a `card()`.
  - **Classes that lost their own look** and now take their component's: `.access-badge`, `.route-card`,
    `.version-tag`, `.was-mark`, `.cb-more`, `.privacy-local`, `-cloud`, `-none` and `-plan`, `.queue-notice` (now a
    notice), `.answer`, `.part-card`, `.dl-links`, `.judge-opt(s)`, `.ql-banner`, `.reread-line`, `.cc-now`,
    `.cloud-box`, `.server` and `.moved-ph` (these keep placement only), `.dv-side`, `.dv-item`, `.ct-link`,
    `.cb-group`, `.cal-box`, `.pf-compare` and `.hist-actions` (now `card()` or `inset()`), `.cb-card-main`,
    `.th-item-head`, `.hyp-job-row`, `.pending-quote` and `.cb-run` (no frame), and the rule `.bib-excerpt mark`.
  - **Classes added:** `.link-title`, `.link-back`, `.link-next`, `.link-external`, `.link-jump`, `.btn-toggle`,
    `.btn-opens`, `.icon-btn-sm`, `.seg-sm`, `.option-card*`, `.search-field`, `.chip-count`, `.person-mark*`,
    `.notice-body`, `.notice-list`, `.menu`, `.menu-item-danger`, `.menu-text`, `.menu-meta`, `.menu-list[data-float]`,
    `.work-state`, `.work-paused`, `.work-ended`, `.ai-where`, `.with-ai`, `.title-display`, `.compare*`, `.list-row*`,
    `.list-group`, `.list-group-head`, `.list-rows`, `.share-state`, `.doc-absent*`, `.card-sm`, `details.card`,
    `.card[data-drop]`, `.inset`, `.inset-tentative`, `.page-facts`, `.proposal`, `.proposal-by`, `.proposal-why`,
    `.proposal-foot`, `.dl-pair`, `.dl-files`, `.th-doc`, `.kw-place`, `td.fact`, `.answer-note`, `.ev-moved`,
    `.ev-comment`, `.dv-note`, `.dv-refs-reads`, `.ask-reads`, `.ex-table-note`, `.kw-check`, `.map-batch`, `.dz-list`,
    `.sent-cell`, `.more-notes`, `.set-key`, `.cb-codes`, `.bib-lists`, `.docs-warned`, `mark.found`. A new icon
    `eye-off` (a document with *No AI*) and `file-x`; a test keeps each reserved icon to its own helper.
- **Team pages.** The pieces for them are the helpers above. The code that merges a colleague's work is now a package
  split by what each part does (`sync/`); every earlier test of it passes unchanged. The app's server has the endpoints
  `/api/projects/<p>/sharing` and `/api/projects/<p>/shared-folder` (`docs/API.md`). The command line has `enlens
  export-project --shared`. What copies exchange now says its
  format, and a copy refuses a newer one it would merge wrongly.
- `GET`/`PUT /api/projects/<p>/terms/words`; `tools/make_stopwords.py` makes the lists' file again.

### Not yet done

#### Working together

- **Not tried between two real computers.** The shared folder was tested with several copies on one computer, each
  with its own person and ENLENS folder, through one folder (with spaces and accents in its path). It has not been
  tried between two computers through a real OneDrive, Dropbox or network drive, where files arrive late, in pieces,
  or as the cloud service's own copies.
- **Not tried on a real Windows PC.** The tests imitate Windows paths and names (accents, spaces, letter case), but
  nobody has used the shared folder, the Team tab or the owner's cards on a Windows PC.
- **Left open in the owner's part:**
  - A collaborator's own removal of a document can, in one case, be undone without a word.
  - *Become the owner* on a project shared with earlier ENLENS turns every earlier removal into a proposal at once.
  - After a take-over, a former owner's late answer to a proposal the new owner has not answered still shows as
    *Accepted* on its card, although it changes no document.
  - The randomised test of L2 does not yet try take-overs, zips, the documents switch or the Team tab opened offline.
- **Left open in the shared folder:**
  - A document removed from the project leaves every copy but not yet the shared folder: its reading and file stay
    there (the remove dialog and the privacy page say so).
  - The same person on two computers shares one subfolder, and the two copies never see each other's work. The manual
    says to use one computer per person; a warning in the app is to come.
  - A busy database ends a round after about a minute with "database is locked" in place of plain words (nothing is
    lost; the next round works).
  - In a project shared with earlier ENLENS, the owner line can change from *You are the owner* to *No owner yet* once a
    colleague's zip from earlier ENLENS comes in.
  - *What came in* says "1 new result" without its title, and a third copy shows "The owner removed …" under each
    colleague's entry.
- **Known limits:**
  - What is written in the folder is not signed: anyone who can write in the shared folder could write in a
    colleague's name, or as the project's owner. Share the folder only with your team.
  - The folder only grows while every copy keeps going: old files are removed only when a copy starts afresh there,
    and nothing yet makes a copy start afresh because its files have piled up.
  - When a colleague leaves and their folder is removed, what came from them (checks, notes and the like) is not
    written again by the others, so someone joining later does not get it; the documents and their files are.
  - A file whole on its writer's computer but damaged on yours waits until your cloud service delivers it whole.
  - When a colleague keeps a document out of the folder and you hold another reading of the same file, their excerpts
    from it stay records and are not placed on your reading. A set of themes over documents you do not have leaves
    those passages out, so a later change of it in their copy can come in as a sync clash.
  - With the switch on, a colleague who adds a kept-out file and asks a stronger model to read an excerpt of a check
    that came through the folder finds no passage text in that task.
  - When you moved a document to the new reader and your colleague then changed a check on it, that check still comes
    in as a sync clash (both versions are kept).
  - When a document and its sync-clash copy hold the same text, a third colleague's copy shows a check's two excerpts
    on the same passage, twice, and their second opinions and judgements there become one (the check's maker loses
    nothing).
  - A running round has no *Stop* button (a waiting one has *Cancel*); quitting or updating ENLENS stops it.
  - Two projects combined into one (*Bring in a colleague's work* with a file from another project) use the shared
    folder of the project they were combined into only.
  - Every round looks again at every shared item and the project's other parts: fine for hundreds of checks; a
    project far larger may find rounds slow.
  - Items made before 0.16 in a project shared with earlier ENLENS do not say who made them: anyone in the team may
    share or
    take them back.
  - A whole-project zip sent to a colleague still on earlier ENLENS gives them everything, and their copy cannot keep it
    private.
  - Your labels and reviews with the SDG codebooks that come with ENLENS are shared as before, not kept private.

#### The design guide and the pages

- **No screen reader was used.** Roles, names and focus were checked in the page's structure, not heard. Whether a
  notice that is created with its text already in it is spoken varies by screen reader; a status box that exists
  before the outcome arrives would be surer. The tab pattern, the menus and the Team tab were tried with the keyboard
  only in a browser.
- **The design guide's last open points:**
  - the result page's links to a part are drawn in the text colour and in the sans, not as teal links;
  - a part's claim is in the sans, not the serif;
  - the research log's item names are in the sans, not the serif;
  - notices announced to a screen reader are created already holding their text.
- **Boxes a page still draws.** Nineteen boxes in `views.css` are named, not converted to the guide's cards and
  insets, each with what it is (several have hover, open or sticky states that need a look of their own on screen).
  Components still have a few lengths off the six steps inside them, and a test does not hold them.
- **Not seen on screen, only checked in the code:** the Ollama install and download outcomes, a scanned PDF's *no text*
  notice, a second-opinion run's tags, a stronger model's re-read note, a missing original's note, a sync clash on a
  list, the Claude Code set-up's failure notice, the AI's proposed wordings on a concept, a concept's links, the codes
  comparison, dragging a code onto a group, Settings › Technical with a local model, Bibliography with Zotero on
  every width, and a removed theme.
- **Checked only partly:** 80% and 125% zoom were not measured again after the last changes; the judging row's second
  line starts about 45 px in on a card with a pending sentence; the search field's clear button is the system's own;
  the list rows' shared columns need a browser from 2023 or later.
- **The manual's pictures show older screens**, among them *Claude Code waiting* with the old speed picker. Its text is
  updated. It has no pictures of the Team tab or the owner's cards yet.
- Some older tests pin source strings and are brittle (`test_0133_app_wide_polish`, `test_0120_results_page`); they
  were not rewritten.

#### Other

- The rest of the small fixes (roadmap M3, M5 and M7): search by meaning set up from the Search page, the marks to try
  in mockups, and moving many documents to the new reader at once.
- Other pages (Search, Profile) still show "Unknown framework" for a codebook that is not there.
- Below 1,000 pixels the research log panel still lies over the page.
- A few words of another language can still be glossary terms when they stand in passages read as English (in one
  project "ik" 8 times and "ja" 6 times, of 4,136 terms).

### Tests

Full suite on macOS with every extra: 1,494 passed, 17 skipped.

New, for the design guide, the sidebar and the small fixes:

- `tests/test_0_17_0_design.py`: guards for the guide. Pages place components and never restyle them; type comes only
  from the scale; removed classes stay gone (the list is read from `docs/EXTENDING.md`); inline styles hold only
  values computed at run time; every link has an address and no next-step link is in a page head; a button's width is
  never fixed below its words; reserved icons keep their meaning; no page draws a box of its own, paints an amber or
  red of its own, or uses the quote's yellow; corners are tokens; spacing is on the scale; dashed edges and soft teal
  are listed with their meaning; every AI button has its mark and every card with AI actions its line; tables stack by
  their frame; one *Stop*; a judged excerpt names each way back; fields are as tall as their buttons; every entry of
  the guide has its labelled parts; the guide's list of exceptions equals the tests'. Each was shown failing on the
  code before its fix.
- `tests/test_0_17_0_menu.py`, `tests/test_0_17_0_notice_live.py` (no live notice inside a live container),
  `tests/test_0_17_0_person_mark.py`, `tests/test_0_17_0_tabs.py` and `tests/test_0_17_0_place_pieces.py`, with
  `tests/_fakedom.py` for the ones that run the pages' code in Node.
- `test_0_17_0_navigation.py`, `test_0_17_0_hypotheses.py`, `test_0_17_0_finder.py`, `test_0_17_0_log_drawer.py`,
  `test_0_17_0_sidebar.py` and `test_0_17_0_update_download.py`: the seven places, the Hypotheses page, Find, the log
  panel (the column from 1,000 pixels), the sidebar's foot, and the fallback for a download.
- `tests/test_0_17_0_glossary_languages.py` (13): Dutch common words are no terms while "net zero" and "care home"
  stay; a passage's language; own words and languages switched off; the Themes page's left-out key terms; a build by an
  older ENLENS noticed; the API.
- `tests/test_0_17_0_search_marks.py` (the other word and its other ending marked, not with exact words; the title is
  the one way to open a line), `tests/test_0_17_0_index_job_once.py` (a second set-up gives the same job) and
  `tests/test_0_17_0_quicklook_codebooks.py` (a quick look sees its project's codebook, copies nothing, changes none).
- Some 35 older test files read the stylesheet cascade instead of sheets by name, or follow a changed look on purpose;
  each says why in a comment.

New, for working together (306 tests in 26 files, each copy of a project with its own person and ENLENS folder):

- **Private until shared:** `tests/test_0_18_0_private_until_shared.py` (11): what you make starts private, sharing and
  taking back are logged, a check shares its codebook, a zip for a colleague holds only shared items (nothing private
  in the file's bytes), the whole-project zip says whose each item is, a withdrawn item does not reach a third copy,
  only an item's maker decides, projects shared with earlier ENLENS count as shared.
  `tests/test_0_18_0_sharing_review.py`
  (8), each failing before its fix. `tests/test_0_18_0_codebook_merge.py` (7): codes merged one by one,
  a code both changed, renames followed by both copies' labels. `tests/test_0_18_0_old_readings.py` (6): one document
  with two readings. `tests/test_0_18_0_sync_formats.py` (9): the format of what is exchanged, a newer one refused in
  words. `tests/test_0_18_0_rows_of.py` (3): taking an item out removes exactly its parts, and the folder writes
  nothing a zip for a colleague would not carry.
- **The shared folder:** `tests/test_0_18_0_shared_folder.py` (13): two and three copies over several rounds, through
  a folder with spaces and accents in its path. `tests/test_0_18_0_folder_robustness.py` (14): files still arriving,
  out of order, missing, damaged or copied by the cloud service; a folder that goes away while reading and while
  writing; a large corpus not copied every round. `tests/test_0_18_0_folder_privacy.py`: every byte of every file
  written over several rounds by two copies holds no private item, no private words and no path of either computer.
  `tests/test_0_18_0_folder_review.py` (18), each failing before its fix.
  `tests/test_0_18_0_polish.py` (23), each failing before its fix: the switch
  turned on later, a damaged or missing file mended by its writer, a check its maker removed.
  `tests/test_0_18_0_folder_api.py`: the endpoints. `tests/test_0_18_0_round_stops.py` (8): a round stopped part-way
  ends as it would have without the stop. `tests/test_0_18_0_clash_copy_checks.py`: a check with excerpts on a
  document and its sync-clash copy keeps both, through three copies (failed before its fix).
- **By itself, and jobs that wait:** `tests/test_0_18_0_poller.py` (17), on the test's own clock: rounds after a
  start, a change, a pause and a resume; offline backing off and coming back; what came in kept until seen.
  `tests/test_0_18_0_job_queue.py` (17): which jobs wait for which, *Cancel* while waiting, the new reader before
  search by meaning. `tests/test_0_18_0_app_rounds.py` (10): the real app starts and stops the poller, a long round
  shows in the sidebar at 20 seconds.
- **The pages:** `tests/test_0_18_0_team_tab.py` (16), `tests/test_0_18_0_share_actions.py` (9),
  `tests/test_0_18_0_codebook_clash_ui.py` (2) and `tests/test_0_18_0_owner_ui.py` (15): the files and their wiring,
  the words, keyboard and screen reader, what each page works out (in Node where it is installed), and the answers the
  pages read.
- **One owner:** `tests/test_0_18_0_owner.py` (31): every kind of proposal proposed, accepted and declined across three
  copies; `tests/test_0_18_0_owner_api.py` (17): the endpoints, each person with their own app;
  `tests/test_0_18_0_owner_more.py` (34): the owner offline for twelve rounds, late joiners, zips only, projects from
  earlier ENLENS, zips from earlier ENLENS, hand-overs and take-overs, Windows-like homes and names;
  `tests/test_0_18_0_owner_random.py`
  (10 seeds of 40 rounds with three copies; a longer run of 30 seeds of 80 rounds with four copies on request);
  `tests/test_0_18_0_owner_takeover.py` (5): a former owner's late changes after a take-over.

The code that merges a colleague's work is now a package split by what each part does (`sync/`); every earlier test of
it passes unchanged.

## 0.16.1 (November 2026): short code names from the themes

### Changed

- **Short code names from the themes, without AI.** A codebook made *From the themes* cut each theme's name at 40
  characters ("National green hydrogen strategies and d"). Now each code gets a short name made of words of the
  theme's name, one or two words when the documents allow it, like an SDG goal's: "Hydrogen strategies", "Carbon
  capture", "Clean cooking", "Net zero". A shorter name is used only when it is not too generic for your documents:
  when most of the passages that use it are in other themes ("Green hydrogen" is everywhere in a hydrogen corpus), the
  next, more specific name is tried. The glossary tells real terms ("critical minerals") from loose word pairs, and a
  word the documents nearly always write inside a longer term is not used alone ("cell" of "fuel cell"). Two themes
  never get the same code, and a name you gave a theme yourself is kept when it fits.
- **Less or more specific, before you edit.** In *Start from the themes* each theme shows its name with − and +
  (*Hydrogen strategies* − *Strategies*, + *Green hydrogen strategies*, *National green hydrogen strategies*), and
  *Shorter* and *Longer* move every ticked theme at once. The theme's full name is shown beside it. A name marked
  *check it* had no evidence either way in the documents (its words are rare there, or the documents are in another
  language than the theme names).

Nothing here changes a result, a label or a codebook you already have: it only changes the draft names of a new
codebook made from the themes.

### How the names are chosen

Only words of the theme's name are used (`codenames.py`). The name is split into phrases at its joining words ("and",
"of", "for"; also the commonest of Dutch, German, French, Spanish, Italian, Hungarian and Russian) and commas. The
candidates are the parts of a phrase that end in its last word, the word pairs the glossary knows as terms, and a
phrase with the phrases after it. A candidate is too generic when fewer than 40% of the run's passages that use it are
in the theme (50% for a single word, which must also be in a fifth of the theme's passages), counted with the keyword
index and, for a glossary term, the places it is written. The best good-enough candidate of the shortest level wins (a
glossary term, a phrase's last word, the name's first phrase, most of its passages in the theme); passages a person
moved count in the theme they were moved to. Nothing is stored and no AI is asked.

### Defects found and fixed before release

An independent review of the new code found eight problems, all fixed with tests: a dash after a bracket or colon was
read as a word and could become the code; a numbered duplicate name could be 41 characters long, which stopped
*Make the codebook*; two themes could get the same code when all their names were taken; a name you gave a theme with
"the" or "a" in it was not kept; passages moved to another theme were counted in the old one; joining words of other
languages could start a code ("Van verpleeghuizen"); a name of only spaces or marks came back as the code; and listing
the themes of all projects could push this project's search index out of memory. The first Windows test run found one
more: another theme could take a name you gave a theme yourself before your theme got it; your name now comes first.

### Tests

`tests/test_0_16_1_code_names.py`, on a small corpus written for the test (one document per theme, so the result does
not depend on how k-means groups passages on each system): names climb past a generic one ("Remote work and young
employees" gives "Young employees") and to three words when two are not enough ("Night bus services"), each within 40
characters, made of the theme's words, in a ladder where each name holds the one before;
no two themes share a code, even four themes with the same name; a person's name is kept, articles and all; a name with
no evidence is marked unsure; key terms stay whole; odd names (marks, brackets, dashes, other languages, Russian) give
clean codes; a moved passage counts where it was moved; the codebook draft uses the chosen name; the last-resort cut
is before a word. `tests/test_0_13_6_version_numbers.py` no longer takes 0.16.0 for a later version than the one
running.

### Not yet done

- The names were judged on three projects (Green hydrogen, Tovertafel, Ethnographies). Where the documents are in
  another language than the theme names (Tovertafel's Dutch interviews), every name is chosen by its form alone and
  marked *check it*.
- A few names come out passable rather than good ("Jobs" for "Renewable energy jobs and skills"; a verb kept in "Work
  depends"): + and − or an edit fix them.
- The dialog was tried in Chromium; not in Safari (WebKit) or on Windows.

## 0.16.0 (November 2026): notes, a research log, history and your own codebook

0.16 is about working with the text and keeping a record of the work. You can now highlight and annotate the exact
words of a document and use a note as evidence in a check; ENLENS keeps a dated research log of what was decided, by
itself, with room for your own entries and reasons; a set of themes, your judgements in a check and a codebook can be
compared with an earlier version and restored; and you can make and change a codebook of your own in the app, fresh
or from the themes already found. It also brings the two release candidates of 0.16 to everyone: large projects are
quicker (several documents read at once, a glossary and search that keep what they read), and *Leave out* changes the
reading view where you click. Tables, figures and images (A6) are left out of 0.16 for now.

Nothing here changes the results you already have. Two things can change what new labels say, and only for codebooks
you change: the AI reads a code's *When to use it* and *When not to use it*, and the labels of a code you remove from
a codebook no longer count (they wait, kept). See *Changes that can alter your results*.

### New

- **The research log** (sidebar: *Research log*). A dated record of what was decided in the project, written by ENLENS
  as it happens: documents added and removed, who may read a document with AI, a document read again with the new
  reader, a hypothesis checked or a check removed, themes found, removed, renamed or merged, a codebook made, changed,
  moved or removed, a note used as evidence, an earlier version restored, a colleague's work brought in. Add entries of
  your own (field notes, decisions), and *Say why* beside what the app wrote down about your work. Removing a document,
  a check, a set of themes or a theme now asks *Why?*, optionally, and keeps the answer there. The app's entries cannot
  be removed: they are the record. Filter by kind, search, and download it as Markdown (oldest first, a heading per day:
  for an appendix or an audit) or Excel. Valuable for reflexivity in qualitative work, and as an audit trail.
- **Notes and highlights on the words of a document.** Select words in a document's text: the bar now offers
  *Highlight* and *Note* (four colours). Click a highlight to see its note, change it, remove it or use it as evidence.
  A document's new *Notes* panel lists its notes; the new *Notes* page lists them all, searchable by the note and by
  the words it marks, by document and colour, with Markdown and Excel downloads. A note's words are checked against
  the document as every quote is (a selection cut inside a word takes the whole word). When a document is read again
  with the new reader, its notes follow their words; one whose words are gone says so and is kept. Notes on a removed
  document are kept too. Nothing about notes uses AI.
- **A note as evidence in a check.** *Use as evidence* (on a note) or *Add one of your notes* (under each part of a
  result): the passage holding the note's words becomes an excerpt of the check, judged by you, with the note's
  words as the sentence you point to. It counts as every judgement of yours does, is marked *found by: your note*, and
  the research log says so. If the check shows that passage already, only your judgement is set.
- **History: compare and restore.** *History* on a set of themes, *History of your judgements* at the foot of a
  result, and *History* on a codebook list the states before each change you made. *Compare with now* says in a table
  what changed (*What*, *Then*, *Now*); *Restore this version* puts it back, keeping the present state as a version too,
  so a restore can be undone the same way. The research log's entries about a change have *Compare with before*. Only
  what you made is kept: theme names, merges, moves and removals; your verdicts, comments and sentences in a check, and
  its note (not the AI's answers, nor a colleague's judgements); codebooks. Versions are your copy's own: bringing
  in a colleague's work neither takes theirs nor gives them yours.
- **Your own codebook** (sidebar: *Codebooks*). *New codebook*: *Start fresh*; *From the themes* (each theme you
  tick becomes a draft code with its name, its description where the AI named it, its key terms as the words it is
  matched by, and its best passages as examples; removed themes are left out, and a codebook kept with all projects
  can start from any project's themes); *A copy of a codebook* (the SDG targets too); *From a CSV file*. Keep it with
  this project or with all your projects, and move it between them; a project can take its own copy of a shared
  codebook. In the editor each code has a *Name*, a *Definition*, *When to use it*, *When not to use it*, *Words it is
  matched by* and *Examples from the documents* (each checked: it must be words of a document). Codes sit in groups;
  drag them, or use *Up* and *Down*, to reorder or move them between groups; *Split*, *Merge into…* and *Remove*.
  *Save* asks an optional *Why?* for the log; *Discard* and *History* are beside it.
- **Try a codebook before labelling.** *Try it* counts, without AI and in seconds, how many passages and documents
  the keyword pass would pick for each code, with three of them, and says which codes match nothing or a large part of
  the documents.
- **Changing a codebook in use.** Labels follow a rename and a merge, in this project at once and in every other
  project that uses a codebook kept with all projects when it is next opened; checks tagged with the code follow too.
  A removed code's labels are not deleted: they wait under *Removed codes* and come back with *Bring it back*. A code
  whose wording changed after the AI labelled with it says so (on the codebook and on Profile), and *Label them again*
  sends only those passages to the AI. Profile also says when the codebook changed since its keyword pass. An edit
  changes no result by itself. The CSV stays the file, with the editor's columns (`when_to_use`, `when_not_to_use`,
  `keywords`, `examples`); codebooks are no longer added under *Settings → Exploring*, which links to the new page.

### From the release candidates

- **Speed for large projects** (0.16.0rc1). Up to three added files are read at the same time, each by a reading
  process of its own, and stored in the order of the files (a batch of 13 files: 8 seconds instead of 17). The
  glossary keeps what it read in each document and reads only what changed (a project of 39 reports: 4 seconds instead
  of 9 after one more document). Search keeps each document's words on disk: on 100,000 passages its index takes 2.2
  seconds instead of 4.6 and about 270 MB of memory instead of 1.2 GB. The Profile page opens five times quicker,
  long lists draw their first rows at once, and *Words nearby*, the keyword pass and themes by words do less work for
  the same answer. Every step was compared with 0.15.7 on a copy of a project of 39 reports: the same, number for
  number.
- **Leave out without the flash** (0.16.0rc2). *Leave out* greys the paragraph and folds it into the line *Left out of
  the text* where it was, which lights up; *Restore*, *All like this* and *Text starts / ends here* change the text in
  place too, and the *Reading* panel's figures follow at once.

### Changes that can alter your results

- **The AI reads a code's *When to use it* and *When not to use it*** when it labels passages, for codebooks that have
  them (made or changed in the editor). For every other codebook the AI is shown exactly what it was shown before,
  word for word (a test holds it), and the prompt's version stays `label-v1`.
- **The labels of a code removed from a codebook no longer count** in Profile, a document's *Codes* panel, the Excel
  file and the connector. They are kept, under *Removed codes*, and count again when the code comes back. Before, a
  code taken out of a CSV by hand still showed its labels under its bare name.
- **Labels follow renames and merges.** A label's code is the code's new name (a merged code's labels are the other
  code's), which is what a person changing the codebook means; restoring the codebook's earlier version gives every
  label back as it was. A label made after a change keeps its code.

### Fixed

- Past the first 1000 blocks of a long book, the message after *Leave out* or *Restore* did not name the heading or
  paragraphs that changed with the block: the app sent back only blocks among the first 1000.
- **Windows: the scratch copy of a model test is removed.** A model test or a comparison of labels with Claude Code
  answers from a copy of the project, removed afterwards. When a helper read the copy just as it was removed, Windows
  kept it (its database was open again) and it stayed in the list of projects. On Windows the removal is now tried
  again for a few seconds (`taskqueue.remove_copy`). The test run on Windows had failed on this now and then since
  rc1.

### For developers

- New modules: `researchlog.py` (the log: `record(cx, kind, text, …)` in the transaction of the change it records,
  `add`, `update`, `remove`, `entries`, `markdown`, `table`, `merge`), `notes.py` (`add`, `update`, `remove`,
  `for_document`, `search`, `use_as_evidence`, `move` for a document read again, `merge`), `history.py` (versions:
  `snapshot(ws, cx, kind, key, label)` before a person's change, `versions`, `compare`, `restore`; a kind is a
  `history.Kind` with its capture, changes and apply, or keeps its own versions, as codebooks do) and `codebooks.py`
  (the editor's state, `save` with renames, merges, splits and removals told apart by each code's id, `follow`,
  `removed_codes`, `stale`, `relabel_passages`, `try_codes`, `theme_sources`, `create`, `move`, `copy_here`,
  `remove`, `find_example`). The endpoints are in `gui/api_record.py`; the routes are in `docs/API.md`.
- New tables: `research_log`, `notes`, `versions` (`store.SCHEMA`), and the column `labels.merged_from`. `sync.py`
  merges the log and notes entry by entry (`_log_and_notes`: theirs come in, yours never change, what you removed
  stays removed, and what its author removed goes); `versions` is `LOCAL_ONLY`. Codebook versions are files under
  `frameworks/history/<name>/` beside the codebook, so a codebook kept with all projects has one history.
- A codebook's side file (`<name>.json`) may hold `editor`, `ordered`, `ids`, `groups`, `events`, `removed` and
  `places`; `frameworks.Code` gains `include`, `exclude`, `keywords` and `examples`; `Framework.code_text` adds a code's
  keywords after its description only when it has some. `frameworks.parse_csv(…, allow_empty=True)` for a codebook the
  editor started with no codes, and `extra=True` to read the editor's columns. Events (`rename`, `merge`, `unmerge`,
  `reword`) are applied once per project and event id (`meta.codebook_followed:<name>`), in the codebook's order, to
  labels made up to the event (`created_at`), with their ids made again (`profile.label_id`) and their reviews moved.
- `profile.keyword_candidates` and `profile.rank_candidates`: the keyword pass's choice of codes for one passage, now
  one function for the pass and *Try it* (the pass gives the same labels: the speed tests compare it with the code of
  before 0.16). `profile.effective` leaves out the labels of codes a codebook no longer has. `profile.codes_fp` and
  `pass1_status(...)["codebook_changed"]`. `profile.label_plan` / `run_labels(..., passage_ids=)` and the body field
  `passage_ids` of `POST …/profile/label`.
- `claimcheck.delete_hypothesis(ws, hyp_id, why=None, unmade=False)`: `unmade` for a check the app takes back before
  it was made (stopped, withdrawn, a look before checking), which leaves nothing in the log. `store.remove_document`,
  `themes.delete_run` and `themes.edit` take the person's reason; `DELETE` of a document, a check and a set of themes
  takes `?why=`. A `PermissionError` (a colleague's note or entry) answers 403.
- An independent review of 0.16.0 before release reproduced, with scripts, four ways labels could go wrong and found
  five more by reading: a code renamed to the name of one removed or merged in the same save (labels deleted or mixed:
  now refused, and a rename never deletes a label), changes saved in the same second followed out of order (now in the
  codebook's own order), restoring the version after a merge not merging again, *Label them again* deleting the labels
  of removed codes (`profile.store_labels` now replaces only the task's labels of the codebook's codes), two requests
  following a change twice (the record is read inside the write lock), a note anchored to an earlier occurrence of its
  words, a colleague's labels coming in under a name changed here, a hand-made CSV with a `keywords` column read
  differently (the editor's columns are read only for codebooks made in the editor: `frameworks.parse_csv(...,
  extra=True)`), and codebook names from a URL reaching a path (`codebooks._name_ok`). Its second look found that
  replaying every change after a sync undid swapped names: now, when a colleague's work comes in, your labels follow the
  changes your copy had not followed and theirs the changes their copy had not (`sync._follow_codebooks`,
  `codebooks.follow_merged`, each copy's own record of what it followed). Also: a codebook's two files are written both
  or neither (a CSV open in a spreadsheet on Windows says so in words), unsaved edits made on an earlier state of a
  codebook are discarded rather than saved over it, and *Why?* keeps its text while you edit. All fixed before release,
  each with a test.
- Handler names of the mixins are unique (`put_note` was taken by the note on a check: the notes' are
  `put_note_item`, `delete_note_item`); a test holds every name to one module.
- The page: `views/log.js`, `views/notes.js` (also `noteCard`, `editNote`, `useAsEvidence`, `addNoteToPart`),
  `views/codebooks.js`, `views/versions.js` (`historyButton`, `showHistory`, `compareVersion`, `askWhy`). Highlights are
  decorations of the reading view (`views/sources.js`), drawn as `mark.hl` with the note's id. New features
  `codebooks`, `annotations` and `researchlog` in `features.js` (keys an add-on is unlikely to use: core keys win over
  an add-on's) and the Overview section `record`. Colours `--hl-*` in `tokens.css`; styles in `app.css`.

- `terms.build` (H3): each document's reading (what it adds to the joiner, the joiner's decisions for its runs of
  pieces, its candidates with their places, its abbreviations, and a digest of it) in `cache/glossary.sqlite`, used
  again while the document's body text is the same and the joiner decides each of its runs as before; loaded with its
  places in one go and checked by its digest, so another program's build cannot mix two readings. Only the mentions
  that changed are written: a document's rows stand when the last build wrote them from the same reading and they are
  all still there, and the database's build stamps (`meta.terms_build_id`, `terms_built_at`,
  `terms_corpus_version`, checked again in the write transaction) show that no other build, of any version, wrote
  since; any doubt writes everything. The result is a build from scratch's, mention for mention. A mention's spelling
  skips `_spelling` only when that cannot change it. `passage_term_counts` reads the mentions in the order of the
  text. `documents_read` and `documents_kept` in its result.
- `searchindex.py` (H2): each document's words (per passage: word, count; and the passage's length) in
  `cache/search.sqlite`, one row per document, used again while the document's passages (a fingerprint of their
  ids, sections and text) and the word rule (`textutil.RULE_DIGEST`: its code as imported and the Unicode data, not
  ENLENS's version) are unchanged, written in one transaction; the fingerprints and the words come from one read
  transaction of the project, so a row is never kept under another state's fingerprint. `search.PassageIndex` is built
  from them in memory, one snapshot of the project: postings packed in arrays (`PackedBM25`, with `retrieve.BM25`'s
  own ranking, number for number) and no passage text (`rows` reads it when needed, `ids` and `doc_of` without
  reading, `prefetch`, `read`, `terms_starting`); a passage gone while an index is used raises `searchindex.Changed`
  ("run it again"). Nothing stays open: the file is opened for a load and closed, and `rows` keeps the database's path,
  not the project, reading through a connection it closes at once (a cached index kept a project, and with it open
  connections, so Windows could not remove a scratch copy). `search.IN_MEMORY` is the index of
  before 0.16.
- `searchindex.connect_cache` opens a cache file and makes a damaged one again (a busy one is left alone; damage beyond
  the first page and another layout count too). Both cache files are stamped with the code that makes them, taken when
  it is imported, so an update that leaves it alone keeps them.
- `enlens measure --timings`: the glossary after one more document, *Words nearby* for the most frequent word, the
  SDG keyword pass over every passage and the Profile page's grid and counts. `measure.copy_project` leaves `cache/`
  out.
- The concordance reads each candidate passage once.
- `ingest.ingest(..., workers=None)` reads `workers` files at once (`read_workers`: 1 for one file or a batch under
  `POOL_MIN_BYTES`, else up to `READ_WORKERS` = 3, one less than the processors, and `WORKER_MEMORY` = 600 MB of free
  memory each; `ENLENS_READ_WORKERS` sets it, and `tests/conftest.py` sets it to 1). `_Readings` reads ahead in
  `readworker.py` processes (the same Python with `-c`, setting the app's own `sys.path` before anything is imported,
  through `procs.no_window()`; one daemon thread per process; tasks and answers as length-prefixed pickles on standard
  input and output, which the process keeps to itself). Not `multiprocessing`: its spawn runs the calling script's
  top-level code again in every process, so a script without a `__main__` guard would add its documents once per
  reader. Stop makes a file the text recognition of a scanned PDF looks for between pages. A file whose reading
  process cannot start, ends, or cannot send its answer back is read in the app's process; `_read_whole` is the one
  reading both use, so the stored rows are the same either way, and a file already stored (by its checksum) is read
  but never made into a document, as before. `ingest.end_reading_processes()` ends them all: at exit (`atexit`) and
  before an update's restart (`os.execv` runs no exit handlers); a reading process also ends as soon as the program
  that started it is gone (`ENLENS_READ_PARENT`: a thread waits on it on Windows and watches the parent on POSIX).
  `read_at_once` in the result when processes read.
- An independent review of this candidate found that Quit and an update's restart waited for the files being read,
  that reading processes outlived a crashed app, that they could find other copies of pypdf or pdfminer than the app
  (another `PYTHONPATH`), that a duplicate was made into a document before it was counted, that their lower priority
  could make a scanned page's text recognition time out, and that *Show more* dropped the keyboard focus; its second
  look found that adding hung when no reading thread could start, and that a reader started just before a restart
  could outlive it. All fixed before release, each with a test where one can hold it.
- `profile.effective(..., light=True)` reads only the fields the grid and the counts need; `profile.grid(..., labs=)`
  and `profile.stats(..., labs=)` take labels already worked out (`GET /api/projects/<p>/profile` works them out once).
- `frameworks.needles(rx)`: strings one of which a text must contain for a pattern to match (the letters each
  alternative starts with, from the pattern's parse; None when that cannot be said, then the pattern always runs).
  `Framework.lexicon_hits` tries a phrasing only when one occurs. `profile._words`: `tokens` and `surface_words` from
  one split. `themes._assign`: the nearest centre of every vector, `_sdot`'s sums in its order. `concordance._hits_in`
  takes words already split. `lib.js` `drawInSteps(parent, items, render, {first, step, more})`.
- `gui/server.py` split along the features it serves (H6), from 4,074 lines to about 1,850: the endpoints in mixins of
  `Handler` (`api_documents.py`, `api_explore.py`, `api_checks.py`, `api_setup.py`), the bibliography, search and
  queue parts of `App` in mixins (`app_library.py`, `app_queue.py`), and `ApiError`, `Job`, `Jobs` and the shared
  helpers in `api_common.py`. Every function moved unchanged (a script compared all 310), `App` and `Handler` have the
  same methods, every name importable from `gui.server` still is, and `ROUTES` is the same.
- `PUT …/documents/<doc_id>/blocks/<n>` answers with every block that changed (`blocks`, as `?view=blocks` lists
  them, wherever they are, blocks with the same words included), the blocks chosen (`group`) and the reading's
  figures (`doc`: `left_out`, `passages_read`, `passages_all`). `PUT …/bounds` adds `blocks` (those that changed and
  the blocks that carry or carried the mark) and `doc`. `App.reading_blocks(..., only=…)` gives blocks by number;
  `App.reading_now` gives the figures (`docs/API.md`).
- The reading view no longer redraws the page after a change (`showChange` in `views/sources.js`): rows are kept and
  placed again under their page marks and folds, with the row above the change on the screen held in place.

### Tests

- `tests/test_0_16_0_research_log.py`: what the app writes down, and when it writes nothing (a check taken back);
  your entries and reasons, and what cannot be changed (the app's entries, a colleague's); filters, search, Markdown
  and Excel; entries brought in from a colleague, edited and removed on either side; the endpoints.
- `tests/test_0_16_0_notes.py`: words checked and widened to whole words; search; a note as evidence (a new excerpt,
  an excerpt the check had, words across two passages or in text left out); notes following their words, lost words,
  a removed document; notes brought in from a colleague; the endpoints.
- `tests/test_0_16_0_history.py`: themes and a check compared and restored, and the restore undone; one version for
  the same state, at most `KEEP`; a colleague's judgement untouched; versions never sent; the endpoints; no handler
  name defined twice.
- `tests/test_0_16_0_codebook_editor.py`: fresh, from themes (examples at their place), a copy of the SDG targets, a
  CSV; a codebook without the editor's columns matched by the same words as before; labels, their reviews and tagged
  checks following a rename and a merge, and back with a restore; a merged label on a passage with both codes; names
  swapped; removed codes' labels waiting and counting again; a reworded code's passages labelled again, those alone;
  a codebook kept with all projects followed in another project, once, with a later label left alone; *Try it* equal
  to the keyword pass; Profile seeing a changed codebook; move, copy, remove and bring back; the AI shown when to use a
  code only where the codebook says; the endpoints.
- `tests/test_0_13_6_page_extensions.py` and `tests/test_0_14_3_explore.py` follow the Overview's new cards and the
  codebook page.

- `tests/test_0_16_0_recompute.py`: the glossary after adding, removing and changing documents, after a new document
  joins letter-spaced words in another (and when that flips back), with the kept readings damaged, gone, unwritable or
  locked, with the mentions changed behind its back, after a build stopped half-way, after a build by an earlier
  version, and with a reading replaced by another program while it runs, is the glossary of a build from scratch;
  themes by words are the same; a word written across two spaces is spelt as before.
- `tests/test_0_16_0_search_index.py`: rankings (with search words, the second pass, document filters, required
  words), the documents matched, the concordance (every sort and mode, reference lists, the export), collocates and the
  keyword pass are the same as with the index of before 0.16, as documents come and go and passages are left out, with
  the file gone, damaged (also inside) or unwritable; only new or changed documents are split into words, an update
  keeps them, a document changed while its words are split is kept under the right fingerprint, nothing stays open,
  nothing goes into a project's zip, and a passage gone while an index is used says so.
- `tests/test_0_16_0_speed.py`: a batch of PDFs, text files, a copy, a damaged PDF and a damaged Word file stores
  exactly the same documents, passages and blocks read one, two or three at a time (and none of it is read in the
  app's process when the reading processes work); a reading process that cannot start, ends at once or cannot send its
  answer leaves the file to be read here, with the same result; Stop and closing leave no reading process running;
  quitting while long files are read ends at once and leaves none, and neither does a crash of the app; a duplicate is
  read but never made into a document; no reading thread to be had, or ENLENS ending, reads here without waiting; a
  reading process answers what reading here gives; how many are read at once (the setting, small batches, little
  memory, the processors); the phrase patterns' quick check finds the same codes over the test corpus and 2,000 made-up
  texts; the keyword pass, *Words nearby* (every mode, four windows, both orders), the Profile page's grid and counts
  (also after a person's labels), its API, and themes by words (random vectors with ties, and a whole run) give what
  the code of before 0.16, copied into the test, gives; `enlens measure --timings` names the new steps.
- Two older tests assumed a full release: the Claude Code plugin's version is now compared in the form a plugin takes
  (`0.16.0-rc.1`), and a full release's notes are made from a changelog of its own.
- `tests/test_0_16_0_leave_out_in_place.py`: *Leave out*, *Restore* and *All like this* send back each block exactly as
  the listing now has it and the figures as the document has them; *Text starts / ends here* and its undo send back
  the blocks they changed and the block that carries or carried the mark; blocks elsewhere with the same words are
  sent too (this test fails without the fix); blocks asked for by number are those of the listing.
- `tests/test_0_16_0_scratch_copy_removal.py`: a copy held during removal is removed on the next try on Windows,
  closed again before each; elsewhere it is tried once; a copy held for good is left for the trash, as before.
- `tests/test_0_16_0_speed.py` (rc1): the clean-up of the test whose reading process ends at once failed now and then
  on Linux and macOS (a job still in the pipe of an ended process); it closes the pipes as `ingest` does.
- Checked in Chromium with Playwright, in light and dark and at 390 px with touch: the list is never drawn again, the
  page stays still in the middle of a 169-block book, the keyboard lands on the fold's line, two quick clicks both
  count, and no console errors.

- Checked in Chromium with Playwright, in light and dark and at 390 px: the research log, the Notes page, a
  document's highlights, its *Notes* panel and the bars on a selection and on a highlight, the codebooks and the editor
  with *Try it*, a new codebook, a theme set's history and its comparison, and the Overview, with no console errors.

### Not yet done

- **REFI-QDA codebooks (`.qdc`)** for NVivo, ATLAS.ti and MAXQDA come with the export (G5), with notes as memos.
- **A draft definition from the AI** for a code (from its example passages), the optional part of K1, is not built:
  the editor is complete without it.
- **Notes on a colleague's copy of a document read differently** (a sync clash copy) come in on that copy, as their
  other work does.
- **A home-wide codebook's history** is one history, kept with the codebook; a project that is removed does not take
  it along, and a version restored in one project changes the codebook for all.
- **Safari and Firefox**: the new pages and the drag and drop were tried in Chromium only; on a phone the codes move
  with *Up*, *Down* and the group list, not by dragging.
- From the candidates: reading at once on a real Windows PC under `pythonw.exe` was not tried by hand; very long PDFs
  side by side on a computer short of memory were not measured; themes still go out of date when documents are added.
- **The rest of the roadmap's 0.16 list** (concepts D1 to D4, retractions B5, export to NVivo and ATLAS.ti G5, the mix
  of local and cloud AI, and the methods and privacy documents) waits for the next release.

## 0.15.7 (November 2026): documents moved to the new reader from the Documents page

Two things from using 0.15 on a real project. A document read by an earlier reader could only be moved to the new
reader one at a time, from its own page. And a document marked *something to check in its reading* kept that mark for
good, with no way to see what to check or to say it was fine. Now the Documents page moves several documents at once,
and each warning shows where to look and can be marked as checked. On Windows, removing a project failed once the app
had opened it, and a Claude Code run left going was recognised by its process number alone. Both are fixed, and the
whole test suite now runs to the end on Windows, which is how the first was found. Results change only for the
documents you move, as with 0.15's move of one document.

### New

- **Read several documents with the new reader, from the Documents page.** Above the list, a note says how many
  documents an earlier reader read, with **Read all with the new reader** (or *Read the selected with the new
  reader*, when you tick some). They are moved one after the other, each as *Read with the new reader* does on its
  own page. A document moves only when every result in it finds its place; one where any would not, or one that
  cannot be read again now (its file missing or changed, Claude Code working on it), is left as it was. The note
  afterwards says how many moved and lists those left, with the reason, each linked to its page, where the preview
  shows what would be lost. You can work on meanwhile, or stop it: documents already moved stay moved. **Can change
  results** for the documents moved, as moving one does.
- **The mark in the list opens the preview.** *read before 0.15*, and now *read by an earlier reader* for documents of
  0.15.0's reader, opens the document's *Reading* panel with the preview of the move already started.
- **Something to check, then checked.** In the *Reading* panel each warning takes you to what it is about: *Look at
  the pages* opens the page of the original beside the text, *Show what was left out* unfolds the text set aside.
  **Checked: it reads well enough** takes the mark off the list of documents; the panel says who checked it and when,
  and *Undo* takes it back. A new reading of the document asks again.

### Fixed

- **Windows: removing a project.** *Remove this project* answered with an error once the project had been opened in
  the app: Windows does not let a folder be moved while a file in it is open, and the project's database stayed open.
  Each of the app's threads opened its own connection to it, and one whose thread had ended was closed only later, by
  Python's garbage collector. Now every connection is closed first, and the folder is moved in one step (before, a
  failed move could copy part of it and leave the rest). The same fault kept quick looks past their week, left the
  scratch copies of *Compare with another model* and of the model tests in the list of projects, and stopped `enlens
  measure --ws` with "being used by another process". If a file stays held (a sync tool, an antivirus check), ENLENS
  says so in words, and a quick look is tried again later instead of staying a project for good.
- **Windows: Claude Code's ENLENS connector no longer holds projects open** between its calls, so a project it read
  can be removed in the app while Claude Code runs.
- **Windows: a Claude Code run left going is recognised by its command line**, as on macOS and Linux. It was
  recognised by its process number alone, so a record of a run that had ended, whose number Windows had since given
  to another program, counted as a run: the app showed Claude Code working, and *Stop* could end that other program.
- **Windows: each line of two files ENLENS writes ends once.** The command file the ENLENS icon falls back to without
  PowerShell (`ENLENS.cmd`) and the file that signs in to Claude Code had every line ending doubled.

### For developers

- `store.Workspace.close_all()` closes every connection to a project, in every thread: connections are `_Cx` (a
  subclass that can be weakly referenced), kept in a `WeakSet`, opened with `check_same_thread=False` only so another
  thread can close them; a thread that uses the project afterwards opens a new one (a generation counter).
  `home.close_project(path)` does it for the copy `open_project` keeps; `home.release_open_projects()` closes this
  thread's connections to all of them (the connector, after each call, on Windows). `home.move_folder()` renames (all
  or nothing), tries again on Windows for a few seconds, then raises `home.FolderInUse` (409 from `DELETE
  /api/projects/<p>`). Used by `remove_project`, `taskqueue.answer_on_copy` and `measure.measure_project`.
- `procs.windows_command_line(pid)` (`NtQueryInformationProcess`, `ProcessCommandLineInformation`) for
  `claude_setup._pid_runs_enlens`: None when the process has ended (a handle still held keeps its number) or is
  another user's.
- `reread.move(..., keep_all=True)` raises `reread.WouldLose` (with the report) before anything is written;
  `App.start_new_reader_many` (job kind `new_reader`), `POST /api/projects/<p>/new-reader` `{"doc_ids"?}`; `PUT
  …/documents/<id>/reading-checked` `{"checked"}`, kept in `reading_json` as `checked`; `reader.warning_place()` and
  the document's `reading.places`; the list of documents gives `new_reader` and each document's `reading_checked`
  (`docs/API.md`).

### Tests

- `tests/test_0_15_7_documents_reading.py`: a move with `keep_all` that would lose a result changes nothing; several
  documents moved from the API (the one with a result that would be lost kept, with the reason; a second run reads
  only it), only the chosen ones, a bad `doc_ids`; a reading marked as checked and unmarked (the list and the
  document say so; 409 before 0.15; 404); each warning's place; the page's wiring; `close_all` closing another
  thread's connection; a project used by another thread moved to the trash; the connector's release; on Windows, the
  command line of a process, a folder with a file held open left whole, and the `.cmd` file's line endings.
- **The test suite on Windows.** Its run used to stop part way (a test recording its own process number as a run had
  pytest ended); now it runs to the end, and the 20 failures that showed were fixed: the project folders above, the
  line endings, and tests that assumed macOS or Linux (paths with `/`, an empty environment variable, which Windows
  drops, a restart that is a new process on Windows, theme tests whose corpus Windows wrote with `\r\n`, so with other
  document ids and another passage order). The stand-in model server counts a dropped connection however the system
  reports it (Windows: `ConnectionAbortedError`). The macOS run passes too (the restart test now says why when it
  fails, and waits a minute). So the macOS and Windows jobs of `tests.yml` are no longer advisory: a failure there
  fails the run, as on Linux.
- The new parts were tried in Chromium on the dev server's *Reading* project: a document whose result would be lost
  is kept and listed, the preview opens from the list, a reading is marked as checked and the list mark goes away.

### Not yet done

- Moving many documents at once was tried on the dev server's documents and in tests, not on a large real project:
  it reads one original file after another, a few seconds per PDF.
- The Windows fixes were tried on GitHub's Windows machine, not on your PC, and not with a real Claude Code window.
- Themes by words can still differ between Windows and macOS in a rare near tie: Windows' `log` differs in the last
  digit for a few numbers. Not seen to change a theme.
- Still open from 0.15.0: in a shared project, a colleague's older reading of a document comes in as a second copy.

## 0.15.6 (November 2026): Ollama installed from the app

The card for a model on this computer promised "no terminal", but its first step sent people to ollama.com, whose
download page now leads with a line to type in a terminal (with "Download manually" in small print). Now one button,
*Install Ollama*, gets Ollama, the way *Set up Claude* gets Claude Code. Before anything is downloaded it says how big
the download is on this kind of computer and how much free disk space it needs. Also: hovering a task in the sidebar
shows its whole name. Nothing changes for results.

### New

- **Install Ollama, with one button.** The dialog says the size of Ollama's download for this computer, as ollama.com
  gives it at that moment (in November 2026, 1.7 GB for Windows and 229 MB for a Mac), and the free disk space it
  needs: about four times that, with the space this computer has. When there is not enough, it says so and downloads
  nothing. Then ENLENS downloads Ollama's own installer from ollama.com, with a progress bar and *Stop*, checks that it
  is Ollama's, installs it and starts it. A moment later the step offers *Download qwen3:8b*.
  - **Windows:** `OllamaSetup.exe` must carry a valid signature by Ollama Inc. (the same check Ollama's own install
    line makes). It installs in your user folder with no administrator rights, and Ollama starts in the tray.
  - **Mac:** the app must be signed with Ollama's Developer ID and notarised by Apple. It goes to *Applications* (or
    *Applications* in your home folder when that cannot be written) and opens in the menu bar.
  - **Linux:** Ollama's installer needs your password (it installs for everyone and sets up a service), so ENLENS opens
    a terminal window running Ollama's own line, or gives the line to copy when no window can open.
  - A file that is not Ollama's is never installed: the install stops and says why.
- **Start Ollama.** Ollama on the computer but not running: one button starts it, and the step notices it within a
  few seconds. After a minute without an answer, it says so. Ollama installed with Homebrew (the `ollama` program
  alone) counts as installed and is started as `ollama serve`.
- **Prefer to do it yourself?** The step links to Ollama's installer file itself, not to the download page.

### Fixed

- **Hovering a task in the sidebar shows its whole name.** The task panel cuts long names short ("Reading an ex…"),
  and every row now has a tooltip with the whole name. While work ran, the panel was drawn again every 2 seconds, which
  closed a tooltip as soon as it opened; it now changes only the times in its rows when nothing else changed.
- Messages that said "Open Ollama (free, from ollama.com)" now point to *Install or start Ollama* in *Settings → AI*.

### For developers

- `ollama_setup.py`: `status()` (asked with `GET /api/servers`, as `ollama_app`), `plan()` (`GET /api/ollama`: the size
  by a HEAD request through ollama.com's redirects, kept an hour, else the November 2026 size), `install()` (the job
  `ollama-install` of `POST /api/ollama/install`: `{"step": "download" | "check" | "install" | "start", "done",
  "total"}`), `start()` (`POST /api/ollama/start`) and `open_terminal()` (Linux). Windows: `Get-AuthenticodeSignature`
  with the path passed in the environment (so a folder such as `C:\Users\Dávid` needs no quoting), the
  `%LOCALAPPDATA%\Ollama\upgraded` marker install.ps1 leaves (Ollama starts hidden), and `/VERYSILENT /NORESTART
  /SUPPRESSMSGBOXES`; the installer starts Ollama itself, so ENLENS does not. macOS: `ditto -x -k`, then `codesign
  --verify --deep --strict` with a requirement naming Ollama's team (3MU9H2V9Y9), a Developer ID certificate and
  `notarized` (Ollama staples its ticket, so this holds offline), then `open -g -a … --args hidden`.
- The download goes to `~/enlens/downloads/ollama`, emptied when an install begins and when the app starts. A Stop
  ends the download within moments (`read1`); once Ollama is installed, a Stop or quitting the app starts nothing.
  While an install runs, `POST /api/ollama/start` (and a second install) returns its job, and the page shows its
  progress even when Ollama already looks installed: the Windows installer writes `ollama app.exe` first.
- `launcher.start_ollama` (the icon starts Ollama when it is the AI) now uses `ollama_setup.start()`; `ollama serve`'s
  output still goes nowhere.
- `tools/dev_server.py --ollama install` (no Ollama: the real size from ollama.com, then a stand-in install) and
  `--ollama stopped` (an Ollama to start). Neither finds, starts or replaces the Ollama on the computer.

### Tests

- `tests/test_0_15_6_ollama_install.py`: the size from ollama.com (a local web server stands in) and the known size
  when it cannot be asked; the room it needs; the download's progress and *Stop*; offline; the Windows signature
  (valid and Ollama's, someone else's, unsigned, a bad hash; an accented path passed whole); the silent per-user
  install and its marker (a shell script stands in for `OllamaSetup.exe`); nothing installed from a file that is not
  Ollama's on Windows or macOS; the move to *Applications* in the home folder when */Applications* cannot be written;
  `codesign` refusing an app that is not Ollama's (and, on a Mac that has it, passing Ollama's own); an installed
  Ollama started, not downloaded; a Stop after installing starting nothing; leftovers cleared; Linux's terminal
  window; the API (one install at a time, Stop, no start while an install runs); the page and the docs.
- `tests/test_0_13_6_page_extensions.py`: every task row's tooltip is its whole name.
- On this Mac the real `Ollama-darwin.zip` (229 MB) was downloaded, unpacked and checked with the strict requirement;
  it passes. Nothing was installed.

### Not yet done

- **The Windows install has not run on a real Windows PC.** It does what Ollama's own `install.ps1` does, step by
  step, and its parts are tested, but neither this Mac nor the release's Windows test machine ran a real
  `OllamaSetup.exe` through it.
- A real Linux terminal window running Ollama's line was not tried; the step's text and the line were.
- The mac install was tried with a stand-in app; the real one was downloaded and checked, not installed (this Mac has
  Ollama already).

## 0.15.5 (November 2026): the Windows install waits for Claude Code

On Windows, running the install line (or *Install-ENLENS-Windows.cmd*) while Claude Code had ENLENS connected broke
ENLENS: the line stopped with "failed to remove directory … Access is denied", and afterwards every `enlens` command
said "uv trampoline failed to canonicalize script path" and the icon did nothing. Claude Code's ENLENS connector runs
ENLENS's own Python; uv, which installs ENLENS, replaces ENLENS's whole folder, removed what Windows let go and stopped
at the rest. This happened on a real PC installing 0.15.4. The line now looks first, says which programs still use
ENLENS and what to close, and waits for them. Nothing changes for results, or on macOS and Linux.

### Fixed

- **Windows: the install line no longer half-removes ENLENS.** Before uv touches ENLENS's folder, the line lists the
  programs running from it: *Claude Code's ENLENS connector*, *the ENLENS app*, or any other by name, each with its
  process number. It says to quit ENLENS and close Claude Code (the Claude app, and every terminal or editor where it
  runs), and goes on by itself once they have closed. If they are still running after five minutes it stops with
  nothing changed, and says how to end them (`Stop-Process -Id …`) and to run the line again. The same holds for
  *Install-ENLENS-Windows.cmd*, which is the same script.
- **An ENLENS broken this way is repaired by the line of 0.15.5.** Close Claude Code and run the install line again: it
  waits for anything left over and installs ENLENS whole. Projects and settings were never touched.
- **What to close, said everywhere it matters.** When uv still fails, the line says that "access is denied" means a
  program still used ENLENS: quit ENLENS, close Claude Code, run the line again. `enlens update` in PowerShell, the
  README's *Update*, the manual's install page and its troubleshooting table (with both error messages) now say to
  close Claude Code too.

### Documentation

- The manual is now a one-page start and a short page per task, with pictures of the app and diagrams; nothing was
  left out.

### For developers

- `install.ps1` has `Get-ProgramsIn` (the programs whose path lies in a folder: `Win32_Process` through CIM, with
  each command line, or `Get-Process` where CIM is missing, as on Linux; never the PowerShell asking),
  `Get-ProgramLabel` and `Wait-FolderFree`, called with the folder uv keeps ENLENS in (`uv tool dir`, read as UTF-8,
  then `UV_TOOL_DIR` and `%APPDATA%\uv\tools`) right before `uv tool install --force`. `ENLENS_FREE_WAIT` sets the wait
  (default 300 seconds). The app's *Update* on Windows already waited for the same programs (`handover.py`, 0.15.4).

### Tests

- `tests/test_0_15_5_install_waits.py`: the line waits before uv replaces the folder and finds it where uv keeps it;
  the connector and the app are named; in PowerShell, a program running from the folder is found (and nothing
  else), the wait ends when it closes, and one that stays stops the install with what to close and how to end it,
  leaving the program running. These need PowerShell and a copy of `sleep` that runs: GitHub's Linux machine runs
  them; this Mac skips them (they were run here with a portable PowerShell and a stand-in program instead).
- The release's Windows machine runs the line in Windows PowerShell 5.1 while a stand-in for Claude Code's connector
  runs ENLENS's own `python.exe`: one that closes after 25 seconds (the line names it, waits and installs), and one
  that stays (the line stops before installing, and ENLENS still starts and imports whole). Then, with ENLENS's
  package and `enlens.exe` removed from its folder, so that `enlens` no longer starts, the line installs it whole.

### Not yet done

- Not yet tried on the user's Windows PC, where ENLENS is in the broken state this fixes.
- Tried with a stand-in for the connector, not with a real Claude Code window. ENLENS does not close Claude Code
  itself; the person does. A program that has ENLENS's files open without running from its folder is not seen.
- The advisory test run on Windows still stops part way (the process-number bug in 0.15.2's *Not yet done*).

## 0.15.4 (November 2026): Update works on Windows too

On a Mac, *Update and restart* installs a new version and opens it again. On Windows it only said to quit ENLENS and
run the install line by hand, because Windows does not let a program's files be replaced while it runs. Now the app
downloads the new version and checks it as before, closes, has a small helper install it, and opens again by itself;
the open page follows. This first works for the update *from* 0.15.4: the update to 0.15.4 itself runs 0.15.3's code,
so it is still made by hand. Nothing changes for results, or on macOS and Linux.

### New

- **Windows: *Update and restart* installs the update.** The page says *Installing ENLENS …*, ENLENS closes for a
  minute or two while the new version is installed, then opens again on the same address and the page reloads by
  itself. Before, it said to quit ENLENS and run the install line or the Windows file again.
- **When the update cannot finish, ENLENS says so.** ENLENS opens again as it was, with a note in the corner: what
  happened and what to do. Most often Claude Code still had ENLENS connected, which holds its files: the update then
  waits a minute for it, installs nothing rather than half, and the note says to close Claude Code and press *Update*
  again. The details are in `logs/update.log` in the data folder. If ENLENS cannot open at
  all after an update, a PowerShell window opens by itself, says so and installs ENLENS again.

### Changed

- **`enlens update` in PowerShell** says to press *Update* in the app (which now installs the update), or, as before,
  to quit ENLENS and run the install line.

### For developers

- `handover.py`: the script that finishes an update on Windows. The app checks the download, writes a job
  (`updates/<version>/job.json` in the data folder) and starts a copy of the script with the Python uv installed
  (`update.outside_python()`, outside ENLENS's own environment, which the update replaces), then quits. The script
  waits for the app's process to end (at most two minutes; if it does not, nothing is installed), then for no other
  program to run from ENLENS's own folder (at most a minute; `handover.programs_in` asks Windows for every running
  program's path): with Claude Code's ENLENS connector running, uv removed most of the folder and stopped, and ENLENS
  could not start again (found on GitHub's Windows machine before this release; Windows lets a folder in use be
  renamed, so renaming it is no test). It then runs `uv tool install`
  (four tries, while Windows still holds a file), then the new version's `post-install`, starts
  the app with the command it was started with (`server.handover_command`), checks that it came back, and leaves
  `updates/result.json`, which `GET /api/whats-new` turns into a note once (`"kind": "problem"`). It uses Python's
  standard library only; a test holds it to that.
- `POST /api/update` answers `"handover": true` on Windows, and the app then quits instead of restarting; the page
  waits up to five minutes for it.
- `ENLENS_RELEASE_API` points the update at a stand-in that answers as GitHub's release API does (the release's Windows
  test). `tools/dev_server.py --update windows` shows the hand-over, `--update windows-fails` its note.
- `docs/DEVELOPING.md` lists `procs.py` (0.15.3) and `handover.py` in its layout table.

### Tests

- `tests/test_0_15_4_windows_update.py`: the script, run for real with stand-ins for the app, uv and `post-install`:
  it installs only once the app has gone, installs nothing while another program uses ENLENS's folder (and installs
  once it lets go), tries again while a file is held, says when a file stays held (and the app still comes back),
  leaves an app that does not quit alone, notices an app that does not come back, and runs from a
  copy with a Python that does not know ENLENS; on Windows, a program started from a folder is found by its path.
  The app's side: the download is checked before anything is handed
  over, the job holds what the script needs, the script is started with the Python outside, the route quits instead
  of restarting on Windows (and only there), and a failed update is said once.
- On GitHub's Windows machine, before this release: ENLENS 0.15.4, installed with its Windows install script and
  started as its icon starts it, pressed *Update* (`POST /api/update`) twice, against a stand-in release. To 0.15.5:
  installed, and ENLENS answered again 6 s later. To 0.15.6, with a stand-in for Claude Code's connector running
  ENLENS's own Python: the script waited a minute, installed nothing, ENLENS 0.15.5 came back unharmed and the note
  said why. (The first try of this, without the wait, is how the half-removed folder was found.)

### Not yet done

- Not yet tried on the user's Windows PC: the first chance is the update after 0.15.4.
- An update while Claude Code has ENLENS connected: tried with a stand-in for the connector on GitHub's Windows
  machine (see above), not with a real Claude Code window. The person closes Claude Code; ENLENS does not close its
  connector itself. A program that has ENLENS's files open without running from its folder is not seen.
- The advisory test run on Windows still stops part way (the process-number bug in 0.15.2's *Not yet done*), before
  it reaches this release's tests; they ran on their own on GitHub's Windows machine.

## 0.15.3 (November 2026): no flashing windows on Windows

On Windows, ENLENS runs without a window of its own, and each program it started for a moment opened a console
window of its own, which took the focus from whatever the person was doing and closed again: Claude Code, to see
whether it is set up and signed in; Tesseract, to read a scanned page; git and uv, to look for and install an update.
With Claude Code as the AI that was three windows every half minute while a task queue was open. These programs now
start without a window. Nothing changes for results, or on macOS and Linux.

### Fixed

- **Windows: no console windows flash open while ENLENS runs.** The app's check of Claude Code (`claude --version`,
  `claude auth status`, `claude plugin list`), made every half minute while a task queue page or the privacy card is
  open, ran each command in a window of its own that took the focus. It now runs them without one, as it does Claude
  Code's set-up and installer, Tesseract (one window for each scanned page), git and uv during an update, and
  PowerShell when the icons are made.
- **Windows: `ollama serve` runs without a window.** When ENLENS starts Ollama this way (Ollama's own app is not
  installed), a console window stayed open for as long as Ollama ran, and closing it stopped Ollama.

The windows meant to be seen stay: the PowerShell window of *Sign in to Claude Code*, and Ollama's own app.

### For developers

- `procs.no_window()` gives the keyword arguments that start a program without a window on Windows
  (`CREATE_NO_WINDOW`; the program keeps a console no one sees, so its output is read as before) and none elsewhere.
  Every `subprocess` call in the package passes it, or says on its line why it needs none (`# console: …`: a macOS or
  Linux command; the restart after an update, which keeps the terminal it was started from).

### Tests

- `tests/test_0_15_3_no_console_windows.py`: every place the package starts a program either starts it without a
  window or says why it needs none (in 0.15.2's code the test finds all 16 places that did neither); the Claude Code
  status check and the update start their programs without a window; and, on Windows, a console program started by
  a process without a console, as the app is, gets a window of its own without `no_window()` and none with it.

### Not yet done

- Not yet tried on the user's Windows PC with a task queue open.
- The advisory test run on Windows still stops part way (the process-number bug in 0.15.2's *Not yet done*), before
  it reaches this release's Windows test; that test was run on its own on GitHub's Windows machine.
- A Claude Code run started from the app (*Start Claude Code*) already ran without a window, and the programs it
  starts share its hidden console; whether Claude Code opens windows of its own for anything was not checked.

## 0.15.2 (November 2026): Windows user folders with accents

On Windows, a user folder with an accented letter (C:\Users\Dávid) stopped the install at its third step, and the
icons would have gone to a folder that does not exist. Windows programs answer in one text encoding and ENLENS read
them in another; it now asks Windows in a way no encoding can garble, and the release's Windows test machine installs
for such a user before every release. Nothing changes for results.

### Fixed

- **Windows: ENLENS installs for a user whose folder has accents** (C:\Users\Dávid). The install stopped at
  "ENLENS was installed, but C:\Users\D├ívid\.local\bin\enlens.exe is missing": uv names its folder in UTF-8 and
  PowerShell read that in the console's code page. The installer now reads uv's answer as UTF-8 and also looks in the
  folders uv itself uses. Run the install again (the line or *Install-ENLENS-Windows.cmd*): what the failed run
  installed is replaced, and the icons are made.
- **Windows: the Desktop icon goes to the Desktop** for such a user. The Desktop folder was read from PowerShell's
  output in another code page ("á" became a no-break space), so the icon was put in a folder that does not exist, or
  no icon was made at all; ENLENS now asks Windows for the folder directly (a Desktop moved to OneDrive too). A path
  with a typographic apostrophe (O’Brien) no longer breaks the shortcut either.
- **Windows: no stop on an unreadable letter.** What PowerShell, Claude Code, `tasklist` or git write back is read so
  that a byte the computer's code page has no letter for cannot stop ENLENS (the second byte of "Á" in UTF-8 did), and
  `enlens` no longer stops after its work when it prints a letter the code page lacks ("ő" on an English Windows) to
  another program.
- **Windows: the icons are shortcuts for any name.** WScript.Shell, which made them, cannot store a letter missing from
  the computer's code page (C:\Users\Gergő on an English Windows), so such a user got a plain command file on the
  Desktop. The shortcut is now written with the Shell's own Unicode interface; WScript.Shell and the command file stay
  as fallbacks.
- **Windows: Claude Code's sign-in window opens when the folder name has a space** (C:\Users\Ábel Gergő): the path of
  its script was cut at the space.

### Tests

- The release's Windows test machine installs for a user folder named "Ábel Gergő" (a letter whose UTF-8 has a byte
  Windows-1252 lacks, a letter Windows-1252 lacks, and a space), with uv, the temporary folder, the Start menu, the
  Desktop and the downloaded install file in it and a Hungarian console (code page 852). It checks that uv's answer
  is still garbled when read the 0.15.1 way, that ENLENS starts, and that both icons are shortcuts that start it.
  0.15.1's own install file, run there, stops at "enlens.exe is missing" as on the user's computer.
- `tests/test_0_15_2_accented_user_folder.py`: finding enlens.exe (PowerShell, with a stand-in for uv), the Desktop
  folder, shortcuts in an accented folder (Windows), PowerShell quoting, the sign-in window, and reading and printing
  text that a code page lacks.

### Not yet done

- Tried on GitHub's Windows machine with a user folder made to look like one with accents, not on a computer whose
  real user name has them. The Claude Code sign-in window with such a name was checked by its command, not opened.
- The advisory test run on Windows still stops part way, and its cause is now known: on Windows a recorded Claude Code
  run is recognised by its process number alone (on macOS and Linux also by its command line), so a test that
  records its own process as a run has that process ended. Outside the tests, a record left behind whose number
  Windows has given to another program would count as a run. This waits for a patch of its own.

## 0.15.1 (November 2026): text files and books, read without the clutter

Reader 2 (0.15.0) sets aside what is not a document's own text by where it stands on a PDF's page. A text file has no
pages, and many `.txt` and `.md` files are text copied out of a PDF by a converter: every running head, page number
and printer's line was still in the text, a Markdown file without marked headings had no headings at all, and a whole
page could be one paragraph. Reader 3 finds all of that from the text alone, and reads books and theses from their
table of contents. The reading view gets two quicker corrections, Zotero adds a work's PDF rather than a saved web
page, and the app says in a small note, once, what is new after an update.

### Changes that can alter your results

- **Reader 3, for documents added from now on** (`ingest.READER` 3). Documents already in a project keep their
  reading; *Read with the new reader* (in *Reading*) moves one, its results with it. On a text file, and on any page
  read without positions (OCR, a PDF read from its text layer):
  - **Running heads and footers** are set aside when they come back about once a page, next to a page break or at
    regular intervals, with their numbers aside; a short one in capitals with its page number ("2 INTRODUCTION",
    "THE SYSTEMS LENS 3") is found from two pages, from the contents, or because it interrupts a sentence across a
    page turn. Answers that come back in an interview ("[P] Ja.") come back irregularly, in mid-text, and stay.
  - **Page numbers**: lines that are only a number, counting up a page apart.
  - **Paragraphs and headings**: in text broken into lines of one width, a short line that ends a sentence ends its
    paragraph and a short line on its own is a heading; a Markdown file, web page or Word file that marks fewer than
    three headings gets headings by these rules. A line that ends or holds a sentence, introduces a list or runs on
    into the next block is not taken for a heading.
  - **Publishing details** at the start of a text file that looks published (a copyright line, an ISBN, a printer,
    *Other books by*) are set aside as front matter, as a PDF's author details are.
  - **Repairs**: text printed twice letter by letter ("TTIISS ffiinnaall" → "TIS final"), ligatures a converter broke
    with a space ("fi nd" → "find", but "off the" stays), and, only in a file that lost many of its spaces (2% or more
    of its words of 15 letters or longer), words run together, split into words the document itself writes apart and
    never into word endings ("require ment").
- **Books and theses, in any format**: the table of contents (lines ending in page numbers that go up) is set aside,
  and its entries find the chapter headings. What comes before the first chapter is front matter (an abstract,
  summary or preface stays, and so does a paragraph of text the contents did not name); the notes, the bibliography,
  the index, *About the author* and the acknowledgements found from the contents are set aside. An index is also known
  by its lines ("archetypes, 112–116, 191"), and "Notes" and "Index" headings at the end are known by name.
- **All like this** and **Text starts here / Text ends here** change which passages searches, codes, themes and
  checks read, when you use them.
- **Zotero**: when a work has several files, *Add these files to the project* adds its PDF first, then a Word file,
  then a text file, and a saved web page only when nothing else can be read (it took the first file, often Zotero's
  snapshot of a landing page). A work with neither author nor year is proposed for a document when its long title
  (six words that count or more) stands whole on the document's title page; you confirm it.

### New

- **All like this** in the reading view, on a short block that comes back (a running head, a page number, a label):
  leaves out, or restores, every block that looks the same, their numbers aside.
- **Text starts here** and **Text ends here** (in the first or last third of a document): everything before or after
  is left out, for a book's title pages or its end matter the reader did not find. *Undo start* or *Undo end* takes it
  back; a block you restore there still counts and says *restored by you*. Both are kept by the block's words, so they
  hold when the document is read again, and move with it to a new reader.
- **What is new**: after an update, the first start shows a small note of what changed, once, in the corner; *×* or
  Escape closes it. A new installation shows none.
- **Reading** says when a text file looks copied out of a PDF ("If you have the PDF, add it instead"), when many of its
  words still run together, and when a PDF was read without its layout; lines printed twice and read once are among
  the repairs. A document read by 0.15.0's reader keeps its report beside the offer to move it.
- **A git copy gets the layout reader** (the `pdfminer` extra) at its next `enlens update` after this one, as the
  one-line install always has; without it PDFs are read from their text alone.

### Fixed

- A Markdown file without `#` headings got no headings at all (an empty list of marked headings was taken as "this
  file has none").
- Zotero's saved web page was added instead of the work's PDF, and then counted as the work's document, so the full
  text already in the project was never proposed for it.
- The actions under a block in the reading view could fall under the next row (a left-out block's faded label made a
  layer of its own); they now stand on a small card above it.
- The *File in Zotero* column named the first readable file, not the one *Add these files* takes.

### Privacy

- Nothing new leaves the computer. Reader 3, *All like this* and the start and end marks use no AI. The note of what is
  new is a file inside ENLENS; showing it sends nothing.

### For developers

- `reader3.py`: what reader 3 adds (`text_furniture`, `undouble_lines`, `paragraph_breaks`, `looks_published`,
  `publishing_details`, `book_parts`, `find_contents`, `ligature_words`, `join_ligature_gaps`, `not_a_heading`,
  `damaged_spacing`, `split_runs`, `report_warnings`). `reader.READER` and `ingest.READER` are 3;
  `reader.read_blocks(raw, version)` and `build_document(..., version)` read as 0.15.0 did with `version=2`
  (`tests/test_0_15_1_reader3.py` checks a book's reading by reader 2 against 0.15.0's fingerprint). New block kinds
  `contents` and `index`; *front* is called *Front matter*. In lines without positions, page furniture stays where it
  stood (a block of its own) instead of moving to the end of the page. The report adds `repairs.doubled`,
  `text_layout` and `book`.
- `reader.choose_inclusion(items, choices)` decides what counts (kind, then the start and end marks, then the block's
  own choice) for `apply_choices` and for the preview of a move (`reread.py`); marks are `block_choices` rows
  `start:<fp>:<k>` and `end:<fp>:<k>` (`reader.bound_key`, `bound_index`). `PUT …/documents/<id>/blocks/<n>` takes
  `alike`; `PUT …/documents/<id>/bounds` is new; `?view=blocks` adds `alike`, `share` and `bound` (docs/API.md).
  `App.block_shapes`.
- `GET /api/whats-new` and `gui/static/whats-new.md`, which each release updates (docs/DEVELOPING.md, *Releases*);
  the setting `whats_new_seen`.
- `update.update_git` adds `pdfminer` to a git copy's reinstall when the new version has that extra.
  `update.WITHDRAWN` is empty: 0.15.1 is released for real.
- `bibliography.TITLE_ONLY_WORDS`, `_FILE_RANK`.
- `enlens measure` (the six PDFs of known text): reader 3 reads them as reader 2 does (words that belong 99.9%,
  leftover boilerplate 0). On the test's book copied out of its PDF, reader 3 keeps every word of its text in order
  (recall 100%, precision at least 99%) with no running head, slug, contents line, note or index entry left in it;
  reader 2 left more than ten of them.

New tests: `tests/test_0_15_1_reader3.py` (a book copied out of its PDF, read by reader 3 and, to the byte, by reader
2; interview answers are not running heads; a journal's running heads and page numbers; headings in a Markdown file
without marked ones; ligatures; words run together only where spaces were lost; the report's warnings; where the text
starts and ends; *All like this* and the marks in the reading view, with their errors; a reader-2 document moved to
reader 3 with the person's mark). `tests/test_0_15_1_zotero_files.py` (the PDF before a saved web page; a web page
when it is all there is; Word before text; a long title alone proposed, never linked; not a short or partial one; an
author still outranks it; the whole case of a thesis saved as a web page). `tests/test_0_15_1_whats_new.py` (the
note's format; shown once after an update; never on a new installation or for another version).
`tests/test_0_15_1_updates.py` (a git copy gets `pdfminer`; no number is withdrawn). Tests of 0.15.0 that named
reader 2 as the current one now name `ingest.READER`.

### Not yet done

- Pages are not found again in a text file: a quote from one is cited by paragraph, not page.
- A running head that comes back once, at a sentence's end, and is not in the contents stays in the text.
- Text copied out of a two-column PDF stays interleaved, as the converter wrote it: add the PDF itself.
- Words run together are split only into words the document uses on its own at least twice; a rare word can stay
  joined.
- The update that brings `pdfminer` to a git copy is the next one after 0.15.1 (the update to 0.15.1 runs 0.15.0's
  code): until then, `pip install -e '.[pdfminer]'` in the copy.
- Checked in Chromium on macOS (light, dark, 390 px wide); not tried by hand on Windows.
- The advisory test runs on macOS and Windows still fail as they did for 0.15.0 (the app restarting itself in place
  on macOS; on Windows about a dozen tests, and the run stops part way); Linux passes. They wait for a patch of
  their own.

## 0.15.0 (November 2026): a new reader, and results you can trace

0.15 changes how documents are read. A new reader finds the columns of a PDF, sets aside what is not the
document's own text (running heads, page numbers, author details, acknowledgements, footnotes, the reference list),
keeps tables as tables and repairs words broken over lines. Each document's page now shows its text the way the
reader found it, with the PDF page beside it, a report on how well it read, and *Restore* and *Leave out* for any
part. Documents already in a project keep the reading they have, so nothing you made moves by itself; *Read with the
new reader* moves one when you choose, its results with it. Every result now records the ENLENS version that made
it, and `enlens measure` shows in figures how well each reader reads.

### Changes that can alter your results

- **A new reader for documents added from now on** (reader 2). Search hits, codes, key terms, themes and the
  excerpts a check reads come from other passages than before:
  - **Two columns are read one after the other**, not across; a title or abstract set across the page comes first.
  - **What is not the document's own text is set aside**: running heads and footers, page numbers and line numbers,
    words inside charts, author names, affiliations, e-mails and dates on the first page, acknowledgements, funding,
    conflicts of interest, data availability, licence lines, footnotes and the reference list. They stay in the
    document and in a search of all its text; searches, codes, themes and checks do not read them.
  - **Tables are kept as tables** (rows and cells, with their caption), left out of the passages, and downloadable
    for Excel.
  - **Words are repaired**: a word cut at a line end is joined, a compound keeps its hyphen (reader 1 made
    "long-term" into "longterm"), words that ran together are split where the document writes them apart, and
    ligatures, odd spaces and accents set apart from their letter are put right in the stored text.
  - **A passage is a paragraph** (long ones cut into parts of about equal size, short ones put together), and a
    heading starts a passage with the text under it; reader 1 ran sentences together across paragraphs and headings.
    Paragraphs are numbered as before for text files; in a PDF a heading counts with the text under it.
  - Measured with `enlens measure` on six PDFs of known text: the share of the words in the text that searches and
    the AI read that belong there rose from 85% to 99.9% (the figures are under *For developers*).
- **Restore and Leave out** change which passages searches, codes, themes and checks read, when you use them.
- **Read with the new reader** gives the document you move a new text and new passages.

### New

- **The reading view** (the page of a document read by the new reader): headings, paragraphs, captions and tables
  as they are, a mark where each page begins, and what was set aside folded under *Left out of the text* on each
  page. Point at a block for *Leave out* or *Restore*; a heading goes with its text, and paragraphs that share a
  passage go together. The choice is kept by the block's words, so it holds when the document is read again.
- **Reading**, a panel beside the text: *Read well*, *Read, with something to check* or *Read badly*, with the
  reasons (pages without text, text recognised by OCR, a garbled text layer, most of the text set aside), what was
  repaired, the tables found, how many passages count, and *Show what was left out in the text*. The list of
  documents marks one that read badly, and one read by the earlier reader.
- **Page**, a panel beside the text (PDFs, with the OCR extra): the page of the original with every block the reader
  found outlined (solid: read; dashed: left out). It follows the text as you scroll; click an outline to go to it.
- **Read with the new reader** (in *Reading*, for a document added before 0.15): a preview first, changing nothing
  (how many of its results find their place in the new text, and which do not), then *Move it to the new reader*, all
  or nothing. Each result follows its quote to the same words; a check keeps the excerpt it showed; keyword codes, key
  terms and the search index are made again; work still waiting for the AI is asked again; a set of themes is marked
  out of date where its passages changed; what cannot be placed is kept without a place and listed (its check marks it
  *no place in the new reading*). The Overview's line about earlier versions, and *read before 0.15* in the list of
  documents, say where to find it.
- **Every result says which ENLENS made it.** Each AI answer, codebook label and set of themes, and the run behind
  them, records the ENLENS version; a check records the version that started it; each document the reader that read
  it. *How these results were made*, at the end of every Excel download, has a column *ENLENS version* and a line
  naming the readers. The Overview says, in one quiet line, which results an earlier version made; they stay as they
  were made. Results made before this version say "before 0.15".
- **`enlens measure`**: how well ENLENS reads, in figures, with no AI. It makes six small PDFs whose text it knows (one
  and two columns, running heads, line numbers, front and back matter, a table, footnotes), reads them with each
  reader and reports the words kept, the words that belong, their order, words run together or broken apart, and
  leftover boilerplate. `--folder DIR` measures PDFs with their true text beside them (`tools/arxiv_truth.py` makes a
  folder from open-access arXiv papers); `--ws PROJECT` counts the quotes of a project that still find their place in
  each reader's text, on a copy; `--timings` adds how long reading, search, key terms and themes take. Each release now
  carries `validation-report.md`, made by it: the half of a validation report that needs no AI.
- **Try new versions early.** *Settings → Technical → Which new versions to offer*: *Stable (recommended)* or *Try
  new versions early*, which also offers release candidates (a candidate comes at least a week before each new
  version). Try one on a project you do not share: going back can show sync clashes (nothing is lost). A git copy
  follows its branch and has no choice. The update pop-up says "release candidate" when it offers one.
- **Reporting a problem.** *Settings → Technical → Copy technical details* copies the version, how ENLENS was
  installed, the system, Python, the AI route, whether cloud models are off and the update channel (never a path, a
  project or document name, or a key); *Report a problem* opens a plain-language form on GitHub. A form for ideas, and
  `SECURITY.md` on reporting a security or privacy problem privately.

### Privacy

- Nothing new leaves the computer. The new reader, the reading view, the pictures of pages, `enlens measure` and
  *Read with the new reader* all run on this computer, with no AI. *Copy technical details* holds no path, name or
  key, and goes nowhere until you paste it. `tools/arxiv_truth.py`, a developer's tool never run by the app, is the
  only part that downloads anything (open-access papers from arXiv).

### For developers

- **The reader.** `reader.py` is reader 2 and `ingest.READER` is 2; reader 1 stays as `ingest._build_document_1`, and
  `ingest.read_document(path, reader=…)` reads a file with either and stores nothing. New tables `blocks` (each
  block's kind, whether it is read, its box), `doc_tables` (rows of cells and caption) and `block_choices` (a person's
  Restore and Leave out, kept by `reader.block_fp`); `passages.block` and `documents.reading_json` (the reading
  report); passages of left-out blocks have `section` `left_out`. `reader.apply_choices` sets blocks and passage
  sections from the choices; `ingest.store_blocks` stores a reading. `sync.py` brings in a colleague's blocks and
  tables with their documents; removing a document removes its blocks. `RawDoc.page_sizes`.
- **Read with the new reader**: `reread.py` (`check`, `preview`, `move`): old text aligned to the new sentence by
  sentence, each result moved by its quote near where it was; ids made from passage ids made again, and an old
  passage id that cannot move becomes a tombstone (`<doc>:r1-0005`) that names no passage, so nothing ever points at
  other words; a kept excerpt stores the reader it was shown from, its breaks and quote positions (`tasks.doc_span`
  places later answers in the document as it reads now); `documents.old_fps` (the older text's fingerprints, for a
  later sync fix) and `documents.sent_share` (so the share Claude has read never drops below what was sent);
  quotes across a reader-2 table's cell marks still find their place. `GET …/documents/<id>/reread` (preview),
  `POST` (a job: the move, then search by meaning, the glossary and the keyword pass); refused while another job of the
  project runs. Removing a document also removes answers kept under its old passage ids.
- **The reading view's routes**: `GET …/documents/<id>?view=blocks` gives a reader-2 document block by block with
  kinds, inclusion, boxes and tables; `PUT …/documents/<id>/blocks/<n>`, `GET …/documents/<id>/pages/<n>.png`
  (pypdfium2, one thread at a time), `GET …/documents/<id>/tables/<n>.xlsx`; the document detail adds `reader`,
  `new_reader`, `reading`, `page_images`, `tables`, `paragraphs`, and the list `reading_quality` and
  `reading_warnings` (docs/API.md).
- **Versions on results**: `app_version` in `results`, `runs`, `labels`, `theme_runs`, `hypotheses` and
  `documents`, and `documents.reader` (`store._migrate` gives documents read before 0.15 reader 1). Labels, runs and
  theme runs are written by column name (`profile._INSERT_LABEL`): the positional `INSERT … VALUES` broke as soon as a
  table gained a column. `sync._HOW` keeps `app_version` out of every fingerprint (0.14 cannot: going back from a
  0.15 candidate to 0.14 on a shared project gives sync clashes; docs/DEVELOPING.md). `runs.made_with()`,
  `runs.version_label()`, `runs.RECORDED_SINCE`.
- **Release candidates.** `update.version_tuple()` orders `0.15.0rc1` after every earlier release and before
  `0.15.0`; `tools/release.py` takes `v0.15.0rc1` tags and changelog entries headed 0.15.0rc1 (`release.py prerelease`),
  and a candidate's notes give install lines with its own files; `release.yml` drafts a candidate as a pre-release.
  `update.semver` gives the plugin a candidate's number as semantic versioning. The update channel:
  `settings.update_channel`, `update.highest_release`, `update.is_candidate`; `GET /api/technical-details`.
- **Withdrawn numbers.** 0.15.0 left `update.WITHDRAWN` (now 0.15.1); a running copy of a withdrawn number counts as
  older only while this version is below it (`launcher.is_older`).
- **CI on three systems.** `tests.yml` runs on Linux (Python 3.10 and 3.13), macOS and Windows on every push and pull
  request (macOS and Windows advisory for now, see *Not yet done*), in UTF-8 mode, with the pdfminer extra and a
  `ruff` check for syntax errors and undefined names; tests of programs that exist only on macOS and Linux skip on
  Windows, and the tests that start the app as its icon does wait up to a minute for it. `release.yml` installs the pdfminer extra too, and makes
  `validation-report.md`. `docs/DEVELOPING.md` has *Rolling back a release* and *Changes that alter results*.
- **The new reader in figures** (`enlens measure`). On six PDFs of known text: words that belong 99.9% (reader 1:
  85%), words of the body kept and in order 99.9% (98.9%), running heads, page numbers, author details, table cells and
  footnotes left in the text that searches and the AI read: none (4.3 per document). On ten open-access papers (arXiv,
  their LaTeX source as an approximate true text): words kept 97.8% (97.6%), words run together 6 per paper (14),
  broken apart 10 (35), order 94.9% (96.1%; a little worse on papers with wide figures and tables).
- `pdfmake.py`, a small PDF writer for documents of known text; `tools/dev_server.py --reading` makes a project of
  them, one read by reader 1 with a check on it.

New tests: `tests/test_0_15_0_reader.py` (text repair; the known texts read whole, in order and without boilerplate;
two columns; a page that repeats another is not running heads; tables; passages never mix read and left-out text;
reading is the same twice; without pdfminer; paragraph numbering; what the project stores; a person's choice holds
when the document is stored again; the reading view, Restore and Leave out, a table for Excel, a picture of a page, a
document read before 0.15; moving a document from the app, refused while a job runs; removing a document removes
its records under old passage ids). `tests/test_0_15_0_read_with_new_reader.py` (a check keeps its excerpt and its
quote lands on the same words; judgements, labels and their reviews move; theme runs keep one-to-one members or go
out of date; waiting tasks are asked again and answered ones never collide with new passage ids; no row names an old
passage id with a new meaning; what cannot be placed is reported and points nowhere; the preview writes nothing; a
move is all or nothing; which judgements count is the same before and after, also for a check answered through the
queue; refusals; block choices applied again). `tests/test_0_15_0_measure.py` (the known-text PDFs are the same every
time; the figures on hand-made cases; quotes of a project counted on a copy that is never changed; the report and
`--json`; reader 2 at least as good as reader 1). `tests/test_0_15_0_testing_and_updates.py` (the update channel,
candidates found and drafts skipped, the technical details hold nothing private, the issue forms and
`SECURITY.md`). `tests/test_0_15_0_release_candidates.py`, `tests/test_0_15_0_versions_on_results.py` (the
groundwork). Tests of reader 1's own layout and of theme edits on a made-up corpus pin reader 1; a citation test now
expects reader 2's paragraph passages.

**Not yet done:**
- The roadmap planned a release candidate (0.15.0rc1) in use for a week before 0.15.0; 0.15.0 is released directly,
  so its first patches refine what use shows.
- The new reader was measured on six made-up PDFs and ten machine-learning papers, not yet on a large corpus of
  reports from other fields (`enlens measure --folder`, or `--ws` on a real project). A layout it does not know
  (three columns, a table or figure across two columns, text in boxes) can still come out out of order.
- *Read with the new reader* was tried in tests and on the dev server's documents, not on a real project with checks
  made by Claude Code.
- In a shared project, a colleague whose copy still has a document's older reading brings it in as a second copy at
  the next sync (the document remembers its older text's fingerprint for a later fix).
- After a move, an old passage rarely maps one to one onto a new one in a PDF (the new reader's passages are
  paragraphs): sets of themes that include it are mostly marked out of date, and the AI's codes for it are kept as
  records, so a new AI pass reads its passages again. An excerpt that finds no place still counts in its check's
  answer, as the check read it.
- Tables are found by the line positions pdfminer gives; tables without clear gaps between their columns, and tables
  in scanned pages, are not found. GROBID and Docling are not used.
- Restore and Leave out do not renumber paragraphs; a paragraph restored by hand is cited as part of the one before it.
- The tests had never run on Windows or macOS before; their first runs (on this release's commit) fail there: on
  Windows about a dozen tests fail and the run stops part way; on macOS one test (the app restarting itself in place
  after an update). Those two jobs are advisory (shown, not failing the run) until a 0.15.x patch makes the suite pass
  on them. Linux, on Python 3.10 and 3.13, passes, and the one-line install works on all three systems.

### Coming in 0.16

Working with the text, and the AI mix: notes and highlights, a research log and history, better concepts, retracted
papers flagged, export to NVivo and ATLAS.ti, and, last, a mix of a local model and Claude per kind of task (which
**can change results**, and is announced here one minor release ahead).

## 0.14.6 (November 2026): Claude Code works in a box of its own

Claude Code started by ENLENS needs nothing from your computer but the passages in its tasks. It now gets nothing
else: no tool that can open your files, and nothing from your own Claude Code set-up. Nothing changes in the
installation.

### Privacy

- **Claude Code works in a box of its own.** A run started with *Start Claude Code* now has only one built-in tool,
  the one that starts the helpers (`--tools Agent`): no tool that reads, writes or searches files, runs commands or
  browses exists in it at all; the passages reach it through the ENLENS connector. Before, those tools were denied one
  by one by name, a list that misses whatever tools a later Claude Code adds. Three of its names no longer exist in
  Claude Code. The run also no longer takes anything from your own Claude Code (`--restricted`): not your
  settings or hooks, not your `CLAUDE.md` instructions (which were read into every run and sent with it), not your
  other plugins and their connectors, not the connectors of your claude.ai account. It loads only ENLENS's plugin, as
  ENLENS wrote it (`--plugin-dir`). Nothing changes in the installation: these are options of Claude Code itself.
  ENLENS reads `claude --help` and uses them only when this Claude Code knows them; an older one runs as before.
  Can change results slightly: the helpers no longer receive your own Claude Code instructions, only ENLENS's.
- **The sign-in window keeps Claude Code out of your files.** *Set up Claude* opened Claude Code in your home folder
  for the one-time sign-in. Claude Code may read any file inside the folder it starts in without asking, so anything
  typed into that window after signing in could have had Claude read your documents. The window now starts Claude
  Code in an empty folder of ENLENS's own (`claude-runs/sign-in` in the data folder, emptied each time) without the
  tools for reading and writing files, running commands and browsing. When no window can be opened, the line the
  page shows goes to that folder first. Where Claude Code is installed (`~/.local/bin`) never decided what it can
  read, so the installer is unchanged; its confirmation now says so. Cannot change results.

### For developers

- `claude_setup.known_options()` reads the options of `claude --help` (once per program file); `box_args()` gives
  `--tools Agent`, plus `--restricted --plugin-dir <plugin folder>` for a run when the plugin is written, or the old
  `--disallowedTools` list for a Claude Code that knows neither. `run_args()` takes `options`; `start_run()` adds
  `BOX_ENV` (`ENABLE_CLAUDEAI_MCP_SERVERS=false`). `--strict-mcp-config` was tried and left out: it also drops the
  plugin's own connector.
- `sign_in_folder()` and `sign_in_line()`; `_sign_in_script()` takes the folder and the options;
  `open_sign_in()` returns that folder's line as `command` and the folder.
- `tests/fake_claude_cli.py` answers `--help` (`FAKE_CLAUDE_OPTIONS` plays an older Claude Code).

New tests: `tests/test_0_14_6_claude_code_box.py`: the options are read from Claude Code's help once per program
file; a run gets `--tools Agent --restricted --plugin-dir` and `ENABLE_CLAUDEAI_MCP_SERVERS=false`, an older Claude
Code the old list, and `--restricted` only when the plugin is written; the sign-in script, run with `/bin/sh`, starts
the program in the empty folder with the box's options (and the old list for an older Claude Code); the Windows
script goes to the folder first, quoted for PowerShell; the line to type; the sign-in route; the stand-in signs in
from the boxed window; the install confirmation's text.

**Tried with the real Claude Code (2.1.319) on a Mac, outside the tests:** in the box, a `CLAUDE.md` in a parent
folder and the user's own `~/.claude/CLAUDE.md` were not read, where the old command read both; the run's tools were
`Agent` and the ENLENS connector's alone (the old command also had the user's other plugin, agents and claude.ai
connectors); a helper asked to read a file found no Read tool; a connector tool the run was not allowed
(`add_sources`) was refused; the command `run_args()` builds ran `/enlens-run` and reached the connector; and the
labeller helper reached its three queue tools (against a scratch data folder).

**Not yet done:**
- The sign-in window was not tried with a real sign-in: the script was run with stand-ins, and `--tools` was checked
  in `claude --help` to be an option of every session, not only of `-p`. The window does not use `--restricted`,
  which was not tried with a real sign-in.
- No real run answered a real queue in the box: the pieces were tried one by one (above).
- `--restricted` ignores the person's Claude Code settings, so a proxy or an `apiKeyHelper` set only there no longer
  reaches the runs. ENLENS is used on a Claude plan; a person who needs one there would see the run fail.
- Windows was not tried: the sign-in script for PowerShell is checked as text.
- A box from the operating system (a sandbox around the whole program) was left out: on macOS it needs a profile
  that each Claude Code update can break, on Linux an extra program to install, and Windows has nothing simple.

## 0.14.5 (November 2026): install by double-clicking a file

**Install without Terminal or PowerShell.** Every release now also has the install as a file to download and
double-click, beside the install line, which stays as it was. Each file does what the line does (gets uv, downloads
the ENLENS package and checks it, installs it, makes the icon and opens ENLENS) in a window of its own:

- **Windows: `Install-ENLENS-Windows.cmd`.** Double-click it. The window waits for a key at the end, so you can read
  what happened. The file is not signed, so the browser may warn about it (keep it), and Windows may say it protected
  your PC (*More info*, then *Run anyway*). It is also the easy way to update on Windows, where ENLENS cannot replace
  itself while it runs: quit ENLENS, then double-click the newest copy. The app's update message on Windows now says
  so and gives the file's address.
- **macOS: `Install-ENLENS-macOS.zip`.** Open it and double-click *Install ENLENS.command*, which Terminal runs. It is
  in a zip because a browser drops the mark that lets a downloaded file run. macOS runs a downloaded program at once
  only if a registered Apple developer signed it, and this file is not signed. The first time, macOS says it could not
  verify it: click *Done*, open *System Settings → Privacy & Security*, click *Open Anyway* next to *Install
  ENLENS.command* and confirm with your password. The install line needs none of this, so on a Mac it stays the
  quicker way.
- Linux keeps the install line.

The release notes, the README and section 1 of the manual link both files, and `SHA256SUMS` lists them. The
installers' last line no longer says "run the same line again" (there may have been no line); it says ENLENS tells
you when there is a new version. Nothing here can change results.

### For developers

- `tools/release.py assets` builds both files: the Windows file is `install/Install-ENLENS-Windows.cmd` (new) with
  `install.ps1` below it, and the Mac file is `install.sh` in a zip that marks it as a file that may run. cmd runs the
  head up to its `exit /b`. The head has PowerShell read the whole file, in which the head is one `<# … #>` comment.
  So the file downloads no other script, and the release's Windows machine can try it before the release exists. The
  build stops if the head could end that comment early or if the file is not plain ASCII (cmd reads it in the
  console's code page). `install/install.ps1` is plain ASCII now; it had one `…` in a comment.
- `.github/workflows/release.yml` removes the install on its Windows and macOS machines and installs again with each
  file, the way a double-click runs it: `cmd /c` with no input on Windows; on macOS, unzipped with `ditto` (as
  Archive Utility does) and started directly.
- `installation.double_click_file()` gives the address of the latest release's file for a system.

**Tests:**
- `tests/test_0_14_5_double_click_install.py` (11 tests): the release has both files with their checksums; the Windows
  file is cmd, then `install.ps1` unchanged, with Windows line endings, and the cmd part never reaches PowerShell's
  code; a broken head stops the release; the zip holds `install.sh` marked as runnable; unzipped as a Mac does, it runs
  and installs (stand-ins for uv and curl); the release notes link both files of that release; the workflow tries
  both; on Windows, the update message names the file. Where PowerShell is installed (GitHub's Linux test machine has
  it), a test parses the Windows file with it and checks that the whole cmd part is one comment.

Changed tests: `tests/test_0100_setup_and_moving.py::test_release_check_notes_and_assets` (the release has the two
new files).

**Not yet done:**
- The Windows file has not been double-clicked on a real Windows computer. The release's Windows machine runs it as a
  double-click does, from a removed install, but not with SmartScreen or a browser in the way. Whether Microsoft
  Defender or a browser blocks the file outright will show only once someone downloads it.
- Gatekeeper's *Open Anyway* was not clicked through. On the Mac it was built on, the unzipped file was refused as
  expected ("no usable signature"), and started directly it installed ENLENS into a scratch home folder.
- A signed and notarised macOS installer (a `.pkg`) would open without the System Settings step. It needs an Apple
  Developer account.

## 0.14.4 (November 2026): fixes from a review of the whole app

**0.14.3 was tagged but not released:** its tests failed on the release's Linux machine. 0.14.4 is the same release
with that fixed, and everything below comes with it. The test had found a real defect: on Linux, ENLENS did not
recognise a Claude Code run it had started before a restart (`ps` cut the run's command line at 80 characters), so
the reopened app could not stop the run and would start a second one beside it. It now reads the whole command
line. A test of the optional pdfminer extra is now skipped where the extra is not installed. Nothing here can
change results.

A review of ENLENS by five independent reviewers, each taking one part of the app (checking, privacy and sharing, the
app's server and updates, exploring, and the pages themselves), found the defects below; most were reproduced with a
script before they were fixed, and each fix has a test. Several **can change results**: each says so.

### Privacy

**A local model's summary no longer reaches a Claude chat.** When your main AI was a model on this computer, it also
read documents marked *Only a local AI*, and the connector (`get_check`, `submit_grades`) showed its summary of a
check, and its "about another group" notes on excerpts, to Claude. They are now shown only when every part of the
check read nothing but text Claude may read now; otherwise they are left out and the connector says why. Claude's own
summaries are shown as before. **Can change what Claude is sent.**

**Letting Claude read a document asks first.** Changing a document from *No AI* or *Only a local AI* to *Claude may
read it* (or from *No AI* to *Only a local AI*) saved at once, with only a short message, although the next check
would send its passages to Anthropic. It now asks first and shows the document's note; *Cancel* puts the setting back.
Making a setting stricter stays instant.

**The project zip leaves out removed documents.** *Download as a zip* sent the whole uploads folder, so a document you
had removed (one added by mistake, say) went to your colleague with the zip. Only the files of the project's current
documents and its codebooks go in now. The zip's download link also no longer carries the app's access key in its
address (where it stayed in the browser's history and in the file's "Where from" details). **Can change exports.**

**Glossary terms stay home.** With an embedding server on another computer, terms found only in documents kept from
Claude were sent to it to find wordings of the same concept. Only terms found in documents Claude may read are sent
now. **Can change the "possibly the same" proposals.**

**A colleague's copy of a document follows your stricter setting.** After a sync clash, making a document *Only a
local AI* left your colleague's reading of the same file at *Claude may read it*. A copy now gets the stricter of its
own setting and its original's.

### Checking a hypothesis

**A check whose AI answers failed no longer says "No evidence found".** When the AI's answers for a search could not be
used (after three tries) and some of its excerpts came from *No AI* documents, the result said *No evidence found*,
with no error and no "did not finish" warning. It now says *The check did not work* and shows why. Nothing the AI or
the local model said in a search that failed counts in the answer, the counts, the map or the Excel file. Your own
judgements of its excerpts are kept: they count once another search of the check is answered (*Check again*); while
every search of a check has failed, the answer stays *The check did not work*. **Can change results.**

**Excerpts that wait for your judgement are not "not about it".** A check of documents marked *No AI* said *No
evidence found*, as if the excerpts had been read. It now says *Waiting for your judgement*, on the result, the Results
list, the map, in Excel and to the Claude connector, and each excerpt counts once you judge it. **Can change results.**

**Excel says who really judged each excerpt.** Rows for excerpts no AI read said "Judged by: the AI — Not about the
hypothesis". They now say "nobody yet" and why: kept for your judgement, waiting for your local model, or the AI's
answer could not be used; excerpts of a search that failed are marked *Not counted: the check did not work*. The *AI
model used* column lists every model whose answers the check used and what each did (the stronger model, the local
model for restricted documents, the model that actually answered in Claude Code). **Can change exports.**

**A stricter quote check.** A quote must now match whole words ("legal" is no longer found inside "illegal", and "now
here" no longer matches "nowhere"), may not begin or end inside a number ("rose by 2" is not a quote of "rose by
2,500"), and a judgement's quote needs at least three words or 15 characters. The AI is told so (prompts `check-v5`,
`verify-v2`, `verify-set-v2`). Your own selections are widened to whole words. Results already stored do not change:
on the pilot and three real projects, 7 of 8,653 earlier quotes would now be sent back, none of them a judgement's.
**Can change the results of new checks.**

**A local model's runaway answer no longer stops everything.** An answer cut off at the length limit, or stuck writing
blank space, deleted the whole check (finished parts too) and stopped *Check several*. It is now one failed try: the
task is asked again with the problem listed, and the check goes on. A full context window, or a reasoning allowance
used up, is still said at once, since asking again cannot help.

**The stronger model gets its own three tries.** It could get only two, after which the result showed "stronger model
waiting" for good. A Claude Code helper can now fix a rejected stronger-model answer instead of being told its claim
had lapsed.

**Smaller fixes.**
- The evidence map agrees with the Results list: a document no longer "decides" an answer that is still waiting or
  that failed. The map is also faster.
- *How these results were made* records the prompt version the model was actually given.
- The manual now says what the code always did: a part that failed or waits for you gives no evidence, so the whole
  hypothesis is at most partly supported.

### Exploring the documents

**A phrase finds only the phrase.** The words *the*, *of*, *from* and the like in a quoted phrase were optional, and a
phrase starting with one was counted twice: "the economy" also counted every "economy", and "imports of
electrolysers" also found "imports from electrolysers". The counts per document, the exports and *Words that often
appear nearby* were off. A phrase's own small words are now required where you wrote them. Words typed next to a
quoted phrase must now also be in the passage (they were ignored), and with a document or code chosen, *Words that
often appear nearby* compares with that part of the project rather than all of it. **Can change results.**

**Highlights land where their words stand.** In a highlighted copy, a highlight went to the first place its words
occurred on the page, so every mention of a concept on a page sat on the first one, and a mention such as "it" or
"we" was never highlighted. Each highlight is now placed at its own position, and short mentions are matched as whole
words. **Can change the highlighted copies.**

**The bibliography no longer renames a document after a work it cites.** A document's DOI was guessed as the most
frequent DOI on its first pages, possibly one it only cites, and the document was then linked to that work as *Same
DOI* and renamed after it. A DOI now links on its own only when it is in the file name or on the title page; otherwise
the pair waits under *Please confirm*. In a short document the reference list is no longer read as part of its title
page, so the works it cites stay in *To find*. A decision or *Confirm all* now takes a fraction of a second (it took
about 16 seconds in a library of 1,000 works and 200 documents), and matching is about four times faster. BibTeX web
addresses keep their `~` and `--`, `@string` names (such as journals) are filled in, and only web addresses become
links. **Can change results.**

**Theme edits follow their themes.** Renames, merges, moved passages and removed themes were kept by theme number: after
you added documents and found the themes again, your name "Water" could land on the songbirds theme, and in a small
project edits vanished once it grew. Edits now follow their themes by the passages they share; an edit whose theme is
gone is left behind. A double-clicked *Find the themes* no longer fails. **Can change results.**

**A code you agreed with stays.** A keyword label you accepted or changed was dropped once the AI had read the
passage, although your labels always count. It now stays. **Can change results.**

**Codebooks from European Excel.** A codebook CSV saved with semicolons (Excel in Hungarian and other European
settings) was refused, and one saved in a Windows code page lost its accented letters. Both are read now, and a file in
a codebooks folder that cannot be read is listed with the reason instead of being skipped silently.

**SDG pack: references of different years are told apart.** References without a DOI were identified by their first 48
letters, so *Hydrogen Insights 2021* and *2022* became one reference. **Can change results.**

### Working together

**Sharing fixes.** A colleague's reading of a file that you had removed came back with every file from them; it now
stays removed. A result still running in your copy (waiting for Claude Code, say) was replaced by your colleague's
version and its work lost; it is now kept and the report says it is running here. Colleagues on different ENLENS
versions got a sync clash on every result; they no longer do, and work exchanged with 0.14.0–0.14.2 is still
recognised. A colleague's file can no longer add or replace a judgement or review in your name: only take one back,
as the manual says. **Can change what comes in.**

**A comment no longer hides a colleague's judgement.** In a shared project, adding only a comment to an excerpt made
it fall back to the AI's judgement instead of your colleague's, and editing your comment afterwards (or its *Undo*)
could save your colleague's verdict as yours. *Judgements you reviewed / changed*, *to review* and the Excel counts now
count only your own judgements. **Can change results.**

### Adding documents

**One bad file no longer stops the whole add.** A password-protected or damaged zip, PDF or Word file stopped the whole
add, with nothing added. It is now listed with the reason (for example *password-protected: save a copy without the
password*) and the other files are added.

**Text in other code pages is read as written.** Text and web pages saved in Windows-1250 or -1252 (a Hungarian
Notepad file, an old web page) lost every accented letter, were marked unreadable and could not be searched. ENLENS
now reads the file's byte-order mark, then UTF-8, then the page's declared encoding, then the Windows code page that
fits. Prose in Hungarian, Italian, Polish, Czech, Slovak, Romanian, Croatian, Finnish and the Nordic languages is no
longer marked unreadable. **Newly added documents only; can change results.**

**Text recognition.** *Stop* now stops the text recognition of a long scan (it waited for every page), and scanned
pages of PDFs read with the fallback reader are now recognised (an extra empty page turned recognition off).

**Files picked while documents are being added are kept.** They were dropped without a word when the first run ended
(or added unannounced). *Add* now stays off during a run, and new picks wait for the next one.

### The app

**Notes typed on a waiting result are kept.** While a check waited for Claude Code, the page rebuilt itself every five
seconds, notes box included, so what you typed was lost. The page now waits while you type, and the note is saved when
you click away or leave.

**When ENLENS stops, the page says so.** The Overview said the project had no documents, and other pages went quietly
empty. A banner now says ENLENS has stopped answering and offers to reload, and the pages show the failure.

**More fixes on the pages.**
- The documents table fits the window: *Open* and *Remove* were out of sight at most desktop widths.
- The answer card says when excerpts from documents no AI may read wait for your judgement, and says in words (not
  only colour) where a colleague judged differently from you.
- The panel of work waiting for Claude Code scrolls into view.
- A result opened after another window switched project offers to switch to its project.
- *Check several* marks and skips lines too short to check, numbers failures correctly and no longer shows a waiting
  spinner when it is done.
- The *Let the auditor use Fable* switch saves when you change it, and unsaved settings are marked.
- Search, Profile and Concepts say *Add documents first* in an empty project.
- *Quick look* accepts the Word files its file picker offers.
- "No stronger model is set" now says why: already on the strongest model of your plan, routing off, or one local model.
- Smaller fixes:
  - *Skip to content* works;
  - the Profile grid's cells and help notes with a button work from the keyboard;
  - the phone menu keeps focus;
  - faint labels are easier to read;
  - Search's per-document buttons have a label;
  - Profile explains its two counts;
  - the bring-in dialog stays open until the merge is done;
  - the first-run screen fits a narrow window.

**One Claude Code run per project, stopped on Quit.** Pressing *Start Claude Code* twice, or in two windows, could
start two runs on your plan, and *Stop* reached only the last. There is now one run per project. *Quit ENLENS* and
*Update and restart* left a run going on your plan, which the reopened app could neither see nor stop; they now stop
it first, and an app opened while a run is still going shows it and can stop it.

### Installing and updating

**The Claude Code plugin follows the update.** Updating a one-line install (the app's *Update* button, `enlens update`
or the install line again) left the plugin, and so Claude Code's instructions for ENLENS's tasks, at the old version.
ENLENS now notices, writes it again and has Claude Code take the new copy (`claude plugin marketplace update`,
`claude plugin update`).

**Other fixes.**
- A git copy whose new requirements failed to install (offline, say) is finished by the next update; before, the next
  update said "up to date".
- A copy still running after an update on disk keeps serving the page it started with, instead of the new page
  against its old code.
- The look for a new version can no longer hang on a password prompt.
- On Windows, the Claude Code sign-in and the icon's fallback command work when the user name has an accent (Kovács).

### For developers

- `.github/workflows/tests.yml` runs the tests on every push and pull request to `main` (they ran only on a release
  tag).
- `tools/dev_server.py` never finds the real Claude Code any more: `--claude-code` and `--claude-code-paused` used the
  `claude` on the PATH, read the signed-in account, and *Start Claude Code* would have started a real run.

**Tests:**
- `tests/test_0_14_3_check_status.py` (34 tests)
- `tests/test_0_14_3_privacy_and_sync.py` (20)
- `tests/test_0_14_3_explore.py` (18)
- `tests/test_0_14_3_pages.py` (17)
- `tests/test_0_14_3_setup_and_update.py` (21)
- `tests/test_0_14_4_runs_on_linux.py` (2): a run with a command line longer than 80 characters is recognised;
  another program with that process number is not

Changed tests: `tests/test_0120_results_page.py` (the answer card's caution is built in two parts); `tests/test_0110_upgrade.py::test_the_headless_run_is_closed` (each project's run has its own folder); `tests/test_text_and_taxonomy.py::test_quote_tolerates_pdf_spacing_but_not_paraphrase` (it asserted that "well placed" matches "wellplaced", the word-joining defect); `tests/test_hypotheses.py` (a quote that cut a word; the new prompt version) and `tests/test_0_13_6_task_kinds.py` (the new prompt versions). `tests/fake_claude_cli.py` answers the two plugin update commands.

**Not yet done:**
- On a computer shared by several users, any of them can still read the app's access key from its first page. A fix
  needs another way to hand the key to the browser.
- Not tried on Windows: renaming a project being imported, long paths, stopping a run with `taskkill`, and the PowerShell
  and `cmd` code pages. The written bytes and the logic were checked.
- Not run for real:
  - the Claude Code plugin refresh (checked against the real `claude plugin` help, run with a stand-in);
  - Tesseract on a long scan;
  - real AES-encrypted zips;
  - a real remote embedding server.
- A copy still running after an update can still load new Python modules it had not used yet.
- The new test workflow runs on Linux and Python 3.12 only; Windows, macOS and Python 3.10–3.11 are not in it yet.
- The Profile grid's code names still show only on hover at phone width.
- *Settings* and *Projects* show only the banner when ENLENS has stopped.
- A single short line of Hungarian saved in Windows-1250 can still be read as Windows-1252 (õ for ő); a few
  sentences are read correctly.
- When you have made no judgement of an excerpt and a colleague's judgement with a comment is in force, the
  page shows their comment as *Your comment* (older than this release).

## 0.14.2 (November 2026): the theme is a small icon beside Settings

**The theme is a small icon beside Settings.** The *Theme: system* button at the foot of the sidebar took a row of its
own; it is now an icon at the end of the *Settings* row: a screen (follows your computer), a sun (light) or a moon
(dark). A click goes on to the next one, as before, and the tooltip says which is in use and what a click does. The
choice is kept as before. On a short window the sidebar's foot needs one row less. Nothing here can change results.

The sidebar foot's style rules moved from the 0.10.1 stylesheet into the shared `app.css`.

**Tests:** `tests/test_0_14_2_theme_icon.py` (3 tests): Settings and the theme icon share one row, with *Update* and
*Quit* below it; the icon has no visible label but a name for screen readers and a tooltip, and keeps the stored
choice; the row's CSS uses only the colour tokens.

## 0.14.1 (November 2026): the one-line install works on a Mac again

**The one-line install stopped after its first step on most Macs** (since 0.10.0). In a Terminal that uses a UTF-8
language setting (the usual one, such as en_US.UTF-8 or hu_HU.UTF-8), it ended with "line 65: VERSION…: unbound
variable" before downloading anything; only `curl ... | LC_ALL=C sh` got through. macOS's `sh` took the "…" printed
after the version number for part of a name. The install script now uses plain ASCII only. Linux and Windows were not
affected. Nothing changes for an ENLENS that is already installed (`enlens update` does not use this script), and
nothing here can change results.

**A failed install now says it failed.** After that error, macOS's `sh` still ended with exit status 0 (success): it
runs the script's clean-up step with the status already reset. The script now ends as a failure whenever it stops before
its last line, removes its temporary folder either way, and stops at once on Ctrl-C. Found while testing the fix.

**Why no test saw it.** Linux's `sh` reads the script as intended, the release's tests run on Linux, and the release's
macOS install job installs the package it has just built, which skips the download step where the script stopped.

**Tests:** `tests/test_0_14_1_mac_install.py` (6 tests): `install.sh` is plain ASCII; the install line, piped into `sh`
as people run it, downloads, checks and installs in an en_US.UTF-8 and a hu_HU.UTF-8 language setting and leaves no
temporary folder; an unbound variable, a failed command or `fail` part-way ends with a failure status, installs nothing
and leaves no temporary folder (stand-ins for uv and curl). All six fail on 0.14.0's script on a Mac. On Linux only the
ASCII test can catch the first defect. `tests/test_0_14_0_shared_projects.py`: the withdrawn-number test checks the
running version instead of requiring 0.14.0.

**Not yet done:** the fixed script was tried for real on a Mac in an en_US.UTF-8 setting, in scratch home folders with
the real uv: with the 0.14.1 package built here, and through the download step with the published 0.14.0 package (where
0.14.0's own script stops at line 65). The 0.14.1 package can only be downloaded once this release is published: then
run the install line once on a Mac in a normal Terminal window.

## 0.14.0 (November 2026): work on a project together

Researchers asked to work on one project with a colleague, each on their own computer and their own Claude plan.
Until now a project zip could only become a new project, so two people's work drifted apart as soon as both went on.

**Each of you keeps a copy, and you exchange your work as a file.** *Download as a zip* (as before) is the file you
send. Your colleague makes their copy once with *Import a project (.zip)*; from then on each of you chooses *Bring in
a colleague's work* on the same project and picks the other's newest file. There is no server and no account: the
file goes where you send it, and bringing it in sends nothing anywhere. A short report says what came in. A file of
another project (or from an ENLENS before 0.14, which cannot say) is brought in only after you confirm. A file
brought in twice changes nothing, and two people sending files back and forth end up with the same project.

**How the copies come together.**
- What is new comes in: documents with their original files, results, sets of themes, codebooks (also those kept for
  all projects), the AI's labels and reference chains, links between terms, the bibliography, and the SDG pack's and
  add-ons' rows.
- A result, set of themes or codebook that only one of you changed since you last exchanged it is brought up to
  date. ENLENS remembers each state that was sent or brought in, so it can tell a newer version from one you both
  changed.
- **Sync clash.** When you both changed it, your colleague's version comes in beside yours, marked *sync clash ·
  Anna's version* in the *Results* list and on the result (with a link to the other version), and on the *Projects*
  page. Nothing is replaced: each of you keeps your own version, with the other's beside it. When your colleague
  changes their version again, the copy you have of it is brought up to date (no third copy). To settle a clash,
  delete the version you do not want: the mark goes, a deleted copy does not come back unless they change it again,
  and when you kept their version, it goes on following theirs.
- **The same file, read into other text** (another ENLENS version, or text recognition on one computer and not the
  other): quotes are places in the text, so your colleague's reading comes in as a document of its own, marked *sync
  clash · Anna's reading*, and their results point at it.
- **Each person's judgements.** A judgement of an excerpt is kept under the name of who made it (*Your name*, on the
  *Projects* page). Yours count in your copy; where you have not judged an excerpt, the latest colleague's judgement
  counts and the card says *Anna's judgement*. Where others judged it too, the card says *Also judged: Anna
  contradicts*, marked where you differ. *Take back* removes only yours. The answer says *reviewed by you and Anna*.
  The *Projects* page says how often you and each colleague judged the same excerpts alike, with Cohen's kappa from
  10 excerpts on. *How often you agreed with the AI* counts only your own judgements, and the Excel download says
  who judged each excerpt.
- **Each person's reviews** of labels, links between terms and themes: yours count over a colleague's; *Clear* and
  *Undo* take back only your own.
- AI work you both did on the same document (labels of a codebook, reference chains) is not doubled: yours is kept.
- **Who may read a document with AI: the stricter setting wins**, with a line in the report. When your colleague's
  copy let Claude read a document you keep from Claude, the report says how much it read there.
- **What you removed stays removed**: a document, result or set of themes you removed does not come back. When your
  colleague removed one you still have, the report names it and leaves yours alone.
- A check still running in your colleague's copy comes with a later file.
- Before bringing work in, the project's database is copied to `backups/before-bringing-in.sqlite`.

**For developers.** New modules `sync.py` (`bring_in`, `before_sending`, `peek`, `summary`, `overview`, `copies_of`,
`NotThisProject`) and `people.py` (`me`, `my_name`, `record`, `refresh`, `adopt`, `others`, `agreement`,
`review_order`, `mine_sql`). New tables `people`, `judgements`, `sync_seen`, `sync_copies`, `sync_removed`,
`sync_log`; new columns `verifications.user_by`, `reviews.person_id`, `documents.text_fp`; `meta` `project_uid`
(`Workspace.project_uid()`), `Workspace.removed()`. `claimcheck.set_judgement` writes the person's judgement and
works out the one in force; removing a document, a check or a theme run notes it in `sync_removed`, and adding the
file again takes the note away. `bundle.export_project` stamps `bundle.json` with `project_uid`, `from` and
`sent_at`, and adds the home-folder codebooks the project uses. Settings `your_name` and `person_id`. Command line:
`enlens --ws <folder> bring-in <zip> [--anyway]`. API: `POST
/api/projects/<p>/bring-in` (409 with `not_this_project`, `?anyway=1`), `GET /api/projects/<p>/together`; `clash` on
rows of hypotheses, documents and theme runs, `clash` and `clash_copies` on a result, `judged_by` and `others` on each
excerpt; an `ApiError` can carry more fields (`extra`), and the page keeps them on its error (`e.data`). A feature
`together` in `features.js`, an icon `users`. `update.WITHDRAWN` no longer lists 0.14.0, now a release.

**A shorter README.** README rewritten as a short front door (install, update, what's new, how to cite, privacy); its
detail moved to docs/MANUAL.md and the new docs/DEVELOPING.md.

### Defects, tests, and what is not done

**Found in review and fixed before the release.** An independent review of the merge found eight defects in the first
version; each now has a test. A crafted file could make ENLENS copy any file of the computer into the project (and
so into the next file you send), or write outside the project: a document id is now never a path, and an original
file is copied only from the colleague's zip and only when it is the file the document was read from. Another reading
of a file you keep from AI came in as *Claude may read it*; it now gets your setting of that file. A judgement or
review you took back came back with a colleague's file; taking one back is now kept, and goes from their copies too.
After a sync clash, exchanging files back again replaced your own version with your colleague's and left yours as an
unmarked copy; now each keeps their own and the marks travel. A codebook both of you changed doubled your
colleague's labels when the same file was brought in twice. Excerpts of a copied check had ids the app could not
find again (a stronger model's reading would have added a second row). Another reading of a file showed its
original as *changed since it was added*. Starting over left theme runs that a colleague's file could bring back.
A second review of these fixes found four more, also fixed with a test each: a crafted file could still place a file
in the project folder through the fingerprint of a document's text (fingerprints are now always worked out here, and
a file can only go into the project's `originals`); keeping a colleague's version to settle a clash left it behind
their later changes and brought your deleted version back; a review taken back stayed where its label had another id
in your copy; a check that read a document one of you removed was *brought up to date* at every exchange.

**Tests:** `tests/test_0_14_0_shared_projects.py` (31 tests): the file says which project and who sent it; a
colleague's check and judgements come in under their name, yours win, taking yours back lets theirs count again, and
the agreement and the AI-agreement chart count the right judgements; a file brought in twice changes nothing; a check
changed on one side is brought up to date, both ways; a check both changed comes in as a sync-clash copy, once, and
two people exchanging files end up with the same two versions; the same file read into other text comes in as a
document of its own with the check pointing at it; the stricter AI setting wins with both warnings; removed
documents and checks do not come back, and a colleague's removal is reported; new documents come with their files
and step the corpus on; a file of another project only on purpose; judgements from before 0.14 are the sender's;
label reviews per person (*Clear* takes back only yours); the copy before the merge; the app's two routes, with the
409; the command line; Cohen's kappa; and one test for each defect found in review (a crafted file, another
reading of a file kept from AI, judgements and reviews taken back, each keeping their own version after a clash and a
copy brought up to date, a codebook both changed, excerpt ids made the app's way, the original of another reading,
starting over, a crafted text fingerprint, settling a clash by keeping theirs, a review taken back under another
label id, a check that read a removed document). `tests/test_0_13_6_version_numbers.py`: 0.14.0 is no longer a withdrawn number.
`tests/test_0120_results_page.py`: the answer says who reviewed it (*reviewed by you*, or *by you and Anna*).
`tests/test_0_13_7_local_model.py`: the 0.13.7 line it looks for is now in the changelog, not the README.

**Not yet done:** tested with two simulated people on one computer (two ENLENS folders) and in the browser with the
dev server; not yet between two real computers with real Claude Code. There is no button yet to keep one version of a
sync clash and remove the other in one go (open each and delete the one you do not want). The vectors of search by
meaning are not brought in: your computer makes them for the new documents. A project zip moved to a new computer as
a single project (not with *Move ENLENS to another computer*) makes you a new person there. A colleague's file is
trusted with what people decided: a crafted file could take back judgements or reviews made under your name in your
copy (nothing it holds can reach files outside the project, change who may read a document to a less strict setting,
or replace what you decided with its own). Bring in files only from the colleagues you work with.

## 0.13.11 (November 2026): the local model shows itself, and waits for room

Found in a user test. With Claude Code as the AI, a check whose most important document was marked *Only a local AI*
loaded a 7.6 GB local model on a 16 GB Mac that had 2.7 GB free. The computer all but froze for several minutes (and
was still 7.7 GB into swap afterwards), while the page said only *Waiting for Claude Code*.

**You see the local model at work.** While Claude Code reads its excerpts, the progress now says *Your local model
(qwen3.5:9b) is reading 3 excerpts from documents marked Only a local AI, on this computer*, with what the model is
doing (starting, thinking, writing) and its time, and Stop stops it. Until now it read unseen: the page went on
showing Claude Code's queue, and the job could even look *on hold*. The same line shows on the Claude API, and *Read
them now on this computer* gives way to it with Stop (the button only greyed out for minutes before). The note at the
end says what happened; when no local model could be used, it no longer says the excerpts *were read on this
computer*. A check whose only waiting excerpts are the local model's now says *Waiting for your local model* (on the
result, each part, the Results list and the map), no longer *Waiting for Claude Code* when Claude Code is done.

**Not started without room for it.** Before the local model for documents marked *Only a local AI* is loaded (on
Ollama), ENLENS compares what it needs (its size plus its working memory at the context length used) with the memory
this computer has free, counting the memory of other models Ollama would let go of. When it clearly cannot fit, it is
not started: *qwen3.5:9b was not started: it needs about 8.1 GB of memory, and this computer has about 2.7 GB free
now…*, with what to do (close programs, or choose a smaller local model). In a check, Claude's part finishes and those
excerpts wait, so the check ends instead of waiting for nothing; *Read them now* tries again, and when it is still
short, *Start it anyway* lets you decide. Taking the waiting checks out of the queue no longer removes such a check:
Claude's answers are kept. The check is a lower bound, so it only stops a model that clearly cannot fit. A local
model you chose as the main AI is not checked (you start it yourself, and see it load), nor is a model on LM Studio
or another OpenAI-compatible server, which has its own guard.

**Memory given back.** A local model that takes more than a third of this computer's memory is let go as soon as it
has read the restricted excerpts of a check (of a whole set, for *Check several*), instead of staying loaded for 15
minutes.

**For developers.** `llm.MemoryShort` (a `BackendError`), `llm.free_memory()`, `llm.total_memory()`,
`OllamaBackend.memory_guard` (on for the restricted-documents model, set in `home.make_restricted_backend`),
`memory_need`, `is_loaded`, `check_memory`. `access.Readers` takes `progress`, `should_stop` and `check_memory`, and
has `memory_short`, `read`, `used`, `stopped()` and `free_memory()`. `server.wire` also sets `local_progress` and
`local_should_stop` on the backend. `claimcheck.local_waiting`, `only_local_waits`, `run_local_parts(…, on_start)`,
and `check_hypothesis(…, readers)` (`check_batch` shares one). `Tracker.say`; a note with `{"keep": True}` stays
through a batch; a model report with `"who": "local"`. Jobs end with `error_kind: "memory"`. `POST
…/hypotheses/<id>/read-local` takes `{"force": true}`, and its job has a progress and the result as its `scope`.
Withdrawing checks (`POST …/queue/withdraw`, `enlens queue withdraw`) skips those where `only_local_waits`. A
result, each of its parts, a Results row and a map row carry `status_text` *Waiting for your local model*
(`claimcheck.WAITING_LOCAL`) when only the local model's excerpts wait (a Results row has `status_text` null
otherwise). `tools/dev_server.py --low-memory`.

### Defects, tests, and what is not done

**Defects fixed on the way.** Taking the waiting checks out of the queue (*Remove* in the queue panel, or `enlens
queue withdraw check`) removed a check whose local excerpts still waited, Claude's answers included. When the local
model could not be used, the progress said its excerpts *were read on this computer*; it now says why they wait for
your judgement. The steps of a check by queue were shown one poll late, so *Waiting for Claude Code to propose other
words* still showed while the local model read the excerpts; they are now brought up to date first. A test that did not set its own ENLENS folder read the researcher's real settings (on a Max plan,
two tests of 0.13.6 expected Haiku and got Opus); every test now has a folder of its own.

**Tests:** `tests/test_0_13_11_local_memory.py` (17 tests): the progress names the local model while it reads, on
Claude Code and on the Claude API; a check by queue with no room ends once Claude Code is done, its local excerpts
waiting (not handed to you), and *Read them now* refuses again until *Start it anyway*; Stop leaves them waiting; a
large model is let go after reading and a small one kept; a set of checks loads the local model once; withdrawing
waiting checks keeps a finished one; Ollama's memory check (refused before anything loads, the memory of other loaded
models counted as free, `:latest` names, nothing known: no refusal); the guard on for the restricted-documents model
only; memory figures on this computer; a job refused for memory says so in plain words; notes kept through a set;
*Waiting for your local model* on the result, its part, the Results list and the map. Checked in the app with the
dev server (`tools/dev_server.py --mixed --claude-code`, and `--low-memory`, new: 2.7 GB free and 8.1 GB needed) in
light and dark and at 390 px: the progress while the local model reads, the waiting excerpts, *Read them now* →
*Start it anyway* → the local model reading with Stop.

**Not yet done.** Tried with stand-in models only, and the memory figures on macOS. Loading a real model with too
little memory free was not repeated on purpose. A local model on LM Studio or another OpenAI-compatible server is
not checked for memory (LM Studio has its own guard).

## 0.13.10 (November 2026): how fast Claude Code works, and models that suit your Claude plan

Two additions for Claude Code: a speed beside every *Start Claude Code* (with the helpers of one run to choose, folded
away), and recommended models that follow your Claude plan by themselves.

### Faster or slower, and which helpers

**Faster or slower, beside every Start Claude Code.** Claude Code hands ENLENS's work to helpers, one per kind of
task, each on its own model. Until now it always ran two at once, unless you typed `/enlens-run … --parallel N`
yourself.
- **Speed: Slower · Normal · Faster** sits under every *Start Claude Code* (a check's progress, a result that waits,
  the sidebar's queue panel) and under *Settings → AI → Speed of Claude Code*: one, two or four helpers at once. The
  line beside it says what it does: Faster is done sooner but uses your plan's limits faster; Slower is easiest on
  them. The choice is kept, and the estimates follow it. *Claude Code is working on it* says how many helpers the run
  has.
- **Choose the helpers for this run**, folded away under the speed, lists each helper with work waiting: its model,
  what it would answer and how much waits. Set how many of each work at once (0: that work waits for a later run) and
  how many in all (1 to 8); *Use the speed again*, or picking a speed, undoes it. It holds for one run, and work that
  comes in during the run for a helper not listed (an unsure answer for the auditor, for example) gets one helper.
  When the sidebar shows it twice (the job that waits and the queue panel), a choice made in one shows in the other,
  and the queue panel waits (half a minute at most) while one of its lists is open.
- A typed `/enlens-run` without `--parallel` now goes at the speed chosen in the app, and takes `--helpers
  checker=2,labeller=1` too.

**How it works.** ENLENS now does the sums: `/enlens-run` passes its `kind`, `--parallel` and `--helpers` to the
connector's `queue_status`, and each group says how many helpers to start for it (`start`): one per group in the
queue's order, then more for the groups with more work, never more than a group has batches. The skill starts what
`start` says and asks again only when all its helpers have reported back, so a run never has more helpers at once
than chosen. Before, the model running `/enlens-run` shared the helpers out itself ("a large group can have two
helpers at once"), so four at once on one kind of task did not happen.

**For developers.** Settings' `claude_speed` (`slower` | `normal` | `faster`). `GET …/queue` adds `speed` (the
choice, the helpers at once per speed, the helpers with work waiting) and `start` on each group. `POST
…/queue/claude-code` takes `{"parallel", "helpers"}`; the run's object adds `parallel` and `helpers`. The connector's
`queue_status` takes `kind`, `parallel` and `helpers`. In `taskqueue`: `SPEEDS`, `run_plan`, `run_status`,
`plan_helpers`, `helper_rows`, `clean_helpers`, `clean_parallel`. `claude_setup.run_args(project, claude, plan)` and
`start_run(project, parallel, helpers)`. The stand-in Claude Code (`tests/fake_claude_code.py`,
`tests/fake_claude_cli.py`) follows `start`, `--parallel` and `--helpers`. `docs/API.md` and the manual's *Start
Claude Code* describe it.

### Models that suit your Claude plan

**The recommended model of each task now follows your plan, by itself.** ENLENS finds the plan Claude Code is signed
in with in the background (from `claude auth status`, when the app starts, when it looks at the queue and before a
run) and routes every task by it, also the work that already waits:
- **Free:** no Opus or Fable. Haiku for most tasks (search words, splitting a hypothesis, theme names, references, as
  well as labels and links), stepping up to Sonnet when unsure; judging excerpts, second opinions and the SDG pack's
  reference claims on Sonnet, with nothing above.
- **Pro** (and a plan not known yet): as before, Sonnet for most tasks and Opus sparingly (second opinions, the hard
  cases, the SDG pack's reference claims and checks).
- **Max, Team, Enterprise:** Opus for most tasks, checks included. Haiku and Sonnet only where many tasks come at once
  and speed matters: labels and links (Haiku), references and the SDG pack's extraction (Sonnet, stepping up to Opus).
  A check that starts on Opus has no stronger model unless *Let the auditor use Fable* is on.

Models you chose per task in *Settings → Technical → AI model per task* come first on every plan. That section now
says which plan the recommendations follow (*Your plan, as Claude Code says: Pro*), with a choice by hand for when
Claude Code names it wrongly or not at all. On a Free plan the auditor's name (*Get a second opinion*) and the Fable
switch say Sonnet. The Claude API and local models do not follow the plan.

**For developers.** Settings' `claude_plan` (`auto` | `free` | `pro` | `max`) and `claude_plan_detected` (written by
`claude_setup.note_plan`, not carried to another computer). `routing.plan_tier`, `tier_defaults`, `settings_tier`,
`Router.tier`; a task kind's `bulk` (label, link, resolve, extract; an add-on's kind can set it). `GET /api/routing`
adds `plan`, and each row's `recommended` names the model (the auditor resolved), with `recommended_role`.
`docs/MODEL_CHOICE.md` has the rules per plan.

### Defects, tests, and what is not done

**Defects fixed on the way.** A plan of helpers that asked for more at once than the helpers named add up to (`--parallel
8 --helpers checker=1`) said *8 helpers at once*: it now says what the run can really have. A decimal number of
helpers (2.5) was cut down without a word: it is refused.

**Tests:** `tests/test_0_13_10_helpers_per_run.py` (15 tests): the helpers shared out in the queue's order for each
speed, never more than a group has batches; named helpers start as many as named and the others wait (`not_this_run`);
the plan checked (unknown helpers, 0 to 4, at least one, whole numbers); a plan without numbers follows the speed of
Settings; the connector's `queue_status` with `kind`, `parallel` and `helpers`, also through MCP; the command the app
starts carries `--parallel` and `--helpers`; Start Claude Code at the chosen speed and with helpers chosen for the run
(the stand-in Claude Code answers only their work); the skill follows `start`; the page offers the speed and the fold.
`tests/test_08_queue.py` expects `start` on each group. `tests/test_0_13_10_plan_models.py` (10 tests): plan names
to tiers; Pro and a plan not known keep the table of 0.8; Free has no Opus or Fable anywhere and more Haiku; Max
favours Opus and keeps the fast models for the bulk, a check on Opus steps up only to Fable; models chosen by hand come
first; the Claude API and local models ignore the plan; the plan found in the background (and on start), kept while
signed out, beaten by a plan set by hand, not moved to another computer; waiting work follows a new plan;
`/api/routing`; the page.

**Not yet done.** Tried with the stand-in Claude Code only. Whether a real, signed-in Claude Code starts exactly
`start` helpers at once (and waits for all of them before asking again), and how much faster four helpers make a large
run on a Pro or Max plan, still needs a real run. The helpers' models are chosen per kind of task in Settings as
before; there is no model choice for one run. The plan is read from what a real Claude Code reports as
`subscriptionType` in `claude auth status` (as since 0.11, for the account line); only the stand-in's values were
tried (free, pro, max, team), so a real value spelt otherwise leaves the recommendations as for Pro until it is set
by hand. Claude Code may not run on a Free plan at all; the Free recommendations are there for when it does.

## 0.13.9 (November 2026): only the Zotero works you choose, and a new theme in place of one you remove

Two additions: the *Bibliography* page brings in just the Zotero works you choose (even a single one), and on
*Themes* you can remove a theme you do not need and let ENLENS find a new one in its place. (The theme work was
first written down for a 0.14.0; 0.14.0 stays withdrawn, so it comes out in 0.13.9.)

### Only the Zotero works you choose

Until now the *Bibliography* page brought in a whole Zotero collection or the whole library. A group library without
collections offered only *The whole library*, and there was no way to bring in one paper. 0.13.9 lets you choose the
works one by one.

**What is new.**
- **Choose the works one by one.** Under *Library* and *Collection*, tick *Choose the works one by one*: a list of the
  library's works appears (or of the collection chosen above, without its subcollections), by title, each with its
  authors, year and type. Search it by title, author or year: it is Zotero's own quick search, so it finds what the
  search box in Zotero finds. Ticked works stay ticked while you search or switch collections, and stand above the
  list (click one to leave it out). The button says what it will do: *Bring in 1 work*, *Bring in 3 works*. The first
  100 works are listed; past that, the page says to search. Changing the library starts the choice afresh, as a work
  belongs to one library. A choice is 1 to 500 works.
- **Keeping it up to date.** The summary says *From Zotero: My Library › 3 works you chose*. *Update from Zotero*
  reads those same works again (titles, authors, DOIs and files edited in Zotero follow). A chosen work you delete
  from Zotero goes, and a work added to Zotero does not come along. *Choose other works or a file* (in place of *Use
  another collection or file*) opens the choice with the works chosen last time already ticked, so adding one more is
  one tick away. As always, your confirmations are kept for every work that stays.
- The files Zotero keeps for chosen works (a PDF attached to a work, or a PDF stored on its own in the library) come
  along as for a collection: linked by checksum to a document you have, or offered under *Add these files to the
  project*.

**For developers.** `GET /api/zotero/works?library=&collection=&q=&limit=` lists the top-level works (no notes) by title,
with `more` past the limit (`bibliography.zotero_works`). `POST …/bibliography` takes `{"zotero": {"library",
"items": [keys]}}`; the bibliography's source keeps `items` (the keys Zotero still had), and `{"update": true}` reads
them again (`bibliography.pull_zotero(items=)`, 50 keys per request with `itemKey`). Zotero 10's local API also
returns the children of the works asked for with `itemKey`, and leaks child items into `/items/top` when filtered
with `itemType=-note`: only the works asked for count, and the list filters notes itself.
`bibliography.type_text()` names a work's type for both lists. `docs/API.md` and the manual's *The bibliography:
Zotero* describe it. The stand-in Zotero (`tests/fake_zotero.py`) answers `q`, `sort=title` and `itemKey` (with the
children, as Zotero 10 does).

**Tests:** `tests/test_0_13_9_chosen_works.py` (4 tests): the list of works (sorted by title, without notes or
attachments of works; searched by title, author or year; one collection without its subcollections; `more`; bad keys
refused); pulling
chosen works (in the order chosen, their PDF but not a publisher's page, children not taken for works, a deleted
work left out, none left an error, 0 or 501 works or a bad key refused); through the app (two works linked by file
and DOI, *Update from Zotero* reads the same works, one more work, a collection again, bad requests, Zotero closed);
the page's words and styles.

Checked in headless Chromium with `tools/dev_server.py --corpus social --zotero`: choosing by search, ticking across
searches, *Bring in 2 works*, the summary, and *Choose other works or a file* with the works ticked, in light and
dark and at 390 px, with no console errors. Then clicked through against a real Zotero 10.0.7, read-only: a group
library without collections (where only *The whole library* was on offer before), searched by author, two works
brought in and updated from Zotero; and pulled from it directly, a work with its PDF and a PDF stored on its own.

**Not yet done.** Not tried with a library of thousands of works (the list shows the first 100 and asks for a
search), nor with Zotero 7, whose local API answers `itemKey` without the children.

### Remove a theme, and find a new one in its place

**Remove a theme you do not need, and find a new one in its place.** A set of themes often has one or two that say
nothing about your question (running headers, reference lists, a topic outside your research). Now you can take them
out, and let ENLENS look for a theme it missed.
- **Remove…** on each theme (on the list and on its page) asks *Just remove it* or **Remove and find a new theme**.
  A removed theme's passages are left out of the themes, the grids and the Excel file; it waits under **Removed
  themes** at the foot of the list, crossed out, with **Bring it back**. Its page still opens, so a passage that
  matters can be moved into a theme you keep. The last theme shown, a theme merged into another, and merges or moves
  into a removed theme are refused.
- **A new theme in its place**, found on this computer without AI. Every theme shown is split in two
  inside itself (2-means, the set's seed); the half that fits its theme least well becomes a candidate, the one that
  draws most passages closer to it than to their own theme wins, and it is refined with every other theme fixed. It
  takes only passages the clustering placed (never one you moved), and never one closer to a theme you removed, so
  the removed theme does not come back under another name. The new theme is named by its key terms like the others;
  the themes it takes passages from keep their names (and new representatives where theirs moved). It is marked
  *new: found in place of “…”*, and its page says which themes its passages come from. *Find a new theme in its
  place* also sits beside each removed theme; once per removed theme (remove the new one to find another).
- *Let the AI name the other N themes* names a new theme without renaming the others. *Your changes* counts removed
  and new themes; they belong to that set of themes only (renames, merges and moves still apply again to a new set
  with the same settings).
- Excel: *Found in place of* on the themes, and a *Removed themes* sheet. The FlexiConc export leaves removed themes'
  passages out. The Overview counts the themes shown.
- `PUT …/themes/<run>/edit {what: "remove", theme_id, value: true|false}` and `POST …/themes/<run>/new {replaces}`
  (job `theme-new`); three new columns, added to a project when it opens: `themes.removed_at`, `themes.replaces`,
  `theme_members.found_in` (the theme a passage was in before a new theme took it).

**Tests.** `tests/test_0_13_9_remove_themes.py` (7 tests), on six generated topics in twelve documents: removing
and bringing back (left out of the list, the grids, the counts and the Excel themes; its page opens; a passage moved
out of it; merges and moves into it refused); the last theme and a merged one; a new theme by words (one topic, never
the removed one's, nothing of the removed theme, where its passages came from, representatives kept right, the same
result from the same set, once per removed theme, a second new theme in place of the first, renamed, named by the
AI); by meaning, on planted embeddings, a new theme that splits a mixed one; through the app (refusals, the job, the
export, bringing back); a project from before gains the columns; the page and its rules in `concepts-themes.css` (colour
tokens only). Checked in headless Chrome with `tools/dev_server.py` and the generated corpus: remove and find a new
theme from the list, the new theme's page, the removed theme's page, the removed themes in light and dark and at
390 px, bringing one back, with no console errors and no sideways scroll.

**Not yet done.** A removed theme's passages are not left out of search, the profile or checks: only out of the
themes. A new theme is not named by the AI by itself; press *Let the AI name the other themes*. When the passages
left fit their themes well (a small project, or themes of fewer than six passages), no new theme is found, and the
message says to find the themes again with more themes.

## 0.13.8 (November 2026): Check citations taken out again

After trying it, *Check citations* (0.13.7) does not fit ENLENS: ENLENS is for exploring your documents and checking
hypotheses against them, and checking a draft's citations is a task of its own. It continues as a separate project,
and 0.13.8 takes it out of ENLENS cleanly. Everything else 0.13.7 brought stays: a model on this computer without a
terminal, and the fix for add-ons below.

**What goes.**
- The *Check citations* page, its sidebar entry (between *Check several* and *Results*), its Overview card and its
  job in the sidebar. The *Check hypotheses* row of the Overview has its three cards again (the compact grid's rule is
  back in `v09.css`, as in 0.13.6).
- On the result page: the *In your text:* line, *Back to the citations* and the exception to the single-document
  caution, all only for checks of citations.
- For developers: `citations.py`, `views/citations.js` and its rules in `app.css`; the eight `/citations` endpoints
  (`docs/API.md`) and the job kind `citations`; the tables `cite_texts`, `citations` and `cite_refs` in the schema of
  new projects; `check_hypothesis(extra=)` and `queue_check(extra=)`; a check payload's `claim_context`, `cited` and
  `citing`, and the prompt's *THE CLAIM IN ITS TEXT* (the prompt is `check-v4` as before); `history(citations=)` and
  the filters that kept checks of citations out of Results, the evidence map and the downloads; `access.citing_level`
  and `access.text_floor`; `tools/dev_server.py --citations`; the manual's *Checking citations*;
  `tests/test_0_13_7_citations.py`. The code stays in the history (commit `50d4dfe`, tag `v0.13.7`).

**What stays.**
- **The fix for add-ons found while building it.** An add-on's floor (`access.register_floor`, 0.13.6) on a check's
  payload labelled the round as restricted, yet its excerpts were still routed by their documents' settings alone (to
  the main model, which refused them, or the queue never handed them out). A round still gives each excerpt the most
  restricted of its document's setting and the add-on's floor (`claimcheck._add_round`, now with `access.floor`
  directly), so it goes to the local model or to the person.
- **Your data.** Nothing in your projects is deleted. A project opened with 0.13.7 keeps the three tables, unused.
  Checks made by *Check citations* are ordinary checks now: they show under *Results*, in the evidence map, the
  downloads and the Overview's count; remove one with *Delete* on its result page. One thing to know: such a check of
  a draft marked *Only a local AI* or *No AI* no longer has the draft's setting to go by, so a Claude chat can list
  it through the connector and its unfinished tasks follow the documents' settings alone. Made one with 0.13.7?
  Delete it under *Results*.

**Tests:** `tests/test_0_13_8_citations_removed.py` (3 tests): an add-on's floor goes with every excerpt of a round
(local model, the person, or the main model for a note Claude may read; it fails without the fix); *Check citations*
is gone from the code, the page files, the schema, the prompt and the documentation, and the Overview's compact row
is as in 0.13.6; a project that used *Check citations* keeps its data and opens (its check under Results, opened,
counted and deleted like any other). `tests/test_0_13_6_page_extensions.py` expects the three cards of 0.13.6 again.

Checked in headless Chrome with `tools/dev_server.py`: the sidebar, the Overview and a result page, in light and dark
and at 390 px, with no console errors.

**Not yet done.** Nothing in 0.13.8 needs a real Claude Code or Zotero; the leftover data was tried with a project
made for the test, not with one that used *Check citations* for real.

## 0.13.7 (November 2026): check your citations against their sources, and a local model without a terminal

With the bibliography in place (0.13), ENLENS knows which work each of your documents is. 0.13.7 uses that to check the
citations in a text: a new page, **Check citations**, reads your draft (or a document of the project) for its
citations, takes the claim each one stands for with the sentences around it, and checks it against the cited work's
own document, and no other. A citation whose source says it is marked *Source accurate*; one whose source says only
part of it, says otherwise or does not say it gets a notice, with the excerpt that shows why. Every answer goes
through the quote check, opens on the result page where you can overrule it, and records how it was made. Finding
the citations uses no AI; the checks send what a check of a hypothesis sends, within the AI setting of your text and
of the source's document. And a model on this computer, the most private choice, no longer needs a terminal: ENLENS
notices Ollama when it starts and downloads a model with one button.

**Checking citations.**
- **A text to check**, three ways: paste your draft; choose its file (Word, PDF, text, Markdown, a saved web page),
  read on this computer and then deleted, so it never becomes one of the project's documents and never turns up as
  evidence in another check; or pick a document of the project. For a draft you say who may read it with AI, as for
  documents (*Claude may read it*, *Only a local AI*, *No AI*; the project's choice preselected, changeable later); a
  document keeps its own setting. The page asks for the bibliography first when the project has none.
- **What it finds**: author-year citations in brackets and in the sentence (*(Smith, 2020)*, *(Smith & Jones 2019;
  Lee et al., 2021a, p. 4)*, *(e.g., WHO, 2021)*, *Smith (2020) found that …*, *According to Lindqvist et al. (2025),
  …*, *Smith's (2020) survey shows that …*, *The World Health Organization [WHO] (2019) …*), and numbered ones (*[3]*,
  *[2, 4–5]*, *rose.[3]*) when the text ends with its numbered reference list (without it, the page says how many it
  could not read). The reference list is never read as citations, nor is *(Figure 3, 2020)*.
- **The claim and its context.** The claim of a citation in brackets is the words before it (from the sentence's
  start, or from the citation before it: *X rose (A), while Y fell (B)* gives *X rose* to A and *Y fell* to B); of a
  citation in the sentence, what follows it (*Smith (2020) found that X*: X; *WHO (2019) warned about X*: the whole
  statement). The claim is highlighted in its sentence. The sentences before it (up to 600 characters of the same
  paragraph) go to the AI as context, so it understands *it* and *this effect*; the prompt says the context is never
  to be graded or quoted, and the quote check would refuse a quote from it.
- **Which work.** By the first author's surname and the year: a second author decides between two works of one
  author in one year; *2020a* and *2020b* follow the order of their titles (as APA lists them); particles (*van der
  Berg* and *Berg*), accents (*Müller*, *Muller*), initials (*J. Smith*), organisations and their abbreviations (*WHO*)
  are matched; a word before the name (*In Sweden, Lindqvist (2025)*) is passed over. A work cited with another year is
  not taken but offered, since a wrong year is worth a look. A numbered entry is matched by its DOI, else its title
  with its first author. Citations not yet checked are matched again on every visit, so works and documents added to
  the bibliography later are used without adding the text again.
- **The answers.** *Check 12 citations* checks every citation that is ready, one check per cited work (three works
  in one citation: three checks), each against that work's document only, as *Check several* does (by Claude Code
  through the queue, or by the model of *Settings*; the job is in the sidebar and can be stopped). The page groups
  them: **To look at** (*Only partly supported by the source*, *Not found in the source*, *The source says
  otherwise*, *The source says both*, *Unsure*, *The check did not work* with *Check again*), each with the sentence,
  the cited work and the excerpt that shows the answer best, with its page; **Cannot be checked yet** (*Not in your
  bibliography*, with the works of your bibliography to choose from and *Not a citation*; *Which work is it?*; *Its
  source is not in the project*; *Its document waits for your confirmation*); **Source accurate**; and **Left out**
  (citations introduced by *but see* or *contra*, which are cited for another view, and those you marked; *Put it
  back*).
- **On the result page**, a citation's check says *In your text:* with its sentence, and that it was checked against
  the cited work only; *Back to the citations* leads to the citation. It does not warn that the answer rests on a
  single document, which it does on purpose. Your judgement of an excerpt changes the answer on the Citations page.
  The sidebar keeps *Check citations* lit.
- **Kept apart from your hypotheses**: checks of citations are not in *Results*, the evidence map, the Results
  downloads or the Overview's count of results. The Overview has a *Check citations* card (*4 citations checked*); its
  *Check hypotheses* row keeps its four cards on one line (the rule moved from `v09.css` to `app.css`).
- **Excel**: one row per cited work (#, page of your text, sentence, claim checked, citation, work, title, answer,
  quote from the source, its page, document).

**What leaves the computer.** A check of a citation sends the claim, its sentences and excerpts of the cited source.
A draft marked *Only a local AI* is read by the model on this computer only, also when Claude Code is your AI; one
marked *No AI* is judged by you (every excerpt waits for your judgement); a document keeps its own setting;
*local-only* turns *Claude may read it* into *Only a local AI*. Each excerpt goes to the reader allowed to read both
it and the claim. The AI is asked for search words only when the text may go to it. Every task about a claim is
labelled with the text's setting (and takes a new setting at once), and checks of a text Claude may not read are never
shown to a Claude chat through the connector.

**A model on this computer, without a terminal.** Switching to a privacy option has to be easy for anyone. A model on
this computer was not: the first screen said "This is the technical part… If that is not you, ask them" and listed
`ollama pull qwen3:8b` to type in a terminal, and Settings did the same.
- **Get Ollama, then one button.** With no model server running, *A model on this computer* (first screen and
  *Settings → AI*) shows three steps: get Ollama (free; *Open ollama.com*), open it, download a model here. The page
  looks again every three seconds while it is open and goes on by itself when Ollama starts. With Ollama running but
  no model, **Download qwen3:8b** (about 5 GB), with *Also nomic-embed-text* (about 0.3 GB) for search by meaning:
  a progress bar (*Downloading qwen3:8b (1 of 2)*, *2.1 GB of 5.2 GB*), *Stop* (Ollama keeps what it has and goes on
  from there next time), and a plain reason when it fails (no such model, not enough disk space, offline). Ollama
  fetches the model from ollama.com; none of the person's documents are sent, so it works with `--local-only` too.
- **Chosen when it is done.** On the first screen the downloaded model becomes the AI and is tested at once (*Working.
  The AI model answered.*, then *Next: your project*). The app makes the choice itself when the download ends, so
  closing the tab during a 5 GB download loses nothing; a choice the person made meanwhile stands. Coming back to the
  page during a download shows its progress again, and the sidebar lists it as *Downloading a model*.
- **The same download where a local model is missing:** *Local model for restricted documents* (Claude reads the
  rest; documents marked *Only a local AI* need a model on this computer) and *Settings → Documents → Search by
  meaning* (nomic-embed-text).
- **Fixed: "Use a local model" skipped the model step.** On the first screen it set the automatic choice, which
  counted as set up even with no model server running, so the person went straight on to the project and the first
  AI task failed. The automatic choice now counts as set up only when a model answers.
- Messages that sent people to a terminal (`ollama pull …` in a check's error, the model test, *Save and test*)
  point to the download in *Settings → AI* instead. The README, the manual (*Getting started*, *Settings*, *For whoever
  installs the app*) and `docs/API.md` say so.
- `POST /api/servers/pull` (a job of kind `model-pull`, one at a time, with `use`: `ai`, `restricted` or `embed`);
  `GET /api/servers` gains `suggested`; `llm.OllamaBackend.pull`, `llm.SUGGESTED_MODELS`, `llm.valid_model_name`,
  `llm.pull_error`. Only an Ollama that answers on this computer (or at the address in Settings) is asked.
- `tools/dev_server.py --ollama [empty|later|none]`: an Ollama with no model (its download takes 12 s), one that
  starts 15 s after the app, or none.

**Defects fixed on the way.**
- For developers: an add-on's floor (`access.register_floor`, 0.13.6) on a check's payload labelled the whole round
  as restricted, yet its excerpts were still routed to the main model by their documents' settings alone (refused, or
  never handed out by the queue). A round now gives each excerpt the most restricted of its document's setting and
  the text's (`access.text_floor`), so it goes to the local model or to the person.

**For developers.** `citations.py` (finding citations, their claims and context, matching with the bibliography,
the view, checking), tables `cite_texts`, `citations` and `cite_refs`, eight endpoints (`docs/API.md`, *Checking
citations*), the page `views/citations.js` and its rules in `app.css`. `check_hypothesis` and `queue_check` take
`extra` (kept with the check's options); a check's payload carries `claim_context`, `cited` and `citing` for a claim
from a citation (the prompt shows the context after the claim, as data, like a reader's note: the prompt version
stays `check-v4`). `claimcheck.history(citations=False)` leaves checks of citations out; `access.citing_level` and
`access.text_floor`. A removed document takes the texts read from it along. `tools/dev_server.py --citations`: the
remote-work demo with its Zotero library brought in and a draft to check; the stand-in models of the tests leave the
claim's context out of their reading, as a model is told to.

**How releases are made.** From 0.13.7 a release adds no stylesheet of its own: new rules go into the shared
stylesheets (`app.css`, or the stylesheet of the view it changes), and rules it changes in an older per-release sheet
move there, the sheet going once it is empty. The Update button's rules moved from `v0136.css` into `app.css` (the
sheet is gone), and the Overview's compact grid from `v09.css`. Test files are named `test_<X>_<Y>_<Z>_<topic>.py`;
the 0.13.6 files are renamed so (`test_0136_addons.py` became `test_0_13_6_addons.py`, and likewise its task kinds,
page extensions, update check and version numbers); older ones keep their names.

**Tests:** `tests/test_0_13_7_citations.py` (19 tests): finding citations in a draft (two in one sentence, *According
to*, *found that*, *but see*, a heading, *(Figure 3, 2020)*) and harder ones (several years, initials, *e.g.* with a
page, two works in one bracket, *However, Kim (2017)*, an organisation with its abbreviation, a possessive,
particles); numbered citations with and without their list; an author's reference list not read; matching works
(2020a/b, a second author, *et al.*, particles, accents, initials, organisations, abbreviations, a word before the
name, another year offered, DOI and title of a numbered entry); the state of each citation and a person's word on it;
a bibliography changed later; checking each work against its own document (the excerpts, the context in the prompt,
the answers, the best quote, kept out of the Results, nothing checked twice, a work chosen again); a person's
judgement changing the answer; removing a text; a draft for *Only a local AI* (nothing of it reaches the stand-in
Claude, the local model reads it, hidden from the connector, every task labelled), for *No AI* (no model reads it),
a project document keeping its own setting (and removed with it), local-only; by queue (the context in the queued
tasks; a local draft kept out of the queue, without search words from Claude); through the app (every endpoint, bad
requests, a choice of work, *Not a citation*, the setting and the name, checking by queue with the stand-in Claude
Code, the result page's sentence, the Overview, Excel, a file uploaded and deleted, a document without citations,
removing); in the app with a model that answers at once (and one citation again; a citation's own Excel and the
Results' Excel); the page files (the sidebar entry between *Check several* and *Results*, the route, the registry,
colour tokens only, every route in `docs/API.md`); and the result page's link back and the job's row, in Node.
Checked in headless Chrome with `tools/dev_server.py --citations`: the list and the form, a draft before, during and
after checking, a citation's result page and the Overview, in light and dark and at 390 px, with no console errors.

`tests/test_0_13_7_local_model.py` (14 tests): a download reports its progress and the model then answers; what went
  wrong, in plain words (no such model, no disk space, offline, Ollama not running); stopping; model names (a name
  that is not one is refused); the download from the app (the job, its progress for two models, the names Ollama
  lists, the model test afterwards); the choice made when the download is done (the AI, the restricted model with
  Claude Code, search by meaning), even with the page closed, and a choice made meanwhile that stands; one download at
  a time and *Stop*; a failed download; only an Ollama on this computer is asked; allowed with `--local-only`; the
  messages point to the app; the page files (no terminal on a working screen, the first screen's fix). The stand-in
  Ollama (`tests/fake_servers.py`) lists no model when asked to and downloads with progress. Checked in headless
  Chrome with the dev server (`--ollama empty|later|none`, with and without `--empty` and `--claude-code`): the
  steps, Ollama noticed after it starts, the download, its progress after leaving the page and coming back, the
  choice after closing the tab, the test and *Next*; light, dark and 390 px wide, no console errors. Against the
  real Ollama 0.40.14 on this Mac: the message for a model that does not exist, and the start of a download, stopped
  at once.

**Not yet done.** A whole model downloaded by a real Ollama from the app (the tests use the stand-in; the real one was
asked only for a model that does not exist and for the start of a download), and the download on Windows and Linux.
ENLENS cannot install Ollama itself: getting it is still one download from ollama.com. LM Studio and the other
servers get no download button (their own apps download models). Citations: not tried with a real Claude Code or a real Zotero 7 (only the stand-ins); how well real models
judge a claim with its context is untested beyond the stand-ins. Footnote citations (Chicago notes), superscript
numbers and citations in a Word file's footnotes are not read; a numbered citation needs its reference list in the
same text. The claim is cut from its sentence by rules: a claim that opens with *it* relies on the context, and there
is no way yet to edit a claim before checking it. A citation of several works checks each work on its own, not the
claim against them together. A text that changed is added again (remove the old one). The connector (a Claude chat)
has no tool for citations yet.

## 0.13.6 (November 2026): updates that announce themselves, and room for add-ons

The *Update* button now appears only when there is something to install, with a pop-up that says so, and *Settings*
can look for an update by hand. Underneath, apps built on ENLENS get room of their own: pages, jobs,
tables, rules about who may read their text and kinds of AI task, added in their own files instead of edits to
ENLENS's. Every answer still goes through the quote check, a person can overrule it, and nothing more leaves the
computer.

**Version numbers.** 0.14.0, 0.15.0 and 0.15.1 are withdrawn. They changed nothing for people using ENLENS (only what
an app built on it can add), so they did not call for new minor versions; their changes are part of 0.13.6, under
*Room for add-ons* below, and their commits keep their old titles. From now on a new feature, the overhaul of a whole
part of ENLENS or a large fix raises the minor number (0.X.0); other changes worth trying at once raise the last
number (0.X.y); small edge cases and background work wait for the next release.
- A computer that installed 0.14.0, 0.15.0 or 0.15.1 with the install line does not see 0.13.6 as newer: paste the
  install line once more. A git copy updates as usual.
- A copy of a withdrawn version that is still running counts as older (`update.WITHDRAWN`), so opening ENLENS from
  its icon quits it and starts 0.13.6, as after any update.

**Updates that announce themselves.**
- **The Update button shows only when there is an update.** ENLENS looks for a new version when the page opens,
  every two minutes after, and when you come back to a tab that was in the background. When it finds one, a pop-up
  in the corner says which version, with *Update and restart* and *Later*, and *Update to 0.13.7* appears at the
  bottom of the sidebar until you update. *Later* puts the pop-up away for that version. A look that fails (offline,
  a git copy edited by hand) stays quiet.
- **Check for updates** in *Settings → Technical → Updates*: look now, and read why a look failed. The version at the
  top right of every Settings tab opens it.
- **Light on GitHub.** For the one-line install, the app's look reads the newest version from GitHub's release page
  (where `…/releases/latest` redirects to), which GitHub's limit of 60 API requests an hour for each address does not
  count, so several computers in one office can look every two minutes; the API is asked only when the page does not
  say, and to install. The server keeps an answer for 100 seconds, so the open tabs share one look;
  `GET /api/update?fresh=1` looks again now. `enlens update --check` asks the API, as before.

**Room for add-ons** (docs/EXTENDING.md). Until now an app built on ENLENS had to edit ENLENS's own files to add a
page's API, a job, a table, a rule about who may read its text, a kind of AI task or a page: the route table, the job
lists, the database schema, the access checks, eight modules for a kind of task, the sidebar, `app.js`, the Overview
and the result page. Every one of those edits clashed with the next ENLENS release. Each now has an extension point,
so an add-on adds them in files of its own. ENLENS on its own is unchanged: every extension point is empty, and the
sidebar, the Overview, the job list and the result page look and work as in 0.13.5.

*The server.*
- **Routes.** An add-on module's `ROUTES` (method, pattern, handler) are tried after ENLENS's own, with the same
  token. A handler is a function `handler(h, *groups, q)` or the name of one of ENLENS's handlers. `DOWNLOADS` names
  the handlers a plain link may call with `?token=`.
- **Extra keys.** `state(app)` adds keys to `GET /api/state`, `overview(ws)` to a project's Overview. They never
  replace one of ENLENS's keys, and a hook that fails adds nothing (the page still opens).
- **A public interface for jobs.** `App.start_job`, `App.start_queued_job`, `App.follow_queued` and `App.wire` are
  the public names of `_job`, `_model_job`, `_follow_queued` and `_wire` (which keep working); `App.ws`,
  `App.backend` and `App.queue_mode` are documented as public. An add-on's job is listed in `/api/jobs` and the
  sidebar, can be stopped (its waiting tasks leave the queue), and is *not running* while its tasks wait for Claude
  Code with nothing answering them.

*The database.*
- **Tables and columns.** An add-on's `SCHEMA`, `MIGRATIONS` and `INDEXES` run in every project as it is opened,
  after ENLENS's own and in the same idempotent way (a column is added only when missing). Odd table or column names
  are refused.
- **Where a hypothesis comes from.** Hypotheses gain two columns, `origin` and `origin_id`, and
  `claimcheck.create_hypothesis` (the new public name of `new_hypothesis`, which keeps working) takes `origin=` and
  `origin_id=`, as do `check_hypothesis` and `queue_check`. *Check several* records `batch` and its batch id; a
  hypothesis typed by a person has none. Results and the history return both.

*Access.*
- `access.register_floor(fn)`: an add-on says how far a task's text may go because of what it knows about it (text
  the add-on manages, with an AI setting of its own). The task keeps the most restricted of that and its documents'
  settings: a floor can only restrict, never loosen, and one that fails counts as *No AI*.
- `access.register_hidden(fn)`: hypotheses the connector must not show; `list_checks` leaves them out and the other
  tools refuse to open them.
- Both feed the checks ENLENS already makes, so `local_only()` and the per-document settings still decide. ENLENS
  loads the add-ons before it labels a task, so a hook an add-on registers when it is imported always counts.

*One registry for the kinds of AI task.* A new kind of AI task touched eight modules: its schema (`schema.py`), its
prompt and prompt version (`prompts.py`), its store function (`tasks.py`), its models, step-up and Claude Code helper
(`routing.py`), its batch size, place in the queue and names (`taskqueue.py`), its name in *How these results were
made* (`runs.py`), its answer's token limit and offline answer (`llm.py`) and its size estimate (`home.py`). Each
kind is now described once, in `taskkinds.py`, and an add-on can register a kind of its own.
- **One definition per kind.** A `TaskKind` holds the name, prompt version and prompt builders; the answer's schema,
  where the quote check reads and the store function; the Claude models (first, steps up to), the local model, the
  helper, Settings' row; the batch size and place in the queue; the names (singular, plural, the queue's line, the
  run's name); the answer's token limit, the offline demo's answer and the size estimate.
- **The tables are built from it.** `routing.KINDS`, `ROWS`, `ROW_OF`, `CLAUDE_DEFAULTS`, `LOCAL_DEFAULTS`,
  `HELPERS`, `HELPER_MODEL`, `TO_AUDITOR`, `prompts.VERSIONS`, `tasks.KINDS`, `CORPUS_KINDS`, `HANDLERS`,
  `taskqueue.BATCH`, `ORDER`, `NOUN`, `SHORT`, `KIND_TITLE`, `llm.JUDGING`, `OUTPUT_CAP` and the run names are live
  views of the registry, so a kind registered later appears in all of them. Each equals its 0.13.5 value (a test
  writes the 0.13.5 values out). `routing.KINDS` and `tasks.KINDS` list the same kinds in another order (where order
  never mattered); `routing.certainty` reads which list of an answer carries confidences from the registry.
- **The quote check is required.** `taskkinds.register` refuses a kind without `quote_from` (or without a prompt,
  prompt version or store function), and a name ENLENS uses. ENLENS checks an add-on kind's answers against its
  schema and every quote against the text `quote_from` gives before the add-on's store function sees them. A quote
  not found says *quote not found in the passage* and how to fix it (copy it character for character, or quote a
  shorter piece), as ENLENS's own kinds say.
- **The guard and local-only hold.** An add-on's tasks are made, labelled, queued and refused like ENLENS's own.
- **Its own helper.** A kind may bring a Claude Code helper agent (`helper_file`, `helper_model`): the plugin ENLENS
  writes carries it, and the plugin check holds it to the queue's tools.

*The page.* Adding a page meant editing the route table, the sidebar in `index.html`, the job lists in `app.js`, the
Overview and the result page. Each has its extension point, read from one module, `registry.js`.
- **Page modules.** A fork fills in `static/extensions.js` (ENLENS ships `export default {};`, and releases never
  edit it); an add-on package puts `extensions.js` in its `STATIC` folder and `GET /api/state` lists it in
  `addon_pages`. The page loads them after the state arrives; one that fails is left out.
- **What a page module adds** (`applyExtensions` in `registry.js`, which never replaces one of ENLENS's entries):
  pages (after ENLENS's own routes), features (a sidebar entry with its AI mark after its section's entries, and an
  Overview card with its own state line), sections (a sidebar heading and an Overview section), job kinds (a job's
  icon, name and link in the sidebar; the link may be a function of the job, for apps with a page per item), welcome
  cards (first run), and origins (the result page's link back to where a hypothesis comes from).
- **Job kinds in one place.** `linkFor`, `kindIcon`, `kindText` and `withJob` moved from `app.js` into
  `JOB_KINDS` (`registry.js`). A job of a kind nobody names shows its own title (it showed its kind's code).
- **The Overview is built from `FEATURES` and `SECTIONS`.** Each section's line and card size moved into
  `SECTIONS`; *Read one document* is the Documents feature's Overview card, and Bibliography has none, as before.
- **The result page's back-link** comes from the registry: a check of several still says *part of a set*; a
  hypothesis an add-on made says where it comes from in the line under it, and links back to it above it.

**Tests.** The test files of the withdrawn versions are renamed after 0.13.6 (`test_0140_addons.py`,
`test_0150_task_kinds.py` and `test_0151_page_extensions.py` became `test_0136_addons.py`, `test_0136_task_kinds.py`
and `test_0136_page_extensions.py`), as is the stylesheet (`v0136.css`).
- `test_0136_update_check.py`: the kept answer, `?fresh=1`, a failed look, the release page, the shared state in Node,
  the page files; `test_0131_update_button.py` reads the look from `lib.js`, and `test_0101_settings_and_version.py`
  follows the version tag to *Updates*. Checked in headless Chrome with the dev server (`--update`, `--update none`),
  light and dark.
- `test_0136_addons.py` (17 tests): ENLENS alone adds nothing; the public names; with the stand-in add-on
  (`tests/fake_extension`) a route, its token, a download by link, a state key and an Overview key that cannot replace
  ENLENS's, a job of its own that is *not running* until a stand-in Claude Code takes its tasks and then finishes, and
  one stopped with its tasks withdrawn; its table and migration in a new project and in an older one; a hypothesis
  with an origin (and *Check several*'s); a floor that keeps a task on the local model (and out of the queue, and
  refused to Claude Code), cannot loosen a document's setting, and keeps a removed note's text here; a failing floor;
  local-only; a hypothesis hidden from the connector's list and refused when asked for; a fork adding routes in
  `gui/extensions.py`; an add-on that cannot take over ENLENS's route; a failing hook.
- `test_0136_task_kinds.py` (30 tests): every table against its 0.13.5 value; a test can still change a table
  (`monkeypatch.setitem`); registering a kind (refused without a quote check, a store function or with ENLENS's name;
  its defaults; taken away again); the quote check itself and its message; and the stand-in add-on's kind
  (`fake_tag`, tags for a note, each quoting it) in every table, routed on Claude Code, the Claude API and a local
  server, with its own Settings row and certainty, through the queue (a made-up quote and a broken answer refused
  before anything is stored, a good one stored with its route), stepping up when unsure, answered by the offline demo,
  named in *How these results were made*, its helper in the Claude Code plugin, its size estimate, and kept on this
  computer when its note is *Only a local AI* or the installation is local-only.
- `test_0136_page_extensions.py` (5 tests, two run in Node): ENLENS alone keeps its Overview (its sections, cards and
  order), its job rows (a check, a second opinion on three hypotheses, adding documents, looking before checking, an
  unknown kind) and its *part of a set* link (with and without an origin); the stand-in add-on's page module adds a
  section, a feature with a sidebar entry and its state line, a page, a job kind (with a link that depends on the
  job), a welcome card and an origin, twice without adding anything twice and without replacing ENLENS's *Check a
  hypothesis*; the server lists its module; the page code reads the registry. Checked in headless Chrome with the dev
  server: with the stand-in add-on (the name *Fieldnotes*, the *Notes* sidebar entry with its AI mark, the Overview's
  *Your notes* section, the add-on's page, a result's *Back to the note* and *from a note*), and ENLENS alone
  (Overview, Results, Settings), with no console errors.
- `test_0136_version_numbers.py`: a withdrawn version still running counts as older; the changelog lists none of
  them, and its versions go down from the top.

**Not yet done.** A hypothesis an add-on creates but never checks (no parts yet) cannot be opened on the result page
(a script error); ENLENS itself never makes one. An add-on's sidebar entry is added after the page loads, so it
appears a moment after ENLENS's own. The page does not yet know an add-on's kinds of AI task by name in its own
lists.

## 0.13.5 (November 2026): fixes found while building on ENLENS, and room for apps built on it

Building an app on ENLENS found a few ENLENS defects; they are fixed here. 0.13.5 also starts making room for apps
built on ENLENS: until now such an app had to edit ENLENS's own files to change even its name or colours, and every
one of those edits clashed with the next ENLENS release. For people who use ENLENS nothing changes apart from the
fixes: every answer still goes through the quote check, a person can overrule it, and nothing more leaves the computer.

**Fixes.**
- **Accented names in zips.** Zips made with Finder's *Compress* do not mark their file names as UTF-8, so accented
  names came out garbled ("másolat" became "ma╠üsolat"). A name is now read again as UTF-8 when it is that.
- **A project folder zipped by hand.** *Import a project* takes a zip of the project's folder itself (Finder's
  *Compress*, Windows' *Send to compressed folder*), not only one made with *Download as a zip*. Its documents are
  pointed at the unpacked copies. A zip holding several projects says so and names them.
- **A smoother icon.** The icon is drawn four times larger and scaled down, so its edges are smooth at every size
  (the icon files that ship with ENLENS are drawn again).
- **"Second opinion" everywhere.** 0.11.2 renamed the second AI model *second opinion*, but a few places still said
  "second model": the job's name in the sidebar and progress panel (*Second AI model*), its progress lines (*The
  second model is reading 12 excerpts*), the line under a result, the errors when none is chosen, when it is the
  main model or not installed, *How these results were made*, and the setting in *Settings*. They now say *second
  opinion* (or *the model for second opinions*). The Excel columns keep naming the model (*Second model*).
- **Release workflow.** The macOS one-line install test is its own job, and the draft release no longer waits for it
  (GitHub's Mac runners can be unavailable for hours). Check that it is green before publishing.
- **Steadier tests.** `test_make_backend` asked the computer's real Ollama, so it failed when an Ollama with a model
  was running; it now asks a closed port. The restart test counted a restart that began between two of its reads as
  an error instead of "not answering yet". `test_08_queue.py` expected the Claude API to start checks on Opus; since
  0.13.3 they start on Sonnet.

**Room for apps built on ENLENS** (docs/EXTENDING.md).
- **The local layer**: a short list of files ENLENS creates once and its releases never edit: `site.css`,
  `brand.json`, `gui/extensions.py`, `docs/ADDON_API.md` and `docs/ADDON_MANUAL.md`.
- **`site.css` last.** `index.html` marks the end of ENLENS's stylesheets with `<!-- release stylesheets end -->`;
  each release adds its sheet above it, and `site.css` (empty in ENLENS) always loads last.
- **Theme tokens in `tokens.css`.** The colour, type, shadow and size tokens moved from the top of `app.css` into
  `tokens.css`, loaded first. Another look overrides them in `site.css`; nobody edits `app.css` for it. Nothing
  changes on screen.
- **One branding file.** `brand.json` holds the app's name, tagline, welcome title and text, short description and
  logo. `GET /api/state` returns it as `brand`, and the page takes the name in the sidebar, the window title, the
  welcome screen and the *Update*, *Restart* and *Quit* buttons and messages from it.
- **Add-on modules.** A fork fills in `gui/extensions.py`; a separate package names its module under the entry point
  `enlens.extensions`. ENLENS reads both (`enlens_claims/addons.py`); in 0.13.5 a module can set `BRAND` and a
  folder of page files (`STATIC`, served at `/static/addons/<add-on>/`, its `site.css` added to `/static/site.css`).
  An add-on that fails to load is left out and ENLENS starts anyway.

**Tests.** `test_0135_fixes.py`: a Finder zip's accented name, a project folder zipped by hand (and a zip with two
projects, and one with none), a downloaded project still importing, the icon's smooth edges, no "second model" left
in the places listed. `test_0135_local_layer.py`: the marker and `site.css` last, `site.css` empty, the tokens in
`tokens.css` only, `brand.json` in `/api/state`, the page naming the app from it, the local layer's files, and the
stand-in add-on (`tests/fake_extension/`, found through its entry point) changing the name and the look without any
change to `index.html`, `app.css` or the page code; a fork doing the same in `gui/extensions.py`; a broken add-on
leaving ENLENS running. `tests/_static.py` (`release_sheets`, `assert_sheet_after`) replaces the "linked last"
checks of `test_0133_app_wide_polish.py` and `test_0134_claude_account.py`; the routes-are-documented tests read
every `docs/*API*.md`.

**Not yet done.** Other pages still say "ENLENS" in their help texts (Settings, Projects, Documents): they describe
ENLENS's own install and update, and are left for the page extension points (0.13.6). Add-ons cannot yet add routes,
jobs, tables or AI tasks: that is 0.13.6.

## 0.13.4 (November 2026): which Claude account answers

Claude Code works on the Claude plan it is signed in to, and until now ENLENS only said *Claude, on your plan*: with
an account at home and one at the university, there was no way to see from ENLENS which one was answering (and so
which terms apply to the text it reads). 0.13.4 names the account. Nothing else changes: every answer still goes
through the quote check, a person can overrule it, and nothing more leaves the computer.

- **The sidebar's *Claude, on your plan* line names the account.** Hovering it (or reaching it with the Tab key)
  opens a small card: *Signed in to Claude Code as you@university.nl*, the plan (*Team plan · University of
  Amsterdam*), where the text goes and where to change it. It replaces the browser's own tooltip, which appeared
  late and said less. It opens quickly, stays open while the pointer is on it (so the address can be copied), and
  Escape closes it. When Claude Code is not signed in or not installed yet, the card says so and points to *Settings
  → AI*. The organisation is named only on a Team or Enterprise plan: on Pro and Max it is usually Claude's own
  "…'s Organization", which adds nothing. The other AI routes keep the same card without an account (where the text goes,
  the model, where to change it).
- **Settings → AI** says the same under *Signed in with your Claude plan* (*you@university.nl · Team plan ·
  University of Amsterdam*; it said *Pro, Max, Team or Enterprise*), so it can be seen on a phone too, where there is
  no hover.
- **`enlens claude-setup`** ends with *Claude Code is signed in as you@university.nl, Team plan (University of
  Amsterdam).*
- **Where it comes from:** `claude auth status`, which ENLENS already asked whether Claude Code is signed in. ENLENS
  now keeps three more of its fields (`email`, `orgName`, `authMethod`) in the set-up status, only while Claude Code
  says it is signed in, as one line of plain text each (control characters removed, at most 200 characters). The
  login itself stays with Claude Code. The address is only shown (in the page and on the command line): ENLENS does
  not write it into its files (the settings, a check's record, an export), nor into `/api/state` or the queue's
  answers, and with `--local-only` Claude Code is not asked at all.
- **One answer for the whole page.** The sidebar, the *Overview*'s AI line and *Settings → AI* share what Claude
  Code last said (asked again after a minute at most, and at once when *Settings → AI* reads it afresh, e.g. after
  *Check again* or a sign-in), instead of the Overview and Settings each asking for themselves.

**Tests.** `test_0134_claude_account.py` (10 tests): the account from the stand-in Claude Code (Team, Enterprise,
Max), signed out, an older Claude Code that names no account, a Claude Console account, odd values (line breaks,
escape codes, a 500-character address, a number), `--local-only`, the address in `/api/claude-setup` and not in
`/api/state` or the queue, `enlens claude-setup`'s line, the page code and the stylesheet. The stand-in
(`tests/fake_claude_cli.py`) now reports an address (`FAKE_CLAUDE_EMAIL`, `FAKE_CLAUDE_ORG` and `FAKE_CLAUDE_PLAN`
change it). `test_0133_app_wide_polish.py` lets a later release's stylesheet follow `v0133.css`.
Checked in Chrome: the card on hover and on keyboard focus, Escape, signed out, a very long address and
organisation (they wrap inside the card), light and dark, and *Settings → AI* at 390 px, with no console errors.

**Not yet done.** Tried against the real Claude Code 2.1.318 only to learn the fields `claude auth status` prints
(`email`, `orgName`, `subscriptionType`); the app itself was tried with the stand-in. A Claude Code signed in with an
API key, or through Amazon Bedrock or Google Vertex, names no Claude account: the card then says Claude Code does
not say which account it is signed in to (untested with a real one). Switching accounts stays in Claude Code
(`claude auth logout`, then *Set up Claude* signs you in again; see the manual's troubleshooting table).

## 0.13.3 (November 2026): every page as calm as the result page, and titles from Zotero

0.12 rebuilt the result page against eleven written criteria (the answer at a glance, a clear order, a small type
scale, one main button per section, short copy, scannable cards, low visual noise, the dark theme, phones, nothing
lost, polish); the other pages kept their 0.11 layout and type sizes. 0.13.3 brings what that page taught to every
page, without redesigning any of them: the same pages, easier to scan. Checks also move to Sonnet, and a document
linked to a work of your bibliography takes the work's title. Every answer still goes through the quote check and a
person can overrule it. What leaves the computer is the same, except that an AI task made after a document is linked
carries the work's title instead of the file's (see *Titles from your bibliography*).

**One look on every page.**
- **A few type sizes and two weights.** Page titles, section titles (1.05rem), text, and one small size (.875rem) for
  everything secondary. Bold only for headings, the page's main button and the labels of form fields; every other
  button, the folds (*More options*, *What happens when you check*, *Start over or remove the project*) and the links
  inside notices were semi-bold and are now regular.
- **One card style:** a thin edge, no shadow; the *Overview* cards no longer jump on hover. In *Settings → AI*, *What
  happens to the text Claude reads* is no longer a third box inside the Claude box inside the card.
- **Colour only where it means something.** The sidebar's **AI** marks and the AI line above each title were purple,
  the colour of *Mixed evidence*, and *No AI needed* was green, the colour of *Supports*: they are grey now (a filled
  mark: needs AI; a dashed one: optional). Grey too: *N to review* in *Results* (it was amber, the colour of *partly
  supports*) and what is already made on the *Overview* (*3 results*, *57 terms*, which were green). An answer in the
  *Results* list is a soft colour without a border (a bordered pill reads as a button), and *Only uncertain evidence*
  is grey, so amber keeps one meaning.
- **The line above a title** reads *Explore the documents · No AI needed*, in sentence case and the regular weight
  (it was spaced capitals and a coloured pill); on a phone a wrapped line never begins with "·".

**Short copy, the details one step away.**
- **Subtitles of one line** on *Documents*, *Bibliography*, *Search*, *Profile*, *Concepts*, *Themes*, *Check a
  hypothesis*, *Check several*, *Results* and the *Evidence map*. They no longer repeat the project's name, which is
  in the sidebar and the top bar (*Every hypothesis checked in this project, newest first.*).
- **Help marks (?)** as on the result page, for what a passage is (*Search*, in the results' heading: it was a
  paragraph under it), what a second opinion does (*Results*: the line beside the button now says *For comparison
  only: the answers do not change.*; it was four sentences), the auditor (*Settings → AI*, *Let the auditor use
  Fable*: one line) and how the AI labels passages (*Profile*: one sentence, and its count line is no longer bold in
  the middle of the text).
- **The Overview cards** say what each feature does; what it is for is the card's tooltip (it was a second, grey
  paragraph). The AI line says *Only the passages inside its tasks are sent to Anthropic. Ready.*
- **Check a hypothesis:** the line under the buttons says how long a check takes; *Look before checking* explains
  itself in its tooltip, as it already did.
- **The document page:** *Open the original* and *Download a highlighted copy* are two quiet links on one line; where
  the original opens is in its tooltip (the sentence beside it and *The text as the app reads it.* are gone).

**Downloads as quiet links.** *Results*: *Download all: Excel (.xlsx) · CSV (for programmers)* under *Show as a map*
(the head had three buttons, one of them a filled main button). *Search*: *Download Excel (.xlsx) · CSV* (two
buttons). *Profile*, *Themes* and the *Evidence map*: *Download Excel (.xlsx)*; on *Profile* it appears once there is
a profile to download (it was a disabled button before).

**Checks on Sonnet.** Judging excerpts (a check, and reading one excerpt again) goes to Sonnet instead of Opus; the
plugin's checker helper runs Sonnet at high effort. A judgement it is unsure of (certainty under 0.6), two rejected
answers and *Ask a stronger model* still go to the auditor (Opus, or Fable when switched on), and second opinions
stay on the auditor. On the Claude API, checks use `claude-sonnet-5-5`, and the model field of *Settings → AI* (it
said *Model for judging excerpts*) is now the *Stronger model* a task steps up to. *Settings → Technical → AI model
per task* can set checks back to Opus. (`routing.CLAUDE_DEFAULTS`, `HELPER_MODEL`,
`claude_plugin/agents/enlens-checker.md`, `docs/MODEL_CHOICE.md`.)

**Titles from your bibliography.** A document linked to a work of the bibliography (the same file, the same DOI, or a
pair you confirmed or linked by hand) is now called by the work's title from Zotero, or from the exported file. This
applies everywhere: the Documents list, the document page, Search, a check's excerpts and its exports. A PDF's own
title is often a file name, a running head or a draft's first line (*RMI_report_final_v3 (draft for comments)*).
- The title read from the file is kept. The document page shows it under the bibliography line (*Title in the file:
  …*), and so does the *Linked* list on *Bibliography*, whose filter finds it too. It is not shown when the two
  differ only in case, accents, quote marks or dashes.
- When no work is linked any more (*Unlink*, another collection or file, *Remove the bibliography*), the document
  gets its own title back. A title edited in Zotero follows with *Update from Zotero*. A document linked to several
  works takes the first one's.
- The matching always reads the file's own title, so a borrowed title never proposes a work.
- A check made before the link keeps on record the title the AI was shown. Its result page and exports show the title
  the document has now, as the list of documents behind an answer already did. AI tasks made after the link carry the
  work's title; documents marked *No AI* are still *Restricted document N* to Claude Code.
- For developers: `documents.file_title` (a migration) holds the file's own title while the work's replaces it, and
  `bibliography._sync_titles` runs at the end of every match and when the bibliography is removed. `GET
  …/documents/<id>` and the Bibliography's pairs add `file_title` (`docs/API.md`). The keyword index rebuilds when a
  title changes, through a `titles_version` in its cache key, without marking themes, glossaries or profiles out of
  date.

**Defects fixed.**
- On a phone, the *Search* page scrolled sideways: the hidden labels of each line's buttons escaped the table's
  frame. The frames of the tables that scroll (Search, the documents, the evidence map, the search inside a document)
  now hold them.
- *Profile* showed a disabled *Download for Excel* button before any profile existed.
- On a phone, the bibliography line of the document page wrapped as a row: the library icon could stand alone on a
  line, and a line could begin with "· Open in Zotero". Each part now has its own line beside the icon.
- A note opened from a help mark near the right edge of the window ran off it (the second opinion's on *Results*); it
  now moves left to stay in view, on every page (`popNote`).

**Tests:** `tests/test_0133_app_wide_polish.py`: the stylesheet linked last and served, colour tokens only; the type
sizes and the two weights; cards without shadows and no third box in *Settings*; grey AI marks, states and counts,
answers without borders; downloads as links on *Results*, *Search* and *Profile* (shown only once there is a
profile); the help marks; every page subtitle one short line without the project's name; the document page's two
links; the table frames that hold their hidden labels; the bibliography line of the document page on a phone.
`tests/test_0133_zotero_titles.py`: links by file and by DOI (the file's title kept); proposed and unlinked documents
(own title); a confirmed proposal; unlinked and linked again; another bibliography with the same title but no DOI or
year (the matching reads the file's own title); a title edited in Zotero; a document with no title of its own; the
bibliography removed; Search's index rebuilt with the new titles; a check made before the link shows the new title
while its stored task keeps the old one; the endpoints and the two pages. `tests/test_08_queue.py` follows checks to
Sonnet (the router, the queue and the checker helper's model and effort). Checked in Chrome with the dev server (the
social corpus, the stand-in Claude Code and Zotero): every page in light and dark at 1280 px and at 390 px; no
console errors, and no page scrolls sideways.

**Not yet done.**
- Not a redesign: *Settings*, the add area of *Documents* and the concept and theme pages keep their layout and only
  take the shared rules; the sidebar keeps its smaller type. *Bibliography*'s *Download the list* is still a button.
- Checks on Sonnet were tried with the stand-in Claude Code only. A plugin set up before 0.13.3 runs its checker
  helper on Sonnet already (ENLENS names the model for each batch) but at the normal effort until the plugin is
  written again: `enlens update` does that (then `/plugin marketplace update enlens` in Claude Code), or `enlens
  claude-setup` on a git copy.
- Titles from the bibliography were tried with the stand-in Zotero only. There is no way yet to keep the file's own
  title for one linked document.
- Checked in Chrome only; the head of *Results* stacks its button and links with `:has()` (Safari 15.4, Firefox 121
  and later).

## 0.13.2 (November 2026): the result page, finished

0.12 rebuilt the result page and had it scored against eleven written criteria by an independent reviewer, round
after round; 0.12.0 was released while that work was still going. 0.13.2 brings the last rounds' changes: the same
page, easier to scan and with a few defects fixed. Every answer still goes through the quote check, a person can
overrule it, and nothing about what leaves the computer changed.

**Easier to read.**
- A short heading that opens a paragraph of the document (*Recommendations.*, *Services to citizens.*) is shown as a
  small heading above its paragraph, instead of reading as a sentence of the context around the quote; the window's
  paragraphs sit closer together.
- An excerpt the AI did not count says **Not counted** and then **Certainty: low**, the same certainty label as every
  other card (it said *Not counted · certainty: low*).
- A hypothesis checked in parts: each part's documents are on a line under the part (*3 documents for, one of them
  also against*: a document with excerpts on both sides is counted once), and the answer says *Part 1 decides the
  answer.*, with the rule (the hypothesis holds only if every part does) in its tooltip. A part's heading reads
  **Part 1:** and then the claim in regular weight.
- *Ask another AI model* says what has happened first and what is not set last (*No stronger model is set. Set one in
  Settings.*).
- An excerpt read for another part too says *also in part 1*; your judgement there is in its tooltip. When every
  matching excerpt has been read, the line says *Every matching excerpt has been read.*
- *Quote another sentence: select it in the excerpt, then* **Use it** (it said *Use selected text*, a button that did
  nothing until text was selected).

**Defects fixed.**
- A card's source line could break so that a line began with "·"; the separator now stays with the place (*·
  paragraph 6 of 8*).
- A sentence selected across the "…" the card shows where it leaves text out was refused as "not text from this
  excerpt".
- A phone turned between portrait and landscape (or a window resized across 600 px) kept the other width's excerpt
  window until the next change; the cards are drawn again.
- On a phone, the strictness help mark made its line taller than the line under it.

**Tests:** `tests/test_0132_result_page_polish.py`: the run-in heading's pattern (run in Node), the uncounted card's
two facts, a document on two sides counted once (run in Node), the source line's separator, a selection across "…",
the redraw on a width change, the models card's order. Checked in Chrome with the dev server (the social corpus): a
single and a split hypothesis, light and dark, 1280 and 390 px wide; no console errors.

**Not yet done.** The run-in heading is recognised by its form (up to four words and a full stop at the start of a
paragraph): a paragraph that opens with a very short sentence (*Prices rose.*) is shown the same way. *In context*
shows the text as it is.

## 0.13.1 (November 2026): update ENLENS from the app

Updating meant quitting ENLENS, typing `enlens update` in Terminal or PowerShell (or pasting the install line again)
and opening ENLENS again: three steps in two places, for researchers who rarely open a terminal. 0.13.1 adds
**Update ENLENS** at the bottom of the sidebar: it looks for a newer version, installs it the way this ENLENS was
installed, and restarts ENLENS on the same address. The open page waits and then opens the new version by itself.
Projects, results and settings are never touched. Nothing about what is sent to an AI changed.

**Update ENLENS.**
- One click looks for a new version: the latest published release (one-line install), or new commits on the branch
  a git copy follows. Up to date: a short message says so. Otherwise a dialog says which version is ready and what
  will happen (*Update and restart*), and warns when a check or documents being added are still running: they stop,
  as with *Quit ENLENS*, and a stopped check leaves nothing behind.
- The update is the same as `enlens update`: the release's package checked against its checksums and installed with
  uv, or `git pull` with the requirements reinstalled only when they changed. When it fails (offline, files of a git
  copy edited by hand), the reason is shown and nothing restarts. With the one-line install on Windows, where a
  running program cannot replace itself, it says to quit ENLENS and run the install line again.
- The restart keeps the address and port, so the open tab finds the new version: while it restarts, the page says
  *Starting ENLENS* with the new version's number and reloads by itself (after 90 s without an answer, it says how to
  open ENLENS again). Started from the ENLENS icon, ENLENS is restarted as the icon starts it, without opening another
  browser tab.
- A second click while it updates is refused, so nothing is installed twice.

**Restart now.** When ENLENS was updated while it kept running (`enlens update`, `git pull`, the install line), the
notice *ENLENS X is installed, but Y is still running* now has **Restart now**, which starts the new version in its
place, instead of *Quit ENLENS* and opening ENLENS again.

**For developers.** `GET /api/update`, `POST /api/update` and `POST /api/restart` (`docs/API.md`); `GET /api/state`
adds `can_restart`. `serve()` restarts with `os.execv` on macOS and Linux (the same process and terminal) and starts a
new process on Windows; `restart_command()` builds the command. `tools/dev_server.py --update` is a stand-in update
that restarts the dev server in place (`--update commits | on-disk | none | fails` for the other cases).

**Tests:** `tests/test_0131_update_button.py`: the check (a newer release, new commits on a git copy, up to date, a
reason it cannot update), *Update and restart* (installs once, then restarts once; a second click refused; nothing
restarts when up to date or when the update fails, and it can be tried again), a newer version already on disk (only
a restart), a copy that cannot restart itself, *Restart now*, the restart command, the page's button, the routes in
`docs/API.md`, and a real ENLENS started as the icon starts it that restarts in place (same port, new token, the same
process) and still quits cleanly. Checked in the browser with the stand-in update: the button, the dialog, the
restart and the page coming back by itself, *Restart now* on the notice, a failed update; light and dark, 390 px.

**Not yet done:** not tried against a real published release (the tests and the dev server use stand-ins for
GitHub, git and uv), nor restarted from the real ENLENS icon on a Mac or on Windows. The first version with the
button must still be installed the old way (`enlens update` or the install line); from 0.13.1 on, the button does it.

## 0.13.0 (November 2026): your Zotero bibliography next to your documents

Researchers keep their literature in Zotero, and most of it has no PDF in the project: until now ENLENS knew only the
documents added to it, so finding out which works were still missing, and which PDFs already added were which work,
was done by hand, and a PDF without metadata stayed "download (3).pdf". 0.13 adds a **Bibliography** page: bring in a
Zotero collection (or the whole library) in one click, and ENLENS links each work to the document you already have,
lists the works still to find, and the documents Zotero does not have. Zotero is read from the Zotero app on this
computer, never through the internet, and only read. No AI is used; nothing about what is sent to Claude changed.

**Bringing in a bibliography.**
- From Zotero 7 or later through its local API (`http://127.0.0.1:23119/api/`, switched on once in Zotero under
  *Settings → Advanced → Allow other applications on this computer to communicate with Zotero*): My Library or a group
  library, a collection with or without its subcollections, or the whole library. No Zotero account or key. The page
  says plainly when Zotero is not open, does not allow it yet (with the box to tick), or is too old (Zotero 6).
- Or a file exported from Zotero, Mendeley, EndNote and others: **BibTeX** (accents, `@string`, organisations in
  braces, Zotero's `file` field), **RIS**, **CSL JSON** (Zotero's item links kept) and **Zotero's CSV**.
- *Update from Zotero* reads the same collection again; *Use another collection or file* replaces it. A person's
  decisions follow each work, even to another source (by its Zotero key, else its DOI, else its title and year).

**Matching works and documents, without adding anything twice.**
- Linked by themselves: the **same file** (a file Zotero keeps for the work has the checksum of a document already
  added) or the **same DOI** (from the document's first pages or file name; Zotero's DOI field, its *Extra* field, or
  a doi.org address).
- **Proposed** (*Please confirm*): the work's title on a document's first pages, with an author or the year; a title of
  one or two words needs both. Each pair shows the work and the document side by side, the place on the document
  where the title stands (highlighted, with its page), and what was found. *Same work*, *Not the same* (never proposed
  again), *Confirm all*; *Undo* in the message.
- Not fooled by a document that only cites a work: the title must stand on the first pages as a phrase, or nearly all
  its words close together on the title page, not spread over the text ("In the 2024 staff survey…" is not the
  survey). Editions of one report: the year printed nearest the title decides; near ties are shown for the person.
- Documents added later are matched as they come in (the message after adding says how many were linked and how
  many wait), and a document removed sends its work back to *To find*.

**The lists.**
- *To find*: authors, year, type, where published, a DOI link, the web address and *Open in Zotero*, with a filter,
  and **Download the list** (Excel: title, authors, year, type, published in, DOI, DOI link, web address, Zotero link,
  file in Zotero): the to-download list.
- **Zotero's files in one go**: when Zotero keeps a PDF (or a saved web page, a Word file) for works without a
  document, *Add these files to the project* reads them where Zotero keeps them (nothing copied), after the usual
  question of who may read them with AI (the project's choice preselected), and links each to its work.
- *Linked* (how: same file, same DOI, you confirmed it, you linked it; *Unlink*) and *Not in the bibliography* (*Link
  to a work* by hand); *Link a document* on a work to find.
- A linked document shows its reference (*Verhoeven and Okafor (2025)*) under its file name in the Documents list, and
  in the document viewer with its DOI and *Open in Zotero*. *More ways to add* on the Documents page points to it.

**Usability problems fixed on the way.**
- The DOI in a document's header was plain text; it is a link to the publisher's page now.

**For developers.** `bibliography.py` (the Zotero client, the four file formats, storage and matching), tables
`bib_items` and `bib_links`, nine endpoints (`docs/API.md`, *The bibliography*), the page `views/bibliography.js` and
`v013.css`. `tests/fake_zotero.py` is a stand-in for Zotero's local API, used by the tests and by
`tools/dev_server.py --zotero` (`--zotero api_off | old | closed` for the other states; with `--corpus social`, a
library for the remote-work demo documents).

**Tests:** `tests/test_0130_bibliography.py`: each file format (accents, organisations, file paths, continued RIS
lines, Zotero links in CSL JSON and CSV, a file that is not a bibliography); Zotero's states (ready with a group
library, the box not ticked, Zotero 6, not open) and that only this computer is asked; pulling a collection with and
without subcollections, the whole library and a group library, notes left out, DOIs from *Extra* and doi.org
addresses, attachments' files but not web links; the matching (same file, same DOI, a title with the year near it, an
edition only mentioned, a document that cites a work, short titles); a person's word kept across matches and across a
change of source; a removed document; the whole flow through the app (bring in, the documents' references, adding
Zotero's file with its AI setting, a document added later, confirming, the Excel and CSV lists, updating, a file,
bad requests, Zotero switched off); the page's shell, styles (colour tokens only) and that every new route is in
`docs/API.md`. Checked in Chrome with the stand-in Zotero: bringing in a collection, each list, confirming, linking by
hand, adding Zotero's file, the Documents list and the document viewer, Zotero not open and not allowed; light and
dark, 390 px; no console errors.

**Not yet done:** not tried with a real Zotero 7 (only the stand-in, built from Zotero's documentation of the local
API; in particular the attachments' file paths through `/file/view/url`, and group libraries). Zotero's web API
(api.zotero.org, for a library not on this computer) is not used. Results, citations in exports and the Search still
name a document by the title read from its file, not by its work in the bibliography. Files Zotero keeps as linked
files relative to a base folder are found only through Zotero itself, not from an exported file.

## 0.12.0 (November 2026): a calmer result page, and work that says when it is not running

After the checks have run, the result page is where the actual work starts: reading the answer, reviewing the
evidence and deciding what to believe. It had grown into the busiest page of the app, with many type styles close
together, buttons inside explanations, long descriptions and the information all mixed. 0.12 rebuilds it to be the
easiest page to read, judged against written criteria by an independent reviewer (below). And the sidebar no longer
says *1 task running* when nothing runs. Every answer still goes through the quote check, a person can overrule it,
every result records how it was made, and nothing about what leaves the computer changed.

**The sidebar says when nothing runs.**
- Work that waits for Claude Code while nothing answers it showed *1 task running* with a pulsing dot, beside *1
  waiting for Claude Code*, in the same colour. It now shows **1 task not running · Waiting for Claude Code to
  start**, in amber with a still pause mark; its panel has *Start Claude Code* and lists the job as *not running*.
  With work of both kinds it says *1 running · 1 not running*. Once Claude Code takes the work (started from ENLENS,
  or `/enlens-run` typed in Claude Code taking or answering a batch, or an answer in the last two minutes) it is
  *running* again.
- API: each job of `GET /api/jobs` and of `/api/state` has `on_hold` (`taskqueue.answering`, `Job.waits_on_queue`,
  `App.job_views`).
- The jobs and queue panels of the sidebar open in place with a frame of their own (their rule to open upwards never
  applied, so they opened as loose text over the sidebar).

**The result page, rebuilt to be read.** Before it was changed, eleven criteria were written down for it (the answer
at a glance, a clear order of sections, a small type scale, one main button per section, short copy, scannable
evidence cards, low visual noise, the dark theme, phones, nothing lost, polish). An independent reviewer (Claude
Fable 5.1 at extra-high effort, a new one each round, given only the criteria, screenshots of seven states and the
code) scored the page against them, and the page was changed and checked again until every criterion scored well.
- **The answer first, in one card**: the answer, who says what (one row per document, a coloured dot per side and
  where: *supports it: paragraph 9 · contradicts it: paragraph 5*), one caution in one sentence (*It rests on a
  single document and on two excerpts you have not reviewed.*), and one button, **Next to review**. A hypothesis
  checked in parts lists its parts in a small grid (each with its answer and its documents for and against, a
  document on both sides counted once) under one line on which part decides the answer; the caution then counts only
  that part's excerpts. Beside the answer: *judged by the AI*, *partly reviewed by you* or *reviewed by you*. It
  replaces *The AI's first reading*, a coloured warning, two sentences on the documents, a sentence on uncertain
  judgements, *Reviewed by you: 0 of 8*, a *What to do next* box and a paragraph on strictness.
- **Then the evidence**, with *Cards* and *Table* as two tabs beside its title and two short lines under it: *2 of 4
  excerpts count at normal strictness (?)* and *Every quote is checked against its document; your judgement overrides
  the AI's.* A part of a split hypothesis has a plain heading (*Part 1: …*) and lists its own documents above its
  excerpts. The excerpts not about the hypothesis stay folded under the cards, and *Read more excerpts* and *Search
  with other words* follow the evidence they add to.
- **An excerpt card in a fixed order**: the judgement with at most two quiet facts (*Certainty: medium*, *Not counted
  · certainty: low*, *Second opinion: partly supports*, *You agreed with the AI*), the document and the place, then
  the quote with one sentence before and after it (no longer the whole excerpt of up to a page), highlighted in its
  judgement's colour (green, amber, red, also in the dark theme). The same row of actions on every card: **Agree**,
  **Not about this** (new: dismisses an excerpt in one click, with Undo; it moves to the excerpts not about the
  hypothesis), **Judge differently…** (*Edit judgement…* once you have judged: the other judgements, each with its
  colour dot, under a line that says what your judgement is now; another sentence as the quote; a comment), then two
  links, **In context** (the whole excerpt, and from there the whole document at this place, the original file or a
  highlighted copy) and **Details** (the AI's certainty, how the excerpt was found, *Ask the AI to read this again*).
  An excerpt you have judged sits back on the page (no fill, a dashed edge); one that does not count comes after
  those that do. Ten cards fit in about three screens, where they took six or more.
- **Then the other AI models, notes and downloads**: *Ask another AI model* says what has happened (a second opinion
  read 16 excerpts and judged 4 differently; no stronger model is set) and has *Ask a stronger model* and *Get a
  second opinion* side by side, what each does in its tooltip (the two long explanations, the model picker's
  paragraph and the boxes inside the box are gone; the models are named in its help mark and under *Technical
  details*). *Download* is one quiet link per file with one line on what it holds; CSV and JSON are one line *(for
  programmers)*. *Technical details* (the strictness for this page only, the models and settings, the search words,
  the AI's notes) and *Delete this result* close the page.
- **Type and colour**: four type sizes and two weights (bold only for headings, the main button and *Agree*); the
  serif only for the hypothesis and the documents' text; green, amber, red and purple only for judgements, amber also
  for the one caution, the accent colour only for actions and links (one link style on the page). No bold labels in
  running text, no icons on labels, at most two levels of boxes.
- **While a check waits** for Claude Code, the answer card is the waiting notice with *Start Claude Code* and one
  line; how it works, the command to type and what is sent sit in a fold (*How it works*).
- **On a phone** (390 px) a card shows the sentence before the quote and the quote, its three judging buttons stay on
  one line with *In context* and *Details* under them, tap-sized, the parts grid and who says what keep one fact per
  line, and nothing scrolls sideways.

**Usability problems fixed on the way.**
- Dates were written in the computer's own language and order (such as *2026. nov. 4. 19:36*) in an English page: now
  *4 Nov 2026, 19:36* everywhere.
- A quote that opens with a dummy subject (*There is no evidence that…*, *It is unclear whether…*, *It seems…*) was
  flagged as starting with a word whose reference should be checked; it no longer is (`references.EXPLETIVE`).
- *Only uncertain evidence* had a question-mark icon, read as a help mark; it has a dotted circle.
- **Next to review** goes to the judgements that count first, then those flagged (a second opinion that differs, a
  note about another group), then the rest, and those with only a comment last; past the evidence it says it goes on
  to the excerpts not about the hypothesis; from the *Table* it switches to the cards it goes to.
- A comment is saved on Enter or when you leave the field (a judgement picked meanwhile takes it along); a comment
  typed and then *In context* or *Use selected text* clicked was lost, or failed to save with an error in the
  browser; it is now saved first, or kept in the field until the judgement is chosen.

**Tests:** `tests/test_0120_results_page.py`: a job waiting on Claude Code is `on_hold` while nothing answers and not
once a stand-in Claude Code takes a batch (over the API, with `tests/fake_claude_cli.py`); an answer more than two
minutes old does not count as answering; the sidebar's words; the order of the result page's sections; the compact
card with *Not about this*; the excerpt window (run in Node: the sentences shown around a quote); dummy subjects are
not references; *Next to review* from the table. Checked in Chrome with the dev server (the social corpus, and the
stand-in Claude Code for the waiting and uncertain states): seven states of the result page, light and dark, 1280 and
390 px wide, judging, dismissing, undoing, a comment, *In context*, *Details*, *Next to review*; the sidebar with
work not running and running; no console errors.

**Not yet done.**
- The sidebar's *not running* was checked with the stand-in Claude Code only; with a real, signed-in Claude Code
  started from ENLENS or typed in a terminal (`/enlens-run`), it should turn to *running* within one redraw of the
  sidebar (5 s) once a batch is taken.
- The excerpt window cuts at sentence ends found by a simple rule (full stops, question and exclamation marks):
  abbreviations such as *e.g.* or *Fig. 3* can shorten the sentence shown before the quote; *In context* shows it
  all.
- The result page was reviewed in Chrome only (Safari and Firefox not checked); the other pages keep their 0.11
  layout and type sizes.

## 0.11.3 (November 2026): a Start Claude Code button you cannot miss

While a check (or any AI work) waits for Claude Code, its step keeps the spinner, and the progress panel's dot keeps
pulsing, so a researcher who has not pressed **Start Claude Code** yet could take the work for already under way and
wait for nothing. Every answer still goes through the quote check, a person can overrule it, every result records how
it was made, and nothing about what leaves the computer changed.

**Start Claude Code asks for attention when it is left unpressed.**
- About five seconds after work starts waiting with nothing answering it, the button pulses (a ring in the accent
  colour, every 1.6 s) and the line beside it says **Nothing runs until you press it.** Then it works on your Claude
  plan, in the background, and stops by itself when nothing waits. With reduced motion in the computer's settings it
  has a still ring instead.
- The pulse stops when the button is pressed, and on its own once something answers the work: Claude Code started
  from ENLENS, or typed in Claude Code (`/enlens-run`) and taking a batch. The button looks again every 5 s while it
  pulses.
- The same everywhere the button is: a check's progress, a result that waits, the sidebar's queue panel. The
  five seconds count per project, so the sidebar (drawn again every 5 s) and a waiting result (every 5 s) neither
  start them over nor make the pulse stutter (it keeps in step across redraws). The button is changed in place, never
  replaced under the pointer.

**Usability problems fixed on the way.**
- A follow-up on a result that waits for Claude Code (a stronger model for the whole result, new in 0.11.2; a second
  opinion; reading an excerpt again; reading new documents) said only "waiting for Claude Code (type /enlens-run Demo
  in Claude Code)", with no button. Its line now carries **Start Claude Code** (which pulses the same way) and the
  command to type, as every other place where work waits does.
- The button that stops a Claude Code started from ENLENS is called **Stop Claude Code**: beside a job's own *Stop*
  (the progress panel, and now a follow-up's line), two buttons both called *Stop* did different things.
- *Claude Code is working on it* keeps its dot beside its words in a narrow place (390 px, the sidebar).

**Tests:** `tests/test_0113_start_nudge.py`: the queue says when work waits unanswered (the page's rule: Claude Code
chosen and found, work waiting, nothing answering it, nothing started from ENLENS running), and stops saying so when
a batch is taken by a Claude Code typed elsewhere or when Claude Code runs from ENLENS; nothing to nudge on another
route; the page's rule, styles and the follow-up's button. Checked in Chrome with the dev server's stand-in Claude Code
(`--claude-cli`): a check's progress, the sidebar, a stronger model's follow-up line, light and dark, 390 px, reduced
motion, pressing the button; no console errors.

**Not yet done:** not tried with a real signed-in Claude Code (only the stand-in). The spinner of the waiting step
itself is unchanged: the button now says that nothing runs, but the step still spins until Claude Code takes the work.

## 0.11.2 (November 2026): a stronger model's answer, and two clear ways to ask another model

When a check steps up to a stronger model (on its own for an unsure or twice-rejected answer, or because a person
asked), the stronger model's judgements already replaced the first ones excerpt by excerpt, but nothing at the top of
the result said that the answer had changed, and the two ways to have another model read the excerpts were easy to
mix up: *Ask a stronger model* (a small button under each search; replaces the judgements) and *Ask a second AI
model* (in *Keep this result up to date*; shown beside them only). Every answer still goes through the quote check, a
person can overrule it, every result records how it was made, and nothing about what leaves the computer changed.

**The stronger model's reading is the answer, with a trace of the first one.**
- A result whose answer a stronger model changed shows that answer with a small mark beside it: **Supported**
  *at first: partly supported*. Hover or click it: which model judged first, which read again, how many judgements
  it changed. Unreviewed, the answer is introduced as "The stronger model's reading:" instead of "The AI's first
  reading:". Each part of a split hypothesis carries its own mark, and the parts list the short one.
- The Results list shows the same mark (*was partly supported*) next to the answer, and the Excel *Summary* sheet
  has the column "Answer before a stronger model read it again".
- Nothing is hidden: each changed excerpt keeps "Read again by a stronger model (the first reading was by …): was
  Partly supports, now Supports", and the first judgement stays under *Technical details*. A person's own judgement
  counts in both readings, so the mark appears only where the models' change made the difference.
- API: `status_first`, `status_before_stronger` and `stronger` on the hypothesis and on each part, `can_step_up` per
  search round, `status_before_stronger` on each row of the Results list (`claimcheck.first_reading`,
  `_before_stronger`, `stronger_eligible`).

**Two distinct choices: replace or compare.**
- *Keep this result up to date* now has one block, **Ask another AI model to read these excerpts**, with two
  side-by-side options that say what they do: **Stronger model** (*replaces the AI's judgements*: the answer can
  change, once per search) with *Ask a stronger model (opus)*, and **Second opinion** (*only for comparison*: never
  changes the answer) with *Get a second opinion*. Each says what has happened so far (read again, how many
  judgements changed, what the answer was before; how many excerpts the second opinion judged differently).
- *Ask a stronger model* now works on the whole result (`POST /api/projects/<p>/hypotheses/<h>/stronger`, one job
  for every search not read again yet) instead of a small button under each search; the searches keep their one-line
  note ("A stronger model read these excerpts again; its reading counts"). When the AI chosen in Settings has no
  stronger model, the block says so instead of hiding the option.
- "Second AI model" is called **second opinion** everywhere it is shown (the Results action *Get a second opinion
  for all results*, the tag *second opinion differs on N*, the table column, *Next where it differs*, Settings →
  *Model for second opinions*), and the routing and Fable texts in Settings say which of the two replaces.

**The second opinion on an excerpt, made readable.** The chip "Second AI model: Partly supports (70%) — disagrees
with the first AI" (or "…with your judgement (the first AI said …)") is replaced by one line that shows every reading
at once: *Second opinion differs* (or *agrees*) · **The AI:** Supports (80%) · **Second opinion (opus):** Partly
supports (70%) · **You:** … when you judged it, with a (?) that explains what a second opinion is. When the second
opinion quotes another sentence, *Highlight the quote of: The AI | Second opinion* flips which quote the passage
highlights (the second opinion's in a different colour, and the line under the passage says whose it is); both
judgements stay in view either way.

**Tests:** `tests/test_0112_stronger_model.py`: the stronger reading is the answer and the first one is reported, on
the result, each part and the Results list; no mark when the stronger model agrees; a person's judgements count in
both readings; the whole-result endpoint over the API (404, 400 when already read, 400 when the route has no
stronger model); the page's two choices.

**Not yet done:** tried with the stand-in Claude Code of the dev server (the job, the waiting state and the redraw);
not yet with a real signed-in Claude Code, where the stronger model is the auditor (Opus, or Fable when switched on).
On the Claude routes the stronger model for checks is the auditor, which with Fable off is Opus, the same model that
checks: stepping up then reads again with the same model (as in 0.8). The Map does not show the mark yet.

## 0.11.1 (November 2026): a deep clean after 0.11

No new features. Much had been added between 0.7 and 0.11, so every part of the code was read again for defects,
misbehaviour, redundant code and needless work: the server and the launcher, the checks and the model tasks, the
AI-access guard, the queue and the model backends, the documents and the exploring layer, settings, updating and the
install scripts, the SDG pack, and the page. What follows is what was found and fixed. Every answer still goes
through the quote check, a person can overrule it, every result records how it was made, and `local_only()` is
honoured everywhere (one more place now).

**What Claude may see (three defects of 0.11).**
- A check's written summary was overwritten by the local model's note, because the `:local` part is answered after
  the main part and both stored their rationale on the claim. The summary is shown to a Claude chat through the
  connector's `get_check`, so a local model paraphrasing a licensed passage could have handed its words to the
  cloud. The summary and the model of a claim are now the main part's only (`tasks._store_check`).
- Removing a document never relabelled the tasks still waiting that held its passages (a check by queue, a theme name,
  a concept link), so Claude Code could still be handed the removed document's text. `remove_document` now relabels
  them, as a changed setting does; a task of a removed document counts as *No AI* and leaves the queue.
- The connector's `add_sources` reported a *No AI* document's title in its warnings (`list_documents` hides it as
  *Restricted document 3*). Hidden there too.

**Defects in checks and judgements.**
- A check queued again under a new prompt version (`enlens refresh`) wiped a person's own judgements when the new
  answer was stored. A judgement now survives any second answer, and the earlier AI judgement joins the excerpt's
  history ("answered again").
- The Results list and a result page disagreed about *waiting*: the list looked at the last task row only (with 0.11
  that is usually the `:person` or `:local` part) and never treated a `:local` part not read yet as waiting. One rule
  (`_round_waiting`) for both.
- A judgement on an excerpt no model read (waiting for you) counted as a correction of the AI (the result's
  "Judgements you changed", the Excel summary). It is a review, not a change.
- The single part a person reworded under *Look before checking* was lost when the check went by queue (the wording
  was stored only for two or more parts). Stored for one part too.
- A `:local` part whose answers were rejected three times was invisible: the round said done, the excerpt said read by
  "ai", no error was shown. The result now says so (`local_failed`), lists the technical details, and *Read them again
  on this computer* tries the part once more (`POST …/read-local` retries failed local parts); the progress says it
  while the check runs.
- The progress panel did not know the `note` step 0.11 added (the local model could not be reached, the local
  excerpts were read on this computer): it opened a phantom part and said nothing. Notes are kept and shown under the
  steps (`notes` in the tracker's state).
- `more_passages` reported a wrong round number when nothing more was found (the number of parts plus one).
- The SDG pack's `verify_set` prompt was not told about excerpts read elsewhere when a set was split (the check prompt
  was); it is now.
- The ledger over-reported for a Claude chat: the connector shows the chat the excerpts alone, but the passage before
  each (its context in the app) was recorded as sent. `record_sent(context=False)` for that route; the chat's
  `refers_to` instruction no longer mentions text it is never shown.
- A model test by queue (comparing labels, the benchmark) wrote every passage to the ledger before Claude Code took
  anything, so a test stopped at once still said they were sent. The copy's own ledger is carried into the project's
  afterwards, so only what Claude Code took is recorded.

**Waiting, stopping, claiming.**
- A check waiting for Claude Code never stopped waiting when its document was set to *Only a local AI* meanwhile
  (the task had left the queue; no session would ever answer it). `wait_for` now returns with a plain message.
- *Stop* had no effect while Ollama or another local server was still reading the prompt: the response is sent
  with the first token, so there was nothing to close yet, and the model went on generating the whole answer (and
  the next task queued behind it). The reader now closes the response the moment it arrives.
- The Claude API client retries once at most (the SDK's default of two could hold a task for three times the
  timeout; a Stop in the app took effect only when the call returned).
- `enlens queue run` (answering the queue here) claimed each task unconditionally, overwriting a claim a Claude Code
  session had made in between, so both answered it. It is now the same compare-and-set as `next_tasks`, and a task
  taken meanwhile is skipped.

**Settings, projects, the app.**
- On a `--local-only` installation whose settings file still said `allow_cloud: true` (from before the switch), every
  settings save was refused ("Cloud models are switched off…"), the page sends the stored value back, and the switch
  to clear it is hidden in local-only mode: nothing could be changed at all. `load_settings` now turns both cloud
  permissions off under `local_only()`.
- `POST /api/settings/key` was the one cloud setting that did not honour `local_only()`: 403 now.
- A quick look failed with "Invalid cross-device link" when the data folder is on another disk than the temporary
  folder (Windows `--home D:\…`, a tmpfs `/tmp`), leaving an empty project behind. `shutil.move`, and nothing is left
  on failure. The three raw-body uploads (documents, project zips, quick looks) share one body reader.
- Creating a project whose name was a stale link (the linked folder gone) made the new project at the old external
  path; it is made in the data folder and the link dropped.
- Started from the icon, Ollama was launched only when it was the main AI: with Claude as the main AI and Ollama as
  the local model for restricted documents (or the embedding server), it was not, and *Only a local AI* excerpts
  silently fell to your judgement. It starts whenever any route uses it.
- Numbers in JSON bodies (`k`, `n`, `limit`, `seed`) answered with Python's own message when they were not numbers;
  now "k must be a whole number." like the query values. `start_label_compare` checks the codebook and whether AI
  labels exist before starting a job instead of failing inside it. `GET …/passages/<id>/terms` gives 404 for an
  unknown passage as its siblings do. `POST /api/quit` is documented in `docs/API.md`.
- `enlens prepare theme` made naming tasks whose representatives included *Only a local AI* passages; the queue
  refused them, so such themes were never named. It asks for Claude-readable representatives only, as the app does,
  and counts what was queued. `enlens prepare link` counted pairs for which no task was made. `enlens prepare check
  --file` dropped the `framework` and `code` columns of the CSV. `enlens queue withdraw` without a kind removed the
  tasks of every kind but left the waiting hypotheses behind. `make-tasks audit-vca` re-checked every claim
  (`--sample` defaulted to 1.0 instead of the pack's 0.1).
- `enlens update` on a git copy read the installed extras after the merge, against the new `pyproject.toml`: an extra
  whose packages grew counted as "not installed" and was dropped by the reinstall (OCR or pdfminer silently gone
  after an update). They are read before the merge. On Python 3.10 without `tomli` every extra was dropped (the
  table is now read line by line there). On a detached HEAD the advice was a command git refuses; it says `git
  checkout main`. `update_release` ignored a failed `post-install` and did not pin uv to its own Python as the
  install line does.
- `install.sh` piped uv's installer into `sh`: a failed download went unnoticed and the line ended with "uv was
  installed, but cannot be found". It downloads to a file first and says "Are you online?"; `install.ps1` checks the
  installer's exit code.
- Choosing the Claude API on a one-line install said `pip install 'enlens-claims[anthropic]'`, which a uv tool
  install cannot do; the message now gives the `uv tool install` line for the release's wheel.
- `evaluation.py` had a backslash inside an f-string expression: a SyntaxError on Python 3.10 and 3.11 (the one-line
  install uses 3.12, so it showed only on git copies; four tests failed there). The whole suite passes on 3.11 now.
- A Claude Code plugin file with an opening `---` and no closing one made `check_files` raise instead of listing the
  problem; a `.docx` that is not a zip, has no document inside or holds malformed XML stopped the whole ingest
  instead of being listed under *failed* with the rest going on; a very long "sentence" cut at the length limit lost
  one character where there was no space to cut at.
- The Profile's keyword pass cached each code's denominator by the address of the index's `idf` dictionary; after the
  index was rebuilt (documents added, another project opened) CPython reused the address and the old corpus's
  denominators were used (verified: a coverage of 0.021 where 0.105 was right). The totals now live for one pass.

**Needless work removed (measured on a 150-document, 13,000-passage, one-million-mention project).**
- The label lookups per passage (`WHERE framework=? AND passage_id=?`, two or three per passage in an AI pass) were
  planned over the framework index alone (a project has no statistics): 5.9 ms each at 52,000 labels against 0.014 ms
  with an index on `(passage_id, framework)`, which every project gets on its next open; `DELETE … WHERE task_id=?`
  per answered label task was a full scan (an index on `task_id`).
- Removing a document ran four statements per passage, each a full scan of embeddings, theme members, tasks and
  results (0.62 s for an 87-passage document with 13,000 tasks; tens of seconds on a large project, holding the
  write lock). One set-based statement per table.
- `passages_with_code` (every Search with a code filter) read every label of the codebook (0.47 s at 36,000); the
  code is now in the query. A theme's page read every member of the run with its text (0.115 s per page); only the
  theme's own, merged and moved-in rows are read. The glossary read every mention of the corpus per page (280 ms at a
  million); a term's own document count is kept with it. The term build re-tokenised the same spelling for every
  mention (a third of the build); spellings are cached per build. Term vectors of terms a rebuild dropped stayed for
  good (a few MB a rebuild); pruned.
- A search export ran the whole search once per thousand lines (50 times for 50,000 hits); once now.
- The Results list with a filter ran the five whole-table reads of `history` twice; once, with the counts over all
  and the filter applied in memory. An Excel download computed the history and every result two or three times
  (one sheet each); a `ResultCache` computes them once for all the sheets.
- `_usable_embedder` ran the full embedding status (three counts over the embeddings) per check, per batch item and
  per result page; one row is enough. The document viewer's blocks view also fetched up to 200 passage texts it
  never used. The FlexiConc export was read into memory as a whole (hundreds of MB with embeddings); streamed.
  "Ask a stronger model" probed the model server twice. The quick-look list was rewritten on every `/api/state`.
  `advance_queued` read the settings and built a router per hypothesis per 2-second poll; once per call. Changing a
  document's setting on a big project took seconds because the project's default was re-read per task (1.25 s with
  nothing changed for 8,000 tasks); read once, and unchanged rows are not written. The chain numbering of references
  was O(chains × mentions) after every window; one pass. The FlexiConc themes loop walked every sentence of a
  document per passage; bisection.
- The page: the queue notice (with *Start Claude Code*) was rebuilt on every 500 ms poll, losing focus and letting a
  second click send a second start; the `/queue` request kept being sent for boxes no longer on the page (about two a
  second while Claude Code ran); the "Look before checking" watcher and the Settings watchers (model test, Claude Code
  install) kept polling after leaving the page; a job's end drew the queue panel twice; the Documents table was
  rebuilt (a fresh request) after every setting change, losing the ticks, and the Profile drew twice on load; a
  follow-up on a result fetched it twice.

**Redundant code removed.** `gui/core.py` (a 0.4 alias of `home`), `home._first_chat_model`, `access.split_by_level`,
`llm.OpenAICompatibleBackend`, `_probe` (folded into `models(timeout)`), `OllamaBackend.reserve`, `ingest.doc_text`,
`references.references_table`, `_payload_json`, `stamp`, an unused connection in `profile.compare_sample`, the
`terms_by_doc` cache nobody wrote, `installation.post_install(quiet)`, duplicated name tables (`ROUTE_NAMES`,
`OFF_COMPUTER` live in `routing.py` only), three term-cleaning routines (one, `schema.clean_terms`), two
`round_base`, `_installation` beside `installation.info()`, the no-op entries of `MODEL_JOB_KINDS`, two identical
branches in `analysis.interaction_table`, `REPEAT_SAMPLE`, inner imports of modules already imported, and seven
guards around `make_embedder` that already does the check. In the page: dead exports (`frag`, `iconText`,
`GRADE_VERB`, `FOUND_BY*`, `balanceSentence`, `GRADE_ICON`, `PROMISE`, `plainSection`, the unreachable "starred"
codes), unused imports, five copies each of `plural`/`shortTitle`/`runningJob`/`heatCell`/`jobCard` folded into
`lib.js` and `progress.js`, 74 CSS rules whose classes no file uses (the 0.6 evidence-balance block, the pre-0.9
settings layout, radio cards…), the duplicate rules at the end of `v09.css` folded into their originals, and the nav
`title` attributes `app.js` overwrote. `features.js` marks Documents and Results as *AI optional* (both start AI
jobs: "Let the AI read this document", "Read the new documents", a second opinion). The auditor's name is computed
in one place (`auditorName` in `lib.js`); the typed-model input has a label; the part sections of a result can take
focus. The release's CSS is in `gui/static/v0111.css`.

Tests: 37 new (`tests/test_0111_bug_hunt.py`), one per defect above where it can be shown: the summary after a
chatty local model and the connector's view of it; the queue after a document is removed; the chat's ledger rows;
the hidden title; waiting that ends when the task leaves the queue; a task Claude Code took meanwhile; a model test
stopped before a batch; relabelling only what changed; a person's judgement after a second answer; the list and the
page agreeing; a judgement on a person's excerpt; the reworded single part; the round number; a failed local part
and its retry; the verifier's prompt; local-only with a stale `allow_cloud`; a stale link; the tracker's notes; the
app's plain numbers, 404 and the 403 key; Ollama started for the restricted model; a Stop before the first token;
the API client's retries; the extra hint; `prepare` by queue, `prepare check --file`, `queue withdraw`; the update's
extras and the detached HEAD; the pyproject reader; the installer; a bad Word file; the forced cut; coverage totals;
the indexes and the set-based removal; `passages_with_code`; a theme's passages under merges and moves; the search
export; the front matter; the page files. Two 0.9 and 0.5 tests follow the changes (`history` and `sources` marked
optional; `pick_chat_model` instead of the removed alias; the connector test imports `home`).

**Not yet done.**
- The Stop while a local server reads the prompt, the Claude API's retries and the one-line install's `curl` change
  were tested with stand-ins and by reading; a real Ollama, a real key and a real Mac or Windows were not at hand.
  The install line is exercised by the release workflow on the three systems.
- Two optimisations the review measured were left for later as larger changes: `history()` and `evidence_map()`
  still parse every check task's payload (full passage texts) only to count passages and collect document ids, and
  the term build's `_grams` still tests every token pair (`_edge_ok`); both matter only on projects of hundreds of
  documents.
- `annotate.check_placement` (the F7 acceptance measure) has no caller yet; it stays for that measure.
- Everything in the *Not yet done* of 0.11.0 still stands (a real signed-in Claude Code with `--disallowedTools`,
  the account kind from `claude auth status`, a real local model reading restricted excerpts).

## 0.11.0 (October 2026): per-document AI settings

Until now the choice was all or nothing: `local_only()` switched cloud models off for a whole installation and a
project ran on one route, so a single licensed PDF or interview transcript forced the whole project onto a local
model. 0.11 lets one project mix documents Claude may read with documents that must stay on the computer, and the
code makes it impossible for a restricted document's text to reach a cloud model. The promise, in the app's words:
*Documents you mark as local stay on this computer. ENLENS never sends their text to Claude, in any feature, and
shows you how much of every other document it has sent.* Every model answer still goes through the quote check, a
person can overrule it, every result records how it was made, and `local_only()` is honoured everywhere.

**Three settings per document** (`documents.ai_access`; NULL: the project's default, `ai_access_default` in the
project's config): *Claude may read it* (`cloud`), *Only a local AI* (`local`: a model server on this computer, or a
person) and *No AI* (`none`: a person only; Search, the keyword Profile, Concepts and Themes still work).
- *Adding documents* asks *Who may read these documents with AI?*, one answer for everything added at once. A new
  project asks with nothing preselected; its first answer becomes the default, which is preselected afterwards.
- The Documents page has a column *AI* with a dropdown per document, a checkbox per row to change several together,
  and a note per document (*Why*, e.g. "publisher licence"), kept and exported with the project; it changes nothing.
- `manifest.csv` may have `ai_access` and `ai_note` columns (per file, for large corpora; a wrong value is reported).
- The connector's `create_project` and `add_sources` take `ai_access`.
- A `--local-only` installation defaults to *Only a local AI* and does not offer Claude.

**Enforcement: one guard where tasks are made and run** (new module `access.py`), never an instruction in a prompt.
- `tasks._insert_task` (every task of every feature passes through it) walks the payload for `passage_id` and
  `doc_id` at any depth and stores the most restricted setting in the new column `tasks.access`. A task without
  document text (search words, parts of a hypothesis) is `cloud`; passages of a removed document count as `none`.
- `tasks.run_one` (and `answer_again`, the old `run`, the label comparison, the model test) refuses, before any model
  is asked, a `local` task on a route that leaves the computer and a `none` task on any route (`AccessError`). A model
  server counts as on this computer only at a loopback address (localhost, 127.x, ::1): one on another machine is
  treated like Claude. With Claude Code, a task the queue would never hand out is refused instead of waited for.
- The queue only ever holds and hands out `cloud` tasks (`mark_queued`, `next_tasks`, `status` and the sidebar count
  check `access` too), so Claude Code never sees the rest. The file queue (`enlens export`) writes only `cloud` tasks.
- Changing a setting applies to every task not answered yet (`access.relabel`); a queued task that is no longer
  `cloud` leaves the queue. What Claude already read stays in the results and the ledger.
- Search by meaning: an embedding server on another computer is not given restricted passages (they are found by
  their words; the status no longer counts them as missing).
- The guard is the backstop: features split their work themselves (below), and a feature that forgets fails loudly
  (`tests/test_0110_no_leak.py` proved it by switching the split off: the guard stopped the first task).

**Mixed processing, feature by feature.** Finding passages is unchanged, so restricted documents still compete for
every check on equal terms; only the reading is split.
- *Checking a hypothesis* (one check, several, a further round, documents added since, a check by queue, a check in a
  Claude chat): a round's excerpts are split into the part the main model may read (`check:<id>`, `…:r<n>`), the
  local part (`…:local`, read by the local model for restricted documents) and the person's part (`…:person`, no
  model: its excerpts are stored as *Waiting for your judgement*). The round is shown as one; each excerpt says who
  read it (Claude, the local model, or you), from the provenance already recorded. The overall answer counts every
  excerpt; a model is told how many excerpts of the round it is not shown, so its note speaks only for its own.
  With a main model on this computer, cloud and local excerpts are read together (no split needed).
- A local part whose local model is not chosen, or cannot be reached, waits for a person instead, and the progress
  says so. A check by queue reads its local part in the app while the app follows it; a check made in a Claude chat
  (or while the app was closed) shows *N excerpts wait for the local model · Read them now on this computer* on its
  result (`POST …/hypotheses/<id>/read-local`).
- Excerpts waiting for you are listed under *Waiting for your judgement* (no longer among "not about this"), with
  the judging options open; they have no *Agree with the AI* and no *Ask the AI to read this again*.
- *Second opinion* and *Read again* follow the excerpt's document: a second opinion on a local excerpt only from a
  second model on this computer; reading again a *No AI* excerpt is refused (409) with a plain message.
- *Profile's AI pass*: each passage goes to its document's reader; *All passages* of a local document run locally, of
  a *No AI* document are skipped (`skipped_restricted`). The setting is looked at again before each passage, so a cap
  reached meanwhile takes effect.
- *Theme names*: representatives from documents the reader may read (topped up from the theme's other passages);
  a theme whose passages are all restricted is named by the local model or keeps its key terms. Key terms sent are
  only words found in the passages sent.
- *Concept links*: snippets from documents the reader may read. A term found only in restricted documents is linked
  by the local model, or not at all. The roadmap allowed "from its labels alone", but a term's label is words of the
  documents, so 0.11 does not send it; *Propose wordings* likewise sends only wordings found in documents Claude may
  read.
- *References*: follow the document; a *No AI* document is refused with a plain message.
- *The SDG pack*: `extract` and `verify` follow their passages; `verify_set` splits like a check (`…:local`), and
  passages of *No AI* documents are left out (the pack has no person's judgement of a single passage).
- *Hypothesis parts and search words*: no document text, unchanged.

**The Claude Code run and the connector.**
- The headless run started from the app is denied Claude Code's own tools that read or write files, run commands or
  fetch pages (`--disallowedTools Bash,Read,Grep,Glob,Write,Edit,WebFetch,…`, which holds for the helper agents too;
  `--allowedTools` only pre-approves) and starts in an empty folder (`~/enlens/claude-runs/work/`, emptied first),
  away from the projects' databases, which hold every document's full text.
- The connector's tools filter restricted documents: `search_corpus` gives lines from documents Claude may read and
  the other hits as `restricted_hits`; `find_concept` example lines and wordings only from them; `document_profile` a
  restricted document's codes, shares and pages without quotes; `start_check` and `more_passages` only the excerpts
  Claude may read, the others counted (`restricted_passages`) and left to the local model or the user; `get_check`
  quotes only from documents Claude may read, restricted evidence as counts and verdicts; `list_documents` each
  document's setting, and the title of a *No AI* document as *Restricted document 3*. The queue tools are covered by
  the guard.

**The ledger of what was sent, and a cap per document.**
- New table `ai_sent(passage_id, doc_id, route, task_id, sent_at, feature)`: one row per passage (and per passage
  shown before it as context) at the moment it leaves: before a Claude API call, when Claude Code takes a batch,
  when a Claude chat is shown excerpts or lines through the connector, when the file queue writes a batch. Local and
  person reading write nothing.
- The Documents page column *Sent to Claude* shows the share of each document's text in distinct passages sent;
  clicking it lists the passages with feature, route and date. *Settings → Technical → What was sent to Claude*
  downloads the list as CSV (`GET …/ai-sent.csv`), for records such as a data management plan.
- The cap (the roadmap's stretch goal; shipped because the ledger landed cleanly): *Claude may read at most N %* per
  document (`documents.ai_budget`). Once reached, its further passages count as *Only a local AI* for new tasks and
  *All passages* of the Profile is not sent for it. It is checked when tasks are made.

**Your Claude account.** *Set up Claude* and *Settings → AI* (Claude API) show *What happens to the text Claude
reads*: the account kind when `claude auth status` reports a plan, otherwise a choice (*Pro or Max*, *Team, Enterprise
or the Claude API*, setting `account_type`). Personal plans: consumer terms; training when the model-improvement
setting is on (5 years' retention, 30 days when off), with a link to turn it off. Commercial: no training, 30 days.
EU-only: mark those documents *Only a local AI*. The panel cites Anthropic's Claude Code data-usage page and the date
its wording was checked (30 October 2026); ENLENS decides nothing there. *Settings → AI* also gets *Local model for
restricted documents* (`restricted_server`, `restricted_model`; a model of a server on this computer, or none).

**Upgrading.** A normal commit on `main`; `enlens update` and a reopen are enough, no new venv. Migrations add
`documents.ai_access`, `ai_note`, `ai_budget`, `tasks.access` and `ai_sent`. A project made before 0.11, on its first
open: its default becomes *Claude may read it* (`local` on a `--local-only` installation), so nothing changes silently;
the tasks not answered yet get their setting (a queued one no longer `cloud` leaves the queue); answers given on a
Claude route (from their recorded provenance) enter the ledger with the time of the answer, and the column says
"since 0.11, plus earlier results ENLENS recorded"; the Documents page shows a one-time banner, *New in 0.11: choose
which documents Claude may read*. Project zips (export, import, *Move ENLENS to another computer*) carry each
document's setting and note; importing a zip made before 0.11 asks the question once for all its documents.

**Answers to the roadmap's open questions.**
- The account kind: read from `claude auth status` when it reports a plan (`subscriptionType`, `subscription` or
  `plan`), else the person picks; the field names are not confirmed against a real Claude Code (below).
- The tool restriction: `--disallowedTools` (present in Claude Code for long) rather than `--tools` (newer), so an
  older Claude Code does not refuse to start; not tried against a real one (below).
- *Only a local AI* without a local model: neither silent nor a question at check time. The excerpts wait for your
  judgement, the progress line and the result say so, and *Settings → AI* is where a local model is chosen.
- The cap: shipped in 0.11 (above).
- Titles of *No AI* documents are hidden where Claude would see them (the connector). The app's own exports (Excel,
  project zips) keep them: they are the researcher's files, and a zip must keep them to move a project.

**Usability, on the way.** The new CSS is in `gui/static/v011.css` (colour tokens of `app.css` only; light and dark,
and 390 px wide, checked with screenshots and no console errors). The banner's link to the column *AI* goes to the
first dropdown on a phone, where the table head is hidden.

Tests: 35 new. `tests/test_0110_no_leak.py`: a project with one document per setting, each restricted one carrying a
marker in every sentence; every task kind (search words, parts, check, further rounds, a batch, second opinion, read
again, labels over all passages, theme names, concept links, references, the SDG pack's extract and verify_set, the
file queue) through a recording stand-in for Claude, the queue through the stand-in Claude Code, and every connector
tool; no marker in anything Claude was given, and nothing marked *No AI* reached the local model either.
`test_0110_access_guard.py` (labels at any depth, refusals before the backend, a model server on another computer, the
queue holding only cloud tasks even when forced, a changed setting applied to tasks not answered yet, the default and
the question once, the manifest, the cap, addresses, embeddings on another computer); `test_0110_mixed_check.py` (one
round, three readers, shown as one; no local model; a local model that cannot be reached; a local main model; a check
in a Claude chat read later on this computer); `test_0110_ledger.py` (rows on send only, by route; the share; the cap
stopping further reading; the CSV and the Documents endpoints); `test_0110_upgrade.py` (a 0.10 project opens
unchanged with its ledger backfilled once; on a local-only installation queued tasks leave; zips carry the settings;
a 0.10 zip asks once; the headless run's arguments and empty folder; the account kind from `claude auth status`);
`test_0110_connector.py`; `test_0110_page.py`.

**Not yet done.**
- The headless run with `--disallowedTools` and the empty working folder was tried only with the stand-in
  (`tests/fake_claude_cli.py`). Needs a real, signed-in Claude Code: does `/enlens-run` still work with those tools
  denied (it needs only Agent and the ENLENS tools), and does the version people run accept the flag?
- Whether a real `claude auth status` reports the plan, and under which field name; until then most people pick their
  account kind in the panel.
- A real local model reading restricted excerpts while Claude reads the rest (only stand-ins were used), and a person
  trying the Documents page, the import question and a mixed result with a real corpus.
- The cap is checked when tasks are made. A label pass by queue hands Claude Code batches of up to 20 at once, so a
  capped document can go over by one batch (a check by one round of excerpts).
- The roadmap's acceptance gates for 0.10 still stand (a fresh Mac and Windows account to a finished check).

## 0.10.2 (October 2026): the icon has its picture, and opens the new version

Two problems met right after updating to 0.10.1 on a Mac. No analysis changes: every answer still goes through the
quote check, a person can overrule it, and every result records how it was made.

**The icon has its picture, always.** The ENLENS icon was drawn when it was made, with the Python package Pillow;
without Pillow (a git copy installed without the `ocr` extra) it silently came out as a blank square on macOS and a
plain shortcut on Windows. The picture now ships with ENLENS (`gui/icons/ENLENS.icns`, up to 1024 pixels for the
Desktop at full size, and `ENLENS.ico`), drawn once by `tools/make_icons.py` from the same logo; Pillow is only a
fallback if the files are missing. An icon made without its picture is given it when ENLENS starts
(`launcher.repair_icons`): on macOS the ENLENS app (and only an app made by `--make-launcher`) gets `ENLENS.icns`
and its Info.plist names it, nothing else changes; on Windows, when the data folder has no `ENLENS.ico`, it is
written and the ENLENS shortcuts on the Desktop and in the Start menu are pointed at it. Linux already used
`logo.svg`.

**The icon opens the version that is installed.** After an update (`git pull`, `enlens update`, the install line),
the copy still running was the old version, and double-clicking the icon only showed it again: the new page files
(read from disk) with the old program, so Settings showed the old version number with the new layout.
- Double-clicking the icon while an **older** version runs now quits it, as *Quit ENLENS* would, and starts this
  version (`launcher.is_older`, `launcher.stop_older`; the log says so). When a check or another job runs in it, it
  is left alone and opened, because quitting would stop that work. A newer copy running is just opened.
- `/api/state` says which version is installed now (`installed_version`, read from the package on disk). When it is
  newer than the running one, every page shows *ENLENS X is installed, but Y is still running* with a *Quit ENLENS*
  button, and the version label in Settings shows *Y · X installed*. (A copy older than 0.10.2 cannot say this; the
  icon handles that case.)

Tests: 10 new (`tests/test_0102_icon_and_restart.py`): the icon files (valid ICNS with the 1024-pixel image, ICO
with five sizes, in the package data); the macOS app and the Windows shortcut get their picture without Pillow; a
blank macOS icon repaired, its start script and other apps untouched, and only once; blank Windows shortcuts pointed
at the picture (a stand-in for PowerShell); which running copy is older; quitting it only when nothing runs; two
real launches, the second quitting an "older" first copy and starting in its place; `installed_version` in the
state; the page files. Two 0.10.1 tests no longer pin the version number (the same fix as for the 0.10.0 tests in
0.10.1).

**Not yet done.**
- The repaired and the shipped icon were checked as files here, not shown by a real Finder or Windows Explorer.
  macOS caches icons: a repaired app is given a new date so Finder notices, but `killall Finder` may still be needed.
  The Windows repair (PowerShell setting `IconLocation` on the existing shortcuts) was tested only with a stand-in.
- Replacing an older copy was tested with two real launches on Linux, not from a real macOS or Windows icon.

## 0.10.1 (October 2026): Settings beside Theme and Quit, and the version in sight

A small polish release, and the first made with the new release workflow from start to finish. No analysis changes:
every answer still goes through the quote check, a person can overrule it, and every result records how it was made.

- **Settings moved to the foot of the sidebar,** in one short list with *Theme* and *Quit ENLENS*, under the line
  that says where text goes. The list above now holds only what you do with the documents (Overview, Documents,
  Explore the documents, Check hypotheses); what you set up for the app is in one place at the bottom, on the
  desktop and in the menu on a phone. *Theme* and *Quit ENLENS* are aligned with Settings (same icon width, padding
  and hover) instead of sitting as two small buttons. Settings still shows as the current page on every Settings
  tab.
- **The version on every Settings tab.** The title row of Settings shows *Version X.Y.Z*; clicking it opens
  *Technical → Where your data is*, which says how this copy was installed and how to update it. Before, the
  version was only in that card, three clicks away, so after `enlens update` there was no quick way to see whether
  the new version was running.
- **Fixed on the way: the release tests no longer break on every new version.** Three 0.10.0 tests had `0.10.0`
  written into them (the message after `post-install`, `enlens update` finding a newer release, and
  `tools/release.py check`/`notes`/`assets`), so the first thing any new tag did was fail its own release workflow
  at *Test and build*. They now follow the package's version, with the next patch as the "newer release".
- The release's CSS is in `gui/static/v0101.css` (colour tokens of `app.css` only; light and dark checked, and at
  390 px wide).

Tests: 5 new (`tests/test_0101_settings_and_version.py`): Settings, Theme and Quit together at the foot and Settings
gone from the list of features; Settings still marked as the current page; the version on the Settings page and
its link; `/api/state` and the page carry the version; the page files. The 0.9 test of the sidebar order no longer
expects Settings at the end of the list of features. Three tests in `tests/test_0100_setup_and_moving.py` follow the version (above).

**Not yet done.**
- Everything in the *Not yet done* of 0.10.0 still stands; in particular this is the first tag whose release
  workflow, draft and publish are to be followed through end to end (check *Actions → Release* after the push).

## 0.10.0 (October 2026): from GitHub to the icon in one line

Getting from the GitHub page to an ENLENS icon took eleven separate actions in 0.9.1, seven of them in a terminal
(git, Python, a venv, pip, `--make-launcher`, Claude Code, its sign-in). 0.10 is Phase 1 of the set-up roadmap, with
the parts of Phases 2 and 3 that live inside the app: one pasted line, then one button. No analysis changes: every
answer still goes through the quote check, a person can overrule it, and every result records how it was made.

**The one-line install.**
- `install/install.sh` (macOS, Linux) and `install/install.ps1` (Windows), attached to every GitHub Release with the
  release's version filled in. The line (`curl -fsSL …/releases/latest/download/install.sh | sh`, or `irm
  …/install.ps1 | iex` in PowerShell) gets uv unless it is there, downloads the release's wheel and checks it against
  the release's `SHA256SUMS`, installs it with `uv tool install` into its own Python 3.12 (uv-managed only, so a
  Homebrew upgrade cannot break it; no git, no venv, no pip, no administrator rights), with the `connector`, `fast`,
  `pdfminer` and `ocr` extras, and runs `enlens post-install`: it records how ENLENS was installed, makes the icon,
  repairs the Claude Code plugin, and opens ENLENS. Running the line again updates. `ENLENS_LOCAL_ONLY=1` and
  `ENLENS_HOME=` are built into the icon; `ENLENS_WHEEL=` installs a local build. The PowerShell script never calls
  `exit`, which would close the window `irm | iex` runs in.
- `installation.py`: how this copy was installed (`git`, `script`, `package`, `pip`), from a marker
  `<sys.prefix>/enlens-install.json` the installers write (a git copy needs none). *Settings → Technical* says it and
  how to update. `enlens post-install [--by script|package|pip|none] [--no-icon] [--open] [--home]`.
- `enlens update` follows the installation: a git copy pulls as in 0.8.2; a one-line install asks GitHub for the
  latest release, downloads its wheel, refuses it unless it matches `SHA256SUMS`, installs it with uv in the same
  place (so the icon and the plugin keep their Python) and runs `post-install` from the new version; on Windows, where
  a running program cannot replace itself, it gives the install line instead. A pip install is told about the line.
- **Releases.** `.github/workflows/release.yml` (the repo had no `.github/` and no workflow): a tag `vX.Y.Z` checks
  that the tag, `pyproject.toml`, `__init__.py` and the top CHANGELOG entry agree (`tools/release.py check`), runs the
  tests, builds the wheel, fills the version into the two scripts and writes `SHA256SUMS` (`tools/release.py assets`),
  tries the one-line install of that build on Linux, macOS and Windows runners (the connector must start and offer
  the queue tools), and uploads everything to a **draft** release whose notes are this entry with the install lines
  on top (`tools/release.py notes`). You check the draft and press Publish; the line always takes the latest
  published release. *Run workflow* by hand builds test copies without a release.

**Set up Claude, in one button.** On the first screen and in *Settings → AI*, *Set up Claude* does every Claude step
still open, in order, and skips what is done:
- Claude Code missing: it shows the command of Anthropic's native installer (`curl -fsSL
  https://claude.ai/install.sh | bash`; `irm https://claude.ai/install.ps1 | iex` on Windows) and runs it after you
  confirm, as a background job (`POST /api/claude-setup/claude-code`); a failure says so and links Anthropic's set-up
  page. `find_claude()` also looks for `~/.local/bin/claude.exe` (Windows).
- Not signed in: it opens a Terminal (macOS) or PowerShell (Windows) window, or the first terminal found on Linux,
  already running `claude` (`POST /api/claude-setup/sign-in`), and checks every few seconds until Claude Code says it
  is signed in; *I have signed in* checks at once, *Stop waiting* stops. No window: the line to type. ENLENS still
  never sees the login.
- The plugin: added straight away, with no second button. The checklist ticks each step as it is done.
- *Set it up yourself instead* keeps the three steps to type.
- **The plugin follows the installation.** When the plugin names another Python or another data folder (ENLENS moved,
  or was installed again), the app writes it again on start and runs the two set-up commands again, quietly, in the
  background (`claude_setup.repair()`); `post-install` and `enlens update` do the same. The Claude desktop app's
  connector entry is pointed at this Python when the one it names is gone (`mcp_server.repair_desktop()`).

**Move ENLENS to another computer.** *Projects → Move ENLENS to another computer → Download everything (.zip)*
(`GET /api/move.zip`): every project (each as its own project zip, `bundle.export_all`) and the settings, never a
saved Claude API key; quick looks not kept stay behind; projects used in place come along as copies. The new
computer's first screen offers *Import from another computer*, and *Import a project (.zip)* takes both kinds of zip
(`POST /api/projects/import`). Each project keeps its name (`name (2)` when taken). The settings come along only when
the computer has no project yet (a computer in use keeps its own, and its current project), and on a `--local-only`
installation never the choice of a cloud AI.

**Scanned PDFs: Tesseract offered, and found.** When a scanned page stays without text because Tesseract is missing,
the notice after adding documents, the Documents page and *Settings → Documents* say how to get it on this system
(Homebrew's `brew install tesseract`, the Windows installer the Tesseract project links to, `apt install
tesseract-ocr`), instead of "ask IT to install Tesseract". ENLENS now finds Tesseract where those installers put it
when it is not on the PATH (`ingest.find_tesseract()`; also used for highlighted copies).

**Usability problems fixed on the way.**
- *Check again* on the Claude Code checklist (and every `GET /api/claude-setup?refresh=1`) showed the status of up to
  half a minute before: the query's value is a list, so `refresh` was never seen. Signing in or installing Claude Code
  was therefore not noticed until the cache ran out.
- A Mac app started from its icon has no Homebrew folder on its PATH, and the Windows Tesseract installer does not add
  itself to the PATH: an installed Tesseract was reported missing. See above.
- After a scanned document, "turn it on in Settings" opened the *Checking* tab; the setting is under *Documents*.
- *Copy* on a terminal line (set-up commands, the Tesseract line) said "Paste it in Claude Code"; it names the
  terminal now.

Tests: 21 new (`tests/test_0100_setup_and_moving.py`): the installation kinds and marker; `post-install` (marker,
icon, plugin repaired with the stand-in `claude`); the plugin repaired only when it names another Python or data
folder, never when local only; the Claude desktop entry; `enlens update` from a release (up to date, waiting,
installed with uv, a wrong checksum refused, Windows, offline) and by kind; `install.sh` with stand-ins for uv and
curl (download, checksum, the uv command, `post-install`; a wrong checksum installs nothing; a local package and the
options; the raw script refuses without a version); the PowerShell script's shape; `tools/release.py` and the
workflow; *Set up Claude* through the API (the stand-in installer `tests/fake_claude_installer.py`, the sign-in window,
the plugin; a failed install; local only; `refresh=1`); moving everything (no key, a fresh computer takes the
settings, one in use keeps its own, local only); Tesseract found and offered; the page files. One 0.8.2 test now
expects the pip install's new message. `tools/dev_server.py --claude-install` shows the whole button with
stand-ins; `--no-tesseract` the Tesseract offer.

**Not yet done.**
- The one-line install was run for real on Linux only (uv, a managed Python 3.12, the icon entry, the marker).
  `install.ps1` was not run (no PowerShell in the build environment), and `install.sh` was not run on a Mac: the
  release workflow tries both on GitHub's runners when the tag is pushed; check that run before publishing.
- The install line works only once a release is **published** (`releases/latest`); the draft from the tag must be
  published first. Until then `enlens update` on a one-line install says it cannot ask GitHub.
- *Set up Claude* against a real Claude Code: Anthropic's installer, the sign-in window on macOS (`open -a Terminal`
  with a `.command` file) and Windows (`Start-Process powershell`), and `claude auth status` after signing in were
  tested only with stand-ins. Re-running `claude plugin marketplace add` / `install` after a move relies on both
  being idempotent, as tested with Claude Code 2.1.312 in 0.9.
- Packaged apps (dmg, setup.exe, AppImage), the in-app update button and signing (Phases 2 to 4) are for later
  releases; the marker already knows the kind `package`.
- Gate A of the roadmap (a fresh Mac and Windows account reach a finished check with the line and the button) is
  for a person to run.

## 0.9.1 (October 2026): link buttons readable on hover

- **A primary button made from a link stays readable under the mouse.** On the Overview, *Finish the set-up* (and
  *Set up Claude Code*) turned into an empty teal bar when hovered, most visibly in the dark theme; so did other
  link buttons such as *Add documents* on the first-run page. The general link hover colour (`a:hover`) outranked
  the button's own, so the text took the colour of its own hover background. Link buttons now keep their button
  colours (`a.btn:hover`, `a.btn-primary:hover`, `a.btn-danger:hover`, `a.btn-outline-danger:hover`).
- Tests: 1 new (`tests/test_090_subscription_first.py`): link buttons keep their colours on hover.

## 0.9.0 (October 2026): subscription first, exploring first

0.9 changes no analysis: every answer still goes through the quote check, a person can overrule it, and every result
records how it was made. It changes what a researcher meets first: the AI is Claude on their own plan, set up and
started from the app, and the app opens on exploring the documents, with checking hypotheses second.

**Subscription first.**
- A new installation answers with **Claude Code on the researcher's own Claude plan** (`backend: "claude_code"`,
  `allow_claude_code: true` by default). Nothing is sent before the researcher starts Claude Code (a button or
  `/enlens-run`); then only the passages inside the tasks it takes go to Anthropic. An installation that already
  chose a model keeps it when it is updated (its settings file names it). With `--local-only` the default stays the
  local model (`auto`) and Claude Code cannot be chosen.
- **Set up Claude Code** (first screen, *Settings → AI*): a checklist (Claude Code on this computer, signed in with
  your plan, the ENLENS plugin added) and one button that prepares the plugin and adds it to Claude Code itself, by
  running the two commands a person used to type (`claude plugin marketplace add …`, `claude plugin install
  enlens-run@enlens`; both tested idempotent with Claude Code 2.1.312). What only a person can do (install Claude
  Code, sign in once) is said plainly; *Set it up from a terminal instead* keeps the two lines. `enlens claude-setup`
  does the same from a terminal (`--print-only`: only print them). ENLENS finds `claude` on the PATH or where its
  installers put it; `ENLENS_CLAUDE` names it.
- **Start Claude Code.** Wherever AI work waits (a check, labels, theme names…) and in the sidebar's queue panel,
  *Start Claude Code* starts it in the background for that project (`claude -p "/enlens-run:enlens-run <project>"`,
  allowed only the four ENLENS queue tools and its helpers, run in the ENLENS folder). The page says *Claude Code is
  working on it*, with *Stop*; it stops by itself when nothing waits; *Stop* gives the batches it had taken back to
  the queue at once instead of after 30 minutes; a run that ends with a problem shows the end of its report. The
  first start adds the plugin if that was not done yet. Typing `/enlens-run <project>` in Claude Code still works
  and is shown one line below. ENLENS still never sees the Claude login. **Not yet done:** a run in a signed-in
  Claude Code from the button; the command line was checked against Claude Code 2.1.312 (the skill resolves as
  `enlens-run:enlens-run` with its seven helpers, with the model API blocked), and the whole path with a stand-in.
- *Save and test* on Claude Code says whether it is set up (and signed in) instead of always "working".
- The sidebar's privacy line on Claude Code is the normal case, not a warning: *Claude, on your plan · Only the
  passages of AI tasks leave this computer*.

**Exploring first, clear separations.**
- New **Overview** page, the start page of a project (and of the app): *Explore the documents* first (Search,
  Profile, Concepts, Themes, Read one document), *Check hypotheses* second (Check a hypothesis, Check several,
  Results). Each feature has one line on what it does, one on what it is for, whether it uses the AI, and what is
  already made in the project (a profile, a glossary, a set of themes, results). It also says which AI is in use
  and what is left to set up, and holds *Quick look at one document* (moved from the check page) and *Add
  documents*. `GET /api/projects/<p>/overview` gives the counts.
- The sidebar is ordered the same way: Overview, Documents, **Explore the documents**, **Check hypotheses**,
  Settings. Each feature carries an **AI mark**: filled *AI* (needs the AI: checks), dashed *AI* (works without it;
  the AI can add to it: Profile, Concepts, Themes), no mark (never uses the AI: Search, Documents, Results), with a
  legend under the list and a tooltip saying what the feature does.
- Above every feature's title: the part of the app it belongs to and its AI use (*Explore the documents · No AI
  needed*). One description of every feature (`static/features.js`) feeds the sidebar, the Overview and the titles.
- The welcome screen leads with exploring ("Explore your documents, and check what they say"); its first step is
  the AI (Claude Code, with *No Claude plan? Other options*: a local model, or no AI for now).

**Less clutter, fewer menus inside menus.**
- **Settings as five flat tabs**: *AI*, *Checking*, *Exploring*, *Documents*, *Technical*. In 0.8 the choice of the
  AI was folded inside *Advanced (for IT staff)* together with seven other sections; now it is the first tab, as
  four large choices (Claude Code, recommended; a model on this computer, with the local server as one choice inside
  it; no AI; the Claude API for a team key). Old links to a section open its tab. On the Claude Code route the
  Technical tab leaves out what only a local model uses (the second model, the context length).
- The sidebar shows the jobs box only when there are jobs, and the queue panel only when work waits or Claude Code
  is working; *Theme* and *Quit ENLENS* share a row.
- Profile: the explanation of what a passage is moved into *Technical details*.

**Usability fixes found on the way.**
- The check page's "Set up the AI model" link went to the first-run page even when a project existed; it opens
  *Settings → AI*.
- Switching projects from a theme or concept page returned to that page of the other project, where it does not
  exist; it opens the Overview (as from a result or a document).
- With Claude Code, the AI-labelling and references notes said the passages were sent "to the Claude API"; they now
  say Claude Code reads them on your plan.
- Settings links in Search, Documents and the check options pointed at *Settings → Advanced*; they name the tab.

Tests: 9 new (`tests/test_090_subscription_first.py`): the defaults (and local only), set-up with Claude Code missing
and with a stand-in `claude` (`tests/fake_claude_cli.py`), the run command's allowed tools, *Start Claude Code*
answering a project's queue and *Stop* returning its batches, the overview counts, the model test, and the order and
AI marks of the sidebar. A test never touches a real Claude Code (`conftest.py` points `ENLENS_CLAUDE` nowhere).
`tools/dev_server.py --claude-cli` runs the app with the stand-in.

## 0.8.2 (October 2026): readable heat grids, updating in place

- **The heat grids stay readable on hover.** On *Profile → Documents by goal/target* and on *Themes* (documents and
  codes by theme), the row under the mouse lost its colours: the row hover (`.row-link:hover .map-cell`) outranked
  the heat levels, so the darkest cells showed their white (light theme) or near-black (dark theme) numbers on the
  pale hover background, about 1.1:1, and could not be read. The levels now outrank the hover (`.map-table
  td.pf-cell.pf-lN`, the same for `th-`); the hovered row is still marked by its document cell and its empty cells,
  and a cell under the mouse by its outline.
- **The darkest cell in the light theme is darker** (`--heat-4`, a new token): its white numbers went from 3.3:1 to
  4.7:1 against the background. The dark theme is unchanged (4.7:1).
- **`enlens update`.** ENLENS installed once from a git copy (clone, venv, `pip install -e .`) now updates itself:
  `enlens update` fetches the new version from GitHub into the same folder and moves forward only; it reinstalls
  into the same Python only when `pyproject.toml` changed (keeping the extras already installed), refreshes the
  Claude Code plugin if one was set up, and says to restart the app if it is running. It stops, changing nothing,
  if files of the copy were edited by hand. `enlens update --check` only says whether a new version is waiting.
  The data folder is never touched. See the README, *Updating*.
- Tests: 7 new (`tests/test_082_update_and_grid.py`): the heat levels outrank every row-hover rule, the darkest cell
  has its token in all three theme blocks, and `enlens update` on real git copies (up to date, code only, new
  requirements, local changes, not a git copy).

## 0.8.1 (October 2026): Claude Code for every AI task

0.8 sent every AI button of the app to Claude Code, but three kinds of work still could not use it. They can now.

- **The SDG pack through the queue.** `enlens prepare split|extract|verify-vca|verify-claims|audit-vca` makes the
  pack's tasks (the options of `make-tasks`) and puts them in the queue; `/enlens-run` answers them. The pack's
  tasks still never enter the queue on their own: `make-tasks`, `run` and the file queue are unchanged, and the
  test that the pilot makes no new tasks still holds.
  - Routing (`routing.py`) knows the pack's kinds: extract on Sonnet (stepping up to Opus), split on Opus, verify and
    verify_set on Opus (both stepping up to the auditor). The reasons are in `docs/MODEL_CHOICE.md`. Settings'
    *AI model per task* has a row for each of them.
  - Audits (audit-vca, verify-claims) get the role "audit" (new column `tasks.role`). They are routed like a second
    opinion, to the auditor (or the `--model` given), and they keep that model: an audit never steps up.
  - A seventh helper, `enlens-extractor` (Sonnet), answers extract and split. The checker also answers verify and
    verify_set, and the auditor the audits.
  - The queue: batch sizes for the pack's kinds, which are handed out after the app's own work. A batch's system
    prompt now counts against the connector's 25,000-token cap (extract's holds the 169 targets, about 11,000
    tokens). The other kinds' batches are unchanged.
  - Groups are told apart by helper as well as kind and model. `next_tasks` takes `helper`, and `/enlens-run`
    passes it, so each answer records the helper that gave it.
- **Model tests with Claude Code.** *Compare a sample* of labels and the *Model test* no longer refuse Claude Code.
  Their tasks wait in the queue of a temporary copy of the project, which is removed afterwards
  (`taskqueue.answer_on_copy`), so nothing is stored. The model test answers each kind on its routed model, or the
  alias given.
- **Repeatable answers?** said nothing useful for Claude Code: it called the model directly and failed. It now says
  that Claude Code takes no seed.
- Tests: 8 new (`tests/test_081_claude_code_everywhere.py`), among them a check that every task kind has a model, a
  helper and a batch size on Claude Code. The fake Claude Code passes `helper` like the skill does.

## 0.8.0 (October 2026): Claude Code on your own plan, a model per task

0.8 lets a researcher use Claude Code, signed in with their own Claude plan, as the AI behind every ENLENS task, and
adds the tools to prove on the pilot which model each task needs (G1 to G7 of the 0.8 roadmap). It adds no new
exploring features. The 0.7 rules hold: every answer goes through the quote check, a person can overrule it, and
every result records how it was made. Four rules are added: the researcher runs Claude Code and ENLENS never does;
one queue feeds every AI; each kind of task gets the cheapest model that is good enough; checking itself does not
change.

**The task queue (G1).** *Settings → AI model service → Claude Code (your subscription)*, behind a confirmation
(the passages inside the tasks Claude Code takes are sent to Anthropic). Every AI button then prepares tasks
instead of calling a model: profile labels, concept links, theme names, references, checks, reading an excerpt
again, second opinions and other wordings of a concept. The page says what waits, for example *Waiting for Claude
Code: 120 passages to label · about 25 minutes*, with the command to type and a copy button. The progress moves as
answers arrive, and the result appears as before.
- Tasks in the queue are marked (`tasks.queued`). Tasks of 0.7 and of the SDG pack never are, so `/enlens-run` never
  answers the pack's work.
- A batch handed out is a claim (table `task_claims`: who took it, when, model, helper). Two sessions never get the
  same task, and a claim not answered within 30 minutes lapses: its tasks are handed out again.
- **A check by queue.** The search and the choice of excerpts run in ENLENS at once; only the model's steps wait
  (search words, the split into parts, the judging). Each step is taken when the answer before it arrives, in the
  app or in the connector, so a check finishes even when the app was closed meanwhile. Until then it is listed as
  *Waiting for Claude Code*. Stop withdraws it, as a stopped check leaves nothing behind.
- **The queue panel** (sidebar, under the jobs): per kind what waits, is being answered and is done; the model,
  helper and estimate; *Do first*, *Hold* / *Go on*, *Remove*; the command to type; and the privacy line. When the
  route is not Claude Code, *Answer them here instead* answers the queue with the AI model of Settings.
- The app's waiting jobs do not hold the model's turn, and the app reads the queue every few seconds.
- Command line: `enlens prepare label|link|theme|resolve|check`, and `enlens queue status|run|first|hold|go|withdraw`.
  `queue run --backend anthropic` answers the queue unattended (the shared installation).

**The Claude Code plugin (G2).** `enlens claude-setup` writes the plugin into the ENLENS data folder
(`claude-plugin/`, a marketplace of one plugin), checks that the connector starts and offers the queue tools, and
prints the two lines that add it to Claude Code (`claude plugin marketplace add …`, `claude plugin install
enlens-run@enlens`). Settings offers the same as *Prepare the plugin*. ENLENS writes nothing to Claude Code's own
settings, never starts Claude Code and never handles its login.
- `/enlens-run <project> [kind] [--parallel N]`: the orchestrator skill. It hands each group of tasks (kind and
  model) to a helper agent and reports what is done and what is left. It never reads a task itself.
- Six helpers, each limited to the connector's queue tools: `enlens-labeller` and `enlens-linker` (Haiku),
  `enlens-namer` and `enlens-reader` (Sonnet), `enlens-checker` and `enlens-auditor` (Opus). A task routed to
  another model goes to its helper with Claude Code's per-call model choice.
- The connector gains `queue_status`, `next_tasks` (a claim, the versioned system prompt once, each task's prompt,
  at most about 15,000 tokens a batch), `submit_answers` (every answer quote-checked; per task *stored* or
  *problems*) and `release`.
- The plugin's files were checked with Claude Code 2.1.312 (`claude plugin validate`, installed from the data
  folder: one skill, six agents, one connector). **Not yet done:** a run in a signed-in Claude Code, and a check of
  which model each helper actually ran on (G5). The skill is named so that its command is `/enlens-run`; if Claude
  Code shows it with its plugin's prefix (`/enlens-run:enlens-run`), autocomplete offers it on `/enlens-run`.

**Model routing (G3).** New module `routing.py`. Each kind of task has its own model on all three routes:
- Claude Code and the Claude API: labels and links on Haiku (stepping up to Sonnet), search words, splitting,
  theme names and references on Sonnet (to Opus), judging excerpts on Opus (to the auditor), second opinions by
  the auditor. The auditor is Opus, or Fable when *Let the auditor use Fable* is on.
- Local servers: a small model for labels and links (Settings, `local_small_model`) and the main model for the
  rest. With no small model chosen, the main model does everything and nothing steps up, exactly as in 0.7.
- **Stepping up, once.** A task goes to the stronger model when its answer's certainty (the lowest confidence it
  gives) is under 0.6, when two answers in a row were rejected (the third attempt goes to the stronger model), or
  when a person presses *Ask a stronger model* on a round of a check. Both answers are kept (`results.step`); the
  stronger model's counts. A person's own judgements stay. If the stronger model's answer does not pass, the first
  one stays. With local models the second readings come after the run, so each model is loaded once.
- *Settings → Advanced → AI model per task*: the model, what it steps up to and the helper per kind, a choice per
  kind, *Use the recommended models*, and (Claude API and local) *one model for everything, as in 0.7*.
- On the Claude API the second opinion comes from the auditor, so no second local model is needed.

**Time, limits and stopping (G4).** Claims are small (20 labels, 1 check) and lapse after 30 minutes, so a stop
costs at most one batch and the next `/enlens-run` continues. The researcher's own requests come first, then small
jobs, then the bulk. Estimates come from the measured seconds per task of each kind and model; before any are
measured the panel says so. When answers stop arriving the app says *Paused at 340 of 7,868 labels. To go on, type
/enlens-run Pilot in Claude Code.*

**Privacy and records (G5).** Choosing Claude Code shows what leaves the computer once, with a confirmation, and the
queue panel repeats it. `--local-only` hides the option and makes the connector refuse `next_tasks`. Each answer
records its route, helper, model as set for the helper, prompt version, whether it stepped up and when its batch was
claimed (`results.route`, `helper`, `step`, `claimed_at`). *How these results were made* shows them per kind, says
that Claude Code answers are not repeatable by seed, and counts the answers that stepped up.

**Proving it on the pilot (G6).** New module `evaluation.py`. `enlens acceptance queue --kind K --model M [--again]`
makes a copy of the reference workspace with that kind's sample tasks waiting for that model. The copy keeps each
model's answers apart from the others and from the pilot's. Claude models are answered with `/enlens-run "<copy>"`,
a local model with `enlens queue run`. `enlens acceptance score [--apply]` scores every run: labels by kappa against
f2, links against f3, theme names against a sheet written per model, references against f5, and checks against the
pilot's reference answers and a person's g6 sheet. It also measures repeatability (`--again`) and seconds per task.
It writes `acceptance/MODEL_CHOICE.md`, and with `--apply` makes the cheapest passing model the installation's
default. The team sets the pass marks first (`acceptance/pass_marks.json`). **Not measured yet:** the runs need the
filled sheets and real Claude Code sessions; `docs/MODEL_CHOICE.md` holds the empty report and the current
defaults.

**Carried over from 0.7 (G7).**
- *Cross-Doc in the docs*: no document refers to Cross-Doc users. The user tests note that round 8's testers were
  told they had used it, as a premise only.
- *Letter-spaced PDFs*: for the glossary and key terms, pieces such as "Elec tr oly ser" are read as one word
  when the documents write it whole at least as often and one piece is not a word of its own. The text, search and
  quotes keep the text as read. On the pilot the glossary loses its fragments ("Elec tr oly ser", "tr", "er", "ma",
  "pr") and keeps phrases such as "net zero", and the key terms hold no fragments.
- *Undo for concept links*: removing a link (*Not right*, *No, not the same*) has an Undo, as a rejected code has;
  `PUT …/concepts/links` takes `decision: "undo"`.
- *Theme numbers*: themes are numbered 1 to n in the order shown (`number`), with no gaps after a merge. The stable
  `theme_id` stays for links, edits and the FlexiConc export.
- *Word files*: `.docx` is read with the standard library: paragraphs, headings (Title, Heading 1 to 9), tables
  row by row, pages where Word marked them, and the title from the document properties. A Word file reads like its
  PDF (same text, pages and passages in the tests). Uploads, quick looks and folders accept it; *Open the original*
  downloads it.
- Comparing profiles waits for a later release.

**Tests.** 173 automated tests (21 new). The new ones play `/enlens-run` with a fake Claude Code through the
connector, in process and over MCP, with a wrong quote on the first try of each kind. They check every AI button by
queue, two sessions at once, a lapsed claim, a stop at a random point followed by a new session (every task answered
once, no claim left open), routing on the three routes (the fake Claude API and fake Ollama), stepping up once,
*Ask a stronger model*, local only, the plugin's files (and `claude plugin validate` when Claude Code is installed),
the connector starting as Claude Code starts it, the command line, the SDG pack (0 new tasks on the pilot, none in
the queue), an acceptance run scored end to end, and the G7 items. `tools/dev_server.py --claude-code` runs the app
with a fake Claude Code answering, and `--claude-code-paused` with none.

**Not in 0.8 yet** (the roadmap's gates): a run in a real, signed-in Claude Code; the team's confirmation of the terms;
the G6 runs and pass marks; and the test with two or three real researchers.

### Compatibility

- New columns, added when a project is opened: `tasks.queued`, `queued_at`, `claimed_by`, `claimed_at`, `step`,
  `again`, `forced_model`; `results.route`, `helper`, `step`, `claimed_at`; `hypotheses.queue`; `user_claims.stage`.
  New table `task_claims`.
- New settings: `allow_claude_code`, `use_fable`, `task_models`, `local_small_model`, `routing` (on). On the Claude
  API, search words, splitting, labels and the other kinds now use their own model. `anthropic_model` is the model
  for judging excerpts; switch `routing` off for one model everywhere.
- The SDG pack is unchanged: its tasks are never routed and never queued.
- Prompts are unchanged (`check-v4`, `label-v1`, …).

## 0.7.0 (October 2026): explore the documents; Cross-Doc SDG Explorer replaced

0.7 builds the whole design roadmap (F1 to F8, reproducibility and testing) so that ENLENS does what people used the
Cross-Doc SDG Explorer for. Its outcomes are rebuilt with ENLENS's own parts (keyword index, optional embeddings,
model tasks with checked quotes, review screens); SpanBERT, fastcoref, SciCo, PreSumm, FAISS and Integrated Gradients
are not ported. The core stays light (pydantic, pypdf, openpyxl; numpy with `fast`, pdfminer and OCR as extras). The
SDG pack is untouched: on the pilot, `make-tasks` for every SDG kind creates 0 new tasks.

New pages under **Explore the documents**, and what they replace:

- **Search (F1)**, for Cross-Doc's concordance and token strip: any / all / phrase / near (N words), exact words,
  reference lists on request, per-document counts first, sort by document or by the words before or after, clickable
  words (Shift-click: a phrase), *other forms in the documents* (words the stemmer keeps apart, e.g. *commuters*),
  words nearby (window 2–10, by count or by PMI), Excel/CSV, a check started from a line, search by meaning.
  `textutil.token_spans` gives the tokenizer's words with offsets, so search and checks use one rule.
- **Profile (F2)**, for SDG-BERT's labels: a keyword (and meaning) pass on adding documents gives a provisional
  profile in seconds; the AI pass (task `label`, prompt `label-v1`) confirms codes with a quote and a reason, and says
  how many keyword codes it confirmed, did not confirm, and added. Count by target or goal (`sdg_goals`, 17 codes, is
  bundled), grids, a person's labels (agree, change, reject, add; Undo), calibration, a second-model comparison.
- **Concepts (F3)**, for global coreference and SciCo: a glossary by C-value (running heads and page furniture left
  out), Schwartz–Hearst abbreviations, wordings close in meaning, links judged by the AI (task `link`) and by people,
  concept cards (wordings, documents and first place, lines, related concepts), wordings proposed by the AI that a
  person can accept or refuse for good.
- **Themes (F4)**, for clusters and their summaries: deterministic spherical k-means on embeddings or terms,
  c-TF-IDF key terms, names by the AI with checked quotes (task `theme`), rename / merge / move kept as reviews, grids
  by document and by code, Excel. 2 to 60 themes; a small project gets about three passages a theme at least.
- **References (F5)**, for fastcoref/LingMess: chains followed by the AI window by window (task `resolve`); checks
  (prompt `check-v4`) say what a quote's "it" or "they" refers to, and flag quotes that open with a pronoun and do not.
- **Key terms and reasons (F6)**, for keyphrases and token attributions: key terms per document and passage, the words
  that found each excerpt and each keyword label, the AI's reason with every label.
- **Highlighted copies (F7)**, for `pdf_highlight_post.py`: PDF highlight annotations with exact boxes (pdfminer),
  whole lines (pypdf) or OCR, a note for quotes not placed, HTML copies for other documents; per document, per
  answer (zip) and per document column of the evidence map.
- **Quick look and FlexiConc (F8)**: one document in a temporary project (kept or discarded; trash after 7 days), and
  the project as Cross-Doc's FlexiConc SQLite (`documents`, `sentences`, `chains`, `clusters`, `embeddings`), from the
  Projects page or `enlens export-flexiconc`.

**Reproducibility.** Every model request carries a seed (setting `seed`, 42) at temperature 0; every answer records
the model, its digest (Ollama) or file (LM Studio), the prompt version, the seed and the settings; runs warn when any
of these changed since the last run; *Settings → Advanced → Repeatable results* (and `backend-check --repeatable`)
tests whether a server gives the same answer twice; every Excel download ends with *How these results were made*.

**Also new.** Settings *Exploring the documents* (`profile_framework`, `themes_k`); codebooks marked as aims a text
can help or hinder; the CLI commands `search`, `profile`, `terms`, `concept`, `themes`, `resolve`, `annotate`,
`export-flexiconc`, `acceptance`; the connector tools `search_corpus`, `document_profile`, `find_concept`; benchmark
kind `label`; 38 API endpoints (docs/API.md).

**Measured on the pilot** (38 documents, 8,778 body passages; this computer, no model): the passage index 3 s; a
search under 1 s (median 0.35 s over the 20 most frequent terms, and hit counts equal to a case-insensitive regular
expression for all 20); the keyword pass 12 s; the glossary 22 s (6,000 terms, 87 abbreviation links, 83 concepts);
themes by words about 40 s; the FlexiConc export 13 s. The keyword pass puts 62% of the codes of the pilot's
extraction answers among a passage's top 8 candidates (a proxy for the F2 recall measure).

**Not measured yet** (they need people or a real model): the acceptance measures of F2 to F7 (`enlens acceptance
samples` writes the sheets; the team sets the pass marks first), and the quality of the AI passes with a local model;
the tests run against a stand-in model.

**Tests.** 152 automated tests (19 new for 0.7: offsets, concordance against regular expressions, abbreviations,
running heads, k-means determinism, highlight boxes inside the page, the FlexiConc layout read back, retries after a
wrong quote for every new task kind, the new CLI commands and API endpoints). Two simulated first-time users (round
8, see docs/USER_TESTS.md) found the problems fixed before release: listed there.

## 0.6.1 (October 2026): reasoning within a time limit

A reasoning model could take more than 1,800 seconds on a check of a single document. For example, qwen3.5:9b
writes about 20 tokens a second, may reason for longer than its allowance of 4,096 tokens, then loses its answer
to the output cap and is asked again, up to three times, for every step of the check. 0.6.1 bounds that time.

- **Reasoning only when judging** (`think: "judging"`, *Settings → Advanced → Reasoning: Only when judging
  excerpts*). The model reasons when it judges excerpts: the check itself, *Ask the AI to read this again* and the
  second model. It does not reason when it splits a hypothesis or proposes search words. Those calls stay as fast
  as with reasoning off. Ollama's `think` is a per-request option, so switching it per step does not reload the
  model.
- **A reasoning budget** (`think_budget`, default 1,500 tokens; 0 = no limit). When a model is still reasoning at
  the budget, ENLENS stops that request and asks again without reasoning, giving the reasoning so far as notes. The
  model must still quote only from the passages, and every quote is checked as before. At 20 tokens a second, a
  judgement then takes at most about 75 seconds of reasoning, and an answer is never lost to the output cap. The
  budget applies whenever reasoning is on (`judging`, `on`, or the model's default).
- The progress panel says when the budget was used up ("answering from its notes now"). The model's statistics
  record `thinking_tokens` and `budget_reached`.
- The automatic context length makes room for the budget twice: once for reasoning, once as notes. With
  `judging`, 8 excerpts per check and a budget of 1,500 tokens, it is 12,288 tokens; with reasoning off it stays
  8,192.
- Command line: `--think on|off|judging` and `--think-budget N` (default 1500) on every model command, so
  `enlens benchmark … --think judging` compares a model with and without reasoning on the pilot's tasks.

Whether reasoning helps depends on the model. Small models do not always judge better with it, and it can make
copying quotes word for word worse. Run the test with `--think off` and `--think judging` before relying on it.

## 0.6.0 (October 2026): look before checking, a second opinion, and an icon to start it

0.6 builds the fifteen features agreed after 0.5.1 and adds an icon that starts the app without a terminal. Through
all of them the owner's standing requirement holds: the local model gets as much of the computer as possible.
ENLENS loads no model of its own, makes one model call at a time, keeps heavy tools optional, streams files, and
runs OCR at low priority on one thread.

Two simulated first-time users tested it: a labour sociologist with ten goals covering the new features, then,
after the fixes, a public-administration researcher on the parts that had caused trouble.
- "It is obvious what to do": 7/10 and 7/10.
- "It is obvious what is happening and what the result means": 7/10 and 8/10.

0.5.1's last round gave 8/10 and 6/10. Both testers' findings were fixed (see docs/USER_TESTS.md).

### Model choice and memory

- **Default model.** When no model is chosen, or the chosen one is not installed, the app picks one the server
  already holds in memory (Ollama `/api/ps`, LM Studio `/api/v0/models`), so nothing extra is loaded. Failing that,
  it takes the most recently pulled model, then the first in alphabetical order. The command line does the same,
  and *Test the AI model* says when it fell back.
- **Context length `auto`** (the new default). The app uses the smallest of 8,192, 12,288, 16,384 and 32,768 tokens
  that holds the largest task the settings can produce. That is 8,192 for 8 excerpts without reasoning, which
  frees about 1.2 GB of memory for qwen3:8b compared with 16,384. The length stays the same between requests, so
  Ollama never reloads the model. A request that reads more excerpts at once gets a length that fits, and the
  command line's `run` fits the largest pending task. Settings files of 0.5 hold the old default 16,384: they are
  read as `auto`. A number chosen in 0.6 is kept.
- **Unloading.** `OllamaBackend.unload()` frees a model at once (`keep_alive: 0`). LM Studio and other
  OpenAI-compatible servers have no standard way to unload a model, so there it does nothing.

### Documents

- **Paragraphs and headings** are found when a document is added, without changing its stored text (the SDG pack
  reads exactly the same text and passages as before).
  - Text and web pages: paragraphs are blocks between blank lines, numbered as in 0.5.1.
  - PDFs: a new paragraph starts at each page, at a vertical gap or an indent (positions read in the same
    extraction pass), after a short line that ends a sentence, and at a numbered section.
  - Headings: `<h1>`–`<h6>` in web pages, `#` lines in Markdown, and short lines without closing punctuation
    elsewhere.
  - Quotes in PDFs are cited as "page 2, paragraph 3". Excerpts carry `breaks`, so the app shows their paragraphs
    and bold headings ("…2024 Summary. Remote work…" no longer runs together).
  - Documents added earlier have no layout and look as before.
- **Open the original.** `GET …/documents/<id>/file` serves only the file recorded for the document, resolved
  against the project folder when needed, and streamed. A PDF opens at the page. A text file opens with the quote
  highlighted. A web page is served sandboxed (no scripts, no internet, no access to the app) and scrolls to the
  quote in browsers that support text fragments. When the file has moved or changed, the response says so plainly
  and shows the text the app read.
- **Scanned PDFs.** With the extra `ocr` (pypdfium2, pillow) and the program Tesseract, pages with less than 30
  characters of text are read by OCR. Each page is rendered alone at 200 dpi and freed afterwards, and Tesseract
  runs with one thread at low priority. The settings are `ocr` (auto or off) and `ocr_lang`. The Documents list
  says "Scanned: text recognised (OCR)", or "Scanned: no text. Ask IT to install Tesseract to read it."

### Checks

- **Look before checking** (`POST …/prepare`): the parts the AI would split a hypothesis into and the extra
  search words it proposes, to edit before the check. `check_hypothesis(…, parts=, terms=, edited=)` then skips
  those model calls and records what the person changed (`options.prepared`).
- **About another group.** The prompt `check-v3` lets the AI add a `scope_note` per excerpt ("about fully remote
  workers, not hybrid"). Such an excerpt supports a hypothesis at most partly; the app applies that rule when it
  stores the answer. This costs no extra model call. The SDG pack's prompts are unchanged.
- **Read one excerpt again** (`POST …/claims/<id>/reread/<passage>`). The AI grades the excerpt alone, with the
  person's comment as a hint, and says why. Its earlier judgements are kept (`ai_history`), and a person's own
  judgement still counts.
- **The second sorting pass is off by default.** It re-sorts the best 3 × k candidates by how closely they word
  the hypothesis, without a model. It was evaluated on the pilot first, with 178 VCA claims that have readable
  cited sources (`tools/eval_second_pass.py`). It brought slightly fewer excerpts from the cited sources into the
  top k: 147 instead of 154 at k = 8, and 125 instead of 126 at k = 6. Variants with other weights did not do
  better, so it is an Advanced setting (`second_pass`) and off, as the handoff asked ("keep it only if it does not
  get worse").

### Results

- **Evidence map** (`GET …/map`; *Show as a map*). One row per hypothesis and one column per document, with
  symbols as well as colours. It flags answers that rest on one document, and documents that decide answers
  (leaving them out would change those answers). The all-results Excel file gains a *Map* sheet.
- **Calibration** (`GET …/calibration`; in Settings next to the strictness): how often the person agreed with the
  AI at each band of AI certainty. After 20 judgements it suggests the lowest strictness from which they agreed
  at least 80% of the time ("Use 70%"). An excerpt that was read again is compared on the AI's first judgement.
- **Documents added since a check.**
  - The Results list gets a tag "documents added since".
  - The result page says how many documents were added and how many have matching excerpts.
  - *Read them* reads those documents as a further round. The check is not run again, so reviews are kept.
  - *Read the new documents for all N* does this for every result in one job.
- **A second AI model** (setting `second_model`; `POST …/second-opinion`). Another local model grades the
  excerpts already read, with the same prompt. The main model is unloaded first and the second one at the end,
  so two models are never in memory together. Its judgements are stored apart (table `second_opinions`) and never
  change an answer. Cards show "Second AI model: Contradicts (70%), disagrees", and *Next to review* goes to
  disagreements first. The Results list gets "models disagree on N", and Excel gets columns for it.
- **A project as one zip** (`GET …/export.zip`, `POST /api/projects/import`, `enlens export-project` /
  `import-project`). The zip holds a consistent copy of the database (SQLite's backup API), `config.json`, the
  codebooks, `uploads/`, and the original files kept outside the project. It is written to a temporary file and
  streamed. Import unpacks with the zip-slip guard and a size budget, and points the documents at their files.

### Starting without the terminal

- **`enlens-gui --make-launcher`** puts an ENLENS icon on the Desktop:
  - macOS: an app, also in ~/Applications;
  - Windows: a shortcut that runs `pythonw`, also in the Start menu;
  - Linux: a menu entry.

  The icon calls the Python ENLENS was installed in, so another `enlens-gui` earlier on the PATH cannot get in
  the way.
- **Double-clicking the icon** runs `enlens-gui --launcher`. If ENLENS is already running, it opens it again.
  Otherwise it starts the app in the background, writes its output to `logs/enlens.log`, starts the Ollama app
  when the model service is Ollama on this computer and not running, and opens the browser.
- **Quit ENLENS** in the sidebar (`POST /api/quit`) stops the app. It asks first when a check is running, and
  stopped checks clean up before the app exits.
- Tested on Linux, where the icon was built, run and run again. On macOS and Windows only the icon files were
  checked; a trial on those systems is pending.

### Fixes and smaller changes

- A request body that no endpoint read could be taken for the start of the next request on the same connection.
  Unread bodies are now drained.
- From the user tests:
  - a judged card keeps its place on the screen and says where it moved;
  - *Next to review* moves forward through disagreements, excerpts about another group, then those that count;
    *Next disagreement* cycles through the disagreements;
  - a *Table* view lists every excerpt read with the AI's, your and the second model's judgement;
  - the second model is also compared with your own judgement;
  - marking the sentence you mean waits for your judgement instead of recording agreement;
  - a re-read's hint can be saved as your comment, and the app warns that the AI may simply follow it;
  - every card of a split hypothesis names its part.
- A comment saved without a judgement is a comment, not "you agreed with the AI".
  `PUT …/judgements/…` with `{"verdict": null, "note": …}` keeps it. *Go back to the AI's judgement* now keeps
  the comment, as it says.
- `reset_corpus` now also removes paragraph rows, which were left behind before.
- Files are checksummed in chunks; a large PDF is no longer read into memory to compute its checksum.
- The progress of short jobs lists only the steps they make.

### Compatibility

- New columns and tables are added to existing projects when they are first opened (through `MIGRATIONS`):
  - columns `paragraphs.page`, `documents.ocr_pages`, `documents.scanned_pages`, `verifications.scope_note`,
    `verifications.ai_history_json`, `verifications.reread_json` and `hypotheses.docs_checked_at`;
  - tables `headings` and `second_opinions`.
- Task kinds `reread` and `second`, both using the prompt `check-v3`. The `check` prompt is now `check-v3`;
  results record it.
- The SDG pack is byte-identical to 0.5.1: `clean_page`, `tokens_v1`, the sentence regex, its prompts and its
  answer schemas. A fingerprint of these, and of the text, pages and passages of a test corpus, is unchanged.
- The API additions are listed in docs/API.md ("New in 0.6").

## 0.5.1 (October 2026): an app for researchers who don't program

0.5.0 made ENLENS a local hypothesis checker; 0.5.1 makes its app clear to a social scientist who has never
programmed, using it for the first time on a computer someone else set up.

It was tested that way five times by simulated first-time users (sociologists and a public-administration researcher who
had never programmed), each round fixing what they found (the fixes after the fifth test were checked with scripted
browser flows). "It is obvious what to do" stayed at 8/10; "it is obvious what is happening and what the result
means" went from 4/10 to 6/10. Most of the remaining distrust was about the stand-in AI's wrong judgements in the
test setup, which the app let the testers catch and correct.

- Plain language on every working screen ("excerpt", "judgement", "AI certainty", "strictness", "Mixed evidence");
  model names, ids, tokens and CSV/JSON only under *Technical details* and *Settings → Advanced (for IT staff)*.
- One consistent story on a result: the answer, the documents it rests on (named), who says what, and the evidence
  list always agree; an unreviewed answer is shown as *the AI's first reading*; a caution when it rests on a single
  document or on one or two unchecked judgements; for split hypotheses, which part decides the answer.
- Reviewing like a co-coder: *Agree with the AI* / *Judge it differently* (saves at once, with Undo), comments,
  *Mark the sentence you mean*, *Next to review* (judgements that count first), place kept while cards move.
- Strictness has one home (Settings), says honestly that the AI's certainty is its own estimate, applies to all
  results, and reports which answers and counts changed; *Back to normal (60%)*.
- Looking harder says what it found ("Just now: 5 more excerpts read…"), marks new excerpts, shows the words of each
  search, and says when everything that matches has been read. A search with other words reads only excerpts that
  contain them.
- *Check several* starts as soon as hypotheses are pasted and ends with each answer listed, in the order typed.
- The cloud option sits apart, behind a confirmation; `enlens-gui --local-only` (or `ENLENS_LOCAL_ONLY=1`, or a file
  `local_only` in the data folder) removes it for good.
- `tools/dev_server.py --fresh-user` shows the app as a new user finds it, with a demo corpus on remote work.

### New in the results

- **Your own judgements**: agree with the AI's judgement of an excerpt, change it, comment on it, and point to the
  sentence you mean. Your judgement replaces the AI's in the answer, the counts and the exports, always counts, and
  is kept next to the AI's; the result shows how much you reviewed and how often you agreed with the AI.
- **"Only uncertain evidence"** (`uncertain`): excerpts were judged, but none as surely as the strictness asks. Before,
  this showed as "nothing found".
- **Who says what**, from the same rule as the counts: a document is supporting if one of its counted excerpts
  supports, partly supporting only if none does, contradicting if one contradicts (so it can be on both sides).
- **Locations you can cite**: pages for PDFs, paragraphs for text and web pages ("quote in paragraph 6 of 8"), and a
  document view by page or paragraph that opens at the highlighted quote.
- **Excel downloads**: a summary sheet (one row per hypothesis) and every excerpt read, with who judged it, the AI's
  own judgement and certainty, the quote and who chose it, where it is, comments and notes; local dates.
- Text files take their title from their first line.

### Compatibility

- Status texts are the app's plain words ("Supported by your documents", "Mixed evidence", …); new status
  `uncertain`. Status codes are unchanged.
- New columns (`verifications.user_*`) and a `paragraphs` table are added to existing projects on first open.
  Paragraph locations apply to documents added from 0.5.1 on; older ones show "about 40% into the document".
- `continue_check` / `more_passages` with `terms` read only passages that contain at least one of the terms.
- The API gains `PUT …/claims/<id>/judgements/<passage_id>`, `…/export.xlsx`, `?view=blocks` on documents and
  `local_only` in the state; see docs/API.md.

### Suggested next steps (from the user tests)

- Preview and edit the split into parts, and the AI's extra search words, before a check runs.
- Flag excerpts about another group than the hypothesis names (fully remote vs. hybrid, all ages vs. young).

## 0.5.0 (October 2026): a local-first hypothesis checker

0.4 checked single SDG claims, by default through the Claude API, in a Streamlit app. 0.5 checks **any hypothesis**
against your own documents, **locally by default**, in a new dependency-free app. The SDG / value chain assessment
pipeline of the green hydrogen pilot is kept as an optional pack and gives the same results as 0.4.

### Hypotheses

- **Decomposition**: a hypothesis can be split by the model into 2–5 claims that must all hold; each is searched and
  graded on its own and the verdict combines them (a contradicted part makes the hypothesis contradicted).
- **"Contested"**: support and contradiction above the threshold together (shown as *Mixed evidence* from 0.5.1).
  In 0.4 a single supporting passage made a claim "stated by a source" however many passages refuted it.
- **Evidence balance**: documents supporting / partly / refuting, and a lean from −1 to +1.
- **Rounds in the app**: *Read more passages* and *Search again with other terms* (before, only the connector could).
- **Show in context** (neighbouring passages), **notes** on a check, **remove one document** (past checks keep their
  evidence), a **document viewer**.
- **Batches**: one hypothesis per line or a CSV (comma, semicolon or tab; `hypothesis`, optional `framework`, `code`),
  in the app and with `enlens batch FILE --out results.csv`.
- **Frameworks**: optional codebooks a hypothesis can be tagged with. The 169 SDG targets ship as one; add your own as
  a CSV (`code, description[, group, group_name]`) per project or for all projects.
- Generic prompts (`check-v2`, `expand-v2`, new `decompose-v1`); the pack's prompts are unchanged.
- 0.4 checks are migrated into the new `hypotheses` table on first open.

### Local first

- **Model servers found automatically**: Ollama, LM Studio, llama.cpp, Jan, vLLM (`enlens detect`; backend `auto`, the
  new default in the app and on the command line).
- **OpenAI-compatible backend rewritten**: streams (progress, stall detection, Stop), sends the answer's JSON schema and
  falls back to `json_object` or no format, has `check()` and `models()`, and turns network problems into plain
  messages. In 0.4 it sent only `json_object`, which LM Studio rejects.
- **The Claude API is opt-in**: the app uses it only after *Allow cloud models* (with a notice that passages leave the
  computer); on the command line only with `--backend anthropic`.
- **Semantic search with local embeddings** (optional): Ollama or OpenAI-compatible embedding models, vectors stored in
  the project, keyword and semantic rankings fused (reciprocal rank fusion). `enlens embed`, or *Build semantic index*.
- **Multilingual search**: the tokenizer keeps letters of every language (0.4 turned "économie" into "conomie").
- **The app** (`enlens-gui`, now http://127.0.0.1:8765) is a standard-library HTTP server with a static page: no
  Streamlit, no CDN, no fonts or analytics from the internet. A token per run, Host and Origin checks (no DNS
  rebinding, no cross-site requests), a strict Content Security Policy. `--host 0.0.0.0` serves the network only by IP
  address and hands the token out only in the link printed in the terminal.
- `<think>` blocks of local reasoning models are ignored when reading answers.

### The app

Redesigned from scratch (designed and built by a Fable 5.1 sub-agent against `docs/API.md`): a guided first run
(project → documents; the model is set up once under Settings), a persistent indicator of where text goes, live progress per claim with the model's
activity, a result page built for auditing (verdict, balance, per-part evidence with the verified quote highlighted,
weak grades marked, found by keywords / meaning), history with filters and threshold, batches, sources with quality
warnings and the semantic index, settings incl. frameworks and *Test a model*. Light and dark themes, keyboard
accessible, works down to 380 px wide, no external resources. Long work runs as background jobs that can be stopped.

### Faster

Measured on the pilot workspace (38 documents, 11,312 passages):

| | 0.4.1 | 0.5.0 |
| --- | --- | --- |
| First check (builds the keyword index) | 3.4 s | 1.4 s |
| 30 further checks (offline baseline) | 1.5 s | 0.6 s |
| History of 32 checks | 97 ms | 3 ms |
| Export of all checks | 180 ms | 10 ms |
| `make-tasks verify-vca` | 32.7 s | 3.2 s |
| `make-tasks extract --per-target 6` | 5.0 s | 1.4 s |
| `screen` | 12.4 s | 4.8 s |
| Tokenising the corpus | 3.0 s | 0.9 s (pack) / 1.2 s (hypotheses) |

How: BM25 as an inverted index (a query touches only passages containing its terms; scores bit-identical to 0.4), one
index per set of sources instead of one per VCA claim, per-thread SQLite connections with `synchronous=NORMAL`, indexes
on verifications/tasks/claims, history computed in four queries, a translate-table normaliser, cached stemming,
binary search for page numbers, a thread-safe index cache per corpus state.

### The SDG pack stays as it was

The pack keeps 0.4's tokenizer, sentence splitter and prompts. On the pilot, `make-tasks verify-vca` and
`make-tasks extract --per-target 6` queue no new tasks, the tokens of all 8,778 body passages, the BM25 rankings, the
per-target selection and all 11,312 screen scores are identical to 0.4, and `load-vca` and `match-sources` give the
same results.

### Defects fixed

Found by an independent review of 0.4.1 (each confirmed with a reproduction; regression tests added):

High
- A zip named `...zip` (for example inside an uploaded zip) unpacked into the workspace itself and could overwrite
  `enlens.sqlite` and `config.json`, destroying the project.
- The Turkish capital "İ" shifted every quote offset after it and crashed quote checking when a quote ended at the
  end of a passage; the task stayed pending, so every later `run` stopped at it (also `import-results`,
  `check-results`, the connector's `submit_grades`).
- Re-splitting a justification left the old claim's grades under the same position id (`6.4#1`), so the report showed
  a new claim as supported by quotes graded for another.
- Re-answering an extraction task (`refresh`) undid reviewer decisions; rejected claims came back and never returned to
  the review queue.

Medium
- A failing answer deleted the earlier valid claims of an extraction task (the deletion was committed).
- Two zips with the same file name (from different folders) overwrote each other; one corpus was silently lost.
- The app's *Remove all documents* on a linked pilot also deleted all extracted claims and VCA verifications (now
  refused while pipeline results exist).
- `ingest` held the database write lock for the whole run; checks in the app or connector failed with "database is
  locked" (now one transaction per document).
- `export-tasks` numbered batches by count, so after a batch file was removed the next export overwrote another.
- `tools/pdf_to_text.py` deleted a sources folder called `enlens_text`, and lost one of two PDFs with the same name in
  different subfolders.
- `make-tasks verify-vca` rebuilt the BM25 index for every VCA claim, inside the write transaction (≈12 minutes with
  `--beyond-cited`).
- `review-import` failed on CSVs saved by Excel (byte-order mark, Windows-1252); so did manifests.
- `refresh KIND --model M` switched audit tasks to the main model, so audits compared a model with itself.
- The claim checker's passage index could go stale after removing and re-adding documents (keyed on counts).

Low
- `match-sources` deleted links added by hand (now kept with method `manual`).
- The same claim checked twice within a second raised an IntegrityError (ids were text + second).
- The connector's `create_project` left an empty project behind when the path was mistyped.
- Quotes were rejected when the source had decomposed accents or soft hyphens.
- The zip-slip guard was a string-prefix check (`../src_evil/` escaped a folder `src`).
- Reports of one organisation from different years were merged as one reference.
- Invalid influence values in review imports were stored.
- A results line that is valid JSON but not an object crashed `import-results` and `check-results`.
- The saved API key file was briefly readable by other users.
- Nested zips had no size limit (now one 8 GB budget per ingest).

Found while rebuilding:
- The claim's own words were meant to count double in the search; BM25 ignored repeated query terms, so they did not.
- The tokenizer dropped accented and non-Latin letters, and stemmed inconsistently ("stress"/"stresses",
  "price"/"prices" never matched).
- `backend-check --backend local` crashed (no `check()`); local-server network errors surfaced as tracebacks.
- `check` and `run` with `--backend ollama` used the Claude model name stored in `config.json` ("Ollama has no
  model claude-opus-5-5").
- Re-storing an extraction deleted stated interactions with a `LIKE` prefix that also matched other tasks
  (passage numbers ≥ 10,000; `_` in ids).
- One unreadable file aborted a whole ingest, and nothing of that run was saved.
- A failed capability lookup was cached, so Ollama's reasoning setting was ignored after Ollama started late.
- The checker's index cache was cleared on every miss (projects evicted each other) and was not thread-safe.
- File names in the documents table kept Windows paths.

A second review of the 0.5 code before release found and fixed twelve more (among them: parallel jobs failing with
"database is locked" under deferred transactions, `--host` handing out the token, path checks on framework deletion
and uploads, Stop not reaching the Claude API, semicolon CSVs, overlapping ingests).

### Compatibility

- `enlens-gui` no longer needs Streamlit; the `gui` extra is empty. New extra `fast` (numpy).
- Default backend is `auto` (local). For the 0.4 behaviour pass `--backend anthropic`. Settings of a 0.4 install that
  used the Claude API with a key keep it (cloud allowed); otherwise the app starts local.
- Status texts: "Stated by a source" is now "Supported by a source"; new status `contested`.
- `claimcheck.check_claim`, `result`, `history`, `open_check`, `submit_grades`, `more_passages` keep their signatures
  (history rows gain `hyp_id`, `parts`, `lean`); `gui.core` re-exports `home`.

### Suggested next steps (not in 0.5)

- Pick the default local model by recency (Ollama reports when each model was pulled) instead of alphabetically.
- An evidence map after a batch: hypotheses × documents, to spot verdicts that rest on one source.
- Export and import a project as a zip, to back up or share a corpus with its checks.
- Local OCR for scanned PDFs (ocrmypdf) during ingest.
- A local reranker (cross-encoder) after the hybrid search.
- A calibration view: your agreement with grades at each confidence, to set the threshold.
- Re-check hypotheses whose verdict may change after new documents are added.
- Grade with two local models and flag disagreements.
