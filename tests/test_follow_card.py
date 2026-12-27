"""The card on a codebook's page that asks whether your labels follow a colleague's renames and merges: it names the colleague, and goes
when it is answered."""
from __future__ import annotations

import pytest
from _views import needs_node, run_views
from test_codebook_merge import _edit, _set, shared_codebook  # noqa: F401  (fixture)
from test_shared_projects import anna_and_ben  # noqa: F401  (fixture)

from enlens_claims import people, profile
from enlens_claims.gui import api_owner

CARD = r"""
const CB = "/api/projects/Study/codebooks/repair";
for (const [name, press] of [["follow", "Follow"], ["keep", "Keep mine"]]) {
  await scenario(name, async (t) => {
    let offer = { name: "repair", from: { id: "pben", name: "Ben Okafor" }, events: [{ op: "rename", from: "Mending", to: "Repair" }], labels: 3 };
    t.state({ settings: { backend: "claude_code" } });
    t.answer(`GET ${CB}`, { codebook: { name: "repair", title: "Repair", label: "code", where: "project", editable: true, directional: false,
      used: { labels: 0, checks: 0 }, groups: [], codes: [] } });
    t.answer(`GET ${CB}/offer`, () => ({ offer }));
    t.answer(`POST ${CB}/follow`, () => { offer = null; return { codebook: {}, offer: null }; });
    t.answer("GET /api/projects/Study/sharing/codebook/repair", { shared: false });
    t.answer("GET /api/projects/Study/shared-folder", { folder: null });
    t.answer("GET /api/projects/Study/sync-poller", t.fail(404, "none"));
    await t.render("views/codebooks.js", "renderCodebook", ["repair"]);
    await t.settle();
    const asked = t.text(t.view.querySelector(".cb-offer"));
    await t.click(press);
    await t.settle();
    return { asked, left: t.text(t.view.querySelector(".cb-offer")) };
  });
}
"""


@needs_node
def test_the_card_goes_when_it_is_answered(tmp_path):
    got = run_views(CARD, tmp_path)
    for name in ("follow", "keep"):
        assert "Ben renamed Mending to Repair. Follow for your 3 labels?" in got[name]["asked"], got
        assert got[name]["left"] == "", got


@pytest.mark.parametrize("known", [True, False], ids=["", "nobody knows the name"])
def test_the_card_gets_the_colleagues_name(shared_codebook, known):  # noqa: F811
    """The page got the id alone and wrote it where the name belongs."""
    anna, ben = shared_codebook
    with anna:
        profile.add_label(anna.ws, "water", anna.ws.scalar("SELECT passage_id FROM passages ORDER BY passage_id LIMIT 1"), "A")
    with ben:
        _edit(ben.ws, "water", _set("code", "A", "Water use"))
    anna.bring_in(ben.send())
    with anna:
        if not known:
            with anna.ws.connect() as cx:
                cx.execute("DELETE FROM people WHERE person_id=?", (ben.id,))
        name = people.names(anna.ws).get(ben.id)
        assert bool(name) == known
        assert api_owner._offer(anna.ws, "water")["from"] == ({"id": ben.id, "name": name} if known else None)
