"""Task #811 (FinLit AI plan D4): the connection map: company -> industry from the classification; company -> raw material, customer group, policy,
indicator from the company's own filing pages by a fixed lexicon (kept at two pages or more, with the exact sentences and their pages); industry
links summed over its companies; rebuilt nightly by rules, no model; public reads."""
from datetime import date

import pytest

from finlit import connections as C
from test_auth import anon, app  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_ownvec_759 import _clean

pg = pytest.mark.integration


def test_the_lexicon_finds_whole_words_with_their_sentence():
    got = C.found_in("Margins fell as crude oil prices rose sharply. Sales to Indian Railways grew 20%. GST collections rose.")
    assert got[("raw_material", "crude_oil")] == "Margins fell as crude oil prices rose sharply."
    assert got[("customer", "railways")] == "Sales to Indian Railways grew 20%." and ("policy", "gst") in got
    assert C.found_in("The coalition partners met; a copperplate signature.") == {}            # whole words only: not coal, not copper


def test_a_link_needs_two_pages_and_keeps_two_sentences_and_industries_need_two_companies():
    b = C.Builder()
    b.add("ONGC", "l1", "Results filing", date(2026, 10, 1), 3, "Crude oil prices fell.")
    b.add("ONGC", "l1", "Results filing", date(2026, 10, 1), 3, "Crude oil again on the same page.")
    assert b.links() == []                                                                       # one page only
    b.add("ONGC", "l2", "Call transcript", date(2026, 10, 9), 7, "We watch crude oil closely.")
    b.add("ONGC", "l2", "Call transcript", date(2026, 10, 9), 8, "Crude oil was volatile.")
    (sym, kind, term, pages, ev), = b.links()
    assert (sym, kind, term, pages) == ("ONGC", "raw_material", "crude_oil", 3) and len(ev) == 2 and ev[0] == {
        "document": "Results filing", "filed": "2026-10-01", "page": 3, "link": "l1", "quote": "Crude oil prices fell."}
    inds = C.industry_links([("ONGC", "raw_material", "crude_oil"), ("OIL", "raw_material", "crude_oil"), ("TCS", "raw_material", "crude_oil")],
                            {"ONGC": "Oil", "OIL": "Oil", "TCS": "IT"})
    assert inds == [("Oil", "raw_material", "crude_oil", 2, ["OIL", "ONGC"])]


@pg
async def test_the_nightly_build_and_the_public_reads(app, anon):  # noqa: F811
    store_ = app.state.store
    await _clean(store_)
    async with store_.pool.acquire() as conn:
        await conn.execute("DELETE FROM connections")
        await conn.execute("DELETE FROM company_classification WHERE symbol IN ('LT', 'ULTRACEMCO')")
        for sym, ind in (("LT", "Construction"), ("ULTRACEMCO", "Cement & Cement Products")):
            await conn.execute("INSERT INTO company_classification (symbol, industry, source, rule_version) VALUES ($1, $2, 'test', 1)", sym, ind)
    pages = [("https://test811/lt", "LT", "Call transcript", date(2026, 10, 20), ["Orders from Indian Railways rose; the railway board placed two orders.",
              "Steel prices and copper costs eased.", "Indian Railways remains a large customer.", "Copper prices were steady."]),
             ("https://test811/ultra", "ULTRACEMCO", "Results filing", date(2026, 10, 21), ["Pet coke and coal costs fell.", "Coal prices are watched every quarter.",
              "The monsoon delayed demand."])]
    async with store_.pool.acquire() as conn:
        for link, sym, kind, filed, texts in pages:
            # each passage's document first (doc_passages.link references document_pages since main's foreign key)
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, filed, pages) VALUES ($1, $2, $3, $4, '[]') ON CONFLICT (link) DO NOTHING",
                               link, sym, kind, filed)
            for i, t in enumerate(texts, 1):
                await conn.execute("INSERT INTO doc_passages (link, symbol, kind, filed, page, part, text) VALUES ($1, $2, $3, $4, $5, 0, $6)", link, sym, kind, filed, i, t)
    assert await C.has_work(store_) is True
    res = await C.run(store_, max_minutes=5)
    assert res["status"] == "ok" and res["companyLinks"] >= 3 and res["classified"] >= 2
    lt = (await anon.get("/api/connections/company/LT")).json()
    assert {x["term"] for x in lt["links"]["customer"]} == {"railways"} and lt["links"]["customer"][0]["pages"] == 2
    assert lt["links"]["customer"][0]["evidence"][0]["quote"].startswith("Orders from Indian Railways rose")
    assert {x["term"] for x in lt["links"]["raw_material"]} == {"copper"}                       # steel on one page only: not kept
    assert lt["links"]["industry"][0]["term"] == "Construction" and "not investment advice" in lt["note"]
    coal = (await anon.get("/api/connections/term/raw_material/coal")).json()
    assert [c["symbol"] for c in coal["companies"]] == ["ULTRACEMCO"] and coal["label"] == "Coal"
    assert (await anon.get("/api/connections/term/raw_material/unobtainium")).status_code == 404
    assert "raw_material" in (await anon.get("/api/connections/terms")).json()
    assert await C.has_work(store_) is False
    async with store_.pool.acquire() as conn:
        await conn.execute("DELETE FROM company_classification WHERE source = 'test'")
