"""Task #929: the portfolio pages' own server parts, without a database: the industries table, New for you's items, the notes and the list readers.
Every name and figure here is made up."""
from datetime import date, timedelta

import json

from finlit.mfportfolio.calc import list_score
from finlit.portfolio_pages import industries as I
from finlit.portfolio_pages import lists as L
from finlit.portfolio_pages import tell as T
from finlit.portfolio_pages import whatsnew as W
from finlit.swot import words as w

TODAY = date(2026, 12, 18)


def row(s, value=100.0, chg=1.0, day="2026-12-17", n=None):
    return {"s": s, "n": n or f"{s.title()} Ltd", "value": value, "chg": chg, "day": day}


def board(tmp_path, groups):
    """A Sector Pulse release on disk: groups = {slug: (name, weekly states oldest first, above_20, counted, rank)}."""
    (tmp_path / "sectors").mkdir()
    (tmp_path / "rotation").mkdir()
    end = date(2026, 12, 16)
    rows, ranks = [], []
    for slug, (name, states, above, counted, rank) in groups.items():
        dates = [(end - timedelta(days=7 * (len(states) - 1 - i))).isoformat() for i in range(len(states))]
        rows.append({"slug": slug, "name": name, "kind": "industry", "sector": "Sec", "industries": [name], "state_code": states[-1], "date": dates[-1],
                     "breadth": {"above_20": above}, "stocks_counted": counted})
        ranks.append({"slug": slug, "rank": rank, "ranked": len(groups)})
        (tmp_path / "sectors" / f"{slug}.json").write_text(json.dumps({"name": name, "slug": slug, "history": {"dates": dates, "state_code": states}}))
    (tmp_path / "sectors" / "_board.json").write_text(json.dumps({"date": "2026-12-16", "rows": rows}))
    (tmp_path / "rotation" / "_map.json").write_text(json.dumps({"rows": ranks}))
    return tmp_path


def test_an_industry_says_its_state_for_how_long_and_what_is_usual(tmp_path):
    past = ["neutral", *["fading"] * 3, "washout", *["fading"] * 4, "washout", *["fading"] * 5, "washout"]       # finished spells of Losing steam: 3, 4 and 5 weeks
    rel = board(tmp_path, {"aa": ("Alpha", [*past, "confirmed", "fading"], 25.0, 20, 1), "bb": ("Beta", [*past, "fading", "fading"], 50.0, 10, 2)})
    got = I.readings(rel)
    a, b = got["aa"], got["bb"]
    assert (a["st"], a["w"], a["pv"]) == ("Losing steam", 1, "Rising together")      # changed this week
    assert (b["st"], b["w"], b["pv"]) == ("Losing steam", 2, None)                   # two weeks in it: not a change
    assert a["us"] == 4 and (a["up"], a["of"], a["rk"], a["ranked"]) == (5, 20, 1, 2)


def test_usual_length_is_left_out_with_too_few_finished_spells(tmp_path):
    rel = board(tmp_path, {"aa": ("Alpha", ["confirmed", "fading", "fading"], None, None, None)})
    a = I.readings(rel)["aa"]
    assert a["us"] is None and a["up"] is None and a["rk"] is None


def test_industry_items_only_for_a_change_and_the_most_money_first():
    g = lambda slug, sy, pv: {"slug": slug, "n": slug.title(), "st": "Below trend", "pv": pv, "w": 1, "us": 3, "up": 4, "of": 9, "rk": 1, "ranked": 37, "week": "2026-12-16", "sy": sy}   # noqa: E731
    rows = {"A": row("A", 100), "B": row("B", 300, -2.0), "C": row("C", 600)}
    got = W.industry_items([g("one", ["A"], "Losing steam"), g("two", ["B"], "Rising together"), g("three", ["C"], None)], rows, 1000.0, "of your shares")
    assert [x["id"] for x in got] == ["ind-two-2026-12-16", "ind-one-2026-12-16"]
    assert got[0]["h"] == "Two went from rising together to below trend" and got[0]["st"] == ["30%", "of your shares"]
    assert "4 of its 9 companies are rising." in got[0]["m"] and "usually last about 3 weeks" in got[0]["m"] and got[0]["y"] == "B is in it. On 17 Dec it fell 2.0%."


def test_a_part_is_never_shown_when_a_share_has_no_value():
    g = {"slug": "one", "n": "One", "st": "Below trend", "pv": "Losing steam", "sy": ["A"], "week": "2026-12-16"}
    assert W.industry_items([g], {"A": row("A", None, None)}, None, "of your shares")[0]["st"] is None


def test_filings_of_the_past_week_only():
    c = lambda s, d, n=1: {"s": s, "n": f"{s} Limited", "ev": {"order": {"n": n, "d": d, "t": "A new contract", "dates": [d] * n}}}   # noqa: E731
    rows = {"A": row("A"), "B": row("B")}
    x = W.filing_item([c("A", "2026-12-15", 2), c("B", "2026-12-01")], rows, 200.0, "of your shares", TODAY)
    assert x["count"] == 1 and x["h"] == "1 of your companies has news from the past week" and x["li"] == [{"d": "2026-12-15", "s": "A", "n": "A", "t": "A new contract"}] and x["st"][0] == "50%"
    assert W.filing_item([c("B", "2026-12-01")], rows, 200.0, "of your shares", TODAY) is None
    y = W.filing_item([c("A", "2026-12-15", 2)], {"A": {**row("A"), "value": 0.4}}, 100.0, "of your ETFs", TODAY, "ETFs")
    assert y["h"] == "A filed 2 updates in the past week" and "0.4% of the money" in y["y"]


def test_the_share_that_carried_the_list_adds_up():
    x = W.money_item([row("A", 1100, 10.0), row("B", 950, -5.0), row("C", 500, 0.0)])
    assert x["h"] == "A carried your list on 17 Dec" and "added ₹100" in x["m"] and "Without it your list would have lost ₹50, not gained ₹50." in x["m"]
    assert x["y"].startswith("B took away the most: ₹50")
    assert W.money_item([row("A"), row("B")]) is None                                  # two shares: nothing carried anything
    assert W.money_item([row("A"), row("B"), row("C", 5, 1.0, "2026-12-16")]) is None  # not all of one day


def test_markets_only_when_the_list_follows_them():
    moves = {"Nifty 50": (0.0, "2026-12-17"), "Nifty Smallcap 250": (0.9, "2026-12-17")}
    etf = {"s": "E1", "n": "Smallcap ETF", "tracks": "Nifty Smallcap 250", "value": 50.0}
    assert W.size_item(moves, [etf], 100.0, "of your ETFs", "ETF")["st"] == ["50%", "of your ETFs"]
    assert W.size_item(moves, [], 100.0, "of your ETFs", "ETF") is None
    assert W.size_item({**moves, "Nifty 50": (0.0, "2026-12-16")}, [etf], 100.0, "x", "ETF") is None        # two different days are never compared
    us = [{"key": "sp500", "label": "S&P 500", "d1": 1.17, "as_of": "2026-12-16"}, {"key": "hangseng", "label": "Hang Seng", "d1": -0.4, "as_of": "2026-12-17"}]
    n100 = {"s": "N", "n": "Nasdaq 100 ETF", "tracks": "NASDAQ-100", "value": 10.0}
    assert W.world_item(us, [n100], 100.0, "x", "us")["h"] == "US shares rose: S&P 500 +1.17%"
    assert W.world_item(us, [n100], 100.0, "x", "hk") is None and W.world_item(us, [etf], 100.0, "x", "us") is None


def test_order_ids_and_no_item_when_nothing_changed():
    i = [{"id": f"ind-{n}-2026-12-16"} for n in "abc"]
    ids = [x["id"] for x in W.order("equity", {"industries": i, "news": {"id": "news-1"}, "money": {"id": "money-1"}, "soon": {"id": "soon-1"}})]
    assert ids == ["ind-a-2026-12-16", "news-1", "ind-b-2026-12-16", "money-1", "ind-c-2026-12-16", "soon-1"]
    assert W.order("mf", {}) == [] and W.order("all", {"industries": [], "news": None}) == []


def every_item():
    rows = {"A": row("A", 1100, 10.0), "B": row("B", 950, -5.0), "C": row("C", 500, 0.0)}
    for pv in set(I.WORD.values()):
        for st in set(I.WORD.values()) - {pv}:
            yield from W.industry_items([{"slug": "x", "n": "X", "st": st, "pv": pv, "sy": ["A", "B"], "us": 1, "up": 1, "of": 2, "rk": 1, "ranked": 9, "week": "2026-12-16"}], rows, 2550.0, "of your shares")
    yield W.money_item(list(rows.values()))
    yield W.soon_item([{"symbol": "A", "day": "2027-01-13", "period": "October to December"}, {"symbol": "B", "day": "2027-01-13", "period": None}], rows, 2550.0, "of your shares")


def test_every_sentence_describes_and_every_id_can_be_marked_read():
    for x in every_item():
        assert w.advice_words(" ".join([x["h"], x["m"], x["y"]])) == [], x
        assert W.ID.fullmatch(x["id"]), x["id"]


# ------------------------------------------------------------------------------------------------------------------ the list
def test_what_is_still_held_follows_the_buys_and_sales():
    rows = L.rows_of({"holdings": [
        {"symbol": "A", "qty": 10, "price": 5, "owned": True, "date": "2026-01-01"}, {"symbol": "A", "qty": 4, "price": 9, "owned": True, "side": "sell", "date": "2026-02-01"},
        {"symbol": "B", "qty": 3, "price": 5, "owned": True}, {"symbol": "B", "qty": 3, "price": 5, "owned": True, "side": "sell"},
        {"symbol": "C", "owned": False, "qty": 5}, {"symbol": "D", "qty": 0, "owned": True}, {"symbol": "E", "qty": 7, "owned": True, "pf": "two"},
        {"symbol": "F", "qty": 1, "price": 0}]})
    assert L.held(rows) == {"A": 6.0, "C": None, "D": None, "E": 7.0, "F": None}      # B is sold in full; C, D and F are on the list by name, no quantity
    assert L.held(L.rows_of({"holdings": [{"symbol": "A", "qty": 1}, {"symbol": "E", "qty": 7, "owned": True, "pf": "two"}]}, "two")) == {"E": 7.0}


def test_price_facts_need_a_long_enough_record():
    days = [date(2025, 11, 1) + timedelta(days=i) for i in range(412)]
    p = {"t": [d.isoformat() for d in days], "c": [100.0] * 400 + [90.0] * 12}
    f = L.facts({"A": p, "B": {"t": p["t"][-20:], "c": p["c"][-20:]}})
    assert f["A"]["m1"] == -10.0 and f["A"]["y1"] == -10.0 and f["A"]["below"] == 10.0 and f["A"]["day"] == days[-1].isoformat()
    assert f["B"]["m1"] is None and f["B"]["y1"] is None and f["B"]["below"] is None


# ------------------------------------------------------------------------------------------------------------------ change 7: one Mutual Fund Score
def test_list_score_counts_funds_with_units_and_a_score():
    p = lambda v: {"performance": v, "risk": v, "cost": v, "quality": v}   # noqa: E731
    s = list_score([{"key": 1, "value": 300, "score": 80, "parts": p(80)}, {"key": 2, "value": 100, "score": 60, "parts": p(60)}, {"key": 3, "value": 100, "score": None},
                    {"key": 4, "value": None, "followed": True, "score": 10, "parts": p(10)}])
    assert s["value"] == 75.0 and s["counted"] == [1, 2] and (s["funds"], s["noScore"], s["leftOut"]) == (2, 1, 1) and s["covers"] == 80.0 and s["parts"]["risk"] == 75.0
    assert list_score([{"key": 1, "value": None, "score": 80}, {"key": 2, "value": None, "score": 60}])["value"] == 70.0     # no units anywhere: every fund the same
    assert list_score([])["value"] is None


# ------------------------------------------------------------------------------------------------------------------ change 10: Tell me
def test_when_a_note_is_due():
    fri, sat, sun = date(2026, 12, 18), date(2026, 12, 19), date(2026, 12, 20)
    assert [T.due(c, fri) for c in ("c", "d", "w", "n", None)] == [True, True, False, False, False]
    assert [T.due(c, sat) for c in ("c", "d", "w", "n", None)] == [False, False, True, False, False]
    assert not any(T.due(c, sun) for c in ("c", "d", "w", "n", None))


def test_a_note_only_when_there_is_something_to_tell():
    x = lambda k, h: {"k": k, "h": h, "m": "More.", "y": ""}   # noqa: E731
    assert T.note("c", [x("Your money", "A carried your list")]) is None              # a price move is not a change
    assert T.note("d", [x("Your money", "A carried your list")])["title"] == "A carried your list"
    six = T.note("w", [x("Industry", f"I{i}") for i in range(6)])
    assert six["title"] == "This week around your investments: 6 things" and "And 2 more." in six["body"] and six["body"].endswith(T.FOOTER)
    assert T.note("d", []) is None and w.advice_words(six["title"] + T.FOOTER) == []


def test_two_shares_over_the_same_year():
    """Group leaders: both lines start at 100 on the first week both have; under a year of shared weeks there is no comparison."""
    days = [(date(2025, 12, 5) + timedelta(weeks=i)).isoformat() for i in range(60)]
    mine = {"dates": days, "stock": [100 + i for i in range(60)]}
    other = {"dates": days[2:], "stock": [50.0] * 57 + [75.0]}
    y = L.year_of_two(mine, other)
    assert len(y["d"]) == 53 and y["d"][-1] == days[-1] and y["a"][0] == y["b"][0] == 100.0
    assert y["b"][-1] == 150.0 and y["a"][-1] == round(159 / 107 * 100, 2)
    assert L.year_of_two(mine, {"dates": days[:40], "stock": [1.0] * 40}) is None and L.year_of_two(None, other) is None


# ---------------------------------------------------------------- a sale of units added without a buy date (task #929)

def test_a_dated_sale_of_an_undated_buy_counts_everywhere():
    """Most holdings files give no buy date. A sale of such a holding was left out as "larger than what was held"; now the undated buy counts as held
    before the sale, dated buys are used first, and a sale larger than everything held is still left out. The same rule in all three places."""
    import datetime as dt
    from decimal import Decimal as D
    from finlit.etfportfolio import book as eb
    from finlit.mfportfolio import book as mb
    from finlit.swot.data import open_lots
    d1, d2, d3 = dt.date(2026, 1, 5), dt.date(2026, 6, 1), dt.date(2026, 7, 1)
    e = lambda i, side, q, p, d: {"id": i, "symbol": "AAA", "pf": "main", "side": side, "qty": D(q), "price": p, "date": d}   # noqa: E731
    rows = [e("a", "buy", 10, D(100), None), e("b", "buy", 5, D(50), d1), e("s", "sell", 7, D(120), d2)]
    assert eb.open_units(rows) == {"AAA": D(8)} and eb.open_cost(rows) == {"AAA": D(800)}
    assert eb.open_units(rows + [e("t", "sell", 9, D(120), d3)]) == {"AAA": D(8)}          # more than is left: still left out
    m = lambda i, side, u, inv, d: {"id": i, "side": side, "units": D(u), "invested": inv, "bought_on": d, "pos": i}   # noqa: E731
    left, applied = mb._fifo([m(0, "buy", 10, D(1000), None), m(1, "buy", 5, D(250), d1), m(2, "sell", 7, D(840), d2)], None)
    assert [(x["id"], x["units"], x["invested"]) for x in left] == [(0, D(8), D("800.00"))] and [x["id"] for x in applied] == [2]
    s = lambda q, p, d, side=None: {"symbol": "AAA", "owned": True, "qty": q, "price": p, "date": d, **({"side": side} if side else {})}   # noqa: E731
    assert open_lots([s(10, 100, None), s(5, 50, "2026-01-05"), s(7, 120, "2026-06-01", "sell")]) == {"AAA": [{"qty": 8.0, "price": 100.0, "date": None}]}


def test_in_the_news_keeps_the_newest_headline_of_each_company_and_no_call():
    from datetime import datetime, timezone
    from finlit.portfolio_pages import press
    at = lambda d, h: datetime(2026, 12, d, h, tzinfo=timezone.utc)  # noqa: E731
    row = lambda s, when, t: {"s": s, "published_at": when, "title": t, "outlet": "Mint", "url": "https://example.org/" + s}  # noqa: E731
    got = press.pick([row("A", at(16, 20), "A to buy a  rival"), row("B", at(16, 19), "B opens a plant"), row("A", at(15, 4), "A names a\nnew chief"), row("B", at(14, 4), "B older")])
    assert got == [{"s": "B", "d": "2026-12-17", "t": "B opens a plant", "o": "Mint", "u": "https://example.org/B"},      # 19:00 UTC is the next day in India
                   {"s": "A", "d": "2026-12-15", "t": "A names a new chief", "o": "Mint", "u": "https://example.org/A"}]
