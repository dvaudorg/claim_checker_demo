"""A storage space of the team's own (0.18.0rc2, roadmap L6): the shared folder's work, through an online storage
service (Backblaze B2, Cloudflare R2), or a folder in the institution's drive over WebDAV (SURFdrive, SURF Research
Drive, a Nextcloud; 14 November 2026), sealed.

The team rents a private storage space (an S3 *bucket*), free at a team's size. ENLENS puts the team's shared work
there and fetches colleagues' work from it by itself: nobody installs a sync app or looks for a folder. The owner sets
it up once (`setup_b2`, `setup_r2`, `setup_webdav`); colleagues join from an invite link (`invite`, `join`).

**A drive over WebDAV** (`webdav.py`) has no keys ENLENS could make for others: each person uses their own account and
app password (in their keychain, `access`), the owner shares the project's folder with each colleague (by ENLENS
through the drive's sharing interface when it has one, otherwise in the drive's website), and the invite carries the
drive and the folder, not keys. As on Cloudflare, the drive cannot keep a colleague to their own part: the signatures
do. A hand-over to a new owner never passes the old owner's app password on.

**How a round works.** This copy keeps a copy of the space on this computer (the *mirror*, `<ENLENS folder>/spaces/
<space id>/`), laid out exactly as a shared folder (`folder.py`). A round (`sync_now`):
1. brings what changed in the space into the mirror (`_pull`): the team's roster and keys, then each colleague's files,
   each one opened and checked (`seal.py`): written by the member whose part it is in, for that very place, with a key
   this copy holds. A file that fails is *set aside*: never in the mirror, listed in the Team tab;
2. runs the shared folder's round on the mirror (`folder._sync_now`), with every rule of a merge, of roles and of
   privacy that the folder has;
3. sends what this copy wrote in its own part of the mirror to the space (`_push`), sealed, `head.json` last.
So the storage only ever holds sealed files, and the folder's rules are not written twice.

**In the space** (names below its prefix `enlens/<space id>/`):

    space/roster.json      who is in the team: each part's member and public keys, the keeper (signed, `_roster`)
    space/keys.json        the project's key of each epoch, sealed to each member (signed by the keeper)
    space/project.json     the folder's project.json, sealed by the keeper
    space/keeper.json      the keeper's keys, sealed to the next keeper (when the owner changed)
    space/moved.json       where the team moved to, each member's new keys sealed to them (`move`)
    parts/<part>/m/...     a member's person.json, head.json, read.json, waiting.json, and key.json (their public keys);
                           pair.json: whom they send their private work to (one person's two accounts, selfsync.py)
    parts/<part>/b/NNNNNN  their bundles
    parts/<part>/d/<hash>  readings of documents, f/<hash> original files, under a keyed hash of their names
    parts/<part>/p/<s>.<n> their private work for their other account, sealed to that account's own key (selfsync.py)

Each member writes only in their own part: on Backblaze the storage itself enforces it (each colleague's key is
limited to their part); everywhere (Cloudflare, a WebDAV drive) the signatures do. The *keeper* (the owner who set
the space up, or to whom the owner's role passed, roadmap L2) holds the keys that make keys (`keychain`, never in a
project or the space), binds each new member to their part (`_bind_joins`), removes members (`remove_member`: their
keys go, and the project's key is replaced for those who stay), and moves the team (`move`).

Secrets live in the system's keychain (`keychain.py`): this copy's own keys in each space, the project's keys, the
storage keys. The project's `config.json` (`shared_space`) says where the space is, never a key.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import threading
import time
import uuid
import zlib
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

from .. import __version__, keychain, people
from ..store import Workspace, now
from . import folder, seal
from .common import as_int as _as_int
from .seal import Identity, SealProblem
from .storage import FOLDER_GONE, NOT_FOUND, PASSWORD_REFUSED, Storage, StorageProblem

CONFIG = "shared_space"                 # config.json: where this project's storage space is (no keys)
LINK = "enlens://join#"                 # an invite link: the rest, after the #, is never sent to any server
MIN_EVERY = 10 * 60                     # a space is looked at every 10 minutes at most (calls cost; speed is no goal)
FOLLOW_SEARCH_EVERY = 30 * 60           # a copy waiting to follow a move to a drive searches it whole this seldom
WALK_EVERY = 86400                      # each copy lists what it wrote in the space this seldom (`_walk`)
LEFT_CHECK_EVERY = 60 * 60              # the keeper looks whether a share left to stop is gone this seldom
_PROJECT_FILE = ".space-project.json"   # in the mirror: the project here that works in the space (`_connect`)
_PART = re.compile(r"m[0-9a-f]{12}")
_SPACE = re.compile(r"[0-9a-f]{16}")
_M_FILES = ("person.json", "head.json", "read.json", "waiting.json",
            "pair.json")   # 16 November 2026: a statement about private work between one person's accounts (selfsync.py)
# the most of a file read from the space, by kind (a colleague's file never fills this computer's memory)
_CAP = {"m": 64 * 1024 ** 2, "b": 1024 ** 3, "d": 320 * 1024 ** 2, "f": seal.MAX_SEALED + 64 * 1024,
        "space": 16 * 1024 ** 2}

Progress = Callable[[str, str, dict], None]


_LOCKS: dict[str, threading.RLock] = {}
_LOCKS_LOCK = threading.Lock()


@contextmanager
def _locked(ws: Workspace):
    """One thing at a time per project's space: a round, an invite, removing a colleague, a move (each reads and
    writes the roster, the keys and the project's description)."""
    with _LOCKS_LOCK:
        lock = _LOCKS.setdefault(str(Path(ws.root).resolve()), threading.RLock())
    with lock:
        yield


class SpaceProblem(ValueError):
    """Why the storage space cannot be used now, in words for a researcher; `extra`: what the Team tab needs to go on
    (the folders to choose from when a shared folder was not found)."""

    def __init__(self, message: str, kind: str = "space", extra: dict | None = None):
        super().__init__(message)
        self.kind = kind
        self.extra = extra or {}

SERVICES = ("dir", "b2", "r2", "webdav")


# ---------------------------------------------------------------------------------------------
# where a space is: the project's config, the keychain, the mirror
# ---------------------------------------------------------------------------------------------
def configured(ws: Workspace) -> dict | None:
    v = ws.config.get(CONFIG)
    return v if isinstance(v, dict) and isinstance(v.get("id"), str) and _SPACE.fullmatch(v["id"]) else None


def mirror_of(ws: Workspace) -> Path | None:
    """The copy of the space on this computer, which the shared folder's rules work on (`folder.chosen`)."""
    d = configured(ws)
    if d is None:
        return None
    from ..home import home

    p = home() / "spaces" / d["id"]
    p.mkdir(parents=True, exist_ok=True)
    return p


def _save(ws: Workspace, desc: dict | None) -> None:
    folder._set_config(ws, **{CONFIG: desc})


def _secret_name(space_id: str, what: str) -> str:
    return f"space:{space_id}:{what}"


def _get_secret(space_id: str, what: str) -> Any:
    raw = keychain.get(_secret_name(space_id, what))
    if raw is None:
        return None
    try:
        return json.loads(raw)
    except ValueError:
        return None


def _put_secret(space_id: str, what: str, value: Any) -> None:
    keychain.put(_secret_name(space_id, what), json.dumps(value))


def _others_using(ws: Workspace | None, space_id: str) -> list[str]:
    """The other projects on this computer that work in the storage space `space_id` (their `config.json` names it),
    by name. The keychain's entries and the mirror are named by the space alone, so two projects in one space would
    share one identity: a join is refused while another project uses the space (`_join_unlocked`), and leaving it in
    one project never forgets keys another still uses (`_forget_secrets`; two projects may share a space from before
    that refusal)."""
    from .. import home

    mine = Path(ws.root).resolve() if ws is not None else None
    paths: list[tuple[str, Path]] = []
    try:
        paths = [(n, home.project_path(n)) for n in home.list_projects()]
    except OSError:
        pass
    try:   # the project that last connected to the space here, wherever it is (`_connect`)
        rec = json.loads((home.home() / "spaces" / space_id / _PROJECT_FILE).read_text(encoding="utf-8"))
        if isinstance(rec, dict) and isinstance(rec.get("root"), str):
            paths.append((Path(rec["root"]).name, Path(rec["root"])))
    except (OSError, ValueError):
        pass
    out: list[str] = []
    seen: set[Path] = set()
    for name, path in paths:
        try:
            p = path.resolve()
            if p == mine or p in seen:
                continue
            seen.add(p)
            cfg = json.loads((p / "config.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue   # (a project removed since: its keys are nobody's any more)
        sp = cfg.get(CONFIG) if isinstance(cfg, dict) else None
        if isinstance(sp, dict) and sp.get("id") == space_id and not _evaluation_copy(p):
            out.append(name)
    return out


def _mixed_up_here(ctx: "_Ctx") -> str | None:
    """What to do, in words, when this project cannot work in its storage space on this computer because another
    project here works in the same space: the keychain's entries and the copy of the space are the space's, not the
    project's, so two projects' rounds would write one copy and one state (and push as one part, or with keys the team
    does not know). It happens when an ENLENS before phase 1's refusal let a second project join (e.g. the owner trying
    their own invite link: that join replaced this computer's keys), or when a project folder is duplicated by hand in
    the data folder (the same part and keys). Only while another project here (not an evaluation copy) names the space,
    this project runs only when it is the one that last connected to the space here (`.space-project.json`, written
    by `_connect`), its part is in the team's list, and that list knows it by this computer's keys. None when nothing
    is mixed up (hunt phase 1.5). With no other project here nothing is judged: a part the list knows by other keys
    is then the roster's word, which the round reads and judges as before (selfsync's `keys_differ`)."""
    others = _others_using(ctx.ws, ctx.id)
    if not others:
        return None
    m = (ctx.roster.get("members") or {}).get(ctx.desc.get("part"))
    if isinstance(m, dict) and isinstance(m.get("sign"), str) and m["sign"] != ctx.ident.public()["sign"]:
        then = ("then set up a new storage space in this project and send your colleagues new invite links"
                if ctx.keeper else "then ask the owner for a new invite link and join with it in this project (Join a "
                                   "team)")
        return (f"This computer's keys for the storage space are no longer this project's: the project ‘{others[0]}’ "
                f"joined the same space here and replaced them, so the team would set aside what this project sends. "
                f"Choose Stop using the storage space here in ‘{others[0]}’ and in this project, {then}. Your work "
                f"stays in this project.")
    if isinstance(m, dict) and _connected_here(ctx):
        return None
    return (f"Another project on this computer, ‘{others[0]}’, works in the same storage space, and one computer works "
            f"in a storage space from one project only. Choose Stop using the storage space here in the one you do "
            f"not work in (Team page); your work in it stays.")


def _connected_here(ctx: "_Ctx") -> bool:
    """Whether this project is the one that last connected to the space on this computer (`_connect`)."""
    try:
        rec = json.loads((ctx.base / _PROJECT_FILE).read_text(encoding="utf-8"))
        return isinstance(rec, dict) and isinstance(rec.get("root"), str) and \
            Path(rec["root"]).resolve() == Path(ctx.ws.root).resolve()
    except (OSError, ValueError):
        return False


def _evaluation_copy(root: Path) -> bool:
    """Whether a project is a copy made to evaluate the AI or test a model (`evaluation._copy` marks its database with
    meta "evaluation"): it carries the original's config.json, storage space and all, but nobody works in the team
    through it, so it neither refuses a join nor keeps keys from being forgotten. Unreadable: counted as a project."""
    import sqlite3

    try:
        cx = sqlite3.connect(f"{(root / 'enlens.sqlite').as_uri()}?mode=ro", uri=True)
        try:
            return cx.execute("SELECT 1 FROM meta WHERE key='evaluation'").fetchone() is not None
        finally:
            cx.close()
    except (sqlite3.Error, ValueError):
        return False


def _forget_secrets(space_id: str, parts: list[str] = (), ws: Workspace | None = None) -> None:
    """This copy's keys for the space go from the keychain, unless another project on this computer still works in
    the same space with them (`_others_using`): leaving in one project must not stop the other."""
    if _others_using(ws, space_id):
        return
    for what in ("me", "keys", "access", "keeper", *[f"invite:{p}" for p in parts]):
        keychain.delete(_secret_name(space_id, what))


def _keys(space_id: str) -> tuple[bytes, dict[int, bytes]]:
    k = _get_secret(space_id, "keys") or {}
    try:
        return seal.unb64(k["names"]), {int(e): seal.unb64(v) for e, v in (k.get("epochs") or {}).items()}
    except (KeyError, ValueError, TypeError) as e:
        raise SpaceProblem("The keys of this project's storage space are not on this computer any more (the keychain "
                           "was cleared, or the project was copied from another computer). Ask the owner for a new "
                           "invite link.", "no_keys") from e


def _put_keys(space_id: str, names: bytes, epochs: dict[int, bytes]) -> None:
    _put_secret(space_id, "keys", {"names": seal.b64(names), "epochs": {str(e): seal.b64(k) for e, k in epochs.items()}})


def storage_for(desc: dict, access: dict | None) -> Storage:
    """The storage of a space, opened with this copy's keys (`access`: the S3 keys; a drive's user name and app
    password; none for a folder)."""
    access = access or {}
    if desc.get("service") == "dir":
        from .storage import DirStorage

        return DirStorage(Path(desc["dir"]) / desc["prefix"])
    if desc.get("service") == "webdav":
        from . import webdav
        from .storage import WebDAVStorage

        return WebDAVStorage(webdav.folder_url(desc["endpoint"], desc["folder"]), access.get("user") or "",
                             access.get("password") or "", prefix=desc["prefix"])
    from .storage import S3Storage

    return S3Storage(desc["endpoint"], desc.get("region") or "auto", desc["bucket"], access.get("key_id") or "",
                     access.get("secret") or "", prefix=desc["prefix"], read_key_id=access.get("read_key_id"),
                     read_secret=access.get("read_secret"))


def _new_part() -> str:
    return "m" + uuid.uuid4().hex[:12]


def _reset_written(ws: Workspace) -> None:
    """A new place to write to: this copy writes everything it shares there once more (the folder's snapshot), as
    when a shared folder is chosen (`folder.set_folder`)."""
    with ws.connect() as cx:
        cx.execute("UPDATE sync_written SET fp='' WHERE kind='head' AND key=''")


def _note(ws: Workspace, kind: str, text: str) -> None:
    folder._note(ws, kind, text)


# ---------------------------------------------------------------------------------------------
# the roster: who is in the team, signed by the keeper; trust moves only along the keepers' hand-overs
# ---------------------------------------------------------------------------------------------
def _keeper_cert(ident: Identity, space_id: str, n: int, to_part: str, to_sign: str, by: str, seq: int) -> dict:
    """The keeper `by` hands the space to `to_part` in the roster numbered `seq` (the n-th hand-over)."""
    body = {"space": space_id, "n": n, "part": to_part, "sign": to_sign, "by": by, "seq": seq}
    return {**body, "sig": seal.sign_bytes(ident, seal.canonical(body))}


def _history(desc: dict) -> list[list]:
    """The keepers this copy trusts, in order: [[part, public key, the roster number from which they kept the space]].
    Kept in the project's description (not the copy of the space, which may be lost), from the invite or the set-up."""
    h = desc.get("keepers")
    if isinstance(h, list) and h and all(isinstance(x, list) and len(x) == 3 for x in h):
        return [list(x) for x in h]
    return [[desc["keeper_part"], desc["keeper_sign"], 0]]


def _keepers_chain(desc: dict, roster: dict) -> list[list] | None:
    """The keepers this copy trusts, extended along the roster's hand-overs it has not seen yet, or None when the chain
    breaks (a hand-over not signed by the keeper before it, or not readable)."""
    chain = _history(desc)
    seen_n = _as_int(desc.get("keeper_n")) or 0
    certs = [c for c in roster.get("keepers") or [] if isinstance(c, dict)]
    if any(_as_int(c.get("n")) is None for c in certs):
        return None
    for c in sorted(certs, key=lambda c: _as_int(c.get("n"))):
        if _as_int(c.get("n")) <= seen_n:
            continue
        body = {k: c.get(k) for k in ("space", "n", "part", "sign", "by", "seq")}
        part, sign = chain[-1][0], chain[-1][1]
        if body["space"] != desc["id"] or body["by"] != part or _as_int(body["seq"]) is None or not \
                isinstance(body["part"], str) or not isinstance(body["sign"], str) or \
                not seal.verify_bytes(sign, seal.canonical(body), str(c.get("sig") or "")):
            return None
        chain.append([body["part"], body["sign"], _as_int(body["seq"])])
        seen_n = _as_int(c["n"])
    return chain


def _roster_trusted(desc: dict, obj: dict, by: str, sig: str) -> list[list] | None:
    """The keepers' chain, when the roster is signed by the keeper of its time: the keeper who kept the space at its
    number, or, in the very roster that hands the space over (its number is the hand-over's), the keeper who handed it
    over. A keeper who handed the space over signs no later roster."""
    chain = _keepers_chain(desc, obj)
    seq = _as_int(obj.get("seq"))
    if chain is None or seq is None:
        return None
    i = max(j for j, k in enumerate(chain) if (k[2] or 0) <= seq) if any((k[2] or 0) <= seq for k in chain) else 0
    signer = chain[i - 1] if i > 0 and chain[i][2] == seq else chain[i]
    if by == signer[0] and seal.check_signed(obj, sig, signer[1]):
        return chain
    return None


def _signed_roster(ctx: "_Ctx", roster: dict) -> bytes:
    return seal.signed_json(ctx.ident, {**roster, "space": ctx.desc["id"]}, ctx.desc["part"])


# ---------------------------------------------------------------------------------------------
# one round's context
# ---------------------------------------------------------------------------------------------
class _Ctx:
    def __init__(self, ws: Workspace, desc: dict):
        self.ws, self.desc = ws, dict(desc)
        self.id = desc["id"]
        self.me = people.me()
        raw = keychain.get(_secret_name(self.id, "me"))
        if raw is None:
            raise SpaceProblem("This copy's own keys for the storage space are not on this computer any more. Ask the "
                               "owner for a new invite link.", "no_keys")
        self.ident = Identity.load(raw)
        self.names, self.epochs = _keys(self.id)
        self.access = _get_secret(self.id, "access") or {}
        self.store = storage_for(desc, self.access)
        self.base = mirror_of(ws)
        self.team = self.base / folder.team_name(ws)
        self.state_path = self.base / ".space-state.json"
        try:
            self.state = json.loads(self.state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.state = {}
        for k in ("remote", "pushed", "aside"):
            self.state.setdefault(k, {})
        self._saved = json.dumps(self.state)   # (an idle round writes nothing: `save` skips a state that did not change)
        self._look_again()
        self.problems: list[dict] = []
        self.changed_desc = False
        self.missing: set[str] = set()   # the space's own files this round asked for and did not find
        self.older_roster = False        # the space held an older list of members than this copy read (`_read_roster`)
        self.walked = False              # this round listed the space (`_walk`)

    @property
    def roster(self) -> dict:
        return self.state.get("roster") or {}

    @property
    def epoch(self) -> int:
        return max(self.epochs)

    def save(self) -> None:
        data = json.dumps(self.state)
        if data != self._saved or not self.state_path.is_file():
            _mirror_put(self.state_path, data.encode("utf-8"))   # (whole; on Windows it waits for a reader a moment)
            self._saved = data
        if self.changed_desc:
            _save(self.ws, self.desc)

    def problem(self, kind: str, message: str, person: dict | None = None) -> None:
        self.problems.append({"kind": kind, "person": person, "message": message, "seq": None})

    def set_aside(self, name: str, etag: str, part: str, why: str, message: str) -> None:
        had = self.state["aside"].get(name)
        self.state["aside"][name] = {"etag": etag, "part": part, "why": why, "message": message,
                                     "at": (had or {}).get("at") or now()}

    def _look_again(self) -> None:
        """Once per copy: a file whose download was cut used to be set aside as one its writer did not sign, for good.
        What cannot be told from those is fetched once more; a file that really is not signed is set aside again."""
        if self.state.get("looked_again"):
            return
        self.state["looked_again"] = True
        for name, was in list(self.state["aside"].items()):
            if was.get("why") not in ("join", "too_large", "older"):
                del self.state["aside"][name]
                self.look_at_all(was.get("part"))

    def look_at_all(self, part: str | None) -> None:
        """The next round lists a colleague's readings and files too, though their head did not change (`_pull_part`)."""
        head = self.state["remote"].get(f"parts/{part}/m/head.json")
        if head:
            head["etag"] = ""

    def sealed(self, data: bytes, path: str) -> bytes:
        return seal.seal(data, path=path, by=self.desc["part"], epoch=self.epoch, key=self.epochs[self.epoch],
                         ident=self.ident)

    @property
    def keeper(self) -> bool:
        return self.desc.get("keeper_part") == self.desc.get("part")


def _start_space(ws: Workspace, desc: dict, access: dict, keeper_secret: dict | None,
                 ident: Identity | None = None) -> dict:
    """A new space, set up by this copy, which becomes its keeper: its keys, the first roster and keys, a test file
    written, read back and removed. `desc` says where the space is (service, endpoint, region, bucket, prefix).
    Returns the description kept in `config.json`. `ident`: this copy's keys, when it moves the team (colleagues know
    it by them)."""
    ident = ident or Identity.new()
    names, k1 = seal.new_key(), seal.new_key()
    part = _new_part()
    desc = {**desc, "part": part, "keeper_part": part, "keeper_sign": ident.public()["sign"], "keeper_n": 0,
            "keepers": [[part, ident.public()["sign"], 0]],
            "roster_seq": 1, "joined_at": now(), "invites": [], "access_ids": {}}
    store = storage_for(desc, access)
    probe = f"space/test-{uuid.uuid4().hex[:8]}"
    try:
        store.put(probe, b"ENLENS")
        if store.get(probe) != b"ENLENS":
            raise SpaceProblem("The storage space gave back something else than ENLENS wrote. Nothing was set up.",
                               "bad_answer")
        store.delete(probe)
    except StorageProblem as e:
        raise SpaceProblem(f"ENLENS could not write a test file in the storage space: {e}", e.kind) from e
    roster = {"v": 1, "seq": 1, "epoch": 1, "keepers": [],
              "members": {part: {"person": people.me(), **ident.public(), "since": now(), "removed": None}}}
    store.put("space/roster.json", seal.signed_json(ident, {**roster, "space": desc["id"]}, part))
    sealed = {"1": {part: seal.seal_key(ident.public()["box"], names + k1, f"{desc['id']} epoch 1 part {part}")}}
    store.put("space/keys.json", seal.signed_json(ident, {"space": desc["id"], "epochs": sealed}, part))
    keychain.put(_secret_name(desc["id"], "me"), ident.dump())
    _put_keys(desc["id"], names, {1: k1})
    _put_secret(desc["id"], "access", access)
    if keeper_secret is not None:
        _put_secret(desc["id"], "keeper", keeper_secret)
    return desc


def _connect(ws: Workspace, desc: dict, note: str) -> None:
    """Use this space for the project from now on (the shared folder, if any, is left: the space takes its place)."""
    folder._set_config(ws, **{folder.FOLDER: None, CONFIG: desc})
    try:   # which project on this computer works in the space (`_others_using`: a project outside the data folder too)
        folder._put_bytes(mirror_of(ws) / _PROJECT_FILE, json.dumps({"root": str(Path(ws.root).resolve())}).encode())
    except OSError:
        pass
    _reset_written(ws)
    _note(ws, "space-chosen", note)


def _setup_dir_unlocked(ws: Workspace, path: str | os.PathLike, ident: Identity | None = None) -> dict:
    """A space in a folder on this computer (tests, and trying the set-up without an account): the same sealed
    layout. Returns `status`."""
    desc = {"id": uuid.uuid4().hex[:16], "service": "dir", "dir": str(Path(path).resolve()), "region": None,
            "bucket": None, "endpoint": None}
    desc["prefix"] = f"enlens/{desc['id']}"
    Path(desc["dir"], desc["prefix"]).mkdir(parents=True, exist_ok=True)
    desc = _start_space(ws, desc, {}, None, ident)
    _connect(ws, desc, f"Set up a storage space in the folder {desc['dir']} for working together.")
    return status(ws)


# ---------------------------------------------------------------------------------------------
# the owner's set-up at a service
# ---------------------------------------------------------------------------------------------
def _setup_b2_unlocked(ws: Workspace, key_id: str, app_key: str, progress: Progress | None = None,
                       ident: Identity | None = None) -> dict:
    """Backblaze B2 (roadmap L6a): the owner pasted a master application key. ENLENS checks where the data is, makes a
    key of its own with only the rights it needs (buckets, keys and files: never billing), keeps it in the keychain and
    forgets the master key, makes a private bucket that keeps only the latest version of each file, and writes, reads
    and removes a test file. Returns `status` with "warnings" (not in the EU; the master key kept because a key of
    ENLENS's own could not make keys)."""
    from . import b2

    say = progress or (lambda *_a: None)
    key_id, app_key = (key_id or "").strip(), (app_key or "").strip()
    if not key_id or not app_key:
        raise SpaceProblem("Paste both the keyID and the applicationKey that Backblaze showed.", "input")
    warnings: list[str] = []
    say("check", "Checking the key with Backblaze", {})
    master = _b2(lambda: b2.authorize(key_id, app_key))
    if not b2.in_eu(master):
        warnings.append(f"Your storage is in {master.region}, not in the EU. If your institution needs the data in "
                        "the EU, make a new Backblaze account and choose EU Central when you sign up.")
    say("key", "Making a key of ENLENS's own", {})
    own_id, own_secret = _b2(lambda: b2.create_key(master, f"ENLENS {uuid.uuid4().hex[:6]}", b2.OWN_KEY_CAPS))
    own = _b2(lambda: b2.authorize(own_id, own_secret))
    keeper = {"service": "b2", "key_id": own_id, "app_key": own_secret}
    try:  # can ENLENS's own key make keys? (Backblaze's documents do not say: try one, and remove it)
        tid, _ts = b2.create_key(own, "ENLENS test", b2.MEMBER_READ_CAPS)
        b2.delete_key(own, tid)
    except Exception:  # noqa: BLE001 - any refusal: keep the master key instead
        keeper = {"service": "b2", "key_id": key_id, "app_key": app_key}
        own = master
        warnings.append("Backblaze did not let a key of ENLENS's own make keys for your colleagues, so ENLENS keeps "
                        "the master key you pasted, in this computer's keychain only. Do not generate a new master key "
                        "while your team uses this storage space.")
    say("bucket", "Making a private storage space", {})
    name = b2.random_bucket_name()
    bucket_id = _b2(lambda: b2.create_bucket(own, name))
    sid = uuid.uuid4().hex[:16]
    desc = {"id": sid, "service": "b2", "endpoint": own.s3_url, "region": own.region, "bucket": name,
            "bucket_id": bucket_id, "prefix": f"enlens/{sid}/", "in_eu": b2.in_eu(own)}
    say("test", "Writing a test file", {})
    desc = _start_space(ws, desc, {"key_id": keeper["key_id"], "secret": keeper["app_key"]}, keeper, ident)
    _connect(ws, desc, f"Set up a storage space at Backblaze (bucket {name}, {own.region}) for working together.")
    out = status(ws)
    out["warnings"] = warnings
    return out


def _b2(call):
    from . import b2

    try:
        return call()
    except b2.B2Problem as e:
        raise SpaceProblem(str(e), getattr(e, "kind", "b2")) from e
    except StorageProblem as e:
        raise SpaceProblem(str(e), e.kind) from e


def _setup_r2_unlocked(ws: Workspace, token: str, account_id: str | None = None, progress: Progress | None = None,
                       ident: Identity | None = None) -> dict:
    """Cloudflare R2 (roadmap L6b): the owner pasted an API token made from ENLENS's link. ENLENS checks it, makes a
    bucket in Cloudflare's EU jurisdiction, and tests it. The token is kept in the keychain: it makes a token for each
    colleague, limited to the bucket. Returns `status` (with "accounts" to choose from when the token reaches several
    and none was named)."""
    from . import r2

    say = progress or (lambda *_a: None)
    token = (token or "").strip()
    if not token:
        raise SpaceProblem("Paste the token Cloudflare showed after Create Token.", "input")
    say("check", "Checking the token with Cloudflare", {})
    info = _r2(lambda: r2.verify(token))
    accts = _r2(lambda: r2.accounts(token))
    if account_id is None:
        if len(accts) != 1:
            if not accts:
                raise SpaceProblem("The token reaches no Cloudflare account. Make it again from ENLENS's link.",
                                   "no_account")
            return {**(status(ws) or {}), "accounts": accts}   # (no space yet when it is the first set-up)
        account_id = accts[0]["id"]
    say("bucket", "Making a private storage space in the EU", {})
    name = "enlens-" + uuid.uuid4().hex[:12]
    try:
        _r2(lambda: r2.create_bucket(token, account_id, name, eu=True))
    except SpaceProblem as e:
        # the name was drawn just now, so a bucket that has it is the one just made: the answer to making it was lost,
        # and the second try found it there
        if e.kind != r2.NAME_TAKEN:
            raise
    key_id, secret = r2.s3_credentials(info["id"], token)
    sid = uuid.uuid4().hex[:16]
    desc = {"id": sid, "service": "r2", "endpoint": r2.endpoint(account_id, eu=True), "region": "auto",
            "bucket": name, "account_id": account_id, "prefix": f"enlens/{sid}/", "in_eu": True}
    say("test", "Writing a test file", {})
    desc = _start_space(ws, desc, {"key_id": key_id, "secret": secret},
                        {"service": "r2", "token": token, "token_id": info["id"], "account_id": account_id}, ident)
    _connect(ws, desc, f"Set up a storage space at Cloudflare (bucket {name}, EU) for working together.")
    out = status(ws)
    out["warnings"] = []
    return out


def _r2(call):
    from . import r2

    try:
        return call()
    except r2.R2Problem as e:
        raise SpaceProblem(str(e), getattr(e, "kind", "r2")) from e
    except StorageProblem as e:
        raise SpaceProblem(str(e), e.kind) from e


def _setup_webdav_unlocked(ws: Workspace, address: str, user: str, password: str, progress: Progress | None = None,
                           ident: Identity | None = None) -> dict:
    """Your institution's drive over WebDAV (SURFdrive, SURF Research Drive, a Nextcloud): the owner gave the drive's
    WebDAV address, their user name and an app password. ENLENS checks them, makes a folder for the project at the
    root of the owner's drive (`ENLENS - <project>`), and writes, reads back and removes a test file in it. The app
    password is kept in this computer's keychain; it is this copy's own access, never handed to anyone. Returns
    `status` with "warnings" (none so far)."""
    from . import webdav

    say = progress or (lambda *_a: None)
    user, password = (user or "").strip(), (password or "").strip()
    if not user or not password:
        raise SpaceProblem("Enter your user name at the drive and an app password.", "input")
    address = _dav(lambda: webdav.normalise(address, user))
    say("check", "Checking the user name and app password with the drive", {})
    _dav(lambda: webdav.check(address, user, password))
    say("folder", "Making a folder for the project in your drive", {})
    folder_name = _dav(lambda: webdav.make_folder(address, user, password, Path(ws.root).name))
    sid = uuid.uuid4().hex[:16]
    host = (urlsplit(address).hostname or "").lower()
    desc = {"id": sid, "service": "webdav", "endpoint": address, "host": host, "folder": folder_name, "region": None,
            "bucket": None, "prefix": f"enlens/{sid}/", "in_eu": webdav.in_eu(address), "drive_users": {},
            "user": user, "drive_owner": {"user": user, "name": people.my_name() or None}}
    say("test", "Writing a test file", {})
    desc = _start_space(ws, desc, {"user": user, "password": password}, None, ident)
    desc["drive_users"] = {desc["part"]: user}   # (handed on with the owner's role: a later move shares by itself)
    webdav.remember(address)
    _connect(ws, desc, f"Set up a storage space in the drive at {host} (folder “{folder_name}”) for working "
                       "together.")
    out = status(ws)
    out["warnings"] = []
    return out


def _dav(call):
    from . import webdav

    try:
        return call()
    except webdav.WebDAVProblem as e:
        raise SpaceProblem(str(e), getattr(e, "kind", "webdav")) from e
    except StorageProblem as e:
        raise SpaceProblem(str(e), e.kind) from e


def _folder_holder(desc: dict, access: dict | None = None) -> tuple[bool, str]:
    """Whose drive holds the space's folder: (it is this person's own, the holder's name for messages). Only the
    holder can share the folder or stop sharing it, also after handing the owner's role over."""
    holder = desc.get("drive_owner") if isinstance(desc.get("drive_owner"), dict) else {}
    hu = str(holder.get("user") or "").strip().lower()
    mine = str((access or {}).get("user") or desc.get("user") or "").strip().lower()
    if not hu or hu == mine:
        return True, "you"
    name = str(holder.get("name") or "").strip()[:80]
    return False, f"{name} ({holder['user']})" if name else str(holder["user"])[:200]


def _drive_share(desc: dict, access: dict, with_user: str,
                 named: list | None = None) -> tuple[str | None, str | None]:
    """Share the space's folder with a colleague's user name at the drive: (the share's id, or None and the words that
    tell the owner to share it in the drive's website). One share per user name: an earlier one is used again. When
    the folder is in someone else's drive (the owner's role was handed over), only they can share it: the words say
    so. `named`: given a list, the account's display name as the drive gave it (or None) is put in it."""
    from . import webdav

    mine, holder = _folder_holder(desc, access)
    if not mine:
        return None, (f"The folder “{desc.get('folder')}” is in the drive of {holder}: only they can share it. Ask "
                      f"them to share it with {with_user or 'your colleague'} in the drive's website (allow them to "
                      "edit), then send the invite. To share it yourself, move the team to a folder in your own drive "
                      "(Move to another storage space).")
    by_hand = (f"Share the folder “{desc.get('folder')}” with {with_user or 'your colleague'} in the drive's website "
               "(allow them to edit), then send the invite.")
    if not with_user:
        return None, by_hand
    try:
        sid, name = webdav.share_named(desc["endpoint"], access.get("user") or "", access.get("password") or "",
                                       desc["folder"], with_user)
    except webdav.WebDAVProblem as e:
        return None, f"ENLENS could not share the folder: {e} {by_hand}"
    if named is not None:
        named.append(name)
    return sid, None


# ---------------------------------------------------------------------------------------------
# invites and joining
# ---------------------------------------------------------------------------------------------
def _member_access(desc: dict, keeper: dict | None, part: str) -> tuple[dict, list[str]]:
    """The storage keys of a new member for their part: (access, ids to delete when they leave)."""
    service = desc.get("service")
    if service in ("dir", "webdav"):   # (a drive: each colleague uses their own account; the folder is shared)
        return {}, []
    if keeper is None:
        raise SpaceProblem("Only the copy that keeps the storage space's keys can invite: the owner's.", "not_keeper")
    if service == "b2":
        from . import b2

        acc = _b2(lambda: b2.authorize(keeper["key_id"], keeper["app_key"]))
        prefix = f"{desc['prefix']}parts/{part}/"
        wid, wkey = _b2(lambda: b2.create_key(acc, f"ENLENS {part} write", b2.MEMBER_WRITE_CAPS,
                                               bucket_id=desc.get("bucket_id"), name_prefix=prefix))
        try:
            rid, rkey = _b2(lambda: b2.create_key(acc, f"ENLENS {part} read", b2.MEMBER_READ_CAPS,
                                                   bucket_id=desc.get("bucket_id"), name_prefix=desc["prefix"]))
        except SpaceProblem:
            try:   # (best effort: a failed clean-up must not hide why the invite failed, hunt phase 1.5)
                b2.delete_key(acc, wid)
            except (b2.B2Problem, StorageProblem):
                pass
            raise
        return {"key_id": wid, "secret": wkey, "read_key_id": rid, "read_secret": rkey}, [wid, rid]
    if service == "r2":
        from . import r2

        tid, tval = _r2(lambda: r2.create_member_token(keeper["token"], desc["account_id"], desc["bucket"], eu=True,
                                                        name=f"ENLENS {part}"))
        kid, sec = r2.s3_credentials(tid, tval)
        return {"key_id": kid, "secret": sec}, [tid]
    raise SpaceProblem("This kind of storage space is not known to this ENLENS.", "service")


def _drop_access(desc: dict, keeper: dict | None, ids: list[str], part: str | None = None,
                 others: set[str] | None = None, left: list | None = None) -> list[str]:
    """Delete a member's storage keys (they can no longer read or write the space). Best effort per key. On a drive,
    stop sharing the folder with them (`part`; `others`: the parts that stay, members and invites waiting); returns
    what the owner must still do by hand (words), if anything, and puts what stays to be done in `left` (a list:
    `_drive_unshare`)."""
    if desc.get("service") == "webdav":
        words, todo = _drive_unshare(desc, ids, part, others)
        if todo is not None and left is not None:
            left.append(todo)
        return words
    if not ids or desc.get("service") == "dir" or keeper is None:
        return []
    if desc.get("service") == "b2":
        from . import b2

        acc = _b2(lambda: b2.authorize(keeper["key_id"], keeper["app_key"]))
        for i in ids:
            _b2(lambda i=i: b2.delete_key(acc, i))
    elif desc.get("service") == "r2":
        from . import r2

        for i in ids:
            _r2(lambda i=i: r2.delete_token(keeper["token"], i))
    return []


def _shared_on(desc: dict, user: str, shares: list[str], rest: set[str]) -> bool:
    """A part that stays (`rest`) uses the same account at the drive, or one of the same shares."""
    users = desc.get("drive_users") or {}
    return any((user and str(users.get(p) or "").strip().lower() == user.lower())
               or any(f"share:{sid}" in ((desc.get("access_ids") or {}).get(p) or []) for sid in shares) for p in rest)


def _drive_unshare(desc: dict, ids: list[str], part: str | None = None,
                   others: set[str] | None = None) -> tuple[list[str], dict | None]:
    """Stop sharing a drive's folder with a colleague (the shares ENLENS made: `share:<id>`; else, when their user
    name is known, the share the drive lists for it, also one made in its website), unless a member who stays or an
    invite still waiting uses the same account at the drive (one share per user name). Returns (the words for the
    owner when something is left to do, what stays to be done: {"id", "part", "user", "share_ids", "text", "at",
    "check"} or None). "check": ENLENS can see by itself whether the folder is still shared with them (it is in this
    person's drive and the account is known), and tries again now and then (`_check_left_to_do`)."""
    from . import webdav

    users = desc.get("drive_users") or {}
    user = str(users.get(part) or "").strip() if part else ""
    shares = [i.split(":", 1)[1] for i in ids or [] if isinstance(i, str) and i.startswith("share:")]
    rest = {p for p in (others if others is not None else set(users) | set(desc.get("access_ids") or {})) if p != part}
    if _shared_on(desc, user, shares, rest):
        return [f"The folder “{desc.get('folder')}” stays shared with {user or 'their account at the drive'}: another "
                "member of the team, or an invite not used yet, uses the same account."], None
    who = user or "them"
    access = _get_secret(desc["id"], "access") or {}
    mine, holder = _folder_holder(desc, access)
    folder_name = desc.get("folder")

    def todo(text: str, check: bool) -> tuple[list[str], dict]:
        return [text], {"id": f"unshare-{part}", "part": part, "user": user or None, "share_ids": shares,
                        "text": text, "at": now(), "check": check}

    holder_user = str(((desc.get("drive_owner") or {}) if isinstance(desc.get("drive_owner"), dict) else {})
                      .get("user") or "").strip().lower()
    if user and holder_user and user.lower() == holder_user and not mine:
        # the folder is in the removed person's own drive: nobody can stop sharing it with them
        return todo(f"The folder “{folder_name}” is in the drive of {holder}, so it stays theirs, with everything the "
                    "team puts in it. To keep the team's work from now on away from them, move the team to a folder "
                    "in your own drive (Move to another storage space).", False)
    if not mine:
        return todo(f"The folder “{folder_name}” is in the drive of {holder}: only they can stop sharing it. Ask them "
                    f"to stop sharing it with {who} in the drive's website, so {user or 'they'} can no longer read or "
                    "write it.", False)
    by_hand = (f"Stop sharing the folder “{folder_name}” with {who} in the drive's website, so they can no longer "
               "read or write it.")
    if not shares and not user:
        return todo(by_hand, False)
    try:
        if not shares:   # (shared in the drive's website: the drive's own list says which share is theirs)
            found = webdav.find_share(desc["endpoint"], access.get("user") or "", access.get("password") or "",
                                      desc["folder"], user)
            shares = [found] if found else []
        for sid in shares:
            webdav.unshare(desc["endpoint"], access.get("user") or "", access.get("password") or "", sid)
    except webdav.WebDAVProblem as e:
        return todo(f"ENLENS could not stop sharing the folder ({e}). {by_hand}",
                    e.kind not in ("no_share_api", "no_share_path"))
    return [], None


def _with_left(desc: dict, left: list[dict], who: str) -> list[dict]:
    """The space's list of what stays to be done in the drive, with `left` (for `who`, a name for the Team tab) in
    place of anything for the same part."""
    parts = {t["part"] for t in left}
    return [t for t in desc.get("left_to_do") or [] if t.get("part") not in parts] + [{**t, "who": who} for t in left]


def _public_desc(desc: dict) -> dict:
    return {k: desc.get(k) for k in ("id", "service", "endpoint", "region", "bucket", "bucket_id", "account_id",
                                     "prefix", "dir", "in_eu", "host", "folder", "drive_owner")}


def _link(payload: dict) -> str:
    raw = zlib.compress(seal.canonical(payload), 9)
    return LINK + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def parse_link(text: str) -> dict:
    """What an invite link holds (checked for shape; nothing is trusted until the space answers)."""
    t = "".join(str(text or "").split())
    i = t.find("#")
    if not t.startswith("enlens://join") or i < 0:
        raise SpaceProblem("This is not an ENLENS invite link. It starts with enlens://join#: copy the whole link "
                           "your colleague sent.", "link")
    body = t[i + 1:]
    try:
        if len(body) > 64 * 1024:
            raise ValueError("too long")
        z = zlib.decompressobj()
        raw = z.decompress(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)), 256 * 1024)
        if z.unconsumed_tail or not z.eof:   # (more than an invite ever holds, or cut off)
            raise ValueError("not an invite")
        payload = json.loads(raw)
    except (ValueError, zlib.error) as e:
        raise SpaceProblem("This invite link is cut off or damaged: copy the whole link again.", "link") from e
    sp = payload.get("space") if isinstance(payload, dict) else None
    ok = (isinstance(sp, dict) and isinstance(sp.get("id"), str) and _SPACE.fullmatch(sp["id"])
          and _PART.fullmatch(str(payload.get("part") or "")) and isinstance(payload.get("keys"), dict)
          and isinstance(payload.get("keeper"), dict) and isinstance(payload.get("project"), dict)
          and payload.get("v") == 1)
    # what joining reads without asking again (`_join_unlocked`, `_key_file`): a link that is whole but lacks one of
    # them (made by another version, or edited) is refused here in words, never later as a missing key
    ok = ok and (isinstance(payload["project"].get("uid"), str) and _PART.fullmatch(str(payload["keeper"].get("part")))
                 and isinstance(payload["keeper"].get("sign"), str) and isinstance(payload.get("join"), str)
                 and isinstance(payload["keys"].get("names"), str) and isinstance(payload["keys"].get("epochs"), dict)
                 and isinstance(payload.get("access") or {}, dict) and isinstance(payload.get("from") or {}, dict))
    if not ok:
        raise SpaceProblem("This invite link is cut off, damaged, or made by a newer ENLENS.", "link")
    if sp.get("service") == "webdav":   # (the drive's name shown is the one the password goes to, never another)
        from . import webdav

        try:
            endpoint = webdav.normalise(str(sp.get("endpoint") or ""))
        except webdav.WebDAVProblem as e:
            raise SpaceProblem("This invite link names a drive ENLENS cannot use safely. Ask the owner for a new "
                               "invite link.", "link") from e
        host = (urlsplit(endpoint).hostname or "").lower()
        if sp.get("host") is not None and str(sp.get("host")).strip().lower().rstrip(".") != host:
            raise SpaceProblem(f"This invite link names the drive at {str(sp.get('host'))[:100]} but would send your "
                               f"password to {host}. Do not use it: ask the owner for a new invite link.", "link")
        if not isinstance(sp.get("folder"), str) or not sp["folder"].strip():
            raise SpaceProblem("This invite link is cut off, damaged, or made by a newer ENLENS.", "link")
        sp.update(endpoint=endpoint, host=host)
        if not isinstance(sp.get("drive_owner"), dict):
            sp["drive_owner"] = None
    return payload


# hunt phase 1.5: the keys alone are not the right to act as the owner. After a hand-over the old owner is a Member whose
# copy keeps the keys until a round hands them on (`_hand_over_if_owner_changed`, once the new owner has a part in the
# space); docs/manual/roles.md and storage-space.md: only the Owner (or a Co-owner) invites, withdraws invites, removes
# a colleague and moves the team
def _member_here(ws: Workspace) -> bool:
    from .. import ownership

    return not ownership.may_write(ws._conn())


def _owner_only(ws: Workspace, what: str) -> None:
    if _member_here(ws):
        raise SpaceProblem(f"You are a Member of this project: only its owner (or a Co-owner) {what}. This computer "
                           "still keeps the storage space's keys; they go to the owner's copy by themselves at the next "
                           "round in which the owner is in the storage space.", "not_owner")


def _owner_outside(ws: Workspace) -> str | None:
    """The project's owner when they have no part in the storage space (by the list of members this copy last read),
    else None: the keys cannot reach them until they join, with the one invite a Member's copy may make (for them)."""
    from .. import ownership

    try:
        owner = ownership.owner(ws._conn())
        state = json.loads((mirror_of(ws) / ".space-state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not owner or owner == people.me():
        return None
    members = ((state.get("roster") or {}).get("members") or {}) if isinstance(state, dict) else {}
    inside = any(isinstance(m, dict) and m.get("person") == owner and not m.get("removed") for m in members.values())
    return None if inside else owner


def _invite_unlocked(ws: Workspace, label: str | None = None, drive_user: str | None = None) -> dict:
    """*Invite a colleague*: a new part in the space with its own storage keys, and a link holding them, the project's
    keys and a one-time secret that binds the part to whoever uses it first. Returns {"link", "part", "message"}; on a
    drive also "shared" (ENLENS shared the folder with `drive_user`, the colleague's user name there), "shared_with"
    ({"user", "name"}: the account and its display name as the drive gave it, or None: the owner checks it is their
    colleague's, and can withdraw the invite at once) and "share_note" (what the owner must do in the drive's website
    instead)."""
    desc = configured(ws)
    if desc is None:
        raise SpaceProblem("Set up a storage space for this project first.", "no_space")
    if desc.get("keeper_part") != desc.get("part"):
        raise SpaceProblem("Only the owner's copy keeps the keys that make invites. Ask the owner to invite your "
                           "colleague.", "not_keeper")
    # hunt phase 1.5: a Member's copy that still keeps the keys invites nobody, except the project's new owner when they
    # have no part in the space yet: an invite only they can use (`_bind_joins` checks "for"), so the keys can reach them
    for_person = None
    if _member_here(ws):
        for_person = _owner_outside(ws)
        if for_person is None:
            _owner_only(ws, "invites a colleague")
        label = people.names(ws).get(for_person) or label or "the project's owner"
    keeper = _get_secret(desc["id"], "keeper")
    part = _new_part()
    access, ids = _member_access(desc, keeper, part)
    share_note, drive_user, named = None, (drive_user or "").strip()[:200] or None, []
    if desc.get("service") == "webdav":   # (one share per user name at the drive: `webdav.share` finds an earlier one)
        share_id, share_note = _drive_share(desc, _get_secret(desc["id"], "access") or {}, drive_user or "", named)
        ids = [f"share:{share_id}"] if share_id else []
        if drive_user:
            desc = {**desc, "drive_users": {**(desc.get("drive_users") or {}), part: drive_user},
                    # (shared with this account again on purpose: what was left to do for it is done with)
                    "left_to_do": [t for t in desc.get("left_to_do") or []
                                   if str(t.get("user") or "").lower() != drive_user.lower()]}
    join = seal.new_key()
    names, epochs = _keys(desc["id"])
    _put_secret(desc["id"], f"invite:{part}", {"join": seal.b64(join)})
    desc = {**desc, "invites": [*(desc.get("invites") or []),
                                {"part": part, "made_at": now(), "label": (label or "").strip()[:80] or None,
                                 **({"for": for_person} if for_person else {})}],
            "access_ids": {**(desc.get("access_ids") or {}), part: ids}}
    _save(ws, desc)
    project_name = Path(ws.root).name
    payload = {"v": 1, "space": _public_desc(desc), "part": part, "access": access, "join": seal.b64(join),
               "keys": {"names": seal.b64(names), "epochs": {str(e): seal.b64(k) for e, k in epochs.items()}},
               "keeper": {"part": desc["keeper_part"], "sign": desc["keeper_sign"], "n": desc.get("keeper_n") or 0},
               "keepers": _history(desc),
               "project": {"uid": ws.project_uid(), "name": project_name},
               "from": {"name": people.my_name() or None}}
    link = _link(payload)
    who = people.my_name() or "A colleague"
    drive = ""
    if desc.get("service") == "webdav":
        drive = (f"3. ENLENS asks for your user name at {desc.get('host')} and an app password: make one in the "
                 "drive's settings, under Security (never your main password). The folder "
                 f"“{desc.get('folder')}” is shared with you.\n\n")
    message = (f"{who} invites you to work together on the ENLENS project “{project_name}”.\n\n"
               f"1. Open ENLENS (version {__version__} or later).\n"
               "2. Under Projects, choose Join a team, and paste this link:\n\n"
               f"{link}\n\n" + drive +
               "The link holds the keys to the team's storage space: keep it to yourself, and use it once.")
    _note(ws, "space-invite", f"Made an invite link to the storage space{f' for {label.strip()[:80]}' if label else ''}.")
    out = {"link": link, "part": part, "message": message}
    if desc.get("service") == "webdav":
        out.update(shared=bool(ids), share_note=share_note,
                   shared_with={"user": drive_user, "name": named[0] if named else None} if ids else None)
    return out


def _cancel_invite_unlocked(ws: Workspace, part: str) -> dict:
    """An invite not used yet is withdrawn: its storage keys are deleted, so the link opens nothing."""
    desc = configured(ws)
    if desc is None or not any(i.get("part") == part for i in desc.get("invites") or []):
        raise SpaceProblem("There is no such invite waiting.", "no_invite")
    # hunt phase 1.5: a Member withdraws only the invite made for the new owner (`_invite_unlocked`)
    if not any(i.get("part") == part and i.get("for") for i in desc.get("invites") or []):
        _owner_only(ws, "withdraws an invite")
    keeper = _get_secret(desc["id"], "keeper")
    ids = (desc.get("access_ids") or {}).get(part) or []
    label = next((i.get("label") for i in desc.get("invites") or [] if i.get("part") == part), None)
    left: list[dict] = []
    left_to_do = _drop_access(desc, keeper, ids, part, _staying_parts(ws, desc, part), left)
    desc = {**desc, "invites": [i for i in desc.get("invites") or [] if i.get("part") != part],
            "access_ids": {k: v for k, v in (desc.get("access_ids") or {}).items() if k != part},
            "drive_users": {k: v for k, v in (desc.get("drive_users") or {}).items() if k != part}}
    if left:
        for t in left:
            t["text"] = t["text"].replace("with them", f"with {label or 'the colleague you invited'}")
        desc["left_to_do"] = _with_left(desc, left, label or "the colleague you invited")
        left_to_do = [w.replace("with them", f"with {label or 'the colleague you invited'}") for w in left_to_do]
    keychain.delete(_secret_name(desc["id"], f"invite:{part}"))
    _save(ws, desc)
    if left:
        _note(ws, "space-invite", f"Withdrew {f'the invite for {label}' if label else 'an invite'}; left to do: "
                                  f"{left[0]['text']}")
    base = mirror_of(ws)
    try:   # (a note that a key file for it was set aside goes with it)
        st = json.loads((base / ".space-state.json").read_text(encoding="utf-8"))
        if st.get("aside", {}).pop(f"parts/{part}/m/key.json", None) is not None:
            # written whole (hunt phase 1.5): half a file, cut off, read as nothing, and the copy forgot the team's
            # list of members and what it took of each colleague (an older file put back was then taken again)
            _mirror_put(base / ".space-state.json", json.dumps(st).encode("utf-8"))
    except (OSError, ValueError, AttributeError):
        pass
    out = status(ws)
    out["warnings"] = left_to_do
    return out


def _staying_parts(ws: Workspace, desc: dict, leaving: str) -> set[str]:
    """The parts that stay when one goes: the active members (as the last roster read says) and the invites
    waiting."""
    try:
        st = json.loads((mirror_of(ws) / ".space-state.json").read_text(encoding="utf-8"))
        roster = st.get("roster") or {}
    except (OSError, ValueError, AttributeError, TypeError):
        roster = {}
    parts = set(_active(roster)) | {i.get("part") for i in desc.get("invites") or []}
    return {p for p in parts if isinstance(p, str) and p != leaving}


def _key_file(ident: Identity, payload: dict, person: str, epoch: int, key: bytes) -> bytes:
    public = ident.public()
    body = {"part": payload["part"], "person": person, **public, "name": people.my_name() or None, "at": now(),
            "proof": seal.join_proof(seal.unb64(payload["join"]), payload["part"], person, public)}
    return seal.seal(seal.canonical(body), path=f"{person}/key.json", by=payload["part"], epoch=epoch, key=key,
                     ident=ident)


def peek(link: str) -> dict:
    """What the Team tab shows before joining: {"service", "host", "folder", "address" (the drive's address this
    person most likely uses: the inviter's, which `join` adapts to their user name; its host is always "host"),
    "known" (a drive of SURF's, or one this person has used on this computer: otherwise the dialog asks them to
    confirm it is their institution's before the app password is sent), "project", "from"}. Nothing in it is a
    key."""
    from . import webdav

    payload = parse_link(link)
    sp = payload["space"]
    dav = sp.get("service") == "webdav"
    return {"service": sp.get("service"), "host": sp.get("host"), "folder": sp.get("folder"),
            "address": sp.get("endpoint") if dav else None,
            "known": webdav.known(sp["endpoint"]) if dav else None,
            "project": str(payload["project"].get("name") or "")[:80],
            "from": str((payload.get("from") or {}).get("name") or "")[:80] or None}


def _drive_for_join(sp: dict, drive: dict | None, full: bool = True) -> tuple[dict, dict]:
    """A colleague joining (or following) a team in a drive: their own address, folder and access. `drive`:
    {"user", "password", "address"?, "folder"?, "confirmed"?}. Raises SpaceProblem "drive_needed" without a user name
    and app password; "drive_confirm" (with "address" and "host") before anything is sent to a drive that is neither
    SURF's nor one this person has used on this computer, unless they confirmed it is their institution's; and
    "folder_not_found" (with "folders" to choose from) when the shared folder is not in their drive. `full` False: the
    folder is looked for under its own name only (`webdav.find_shared`)."""
    from . import webdav

    drive = drive or {}
    user, password = str(drive.get("user") or "").strip(), str(drive.get("password") or "").strip()
    if not user or not password:
        raise SpaceProblem(f"This team works in a drive at {sp.get('host') or 'your institution'}. Enter your user "
                           "name there and an app password.", "drive_needed")
    address = str(drive.get("address") or "").strip()
    address = _dav(lambda: webdav.normalise(address, user) if address else
                   webdav.normalise(webdav.member_address(sp["endpoint"], user), user))
    host = (urlsplit(address).hostname or "").lower()
    if drive.get("confirmed") is not True and not webdav.known(address):
        raise SpaceProblem(f"ENLENS has not used the drive at {host} on this computer before. Check that {address} is "
                           "your institution's drive (its WebDAV address is in the drive's settings), and confirm it: "
                           "your app password is sent there.", "drive_confirm", {"address": address, "host": host})
    _dav(lambda: webdav.check(address, user, password))
    chosen = str(drive.get("folder") or "").strip().strip("/")
    found, folders = _dav(lambda: webdav.find_shared(address, user, password, chosen or sp.get("folder") or "",
                                                     sp["id"], full=full or bool(chosen)))
    if found is None:
        if chosen:
            raise SpaceProblem(f"The folder “{chosen}” does not hold this team's work. Choose another, or ask the "
                               "owner to share the folder with you again.", "folder_not_found", {"folders": folders})
        raise SpaceProblem(f"ENLENS did not find the shared folder “{sp.get('folder')}” in your drive. If the owner "
                           "has shared it with you, choose it below (it may have another name in your drive); if not, "
                           "ask them to share it.", "folder_not_found", {"folders": folders})
    return ({"endpoint": address, "folder": found, "host": host, "user": user}, {"user": user, "password": password})


def _refuse_space_in_use(ws: Workspace | None, payload: dict) -> None:
    """A join into a storage space that another project on this computer already works in is refused, before anything
    is written: this computer's keys in a space are kept under the space's name alone, so the new project's keys would
    take the other's place, and that project would sign with keys its team does not know (the owner trying their own
    invite link, or a second invite used as "a new project"). Rejoining in the same project (keys lost) goes on."""
    others = _others_using(ws, payload["space"]["id"])
    if others:
        raise SpaceProblem(f"The project “{others[0][:80]}” on this computer already works in this team's storage "
                           "space. Open that project instead: one computer works in a storage space through one "
                           "project only.", "space_in_use")


def _join_unlocked(ws: Workspace, link: str, drive: dict | None = None) -> dict:
    """Join the team's storage space from an invite link, in this project (a new, empty project made for it, or a copy
    of the same project). Writes this copy's public keys into its part, with the proof that it holds the invite; the
    owner's copy binds the part to it at its next round. `drive`: in a team that works in a drive (WebDAV), this
    person's own user name and app password there (`_drive_for_join`). Returns `status`."""
    payload = parse_link(link)
    _refuse_space_in_use(ws, payload)
    if payload["space"].get("service") == "webdav":   # (checked before anything of this project changes)
        drive_desc, drive_access = _drive_for_join(payload["space"], drive)
    proj = payload["project"]
    mine, known = ws.meta("project_uid"), set(ws.meta("project_uids_known") or [])
    if mine and mine != proj.get("uid") and proj.get("uid") not in known:
        has_docs = ws._conn().execute("SELECT 1 FROM documents LIMIT 1").fetchone()
        if has_docs:
            raise SpaceProblem(f"This invite is for the project “{str(proj.get('name') or '?')[:80]}”, not this one. "
                               "Join it under Projects → Join a team, which makes a new project for it.", "other_project")
    if not mine or (mine != proj.get("uid") and proj.get("uid") not in known):
        with ws.connect() as cx:
            ws.set_meta("project_uid", proj["uid"], cx)
    sp = payload["space"]
    desc = {**{k: v for k, v in sp.items() if v is not None}, "prefix": sp.get("prefix") or f"enlens/{sp['id']}/",
            "part": payload["part"], "keeper_part": payload["keeper"]["part"], "keeper_sign": payload["keeper"]["sign"],
            "keeper_n": _as_int(payload["keeper"].get("n")) or 0,
            "keepers": _valid_keepers(payload.get("keepers")) or [[payload["keeper"]["part"], payload["keeper"]["sign"],
                                                                    0]],
            "roster_seq": 0, "joined_at": now(), "invites": [],
            "access_ids": {}}
    if desc.get("service") not in SERVICES:
        raise SpaceProblem("This invite is for a kind of storage space this ENLENS does not know. Update ENLENS.",
                           "service")
    access = payload.get("access") or {}
    if desc.get("service") == "webdav":
        desc.update(drive_desc)
        access = drive_access
    try:
        names = seal.unb64(payload["keys"]["names"])
        epochs = {int(e): seal.unb64(k) for e, k in (payload["keys"].get("epochs") or {}).items()}
    except (KeyError, ValueError, TypeError) as e:
        raise SpaceProblem("This invite link is damaged: copy the whole link again.", "link") from e
    if not epochs:
        raise SpaceProblem("This invite link is damaged: copy the whole link again.", "link")
    ident = Identity.new()
    store = storage_for(desc, access)
    e = max(epochs)
    try:
        store.put(f"parts/{desc['part']}/m/key.json", _key_file(ident, payload, people.me(), e, epochs[e]))
    except StorageProblem as ex:
        raise SpaceProblem(f"ENLENS could not reach the team's storage space with this link: {ex}", ex.kind) from ex
    keychain.put(_secret_name(desc["id"], "me"), ident.dump())
    _put_keys(desc["id"], names, epochs)
    _put_secret(desc["id"], "access", access)
    if desc.get("service") == "webdav":
        from . import webdav

        webdav.remember(desc["endpoint"])
    who = (payload.get("from") or {}).get("name")
    _connect(ws, desc, f"Joined the team's storage space{f' from {who}' if who else ''}.")
    return status(ws)


def join_new_project(link: str, name: str | None = None, drive: dict | None = None) -> str:
    """*Join a team* under Projects: a new project for the invite (named as the inviter's, or `name`), joined. Returns
    the project's name. `drive`: as for `join`."""
    from .. import home

    payload = parse_link(link)
    _refuse_space_in_use(None, payload)   # (no project is made for a space another project here works in)
    if payload["space"].get("service") == "webdav":   # (no project is made before the drive is found)
        _drive_for_join(payload["space"], drive)
    n = home.unique_project_name(home.safe_name(name or payload["project"].get("name") or "") or "Team project")
    ws = home.create_project(n)
    try:
        join(ws, link, drive)
    except Exception:
        ws.close_all()
        import shutil

        shutil.rmtree(ws.root, ignore_errors=True)
        raise
    return n


def _bind_joins(ctx: _Ctx) -> bool:
    """The keeper's copy: each invite whose colleague has written their key file is bound to them (the roster names
    their keys; the project's keys are sealed to them). A key file without the invite's proof, or for a part bound
    already to someone else, is set aside. Returns whether the roster changed."""
    if ctx.desc["part"] not in (ctx.roster.get("members") or {}):
        return False  # (the list of members could not be read this round: nobody is let in from a list without them)
    changed = False
    roster = json.loads(json.dumps(ctx.roster))
    members = roster.setdefault("members", {})
    left = []
    for inv in ctx.desc.get("invites") or []:
        part = inv.get("part")
        name = f"parts/{part}/m/key.json"
        try:
            blob = ctx.store.get(name, max_size=_CAP["m"])
        except StorageProblem as e:
            if e.kind not in (NOT_FOUND, "too_large"):
                raise
            if e.kind == "too_large":
                ctx.set_aside(name, "", part, "join", "A key file for an invite was larger than ENLENS reads. It was "
                                                      "set aside; the invite still waits.")
            left.append(inv)
            continue
        sec = _get_secret(ctx.id, f"invite:{part}") or {}
        held = {m.get("person") for m in members.values() if isinstance(m, dict) and not m.get("removed")}
        why = "A key file for an invite did not hold that invite's proof. It was set aside; the invite still waits."
        try:
            # hunt phase 1.5: an invite whose secret is gone from the keychain lets nobody in: a proof made with an
            # empty key is one any member (who holds the project's key) can make
            join_key = seal.unb64(sec.get("join") or "") if isinstance(sec, dict) else b""
            if not join_key and keychain.get(_secret_name(ctx.id, "me")) is None:
                # (this copy's own keys, read at the round's start, are not there either: the keychain did not answer
                # just now, locked or unavailable; the invite is fine and is tried again)
                why = ("A key file came for an invite, but this computer's keychain did not answer just now (locked "
                       "or unavailable), so ENLENS could not check it. It is tried again at the next round.")
            elif not join_key:
                why = ("A key file came for an invite whose secret is no longer on this computer, so ENLENS cannot "
                       "tell who wrote it. It was set aside. Withdraw the invite and make a new one.")
            h, data = seal.open_unverified(blob, ctx.epochs)
            body = json.loads(data)
            if not isinstance(body, dict):
                raise ValueError("not a key file")
            person = str(body.get("person") or "")
            public = {"sign": body.get("sign"), "box": body.get("box")}
            ok = bool(join_key and people.ID_RE.fullmatch(person) and h.by == part and h.path == f"{person}/key.json"
                      and isinstance(public["sign"], str) and isinstance(public["box"], str)
                      and seal.check_join_proof(join_key, part, person, public, str(body.get("proof") or "")))
            if ok:
                seal.verify(blob, public["sign"])
            if ok and inv.get("for") and person != inv.get("for"):   # (hunt phase 1.5: made for the new owner only)
                ok = False
                why = ("A key file came for the invite made for the project's owner, from someone else. It was set "
                       "aside; the invite still waits for the owner.")
            if ok and person in held:   # someone in the team already: nobody joins under another's name
                ok = False
                why = ("A key file for an invite named a person who is in the team already. It was set aside; the "
                       "invite still waits.")
        except (SealProblem, ValueError, TypeError, AttributeError):
            ok = False
        if not ok:
            ctx.set_aside(name, "", part, "join", why)
            left.append(inv)
            continue
        members[part] = {"person": person, **public, "since": now(), "removed": None}
        if str(body.get("name") or "").strip():
            ctx.state.setdefault("names", {})[person] = str(body["name"]).strip()[:80]
        ctx.state["aside"].pop(name, None)
        changed = True
        _note(ctx.ws, "space-joined", f"{str(body.get('name') or 'A colleague')[:60]} joined the storage space.")
    if changed:
        _write_roster(ctx, roster, rekey=False)
        for inv in ctx.desc.get("invites") or []:
            if inv not in left:
                keychain.delete(_secret_name(ctx.id, f"invite:{inv.get('part')}"))
        ctx.desc["invites"] = left
        ctx.changed_desc = True
    return changed


def _seal_all_keys(ctx: _Ctx, roster: dict) -> bytes:
    sealed: dict[str, dict] = {}
    for e, k in sorted(ctx.epochs.items()):
        sealed[str(e)] = {p: seal.seal_key(m["box"], ctx.names + k, f"{ctx.id} epoch {e} part {p}")
                          for p, m in (roster.get("members") or {}).items() if not m.get("removed") and m.get("box")}
    return seal.signed_json(ctx.ident, {"space": ctx.id, "epochs": sealed}, ctx.desc["part"])


def _write_roster(ctx: _Ctx, roster: dict, rekey: bool) -> None:
    """The keeper writes the roster (and the keys sealed to each member), keys first: a member that reads the new
    roster finds its keys there already. `rekey`: a new project key (a new epoch) for those still in the team, kept
    here only once both files are written, so this copy never seals with a key its colleagues were not given."""
    if ctx.desc["part"] not in (roster.get("members") or {}):
        raise SpaceProblem("The list of the team's members could not be read just now; nothing was changed. Try again "
                           "after the next round.", "no_roster")
    epochs = dict(ctx.epochs)
    if rekey:
        e = max(epochs) + 1
        epochs[e] = seal.new_key()
        roster["epoch"] = e
    roster["seq"] = (_as_int(ctx.desc.get("roster_seq")) or 0) + 1
    roster["v"] = 1
    keep, ctx.epochs = ctx.epochs, epochs
    try:
        ctx.store.put("space/keys.json", _seal_all_keys(ctx, roster))
        ctx.store.put("space/roster.json", _signed_roster(ctx, roster))
    except BaseException:
        ctx.epochs = keep
        raise
    if rekey:
        _put_keys(ctx.id, ctx.names, ctx.epochs)
    ctx.desc["roster_seq"] = roster["seq"]
    ctx.changed_desc = True
    ctx.state["roster"] = roster


# ---------------------------------------------------------------------------------------------
# reading the space into the mirror
# ---------------------------------------------------------------------------------------------
def _space_file(ctx: _Ctx, name: str) -> bytes | None:
    """One of the space's own files (`space/…`), or None when it is not there, or too large: a file in the space never
    stops a round (only a space that cannot be reached does)."""
    try:
        return ctx.store.get(name, max_size=_CAP["space"])
    except StorageProblem as e:
        if e.kind == NOT_FOUND:
            ctx.missing.add(name)
            return None
        if e.kind == "too_large":
            ctx.problem("set_aside", f"A file of the storage space ({name.rsplit('/', 1)[-1]}) is larger than ENLENS "
                                     "reads. It was set aside.")
            return None
        raise


def _read_roster(ctx: _Ctx) -> None:
    data = _space_file(ctx, "space/roster.json")
    if data is None:
        return
    said = ("The list of the team's members in the storage space is not signed by the owner who keeps it, or is "
            "damaged. It was set aside; ENLENS goes on with the list it read last.")
    try:
        obj, by, sig = seal.read_signed_json(data)
        seq = _as_int(obj.get("seq"))
        if seq is None or obj.get("space") != ctx.id or not isinstance(obj.get("members"), dict):
            raise ValueError("not a roster")
        if seq < (_as_int(ctx.desc.get("roster_seq")) or 0):
            ctx.older_roster = True   # (put back: the keeper writes its own again, `_put_back_roster`)
            return  # (an older list: nothing new)
        if seq == (_as_int(ctx.desc.get("roster_seq")) or 0) and ctx.state.get("roster"):
            return
        chain = _roster_trusted(ctx.desc, obj, by, sig)
        if chain is None:
            ctx.problem("set_aside", said)
            return
        members = obj["members"]
        if not all(isinstance(m, dict) and isinstance(m.get("person"), str) for m in members.values()):
            raise ValueError("not a roster")
    except (SealProblem, ValueError, TypeError, AttributeError, KeyError):
        ctx.problem("set_aside", said)
        return
    ctx.desc["keepers"] = chain
    ctx.desc["keeper_part"], ctx.desc["keeper_sign"] = chain[-1][0], chain[-1][1]
    ctx.desc["keeper_n"] = max([_as_int(c.get("n")) or 0 for c in obj.get("keepers") or [] if isinstance(c, dict)] +
                               [_as_int(ctx.desc.get("keeper_n")) or 0])
    ctx.desc["roster_seq"] = seq
    ctx.changed_desc = True
    ctx.state["roster"] = obj


def _active(roster: dict) -> dict[str, dict]:
    """The members still in the team, each person once: a person id held by two parts (a forged join, which the keeper
    refuses, `_bind_joins`) counts for neither."""
    members = {p: m for p, m in (roster.get("members") or {}).items()
               if isinstance(m, dict) and not m.get("removed") and _PART.fullmatch(str(p))}
    held: dict[str, int] = {}
    for m in members.values():
        held[m.get("person")] = held.get(m.get("person"), 0) + 1
    return {p: m for p, m in members.items() if held[m.get("person")] == 1}


def _read_keys(ctx: _Ctx) -> None:
    data = _space_file(ctx, "space/keys.json")
    if data is None:
        return
    try:
        obj, by, sig = seal.read_signed_json(data)
        if obj.get("space") != ctx.id or by != ctx.desc["keeper_part"] or not seal.check_signed(obj, sig,
                                                                                                 ctx.desc["keeper_sign"]):
            return
        epochs = obj.get("epochs") or {}
        if not isinstance(epochs, dict):
            return
    except (SealProblem, ValueError, TypeError, AttributeError):
        return
    got = False
    for e, per in epochs.items():
        e = _as_int(e)
        sealed = per.get(ctx.desc["part"]) if isinstance(per, dict) else None
        if e is None or e in ctx.epochs or not isinstance(sealed, str):
            continue
        try:
            both = seal.open_key(ctx.ident, sealed, f"{ctx.id} epoch {e} part {ctx.desc['part']}")
        except SealProblem:
            continue
        if both[:32] == ctx.names:
            ctx.epochs[e] = both[32:]
            got = True
    if got:
        _put_keys(ctx.id, ctx.names, ctx.epochs)


def _mirror_put(path: Path, data: bytes) -> None:
    """A file of the copy of the space on this computer, written whole (`folder._put_bytes`: on Windows the replace
    waits a moment for a reader that holds the file open, such as the Team tab's status, hunt phase 1.5)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    folder._put_bytes(path, data)


def _logical(kind: str, pid: str, leaf: str) -> str | None:
    """Where a file of a part's kind goes in the mirror (relative to the team folder), from its name in the space;
    None for the hidden names of readings and files (their place is in their sealed header)."""
    if kind == "m" and leaf in _M_FILES:
        return f"{pid}/{leaf}"
    if kind == "b" and re.fullmatch(r"\d{6,}", leaf):
        return f"{pid}/bundles/{leaf}.zip"
    return None


def _expected_hidden(kind: str, pid: str, path: str, names: bytes, leaf: str) -> bool:
    sub = {"d": "docs", "f": "files"}[kind]
    rest = path[len(pid) + 1:] if path.startswith(pid + "/") else ""
    name = rest[len(sub) + 1:] if rest.startswith(sub + "/") else ""
    pat = folder._READING if kind == "d" else folder._FILE
    return bool(name) and "/" not in name and bool(pat.fullmatch(name)) and seal.hidden_name(names, path) == leaf


def _pull_part(ctx: _Ctx, part: str, m: dict, deep: bool) -> None:
    """One colleague's part into the mirror: their small files and bundles every round; their readings and files when
    something new came (a new head), or when `deep`."""
    pid = m["person"]
    remote = ctx.state["remote"]
    kinds = ["m", "b"]
    listed: dict[str, dict] = {}
    got_m = ctx.store.list(f"parts/{part}/m/")
    head = f"parts/{part}/m/head.json"
    new_head = head in got_m and (remote.get(head) or {}).get("etag") != got_m[head].etag
    if new_head or deep or not any(k.startswith(f"parts/{part}/d/") for k in remote):
        kinds += ["d", "f"]
    listed.update({k: {"etag": o.etag, "size": o.size} for k, o in got_m.items()})
    for k in kinds[1:]:
        listed.update({n: {"etag": o.etag, "size": o.size} for n, o in ctx.store.list(f"parts/{part}/{k}/").items()})
    # only names of exactly the shape ENLENS writes (parts/<part>/<kind>/<leaf>): a deeper name could stand for the
    # same file in the copy here, and its removal remove that file
    listed = {n: v for n, v in listed.items() if len(n.split("/")) == 4}
    # head.json first: what it says is there is there (the writer sends it last)
    order = sorted(listed, key=lambda n: (n != head, n))
    for name in order:
        info = listed[name]
        kind, leaf = name.split("/")[2], name.split("/")[-1]
        if kind == "m" and leaf not in _M_FILES:
            continue
        if (remote.get(name) or {}).get("etag") == info["etag"]:
            continue
        aside = ctx.state["aside"].get(name)
        if aside and aside.get("etag") == info["etag"] and "cut_at" not in aside:
            continue
        try:
            blob = ctx.store.get(name, max_size=_CAP[kind])
        except StorageProblem as e:
            if e.kind == NOT_FOUND:
                continue
            if e.kind == "too_large":
                ctx.set_aside(name, info["etag"], part, "too_large", "A colleague's file in the storage space is "
                                                                     "larger than ENLENS reads.")
                continue
            ctx.look_at_all(part)   # (what is left of this part is fetched next round, its readings and files too)
            raise
        try:
            want = _logical(kind, pid, leaf)
            if want is not None:
                data = seal.open_sealed(blob, path=want, by=part, sign_pub=m["sign"], keys=ctx.epochs)
            else:
                h = seal.verify(blob, m["sign"])
                if h.by != part or not _expected_hidden(kind, pid, h.path, ctx.names, leaf):
                    raise SealProblem("A file in the storage space says it belongs elsewhere.", "place")
                want = h.path
                data = seal.open_sealed(blob, path=want, by=part, sign_pub=m["sign"], keys=ctx.epochs, h=h)
        except SealProblem as e:
            if e.why == "key":  # sealed with a newer key this copy has not got yet: tried again next round
                continue
            # shorter than the storage lists it: a download cut without a word (the server announced no length). It is
            # fetched again next round, until it comes whole or ends at the same place twice (then it is that short)
            if len(blob) < info["size"] and (aside or {}).get("cut_at") != len(blob):
                ctx.set_aside(name, info["etag"], part, "cut", "A colleague's file did not come whole from the storage "
                                                               "space. ENLENS fetches it again on the next round.")
                ctx.state["aside"][name]["cut_at"] = len(blob)
                ctx.look_at_all(part)
                continue
            ctx.set_aside(name, info["etag"], part, e.why, str(e))
            continue
        if kind == "m" and _older(ctx, part, leaf, ctx.team / want, data):
            ctx.set_aside(name, info["etag"], part, "older", f"A colleague's {leaf} in the storage space is older "
                                                             "than the one this copy has: it was set aside.")
            continue
        if kind == "m":
            _taken(ctx, part, leaf, data)
        _mirror_put(ctx.team / want, data)
        remote[name] = {"etag": info["etag"], "logical": want}
        ctx.state["aside"].pop(name, None)
    # what went from the space goes from the mirror (a colleague started afresh, pruned bundles, took words out)
    looked = [f"parts/{part}/{k}/" for k in kinds]
    for name in [n for n in remote if any(n.startswith(p) for p in looked) and n not in listed]:
        logical = remote.pop(name).get("logical")
        if logical:
            try:
                (ctx.team / logical).unlink()
            except OSError:
                pass


def _older_head(have: Path, new: bytes) -> bool:
    """Whether a colleague's head.json put back in the space says less than the one this copy has, in the same epoch
    (an older file restored: a copy never goes back)."""
    old = folder._json(have)
    try:
        nh = json.loads(new)
    except ValueError:
        return False
    if not isinstance(old, dict) or not isinstance(nh, dict) or old.get("epoch") != nh.get("epoch"):
        return False
    a, b = _as_int(old.get("last")), _as_int(nh.get("last"))
    return a is not None and b is not None and b < a


def _json_dict(data: bytes) -> dict | None:
    try:
        v = json.loads(data)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def _taken_of(ctx: _Ctx, part: str) -> dict:
    """What this copy took last of a colleague's small files (`.space-state.json` "taken", per part): the time of their
    `person.json`, and the epoch, number and time of their `head.json`. Kept beside the mirror's own copy, which goes when the file goes from the space: a file removed and an
    older one put back in its place is still known as older."""
    taken = ctx.state.get("taken")
    if not isinstance(taken, dict):
        taken = ctx.state["taken"] = {}
    rec = taken.get(part)
    if not isinstance(rec, dict):
        rec = taken[part] = {}
    return rec


def _older(ctx: _Ctx, part: str, leaf: str, have: Path, data: bytes) -> bool:
    """Whether a colleague's small file read from the space is older than what this copy took before (an older copy
    put back by the storage, by a member who can write there, or by a drive's version history: each is signed by that
    colleague and sealed for that very place, so only its words can tell). A copy never goes back:
    - `head.json`: one of the same epoch with a lower number (`_older_head`, which also covers a copy of the state
      from before the record was kept), or one of another epoch that is not newer than the head taken (`_head_newer`:
      written earlier by the colleague's clock, or with a lower number). A start afresh is newer, and taken. No epoch
      is refused for good: a head is only ever weighed against the one taken, so an honest colleague's next heads
      (numbers that grow, a clock that goes on) always get through, at worst once their clock passes a head that
      was taken while it ran fast;
    - `person.json`: one written before the one taken (its "updated_at" and "n", from the colleague's own copy: their
      files are compared only with each other), so a switch they turned on is not turned off again by an old file.
    A file whose words cannot be read is not judged here (it reads as nothing, and the switch as last seen:
    `folder.keep_out_state`). `pair.json` carries its own number (selfsync.py `_statements`); `read.json` and
    `waiting.json` only hold a colleague back or say they wait, which an older copy cannot turn into harm."""
    new = _json_dict(data)
    if new is None:
        return False
    rec = _taken_of(ctx, part)
    if leaf == "head.json":
        if _older_head(have, data):
            return True
        mirror = folder._json(have) or {}
        held = dict(rec) if isinstance(rec.get("epoch"), str) else mirror   # (no record yet: the mirror's copy)
        if not isinstance(held.get("epoch"), str):
            return False   # (nothing taken of theirs yet)
        if not isinstance(held.get("at"), str) and mirror.get("epoch") == held["epoch"]:
            held["at"] = mirror.get("at")   # (a record from before "at" was kept)
        if new.get("epoch") == held["epoch"]:
            last, had = _as_int(new.get("last")), _as_int(held.get("last"))
            return last is not None and had is not None and last < had
        return not _head_newer(new, held)
    if leaf == "person.json":
        had = rec.get("person")
        if not (isinstance(had, list) and len(had) == 2 and isinstance(had[0], str)):
            had = _person_age(folder._json(have) or {})   # (no record yet: the mirror's copy, as taken before)
        at = _person_age(new)
        if new.get("n") is None and had is not None and (_as_int(had[1]) or 0) > 0:
            return True   # (a file with "n" was taken: they run a counting ENLENS, so one without it is from before)
        older = had is not None and (at is None or at < tuple(had))
        # hunt phase 1.5: a file without "n" comes from an ENLENS before it was counted, whose "updated_at" goes back
        # with its computer's clock: older by its time, it may still be the newest (while no counted file of theirs was
        # taken, above). One that turns the switch on is
        # taken (the stricter wins: an old one put back can only keep more documents out); one with the switch off
        # stays aside until a time after the newest taken (`_taken` keeps that time)
        return older and not (new.get("n") is None and new.get("keep_out") is True)
    return False


def _head_newer(new: dict, held: dict) -> bool:
    """Whether a colleague's head of another epoch than the one taken is the newer of the two: written later by their
    own clock ("at"), or, when the times are the same or not said, with a number at least as high (a copy's numbers
    are never reused across its starts afresh, folder.py `_start`). Their old head put back is older on both."""
    a, b = new.get("at"), held.get("at")
    if isinstance(a, str) and isinstance(b, str) and a != b:
        return a > b
    x, y = _as_int(new.get("last")), _as_int(held.get("last"))
    return x is None or y is None or x >= y


def _person_age(pj: dict) -> tuple[str, int] | None:
    """When a `person.json` was written, by its writer's own clock: ("updated_at", "n", the count of their writes, for
    two written within one second; 0 from a copy before it was counted)."""
    at = pj.get("updated_at")
    return (at, _as_int(pj.get("n")) or 0) if isinstance(at, str) else None


def _taken(ctx: _Ctx, part: str, leaf: str, data: bytes) -> None:
    """A colleague's small file taken into the mirror: noted as the newest of its kind (`_older`)."""
    new = _json_dict(data)
    if new is None:
        return
    rec = _taken_of(ctx, part)
    if leaf == "head.json" and isinstance(new.get("epoch"), str):
        rec.pop("gone", None)   # (kept by an earlier version: an epoch is never refused for good, `_older`)
        rec["epoch"], rec["last"] = new["epoch"], _as_int(new.get("last"))
        rec["at"] = new.get("at") if isinstance(new.get("at"), str) else None
    elif leaf == "person.json" and _person_age(new) is not None:
        had = rec.get("person")   # (never back: a file taken although older, `_older`, leaves the newest time)
        held = tuple(had) if isinstance(had, list) and len(had) == 2 and isinstance(had[0], str) else None
        rec["person"] = list(max(_person_age(new), held) if held is not None else _person_age(new))


def _pull(ctx: _Ctx, deep: bool = False) -> dict | None:
    """Everything new in the space into the mirror. Returns where the team moved to, when it did (`moved.json`)."""
    moved = _read_moved(ctx)
    if moved is not None:
        return moved
    _read_roster(ctx)
    _read_keys(ctx)
    _read_keeper_handover(ctx)
    if ctx.keeper:
        _bind_joins(ctx)
    ctx.team.mkdir(parents=True, exist_ok=True)
    _read_project_json(ctx)
    for part, m in sorted(_active(ctx.roster).items()):
        if part == ctx.desc["part"] or m.get("person") == ctx.me:
            continue
        if not (people.ID_RE.fullmatch(str(m.get("person") or "")) and isinstance(m.get("sign"), str)):
            continue
        _pull_part(ctx, part, m, deep)
    return None


def _read_project_json(ctx: _Ctx) -> None:
    """The folder's project.json, as the keeper of the space wrote it (the keeper now: one who handed the space over
    writes none any more); written here only when it changed."""
    data = _space_file(ctx, "space/project.json")
    m = (ctx.roster.get("members") or {}).get(ctx.desc["keeper_part"])
    if data is None or not isinstance(m, dict) or not isinstance(m.get("sign"), str):
        return
    try:
        plain = seal.open_sealed(data, path="project.json", by=ctx.desc["keeper_part"], sign_pub=m["sign"],
                                 keys=ctx.epochs)
    except SealProblem:
        return
    f = ctx.team / "project.json"
    try:
        same = f.read_bytes() == plain
    except OSError:
        same = False
    if not same:
        _mirror_put(f, plain)


# ---------------------------------------------------------------------------------------------
# sending this copy's part
# ---------------------------------------------------------------------------------------------
def _mine_files(mine: Path) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for f in _M_FILES:
        p = mine / f
        if p.is_file():
            out[f] = p
    for sub, pat in (("bundles", folder._BUNDLE), ("docs", folder._READING), ("files", folder._FILE)):
        try:
            for p in (mine / sub).iterdir():
                if p.is_file() and pat.fullmatch(p.name):
                    out[f"{sub}/{p.name}"] = p
        except OSError:
            continue
    return out


def _remote_name(ctx: _Ctx, rel: str) -> str:
    part = ctx.desc["part"]
    if rel in _M_FILES:
        return f"parts/{part}/m/{rel}"
    sub, leaf = rel.split("/", 1)
    if sub == "bundles":
        return f"parts/{part}/b/{leaf[:-4]}"
    return f"parts/{part}/{sub[0]}/{seal.hidden_name(ctx.names, f'{ctx.me}/{rel}')}"


def _push(ctx: _Ctx) -> int:
    """What this copy wrote in its part of the mirror, to the space: new and changed files sealed, files it removed
    removed, `head.json` last. Returns how many files were sent."""
    mine = ctx.team / ctx.me
    pushed = ctx.state["pushed"]
    files = _mine_files(mine)
    sent = 0

    def send(rel: str, p: Path) -> None:
        nonlocal sent
        try:
            st = p.stat()
        except OSError:
            return
        sig = [st.st_size, st.st_mtime_ns]
        if (pushed.get(rel) or {}).get("sig") == sig:
            return
        if st.st_size > seal.MAX_SEALED:   # (an original file too large to send: colleagues add it themselves)
            if (pushed.get(rel) or {}).get("too_large") != sig:
                ctx.problem("too_large", f"The file {rel.rsplit('/', 1)[-1]} is larger than ENLENS sends to the "
                                         f"storage space ({seal.MAX_SEALED // 1024 ** 2} MB); your colleagues add it "
                                         "themselves.")
            return
        name = _remote_name(ctx, rel)
        ctx.store.put(name, ctx.sealed(p.read_bytes(), f"{ctx.me}/{rel}"))
        pushed[rel] = {"sig": sig, "remote": name}
        sent += 1

    for rel, p in sorted(files.items()):
        if rel != "head.json":
            send(rel, p)
    if "head.json" in files:
        send("head.json", files["head.json"])
    # what this copy removed from its part goes last: a colleague reading meanwhile finds the new head and the new
    # bundles first (a copy that starts afresh removes its old bundles), never a head without its bundles
    for rel in [r for r in pushed if r not in files]:
        ctx.store.delete(pushed[rel]["remote"])
        pushed.pop(rel)
    if ctx.keeper and (ctx.team / "project.json").is_file():
        import hashlib

        data = (ctx.team / "project.json").read_bytes()
        sig = [hashlib.sha256(data).hexdigest(), ctx.desc["part"]]   # (by its words: reading it back changes nothing)
        if ctx.state.get("project_sent") != sig:
            ctx.store.put("space/project.json", ctx.sealed(data, "project.json"))
            ctx.state["project_sent"] = sig
    return sent


# ---------------------------------------------------------------------------------------------
# the keeper's role follows the owner's (roadmap L2)
# ---------------------------------------------------------------------------------------------
def _owner_part(ctx: _Ctx) -> str | None:
    from .. import ownership

    try:
        owner = ownership.owner(ctx.ws._conn())
    except Exception:  # noqa: BLE001
        return None
    if not owner:
        return None
    return next((part for part, m in _active(ctx.roster).items() if m.get("person") == owner), None)


def _hand_over_if_owner_changed(ctx: _Ctx) -> None:
    """The keeper's copy hands the space's keys to the project's new owner (when the owner is a member of the space):
    sealed to them in `space/keeper.json`, and a roster signed by this keeper naming them. This copy then forgets the
    keys that make invites and remove colleagues; it keeps its own storage key, to go on writing its part. (The
    storage account itself stays whoever's it is: for a hand-over in full, the new owner moves the team to a storage
    space of their own.)"""
    if not ctx.keeper or ctx.desc["part"] not in (ctx.roster.get("members") or {}):
        return
    to = _owner_part(ctx)
    if to is None or to == ctx.desc["part"]:
        return
    m = ctx.roster["members"][to]
    if not isinstance(m.get("box"), str) or not isinstance(m.get("sign"), str):
        return
    invites = ctx.desc.get("invites") or []
    # (a drive: the access is this person's own account and app password, never handed on; the new keeper uses theirs)
    secret = {"keeper": _get_secret(ctx.id, "keeper"),
              "access": {} if ctx.desc.get("service") == "webdav" else ctx.access,
              "access_ids": ctx.desc.get("access_ids") or {}, "invites": invites,
              "drive_users": ctx.desc.get("drive_users") or {},
              "invite_secrets": {i["part"]: _get_secret(ctx.id, f"invite:{i['part']}") for i in invites}}
    n = (_as_int(ctx.desc.get("keeper_n")) or 0) + 1
    seq = (_as_int(ctx.desc.get("roster_seq")) or 0) + 1   # the roster `_write_roster` writes next
    sealed = seal.seal_key(m["box"], json.dumps(secret).encode("utf-8"), f"{ctx.id} keeper {n} part {to}")
    ctx.store.put("space/keeper.json", seal.signed_json(ctx.ident, {"space": ctx.id, "n": n, "to": to,
                                                                    "sealed": sealed}, ctx.desc["part"]))
    roster = json.loads(json.dumps(ctx.roster))
    roster.setdefault("keepers", []).append(_keeper_cert(ctx.ident, ctx.id, n, to, m["sign"], ctx.desc["part"], seq))
    _write_roster(ctx, roster, rekey=False)
    ctx.desc.update(keeper_part=to, keeper_sign=m["sign"], keeper_n=n, invites=[], access_ids={}, drive_users={},
                    keepers=_history(ctx.desc) + [[to, m["sign"], seq]])
    ctx.changed_desc = True
    keychain.delete(_secret_name(ctx.id, "keeper"))
    for i in invites:
        keychain.delete(_secret_name(ctx.id, f"invite:{i['part']}"))
    _note(ctx.ws, "space-handed-over", "Handed the keys of the storage space to the project's new owner.")


def _read_keeper_handover(ctx: _Ctx) -> None:
    """This copy was made the keeper (the roster says so): it takes the keys sealed to it."""
    n_now = _as_int(ctx.desc.get("keeper_n")) or 0
    if not ctx.keeper or n_now == 0 or (_as_int(ctx.state.get("keeper_taken")) or 0) >= n_now:
        return  # (the first keeper, or the keys taken already)
    data = _space_file(ctx, "space/keeper.json")
    if data is None:
        return
    try:
        obj, by, sig = seal.read_signed_json(data)
        n = _as_int(obj.get("n"))
        cert = next((c for c in ctx.roster.get("keepers") or [] if isinstance(c, dict) and _as_int(c.get("n")) == n),
                    None)
        if n is None or cert is None or obj.get("to") != ctx.desc["part"] or by != cert.get("by"):
            return
        by_m = (ctx.roster.get("members") or {}).get(by) or {}
        if not seal.check_signed(obj, sig, by_m.get("sign") or ""):
            return
        secret = json.loads(seal.open_key(ctx.ident, obj["sealed"], f"{ctx.id} keeper {n} part {ctx.desc['part']}"))
        if not isinstance(secret, dict):
            return
    except (SealProblem, ValueError, KeyError, TypeError, AttributeError):
        return
    if secret.get("keeper") is not None:
        _put_secret(ctx.id, "keeper", secret["keeper"])
    if isinstance(secret.get("access"), dict) and secret["access"]:   # the keeper's key reaches the whole space
        _put_secret(ctx.id, "access", secret["access"])
        ctx.access = secret["access"]
        ctx.store = storage_for(ctx.desc, ctx.access)
    ctx.desc["access_ids"] = secret.get("access_ids") if isinstance(secret.get("access_ids"), dict) else {}
    if isinstance(secret.get("drive_users"), dict):   # (a drive: the user names, so a later move shares by itself)
        ctx.desc["drive_users"] = {p: str(u)[:200] for p, u in secret["drive_users"].items()
                                   if _PART.fullmatch(str(p)) and isinstance(u, str) and u.strip()}
    # hunt phase 1.5: each list of a shape this version does not write is taken as empty: iterated unchecked, it stopped
    # the round's pull at this step every round, and the new owner never became the keeper
    invites, secrets = secret.get("invites"), secret.get("invite_secrets")
    ctx.desc["invites"] = [i for i in (invites if isinstance(invites, list) else []) if isinstance(i, dict) and
                           _PART.fullmatch(str(i.get("part")))]
    for part, sec in (secrets if isinstance(secrets, dict) else {}).items():
        if isinstance(sec, dict) and sec and _PART.fullmatch(str(part)):   # ({"join": …}, as `invite` keeps it)
            _put_secret(ctx.id, f"invite:{part}", sec)
    ctx.state["keeper_taken"] = n
    ctx.changed_desc = True
    _note(ctx.ws, "space-keeper", "This copy now keeps the keys of the storage space, as the project's owner.")


# ---------------------------------------------------------------------------------------------
# removing a colleague, moving the team
# ---------------------------------------------------------------------------------------------
def _remove_member_unlocked(ws: Workspace, part: str) -> dict:
    """The keeper removes a colleague from the storage space: their storage keys are deleted (they can no longer read
    or write it), and the project's key is replaced for those who stay. What the colleague already has stays with
    them, and what they shared stays in the project. Returns `status`."""
    desc = configured(ws)
    if desc is None:
        raise SpaceProblem("Set up a storage space for this project first.", "no_space")
    ctx = _Ctx(ws, desc)
    if not ctx.keeper:
        raise SpaceProblem("Only the owner's copy can remove a colleague from the storage space.", "not_keeper")
    _owner_only(ws, "removes a colleague")   # (hunt phase 1.5)
    try:
        _read_roster(ctx)
        roster = json.loads(json.dumps(ctx.roster))
        m = (roster.get("members") or {}).get(part)
        if m is None or m.get("removed") or part == ctx.desc["part"]:
            raise SpaceProblem("There is no such colleague in the storage space.", "no_member")
        others = {p for p in _active(roster) if p != part} | {i.get("part") for i in ctx.desc.get("invites") or []}
        left: list[dict] = []
        left_to_do = _drop_access(ctx.desc, _get_secret(ctx.id, "keeper"),
                                  (ctx.desc.get("access_ids") or {}).get(part) or [], part, others, left)
        m["removed"] = now()
        _write_roster(ctx, roster, rekey=True)
        ctx.desc["access_ids"] = {k: v for k, v in (ctx.desc.get("access_ids") or {}).items() if k != part}
        ctx.desc["drive_users"] = {k: v for k, v in (ctx.desc.get("drive_users") or {}).items() if k != part}
        ctx.changed_desc = True
    except StorageProblem as e:
        raise SpaceProblem(f"ENLENS could not reach the storage space: {e}", e.kind) from e
    finally:
        ctx.save()
    name = _member_name(ws, m.get("person"))
    words = [w.replace("with them", f"with {name}") for w in left_to_do or []]
    if left:   # (kept on the Team tab until it is done: `dismiss`, or a round sees the share gone)
        for t in left:
            t["text"] = t["text"].replace("with them", f"with {name}")
        _save(ws, {**configured(ws), "left_to_do": _with_left(configured(ws), left, name)})
    _note(ws, "space-removed", f"Removed {name} from the storage space; the project's key was replaced."
          + (f" Left to do: {left[0]['text']}" if left else ""))
    out = status(ws)
    out["warnings"] = words
    return out


def _move_unlocked(ws: Workspace, start: Callable[[Workspace, Identity], dict]) -> dict:
    """*Move to another storage space*: the keeper sets up a new space (`start(ws, ident)`, e.g. `lambda w, i:
    setup_b2(w, …, ident=i)`, with this copy's own keys), every member of the old one gets a part and keys there, and
    the old space says where the team went (sealed to each member: their copies follow by themselves at their next
    round). Nothing changes when any of it fails before the old space is told: the project stays with the old space,
    and the keys made in the new one are deleted. When the old space cannot be reached any more, the owner sends the
    colleagues new invites.

    To a drive (WebDAV): colleagues who already work in a drive at the same address follow with their own account, once
    the new folder is shared with them (ENLENS shares it with the user names it was given at their invites; otherwise
    the owner does, in the drive's website). Colleagues coming from elsewhere have no account ENLENS knows of there:
    their copies stop using the old space and ask them for a new invite. Returns `status` with "moved": {"told": n,
    "not_told": [names], "invite_again": [names], "share_by_hand": [names]}."""
    old = configured(ws)
    if old is None:
        raise SpaceProblem("Set up a storage space for this project first.", "no_space")
    octx = _Ctx(ws, old)
    if not octx.keeper:
        raise SpaceProblem("Only the owner's copy can move the team to another storage space.", "not_keeper")
    _owner_only(ws, "moves the team to another storage space")   # (hunt phase 1.5)
    try:
        _read_roster(octx)
    except StorageProblem:
        pass
    members = {p: m for p, m in _active(octx.roster).items() if p != octx.desc["part"]
               and isinstance(m.get("box"), str) and isinstance(m.get("sign"), str)}
    got = start(ws, octx.ident)   # (connects the project to the new space)
    new = configured(ws)
    if new is None or new["id"] == old["id"]:
        # (the set-up needs an answer first, e.g. which Cloudflare account: nothing was set up, nothing moves)
        if isinstance(got, dict) and got.get("accounts"):
            return {**(status(ws) or {}), "accounts": got["accounts"]}
        raise SpaceProblem("The new storage space was not set up, so nothing was moved.", "bad_answer")
    keeper = _get_secret(new["id"], "keeper")
    made: list[list[str]] = []
    to_drive = new.get("service") == "webdav"
    follows = not to_drive or (old.get("service") == "webdav" and old.get("host") == new.get("host"))
    again: list[str] = []
    by_hand: list[str] = []
    try:
        nctx = _Ctx(ws, new)
        _read_roster(nctx)   # (the list the set-up wrote: this copy alone)
        roster = json.loads(json.dumps(nctx.roster))
        if nctx.desc["part"] not in (roster.get("members") or {}):
            raise SpaceProblem("The new storage space could not be read back. Nothing was moved.", "bad_answer")
        sealed: dict[str, str] = {}
        for p, m in members.items():
            if not follows:   # (no account at the new drive this copy knows of: they join it from a new invite)
                sealed[p] = seal.seal_key(m["box"], seal.canonical({"invite_again": True, "where": describe(new)}),
                                          f"{old['id']} moved part {p}")
                again.append(_member_name(ws, m.get("person")))
                continue
            part = _new_part()
            access, ids = _member_access(new, keeper, part)
            if to_drive:
                user = (old.get("drive_users") or {}).get(p)
                share_id, note = _drive_share(new, _get_secret(new["id"], "access") or {}, user or "")
                ids = [f"share:{share_id}"] if share_id else []
                if user:
                    nctx.desc.setdefault("drive_users", {})[part] = user
                if note:
                    by_hand.append(_member_name(ws, m.get("person")))
            made.append(ids)
            nctx.desc.setdefault("access_ids", {})[part] = ids
            roster["members"][part] = {"person": m["person"], "sign": m["sign"], "box": m["box"], "since": now(),
                                       "removed": None}
            payload = {"part": part, "access": access, "space": _public_desc(new),
                       "keeper": {"part": new["part"], "sign": nctx.desc["keeper_sign"], "n": 0},
                       "keepers": _history(nctx.desc),
                       "keys": {"names": seal.b64(nctx.names),
                                "epochs": {str(e): seal.b64(k) for e, k in nctx.epochs.items()}}}
            sealed[p] = seal.seal_key(m["box"], seal.canonical(payload), f"{old['id']} moved part {p}")
        if len(roster["members"]) > 1:
            _write_roster(nctx, roster, rekey=False)
        # the folder's project.json goes along as it is (the same folder_id: no copy starts over), in the new space
        # before anyone is told: a colleague who follows before this copy's next round finds it there, and this copy,
        # with a colleague's part in its new mirror already, does not wait for it for ever (`folder._open_team`)
        pj = octx.team / "project.json"
        if pj.is_file():
            data = pj.read_bytes()
            _mirror_put(nctx.team / "project.json", data)
            nctx.store.put("space/project.json", nctx.sealed(data, "project.json"))
            nctx.state["project_sent"] = [hashlib.sha256(data).hexdigest(), nctx.desc["part"]]
        nctx.save()
    except BaseException:
        for ids in made:
            try:
                _drop_access(new, keeper, ids)
            except Exception:  # noqa: BLE001 - best effort: the new space is left as it is
                pass
        _save(ws, old)                       # back to the old space, whose keys are all still here
        _forget_secrets(new["id"], ws=ws)
        raise
    told, not_told = 0, []
    try:
        octx.store.put("space/moved.json", seal.signed_json(octx.ident, {"space": old["id"], "to": new["id"],
                                                                         "sealed": sealed}, old["part"]))
        told = len(sealed)
    except StorageProblem:
        not_told = [_member_name(ws, m.get("person")) for m in members.values()]
    _note(ws, "space-moved", f"Moved the team to another storage space ({describe(new)}).")
    out = status(ws)
    out["moved"] = {"told": told, "not_told": not_told, "invite_again": again if told else [],
                    "share_by_hand": by_hand}
    return out


def _read_moved(ctx: _Ctx) -> dict | None:
    """The team moved (`move`): this copy's new part and keys, sealed to it in the old space, signed by its keeper.
    The copy then uses the new space; what it shares is written there once more."""
    data = _space_file(ctx, "space/moved.json")
    if data is None:
        return None
    try:
        obj, by, sig = seal.read_signed_json(data)
        if obj.get("space") != ctx.id or by != ctx.desc["keeper_part"] or not seal.check_signed(
                obj, sig, ctx.desc["keeper_sign"]):
            return None
        mine = (obj.get("sealed") or {}).get(ctx.desc["part"])
        if not isinstance(mine, str):
            return None
        payload = json.loads(seal.open_key(ctx.ident, mine, f"{ctx.id} moved part {ctx.desc['part']}"))
        if isinstance(payload, dict) and payload.get("invite_again") is True:
            return _moved_away(ctx, str(payload.get("where") or "another storage space")[:200])
        sp = payload["space"]
        if not (isinstance(sp, dict) and _SPACE.fullmatch(str(sp.get("id"))) and _PART.fullmatch(str(payload["part"]))
                and sp.get("service") in SERVICES):
            return None
        new = {**{k: v for k, v in sp.items() if v is not None}, "part": payload["part"],
               "keeper_part": payload["keeper"]["part"], "keeper_sign": payload["keeper"]["sign"], "keeper_n": 0,
               "keepers": _valid_keepers(payload.get("keepers")) or [[payload["keeper"]["part"],
                                                                      payload["keeper"]["sign"], 0]],
               "roster_seq": 0, "joined_at": now(), "invites": [], "access_ids": {}}
        names = seal.unb64(payload["keys"]["names"])
        epochs = {int(e): seal.unb64(k) for e, k in payload["keys"]["epochs"].items()}
    except (SealProblem, ValueError, KeyError, TypeError, AttributeError):
        return None
    access = payload.get("access") or {}
    if new.get("service") == "webdav":   # (this person's own account at the drive; the new folder shared with them)
        # waiting for the new folder to be shared: its own name each round, the whole drive every half hour at most
        last = ctx.state.get("follow_search_at")
        full = not isinstance(last, (int, float)) or not 0 <= time.time() - last < FOLLOW_SEARCH_EVERY
        if full:
            ctx.state["follow_search_at"] = time.time()
        try:
            drive_desc, access = _drive_for_join(sp, {**(ctx.access or {}), "address": ctx.desc.get("endpoint"),
                                                      "confirmed": True}, full=full)
        except SpaceProblem as e:
            if e.kind == "denied":
                ctx.state["refused"] = {"at": now(), "user": (ctx.access or {}).get("user")}
            ctx.problem("moved", f"The team moved to a folder in the drive at {sp.get('host')} (“{sp.get('folder')}”), "
                                 f"and your copy follows once it can open it: {e} Until then it works with the old "
                                 "storage space.")
            return None
        new.update(drive_desc)
    keychain.put(_secret_name(new["id"], "me"), ctx.ident.dump())
    _put_keys(new["id"], names, epochs)
    _put_secret(new["id"], "access", access)
    _connect(ctx.ws, new, f"The team moved to another storage space ({describe(new)}); this copy followed.")
    ctx.changed_desc = False   # (the old description is not written back)
    return new


def _moved_away(ctx: _Ctx, where: str) -> dict:
    """The team moved where this copy cannot follow by itself (a drive it has no account for): it stops using the old
    space, and the Team tab asks its person to join the new one from a new invite."""
    _forget_secrets(ctx.id, [i.get("part") for i in ctx.desc.get("invites") or []], ctx.ws)
    folder._set_config(ctx.ws, **{CONFIG: None})
    ctx.changed_desc = False
    _note(ctx.ws, "space-moved-away", f"The team moved to {where}. Ask the owner for a new invite link to follow.")
    return {"invite_again": True, "where": where}


def _valid_keepers(v: Any) -> list[list] | None:
    """A keepers' history from an invite or a move: [[part, public key, roster number]], or None."""
    if not isinstance(v, list) or not v:
        return None
    out = []
    for x in v:
        if not (isinstance(x, list) and len(x) == 3 and _PART.fullmatch(str(x[0])) and isinstance(x[1], str)
                and _as_int(x[2]) is not None):
            return None
        out.append([x[0], x[1], _as_int(x[2])])
    return out


def _leave_unlocked(ws: Workspace) -> dict:
    """Stop using the storage space on this computer: nothing in the space is removed (it is the team's), what came in
    stays, and this copy's keys for it are forgotten. Returns `status`."""
    desc = configured(ws)
    if desc is None:
        return status(ws)
    _forget_secrets(desc["id"], [i.get("part") for i in desc.get("invites") or []], ws)
    folder._set_config(ws, **{CONFIG: None})
    from . import selfsync

    selfsync.forget(ws)   # (no pair of one person's accounts holds outside a storage space)
    _note(ws, "space-left", f"Stopped working together through the storage space ({describe(desc)}).")
    return status(ws)


# ---------------------------------------------------------------------------------------------
# one round, and what the Team tab shows
# ---------------------------------------------------------------------------------------------
def _sync_now_unlocked(ws: Workspace, progress: Progress | None = None, should_stop: Callable[[], bool] | None = None,
             deep: bool = False) -> dict:
    """One round through the storage space: bring its news into the mirror, the shared folder's round on the mirror,
    then send this copy's part. Returns the folder round's report (`folder.sync_now`) with "space": `describe`. A
    space that cannot be reached is a problem of kind "unreachable" (the poller waits longer before the next try)."""
    desc = configured(ws)
    out: dict[str, Any] = {"at": now(), "folder": None, "space": describe(desc) if desc else None, "wrote": None,
                           "read": [], "files": 0, "problems": [], "stopped": False}
    say = progress or (lambda *_a: None)
    try:
        ctx = _Ctx(ws, desc)
    except SpaceProblem as e:
        out["problems"].append({"kind": e.kind, "person": None, "message": str(e), "seq": None})
        return out
    refused = ctx.state.get("refused")
    if isinstance(refused, dict):   # (nothing is asked of the drive, and nothing written, until a new app password)
        out["problems"].append({"kind": "denied", "person": None, "seq": None, "message": _refused_words(refused)})
        return out
    mixed = _mixed_up_here(ctx)
    if mixed:   # (nothing read, nothing sent: the copy of the space here and its state are shared with that project)
        out["problems"].append({"kind": "other_project_here", "person": None, "seq": None, "message": mixed})
        return out

    def storage_problem(e: StorageProblem, doing: str) -> None:
        kind = "unreachable" if e.kind in ("unreachable", "maintenance") else e.kind
        message = f"ENLENS could not {doing} the storage space: {e}"
        if getattr(e, "why", None) == PASSWORD_REFUSED and ctx.desc.get("service") == "webdav":
            ctx.state["refused"] = {"at": now(), "user": ctx.access.get("user")}
            message = _refused_words(ctx.state["refused"])
        elif getattr(e, "why", None) == FOLDER_GONE and ctx.desc.get("service") == "webdav":
            message = _folder_gone(ctx)
        out["problems"].append({"kind": kind, "person": None, "seq": None, "message": message})

    try:
        say("space", "Looking in the storage space", {})
        moved = _pull(ctx, deep)
    except StorageProblem as e:
        storage_problem(e, "read")
        ctx.save()
        return out
    except (ValueError, TypeError, AttributeError, KeyError) as e:   # (a file of a shape no check foresaw: the copy
        import traceback                                             # here stays as it was; the round goes on)

        traceback.print_exc()
        ctx.problem("set_aside", f"Something in the storage space could not be read ({type(e).__name__}); it was "
                                 "left aside. Your work and your colleagues' is safe.")
        moved = None
    except OSError as e:   # hunt phase 1.5: this computer's copy of the space (on Windows, a file another program
        # holds open past `folder._replace`'s wait; a full disk): what was not written is fetched again next round
        ctx.problem("busy", f"ENLENS could not write its copy of the storage space on this computer "
                            f"({e.strerror or e}): another program may have held one of its files open. Nothing was "
                            "lost; ENLENS tries again on the next round.")
        moved = None
    if moved is not None and moved.get("invite_again"):
        out["moved_away"] = moved["where"]
        out["problems"].append({"kind": "moved_away", "person": None, "seq": None,
                                "message": f"The team moved to {moved['where']}, where your copy cannot follow by "
                                           "itself. Ask the owner for a new invite link, then choose Join with an "
                                           "invite link on the Team page. Your work stays in this project."})
        return out
    if moved is not None:
        out["moved"] = describe(moved)
        return out
    _self_sync(ctx, "note")   # the pairs of one person's two accounts, before anything is merged (selfsync.py)
    ctx.save()
    res = folder._sync_now(ws, progress, should_stop)
    for k in ("wrote", "read", "files", "stopped", "moves_due"):
        if k in res:
            out[k] = res[k]
    out["problems"] += res.get("problems") or []
    try:
        if not any(x.get("person") is None and x.get("kind") != "set_aside" for x in out["problems"]):
            say("space", "Sending your shared work to the storage space", {})
            back = _walk(ctx)
            if ctx.keeper and ctx.missing & {"space/project.json"} and ctx.state.get("project_sent"):
                ctx.state.pop("project_sent", None)   # (written again by `_push`)
                back.append("space/project.json")
            out["private"] = _self_sync(ctx, "exchange")
            out["sent"] = _push(ctx)
            back += _put_back_roster(ctx)
            if back:
                _restored(ctx, back)
            _hand_over_if_owner_changed(ctx)
            _clean_temporaries(ctx)
            _check_left_to_do(ctx)
    except StorageProblem as e:
        storage_problem(e, "write to")
    finally:
        ctx.save()
    out["problems"] += [p for p in ctx.problems if p not in out["problems"]]
    return out


def _self_sync(ctx: _Ctx, step: str) -> dict | None:
    """One person's private work between their two accounts (selfsync.py): "note" (the pairs this copy verified) or
    "exchange" (take in, send, the statement). A fault there never stops the round's shared work; a storage that
    cannot be reached does (as in `_push`)."""
    from . import selfsync

    try:
        if step == "note":
            selfsync.note_pairs(ctx)
            return None
        return selfsync.exchange(ctx)
    except StorageProblem:
        raise
    except Exception as e:  # noqa: BLE001
        import traceback

        traceback.print_exc()
        ctx.problem("self_sync", f"Your private work could not be exchanged with your other account this round "
                                 f"({type(e).__name__}: {str(e)[:200]}). It is tried again at the next round.")
        return None


def _clean_temporaries(ctx: _Ctx) -> None:
    """The keeper's round on a drive removes what writes cut off halfway left behind (hidden `.enlens-…` files older
    than a day): the whole space is looked through once a day (with `_walk`'s listing when it made one this round), a
    handful of files removed per round, best effort."""
    from .storage import WebDAVStorage

    if not ctx.keeper or not isinstance(ctx.store, WebDAVStorage):
        return
    last = ctx.state.get("temporaries_at")
    if isinstance(last, (int, float)) and 0 <= time.time() - last < 86400:
        return
    try:
        if not ctx.walked:
            ctx.store.list("")
        if ctx.store.clean_temporaries(86400, 5) < 5:   # (more left: the next round goes on)
            ctx.state["temporaries_at"] = time.time()
    except StorageProblem:
        pass


# ---------------------------------------------------------------------------------------------
# files that went from the space by other hands (14 November 2026, the WebDAV audit, DAV-2): a drive shows the folder
# in each member's files, in its website and in a desktop sync program, where deleting is one click
# ---------------------------------------------------------------------------------------------
def _walk(ctx: _Ctx) -> list[str]:
    """Once a day (`WALK_EVERY`), list what this copy wrote in the space (the keeper on a drive: the whole space, the
    listing the clean-up of temporary files uses too; anyone else: their own part), and forget having sent what is
    not there any more, so `_push` writes it again. Returns the names that were missing. Every kind of space."""
    last = ctx.state.get("walked_at")
    if isinstance(last, (int, float)) and 0 <= time.time() - last < WALK_EVERY:
        return []
    from .storage import WebDAVStorage

    whole = ctx.keeper and isinstance(ctx.store, WebDAVStorage)
    try:
        there = ctx.store.list("" if whole else f"parts/{ctx.desc['part']}/")
    except StorageProblem:
        return []   # (the round says what is wrong elsewhere; looked at again next round)
    ctx.walked, ctx.state["walked_at"] = True, time.time()
    pushed = ctx.state["pushed"]
    gone = [rel for rel, v in pushed.items() if isinstance(v, dict) and v.get("remote") not in there]
    for rel in gone:
        pushed.pop(rel, None)
    return [f"parts/{ctx.desc['part']}/{rel}" for rel in gone]


def _put_back_roster(ctx: _Ctx) -> list[str]:
    """The keeper writes the list of members and the keys again when this round did not find them (with a new number,
    so every copy takes it); nobody can join without them. No request when they are there: the round reads them
    anyway. An older list put back in place of the newest (hunt phase 1.5: a removed colleague still in it) is written
    over the same way: copies that read the newer one ignore it, but a colleague who joins now would take it."""
    gone = sorted(ctx.missing & {"space/roster.json", "space/keys.json"})
    if not (gone or ctx.older_roster) or not ctx.keeper or ctx.desc["part"] not in (ctx.roster.get("members") or {}):
        return []
    _write_roster(ctx, json.loads(json.dumps(ctx.roster)), rekey=False)
    if ctx.older_roster and not gone:
        _note(ctx.ws, "space-restored", "An older list of the team's members was found in the storage space; this "
                                        "copy wrote the newest again.")
    return gone


def _restored(ctx: _Ctx, names: list[str]) -> None:
    had = ctx.state.get("restored") if isinstance(ctx.state.get("restored"), dict) else {}
    n = len(names) + (_as_int(had.get("files")) or 0)
    ctx.state["restored"] = {"at": now(), "files": n}
    was = "was" if len(names) == 1 else "were"
    _note(ctx.ws, "space-restored", f"{_files(len(names))} ENLENS had written {was} missing from the storage space and "
                                    f"{was} written again.")


def _files(n: int) -> str:
    return f"{n} file" + ("" if n == 1 else "s")


def _restored_words(desc: dict, restored: dict) -> str:
    n = _as_int(restored.get("files")) or 0
    where = ("in the drive's website or by a sync program on someone's computer" if desc.get("service") == "webdav"
             else "at the storage service")
    return (f"{_files(n)} ENLENS had written {'was' if n == 1 else 'were'} missing from the storage space and "
            f"{'was' if n == 1 else 'were'} written again. Someone may have deleted {'it' if n == 1 else 'them'} "
            f"{where}. Change nothing in the team's folder by hand: ENLENS keeps it.")


# ---------------------------------------------------------------------------------------------
# a drive that refused the app password (DAV-3), a folder moved or renamed (DAV-7), a share left to stop (DAV-1)
# ---------------------------------------------------------------------------------------------
def _refused_words(refused: dict) -> str:
    return ("The drive refused your user name and app password (the app password may have been removed or have "
            "expired). ENLENS asks the drive nothing more until you enter a new app password on the Team tab, so the "
            "drive does not start to slow down or block sign-ins from this computer's address.")


def _folder_gone(ctx: _Ctx) -> str:
    """The shared folder is not where this copy has it: look for it again by what it holds (the team's list of
    members), at most every half hour; the words for the round."""
    from . import webdav

    name = ctx.desc.get("folder")
    mine, _holder = _folder_holder(ctx.desc, ctx.access)
    last = ctx.state.get("folder_search_at")
    if not isinstance(last, (int, float)) or not 0 <= time.time() - last < FOLLOW_SEARCH_EVERY:
        ctx.state["folder_search_at"] = time.time()
        try:
            found, _top = webdav.find_shared(ctx.desc["endpoint"], ctx.access.get("user") or "",
                                             ctx.access.get("password") or "", name or "", ctx.id)
        except webdav.WebDAVProblem:
            found = None
        if found and found != name:
            ctx.desc["folder"] = found
            ctx.changed_desc = True
            _note(ctx.ws, "space-folder-found", f"Found the team's folder again in the drive as “{found}” (it was "
                                                f"“{name}”).")
            return (f"The team's folder was not at “{name}” any more; ENLENS found it again as “{found}” and uses it "
                    "from the next round.")
    if mine:
        return (f"The folder “{name}” is not in your drive under that name any more. If you renamed or moved it, put it "
                "back at the top of your drive, under any name: ENLENS looks for it every half hour and finds it again "
                "by what it holds. Do not make a new one: it holds the team's work.")
    return (f"The shared folder “{name}” is not in your drive any more, or no longer shared with you. If you renamed "
            "or moved it, put it back at the top of your drive (or in your folder for shares): ENLENS looks for it "
            "every half hour and finds it again by itself. Otherwise ask the owner to share it with you again.")


def _check_left_to_do(ctx: _Ctx) -> None:
    """The keeper's round, at most once an hour while a share is left to stop that ENLENS can see (in this person's
    drive, the account known): stops it when it is still there, and takes the note off the Team tab when it is gone.
    Nothing is asked of the drive when nothing is left to do."""
    from . import webdav

    todo = [t for t in ctx.desc.get("left_to_do") or [] if isinstance(t, dict)]
    if not ctx.keeper or ctx.desc.get("service") != "webdav" or not any(t.get("check") for t in todo):
        return
    last = ctx.state.get("left_checked_at")
    if isinstance(last, (int, float)) and 0 <= time.time() - last < LEFT_CHECK_EVERY:
        return
    ctx.state["left_checked_at"] = time.time()
    if not _folder_holder(ctx.desc, ctx.access)[0]:
        return
    staying = set(_active(ctx.roster)) | {i.get("part") for i in ctx.desc.get("invites") or []}
    user, password = ctx.access.get("user") or "", ctx.access.get("password") or ""
    keep, done = [], []
    for t in todo:
        if not t.get("check"):
            keep.append(t)
            continue
        who, shares = str(t.get("user") or ""), [str(x) for x in t.get("share_ids") or []]
        if _shared_on(ctx.desc, who, shares, staying - {t.get("part")}):
            done.append((t, False))   # (shared with that account again on purpose)
            continue
        try:
            if who and not shares:
                found = webdav.find_share(ctx.desc["endpoint"], user, password, ctx.desc["folder"], who)
                shares = [found] if found else []
            for sid in shares:
                webdav.unshare(ctx.desc["endpoint"], user, password, sid)
            done.append((t, True))
        except webdav.WebDAVProblem as e:
            keep.append({**t, "check": e.kind not in ("no_share_api", "no_share_path")})
    if done or keep != todo:
        ctx.desc["left_to_do"] = keep
        ctx.changed_desc = True
        for t, said in done:
            if said:
                _note(ctx.ws, "space-unshared", f"The folder “{ctx.desc.get('folder')}” is no longer shared with "
                                                f"{t.get('who') or t.get('user') or 'a removed colleague'}.")


def describe(desc: dict | None) -> str | None:
    if not desc:
        return None
    service = desc.get("service")
    if service == "b2":
        return f"Backblaze B2, {desc.get('bucket')} ({desc.get('region')})"
    if service == "r2":
        return f"Cloudflare R2, {desc.get('bucket')} (EU)"
    if service == "dir":
        return f"a folder on this computer ({desc.get('dir')})"
    if service == "webdav":
        return f"the drive at {desc.get('host')}, folder “{desc.get('folder')}”"
    return "a storage space"


def _member_name(ws: Workspace, pid: str | None, state: dict | None = None) -> str:
    """A member's name: as the project knows it, as their person.json in the mirror says, or as they gave it when
    they joined (`_bind_joins` keeps it, on this computer only)."""
    if not pid:
        return "a colleague"
    row = ws._conn().execute("SELECT name FROM people WHERE person_id=?", (pid,)).fetchone()
    if row and row[0]:
        return row[0]
    base = mirror_of(ws)
    if base is not None:
        pj = folder._json(base / folder.team_name(ws) / pid / "person.json") or {}
        if str(pj.get("name") or "").strip():
            return str(pj["name"]).strip()[:80]
    return str(((state or {}).get("names") or {}).get(pid) or "").strip()[:80] or "a colleague"


def status(ws: Workspace) -> dict | None:
    """What the Team tab shows of the storage space (None: the project has none): {"id", "service", "where", "region",
    "in_eu", "keeper" (this copy keeps its keys), "joined": whether the owner's copy has bound this copy's part yet,
    "members": [{"part", "person", "name", "me", "keeper", "removed", "since"}], "invites": [{"part", "made_at",
    "label"}], "set_aside": [{"part", "why", "message", "at"}], "keychain", "drive" (`_drive_status`), and the standing
    notices of the Team tab (14 November 2026): "left_to_do" [{"id", "who", "text", "at", "check"}] (a share ENLENS
    could not stop after a removal: until `dismiss`, or a round sees it gone), "restored" ({"at", "files", "text"}:
    files missing from the space were written again; until `dismiss`) and "refused" ({"at", "text"}: the drive refused
    the app password; no round asks it anything until a new one is entered, or `retry_drive`)}."""
    desc = configured(ws)
    if desc is None:
        return None
    base = mirror_of(ws)
    try:
        state = json.loads((base / ".space-state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        state = {}
    roster = state.get("roster") or {}
    me = people.me()
    members = []
    for part, m in sorted((roster.get("members") or {}).items(), key=lambda x: str(x[1].get("since") or "")):
        members.append({"part": part, "person": m.get("person"), "name": _member_name(ws, m.get("person"), state)
                        if m.get("person") != me else (people.my_name() or "You"), "me": part == desc.get("part"),
                        "keeper": part == desc.get("keeper_part"), "removed": m.get("removed"),
                        "since": m.get("since")})
    return {"id": desc["id"], "service": desc.get("service"), "where": describe(desc), "region": desc.get("region"),
            "in_eu": desc.get("in_eu"), "keeper": desc.get("keeper_part") == desc.get("part"),
            "joined": desc.get("part") in (roster.get("members") or {}), "members": members,
            "invites": [{**{k: i.get(k) for k in ("part", "made_at", "label")}, **({"for": i["for"]} if i.get("for") else {})}
                        for i in desc.get("invites") or []],
            # hunt phase 1.5: this copy keeps the keys but its person is a Member now (after a hand-over); and the
            # owner, when they have no part in the space yet ({"id", "name"}: the keys wait for them to join)
            **(_member_keeper(ws, desc) if desc.get("keeper_part") == desc.get("part") else
               {"member_keeper": False, "owner_outside": None}),
            "set_aside": [{k: v.get(k) for k in ("part", "why", "message", "at")}
                          for v in (state.get("aside") or {}).values()],
            "keychain": keychain.backend(),
            "drive": _drive_status(desc, roster) if desc.get("service") == "webdav" else None,
            "left_to_do": [{k: t.get(k) for k in ("id", "who", "text", "at", "check")}
                           for t in desc.get("left_to_do") or [] if isinstance(t, dict)],
            "restored": ({**{k: state["restored"].get(k) for k in ("at", "files")},
                          "text": _restored_words(desc, state["restored"])}
                         if isinstance(state.get("restored"), dict) else None),
            "refused": ({"at": state["refused"].get("at"), "text": _refused_words(state["refused"])}
                        if isinstance(state.get("refused"), dict) else None)}


def _member_keeper(ws: Workspace, desc: dict) -> dict:
    if not _member_here(ws):
        return {"member_keeper": False, "owner_outside": None}
    owner = _owner_outside(ws)
    return {"member_keeper": True, "owner_outside": {"id": owner, "name": people.names(ws).get(owner) or "the owner"}
            if owner else None}


def _drive_status(desc: dict, roster: dict | None = None) -> dict:
    """The Team tab's lines about a drive: where, as whom, and whose drive holds the folder ("mine": this person's;
    "holder": the name to show otherwise, who alone can share the folder or stop sharing it), and for each member,
    what removing them does to the sharing ("unshare": {part: "enlens" (ENLENS stops sharing it, or tries to: the
    share it made, or the one the drive lists for their account), "by_hand" (the owner does, in the drive's website),
    "holder_asks" (only the folder's holder can), "holds" (the folder is in their own drive: it stays theirs) or
    "stays" (another member uses the same account)})."""
    mine, holder = _folder_holder(desc)
    users = desc.get("drive_users") or {}
    holder_user = str(((desc.get("drive_owner") or {}) if isinstance(desc.get("drive_owner"), dict) else {})
                      .get("user") or "").strip().lower()
    active = set(_active(roster or {})) | {i.get("part") for i in desc.get("invites") or []}
    unshare = {}
    for part in _active(roster or {}):
        user = str(users.get(part) or "").strip()
        shares = [i.split(":", 1)[1] for i in (desc.get("access_ids") or {}).get(part) or []
                  if isinstance(i, str) and i.startswith("share:")]
        if _shared_on(desc, user, shares, active - {part}):
            unshare[part] = "stays"
        elif user and user.lower() == holder_user and not mine:
            unshare[part] = "holds"
        elif not mine:
            unshare[part] = "holder_asks"
        else:
            unshare[part] = "enlens" if shares or user else "by_hand"
    return {"host": desc.get("host"), "folder": desc.get("folder"), "address": desc.get("endpoint"),
            "user": desc.get("user"), "mine": mine, "holder": None if mine else holder, "unshare": unshare}


def _edit_state(ws: Workspace, change: Callable[[dict], bool]) -> None:
    """Change the copy of the space's state on this computer outside a round (`change` returns whether it did)."""
    mirror = mirror_of(ws)
    if mirror is None:
        raise SpaceProblem("This project has no storage space.", "no_space")
    path = mirror / ".space-state.json"
    try:
        st = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return
    if isinstance(st, dict) and change(st):
        _mirror_put(path, json.dumps(st).encode("utf-8"))


def _dismiss_unlocked(ws: Workspace, notice: str) -> dict:
    """The person says a standing notice of the Team tab is dealt with: "unshare-<part>" (they stopped sharing the
    folder in the drive's website, or moved the team; said in the research log) or "restored". Returns `status`."""
    desc = configured(ws)
    if desc is None:
        raise SpaceProblem("This project has no storage space.", "no_space")
    if notice == "restored":
        _edit_state(ws, lambda st: st.pop("restored", None) is not None)
        return status(ws)
    t = next((t for t in desc.get("left_to_do") or [] if isinstance(t, dict) and t.get("id") == notice), None)
    if t is None:
        raise SpaceProblem("There is no such notice.", "no_notice")
    _save(ws, {**desc, "left_to_do": [x for x in desc.get("left_to_do") or [] if x is not t]})
    _note(ws, "space-unshared", f"Marked as done: the folder “{desc.get('folder')}” is no longer shared with "
                                f"{t.get('who') or t.get('user') or 'a removed colleague'} (done in the drive's website).")
    return status(ws)


def _retry_drive_unlocked(ws: Workspace) -> dict:
    """*Try again* after the drive refused the app password: the next round asks the drive once more (a refusal
    stops the rounds again). Returns `status`."""
    _edit_state(ws, lambda st: st.pop("refused", None) is not None)
    return status(ws)


def _set_drive_password_unlocked(ws: Workspace, user: str, password: str) -> dict:
    """A new app password for the drive (the old one was removed or expired): checked on the project's folder, then
    kept in the keychain in place of the old. Returns `status`."""
    from . import webdav

    desc = configured(ws)
    if desc is None or desc.get("service") != "webdav":
        raise SpaceProblem("This project does not work through a drive.", "no_space")
    user, password = (user or "").strip(), (password or "").strip()
    if not user or not password:
        raise SpaceProblem("Enter your user name at the drive and an app password.", "input")
    _dav(lambda: webdav.check(desc["endpoint"], user, password))
    try:
        if webdav.storage(desc["endpoint"], user, password, folder=desc["folder"]).propfind("") is None:
            raise SpaceProblem(f"The folder “{desc['folder']}” is not in this account's drive.", "folder_not_found")
    except StorageProblem as e:
        raise SpaceProblem(str(e), e.kind) from e
    _put_secret(desc["id"], "access", {"user": user, "password": password})
    _save(ws, {**desc, "user": user})
    _edit_state(ws, lambda st: st.pop("refused", None) is not None)   # (the rounds ask the drive again)
    webdav.remember(desc["endpoint"])
    _note(ws, "space-password", "Entered a new app password for the drive.")
    return status(ws)


# ---------------------------------------------------------------------------------------------
# the public calls, one at a time per project (`_locked`)
# ---------------------------------------------------------------------------------------------
def dismiss(ws: Workspace, notice: str) -> dict:
    with _locked(ws):
        return _dismiss_unlocked(ws, notice)
dismiss.__doc__ = _dismiss_unlocked.__doc__


def retry_drive(ws: Workspace) -> dict:
    with _locked(ws):
        return _retry_drive_unlocked(ws)
retry_drive.__doc__ = _retry_drive_unlocked.__doc__


def invite(ws: Workspace, label: str | None = None, drive_user: str | None = None) -> dict:
    with _locked(ws):
        return _invite_unlocked(ws, label, drive_user)
invite.__doc__ = _invite_unlocked.__doc__


def cancel_invite(ws: Workspace, part: str) -> dict:
    with _locked(ws):
        return _cancel_invite_unlocked(ws, part)
cancel_invite.__doc__ = _cancel_invite_unlocked.__doc__


def remove_member(ws: Workspace, part: str) -> dict:
    with _locked(ws):
        return _remove_member_unlocked(ws, part)
remove_member.__doc__ = _remove_member_unlocked.__doc__


def move(ws: Workspace, start: Callable[[Workspace, Identity], dict]) -> dict:
    with _locked(ws):
        return _move_unlocked(ws, start)
move.__doc__ = _move_unlocked.__doc__


def leave(ws: Workspace) -> dict:
    with _locked(ws):
        return _leave_unlocked(ws)
leave.__doc__ = _leave_unlocked.__doc__


def sync_now(ws: Workspace, progress: Progress | None = None, should_stop: Callable[[], bool] | None = None,
             deep: bool = False) -> dict:
    with _locked(ws):
        return _sync_now_unlocked(ws, progress, should_stop, deep)
sync_now.__doc__ = _sync_now_unlocked.__doc__


def setup_dir(ws: Workspace, path: str | os.PathLike, ident: Identity | None = None) -> dict:
    with _locked(ws):
        return _setup_dir_unlocked(ws, path, ident)
setup_dir.__doc__ = _setup_dir_unlocked.__doc__


def setup_b2(ws: Workspace, key_id: str, app_key: str, progress: Progress | None = None,
             ident: Identity | None = None) -> dict:
    with _locked(ws):
        return _setup_b2_unlocked(ws, key_id, app_key, progress, ident)
setup_b2.__doc__ = _setup_b2_unlocked.__doc__


def setup_r2(ws: Workspace, token: str, account_id: str | None = None, progress: Progress | None = None,
             ident: Identity | None = None) -> dict:
    with _locked(ws):
        return _setup_r2_unlocked(ws, token, account_id, progress, ident)
setup_r2.__doc__ = _setup_r2_unlocked.__doc__


def setup_webdav(ws: Workspace, address: str, user: str, password: str, progress: Progress | None = None,
                 ident: Identity | None = None) -> dict:
    with _locked(ws):
        return _setup_webdav_unlocked(ws, address, user, password, progress, ident)
setup_webdav.__doc__ = _setup_webdav_unlocked.__doc__


def set_drive_password(ws: Workspace, user: str, password: str) -> dict:
    with _locked(ws):
        return _set_drive_password_unlocked(ws, user, password)
set_drive_password.__doc__ = _set_drive_password_unlocked.__doc__


def join(ws: Workspace, link: str, drive: dict | None = None) -> dict:
    with _locked(ws):
        return _join_unlocked(ws, link, drive)
join.__doc__ = _join_unlocked.__doc__
