### Safer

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

### Fixed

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
