# Maintaining ENLENS

For future maintainers of ENLENS: what to check on a regular cadence, how to evaluate model and library changes, how to
hunt for bugs, and everything that keeps needing care once all planned features are built.

For the repository layout, test commands, and release pipeline, see [DEVELOPING.md](DEVELOPING.md). Before running
tests or background jobs on the main development machine, read [CLAUDE.md](../CLAUDE.md).

## How maintenance is tiered

Pick the tier that fits the occasion. Each higher tier includes everything in the tiers below it.

| Tier | When to run | Goal | Typical output |
| --- | --- | --- | --- |
| **Tier 1 · Shallow** | Monthly, or before a routine patch release | Catch obvious drift quickly: broken CI, security advisories, Dependabot PRs, model shutdowns, broken external links or installers | Small maintenance PR(s) and a short status note |
| **Tier 2 · Standard** | Quarterly, or after major model/library releases | Thoroughly re-evaluate recommended models and tiers, upgrade dependencies and runtimes, audit external services, terms of service, and docs | Upgraded lockfile/models/docs, new validation or bench runs where defaults moved |
| **Tier 3 · Deep** | Semi-annually, before a major milestone, or after large refactors | Active bug hunting across privacy, sync, data integrity, scoring, cross-platform code, and UI; retire stale workarounds; audit test quality | Failing-first regression tests, root-cause fixes, architecture/debt clean-up |

Every tier finishes with the checks in [Working rules and finishing a maintenance pass](#working-rules-and-finishing-a-maintenance-pass) and a brief report
stating what was checked, what changed, what was intentionally left alone, and what still needs a human with real
accounts or hardware.

---

## Tier 1 · Shallow maintenance (routine sweep)

A fast, high-signal pass over the things most likely to have drifted silently.

1. **CI and scheduled workflows.** Check recent runs of:
   - [tests.yml](../.github/workflows/tests.yml) across Linux (3.10 and 3.13 every-extra), macOS, and all 4 Windows
     shards.
   - [nightly.yml](../.github/workflows/nightly.yml) (30-seed random runs of roles/ownership). A failure names its
     seed; reproduce it locally with `ENLENS_ROLES_FIRST_SEED=<seed> ENLENS_ROLES_SEEDS=1` (or `ENLENS_L2_FIRST_SEED`).
   - [published-install.yml](../.github/workflows/published-install.yml) (Monday runs of the real one-line installer on
     Linux, macOS, and Windows). A red run here usually means something changed outside ENLENS (`uv`, GitHub releases,
     runner Python, or OS behaviour).
2. **Dependabot PRs and security advisories.**
   - Review open PRs from [dependabot.yml](../.github/dependabot.yml) (`uv` packages and GitHub Actions SHA bumps).
   - Check for CVEs in direct and transitive dependencies, paying closest attention to `cryptography`, `pypdf`,
     `pdfminer.six`, `openpyxl`, `pillow`, `pypdfium2`, `pydantic`, `mcp`, and `anthropic`.
   - Check the GitHub **Security** tab for any private vulnerability reports (target response within a week; see
     [SECURITY.md](../SECURITY.md)).
3. **Imminent model deprecations and shutdowns.**
   - Check deprecation calendars for Anthropic, OpenAI, Google Gemini, Mistral, and OpenRouter against
     `routing.API_IDS` (`src/enlens_claims/routing.py`) and `providers.LINEUP` / `providers.AGENT_CLIS`
     (`src/enlens_claims/providers.py`).
   - If a recommended model is deprecated or scheduled for shutdown, promote a verified replacement before users hit
     API errors (see [Reviewing models and subscription tiers](#2-reviewing-models-and-subscription-tiers)).
4. **Release-candidate and issue triage.**
   - Check whether an open release candidate has been in use for a week with no regressions and is ready to be promoted
     to a full release ([DEVELOPING.md](DEVELOPING.md#releases)).
   - Scan new GitHub issues for privacy leaks, data loss, install failures, or broken third-party integrations.
5. **Quick local health checks.**
   - Verify `uv lock --check`, `ruff check --select E9,F63,F7,F82 src tests tools`, and `python tools/lint_js.py`.
   - Run `python -m pytest -q tests/test_doc_links.py tests/test_manual.py tests/test_design.py` to confirm docs, links,
     and UI rules hold.

---

## Tier 2 · Standard maintenance (thorough review)

Do everything in Tier 1, then work systematically through the four areas below.

### 1. Libraries, dependencies, and runtime environment

Review [pyproject.toml](../pyproject.toml), [uv.lock](../uv.lock), [tools/lint_js.py](../tools/lint_js.py), the
installers ([install.sh](../install/install.sh), [install.ps1](../install/install.ps1)), and the CI workflows.

- **Updates and deprecations.**
  - Check outdated packages (`uv lock --upgrade --dry-run` or package changelogs) and run targeted tests with
    `pytest -W default` to surface Python and library `DeprecationWarning`s before they become breaking removals.
  - Check `requires-python` (`>=3.10`), the CI Python matrix in [tests.yml](../.github/workflows/tests.yml), and the
    managed Python version pinned in `install/install.sh` and `install/install.ps1` (`--python 3.12`) against Python's
    release and end-of-life schedule.
  - Check `tools/lint_js.py` (`PACKAGES`: pinned `eslint` and `globals`) and GitHub Actions commit SHAs (remember
    every Action must stay pinned to a full commit hash with the tag in a comment).
- **Look for better solutions — without adding bloat.**
  - Ask whether any dependency has been superseded by a clearly better, better-maintained, or lighter alternative
    (especially around PDF extraction and layout in `pypdf`/`pdfminer.six`/`pypdfium2`, MCP SDK changes in `mcp`,
    cryptography primitives, or local embedding/inference runtimes).
  - Respect ENLENS's design rule: keep the core tiny, keep the GUI free of non-stdlib runtime dependencies, keep
    `handover.py` stdlib-only, and check [ROADMAP.md](ROADMAP.md#parked-or-decided-against) before pulling in heavy
    external stacks (Java runtimes, multi-GB model bundles, or hosted services).
  - Check whether upstream bugs that ENLENS works around have been fixed — e.g. Ollama's MLX runner memory release
    (`ollama/ollama#17792`), MLX prompt-cache growth (`ollama/ollama#18131`), or `mcp` SDK quirks — and simplify the
    workaround only after verifying on the real version.
- **Guard against silent result changes from library upgrades.**
  - Upgrading `pypdf`, `pdfminer.six`, `pypdfium2`, or `numpy` can alter extracted text, passage boundaries, or layout
    blocks, which can break stored quotes or shift results.
  - Before accepting a PDF/text library upgrade, run `enlens measure` and check
    [tools/reader_fingerprints.py](../tools/reader_fingerprints.py) / `tools/reader_fingerprints_pytest.py`. If text or
    passages change, follow [Changes that alter results](DEVELOPING.md#changes-that-alter-results) (new reader version
    if needed, changelog notice).
  - After any `pyproject.toml` change, regenerate `uv.lock` with `uv lock` and verify `uv lock --check`.

### 2. Reviewing models and subscription tiers

Model recommendations decay faster than code. Audit **every** lab, route, and tier thoroughly — not just the default
Claude path.

#### Where model recommendations live

| Area | Files and symbols to inspect |
| --- | --- |
| Claude API & Claude Code | `src/enlens_claims/routing.py` (`API_IDS`, `ALIASES`, `RANK`, `LADDER`, `tier_defaults`, `THOUGHT_EFFORT`), `src/enlens_claims/taskkinds.py` (`claude`, `local`, `bulk`, `judging`, `to_auditor`), `src/enlens_claims/claude_plugin/agents/*.md`, `src/enlens_claims/gui/static/views/settings.js` (placeholder model id) |
| Other cloud APIs (OpenAI, Gemini, Mistral, Azure, OpenRouter) | `src/enlens_claims/providers.py` (`TABLE`, `LINEUP`, `EFFORT`), `src/enlens_claims/llm.py` (`CloudBackend`) |
| Agent CLIs (Codex, Antigravity) | `src/enlens_claims/providers.py` (`AGENT_CLIS`), `src/enlens_claims/agentcli.py` (`write_codex_files`, `write_agy_plugin`, `parse_models`) |
| Local chat & embedding models | `src/enlens_claims/modeladvice.py` (`SMALL_MODEL`, `MEDIUM_MODEL`, `LARGE_MODEL`, `CHAT`, `EMBED`), `src/enlens_claims/pointing.py`, `src/enlens_claims/llm.py` (`SUGGESTED_MODELS`) |
| Documentation | [MODEL_CHOICE.md](MODEL_CHOICE.md), [manual/models.md](manual/models.md), [manual/local-models.md](manual/local-models.md), [manual/other-agents.md](manual/other-agents.md) |

#### How to evaluate models (do not stop at release notes and benchmarks)

Official release announcements and headline benchmark leaderboards regularly mislead for ENLENS's workload. A model
that scores well on general chat or coding benchmarks can still fail badly at evidence synthesis — and a sibling model
in the same release family can be dramatically more reliable than the vendor's headline pick (for example, Gemini 4
Neon outperforming Gemini 4 Argon across scenarios, especially on not hallucinating, even where a vendor's overview
still lists Argon first).

Evaluate every candidate specifically against **ENLENS's actual failure modes**:

1. **Quote fidelity and non-hallucination.** ENLENS checks every quote character for character against the source
   passage (`tasks.py`). Models that paraphrase, silently fix OCR typos, insert ellipses, or invent quotes trigger
   retries, stall queues, or drop real evidence.
2. **Calibration and overconfidence.** ENLENS steps up to a stronger model when confidence is below `0.6`
   (`routing.STEP_UP_BELOW`). A model that is wrong at `0.85`–`0.95` confidence defeats step-up routing (as seen with
   small local models in the I6 bench).
3. **Restraint on unrelated passages (anti-sycophancy).** Research checks depend on calling unrelated passages
   `nothing` rather than stretching to `supports` or `partially_supports`. Models tuned to be "helpful" often over-call
   support.
4. **Strictness boundary and repeatability.** Check whether the model distinguishes `supports`, `partially_supports`,
   `refutes`, and `nothing` consistently across repeated runs.
5. **Structured output and thinking-token behaviour.** Check strict JSON compliance, `json_schema` / `response_format`
   quirks, `max_completion_tokens` vs `max_tokens`, and whether hidden reasoning tokens eat the output cap (`AnswerError`).
6. **Practical reliability reports.** Beyond lab blog posts and official benchmarks, actively search independent
   groundedness/hallucination evaluations, real-world developer/researcher feedback, and known model regressions (e.g.
   silent quantisation, broken structured outputs, or rate-limit bottlenecks) before recommending a model.

#### Subscription tiers and plan mapping

For each major lab, check both **what models exist** and **which subscription tier actually gets them**:

- **Anthropic (Claude Code & API):** Free, Pro, Max, Team, Enterprise (`routing.plan_tier`, `routing.tier_defaults`).
  Check whether Anthropic added/renamed tiers, changed what Free or Pro includes, moved aliases (`haiku`, `sonnet`,
  `opus`, `fable`, or a successor), or changed `claude auth status` output.
- **OpenAI (Codex & API / Azure):** ChatGPT Free/Plus/Pro/Business/Edu/Enterprise (`providers.AGENT_CLIS["codex"]`,
  `providers.LINEUP["openai"]`, `providers.LINEUP["azure"]`). Check whether Codex exposes plan detection or model
  lists, and check reasoning-effort parameters (`reasoning_effort`, `model_reasoning_effort`).
- **Google (Antigravity & Gemini API):** Free, Google AI Pro, Google AI Ultra (`providers.AGENT_CLIS["antigravity"]`,
  `providers.LINEUP["gemini"]`, `agentcli.parse_models`). Check which models `agy models` actually returns on each tier
  and how `providers.pick(..., prefix=True)` resolves them (including effort suffixes like `-high`).
- **Mistral & OpenRouter:** Check `-latest` aliases, model IDs (`org/model`), structured-output quirks, and whether any
  recommended candidate was retired or renamed.
- **Local models (Ollama / llama.cpp / LM Studio):** Check new open-weight releases across the three hardware tiers
  (~8 GB / CPU-only, 16 GB, ≥24 GB) and multilingual embedding models (`nomic-embed-text`, `bge-m3`, and successors).
  Check GGUF vs MLX builds, memory footprint, and `modeladvice.CHAT` `bytes` / `overhead` / `num_ctx` / `mlx` entries.

#### Measure before promoting

- **Cloud / agent routes:** Whenever default models or prompts change, record a new AI validation run against the gold
  set (`tools/validation/README.md`) — two passes for repeatability — and commit `tools/validation/runs/<date>-<route>.json`
  (see [DEVELOPING.md](DEVELOPING.md#releases), *Its AI half*). Keep `Provider.measured` / `AgentCli.measured` in
  `providers.py` set to `False` until a real run is recorded. On real corpora, use *Agreement between routes* (kappa
  against Claude) and `enlens acceptance` ([MODEL_CHOICE.md](MODEL_CHOICE.md#measuring-on-your-own-documents)).
- **Local models:** Bench candidates with `tools/localbench/localbench.py run --model <name>` and `review.py score`
  against the Fable reference ([tools/localbench/README.md](../tools/localbench/README.md)), one model at a time and
  never alongside tests. **Never** promote a local model beyond *suggestions only* without measured proof on the bench
  that its high-confidence grades are genuinely reliable.
- **Announce result-altering changes:** Updating default models or `prompt_version` can alter research results. Update
  [MODEL_CHOICE.md](MODEL_CHOICE.md), the manual pages, and list the change under *Changes that can alter your results*
  in the changelog fragment.

### 3. External services, agent CLIs, and installers

Because automated tests mock every network call and external binary, upstream changes outside ENLENS go unnoticed until
a user hits them — or a maintainer checks them explicitly. Verify:

- **Agent CLIs (`claude_setup.py`, `agentcli.py`, `claude_plugin/`, `agent_plugins/`):**
  - Installer URLs (`claude.ai`, `chatgpt.com/codex`, `antigravity.google/cli`), default install locations, and Windows
    npm shim formats (`_shim_target`).
  - Headless flags, auth-status output, rate-limit and signed-out regexes (`LIMIT_WORDS`, `SIGNED_OUT_WORDS`), MCP
    configuration formats, and plugin schemas.
  - **Boxing-in / sandbox invariants:** Confirm that Claude Code's `--allowedTools`, Codex's `--ignore-user-config` +
    read-only + `approval_policy="never"`, and Antigravity's isolated `agy_home()` + `UNSAFE_KEY` / `PRIVACY_KEY`
    stripping still block file, shell, and web tools and never spend user AI credits after CLI updates.
- **Ollama setup (`ollama_setup.py`):**
  - Download URLs (`SITE`, `FILES`), fallback sizes (`APPROX`), macOS Developer ID team (`MAC_TEAM`) and notarisation
    requirement, Windows Authenticode signer (`WIN_SIGNER`), silent installer flags, and the `upgraded` hidden-start
    marker.
- **Cloud provider APIs & guided-setup links (`providers.py`):**
  - Base URLs (e.g. Gemini's `/v1beta/openai` moving to a stable path, Azure's `/openai/v1`), auth headers, parameter
    quirks (`max_completion_tokens`, `random_seed`, `json_schema`), and guided-setup URLs (`signup`, `keys_url`,
    `billing_url`).
- **Team storage & scholarly services:**
  - Backblaze B2 (`sync/b2.py`): API version (`v4`), key capabilities, EU region detection, error codes.
  - Cloudflare R2 (`sync/r2.py`): API v4 endpoints, `TOKEN_LINK` permission group keys, S3 credential derivation, EU
    jurisdiction header.
  - WebDAV / Nextcloud / ownCloud / SURFdrive / SURF Research Drive (`sync/webdav.py`): default addresses and OCS Share
    API v2 paths.
  - Desktop cloud-folder discovery (`sync/cloud_folders.py`): `~/Library/CloudStorage/`, `%OneDrive%`, Dropbox
    `info.json` paths on macOS, Windows, and Linux.
  - Crossref (`retractions.py`): `api.crossref.org` filters (`updates:`, `doi:`, `is-update:false`), Retraction Watch
    `updated-by` schema, and polite rate limits.
  - Zotero local API (`bibliography.py`): `http://127.0.0.1:23119/api/` compatibility with current Zotero releases.
  - GitHub Releases & `uv` (`update.py`, `install/install.sh`, `install/install.ps1`): download URLs, `uv` installer
    URL (`https://astral.sh/uv/install.sh`), and `uv tool install` flags.

### 4. Privacy notices, vendor terms, static data, and documentation

- **Vendor terms and "checked on" dates.** Re-verify every training opt-out, retention window, EU-processing claim, and
  telemetry instruction in:
  - `src/enlens_claims/gui/static/views/ai-access.js` (`DATA_USAGE`, `PRIVACY_SETTING`, `CHECKED`, personal vs
    commercial terms)
  - `src/enlens_claims/gui/static/views/settings.js` (Codex and Antigravity terms notes)
  - `src/enlens_claims/gui/static/views/agent-setup.js` (sign-in and telemetry instructions)
  - [PRIVACY.md](PRIVACY.md) and [manual/privacy.md](manual/privacy.md)
  Update the "checked on" dates only after actually checking the current vendor pages.
- **External documentation links.** `tests/test_doc_links.py` checks only relative links inside the repo. Spot-check
  external `https://` links in `docs/`, `README.md`, `ingest.py` (Tesseract installers), `sync/webdav.py`, and
  `providers.py`.
- **Bundled static data.**
  - `src/enlens_claims/data/sdg_targets.csv` (UN SDG target wording/codes; plan ahead for post-2030 updates).
  - `src/enlens_claims/data/stopwords.json` (built by `tools/make_stopwords.py` from `stopwords-iso`).
  - `src/enlens_claims/data/reference_fixes.csv`.
  - `tools/arxiv_truth.py` (open-access arXiv test links).
- **Manual & screenshots.** Check [MANUAL.md](MANUAL.md), `docs/manual/*.md`, [API.md](API.md),
  [METHODS.md](METHODS.md), and [DESIGN.md](DESIGN.md) against current behaviour. If any UI screen changed noticeably,
  regenerate screenshots with [tools/manual_screenshots.py](../tools/manual_screenshots.py) and inspect them.

---

## Tier 3 · Deep maintenance (active bug hunting and code audit)

Do everything in Tiers 1 and 2, then actively go hunting for defects, subtle races, broken invariants, and accumulated
technical debt. Do not wait for bug reports — read the code adversarially as if trying to break it.

### Bug-hunting methodology

1. **Pick subsystems systematically** (using the fault map below) rather than skimming randomly. Read each subsystem's
   invariants, edge cases, and callers end to end.
2. **Trace state across boundaries:** UI → HTTP API → background job → SQLite transaction → sync bundle → colleague's
   copy → older ENLENS version. Most serious ENLENS bugs live at these seams.
3. **Prove every bug with a failing test first.** Write a minimal test that fails on the current code, fix the root
   cause (not a surface patch), verify the test passes, and then **grep for sibling occurrences** of the same mistake
   elsewhere in the repo.
4. **Watch for result-altering fixes.** Even a clear bug fix can change a researcher's numbers (e.g. how unanswered
   passages are scored or how merged codes retain decisions). Flag every such fix under *Changes that can alter your
   results* ([DEVELOPING.md](DEVELOPING.md#changes-that-alter-results)).

### High-value fault map (where bugs hide in ENLENS)

Based on the architecture and the classes of defects uncovered in ENLENS's own bug hunts:

1. **Privacy, AI-access, and sandboxing boundaries (highest priority)**
   - *Files:* `access.py`, `taskqueue.py`, `tasks.py`, `mcp_server.py`, `providers.py`, `agentcli.py`, `claude_setup.py`,
     `retractions.py`, `docrole.py`, `teamproviders.py`, `gui/api_*.py`.
   - *Hunt for:*
     - Any path where text, titles, quotes, drafts, or derived terms from an *Only a local AI* or *No AI* document
       could reach a cloud model, a disallowed provider, Crossref, or the MCP connector.
     - Bypass of `access.require`, `access.words_floor`, `access.adding_access`, `home.local_only()`, or
       `documents.ai_budget`.
     - Hostname/loopback/proxy confusion (`providers.on_this_computer`, `looks_local`, SSRF/redirect handling, HTTP vs
       HTTPS enforcement).
     - Agent CLI escape hatches: environment variables leaking into `agy_env()`, new CLI settings keys not matched by
       `UNSAFE_KEY`, shell/cmd.exe metacharacter injection in project names or paths (especially Windows `.cmd`/`.bat`
       shims), or connector tools accepting looser settings than project defaults.
     - Secret leakage into `settings.json`, logs, error messages, Excel exports, project zips, or move-computer bundles
       (`keychain.py`, `bundle.py`, `gui/api_setup.py`).

2. **Team sync, ownership, roles, and cryptography**
   - *Files:* `sync/` (`merge.py`, `folder.py`, `space.py`, `seal.py`, `selfsync.py`, `owner_merge.py`,
     `codebook_merge.py`, `share_merge.py`, `storage.py`, `readings.py`), `ownership.py`, `sharing.py`,
     `teamcodebooks.py`, `teamproviders.py`, `removed.py`.
   - *Hunt for:*
     - Privilege escalation: a Member performing an Owner/Co-owner action, a removed member whose old storage keys
       still work writing into the space, or unsigned/relayed rows acting under another user's identity or this copy's
       own `person_id`.
     - Replay, rollback, and future-timestamp tricks on share marks, rosters, self-sync statements, and member bundles.
     - Convergent merge bugs: opposite codebook merges (`A → B` and `B → A`), concurrent owner hand-overs or role
       changes, simultaneous delete + edit, `knew_json` / `hist_json` edge cases, or sync clashes silently dropping data.
     - Private-item leaks: private work, in-progress checks, AI drafts, local-only documents (when *Keep … out* is on),
       or deleted SQLite freelist pages leaking into shared bundles or zips.
     - Backward/forward compatibility with colleagues running an earlier ENLENS version (e.g. `app_version` excluded
       from fingerprints, `term_mentions` table shape).

3. **Data integrity, transactions, lifecycle, and concurrency**
   - *Files:* `store.py`, `reread.py`, `bundle.py`, `history.py`, `notes.py`, `codebooks.py`, `gui/server.py`,
     `gui/api_common.py`, `gui/poller.py`, `readworker.py`, `ingest.py`.
   - *Hunt for:*
     - Partial writes or half-updated state when a save fails, a job is stopped mid-way, or a project is deleted/moved
       while a background thread, poller, or reading worker still holds a SQLite handle (especially fatal on Windows).
     - Lost updates / race conditions: two rapid saves overwriting each other, switching codebooks/projects while a
       request is in flight, or a job marking itself finished before post-processing completes.
     - Orphaned rows after deleting a check, hypothesis, document, codebook, or project (which later skew agreement
       counts, research logs, or name-reservation checks).
     - Cache invalidation bugs in `cache/search.sqlite`, `cache/glossary.sqlite`, and in-memory status caches
       (`agentcli._STATUS`, `claude_setup._STATUS`, `modeladvice._FACTS`).

4. **Scoring, quote verification, readers, and reproducibility**
   - *Files:* `verdicts.py`, `claimcheck.py`, `judgements.py`, `check_results.py`, `check_exports.py`, `validation.py`,
     `evaluation.py`, `acceptance.py`, `reader.py` through `reader7.py`, `ingest.py`, `reread.py`, `languages.py`.
   - *Hunt for:*
     - Scoring distortions: unanswered or failed tasks counted as negative/empty/agreeing; stale reference sheets
       counted as a model's output; `Judge it myself` / round-retry / new-document state transitions dropping a
       researcher's judgement.
     - Quote placement bugs: repeated words/sentences in an excerpt snapping to the first occurrence instead of the
       selected offset; partial-word selections; `Leave out` / `Restore` / notes lost or mis-anchored across
       *Read with the new reader*.
     - Reader regressions and encoding edge cases (BOM-less UTF-16, ISO-8859-2, Word text boxes/nested tables/content
       controls, cropped PDF form XObjects, multi-language passages, deterministic output across runs).
     - Missing `app_version` or `prompt_version` on new result tables, or positional `INSERT … VALUES` statements.

5. **Cross-platform and packaging hazards**
   - *Files:* `procs.py`, `handover.py`, `update.py`, `installation.py`, `keychain.py`, `gui/launcher.py`,
     `gui/folder_picker.py`, `install/`.
   - *Hunt for:*
     - Windows: `subprocess` calls missing `procs.no_window()`, `pythonw.exe` vs console `python.exe` mismatches,
       non-ASCII paths / cp1252 decoding errors, PowerShell wildcard characters (`[`, `]`) in paths, file-lock errors
       during update or project delete, and `cmd.exe` quoting.
     - macOS: non-ASCII characters in `install/install.sh` (bash 3.2), Gatekeeper/codesign checks, Keychain `security`
       argument safety (secrets never on argv), Apple Silicon unified-memory calculations.
     - Linux: missing `secret-tool` fallback, XDG isolation for `agy_env()`, Tesseract/Ollama detection.

6. **Frontend and UI soundness**
   - *Files:* `src/enlens_claims/gui/static/` (`lib.js`, `app.js`, `views/*.js`, `tokens.css`, `components.css`,
     `views.css`).
   - *Hunt for:*
     - Stale async responses overwriting a newer view or selection after fast navigation or repeated clicks.
     - Unhandled promise rejections, missing error toasts, or dialogs that close before their save finishes.
     - Inline styles, hardcoded colours, or layout hacks drifting from [DESIGN.md](DESIGN.md) (`tests/test_design.py`).
     - Keyboard navigation, focus management, ARIA states, dark/light theme contrast, and narrow-screen (390 px) layout
       breaks (verify via `tools/dev_server.py` and real DOM view tests via `tests/_views.py`).

7. **Test suite, CI, and codebase hygiene**
   - Check `--durations=25` in CI logs and `ENLENS_WRITES=15` locally (`tools/writemeter.py`) for slow or
     write-heavy tests creeping in.
   - Audit skipped tests (`-rs`) to ensure optional extras (`ocr`, `anthropic`, `pdfminer`, `fast`) are genuinely
     exercised in the Linux 3.13 every-extra job and not silently skipped everywhere.
   - Check whether CI job names in [tests.yml](../.github/workflows/tests.yml) still match the GitHub `main` ruleset
     (`gh api repos/dvaudorg/claim_checker_demo/rulesets`).
   - Look for dead code, unused CSS/JS helpers, obsolete migration shims, or workarounds for upstream bugs long since
     fixed (being careful never to remove backwards-compatibility shims still needed to open old user projects).

---

## Ongoing maintenance once every feature is built

Even with a complete feature set and zero roadmap items left, ENLENS is not "set and forget". The following areas need
indefinite care for as long as researchers rely on the app:

| Area | Why it still changes after feature freeze | What the maintainer must keep doing |
| --- | --- | --- |
| **AI models & subscriptions** | Labs release, rename, re-price, and sunset models every few months, and reliability shifts across model generations | Audit all cloud, agent-CLI, and local tiers; verify groundedness and non-hallucination beyond release notes; refresh `tools/validation/runs/` and localbench runs |
| **Agent CLIs & MCP ecosystem** | Claude Code, Codex, Antigravity, and the `mcp` SDK ship breaking flags, auth changes, plugin formats, and new tool/credit settings | Keep installers, status parsers, plugins, and **sandbox/boxing-in guards** working and safe |
| **Local runtimes & hardware** | Ollama, llama.cpp, MLX, and consumer RAM/GPU tiers evolve; code-signing certs or download URLs change | Re-check `ollama_setup.py` signatures/URLs, hardware tier thresholds in `modeladvice.py`, and retire obsolete MLX workarounds |
| **Dependencies & Python lifecycle** | CVEs appear; Python minor versions hit EOL; `pypdf`/`pdfminer.six`/`cryptography`/`pydantic`/`openpyxl` release breaking majors | Merge Dependabot PRs, patch CVEs promptly, advance `requires-python` and installer Python (`3.12` → newer), and test PDF reader stability |
| **Third-party storage & scholarly APIs** | Backblaze B2, Cloudflare R2, WebDAV/Nextcloud/SURFdrive, Crossref, Zotero, GitHub Releases, and desktop cloud-folder paths evolve | Keep API endpoints, auth/token flows, error handling, and cloud-folder paths accurate; periodically test against real accounts (see [ROADMAP.md](ROADMAP.md#left-to-try-with-real-accounts-and-a-real-team)) |
| **Privacy & legal notices** | Vendor data-retention, training opt-out, telemetry, and EU-processing terms change without breaking any test | Re-read vendor privacy/terms pages, update the UI (`ai-access.js`, `settings.js`, `agent-setup.js`), [PRIVACY.md](PRIVACY.md), and [manual/privacy.md](manual/privacy.md) with fresh "checked on" dates |
| **OS & installer compatibility** | New macOS, Windows, and Linux releases tighten Gatekeeper, SmartScreen, PowerShell policies, keychain access, and file locking | Watch Monday `published-install.yml` runs; test double-click installers and Windows handover updates after major OS releases |
| **Long-lived user data & compatibility** | Researchers reopen projects and shared team spaces years later | Preserve SQLite migration paths, older reader versions (`1..N`), and cross-version sync compatibility; never break opening old `.sqlite` files or project zips |
| **Reference data & validation sets** | Stopword lists, reference fixes, arXiv test links, SDG/post-2030 frameworks, and human-labelled validation sets evolve | Refresh static data in `src/enlens_claims/data/` when needed; add human-labelled validation runs (`enlens validate person`) when projects permit |
| **Security response & releases** | Private vulnerability reports and emergency rollbacks need timely human/maintainer action | Answer Security-tab reports within a week ([SECURITY.md](../SECURITY.md)); keep GitHub Actions SHAs, provenance attestations, and rulesets healthy; use `--prerelease` rollback if a release breaks |

---

## Working rules and finishing a maintenance pass

- **Respect machine and repo rules ([CLAUDE.md](../CLAUDE.md)).** Work in your own git worktree, run one pytest
  process at a time (at most `-n 2` in subagents, `-n 4` alone), never load large local models while tests run, and
  stop every dev server or background process before finishing.
- **Never leak secrets or real research data.** Keep API keys, storage tokens, and real corpora out of git, logs, and
  test fixtures.
- **Keep changes cleanly separated.** Put dependency/CI bumps, model-recommendation updates, and bug fixes in separate
  commits or PRs so a regression (or a result-altering change) is easy to bisect or roll back.
- **Record changes properly.** Add a changelog fragment in `changes/<topic>.md` ([changes/README.md](../changes/README.md))
  rather than editing `CHANGELOG.md` directly. Put anything that can shift a researcher's output under
  `### Changes that can alter your results`.
- **Verification before opening a PR:**
  1. `uv lock --check` (after `uv lock` if `pyproject.toml` changed).
  2. `uv run --frozen --no-sync ruff check --select E9,F63,F7,F82 src tests tools`.
  3. `python tools/lint_js.py` (when JS changed or on any Tier 2/3 pass).
  4. Relevant pytest files (plus `tests/test_doc_links.py`, `tests/test_manual.py`, `tests/test_design.py` whenever docs
     or UI changed), leaving full cross-platform runs to CI unless preparing a release.
  5. `enlens measure` and `tools/reader_fingerprints.py` if any PDF/text extraction library or reader code changed.
  6. New `tools/validation/runs/` or `tools/localbench/` measurements if default models or prompts changed.
- **Leave a clear handover note.** Summarize: (a) which tier was run, (b) what was updated or fixed, (c) what was
  checked and deliberately left unchanged (with reasoning — especially for model evaluations), and (d) any checks
  blocked on real accounts, paid tiers, or specific OS hardware so the next maintainer (or the project owner) knows
  exactly what remains.
