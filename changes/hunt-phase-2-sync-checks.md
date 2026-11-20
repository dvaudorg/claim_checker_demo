### Fixed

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
- **A title you give a document after its first round in the shared folder or storage space stays in your copy too.**
  Before, a colleague who took the document in after your rename got your title, unless you had renamed it before your
  copy first wrote the document to the folder. Neither the folder nor a zip of what you shared holds your titles now,
  nor the research log's note of a rename; a copy a colleague makes of your whole project has the titles read from the
  files. A title that already reached a colleague's copy stays there until they rename the document.

### Safer

- **Which versions of a colleague's check a copy holds no longer depends on the order the files were brought in.** A
  state-machine test of the merge (the nightly hunt) checks this on every run, without the exceptions it needed until
  now.
