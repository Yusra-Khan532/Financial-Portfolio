"""Row 21 of the owner's 35 ("How are mutual funds and foreign investors positioned in Indian banks this year?"), the coordinator's decision of
27 Dec 2026: an ordinary question a member asks. The holders view over an industry's largest companies: foreign and domestic institutions'
share now against a year ago, one row a company, and one sentence on the direction, from each company's shareholding pattern. Mutual funds are
part of the domestic institutions there, and the card says so rather than invent a mutual-fund figure. Made-up figures."""
from __future__ import annotations

from datetime import datetime

import pytest

from finlit.ask import groupholders as GH

Q21 = "How are mutual funds and foreign investors positioned in Indian banks this year?"
BANKS = [("HDFCBANK", "HDFC Bank Ltd"), ("ICICIBANK", "ICICI Bank Ltd"), ("KOTAKBANK", "Kotak Mahindra Bank Ltd"), ("AXISBANK", "Axis Bank Ltd"),
         ("SBIN", "State Bank of India"), ("YESBANK", "Yes Bank Ltd")]
CAPS = {"HDFCBANK": 1327849.0, "ICICIBANK": 1170315.0, "SBIN": 700000.0, "KOTAKBANK": 507540.0, "AXISBANK": 433954.0, "YESBANK": 60000.0}


def _own(fii, fii_1y, dii, dii_1y, as_of="Sep 2026"):
    steps = lambda end, d: [round(end - d + d * i / 4, 2) for i in range(5)]          # noqa: E731 - five quarters in steady steps, as the live series move
    return {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "asOf": as_of, "comparedWith": "Sep 2025",
            "series": {"fii": steps(fii, fii_1y), "dii": steps(dii, dii_1y)},
            "latest": [{"key": "fii", "label": "Foreign institutions (FII)", "value": fii, "change1yPts": fii_1y},
                       {"key": "dii", "label": "Domestic institutions (DII)", "value": dii, "change1yPts": dii_1y}]}


OWN = {"HDFCBANK": _own(39.4, -8.99, 43.63, 7.37), "ICICIBANK": _own(44.1, -1.2, 46.0, 1.5), "SBIN": _own(9.9, -1.0, 27.0, 2.4),
       "KOTAKBANK": _own(31.0, 0.0, 34.0, 0.6), "AXISBANK": _own(46.0, 0.8, 40.1, -0.4)}


class Conn:
    async def fetch(self, sql, *a):
        if "FROM company_classification" in sql:
            return [{"symbol": s, "name": n} for s, n in BANKS]
        if "FROM listing_quotes" in sql:
            return [{"symbol": s, "market_cap": c, "updated_at": datetime(2026, 12, 26, 18, 0)} for s, c in CAPS.items() if s in a[0]]
        raise AssertionError(sql)


def _gw(own=OWN):
    from test_ask import FakeGateway
    return FakeGateway({f"/api/stocks/{s}/ownership": o for s, o in own.items()})


@pytest.mark.parametrize("q", [Q21, "How much do FIIs own in the five largest private banks?", "Are foreign investors selling IT companies?",
                               "What share of the top 5 cement companies do mutual funds and FIIs hold?"])
def test_the_ask_over_a_group(q):
    assert GH.asks_group_holders(q)


@pytest.mark.parametrize("q", ["How much do FIIs own in HDFC Bank?",                      # one company: the holders card
                               "Which mutual funds hold HDFC Bank?", "Did FIIs buy or sell in November?",    # funds by name; a month's market flow
                               "Should I buy banks that FIIs are selling?", "How are banks doing this year?"])
def test_not_the_ask(q):
    assert not GH.asks_group_holders(q)


async def test_q21_the_five_largest_banks_one_row_each_and_one_sentence_on_the_direction():
    c = await GH.group_holders_card(_gw(), Conn(), Q21)
    lines = c["text"].splitlines()
    assert lines[0] == ("Foreign and domestic institutions in the 5 largest banks (NSE industry: Banks) by market value (FinLit's nightly listing "
                        "quotes, 26 Dec 2026), from each one's shareholding pattern:")
    assert lines[1] == "| Company | Foreign institutions, Sep 2026 | Change since Sep 2025 | Domestic institutions, Sep 2026 | Change since Sep 2025 |"
    assert [l.split(" | ")[0][2:] for l in lines[3:8]] == ["HDFC Bank Ltd", "ICICI Bank Ltd", "State Bank of India", "Kotak Mahindra Bank Ltd",
                                                           "Axis Bank Ltd"]
    assert lines[3] == "| HDFC Bank Ltd | 39.40% | down 8.99 pts | 43.63% | up 7.37 pts |"
    assert lines[6].split(" | ")[2] == "unchanged"
    direction = next(l for l in lines if l.startswith("- Over the year"))
    assert direction == ("- Over the year to Sep 2026, foreign institutions' share fell in three of the five shown, rose in one and was unchanged "
                         "in one; domestic institutions' share rose in four and fell in one. [FinLit shareholding pattern]")
    mf = next(l for l in lines if "Mutual funds" in l)
    assert mf.startswith("- Mutual funds are part of the domestic institutions") and "on their own" in mf
    assert c["kind"] == "group_holders" and len(c["pages"]) == 3


async def test_a_company_whose_pattern_is_not_read_is_named_and_the_rest_stand():
    own = {k: v for k, v in OWN.items() if k != "SBIN"}
    c = await GH.group_holders_card(_gw(own), Conn(), Q21)
    assert "| State Bank of India |" not in c["text"] and "Not shown: State Bank of India (its shareholding pattern was not read)." in c["text"]
    assert c["text"].startswith("Foreign and domestic institutions in the 5 largest banks")     # the five chosen, never "the 4 largest"
    assert "fell in two of the four shown, rose in one and was unchanged in one" in c["text"]                          # HDFC and ICICI down, Kotak unchanged, Axis up


async def test_fewer_than_two_patterns_is_no_card():
    assert await GH.group_holders_card(_gw({"HDFCBANK": OWN["HDFCBANK"]}), Conn(), Q21) is None


class _ChainConn(Conn):
    """Conn for the whole card chain: the other steps' reads find nothing."""
    async def fetch(self, sql, *a):
        try:
            return await Conn.fetch(self, sql, *a)
        except AssertionError:
            return []

    async def fetchrow(self, sql, *a):
        return None

    async def fetchval(self, sql, *a):
        return None


class _Pool:
    def acquire(self):
        return self

    async def __aenter__(self):
        return _ChainConn()

    async def __aexit__(self, *a):
        return False


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Store:
    redis, pool = _Redis(), _Pool()


@pytest.mark.parametrize("explain", ["off", "on"])
async def test_the_card_chain_answers_q21_with_it(monkeypatch, explain):
    from finlit.ask import cards, companies
    monkeypatch.setenv("ASK_CARDS", "on")
    monkeypatch.setenv("ASK_EXPLAIN", explain)
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})
    gw = _gw()
    gw.answers["/api/stocks/search-index"] = {"rows": [[s, n] for s, n in BANKS]}
    got = await cards.card_for(_Store(), gw, Q21, ["free"])
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})
    assert got is not None and got["kind"] == "group_holders", got and got.get("kind")


# ICICI Bank's pattern on the live data pack (read 27 Dec 2026): in Mar 2026 foreign institutions fell 9.38 points and "retail and others" rose
# 16.22, both reversed the next quarter. Holders moved between heads for one quarter: its change in the year is not like for like, so it is
# said so and left out of the direction count (the coordinator asked to check this before row 21 goes further).
def _jumpy():
    return {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "asOf": "Sep 2026", "comparedWith": "Sep 2025",
            "series": {"fii": [45.56, 43.87, 34.49, 49.82, 50.44], "dii": [45.06, 46.73, 39.95, 42.31, 41.78], "public": [9.12, 9.13, 25.35, 7.65, 7.56]},
            "latest": [{"key": "fii", "label": "Foreign institutions (FII)", "value": 50.44, "change1yPts": 4.88},
                       {"key": "dii", "label": "Domestic institutions (DII)", "value": 41.78, "change1yPts": -3.28}]}


def _series(fii, dii, public):
    return {"periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "asOf": "Sep 2026", "comparedWith": "Sep 2025",
            "series": {"fii": fii, "dii": dii, "public": public},
            "latest": [{"key": "fii", "label": "Foreign institutions (FII)", "value": fii[-1], "change1yPts": round(fii[-1] - fii[0], 2)},
                       {"key": "dii", "label": "Domestic institutions (DII)", "value": dii[-1], "change1yPts": round(dii[-1] - dii[0], 2)}]}


def test_a_quarter_where_holders_moved_between_heads_is_not_like_for_like():
    # the coordinator's read of #2784 (point 1): only when the heads moving the other way moved by a like amount in the same quarter, and both
    # came back within 3 points the next quarter. ICICI: retail and others +16.22 against institutions -16.16, back by 1.48 and 1.53.
    got = GH.head_change(_jumpy())
    assert got == {"kind": "heads", "quarter": "Mar 2026", "head": "retail and others", "step": 16.22, "others": "institutions", "back": -16.16}
    assert GH.head_change(OWN["HDFCBANK"]) is None


def test_a_one_way_block_sale_is_a_real_move():
    sale = _series([30.0, 30.2, 24.0, 24.1, 24.3], [40.0, 40.1, 40.3, 40.2, 40.4], [30.0, 29.7, 35.7, 35.7, 35.3])     # 6 points out, never back
    assert GH.head_change(sale) is None


def test_a_swap_between_heads_after_a_real_move_in_the_same_year_is_still_found():
    # the coordinator's second read of #2784: a real move (a one-way block sale in the second quarter) must not stop the look; a swap between
    # heads in the third quarter, back the next quarter, is still a quarter that is not like for like.
    both = _series([30.0, 24.0, 19.0, 24.1, 24.3], [40.0, 40.0, 35.0, 40.0, 40.2], [30.0, 36.0, 46.0, 35.9, 35.5])
    assert GH.head_change(both) == {"kind": "heads", "quarter": "Mar 2026", "head": "retail and others", "step": 10.0, "others": "institutions",
                                    "back": -10.0}


def test_a_jump_in_the_latest_quarter_cannot_be_called_reversed():
    late = _series([30.0, 30.2, 30.1, 30.3, 23.9], [40.0, 40.1, 40.3, 40.2, 40.4], [30.0, 29.7, 29.6, 29.5, 35.7])
    assert GH.head_change(late) == {"kind": "latest", "quarter": "Sep 2026", "head": "foreign institutions", "step": -6.4}


async def test_the_latest_quarters_large_step_is_said_in_its_row_and_counted():
    late = _series([30.0, 30.2, 30.1, 30.3, 23.9], [40.0, 40.1, 40.3, 40.2, 40.4], [30.0, 29.7, 29.6, 29.5, 35.7])
    c = await GH.group_holders_card(_gw(dict(OWN, AXISBANK=late)), Conn(), Q21)
    axis = next(l for l in c["text"].splitlines() if l.startswith("| Axis Bank Ltd"))
    assert axis == "| Axis Bank Ltd | 23.90% | down 6.10 pts; a large step in the latest quarter: 6.40 points | 40.40% | up 0.40 pts |"
    assert "like for like" not in c["text"]                                                     # counted as the real move it may be


async def test_a_company_whose_heads_changed_is_shown_but_its_year_is_not_counted():
    own = dict(OWN, ICICIBANK=_jumpy())
    c = await GH.group_holders_card(_gw(own), Conn(), Q21)
    lines = c["text"].splitlines()
    icici = next(l for l in lines if l.startswith("| ICICI Bank Ltd"))
    assert icici == "| ICICI Bank Ltd | 50.44% | not like for like | 41.78% | not like for like |"
    assert ("- ICICI Bank Ltd: in Mar 2026 its shareholding pattern moved holders between heads for one quarter (retail and others up 16.22 "
            "points, institutions down 16.16, both back within 3 points the next quarter), so its change in the year is not like for like. "
            "[FinLit shareholding pattern]") in lines
    assert "fell in two of the four like for like, rose in one and was unchanged in one" in c["text"]          # HDFC, SBI down, Kotak unchanged, Axis up: ICICI not counted


def test_the_direction_reads_all_and_none_in_words():
    assert GH.direction("Sep 2026", [-8.99, -5.10, -0.73], [7.37, 6.53, 1.66], 3, True) == (
        "- Over the year to Sep 2026, foreign institutions' share fell in all three like for like; domestic institutions' share rose in all three. "
        "[FinLit shareholding pattern]")
    assert GH.direction("Sep 2026", [-1.0, 0.0, 0.8], [2.4, 0.6, -0.4], 3, False) == (
        "- Over the year to Sep 2026, foreign institutions' share fell in one of the three shown, rose in one and was unchanged in one; domestic "
        "institutions' share rose in two and fell in one. [FinLit shareholding pattern]")
