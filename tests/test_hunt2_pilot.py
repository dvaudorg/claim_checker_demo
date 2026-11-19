"""Hunt phase 2, the pilot (tests/test_pilot_journey.py): what the state machine found, as plain tests.

Each test asserts what a person should see. The ones that failed on the code as it was are fixed; a test marked
`xfail(strict=True, reason="FOUND-n: ...")` is a fault the machine found that is not fixed here (the strict mark makes
the fix show up as a failure to remove the mark)."""
import json
import zipfile
import xml.etree.ElementTree as ET

import pytest

from enlens_claims import claimcheck, ingest, qdpx

NS = {"q": qdpx.NS}
FILL = " The survey team walked the coast every morning and wrote down what they saw in plain words."


class _Reader:
    """Stands in for Claude: it reads one sentence of each topic and quotes it."""
    name = "anthropic"

    def complete(self, kind, system, user, model, payload=None):
        if kind not in ("check", "reread"):
            return json.dumps({"terms": []})
        topic = "kelp" if "kelp" in payload["claim"].lower() else "gull"
        evidence = [{"passage": i, "verdict": "supports", "confidence": 0.9, "quote": f"{topic} numbers rose clearly"}
                    for i, p in enumerate(payload["passages"], 1) if f"{topic} numbers rose clearly" in p["text"]]
        return json.dumps({"evidence": evidence, "rationale": "stand-in"})


def _split_check_in(ws, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    (folder / "bay.txt").write_text("Notes from the bay side\n\nkelp numbers rose clearly. gull numbers rose clearly."
                                    + FILL * 2, encoding="utf-8")
    plan = ingest.adding_access(ws, "cloud")
    ingest.ingest(ws, [folder], ai_access=plan["ai_access"], set_default=plan["set_default"])
    parts = ["Kelp numbers rose clearly in the bay.", "Gull numbers rose clearly in the bay."]
    return claimcheck.check_hypothesis(ws, " ".join(parts), _Reader(), "stand-in", k=15, per_doc=5, expand=False,
                                       parts=parts, terms=[[], []])


def _selection_lines(path) -> list[str]:
    root = ET.fromstring(zipfile.ZipFile(path).read("project.qde"))
    return [sel.find("q:Description", NS).text.splitlines() for sel in root.iter(f"{{{qdpx.NS}}}PlainTextSelection")
            if sel.find("q:Coding", NS) is not None and sel.find("q:Description", NS) is not None]


def test_the_qdpx_numbers_the_parts_of_a_split_hypothesis_as_the_result_page_does(ws, tmp_path):
    """A hypothesis checked in two parts: the page, the CSV and the Excel file call them part 1 and part 2 of 2. The
    `.qdpx` called them "Part 2 of 2" and "Part 3 of 2" (it numbered from one more than they are)."""
    hid = _split_check_in(ws, tmp_path)
    out = tmp_path / "project.qdpx"
    qdpx.export_project(ws, out)
    labels = sorted(lines[1] for lines in _selection_lines(out) if len(lines) > 1 and lines[1].startswith("Part "))
    assert [x.split(":")[0] for x in labels] == ["Part 1 of 2", "Part 2 of 2"], labels
    assert [p["part"] for p in claimcheck.hypothesis_result(ws, hid)["parts"]] == [1, 2]


def test_the_machine_program_that_found_it_passes_now():
    """The program Hypothesis printed for the same fault (a split hypothesis with an excerpt in each part, then the
    views compared), pasted as it was."""
    from test_pilot_journey import PilotJourney

    state = PilotJourney()
    try:
        state.corpus(stances=('for', 'for', 'for'), first_docs=[('𝔘nicode field notes', (('kelp', '𝔘 ', True, False, 0),), 'txt-lf'),
                     ('𝔘nicode field notes', (('kelp', '𝔘 ', True, False, 0),), 'txt-lf')], via='server', refusal_via='server',
                     verdict='supports', place='first', mark=False)
        state.inv1_page_matches_model()
        state.inv2_list_matches_page()
        state.inv3_connector_list()
        state.inv4_other_views()
    finally:
        state.teardown()
