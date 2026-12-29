"""OWN-AI B13 (the coordinator's queue, 23 Dec 2026): with no model, a list of ETFs on one index or kind ("Which Nifty 50 ETF has the lowest
expense ratio?" ETF-06, "Which ETFs give exposure to the Nasdaq 100 from India?" ETF-10) is read from the ETF page's own list route (/api/etf)
and described. Tracking error is pointed to each ETF's page, never guessed; never which to buy."""
from __future__ import annotations

import pytest

from finlit.ask import ladder
from test_etf import api, store  # noqa: F401  (fixtures: the real list route on 17 real ETFs)

SIX = "Which Nifty 50 ETF has the lowest tracking error and expense ratio?"
TEN = "Which ETFs give exposure to the Nasdaq 100 from India?"


def etf(sym, name, **kw):
    return {"symbol": sym, "name": name, "fundHouse": kw.pop("house", "Alpha Mutual Fund"), "priceDate": "2026-12-22", **kw}


@pytest.mark.parametrize("q, want", [
    (SIX, {"category": "nifty50", "q": "", "label": "Nifty 50", "sort": "ter", "order": "asc", "years": 1, "tracking": True}),
    (TEN, {"category": "intl", "q": "nasdaq 100", "label": "Nasdaq 100", "sort": "turnover", "order": "desc", "years": 1, "tracking": False}),
    ("Which gold ETFs are most traded?", {"category": "gold", "q": "", "label": "Gold", "sort": "turnover", "order": "desc", "years": 1, "tracking": False}),
    ("Top Nifty Bank ETFs by 3 year return", {"category": "bank", "q": "", "label": "Bank", "sort": "cagr3y", "order": "desc", "years": 3, "tracking": False}),
    ("Which Nifty Next 50 ETFs are cheapest?", {"category": "next50", "q": "", "label": "Nifty Next 50", "sort": "ter", "order": "asc", "years": 1,
                                                "tracking": False}),
])
def test_a_list_of_etfs_on_one_index_or_kind_reads_the_etf_list_sorted_as_asked(q, want):
    assert ladder.etf_ask(q) == want


@pytest.mark.parametrize("q", ["Compare gold ETFs, gold funds and sovereign gold bonds.", "What is the difference between an ETF and an index fund?",
                               "What are smart-beta or factor ETFs (momentum, low volatility, quality)?", "Should I buy a Nifty 50 ETF?",
                               "What are the largest ETFs in the world by assets?", "Why is this ETF trading at a 5% premium to its NAV?",
                               "How liquid is this ETF (volume, bid-ask spread, market makers)?", "What are spot Bitcoin ETFs, and how much money has gone into them?"])
def test_a_comparison_a_term_this_etf_advice_or_no_index_named_does_not(q):
    assert ladder.etf_ask(q) is None


def test_the_list_says_its_order_and_dates_points_tracking_error_to_the_etfs_page_and_never_picks_one():
    got = ladder.etf_lines(ladder.etf_ask(SIX), {"asOf": "2026-12-22", "items": [
        etf("NIFTYBEES", "Nippon India ETF Nifty 50 BeES", ter=0.04, terDate="2026-12-01", ret1y=9.5, cagr3y=12.25, avgTurnover=2.5e9, premium=0.03,
            navDate="2026-12-19"),
        etf("SETFNIF50", "SBI Nifty 50 ETF", house="SBI Mutual Fund")]})
    assert got[0].startswith("- Nifty 50 ETFs listed in India, lowest expense ratio first, from FinLit's ETF data (exchange prices, AMFI NAVs and "
                             "expense ratios, as of 2026-12-22)") and "not a recommendation" in got[0]
    assert got[1] == ("- Nippon India ETF Nifty 50 BeES (NIFTYBEES, Alpha Mutual Fund): expense ratio 0.04% (as of 2026-12-01); 1-year return +9.50%; "
                      "3-year return +12.25% a year; about ₹250.00 Cr traded a day; price +0.03% against its NAV of 2026-12-19 (prices to 2026-12-22).")
    assert got[2] == "- SBI Nifty 50 ETF (SETFNIF50, SBI Mutual Fund): no figure held yet (prices to 2026-12-22)."
    assert got[3].startswith("- Tracking error against the index is worked out on each ETF's own page (for example finlitventures.com/etfs/NIFTYBEES)")
    assert not any(w in " ".join(got).lower() for w in ("should", "best etf", "buy"))


def test_words_within_international_keep_only_etfs_whose_name_carries_them_and_none_or_a_failed_read_is_said():
    ask_ = ladder.etf_ask(TEN)
    rows = {"items": [etf("MON100", "Motilal Oswal Nasdaq 100 ETF"), etf("MASPTOP50", "Mirae Asset S&P 500 Top 50 ETF"), etf("HNGSNGBEES", "Nippon Hang Seng BeES")]}
    got = ladder.etf_lines(ask_, rows)
    assert [x.split(" (")[0] for x in got[1:]] == ["- Motilal Oswal Nasdaq 100 ETF"]
    assert [x.split(" (")[0] for x in ladder.etf_lines(ladder.etf_ask("Which S&P 500 ETFs are listed in India?"), rows)[1:]] == ["- Mirae Asset S&P 500 Top 50 ETF"]
    assert ladder.etf_lines(ask_, {"items": rows["items"][1:], "universe": 369}) == [
        "- FinLit's ETF list holds no ETF named for the Nasdaq 100 among the 2 it gave in this group (names and symbols checked); nothing is "
        "guessed (finlitventures.com/etfs)."]
    assert ladder.etf_lines(ask_, None)[0].startswith("- FinLit could not read its ETF data right now")


def test_etf10_the_nasdaq_q50_is_said_as_a_different_index_and_an_empty_read_never_says_none_exists():
    """ETF-10 (the coordinator, 23 Dec 2026): the rung said "holds no Nasdaq 100 ETF" while Learn's B58 names MON100. The dry run's list was
    empty (no ETFs loaded): that is said as this read, never as no such ETF. MONQ50 tracks the Nasdaq Q-50 (B58): said, not listed as a
    Nasdaq 100 ETF. A short display name without the index is found by its symbol."""
    ask_ = ladder.etf_ask(TEN)
    rows = {"universe": 369, "items": [etf("MONQ50", "Motilal Oswal Nasdaq Q 50 ETF"), etf("MON100", "MOTILAL OS N100 ETF"),
                                       etf("MAFANG", "Mirae Asset NYSE FANG+ ETF")]}
    got = ladder.etf_lines(ask_, rows)
    assert [x.split(" (")[0] for x in got[1:-1]] == ["- MOTILAL OS N100 ETF"]                       # by its symbol, MON100
    assert got[-1] == "- Motilal Oswal Nasdaq Q 50 ETF (MONQ50) tracks the Nasdaq Q-50, a different index from the Nasdaq 100; it is left out."
    empty = ladder.etf_lines(ask_, {"items": [], "universe": 0})
    assert empty == ["- FinLit's ETF list holds no ETFs in this read (the list may still be loading), so none is listed here; nothing is "
                     "guessed. The full list is at finlitventures.com/etfs."]
    assert all(ladder._NOT_HELD_LINE.match(x) for x in empty)
    assert "holds no Nasdaq 100 ETF" not in " ".join(empty)


# ------------------------------------------------------------------------------------------------ against the real list route
class _Shim:
    """The member gateway's json(), served by the real ETF list route (test_etf.py's 17 real ETFs)."""
    def __init__(self, client):
        self.client, self.calls = client, []

    async def json(self, path, params=None, *, subject="That", **kw):
        self.calls.append((path, dict(params or {})))
        r = await self.client.get(path, params=params)
        assert r.status_code == 200, r.text
        return r.json()


async def test_the_read_asks_the_real_list_route_and_answers_in_its_own_order(api):  # noqa: F811
    gw = _Shim(api)
    ask_ = ladder.etf_ask("Which Nifty 50 ETFs are most traded?")
    lines = await ladder.etf_read(gw, ask_)
    want = (await api.get("/api/etf", params={"category": "nifty50", "sort": "turnover", "order": "desc", "limit": 8})).json()["items"]
    assert gw.calls == [("/api/etf", {"category": "nifty50", "sort": "turnover", "order": "desc", "limit": 8})]
    assert want and "NIFTYBEES" in {w["symbol"] for w in want}
    assert [x.split(", ")[0].split(" (")[-1] for x in lines[1:]] == [w["symbol"] for w in want]        # the route's own order, every ETF it gave
    assert lines[1 + [w["symbol"] for w in want].index("NIFTYBEES")].startswith("- ") and "1-year return -11.07%" in " ".join(lines)
    gold = await ladder.etf_read(gw, ladder.etf_ask("Which gold ETFs are most traded?"))
    assert gold[0].startswith("- Gold ETFs listed in India, most traded first") and len(gold) > 1


def test_every_nothing_found_or_failed_read_line_of_funds_ipos_and_etfs_is_the_uncounted_honest_reply():
    lines = (ladder.etf_lines(ladder.etf_ask(TEN), {"items": []}) + ladder.etf_lines(ladder.etf_ask(TEN), None)
             + ladder.fund_lines({"name": "Nothing Here"}, {"items": []}) + ladder.fund_lines(ladder.fund_ask("Which flexi-cap funds have the highest 5-year returns?"), {"items": []})
             + ladder.fund_lines({"name": "X"}, None)
             + ladder.ipo_lines({"kind": "one", "name": "Nothing"}, {"items": []}) + ladder.ipo_lines({"kind": "soon", "week": True, "sme": False}, {"items": []})
             + ladder.ipo_lines({"kind": "after", "sme": False}, {"items": []}) + ladder.ipo_lines({"kind": "one", "name": "X"}, None))
    assert len(lines) == 9 and all(ladder._NOT_HELD_LINE.match(x) for x in lines), [x for x in lines if not ladder._NOT_HELD_LINE.match(x)]
