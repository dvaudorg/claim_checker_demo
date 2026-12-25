### Changes that can alter your results

- **When several of you rename, swap and merge codes at the same time, labels count under their own code.** Before, a
  label could end under another code, count twice or not count, most often after a swap of names together with a merge. What is
  left is under *Known limits* in [How two copies come together](docs/manual/how-two-copies-come-together.md). Can change
  the counts of a codebook that more than one person edits, from the next file on. What went wrong in an earlier exchange is not put
  right by itself: look under *Removed codes*, and at codes whose counts surprise you.
- **Labels that a merge left behind no longer count for a code that gets the old name.** They wait under *Water (merged, 35bf)* in
  *Removed codes*, so a colleague's new code can keep the name.
- **Labels you kept under an old name (*Keep mine*) go to their code's new name once a colleague gives the old name to another code.**
  They would count for that code otherwise. The report of what came in says how many went.

- **Labels of a removed code never count for a code that gets its name at the same time.** You remove *Cost* while a colleague
  gives that name to another code: your labels keep waiting under *Cost*, and the colleague's code comes in with their name in
  brackets. The report says so. Before, your labels counted for their code, in every copy, and nothing was said.
  This needs this version in every copy: an older one can still count such a label for the new code, and pass it on so. Update all
  copies before you change a codebook together.
  Nor can you bring back a code under a name that another removed code's labels wait under: the editor asks for another name.
- **After two codes are merged, everybody's choice counts for the code that is left.** Where a passage had both codes, your own
  choice now counts in your copy, a colleague's in theirs, and *Mixed* is the same for all of you, whoever's file comes first.
  Undoing the merge gives each code back what was chosen for it, with its quote and note, and each *Agree* and *Reject* that was said
  of it, as if the codes had never been merged. It holds for several merges in a row too, whichever you undo first.
  Merges made before this version follow the rule too: where a passage had both codes, its relevance can change once, when you
  open the project after the update or at the first exchange (you chose *mentioned* for the code that is left and *main topic* for the other: *main topic* counts).
- **Where you gave a passage both of two merged codes, the stronger of your two choices counts:** *main topic* over *mentioned*, with its quote
  and note, whichever you gave first. If they say the same, the later one counts. What you choose for the merged code after the merge is
  your word for both, also when it is weaker and whatever you had said before, also on another computer of yours. Undoing the merge gives the
  other code its own back. Agreeing with the AI's label of one of the codes, or changing it, is such a choice too, and counts before a label
  of the AI's that nobody decided on.
- **Rejecting one code never takes another one away when the two are merged.** What a colleague, the AI or the keywords gave for the other code
  goes on counting, in every copy, also when your *Reject* reaches them after the merge. Before, the passage could lose the code, for
  instance when the AI had given both codes and you had rejected the one that stayed. Rejecting the merged label takes both away, whoever gave which code. This holds
  for merges and rejections from before this version too, so a passage can count again.
- **Labels from before ENLENS kept names count after a merge like any other.** Where you gave a passage both codes back then, the stronger
  of the two counts, and where you had removed one the other stays. Before, the passage could lose the code, and one
  page could say something else than another.
- **Taking your own label back after a merge leaves a colleague's label from before in place.** If you had not had their file yet, their
  label of the code merged away went out of sight in every copy, without a word.
- **Agreeing with the AI's label of one code still counts after a merge,** in every copy, when you take away your own label of the other.
- **Taking away your own label from before ENLENS kept names leaves the AI's label standing in your colleagues' copies too.** Before, only
  your copy went back to the AI's or the keywords' label, and your colleagues' copies no longer counted the passage. This holds for labels
  you took away earlier, too. It is no longer *Mixed* with what a colleague says either, and a colleague's label of the code counts for you as well.
  Where you had both given the code back then, your colleague's label goes on counting in every copy; it was lost in theirs before.
  Rejecting a colleague's label still says that the code does not apply.
- **A keyword label that a colleague rejected after you had agreed with it no longer counts again when its code is merged.**
- **After a merge, a passage read again counts at once as it should.** The AI had given a passage both codes and you agreed with the one
  merged away. When the AI, or the keywords, no longer gave the other, the passage counted only from the next save of the codebook on. Now it
  counts at once. And a label nobody agreed with no longer comes back over a newer reading that does not give the code.

### Fixed

- **A code only one of you changed is no longer shown as changed by both** when the newer file reaches you through a third person.
  It kept the older version in your copy, and codes could get a colleague's name in brackets for it.
- ***Keep theirs* works when labels of a code you removed wait under the colleague's name.** It was refused. Your copy
  takes their version under the name with theirs in brackets.
- **The report says when a colleague's code has another name in your copy**, and why: another code has the name, or labels wait
  under it. When it is your code that got your name in brackets, your own report says so.
- **When you remove a code while a colleague merges it into another, the report says that the merge stands** and which code its labels
  count for.
- **Restoring an earlier version of a codebook puts a code back into the one it was merged into then.** It stayed with a later merge.
- **Codes that three people merge into each other in a ring are no longer all gone.** One of the merges is undone, the
  same one in every copy, so one code is left with all the labels.
- **Undoing a merge no longer leaves labels behind that wait for your answer.** When a colleague renamed or merged the code on, and you undid your
  merge before you chose *Follow* or *Keep mine*, your label of the first code stayed with the other one.
- **A label you give under a code's new name is always later than yours that still waits under the old one.** With a clock that was
  behind, both could get the same time, and copies could then count either.
- **Bringing a removed code back brings the labels of codes merged into it too.** They came back with the next file only.
- **A judgement, note or review you changed reaches everyone, also when a colleague passes it on first.** When you sent a colleague your
  project as a file, and their copy wrote to the shared folder before yours did, the others kept your earlier word, and nothing said so.
