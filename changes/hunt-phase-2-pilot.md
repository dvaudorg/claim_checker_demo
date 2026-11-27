### Fixed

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
