"""Task #655, calibration step (27 Dec 2026): faults that made funds Red. 866 funds were read from the live site: 55% had a Red against the rulebook's 3-8%.
The exit-load texts are AMFI's own (scheme details, read Nov-Dec 2026)."""

from __future__ import annotations

import io
from datetime import date

import httpx
import openpyxl
import pytest

from finlit.mfflags import caplist, config, defaults, engine, exitload, job
from finlit.mfscreen import calc as SC

from test_mf_red_flags_655 import ANCHOR, fund, flags_of, navs, peers, universe  # noqa: E402

JUN, DEC = SC.month_key(date(2026, 6, 30)), SC.month_key(date(2026, 12, 31))


def ine(n: int, kind: str = "01") -> str:
    return f"INE{n:04d}{kind}{n % 1000:03d}"


SIZES = {ine(i): "large" if i <= 100 else "mid" if i <= 250 else "small" for i in range(1, 2501)}


def port(parts, mk=ANCHOR):
    """parts: [(company number or full ISIN, class, %)]"""
    return [{"mk": mk, "as_of": SC.month_last(mk).isoformat(), "holdings": [[f"C{i}", i if isinstance(i, str) else ine(i), None, c, p] for i, c, p in parts]}]


def e1(parts, ckey="mid-cap", lists=None, mk=ANCHOR, tab="equity"):
    f = fund("x", ckey, tab, by=navs(84, 0.01, 5), ports=port(parts, mk))
    U = universe([*peers(ckey=ckey, tab=tab), f], cap_lists=[(JUN, SIZES)] if lists is None else lists)
    return engine.evaluate(U)["x"]


def spread(first, n, total, cls="e"):
    return [(first + i, cls, total / n) for i in range(n)]


# ---------------------------------------------------------------------------------------------- E1: AMFI's list, never today's market cap

def test_size_minimums_are_read_from_amfis_list():
    ok = {x["id"] for x in e1(spread(101, 20, 72) + spread(1, 10, 25))["flags"]}
    assert "E1" not in ok
    red = {x["id"]: x for x in e1(spread(101, 20, 55) + spread(1, 10, 42))["flags"]}["E1"]
    assert red["level"] == "red" and red["critical"] and red["sentence"] == (
        "Mid caps were 55.0% of the fund at the end of Nov 2026, below what its SEBI category requires.")
    near = {x["id"]: x for x in e1(spread(101, 20, 67) + spread(1, 10, 30))["flags"]}["E1"]
    assert near["level"] == "amber"


def test_a_company_missing_from_the_list_can_never_make_a_breach():
    """A company listed after June is on no list: 63% mid caps with 4% unlisted-by-AMFI may well be 67%, so it is Amber, and the sentence says so."""
    x = {x["id"]: x for x in e1(spread(101, 20, 63) + spread(1, 10, 30) + [(9001, "e", 4.0)])["flags"]}["E1"]
    assert x["level"] == "amber" and x["sentence"].endswith("A further 4.0% was in companies not on AMFI's latest size list.")
    y = {x["id"]: x for x in e1(spread(101, 20, 60) + spread(1, 10, 33) + [(9001, "e", 4.0)])["flags"]}["E1"]
    assert y["level"] == "red"


def test_without_a_list_for_the_month_nothing_is_said_about_the_size_minimums():
    parts = spread(101, 20, 30) + spread(1, 10, 67)
    for lists in ([], [(SC.month_key(date(2025, 12, 31)), SIZES)]):
        r = e1(parts, lists=lists)
        assert "E1" not in {x["id"] for x in r["flags"]}
        assert any(n["id"] == "E1" and "AMFI" in n["why"] for n in r["notEnough"])
    assert not any(n["id"] == "E1" for n in e1(parts)["notEnough"])


def test_in_the_month_a_new_list_takes_over_the_milder_answer_stands():
    new = {**SIZES, **{ine(i): "large" for i in range(101, 121)}}               # the new list moves all 20 holdings up to large
    lists = [(DEC, new), (JUN, SIZES)]
    parts = spread(101, 20, 72) + spread(1, 10, 25)
    assert caplist.usable(lists, DEC) == [SIZES] and caplist.usable(lists, DEC + 1) == [new, SIZES] and caplist.usable(lists, DEC + 2) == [new]
    U = universe([], cap_lists=lists)
    f = fund("x", "mid-cap")
    H = lambda mk: port(parts, mk)[0]["holdings"]   # noqa: E731
    assert engine.size_test(U, f, H(DEC + 1), DEC + 1) is None
    assert engine.size_test(U, f, H(DEC + 2), DEC + 2)[0] == "red"


def test_reits_count_as_equity_and_invits_do_not():
    """WhiteOak Capital Dividend Yield Fund, Nov 2026: 22.9% shares and 67% listed REITs was shown as a critical breach of the 80% floor."""
    reits = [("INE041025011", "o", 34.0), ("INE0FDU25010", "o", 33.0)]
    shares = spread(1, 20, 23)
    assert "E1" not in {x["id"] for x in e1(shares + reits, "dividend-yield")["flags"]}
    inv = {x["id"]: x for x in e1(shares + [("INE0H7R23014", "o", 34.0), ("INE0KXY23015", "o", 33.0)], "dividend-yield")["flags"]}["E1"]
    assert inv["level"] == "red" and inv["value"] == 23.0
    # H1: REITs help a hybrid reach its least equity; the most is read on shares alone
    bal = e1(spread(1, 20, 38) + [("INE041025011", "o", 8.0)] + [("GOI", "d", 54.0)], "balanced-hybrid", tab="hybrid")
    assert "H1" not in {x["id"] for x in bal["flags"]}
    cons = e1(spread(1, 20, 20) + [("INE041025011", "o", 8.0)] + [("GOI", "d", 72.0)], "conservative-hybrid", tab="hybrid")
    assert "H1" not in {x["id"] for x in cons["flags"]}


def test_the_size_mix_is_recorded_by_amfis_list_under_its_own_name():
    f = fund("x", "mid-cap", ports=port(spread(101, 20, 72) + spread(1, 10, 24)))
    f.benchmark = None
    rows = job.new_history(universe([f], cap_lists=[(JUN, SIZES)]), {"x": "Equity Scheme - Mid Cap Fund"})
    assert [r[1] for r in rows if "mix" in r[1]] == [engine.MIX_KIND] and '"mid": 75.0' in next(r[3] for r in rows if r[1] == engine.MIX_KIND)
    assert not [r for r in job.new_history(universe([fund("y", "mid-cap", ports=f.ports)]), {"y": "Equity Scheme - Mid Cap Fund"}) if "mix" in r[1]]


# ---------------------------------------------------------------------------------------------- the list itself

def workbook(large=100, mid=150, small=2200) -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Average Market Capitalization of listed companies during the six months ended 30 June 2026"])
    ws.append(["Sr. No.", "Company name", "ISIN", "BSE Symbol", "BSE 6 month Avg", "NSE Symbol", "NSE avg", "MSEI", "MSEI avg", "Average", "Categorization as per SEBI Circular"])
    for i in range(1, large + mid + small + 1):
        ws.append([i, f"Company {i}", ine(i), f"C{i}", 10.5, f"C{i}", 10.5, "-", None, 10.5,
                   "Large Cap" if i <= large else "Mid Cap" if i <= large + mid else "Small Cap"])
    b = io.BytesIO()
    wb.save(b)
    return b.getvalue()


PAGE = ('<a href="https://portal.amfiindia.com/spages/AverageMarketCapitalization30Jun2026.xlsx">x</a> '
        '<a href="https://www.amfiindia.com/Themes/Theme1/downloads/AverageMarketCapitalization30Jun2025.pdf">y</a>')


def test_the_newest_workbook_on_amfis_page_is_found_and_a_short_file_is_refused():
    assert caplist.link(PAGE) == (date(2026, 6, 30), "https://portal.amfiindia.com/spages/AverageMarketCapitalization30Jun2026.xlsx")
    assert caplist.link(PAGE + PAGE.replace("30Jun2026", "31Dec2026"))[0] == date(2026, 12, 31) and caplist.link("<html>") is None
    s = caplist.parse(workbook())
    assert s[ine(100)] == "large" and s[ine(101)] == "mid" and s[ine(251)] == "small" and len(s) == 2450
    for bad in (workbook(small=300), workbook(large=40)):
        with pytest.raises(ValueError):
            caplist.parse(bad)
    assert caplist.unpack({"lists": [caplist.pack(date(2026, 6, 30), s)]}) == [(JUN, s)] and caplist.unpack(None) == []
    assert [caplist.due(d) for d in (date(2026, 12, 27), date(2027, 1, 3), date(2026, 7, 1), date(2026, 6, 30))] == [
        date(2026, 6, 30), date(2026, 12, 31), date(2026, 6, 30), date(2025, 12, 31)]


from test_mf import needs_db, store  # noqa: E402,F401  (fixture)


@needs_db
async def test_the_nightly_step_asks_amfi_only_while_the_half_years_list_is_missing(store):  # noqa: F811
    asked = []

    def handler(req):
        asked.append(str(req.url))
        return httpx.Response(200, text=PAGE) if "categorisation" in str(req.url) else httpx.Response(200, content=workbook())
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_meta WHERE key = $1", caplist.KEY)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
        first = await caplist.step(store, c, date(2026, 12, 27))
        assert first == {"status": "ok", "asOf": "2026-06-30", "fetched": True, "companies": 2450} and len(asked) == 2
        assert (await caplist.step(store, c, date(2026, 12, 28)))["fetched"] is False and len(asked) == 2          # held: no request at all
        jan = await caplist.step(store, c, date(2027, 1, 3))                                                        # due, not out yet: the held one stays
        assert jan["status"] == "ok" and jan["asOf"] == "2026-06-30" and len(asked) == 3
        assert (await caplist.step(store, c, date(2027, 2, 20)))["status"] == "late"
    async with store.pool.acquire() as conn:
        assert [m for m, _ in await caplist.load(conn)] == [JUN]
        await conn.execute("DELETE FROM mf_meta WHERE key = $1", caplist.KEY)


# ---------------------------------------------------------------------------------------------- C6: what is not an exit load

@pytest.mark.parametrize("text, want", [
    # free allowances, once read as 12% and 10% loads
    ("Redemption/Switch-out/SWP/STP on or before expiry of 365 days from the date of allotment: If the withdrawal amount or switched out amount is not more than "
     "12% of the original cost of investment-NIL; Redemption/Switch-out/SWP/STP on or before expiry of 365 days from the date of allotment: If the withdrawal "
     "amount or switched out amount is more than 12% of the original cost of investment-1%; Redemption/Switch-out/SWP/STP after expiry of 365 days", (1.0, 365)),
    ("Nil Exit load – for 10% of the units purchased or switched-in on or before 7 days from the date of allotment. All units redeemed /switched out in excess of "
     "the 10% load free units will be subject to the below mentioned exit load. 0.25% - if Units are redeemed/switched-out on or before 7 days from the date of "
     "allotment; Nil - if redeemed after 7 days from the date of allotment", (0.25, 7)),
    ("a) For Redemption/switch out - of up to 10% of the initial units allotted - within 30 days from the date of allotment - NIL b) Any Redemption/Switch out - in "
     "excess of the above mentioned limit would be subject to an exit load of 0.50%, if the units are switched out within 30 days", (0.5, 30)),
    ("(i) If units redeemed or switched out are upto 10% (limit) of the units purchased or switched in within 3 months from the date of allotment – Nil (ii) If "
     "units redeemed or switched out are over and above the limit within 3 months from the date of allotment – 1% of the applicable NAV", (1.0, 91)),
    ("For redemption / switch out of upto 10% of the initial investment amount (limit) purchased or switched in within 1 year from the date of allotment: Nil. If "
     "units redeemed or switched out are in excess of the limit within 1 year from the date of allotment: 1%", (1.0, 365)),
    # old entry and sales loads: nobody pays them on the way out
    ("2.25% ON ON-GOING SALES", (None, None)), ("2.25% on going sales load", (None, None)),
    ("Entry load: 2.5% for applications below Rs. 5 crores and Nil for applications of Rs. 5 crs and above. For SIP and STP / switches from Multi Manager "
     "Schemes, entry load of 2.5% will be applicable.", (None, None)),
    ("2.25% for eachPurchase/switch in ofunits less than Rs. 5crores in valueNil for eachPurchase/switch in ofunits, equal to orgreater than Rs. 5crores", (None, None)),
    ("For Applications received through Brokers :-; For Applications below Rs. 5 Crores - 2.25%, For Applications of Rs. 5 Crores or above - Nil; For SIP - 2.25% "
     "per transaction; Exit Load: For Investments of Less than Rs. 5 Crores, if redeemed within 12 Months from the date of allotment. - 1%; For Investments of "
     "greater than or equal to Rs. 5 Crores, if redeemed within 6 Months from the date of allotment – 2%", (2.0, 365)),
    # real exit loads stay as they were
    ("Exit load, Upto 3% of NAV", (3.0, None)), ("5% Exit Load ,if Redeemed befor Maturity", (5.0, None)), ("within 1 year 2.25%", (2.25, 365)),
    ("1.00%", (1.0, None)), ("Nil", (None, None)), ("Holding period <18 months: 1%; Holding period >=18 months: Nil", (1.0, 548)),
    ("For redemption / switch-out of units within 365 days from the date of allotment: 3.00% of applicable NAV. For redemption / switch-out of units after 365 "
     "days but within 730 days from the date of allotment: 2.00% of applicable NAV.", (3.0, 730)),
    (None, (None, None)), ("  ", (None, None)),
])
def test_only_a_load_on_the_way_out_is_read(text, want):
    assert exitload.figures(text) == want


# ---------------------------------------------------------------------------------------------- R4 and M5

def test_a_fixed_risk_free_rate_never_flags_an_overnight_fund():
    ps = peers(10, "overnight", "debt", monthly=0.0044, ter_direct=0.1)                 # about 5.4% a year: below the assumed 6%
    res = engine.evaluate(universe([*ps]))
    assert all("R4" not in {x["id"] for x in r["flags"]} for r in res.values())
    assert all("R4" not in {x["id"] for x in r["notEnough"]} for r in res.values())
    gilt = engine.evaluate(universe([fund(f"g{i}", "gilt", "debt", navs(84, 0.002, i)) for i in range(10)]))   # a real loss against 6% still counts elsewhere
    assert all(flags_of(gilt, f"g{i}")["R4"]["level"] == "amber" for i in range(10))      # Amber at most since the owner's choice of 2 Jan 2027


def test_one_other_scheme_is_not_a_track_record():
    def res(n_other):
        weak = [fund(f"w{i}", by=navs(84, 0.001, i), managers=["A. Rao"]) for i in range(n_other)]
        return engine.evaluate(universe([*peers(20), *weak, fund("mine", by=navs(84, 0.03, 77), managers=["A. Rao"])], as_written=True))
    assert "M5" not in flags_of(res(1), "mine") and "M5" not in flags_of(res(2), "mine")
    assert flags_of(res(3), "mine")["M5"]["level"] == "red"
    assert config.default_thresholds().get("M5", "param", "min_others") == 3
    assert not any(p in ("large_rank", "mid_rank") for _, _, _, p, _, _ in defaults.D)


# ---------------------------------------------------------------------------------------------- the owner's choice of 27 Dec 2026: Red for serious problems only

SOFT = {"A1", "A3", "A4", "A5", "A7", "R1", "I4", "I5", "C1", "C5", "C6", "M3", "M5"}


def test_cost_size_and_flow_rules_are_amber_at_most_and_a_row_set_to_0_brings_the_rulebooks_level_back():
    f = lambda **k: fund("f", exit_pct=3.0, exit_days=365, aum_m={ANCHOR: 30.0}, **k)   # noqa: E731
    fl = flags_of(engine.evaluate(universe([*peers(), f()])), "f")
    assert fl["C6"]["level"] == fl["A1"]["level"] == "watch"                           # Amber at most (27 Dec), then Watch (2 Jan 2027)
    U = universe([*peers(), f()])
    U.T.v[("C6", "all", "param", "shows_as_watch")] = 0
    assert flags_of(engine.evaluate(U), "f")["C6"]["level"] == "amber"
    U.T.v[("C6", "all", "param", "red_shows_as_amber")] = 0
    fl = flags_of(engine.evaluate(U), "f")
    assert fl["C6"]["level"] == "red" and fl["A1"]["level"] == "watch"
    rows = {(r[0], r[1]) for r in defaults.D if r[3] in ("red_shows_as_amber", "one_level_softer")}
    assert rows == {(i, "all") for i in SOFT | {"R4", "R5", "P7"}} | {("E4", "sectoral-thematic")}


def test_distributor_commission_shows_one_level_softer():
    def c5(gap):
        r = engine.evaluate(universe([*peers(), fund("f", ter_direct=0.6, ter_regular=0.6 + gap)]))
        return flags_of(r, "f").get("C5", {}).get("level")
    assert (c5(1.6), c5(1.1), c5(0.5)) == ("watch", None, None)                        # Red -> Amber (27 Dec) -> Watch (2 Jan 2027)


def test_a_single_stock_weight_is_softer_only_for_sector_funds():
    def e4(ckey, w):
        r = e1([(1, "e", w)] + spread(2, 30, 95 - w), ckey)
        return {x["id"]: x for x in r["flags"]}.get("E4")
    assert e4("flexi-cap", 12.0)["level"] == "red" and e4("flexi-cap", 12.0)["critical"] and e4("flexi-cap", 8.5)["level"] == "amber"
    s = e4("sectoral-thematic", 12.0)
    assert s["level"] == "amber" and not s["critical"] and e4("sectoral-thematic", 8.5) is None


def test_long_underperformance_stays_red_and_only_reds_shown_count_for_a_fund_of_funds():
    fl = flags_of(engine.evaluate(universe([*peers(), fund("lag", by=navs(84, 0.002, 1))])), "lag")
    assert fl["P1"]["level"] == "red"
    small = fund("small", by=navs(84, 0.012, 3), aum_m={ANCHOR: 30.0})                                    # Red by the rulebook's size trigger, Amber as shown
    fof = fund("fof", "fof-domestic", "other", ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": [["Small Fund", "INF000000001", None, "o", 95.0]]}])
    U = universe([*peers(), small, fof], isin_fkey={"INF000000001": "small"})
    res = engine.evaluate(U)
    assert flags_of(res, "small")["A1"]["level"] == "watch" and "H8" not in flags_of(res, "fof")
    W = universe([*peers(), small, fof], as_written=True, isin_fkey={"INF000000001": "small"})
    assert flags_of(engine.evaluate(W), "fof")["H8"]["level"] == "red"


# ---------------------------------------------------------------------------------------------- the owner's Amber round, 2 Jan 2027 (choice 3)

WATCH = SOFT | {"M6", "I8"}


def test_the_amber_round_of_2_jan_2027_keeps_every_line_and_red_for_limits_and_long_underperformance():
    """Choice 3 of the table on workspace task #655: cost, size, outflow, volatility and manager rules, and thin ETF trading, show as Watch; Sharpe,
    Sortino and rank slide are Amber at most. Estimated on the 2,097 live funds: Red 16.1% -> 9.3%, Amber 60.0% -> 20.8%."""
    rows = {r[0] for r in defaults.D if r[3] == "shows_as_watch" and r[1] == "all"}
    assert rows == WATCH
    # thin ETF trading: a Red trigger shows as Watch, and the line stays in the answer with its sentence and date
    etf = fund("e", "etf", "other", etf_traded=3.0e5, etf_traded_date=date(2026, 12, 31))
    i8 = flags_of(engine.evaluate(universe([etf])), "e")["I8"]
    assert i8["level"] == "watch" and not i8["critical"] and "a day on NSE" in i8["sentence"] and i8["dataDate"] == "2026-12-31"
    assert flags_of(engine.evaluate(universe([etf], as_written=True)), "e")["I8"]["level"] == "red"
    # long underperformance stays Red; a poor Sharpe alone is Amber at most
    lag = flags_of(engine.evaluate(universe([*peers(), fund("lag", by=navs(84, 0.002, 1))])), "lag")
    assert lag["P1"]["level"] == "red" and lag.get("R4", {}).get("level") in (None, "amber")
    # a broken limit stays Red and critical: one stock above 9.5% of a diversified fund
    heavy = fund("heavy", ports=[{"mk": ANCHOR, "as_of": "2026-11-30", "holdings": [[f"S{i}", f"INE{i:09d}", "Banks", "e", w, 1, 1]
                                                                                    for i, w in enumerate([12.0] + [2.9] * 30)]}])
    e4 = flags_of(engine.evaluate(universe([*peers(), heavy])), "heavy")["E4"]
    assert e4["level"] == "red" and e4["critical"]
