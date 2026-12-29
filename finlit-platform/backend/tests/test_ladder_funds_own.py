"""OWN-AI B11 (the coordinator's queue, 23 Dec 2026): with no model, a ranking of one fund sub-category ("Which flexi-cap funds have the highest
5-year returns?") or one scheme named in full ("the expense ratio and exit load of Parag Parikh Flexi Cap Fund") is read from the fund list's own
route (/api/mf, Direct plan, Growth option) and described: past returns with their date, expense ratio, size, exit load. Never a pick."""
from __future__ import annotations

import pytest

from finlit.ask import ladder
from finlit.mfscreen import job as screen_job
from mfscreen_synth import build, seed
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

FLEXI = "Which flexi-cap funds have the highest 5-year returns?"


def fund(name, amc, r1, r3, r5, ter, aum, exit_=None):
    return {"code": 101, "name": name, "amc": amc, "plan": "Direct", "r1y": r1, "r3y": r3, "r5y": r5, "retDate": "2026-12-22", "ter": ter,
            "terDate": "2026-11-30", "aum": aum, "aumAsOf": "2026-09-30", "x": {"exit": exit_ or {"state": "nil", "pct": None, "days": None}}}


# ------------------------------------------------------------------------------------------------ pure
@pytest.mark.parametrize("q, want", [
    (FLEXI, {"sub": "flexi-cap", "label": "Flexi Cap", "sort": "r5y", "dir": "desc", "years": 5}),
    ("Which large cap funds have the lowest expense ratio?", {"sub": "large-cap", "label": "Large Cap", "sort": "ter", "dir": "asc", "years": 5}),
    ("What are the largest mid cap funds?", {"sub": "mid-cap", "label": "Mid Cap", "sort": "aum", "dir": "desc", "years": 5}),
    ("Top ELSS funds by 3 year return", {"sub": "elss", "label": "ELSS (Tax Savings)", "sort": "r3y", "dir": "desc", "years": 3}),
    ("What is the expense ratio and exit load of Parag Parikh Flexi Cap Fund?", {"name": "Parag Parikh Flexi Cap"}),
])
def test_a_ranking_of_one_sub_category_or_one_scheme_named_in_full_reads_the_fund_list(q, want):
    assert ladder.fund_ask(q) == want


@pytest.mark.parametrize("q", ["Which flexi-cap funds have beaten their benchmark over 5 years on rolling returns?",     # MFD-07: not held
                               "Which mutual funds hold the most of this stock?", "What did mutual funds buy and sell most last month?",
                               "Is there an exit load, and when does it end?", "Should I invest in small cap funds?", "What is an ELSS fund?",
                               "Which Nifty 50 ETF has the lowest tracking error and expense ratio?", "Has the fund manager changed recently?"])
def test_advice_a_term_this_fund_an_etf_or_a_measure_the_list_does_not_hold_does_not(q):
    assert ladder.fund_ask(q) is None


def test_the_list_says_its_order_basis_and_dates_and_never_picks_one():
    ask_ = ladder.fund_ask(FLEXI)
    got = ladder.fund_lines(ask_, {"items": [fund("Alpha Flexi Cap Fund", "Alpha Mutual Fund", 12.1, 15.2, 18.43, 0.62, 52310.4,
                                                  {"state": "read", "pct": 1, "days": 365}),
                                             fund("Beta Flexi Cap Fund", "Beta Mutual Fund", 9.0, 13.0, 16.0, 0.9, 812.0)]})
    assert got[0].startswith("- Flexi Cap funds, Direct plan, Growth option, highest 5-year return first, from FinLit's mutual fund data (AMFI NAVs")
    assert "not a recommendation" in got[0]
    assert got[1] == ("- Alpha Flexi Cap Fund (Alpha Mutual Fund): 1-year return +12.10%; 3-year return +15.20% a year; 5-year return +18.43% a year "
                      "(to 2026-12-22); expense ratio 0.62% (as of 2026-11-30); size ₹52,310 Cr (as of 2026-09-30); exit load 1% within 365 days.")
    assert got[2].endswith("size ₹812 Cr (as of 2026-09-30); no exit load.")
    assert not any(w in " ".join(got).lower() for w in ("best fund", "should", "buy"))


def test_a_named_scheme_is_matched_by_every_word_never_another_one_and_a_failed_read_or_none_is_said():
    ask_ = {"name": "Parag Parikh Flexi Cap"}
    rows = {"items": [fund("Parag Parikh ELSS Tax Saver Fund", "PPFAS Mutual Fund", 1, 2, 3, 0.6, 10),
                      fund("Parag Parikh Flexi Cap Fund", "PPFAS Mutual Fund", 10.5, 20.1, 24.0, 0.63, 98000.0)]}
    got = ladder.fund_lines(ask_, rows)
    assert got[0].startswith("- Parag Parikh Flexi Cap Fund, Direct plan, from FinLit's mutual fund data") and "finlitventures.com/funds/101" in got[0]
    assert got[1].startswith("- Parag Parikh Flexi Cap Fund (PPFAS Mutual Fund): 1-year return +10.50%")
    assert ladder.fund_lines(ask_, {"items": rows["items"][:1]}) == [
        "- FinLit's fund list holds no scheme named \"Parag Parikh Flexi Cap Fund\"; nothing is guessed (finlitventures.com/funds)."]
    assert ladder.fund_lines(ask_, None)[0].startswith("- FinLit could not read its mutual fund data right now")


# ------------------------------------------------------------------------------------------------ the whole route, as a member
@pg
async def test_a_member_gets_the_sub_categorys_funds_in_the_lists_own_order(app, ingested):  # noqa: F811
    store_ = app.state.store
    await seed(store_, build())
    assert (await screen_job.run(store_))["status"] == "ok"
    m = await signed_in(app, "funds-gold@example.com", plan="gold")
    want = (await m.get("/api/mf", params={"subs": "flexi-cap", "plan": "Direct", "sort": "r5y", "dir": "desc", "size": 8})).json()["items"]
    assert len(want) >= 3
    r, ev = await ask(m, FLEXI)
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert r.status_code == 200 and ev[-1][1]["fallback"] == "data", text[:1500]
    at = [text.find(f"- {w['name']} (") for w in want[:3]]
    assert all(x >= 0 for x in at) and at == sorted(at), (at, text[:2000])          # the list's own order: highest 5-year return first
