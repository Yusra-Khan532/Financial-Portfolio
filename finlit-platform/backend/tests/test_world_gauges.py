"""Global Desk Part 26 (docs/WORLD.md, task #581): FinLit-computed gauges (world/gauges.py, world/gauge_feeds.py, world/gauges_api.py, table
world_gauges, migration 191).

Gold tests: every formula against values worked out by hand (the working is in the comments) for at least three days from fixed inputs, plus the
blanks and their reasons. Then the feeds' parsers on recorded answers, the job end to end against a fake network (each stored value is
reproduced from its stored inputs), the routes, the register and the wording of every line FinLit writes."""
import io
import json
import math
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

import httpx
import pytest

from finlit import wording
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import gauge_feeds as F
from finlit.world import gauges as G
from finlit.world import gauges_api, register, topics
from finlit.world.register_data import SOURCES
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures" / "world" / "gauges"
SEED = {s["id"]: s for s in SOURCES}
NOW = datetime(2026, 12, 7, 2, 0, tzinfo=timezone.utc)      # a Monday morning (UTC): every US session of the week before is complete


# ------------------------------------------------------------------------------------------------ gold tests: overnight India signal
def _session(rupee, prices, smin=None, complete=True):
    bucket = {"HDB": "financial", "IBN": "financial", "INFY": "it", "WIT": "it", "RDY": "health", "INDA": "broad", "EPI": "broad"}
    return {"session": {"date": "2026-12-04", "complete": complete}, "weights": G.NIFTY_SECTORS,
            "rupee": {"open": rupee[0], "close": rupee[1]},
            "instruments": [{"symbol": s, "bucket": bucket[s], "open": o, "close": c} for s, (o, c) in prices.items()], "smallCaps": smin}


def test_overnight_signal_gold():
    # weights: financial 39.18, IT 7.91, healthcare 4.52, the rest 100 - 51.61 = 48.39 (NSE Indices factsheet of 30 Nov 2026)
    # Day 1: the rupee 90.00 -> 90.90 (x 1.01). In rupees: HDB 30 -> 30.3: 1.01 x 1.01 - 1 = 2.01%; IBN flat: 1.00%; INFY 20 -> 19.8:
    # 0.99 x 1.01 - 1 = -0.01%; WIT 1.00%; RDY 1.00%; INDA 50 -> 50.5: 2.01%; EPI 1.00%. Averages: financial 1.505, IT 0.495, health 1.0,
    # rest 1.505. 0.3918 x 1.505 + 0.0791 x 0.495 + 0.0452 x 1.0 + 0.4839 x 1.505 = 0.589659 + 0.0391545 + 0.0452 + 0.7282695 = 1.402283 -> 1.40
    c = G.work_overnight(_session((90.0, 90.9), {"HDB": (30, 30.3), "IBN": (40, 40), "INFY": (20, 19.8), "WIT": (3, 3), "RDY": (15, 15),
                                                 "INDA": (50, 50.5), "EPI": (40, 40)}, smin={"open": 70, "close": 70}))
    assert c.value == 1.40 and c.sum.endswith("= +1.40%") and "0.3918 × (+1.51%)" in c.sum
    assert any("SMIN" in line and "+1.00%" in line for line in c.lines)          # shown beside the figure, not in it
    # Day 2: the rupee flat (92 -> 92). HDB, IBN -1%; INFY, WIT +1%; RDY 0; INDA, EPI -1%.
    # -0.3918 + 0.0791 + 0 - 0.4839 = -0.7966 -> -0.80
    c = G.work_overnight(_session((92.0, 92.0), {"HDB": (28, 27.72), "IBN": (37, 36.63), "INFY": (13, 13.13), "WIT": (2.2, 2.222),
                                                 "RDY": (15, 15), "INDA": (52, 51.48), "EPI": (45, 44.55)}))
    assert c.value == -0.80
    # Day 3: only HDB, INDA and EPI priced (IT and healthcare missing): the weights 39.18 and 48.39 cover 87.57% and are scaled to 100%.
    # The rupee 90 -> 89.1 (x 0.99): HDB 30 -> 30.6: 1.02 x 0.99 - 1 = 0.98%; INDA 50 -> 51: 0.98%; EPI 40 -> 40.4: 1.01 x 0.99 - 1 = -0.01%.
    # Rest = (0.98 - 0.01) / 2 = 0.485. (39.18 / 87.57) x 0.98 + (48.39 / 87.57) x 0.485 = 0.4384653 + 0.2680045 = 0.7064698 -> 0.71
    c = G.work_overnight(_session((90.0, 89.1), {"HDB": (30, 30.6), "INDA": (50, 51), "EPI": (40, 40.4)}))
    assert c.value == 0.71 and any("IT, Healthcare" in line for line in c.lines)


def test_overnight_signal_blanks_say_why():
    assert "rupee" in G.work_overnight(_session((None, 92.0), {"INDA": (50, 51)})).why
    assert "INDA nor EPI" in G.work_overnight(_session((92.0, 92.0), {"HDB": (30, 30.6)})).why
    # the broad market alone is 48.39% of the weight: under 75%, no figure
    assert G.work_overnight(_session((92.0, 92.0), {"INDA": (50, 51)})).why.startswith("Only 48%")


# ------------------------------------------------------------------------------------------------ gold tests: ADR premium
def _adrs(fx, rows):
    ratio = {"INFY": 1, "WIT": 1, "HDB": 3, "IBN": 2, "RDY": 1}
    nse = {"INFY": "INFY", "WIT": "WIPRO", "HDB": "HDFCBANK", "IBN": "ICICIBANK", "RDY": "DRREDDY"}
    return {"date": "2026-12-04", "rupee": {"rate": fx},
            "adrs": [{"adr": a, "nse": nse[a], "ratio": ratio[a], "adrClose": p, "nseClose": n, "nseDate": "2026-12-04"} for a, (p, n) in rows.items()]}


def test_adr_premium_gold():
    # Day 1, 90 rupees a dollar: INFY 20 x 90 / 1 = 1800 against 1800: 0%; WIT 3 x 90 = 270 against 250: +8%; HDB 30 x 90 / 3 = 900 against
    # 900: 0%; IBN 40 x 90 / 2 = 1800 against 1750: +2.857143%; RDY 15 x 90 = 1350 against 1400: -3.571429%.
    # (0 + 8 + 0 + 2.857143 - 3.571429) / 5 = 7.285714 / 5 = 1.457143 -> 1.46
    c = G.work_adr_premium(_adrs(90.0, {"INFY": (20, 1800), "WIT": (3, 250), "HDB": (30, 900), "IBN": (40, 1750), "RDY": (15, 1400)}))
    assert c.value == 1.46 and c.sum == "(0.00 + 8.00 + 0.00 + 2.86 − 3.57) ÷ 5 = +1.46%"
    # Day 2, 92: INFY 13 x 92 = 1196 against 1170: +2.222222%; HDB 28.5 x 92 / 3 = 874 against 850: +2.823529%; IBN 37 x 92 / 2 = 1702 against
    # 1702: 0%; WIT and RDY have no NSE close. (2.222222 + 2.823529 + 0) / 3 = 1.681917 -> 1.68
    c = G.work_adr_premium(_adrs(92.0, {"INFY": (13, 1170), "HDB": (28.5, 850), "IBN": (37, 1702), "WIT": (2.2, None), "RDY": (15, None)}))
    assert c.value == 1.68
    # Day 3, 95: INFY 12 x 95 = 1140 against 1140: 0; WIT 2 x 95 = 190 against 200: -5%; HDB 30 x 95 / 3 = 950 against 1000: -5%; IBN 40 x 95 / 2
    # = 1900 against 1900: 0; RDY 16 x 95 = 1520 against 1520: 0. (-5 - 5) / 5 = -2.00
    c = G.work_adr_premium(_adrs(95.0, {"INFY": (12, 1140), "WIT": (2, 200), "HDB": (30, 1000), "IBN": (40, 1900), "RDY": (16, 1520)}))
    assert c.value == -2.00
    # two ADRs with both prices: no figure, and why
    c = G.work_adr_premium(_adrs(95.0, {"INFY": (12, 1140), "WIT": (2, 200), "HDB": (30, None)}))
    assert c.value is None and c.why.startswith("Only 2 of the five ADRs")


# ------------------------------------------------------------------------------------------------ gold tests: dollar gauge
def _dollar(us, ecb, boe, boj):
    ab = [{"bank": b, "name": n, "rate": r, "date": "2026-12-03"} for (_s, b, n, _sid), r in zip(G.RATES_ABROAD, (ecb, boe, boj))]
    return {"date": "2026-12-04", "us": {"rate": us, "date": "2026-12-04"}, "abroad": ab,
            "index": {"value": 124.0, "date": "2026-12-04"}, "monthAgo": {"value": 120.0, "date": "2026-11-04"}}


def test_dollar_gauge_gold():
    # US 4.00: leads 4.00 - 2.00 = 2.00, 4.00 - 4.25 = -0.25, 4.00 - 0.50 = 3.50; (2.00 - 0.25 + 3.50) / 3 = 5.25 / 3 = 1.75
    c = G.work_dollar(_dollar(4.00, 2.00, 4.25, 0.50))
    assert c.value == 1.75 and c.sum == "(2.00 − 0.25 + 3.50) ÷ 3 = 1.75 points"
    assert any("124.00" in line and "+3.33%" in line for line in c.lines)    # 124 / 120 - 1 = 3.33%, beside the figure
    # US 3.88: 3.88 - 2.50 = 1.38; 3.88 - 4.00 = -0.12; 3.88 - 1.227 = 2.653; 3.913 / 3 = 1.304333 -> 1.30
    assert G.work_dollar(_dollar(3.88, 2.50, 4.00, 1.227)).value == 1.30
    # US 5.33: 1.33, 0.08, 5.43 (a negative BoJ rate, -0.10); 6.84 / 3 = 2.28
    assert G.work_dollar(_dollar(5.33, 4.00, 5.25, -0.10)).value == 2.28
    c = G.work_dollar(_dollar(5.33, 4.00, 5.25, None))
    assert c.value is None and c.why == "No rate stored yet for Bank of Japan."


# ------------------------------------------------------------------------------------------------ gold tests: India import basket
def test_import_basket_gold():
    goods = G.IMPORTS["goods"]
    # India's 2025 import bill, US$ million: 138,860.2 + 58,902.3 + 26,818.7 + 8,308.6 + 6,494.8 + 3,459.6 + 7,147.4 + 5,074.4 + 1,320.4 = 256,386.4
    assert round(sum(g[2] for g in goods.values()), 1) == 256386.4
    base = {s: 100.0 + i for i, s in enumerate(goods)}

    def inp(prices):
        return {"month": "2026-11", "weights": G.IMPORTS, "base": base, "prices": prices}
    # every price at its 2025 average: 100.00
    assert G.work_basket(inp(dict(base))).value == 100.00
    # every price 10% above: 110.00
    assert G.work_basket(inp({s: b * 1.1 for s, b in base.items()})).value == 110.00
    # crude doubles, the rest at their averages: 100 + 100 x 138,860.2 / 256,386.4 = 100 + 54.16052 = 154.16
    assert G.work_basket(inp({**base, "pk_brent": base["pk_brent"] * 2})).value == 154.16
    # gold 10% above, the rest at their averages: 100 + 10 x 58,902.3 / 256,386.4 = 100 + 2.29741 = 102.30
    c = G.work_basket(inp({**base, "pk_gold": base["pk_gold"] * 1.1}))
    assert c.value == 102.30 and c.rows[0][0].startswith("Crude oil")             # the largest weight first
    c = G.work_basket(inp({**base, "pk_urea": None}))
    assert c.value is None and "Urea" in c.why and "Nov 2026" in c.why


# ------------------------------------------------------------------------------------------------ gold tests: shipping-lane stress
def _lanes(days_by_lane, bases=(100, 50, 40, 200)):
    return {"lanes": [{"name": name, "base": b, "days": [["2026-11-2%d" % i, n] for i, n in enumerate(days)]}
                      for (_sym, (_pid, name)), b, days in zip(F.LANES.items(), bases, days_by_lane)]}


def test_shipping_stress_gold():
    # every lane at its 2025 average: 0.0
    assert G.work_shipping(_lanes([[100] * 7, [50] * 7, [40] * 7, [200] * 7])).value == 0.0
    # Hormuz 50 against 100: 50% short; Bab el-Mandeb and Suez at average: 0; Malacca 220 against 200: -10%. (50 + 0 + 0 - 10) / 4 = 10.0
    c = G.work_shipping(_lanes([[50] * 7, [50] * 7, [40] * 7, [220] * 7]))
    assert c.value == 10.0 and c.sum == "(50.0 + 0.0 + 0.0 − 10.0) ÷ 4 = 10.0%"
    # five days only on Hormuz, averaging 10: 90% short; Bab el-Mandeb 25: 50%; Suez 44: -10%; Malacca 180: 10%. (90 + 50 - 10 + 10) / 4 = 35.0
    c = G.work_shipping(_lanes([[8, 12, 10, 9, 11], [25] * 7, [44] * 7, [180] * 7]))
    assert c.value == 35.0 and "10.0 ships a day over 5 days" in c.rows[0][1]
    c = G.work_shipping(_lanes([[8, 12, 10, 9], [25] * 7, [44] * 7, [180] * 7]))
    assert c.value is None and c.why.startswith("Strait of Hormuz: only 4 of the last 7 days")


# ------------------------------------------------------------------------------------------------ gold tests: Nifty 50 realised volatility
def _closes(a, n=21):
    out, c = [], 10000.0
    for i in range(n):
        out.append([(date(2026, 11, 1) + timedelta(days=i)).isoformat(), c])
        c = c * math.exp(a if i % 2 == 0 else -a)
    return {"index": "Nifty 50", "closes": out}


def test_realised_volatility_gold():
    # 20 log returns alternating +a and -a: mean 0, sample variance 20 a^2 / 19, so sd = a x sqrt(20 / 19).
    # a = 1%: 0.01 x 1.0259784 x sqrt(252) (15.8745079) x 100 = 16.2869 -> 16.29
    assert G.work_vol(_closes(0.01)).value == 16.29
    # a = 2%: 32.5738 -> 32.57
    assert G.work_vol(_closes(0.02)).value == 32.57
    # a flat index: 0.00
    c = G.work_vol(_closes(0.0))
    assert c.value == 0.0 and "Realised" in c.lines[0]
    assert G.work_vol(_closes(0.01, n=20)).why.startswith("Fewer than 21")


# ------------------------------------------------------------------------------------------------ the feeds' parsers on recorded answers
def test_yahoo_bars_and_the_rupee_at_the_open_and_close():
    bars = F.parse_daily(json.loads((FIX / "yahoo_inda_5d.json").read_text()), NOW)
    d = date(2026, 12, 4)
    assert sorted(bars)[0] == date(2026, 11, 30) and bars[d].open == pytest.approx(52.66, abs=0.01) and bars[d].close == pytest.approx(52.59, abs=0.01)
    assert bars[d].start == datetime(2026, 12, 4, 14, 30, tzinfo=timezone.utc) and bars[d].complete
    # the same answer read while the session trades: the latest price, marked incomplete
    live = F.parse_daily(json.loads((FIX / "yahoo_inda_5d.json").read_text()), datetime(2026, 12, 4, 17, 0, tzinfo=timezone.utc))
    assert not live[d].complete and live[date(2026, 12, 3)].complete
    fx = F.parse_intraday(json.loads((FIX / "yahoo_inr_30m.json").read_text()))
    assert F.fx_at_open(fx, bars[d].start)[0] == pytest.approx(92.96, abs=0.01)
    assert F.fx_at_close(fx, bars[d].start + timedelta(minutes=390))[0] == pytest.approx(92.96, abs=0.01)
    assert F.fx_at_open(fx, datetime(2026, 1, 5, 14, 30, tzinfo=timezone.utc)) is None        # no rate near that time: none, not a guess


def test_rates_shipping_and_freight_parsers():
    ecb = F.parse_ecb((FIX / "ecb_dfr.csv").read_text())
    assert len(ecb) == 20 and all(v == 2.5 for v in ecb.values())
    boe = F.parse_boe((FIX / "boe_bank_rate.csv").read_text())
    assert boe[date(2026, 11, 4)] == 3.75 and boe[date(2026, 11, 5)] == 4.0
    boj = F.parse_boj(json.loads((FIX / "boj_call.json").read_text()))
    assert boj[date(2026, 12, 1)] == 1.227 and date(2026, 11, 1) not in boj           # a Sunday: null, left out
    pw = F.parse_portwatch(json.loads((FIX / "portwatch.json").read_text()))
    assert set(pw) == set(F.LANES) and all(n >= 0 for pts in pw.values() for n in pts.values())
    assert F.parse_wci((FIX / "drewry_wci.html").read_text(), date(2026, 12, 7)) == (date(2026, 12, 3), 4308.0)
    assert F.parse_wci((FIX / "drewry_wci.html").read_text(), date(2027, 1, 2)) == (date(2026, 12, 3), 4308.0)   # read in January
    assert F.parse_wci("<p>No index this week</p>", date(2026, 12, 7)) is None


def _pink_xlsx(months, bad=False):
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Monthly Prices"
    ws.append(["World Bank Commodity Price Data (The Pink Sheet)"])
    ws.append(["Updated on December 02, 2026"])
    cols = [F.PINK[s][0] for s in F.PINK]
    ws.append([None, "Crude oil, average", *cols])
    ws.append([None, "($/bbl)", *(("($/bbl)" if F.PINK[s][1] == "bbl" else "($/troy oz)" if F.PINK[s][1] == "troy oz" else "(mmbtu)" if bad and s == "pk_dap" else "($/mt)") for s in F.PINK)])
    for m, v in months:
        ws.append([m, 1.0, *(v * (i + 1) for i in range(len(cols)))])
    ws.append(["2026M12", "…", *("…" for _ in cols)])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_pink_sheet_columns_are_read_by_their_names_and_units():
    rows, updated, bad = F.parse_pink(_pink_xlsx([("2025M01", 10.0), ("2026M11", 20.0)]))
    assert updated == "Updated on December 02, 2026" and bad == []
    assert rows["pk_brent"] == {date(2025, 1, 1): 10.0, date(2026, 11, 1): 20.0} and rows["pk_gold"][date(2026, 11, 1)] == 40.0
    rows, _u, bad = F.parse_pink(_pink_xlsx([("2026M11", 20.0)], bad=True))
    assert bad == ["pk_dap"] and "pk_dap" not in rows            # a column whose unit is not the expected one is never read


# ------------------------------------------------------------------------------------------------ the register, the job, the wording
def test_every_source_of_every_gauge_is_a_register_row_or_finlit_store():
    for f in G.FORMULAS:
        assert f.sources and all(s in SEED or s in G.OWN for s in f.sources), f.id
        assert all(SEED[s]["status"] == "active" for s in f.sources if s in SEED), f.id
    assert register.validate(SOURCES) == []
    for grp in ("rates-world-policy", "reference-weights"):
        assert grp in topics.TOPICS                               # every register group is named (tests/test_world_topics.py)
    assert {s for _sym, _b, _n, s in G.RATES_ABROAD} <= set(SEED) and SEED["finlit-overnight-proxy"]["status"] == "active"
    assert [f.id for f in G.FORMULAS] == ["overnight_india", "adr_premium", "dollar", "import_basket", "shipping_stress", "nifty_realised_vol"]


def test_the_world_gauges_job_is_declared():
    job = next(j for j in build_jobs({}) if j.name == "world-gauges")
    assert job.args == ("refresh-world-gauges", "--max-minutes", "3") and job.interval_min == 60 and job.max_runtime_min == 8
    assert job.weight_mb == 150 and job.sla.kind == "hours" and job.sla.hours == 3 and LIMIT_POLICY["world-gauges"].startswith("deadline")
    assert "world-gauges" in (Path(__file__).parents[2] / "docs" / "JOBS.md").read_text()


def test_every_line_finlit_writes_describes_and_never_advises():
    texts = [G.DISCLAIMER, *(p["why"] for p in G.PLANNED), *(p["label"] for p in G.PLANNED)]
    for f in G.FORMULAS:
        texts += [f.label, f.line, f.cadence, *f.method]
    samples = [G.work_overnight(_session((90.0, 90.9), {"HDB": (30, 30.3), "INDA": (50, 50.5), "EPI": (40, 40)}, smin={"open": 70, "close": 71})),
               G.work_adr_premium(_adrs(95.0, {"INFY": (12, 1140), "WIT": (2, 200), "HDB": (30, 1000)})),
               G.work_dollar(_dollar(4.0, 2.0, 4.25, 0.5)), G.work_shipping(_lanes([[50] * 7, [50] * 7, [40] * 7, [220] * 7])),
               G.work_vol(_closes(0.01))]
    for c in samples:
        texts += [c.sum, *c.lines, *(x for r in c.rows for x in r)]
    texts += [SEED[s]["note"] for s in ("ecb-policy-rates", "boe-bank-rate", "nse-indices-factsheet", "un-comtrade-preview", "boj-api")]
    texts += [topics.TOPICS[g][1] + ". " + topics.TOPICS[g][2] for g in ("rates-world-policy", "reference-weights")]
    for t in texts:
        assert t and wording.problems(t) == [], t


# ------------------------------------------------------------------------------------------------ the job against a fake network
def _portwatch_answer():
    feats = []
    bases = {"chokepoint6": 80, "chokepoint4": 30, "chokepoint1": 40, "chokepoint5": 230}
    d = date(2025, 1, 1)
    while d <= date(2026, 12, 1):
        for pid, b in bases.items():
            n = b if d.year == 2025 else (b // 2 if pid == "chokepoint6" else b)       # Hormuz at half its 2025 level in 2026
            feats.append({"attributes": {"date": d.isoformat(), "portid": pid, "n_total": n}})
        d += timedelta(days=1)
    return {"features": feats}


def _pink_answer():
    months = [(f"2025M{m:02d}", 10.0) for m in range(1, 13)] + [(f"2026M{m:02d}", 12.0) for m in range(1, 12)]
    return _pink_xlsx(months)


def _network(calls, broken=()):
    inda, hdb = (FIX / "yahoo_inda_5d.json").read_text(), (FIX / "yahoo_hdb_5d.json").read_text()
    pw, pink = json.dumps(_portwatch_answer()), _pink_answer()

    def handle(request: httpx.Request) -> httpx.Response:
        host = urlparse(str(request.url)).hostname
        calls.append(host)
        if host in broken:
            return httpx.Response(503)
        if host == "query1.finance.yahoo.com":
            sym = request.url.path.rsplit("/", 1)[-1]
            body = (FIX / "yahoo_inr_30m.json").read_text() if sym == "INR=X" else hdb if sym in ("INFY", "WIT", "HDB", "IBN", "RDY") else inda
            return httpx.Response(200, text=body)
        if host == "data-api.ecb.europa.eu":
            return httpx.Response(200, text=(FIX / "ecb_dfr.csv").read_text())
        if host == "www.bankofengland.co.uk":
            return httpx.Response(200, text=(FIX / "boe_bank_rate.csv").read_text())
        if host == "www.stat-search.boj.or.jp":
            return httpx.Response(200, text=(FIX / "boj_call.json").read_text())
        if host == "services9.arcgis.com":
            return httpx.Response(200, text=pw)
        if host == "www.drewry.co.uk":
            return httpx.Response(200, text=(FIX / "drewry_wci.html").read_text())
        if host == "www.worldbank.org":
            return httpx.Response(200, text=f'<a href="{F.WB_FALLBACK}">Monthly prices</a>')
        if host == "thedocs.worldbank.org":
            return httpx.Response(200, content=pink)
        return httpx.Response(404)
    return httpx.MockTransport(handle)


SYMS = [*F.ABROAD, *(s for s, *_ in G.RATES_ABROAD), *F.LANES, "wci", *F.PINK, "dxy", "fedfunds"]


async def _seed(conn):
    await conn.execute("DELETE FROM world_gauges")
    await conn.execute("DELETE FROM world_quotes_daily WHERE symbol = ANY($1::text[])", SYMS)
    await conn.execute("DELETE FROM macro_meta WHERE key = $1", G.META)
    await conn.execute("UPDATE world_sources SET enabled = true WHERE id = ANY($1::text[])", ["yahoo-chart", "boj-api"])
    days = [date(2026, 11, 30) + timedelta(days=i) for i in range(5)]
    await conn.executemany("INSERT INTO world_quotes_daily (symbol, date, close, prev, source, class) VALUES ($1, $2, $3, NULL, $4, $5) "
                           "ON CONFLICT DO NOTHING",
                           [(s, d, v, src, cls) for d in days for s, v, src, cls in (("dxy", 124.0, "fed-h10", "fx"), ("fedfunds", 3.88, "nyfed-effr", "rate"))])
    for code in ("INFY", "WIPRO", "HDFCBANK", "ICICIBANK", "DRREDDY"):
        await conn.execute("INSERT INTO companies (symbol, name, nse_code) VALUES ($1, $1, $1) ON CONFLICT (symbol) DO UPDATE SET nse_code = EXCLUDED.nse_code", code)
        await conn.executemany("INSERT INTO daily_candles (symbol, day, close, exch) VALUES ($1, $2, $3, 'NSE') ON CONFLICT (symbol, day) DO UPDATE SET "
                               "close = EXCLUDED.close, exch = 'NSE'", [(code, d, 860.0) for d in days])


@pytest.mark.integration
async def test_the_job_stores_inputs_and_every_figure_reproduces_from_them(store):  # noqa: F811
    await register.sync(store.pool)
    async with store.pool.acquire() as conn:
        await _seed(conn)
    calls: list = []
    async with httpx.AsyncClient(transport=_network(calls)) as c:
        out = await G.refresh(store, client=c, now=NOW, gap_s=0)
    assert set(out["asked"]) == {"yahoo", "rates", "portwatch", "drewry", "pink"}
    for gid in ("overnight_india", "adr_premium", "dollar", "import_basket", "shipping_stress"):
        assert out["gauges"][gid]["latest"], (gid, out["why"])
    assert out["stored"]["inda"] == 5 and out["stored"]["adr_hdb"] == 5 and out["stored"]["pw_hormuz"] > 600 and out["stored"]["wci"] == 1
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT gauge, date, version, value, inputs, sources FROM world_gauges")
        cls = {r["symbol"]: r["class"] for r in await conn.fetch("SELECT DISTINCT symbol, class FROM world_quotes_daily WHERE symbol = ANY($1::text[])", SYMS)}
        health = await conn.fetchrow("SELECT last_success_at, items_last FROM world_sources WHERE id = 'imf-portwatch'")
    assert cls["adr_hdb"] == "stock" and cls["inda"] == "fund" and cls["pw_suez"] == "count" and cls["boj_call"] == "rate" and cls["pk_gold"] == "commodity"
    assert health["last_success_at"] == NOW and health["items_last"] > 600
    # every stored figure is what its formula gives from the inputs stored beside it
    for r in rows:
        f = G.BY_ID[r["gauge"]]
        assert f.version == r["version"] and f.work(json.loads(r["inputs"]) if isinstance(r["inputs"], str) else r["inputs"]).value == r["value"], r["gauge"]
    by = {(r["gauge"], r["date"]): r["value"] for r in rows}
    # the basket: every 2025 month at 10 x (i + 1), every 2026 month at 12 x (i + 1): 120.00
    assert by[("import_basket", date(2026, 11, 1))] == 120.0 and by[("import_basket", date(2025, 6, 1))] == 100.0
    # shipping: Hormuz at half its 2025 average (80 -> 40: 50% short), the others at average: 50 / 4 = 12.5
    assert by[("shipping_stress", date(2026, 12, 1))] == 12.5
    # the dollar: Fed funds 3.88; ECB 2.5, Bank of England 4.0 (4 Dec), Bank of Japan 1.227: (1.38 - 0.12 + 2.653) / 3 = 1.30
    assert by[("dollar", date(2026, 12, 4))] == 1.30
    # the ADR premium: every ADR served HDB's prices; NSE 860 for each share
    adr = json.loads(next(r["inputs"] for r in rows if r["gauge"] == "adr_premium" and r["date"] == date(2026, 12, 4)))
    assert {a["nse"]: a["ratio"] for a in adr["adrs"]} == {"INFY": 1, "WIPRO": 1, "HDFCBANK": 3, "ICICIBANK": 2, "DRREDDY": 1}
    assert all(a["nseClose"] == 860.0 and a["nseDate"] == "2026-12-04" for a in adr["adrs"])
    # a second run within the hour asks nothing, and every row stays as it was
    calls.clear()
    async with httpx.AsyncClient(transport=_network(calls)) as c:
        again = await G.refresh(store, client=c, now=NOW + timedelta(minutes=20), gap_s=0)
    assert calls == [] and again["asked"] == []
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM world_gauges") == len(rows)


@pytest.mark.integration
async def test_a_silent_source_leaves_the_run_partial_with_its_reason_and_a_paused_one_is_not_asked(store):  # noqa: F811
    await register.sync(store.pool)
    async with store.pool.acquire() as conn:
        await _seed(conn)
        await conn.execute("UPDATE world_sources SET enabled = false WHERE id = 'boj-api'")
    calls: list = []
    try:
        async with httpx.AsyncClient(transport=_network(calls, broken=("services9.arcgis.com",))) as c:
            out = await G.refresh(store, client=c, now=NOW, gap_s=0)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE world_sources SET enabled = true WHERE id = 'boj-api'")
    assert "www.stat-search.boj.or.jp" not in calls                                     # paused in the Console: never asked
    assert out["status"] == "partial" and "HTTP 503" in out["why"]["feed:portwatch"]
    assert "Bank of Japan" in out["why"]["dollar"] and "PortWatch" in out["why"]["shipping_stress"] or "503" in out["why"]["shipping_stress"]
    assert out["gauges"]["overnight_india"]["latest"] == "2026-12-04"                 # one source failing never stops the others


# ------------------------------------------------------------------------------------------------ the routes
@pytest.mark.integration
async def test_the_public_routes_show_each_gauge_or_a_dash_and_why(app, anon, monkeypatch):  # noqa: F811
    st = app.state.store
    await register.sync(st.pool)
    monkeypatch.setattr(gauges_api, "_now", lambda: NOW)     # the route judges a figure's age against its own clock
    today = NOW.date()
    vol = {"index": "Nifty 50", "closes": _closes(0.01)["closes"]}
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM world_gauges")
        await conn.execute("DELETE FROM macro_meta WHERE key = $1", G.META)
        for d, v in ((today - timedelta(days=2), 15.0), (today - timedelta(days=1), 16.29)):
            await conn.execute("INSERT INTO world_gauges (gauge, date, version, value, inputs, sources) VALUES ('nifty_realised_vol', $1, 1, $2, $3::jsonb, "
                               "ARRAY['finlit-index-closes'])", d, v, json.dumps(vol))
        await conn.execute("INSERT INTO macro_meta (key, body) VALUES ($1, $2::jsonb)", G.META,
                           json.dumps({"why": {"dollar": "No rate stored yet for Bank of Japan."}}))
    await gauges_api.forget(st)
    r = await anon.get("/api/world/gauges")
    assert r.status_code == 200 and "public" in r.headers["cache-control"]
    b = r.json()
    g = {x["id"]: x for x in b["gauges"]}
    assert list(g) == [f.id for f in G.FORMULAS] and [p["id"] for p in b["planned"]] == ["policy_path", "india_pulse"]
    v = g["nifty_realised_vol"]
    assert v["value"] == 16.29 and v["change"] == 1.29 and v["asOf"] == (today - timedelta(days=1)).isoformat()
    assert v["credit"] == "Computed by FinLit from Nifty 50 closes (FinLit's index store)" and v["version"] == 1 and v["methodUrl"] == "/world/gauges#nifty_realised_vol"
    assert v["explain"]["sum"] == "1.0260% × √252 = 16.29%"
    assert g["dollar"]["value"] is None and g["dollar"]["why"] == "No rate stored yet for Bank of Japan."
    assert g["shipping_stress"]["value"] is None and g["shipping_stress"]["why"].startswith("No figure stored yet")
    assert g["dollar"]["credit"].startswith("Computed by FinLit from ") and "Bank of England" in g["dollar"]["credit"]
    d = (await anon.get("/api/world/gauges/nifty_realised_vol")).json()
    assert [h["value"] for h in d["history"]] == [15.0, 16.29] and d["day"]["inputs"]["closes"][0][0] == "2026-11-01"
    d = (await anon.get("/api/world/gauges/nifty_realised_vol", params={"date": (today - timedelta(days=2)).isoformat()})).json()
    assert d["day"]["value"] == 15.0
    assert (await anon.get("/api/world/gauges/nothing")).status_code == 404
    assert (await anon.get("/api/world/gauges/dollar", params={"date": "7 Dec"})).status_code == 400
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM world_gauges")
        await conn.execute("DELETE FROM macro_meta WHERE key = $1", G.META)
    await gauges_api.forget(st)


def test_an_old_figure_shows_a_dash_and_says_how_old():
    f = G.BY_ID["import_basket"]
    assert G.stale(f, date(2026, 11, 1), date(2026, 12, 7)) is None
    assert G.stale(f, date(2026, 9, 1), date(2026, 12, 7)).startswith("The newest figure is from 1 Sep 2026, more than 50 days old")
