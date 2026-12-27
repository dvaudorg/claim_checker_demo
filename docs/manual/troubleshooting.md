[Manual](../MANUAL.md) › Troubleshooting and limits

# Troubleshooting and limits

Find your problem by topic: [Install and update](#install-and-update) · [The icon and the app](#the-icon-and-the-app) ·
[Claude](#claude) · [Codex and Antigravity](#codex-and-antigravity) · [Local models](#local-models) · [Documents](#documents) · [The SDG pack](#the-sdg-pack) ·
[Limits](#limits). Still stuck? [Report a problem](settings.md#reporting-a-problem).

Two files in the data folder (`~/enlens` unless you chose another) often say why: `logs/enlens.log` (the app) and
`logs/update.log` (updates).

## Install and update

| Problem | Fix |
| --- | --- |
| The install line stops with "does not match the release's checksum" | The download was cut off or changed on the way; nothing was installed. Run the line again later. |
| The install line on Windows says *ENLENS cannot be replaced while these programs run from its folder* | ENLENS or Claude Code is still running (Claude Code keeps ENLENS connected, which runs ENLENS's own Python). Choose *Quit* and close Claude Code: the Claude app and every terminal or editor where it runs. The line goes on by itself once they have closed; nothing was changed before. If one does not close, end it with the `Stop-Process` line it shows. |
| The install line on Windows says uv could not install ENLENS, "Access is denied" | A program still used ENLENS's folder (lines before 0.15.5 did not wait for it). Quit ENLENS, close Claude Code and run the line again. |
| On Windows, every `enlens` command says "uv trampoline failed to canonicalize script path", and the icon does nothing | An install before 0.15.5 ran while Claude Code had ENLENS connected and left ENLENS's folder half removed. Close Claude Code and run the install line (or *Install-ENLENS-Windows.cmd*) again: it installs ENLENS whole. Your projects were not touched. |
| The install on Windows says "ENLENS was installed, but C:\Users\…\enlens.exe is missing", with odd letters in the name | Your user folder has a letter with an accent (C:\Users\Dávid), which installers before 0.15.2 misread. Run the install line or *Install-ENLENS-Windows.cmd* of 0.15.2 or later: it installs over the half-done copy and makes the icons. |
| macOS says *Install ENLENS.command* was "Not Opened" | The file is not signed by an Apple developer. Click *Done*, then allow it once in *System Settings → Privacy & Security → Open Anyway* ([Install](install.md#or-download-a-file-and-double-click-it)), or paste the install line in Terminal instead. |
| Windows says it protected your PC, or the browser calls *Install-ENLENS-Windows.cmd* uncommon | The file is not signed. Keep it, then *More info → Run anyway*, or paste the install line in PowerShell instead. |
| There is no *Update* button in the sidebar | It shows only when there is an update, in the place of *Quit*. To look now, or to see why a look failed: *Settings → General → Check for updates*. |
| *Update* says it cannot update | It says why. Offline: try again later. Files of a git copy edited by hand: keep them with `git stash` (or undo them), then update. One-line install on Windows before 0.15.4: choose *Quit* and run the install line again in PowerShell. |
| On Windows, a note says *The update to … did not finish* | ENLENS closed to install the new version but could not. Most often Claude Code still had ENLENS connected: close Claude Code, then press *Update* again. The details are in `logs/update.log`. |
| Settings shows an older version after updating | That copy was still running. Choose *Restart now* on the notice at the top of the page, or *Quit* and open ENLENS from its icon. |
| The page keeps saying *Starting ENLENS …* | After 90 seconds it says ENLENS did not come back: open it again from its icon (or with `enlens-gui`), and look in `logs/enlens.log` for the reason. |

## The icon and the app

| Problem | Fix |
| --- | --- |
| Double-clicking the ENLENS icon does nothing | Look in `logs/enlens.log`. Run the install line again (one-line install), or `enlens-gui --make-launcher` again after moving or reinstalling Python (git copy), with the same `--home` and `--local-only` as before: this command does not keep them. On macOS, if the icon was copied from another computer, right-click it and choose *Open* once. A local-only icon opens nothing while an ENLENS started without local-only is busy: choose *Quit* in that one, then open the icon again. |
| The page says *Open ENLENS from its icon* (a bookmark, or a tab opened by typing the address) | Since 0.17.2 the address alone does not open ENLENS: the key is in the link the icon opens, so no one else on this computer can use it. Double-click the ENLENS icon, or run `enlens-gui`. A tab left open from before ENLENS started again says the same: its key no longer works. For a bookmark, *Settings → Technical → Your link to ENLENS → Copy my link*; it works until ENLENS stops. Once, right after updating to 0.17.2, the open tab says so too: open ENLENS from its icon. |
| The icon is a blank square (macOS) or a plain shortcut (Windows) | It was made before 0.10.2 without Pillow. Open ENLENS once with 0.10.2 or later: it gives the icon its picture (on macOS, if Finder still shows the blank one, `killall Finder`). Or make the icon again: `enlens-gui --make-launcher`. |
| On Windows, black windows flash open and closed while ENLENS runs, taking the focus | ENLENS before 0.15.3 started Claude Code, Tesseract and its updates in windows of their own. Update ENLENS. |
| "The original file is no longer at …" | The file was moved or renamed after it was added; the app still has its text. Put it back, or add it again. |
| Projects shows a project as *cannot be opened*, saying its settings file is damaged | `config.json` in the project's folder no longer reads (cut off by a crash or a sync tool, or edited by hand). ENLENS never writes over it. Put back a copy from a backup, or move `config.json` out of the folder: the project then starts again from ENLENS's own settings; its documents and work are not in that file. |
| Projects says a project *was saved by a newer ENLENS* | A newer version (on this computer, or a colleague's on a folder you share) changed the project in a way this one does not know. ENLENS does not open it, so it cannot change it wrongly: update ENLENS (*Settings → General → Check for updates*), then open it again. |
| On Windows, removing a project says "a file in it is still open" | Another program still has a file of the project open: a sync tool (OneDrive, Dropbox), a search index or an antivirus check. Wait a moment and try again. Before 0.15.7 ENLENS itself held the project open on Windows, and removing it failed with an error: update ENLENS. |

## Claude

| Problem | Fix |
| --- | --- |
| *Set up Claude* cannot install Claude Code | No network, or the installer was blocked. Install it with Anthropic's set-up page (linked under *Technical details*), then press *Set up Claude* again. |
| *Set up Claude* keeps waiting for the sign-in | Finish signing in in the window it opened (and in the browser page that window opened), then press *I have signed in*. No window? Open Terminal or PowerShell, type the line the page shows (it goes to an empty folder of ENLENS, then starts `claude`), and sign in. |
| Claude Code answers with the wrong Claude account | The sidebar card (hover *Claude, on your plan*) and *Settings → AI* name the account it uses. To switch, type `claude auth logout` in Terminal or PowerShell, then press *Check again* and *Set up Claude* in *Settings → AI*: the sign-in window opens, and you sign in with the other account. |
| Nothing happens after pressing an AI button | Work waits for the agent: press *Start Claude Code* ([Claude Code](claude-code.md#start-claude-code)), or *Start Codex* or *Start Antigravity* when you chose one of those. |
| "No Claude API key" | Export `ANTHROPIC_API_KEY` or enter it in Settings, or use a local model or the file queue. |
| "Cloud models are switched off" / "Allow cloud models first" | A key billed per use (the Claude API or another provider) sends the passages read off the computer, so the app asks you first: pick *API key* in *Settings → AI* and say yes. |
| "The Claude API rejected the key" | Copy the key again from platform.claude.com (Settings › API keys), and check it has credit. |

## Codex and Antigravity

Both are built against stand-ins and not yet tried with real accounts, so tell us what you meet
([Report a problem](settings.md#reporting-a-problem)).

| Problem | Fix |
| --- | --- |
| *Set up Codex* (or *Antigravity*) cannot install it | No network, or the installer was blocked. Install it from the maker's page ([Codex](https://github.com/openai/codex), [Antigravity](https://antigravity.google/docs/getting-started)), then press *Check again* in the step. |
| *Start Codex* says Codex was not found | Set it up in *Settings → AI* (*Set up Codex*). If you installed it yourself, press *Check again* there; `ENLENS_CODEX=/path/to/codex` names the program (`ENLENS_AGY` for Antigravity). |
| The sign-in step keeps waiting | Codex opens your browser by itself: finish signing in there ([Codex sign-in](https://learn.chatgpt.com/docs/auth)), then press *I have signed in*. Antigravity opens one terminal window: sign in there and in the page it opens. No window? Open Terminal or PowerShell, type the line the step shows, and sign in. |
| *Start* says it is not signed in | Sign in once from *Settings → AI*, then press *Start* again. Antigravity does not say whether it is signed in until it runs, so the step may only confirm after the first try. |
| The run stopped, saying the plan's usage limit was reached | The queue keeps the work. Start again when the limit resets (the page says when, if the agent did), or choose what happens next under *At your plan's usage limit* ([Claude Code](claude-code.md#at-your-plans-usage-limit)). |
| *Start Antigravity* refuses: it does not offer its sandbox | ENLENS starts Antigravity only with its `--sandbox` switch (and `-p`), which it looks for in `agy --help`. Update Antigravity, then press *Start Antigravity* again. |
| The report says a helper *tried to use* a tool and Antigravity refused it | A helper only needs ENLENS's own tools, so text in one of the passages it read probably told it to (prompt injection). Nothing ran. Look at that batch's passages; the run went on. |
| Antigravity asks you to sign in again, though your own Antigravity is signed in | ENLENS runs Antigravity with a home folder of its own, so your settings never reach it. Where Antigravity keeps its sign-in in the home folder, ENLENS's copy needs its own: sign in once from *Settings → AI*. |
| Excerpts of a document never reach Codex or Antigravity | The document must allow that company: OpenAI for Codex, Google for Antigravity ([Privacy](privacy.md#other-cloud-providers)). In a shared project you tick them yourself, and the owner may limit the providers the team may use: the waiting check then names the limit and who set it. |
| Every task on Antigravity uses Gemini 3.8 Flash | A free Google account offers that model only. Google AI Pro adds Gemini 4 Argon and Hydrogen, Ultra also Gemini 4 Carbon ([the line-ups](models.md#the-recommended-models-of-each-provider)). |

## Local models

| Problem | Fix |
| --- | --- |
| "No local model server is running" | Start Ollama (or `ollama serve`) or LM Studio's server; `enlens detect` lists what is found. Or choose `--backend baseline` / the offline demo to try things out. |
| The app says it cannot reach Ollama | Start the Ollama app (or `ollama serve`) and check the address in Settings (default `http://localhost:11434`). |
| "Ollama has no model …" | Download it: `ollama pull <model>`, then pick it again in Settings. |
| "The local server … has no model" | Load the model in LM Studio, start llama.cpp with it, or name another with `--model` or in Settings. |
| *Test connection* warns about Ollama's cloud | The model runs on Ollama's servers, which do not support the JSON format the app needs, and the text leaves your computer. Pick a model downloaded with `ollama pull`. |
| "This task needs about N tokens of context" | Set the context length to automatic in *Settings → Technical* (the default), or raise it (`--num-ctx`). 16,384 covers every task of the app. |
| A check with a local model takes very long | The progress panel shows where the time goes. A long "loading the model and reading the prompt": the model is too large for the memory (check Activity Monitor) or the computer is swapping. A long "reasoning": set *Reasoning* to off. |
| A check with reasoning takes half an hour | Set *Reasoning* to *Only when judging excerpts* with a budget (1,500 tokens is the default; lower it for a slow computer). |
| "… sent nothing for 600 seconds" | The model did not start or stopped answering: usually too little memory. Close other apps or choose a smaller model. |
| "… used its whole allowance … on reasoning" | The model kept reasoning without answering. Give reasoning a budget (*Settings → AI*, the default 1,500 tokens), choose *Only when judging excerpts*, or set it off. |
| "… got stuck writing blank space" | A known failure of some models with fixed-format answers. It counts as one failed try of that task (and so does an answer cut off at the length limit): it is asked again, and the check goes on with its other parts. If it keeps happening, set *Reasoning* to off or choose another model. |
| Excerpts wait with *Waiting for your local model* | Too little memory was free to start it ([A model on your own computer](local-models.md#the-local-models-own-start-and-your-computers-memory)). Close programs and press *Read them now on this computer*, or choose a smaller model. |

## Documents

| Problem | Fix |
| --- | --- |
| An empty document, or *Scanned: no text* | No text layer (a scanned PDF). Install Tesseract ([Install](install.md#scanned-pdfs-optional)) and add the file again, or run OCR yourself (`ocrmypdf in.pdf out.pdf`). |
| A document reads badly | Look at its *Reading* panel and fix it with *Leave out*, *Restore*, *Text starts here* or *Text ends here* ([Look at how a document was read](reading.md#the-reading-view)). For a text file, add the PDF instead if you have it. |
| An error about vectors of different sizes | The embedding model changed since search by meaning was set up: on the Documents page, press *Set up search by meaning* (or run `enlens --ws FOLDER embed`). |
| "Remove all documents" is refused | The project also holds results of the SDG pack (extracted claims, VCA verifications). Remove documents one by one, or run `enlens --ws FOLDER reset-corpus --yes` if you mean it. |

## The SDG pack

| Problem | Fix |
| --- | --- |
| `load-vca` totals differ from the paper | The workbook layout or colours changed. Check `_fill_sign` in `vca.py`; theme colour 9 is read as green. |
| A document did not match its reference | Put the DOI in the file name (`10.1016_j.ijhydene.2022.11.024.pdf`), use a `manifest.csv`, or add a `doc_refs` row by SQL with method `manual`. |
| A document is listed under `mostly_unreadable` | The PDF's fonts have no character map. Get another copy (often the publisher's) or OCR it, `reset-corpus` or ingest the new copy, and run `match-sources` again. |
| A source is flagged "very short" | It is probably a landing page or an agenda, not the cited work. Replace it, or leave it out with `--exclude`. |
| Many quotes fail | Look at `results.errors_json`. Usually the model tidied the PDF text; the retry prompt tells it to copy exactly. |
| Tasks stuck as `exported` | `enlens requeue KIND`. |
| Two workers' answers ended up in one results file | Give each worker its own scratch folder. Move the stray lines to the right file; `import-results` accepts any order. |

## Limits

What ENLENS cannot promise, and how to work with it:

- **Judgements and claims are model output until reviewed.** The quote check proves the quoted words exist; it does
  not prove that the judgement or the claim's fields follow from them.
- **"Nothing found" is about the passages read, not the documents.** A check reads the top `k` passages per part per
  round (search by meaning narrows the gap). Read more passages or search with other words. In the pilot, a search by
  hand of the full cited documents for 10 claims with no graded passage found partial support for 2 and a weak
  contradiction for 1; the other 7 had nothing anywhere in their sources. Retrieval misses some evidence, mostly where
  the source uses other words ("repurposing" for "upgrading").
- **The corpus is what you provide.** In the SDG pack, paywalled sources you cannot or will not process leave targets
  as "source missing".
- **Reading has limits.** Scanned pages need text recognition; a PDF read without its layout has no columns or
  tables; the words inside charts and diagrams are set aside. Check a document's *Reading* panel.
- **The SDG pack's screen is a heuristic.** Measure its recall on reviewed passages before relying on it for a new
  topic.
- **Inferred interactions** are co-occurrence within a document, not causal statements.
- **Confidences are uncalibrated.** In the pilot, model confidences were low (extraction mean 0.46), so with the
  default `accept_confidence` of 0.8 every claim went to review. Calibrate the threshold against reviewer decisions
  before using the automatic status.
