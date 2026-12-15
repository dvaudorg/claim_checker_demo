[Manual](../MANUAL.md) › Work together

# Work together, and move to another computer

> **In short**
> - Two or more researchers can work on one project, each on their own computer and their own AI plan. ENLENS keeps
>   your copies in step through a storage space of your team's own, a folder you already share, or a file you send.
> - What you make is private until you choose *Shared with your team* on it. When you both changed the same thing,
>   both versions are kept (a *sync clash*), so nothing is lost.
> - One **owner** decides which documents the project holds. A Member's change to the documents is a proposal, and
>   nothing a colleague sends lets more AI read a document on your computer without your click.

## Sharing a project with colleagues

Each of you keeps a full copy of the project on your own computer. The copies reach each other in one of three ways,
under the same rules ([How two copies of a project come together](how-two-copies-come-together.md)):

| Way | Best for |
| --- | --- |
| **A storage space of your team's own** (recommended) | Most teams. Private online storage, free at a team's size, locked on your computer before anything leaves it; colleagues join from a link ([how](storage-space.md)). |
| **A folder your team already shares** | A team that already has OneDrive, Dropbox, Google Drive or a network drive in common ([below](#through-a-shared-folder)). |
| **A file you send yourself** | A one-off exchange, or a colleague who has neither ([below](#as-a-file-without-the-folder)). |

Before you share anything, give **your name**: on the *Projects* page, in the *Work together* card, type the name
colleagues should see beside your work and press *Save*. Judgements you made before you gave a name are still yours:
they get your name the first time your work leaves the computer.

### Private until you share it

Your checks, sets of themes, your own codebooks, notes and highlights, the entries you write in the research log and
the links you decide between terms are yours alone until you share them.

- **Share.** A check, a set of themes and a codebook of your own have a choice under their title: *Private* or *Shared
  with your team* (just *Shared* while the project has no team). While an item is shared, a line under it says where
  it goes (*Goes to … at the next round*, a **round** being ENLENS's regular exchange with the team, every few minutes; then *Sent to your team …*), and *See what you shared* opens the list of it
  on the Team page. Notes, highlights, your own log entries and links between terms have *Share* in their card instead.
  When you share a check, ENLENS shares the codebook it used with it, and tells you so.
- **Unshare.** Choose *Private* again, or press *Unshare* in the item's card or in *What you shared* on *Team* ›
  *Activity*. ENLENS asks first, with room for a reason, which goes into the research log. The item stops going to
  your colleagues and leaves the shared folder. Colleagues who already have it keep it, marked as withdrawn by you, and
  it reaches nobody else through them. You can share it again later. Removing a shared check or set of themes works
  the same way.
- **Only the person who made an item** can share it or take it back. A colleague's item says whose it is (*By Ben*)
  and offers you no choice. An item made with an ENLENS too old to record its maker says *maker not known*, and anyone
  in the team may share it or take it back.
- **Whose is what.** A colleague's judgements, notes and entries carry a small mark with their initials.

**Codebooks in a team project are shared as soon as they are made.** This follows the owner's setting *Codebooks made
in this project are shared with the team* (on by default; *Team* › *People and settings*, *Codebooks* card). It covers
every codebook you make in the project (fresh, from themes or theory, a copy, or imported from a CSV or REFI-QDA
file), and the research log notes each one. Codebooks you made earlier stay private: the *Codebooks* page says, for
example, *2 of your codebooks in this project are private:* with *Share them*, and changes nothing by itself. You
can still unshare a codebook of your own. If the owner turns the setting off, nothing is taken back; new codebooks are
private again. Codebooks you keep for all your projects are never shared this way.

**What is nobody's own is always shared**: the documents, who may read each one with AI, the bibliography, and the
AI's work on the documents together with people's reviews of it. Which documents the project holds is decided by the
owner and the Co-owners ([below](#the-owner-and-proposals)).

**Each person chooses their own AI provider.** You may use Codex while a colleague uses Claude Code: the providers you
allow for the documents stay in your copy and never reach anyone else's. The owner may limit which providers the team
uses ([Roles](roles.md#the-owners-settings)), and the [AI log](how-the-ai-is-used.md#the-ai-log) shows who ran which
AI work, with which provider and model.

A project you shared with an ENLENS older than 0.17.0 counts as shared, item by item. A project you only ever kept to
yourself starts private, even if you made zips of it as backups.

**The Team page.** Under the project's name, at the top of the sidebar, is a small line, *Team*: press it to open the
Team page. Once the project has a team, the line also says how the team stands (*synced 15:44*, *3 new*, *syncing
now…*, *paused*, *offline*, *round did not work*). The Team page has two views: *Activity* (what came in, what waits
for you, *Sync now*, *What you shared*) and *People and settings* (who is in the team, and the team's settings).

### Through a shared folder

```mermaid
flowchart LR
    Y["Your copy"] -- "what you shared" --> F[("A folder your team<br/>already shares")]
    A["Anna's copy"] -- "what Anna shared" --> F
    F -- "every couple of minutes" --> Y
    F -- "every couple of minutes" --> A
```

**Setting it up.** One of you starts:

1. Open the Team page. Under *Start a team for this project*, choose *A folder you already share* and press *Choose the
   folder…*.
2. The dialog *Start with a folder you share* lists the cloud folders on your computer by name, or opens the system's
   folder window. Details: [Choosing the shared folder](shared-folder.md).
3. Decide on the switch *Keep documents marked Only a local AI or No AI out of the shared folder*
   ([below](#documents-kept-out-of-the-folder)).
4. Press **Use this folder**. The first round starts.

ENLENS makes a folder of its own inside the shared one (`ENLENS-` and a few letters). Leave what is inside it as it is.
ENLENS refuses a folder that holds the project itself or ENLENS's own data folder, and says why under the field. What
the folder holds, and who can read it: [Privacy](privacy.md#working-together).

**A colleague joins** in three steps. Send them what you shared, as a file (*Send it once, as a file* on the Team page,
or *As a file* once there is a team). They open it with *Import a project* on the *Projects* page. In their copy, the
Team page then finds the team's folder and offers it ([Choosing the shared folder](shared-folder.md#a-colleague-joins)).
A colleague who already has the folder can instead press *Choose the shared folder…* under *Join a colleague's team*.

**What a round does.** A round first brings in what your colleagues shared, then writes what you shared that has
changed. Because it reads first, your copy writes with their decisions already in force (a stricter AI setting,
something they took back). What comes in follows the rules in
[How two copies of a project come together](how-two-copies-come-together.md), and the research log says whose work came
in. A document's text and file go into the folder once for the whole team, not again every round.

**One computer per name.** Each computer writes into the folder under its person's name. If a second computer writes
there under the same name (because someone copied your ENLENS folder to it, say), that second computer stops before it
writes anything and says so under *Needs your attention*, so nothing is lost. Press *Use both computers…* there to make
it a second person in your projects ([A second computer is a second
person](roles.md#a-second-computer-is-a-second-person)).

#### By itself, every couple of minutes

Once a project has a shared folder, ENLENS runs a round every 2 minutes, as if you pressed *Sync now*. It also runs one
soon after ENLENS starts, and about 20 seconds after you change something in the project (share an item, edit a shared
note); the wait starts again while you keep working. When three rounds in a row find nothing new, ENLENS waits longer
between rounds (up to 8 minutes with the usual setting); your next change, or a round that finds something, brings the
usual rhythm back. A round that finds nothing costs almost nothing, even in a large project, because ENLENS looks only
at what changed.

- **How often.** *How often ENLENS looks*, on *Team* › *People and settings*: from every minute to every 60 minutes,
  for all your projects. A storage space is looked at no more than every 10 minutes.
- **Pause.** *Pause* on *Team* › *Activity* stops the rounds of this project. *Pause rounds for every project* on
  *People and settings* stops them all until you resume, also after a restart. *Sync now* still works while paused.
- **Offline.** When the folder cannot be reached (a drive not connected, a laptop away from the network), the Team
  page says *Offline* and ENLENS tries less and less often: after 2, 4, 8 and 16 minutes, then every 30. Your work
  waits on your computer. The first round that reaches the folder brings the usual rhythm back.

#### Sync now, and work that waits its turn

**Sync now** runs a round at once. A round cannot run beside some other work of the same project (documents being
added, or read with the new reader): it waits, and *Team* › *Activity* says *A round waits its turn* (or *The next round
waits*, for an automatic one) and what it waits for. A round you started shows in the sidebar with **Cancel**. Other
work of the project waits for a running round in the same way (*Queued: starts when … has finished*, with *Cancel*).

A running round shows in the sidebar as *Working together* (an automatic one only after 20 seconds); click it to open
the Team page. It has no *Stop* button: quitting or updating ENLENS stops it between two of its steps. What already came
in stays, nothing half-written counts as sent, and the next round carries on from there.

#### What came in

When something comes in by itself, a small note says so, and *Team* › *Activity* shows how many things are new. **What
came in** lists them by colleague, newest first. **Mark as seen** folds them under *Seen before*; until you press it
they stay listed, also after a restart.

Changes that alter what an answer counts come first. If a colleague set a check to count the non-scientific
documents (or to stop counting them), the list gives their reason and the check's answer here beside the answer it
would have the other way. If a colleague marked a document as non-scientific, or as scientific again, it names the
answers that changed in your copy. A project zip you bring in says the same in its short report.

*Activity* also shows, when needed:

- **Needs your attention**, in plain words. Another computer writing into the folder under your name comes first,
  because this copy then writes nothing. Then: a colleague's copy on a newer ENLENS (only their work waits, with a word
  to update), files the cloud service has not delivered yet, or a damaged file (only that colleague's work waits).
  Copies the cloud service makes when two computers write at once (`000041 (1).zip`) are never read. When a colleague
  cannot read one of your files, your copy writes everything you share once more by itself, so nobody waits for ever.
- **Documents not on this computer**: documents your colleagues' work refers to but that they keep out of the folder,
  each with *Add its file* ([below](#documents-kept-out-of-the-folder)).

The people in the team, with their roles, are on *People and settings*
([Roles](roles.md#the-people-list-roles-and-the-hand-over)).

#### Documents kept out of the folder

Some documents should not leave your computer even as a file in a shared folder: an interview transcript, a licensed
PDF. The switch **Keep documents marked Only a local AI or No AI out of the shared folder** (*Team* › *People and
settings*) is per project, and off until someone turns it on. With it on, the text and files of those documents stay
on your computer, with the AI's work on them and the passages of them a check handed to an AI. Each colleague adds
those files to their own copy.

Your shared checks that read such a document still reach your colleagues, with the words their excerpts quote, your
notes and the document's title ([Privacy](privacy.md#working-together)). A colleague without the file keeps those
excerpts as records.

- **Once anyone in the team turns it on, it holds for everyone**, as a stricter AI setting does. *People and settings*
  says who: *It is on for the whole team because Ben has it on*. While the folder cannot be reached, it names who had it
  on when it last could be.
- **Turned on later** (or a document marked so while it is on), it takes out of the folder, at the next round, what your
  copy had written of those documents; your colleagues' copies do the same. What a colleague already brought into their
  project stays with them.
- **Adding the file.** *Add its file* opens *Documents*: add the same file there. ENLENS recognises it by its content,
  keeps the stricter AI setting of the two, and puts your colleagues' work on it at the next round.

#### Stop using this folder

*Stop using this folder*, on *Team* › *People and settings*, asks first, then stops your copy sending your shared work
to the folder and bringing in your colleagues'. Nothing in the folder is removed, and what already came in stays. You
can choose the folder again later. If something should leave the folder, unshare it first. Choosing a folder and
leaving it are noted only in your own research log.

### As a file, without the folder

Use a file for a one-off exchange, or with a colleague who has no access to the shared folder. On the Team page, *Send
it once, as a file* (or *As a file* once there is a team) has the two downloads; so does the *Projects* page
([Project zips](#project-zips)).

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

1. **Send your work.** Choose *Send what you shared* on the project, and send the file (by e-mail, on a USB stick). The
   file holds the documents and only the work you shared, and says which project it is and who sent it.
2. **Bring in a colleague's work.** The first time, your colleague chooses *Import a project (.zip)*, which makes their
   copy. From then on, each of you chooses *Bring in a colleague's work* on the same project and picks the other's
   newest file. A short report says what came in.

ENLENS asks before it brings in a file from another project (or from an ENLENS before 0.14, which cannot say which
project it is), in case you mean to combine two projects. Files and the shared folder can be mixed: a colleague without
the folder sends and receives files, and what they send comes in under the same rules.

## The owner, and proposals

A shared project has one **owner**, who decides which documents the project holds, how they are read and who may read
them with AI. Everyone still keeps their own copy, and everyone's checks, themes, notes and judgements stay their own:
only the documents are decided together.

| Role | Who | What their changes to the documents do |
| --- | --- | --- |
| **Owner** | One person | Apply at once, in every copy. Only the owner sets roles and hands the project over. |
| **Co-owner** | Anyone the owner chooses | Apply at once, in every copy. A Co-owner also answers proposals. |
| **Member** | Everyone else; there is nothing to set up | Become a **proposal** to the owner and the Co-owners. |

- **Who the owner is.** Whoever made the project. A project exchanged with an ENLENS older than 0.17.0 has no owner yet
  and works as it did: *Team* › *People and settings* says *No owner yet* and offers **Become the owner**
  ([what then becomes a proposal](roles.md#become-the-owner)).
- **Your role changes without a click of yours.** A notice tells you once, for example *Anna made Ben a Co-owner.* A
  Co-owner whose ENLENS is too old to know about Co-owners cannot act as one: their changes still arrive as proposals.
- **A Member's change to the documents** happens in their own copy at once and becomes a **proposal**. What happens
  until the owner or a Co-owner answers depends on how much it matters:

| Severity | What a Member did | Until the owner or a Co-owner answers |
| --- | --- | --- |
| **Low** | added a document | The document is in every copy for now. If it is declined, it stays in the Member's copy only. The owner's setting *Accept documents collaborators add, at once* (on by default) accepts additions without a click. |
| **Medium** | read a document again with the new reader; *Leave out* or *Restore* a passage; moved where the text starts or ends; kept only one language; marked a document as theory, working or non-scientific | Only the Member's copy has the change. Once accepted, every copy applies it (each copy makes a new reading itself, and results move with it). |
| **High** | removed a document | Only the Member's copy is without it. Once accepted, it leaves every copy; checks keep what they read of it. |
| **High** | let more AI read a document (*No AI* → *Claude may read it*, say) | Nothing changes anywhere, not even in the Member's copy. On their *Documents* page the setting stays as it was, with the note *a looser setting is the owner's to decide*. |

A **stricter** AI setting is never a proposal: whoever makes it, it applies in every copy at once. A **looser** one is
never applied in your copy without your click, even when the owner or a Co-owner made or accepted it
([More AI is offered, never applied](roles.md#more-ai-is-offered-never-applied)).

How to answer proposals, what else waits for your word, and the people list: [Roles, proposals and what waits for your
word](roles.md).

## How two copies come together

When you bring in a colleague's work, what is new comes in, a newer version replaces an older one, and where you both
changed the same thing, both versions are kept. The rule for every kind of thing, from judgements and notes to who may
read with AI: [How two copies of a project come
together](how-two-copies-come-together.md#what-happens-to-each-kind-of-thing).
The cases you have to act on are below.

### A sync clash

You meet a **sync clash** when you and a colleague both changed the same result or set of themes before either saw the
other's change. Your colleague's version comes in as a copy beside yours, and never replaces your own. In the list of
answers under *Hypotheses* it is marked *sync clash · Anna's version*. On the result page a *Sync clash* notice says
whose version it is, with a link to *Open the other version*.

Compare the two, keep the one you want and delete the other: the *sync clash* mark goes. Nothing chooses for you. What
happens if you bring the same file in again, or your colleague changes their version again: [Sync clashes in
detail](how-two-copies-come-together.md#sync-clashes-in-detail).

### A codebook you both changed

A codebook you and a colleague have exchanged before is not doubled: ENLENS merges it code by code, and keeps your
codebook as it was before in *History* ([the merge rules](how-two-copies-come-together.md#codebooks)). Two things may
ask for your answer:

- **A colleague renamed or merged codes.** If the person who made the codebook did it, everyone's labels follow at
  once. If someone else did, the codebook page shows a card, for example *Ben renamed A to Water use and merged C into
  B. Follow for your 40 labels?*, with **Follow** and **Keep mine**. Until you answer, your labels stay as they are. No
  rename or merge deletes a label.
- **You both changed the same code.** Your version stays, and the codebook editor shows the two side by side, field by
  field, says in words what differs, and offers **Keep mine** or **Keep theirs**. The research log records whose
  version was kept. A code you had removed shows as removed, and *Keep theirs* brings it back as your colleague has it.

### Each person's judgements

In your copy, **your** judgements count. Where you have not judged an excerpt, the latest colleague's judgement counts,
and the card says whose it is. *Take back* removes only your own. The full rules, and the agreement figures on the
*Projects* page: [Each person's judgements](how-two-copies-come-together.md#each-persons-judgements).

### Safety

Before it brings work in, from a file or in a round, ENLENS saves a copy of the project's database as it was:
`backups/before-bringing-in.sqlite` in the project folder, replaced each time. To go back, quit ENLENS and put that file
in place of `enlens.sqlite`. With a shared folder, the next round brings the same work in again unless you first pause
the project's rounds (*Pause* on *Team* › *Activity*).

> [!WARNING]
> Bring in files only from colleagues you work with, and share the folder only with your team. Files and the shared
> folder are not signed, so a crafted file, or one placed in the folder by someone else with write access, can appear
> to come from a colleague. Even so, such a file cannot reach files outside the project, let more AI read a document
> on your computer without your click, or remove a document for good (removals can be undone for 30 days). It also
> cannot change the owner for you without asking, or act in your copy under your own name (ENLENS refuses that and
> reports it on *Team* › *Activity*). Other known limits: [Known limits](how-two-copies-come-together.md#known-limits).

From a terminal, `enlens --ws <project folder> bring-in <zip>` does the same as *Bring in a colleague's work* (add
`--anyway` for a file not known to be from this project).

## Project zips

On the *Projects* page (the project menu → *Manage projects*):

- **Send what you shared** puts the documents, with their original files, and the work you shared into one file for a
  colleague. Nothing you keep private is in it.
- **Download the whole project** puts everything into one file: the database, the documents and their original files,
  the codebooks, and your private work too. It is for moving the project to another computer of yours: never send it to a
  colleague, because it holds your private work. ENLENS asks before it downloads. The file of a
  document you removed is not in it.
- **Import a project (.zip)** opens either kind of file as a new project. A damaged zip, one whose database cannot be
  read, or one made by a newer ENLENS is refused with a plain message and leaves nothing behind.

Both downloads are also on a check's page (under *Download*) and on the Team page (*As a file*).

Update ENLENS before you open a project zip made by a newer version. ENLENS 0.17.0 to 0.18.0 open such a zip as a new
project without a warning, and the new project then disagrees with the team. (*Bring in a colleague's work* and the
shared folder do warn: they say *update ENLENS first* and change nothing.)

## Moving to another computer

On the old computer, choose *Projects* → *Move ENLENS to another computer* → *Download everything (.zip)*. The file
holds every project (each as its own project zip, with the original file of each document) and your settings. It leaves
out any saved API keys and quick looks you did not keep. Projects you used in place from another folder come along
as copies.

On the new computer, install ENLENS and choose the file under *Import from another computer* on the first screen, or
with *Projects* → *Import a project (.zip)*, which takes both kinds of zip. ENLENS first asks whether you are moving to
this computer or will use both, and imports nothing until you answer ([the
question](roles.md#the-question-when-you-import-a-move-file)). Each project keeps its name (`name (2)` when the name is
taken).

> [!IMPORTANT]
> To move yourself, use *Move ENLENS to another computer*, not a single project zip, and choose *I am moving to this
> computer*: that keeps who you are. A single project zip, or a new installation, makes you a new person, and your own
> judgements would come back under your old name as if they were a colleague's.

**Using two computers.** To keep working on both, make the second computer a second person in your projects; the
owner can then mark the two as one: [A second computer is a second
person](roles.md#a-second-computer-is-a-second-person).

---

Next: [Privacy: what leaves your computer →](privacy.md)
