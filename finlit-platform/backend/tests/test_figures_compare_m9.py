"""M9 task 2 (task #796, the owner's member run of 25 Dec, Q4): "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt."

The comparison card (cards.figures_ask / figures_card, a table of FinLit's company-report measures) already took "growth", "profitability" and
"debt" as theme words; "business" was a word it did not answer, so the whole question went to the written answer (an honest gap on the run).
Now "business" brings a row with each company's NSE industry (FinLit's classification). And since the Tata Motors demerger "Tata Motors" is two
listed companies: in a comparison with another company the card compares the one in the same NSE industry (Tata Motors Passenger Vehicles beside
Maruti Suzuki), says so in one line and names the other; when neither or both share it, both stay in the table with the same line. Made-up
figures; describes the companies, never advises."""
from __future__ import annotations

from finlit.ask import cards, companies as C
from test_ask import FakeGateway

ROWS = [["MARUTI", "Maruti Suzuki India Ltd"], ["TMPV", "Tata Motors Passenger Vehicles Ltd"], ["TMCV", "Tata Motors Commercial Vehicles Ltd"],
        ["TCS", "Tata Consultancy Services Ltd"], ["INFY", "Infosys Ltd"]]
NAMES, SYMBOLS = C.index_from(ROWS)
Q4 = "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt."
IND = {"MARUTI": ("Automobiles", "Passenger Cars & Utility Vehicles"), "TMPV": ("Automobiles", "Passenger Cars & Utility Vehicles"),
       "TMCV": ("Automobiles", "Commercial Vehicles"), "TCS": ("IT - Software", "Computers - Software & Consulting"),
       "INFY": ("IT - Software", "Computers - Software & Consulting")}
NAME = dict(ROWS)


def _ratios():
    vals = {"revenue_cagr_5y": (11.0, "%", "5Y sales CAGR"), "profit_cagr_5y": (14.0, "%", "5Y profit CAGR"), "operating_margin": (12.5, "%", "Operating margin"),
            "net_margin": (9.1, "%", "Net margin"), "roe": (16.2, "%", "ROE"), "debt_to_equity": (0.1, "x", "Debt / equity")}
    return {"latest": {k: {"value": v, "unit": u, "period": "FY26", "label": lab} for k, (v, u, lab) in vals.items()},
            "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}, "history": {}}


def _gw(ind=IND):
    routes = {}
    for sym, name in ROWS:
        routes[f"/api/stocks/{sym}"] = {"profile": {"name": name}, "quote": {"price": 1500.0, "marketCapCr": 100000.0, "asOf": "2026-12-18T10:08:33+05:30"}}
        routes[f"/api/stocks/{sym}/ratios"] = _ratios()
        if sym in ind:
            routes[f"/api/taxonomy/company/{sym}"] = {"industry": ind[sym][0], "basic_industry": ind[sym][1]}
    return FakeGateway(routes)


async def _card(q, gw=None):
    gw = gw or _gw()
    a = cards.figures_ask(q, NAMES, SYMBOLS)
    assert a is not None, q
    rows = [await cards.company_figures(gw, s, a.metrics) for s in a.symbols]
    s = cards.settle(a, rows)
    return a, (cards.figures_card(list(rows), s) if s else None)


def test_q4_is_a_comparison_with_business_as_a_theme():
    a = cards.figures_ask(Q4, NAMES, SYMBOLS)
    assert a is not None and a.compare and a.symbols == ["MARUTI", "TMPV", "TMCV"]
    assert a.metrics[0] == "business" and {"revenue_cagr_5y", "operating_margin", "net_margin", "roe", "debt_to_equity"} <= set(a.metrics)
    assert a.demerged == ("TMPV", "TMCV")
    assert cards.figures_ask("Tell me about Maruti Suzuki's business", NAMES, SYMBOLS) is None        # one company: a profile, not this card


async def test_q4_compares_maruti_with_the_passenger_vehicle_company_and_names_the_other():
    _, c = await _card(Q4)
    lines = c["text"].splitlines()
    assert lines[0] == "Maruti Suzuki India Ltd and Tata Motors Passenger Vehicles Ltd, side by side from their FinLit company reports:"
    assert lines[1] == "| Measure | MARUTI | TMPV | Period |"
    assert lines[3] == "| Business (NSE industry) | Passenger Cars & Utility Vehicles | Passenger Cars & Utility Vehicles |  |"
    assert "TMCV" not in "".join(lines[1:-2])                                              # the table: two companies
    note = next(l for l in lines if l.startswith("Since the Tata Motors demerger"))
    assert note == ("Since the Tata Motors demerger, \"Tata Motors\" is two listed companies. This compares Tata Motors Passenger Vehicles Ltd (TMPV), "
                    "in the same NSE industry as Maruti Suzuki India Ltd (Passenger Cars & Utility Vehicles); the other is Tata Motors Commercial "
                    "Vehicles Ltd (TMCV, Commercial Vehicles), which can be compared on its own.")
    assert lines[-1].startswith("Source: ") and "NSE classification" in lines[-1]
    assert c["kind"] == "compare" and [p["to"] for p in c["pages"]] == ["/stocks/MARUTI", "/stocks/TMPV"]
    import re
    must = [r"^\|.*\|\s*$", r"passenger", r"split|demerg|two (?:listed )?compan"]               # the M9 set's own checks for Q4
    assert all(re.search(p, c["text"], re.I | re.M) for p in must)


async def test_when_neither_shares_the_industry_both_stay_with_the_line():
    _, c = await _card("Compare TCS and Tata Motors: business, growth and debt.")
    lines = c["text"].splitlines()
    assert lines[1] == "| Measure | TCS | TMPV | TMCV | Period |"
    note = next(l for l in lines if l.startswith("Since the Tata Motors demerger"))
    assert note == ("Since the Tata Motors demerger, \"Tata Motors\" is two listed companies, Tata Motors Passenger Vehicles Ltd (TMPV) and Tata Motors "
                    "Commercial Vehicles Ltd (TMCV); both are shown.")


async def test_business_without_a_demerged_name_and_a_classification_not_read():
    a, c = await _card("Compare TCS and Infosys: business and growth")
    assert a.demerged == () and c["text"].splitlines()[3] == ("| Business (NSE industry) | Computers - Software & Consulting | "
                                                              "Computers - Software & Consulting |  |")
    gone = {k: v for k, v in IND.items() if k != "INFY"}
    a, c = await _card("Compare TCS and Infosys: business and growth", _gw(gone))
    assert c is None          # the card's rule: every theme asked keeps a measure for every company, or the written answer says why


async def test_a_classification_not_read_never_costs_the_card_it_was_read_to_choose_for():
    gone = {k: v for k, v in IND.items() if k != "TMCV"}
    a, c = await _card("Compare Maruti Suzuki and Tata Motors ROE", _gw(gone))
    lines = c["text"].splitlines()
    assert lines[1] == "| Measure | MARUTI | TMPV | TMCV | Period |"                       # nothing to choose by: both, with the line
    assert any(l.endswith("both are shown.") for l in lines) and not any(l.startswith("Not shown") for l in lines)
    _, c = await _card(Q4, _gw(gone))
    assert c is None                                                                        # "business" was asked: the theme rule holds


async def test_the_demerged_pick_never_hides_a_measure_the_member_named():
    a, c = await _card("Compare Maruti Suzuki and Tata Motors ROE")             # no theme: business read only to choose, never shown
    assert a.metrics == ["roe", "business"] and a.demerged == ("TMPV", "TMCV")
    lines = c["text"].splitlines()
    assert lines[1] == "| Measure | MARUTI | TMPV | Period |" and not any(l.startswith("| Business") for l in lines)
    assert any(l.startswith("Since the Tata Motors demerger") for l in lines)
