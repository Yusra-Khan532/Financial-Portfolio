"""M9 task 2 (task #796, the coordinator 24 Dec 2026, from the owner's member run of 25 Dec): a compare or list question gets a TABLE.

The KPI table card (ask/kpitable.py) printed one bullet line per company and KPI; it now prints a markdown table: one row per company, a column
per quarter (or per KPI for the latest quarter), a "what changed" column (the change over the quarters shown, or on the quarter before), and the
filing each cell was copied from. Q24 ("the five largest private banks with their latest net profit, ROE and gross NPA") had no card at all:
net profit and ROE are not registry KPIs, so the whole question went to the written answer. They are now company measures read from FinLit's
company report (the scores table the results page and screener read: the latest quarter's net profit and its change on a year earlier, and
ROE), each column naming its source. A KPI not comparable across companies keeps its side-by-side lines (M6-04, agreed with A13). Made-up figures."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import kpitable as KT
from test_kpi_table_m6 import CAPS, CASA, ENDS, PRIVATE, PSU, _block, _v

Q24 = "Make me a simple table of the five largest private banks with their latest net profit, ROE and gross NPA."
PCAPS = {"HDFCBANK": 1500000.0, "ICICIBANK": 950000.0, "KOTAKBANK": 400000.0, "AXISBANK": 360000.0, "IDFCFIRSTB": 55000.0, "YESBANK": 60000.0,
         "RBLBANK": 15000.0}
GNPA = {"HDFCBANK": [1.24, 1.30], "ICICIBANK": [1.67, 1.97], "KOTAKBANK": [1.48, 1.49], "AXISBANK": [1.46, 1.57], "YESBANK": [1.6, 1.7],
        "IDFCFIRSTB": [1.9, 1.95]}
MEASURES = {"HDFCBANK": {"net_profit": 18641.0, "net_profit_yoy": 11.2, "roe": 14.6, "period_end": date(2026, 9, 30)},
            "ICICIBANK": {"net_profit": 12768.0, "net_profit_yoy": 9.5, "roe": 17.9, "period_end": date(2026, 9, 30)},
            "KOTAKBANK": {"net_profit": 3253.0, "net_profit_yoy": -2.1, "roe": 12.4, "period_end": date(2026, 9, 30)},
            "AXISBANK": {"net_profit": 5090.0, "net_profit_yoy": None, "roe": 15.1, "period_end": date(2026, 9, 30)},
            "YESBANK": {"net_profit": 803.0, "net_profit_yoy": 18.3, "roe": None, "period_end": date(2026, 6, 30)}}


def test_q24_is_read_as_a_table_with_two_company_measures():
    assert KT.asks_table(Q24) and KT.order_asked(Q24) == ("size", 5) and KT.quarters_asked(Q24) == 1
    assert KT.measures_asked(KT.norm(Q24)) == ["net_profit", "roe"]
    assert KT.leftover(Q24, ["gnpa"], KT.norm(Q24), measures=["net_profit", "roe"]) == []
    assert KT.leftover(Q24, ["gnpa"], KT.norm(Q24)) == ["net", "profit", "roe"]       # without them: the old "no half card" rule holds
    assert KT.measures_asked("gross npa of the five largest private banks") == []
    assert KT.measures_asked("net profit margin and gross npa of private banks") == []        # a margin is not the profit


def _q24_card(measures=MEASURES):
    vals = [_v(s, "gnpa", e, x) for s, xs in GNPA.items() for e, x in zip(ENDS, xs)]
    return KT.table_card(_block(PRIVATE, vals), ["gnpa"], 1, ("size", 5), "private sector banks", PCAPS, measures=measures,
                         mids=["net_profit", "roe"])


def test_q24_the_answer_first_then_a_light_table_with_the_sources_under_it():
    # The coordinator (27 Dec 2026, reading row 24 of the owner's 35): the answer needs a first line and a lighter table. Until then this test
    # pinned a table whose heads carried the period and the source ("Net profit, Q2 FY27 [FinLit company report, results]") and a "filed in"
    # column; now the first line is worked out from the figures, the heads are short, the sources go under the table. Same figures, same rows.
    c = _q24_card()
    lines = c["text"].splitlines()
    assert lines[0] == ("Of the five largest private sector banks by market value, HDFC Bank earned the most in the Sep 2026 quarter (₹18,641 "
                        "crore, of the four with a figure) and its profit grew fastest (11.2%, of the three with a figure); ICICI Bank earns the "
                        "most on its shareholders' money (ROE 17.9%, of the four with a figure).")
    assert lines[1] == "| Company | Net profit | Change on a year | ROE | Gross NPA |" and lines[2] == "|---|---|---|---|---|"
    rows = lines[3:8]
    assert [r.split(" | ")[0][2:] for r in rows] == ["HDFC Bank Ltd", "ICICI Bank Ltd", "Kotak Mahindra Bank Ltd", "Axis Bank Ltd", "Yes Bank Ltd"]
    assert rows[0] == "| HDFC Bank Ltd | ₹18,641 Cr | up 11.2% | 14.6% | 1.24% |"
    assert rows[2].split(" | ")[2] == "down 2.1%" and rows[3].split(" | ")[2] == "not worked out"
    assert rows[4] == "| Yes Bank Ltd | ₹803 Cr (Jun 2026) | up 18.3% | not held | 1.6% |"          # another quarter is named; a blank says so
    assert not any(l.startswith("|") for l in lines[8:])                                       # exactly five rows
    assert lines[8] == ("Net profit: the Sep 2026 quarter, and its change on the same quarter a year earlier; ROE: return on equity. "
                        "[FinLit company report, results and ratios]")
    assert lines[9].startswith("Gross NPA, Q2 FY27: copied from each company's results filing: HDFC Bank (filed 18 Oct 2026, p.6); ICICI Bank")
    assert lines[-1].startswith("- What Gross NPA measures: ") and c["kind"] == "kpi_table"
    import re
    assert re.search(r"(?:^\|.*\|[ \t]*(?:\n|\Z)){7}", c["text"], re.M)       # the M9 set's Q24 shape: a header, a rule and five rows


def test_without_company_measures_the_latest_quarter_is_a_table_too():
    vals = [_v(s, "gnpa", e, x) for s, xs in GNPA.items() for e, x in zip(ENDS, xs)]
    c = KT.table_card(_block(PRIVATE, vals), ["gnpa"], 1, ("size", 3), "private sector banks", PCAPS)
    lines = c["text"].splitlines()
    assert lines[1] == "| Company | Gross NPA, Q2 FY27 | Change on Q1 FY27 | Gross NPA filed in |"
    assert lines[3] == "| HDFC Bank Ltd | 1.24% | -0.06 pts | Results filing, filed 18 Oct 2026, p.6 |"
    assert [l.split(" | ")[0][2:] for l in lines[3:6]] == ["HDFC Bank Ltd", "ICICI Bank Ltd", "Kotak Mahindra Bank Ltd"]


def test_several_quarters_a_table_per_kpi_with_what_changed_and_each_quarters_filing():
    vals = [_v(s, "casa", e, x) for s, xs in CASA.items() for e, x in zip(ENDS, xs)]
    c = KT.table_card(_block(PRIVATE, vals), ["casa"], 4, ("high", None), "private sector banks")
    lines = c["text"].splitlines()
    assert lines[1] == "CASA ratio:"
    assert lines[2] == "| Company | Q2 FY27 | Q1 FY27 | Q4 FY26 | Q3 FY26 | Change since Q3 FY26 | Filed in |"
    assert lines[4] == ("| IDFC First Bank Ltd | 47.6% | 46.9% | 47.7% | 46.8% | +0.8 pts | Results filing, filed 18 Oct 2026, p.6 (Q2 FY27); "
                        "18 Jul 2026, p.6 (Q1 FY27); 18 Apr 2026, p.6 (Q4 FY26); 18 Jan 2026, p.6 (Q3 FY26) |")
    assert [l.split(" | ")[0][2:] for l in lines[4:9]] == ["IDFC First Bank Ltd", "Kotak Mahindra Bank Ltd", "ICICI Bank Ltd", "Axis Bank Ltd",
                                                          "HDFC Bank Ltd"]
    assert "RBL Bank" not in c["text"]


def test_two_kpis_over_five_quarters_two_tables_and_a_blank_gives_its_reason():
    vals = [_v(s, k, e, round(base - i * 0.1, 2)) for s in CAPS for k, base in (("gnpa", 2.5), ("nnpa", 0.6)) for i, e in enumerate(ENDS)
            if not (s == "UNIONBANK" and k == "nnpa" and e == ENDS[4])]
    c = KT.table_card(_block(PSU, vals), ["gnpa", "nnpa"], 5, ("size", 5), "public sector banks", CAPS)
    lines = c["text"].splitlines()
    assert "Gross NPA:" in lines and "Net NPA:" in lines
    union = next(l for l in lines[lines.index("Net NPA:"):] if l.startswith("| Union Bank of India"))
    cells = union.split(" | ")
    assert cells[5] == "no filing kept yet" and cells[6] == "+0.3 pts (since Q3 FY26)"       # Q2 FY26 blank: the change says where it starts
    assert "Change since Q2 FY26" in lines[lines.index("Net NPA:") + 1]


def test_a_measure_for_named_companies_too_and_none_held_gives_the_kpi_table_alone():
    vals = [_v(s, "gnpa", ENDS[0], GNPA[s][0]) for s in ("HDFCBANK", "ICICIBANK")]
    c = KT.table_card(_block(PRIVATE, vals), ["gnpa"], 1, ("named", None), "these companies", named=["ICICIBANK", "HDFCBANK"],
                      measures=MEASURES, mids=["roe"])
    # the light table (the coordinator, 27 Dec 2026): short heads, the sources under it
    assert c["text"].splitlines()[1] == "| Company | ROE | Gross NPA |"
    assert c["text"].splitlines()[3] == "| ICICI Bank Ltd | 17.9% | 1.67% |"
    assert _q24_card(measures={}) is None                    # a measure asked and none held: no half card, the written answer


def test_roe_is_the_banks_own_filing_when_two_filed_else_the_company_report():
    rows = [{"symbol": s, "kpis": {"roe": [{"status": "filed", "value": v, "valueText": f"{v}%"}], "gnpa": [{"status": "filed", "value": 1.0,
                                                                                                         "valueText": "1%"}]}}
            for s, v in (("A", 15.0), ("B", 12.0))]
    assert KT.split_dual(["roe", "gnpa"], ["net_profit", "roe"], rows) == (["roe", "gnpa"], ["net_profit"])
    one = [dict(rows[0]), {"symbol": "B", "kpis": {"gnpa": rows[1]["kpis"]["gnpa"]}}]
    assert KT.split_dual(["roe", "gnpa"], ["net_profit", "roe"], one) == (["gnpa"], ["net_profit", "roe"])
    assert KT.split_dual(["roe"], ["roe"], one) == (["roe"], [])          # ROE alone stays the KPI question it was (no card if not filed)


@pytest.mark.parametrize("row, want", [({"np": 18641.0, "yoy": 11.2, "roe": 14.6, "qend": 20260930.0}, {"net_profit": 18641.0, "net_profit_yoy": 11.2,
                                                                                                         "roe": 14.6, "period_end": date(2026, 9, 30)}),
                                       ({"np": None, "yoy": None, "roe": __import__("decimal").Decimal("15.00"), "qend": None},
                                        {"net_profit": None, "net_profit_yoy": None, "roe": 15.0, "period_end": None}),     # a Decimal column
                                       ({"np": None, "yoy": None, "roe": None, "qend": None}, None)])
def test_measures_from_a_scores_row(row, want):
    assert KT.measures_of(row) == want


# ------------------------------------------------------------------------------------------------ from the database, as the card ladder reads it
import json  # noqa: E402

from finlit.ask import companies as C  # noqa: E402
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401
from test_kpi_table_m6 import TODAY, ZZ, seeded  # noqa: E402,F401


@pg
async def test_q24_shaped_question_from_the_database_reads_the_company_report(seeded):  # noqa: F811
    async with seeded.pool.acquire() as c:
        for i, sym in enumerate(ZZ):
            m = {"q_net_profit": 5000.0 - i * 1000, "q_profit_yoy": 10.0 - i * 6, "q_period_end": 20260930}
            await c.execute("INSERT INTO scores (symbol, statement, model, roe, metrics) VALUES ($1, 'standalone', 'v1', $2, $3::jsonb) "
                            "ON CONFLICT DO NOTHING", sym, 15.0 - i, json.dumps(m))
    try:
        names, symbols = C.index_from([[s, n] for s, (n, _) in ZZ.items()])
        q = "Make me a simple table of the three largest public sector banks with their latest net profit, ROE and gross NPA."
        async with seeded.pool.acquire() as c:
            card = await KT.kpi_table_card(c, q, names, symbols, today=TODAY)
        lines = card["text"].splitlines()
        assert lines[1] == "| Company | Net profit | Change on a year | ROE | Gross NPA |"         # the light table (27 Dec 2026)
        assert lines[3] == "| ZZ Alpha Bank Ltd | ₹5,000 Cr | up 10.0% | 15.0% | 3% |"
        assert lines[5].split(" | ")[1:3] == ["₹3,000 Cr", "down 2.0%"] and len([l for l in lines if l.startswith("| ZZ")]) == 3
        assert any("results filing: ZZ Alpha Bank (filed 5 Nov 2026, p.4)" in l for l in lines)
        # the same question over two quarters: the measures are the latest quarter's, so the whole question goes to the written answer
        async with seeded.pool.acquire() as c:
            assert await KT.kpi_table_card(c, q.replace("latest ", "") + " over the last two quarters", names, symbols, today=TODAY) is None
    finally:
        async with seeded.pool.acquire() as c:
            await c.execute("DELETE FROM scores WHERE symbol = ANY($1::text[])", list(ZZ))
