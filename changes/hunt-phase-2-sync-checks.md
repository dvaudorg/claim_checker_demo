### Fixed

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
- **A colleague's file no longer puts its version in place of a third colleague's version kept beside yours by saying it
  had held it:** it comes in beside it, each under its own name.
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

### Safer

- **Which versions of a colleague's check a copy holds no longer depends on the order the files were brought in.** A
  state-machine test of the merge (the nightly hunt) checks this on every run, without the exceptions it needed until
  now.
