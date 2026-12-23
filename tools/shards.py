"""The test suite split over several machines (CI's Windows, `ENLENS_TEST_SHARD=k/n`), even by time.

`tests/conftest.py` asks `split` which tests are this machine's. How long a test takes comes from `tests/data/test_times.json`:
the tests that take a second or more by name, and for the others of a file their average. A test the table does not know
counts as its file's average, a file it does not know as the average of the whole suite, so the table may lag behind the tests:
the split stays complete and gets a little less even.

- A file stays on one machine when it is small: what its tests share (a page rendered once, a project made once) is then made on
  one machine and not on each. The tests of a file that takes more than a thirtieth of a machine's time are dealt out one by one.
- The longest come first, each to the machine with the least so far; every machine works out the same split by itself.

Times, and the table made anew (from the runs of all the machines, or one whole run; docs/DEVELOPING.md, *Tests*):

    ENLENS_TEST_TIMES=times.json python -m pytest ...      each test's seconds (set-up, test, clean-up) in a file
    python tools/shards.py times-1.json times-2.json ...   writes tests/data/test_times.json
"""
from __future__ import annotations

import json
import math
import os
import sys
from collections import defaultdict
from pathlib import Path

TABLE = Path(__file__).resolve().parent.parent / "tests" / "data" / "test_times.json"
SLOW = 1.0          # seconds from which a test is in the table by its own name
PIECE = 1 / 30      # of one machine's time: a file that takes more is dealt out test by test


def _file(nodeid: str) -> str:
    return nodeid.split("::", 1)[0].replace("\\", "/").rsplit("/", 1)[-1]


def _name(nodeid: str) -> str:
    return _file(nodeid) + "::" + nodeid.partition("::")[2]


def table(path: Path = TABLE) -> dict:
    """The times known: {"tests": {name: seconds}, "files": {file: average of its other tests}, "other": average of all}.
    A table that is missing or damaged is an empty one: every test then counts the same."""
    try:
        t = json.loads(Path(path).read_text(encoding="utf-8"))
        out = {"tests": {str(k): float(v) for k, v in t["tests"].items()},
               "files": {str(k): float(v) for k, v in t["files"].items()}, "other": float(t["other"])}
        if not all(map(math.isfinite, [*out["tests"].values(), *out["files"].values(), out["other"]])):
            raise ValueError("a time that is no number")
        return out
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return {"tests": {}, "files": {}, "other": 1.0}


def seconds(nodeid: str, times: dict) -> float:
    known = times["tests"].get(_name(nodeid))
    if known is None:
        known = times["files"].get(_file(nodeid), times["other"])
    return max(known, 0.001)   # (never nothing: tests that take no time are still dealt out evenly)


def split(nodeids: list[str], n: int, times: dict | None = None) -> list[int]:
    """The machine (0 to n - 1) of each test, in the order given."""
    times = table() if times is None else times
    took = [seconds(x, times) for x in nodeids]
    by_file: dict[str, list[int]] = defaultdict(list)
    for i, x in enumerate(nodeids):
        by_file[_file(x)].append(i)
    most = sum(took) / n * PIECE
    pieces: list[tuple[float, list[int]]] = []
    for tests in by_file.values():
        whole = sum(took[i] for i in tests)
        pieces += [(whole, tests)] if whole <= most else [(took[i], [i]) for i in tests]
    pieces.sort(key=lambda p: (-p[0], p[1][0]))
    load, out = [0.0] * n, [0] * len(nodeids)
    for t, tests in pieces:
        k = min(range(n), key=lambda j: (load[j], j))
        load[k] += t
        for i in tests:
            out[i] = k
    return out


def make_table(runs: list[dict]) -> dict:
    """The table of these runs ({test: seconds} each); a test run more than once counts with its longest time."""
    took: dict[str, float] = {}
    for run in runs:
        for x, t in run.items():
            took[_name(x)] = max(took.get(_name(x), 0.0), float(t))
    slow = {x: round(t, 1) for x, t in sorted(took.items()) if t >= SLOW}
    rest: dict[str, list[float]] = defaultdict(list)
    for x, t in sorted(took.items()):
        if x not in slow:
            rest[_file(x)].append(t)
    every = [t for ts in rest.values() for t in ts]
    return {"tests": slow, "files": {f: round(sum(ts) / len(ts), 3) for f, ts in rest.items()},
            "other": round(sum(every) / len(every), 3) if every else 1.0}


# ---- a pytest plugin (tests/conftest.py registers it): each test's seconds --------------------------------------------
_TOOK: dict[str, float] = defaultdict(float)


def pytest_runtest_logreport(report):
    _TOOK[report.nodeid] += report.duration


def pytest_sessionfinish(session):
    out = os.environ.get("ENLENS_TEST_TIMES")
    if out and _TOOK and not hasattr(session.config, "workerinput"):   # (with pytest-xdist: the controller hears of every test)
        Path(out).write_text(json.dumps({x: round(t, 3) for x, t in sorted(_TOOK.items())}, indent=0), encoding="utf-8")


def pytest_terminal_summary(terminalreporter):
    shard = os.environ.get("ENLENS_TEST_SHARD", "").strip()
    if shard and _TOOK and not hasattr(terminalreporter.config, "workerinput"):
        times = table()
        terminalreporter.write_line(
            f"Part {shard}: {len(_TOOK)} tests, {sum(_TOOK.values()):.0f} s of tests; the table of times expected "
            f"{sum(seconds(x, times) for x in _TOOK):.0f} s (tools/shards.py)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    new = make_table([json.loads(Path(p).read_text(encoding="utf-8")) for p in sys.argv[1:]])
    old = table()
    gone = sorted((old["tests"].keys() - new["tests"].keys()) | (old["files"].keys() - new["files"].keys()))
    TABLE.write_text(json.dumps(new, indent=0, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{TABLE}: {len(new['tests'])} tests by name, {len(new['files'])} files")
    if gone:   # (faster now, renamed or removed; or a machine's file is missing)
        print(f"{len(gone)} names of the old table are not in the new one: are the files of all the machines given?")
        print("  " + "\n  ".join(gone[:20]))
