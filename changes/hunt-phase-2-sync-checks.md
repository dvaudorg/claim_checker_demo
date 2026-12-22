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

### Safer

- **Which versions of a colleague's check a copy holds no longer depends on the order the files were brought in.** A
  state-machine test of the merge (the nightly hunt) checks this on every run, without the exceptions it needed until
  now.
