"""What the queue says of itself: themes named on this computer (`enlens queue run`) name the model that named them, not
Claude Code; and the preview of what is sent names every document of the batch, however many passages it holds."""
from __future__ import annotations

import json

import pytest

import fake_claude_code as fcc
import fake_servers
from test_hunt3_stopped_checks import home, ws  # noqa: F401  (fixtures)


@pytest.fixture
def run(ws, tmp_path):  # noqa: F811
    from enlens_claims import ingest, tasks, themes

    more = tmp_path / "more"
    more.mkdir()
    for i, about in enumerate(["harbour lease", "pipeline permit", "brine outlet", "welders' school", "tariff rise", "reservoir wall"]):
        (more / f"{i}.txt").write_text(f"The {about} was discussed in the town. People asked who pays for the {about}, "
                                       f"and the council said that the {about} would be looked at again in spring.\n")
    ingest.ingest(ws, [more])
    run_id = themes.run(ws, k=2, mode="words")
    with tasks.queueing():
        assert themes.make_name_tasks(ws, run_id, "sonnet", {"cloud"})
    return run_id


def _named_by(ws, run_id):  # noqa: F811
    return ws.scalar("SELECT chat_model FROM theme_runs WHERE run_id=?", (run_id,))


def test_themes_named_on_this_computer_name_the_model_that_named_them(ws, run):  # noqa: F811
    from enlens_claims import taskqueue, themes
    from enlens_claims.llm import OllamaBackend

    with ws.connect() as cx:   # another run whose themes nobody has named yet keeps no name of a model
        cx.execute("INSERT INTO theme_runs(run_id, mode, k, run_key) VALUES ('other', 'words', 1, 'other')")
        cx.execute("INSERT INTO tasks(task_id, kind, payload_json, status, queued, access) VALUES "
                   "('theme:other:0', 'theme', ?, 'done', 1, 'cloud')", (json.dumps({"run_id": "other"}),))
    srv, url = fake_servers.start("ollama")
    try:
        out = taskqueue.run_here(ws, OllamaBackend(base_url=url), ["theme"], model=fake_servers.FAKE_MODEL)
    finally:
        srv.shutdown()
    assert out["answered"] >= 1 and _named_by(ws, run) == fake_servers.FAKE_MODEL
    assert _named_by(ws, "other") is None and themes.view(ws, run)["themes"]


def test_themes_named_by_claude_code_still_say_so(ws, run):  # noqa: F811
    fcc.run("P", tools=fcc.DirectTools())
    assert _named_by(ws, run) == "Claude Code"


def test_the_preview_names_every_document_of_a_large_batch(ws):  # noqa: F811
    from enlens_claims import taskqueue

    with ws.connect() as cx:
        for d in range(3):
            cx.execute("INSERT INTO documents(doc_id, title) VALUES (?,?)", (f"zz{d}", f"Report {d}"))
            for p in range(150):
                cx.execute("INSERT INTO passages(passage_id, doc_id, page, text) VALUES (?,?,?,'x')",
                           (f"zz{d}:{p:04d}", f"zz{d}", p + 1))
        got = taskqueue._documents_of(cx, {"passages": [{"passage_id": f"zz{d}:{p:04d}"} for d in range(3) for p in range(150)]})
    assert [d["title"] for d in got] == ["Report 0", "Report 1", "Report 2"]
    assert all(d["pages"] == list(range(1, 151)) for d in got)
