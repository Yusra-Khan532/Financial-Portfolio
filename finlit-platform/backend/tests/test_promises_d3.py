"""Task #839 (docs/finlit-ai/PLAN.md D3): the management promise tracker (finlit/ask/promises.py).

  1. A guidance point is read by rules: the measure, the range, the period relative to its call; two claims in one point are two; a point over
     several years, a share of the mix or an order book is kept as said but not measured.
  2. The check uses the company's reported quarters the same way for everyone: in line, above, below, not reported yet (with the quarters so far),
     never extrapolated.
  3. The nightly job writes promise_claims; GET /api/stocks/{symbol}/promises serves them with each point's quote, page and date, describe only.
"""
from __future__ import annotations

import json
from datetime import date

import pytest

from finlit.ask import promises as P
from finlit.ask.service import reads_like_advice
from test_ask import pg
from test_auth import anon, app  # noqa: F401,F811
from test_integration import ingested, store  # noqa: F401,F811

CALL = date(2026, 11, 20)        # a Q2 FY27 call


def claims(text):
    return [(c.metric, c.low, c.high, c.period) for c in P.parse_all(text, CALL)]


def test_the_call_speaks_about_the_quarter_before_it():
    assert P.call_quarter(date(2026, 11, 20)) == (2027, 2)
    assert P.call_quarter(date(2026, 2, 10)) == (2026, 3)
    assert P.call_quarter(date(2026, 5, 15)) == (2026, 4)
    assert P.call_quarter(date(2026, 8, 5)) == (2027, 1)


@pytest.mark.parametrize("text, want", [
    ("We expect revenue growth of 15-18% in FY27 with an EBITDA margin of 18% to 20%.",
     [("revenue_growth", 15.0, 18.0, "FY27"), ("opm", 18.0, 20.0, "FY27")]),
    ("Management guided to EBITDA margins of about 22% for the full year.", [("opm", 21.0, 23.0, "FY27")]),
    ("For the next year, we are aiming to have a 30% -40% growth year-on-year on sales.", [("revenue_growth", 30.0, 40.0, "FY28")]),
    ("H2 should see margins improve to at least 14%.", [("opm", 14.0, None, "H2 FY27")]),
    ("We expect revenue growth of 12% in Q3 and 15% in Q4 FY27.", [("revenue_growth", 11.0, 13.0, "Q3 FY27"), ("revenue_growth", 14.0, 16.0, "Q4 FY27")]),
    ("We are targeting approximately 40% compounded annual revenue growth between FY26 and FY30.", [("revenue_growth", 39.0, 41.0, None)]),
    ("This year we will have about 50% of turnover coming from these two segments.", [(None, 49.0, 51.0, "FY27")]),
    ("We expect the order book of ₹2,400 Cr to give visibility for the next two years.", [(None, None, None, None)]),
    # reported results are not claims (seen in real calls of Nov-Dec 2026): no forward words, or a period already over at the call
    ("PAT margin stood at 9% compared with about 9.20% in H2 FY26.", []),
    ("EBITDA margin improved sequentially from 9.8% in H2 FY26 to 15.5%.", []),
    ("We expect margins of 18% in Q1 FY27.", []),
    ("We expect PAT margin of 9% for FY27.", [(None, 8.0, 10.0, "FY27")]),
])
def test_a_guidance_point_is_read_by_rules(text, want):
    assert claims(text) == want


FIN = {"quarterly": {"pl": {
    "periodEnds": ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"],
    "rows": {"revenue": [100.0, 110.0, 120.0, 130.0, 118.0, 126.5], "operating_profit": [18.0, 20.0, 22.0, 24.0, 22.0, 24.0],
             "net_profit": [10.0, 11.0, 12.0, 13.0, 12.0, 13.0]}}}}


def test_the_reported_quarters_by_fiscal_quarter():
    qs = P.quarters_of(FIN)
    assert qs[(2026, 1)]["revenue"] == 100.0 and qs[(2027, 2)]["revenue"] == 126.5
    assert P.measure("revenue_growth", qs, [(2027, 1), (2027, 2)]) == round(100 * (244.5 / 210 - 1), 2)
    assert P.measure("opm", qs, [(2027, 2)]) == round(100 * 24 / 126.5, 2)


def test_verdicts_are_said_in_words_and_never_extrapolated():
    qs = P.quarters_of(FIN)
    ok = P.verdict(P.Claim("revenue_growth", 14.0, 16.0, "Q2 FY27"), qs)
    assert ok["verdict"] == "in line" and ok["actual"] == 15.0 and ok["detail"] == (
        "Reported revenue growth, year on year of 15.0% for Jul–Sep 2026, within the 14% to 16% management spoke of.")
    assert P.verdict(P.Claim("opm", 20.0, 22.0, "Q2 FY27"), qs)["verdict"] == "below"       # 18.97%
    assert P.verdict(P.Claim("opm", 15.0, None, "Q2 FY27"), qs)["verdict"] == "in line"      # "at least"
    assert P.verdict(P.Claim("profit_growth", 5.0, 8.0, "Q1 FY27"), qs)["verdict"] == "above"  # 20%
    nyet = P.verdict(P.Claim("revenue_growth", 15.0, 18.0, "FY27"), qs)
    assert nyet["verdict"] == "not reported yet" and "so far (Apr–Jun 2026 to Jul–Sep 2026): 16.4%" in nyet["detail"]
    assert P.verdict(P.Claim(None, None, None, "FY27"), qs)["verdict"] == "not measured"
    assert P.verdict(P.Claim("opm", 18.0, 20.0, None), qs)["verdict"] == "not measured"
    for v in (ok, nyet):
        assert not reads_like_advice(v["detail"])


@pg
async def test_the_job_writes_the_claims_and_the_route_serves_them(app, anon):  # noqa: F811
    st = app.state.store
    link = "https://example.test/D3TEST-transcript.pdf"
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM promise_claims WHERE symbol = 'D3TEST'")
        await conn.execute("DELETE FROM doc_articles WHERE symbol = 'D3TEST'")
        await conn.execute("DELETE FROM document_pages WHERE symbol = 'D3TEST'")
        await conn.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'D3TEST', 'Call transcript', 't', $2, '[\"p1\"]'::jsonb)",
                           link, date(2026, 8, 5))
        art = {"sections": {"guidance": [{"point": "Management expects revenue growth of 14% to 16% in Q2 FY27.", "page": 7,
                                          "quote": "we expect revenue growth of 14 to 16 percent in the second quarter"},
                                         {"point": "We expect the order book to give visibility for two years.", "page": 8, "quote": "order book gives visibility"}],
                            "margins": [{"point": "EBITDA margin should be about 19% next quarter.", "page": 9, "quote": "margin should be about 19%"}]}}
        await conn.execute("INSERT INTO doc_articles (link, symbol, kind, filed, status, article) VALUES ($1, 'D3TEST', 'Call transcript', $2, 'ok', $3::jsonb)",
                           link, date(2026, 8, 5), json.dumps(art))
        await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ('D3TEST', 'consolidated', 'financials', $1, 'e', now()) "
                           "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body", json.dumps(FIN))
    try:
        res = await P.run(st)
        assert res["status"] == "ok" and res["claims"] >= 3
        r = await anon.get("/api/stocks/d3test/promises")
        b = r.json()
        assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=600" and "not investment advice" in b["disclaimer"]
        by = {c["point"]: c for c in b["claims"]}
        rev = by["Management expects revenue growth of 14% to 16% in Q2 FY27."]
        assert (rev["verdict"], rev["actual"], rev["page"], rev["filed"]) == ("in line", 15.0, 7, "2026-08-05")
        assert rev["quote"] == "we expect revenue growth of 14 to 16 percent in the second quarter"
        assert by["EBITDA margin should be about 19% next quarter."]["verdict"] == "in line"      # Q2 FY27 at 18.97%
        assert by["We expect the order book to give visibility for two years."]["verdict"] == "not measured"
        assert b["counts"]["in line"] == 2 and b["measured"] == 2
        assert (await anon.get("/api/stocks/NOPE/promises")).json()["claims"] == []
    finally:
        async with st.pool.acquire() as conn:
            await conn.execute("DELETE FROM promise_claims WHERE symbol = 'D3TEST'")
            await conn.execute("DELETE FROM doc_articles WHERE symbol = 'D3TEST'")
            await conn.execute("DELETE FROM document_pages WHERE symbol = 'D3TEST'")
            await conn.execute("DELETE FROM snapshots WHERE symbol = 'D3TEST'")
