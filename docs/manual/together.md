[Manual](../MANUAL.md) › Work together

# Work together, and move to another computer

> **In short**
> - Two or more researchers can work on one project, each on their own computer and their own Claude plan.
> - Choose a folder your team already shares (OneDrive, Dropbox, a network drive), and ENLENS keeps your copies in
>   step by itself, every couple of minutes (0.17.0). Or send each other a file. No server, no account.
> - What you make is private until you share it: choose *Shared with your team* on it (0.17.0).
> - When there are two versions of the same thing, both are kept (a *sync clash*), so nothing is lost.
> - A shared project has one **owner** (0.17.0), who decides which documents it holds and may make colleagues
>   **Co-owners**. Everyone else is a **Member**: a Member's change to the documents is a proposal the owner or a
>   Co-owner accepts or declines.
> - A colleague's file never lets more AI read a document on your computer without your click, never makes someone
>   else the owner for you without asking, and never destroys a document for good.

## Sharing a project with colleagues

Each of you keeps your own copy of the project, on your own computer. The copies reach each other in one of three
ways, with the same rules ([How two copies of a project come together](how-two-copies-come-together.md)):

- **Through a storage space of your team's own** (0.18.0rc2, recommended): online, free at a team's size; colleagues
  join from a link ([how](storage-space.md)).
- **Through a folder your team already shares** (0.17.0): ENLENS puts what you share there and brings in what your
  colleagues share, by itself ([below](#through-a-shared-folder)).
- **As a file** you send yourself: for a one-off exchange, or a colleague without the folder
  ([below](#as-a-file-without-the-folder)).

First, **your name**: on the *Projects* page, under *Work together*, type the name colleagues should see beside your
work and press *Save*. Judgements you made before are yours: they get your name the first time your work leaves the
computer.

### Private until you share it

What you make is yours alone until you share it (0.17.0): your checks, sets of themes, your own codebooks, notes and
highlights, the entries you write in the research log, and the links you decide between terms.

- **Share.** A check, a set of themes and a codebook of your own have a choice under their title: *Private* or *Shared
  with your team* (*Shared* while the project has no team). While it is shared, a line under it says where it goes
  (*Goes to … at the next round*, then *Sent to your team …*); *See what you shared* opens *Team* › *Activity*. Notes,
  highlights, your own entries and links between terms have *Share* or *Unshare* in their card. Sharing a check shares
  your codebook with it, and ENLENS says so.
- **Unshare.** Choosing *Private* again (or *Unshare* in a card or under *What you shared* on *Team* › *Activity*) asks
  first, with room for why (kept in the research log). The item stops going to your colleagues and leaves the shared
  folder. What they already have stays with them, marked as withdrawn by you; of what they send, only a zip of their
  *whole* project still holds it, with that mark. You can share it again. A shared check or set of themes you remove is
  treated the same way.
- **Removing a note, a highlight or an entry you shared**, now or earlier, asks whether to *Also remove it from
  colleagues' copies*. Ticked, as it is at first, it goes from their copies when your work next reaches them, and its words
  go from the line in their research log that says you shared it. Not ticked,
  it goes from your copy only: colleagues who have it keep it, as after *Unshare*. If your two accounts send each other
  your private work, it goes from both. You cannot change this afterwards.
- **Codebooks of a team are shared as they are made.** In a team project, a codebook you make in the project (fresh,
  from themes or theory, a copy, a CSV or REFI-QDA file) is shared at once, by the owner's setting *Codebooks made in
  this project are shared with the team* (on by default; *Team* › *People and settings*, *Codebooks* card); the research
  log says so. Codebooks you made before stay private: the *Codebooks* page says *2 of your codebooks in this project
  are private:* with *Share them*, and does nothing by itself. You can still unshare one of your own. When the owner
  turns the setting off, nothing is taken back and new codebooks are private again. Codebooks kept with all projects
  are not covered.
- **Only the person who made an item** can share it or take it back: a colleague's item says whose it is (*By Ben*)
  and has no choice. An item made before ENLENS 0.16 in a project shared before 0.17.0 says *maker not known*: anyone
  in the team may share it or take it back.
- **Whose is what.** A colleague's judgements, notes and entries carry a small mark with their initials.
- **Which cloud provider reads is each person's own.** You may use Codex while a colleague uses Claude Code; the
  providers you tick for the documents stay in your copy and never reach a colleague's. The owner may limit the
  providers the team may use ([Roles](roles.md#on-the-activity-view)), and the [AI log](how-the-ai-is-used.md#the-ai-log) shows
  who ran which AI work, with which provider and model.
- **What is no one's own stays shared**, as before: the documents, who may read each with AI, the bibliography, and the
  AI's work on the documents with people's reviews of it. Which documents the project holds is for the owner and the Co-owners to decide
  ([below](#the-owner-and-proposals-0170)).
- **A project you shared before 0.17.0** counts as shared, item by item. A project you only kept to yourself starts
  private, even if you made zips of it to back it up or move it.

*What you shared*, on *Team* › *Activity*, lists everything you shared, by kind, each with *Unshare*. *Team* is the line
under the project's name, at the top of the sidebar. In a project with a team, it says the team's state at its end
(*synced 15:44*, *3 new*, *syncing now…*, *paused*, *offline*, *round did not work*); press it to open the Team page.

### Through a storage space of your team's own

See [A storage space of your team's own](storage-space.md) (0.18.0rc2, recommended).

### Through a shared folder

```mermaid
flowchart LR
    Y["Your copy"] -- "what you shared" --> F[("A folder your team<br/>already shares")]
    A["Anna's copy"] -- "what Anna shared" --> F
    F -- "every couple of minutes" --> Y
    F -- "every couple of minutes" --> A
```

**Setting it up.** One of you starts: on the *Team* page (*Team*, under the project's name), under *Start a team for this project*,
choose *A folder you already share* and press *Choose the folder…*. A dialog, *Start with a folder you share*, offers
the cloud folders of your computer by name, or opens the system's folder window, and a colleague is offered the team's
folder by their own ENLENS. Step by step: [Choosing the shared
folder](shared-folder.md). Then decide on the switch *Keep documents marked Only a local AI or No AI out of the shared
folder* ([below](#documents-kept-out-of-the-folder)); the first round starts when you press **Use this folder**.

ENLENS makes a folder of its own in it for the project (`ENLENS-` and a few letters); leave what is inside as it is.
It refuses a folder that holds the project itself or ENLENS's own folder, and says why under the field. What the
folder holds, and who can read it: [Privacy](privacy.md#working-together).

**One person, one name in the folder.** A computer writes into the folder under its person's name. When another
computer writes there under the same name (a copy of your ENLENS folder, say), the second one stops before it writes
anything, and says so under *Needs your attention*, so nothing is lost. Press *Use both computers…* to make that
computer a second person in your projects ([below](#moving-to-another-computer)).

**A colleague joins** in three steps: send them what you shared, as a file (*Send it once, as a file* on the Team page,
or *As a file* once there is a team); they open it with *Import a project* under *Projects*; in their copy, the Team
page offers them the team's folder ([Choosing the shared folder](shared-folder.md#a-colleague-joins)). A colleague who
already shares the folder can instead choose *Choose the shared folder…* under *Join a colleague's team*.

**A round** first brings in what your colleagues shared, then writes what you shared that changed, so your copy writes
with their decisions in force (a stricter AI setting, something taken back). What comes in follows the rules
[below](#how-two-copies-come-together), and the research log says whose work came in. A document's text and file go
into the folder once for the whole team, not again every round. Choosing a folder and leaving it go only into your
research log.

#### By itself, every couple of minutes

Once a project has a shared folder, ENLENS looks in it every 2 minutes, as if you pressed *Sync now*: also soon after
ENLENS starts, and about 20 seconds after you change something in the project (share an item, edit a shared note),
waiting while you keep working. A project without a shared folder is left alone, and a look that finds nothing new
costs almost nothing, even in a large project: ENLENS looks only at what changed (the first look after it starts, at
everything).

- **How often.** *How often ENLENS looks*, on *Team* › *People and settings*: from every minute to every 60 minutes, for
  all your projects.
- **Pause.** *Pause* (on *Team* › *Activity*) stops the rounds of this project; *Pause rounds for every project* (on
  *People and settings*) stops them all until you resume, also across a restart. *Sync now* still works.
- **Offline.** When the folder cannot be reached (a drive not connected, a laptop away), the Team page says *Offline*
  and ENLENS tries less and less often (with the usual 2 minutes: after 2, 4, 8 and 16 minutes, then every 30). Your
  work waits on your computer. The first round that reaches the folder, or a *Sync now* that works, brings the usual
  rhythm back.

#### Sync now, and work that waits its turn

**Sync now** runs a round at once. A round waits for work of the project it would get in the way of (documents being
added, or read with the new reader): *Team* › *Activity* says *A round waits its turn* (*The next round waits*, for one
ENLENS starts by itself) and for what, and the sidebar shows a round you started with **Cancel**. Other work of the
project waits for a running round the same way (*Queued: starts when … has finished*, with *Cancel*).

A running round shows in the sidebar as *Working together* (one ENLENS started by itself, once it has taken 20
seconds); click it to open the Team page. It has no *Stop*: quitting or updating ENLENS stops it between two of its
steps. What already came in stays, nothing half-written counts as sent, and the next round carries on from there.

#### What came in

A small note says when something came in by itself, and *Team* › *Activity* shows how many things are new. **What came
in** lists them by colleague, newest first, in the words of the round's report. **Mark as seen** folds them under *Seen
before*; until then they stay, also across a restart. A colleague's change of what counts in an answer comes first: who
set a check to count the non-scientific documents, or to no longer count them, with their reason, and the check's answer
here now beside the one it would have the other way (or that the answer is the same either way); and who marked a
document as non-scientific, or counted it as scientific again, with the answers that changed here. A zip brought in says
the same in its short report. *Activity* also shows, as needed:

- **Needs your attention**, in plain words: another computer writing into the folder under your name (this comes first
  on the page, because this copy then writes nothing), a colleague's copy on a newer ENLENS (only their work waits, with
  a word to update), work the cloud has not brought yet, a damaged file (only that colleague's work waits). Copies the
  cloud makes when two computers write at once (`000041 (1).zip`) are never read. When a colleague cannot read one of
  your files, your copy writes everything you share once more by itself: nobody waits for ever.
- **People**, with their roles, are on *Team* › *People and settings*
  ([below](roles.md#the-people-list-roles-and-the-hand-over)).
- **Documents not on this computer**: documents your colleagues' work names but they keep out of the folder, each with
  *Add its file* ([below](#documents-kept-out-of-the-folder)).

#### Documents kept out of the folder

The switch **Keep documents marked Only a local AI or No AI out of the shared folder** (on *Team* › *People and
settings*) is per project, and off unless you turn it on. With it on, the text and files of those documents, the AI's
work on them, and the passages of them a check handed to the AI stay on your computer; colleagues add those files
themselves. Your shared checks that read them still reach your colleagues, with the words their excerpts quote, your
notes and the documents' titles ([Privacy](privacy.md#working-together)); a colleague without the file keeps those
excerpts as records.

- **Once anyone in the team turns it on, it holds for everyone**, as the stricter AI setting does: *It is on for the
  whole team because Ben has it on*. Offline, *People and settings* names who had it on when the folder could last be
  reached.
- **Turned on later** (or a document marked so while it is on), it takes what your copy had written of those documents
  out of the folder at the next round; your colleagues' copies do the same. What a colleague already brought into
  their project stays with them.
- **Adding the file.** *Add its file* opens *Documents*: add the same file there. ENLENS recognises it by its content,
  keeps the stricter AI setting of the two, and puts your colleagues' work on it at the next round.

#### Stop using this folder

On *Team* › *People and settings*, *Stop using this folder*, after a question: your copy stops sending your shared work
there and bringing in your colleagues'. Nothing in the folder is removed, and what came in stays; you can choose the
folder again later. What should leave the folder, unshare first.

### As a file, without the folder

For a one-off exchange, or a colleague without the shared folder. On the Team page, *Send it once, as a file* or *As a
file* (or the *Projects* page) has the two downloads ([Project zips](#project-zips)).

```mermaid
sequenceDiagram
    participant You
    participant Anna
    You->>You: Projects → Work together: save your name
    You->>Anna: Send what you shared, send the file
    Anna->>Anna: Import a project (.zip): Anna's own copy
    Note over You,Anna: both of you work on your own copy
    Anna->>You: Send what you shared, send the file
    You->>You: Bring in a colleague's work: a short report says what came in
```

1. **Send your work.** *Send what you shared* on the project, and send the file (e-mail, a USB stick). The file says
   which project it is and who sent it. Since 0.17.0 it holds the documents and only the work you shared.
2. **Bring in a colleague's work.** The first time, your colleague chooses *Import a project (.zip)*, which makes
   their copy. From then on, each of you chooses *Bring in a colleague's work* on the same project and picks the
   other's newest file. A short report says what came in.

A file from another project (or from an ENLENS before 0.14, which cannot say) is brought in only after you confirm,
for when you mean to combine two projects. Files and the shared folder can be mixed: a colleague without the folder
sends and receives files, and what they send comes in with the same rules.

## The owner, and proposals (0.17.0)

A shared project has one **owner**. The owner decides which documents the project holds, how they are read and who
may read them with AI. Everyone keeps their own working copy, and everyone's checks, themes, notes and judgements stay
their own: only the documents are decided together.

There are three roles:

| Role | Who | What their changes to the documents are |
| --- | --- | --- |
| **Owner** | One person | The project's at once, in every copy. Only the owner sets roles and hands the project over. |
| **Co-owner** | Any number of people the owner chose | The project's at once, in every copy. A Co-owner also answers proposals. |
| **Member** | Everyone else, with no setting to make | A **proposal** to the owner and the Co-owners. |

- **Who the owner is.** Whoever made the project, when it was made in ENLENS 0.17.0 or never left their computer before.
  A project exchanged with an earlier ENLENS has no owner yet and works as before: *Team* › *People and settings* says
  *No owner yet* and offers **Become the owner** on that card ([what then becomes a
  proposal](roles.md#become-the-owner)).
- **Roles change by no click of yours.** A notice says it once (*Anna made Ben a Co-owner.*). A Co-owner whose ENLENS
  is older than this release cannot act as one: their changes still arrive as proposals.
- **A Member's change to the documents** happens in their own copy at once and is a **proposal**. How much it matters
  decides how it is shown:

| Severity | What a Member did | Until the owner or a Co-owner answers |
| --- | --- | --- |
| **Low** | added a document | It is in every copy for now. Declined, it stays in their copy only. The owner's setting *Accept documents collaborators add, at once* (on by default) accepts it without a click. |
| **Medium** | read a document again with the new reader; *Leave out* or *Restore* a passage; moved where the text starts or ends; marked a document as theory (0.18.1) | Only their copy has the change. Accepted, every copy reads it so (a new reading is made in each copy, and its results move with it). |
| **High** | removed a document | Only their copy is without it. Accepted, it leaves every copy; checks keep what they read of it. |
| **High** | let more AI read a document (*No AI* → *Claude may read it*, say) | Nothing changes anywhere, not even in their copy. On the *Documents* page the setting stays as it was and a note says *a looser setting is the owner's to decide*. |

A **stricter** AI setting is never a proposal: it holds in every copy at once, as before. A looser one, even when the
owner or a Co-owner makes it or accepts it, is never put into force in your copy without your click
([below](roles.md#more-ai-is-offered-never-applied)).

What *Team* › *Activity* asks of you, answers given at once and the people list: [Roles, proposals and what waits for
your word](roles.md).

## How two copies come together

When you bring in a colleague's work, something new comes in, a newer version replaces the one it was built on, and other
versions of a thing are kept side by side. Every case, from judgements and notes to who may read with AI, is in
[How two copies of a project come together](how-two-copies-come-together.md#what-happens-to-each-kind-of-thing).

### A sync clash

When a colleague has another version of a result or set of themes than you do (or a codebook of the same name), theirs comes in as a copy beside the one
you have, and never replaces your own. You need not have changed anything yourself: a colleague's version of
a third person's check comes in beside that person's
([which version is the check](how-two-copies-come-together.md#which-version-is-the-check)). It is marked
*sync clash · Anna's version* in the list of answers under *Hypotheses*, with a notice and a link to the other version on
the result.

- Compare them, keep the one you want and delete the other: the *sync clash* mark goes.
- Bringing in the same file again makes no second copy, and an older file brought in after a newer one changes nothing.
  When your colleague changes their version again, your copy of it is brought up to date, also when the newer version
  reaches you through a third colleague's file.
- A copy you deleted does not come back unless they change it again. When you kept theirs and deleted yours, it goes
  on following their changes.
- A result or set of themes still running in **your** copy (waiting for Claude Code, or being read) keeps your version
  for now, even when your colleague's is newer: theirs waits beside it, and the report says so. Once it is done, the next
  round or file puts a version that was to replace it in its place.

### A codebook you both changed

A codebook you and a colleague exchanged before is merged code by code (0.17.0): a code only your colleague changed comes
in, one only you changed stays as it is, a new code comes in, and a code removed in one copy and left alone in the
other is removed. Two codes to which you each gave the same name both stay, with their own labels: your colleague's gets their name
added to it. So does a code of theirs whose name the labels of a code you removed wait under in your copy (*Removed codes*), so
those labels do not count for it. The report of what came in says which code has another name in your copy, and why; *Keep theirs*
works there too, and keeps the name with the brackets. A label that a merge left behind makes room instead: it waits under *Water
(merged, 35bf)*. Your codebook as it was before is kept in *History*.

**Renames and merges.** When the person who made the codebook renames or merges codes, everyone's labels move with
them at once. When anyone else does, the codebook page shows a card: *Ben renamed A to Water use and merged C into B.
Follow for your 40 labels?* with **Follow** and **Keep mine**. The clocks of your
computers do not matter.

- **Labels whose old name is another code's now** go along at once, without a question: names that were swapped, say, or a
  new code under the old name. Left there, they would count for the wrong code. The report of what came in says how many
  went from which name to which. The question is about your other labels alone.
- **When you both changed one code at the same time**, a label counts in each copy under the name its code has there. Anna
  renames *Water*, you reword it: your copy keeps *Water* with every label, hers has them under her new name. So too with
  a merge.
- **A label that cannot be placed** (your copy no longer has its code, and the name is another code's) does not come in; the report
  says so.
- **Until you answer**, your labels stay as they are in your copy. Your colleagues' copies already count them under the new
  name.
- **Follow** takes them to the name the code has now, also when it was renamed again since. Where your label had come back
  to you under the new name in a colleague's file, the two become one: yours stays, with everyone's reviews.
- **Keep mine** leaves them under the old name. They are not counted there, and wait under *Removed codes*, until another code gets
  that name: then they go to the name their own code has, and the report says so. A colleague's copy can hold the label under both
  names meanwhile; only the new one counts.

Where you both changed the same code, yours stays and the codebook editor shows the two versions side by side, field by
field, says in words what differs, and offers **Keep mine** or **Keep theirs**. The research log says whose version
was kept. A code you had removed shows as removed, and *Keep theirs* brings it back as they have it. A removed code
that somebody brings back returns, with its labels, in every copy that had taken the removal; a colleague who removed it
themselves keeps the removal and is asked in the same way. Two codebooks that only share a name (made separately in
each copy) are kept side by side.

Your wording stays in your copy for good, not for one exchange: your colleague's waits beside it until you choose, and
**Keep mine** holds when they change other codes. A code you removed stays removed when the colleague who had changed
it sends their file back. If a colleague reworded a code you removed, their wording waits beside your removal until
their own file shows that code removed or merged away, with the wording they had or, if their own copy has let that
wording go, once their file shows they held it; then it goes. An older file of theirs, taken after a newer one, does
not do this. When colleagues merge
codes into each other, every copy ends with the same one code, also for three codes merged in a ring. When you both
rename the codebook itself, each of you keeps your own title, and nothing is shown.

### Each person's judgements

In your copy, **your** judgements count; where you have not judged an excerpt, the latest colleague's counts, and the
card says so. *Take back* removes only your own. The rules, and the agreement figures on the *Projects* page: [Each
person's judgements](how-two-copies-come-together.md#each-persons-judgements).

### Safety

Before bringing work in, from a file or in a round of the shared folder, ENLENS keeps a copy of the project's database
as it was: `backups/before-bringing-in.sqlite` in the project folder, replaced each time. To go back, quit ENLENS and
put that file in place of `enlens.sqlite`. With a shared folder, the next round brings the same work in again, unless
the project's rounds are paused (*Pause* on *Team* › *Activity*).

> [!WARNING]
> Bring in files only from colleagues you work with, and share the folder only with your team. What is exchanged is
> still not signed, so a crafted file, or one written in the shared folder by someone else who can write there, can
> still be made to look as if a colleague wrote it. What it can no longer do: reach files outside the project; let
> more AI read a document on your computer without your click; remove a document for good (a removal applies at once
> and can be restored for 30 days); make someone else the owner for you without a question (a change of owner you did
> not expect waits for your word); or act in your copy under your own name (it is refused, and *Team* › *Activity*
> says so).

From a terminal, `enlens --ws <project folder> bring-in <zip>` does the same as the button (`--anyway` for a file not
known to be this project).

### Known limits

Known limits of what is exchanged (a forged hand-over, a late role setting): [Known
limits](how-two-copies-come-together.md#known-limits).

## Project zips

On the *Projects* page (the project menu → *Manage projects*):

- **Send what you shared** (0.17.0) puts the documents with their original files and the work you shared in one file,
  for a colleague: nothing you keep private is in it.
- **Download the whole project** puts the whole project in one file: the database, the documents and their original
  files, the codebooks, your private work too. It is for moving the project to another computer of yours: a colleague on
  ENLENS 0.17.0rc5 or earlier would see all of it. The file of a document you removed is not in it. Both are also on a
  check's page (under *Download*) and on the Team page (*As a file*).
- **Import a project (.zip)** opens such a file as a new project. A damaged zip, one whose database cannot be read,
  or (0.18.1) one made by a newer ENLENS is refused with a plain message and leaves nothing behind.

> [!WARNING]
> Update ENLENS before you open a project zip made by a newer ENLENS. ENLENS 0.17.0 to 0.18.0 open such a zip *as a
> new project* without a warning, and the new project then disagrees with the team. (Bringing such a zip into a
> project, and the shared folder, do say *update ENLENS first*, and change nothing.)

## Moving to another computer

*Projects → Move ENLENS to another computer → Download everything (.zip)* makes one file with every project (each as
its own project zip, with the original file of each document) and the settings. A saved Claude API key is left out,
and so are quick looks you did not keep; projects used in place from another folder come along as copies.

On the new computer, install ENLENS and choose the file under *Import from another computer* on the first screen (or
*Projects → Import a project (.zip)*, which takes both kinds of zip). ENLENS first asks whether you are moving to this
computer or will use both, and imports nothing until you answer
([the question](roles.md#the-question-when-you-import-a-move-file)). Each project keeps its name (`name (2)` when the
name is taken).

> [!IMPORTANT]
> To move yourself, use *Move ENLENS to another computer*, not a single project zip: it keeps who you are when you
> choose *I am moving to this computer*. A single project zip, or a new installation, is a new person, and your own
> judgements would come back under your old name.

**A second computer is a second person.** When you want both computers to work on your projects, the second becomes a
second person, and ENLENS stops a copy of your folder that would write under your name. How, and what to do about a
folder made by someone else: [Roles, proposals and what waits for your word](roles.md#a-second-computer-is-a-second-person).

---

Next: [Privacy: what leaves your computer →](privacy.md)
