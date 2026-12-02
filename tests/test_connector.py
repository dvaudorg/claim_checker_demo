import asyncio
import json
import os
import sys

import pytest

pytest.importorskip("mcp")

from mcp import Client, StdioServerParameters  # noqa: E402

from enlens_claims import claimcheck  # noqa: E402

CLAIM = "Green hydrogen production can increase water stress in arid regions."


@pytest.fixture
def home(tmp_path, monkeypatch, corpus):
    monkeypatch.setenv("ENLENS_HOME", str(tmp_path / "home"))
    return tmp_path / "home"


def _call(client, name, args):
    return client.call_tool(name, args)


def _json(result):
    assert not result.is_error, result.content[0].text
    return json.loads(result.content[0].text)


def test_full_check_through_the_connector(home, corpus):
    from enlens_claims.mcp_server import build_server

    async def run():
        async with Client(build_server()) as c:
            assert "How to check a claim" in (c.instructions or "")
            names = {t.name for t in (await c.list_tools()).tools}
            assert {"create_project", "start_check", "submit_grades", "more_passages", "get_check"} <= names

            p = _json(await _call(c, "create_project", {"name": "Demo", "sources_path": str(corpus),
                                                          "ai_access": "cloud"}))
            assert p["project"] == "Demo" and p["documents_added"] == 3 and p["readable_passages_added"] > 0
            docs = _json(await _call(c, "list_documents", {}))["documents"]
            assert len(docs) == 3

            start = _json(await _call(c, "start_check", {"claim": CLAIM, "search_terms": ["freshwater", "water scarcity"],
                                                         "passages": 2}))
            assert start["passages"] and "supports" in start["rules"] and start["round"] == 1
            first = start["passages"][0]
            quote = " ".join(first["text"].split()[:6])

            bad = _json(await _call(c, "submit_grades", {"check_id": start["check_id"], "summary": "x", "grades": [
                {"passage": 1, "verdict": "supports", "confidence": 0.9, "quote": "words that are not there"}]}))
            assert bad["accepted"] is False and bad["attempts_left"] == 2 and "not found" in bad["problems"][0]

            good = _json(await _call(c, "submit_grades", {"check_id": start["check_id"], "summary": "Stated in P1.",
                                                          "grades": [{"passage": 1, "verdict": "supports",
                                                                      "confidence": 0.9, "quote": quote}]}))
            assert good["accepted"] and good["status"] == "supported" and good["evidence"][0]["quote"] == quote

            more = _json(await _call(c, "more_passages", {"check_id": start["check_id"], "passages": 2}))
            shown = {p["text"] for p in start["passages"]}
            assert more["round"] == 2 and more["passages"] and not ({p["text"] for p in more["passages"]} & shown)
            again = await _call(c, "more_passages", {"check_id": start["check_id"]})
            assert again.is_error and "Grade the passages already shown first" in again.content[0].text
            done = _json(await _call(c, "submit_grades", {"check_id": start["check_id"], "grades": [], "summary": "none"}))
            third = _json(await _call(c, "more_passages", {"check_id": start["check_id"], "passages": 2,
                                                           "search_terms": ["jobs", "employment"]}))
            assert third["round"] == 3 and ("rules" in third or not third["passages"])
            if third["passages"]:
                assert not ({p["text"] for p in third["passages"]} & (shown | {p["text"] for p in more["passages"]}))
                _json(await _call(c, "submit_grades", {"check_id": start["check_id"], "grades": [], "summary": "none"}))
            assert done["passages_read"] == len(start["passages"]) + len(more["passages"]) and done["status"] == "supported"


            listed = _json(await _call(c, "list_checks", {}))["checks"]
            assert listed[0]["graded_by"] == claimcheck.CHAT_MODEL

            err = await _call(c, "start_check", {"claim": "short", "search_terms": []})
            assert err.is_error and "at least 10 characters" in err.content[0].text
            err = await _call(c, "add_sources", {"project": "Nope", "sources_path": str(corpus)})
            assert err.is_error and "No single project matches" in err.content[0].text

            prompt = await c.get_prompt("check_claim", {"claim": CLAIM, "project": "Demo"})
            assert CLAIM in prompt.messages[0].content.text

    asyncio.run(run())
    # the browser app sees the same check
    from enlens_claims import home as core
    h = claimcheck.history(core.open_project("Demo"))
    assert h[0]["model"] == claimcheck.CHAT_MODEL and h[0]["passages_read"] >= 3


def test_connector_over_stdio(home, corpus):
    from enlens_claims import home as core
    from enlens_claims import ingest

    ws = core.create_project("Demo")
    ingest.ingest(ws, [corpus])
    env = {**os.environ, "ENLENS_HOME": str(home), "PYTHONPATH": os.pathsep.join(sys.path)}
    params = StdioServerParameters(command=sys.executable, args=["-m", "enlens_claims.mcp_server"], env=env)

    async def run():
        async with Client(params, read_timeout_seconds=60) as c:
            projects = _json(await c.call_tool("list_projects", {}))["projects"]
            assert projects == [{"project": "Demo", "documents": 3, "checks": 0}]
            start = _json(await c.call_tool("start_check", {"claim": CLAIM, "search_terms": ["water"]}))
            assert start["passages"]

    asyncio.run(run())


def test_desktop_config_is_merged_with_a_backup(home, tmp_path):
    from enlens_claims import mcp_server

    cfg = tmp_path / "claude_desktop_config.json"
    cfg.write_text(json.dumps({"mcpServers": {"other": {"command": "x"}}, "theme": "dark"}))
    mcp_server.install_desktop(cfg)
    data = json.loads(cfg.read_text())
    assert data["theme"] == "dark" and set(data["mcpServers"]) == {"other", "enlens"}
    assert data["mcpServers"]["enlens"]["env"]["ENLENS_HOME"] == str(home)
    assert data["mcpServers"]["enlens"]["command"] == sys.executable
    assert data["mcpServers"]["enlens"]["args"] == ["-m", "enlens_claims.mcp_server"]
    assert json.loads((tmp_path / "claude_desktop_config.json.bak").read_text())["mcpServers"] == {"other": {"command": "x"}}


# -- mut-store: what submit_grades says and stores, whichever way it is reached ------------------------------------------------
def _open(loaded):
    r = claimcheck.open_check(loaded, CLAIM, terms=["freshwater", "water scarcity"], k=2)
    assert r["passages"]
    return r["check_id"], [" ".join(p["text"].split()[:6]) for p in r["passages"]]


def _grade_of(n: int, quote: str, **kw) -> dict:
    return {"passage": n, "verdict": "supports", "confidence": 0.9, "quote": quote, **kw}


def test_submit_grades_names_an_unknown_check_and_a_check_without_passages(loaded):
    """mut-store `submit_grades` 7-14: a check id nobody knows is a KeyError; a check that never found a passage says so."""
    with pytest.raises(KeyError):
        claimcheck.submit_grades(loaded, "no-such-check", [])
    cid = claimcheck.new_claim(loaded, CLAIM)
    with pytest.raises(ValueError) as e:
        claimcheck.submit_grades(loaded, cid, [])
    assert str(e.value) == "This check has no passages to grade."


def test_submit_grades_counts_the_tries_left_down_to_none_and_then_refuses_in_words(loaded):
    """mut-store `submit_grades` 51-65 (a failed round), 103-119 (`attempts_left`, never below 0 and exact)."""
    cid, _quotes = _open(loaded)
    bad = [_grade_of(1, "words that are nowhere in the passage")]
    tries = [claimcheck.submit_grades(loaded, cid, bad) for _ in range(3)]
    assert [t["attempts_left"] for t in tries] == [2, 1, 0] and all(t["accepted"] is False for t in tries)
    assert tries[0]["problems"] == ["evidence[0]: quote not found in passage P1: 'words that are nowhere in the passage'"]
    with pytest.raises(ValueError) as e:
        claimcheck.submit_grades(loaded, cid, bad)
    assert str(e.value) == "This round failed three times. Start a new check."


def test_submit_grades_stores_its_summary_and_the_model_that_graded(loaded):
    """mut-store `submit_grades` 70, 75, 78, 81/82: the summary reaches the answer store, as does the model; a second answer is
    refused in words."""
    cid, quotes = _open(loaded)
    assert claimcheck.submit_grades(loaded, cid, [_grade_of(1, quotes[0])], summary="Stated in P1.") == {"accepted": True}
    row = loaded.query("SELECT model, raw_json FROM results WHERE task_id=?", (f"check:{cid}",))[0]
    assert row["model"] == claimcheck.CHAT_MODEL and json.loads(row["raw_json"])["rationale"] == "Stated in P1."
    with pytest.raises(ValueError) as e:
        claimcheck.submit_grades(loaded, cid, [_grade_of(1, quotes[0])])
    assert str(e.value) == "These passages are already graded. Ask for more_passages to read further."
    other, quotes = _open(loaded)
    claimcheck.submit_grades(loaded, other, [_grade_of(1, quotes[0])], model="a helper")
    assert loaded.scalar("SELECT model FROM results WHERE task_id=?", (f"check:{other}",)) == "a helper"


def test_submit_grades_refuses_in_words_a_round_the_chat_did_not_see_or_that_a_helper_holds_or_nobody_may_grade(loaded):
    """mut-store `submit_grades` 25-31 (nothing to grade), 36-46 (not the chat's round), 86 (held by a helper): each says
    exactly what happened."""
    cid, quotes = _open(loaded)
    grade = [_grade_of(1, quotes[0])]
    with loaded.connect() as cx:   # ENLENS read these excerpts itself (or the person read further in the app)
        cx.execute("UPDATE tasks SET model='claude-opus' WHERE task_id=?", (f"check:{cid}",))
    with pytest.raises(ValueError) as e:
        claimcheck.submit_grades(loaded, cid, grade)
    assert str(e.value) == ("ENLENS read these excerpts itself after this chat left them unanswered (or the person read "
                            "further in the app), so these grades were not stored. Read the result with get_check, or "
                            "ask for more_passages to read further.")
    with loaded.connect() as cx:
        cx.execute("UPDATE tasks SET model=?, queued=1 WHERE task_id=?", (claimcheck.CHAT_MODEL, f"check:{cid}"))
    with pytest.raises(ValueError) as e:
        claimcheck.submit_grades(loaded, cid, grade)
    assert str(e.value) == claimcheck._HELPER_HOLDS
    with loaded.connect() as cx:   # every excerpt of the round is kept on this computer: only the `:local` part exists
        cx.execute("UPDATE tasks SET queued=0, task_id=? WHERE task_id=?",
                   (f"check:{cid}:local", f"check:{cid}"))
    with pytest.raises(ValueError) as e:
        claimcheck.submit_grades(loaded, cid, grade)
    assert str(e.value) == ("The excerpts of this round all come from documents kept on this computer, so there is "
                            "nothing for you to grade. Ask for more_passages to read further.")


# -- mut-store: records, batches and suggestions ----------------------------------------------------------------------------
def test_a_task_the_check_adds_records_the_model_it_was_made_for(loaded):
    """mut-store `_add_task` 4."""
    claimcheck._add_task(loaded, "expand:u-x", "expand", "a-model", {"claim": "c", "claim_id": "u-x"})
    assert loaded.scalar("SELECT model FROM tasks WHERE task_id='expand:u-x'") == "a-model"


@pytest.mark.parametrize("text, expected", [
    # a column of hypotheses with the framework and the code (or its other name, target), in any case and separator
    ("Hypothesis,Framework,Code\nH1,sdg,6.4\nH2,,\nH3,work,\n",
     [("H1", "sdg", "6.4"), ("H2", None, None), ("H3", "work", None)]),
    ("claim;target\nWater is scarce;6.4\nNo code here;\n", [("Water is scarce", "sdg", "6.4"), ("No code here", None, None)]),
    ("text\tcode\tframework\nA\t8.5\tsdg\n", [("A", "sdg", "8.5")]),
    ("﻿statement,code\nB,7.1\n", [("B", "sdg", "7.1")]),
    ("hypothesis,code,target\nC,,9.9\n", [("C", "sdg", "9.9")]),
    # one column: its header is no hypothesis, in any case, with or without quotes; quoted cells lose their quotes
    ('"Hypothesis"\n"Water, and land, are scarce."\nJobs grow.\n', [("Water, and land, are scarce.", None, None),
                                                                     ("Jobs grow.", None, None)]),
    ("HYPOTHESIS\nJobs grow.\n", [("Jobs grow.", None, None)]),
    # a plain list: a comma in a line stays; comments and blank lines are skipped; the word is a hypothesis here
    ("Water, and land.\n\n# a note\n  Two   spaces  \nhypothesis words and more\n",
     [("Water, and land.", None, None), ("Two spaces", None, None), ("hypothesis words and more", None, None)]),
    ("Xylem transport fails in drought.\nXenon is rare.\n", [("Xylem transport fails in drought.", None, None),
                                                              ("Xenon is rare.", None, None)]),
    ('"Hypothesis","Code"\nA,2.2\n', [("A", "sdg", "2.2")]),
    ("hypothesis\nWater, and land.\n", [("Water, and land.", None, None)]),
    ("hypothesis,note\nA,b,c\n", [("A", None, None)]),          # a cell beyond the header is no code
    ("hypothesis,XXXX\nA,5\n", [("A", None, None)]),             # a column named like nothing here is no code
    ("hypothesis,code,XXXX\nA,1.1,\n", [("A", "sdg", "1.1")]),
    ("", []), (None, [])])
def test_a_batch_is_read_with_its_columns_headers_and_separators(text, expected):
    """mut-store `parse_batch` 5-6, 12, 15, 20-39 (separator and header), 66-105 (the code, target and framework columns), 131
    (a plain line has a framework and a code, both empty)."""
    got = claimcheck.parse_batch(text)
    assert [(i["text"], i["framework"], i["code"]) for i in got] == expected
    assert all(set(i) == {"text", "framework", "code"} for i in got)


def test_a_batch_may_hold_five_hundred_hypotheses_and_not_one_more():
    """mut-store `parse_batch` 135, 140: 500 are read, 501 are refused in words, in a list and in a spreadsheet."""
    lines = [f"Hypothesis number {i}" for i in range(501)]
    assert len(claimcheck.parse_batch("\n".join(lines[:500]))) == 500
    assert len(claimcheck.parse_batch("hypothesis\n" + "\n".join(lines[:500]))) == 500
    for text in ("\n".join(lines), "hypothesis,code\n" + "\n".join(f"{x}," for x in lines)):
        with pytest.raises(ValueError) as e:
            claimcheck.parse_batch(text)
        assert str(e.value) == "At most 500 hypotheses per batch."


def test_suggested_targets_are_five_by_default_and_come_from_the_codebook_asked_for(loaded):
    """mut-store `suggest_targets` 6/8 (the project's own codebooks), 11, 13, 15 (how many), 20, 24, 26 (the group of a code that
    is not an SDG's goal is kept as written)."""
    from enlens_claims import frameworks

    plenty = claimcheck.suggest_targets("water energy jobs health climate education poverty hunger cities land oceans")
    assert len(plenty) == 5 and len(claimcheck.suggest_targets("water energy jobs health climate", n=2)) == 2
    assert all(isinstance(x["goal"], int) for x in plenty)
    frameworks.save(loaded, "remote_work",
                    "code,description,group,group_name\nH1,Remote work lowers commuting,C,Commuting\n"
                    "H2,Remote work helps wellbeing,W,Wellbeing\nH3,Remote work lowers commuting costs,20,Costs\n")
    out = claimcheck.suggest_targets("Remote work lowers commuting", framework="remote_work", ws=loaded)
    assert [(x["code"], x["goal"]) for x in out][:2] == [("H1", "C"), ("H3", "20")]   # (not an SDG: a number stays text)
    assert claimcheck.suggest_targets("water", framework="") == []   # no codebook named: nothing to suggest
    with pytest.raises(ValueError, match="Unknown framework 'remote_work'"):   # a project's codebook needs its project
        claimcheck.suggest_targets("Remote work lowers commuting", framework="remote_work")


def test_the_counts_of_a_project_are_each_tables_exactly(loaded):
    """mut-store `Workspace.counts` 3, 5, 7, 23 (the keys `report.build` and the command line read), 49, 51 (a table holding nothing
    counts 0, a table holding rows counts them)."""
    names = ["documents", "passages", "embeddings", "vca_targets", "vca_refs", "doc_refs", "tasks", "results", "hypotheses",
             "user_claims", "claims", "claim_targets", "evidence", "interactions", "vca_claims", "verifications", "reviews",
             "labels", "terms", "term_mentions", "concept_links", "theme_runs", "mentions"]
    counts = loaded.counts()
    assert list(counts) == names
    assert counts == {t: loaded.scalar(f"SELECT COUNT(*) FROM {t}") for t in names}
    assert counts["documents"] == 3 and counts["passages"] > 3 and counts["hypotheses"] == 0 and counts["tasks"] == 0
    claimcheck.open_check(loaded, CLAIM, terms=["freshwater"], k=2)
    after = loaded.counts()
    assert after["user_claims"] == 1 and after["tasks"] == 1 and after["hypotheses"] == 1 and after["claims"] == 0
