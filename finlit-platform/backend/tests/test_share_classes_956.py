"""Task #956: a company with two listed share classes is judged on ALL its shares (finlit/share_classes.py). The figures are the live ones of 28 Dec 2026."""
import copy
import json
from datetime import date

import pytest

from finlit import share_classes as sc, sharecheck, snapshot
from finlit.portfolio_overview import holding
from finlit.screener.compute import compute
from test_integration import store  # noqa: F401

TODAY = date(2026, 12, 28)
YEARS, ENDS = ["FY23", "FY24", "FY25", "FY26"], ["2023-03-31", "2024-03-31", "2025-03-31", "2026-03-31"]
Q, QE = ["Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def jain():
    """JISLDVREQS as stored: the provider's EPS on the DVR's 1.93 crore shares."""
    return {
        "summary": {"meta": {"symbol": "JISLDVREQS", "generatedAt": "2026-12-28T06:49:31+05:30"}, "profile": {"symbol": "JISLDVREQS", "marketCapCr": 31.93}, "quote": {"price": 16.55, "marketCapCr": 31.93, "refPrice": 16.55},
                    "keyMetrics": [{"key": "market_cap", "value": 31.93}, {"key": "pb", "value": 0.01}, {"key": "ev_ebitda", "value": 5.38}, {"key": "roe", "value": -0.88}]},
        "ratios": {"latest": {"market_cap": {"value": 31.93}, "pb": {"value": 0.01, "rule": "finedge"}, "ps": {"value": 0.0}, "pfcf": {"value": 0.15}, "ev_ebitda": {"value": 5.38}, "roe": {"value": -0.88},
                              "dividend_yield": {"value": 0.0}, "eps_cagr_5y": {"value": -42.64}}, "blanks": {}, "valuationHistory": {"periods": ["FY26"], "rows": {"pb": [0.01]}}},
        "financials": {"yearly": {"pl": {"periods": YEARS, "periodEnds": ENDS, "rows": {"revenue": [5747.58, 6147.3, 5779.34, 6399.52], "net_profit": [827.7, 45.24, 26.74, -24.61],
                                                                                        "eps": [428.99, 23.45, 13.86, -12.76], "diluted_shares_cr": [1.93] * 4}},
                                  "bs": {"periods": YEARS, "periodEnds": ENDS, "rows": {"total_equity": [5181.15, 5441.63, 5620.17, 5850.11], "borrowings": [3908.01, 3954.21, 3773.37, 4062.46],
                                                                                        "cash": [117.67, 87.52, 80.36, 122.07], "total_assets": [12000.0] * 4}},
                                  "cf": {"periods": YEARS, "periodEnds": ENDS, "rows": {"free_cash_flow": [-1212.67, 274.92, 597.32, 264.74], "operating": [45.0, 534.79, 842.77, 618.77]}}},
                       "quarterly": {"pl": {"periods": Q, "periodEnds": QE, "rows": {"revenue": [1597.58, 1823.97, 1508.37, 1576.66], "net_profit": [-41.86, -12.01, -14.93, 16.94],
                                                                                      "eps": [-21.7, -6.22, -7.74, 8.78], "diluted_shares_cr": [1.93] * 4}}},
                       "epsBasis": {"provider": "The provider's figure; ... about 1.9 crore shares", "providerKind": "same_count", "shareCountsCr": {"FY26": 1.93}}}}


def test_the_rows_are_nse_s_and_belong_together():
    for r in sc.ROWS:
        assert len(r.shares) == 2 and r.ends.get("2026-09-30", r.total) == r.total and r.until > r.day and all(n >= min(r.shares.values()) for n in r.ends.values())
    assert sc._OF["JISLDVREQS"].total == 733904295 and sc._OF["GATECHDVR"].total == 1787408130 and not sc.covers("TCS") and not sc.covers(None)


def test_the_value_behind_a_multiple_is_all_shares_at_this_share_s_price():
    assert sc.whole_value("JISLDVREQS", 16.55, 31.93, TODAY) == round(16.55 * 73.3904295, 4)
    assert sc.whole_value("GATECH", 0.52, 83.09, TODAY) == round(0.52 * 178.740813, 4)
    assert sc.whole_value("TCS", 3000, 1000000, TODAY) is None
    assert sc.whole_value("JISLDVREQS", 16.55, 31.93, date(2027, 4, 1)) is None                       # the row has run out: read the file again
    assert sc.whole_value("JISLDVREQS", 8.28, 31.93, TODAY) is None                                       # its value fits another count: a bonus or split
    for price, own in ((None, 31.93), (0, 31.93), (16.55, None), (True, 1)):
        assert sc.whole_value("JISLDVREQS", price, own, TODAY) is None


def test_before_and_after_for_the_three_live_pages():
    """(P/E, P/B, P/S, P/FCF) as the pages showed them, and as they are on all shares."""
    def after(sym, price, own, ttm, equity, sales, fcf):
        w = sc.whole_value(sym, price, own, TODAY)
        four = lambda v: {"periods": Q, "periodEnds": QE, "rows": v}   # noqa: E731
        vals, _ = snapshot._fallback_valuation(w, {}, four({"net_profit": [ttm / 4] * 4, "revenue": [sales / 4] * 4}), {"periods": ["FY26"], "rows": {"total_equity": [equity]}},
                                               {"periods": ["FY26"], "rows": {"free_cash_flow": [fcf]}}, set())
        return tuple(vals.get(k) for k in sc.MULTIPLES)
    # consolidated: profit and sales of Oct 2025 to Sep 2026, equity and free cash flow of FY26
    assert after("JISLDVREQS", 16.55, 31.93, -51.86, 5850.11, 6506.58, 264.74) == (None, 0.21, 0.19, 4.59)         # were none, 0.01, 0.00, 0.15
    gacm = (6.19, 107.61, 20.83, -35.99)                                                                          # ONE set for both shares
    dvr, own = after("GATECHDVR", 0.41, 7.78, *gacm), after("GATECH", 0.52, 83.09, *gacm)
    assert (dvr[0], dvr[2]) == (11.84, 3.52) and (own[0], own[2]) == (15.02, 4.46)                                  # were 0.91, 0.35 and 13.42, 2.10
    for a, b in ((dvr[0], own[0]), (dvr[2], own[2])):
        assert abs((a / 0.41) / (b / 0.52) - 1) < 0.005                                                             # one company: a multiple over the price is the same


def test_price_to_book_waits_for_a_balance_sheet_with_the_new_shares():
    assert sc.equity_fits("JISLDVREQS", "2026-03-31") and sc.equity_fits("TCS", None)
    assert not sc.equity_fits("GATECH", "2026-03-31") and not sc.equity_fits("GATECHDVR", "2026-03-31") and sc.equity_fits("GATECH", "2026-09-30") and not sc.equity_fits("GATECH", None)
    view = {"latest": {"pb": {"value": 0.86}, "pe": {"value": 15.02}}, "blanks": {}}
    sc.on_ratios(view, "GATECH", 92.9, "2026-03-31")
    assert "pb" not in view["latest"] and view["blanks"]["pb"] == sc.PB_WHY and view["latest"]["pe"]["value"] == 15.02


def test_both_shares_are_built_on_one_set_of_company_figures():
    """On 28 Dec 2026 the provider's quarters for GATECHDVR ended in March 2026, for GATECH in September."""
    from finlit.finedge import bundle_requests
    for statement in ("consolidated", "standalone"):
        a, b = bundle_requests("GATECHDVR", statement), bundle_requests("GATECH", statement)
        assert set(a) == set(b) and all(a[k] == b[k] for k in sc.COMPANY_PARTS)
        assert not [k for k in a if k not in sc.COMPANY_PARTS and a[k] == b[k]]                                       # price, candles, dividends, notices: each its own
    jain_ = bundle_requests("JISLDVREQS", "consolidated")
    assert jain_["pl_annual"][0].endswith("/JISLDVREQS") and set(sc.COMPANY_PARTS) <= set(jain_)
    assert sc.same_company("GATECHDVR") == sc.same_company("GATECH") == ("GATECH", "GATECHDVR") and sc.same_company("TCS") == ("TCS",)


@pytest.mark.integration
async def test_a_filing_read_under_one_share_counts_for_both(store):  # noqa: F811
    from finlit.resultsread import store as rs
    seen = []

    async def rows_for(conn, sym, basis):
        seen.append(sym)
        return []
    real, rs.rows_for = rs.rows_for, rows_for
    try:
        await rs.supplement(store, "GATECHDVR", {"statement": "consolidated"})
        await rs.supplement(store, "TCS", {"statement": "consolidated"})
    finally:
        rs.rows_for = real
    assert seen == ["GATECH", "GATECHDVR", "TCS"]


def test_eps_is_on_all_shares_at_the_period_s_end_or_blank():
    fin = jain()["financials"]
    sc.on_financials(fin, "JISLDVREQS")
    pl, q = fin["yearly"]["pl"]["rows"], fin["quarterly"]["pl"]["rows"]
    assert pl["eps"] == [None, 0.66, 0.39, -0.34] and pl["diluted_shares_cr"] == [None, 68.68, 69.11, 73.39] and q["eps"] == [-0.57, -0.16, -0.2, 0.23]
    assert pl["net_profit"] == [827.7, 45.24, 26.74, -24.61] and "both share classes" in fin["perShareNote"]
    assert fin["epsBasis"] == {"provider": sc.EPS_WHY, "providerKind": "all_classes", "shareCountsCr": {"FY24": 68.68, "FY25": 69.11, "FY26": 73.39}}
    once = copy.deepcopy(fin)
    sc.on_financials(fin, "JISLDVREQS")
    assert fin == once                                                                                  # the read of a report already right changes nothing
    table = {"periodEnds": ["2024-03-31", "2026-03-31"], "rows": {"net_profit": [1.13, 8.6], "eps": [0.01, 0.08]}}
    sc.on_table(table, "GATECH")
    assert table["rows"] == {"net_profit": [1.13, 8.6], "eps": [None, 0.07]}                       # before its bonus: no figure
    other = {"periodEnds": ["2026-03-31"], "rows": {"net_profit": [1.0], "eps": [5.0]}}
    sc.on_table(other, "TCS")
    assert other["rows"]["eps"] == [5.0] and sc.on_table(None, "GATECH") is None


def test_a_report_stored_before_is_right_at_once_and_waits_for_its_multiples():
    s = jain()
    got = {k: json.loads(sc.guard_body(k, json.dumps(v).encode(), "e", "JISLDVREQS")[0]) for k, v in s.items()}
    assert {m["key"]: m["value"] for m in got["summary"]["keyMetrics"]} == {"market_cap": 31.93, "pb": None, "ev_ebitda": None, "roe": -0.88}
    r = got["ratios"]
    assert set(r["latest"]) == {"market_cap", "roe", "dividend_yield"} and r["blanks"]["pb"] == sc.REWORK and r["blanks"]["ev_ebitda"] == sc.EV_WHY and r["blanks"]["eps_cagr_5y"] == sc.GROWTH_WHY
    assert r["valuationHistory"] == {"periods": [], "rows": {}} and got["financials"]["yearly"]["pl"]["rows"]["eps"][-1] == -0.34
    assert sc.guard_body("ratios", json.dumps(s["ratios"]).encode(), "e", "JISLDVREQS")[1] != "e"
    body = json.dumps(s["ratios"]).encode()
    assert sc.guard_body("ratios", body, "e", "TCS") == (body, "e") and sc.guard_body("price", body, "e", "GATECH") == (body, "e")


def test_a_report_built_with_the_rule_is_served_as_it_is():
    view = {"latest": {"pb": {"value": 0.21}, "ev_ebitda": {"value": 5.38}}, "blanks": {}}
    sc.on_ratios(view, "JISLDVREQS", 1214.6, "2026-03-31")
    assert view["latest"]["pb"]["value"] == 0.21 and "all 73,39,04,295 shares of both share classes" in view["latest"]["pb"]["note"] and "ev_ebitda" not in view["latest"]
    body = json.dumps(view).encode()
    assert sc.guard_body("ratios", body, "e", "JISLDVREQS") == (body, "e")
    summ = {"profile": {"shareClasses": True}, "keyMetrics": [{"key": "pb", "value": 0.21}]}
    assert sc.guard_body("summary", json.dumps(summ).encode(), "e", "JISLDVREQS")[1] == "e"
    sc.on_ratios(view, "JISLDVREQS", None)
    assert "pb" not in view["latest"] and view["blanks"]["pb"] == sc.CHECKING


def _build(symbol, price, own):
    return snapshot.build({"symbol": symbol, "statement": "consolidated", "symbol_row": {"symbol": symbol, "name": "Two Class Ltd", "nse_code": symbol},
                           "profile": {"symbol": symbol, "name": "Two Class Ltd"}, "quote": {symbol: {"current_price": price, "market_cap": own, "tradetime": f"{date.today().isoformat()}T15:30:00"}},
                           "daily_price_ratios": {"ratios": [{"date": "2026-12-24", "pb": 0.01, "ps": 0.01}]},
                           "daily_quotes": {"price": [{"quote_date": "2026-12-28", "close_price": price, "volume": 5}]}})


def test_a_new_build_marks_itself_keeps_its_own_value_and_is_not_refused():
    s = _build("JISLDVREQS", 16.55, 31.93)
    assert s["summary"]["profile"]["shareClasses"] is True and s["summary"]["quote"]["marketCapCr"] == 31.93 and s["ratios"]["shareClasses"] is True
    assert "ev_ebitda" not in s["ratios"]["latest"] and s["ratios"]["blanks"]["ev_ebitda"] == sc.EV_WHY and "pb" not in s["ratios"]["latest"]      # no equity here, and never the provider's 0.01
    assert not [i for i in s["summary"]["dataQuality"]["checks"]["issues"] if i.get("severity") == "critical"]
    plain = _build("TCS", 16.55, 31.93)
    assert "shareClasses" not in plain["summary"]["profile"] and "shareClasses" not in plain["ratios"]


def test_the_screener_reads_the_same_figures():
    m = compute(jain())
    assert m["market_cap"] == 31.93 and not [k for k in ("pb", "ps", "ev_ebitda", "enterprise_value", "ev_sales") if m.get(k) is not None]
    assert m["eps"] == -0.34 and round(m["book_value_ps"], 2) == 79.71 and round(m["price_cfo"], 2) == 1.96 and round(m["fcf_yield"], 1) == 21.8
    new = jain()
    new["summary"]["profile"]["shareClasses"], new["ratios"] = True, {"latest": {"pb": {"value": 0.21, "rule": "classes"}, "ps": {"value": 0.19, "rule": "classes"}}, "shareClasses": True}
    m = compute(new)
    assert (m["pb"], m["ps"]) == (0.21, 0.19)
    other = jain()
    other["summary"]["profile"]["symbol"] = "TCS"
    kept = copy.deepcopy(other)
    assert compute(other)["pb"] == 0.01 and other == kept


def test_the_portfolio_and_the_count_check_follow():
    parts = {"summary": {**jain()["summary"], "statement": "consolidated"}, "ratios": {"latest": {"pb": {"value": 0.01}, "pe": None}, "blanks": {}},
             "financials": {"yearly": {"periods": YEARS, "ends": ENDS, "rows": {"net_profit": [1.0] * 4, "eps": [428.99, 23.45, 13.86, -12.76]}, "equity": [5850.11]}, "quarterly": {}}}
    row = holding("JISLDVREQS", copy.deepcopy(parts), None, False)
    assert row["ratios"]["pb"]["value"] is None and row["financials"]["year"]["eps"].get("value") is None and row["marketCapCr"] == 31.93
    held = {"cr": 73.39, "day": TODAY, "source": "filing"}
    assert sharecheck.judge("JISLDVREQS", 16.55, 31.93, held) is None                                 # the accounts are on both classes, its value on one: no finding
    assert sharecheck.judge("JISLDVREQS", 16.55, 63.86, held)["held"]["cr"] == 1.9294304              # twice its count: a finding, against its own row


@pytest.mark.integration
async def test_the_page_s_sections_come_out_right_from_the_store(store):  # noqa: F811
    s = jain()
    await store.save_snapshot("JISLDVREQS", "consolidated", s)
    assert json.loads((await store.get_section("JISLDVREQS", "consolidated", "financials"))[0])["yearly"]["pl"]["rows"]["eps"][-1] == -0.34
    assert "pb" not in json.loads((await store.get_section("JISLDVREQS", "consolidated", "ratios"))[0])["latest"]
    from finlit import seofacts
    async with store.pool.acquire() as conn:
        facts, _ = await seofacts.company_facts(conn, "JISLDVREQS", True)
        assert not {"pb", "ev_ebitda"} & set((facts or {}).get("metrics") or {})
        assert json.loads(await conn.fetchval("SELECT body FROM snapshots WHERE symbol = 'JISLDVREQS' AND section = 'ratios'"))["latest"]["pb"]["value"] == 0.01      # the stored row stays
    kept = {"price": 16.55, "metrics": {"pb": {"v": 0.01}, "roe": {"v": -0.88}}}
    assert sc.on_facts(kept, "JISLDVREQS")["metrics"] == {"roe": {"v": -0.88}} and sc.on_facts(kept, "TCS") is kept


@pytest.mark.integration
async def test_the_dvr_carries_the_exchange_s_name_and_no_two_pages_the_same_title(store):  # noqa: F811
    from finlit import seo
    from finlit.normalize.market import profile
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series, inst_type, name) VALUES ('NSE', $1, $2, $3, $4, $5, $6)", [
            ("1", "GATECH", "INE224E01028", "EQ", "ES", "GACM Technologies"), ("2", "GATECHDVR", "INE224E01036", "EQ", "ES", "GACM Technologies DVR"),
            ("3", "TCS", "INE467B01029", "EQ", "ES", "Tata Consultancy Services")])
        for _ in range(2):
            await store.upsert_companies([{"symbol": s, "name": n, "nse_code": s} for s, n in (("GATECH", "GACM Technologies Ltd"), ("GATECHDVR", "GACM Technologies Ltd"), ("TCS", "Tata Consultancy Services Ltd"))])
            names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies")}
            assert names == {"GATECH": "GACM Technologies Ltd", "GATECHDVR": "GACM Technologies DVR", "TCS": "Tata Consultancy Services Ltd"}
    pages = {s: seo.render_company("https://finlitventures.com", s, names[s], None) for s in ("GATECH", "GATECHDVR")}
    assert pages["GATECH"].title.startswith("GACM Technologies Share Price") and pages["GATECHDVR"].title.startswith("GACM Technologies DVR Share Price")
    p = profile({"symbol": "GATECH", "name": "GACM Technologies Ltd"}, {"symbol": "GATECHDVR", "name": "GACM Technologies DVR", "nse_code": "GATECHDVR"})
    assert (p["name"], p["legalName"]) == ("GACM Technologies DVR", "GACM Technologies Ltd")
    q = profile({"symbol": "TCS", "name": "Tata Consultancy Services Ltd"}, {"symbol": "TCS", "name": "Tata Consultancy Services Ltd"})
    assert q["name"] == "Tata Consultancy Services Ltd" and "legalName" not in q
