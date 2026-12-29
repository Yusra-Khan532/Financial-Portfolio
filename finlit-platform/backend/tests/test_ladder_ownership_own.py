"""OWN-AI (run 6 of the answer check, 23 Dec 2026): with no model, a question that names an index FinLit keeps, a holder and an ownership change
reads FinLit's shareholding screen (task #561, GET /api/ownership/screen) with its own conditions and quarters: T2, T4 and Q9 of the
head-to-head, which got "not held" because only the model's screen_shareholding tool read the screen."""
from __future__ import annotations

import pytest

from test_holdings_screen_561 import seed
from test_integration import store  # noqa: F401  (fixture)
from test_ask import pg

from finlit.ask import ladder
from finlit.mcp.gateway import Gateway

T2 = ("Which Nifty 50 stocks saw mutual fund ownership rise by more than 1 percentage point and FPI ownership fall by more than 1 percentage point "
      "between June and September 2026?")
T4 = "How did FII ownership change in each Nifty IT stock between June and September 2026?"
Q9 = "Which Nifty 500 companies saw promoter pledging rise by more than 5 percentage points in the latest quarter?"


def test_the_screen_a_question_asks():
    assert ladder.ownership_ask(T2) == {"index": "NIFTY50", "show": "dii,fii", "where": "mf>1,fii<-1", "from": "Jun 2026", "to": "Sep 2026"}
    assert ladder.ownership_ask(T4) == {"index": "NIFTYIT", "show": "fii", "where": "", "from": "Jun 2026", "to": "Sep 2026"}
    assert ladder.ownership_ask(Q9) == {"index": "NIFTY500", "show": "pledge", "where": "pledge>5"}
    assert ladder.ownership_ask("Did DIIs raise their stake in Nifty Pharma companies by over 2% from March to June 2026?")["where"] == "dii>2"
    assert ladder.ownership_ask("Which Bank Nifty stocks saw promoter holding fall?")["index"] == "NIFTYBANK"
    for q in ("Have FIIs or mutual funds been buying or selling this stock?", "How far is the Nifty from its all-time high?",
              "What is the FII holding in Infosys?", "Which Nifty 50 stocks rose most this week?"):
        assert ladder.ownership_ask(q) is None, q


SCREEN = {"index": {"code": "NIFTY50", "name": "NIFTY 50", "members": 50}, "quarters": {"compared": "Jun 2026 to Sep 2026"},
          "conditions": ["FII/FPI fell more than 1 pt"], "notApplied": [{"condition": "Mutual funds rose more than 1 pt", "why": "Mutual funds alone are not stored."}],
          "columns": {"fii": "Foreign institutions (FII/FPI)", "dii": "Domestic institutions (DII: mutual funds, insurers, banks, pension funds)"},
          "checked": 49, "matched": 2, "matches": [{"symbol": "HDFCBANK", "name": "HDFC Bank Ltd", "fii": [41.83, 39.4, -2.43], "dii": [30.1, 32.0, 1.9]},
                                                    {"symbol": "ITC", "name": "ITC Ltd", "fii": [40.0, 38.8, -1.2], "dii": "no figure: not on file"}],
          "acrossTheIndex": {"fii": {"companies": 49, "rose": 20, "fell": 27, "unchanged": 2, "medianChangePts": -0.31}},
          "noData": [{"reason": "no filing / new listing: first filing Sep 2026", "count": 1, "symbols": ["NEWCO"]}],
          "source": "Each company's quarterly shareholding pattern filed with the exchanges", "asOf": "shareholding filings for the quarter ended Sep 2026",
          "notes": ["Index members: the NIFTY 50 as NSE Indices lists it today; FinLit keeps today's list only.", "Not investment advice."]}


def test_the_screens_answer_as_lines_with_what_it_could_not_check_and_its_source():
    lines = ladder.ownership_lines(SCREEN)
    assert lines[0] == "FinLit's shareholding screen of the NIFTY 50 (50 companies as listed today), Jun 2026 to Sep 2026:"
    assert "- HDFC Bank Ltd (HDFCBANK): FII/FPI 41.83% → 39.40% (−2.43 pts); DII 30.10% → 32.00% (+1.90 pts) (finlitventures.com/stocks/HDFCBANK)" in lines
    assert any(x.startswith("- ITC Ltd (ITC): FII/FPI 40.00% → 38.80% (−1.20 pts); DII: no figure") for x in lines)
    assert "- Not applied: Mutual funds rose more than 1 pt. Mutual funds alone are not stored." in lines
    assert any("rose at 20, fell at 27, unchanged at 2 of 49 companies; median change −0.31 pts" in x for x in lines)
    assert any(x.startswith("- Not checked: 1 (no filing / new listing") and "NEWCO" in x for x in lines)
    assert lines[-1].startswith("Source: Each company's quarterly shareholding pattern") and "today's list only" in lines[-1]
    none = dict(SCREEN, matches=[], matched=0)
    assert "- No company met them (49 checked)." in ladder.ownership_lines(none)


@pytest.fixture
async def site(store):  # noqa: F811
    from finlit.api import create_app
    from test_integration import make_settings
    await seed(store)
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        yield app


@pg
async def test_t2_and_q9_are_answered_from_the_stored_filings_with_no_model(site):
    gw = Gateway(site, "test", "127.0.0.1")
    try:
        got = await ladder.no_model(gw, T2, intro=ladder.DATA_INTRO_NO_MODEL)
        t = got["text"]
        assert got["rung"] == "data", t
        assert "FinLit's shareholding screen of the NIFTY 50" in t and "Jun 2026 to Sep 2026" in t
        assert "HDFCBANK Ltd (HDFCBANK): FII/FPI 41.83% → 39.40% (−2.43 pts)" in t
        assert "Not applied: Mutual funds rose more than 1 pt" in t and "NEWCO" in t and "Source: Each company's quarterly shareholding" in t
        got = await ladder.no_model(gw, "Which Nifty IT companies saw promoter pledging rise by more than 5 percentage points in the latest quarter?",
                                    intro=ladder.DATA_INTRO_NO_MODEL)
        assert got["rung"] == "data" and "(INFY): Promoter shares pledged" in got["text"], got["text"]
    finally:
        await gw.aclose()
