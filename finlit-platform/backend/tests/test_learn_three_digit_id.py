"""B100 is the first concept doc with a three-digit id (the coordinator, 26 Dec 2026: "B100, if you show that listing order, sitemap, search and
page address work with three digits"). Each place a doc id or its address is used, checked on a fresh seed: the hub lists B100 after B99 in its
group (never between B10 and B11, as a sort on the id as text would), its page opens at its address, the sitemap carries the address, Learn
search finds its pieces under its id, and the doc finder ranks it for its own words."""
import pytest

from finlit.learn import api as learn_api, content, pack, search, site
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration
PATH = "/learn/economy/company-statements-for-beginners"


def test_the_whole_market_group_lists_b100_after_b99():
    ids = dict(content.ECON_GROUPS)["Whole market"]
    assert ids.index("B100") == ids.index("B99") + 1 and content.GROUP_OF["B100"] == "Whole market"
    assert pack.doc("B100")["path"] == PATH


def test_the_doc_finder_ranks_b100_for_its_own_words():
    for words in ("company statements for beginners", "roe vs roce", "cash flow statement"):
        assert any(r.get("to") == PATH for r in learn_api.rank_docs(words, [])[:3]), words


@pg
async def test_b100_opens_at_its_address_is_in_the_sitemap_and_in_search(app):  # noqa: F811
    got = await _seed(app.state.store)
    assert got["held"] == 0
    async with new_client(app) as c:
        hub = (await c.get("/api/learn/hub")).json()
        whole = next(g for g in hub["economy"] if g["group"] == "Whole market")
        tos = [x["to"] for x in whole["docs"]]
        assert tos.index(PATH) == tos.index("/learn/economy/saving-investing-risk-and-return") + 1
        doc = (await c.get("/api/learn/doc", params={"path": PATH})).json()
        assert doc["doc_id"] == "B100" and doc["title"].startswith("Company statements for beginners")
    assert PATH in {p for p, _ in await site.sitemap_paths(app.state.store)}
    async with app.state.store.pool.acquire() as conn:
        top = await search.search(conn, "What is ROE, and what is ROCE?", "free", limit=6)
    assert top[0]["doc_id"] == "B100" and top[0]["link"].startswith(PATH)
