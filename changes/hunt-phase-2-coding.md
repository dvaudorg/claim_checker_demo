### Changes that can alter your results

- **Some counts of codes can go down after this update, because a code only counts on text that is read.** A code on a passage you left out, on a reference list, or on text a new
  reading found unreadable no longer counts on the Profile, a document's page, the Excel file, the `.qdpx` file or
  Claude's connector, and *earlier wording* no longer counts such a passage. Until now such text was
  counted although no one reads it, so a number you have already seen or reported can be lower now. *Restore* on a block
  you left out brings its codes back with your decisions. Nothing is deleted.
  You can no longer add a code to text that is left out: restore it first.
- **Merging a code into another no longer loses passages.** A passage where only the merged code's keywords counted
  keeps the code after the merge, so counts after a merge can be higher than before this version. Restoring the
  codebook from before the merge gives the earlier view back. The next *Find the codes again* goes by the words of the
  code that is left: add the merged code's words to it to keep such passages.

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
