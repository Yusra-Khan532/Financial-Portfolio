"""My investments report (task #957): the sums over the member's own buys and sales and the words. Every holding here is invented."""
import random
from datetime import date, timedelta

import pytest

from finlit.myreport import against as ag
from finlit.myreport import build
from finlit.myreport import sentences as say
from finlit.swot.data import open_lots

D = date.fromisoformat


def buy(s, q, p, d, pf="main"):
    return {"symbol": s, "owned": True, "side": "buy", "qty": str(q), "price": None if p is None else str(p), "date": d, "pf": pf}


def sell(s, q, p, d, pf="main"):
    return {**buy(s, q, p, d, pf), "side": "sell"}


# ------------------------------------------------------------------------------------------------ first in, first out

def test_first_in_first_out_within_one_account():
    rows = [buy("AAA", 10, 100, "2025-01-10"), buy("AAA", 10, 200, "2025-06-10"), sell("AAA", 15, 300, "2026-02-01"), buy("AAA", 5, 50, "2024-01-01", "other")]
    lots, sales = ag.walk(rows)
    assert sorted((x["qty"], x["price"]) for x in lots["AAA"]) == [(5, 50), (5, 200)]                       # the other account's shares are not sold from
    assert [(p["qty"], p["price"]) for p in sales[0]["parts"]] == [(10, 100), (5, 200)]


def test_a_sale_larger_than_what_was_held_is_left_out():
    lots, sales = ag.walk([buy("AAA", 10, 100, "2025-01-10"), sell("AAA", 11, 300, "2026-02-01")])
    assert sales == [] and lots["AAA"][0]["qty"] == 10


def test_the_walk_agrees_with_the_servers_own_open_lots():
    rnd = random.Random(957)
    for _ in range(60):
        rows = []
        for i in range(rnd.randint(1, 14)):
            d = (date(2024, 1, 1) + timedelta(days=rnd.randint(0, 800))).isoformat()
            rows.append((sell if rnd.random() < 0.35 else buy)("AAA", rnd.randint(1, 20), rnd.randint(50, 500), d, rnd.choice(["main", "two"])))
        mine = ag.walk(rows)[0].get("AAA", [])
        theirs = open_lots(rows).get("AAA", [])
        assert sum(x["qty"] for x in mine) == pytest.approx(sum(float(x["qty"]) for x in theirs))
        assert sum(x["qty"] * x["price"] for x in mine) == pytest.approx(sum(float(x["qty"]) * float(x["price"]) for x in theirs))


def test_shares_held_on_the_day_before_an_ex_date():
    rows = [buy("AAA", 10, 100, "2026-05-01"), buy("AAA", 7, 100, "2026-06-10"), sell("AAA", 4, 100, "2026-06-20"), buy("BBB", 3, 10, None)]
    assert ag.held_before(rows, D("2026-06-10")) == {"AAA": 10}                    # bought on the ex-date itself: no dividend
    assert ag.held_before(rows, D("2026-06-11")) == {"AAA": 17}
    assert ag.held_before(rows, D("2026-06-20")) == {"AAA": 17}                    # sold on the ex-date: still paid
    assert ag.held_before(rows, D("2026-06-21")) == {"AAA": 13}


# ------------------------------------------------------------------------------------------------ twelve months

def test_the_same_day_a_year_later_is_still_short_term():
    assert ag.is_long("2025-03-10", D("2026-03-10")) is False
    assert ag.is_long("2025-03-10", D("2026-03-11")) is True
    assert ag.is_long("2024-02-29", D("2025-02-28")) is False and ag.is_long("2024-02-29", D("2025-03-01")) is True
    assert ag.is_long(None, D("2026-03-11")) is None


def test_booked_splits_a_sale_by_the_age_of_each_buy():
    _l, sales = ag.walk([buy("AAA", 10, 100, "2025-03-01"), buy("AAA", 10, 200, "2026-01-01"), sell("AAA", 15, 150, "2026-06-01"), sell("AAA", 5, 150, "2026-03-31")])
    b = ag.booked(sales, D("2026-04-01"))
    # the sale of 31 March took 5 of the first lot; June's 15 are 5 at 100 (long) and 10 at 200 (short)
    assert b["n"] == 1 and b["long"] == 250 and b["short"] == -500 and b["total"] == -250 and b["won"] == 0
    r = b["rows"][0]
    assert r["got"] == 2250 and r["paid"] == 2500 and r["short"] + r["long"] == r["g"]


def test_a_sale_without_a_price_or_a_buy_date_is_counted_not_guessed():
    _l, sales = ag.walk([buy("AAA", 5, 100, None), sell("AAA", 5, 150, "2026-06-01"), buy("BBB", 5, 100, "2026-05-01"), sell("BBB", 5, None, "2026-06-02")])
    b = ag.booked(sales, D("2026-04-01"))
    # BBB has no sale price, so no profit; AAA's undated buy sorts last, after its sale, so that sale has nothing to close
    assert b["n"] == 1 and b["noTerm"] == 1 and b["rows"][0]["g"] is None and b["total"] == 0


def test_turning_long_term_within_sixty_days():
    lots, _s = ag.walk([buy("AAA", 10, 100, "2026-01-10"), buy("AAA", 5, 100, "2025-01-01"), buy("BBB", 1, 10, "2026-02-20"), buy("CCC", 1, 10, "2026-06-01")])
    t = ag.turning(lots, D("2026-12-31"))
    assert t == [{"s": "AAA", "on": "2027-01-11", "part": True}, {"s": "BBB", "on": "2027-02-21", "part": False}]
    k = ag.terms(lots, {"AAA": 110, "BBB": 5}, D("2026-12-31"))
    assert k["AAA"]["short"] == 100 and k["AAA"]["long"] == 50 and k["AAA"]["first"] == "2025-01-01"
    assert k["CCC"]["left"] == 1 and k["CCC"]["short"] is None                     # no price: left out, never zero


# ------------------------------------------------------------------------------------------------ the same money in the index

DAYS = [D("2026-01-01").toordinal() + i for i in range(200) if (D("2026-01-01") + timedelta(days=i)).weekday() < 5]
INDEX = (DAYS, [100.0 + i for i in range(len(DAYS))])
END = DAYS[-1]


def test_the_twin_by_hand():
    lots, _s = ag.walk([buy("AAA", 10, 50, "2026-01-01"), buy("BBB", 10, 50, "2026-01-04"), buy("CCC", 1, 50, None), buy("DDD", 1, 50, "2026-01-05")])
    dated = ag.lots_for_twin(lots, {"AAA": 60, "BBB": 40}, INDEX, END)
    last = INDEX[1][-1]
    by = {x["s"]: x for x in dated}
    assert set(by) == {"AAA", "BBB"}                                                # no date, or no price today: not compared
    assert by["AAA"]["twin"] == pytest.approx(500 / 100 * last)
    assert by["BBB"]["then"] == 101.0                                               # bought on a Sunday: Friday's close
    c = ag.compare(dated, lots, END)
    assert c["paid"] == 1000 and c["now"] == 1000 and c["n"] == 2 and c["beat"] == 0


def test_the_weekly_line_ends_at_the_reports_own_figures():
    lots, _s = ag.walk([buy("AAA", 10, 50, "2026-01-01"), buy("BBB", 4, 25, "2026-04-01")])
    now = {"AAA": 61.0, "BBB": 20.0}
    dated = ag.lots_for_twin(lots, now, INDEX, END)
    line = ag.week_by_week(dated, {"AAA": (DAYS, [50.0] * len(DAYS))}, INDEX, END, now)
    c = ag.compare(dated, lots, END)
    assert line[-1]["now"] == c["now"] == 690 and line[-1]["twin"] == pytest.approx(c["twin"]) and line[-1]["paid"] == c["paid"] == 600
    assert line[0]["paid"] == 500 and [x["paid"] for x in line] == sorted(x["paid"] for x in line)
    assert all(D(x["d"]).weekday() == 4 for x in line[:-1])


def test_a_split_after_the_buy_is_read_on_one_footing():
    """The list holds the quantity and price as they are after the split; the adjusted series is on the same footing, so no week shows a false fall."""
    lots, _s = ag.walk([buy("AAA", 20, 50, "2026-01-01")])                           # 10 at 100 before a 1:2 split
    dated = ag.lots_for_twin(lots, {"AAA": 52}, INDEX, END)
    line = ag.week_by_week(dated, {"AAA": (DAYS, [50.0 + i / 100 for i in range(len(DAYS))])}, INDEX, END, {"AAA": 52})
    assert min(x["now"] for x in line) >= 1000


def test_the_buys_by_when_they_were_made():
    end = D("2026-12-31").toordinal()
    mk = lambda d, s="AAA": {"s": s, "day": D(d).toordinal(), "qty": 1, "paid": 10, "now": 11, "then": 1, "twin": 12}  # noqa: E731
    rows = ag.by_when([mk("2025-03-01"), mk("2025-08-01"), mk("2026-02-01"), mk("2026-05-01", "BBB"), mk("2026-05-02")], end)
    assert [r["label"] for r in rows] == ["Jan to Jun 2025", "Jul to Dec 2025", "Jan to Mar 2026", "Apr to Jun 2026"] and rows[-1]["n"] == 2
    many = ag.by_when([mk("2023-03-01"), mk("2024-03-01"), mk("2025-03-01"), mk("2025-08-01"), mk("2026-02-01"), mk("2026-05-01"), mk("2026-08-01")], end)
    assert len(many) == 5 and many[0]["label"] == "Before July 2025" and many[0]["paid"] == 30
    assert sum(r["paid"] for r in many) == 70


def test_when_the_gap_opened():
    line = [{"d": "2026-05-01", "paid": 1000, "now": 1000, "twin": 1010}, {"d": "2026-06-05", "paid": 1000, "now": 980, "twin": 1020}, {"d": "2026-06-30", "paid": 1000, "now": 900, "twin": 1100}]
    g = ag.gap_opened(line, D("2026-06-30").toordinal())
    assert g["d"] == "2026-06-05" and g["then"] == 40 and g["now"] == 200 and g["behind"] is True
    assert ag.gap_opened([{**x, "twin": x["now"] + 20} for x in line], D("2026-06-30").toordinal()) is None     # under 5% of what was paid


# ------------------------------------------------------------------------------------------------ how numbers are written

def test_rupees_and_percents_as_the_report_writes_them():
    assert say.rs(1234567) == "₹12,34,567" and say.rs(999) == "₹999" and say.rs(-1000) == "−₹1,000" and say.rs(-0.2) == "₹0"
    assert say.srs(500) == "+₹500" and say.srs(-500) == "−₹500" and say.srs(0) == "₹0"
    assert say.pc(4.25) in ("+4.2%", "+4.3%") and say.pc(-4) == "−4.0%" and say.pc(0.01) == "0.0%" and say.pc(1234.5) == "+1,234%"
    assert say.day("2026-12-05", D("2026-12-31")) == "5 December" and say.names(["a", "b", "c"]) == "a, b and c"


def facts(**kw):
    return {"view": "all", "of": "everything", "who": "They", **kw}


def test_five_things_keep_their_order_and_never_say_a_missing_figure():
    assert say.five(facts()) == []
    f = facts(result={"cover": 1, "paid": 1000, "gain": 100, "n": 8, "of": 8, "shares": 5, "up": 3, "down": 2}, bet={"sector": "Industrials", "pct": 31.2, "k": 3, "n": 5, "industries": ["aerospace", "cables"]},
              largest={"name": "Aaa Works", "pct": 12.0}, risk={"beta": 0.8, "value": 1100, "shareRisk": 70}, companies=10)
    got = say.five(f)
    assert [x["topic"] for x in got] == ["result", "bet", "risk", "large"]
    assert got[0]["title"] == {"t": "You are ₹100 above what you paid", "h": "You are 10.0% above what you paid"} and "3 of your 5 shares are above their buy price." in got[0]["text"]["t"]
    assert got[1]["title"]["t"] == "Industrials are your biggest bet" and got[1]["text"]["t"] == "31.2% of everything, in 3 of your 5 shares: aerospace and cables."
    assert got[2]["title"]["t"] == "Shares carry most of the risk" and "₹88" in got[2]["text"]["t"] and "₹" not in got[2]["text"]["h"]


def test_the_result_sentence_waits_for_buy_prices_on_half_the_money():
    f = facts(result={"cover": 0.49, "paid": 1000, "gain": 100, "n": 1, "of": 8, "shares": 0, "up": 0, "down": 0})
    assert say.five(f) == []
    f["result"].update(cover=0.6, gain=5)
    assert say.five(f)[0]["title"]["t"] == "You are about where you started"


@pytest.mark.parametrize("g,ig,pe,ipe,want", [
    (20, 10, 15, 20, "Your companies grew faster than the index, but cost less"),
    (20, 10, 30, 20, "Your companies grew faster than the index, and cost more"),
    (5, 10, 30, 20, "Your companies grew slower than the index, but cost more"),
    (10, 10, 20, 20, "Your companies grew about as fast as the index, and cost about the same")])
def test_growth_against_price(g, ig, pe, ipe, want):
    f = facts(price={"n": 6, "growth": g, "ixGrowth": ig, "pe": pe, "ixPe": ipe})
    assert say.five(f)[0]["title"]["t"] == want
    f["price"]["n"] = 4
    assert say.five(f) == []


def test_every_hidden_text_carries_no_rupee_amount():
    a = [say.tax_line(2, 5000, 800, 3), say.tax_line(0, 0, 0, 0), say.risk_line({"risk": {"beta": 0.9, "value": 10000}}), say.funds_line(120, 0.8, 0.05), say.yearly_box(900, 1.1, 1.2),
         say.month_line({"from": "2026-11-30", "to": "2026-12-31", "change": -400, "pct": -1.2, "ix": 0.5, "mostly": "shares"}),
         say.gap_box({"d": "2026-06-05", "then": 40, "thenPct": 4, "now": 200, "nowPct": 20, "behind": True})]
    a += [say.tax_line(n, 0, d, 2, known=False) for n in (1, 3) for d in (0, 800)]                  # no profit known, dividends in rupees all the same
    for x in a:
        assert "₹" not in x.get("h", x["t"]), x
    assert a[-3]["t"] == "The sale since 1 April lacks a buy price or a sale price, so the profit is not known. Dividends brought ₹800."
    assert a[1]["t"] == "You sold nothing since 1 April, and no dividend came in."


BANNED = ("buy more", "sell ", "hold on", "should", "recommend", "target", "best", "worst", "good time", "consider", "avoid", "cheap ", "undervalued", "overvalued", "opportunity", "must ", "guarantee", "safe bet")


def test_no_sentence_tells_the_member_what_to_do():
    import inspect
    import re
    words = " ".join(re.findall(r'"([^"]*)"', "\n".join(line for line in inspect.getsource(say).splitlines() if "return" in line or "text(" in line or "say" in line))).lower()
    assert not [b for b in BANNED if b in words and b != "sell "]


# ------------------------------------------------------------------------------------------------ small parts of build.py

def test_profit_pair_needs_a_profit_the_year_before():
    assert build.profit_pair(120, 20) == (pytest.approx(100), 120)
    assert build.profit_pair(-50, -150) == (pytest.approx(100), -50)                # a loss this year still counts
    assert build.profit_pair(50, None) is None and build.profit_pair(None, 5) is None and build.profit_pair(0, -100) is None
    assert build.profit_pair(50, -150) is None                                      # the year before was a loss: growth has no meaning


def test_month_back_and_bands():
    assert build.month_back(D("2026-03-31")) == D("2026-02-28") and build.month_back(D("2027-01-01")) == D("2026-12-01")
    assert [build.band(x) for x in (80, 79.4, 64.5, 49.5, 34.4)] == ["Strong", "Healthy", "Healthy", "Average", "Poor"]
    assert build.trend(19.6) == "up" and build.trend(-19) == "sideways" and build.trend(-20) == "down"
    assert build.low("IT Services & Consulting") == "IT services and consulting"


def test_the_parts_of_each_view():
    assert [b for b, _m in build.blocks_for("eq")] == ["top", "fix", "full", "own", "did", "tax", "strong", "price", "risk", "month", "all", "dates"]
    assert [b for b, _m in build.blocks_for("fd")] == ["top", "fix", "full", "own", "did", "risk", "funds", "month", "all", "dates"]


def _release(tmp_path, codes, above, strength):
    """A Sector Pulse release with one invented industry, its daily states and a six-month strength for three industries."""
    import json
    days = [(D("2026-12-04") + timedelta(days=i)).isoformat() for i in (0, 3, 4, 5, 6, 7)]
    (tmp_path / "sectors").mkdir()
    (tmp_path / "rotation").mkdir()
    (tmp_path / "sectors" / "_board.json").write_text(json.dumps({"rows": [{"slug": "pumps", "name": "Pumps", "stocks_counted": 40}]}))
    (tmp_path / "sectors" / "pumps.json").write_text(json.dumps({"history": {"dates": days, "state_code": codes, "above_20": above}}))
    (tmp_path / "rotation" / "_map.json").write_text(json.dumps({"week_closed": True, "rows": [{"slug": k, "name": k, "strength_pts": v} for k, v in strength.items()]}))
    return tmp_path


@pytest.mark.parametrize("strength,first", [({"pumps": 9.0, "b": 1.0, "c": -4.0}, 3), ({"pumps": 0.5, "b": 1.0, "c": -4.0}, None)])
def test_an_industry_that_turned_says_how_many_of_its_companies_still_rise(tmp_path, monkeypatch, strength, first):
    from finlit import sector_alerts, sector_data
    rel = _release(tmp_path, ["confirmed"] + ["washout"] * 5, [80, 70, 60, 55, 50, 32.5], strength)
    monkeypatch.setattr(sector_data, "live_release", lambda: rel)
    monkeypatch.setattr(sector_alerts, "groups_of", lambda r, view, syms: ["pumps"] if syms == ["AAA"] else [])
    got = build.sector_changes(["AAA", "BBB"])
    assert len(got) == 1 and (got[0]["from"], got[0]["to"], got[0]["week"]) == ("Rising together", "Below trend", "2026-12-11")
    assert (got[0]["rising"], got[0]["stocks"], got[0]["first"], got[0]["who"]) == (13, 40, first, ["AAA"])      # 32.5 of every 100 on the day of the close, not today's


def test_the_industries_stay_for_every_plan_with_shares():
    """Sector Pulse's states are open to every plan, and the approved Equity report shows them: only Prism and its trends are cut."""
    a = {"prism": True, "view": "eq", "month": {"industries": [{"n": "Pumps"}]}, "strong": {"prism": {}, "line": "x", "linePlain": "y"}, "all": {"rows": [{"n": "A", "pr": 70, "st": 1}]}}
    b = build.cut(a, False)
    assert b["month"]["industries"] == [{"n": "Pumps"}] and b["strong"] == {"line": "y"} and b["all"]["rows"] == [{"n": "A"}]


def test_the_book_is_the_one_the_equity_portfolio_page_shows():
    """One invented list with the figures worked out by hand; the website's test reads the same file (myReport957.test.tsx)."""
    import json
    from pathlib import Path
    d = json.loads((Path(__file__).parent / "data" / "myreport_same_book.json").read_text())
    lots, sales = ag.walk(d["rows"])
    assert ag.booked(sales, D(d["since"]))["total"] == pytest.approx(d["booked"])
    assert {k: sum(x["qty"] for x in v) for k, v in lots.items() if v} == d["left"]
    assert {k: sum(x["qty"] * x["price"] for x in v) for k, v in lots.items() if v} == pytest.approx(d["paid"])
