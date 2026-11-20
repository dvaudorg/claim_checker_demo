### Changes that can alter your results

- **A code on a passage you left out no longer counts.** The Profile, a document's page, the Excel file and Claude's
  connector now leave it out, as the `.qdpx` file already did, and *earlier wording* no longer counts such a passage.
  If you left out blocks after coding them, some counts are lower than you saw before; *Restore* brings the codes back
  with your decisions. Nothing is deleted.

### Safer

- **A label of the AI's you agreed with, changed or rejected stays when you reword its code and press *Label them
  again*,** even if the AI no longer gives it; the code no longer shows *earlier wording* for that passage. After merging
  two codes, a label you had rejected can no longer count as one you agreed with.
- ***Find the codes again* keeps every keyword label you agreed with, changed or rejected,** and the keyword labels of a
  removed code: it stays under *Removed codes* and *Bring it back* returns them all. A decision already lost before this
  version is not put back; it comes back when the same label is made again.

### Fixed

- **After two merges in a row (A into B, then B into C), restoring the codebook from before the second gives B back with
  the passages it had from A.**
- **The Overview counts the keyword labels** (it always said none).

### Not yet done

- Merging a code into another can still lose a passage where only the merged code's keywords counted and the other code
  has a weaker keyword match there (undone by *Restore*; waiting for a decision).
- A colleague's agreement with a keyword label counts in your copy only where your own keyword pass finds the same label.
