"""M9 Q3 (the owner's 25 Dec member run; the coordinator's train-36 queue, item 1): "Is Asian Paints expensive right now compared with its own
history and its peers?" No card answered it: the value card read "expensive ... compared with its own 10-year average P/E" but not "its own
history and its peers", which names no measure. The run's FIX: the P/E against its own past (the five-year median) and a table with its peers.
The card now reads "expensive", "valuation" or "valued" against the company's history and/or its peers as P/E against both: the P/E now, each
year held with their average and the distance from it, and the peers' P/E side by side. It never says expensive or cheap; "undervalued",
"overvalued", "cheap", "should I buy" stay views (no card). Made-up figures."""
from __future__ import annotations

import pytest

from finlit.ask import valuecards as V
from test_value_cards import RAT, _ratios, _stock
from test_ask import FakeGateway

Q3 = "Is Asian Paints expensive right now compared with its own history and its peers?"
WORDINGS = [Q3,
            "How does Asian Paints' valuation compare with its own past and with its peers?",
            "Asian Paints valuation versus its history and its peers",
            "Is Asian Paints expensive compared with its peers and its own past?",
            "Is Asian Paints richly valued relative to its history and its competitors?",
            "How expensive is Asian Paints against its own history and its peers?"]


@pytest.mark.parametrize("q", WORDINGS)
def test_the_owners_wording_and_five_others_are_read(q):
    assert V.asks_value(q) == "valuation"


@pytest.mark.parametrize("q", ["Is Asian Paints undervalued compared with its history?", "Is Asian Paints cheap against its peers?",
                               "Should I buy Asian Paints, is it expensive against its peers?", "Which paint stock is the most expensive?",
                               "Is the Nifty expensive compared with its history?", "Is Asian Paints expensive?"])
def test_views_markets_lists_and_no_basis_stay_out(q):
    assert V.asks_value(q) is None


@pytest.mark.parametrize("q", ["Is Nestle India expensive compared with its own 10-year average P/E?", "Show the company's P/E history"])
def test_the_pe_history_ask_is_unchanged(q):
    assert V.asks_value(q) == "pe_history"


def gw():
    rows = [["ASIANPAINT", "Asian Paints Ltd"], ["BERGEPAINT", "Berger Paints India Ltd"], ["KANSAINER", "Kansai Nerolac Paints Ltd"]]
    return FakeGateway({"/api/stocks/search-index": {"rows": rows},
                        "/api/stocks/ASIANPAINT": _stock("Asian Paints Ltd"), "/api/stocks/ASIANPAINT/ratios": RAT,
                        "/api/stocks/ASIANPAINT/peers": {"symbols": ["ASIANPAINT", "BERGEPAINT", "KANSAINER"]},
                        "/api/stocks/BERGEPAINT": _stock("Berger Paints India Ltd"), "/api/stocks/BERGEPAINT/ratios": _pe(55.2),
                        "/api/stocks/KANSAINER": _stock("Kansai Nerolac Paints Ltd"), "/api/stocks/KANSAINER/ratios": _pe(38.4)})


def _pe(v):
    r = _ratios(1.0)
    r["latest"] = {"pe": {"value": v, "unit": "x", "period": "TTM", "label": "P/E"}}
    return r


@pytest.fixture(autouse=True)
def _fresh_names():
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set())


@pytest.mark.parametrize("q", WORDINGS)
async def test_the_card_pe_against_its_own_years_and_its_peers_never_a_verdict(q):
    # The coordinator (27 Dec 2026, reading row 03 of the owner's 35): the answer first, then the table sorted from the highest P/E, the peers'
    # middle, the limit once, last. Until then this test pinned a heading line, "P/E now", every year with their average and "higher than 2 of
    # the 2 peers"; the figures are the same (70.0, peers 55.2 and 38.4, the last five years' middle).
    c = await V.value_card(gw(), q)
    lines = c["text"].splitlines()
    assert lines[0] == ("Asian Paints trades at 70.0 times its yearly profit, above both peers shown (38.4 to 55.2 times) and 6% above its own "
                        "five-year median (66.0 times, FY22 to FY26).")
    assert "| Company | P/E |" in lines
    assert lines.index("| Asian Paints Ltd | 70.0× |") < lines.index("| Berger Paints India Ltd | 55.2× |") < lines.index("| Kansai Nerolac Paints Ltd | 38.4× |")
    assert "Peers' median P/E: 46.8 times, over the 2 peers with a P/E." in lines     # how many were counted (the coordinator, 27 Dec 2026)
    low = c["text"].lower()
    assert all(w not in low for w in ("expensive", "cheap", "undervalued", "overvalued", "attractive"))
    assert c["kind"] == "value" and c["subject"] == {"kind": "company", "id": "ASIANPAINT"}


async def test_with_no_pe_years_held_as_on_live_data_the_pe_now_and_the_peers_stand():
    g = gw()
    g.answers["/api/stocks/ASIANPAINT/ratios"] = {**RAT, "valuationHistory": {"periods": [], "rows": {}}}    # live Maruti, 26 Dec 2026: none held
    c = await V.value_card(g, Q3)
    lines = c["text"].splitlines()
    assert lines[0] == "Asian Paints trades at 70.0 times its yearly profit, above both peers shown (38.4 to 55.2 times)."
    assert "| Berger Paints India Ltd | 55.2× |" in lines
    assert lines[-1].startswith("- No P/E by year is held for Asian Paints, so its own past can't be compared.")     # the limit once, last


def test_a_question_that_asks_other_parts_too_is_not_this_card():
    from finlit.ask import nearest
    assert V.asks_value(nearest.advice_facts_question("INFY")) is None     # #2615's facts question: results, valuation, risks, what to watch
    assert V.asks_value("Asian Paints' latest results and its valuation against its peers") is None


# The whole-phrase probe (26 Dec 2026): "Is Asian Paints' dividend yield expensive versus peers?" is the peers card on dividend yield, which is
# not a price multiple: it is used only when the peer table holds that measure, otherwise no card. The member's own, another country and a
# fund are not these cards.
DY_Q = "Is Asian Paints' dividend yield expensive versus peers?"


async def test_dividend_yield_against_peers_only_when_the_table_holds_it():
    assert V.asks_value(DY_Q) == "peers"
    assert await V.value_card(gw(), DY_Q) is None                      # no dividend yield held for the company: no card, never a P/E table
    g = gw()
    for sym, v in (("ASIANPAINT", 0.9), ("BERGEPAINT", 0.6), ("KANSAINER", 1.1)):
        r = dict(g.answers[f"/api/stocks/{sym}/ratios"])
        r["latest"] = dict(r.get("latest") or {}, dividend_yield={"value": v, "unit": "%", "period": "TTM", "label": "Dividend yield"})
        g.answers[f"/api/stocks/{sym}/ratios"] = r
    c = await V.value_card(g, DY_Q)
    assert c is not None and "Dividend yield" in c["text"] and "P/E" not in c["text"].split("\n", 1)[1]


@pytest.mark.parametrize("q", ["Is my portfolio expensive compared with its peers?", "Is Apple in the US expensive versus its peers?",
                               "Is the Parag Parikh mutual fund expensive compared with its history?"])
def test_mine_abroad_and_a_fund_are_not_these_cards(q):
    assert V.asks_value(q) is None


async def test_roe_against_peers_only_when_the_table_holds_it():
    q = "How does Asian Paints's ROE compare with peers?"
    assert V.asks_value(q) == "peers"
    assert await V.value_card(gw(), q) is None                          # no ROE held for the company: no card
    g = gw()
    for sym, v in (("ASIANPAINT", 28.1), ("BERGEPAINT", 21.4), ("KANSAINER", 12.9)):
        r = dict(g.answers[f"/api/stocks/{sym}/ratios"])
        r["latest"] = dict(r.get("latest") or {}, roe={"value": v, "unit": "%", "period": "FY26", "label": "ROE"})
        g.answers[f"/api/stocks/{sym}/ratios"] = r
    c = await V.value_card(g, q)
    assert c is not None and "ROE" in c["text"]


# The coordinator's sweep (26 Dec 2026) over every card: "how is it calculated / the formula" is the Glossary's or the ratio answer's, never a
# P/E history or a peers table; a reversed ranking ("lowest") declines as "least" already did; the same asks without either still read
@pytest.mark.parametrize("q", ["How is ITC's P/E history calculated?", "How is TCS's P/E vs peers calculated?", "What is the formula for TCS's ROE vs peers?",
                               "How is TCS's valuation versus peers worked out?", "TCS P/E vs peers, lowest first",
                               "Is TCS's valuation the lowest in its history?", "Which peer of TCS has the smallest P/E?"])
def test_a_calculation_or_a_reversed_ranking_is_not_these_cards(q):
    assert V.asks_value(q) is None


@pytest.mark.parametrize("q, kind", [("How has ITC's P/E history moved?", "pe_history"), ("How does TCS's P/E compare with peers?", "peers")])
def test_the_same_asks_without_them_still_read(q, kind):
    assert V.asks_value(q) == kind
