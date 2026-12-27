"""Two of B3's fixes from the local run of the owner's 35 (the coordinator, 27 Dec 2026), stacked after the chain:
1. Row 05: the switch-on form of a Glossary card dropped the worked example ("Share price ₹600 ... P/E = ₹600 ÷ ₹40 = 15"), the most useful line
   for a beginner, because it filled the context only "when a place is left empty". The example always goes in; "On FinLit" is the line that
   gives way when there are more than three.
2. Row 17: when one company is named but FinLit does not hold one of its two bases, the basis card gives the Glossary's own entry for the two
   bases instead of no card (the chain fell through to an unrelated answer)."""
from __future__ import annotations

import pytest

from finlit.ask import basiscard as B, cards, shapedcards as SH
from test_basis_card_m9q17 import _gw


def test_the_worked_example_is_always_kept_and_on_finlit_gives_way():
    idx = cards.glossary_index()
    pe = cards.term_of("P/E")
    assert pe and pe.get("example") and pe.get("how") and pe.get("formula") and pe.get("finlit")      # all four held: the case row 05 met
    parts = SH.define_parts(pe, idx, cards.GLOSSARY_SOURCE)
    ctx = " ".join(parts.context)
    assert "Example:" in ctx and "₹600" in ctx and "15" in ctx
    assert len(parts.context) <= 3 and not any(c.startswith("On FinLit:") for c in parts.context)
    assert [c.split(":")[0] for c in parts.context] == ["How it is read", "Formula", "Example"]


def test_with_no_example_on_finlit_keeps_its_place():
    t = dict(cards.term_of("P/E"))
    t.pop("example", None)
    parts = SH.define_parts(t, cards.glossary_index(), cards.GLOSSARY_SOURCE)
    assert [c.split(":")[0] for c in parts.context] == ["How it is read", "Formula", "On FinLit"]


@pytest.mark.parametrize("held", [{"std": False, "con": True}, {"std": True, "con": False}])
async def test_a_basis_not_held_for_the_named_company_gives_the_glossarys_card(held):
    card = await B.basis_card(_gw(**held), "Explain the difference between standalone and consolidated results, using Tata Steel as the example.")
    assert card and card["kind"] == "define"
    assert card["text"].startswith("Consolidated and standalone results: Standalone results cover only the listed company itself.")


async def test_the_value_card_survives_a_company_summary_that_cannot_be_read():
    # the local run of the 35 on the live data pack (row 03): the summary is read only for the company's display name, and a read that fails
    # must never sink the card while the P/E is held; the symbol stands in for the name
    from finlit.ask import companies, valuecards as V
    from test_value_valuation_m9q3 import gw as full_gw
    companies._cache.update(at=0.0, names=[], symbols=set())
    g = full_gw()
    real_json = g.json

    async def no_summary(path, params=None, **kw):
        if path == "/api/stocks/ASIANPAINT":
            from finlit.ask.tools import ToolError
            raise ToolError("not stored")
        return await real_json(path, params, **kw)
    g.json = no_summary
    c = await V.value_card(g, "Is Asian Paints expensive right now compared with its own history and its peers?")
    # the coordinator (27 Dec 2026): the name comes from FinLit's company list, the symbol only when the list does not hold it (the answer
    # first since row 03's layout)
    assert c and c["text"].splitlines()[0].startswith("Asian Paints trades at 70.0 times its yearly profit")
    companies._cache.update(at=0.0, names=[], symbols=set())


# ---------------------------------------------------------------------------------------------------------------------------------------------
# The coordinator (27 Dec 2026, after the local run of the 35): one rule for every card. A missing extra (the display name, the live quote, the
# summary, the peers) never sinks the card. The name comes from FinLit's company list, else the symbol; with no quote the card leaves out the
# price, P/E-from-quote and market value rows and says nothing about them; the rest stands. One test per card, each extra taken away.

def _without(g, *paths):
    """The gateway g with the given routes failing as a route FinLit does not hold."""
    from finlit.ask.tools import ToolError
    real = g.json

    async def json(path, params=None, **kw):
        if path in paths:
            raise ToolError("not stored")
        return await real(path, params, **kw)
    g.json = json
    return g


@pytest.fixture
def _names():
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})
    yield
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})


async def test_the_compare_card_answers_from_the_financials_with_no_live_quote(_names):
    # row 04: the live quote is not held (the pack has none); the comparison stands on the reports, each name from the company list
    import test_figures_compare_m9 as F
    from finlit.ask import companies
    g = F._gw()
    g.answers["/api/stocks/search-index"] = {"rows": F.ROWS}
    await companies.load(g)
    _, with_quote = await F._card(F.Q4, g)
    g = _without(g, *[f"/api/stocks/{s}" for s, _ in F.ROWS])
    _, c = await F._card(F.Q4, g)
    assert c is not None and c["text"] == with_quote["text"]               # the same card, line for line
    lines = c["text"].splitlines()
    assert lines[0] == "Maruti Suzuki India Ltd and Tata Motors Passenger Vehicles Ltd, side by side from their FinLit company reports:"
    assert "| 5Y sales CAGR | 11.00% | 11.00% | FY26 |" in lines and "| Debt / equity | 0.10× | 0.10× | FY26 |" in lines
    assert "quote" not in c["text"].lower() and "price" not in c["text"].lower()


async def test_with_no_quote_the_price_rows_are_left_out_and_nothing_is_said_of_them(_names):
    from finlit.ask import companies
    import test_figures_compare_m9 as F
    g = F._gw()
    g.answers["/api/stocks/search-index"] = {"rows": F.ROWS}
    await companies.load(g)
    g = _without(g, "/api/stocks/TCS")
    row = await cards.company_figures(g, "TCS", ["price", "market_cap", "roe"])
    assert row is not None and row["name"] == "Tata Consultancy Services Ltd"
    assert set(row["figures"]) == {"roe"} and row["missing"] == []        # left out, never named as missing
    assert await cards.company_figures(g, "TCS", ["price"]) is None        # nothing else asked: nothing to show, the ladder goes on


async def test_a_company_the_list_does_not_hold_keeps_its_symbol(_names):
    import test_figures_compare_m9 as F
    g = _without(F._gw(), "/api/stocks/TCS")
    row = await cards.company_figures(g, "TCS", ["roe"])
    assert row is not None and row["name"] == "TCS" and "roe" in row["figures"]


async def test_the_value_card_keeps_its_peers_with_no_live_quote_for_any_of_them(_names):
    from finlit.ask import valuecards as V
    from test_value_valuation_m9q3 import gw as full_gw
    g = _without(full_gw(), "/api/stocks/ASIANPAINT", "/api/stocks/BERGEPAINT", "/api/stocks/KANSAINER")
    c = await V.value_card(g, "Is Asian Paints expensive right now compared with its own history and its peers?")
    text = c["text"]
    assert text.splitlines()[0].startswith("Asian Paints trades at 70.0 times its yearly profit, above both peers shown (38.4 to 55.2 times)")
    assert "| Berger Paints India Ltd | 55.2× |" in text and "| Kansai Nerolac Paints Ltd | 38.4× |" in text


async def test_the_value_card_stands_with_no_peers(_names):
    from finlit.ask import valuecards as V
    from test_value_valuation_m9q3 import gw as full_gw
    g = _without(full_gw(), "/api/stocks/ASIANPAINT/peers")
    c = await V.value_card(g, "Is Asian Paints expensive right now compared with its own history and its peers?")
    assert c and c["text"].splitlines()[0] == ("Asian Paints trades at 70.0 times its yearly profit, 6% above its own five-year median (66.0 "
                                               "times, FY22 to FY26).")


async def test_the_dividend_card_stands_with_no_summary_and_takes_the_name_from_the_list(_names):
    from finlit.ask import dividendcard as D
    from test_dividend_card_m9q11 import _gw as div_gw
    c = await D.dividend_card(_without(div_gw(), "/api/stocks/ITC"), "How has ITC's dividend changed over the last five years?")
    assert c and c["text"].startswith("ITC Ltd (ITC) declared ₹14.35 a share for FY26")


async def test_the_basis_card_stands_with_no_summary_and_takes_the_name_from_the_list(_names):
    from test_basis_card_m9q17 import _gw as basis_gw
    c = await B.basis_card(_without(basis_gw(), "/api/stocks/TATASTEEL"),
                           "Explain the difference between standalone and consolidated results, using Tata Steel as the example.")
    assert c and c["kind"] != "define" and "Tata Steel Ltd (TATASTEEL)" in c["text"]


async def test_the_holders_card_stands_with_no_summary_and_takes_the_name_from_the_list(_names):
    from finlit.ask import pagecards as PG
    from test_ask import FakeGateway
    own = {"periods": ["Jun 2026", "Sep 2026"], "series": {"fii": [20.0, 21.5], "dii": [15.0, 16.0]},
           "latest": [{"key": "fii", "label": "Foreign institutions", "value": 21.5}, {"key": "dii", "label": "Domestic institutions", "value": 16.0}]}
    g = _without(FakeGateway({"/api/stocks/search-index": {"rows": [["ITC", "ITC Ltd"]]}, "/api/stocks/ITC/ownership": own}), "/api/stocks/ITC")
    assert PG.holder_lines(own, "How much of ITC do institutions hold?")
    c = await cards.holders_card(g, "How much of ITC do institutions hold?")
    assert c and c["text"].startswith("ITC Ltd (ITC): what institutions hold")


async def test_the_value_card_reads_a_peers_pe_from_the_peers_table_when_its_own_report_is_not_held(_names):
    # row 03 on the live data pack: the peers' own ratios are not held, but the company's peers table shows each peer's P/E with its date;
    # the peers stand from that table, named as the table names them, the date said; a peer with no P/E there is named under the table
    from finlit.ask import valuecards as V
    from test_value_valuation_m9q3 import gw as full_gw
    g = full_gw()
    g.answers["/api/stocks/ASIANPAINT/peers"] = {
        "symbols": ["BERGEPAINT", "KANSAINER", "SHALPAINTS"],
        "items": [{"symbol": "BERGEPAINT", "name": "Berger Paints (I) Ltd", "pe": 40.34}, {"symbol": "KANSAINER", "name": "Kansai Nerolac Paints Ltd"},
                  {"symbol": "SHALPAINTS", "name": "Shalimar Paints Ltd", "pe": None}],
        "figures": {"BERGEPAINT": {"pe": 40.34, "as_of": "2026-12-23"}, "KANSAINER": {"pe": 23.61, "as_of": "2026-12-23"},
                    "SHALPAINTS": {"pe": None, "as_of": "2026-12-19"}}}
    g = _without(g, "/api/stocks/BERGEPAINT/ratios", "/api/stocks/KANSAINER/ratios", "/api/stocks/SHALPAINTS/ratios")
    c = await V.value_card(g, "Is Asian Paints expensive right now compared with its own history and its peers?")
    lines = c["text"].splitlines()
    assert lines[0].startswith("Asian Paints trades at 70.0 times its yearly profit, above both peers shown (23.6 to 40.3 times)")
    assert "| Berger Paints (I) Ltd | 40.3× |" in lines and "| Kansai Nerolac Paints Ltd | 23.6× |" in lines     # named as the table names them
    assert "Not shown: Shalimar Paints Ltd (no P/E held: a loss, or no figure)." in lines
    src = next(l for l in lines if l.startswith("P/E: the last 12 months"))
    assert src.count("peers table") == 2 and "its peers' from FinLit's peers table of ASIANPAINT, 23 Dec 2026" in src   # the date once, under the table


async def test_the_peers_answers_pe_wins_over_a_peers_own_report(_names):
    # Changed (the coordinator, 27 Dec 2026: "one set for both: the report's own peers as the company page's 'Cheap or expensive?' card uses
    # them ... an answer must never give another median than the page it links to"). Until then a peer's own report won over the peers table
    # (55.2 here); the page reads the peers answer, so its P/E wins and the date of the table is said.
    from finlit.ask import valuecards as V
    from test_value_valuation_m9q3 import gw as full_gw
    g = full_gw()
    g.answers["/api/stocks/ASIANPAINT/peers"] = dict(g.answers["/api/stocks/ASIANPAINT/peers"],
                                                     figures={"BERGEPAINT": {"pe": 41.0, "as_of": "2026-12-23"}})
    c = await V.value_card(g, "Is Asian Paints expensive right now compared with its own history and its peers?")
    assert "| Berger Paints India Ltd | 41.0× |" in c["text"] and "55.2×" not in c["text"] and "peers table of ASIANPAINT, 23 Dec 2026" in c["text"]


# The live peers answer of Asian Paints (data pack, 27 Dec 2026): seven peers, five with a P/E. The page's card counts those five (23.6 to 40.3,
# the median 33.5); the answer counted the first five symbols, four with a P/E (median 33.8). One set now: every peer with a P/E, as the page.
LIVE_PEERS = {"symbols": ["BERGEPAINT", "KANSAINER", "JSWDULUX", "SHALPAINTS", "INDIGOPNTS", "SIRCA", "KAMOPAINTS"],
              "items": [{"symbol": "BERGEPAINT", "name": "Berger Paints (I) Ltd", "pe": 40.34, "roe": 17.34},
                        {"symbol": "KANSAINER", "name": "Kansai Nerolac Paints Ltd", "pe": 23.61, "roe": 8.88},
                        {"symbol": "JSWDULUX", "name": "JSW Dulux Ltd", "pe": 33.46, "roe": 15.11},
                        {"symbol": "SHALPAINTS", "name": "Shalimar Paints Ltd", "pe": None, "roe": -43.98},
                        {"symbol": "INDIGOPNTS", "name": "Indigo Paints Ltd", "pe": 34.06, "roe": 12.73},
                        {"symbol": "SIRCA", "name": "Sirca Paints India Ltd", "pe": 32.0, "roe": 13.86},
                        {"symbol": "KAMOPAINTS", "name": "Kamdhenu Ventures Ltd", "pe": None, "roe": -4.41}],
              "figures": {"BERGEPAINT": {"pe": 40.34, "roe": 17.34, "sales_cagr": 9.1, "as_of": "2026-12-23"},
                          "KANSAINER": {"pe": 23.61, "roe": 8.88, "sales_cagr": 6.2, "as_of": "2026-12-23"},
                          "JSWDULUX": {"pe": 33.46, "roe": 15.11, "sales_cagr": None, "as_of": "2026-12-23"},
                          "SHALPAINTS": {"pe": None, "roe": -43.98, "as_of": "2026-12-19"},
                          "INDIGOPNTS": {"pe": 34.06, "roe": 12.73, "sales_cagr": 15.3, "as_of": "2026-12-23"},
                          "SIRCA": {"pe": 32.0, "roe": 13.86, "sales_cagr": 18.0, "as_of": "2026-12-23"},
                          "KAMOPAINTS": {"pe": None, "roe": -4.41, "as_of": "2026-12-19"}}}


async def test_the_peers_are_the_pages_set_every_peer_with_a_pe_and_the_median_says_how_many(_names):
    from finlit.ask import valuecards as V
    from test_value_valuation_m9q3 import gw as full_gw
    g = full_gw()
    g.answers["/api/stocks/ASIANPAINT/peers"] = LIVE_PEERS
    c = await V.value_card(g, "Is Asian Paints expensive right now compared with its own history and its peers?")
    lines = c["text"].splitlines()
    assert lines[0].startswith("Asian Paints trades at 70.0 times its yearly profit, above all five peers shown (23.6 to 40.3 times)")
    assert "| Sirca Paints India Ltd | 32.0× | 18.0% a year | 13.9% |" in lines            # the sixth peer: no cap of five any more
    assert "| Berger Paints (I) Ltd | 40.3× | 9.1% a year | 17.3% |" in lines                # the page's figure, not the peer's own report (55.2)
    assert "Peers' median P/E: 33.5 times, over the 5 peers with a P/E." in lines
    assert "Not shown: Shalimar Paints Ltd, Kamdhenu Ventures Ltd (no P/E held: a loss, or no figure)." in lines



async def test_ten_rows_at_most_and_the_median_counts_every_peer_with_a_pe(_names):
    # the coordinator, 27 Dec 2026: "Show ten rows, and when there are more, say how many the median counts." Eleven peers with a P/E: the
    # table holds the company and nine peers, the median and the range count all eleven, as the page's card does.
    from finlit.ask import valuecards as V
    from test_value_valuation_m9q3 import gw as full_gw
    g = full_gw()
    pes = [10.0, 12.0, 14.0, 16.0, 18.0, 20.0, 22.0, 24.0, 26.0, 28.0, 30.0]
    syms = [f"PEER{i}" for i in range(11)]
    g.answers["/api/stocks/ASIANPAINT/peers"] = {
        "symbols": syms, "items": [{"symbol": s, "name": f"Peer {i} Ltd", "pe": p, "roe": 10.0} for i, (s, p) in enumerate(zip(syms, pes))],
        "figures": {s: {"pe": p, "roe": 10.0, "sales_cagr": 5.0, "as_of": "2026-12-23"} for s, p in zip(syms, pes)}}
    c = await V.value_card(g, "Is Asian Paints expensive right now compared with its own history and its peers?")
    lines = c["text"].splitlines()
    rows = [l for l in lines if l.startswith("| ") and not l.startswith("| Company")]
    assert len(rows) == 10                                                     # the company and nine peers
    assert lines[0].startswith("Asian Paints trades at 70.0 times its yearly profit, above all 11 peers with a P/E (10.0 to 30.0 times)")
    assert "Peers' median P/E: 20.0 times, over the 11 peers with a P/E; the table shows the first 9 its report lists." in lines
