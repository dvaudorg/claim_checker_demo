"""The suite split over CI's Windows machines (tools/shards.py): every test on exactly one machine, even by time, what the
table of times does not know included."""
from __future__ import annotations

import json
import os
import random
import subprocess
import sys
from pathlib import Path

import conftest
import shards


def _suite(seed: int):
    """Test names and what each takes: 60 files of quick tests, two files with a few that take long."""
    rng = random.Random(seed)
    took = {f"tests/test_f{f}.py::test_{i}[a/b::c]": rng.uniform(0.001, 0.1) for f in range(60) for i in range(rng.randrange(3, 40))}
    took |= {f"tests/test_long.py::test_run[{i}]": rng.uniform(5, 25) for i in range(12)}
    took |= {"tests/test_journey.py::test_journey": 60.0, "tests/test_journey.py::test_small": 0.2}
    return took


def _loads(took: dict, whose: list[int], n: int) -> list[float]:
    out = [0.0] * n
    for t, k in zip(took.values(), whose):
        out[k] += t
    return out


def test_ci_names_a_failed_test_when_it_fails(tmp_path):
    """A job stopped at its time limit never came to pytest's list at the end: nobody could see what had failed."""
    (tmp_path / "test_x.py").write_text("import os\n\ndef test_bad():\n    assert 1 == 2\n\ndef test_stopped():\n    os._exit(3)\n", encoding="utf-8")
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")    # (its own root: pytest looks at no folder above it, where others come and go)
    here = str(Path(conftest.__file__).parent)
    env = {k: v for k, v in os.environ.items() if not k.startswith("ENLENS_TEST_")}     # (a machine's part of the suite is none of its business)
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "conftest", str(tmp_path / "test_x.py")],
                         cwd=tmp_path, env={**env, "CI": "1", "PYTHONPATH": os.pathsep.join([here, *sys.path])}, capture_output=True, text=True, timeout=120)
    assert run.returncode == 3 and "short test summary" not in run.stdout, run.stdout + run.stderr
    assert "test_x.py::test_bad (call) assert 1 == 2" in run.stdout, run.stdout + run.stderr


def test_every_machine_takes_as_long_as_the_others():
    for seed in range(5):
        took = _suite(seed)
        whose = shards.split(list(took), 4, shards.make_table([took]))
        load = _loads(took, whose, 4)
        assert max(load) < 1.05 * sum(load) / 4, load


def test_each_test_is_on_one_machine_also_with_a_table_that_knows_nothing_of_it(monkeypatch):
    class Item:
        def __init__(self, nodeid):
            self.nodeid = nodeid

    class Config:
        class hook:
            pytest_deselected = staticmethod(lambda items: None)

    names = list(_suite(1))
    monkeypatch.setenv("CI", "1")   # (else a local run looks for the tests marked heavy)
    for times in (shards.make_table([_suite(1)]), shards.make_table([{names[0]: 3.0}]), shards.table("no such file")):
        monkeypatch.setattr(shards, "table", lambda t=times: t)
        parts = []
        for k in range(1, 5):
            monkeypatch.setenv("ENLENS_TEST_SHARD", f"{k}/4")
            items = [Item(x) for x in names]
            conftest.pytest_collection_modifyitems(Config, items)
            parts.append([i.nodeid for i in items])
            assert parts[-1] == [x for x in names if x in set(parts[-1])]   # in the order they were collected
        assert sorted(x for p in parts for x in p) == sorted(names)
        assert all(parts)


def test_a_small_file_stays_whole_and_a_long_one_is_dealt_out():
    took = _suite(2)
    whose = dict(zip(took, shards.split(list(took), 4, shards.make_table([took]))))
    for f in range(60):
        assert len({k for x, k in whose.items() if x.startswith(f"tests/test_f{f}.py::")}) == 1
    assert len({k for x, k in whose.items() if "test_long.py" in x}) >= 3   # (the journey alone fills most of one)


def test_an_unknown_test_counts_as_its_files_average_and_an_unknown_file_as_the_suites():
    times = shards.make_table([{"tests/test_a.py::test_1": 0.9, "tests/test_a.py::test_2": 0.5,
                                "tests/test_a.py::test_3[x]": 9.04, "tests/test_b.py::test_1": 0.3}])
    assert shards.seconds("tests/test_a.py::test_new", times) == 0.7
    assert shards.seconds("tests/test_new.py::test_1", times) == 0.567
    assert shards.seconds("tests\\test_a.py::test_3[x]", times) == 9.0   # (by its own name)


def test_a_damaged_table_is_as_none(tmp_path):
    empty = {"tests": {}, "files": {}, "other": 1.0}
    for bad in ("", "[]", '{"tests": {}}', '{"tests": {"a": "x"}, "files": {}, "other": 1}', '{"tests": [], "files": {}, "other": 1}'):
        (tmp_path / "t.json").write_text(bad, encoding="utf-8")
        assert shards.table(tmp_path / "t.json") == empty, bad


def test_the_table_in_the_repository_is_whole():
    raw = json.loads(shards.TABLE.read_text(encoding="utf-8"))
    assert shards.table() == raw and len(raw["files"]) > 300
    here = {p.name for p in conftest.Path(conftest.__file__).parent.glob("test_*.py")}
    assert len(set(raw["files"]) & here) > 0.8 * len(here), "the table is old: make it anew (tools/shards.py)"


def test_a_table_with_a_time_that_is_no_number_counts_as_none(tmp_path):
    for bad in ("NaN", "Infinity"):
        (tmp_path / "t.json").write_text('{"tests": {"test_a.py::test_x": %s}, "files": {}, "other": 1}' % bad, encoding="utf-8")
        assert shards.table(tmp_path / "t.json") == shards.table("no such file")
