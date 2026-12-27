"""`enlens-gui`: start the hypothesis checker in the browser.

    enlens-gui                     # opens http://127.0.0.1:8765
    enlens-gui --home D:/enlens    # keep projects and settings in another folder
    enlens-gui --port 8600 --headless
    enlens-gui --local-only        # no cloud option at all (for installers)
    enlens-gui --make-launcher     # put an ENLENS icon on the Desktop: double-click it, no terminal needed
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="enlens-gui", description="Start the ENLENS hypothesis checker in your browser.")
    ap.add_argument("--home", help="folder for projects and settings (default: ~/enlens, or ENLENS_HOME)")
    ap.add_argument("--port", type=int, default=8765, help="port (default 8765; the next free one is used if taken)")
    ap.add_argument("--host", default="127.0.0.1",
                    help="address to listen on (default 127.0.0.1: this computer only). 0.0.0.0 exposes the app to "
                         "your network: open the link it prints, which carries the access token.")
    ap.add_argument("--headless", action="store_true", help="do not open a browser window")
    ap.add_argument("--local-only", action="store_true",
                    help="switch the cloud option off for good: nothing can be sent to a cloud model (for installers; "
                         "the same as ENLENS_LOCAL_ONLY=1 or a file named local_only in the data folder)")
    ap.add_argument("--make-launcher", action="store_true",
                    help="create an ENLENS icon (Desktop; macOS also ~/Applications, Windows also the Start menu, Linux "
                         "also the applications menu) that starts the app without a terminal. --home and --local-only "
                         "given here are built into the icon.")
    ap.add_argument("--launcher-dir", action="append", metavar="FOLDER",
                    help="with --make-launcher: put the icon in this folder instead (repeatable)")
    ap.add_argument("--launcher", action="store_true",
                    help="what the icon runs: open the app if it is already running (an older version still "
                         "running is quit first, unless something runs in it), otherwise start it in the background "
                         "(output to logs/enlens.log in the data folder) and open it")
    ap.add_argument("--no-start-ollama", action="store_true",
                    help="kept for older icons: ENLENS no longer starts Ollama when it opens (0.19.15)")
    a = ap.parse_args(argv)
    if a.local_only:
        os.environ["ENLENS_LOCAL_ONLY"] = "1"
    if a.home:
        os.environ["ENLENS_HOME"] = str(Path(a.home).expanduser().resolve())
    if a.make_launcher:
        from ..installation import printable_streams
        from .launcher import make_launcher

        printable_streams()  # it prints where the icons are

        made = make_launcher(a.home, a.local_only, [Path(f).expanduser() for f in a.launcher_dir or []] or None)
        print("ENLENS can now be started without the terminal: double-click")
        for m in made:
            print(f"  {m}")
        return 0
    if a.launcher:
        from .. import home
        from . import launcher

        replaced = ""
        live = launcher.running()
        cloud = bool(live) and home.local_only() and launcher.cloud_on(live)  # (a local-only icon never shows that one)
        if live and (cloud or launcher.is_older(live)):  # 0.10.2: updated while it ran: quit the old copy, start this one
            from .. import __version__

            old = live.get("version") or "an older version"
            how = ("" if not cloud else "not as local-only" if "local_only" in live else
                   "in an older version that may not be local-only")
            outcome = launcher.stop_older(live)
            if outcome == "stopped":  # said in the log below: started from the icon, nothing shows what is printed
                replaced = f"ENLENS {old} was still running{', but ' + how if how else ''}: stopped it to start {__version__}" + (
                    " local-only." if cloud else ".")
                live = None
            elif cloud:
                return _not_opened(how, "it is busy (a check, or documents being added)" if outcome == "busy" else
                                   "it could not be stopped")
            elif outcome == "busy":
                print(f"ENLENS {old} is still running and busy (a check, or documents being added): opening it. "
                      f"When it is done, choose Quit ENLENS and open ENLENS again to use {__version__}.")
        if live:  # already running: just show it
            if not a.headless:
                launcher.browse(launcher.open_link(live))  # 0.17.2: with its token (the page has none)
            print(f"ENLENS is already running at {live['url']}." + (" It is busy and slow to answer: the page opens "
                  "when it is done." if live.get("busy") else ""))
            return 0
        launcher.detach()
        launcher.log_to_file()
        if replaced:
            print(replaced)
        # 0.19.15: Ollama is no longer started here: nothing AI loads until a person presses a Start (the first
        # request of a model starts Ollama, `ollama_setup.wake`); --no-start-ollama is still accepted, and has no effect
    from .server import serve

    return serve(a.host, a.port, open_browser=not a.headless, launcher=a.launcher)


def _not_opened(how: str, why: str) -> int:
    """The local-only icon found a running copy that is not local-only and could not replace it: said on the screen, since
    an icon has no terminal, and in the log."""
    from . import launcher, notify

    text = (f"ENLENS is already running, but {how}, and {why}. This icon opened nothing. Choose Quit in "
            "the running ENLENS, then open this icon again.")
    print(text)
    if not notify.disabled():
        notify.send_note("not opened", text)
    launcher.log_to_file()
    print(text)
    return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
