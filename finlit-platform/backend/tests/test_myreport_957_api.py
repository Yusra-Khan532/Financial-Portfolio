"""My investments report (task #957) against real Postgres and Redis, with invented companies, prices and holdings: totals equal the rows, a figure another
page shows is that page's own, each view and plan gets its own parts, a missing source empties its own part, and nothing of one member reaches another."""
import json
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.store import stock_key
from finlit.myinvest import api as mi
from finlit.myreport import build
from finlit.myreport import sentences as say
from test_auth import app, new_client, signed_in  # noqa: F401
from test_etfportfolio_api import URL as ETF_URL
from test_etfportfolio_api import etf_data  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mfportfolio_api import BASE, add, schemes  # noqa: F401

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("schemes", "etf_data", "market")]
IST = timezone(timedelta(hours=5, minutes=30))
TODAY = datetime.now(IST).date()
WEEKDAYS = [d for d in (TODAY - timedelta(days=k) for k in range(3 * 366, 0, -1)) if d.weekday() < 5]
DAY, BEFORE = WEEKDAYS[-1], WEEKDAYS[-2]
# symbol: name, sector, market value ₹ Cr, net profit, growth %, four quarters' profit, P/B, seed
CO = {"INVA": ("Inventa Alpha Ltd", "Industrials", 50000.0, 1000.0, 25.0, 1100.0, 5.0, 11), "INVB": ("Inventa Beta Limited", "Healthcare", 9000.0, 300.0, 50.0, 320.0, 4.0, 12),
      "INVC": ("Inventa Cables Ltd", "Industrials", 2000.0, 100.0, -20.0, 90.0, 2.0, 13), "INVD": ("Inventa Dyes Ltd", "Commodities", 700.0, None, None, None, None, 14),
      "INVE": ("Inventa Energy Ltd", "Energy", 120000.0, 8000.0, 10.0, 8100.0, 1.5, 15)}


def series(seed, vol=0.012, drift=0.0004):
    r, x, out = random.Random(seed), 100.0, []
    for _ in WEEKDAYS:
        x *= 1 + drift + r.gauss(0, vol)
        out.append(round(x, 2))
    return out


PX = {s: series(c[-1]) for s, c in CO.items()}
N500, N50 = series(91, 0.008), series(92, 0.008)


@pytest.fixture
async def market(app, monkeypatch):  # noqa: F811
    st = app.state.store
    async with st.pool.acquire() as conn:
        for f in ("112_etf_book.sql",):
            await conn.execute("DROP TABLE IF EXISTS etf_lots, etf_books CASCADE")
            await conn.execute((Path(mi.__file__).parent.parent / "migrations" / f).read_text())
        for s, (name, sector, mcap, np_, g, ttm, pb, _seed) in CO.items():
            await conn.execute("INSERT INTO companies (symbol, name, sector) VALUES ($1,$2,$3) ON CONFLICT (symbol) DO UPDATE SET name=EXCLUDED.name, sector=EXCLUDED.sector", s, name, sector)
            await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1,$2) ON CONFLICT (symbol) DO UPDATE SET market_cap=EXCLUDED.market_cap", s, mcap)
            m = {k: v for k, v in {"net_profit": np_, "profit_growth": g, "ttm_net_profit": ttm, "pb": pb, "pe": mcap / ttm if ttm else None, "pct_from_high": 4.0}.items() if v is not None}
            await conn.execute("INSERT INTO scores (symbol, statement, model, name, sector, market_cap, metrics) VALUES ($1,'consolidated','v1',$2,$3,$4,$5::jsonb) ON CONFLICT DO NOTHING", s, name, sector, mcap, json.dumps(m))
            rows = [(s, d, c, 100000, "NSE") for d, c in list(zip(WEEKDAYS, PX[s]))[-90:]]
            await conn.executemany("INSERT INTO daily_candles (symbol, day, close, volume, exch) VALUES ($1,$2,$3,$4,$5) ON CONFLICT DO NOTHING", rows)
        await conn.executemany("INSERT INTO daily_candles (symbol, day, close, volume, exch) VALUES ($1,$2,10,1,'NSE') ON CONFLICT DO NOTHING", [(f"FILL{i}", d) for i in range(50) for d in (BEFORE, DAY)])
    for s in CO:
        t = [d.isoformat() for d in WEEKDAYS[:-1:5]]
        await st.redis.hset(stock_key(s, "consolidated"), mapping={"price-MAX": json.dumps({"series": {"t": t, "c": PX[s][:-1:5]}}), "price-MAX:etag": "x",
                            "events": json.dumps({"actions": [{"date": (TODAY - timedelta(days=5)).isoformat(), "type": "final_dividend", "amount": 2.0, "adjustedAmount": 2.0}] if s == "INVA" else []}), "events:etag": "x"})

    async def index(_app, code, years=5):
        return {"d": [d.toordinal() for d in WEEKDAYS], "c": N500 if code == "NIF500" else N50}

    async def bench(_app):
        return [{"d": d.isoformat(), "c": v} for d, v in zip(WEEKDAYS, N500)]

    async def peers(_store):
        return {"INVA": "leader", "INVB": "in_line", "INVC": "laggard"}

    async def value(_app, code):
        return {"pe": 20.0, "pb": 3.0, "dy": 1.2} if code == "NIF50" else {"pe": 24.0, "pb": 3.6, "dy": 1.0}

    async def growth(_app, code):
        return 9.0

    async def nifty(_app):
        return [{"d": d.isoformat(), "c": v} for d, v in zip(WEEKDAYS, N50)]
    from finlit.diversification import api as div
    from finlit.swot import data as sd
    monkeypatch.setattr(sd, "index_series", index)
    monkeypatch.setattr(mi, "_bench", bench)
    monkeypatch.setattr(mi, "_peers", peers)
    monkeypatch.setattr(build, "index_value", value)
    monkeypatch.setattr(build, "index_growth", growth)
    monkeypatch.setattr(div, "_index", nifty)


def at(sym, days_ago):
    """A day that many days ago, and the share's close then."""
    d = TODAY - timedelta(days=days_ago)
    i = max(k for k, x in enumerate(WEEKDAYS) if x <= d)
    return WEEKDAYS[i].isoformat(), PX[sym][i]


def line(n, sym, qty, days_ago, side="buy", pf="main", price=True, dated=True):
    d, p = at(sym, days_ago)
    return {"id": f"h{n}", "symbol": sym, "owned": True, "qty": str(qty), "pf": pf, "side": side, "price": p if price else 0, **({"date": d} if dated else {})}


ROWS = [line(1, "INVA", 10, 500), line(2, "INVA", 10, 100), line(3, "INVB", 40, 340), line(4, "INVC", 30, 200), line(5, "INVC", 10, 3, "sell"), line(6, "INVD", 5, 60, dated=False), line(7, "INVE", 20, 30, price=False)]


async def member(app, email, plan="gold", rows=ROWS, funds=True):  # noqa: F811
    c = await signed_in(app, email, plan=plan)
    r = await c.put("/api/me/portfolio", json={"holdings": rows, "portfolios": [{"id": "main", "name": "Main"}]})
    assert r.status_code == 200, r.text
    if funds:
        assert (await add(c, BASE + 1, "10", invested="1200")).status_code in (200, 201)
        for s, q in (("NIFTYBEES", "10"), ("MON100", "5"), ("GOLDBEES", "3")):
            assert (await c.post(ETF_URL, json={"symbol": s, "qty": q})).status_code == 201
    async with app.state.store.pool.acquire() as conn:
        return c, str(await conn.fetchval("SELECT id FROM users WHERE email = $1", email))


def whole(a):
    return [k for k, v in a.items() if isinstance(v, dict) and "error" in v]


async def test_the_totals_are_the_rows_added_up(app):  # noqa: F811
    _c, uid = await member(app, "r1@example.com")
    a = await build.report(app, uid, "all", True)
    assert whole(a) == [] and a["ready"] is True
    rows = a["all"]["rows"]
    assert a["top"]["value"] == pytest.approx(sum(r["v"] for r in rows), abs=0.05) == pytest.approx(a["all"]["total"]["v"])
    assert sum(k["v"] for k in a["full"]["kinds"]) == pytest.approx(a["top"]["value"], abs=0.05)
    assert a["top"]["invested"] == pytest.approx(sum(r["i"] for r in rows if "i" in r and "v" in r), abs=0.05)
    assert a["top"]["gain"] == pytest.approx(sum(r["g"] for r in rows if "g" in r), abs=0.05)
    assert sum(r["of"] for r in rows) == pytest.approx(100, abs=0.02)
    inva = next(r for r in rows if r.get("s") == "INVA")
    assert inva["n"] == "Inventa Alpha" and inva["q"] == 20 and inva["p"] == PX["INVA"][-1] and inva["on"] == DAY.isoformat()      # the official close, and no Ltd
    assert inva["i"] == pytest.approx(10 * at("INVA", 500)[1] + 10 * at("INVA", 100)[1], abs=0.01)
    c = a["did"]["since"]
    assert c["n"] == 3 and c["partial"] == [] and set(c["left"]) == {"Inventa Dyes", "Inventa Energy"}
    assert a["did"]["weeks"][-1]["now"] == pytest.approx(c["now"], abs=1) and sum(w["paid"] for w in a["did"]["when"]) == pytest.approx(c["paid"], abs=0.05)
    assert sum(r.get("ix", 0) for r in rows) == pytest.approx(c["now"] - c["twin"], abs=0.05)
    assert sum(s["of"] for s in a["own"]["sectors"]) + a["own"]["outside"] == pytest.approx(100, abs=0.1)
    m = a["month"]
    assert sum(r["v"] for r in m["rows"]) == pytest.approx(m["change"], abs=0.05)
    assert sum(x["risk"] for x in a["risk"]["movers"]["rows"]) == pytest.approx(100, abs=0.1)


async def test_the_money_facts_of_the_tax_year(app):  # noqa: F811
    _c, uid = await member(app, "r2@example.com")
    a = await build.report(app, uid, "eq", True)
    assert whole(a) == []
    t = a["tax"]
    d0, p0 = at("INVC", 200)
    d1, p1 = at("INVC", 3)
    if d1 >= t["sales"][0]["d"][:4] + "-04-01":
        assert t["sold"]["n"] == 1 and t["sales"][0]["g"] == pytest.approx(10 * (p1 - p0), abs=0.01) == pytest.approx(t["sold"]["short"], abs=0.01) and t["sold"]["long"] == 0
    assert t["paidTotal"] == 40.0 and t["companies"] == 1 and a["top"]["dividends"] == 40.0                    # 20 shares x ₹2
    assert t["yearly"]["total"] == 40.0
    g = {r["s"]: r for r in a["all"]["rows"]}
    now = PX["INVA"][-1]
    assert g["INVA"]["tl"] == pytest.approx(10 * (now - at("INVA", 500)[1]), abs=0.01) and g["INVA"]["ts"] == pytest.approx(10 * (now - at("INVA", 100)[1]), abs=0.01)
    assert [x["s"] for x in t["turning"]] == ["INVB"]


async def test_what_you_pay_reads_the_list_as_one_company(app):  # noqa: F811
    _c, uid = await member(app, "r3@example.com")
    a = await build.report(app, uid, "eq", True)
    q = {"INVA": 20, "INVB": 40, "INVC": 20, "INVE": 20}
    v = {s: n * PX[s][-1] for s, n in q.items()}
    earn = sum(v[s] * CO[s][5] / CO[s][2] for s in q)
    p = {r["key"]: r for r in a["price"]["rows"]}
    assert p["pe"]["you"] == pytest.approx(sum(v.values()) / earn, abs=0.01)
    assert p["pb"]["you"] == pytest.approx(sum(v.values()) / sum(v[s] / CO[s][6] for s in q), abs=0.01)
    ago = sum(v[s] / CO[s][2] * CO[s][3] / (1 + CO[s][4] / 100) for s in q)
    assert p["growth"]["you"] == pytest.approx((sum(v[s] / CO[s][2] * CO[s][3] for s in q) / ago - 1) * 100, abs=0.01)
    assert a["price"]["left"] == ["Inventa Dyes"]                                                               # no results on file: named, never a zero
    assert p["growth"]["n50"] == 9.0 and p["roe"]["n50"] == 15.0


async def test_each_view_has_its_own_parts_and_counts(app):  # noqa: F811
    _c, uid = await member(app, "r4@example.com")
    eq, fd = await build.report(app, uid, "eq", True), await build.report(app, uid, "fd", True)
    assert "funds" not in eq and "tax" not in fd and "strong" not in fd and "price" not in fd
    assert fd["ready"] is False and fd["held"] == 4 and "full" not in fd and len(fd["all"]["rows"]) >= 4 and fd["top"]["value"]                                          # four of five
    assert eq["top"]["counts"] == {"shares": 5, "etfs": 0, "funds": 0} and all(r["k"] == "Share" for r in eq["all"]["rows"])


async def test_silver_gets_no_prism_anywhere(app):  # noqa: F811
    _c, uid = await member(app, "r5@example.com", plan="silver")
    a = await build.report(app, uid, "all", False)
    assert whole(a) == [] and a["prism"] is False and "prism" not in a["strong"]
    assert {s["key"] for s in a["full"]["scores"]} <= {"portfolio", "funds", "spread", "beta", "cost"}
    assert not any(k in r for r in a["all"]["rows"] for k in ("pr", "pil", "st", "lt")) and all(c["pr"] is None for c in a["own"]["companies"])


@pytest.fixture
def rated(monkeypatch):
    """The Equity portfolio page's own answer gives a score of 71 for any list (its own tests prove how it is made)."""
    from finlit.portfolio_page import api as pp
    real = pp._score_work

    async def work(app, body, week):  # noqa: F811
        raw, ok = await real(app, body, week)
        return json.dumps({**json.loads(raw), "score": 71, "word": "Healthy"}).encode(), ok
    monkeypatch.setattr(pp, "_score_work", work)


def keys(a):
    return {s["key"] for s in a["full"]["scores"]}


async def test_each_plan_gets_the_scores_the_plan_table_names(app, rated):  # noqa: F811
    """01_spec, "Who sees what": funds plans the Mutual Fund Score, the Equity plan the portfolio score, Combined both, none of them Prism Fundamental."""
    from finlit.mfportfolio.api import scores_for
    from finlit.mfportfolio.calc import list_score
    c, uid = await member(app, "r5b@example.com")
    assert (await add(c, BASE + 2, "7", invested="900")).status_code in (200, 201)
    async with app.state.store.pool.acquire() as conn:
        page = await scores_for(conn, [BASE + 1, BASE + 2])                         # what the MF portfolio page shows each fund with
    assert any(x["final"] is not None for x in page.values())
    for view in ("all", "fd"):
        a, g = await build.report(app, uid, view, False), await build.report(app, uid, view, True)
        assert whole(a) == [] and a["ready"] and a["prism"] is False
        mine = {x["c"]: x for x in a["funds"]["funds"]}
        assert {k: x["sc"] for k, x in mine.items()} == {k: page[k]["final"] for k in mine} == {x["c"]: x["sc"] for x in g["funds"]["funds"]}
        assert all(x["sc"] is not None or x["why"] for x in mine.values())          # a blank score says why
        one = list_score([{"key": k, "value": x["v"], "followed": False, "score": x["sc"], "parts": x["pt"]} for k, x in mine.items()])["value"]
        assert next(s["v"] for s in a["full"]["scores"] if s["key"] == "funds") == build.whole(one)
        assert {r["c"]: r.get("sc") for r in a["all"]["rows"] if r["k"] == "Fund"} == {k: x["sc"] for k, x in mine.items()}
    everything = build.cut(await build.report(app, uid, "all", False), False)
    shares = build.cut(await build.report(app, uid, "eq", False), False)
    gold = build.cut(await build.report(app, uid, "all", True), True)
    assert {"portfolio", "funds"} <= keys(everything) and "strength" not in keys(everything)
    assert "portfolio" in keys(shares) and not keys(shares) & {"strength", "funds"} and next(s for s in shares["full"]["scores"] if s["key"] == "portfolio")["v"] == 71
    assert "portfolio" not in keys(gold) and "funds" in keys(gold)                    # the approved picture of everything: Strength stands there instead
    made = await build.report(app, uid, "all", True)                                  # a kept copy: made with every right, cut when it is read
    assert keys(build.cut(made, False)) == keys(everything)


async def test_the_worst_fall_of_the_index_is_never_hidden(app, monkeypatch):  # noqa: F811
    real = mi.compute

    async def fifteen(*a, **k):
        out = await real(*a, **k)
        out["risk"]["bench"] = {**(out["risk"].get("bench") or {}), "worstFall": -15.0}
        return out
    monkeypatch.setattr(mi, "compute", fifteen)
    _c, uid = await member(app, "r5c@example.com")
    f = {x["index"]: x for x in (await build.report(app, uid, "eq", True))["risk"]["falls"]}
    assert f[15.0]["worst"] is True and f[15.0]["full"] is False and f[20.0]["full"] is True


async def test_what_would_complete_the_report(app):  # noqa: F811
    _c, uid = await member(app, "r6@example.com")
    a = await build.report(app, uid, "all", True)
    fix = [(x["title"], x["where"]) for x in a["fix"]]
    assert ("Your 3 ETFs have no buy price", "etf") in fix and ("1 share has no buy price", "eq") in fix and ("1 share has no buy date", "eq") in fix or ("2 shares have no buy date", "eq") in fix
    assert all("₹" not in x["text"].get("h", x["text"]["t"]) for x in a["fix"])


async def test_a_source_that_fails_empties_only_its_own_part(app, monkeypatch):  # noqa: F811
    _c, uid = await member(app, "r7@example.com")

    def boom(self):
        raise RuntimeError("secret detail")
    monkeypatch.setattr(build.Report, "funds_", boom)

    async def gone(*_a, **_k):
        return None
    from finlit.swot import data as sd
    monkeypatch.setattr(sd, "index_series", gone)
    a = await build.report(app, uid, "all", True)
    assert whole(a) == ["funds"] and "secret" not in json.dumps(a["funds"])
    assert a["did"]["since"] is None and a["did"]["look"] is None and a["top"]["value"] > 0 and a["month"]["ix"] is None


async def test_no_price_for_a_share_leaves_it_out_and_never_counts_it_as_zero(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM daily_candles WHERE symbol = 'INVE'")
    await app.state.store.redis.delete(stock_key("INVE", "consolidated"))
    _c, uid = await member(app, "r8@example.com")
    a = await build.report(app, uid, "all", True)
    r = next(x for x in a["all"]["rows"] if x.get("s") == "INVE")
    assert whole(a) == [] and "v" not in r and "p" not in r
    assert a["top"]["value"] == pytest.approx(sum(x.get("v", 0) for x in a["all"]["rows"]), abs=0.05)


async def test_every_word_of_a_report_describes_and_hides(app):  # noqa: F811
    _c, uid = await member(app, "r9@example.com")
    for view in ("all", "eq"):
        a = await build.report(app, uid, view, True)
        words = say.every(a)
        assert len(words) > 12
        for t in words:
            low = t.lower()
            assert not any(b in low for b in (" should", "recommend", "target", "best", "good time", "consider ", "undervalued", "overvalued", "opportunity", "guarantee")), t
            assert "None" not in t and "nan" not in low and "—" not in t and " ltd" not in low and " limited" not in low, t


async def test_the_price_day_waits_for_both_exchanges(app, monkeypatch):  # noqa: F811
    class Clock(datetime):                                              # still on TODAY, also when the run passes midnight after this file was read
        @classmethod
        def now(cls, tz=None):
            return datetime(TODAY.year, TODAY.month, TODAY.day, 19, 0, tzinfo=IST)
    monkeypatch.setattr(build, "datetime", Clock)
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.executemany("INSERT INTO daily_candles (symbol, day, close, volume, exch) VALUES ($1,$2,10,1,'NSE') ON CONFLICT DO NOTHING", [(f"FILL{i}", TODAY) for i in range(50)])
    for x in ("NSE", "BSE"):
        await st.redis.delete(f"eod:done:{TODAY.isoformat()}:{x}")
    assert (await build.price_day(st))[0] == DAY                      # today's files are still being loaded
    await st.redis.set(f"eod:done:{TODAY.isoformat()}:NSE", "1")
    assert (await build.price_day(st))[0] == DAY
    await st.redis.set(f"eod:done:{TODAY.isoformat()}:BSE", "1")
    assert await build.price_day(st) == (TODAY, DAY)


def test_a_percentage_is_rounded_once():
    for v in (19.348, 19.3462, -7.0492, 0.0449):
        assert say.pct(build.r(v)) == say.pct(v)          # the figure on the page and the same figure in a sentence
    assert build.r(1234567.891) == 1234567.89 and build.r(None) is None and build.r(float("nan")) is None


async def test_the_ring_and_the_table_beside_it_show_the_same_rupees(app):  # noqa: F811
    """The ring's amounts came from a percentage rounded to two decimals: on a large portfolio hundreds of rupees beside the exact amount in the table."""
    rows = [line(i, s, q, 300 - i) for i, (s, q) in enumerate({"INVA": 30007, "INVB": 20011, "INVC": 10007, "INVD": 7001, "INVE": 5003}.items())]
    c, uid = await member(app, "ring@example.com", rows=rows, funds=False)
    assert (await add(c, BASE + 1, "1234.567", invested="100000")).status_code in (200, 201)
    a = await build.report(app, uid, "all", True)
    ring, table = {m["key"]: m["v"] for m in a["full"]["mix"]}, {k["kind"]: k["v"] for k in a["full"]["kinds"]}
    assert a["top"]["value"] > 5_000_000 and set(ring) == {"indian", "notLoaded"}
    assert ring["indian"] == pytest.approx(table["shares"], abs=0.5) and ring["notLoaded"] == pytest.approx(table["funds"], abs=0.5)
    e = await build.report(app, uid, "eq", True)
    assert sum(m["v"] for m in e["full"]["mix"]) == pytest.approx(e["top"]["value"], abs=0.5)
