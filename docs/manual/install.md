[Manual](../MANUAL.md) › Install and update

# Install and update

> **In short**
> - To install ENLENS, paste one line into Terminal (macOS, Linux) or PowerShell (Windows), or download a file and
>   double-click it. You do not need Python, git or administrator rights.
> - Once ENLENS opens, press *Set up Claude* on the first screen ([First steps](first-steps.md)).
> - When a new version is out, ENLENS tells you, and *Update and restart* installs it. Updating never changes your
>   projects.

## Install

### The one-line install

| System | Open | Paste this line and press Enter |
| --- | --- | --- |
| macOS, Linux | Terminal | `curl -fsSL https://github.com/dvaud/claim_checker_demo/releases/latest/download/install.sh \| sh` |
| Windows | PowerShell | `powershell -ExecutionPolicy Bypass -c "irm https://github.com/dvaud/claim_checker_demo/releases/latest/download/install.ps1 \| iex"` |

The line reports each step as it goes:

1. It downloads **uv**, a small installer for Python programs made by Astral, unless uv is already on the computer.
2. It downloads the ENLENS package of the latest release and compares it with the release's list of checksums
   (`SHA256SUMS`), so a damaged or altered download is refused.
3. It installs ENLENS with uv. uv brings its own Python 3.12 and keeps it separate from any other Python on the
   computer, so nothing you already have is changed.
4. It creates the **ENLENS icon** and opens ENLENS. The icon goes in Applications and on the Desktop (macOS), in the
   Start menu and on the Desktop (Windows), or in the applications menu (Linux).

The package contains every optional part: the connector for Claude, faster search, the PDF layout reader and the
Python side of text recognition. The only thing you might add later is the separate program Tesseract, which reads
scanned PDFs ([Scanned PDFs](#scanned-pdfs-optional)).

To install a newer release over the one you have, run the same line again. Your projects in `~/enlens` stay as they
are. On Windows, first quit ENLENS and close Claude Code: both keep files in ENLENS's folder open, and Windows will not
let the install replace open files. If one of them is still running, the line names it and waits until it is closed.

**Options.** For special installations, put an environment variable before `sh`, for example
`curl -fsSL …/install.sh | ENLENS_LOCAL_ONLY=1 sh`. In PowerShell, first type `$env:ENLENS_LOCAL_ONLY = "1"` in the
same window, then paste the line.

| Option | What it does |
| --- | --- |
| `ENLENS_LOCAL_ONLY=1` | No text may leave the computer: every cloud AI is switched off. The icon keeps this setting. |
| `ENLENS_HOME=<folder>` | Keeps projects and settings in this folder instead of `~/enlens`. The icon keeps this setting. |
| `ENLENS_VERSION=0.10.0` | Installs that release instead of the latest one. |

### Or download a file and double-click it

If you would rather not open Terminal or PowerShell, each release also has the install as a file. It does the same
four steps in a window of its own. The options above work only with the line.

| System | Download | The first time you open it |
| --- | --- | --- |
| Windows | [Install-ENLENS-Windows.cmd](https://github.com/dvaud/claim_checker_demo/releases/latest/download/Install-ENLENS-Windows.cmd) | Double-click it. If the browser warns about the file, choose to keep it. If Windows says it protected your PC, click *More info*, then *Run anyway*. When the install ends, the window waits for a key press so you can read what happened. |
| macOS | [Install-ENLENS-macOS.zip](https://github.com/dvaud/claim_checker_demo/releases/latest/download/Install-ENLENS-macOS.zip) | Open the zip (Safari opens it for you) and double-click *Install ENLENS.command*. macOS says it could not verify the file: click *Done*, open *System Settings → Privacy & Security*, scroll to *Security*, click *Open Anyway* next to *Install ENLENS.command*, and confirm with your password or Touch ID. Terminal opens and installs ENLENS. |

> [!NOTE]
> Windows and macOS only open a downloaded program without questions when a registered developer has signed it.
> These files are not signed, which is why the system asks. They contain the same install scripts as the line (the
> Windows file is a few lines for the command prompt followed by `install.ps1`; the Mac file is `install.sh`), and the
> release's `SHA256SUMS` lists their checksums. On a Mac the line is quicker, because macOS asks nothing about it. On
> Linux, use the line.

### Scanned PDFs (optional)

A scanned PDF page has no text in it, only a picture of text. ENLENS can turn that picture into text on your own
computer with the free program **Tesseract**. You install Tesseract yourself; the one-line install already has
everything else that text recognition needs.

| System | Install Tesseract |
| --- | --- |
| macOS | `brew install tesseract tesseract-lang` |
| Debian, Ubuntu | `sudo apt install tesseract-ocr tesseract-ocr-nld` (one package per language; `-nld` is Dutch) |
| Windows | The installer that the Tesseract project links to (from UB Mannheim) |

ENLENS finds Tesseract in the folder these installers use, even when that folder is not on the system's search path
(for example Homebrew's folder when ENLENS starts from its icon, or `C:\Program Files\Tesseract-OCR` on Windows). It
notices a new installation within a minute, without a restart. Choose the languages of your scans in *Settings →
Documents*, for example `eng+nld` for English and Dutch.

Text recognition reads one page at a time, at low priority and on one processor thread, so a local AI model running
at the same time is not slowed down. Without Tesseract, a scanned PDF is listed as *Scanned: no text*. The app then
explains how to install Tesseract on your system, both after you add the document and in *Settings → Documents*.

### Installing it for someone else

Run the install line while signed in to **their** account, so that the icon and the data folder belong to them. To
remove every option that sends text off the computer, put `ENLENS_LOCAL_ONLY=1` before `sh`. If they have scanned
PDFs, install Tesseract as well ([Scanned PDFs](#scanned-pdfs-optional)). The rest of what an installer can set is in
[Settings → For whoever installs ENLENS](settings.md#for-whoever-installs-enlens).

### From a git copy (developers)

In a clone of the repository, with Python 3.10 or newer:

```bash
pip install -e '.[connector]'    # the app, the command line and the connector for Claude (recommended)
pip install -e .                 # the app and the command line only
pip install -e '.[fast]'         # numpy: faster search by meaning and faster themes on large projects
pip install -e '.[pdfminer]'     # the PDF layout reader (columns, tables)
pip install -e '.[anthropic]'    # the Claude API (cloud; used only if you switch it on)
pip install -e '.[ocr]'          # scanned PDFs on this computer (also needs Tesseract, above)
pip install -e '.[dev]'          # pytest and its plugins, to run the tests
```

Then create the icon with `enlens-gui --make-launcher` ([The ENLENS icon](#the-enlens-icon)). To check the
install, run `pytest`. [DEVELOPING.md](../DEVELOPING.md) explains the rest.

Three programs are installed: `enlens-gui` (the app), `enlens` (the [command line](command-line.md); also available
as `python -m enlens_claims`) and `enlens-mcp` (the [connector for a Claude chat](claude-code.md#claude-in-a-chat-the-connector)).

## Update

```mermaid
flowchart LR
    A["ENLENS looks for a new version<br/>when a page opens, every 2 minutes,<br/>and when you return to its tab"] --> B["A note in the corner:<br/>ENLENS 0.x.y is available"]
    B -- "Update and restart" --> C["Download and check<br/>the new version"]
    B -- "Later" --> D["The Update button stays<br/>at the foot of the sidebar"]
    D --> C
    C --> E["Install it and restart;<br/>the page reloads by itself"]
```

**How you hear about a new version.** While ENLENS is open, it looks for a newer release when a page opens, every two
minutes after that, and when you come back to its browser tab. (A git copy looks for new commits instead.) When there
is one, a note in the corner names it, for example *ENLENS 0.15.5 is available.*, with two buttons: *Update and
restart* and *Later*. At the same time an *Update* button replaces *Quit* at the foot of the sidebar. *Later* hides
the note for that version; the *Update* button stays until you update.

**What happens when you update.** *Update and restart* installs the new version and restarts ENLENS at the same
address. Anything still running, such as a check or documents being added, is stopped first, and the confirmation
dialog tells you so. While ENLENS restarts, the open page shows *Starting ENLENS …* and then opens the new version by
itself. If the update fails, the page shows the reason and ENLENS keeps running the version you had.

**On Windows**, a program's files cannot be replaced while it runs. So *Update and restart* downloads and checks the
new version, closes ENLENS, installs it and opens ENLENS again. The page shows *Installing ENLENS …* and returns after
a minute or two. If the install cannot finish, ENLENS opens again as it was, with a note in the corner saying why. The
usual reason is that Claude Code was still connected to ENLENS and held its files open: close Claude Code, then press
*Update* again. The full story is in `logs/update.log` in the data folder. If ENLENS cannot open at all after an
update, a PowerShell window opens by itself and installs it again. (Updating from inside the app works on Windows
from version 0.15.4; to update an older copy, quit ENLENS and run the install line.)

**What is new.** After an update, a small note in the bottom right corner names the new version and what it is about.
*Read what's new* opens the list of changes, with a link to each one on GitHub. The × (or Escape) closes the note for
good. You can open the same list later from beside the version number on any *Settings* tab, or by typing *what's
new* in the finder.

**Looking for an update yourself.** *Settings → General → Updates → Check for updates* looks straight away. If the
look fails, it says why (for example, you are offline). The automatic looks every two minutes stay silent when they
fail. ENLENS reads the newest version from GitHub's release page, which does not count towards GitHub's limit of 60
requests an hour, so many computers in one office can all look every two minutes. Release candidates (the *Early*
choice in the same section) are only looked for when you press *Check for updates*, because that uses GitHub's API,
which does have the limit. If your internet connection has used up its hourly allowance (every computer sharing that
office or home connection counts towards the 60-request limit), the message says so and when to try again.

**In a terminal**, `enlens update` updates ENLENS in the way it was installed. `enlens update --check` only says
whether a newer version is waiting.

| Installed with | What `enlens update` does |
| --- | --- |
| The one-line install | Asks GitHub for the latest release, downloads its package, checks it against the checksums, installs it with uv, and updates the Claude Code plugin (including Claude Code's own copy, so its next run uses the new instructions). On Windows it does not install: it tells you to press *Update* in the app, or to quit ENLENS, close Claude Code and run the install line (or a freshly downloaded `Install-ENLENS-Windows.cmd`). |
| A git copy | Fetches the new version into the same folder. It reinstalls into the same Python only when the requirements changed (keeping the extras you installed), updates the Claude Code plugin, and tells you to restart the app if it is running. If installing the requirements fails, for example because you are offline, the next `enlens update` tries again. If files of the copy were edited by hand, it changes nothing. |

Either way, the data folder is never touched. The version you have is shown at the top of every *Settings* tab, and
*Settings → General → Updates* says how this copy was installed.

## The ENLENS icon

The one-line install creates the icon for you. From a git copy, create it once while signed in as the person who will
use the app:

```bash
enlens-gui --make-launcher        # add --home FOLDER and/or --local-only if the app is used that way
```

This puts an **ENLENS** icon on the Desktop, and also in Applications (macOS), the Start menu (Windows) or the
applications menu (Linux). Some Linux desktops ask you to right-click the icon once and choose *Allow launching*.

- **Double-click** the icon to start ENLENS in the background, without a terminal window; it opens in your browser.
  Double-clicking it while ENLENS is already running just opens the page again.
- **After an update installed outside the app** (for example with the install line), the copy that is still running
  is the old version. Double-clicking the icon quits it and starts the new one. If a check or documents being added
  are still running in it, every page instead says *ENLENS X is installed, but Y is still running.*, with a *Restart
  now* button, so you choose when to restart.
- **No AI model starts with the icon.** Ollama, the program that runs models on your computer, starts only after you
  press a model's *Start*, or *Start Ollama* in *Settings → AI*.
- **To stop ENLENS**, press *Quit* at the foot of the sidebar (while an update is waiting, *Quit* is in *Settings →
  General* instead). It asks first if a check is still running. Whatever ENLENS would have printed in a terminal goes
  to `logs/enlens.log` in the data folder.

The icon runs the Python that ENLENS was installed with, so another `enlens-gui` elsewhere on the computer (an old one
in Anaconda, say) cannot start by mistake.
