[Manual](../MANUAL.md) › Privacy

# Privacy: what leaves your computer

> **In short**
> - Your documents, results and reviews stay on your computer. Only the passages inside the AI's tasks leave it: to
>   Anthropic with Claude Code (the default), to OpenAI with Codex, to Google with Antigravity, each on your own plan.
> - Every document has a setting, *Claude may read it*, *Only a local AI* or *No AI*, and ENLENS enforces it in its
>   code. ENLENS records every passage it sends to a cloud AI, and you can download that list.
> - Working together, colleagues get the documents and only the work you chose to share, never your private work.

For an ethics application or a data protection assessment, the same facts in those terms, with what ENLENS cannot
promise: [PRIVACY.md](../PRIVACY.md).

## What goes where

| Where it goes | What |
| --- | --- |
| **Stays on your computer** | Projects (plain folders with one SQLite database each) and settings, in `~/enlens` or `ENLENS_HOME`: the documents themselves, your judgements, notes, highlights, the research log and reviews. They reach a colleague only as you choose ([Working together](#working-together)). Of the documents, only the passages an AI must read are sent to it (below). |
| **To your team's storage space or shared folder** | Only once you choose one for a project: the documents' text and files, and what you shared of your own work. In a storage space it is locked on your computer first ([Working together](#working-together)). |
| **To Anthropic, on your Claude plan** | With Claude Code: only the passages inside the tasks it takes, from documents Claude may read. *See what is sent* shows the next batch word for word. ENLENS never sees your Claude login. |
| **To OpenAI or Google, on your plan** | With Codex or Antigravity: only the passages inside the tasks it takes, from documents that allow that company. Choosing one asks you first, naming the company. ENLENS never sees your login. |
| **To Anthropic, on an API key** | With the Claude API, only after you agree to it in *Settings* › *AI* › *API key* (or use `--backend anthropic` on the command line) and a key is stored: the hypothesis and the passages read. |
| **To another cloud provider** | Only if you set one up (OpenAI, Google Gemini, Mistral, Azure, OpenRouter) and allow a document to it: the hypothesis and the passages read. Its own terms decide what it keeps ([Other cloud providers](#other-cloud-providers)). |
| **Into your chat** | With the [connector](claude-code.md#claude-in-a-chat-the-connector): the passages shown to Claude become part of your chat. |
| **Nowhere** | With a model on this computer, every word stays on it. |

Apart from the AI you chose, ENLENS goes online only to look for a new version on GitHub and, when you ask for them,
to download Claude Code or a local model, to ask Crossref about retractions (a work's DOI, or without one its title,
first author's family name and year; never under local-only), and to reach your team's storage space. There is no
telemetry. The app runs as a small local server on `127.0.0.1` (reachable only from your own machine), and its pages
load nothing from the internet: no external scripts, fonts or analytics. Bringing in a colleague's work reads the file
on this computer and sends nothing. A shared folder is also written and read on this computer: your cloud service or
network drive carries what is in it. Zotero is only read, through the Zotero app on this computer, never through
Zotero's servers.

**Who can open ENLENS on this computer.** Only you. Each run of ENLENS has its own key (an access token), and the page
carries none, so another account on a shared computer cannot use ENLENS by opening its address. The ENLENS icon (or
`enlens-gui`) opens a link with the key after `#`; the browser keeps it for that tab only and removes it from the
address bar. ENLENS also keeps the key in a file only your account can read (`app-token-<port>.json` in the data
folder), so the icon can reopen the copy already running. On Windows your user folder protects that file; with a data
folder outside it, the file goes to your `AppData\Local\ENLENS` instead. Projects in such a folder are only as private
as the folder, so keep the data folder in your user folder (the default) if other people sign in to the computer. The
address on its own, or a bookmark of it, shows *Open ENLENS from its icon*. *Settings* › *Technical* › *Your link to
ENLENS* copies the link with the key: whoever has it can open ENLENS while it runs, so keep it to yourself.

Whoever installs ENLENS can remove every cloud option for good (`--local-only`,
[Settings](settings.md#for-whoever-installs-enlens)).

## Who may read each document with AI

One project can mix documents Claude may read with documents that must stay on the computer, such as a licensed PDF or
an interview transcript.

| Setting | Who may read its text |
| --- | --- |
| *Claude may read it* | The AI you chose: Claude Code, Codex, Antigravity, the Claude API, another cloud provider, or a local model, as far as the document allows that provider's company ([below](#other-cloud-providers)). |
| *Only a local AI* | A model server on this computer, or you. |
| *No AI* | You only. Search, the keyword codes, Concepts and Themes without AI still work. |

> [!IMPORTANT]
> ENLENS never sends the text of a document marked *Only a local AI* or *No AI* to Claude or any other cloud AI, in
> any feature, and it shows you how much of every other document it has sent. (In a shared project such documents
> still travel to colleagues, unless *Keep documents marked Only a local AI or No AI out of the shared folder* is on.)

<img src="../images/manual/documents.png" alt="The Documents page, its documents grouped by who may read them with AI" width="800">

**Where you set it.**

- **When you add documents**, the page asks *Who may read these documents with AI?*; one answer covers everything
  added at once. The first answer in a new project becomes its default (nothing is preselected the first time); after
  that, the default is preselected.
- **On the Documents page**, the list can be grouped by this setting (*Group by: AI setting*), each group with a
  sentence on what it means. Grouped otherwise, an icon marks the documents kept from Claude. The arrow at the end of a
  line opens the document's details, where three buttons change the setting. *Select these N* ticks a whole group, and
  the bar at the bottom of the window changes all ticked documents at once; the message after a change has *Undo*. A
  note on why (*Add a note on why*, for example "publisher licence") is kept with the document and exported with the
  project; it changes nothing.
- **From the command line or a Claude chat** (`--ai-access`, `ai_access`): without an answer, nothing is added until
  the project has a default. Claude cannot add documents more open than the default.
- **For large corpora**, a `manifest.csv` may have `ai_access` (`cloud`, `local` or `none`) and `ai_note` columns.

Projects made before ENLENS 0.11 keep *Claude may read it* for every document until you change it; a project zip made
before 0.11 asks once when it is imported. On an installation without cloud models the default is *Only a local AI*,
and Claude is not offered.

### Other cloud providers

*Claude may read it* means Anthropic only, unless you allow more. A document marked that way also says **which cloud
providers may read it**: by default only Anthropic, so nothing reaches another company, Codex or Antigravity until you
allow it ([Settings](settings.md#an-api-key-claude-or-another-provider)).

- **Where.** On the Documents page, the line *Cloud AI may read it: …* above the list opens the project's choice of
  providers; a document's own AI-setting dialog (*Add a note on why*, in its details) has its own.
- **The words change.** Until a provider other than Anthropic is set up, the page says *Claude may read it*; after
  that, *Cloud AI may read it*, with a tick box per provider and how much each has read.
- **A document that does not allow the provider you use** is treated as *Only a local AI* for that provider: its
  excerpts go to the local model, or wait for your judgement. The Claude connector and Claude Code count as Anthropic,
  Codex as OpenAI, Antigravity as Google. *What was sent* records the company and the agent.
- **A model server on another computer** (not `localhost`, `127.0.0.1` or `::1`) counts as a cloud provider too: an
  OpenAI address as OpenAI, any other as *a server on another computer*, which no document allows until you do.
- **In a shared project each person chooses their own provider.** The providers you tick stay in your copy and never
  travel in a file. The team shares each document's AI setting, and the owner may limit the providers the whole team
  may use ([The owner's settings](roles.md#the-owners-settings)). A colleague on an older ENLENS allows Anthropic only.
  The [AI log](how-the-ai-is-used.md#the-ai-log) shows who ran which AI work, with which provider.
- **Your key** is kept in the system's keychain, never in a project, a log or a moving file. Each provider's terms
  decide what it keeps and whether it trains on it.

### What happens in each feature

Finding passages works the same for every document: every document competes in every check. Only the **reading** is
split by the setting:

```mermaid
flowchart LR
    E["An excerpt<br/>found for a check"] --> Q{"Its document's<br/>setting"}
    Q -- "Claude may read it" --> C["The AI you chose<br/>reads it"]
    Q -- "Only a local AI" --> L["The local model for<br/>restricted documents"]
    Q -- "No AI" --> Y["Waiting for<br/>your judgement"]
    L -. "no local model chosen,<br/>or it cannot be reached" .-> Y
```

- **In a check**, each excerpt says who read it. The answer counts the cloud AI's judgements and yours; a local
  model's judgement is only a suggestion until you agree with it. An excerpt waiting for you counts once you judge it; until then the answer rests on the others, and when
  every excerpt waits for you, the check says *Waiting for your judgement*.
- **When the main AI's answers failed**, the check *did not work*, whatever the local model read, and none of that
  search's AI judgements count anywhere (Excel marks them *Not counted: the check did not work*).
- **The AI's written note** speaks only for the excerpts it read, and is told how many others there are. The check's
  summary is always written by the main model, never the local one.
- **Every other AI task** (a second opinion, reading an excerpt again, the AI pass of *Codes*, theme names, concept
  links, references) takes the setting of the most restricted document it touches. A theme whose passages are all
  restricted is named by the local model, or keeps its key terms; two concepts found only in restricted documents are
  linked by the local model or not at all. A concept's name and a document's title count as
  words of their documents, so *Name the groups*, *Other wordings* and a framework from theory name only what the AI
  may read. A document you make stricter while such a task waits takes the task away from the cloud AI.
- **A check started in a Claude chat** (the connector) shows Claude only the excerpts it may read; the result page then
  offers *Read them now* for the local ones, on this computer. When the main model itself runs on this computer, it
  also reads the *Only a local AI* excerpts, so its summary and notes are left out of the Claude chat (the connector
  says so).
- **When the local model's answers cannot be used** (after three tries), those excerpts show no judgement: *Read them
  again* tries once more, or you judge them.
- **Search by meaning**: an embedding server on another computer receives no restricted passage (those are found by
  their words), and no glossary term or code whose text may carry their words.

The local model's own *Start*, and what happens when memory is short: [A model on your own
computer](local-models.md#the-local-models-own-start-and-your-computers-memory).

## What Claude has read

ENLENS writes down every passage at the moment it leaves for Claude (Claude Code, the Claude API, a Claude chat through
the connector) or for another cloud provider, with the provider that received it.

- A document's details on the Documents page (the arrow at the end of its line) show the share of its text under
  *Sent to Claude*; *See what it read* lists the passages, when, and for which feature.
- *Settings* › *General* › *Your data* › *What was sent to the cloud* downloads the whole list of the open project
  (CSV, with a *Provider* column), for example for a data management plan. For a project made before ENLENS 0.11 the
  list starts with the results ENLENS recorded then.
- Changing a document to *Only a local AI* applies to everything not yet answered; what Claude already read stays in
  the results and the list. Removing a document takes its passages out of everything still waiting for Claude Code. A
  check that was waiting for Claude Code when a document's setting changed stops waiting and says so: those excerpts
  then go to the local model or to you.

**A cap.** In a document's dialog you can set *Claude may read at most N %*. Once Claude has read that much, the rest
of the document is treated as *Only a local AI*. The cap is checked when tasks are made, so a running check can go over
it by one batch of excerpts.

## Working together

Nothing of yours goes to a colleague until you send it: in a file you send yourself, or through a storage space or
shared folder you chose for the project ([Work together](together.md#through-a-shared-folder)). ENLENS writes into a
shared folder on this computer; your cloud service (OneDrive, Dropbox) or network drive then carries it, under your
institution's terms.

### What goes into the shared folder

- **What you shared, and nothing else of your own work**: the checks, sets of themes, codebooks, notes, highlights,
  your own log entries and links between terms you shared, whole, and again whenever they change. A shared check
  carries the words its excerpts quote, the judgements on them under each person's name, and the AI's answers.
- **What belongs to the project**: the documents' text and original files (once for the whole team), who may read each
  with AI, the bibliography (without where its attachments are on your computer), the AI's work on the documents and
  people's reviews of it, the entries ENLENS writes in the research log about the documents, proposals and their
  answers, and who holds which role. Also your name, your ENLENS version and the project's name, so colleagues know
  whose work is whose.
- **With the switch *Keep documents marked Only a local AI or No AI out of the shared folder* on**, those documents'
  text and files stay on your computer, with the AI's work on them and the passages of them a check handed to an AI.
  Your shared items still carry what they say about those documents: **the words their excerpts quote, your notes on
  them, the judgements, and the documents' titles** (colleagues need the title to know which file to add). To keep such
  a document's words out of the folder entirely, do not share the checks or notes that quote it.

### What never goes there

Your private items, and a colleague's private item that reached you in their whole-project zip. Nor does a check still
being worked on (it goes once it is done), your earlier versions (*History*), your search index and glossary, your
settings, the project's database itself, or any path on your computer. Before it writes, ENLENS checks what it is
about to write: a sync round (ENLENS's regular exchange with the shared folder) that would carry anything you have not shared writes nothing. ENLENS also refuses a shared
folder that holds the project or its own data folder, since the cloud service would then copy your whole database to
the team.

### Who can read the folder

Anyone who has access to it, as with any other file there: your colleagues, and whoever your institution's storage
lets in. The files are ordinary zip files, neither encrypted nor signed, so someone else who can write in the folder
could write in a colleague's name. What such a file still cannot do on your computer is listed in
[Safety](together.md#safety). Share the folder only with your team, and use storage your institution approves for the
documents you hold: a folder on the institution's OneDrive or network drive keeps them within its storage.

### Stopping

- **Unshare** an item: it stops going, and at the next round it leaves the folder. Colleagues who already brought it in
  keep it, marked as withdrawn, and it reaches nobody else through them.
- **Turn the switch on later**: at the next round, what your copy had written of the documents it keeps out leaves the
  folder. What a colleague already brought into their project stays with them.
- **Stop using this folder** (*Team* › *People and settings*): your copy stops writing and reading there. It removes
  nothing from the folder, so unshare first what should leave it.
- **A document removed from the project** leaves every copy, but not yet the folder: its reading and its file stay
  there, where anyone with access to the folder can still open them (to be fixed in a later release). The exception is
  a document marked *Only a local AI* or *No AI* while the switch is on: what your copy wrote of it leaves the folder at
  the next round, also after you removed it.
- A cloud service may keep earlier versions of files, or deleted ones, for a while (its version history or bin), so
  something taken out of the folder may still be there for a time.

### Through a storage space of your team's own

A storage space (at Backblaze or Cloudflare, or a folder in your institution's drive;
[A storage space of your team's own](storage-space.md)) holds the same things as a shared folder, with three
differences:

- **Everything is locked before it leaves your computer.** Each file is encrypted with the project's key (AES-256-GCM)
  and signed with your own key (Ed25519). The project's key travels only inside an invite link, after `#` (a part of
  a link that browsers do not send over the network), and to each member sealed with their own key; the storage company
  never holds it. The company can see how many files exist, how large they are and when they change, but nothing inside
  them: no text, no people's names and no document titles (each document's reading and file are stored under a coded
  name made with a key the company does not have).
- **A file in someone else's name is set aside.** Your copy takes a file only when it is signed by the member whose part
  of the space it is in, according to the list of members the owner's copy signs. A file anyone else put there never
  comes into your project; *Team* › *Activity* lists it. At Backblaze, each colleague's key can write only in their own
  part in the first place.
- **Removing a colleague** deletes their keys to the space and replaces the project's key for those who stay, so what
  is written afterwards does not open for them. What they already had stays with them, as with *Unshare*. In a drive,
  the folder may stay shared with them until someone stops sharing it ([Removing a colleague from the drive
  folder](storage-space.md#removing-a-colleague-from-the-drive-folder)).

**In your institution's drive**, each person signs in with their own account and an app password kept on their own
computer. An app password opens your whole account at the drive, not only the team's folder: make one for ENLENS
alone, and remove it when you stop. ENLENS reads the names of the folders at the top of your drive (only their names),
to choose a free name and to find a folder shared with you. The drive's administrators see the folder's name, which
contains the project's name, and the accounts it is shared with; its files are locked to them as to a storage company.

**Your other account** (one person on two computers): your private work goes from one of your accounts to the other
only when the owner marked both as you **and** each account turned it on, on its own computer. It is locked with a key
that only your other account's own key opens, so colleagues, who hold the project's key, cannot read it. Compare the
check code on both computers before you turn it on: it shows that the account you send to is really yours
([Your other account](storage-space.md#your-other-account-your-private-work-on-both-computers)).

The keys (the project's, your own, the space's) are kept in this computer's keychain (on a computer without one, in a
file in ENLENS's folder that only you can read), never in the project, a zip or the space. The space is never the only
copy of anything: every copy holds the whole project, so a space lost or deleted loses nothing. Deleted files are gone
for good at Backblaze after a day.

### The owner and who may read with AI

In a project with an owner ([Work together](together.md#the-owner-and-proposals)):

- **Stricter, at once.** Anyone may make a document stricter (*Only a local AI*, *No AI*): it applies in every copy at
  once and is never a proposal.
- **Looser, only with your own click.** Letting more AI read a document is for the owner and the Co-owners to decide; a
  Member's looser setting takes effect nowhere until one of them accepts it. Even then nothing loosens on your computer
  by itself: *Team* › *Activity* offers it to you ([More AI is offered, never
  applied](roles.md#more-ai-is-offered-never-applied)). When the switch keeps the document out of the shared folder,
  accepting asks first, because its text and file then go into the folder too.

A project without an owner keeps the strictest setting among the copies.

### Files instead of the folder

*Send what you shared* gives a colleague the documents and what you shared, and nothing private, not even in parts of
the file a program could still read after a deletion, nor where your documents' files are on your computer. *Download
the whole project* holds your private work too, for moving the project to another computer of yours; it records whose
each item is, so a colleague's private item that reaches you this way stays theirs and is never passed on from your
copy ([Project zips](together.md#project-zips)).

### Moving to another computer

*Move ENLENS to another computer* makes a file with your projects and, if you choose, your settings
([Moving to another computer](together.md#moving-to-another-computer)). Saved API keys are never in it. On the new
computer, a server address of the old one (for what ENLENS reads, or for text recognition) is never taken silently:
each has its own tick box, off. A document removed by a colleague's word is kept aside on your computer for 30 days, so
it can be restored; it is in no zip, and is then deleted.

## How it is enforced

In code, where every AI task is made and run, never by an instruction in a prompt:

- each task is labelled with the most restricted setting of the documents it names;
- a task is refused before any model is asked when its setting does not allow that model;
- the queue only ever hands out tasks the agent that takes them may read: Claude Code's tasks to Anthropic's, Codex's
  to OpenAI's, Antigravity's to Google's;
- the connector's tools (search, concepts, document profiles, checks) give Claude counts instead of restricted text,
  leave out what a model wrote in its own words after reading restricted text, and show a document marked *No AI* as
  *Restricted document 3*, because a title can name a person;
- a project zip holds the files of the documents the project has now, not those of documents you removed;
- a zip for a colleague and the shared folder take what each shared item covers from one place, so the two can never
  disagree about what is private, and a round that would write anything not shared writes nothing.

**The Claude Code run that ENLENS starts works in a box of its own.** It starts in an empty folder, away from the
projects' databases, and has no tool that reads, writes or searches files, runs commands or browses the web: only the
one that starts its helpers. It takes nothing from your own Claude Code either (not your settings, hooks or `CLAUDE.md`
instructions, not your other plugins or your claude.ai connectors) and loads only ENLENS's plugin. So all it can see
are the passages ENLENS puts in its tasks. The sign-in window ENLENS opens also starts in an empty folder without those
tools.

<details>
<summary>The Claude Code options behind this</summary>

These are options of Claude Code itself (`--tools`, `--restricted`, `--plugin-dir`), used when your Claude Code knows
them; an older Claude Code is only denied the file, shell and web tools by name.

</details>

### How each agent is closed in

Codex and Antigravity are closed in as far as each allows, in the same way as Claude Code: [Codex and
Antigravity](other-agents.md#how-each-agent-is-closed-in).

## Your Claude account and licences

*Set up Claude* and *Settings* › *AI* › *Your Claude account and your documents* show **What happens to the text Claude
reads**:

| Plan | Terms |
| --- | --- |
| Personal (Pro, Max) | Consumer terms. Anthropic may use your sessions for training when the account's model-improvement setting is on: turn it off at claude.ai/settings/data-privacy-controls before Claude reads licensed documents. |
| Team, Enterprise, the Claude API | Commercial terms. |

The panel cites Anthropic's data-usage page and the date it was checked; that page is the authority. Documents that
must stay in the EU: mark them *Only a local AI*.

> [!CAUTION]
> For paywalled literature, check with your library whether your licences allow text and data mining with an outside
> service, or keep those documents to a local model.

---

Next: [Claude Code →](claude-code.md)
