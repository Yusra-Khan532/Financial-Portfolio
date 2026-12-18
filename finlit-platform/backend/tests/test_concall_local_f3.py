"""FinLit AI plan F3: the Concall Monitor's summary without the model key is made from the document's checked article or its own sentences
(concall/local.py), in the same page-cited shape, instead of the 503 "AI summaries are not switched on yet"."""
import dataclasses

import pytest

from finlit.concall import api as A, local as CL, service as S
from test_auth import app, signed_in  # noqa: E402,F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: E402,F401  (fixtures)


def test_a_checked_article_becomes_page_cited_headings():
    art = {"sections": {"guidance": [{"point": "We expect margins to stay in a range of 20 to 22 percent.", "page": 2}],
                        "capex": [{"point": "We plan to spend 1,200 crore rupees this year", "page": 2}], "risks": []}}
    t = CL.from_article(art, "Call transcript")
    assert t == ("## Guidance and outlook\n- We expect margins to stay in a range of 20 to 22 percent. (p. 2)\n"
                 "## Capex, capacity and new products or markets\n- We plan to spend 1,200 crore rupees this year. (p. 2)")
    assert A.is_sectioned(t)
    assert CL.from_article({"sections": {}}, "Call transcript") == ""


TRANSCRIPT = ["Reliance Industries earnings call, Q2 FY27. Revenue for the quarter grew 14 percent year on year to 4,820 crore rupees, driven by volumes in the specialty segment.",
              "We expect margins to stay in a range of 20 to 22 percent for the rest of the year, subject to crude oil prices. "
              "On capital expenditure, we plan to spend 1,200 crore rupees this year on the new Dahej expansion, funded largely from internal accruals."]


@pytest.mark.integration
async def test_without_the_model_key_a_member_gets_the_documents_own_sentences_not_an_error(app, monkeypatch):
    from finlit.ask import docstore
    from test_concall_278 import LETTERS, _seed
    await _seed(app)

    async def pages_of(link):
        return [p.replace("{up}", "November 30, 2026") for p in LETTERS.get(link, ["No call."])]

    await S.run(app.state.store, pages_of=pages_of)
    link = "https://nsearchives.nseindia.com/corporate/RELIANCE_tr.pdf"
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM concall_summaries WHERE link = $1", link)
    assert await docstore.put_pages(app.state.store, link, "RELIANCE", "Call transcript", "Transcript", None, TRANSCRIPT)
    A._local.clear()

    async def never(*a, **k):
        raise AssertionError("the model was asked")
    monkeypatch.setattr(A, "_write_summary", never)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="")
    m = await signed_in(app, "cc-f3@example.com", plan="gold")
    r = await m.post("/api/concalls/summary", json={"link": link})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["local"] is True and body["note"].startswith("Written from the document's own sentences")
    assert body["text"].startswith("## ") and "1,200 crore rupees" in body["text"] and "(p. 2)" in body["text"]
    assert body["used"] == 0                                                                  # no model asked: no allowance used
    async with app.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM concall_summaries WHERE link = $1", link) == 0   # not stored: a model summary comes once the key is set
