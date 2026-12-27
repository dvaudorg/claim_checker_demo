"""Reading pass before the release (the server's smaller files): the storage client, the install line run again,
the icon. Against the stand-ins of the services (fake_s3.py, fake_cloudflare.py) and folders of the test's own:
never the network, a real icon or a real Claude Code."""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from enlens_claims import claimcheck, home, sharing
from enlens_claims.llm import BaselineBackend
from enlens_claims.sync import _web, folder, space
from enlens_claims.sync.storage import UNREACHABLE, StorageProblem
from test_shared_projects import Person, anna_and_ben  # noqa: F401  (fixture)

sys.path.insert(0, str(Path(__file__).parent))
import fake_cloudflare  # noqa: E402
import fake_s3  # noqa: E402


@pytest.fixture
def cloudflare(monkeypatch):
    srv, url = fake_cloudflare.start()
    monkeypatch.setenv("ENLENS_CF_API", url)
    monkeypatch.setenv("ENLENS_R2_ENDPOINT", srv.s3_url)
    monkeypatch.setattr(_web, "sleep", lambda s: None)
    yield srv
    fake_cloudflare.stop(srv)


@pytest.fixture
def cut_download(monkeypatch):
    """The first download of a file whose address holds `cut["what"]` stops half-way: the storage says how long the file
    is, sends half of it, and the connection closes (as when Wi-Fi drops). `cut["done"]`: what was cut."""
    cut = {"what": None, "done": []}
    real = fake_s3.Handler._send

    def send(self, status, body=b"", headers=None, ctype="application/xml"):
        if cut["what"] and not cut["done"] and self.command == "GET" and status == 200 and cut["what"] in self.path:
            cut["done"].append(self.path)
            self.send_response(200)
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body[:len(body) // 2])
            self.close_connection = True
            return
        real(self, status, body, headers, ctype)

    monkeypatch.setattr(fake_s3.Handler, "_send", send)
    return cut


def _round(p: Person) -> dict:
    with p:
        return folder.sync_now(p.ws)


def _shared_check(p: Person, text: str) -> str:
    with p:
        h = claimcheck.check_hypothesis(p.ws, text, BaselineBackend(), "baseline", k=2)
        sharing.share(p.ws, [{"kind": "check", "key": h}])
    _round(p)
    return h


def test_a_download_cut_half_way_is_a_failed_download_not_a_short_file(cut_download):
    srv, url = fake_s3.start(buckets=["b"])
    try:
        store = space.storage_for({"service": "r2", "endpoint": url, "region": "auto", "bucket": "b", "prefix": ""},
                                  {"key_id": "k", "secret": "s"})
        srv.state.keys["k"] = {"secret": "s", "bucket": None, "prefix": None, "can_write": True}
        store.put("parts/m1/b/000001", b"0123456789" * 100)
        cut_download["what"] = "/b/000001"
        assert len(store.get("parts/m1/b/000001", max_size=10_000)) == 1000
        assert cut_download["done"]
    finally:
        fake_s3.stop(srv)


def test_a_storage_space_is_set_up_when_the_answer_to_making_its_bucket_is_lost(anna_and_ben, cloudflare, monkeypatch):  # noqa: F811
    """The bucket is made, the line is cut before the answer, and the second try hears that the name is taken: by ENLENS."""
    anna, _ben = anna_and_ben
    real, lost = _web.send, []

    def send(method, url, *a, **kw):
        r = real(method, url, *a, **kw)
        if method == "POST" and url.endswith("/r2/buckets") and not lost:
            lost.append(r.status)
            raise _web.NetError("the connection was cut", True)
        return r

    monkeypatch.setattr(_web, "send", send)
    with anna:
        space.setup_r2(anna.ws, cloudflare.owner_token)
        assert lost == [200]
        assert [name for _jur, name in cloudflare.state.buckets_meta] == [space.configured(anna.ws)["bucket"]]


def test_work_whose_download_was_cut_once_comes_in_at_a_later_round(anna_and_ben, cloudflare, cut_download, tmp_path,  # noqa: F811
                                                                   monkeypatch):
    anna, _ben = anna_and_ben
    carol = Person(tmp_path, "Carol", monkeypatch)
    with anna:
        space.setup_r2(anna.ws, cloudflare.owner_token)
        part = space.configured(anna.ws)["part"]
    _round(anna)
    with anna:
        inv = space.invite(anna.ws, "Carol")
    with carol:
        carol.ws = home.open_project(space.join_new_project(inv["link"]))
    _round(anna)
    _round(carol)
    first = _shared_check(anna, "Electrolysers create local jobs.")
    cut_download["what"] = f"/parts/{part}/b/"
    _round(carol)
    assert cut_download["done"]           # Anna's bundle was cut once; every later download is whole
    second = _shared_check(anna, "Hydrogen storage is cheap.")
    said = []
    for _ in range(4):                    # (both copies: a writer mends a piece a colleague waits for, where it can)
        said += [x["message"] for x in _round(carol)["problems"]]
        _round(anna)
    with carol:
        said += [x["message"] for x in space.status(carol.ws)["set_aside"]]
    with carol:
        here = {r[0] for r in carol.ws.query("SELECT hyp_id FROM hypotheses")}
    assert {first, second} <= here, f"never came in; Carol is told: {sorted(set(said))}"


def _whole(store) -> int:
    return len(store.get("parts/m1/b/000001", max_size=10_000))


@pytest.mark.parametrize("how", ["no length", "chunked", "compressed"])
def test_a_whole_download_is_taken_however_the_server_sends_it(monkeypatch, how):
    body = b"0123456789" * 100

    def send(self, status, _body=b"", headers=None, ctype=""):
        self.send_response(200)
        if how == "chunked":
            self.protocol_version = "HTTP/1.1"
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            self.wfile.write(b"%x\r\n%s\r\n0\r\n\r\n" % (len(body), body))
        else:
            if how == "compressed":   # (the length is that of what is sent; ENLENS asks for no compression)
                self.send_header("Content-Encoding", "gzip")
                self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(body)
        self.close_connection = True

    monkeypatch.setattr(fake_s3.Handler, "_send", send)
    monkeypatch.setattr(_web, "sleep", lambda s: pytest.fail("a whole download was fetched again"))
    srv, url = fake_s3.start(buckets=["b"])
    try:
        assert _whole(space.storage_for({"service": "r2", "endpoint": url, "region": "auto", "bucket": "b",
                                         "prefix": ""}, {"key_id": "k", "secret": "s"})) == 1000
    finally:
        fake_s3.stop(srv)


@pytest.fixture
def anna_and_carol(anna_and_ben, cloudflare, tmp_path, monkeypatch):  # noqa: F811
    """Two copies in one storage space, and Anna's part in it."""
    anna, _ben = anna_and_ben
    carol = Person(tmp_path, "Carol", monkeypatch)
    with anna:
        space.setup_r2(anna.ws, cloudflare.owner_token)
        part = space.configured(anna.ws)["part"]
    _round(anna)
    with anna:
        inv = space.invite(anna.ws, "Carol")
    with carol:
        carol.ws = home.open_project(space.join_new_project(inv["link"]))
    _round(anna)
    _round(carol)
    return anna, carol, part


def _state(p: Person) -> Path:
    with p:
        return space.mirror_of(p.ws) / ".space-state.json"


def _hypotheses(p: Person) -> set[str]:
    with p:
        return {r[0] for r in p.ws.query("SELECT hyp_id FROM hypotheses")}


def _count_gets(monkeypatch) -> list[str]:
    got: list[str] = []
    real = space._Ctx.__init__

    def init(self, *a):
        real(self, *a)
        get = self.store.get
        self.store.get = lambda name, **k: (got.append(name), get(name, **k))[1]

    monkeypatch.setattr(space._Ctx, "__init__", init)
    return got


def _swap(monkeypatch, name: str, blobs: list) -> None:
    """The downloads of `name` give these, one after the other (None: as it is in the space)."""
    real = space._Ctx.__init__

    def init(self, *a):
        real(self, *a)
        get = self.store.get

        def give(n, **k):
            blob = get(n, **k)
            cut = blobs.pop(0) if n == name and blobs else None
            return blob if cut is None else blob[:cut]

        self.store.get = give

    monkeypatch.setattr(space._Ctx, "__init__", init)


@pytest.mark.parametrize("kind", ["b", "d"])
def test_a_file_set_aside_for_a_cut_before_comes_in_once_looked_at_again(anna_and_carol, monkeypatch, kind):
    """A copy that set a file aside before (a cut read as "not signed") fetches it once more, though nothing in the space
    changed; a file that really is not signed is set aside again, and not fetched at every round."""
    anna, carol, part = anna_and_carol
    check = _shared_check(anna, "Electrolysers create local jobs.")
    _round(carol)
    path = _state(carol)
    state = json.loads(path.read_text(encoding="utf-8"))
    name = max(n for n in state["remote"] if n.startswith(f"parts/{part}/{kind}/"))
    was = state["remote"].pop(name)
    file = next(p for p in path.parent.rglob(Path(was["logical"]).name) if p.as_posix().endswith(was["logical"]))
    file.unlink()
    state["aside"][name] = {"etag": was["etag"], "part": part, "why": "signature", "at": "2026-01-01 00:00:00",
                            "message": "A file in the storage space is not signed by the colleague whose part it is in."}
    state.pop("looked_again")
    path.write_text(json.dumps(state), encoding="utf-8")
    got = _count_gets(monkeypatch)
    _round(carol)
    assert name in got and file.is_file() and check in _hypotheses(carol)
    assert json.loads(path.read_text(encoding="utf-8"))["aside"] == {}

    unsigned = f"parts/{part}/b/000097"
    with anna:
        space._Ctx(anna.ws, space.configured(anna.ws)).store.put(unsigned, b"PK not sealed at all")
    got.clear()
    for _ in range(3):
        _round(carol)
    assert got.count(unsigned) == 1


def test_a_cut_the_server_does_not_tell_of_is_fetched_again_and_said_as_a_cut(anna_and_carol, monkeypatch):
    anna, carol, part = anna_and_carol
    with carol:
        before = set(json.loads(_state(carol).read_text(encoding="utf-8"))["remote"])
    check = _shared_check(anna, "Electrolysers create local jobs.")
    with anna:
        names = space._Ctx(anna.ws, space.configured(anna.ws)).store.list(f"parts/{part}/b/")
    name = next(n for n in sorted(names) if n not in before)
    _swap(monkeypatch, name, [100, 150])
    for _ in range(2):
        _round(carol)
        with carol:
            (said,) = space.status(carol.ws)["set_aside"]
        assert said["why"] == "cut" and "did not come whole" in said["message"]
    _round(carol)
    with carol:
        assert space.status(carol.ws)["set_aside"] == []
    assert check in _hypotheses(carol)


def test_a_file_as_short_as_that_is_not_fetched_at_every_round(anna_and_carol, monkeypatch):
    """A server that lists another size than the file has: the same short file twice is the file as it is."""
    anna, carol, part = anna_and_carol
    with anna:
        store = space._Ctx(anna.ws, space.configured(anna.ws)).store
        store.put(f"parts/{part}/b/000097", b"not sealed at all " * 20)
    _swap(monkeypatch, f"parts/{part}/b/000097", [100] * 9)
    got = _count_gets(monkeypatch)
    for _ in range(4):
        _round(carol)
    assert got.count(f"parts/{part}/b/000097") == 2


def test_a_reading_whose_download_failed_is_fetched_at_the_next_round(anna_and_carol, monkeypatch):
    """The head of a colleague's part is taken first; the readings that did not come after it are still looked for."""
    anna, carol, part = anna_and_carol
    _shared_check(anna, "Electrolysers create local jobs.")
    path = _state(carol)
    state = json.loads(path.read_text(encoding="utf-8"))
    name = max(n for n in state["remote"] if n.startswith(f"parts/{part}/d/"))
    del state["remote"][name]
    state["remote"][f"parts/{part}/m/head.json"]["etag"] = "another"
    path.write_text(json.dumps(state), encoding="utf-8")
    down = [True]
    real = space._Ctx.__init__

    def init(self, *a):
        real(self, *a)
        get = self.store.get

        def give(n, **k):
            if n == name and down:
                down.pop()
                raise StorageProblem("ENLENS could not reach the storage space (the connection was cut).", UNREACHABLE)
            return get(n, **k)

        self.store.get = give

    monkeypatch.setattr(space._Ctx, "__init__", init)
    assert "unreachable" in {x["kind"] for x in _round(carol)["problems"]} and not down
    _round(carol)
    assert name in json.loads(path.read_text(encoding="utf-8"))["remote"]


def _icon_line(tmp_path: Path) -> str:
    return (tmp_path / "user" / ".local" / "share" / "applications" / "enlens.desktop").read_text(encoding="utf-8")


@pytest.mark.skipif(sys.platform != "linux", reason="reads the Linux icon")
def test_the_install_line_run_again_keeps_what_the_icon_was_made_with(tmp_path, monkeypatch):
    """The manual: put ENLENS_LOCAL_ONLY=1 (and ENLENS_HOME) before the install line and both are built into the icon;
    to update, run the install line again (it comes from the website, without them)."""
    from enlens_claims import installation

    data = tmp_path / "interviews"
    monkeypatch.setenv("HOME", str(tmp_path / "user"))
    monkeypatch.setattr("enlens_claims.gui.launcher._desktop", lambda: tmp_path / "user" / "Desktop")
    monkeypatch.setattr("enlens_claims.claude_setup.repair", lambda **k: {"repaired": False})
    monkeypatch.setenv("ENLENS_LOCAL_ONLY", "1")
    monkeypatch.setenv("ENLENS_HOME", str(data))
    installation.post_install(by=None, home=os.environ["ENLENS_HOME"])
    before = _icon_line(tmp_path)
    assert "--local-only" in before and str(data) in before
    monkeypatch.delenv("ENLENS_LOCAL_ONLY")
    monkeypatch.delenv("ENLENS_HOME")
    out = installation.post_install(by=None)
    after = _icon_line(tmp_path)
    assert "--local-only" in after and str(data) in after, (
        f"the icon now runs: {next(x for x in after.splitlines() if x.startswith('Exec='))}; said: {out['message']!r}")


def test_the_local_only_icon_does_not_quietly_open_a_copy_with_the_cloud_on(tmp_path, monkeypatch, capsys):
    from enlens_claims import __version__
    from enlens_claims.gui import launch, launcher

    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("ENLENS_LOCAL_ONLY", "")   # (put back after the test: main sets it)
    launcher.write_info("http://127.0.0.1:1", 1)   # a copy started without --local-only, still running
    monkeypatch.setattr(launcher, "_prove", lambda *a, **k: "yes")
    opened = []
    monkeypatch.setattr(launcher, "browse", opened.append)
    monkeypatch.setattr("enlens_claims.gui.server.serve", lambda *a, **k: 0)
    monkeypatch.setattr(launcher, "detach", lambda: None)
    monkeypatch.setattr(launcher, "log_to_file", lambda: None)
    assert launcher.running()["version"] == __version__
    launch.main(["--launcher", "--local-only"])
    said = capsys.readouterr().out
    assert not opened or "local" in said.lower(), f"opened {opened}, and said only: {said!r}"


@pytest.fixture
def user(tmp_path, monkeypatch):
    """A person's own folders for the icon, no Claude Code, and neither variable set."""
    from enlens_claims.gui import launcher

    monkeypatch.setenv("HOME", str(tmp_path / "user"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "user"))
    monkeypatch.setattr(launcher, "_desktop", lambda: tmp_path / "user" / "Desktop")
    monkeypatch.setattr(launcher, "_start_menu", lambda: tmp_path / "user" / "Start Menu")
    monkeypatch.setattr("enlens_claims.claude_setup.repair", lambda **k: {"repaired": False})
    monkeypatch.delenv("ENLENS_LOCAL_ONLY", raising=False)
    monkeypatch.delenv("ENLENS_HOME", raising=False)
    return tmp_path / "user"


ODD = ["interviews", "100% sure & R&D", "O'Brien $HOME `x`", 'a "b" c', "Gergő\\", "back\\slash dir\\"]


@pytest.mark.parametrize("name", ODD)
@pytest.mark.parametrize("platform", ["linux", "darwin", "win32"])
def test_the_icon_says_what_it_was_made_with(user, monkeypatch, platform, name):
    from enlens_claims.gui import launcher

    if os.name == "nt" and platform != "win32":
        pytest.skip("the other systems' icons")
    monkeypatch.setattr(launcher, "_com_shortcut", lambda *a, **k: False)   # (Windows: the command file)
    monkeypatch.setattr(launcher.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(OSError("no PowerShell")))
    monkeypatch.setattr(launcher, "_args", lambda home, lo: ["-m", "x", "--launcher", *(["--home", home] if home else []),
                                                             *(["--local-only"] if lo else [])])
    assert launcher.icon_choices(platform) is None
    launcher.make_launcher(name, True, platform=platform)
    assert launcher.icon_choices(platform) == {"home": name, "local_only": True, "read": True}
    launcher.make_launcher(None, False, platform=platform)
    assert launcher.icon_choices(platform) == {"home": None, "local_only": False, "read": True}


@pytest.mark.parametrize("name", ODD)
def test_a_windows_shortcut_says_what_it_was_made_with(user, name):
    from enlens_claims.gui import launcher

    def text(s: str) -> bytes:
        return struct.pack("<H", len(s)) + s.encode("utf-16-le")

    args = ["-m", "x", "--launcher", "--home", name, "--local-only"]
    head = struct.pack("<I16sI", 0x4C, b"\0" * 16, 0x01 | 0x02 | 0x04 | 0x10 | 0x20 | 0x40 | 0x80).ljust(76, b"\0")
    link = head + struct.pack("<H", 6) + b"\1" * 6 + struct.pack("<I", 12) + b"\2" * 8 + text("Start ENLENS") + \
        text("C:\\Users\\Kovács") + text(subprocess.list2cmdline(args)) + text("C:\\ENLENS.ico")
    (user / "Start Menu").mkdir(parents=True)
    (user / "Start Menu" / "ENLENS.lnk").write_bytes(link)
    assert launcher.icon_choices("win32") == {"home": name, "local_only": True, "read": True}
    (user / "Start Menu" / "ENLENS.lnk").write_bytes(link[:90])   # (a file cut short)
    assert launcher.icon_choices("win32") == {"read": False}


@pytest.mark.skipif(os.name != "nt", reason="writes a real shortcut")
def test_windows_a_real_shortcut_is_read_back(user, tmp_path):
    from enlens_claims.gui import launcher

    data = tmp_path / "Gergő & R&D"
    launcher.make_launcher(str(data), True)
    assert launcher.icon_choices() == {"home": str(data.resolve()), "local_only": True, "read": True}


@pytest.mark.skipif(sys.platform != "linux", reason="reads the Linux icon")
def test_what_is_said_with_the_install_line_wins_over_the_icon(user, tmp_path, monkeypatch):
    from enlens_claims import installation

    installation.post_install(by=None, home=str(tmp_path / "one"), local_only=True)
    out = installation.post_install(by=None, home=str(tmp_path / "two"))
    assert str(tmp_path / "two") in _icon_line(tmp_path) and str(tmp_path / "one") not in _icon_line(tmp_path)
    assert "--local-only" in _icon_line(tmp_path) and "Kept from the icon you had: local-only" in out["message"]
    monkeypatch.setenv("ENLENS_LOCAL_ONLY", "0")
    out = installation.post_install(by=None)
    assert "--local-only" not in _icon_line(tmp_path) and str(tmp_path / "two") in _icon_line(tmp_path)
    assert f"the data folder {tmp_path / 'two'}." in out["message"]
    assert "ENLENS_HOME" not in os.environ and os.environ["ENLENS_LOCAL_ONLY"] == "0"


@pytest.mark.skipif(sys.platform != "linux", reason="reads the Linux icon")
def test_an_icon_that_cannot_be_read_is_said(user, tmp_path):
    from enlens_claims import installation

    icon = user / ".local" / "share" / "applications" / "enlens.desktop"
    icon.parent.mkdir(parents=True)
    icon.write_text("[Desktop Entry]\nExec=/opt/my-own-starter\n", encoding="utf-8")
    said = installation.post_install(by=None)["message"]
    assert "could not read" in said and str(user / "enlens") in said and "not local-only" in said
    assert "could not read" not in installation.post_install(by=None)["message"]


@pytest.fixture
def icon_run(user, tmp_path, monkeypatch):
    """`run(record, outcome)`: the local-only icon opened while a copy with this record runs, which quits, is busy or
    does not stop. Gives (what was opened, whether this version started, the exit code)."""
    from enlens_claims.gui import launch, launcher

    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("ENLENS_LOCAL_ONLY", "")   # (put back after the test: main sets it)
    monkeypatch.setenv("ENLENS_NO_NOTIFY", "1")
    monkeypatch.setattr(launcher, "detach", lambda: None)
    monkeypatch.setattr(launcher, "log_to_file", lambda: None)

    def run(record: dict, outcome: str = "failed", *args: str):
        opened, started = [], []
        live = {"url": "http://127.0.0.1:1", "port": 1, **record}
        monkeypatch.setattr(launcher, "running", lambda *a, **k: live)
        monkeypatch.setattr(launcher, "stop_older", lambda live: outcome)
        monkeypatch.setattr(launcher, "browse", opened.append)
        monkeypatch.setattr("enlens_claims.gui.server.serve", lambda *a, **k: started.append(1) or 0)
        code = launch.main(["--launcher", *(args or ["--local-only"])])
        return opened, bool(started), code

    return run


@pytest.mark.parametrize("record", [{"local_only": False}, {}, {"version": "0.1.0"}])
def test_the_local_only_icon_replaces_a_copy_that_is_not_or_opens_nothing(icon_run, capsys, record):
    from enlens_claims import __version__
    from enlens_claims.gui import notify

    record = {"version": __version__, **record}
    assert icon_run(record, "stopped") == ([], True, 0)
    assert "stopped it to start" in capsys.readouterr().out
    for outcome, why in (("busy", "it is busy"), ("failed", "could not be stopped")):
        assert icon_run(record, outcome) == ([], False, 1)
        said = capsys.readouterr().out
        assert why in said and "Choose Quit" in said
        assert ("not as local-only" if "local_only" in record else "may not be local-only") in said
        assert len(said.splitlines()[0]) <= notify.NOTE_LIMIT   # (the notification shows all of it)


def test_a_running_copy_that_is_local_only_opens_as_before(icon_run, tmp_path):
    from enlens_claims import __version__

    assert icon_run({"version": __version__, "local_only": True})[1:] == (False, 0)
    assert icon_run({"version": __version__, "local_only": True})[0]
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data" / "local_only").touch()   # (made while it ran: it holds for that copy too)
    assert icon_run({"version": __version__, "local_only": False})[0]


def test_an_icon_that_is_not_local_only_opens_any_running_copy(icon_run):
    from enlens_claims import __version__

    for record in ({"local_only": True}, {"local_only": False}, {}):
        assert icon_run({"version": __version__, **record}, "failed", "--headless", "--launcher")[1:] == (False, 0)


def test_the_installer_does_not_open_a_copy_that_is_not_local_only(user, tmp_path, monkeypatch):
    from enlens_claims import __version__, installation
    from enlens_claims.gui import launcher

    opened: list[str] = []
    live = {"url": "http://127.0.0.1:1", "port": 1, "version": __version__, "local_only": False}
    monkeypatch.setattr(launcher, "browse", opened.append)
    monkeypatch.setattr(launcher, "running", lambda *a, **k: live)
    monkeypatch.setattr(launcher, "make_launcher", lambda *a, **k: [])
    out = installation.post_install(by=None, open_app=True, home=str(tmp_path / "data"), local_only=True)
    assert not opened and not out["opened"] and "not as local-only" in out["message"]
    live["local_only"] = True
    out = installation.post_install(by=None, open_app=True, home=str(tmp_path / "data"), local_only=True)
    assert opened and out["opened"]
