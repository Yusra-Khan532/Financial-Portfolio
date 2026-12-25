"""#873 (23 Dec 2026, B7's bisect of the head-to-head dry run): a Gold reader got a worse Learn answer than a visitor. Once the check read FinLit
Learn as the member it asks as (#2324), the Full report's paid sections joined the search and buried the pieces written for the question:
Diversified Retail's sections over the Retail Direct FAQ (BND-17), Realty's policy section over the neutral-rate FAQ (FIS-17), a REIT's "tenant
exits" over the fund-house terms (MFD-17), "Who's buying" sections over the FMCG "Who is selling" FAQ (M6-20). Now (learn/search.py):
  - a full-access read only adds to what a visitor reads: the visitor's best pieces keep the lead and the Full report's follow ...
  - ... unless a Full report piece is the genuine match: about the company the question names, or titled for it (its doc, section and heading
    hold three quarters of the question's words);
  - a documented question that is the one asked ("Questions people ask", three words at least in common and alike over both) leads, with its
    doc's next best piece after it.
Asked as a Gold reader and as a visitor, the four answers are the same and right; the Full report still leads where it is the genuine match."""
import pytest

from finlit.learn import search
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration
FOUR = {
    "BND-17": ("How can I buy government bonds through RBI Retail Direct?",
               ["State development loans and RBI Retail Direct › Questions people ask › How can I buy government bonds through RBI Retail Direct?",
                "State development loans and RBI Retail Direct › RBI Retail Direct"]),
    "FIS-17": ("How does fiscal policy affect inflation and interest rates?", ["Central bank meetings and the neutral rate › "]),
    "MFD-17": ("Is there an exit load, and when does it end?", ["Asset Management Company › "]),
    "M6-20": ("Which industries had the largest foreign institutional selling and domestic institutional buying in the last quarter?",
              ["Fast Moving Consumer Goods › Questions people ask › Who is selling and who is buying FMCG shares?"]),
}
GENUINE = {
    "What are the tenant exit risks for REITs?": "Real Estate Investment Trusts (REITs) › Risks and shocks › Tenant exits",
    "What is the company snapshot of HDFC Bank?": "Company snapshots › ",
    "What are the risks of bad loans rising for banks?": "Risks",
    "Who's buying microfinance institutions?": "Microfinance Institutions › Who's buying",
    "What were the deals, listings and exits in software products?": "Software Products › Growth drivers › Deals, listings and exits",
}


def test_how_alike_a_documented_question_is_and_how_much_a_title_covers():
    q = "How can I buy government bonds through RBI Retail Direct?"
    assert search.asked_alike(q, "How can I buy government bonds through RBI Retail Direct?") == 1.0
    assert search.asked_alike("How did TCS do in its latest quarter?", "How did they do in the latest quarter?") < 1.0
    assert search.asked_cover("What are the tenant exit risks for REITs?", "Real Estate Investment Trusts (REITs) Risks and shocks Tenant exits") == 1.0
    assert search.asked_cover(q, "Diversified Retail Company snapshots 16. JHS Svendgaard Retail Ventures") < search.GENUINE_PAID


@pg
async def test_a_gold_reader_gets_the_four_answers_a_visitor_gets(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for qid, (q, want) in FOUR.items():
            for plan in ("out", "gold"):
                got = [p["cite"] for p in await search.search(conn, q, plan, limit=6)]
                top = got[:len(want) + 1]
                for w in want:
                    assert any(w in c for c in top), (qid, plan, w, got[:3])
            visitor = [p["piece"] for p in await search.search(conn, q, "out", limit=2)]
            gold = [p["piece"] for p in await search.search(conn, q, "gold", limit=2)]
            assert gold == visitor, (qid, gold, visitor)          # a full-access read never loses the visitor's best answer


@pg
async def test_the_full_report_still_leads_where_it_is_the_genuine_match(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        for q, want in GENUINE.items():
            got = await search.search(conn, q, "gold", limit=6)
            assert got[0]["access"] == "paid" and want in got[0]["cite"], (q, [p["cite"] for p in got[:3]])
        tcs = await search.search(conn, "How did TCS do in its latest quarter?", "gold", limit=6)
        assert "Tata Consultancy Services" in tcs[0]["cite"] and "Trading - Auto Components" not in tcs[0]["cite"]   # never "latest quarter" alone
        free = await search.search(conn, "What are the tenant exit risks for REITs?", "out", limit=6)
        assert free and all(p["access"] == "free" for p in free)   # a visitor still never gets paid text
