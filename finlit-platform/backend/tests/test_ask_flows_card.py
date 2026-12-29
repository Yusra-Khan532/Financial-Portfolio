"""An answer card for FII and DII flows (h2h MKT-17, "How much did foreign investors (FIIs) buy or sell this month?"): FinLit holds the figure (its
FII & DII flows page), so the card answers it outright, from the page's own period totals with their basis, sourced and dated, with no model. A
total the page leaves empty (a session without a figure) is named, never a part-sum; a question about one stock's holders, a reason or a forecast
is left to the written answer."""
import asyncio

import pytest

from finlit.ask import cards

FLOWS = {"latest": {"d": "2026-12-21", "fii": {"buy": 15000.0, "sell": 16234.5, "net": -1234.5, "src": "nse"},
                    "dii": {"buy": 14000.0, "sell": 11999.0, "net": 2001.0, "src": "nse"}},
         "periods": [{"key": "week", "label": "This week", "from": "2026-12-21", "to": "2026-12-21", "days": 1, "fii": -1234.5, "diiNet": 2001.0,
                      "fiiBuy": 15000.0, "fiiSell": 16234.5, "diiDays": 1, "basis": "Sum of the daily net figures over 21 Dec 2026 (1 session)."},
                     {"key": "month", "label": "This month", "from": "2026-12-01", "to": "2026-12-21", "days": 15, "fii": -12345.67, "diiNet": 23456.1,
                      "fiiBuy": 210000.0, "fiiSell": 222345.67, "diiDays": 15, "basis": "Sum of the daily net figures over 1 Dec 2026 to 21 Dec 2026 (15 sessions)."},
                     {"key": "fy", "label": "This financial year", "from": "2026-04-01", "to": "2026-12-21", "days": 180, "fii": None, "diiNet": 98765.0,
                      "fiiBuy": None, "fiiSell": None, "diiDays": 180, "basis": "Sum of the daily net figures over 1 Apr 2026 to 21 Dec 2026."},
                     {"key": "cy", "label": "This calendar year", "from": "2026-01-01", "to": "2026-12-21", "days": 240, "fii": 5000.0, "diiNet": 150000.0,
                      "fiiBuy": 1.0e6, "fiiSell": 995000.0, "diiDays": 240, "basis": "Sum of the daily net figures over 1 Jan 2026 to 21 Dec 2026."}]}


@pytest.mark.parametrize("q, keys", [
    ("How much did foreign investors (FIIs) buy or sell this month?", ["month"]),       # h2h MKT-17 as asked
    ("FII DII data this week", ["week"]), ("FII flows this financial year", ["fy"]), ("How much have FPIs sold this year?", ["cy"]),
    ("What did FIIs and DIIs do today?", ["latest"]), ("fii dii", ["latest", "month"]), ("latest FII net selling", ["latest"])])
def test_a_flows_question_names_the_period_it_asks(q, keys):
    assert cards.flows_ask(q) == keys


@pytest.mark.parametrize("q", [
    "Have FIIs or mutual funds been buying or selling this stock?",                    # h2h COM-31: one stock's holders, not market flows
    "Why are FIIs selling Indian stocks?", "Will FIIs come back next year?", "FII holding in HDFC Bank", "Should I follow FII buying?",
    "How much did FIIs sell in March 2020?", "What is an FII?", "FII flows and the rupee this month"])
def test_anything_beyond_the_flow_figures_goes_to_the_written_answer(q):
    assert cards.flows_ask(q) == []


def test_the_lines_quote_the_page_totals_with_their_basis_and_name_an_empty_total():
    month = cards.flows_lines(FLOWS, ["month"])
    assert month == ["This month (1 Dec 2026 to 21 Dec 2026, 15 sessions): FIIs net sold ₹12,346 Cr (bought ₹2.10 L Cr, sold ₹2.22 L Cr); "
                     "DIIs net bought ₹23,456 Cr [FinLit FII & DII flows page; Sum of the daily net figures over 1 Dec 2026 to 21 Dec 2026 (15 sessions).]"]
    fy = cards.flows_lines(FLOWS, ["fy"])[0]
    assert "FIIs: no total (a session in the period has no FII figure; FinLit never gives a part-sum)" in fy and "DIIs net bought ₹98,765 Cr" in fy
    latest = cards.flows_lines(FLOWS, ["latest"])[0]
    assert latest.startswith("21 Dec 2026 (latest session): FIIs net sold ₹1,235 Cr (bought ₹15,000 Cr, sold ₹16,235 Cr)") and \
        "DIIs net bought ₹2,001 Cr" in latest
    assert cards.flows_lines({}, ["month"]) is None and cards.flows_lines({"periods": []}, ["week"]) is None     # nothing held: no card


class _Gw:
    def __init__(self, body):
        self.body, self.paths = body, []

    async def json(self, path, subject=""):
        self.paths.append(path)
        return self.body


def test_two_periods_give_the_first_as_the_lead_and_the_second_as_a_point():
    c = asyncio.run(cards.live_card(_Gw(FLOWS), "fii dii"))
    lines = c["text"].splitlines()
    assert lines[0].startswith("21 Dec 2026 (latest session): FIIs net sold") and lines[1].startswith("- This month (1 Dec 2026 to 21 Dec 2026")


def test_the_card_reads_the_flows_page_once_and_says_where_every_figure_comes_from():
    gw = _Gw(FLOWS)
    c = asyncio.run(cards.live_card(gw, "How much did foreign investors (FIIs) buy or sell this month?"))
    assert gw.paths == ["/api/flows"] and c["kind"] == "flows" and c["shared"] is False
    lines = c["text"].splitlines()
    assert lines[0].startswith("This month (1 Dec 2026 to 21 Dec 2026, 15 sessions): FIIs net sold ₹12,346 Cr")          # the answer first
    assert lines[1] == "- From FinLit's FII & DII flows page: cash market, provisional, revised by the publishers."
    assert lines[-1] == ("- Source: NSE's provisional FII/DII report by trade date, NSDL's daily FPI and DII reports where NSE's is missing. IPO and QIP "
                         "allotments are not in these figures.")
    assert c["pages"] == [{"to": "/fii-dii", "label": "FII and DII flows"}] and c["sources"] == ["get_fii_dii_flows"]
    assert asyncio.run(cards.live_card(_Gw({"status": "loading"}), "FII DII data this week")) is None            # not loaded: the written answer
