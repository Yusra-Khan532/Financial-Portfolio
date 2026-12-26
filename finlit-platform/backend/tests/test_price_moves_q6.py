"""M9 Q6 (the owner's 25 Dec member run): "How have IT stocks done over the last three months?" had no path. The price-moves card
(ask/pricemoves.py), with the coordinator's rules: a sector's stocks are its sector index's members (NIFTY IT), a sector with no index is its
members inside the Nifty 500, an index named is that index, and the card says which; line 1 is the GROUP (the index's change over the dates, how
many rose and fell, the median), never a winner; the top and bottom five follow, each with its first and last close and dates; a move beyond ±40%
or a single-day step over 20% is marked "check: a demerger or other corporate action can do this"; a member whose prices start late or are missing
is named apart; past price change only, dividends not included. One query with a time limit. Made-up prices."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import answershape as A, cards, pricemoves as P

Q6 = "How have IT stocks done over the last three months?"
OWNER_Q6 = "Why have Indian IT stocks moved the way they have over the last three months?"     # the owner's own wording (M9-06)
WORDINGS = [Q6, OWNER_Q6, "How did IT stocks perform in the past 3 months?", "IT shares: how much have they moved over the last 3 months?",
            "Which IT stocks gained or fell the most in the last three months?", "IT stocks ka pichhle 3 months mein kya performance raha? Over the last 3 months",
            "How have information technology companies done over the past three months?"]
START, ASOF = date(2026, 9, 24), date(2026, 12, 24)


def row(sym, name, c0, c1, d0=date(2026, 9, 24), d1=ASOF, step=0.02):
    return {"symbol": sym, "name": name, "c0": c0, "c1": c1, "d0": d0, "d1": d1, "step": step, "start": START, "asof": ASOF}


ROWS = [row("TCS", "Tata Consultancy Services Ltd", 4000.0, 3800.0), row("INFY", "Infosys Ltd", 1800.0, 1890.0),
        row("WIPRO", "Wipro Ltd", 300.0, 280.0), row("HCLTECH", "HCL Technologies Ltd", 1600.0, 1700.0),
        row("TECHM", "Tech Mahindra Ltd", 1500.0, 1400.0), row("LTIM", "LTIMindtree Ltd", 5000.0, 4500.0),
        row("MPHASIS", "Mphasis Ltd", 2500.0, 2600.0), row("COFORGE", "Coforge Ltd", 8000.0, 4000.0),           # −50%: a demerger-sized move
        row("PERSISTENT", "Persistent Systems Ltd", 5000.0, 5400.0, step=0.25),                                  # a 25% one-day step
        row("OFSS", "Oracle Financial Services Software Ltd", 9000.0, 9300.0),
        row("NEWCO", "Newly Listed Ltd", 100.0, 120.0, d0=date(2026, 11, 20)),                                  # prices start late
        row("NOPX", "No Prices Ltd", None, None, d0=None, d1=None)]
HIST = {"rows": [{"d": "2026-09-23", "c": 35000.0}, {"d": "2026-09-24", "c": 35500.0}, {"d": "2026-12-24", "c": 34080.0}]}


@pytest.mark.parametrize("q", WORDINGS)
def test_the_owners_wording_and_five_others_read_the_sector_index(q):
    a = P.asks_price_moves(q)
    assert a and a["code"] == "NIFTYIT" and a["levels"] == "NIFIT" and a["months"] == 3 and a["names"] is None, q


@pytest.mark.parametrize("q, code, names, months", [
    ("How did Nifty 50 stocks move over the past year?", "NIFTY50", None, 12),
    ("How have pharma stocks performed in the last 6 months?", "NIFTYPHARMA", None, 6),
    ("Which bank stocks gained the most in the last month?", "NIFTYBANK", None, 1),
    ("How have cement stocks done over the last 3 months?", "NIFTY500", ["Cement & Cement Products"], 3),     # no sector index: Nifty 500 members
    ("How have defence stocks moved in the last 3 months?", "NIFTY500", ["Aerospace & Defense"], 3),
])
def test_any_index_or_sector_and_span(q, code, names, months):
    a = P.asks_price_moves(q)
    assert (a["code"], a["names"], a["months"]) == (code, names, months)


@pytest.mark.parametrize("q", ["How has it done over 3 months?", "Should I buy IT stocks after a fall over the last 3 months?",
                               "Will IT stocks rise over the next 3 months?",
                               "How have IT stocks done?", "What were IT companies' profits over the last 3 months?"])
def test_not_this_card(q):
    assert P.asks_price_moves(q) is None


def _parts(rows=ROWS, hist=HIST):
    ask = P.asks_price_moves(Q6)
    got = P.compare(rows)
    return P.card_parts(ask, got, P.index_change(hist, got["start"], got["asof"]))


def test_line_one_is_the_group_with_the_index_never_a_winner():
    p = _parts()
    assert p.lead == ("Over the last 3 months (24 Sep 2026 to 24 Dec 2026), the NIFTY IT index moved −4.0% (from 35,500.00 to 34,080.00 on the "
                      "same two sessions) [FinLit index history]; of its 12 members FinLit compared 10 (2 left out: Newly Listed Ltd (first close "
                      "20 Nov 2026); No Prices Ltd (no prices held)): 5 rose and 5 fell, the median change −0.8%. "
                      "[FinLit daily prices, to 24 Dec 2026]")          # the median: the middle of −5.0% and +3.3%
    for w in ("Persistent", "Coforge", "best", "top gainer", "should", "buy"):
        assert w.lower() not in p.lead.lower()


def test_the_list_used_past_only_and_no_dividends_are_said():
    p = _parts()
    assert p.lead_points[0] == ("The list: the NIFTY IT index's members today, FinLit's list for this sector (companies that left it in the period are "
                                "not counted).")
    assert p.lead_points[1].startswith("These are past price changes only, adjusted for splits and bonuses; dividends are not included")
    assert "Not compared, not the same two sessions: Newly Listed Ltd (first close 20 Nov 2026)." in p.lead_points
    assert "Not compared, no prices held for the period: No Prices Ltd." in p.lead_points


def test_top_and_bottom_five_with_dates_and_the_marks():
    p = _parts()
    assert p.table[0] == "All compared, by price change:"                         # ten compared: all shown
    assert p.table[3] == "| 1 | Persistent Systems Ltd † | ₹5,000.00 (24 Sep 2026) | ₹5,400.00 (24 Dec 2026) | +8.0% |"
    assert p.table[-3].startswith("| 10 | Coforge Ltd † | ₹8,000.00 (24 Sep 2026) | ₹4,000.00 (24 Dec 2026) | −50.0% |")
    assert p.table[-2].startswith("Source: FinLit daily prices, adjusted for splits and bonuses") and "dividends are not included" in p.table[-2]
    assert p.table[-1] == "† A move beyond ±40%, or a single-day step over 20%: check: a demerger or other corporate action can do this."
    more = ROWS + [row(f"X{i}", f"Extra {i} Ltd", 100.0, 100.0 + i) for i in range(1, 6)]
    q = _parts(rows=more)
    assert q.table[0] == "The top 5 and bottom 5 of the 15, by price change:" and len([l for l in q.table if l.startswith("| ") and "#" not in l]) == 10


def test_a_sector_with_no_index_says_which_list_and_holds_no_index_line():
    ask = P.asks_price_moves("How have cement stocks done over the last 3 months?")
    p = P.card_parts(ask, P.compare(ROWS[:3]), None)
    assert p.lead.startswith("Over the last 3 months (24 Sep 2026 to 24 Dec 2026), of its 3 members FinLit compared 3:")
    assert "the NIFTY" not in p.lead
    assert p.lead_points[0] == "The list: the NIFTY 500 members in NSE's industry Cement & Cement Products (no sector index is kept for it)."


def test_index_levels_not_held_are_said():
    p = _parts(hist={"rows": []})
    assert "the NIFTY IT index's levels for these two sessions are not held;" in p.lead


def test_no_tip_words_and_the_shape_passes():
    text = A.render(_parts())
    for w in ("should", "buy", "sell", "will ", "outperform", "winner", "tip"):
        assert w not in text.lower(), w
    assert A.problems(text, ["How did the same stocks move over the last 12 months?", "Which sector moved the most?"], Q6) == []


class Conn:
    def __init__(self, rows=None, fail=None):
        self.rows, self.fail, self.sql = rows or [], fail, []

    def transaction(self):
        conn = self

        class T:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False
        return T()

    async def execute(self, sql, *a):
        self.sql.append(sql)

    async def fetch(self, sql, *a):
        self.sql.append((sql, a))
        if self.fail:
            raise self.fail
        return self.rows


class GW:
    def __init__(self, hist=HIST):
        self.hist, self.paths = hist, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        from finlit.ask.tools import ToolError
        self.paths.append(path)
        if path == "/api/indices/NIFIT/history":
            return self.hist
        if path == "/api/stocks/search-index":
            return {"rows": [["TCS", "Tata Consultancy Services Ltd"]]}
        raise ToolError(f"{subject} was not found in FinLit's data.")


async def test_one_query_under_a_time_limit_and_the_honest_line_when_it_runs_over():
    conn = Conn(ROWS)
    c = await P.price_moves_card(GW(), conn, Q6)
    assert conn.sql[0] == "SET LOCAL statement_timeout = 4000" and conn.sql[2][0] == P.SQL
    assert c["kind"] == "pricemoves" and c["text"].startswith("Over the last 3 months (24 Sep 2026 to 24 Dec 2026), the NIFTY IT index moved −4.0%")
    assert conn.sql[2][1] == ("NIFTYIT", 3, None, 0, None, False)
    import asyncio
    slow = await P.price_moves_card(GW(), Conn(fail=asyncio.TimeoutError()), Q6)
    assert slow["text"].startswith("FinLit could not compare the prices of the NIFTY IT index's members today")


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        conn = self.conn

        class Ctx:
            async def __aenter__(self):
                return conn

            async def __aexit__(self, *a):
                return False
        return Ctx()


@pytest.mark.parametrize("explain", ["off", "on"])
@pytest.mark.parametrize("q", WORDINGS)
async def test_the_card_chain_answers_each_wording_with_it(monkeypatch, q, explain):
    monkeypatch.setenv("ASK_CARDS", "on")
    monkeypatch.setenv("ASK_EXPLAIN", explain)

    class S:
        redis, pool = _Redis(), _Pool(Conn(ROWS))
    got = await cards.card_for(S(), GW(), q, ["free"])
    assert got is not None and got["kind"] == "pricemoves", q



def test_every_member_and_the_index_use_the_same_two_sessions():
    rows = ROWS[:4] + [row("EARLY", "Early Close Ltd", 100.0, 90.0, d1=date(2026, 12, 23))]
    got = P.compare(rows)
    assert (got["g0"], got["g1"]) == (START, ASOF)
    assert "Early Close Ltd (last close 23 Dec 2026)" in got["late"] and not any(m["name"] == "Early Close Ltd" for m in got["moved"])
    assert P.index_change({"rows": [{"d": "2026-09-23", "c": 1.0}, {"d": "2026-12-24", "c": 2.0}]}, START, ASOF) is None   # not the same session


def test_the_index_and_the_median_disagreeing_in_sign_are_both_said_plainly():
    hist = {"rows": [{"d": "2026-09-24", "c": 100.0}, {"d": "2026-12-24", "c": 103.0}]}
    p = _parts(hist=hist)
    assert "the NIFTY IT index moved +3.0%" in p.lead and "the median change −0.8%" in p.lead
    assert "mostly" not in p.lead.lower() and "broadly" not in p.lead.lower()


@pytest.mark.parametrize("q, want", [
    ("How have IT stocks done over the last 3 months?", {"months": 3, "days": 0, "since": None, "said": "the last 3 months"}),
    ("How have IT stocks done since April?", {"months": 0, "days": 0, "since": date(2026, 4, 1), "said": "since 1 April 2026",
                                              "opener": "Since 1 April 2026"}),
    ("How have IT stocks done this year?", {"months": 0, "days": 0, "since": date(2026, 1, 1), "said": "this year (since 1 January 2026)",
                                            "opener": "This year (since 1 January 2026)"}),
    ("How did IT stocks move last week?", {"months": 0, "days": 7, "since": None, "said": "the last week"}),
    ("How did IT stocks move over the last two weeks?", {"months": 0, "days": 14, "since": None, "said": "the last 2 weeks"}),
    ("How have IT stocks done since December 2025?", {"months": 0, "days": 0, "since": date(2025, 12, 1), "said": "since 1 December 2025",
                                                      "opener": "Since 1 December 2025"}),
])
def test_the_questions_own_period(q, want):
    assert P.period_of(q, date(2026, 12, 26)) == want


def test_a_period_the_store_does_not_cover_says_from_which_date_it_does():
    rows = [dict(r, start=date(2025, 1, 1)) for r in ROWS[:4]]
    ask = P.asks_price_moves(Q6)
    p = P.card_parts(ask, P.compare(rows), None)
    assert ("FinLit's daily prices for these companies start on 24 Sep 2026, after the period's start (1 Jan 2025), so the period shown starts "
            "there.") in " ".join(p.lead_points)


# The coordinator's probe of #2708 (26 Dec 2026): the WHOLE subject phrase must be exactly a sector or index name (as B7's rule); one company,
# a non-price measure, another group, "my" or two groups are never this card.
PROBE_NOT = [
    "How did Tata Steel shares do over the last 3 months?", "How did HDFC Bank shares move last month?",
    "How have Sun Pharma shares done over the last 6 months?", "Did Adani Green Energy shares fall last week?",
    "Did bank companies' deposits rise over the last 3 months?", "How many IT companies' employees fell in the last 3 months?",
    "How did pharma companies' exports move over the last year?", "How did US tech stocks do in the last 3 months?",
    "How have small cap IT stocks done over the last 3 months?", "How have auto ancillary stocks done over the last 3 months?",
    "How have green energy stocks done in the last 6 months?", "How have life insurance stocks done in the last 3 months?",
    "How did my IT stocks do over the last 3 months?", "How have IT and pharma stocks done over the last 3 months?",
    "How did bank stocks do compared with IT stocks over the last 3 months?", "How have Chinese tech stocks moved in the last 3 months?",
    "How did midcap pharma stocks do over the last 3 months?", "How have PSU stocks moved since April?",
    "How have IT shares done since 2020?", "How did IT stocks do over the last 5 years?",
    # my own
    "How have Infosys shares done over the last 3 months?", "How did Reliance Industries shares move this year?",
    "Did IT companies' revenue rise over the last 3 months?", "How did IT companies' margins move in the last 6 months?",
    "How have the stocks in my portfolio done over the last 3 months?", "How have Japanese auto stocks done this year?",
    "How did large cap bank stocks move last week?", "How have pharma and FMCG stocks done since April?",
    "How did metal stocks do versus realty stocks over the last month?", "How have new-age tech stocks done over the last 6 months?",
    "Will IT stocks rise over the next 3 months?", "Should I buy pharma stocks after their fall over the last month?",
    "How has it done over the last 3 months?", "How did EV stocks move over the last 3 months?", "How have defence PSU stocks done this year?",
]
PROBE_YES = [
    ("How have it stocks done over the last 3 months?", "NIFTYIT"), ("How have IT companies done since April?", "NIFTYIT"),
    ("Which bank stocks gained the most in the last month?", "NIFTYBANK"), ("How did the Nifty 50 stocks move this year?", "NIFTY50"),
    ("How have private bank stocks done over the last 6 months?", "NIFTYPVTBANK"), ("How have cement stocks done since April?", "NIFTY500"),
    ("How have all listed pharma stocks moved in the last 3 months?", "NIFTYPHARMA"), ("How did metal shares do last week?", "NIFTYMETAL"),
    ("How have Indian IT stocks done this year?", "NIFTYIT"),
]


@pytest.mark.parametrize("q", PROBE_NOT)
def test_the_whole_phrase_probe_declines(q):
    assert P.asks_price_moves(q) is None, q


@pytest.mark.parametrize("q, code", PROBE_YES)
def test_the_whole_phrase_probe_takes(q, code):
    a = P.asks_price_moves(q)
    assert a is not None and a["code"] == code, q


def test_subject_phrases_and_resolve():
    from finlit.ask import phrase as F
    assert F.subject_phrases("How have IT and pharma stocks done?") == ["it and pharma"]
    assert F.subject_phrases("How did bank stocks do compared with IT stocks?") == ["bank", "it"]
    assert P.resolve("tata steel") is None and P.resolve("small cap it") is None and P.resolve("it")["code"] == "NIFTYIT"


async def test_a_company_named_beside_a_group_is_never_this_card():
    class G(GW):
        async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
            if path == "/api/stocks/search-index":
                return {"rows": [["INFY", "Infosys Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]}
            return await super().json(path, params, method=method, body=body, subject=subject)
    from finlit.ask import companies as C
    C._cache.update(at=0.0, names=[], symbols=set())
    q = "How have IT stocks like Infosys done over the last 3 months?"
    assert P.asks_price_moves(q) is not None
    assert await P.price_moves_card(G(), Conn(ROWS), q) is None
    C._cache.update(at=0.0, names=[], symbols=set())


async def test_since_and_this_year_start_from_the_last_close_before_the_period():
    conn = Conn([dict(r, d0=date(2026, 3, 31), start=date(2026, 4, 1)) for r in ROWS[:4]])
    c = await P.price_moves_card(GW({"rows": [{"d": "2026-03-31", "c": 100.0}, {"d": "2026-12-24", "c": 90.0}]}), conn,
                                 "How have IT stocks done since April?")
    assert conn.sql[2][1][4] == date(2026, 4, 1) and conn.sql[2][1][5] is True       # since 1 April, measured from the close before it
    assert c["text"].startswith("Since 1 April 2026 (31 Mar 2026 to 24 Dec 2026), the NIFTY IT index moved −10.0%")
    assert "after the period's start" not in c["text"]
    span = Conn(ROWS)
    await P.price_moves_card(GW(), span, Q6)
    assert span.sql[2][1][5] is False                                                # a span: from the first close in it



def test_the_owners_why_wording_gets_the_moves_and_says_the_reasons_are_not_held():
    ask = P.asks_price_moves(OWNER_Q6)
    assert ask["code"] == "NIFTYIT" and ask["why"] is True
    p = P.card_parts(ask, P.compare(ROWS), P.index_change(HIST, START, ASOF))
    assert p.lead.startswith("Over the last 3 months (24 Sep 2026 to 24 Dec 2026), the NIFTY IT index moved −4.0%")
    assert p.lead_points[0].startswith("Why they moved: FinLit holds the price moves, not the reasons for them, so it reads none in")
    assert P.period_of("How did IT stocks move in the last month?")["said"] == "the last month"


# The coordinator's second read (26 Dec 2026): common forms as exact extras; a comparison with an index held gets that index's change over the
# same two sessions in one line, anything else no card; "raised prices" is not share prices.
@pytest.mark.parametrize("q, code", [("Which are the best performing pharma stocks of the last 6 months?", "NIFTYPHARMA"),
                                     ("Top gainers among metal stocks last month", "NIFTYMETAL"),
                                     ("How did stocks of IT companies do over the last 3 months?", "NIFTYIT"),
                                     ("How have shares of banks moved in the last month?", "NIFTYBANK"),
                                     ("Top losers among pharma stocks this year", "NIFTYPHARMA")])
def test_common_forms_as_exact_extras(q, code):
    assert P.asks_price_moves(q)["code"] == code


@pytest.mark.parametrize("q", ["How have IT stocks done over the last 3 months compared to gold?", "Which IT companies raised prices in the last 3 months?",
                               "How have shares of Tata Steel moved in the last month?", "How have stocks of US tech companies done this year?",
                               "How did IT stocks do versus the US market over the last 3 months?"])
def test_a_comparison_not_held_raised_prices_and_one_company_are_not_this_card(q):
    assert P.asks_price_moves(q) is None


async def test_a_comparison_with_an_index_held_gets_one_line_over_the_same_sessions():
    q = "How have IT stocks done over the last 3 months compared to the Nifty 50?"
    a = P.asks_price_moves(q)
    assert a["code"] == "NIFTYIT" and a["versus"]["code"] == "NIFTY50" and a["versus"]["levels"] == "NIF50"

    class G(GW):
        async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
            if path == "/api/indices/NIF50/history":
                return {"rows": [{"d": "2026-09-24", "c": 25000.0}, {"d": "2026-12-24", "c": 25500.0}]}
            return await super().json(path, params, method=method, body=body, subject=subject)
    c = await P.price_moves_card(G(), Conn(ROWS), q)
    lines = c["text"].splitlines()
    assert "- Against the NIFTY 50 index: it moved +2.0% over the same two sessions (25,000.00 to 25,500.00). [FinLit index history]" in lines


# The coordinator's probe (26 Dec 2026): a reversed ranking is never answered with the moves the card ranks, and "how is it calculated" is the
# Glossary's; the same wordings without the reversal still read
@pytest.mark.parametrize("q", ["Which Nifty 50 stocks fell the least this year?", "Which Nifty 50 stocks rose the least in 3 months?",
                               "Which IT stocks moved the slowest over the last 3 months?", "Which Nifty 50 stocks barely moved this year?",
                               "Smallest falls among Nifty 50 stocks this year", "How is the return of Nifty 50 stocks calculated over 3 months?",
                               "How are IT stocks' moves over the last 3 months worked out?"])
def test_a_reversed_ranking_or_a_calculation_is_not_this_card(q):
    assert P.asks_price_moves(q) is None


@pytest.mark.parametrize("q", ["Which Nifty 50 stocks fell the most this year?", "How have IT stocks done over the last 3 months?"])
def test_the_same_wordings_without_the_reversal_still_read(q):
    assert P.asks_price_moves(q)
