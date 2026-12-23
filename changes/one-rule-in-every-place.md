### Fixed

- **On a computer without the program `ps` (a small Linux), stopping an earlier run of Codex or Antigravity can no longer end
  another program** that was given the run's old process number. ENLENS goes by the command line there too.
- **The Excel sheet of a check no longer counts the second opinions of the copy that a sync clash left beside it** in its table
  of how the results were made. The validation report leaves them out too.
- **`enlens acceptance` reads a sheet that Excel saved with semicolons,** as it does in most European languages. Such a sheet
  counted as not filled in. It also reads sheets in Excel's older encodings (Windows-1252, *Unicode text*).
- **A damaged project file whose format is no number is read as one that does not say its format.** It ended in a technical
  error.
- **On Windows, a round of the shared folder waits for a file that another program holds open for a moment,** also for a
  document's text, a bundle and an original file. The round stopped with an error.
- **When the AI fails while it names the groups of the concept map, the run is closed and the research log says which names it
  drafted before.** The run stayed open, and its drafts were in no log.
- **A run whose AI fails or is stopped is closed with what it had read:** finding codes, reading references, naming themes
  and drafting a definition. The next run compared itself with it as if it had read everything.
