[Manual](../MANUAL.md) › The command line

# The command line

> **In short**
> - ENLENS installs three programs: `enlens-gui` starts the app, `enlens` does everything else from a terminal (also
>   as `python -m enlens_claims`), and `enlens-mcp` is the [connector](claude-code.md#claude-in-a-chat-the-connector)
>   for a Claude chat.
> - Every `enlens` command works on one project folder, named with `--ws FOLDER` (default `./workspace`). Any project
>   folder works, including the app's own.
> - Most of this can also be done in the app. The [SDG pack](sdg-pack.md)'s pipeline and a few specialist commands
>   (measuring readers, validation, some exports) exist only here.

This page is for people who script ENLENS or install it for others. Each `#` comment says what a command does.

## The app

`enlens-gui` starts the app and opens it in your browser, the same as the ENLENS icon does.

```bash
enlens-gui                 # opens http://127.0.0.1:8765 in your browser
```

| Option | Effect |
| --- | --- |
| `--home FOLDER` | Where projects, history and settings live (default `~/enlens`). |
| `--port 8600` | Another port (8765 unless you set one; when it is taken, the next free one is used). |
| `--headless` | Do not open a browser. |
| `--local-only` | Switches the cloud off for good: nothing can be sent to a cloud model ([Settings](settings.md#for-whoever-installs-enlens)). |
| `--make-launcher` | Makes the ENLENS icon; `--home` and `--local-only` given with it are built into the icon ([Install](install.md#the-enlens-icon)). |
| `--host 0.0.0.0` | Opens the app to your network (see the warning under this table). |

The app listens on this computer only, and answers only to the link it opens: each run makes a new key (a
**token**), which comes after `#token=` in the link. The terminal prints that link too. When the app was started from
the icon, the key is in `app-token-<port>.json` in the data folder, readable by your account only. The app loads
nothing from the internet: no fonts, scripts or analytics from other sites. Stop it with <kbd>Ctrl</kbd>+<kbd>C</kbd>
or *Quit*.

> [!WARNING]
> `--host 0.0.0.0` exposes the app to your network. Open the link the terminal prints (it ends in `#token=…`), and
> only by IP address. Do this only on a network you trust.

## Checking hypotheses

These commands make a project, add documents and check hypotheses, as the *Documents* and *Hypotheses* pages do.

```bash
enlens --ws myproject init
enlens --ws myproject ingest --ai-access local ~/Reports/ more.zip  # PDF, Word (.docx), HTML, text, Markdown, zips
enlens --ws myproject ingest scans/ --ocr auto --ocr-lang eng+nld   # scanned pages by OCR (default: auto, eng)
enlens --ws myproject ingest reports/ --exclude 'A_18_*'            # leave out files whose name matches
enlens --ws myproject embed --embed-model nomic-embed-text          # optional: search by meaning
enlens --ws myproject check "Green hydrogen production increases water stress in arid regions." --code 6.4
enlens --ws myproject check "..." --decompose --embed-model nomic-embed-text
enlens --ws myproject batch hypotheses.csv --out results.csv
enlens --ws myproject history --limit 20                            # or --csv all_checks.csv
enlens --ws myproject frameworks
enlens detect                                                       # local servers and their models
```

`check` (or its other name, `hypothesis`) prints the result as JSON: the answer, the documents on each side, and for
each part the judged passages with their quotes and the passages read that bore on nothing. Its options match the
app's *More options*: `--decompose`, `--framework NAME --code CODE` (`--target` still works for SDG targets), `--k`,
`--per-doc`, `--no-expand`, `--threshold`, `--embed-model` and `--embed-url`. `check`, `batch` and `history` count a
judgement by the strictness set in the app's Settings (`--threshold` sets another for that one command), and give the
value they used in their output (`confidence_threshold`).

`ingest --ai-access` says who may read the new documents with AI, as the app asks when you add documents: `cloud` (a
cloud model such as Claude), `local` (only a local AI on this computer) or `none` (no AI; you judge them yourself).

- While the project has no default, `ingest` without `--ai-access` adds nothing and says so. This holds for every
  project made with the command line or the connector without a choice.
- On a project without documents, your first answer becomes the project's default.
- On a project whose earlier documents follow a default nobody chose, your answer applies to the new documents only.
  The earlier ones are left as they were, and `ingest` says how many there are; choose the project's default in the
  app (its Documents page asks).
- Once a default is chosen, `ingest` without the option uses it; with the option, the new documents get that setting,
  looser or stricter.

**Backends.** Every command that uses an AI model takes `--backend`, which says which model answers:

| Backend | What it is |
| --- | --- |
| `auto` | The default: the first local server running, Ollama first. |
| `ollama` | Ollama (`--url`, `--num-ctx`, `--think on\|off`). |
| `local` | An OpenAI-compatible server (`--url http://localhost:1234/v1`). |
| `anthropic` | The Claude API: the text read is sent to Anthropic. |
| `baseline` | An offline keyword demo. |

Without `--model`, a local backend uses a chat model its server already holds in memory, or else the one downloaded
most recently, and says which. The Claude API uses `models.verify` of the project's `config.json`. `--num-ctx` is
`auto` unless you set it: the smallest of 8,192, 12,288, 16,384 and 32,768 tokens that fits the largest task (for
`run`, the largest task waiting).

Every model command takes `--model-seed N` (by default the seed in Settings, 42). `enlens backend-check` tests the
connection to a backend and whether the model is there; with `--repeatable` it asks the same question twice and says whether the answers match.

## Exploring the documents

These commands do what the *Search*, *Codes*, *Concepts* and *Themes* pages do, and export a project for other
programs.

```bash
enlens --ws myproject search "electrolyser imports" --mode phrase --out hits.csv   # also --mode any|all|near --near 5
enlens --ws myproject search water --collocates                                    # the words around the hits
enlens --ws myproject terms --rebuild                                              # the glossary; --q water filters
enlens --ws myproject concept "proton exchange membrane" --references              # a concept card as JSON
enlens --ws myproject concept-map --n 40 [--doc ID] [--year-from 2015] [--json]    # the concept map, in words
enlens --ws myproject profile --keywords-only --out profile.xlsx                   # codes by keywords, no model
enlens --ws myproject profile --framework sdg_goals --level group --limit 50       # the AI labels 50 passages
enlens --ws myproject themes --k 20 --mode auto --name-with-model --out themes.xlsx
enlens --ws myproject resolve <doc_id> [--name "the plant"]                        # follow references
enlens --ws myproject annotate <doc_id> --hyp <hyp_id> --layers judgements labels --out highlighted.pdf
enlens --ws myproject export-flexiconc project.sqlite [--no-embeddings]
enlens --ws myproject export-qdpx project.qdpx [--framework NAME]   # for NVivo, ATLAS.ti, MAXQDA (REFI-QDA)
enlens --ws myproject export-qdc NAME codebook.qdc                  # one codebook, REFI-QDA
enlens --ws myproject import-qdc codebook.qdc [NAME] [--title T] [--codebook TITLE] [--home]   # a codebook from NVivo, ATLAS.ti, MAXQDA (.qdc or .qdpx)
enlens retractions myproject [--check]                             # retracted or corrected works (Crossref)
enlens measure [--folder DIR] [--ws PROJECT] [--timings] [--report FILE.md]       # how well ENLENS reads
enlens validate prepare|score|report [--project NAME] [--again NAME] [--latest DIR] [--out FILE.md]   # the AI's answers against known right answers
enlens validate person --project NAME [--label NAME]   # a real project's judgements made by you, as right answers (no AI)
```

`retractions` sends the DOIs of your bibliography and documents to Crossref (and, for works without a DOI, their
title, first author's family name and year); without `--check` it only shows what the last look found
([Retractions and corrections](bibliography.md#retractions-and-corrections)). `measure` and `validate` are explained in
[How documents are read](how-documents-are-read.md#measuring-how-well-enlens-reads).

## Projects, Claude Code and the queue

These commands move projects between computers and prepare work for Claude Code
([Work together](together.md), [Claude Code](claude-code.md)).

```bash
enlens --ws myproject export-project myproject.zip [--shared]       # the whole project in one zip (--shared: only what you shared)
enlens import-project myproject.zip --ws copy_of_project            # into a new (or empty) folder
enlens import-all moved.zip --moving|--both [--settings]            # the zip of "Move ENLENS to another computer"
enlens --ws myproject bring-in colleague.zip [--anyway]             # a colleague's work (Work together)
enlens --ws myproject reset-corpus --yes                            # remove every document and what was made from them
enlens claude-setup [--print-only]                                  # the Claude Code plugin
enlens --ws myproject prepare label|link|theme|resolve|check ["hypothesis"]   # tasks for Claude Code
enlens --ws myproject queue status|run|first|hold|go|reset|withdraw [kind]    # the queue (run: answer it here)
enlens update [--check]                                             # a new version (Install and update)
```

`import-all` asks who this computer is: `--moving` when you move to it (only on a computer with no project yet; you
stay the same person), `--both` when you will use both computers (this one becomes a second person in your projects;
[Moving to another computer](together.md#moving-to-another-computer)). `queue` does from a terminal what *Settings →
AI → Work waiting for Claude Code* does: `first`, `hold` and `go` act on one kind of task, `reset` clears the order and
every hold, and `withdraw` takes a kind (or, with no kind, everything) out of the queue, along with the checks
that wait for it. A kind on hold goes neither to `enlens run`, `enlens queue
run` nor `enlens export-tasks`.

<details>
<summary>The acceptance measures (for choosing models)</summary>

```bash
enlens --ws pilot acceptance samples|measure|search                 # the acceptance measures
enlens --ws pilot acceptance queue --kind label --model haiku [--again]   # a run through the queue
enlens --ws pilot acceptance score [--apply]                        # score the runs (docs/MODEL_CHOICE.md)
enlens --ws pilot benchmark --backend ollama --model qwen3:8b --sample 30  # test a model (A model on your own computer)
```

`export-tasks` warns when asked for the kinds `label`, `link`, `theme` and `resolve`: the file queue
([The file queue](sdg-pack.md#the-file-queue)) works for them, but their tasks are made per project run and are
usually answered in the app.

</details>

## The project's database

A project is a plain folder with one SQLite database, `enlens.sqlite`, which any SQLite tool can open. Character
offsets in `evidence` and `verifications` point into `documents.text`. Removing one document keeps past checks intact
(each check stores the passages it showed); removing all documents also removes every check.

The folder also has `cache/`, with each document's words for the keyword index (`search.sqlite`) and each
document's reading for the glossary (`glossary.sqlite`). They are kept so that adding a document does not read every
other one again. Both are made from the documents and kept up to date by themselves; neither goes into a project's zip
or a sync with colleagues. You can delete the folder at any time: the next search and the next glossary are then a
little slower, once. If a cloud service (Dropbox, OneDrive) copies the project folder, you can leave `cache/` out.

When you add documents, ENLENS reads up to three files at a time, each in a process of its own. To read one at a
time, set `ENLENS_READ_WORKERS=1`; any other number sets how many at once.

<details>
<summary>The tables</summary>

| Table | Holds |
| --- | --- |
| hypotheses | Every hypothesis checked: text, framework and code, options, the parts found, note, batch |
| user_claims | Each claim checked (a hypothesis as written, or one of its parts) with its search terms and the model's summary; its grades are in `verifications` with `subject_kind` `user_claim` |
| documents, pages, passages | Source text, page spans, passages with `section` (body, references, reference_like, unreadable) and screen score |
| embeddings | One vector per passage and embedding model (float32, unit length) |
| tasks, results | Every model call, its payload and status; every answer with model, prompt version, validity and errors |
| verifications | One row per passage read, with its grade, quote and offsets; a person's judgement (`user_*`), the AI's scope note, and its earlier judgements when it read the excerpt again (`ai_history_json`, `reread_json`) |
| paragraphs, headings | Where each paragraph (with its page) and heading of a document starts, found when it was added |
| second_opinions | A second model's grade of each excerpt it read again (never used for an answer) |
| task_claims | The batches of queued tasks handed out to Claude Code: who took them, when, model, helper; `tasks.queued`, `claimed_by`, `step`, `again` and `results.route`, `helper`, `step` belong with it |
| meta | Thresholds used by the pack, and the corpus version (the search index and the glossary are brought up to date when it changes) |
| `reader`, `app_version` | `documents.reader` is the reader that read a document's text (1 for every document read before 0.15) and `documents.app_version` the ENLENS version that read it; `app_version` in `results`, `runs`, `labels`, `theme_runs` and `hypotheses` is the version that made each (empty: made before 0.15) |
| bib_items, bib_links | The bibliography's works (title, creators, year, DOI, web address, Zotero link, the files Zotero keeps with their checksums) and which document each is (`status`: `auto` for the same file or DOI, `probable`, `confirmed` or `rejected` by a person; `method`: `file`, `doi`, `title`, `person`); where it came from is in `meta` (`bibliography`); `documents.file_title` keeps the file's own title while a linked work's title replaces it (`meta` `titles_version` rebuilds the keyword index) |
| people, judgements | The people whose work is in the project (id and name), and each person's own judgement of an excerpt; the one in force is copied to `verifications.user_*`, with `user_by`; `reviews.person_id` says who made a review |
| sync_seen, sync_copies, sync_removed, sync_log | Every state of a result, set of themes or codebook that was sent or brought in (its fingerprint); a colleague's version kept beside yours (a sync clash); what was removed here; each colleague's work brought in, with its report. `documents.text_fp` is a fingerprint of a document's text; `meta` `project_uid` says which project a copy belongs to |
| vca_targets, vca_refs, doc_refs, claims, claim_targets, evidence, interactions, vca_claims, reviews | The SDG pack ([its tables](sdg-pack.md#the-packs-tables)) |

</details>
