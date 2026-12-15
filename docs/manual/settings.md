[Manual](../MANUAL.md) › Settings

# Settings, and setting ENLENS up for others

> **In short**
> - *Settings* has five tabs: **AI**, **Checking**, **Documents**, **General** and **Technical**. Every change saves as
>   you make it (the right end of the tabs says *Saving…*, then *Saved*); there is no Save button.
> - The line under each tab's title shows your ENLENS version; click it to open *Updates* and look for a new one.
> - Whoever installs ENLENS for others can make sure nothing ever leaves the computer
>   ([below](#for-whoever-installs-enlens)).

## The five tabs

<img src="../images/manual/settings-ai.png" alt="Settings, the AI tab: four cards for which AI reads your documents, two in the cloud and two on this computer" width="800">

| Tab | What you set there |
| --- | --- |
| **AI** | Which AI reads your documents, and how it works ([below](#on-the-ai-tab)). |
| **Checking** | **Strictness**: how sure the AI must be before its judgement counts. Moving the slider saves when you let go, recalculates every result without re-reading anything, and tells you which answers changed; *Back to normal (60%)* resets it. Below it, *How often you agreed with the AI, by its certainty* charts the excerpts you judged and, after 20 judgements, may suggest a threshold (for example, *Use 70%*). **How new checks start**: defaults for other wordings, parts, excerpts per check, and excerpts per document (each check can still override these under *More options*). |
| **Documents** | **Reading scanned PDFs**: on or off, and the languages for text recognition. **Search by meaning**: on or off, whether an embedding model is ready, and a button to download one when Ollama has none (for example *Download nomic-embed-text*). You switch search by meaning on per project on the *Documents* page; its model and server live under *Technical*. **Exploring**: the default codebook for *By document*, how many themes a new set looks for, and *Open Codebooks* ([Make your own codebook](codebooks.md)). If a team project's owner chose a default codebook, that overrides your setting for that project only, and the help line notes *This project uses the team's default*. |
| **General** | **Notifications**: desktop alerts when work you started takes longer than 20 seconds to finish or hits a problem, so you can close the browser tab while ENLENS keeps working (clicking the alert reopens it). Choose *When ENLENS is not in front* (default), *Always* or *Never*, and try *Send a test notification*. On macOS, the first alert asks for permission under *System Settings › Notifications › ENLENS*. **Updates**: your version, how ENLENS was installed, *Check for updates*, *What's new*, *Which new versions to offer* ([below](#trying-new-versions-early)) and, while an update waits, *Quit ENLENS*. **Your data**: the data folder, *Manage projects* and *What was sent to the cloud* (a CSV for the open project). **Help**: *Copy technical details*, *Report a problem (on GitHub)* and *Source code (on GitHub)*. |
| **Technical** | Settings most people never change ([below](#on-the-technical-tab)). |

An older Settings address (`#/settings/second`, `#/settings/calibration`…) still opens the right tab.

### On the AI tab

From top to bottom:

- **Which AI reads your documents**: four cards in two rows. In the cloud: **Subscription**, an agent on a plan you
  already pay for ([below](#subscription-claude-code-codex-or-antigravity)), and **API key**, billed per use
  ([below](#an-api-key-claude-or-another-provider)). On this computer: **Local model** and **No AI (demo)**.
- Under the cards, the set-up of the chosen one only: whose plan it is and its set-up card; the provider and its key;
  or the model on this computer. For a local model, *Install Ollama* (or *Start Ollama*) appears when no model server
  runs, and *Set up the local model* when no model is installed: ENLENS picks one that fits this computer's memory.
  *Test the connection* (local model, API key) says whether the AI answers.
- With a cloud AI, further cards follow. **How the AI works**: *How much thought*; *Helpers at once* with an agent;
  *Let the auditor use Fable* with Claude Code or the Claude API. **Documents only a local AI may read**: the local
  model for those documents; with an agent and that model, also *Sharing the work* and *At your plan's usage limit*
  ([Which model does what](models.md#the-mix-of-local-and-claude)). **Your Claude account and your documents**, with
  Claude Code or the Claude API. **Work waiting for** the agent, with an agent or while work waits: what waits, in
  order, with *Do first*, *Hold* and *Remove* ([Claude Code](claude-code.md#following-the-work)).

A choice that would send text off the computer asks first. The local model's server, name and reasoning, and a
provider's models, are on the *Technical* tab.

### On the Technical tab

Each card is one line until you open it: its name and current value (*Seed 42*, *The recommended models*). A card you
opened stays open while ENLENS runs, and a link to a card opens it. In order:

- **The local model**, and **The provider's models** (with a model on this computer, or another provider).
- **AI model per task** ([Which model does what](models.md)): a table of the model for each kind of task, what it
  steps up to, and your choice (each saves when changed); the helper Claude Code uses for each task; *Use the
  recommended models*; *The recommendations follow* (your Claude plan); and, for local servers, the small model for
  labels and links.
- With a local model: **Model for second opinions**, and **Context length and search order** (the context length is
  automatic by default; *Sort the best excerpts again by wording* is off).
- **Search by meaning: the model**: the kind of server, the embedding model and its address.
- **Repeatable results**: the seed (42 by default) and a test of whether the server gives the same answer twice.
- **Test a model before trusting it** ([how](local-models.md#test-a-model-before-trusting-it)).
- **Agreement between routes**, when a local model works beside Claude
  ([Which model does what](models.md#agreement-between-routes)).
- **Your link to ENLENS**: *Copy my link* copies the link with this run's key, for a bookmark. It works until ENLENS
  stops, and opens ENLENS for whoever has it ([Privacy](privacy.md#what-goes-where)).
- **This installation**: the version, how it was installed and is updated, the network, and the text-recognition parts
  and what is missing.

### Subscription: Claude Code, Codex or Antigravity

This card uses a plan you already pay for, with no API key. It names three agents, and you pick one inside it:

| Agent | Your plan | Mark |
| --- | --- | --- |
| **Claude Code** | A Claude plan (Pro, Max, Ultra, Team or Enterprise) | *Recommended* |
| **Codex** | A ChatGPT plan (Plus, Pro, Business) | |
| **Antigravity** | A Google account, free or paid; on a free account every task runs on Gemini 3.8 Flash | *For a free plan* |

Choosing Codex or Antigravity asks first, naming the company that will receive the passages inside the tasks.
Answering *No* keeps the agent you had. *Set up Codex*
(or *Set up Antigravity*) then opens guided steps: install, sign in, add ENLENS ([Codex and
Antigravity](other-agents.md#set-it-up-once)). The card shows what is found, signed in and added, and a line says the
agent is **not yet measured with ENLENS**. *How much thought* and *Helpers at once* are in the card below it, and the
models each tier uses are in *Settings* › *Technical* › *The provider's models*. Claude Code's own set-up, checklist and
speeds are in [Claude Code](claude-code.md).

### An API key: Claude or another provider

The second card in the cloud row, **API key**, reads with a key that is billed per use. The providers are **Claude**,
marked *Recommended* as the only one measured with ENLENS, and OpenAI, Google Gemini, Mistral, Azure OpenAI and
OpenRouter, each reached through its OpenAI-compatible chat API, over HTTPS only. Picking the card, or another provider
inside it, asks first: the dialog names the company the excerpts go to, says the use is billed to the key, that only
documents that allow that provider are sent and, for providers other than Claude, that it is not yet measured with
ENLENS. Nothing is sent before a key is stored, and the card is refused where cloud models are switched off for good
(`--local-only`).

- **The key, in guided steps.** Pick the provider among the option cards (each shows *Key stored* once it has one) and
  press *Set up OpenAI…* (or that provider's name). A window leads you one step at a time: make an account (the address
  is shown for you to copy, not as a link), add credit or a plan with API access where the provider needs one, make a
  key, and paste it. Where keys are made: [OpenAI](https://platform.openai.com/api-keys), [Google AI
  Studio](https://aistudio.google.com/apikey), [Mistral](https://console.mistral.ai/api-keys),
  [OpenRouter](https://openrouter.ai/keys), and for the Claude API its
  [key page](https://platform.claude.com/settings/keys).
  Mistral's billing is at [admin.mistral.ai](https://admin.mistral.ai/organization/billing). Azure's key and address
  are in the [Azure portal](https://portal.azure.com) after you deploy the models in [Microsoft
  Foundry](https://ai.azure.com).
- **Where the key is kept.** In the system's keychain (macOS Keychain, Windows Credential Manager, or the system keyring
  on Linux via `secret-tool`; where there is none, a file only you can read, and the page says which). Never in
  `settings.json`, a log, an error message, the record of how an answer was made, or a *Move ENLENS to another
  computer* file. The page shows only whether a key is stored: *Change the key…* opens the window at its paste step,
  *Forget the key* removes it.
- **Two things to know first.** A ChatGPT plan pays for Codex (above), not for OpenAI's API. On Google's free tier,
  Google may use what is sent to improve its products, except in the EEA, Switzerland and the UK, where its paid terms
  apply to all use.
- **Recommended models, chosen for you.** ENLENS picks three models from the provider's current line-up, among those
  your key may use: one for small tasks (labels and links), one for judging excerpts, one for second opinions and hard
  cases. *Settings* › *Technical* › *The provider's models* shows them as *Recommended* or *Your choice*. Choose
  another only if you need to; the first entry, *Recommended*, goes back. A newer ENLENS brings newer models by itself.
  Azure has no list: type the names of your three deployments, with the recommended names as a hint ([the
  line-ups](models.md#the-recommended-models-of-each-provider)); Azure's endpoint is on the AI tab, under its key.
- **How much thought.** *Energy efficient*, *Balanced* and *Intelligence* work for every provider and agent: one model
  tier lower or higher, and less or more reasoning effort where the model supports it ([Which model does
  what](models.md#how-much-thought)).
- **Who may read what.** Nothing goes to a provider until a document allows it ([Other cloud
  providers](privacy.md#other-cloud-providers)). Its own terms decide what it keeps; check them.

## Trying new versions early

By default ENLENS offers only full releases. A **release candidate**, a try-out of the next version, comes out at least
a week before each new version. To be offered candidates, choose *Early* under *Settings* › *General* › *Which new
versions to offer*; *Stable* goes back. ENLENS looks for candidates only when you press *Check for updates*: the check
it makes by itself every two minutes finds stable versions only. A copy installed from git follows its branch and has
no such choice.

> [!WARNING]
> Try a candidate on a project you do not share with colleagues: going back to the stable version can show sync
> clashes on what the candidate made (nothing is lost).

## Reporting a problem

*Settings* › *General* › *Copy technical details* copies a few lines for a problem report: the ENLENS version, how it
was installed, the system and Python, the AI route, whether cloud models are switched off, and the update channel. It
never includes a path, a project or document name, or a key. *Report a problem (on GitHub)* opens a short form on
GitHub (a free GitHub account is needed) to paste them in. Please paste no text from documents that must stay private.

A **security or privacy problem** is reported privately instead: see [SECURITY.md](../../SECURITY.md).

## For whoever installs ENLENS

- **The AI.** A new installation uses Claude Code on the researcher's own plan. To use a model on this computer
  instead, choose *Local model* once in *Settings* › *AI* (ENLENS finds Ollama or LM Studio by itself) and press *Test
  the connection*. With Ollama running, *Set up the local model* there downloads a model without a terminal. An
  installation that already chose a local model keeps it when it is updated. With an embedding model set (*Settings* ›
  *Documents*), new documents are indexed for search by meaning right away.
- **Nothing may ever leave the computer.** Start the app with `enlens-gui --local-only`, set `ENLENS_LOCAL_ONLY=1`, or
  create an empty file named `local_only` in the data folder. The cloud options are then hidden, the default becomes
  the local model (*automatic*), the app and its API refuse to switch to a cloud AI, ENLENS never starts Claude Code,
  and the connector refuses to hand out queued tasks.
- **Backups.** Keep the data folder (`--home`) somewhere that is backed up: it holds the projects, their results and
  the settings.
- **The icon.** The one-line install makes the icon ([Install](install.md)). Set `ENLENS_LOCAL_ONLY=1` and
  `ENLENS_HOME=<folder>` before `sh` in that line, and both are built into the icon. From a git copy, make the icon
  with `enlens-gui --make-launcher`, with the same `--home` and `--local-only` you would start it with.
- **Scanned PDFs** need Tesseract ([Install](install.md#scanned-pdfs-optional)). *Settings* › *Technical* › *This
  installation* shows whether it is available.
- **Starting it by hand**: `enlens-gui` and its options are in [The command line](command-line.md#the-app).
