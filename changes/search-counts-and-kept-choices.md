### Changes that can alter your results

- **Each passage is labelled with the wording of the code it was asked with.** When you reworded a code while some passages still
  waited for Claude Code, one batch could hold both wordings, and every passage in it was read with the first. ENLENS cannot tell
  which earlier labels this touched: if you reworded a code during a labelling run, look at that code's labels from then.
- **Search counts a place once.** `hydrogen "green hydrogen"` counted the same words twice, in the total, per document and in the
  download. Totals can go down.
- **Search with *All the words* needs every "quoted phrase".** One of them was enough.
- **Search with *Near* no longer depends on the order you type.** Of three words or more, each must be within the distance of
  every other, and a phrase counts from its nearest end. Counts can change.
- **A common word alone (*these*, *where*, *while*) and a phrase of common words ("not only") are found.** The page said there
  were none.
- ***Words that often appear nearby* counts a word once,** however many of the places it stands near. It could show more
  occurrences than the documents hold. The order can change, and rare words can leave the list.
- ***Search by meaning* keeps to *Only passages with a code*.** It searched all passages.
- **A path between two concepts is found from either end.** From a much-mentioned concept the page could say there was none.
- **In *By year* and *Compare two sets*, a passage with two wordings of a concept counts once.** Concepts written with their
  abbreviation could drop out of *Mentioned with it*.
- **A note goes to the check that is chosen.** In *Use as evidence*, choosing one check and quickly another could add your
  judgement to the first.
- **Enter in the code picker takes the code you typed,** also when you type fast.

### Safer

- **Running the install line again keeps the data folder and the local-only choice your icon was made with,** and says so. It
  made an icon without them, so ENLENS opened with cloud AI offered again. What you give with the line still decides.
- **A local-only icon no longer opens a running ENLENS that was started without local-only.** It quits that copy and starts again
  local-only, or says why it could not.
- **Unticking *Remember* removes the Claude API key kept on this computer before.** It stayed on the disk and was used again at the
  next start.
- **No Azure key is stored when Azure's settings could not be saved.** The page said nothing was stored, but the key was.

### Fixed

- **A download from the team's storage space that is cut off is fetched again.** It was set aside for good as "not signed", and
  what that colleague shared later did not come in either. Files set aside that way are tried once more.
- **A note on a document whose cap is reached no longer changes who may read it.** Saving the note marked the document *Only a
  local AI*. A cap that is not a number ("20%") is refused; it took the cap away without a word.
- **What was read of a document is not said to be nothing when it could not be loaded,** and a list longer than 200 passages says
  how many more there are.
- **A run with another provider than your main one reads the documents that allow it.** Tasks were refused as *Only a local AI*
  because your main provider may not read them. A document's cap counts there too.
- **After a quick look you stop, or one that fails, your own project is open again.** Documents you added next went into the
  temporary project.
- **The second of two quick presses on *The text starts here* is saved.**
- **Undo gives your own label its note back.**
- **A row of a pasted spreadsheet whose cell holds a line break is no longer cut in half** when you check two lines as one.
- **A quote far into a long document is found,** and the original opens at its page.
- **Pages no longer say there is nothing when something could not be read:** a document's notes, the marks of your documents, the
  parts of a check, and which checks read a document.
- ***Add one of your notes* searches the 5,000 newest notes** (500 before) and says when there are more.
- **The Notes page shows all notes again** after you remove the last note of the document you chose.
- **"Sent to your team", *synced* and *Up to date* are said only after a round that worked.** They also came after a round that
  was offline or refused. The Team page now gives the reason.
- **A mistyped provider key no longer replaces the one that works.** A new key is checked with the provider first; if it is refused
  or cannot be checked, the old one stays. Azure keys cannot be checked this way.
- **The team set-up says when a codebook is shared:** at once when you make it in a team project, unless the owner turns that off. It
  said nothing goes out until you press *Share*.
- **"No team yet" is no longer said when the team could not be read.**
- **A download of the model for search by meaning is no longer announced as the model that reads your documents.**
- **The research log and the AI log go back to the first entry.** *Show more* stopped at the newest 2,000.
- **A page you leave while it loads no longer puts its address over that of the next page.** Reloading then opened the wrong page.
- ***Show the rest of the document* can be pressed again** after a load that failed.
- **A colleague's shared folder that arrived meanwhile is offered** when you open the set-up of a shared folder again.
- **A sign-in can be opened again** after ENLENS stopped waiting for it (15 minutes), and it waits anew.
- ***No* to the suggestion to mark a document as non-scientific is sent once,** also when you press it twice.
- **The set-up of a storage space at Cloudflare goes on when one answer gets lost.** It stopped with "a bucket with that name exists
  already".
