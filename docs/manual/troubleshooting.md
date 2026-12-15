[Manual](../MANUAL.md) › Troubleshooting and limits

# Troubleshooting and limits

Find your problem by topic: [Install and update](#install-and-update) · [The icon and the app](#the-icon-and-the-app)
· [Claude](#claude) · [Codex and Antigravity](#codex-and-antigravity) · [Local models](#local-models) ·
[Documents](#documents) · [The SDG pack](#the-sdg-pack) · [Limits](#limits). Still stuck?
[Report a problem](settings.md#reporting-a-problem).

When something goes wrong, two log files in the data folder (`~/enlens`, unless you chose another folder when
installing) usually say why: `logs/enlens.log` for the app, and `logs/update.log` for updates.

## Install and update

| Problem | Fix |
| --- | --- |
| The install line stops with "does not match the release's checksum" | The download was cut off or altered on the way, so nothing was installed. Run the line again later. |
| On Windows, the install line says *ENLENS cannot be replaced while these programs run from its folder* | ENLENS or Claude Code is still running. (Claude Code keeps a connection to ENLENS open, and that connection runs ENLENS's own Python.) Press *Quit* in ENLENS and close Claude Code: the Claude app and every terminal or editor where Claude Code runs. The line carries on by itself once they have closed; nothing was changed before that. If a program will not close, end it with the `Stop-Process` line the install shows. |
| On Windows, the install line says uv could not install ENLENS, "Access is denied" | A program was still using ENLENS's folder (install lines before 0.15.5 did not wait for it). Quit ENLENS, close Claude Code and run the line again. |
| On Windows, every `enlens` command says "uv trampoline failed to canonicalize script path", and the icon does nothing | An install before 0.15.5 ran while Claude Code was connected to ENLENS, and left ENLENS's folder half removed. Close Claude Code and run the install line (or *Install-ENLENS-Windows.cmd*) again: it installs ENLENS completely. Your projects were not touched. |
| On Windows, the install says "ENLENS was installed, but C:\Users\…\enlens.exe is missing", with odd letters in the folder name | Your user folder's name has an accented letter (C:\Users\Dávid), which installers before 0.15.2 misread. Run the current install line or *Install-ENLENS-Windows.cmd*: it installs over the half-finished copy and creates the icons. |
| macOS says *Install ENLENS.command* was "Not Opened" | The file is not signed by a registered Apple developer. Click *Done*, then allow it once in *System Settings → Privacy & Security → Open Anyway* ([Install](install.md#or-download-a-file-and-double-click-it)). Or paste the install line into Terminal instead. |
| Windows says it protected your PC, or the browser calls *Install-ENLENS-Windows.cmd* uncommon | The file is not signed. Keep it, then choose *More info → Run anyway*. Or paste the install line into PowerShell instead. |
| There is no *Update* button in the sidebar | The button appears only when an update is available, in place of *Quit*. To look for one now, or to see why the last look failed, use *Settings → General → Check for updates*. |
| *Update* says it cannot update | The message gives the reason. If you are offline, try again later. In a git copy with files edited by hand, set your edits aside with `git stash` (or undo them), then update. On Windows, an installation older than 0.15.4 cannot update itself: press *Quit* and run the install line again in PowerShell. |
| On Windows, a note says *The update to … did not finish* | ENLENS closed to install the new version but could not finish. Usually Claude Code was still connected to ENLENS: close Claude Code, then press *Update* again. The details are in `logs/update.log`. |
| *Settings* shows the old version after updating | The old copy was still running. Press *Restart now* on the notice at the top of the page, or press *Quit* and open ENLENS from its icon. |
| The page keeps saying *Starting ENLENS …* | After 90 seconds (five minutes while Windows installs an update), the page says *ENLENS did not come back*. Open it again from its icon (or with `enlens-gui`), and look in `logs/enlens.log` for the reason. |

## The icon and the app

| Problem | Fix |
| --- | --- |
| Double-clicking the ENLENS icon does nothing | Look in `logs/enlens.log`. If you used the one-line install, run it again. In a git copy, run `enlens-gui --make-launcher` again (needed after moving or reinstalling Python). On macOS, if the icon was copied from another computer, right-click it and choose *Open* once. |
| The page says *Open ENLENS from its icon* (after opening a bookmark, or typing the address) | The address alone does not open ENLENS: the link the icon opens carries a key, so that nobody else signed in to this computer can use your ENLENS. Double-click the ENLENS icon, or run `enlens-gui`. A tab left open from before ENLENS restarted shows the same message, because its key no longer works. To bookmark ENLENS, use *Settings → Technical → Your link to ENLENS → Copy my link*; that link works until ENLENS stops. |
| The icon is a blank square (macOS) or a plain shortcut (Windows) | It was created by a version older than 0.10.2. Open ENLENS once: it gives the icon its picture (on macOS, if Finder still shows the blank one, run `killall Finder`). Or create the icon again with `enlens-gui --make-launcher`. |
| On Windows, black windows flash open and closed while ENLENS runs, stealing the focus | Versions before 0.15.3 opened a window for each Claude Code run, text recognition and update. Update ENLENS. |
| "The original file is no longer at …" | The file was moved or renamed after you added it. ENLENS still has its text, so your work is safe. Put the file back, or add it again. |
| *Projects* shows a project as *cannot be opened*, saying its settings file is damaged | The project's `config.json` can no longer be read: a crash or a sync tool cut it off, or it was edited by hand. ENLENS never writes over it. Put back a copy from a backup, or move `config.json` out of the project's folder: the project then starts again with ENLENS's default settings. Its documents and work are not stored in that file, so they stay. |
| *Projects* says a project *was saved by a newer ENLENS* | A newer version of ENLENS (on this computer, or a colleague's, in a folder you share) changed the project in a way this version does not understand. ENLENS will not open it, so it cannot damage it. Update ENLENS (*Settings → General → Check for updates*), then open the project again. |
| On Windows, removing a project says "a file in it is still open" | Another program still has one of the project's files open: a sync tool (OneDrive, Dropbox), the Windows search index or a virus scanner. Wait a moment and try again. (Before 0.15.7, ENLENS itself kept the project open and removing it failed with an error: update ENLENS.) |

## Claude

| Problem | Fix |
| --- | --- |
| *Set up Claude* cannot install Claude Code | There is no network, or something blocked the installer. Install Claude Code from Anthropic's set-up page (linked under *Technical details*), then press *Set up Claude* again. |
| *Set up Claude* keeps waiting for the sign-in | Finish signing in, both in the window it opened and in the browser page that window opened, then press *I have signed in*. No window appeared? Open Terminal or PowerShell, type the line the page shows (it moves to an empty folder of ENLENS, then starts `claude`), and sign in there. |
| Claude Code works with the wrong Claude account | The card on the sidebar's status line (point at *Claude, on your plan*) and *Settings → AI* name the account Claude Code uses. To switch, type `claude auth logout` in Terminal or PowerShell, then press *Check again* and *Set up Claude* in *Settings → AI*. The sign-in window opens, and you sign in with the other account. |
| Nothing happens after pressing an AI button | The work is waiting for the agent to start. Press *Start Claude Code* ([Start Claude Code](claude-code.md#start-claude-code)), or *Start Codex* or *Start Antigravity* if you use one of those. |
| "No Claude API key" | You chose the Claude API but gave no key. Enter the key in *Settings → AI* (or set `ANTHROPIC_API_KEY` before starting ENLENS), or switch to Claude Code on your plan, or to a local model. |
| "Cloud models are switched off" / "Allow cloud models first" | An API key billed per use (for the Claude API or another provider) sends the passages the AI reads off the computer, so ENLENS asks your permission first. Choose *API key* in *Settings → AI* and confirm. |
| "The Claude API rejected the key" | Copy the key again from platform.claude.com (*Settings → API keys* there), and check that the account has credit. |

## Codex and Antigravity

ENLENS's support for Codex and Antigravity was built and tested against stand-in programs, not yet with real
accounts. If something goes wrong, please tell us ([Report a problem](settings.md#reporting-a-problem)).

| Problem | Fix |
| --- | --- |
| *Set up Codex* (or *Set up Antigravity*) cannot install it | There is no network, or something blocked the installer. Install it from the maker's page ([Codex](https://github.com/openai/codex), [Antigravity](https://antigravity.google/docs/getting-started)), then press *Check again* in that step. |
| *Start Codex* says Codex was not found | Set it up in *Settings → AI* (*Set up Codex*). If you installed it yourself somewhere unusual, press *Check again* there, or tell ENLENS where it is by setting `ENLENS_CODEX=/path/to/codex` before starting ENLENS (`ENLENS_AGY` for Antigravity). |
| The sign-in step keeps waiting | Codex opens your browser by itself: finish signing in there ([Codex sign-in](https://learn.chatgpt.com/docs/auth)), then press *I have signed in*. Antigravity opens a terminal window: sign in there and in the browser page it opens. No window appeared? Open Terminal or PowerShell, type the line the step shows, and sign in. |
| *Start* says it is not signed in | Sign in once from *Settings → AI*, then press *Start* again. Antigravity cannot report whether it is signed in until it runs, so the step may only confirm after the first run. |
| The run stopped, saying the plan's usage limit was reached | The unanswered work stays in the queue. Start again when the limit resets (the page says when, if the agent reported it), or choose what should happen next under *At your plan's usage limit* ([Claude Code](claude-code.md#at-your-plans-usage-limit)). |
| *Start Antigravity* refuses because Antigravity does not offer its sandbox | ENLENS only runs Antigravity with its `--sandbox` switch (and `-p`), which shuts it off from your files; it checks for the switch in `agy --help`. Update Antigravity, then press *Start Antigravity* again. |
| The report says a helper *tried to use* a tool and Antigravity refused it | A helper needs only ENLENS's own tools, so most likely text in one of the passages it read told it to do something else (a prompt injection). Nothing ran, and the run carried on. Look at the passages of that batch. |
| Antigravity asks you to sign in again, though your own Antigravity is signed in | ENLENS runs Antigravity with a home folder of its own, so that your personal settings never reach it. That copy needs its own sign-in: sign in once from *Settings → AI*. |
| Excerpts of a document never reach Codex or Antigravity | Each document must allow the company in question: OpenAI for Codex, Google for Antigravity ([Other cloud providers](privacy.md#other-cloud-providers)). In a shared project you tick these yourself, and the owner may limit which providers the team may use; a waiting check then names the limit and who set it. |
| Every task on Antigravity uses Gemini 3.8 Flash | A free Google account offers only that model. Google AI Pro adds Gemini 4 Argon and Hydrogen; Ultra also adds Gemini 4 Carbon ([the recommended models](models.md#the-recommended-models-of-each-provider)). |

## Local models

| Problem | Fix |
| --- | --- |
| "No local model server is running" | Start Ollama (the app, or `ollama serve` in a terminal) or LM Studio's server. `enlens detect` lists the servers it finds. To try ENLENS without any AI, choose the offline demo (`--backend baseline` on the command line). |
| The app says it cannot reach Ollama | Start the Ollama app (or `ollama serve`), and check the address in *Settings* (by default `http://localhost:11434`). |
| "Ollama has no model …" | Download the model with `ollama pull <model>`, then choose it again in *Settings*. |
| "The local server … has no model" | Load the model in LM Studio, or start llama.cpp with it, or name another model with `--model` or in *Settings*. |
| *Test the connection* warns about Ollama's cloud | The model you chose runs on Ollama's servers, not on your computer: your text would leave the computer, and those models do not support the answer format ENLENS needs. Choose a model downloaded with `ollama pull`. |
| "This task needs about N tokens of context" | The model's context length (how much text it can take in at once) is too small. Set it to automatic in *Settings → Technical* (the default), or raise it (`--num-ctx`); 16,384 is enough for every task in ENLENS. |
| A check with a local model takes very long | The progress panel shows where the time goes. If "loading the model and reading the prompt" takes long, the model is too large for the computer's memory, or the computer is swapping to disk (check Activity Monitor or Task Manager). If "reasoning" takes long, set *Reasoning* to off. |
| A check with reasoning takes half an hour | In *Settings → Technical → The local model*, set *Reasoning* to *Only when judging excerpts*, with a budget (1,500 tokens by default; lower it on a slow computer). |
| "… sent nothing for 600 seconds" | The model did not start, or stopped answering, usually because too little memory was free. Close other apps, or choose a smaller model. |
| "… used its whole allowance … on reasoning" | The model kept reasoning and never answered. Give reasoning a budget (*Settings → Technical → The local model*; 1,500 tokens by default), choose *Only when judging excerpts*, or switch reasoning off. |
| "… got stuck writing blank space" | Some models fail this way when they must answer in a fixed format. It counts as one failed attempt at that task, as does an answer cut off at the length limit: the task is asked again, and the check carries on with its other parts. If it keeps happening, set *Reasoning* to off or choose another model. |
| Excerpts wait with *Waiting for your local model* | Too little memory was free to start the model ([The local model's own Start](local-models.md#the-local-models-own-start-and-your-computers-memory)). Close some programs and press *Read them now*, or choose a smaller model. |

## Documents

| Problem | Fix |
| --- | --- |
| An empty document, or *Scanned: no text* | The PDF has no text, only pictures of pages (a scan). Install Tesseract ([Scanned PDFs](install.md#scanned-pdfs-optional)) and add the file again, or run text recognition yourself (`ocrmypdf in.pdf out.pdf`) and add the result. |
| A document reads badly | Open its *Reading* panel and correct it with *Leave out*, *Restore*, *Text starts here* or *Text ends here* ([The reading view](reading.md#the-reading-view)). If you added a text version, add the PDF instead if you have it. |
| An error about vectors of different sizes | The model behind search by meaning was changed after search by meaning was set up. On the *Documents* page, press *Set up search by meaning* again (or run `enlens --ws FOLDER embed --embed-model MODEL`). |
| *Remove all documents* is refused | The project also holds results of the SDG pack (extracted claims, Value Chain Assessment verifications), which depend on the documents. Remove documents one by one, or, if you really mean to lose those results, run `enlens --ws FOLDER reset-corpus --yes`. |

## The SDG pack

These problems concern the SDG pack's command-line pipeline ([The SDG pack](sdg-pack.md)).

| Problem | Fix |
| --- | --- |
| `load-vca` totals differ from the paper | The Excel workbook's layout or cell colours changed. Check `_fill_sign` in `src/enlens_claims/vca.py`, where Excel theme colour 9 is read as green. |
| A document did not match its reference | Put the DOI in the file name (`10.1016_j.ijhydene.2022.11.024.pdf`), list it in a `manifest.csv`, or add a row to the `doc_refs` table in `enlens.sqlite` with `method = 'manual'`. |
| A document is listed under `mostly_unreadable` | The PDF's embedded fonts do not map cleanly back to characters, so its text comes out garbled. Get another copy (often the publisher's) or run text recognition (`ocrmypdf`) on it, replace the corpus (`reset-corpus`) or add the new copy, and run `match-sources` again. |
| A source is flagged "very short" | It is probably a landing page or an agenda, not the cited work. Replace it, or leave it out with `--exclude`. |
| Many quotes fail | Look at the `errors_json` column of the `results` table in `enlens.sqlite`. Usually the model tidied up whitespace or rephrased the PDF text instead of copying it word for word; the retry prompt tells it to copy exactly. |
| Tasks stuck as `exported` | Run `enlens --ws FOLDER requeue` (or add a task kind such as `grade` or `extract` to requeue only that kind). This puts exported tasks without an answer back in the queue. |
| Two workers' answers ended up in one results file | Give each worker its own scratch folder. Move the stray lines to the right file; `import-results` accepts lines in any order. |

## Limits

What ENLENS cannot promise, and how to work within it:

- **An AI judgement is only a claim until you review it.** ENLENS checks that every quoted word is really in the
  source. It cannot check that the judgement (or, in the SDG pack, the extracted claim) actually follows from those
  words. That is what your review is for.
- **"Nothing found" describes the passages read, not your documents.** A check reads the best-matching passages for
  each part, a fixed number per search; search by meaning narrows the gap. Use *Read more excerpts* or *Search with
  other words*. In ENLENS's pilot study, the full cited documents were searched by hand for 10 claims where no passage
  had been graded: 2 turned out to have partial support and 1 a weak contradiction, while the other 7 had nothing
  anywhere in their sources. The search misses some evidence, mostly where a source uses other words ("repurposing"
  where the claim says "upgrading").
- **ENLENS only knows the documents you give it.** In the SDG pack, a paywalled source you cannot or will not add
  leaves its targets marked "source missing".
- **Reading has limits.** Scanned pages need text recognition; a PDF read without its layout loses its columns and
  tables; words inside charts and diagrams are set aside. A document's *Reading* panel shows what was read.
- **The SDG pack's screening step is a rule of thumb.** Before relying on it for a new topic, measure how many of the
  relevant passages it keeps (its recall) on passages someone has reviewed.
- **Inferred interactions** between SDG targets mean the targets appear in the same document, not that one causes
  the other.
- **The AI's certainty is not calibrated.** In the pilot, the models' certainty was low (0.46 on average when
  extracting claims), so with the SDG pack's own acceptance threshold (`accept_confidence`, 0.8 by default, unrelated to the app's
  strictness) every claim went to a reviewer.
  Compare the threshold with reviewers' decisions before trusting the automatic status.
