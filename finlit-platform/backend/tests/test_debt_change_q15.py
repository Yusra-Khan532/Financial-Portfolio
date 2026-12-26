"""Q15 of the owner's 35 questions (WRITER's check): "Which Nifty 50 companies cut debt the most in the last three years?" Nothing answered it.
The debt-change card (ask/debtcard.py), with the coordinator's rules: total borrowings (net debt beside it when cash is held), the same statement
and year end for start and finish, N full years apart; a missing year, a changed year end or a borrowings line in one year only is named, never
ranked; banks, NBFCs and insurers left out with the reason; a change above 90% or total assets moved by more than half marked "check the filing"
(Tata Motors' 2025 split is the live example); line 1 answers with the balance sheets' date; the top ten that really moved; the largest move the
other way; what it means without a cause FinLit does not hold. One query with a time limit. Made-up balance sheets."""
from __future__ import annotations

import time

import pytest

from finlit.ask import answershape as A, cards, debtcard as D

Q15 = "Which Nifty 50 companies cut debt the most in the last three years?"
WORDINGS = [Q15, "Which Nifty 50 companies reduced their borrowings the most over the past 3 years?",
            "In the Nifty 50, whose debt fell the most in the last 3 years?", "Top Nifty 50 companies by debt reduction in the last three years",
            "Nifty 50 mein kis company ne pichhle 3 saal mein sabse zyada debt kam kiya?",
            "Which Nifty 50 stocks paid down the most debt in the past three years?"]
PERIODS = ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]
ENDS = [f"20{n}-03-31" for n in range(21, 27)]


def bs(borrow, cash=None, assets=None, periods=PERIODS, ends=ENDS):
    rows = {"borrowings": borrow}
    if cash is not None:
        rows["cash"] = cash
    if assets is not None:
        rows["total_assets"] = assets
    return {"periods": periods, "periodEnds": ends, "rows": rows}


def co(sym, name, b, industry="Industrials", **k):
    return {"symbol": sym, "name": name, "industry": industry, "statement": "consolidated", "bs": bs(b, **k)}


ROWS = [
    co("RELIANCE", "Reliance Industries Ltd", [300, 310, 320000.0, 300000, 280000, 250000.0], cash=[1, 1, 70000.0, 1, 1, 90000.0]),
    co("TMPV", "Tata Motors Passenger Vehicles Ltd", [0, 0, 140000.0, 120000, 100000, 12000.0], assets=[0, 0, 340000.0, 0, 0, 150000.0]),
    co("ULTRACEMCO", "UltraTech Cement Ltd", [0, 0, 10000.0, 9000, 8000, 6000.0]),
    co("LT", "Larsen & Toubro Ltd", [0, 0, 120000.0, 0, 0, 130000.0]),
    co("ASIANPAINT", "Asian Paints Ltd", [None] * 6),
    co("TCS", "Tata Consultancy Services Ltd", [None, None, 500.0, None, None, None]),
    co("ITC", "ITC Ltd", [1, 1, 20.0, 10, 10, 5.0]),
    co("TMCV", "Tata Motors Ltd", [24000.0, 22000.0], periods=["FY25", "FY26"], ends=ENDS[-2:]),
    co("NESTLEIND", "Nestle India Ltd", [0, 0, 300.0, 0, 0, 200.0], ends=["2021-12-31", "2022-12-31", "2023-12-31", "2024-03-31", "2025-03-31", "2026-03-31"]),
    co("HDFCBANK", "HDFC Bank Ltd", [0, 0, 200000.0, 0, 0, 500000.0], industry="Banks"),
    co("BAJFINANCE", "Bajaj Finance Ltd", [0, 0, 150000.0, 0, 0, 300000.0], industry="Finance"),
    co("SBILIFE", "SBI Life Insurance Company Ltd", [0, 0, 0.0, 0, 0, 0.0], industry="Insurance"),
    co("MARUTI", "Maruti Suzuki India Ltd", [0, 0, 400.0, 0, 0, 100.0], ends=["2021-12-31", "2022-12-31", "2023-12-31", "2024-12-31", "2025-12-31",
                                                                             "2026-12-31"]),
]


@pytest.mark.parametrize("q", WORDINGS)
def test_the_owners_wording_and_five_others_are_read(q):
    assert D.asks_debt_change(q) == ("NIFTY50", "NIFTY 50", 3, "fell")


@pytest.mark.parametrize("q, want", [("Which Nifty 500 companies' debt rose the most in the last 5 years?", ("NIFTY500", "NIFTY 500", 5, "rose")),
                                     ("Nifty 100 companies that raised borrowings the most last year", ("NIFTY100", "NIFTY 100", 1, "rose")),
                                     ("Which Nifty Bank companies cut debt the most?", ("NIFTYBANK", "NIFTY Bank", 3, "fell"))])
def test_any_index_one_three_or_five_years_and_the_opposite_question(q, want):
    assert D.asks_debt_change(q) == want


@pytest.mark.parametrize("q", ["What is Reliance's debt?", "Which Nifty 50 companies have the highest debt to equity?",
                               "Should I buy Nifty 50 companies that cut debt?", "Which companies cut debt the most?"])
def test_not_this_card(q):
    assert D.asks_debt_change(q) is None


def _parts(rows=ROWS, way="fell", years=3):
    return D.card_parts("NIFTY 50", 50, years, way, D.compare(rows, years), cards.glossary_index())


def test_line_one_answers_with_the_count_and_the_balance_sheets_date_and_marks_a_split():
    p = _parts()
    assert p.lead == ("Of the 50 companies in the NIFTY 50 today, FinLit compared 7: Tata Motors Passenger Vehicles Ltd's total borrowings fell "
                      "the most over 3 years, FY23 to FY26, by ₹128,000 Cr, from ₹140,000 Cr (FY23) to ₹12,000 Cr (FY26) (marked: check the "
                      "filing: a demerger or a changed basis can do this). [FinLit company reports, balance sheets to 31 Mar 2026]")
    plain = _parts(rows=[r for r in ROWS if r["symbol"] != "TMPV"])
    assert plain.lead == ("Of the 50 companies in the NIFTY 50 today, FinLit compared 6: Reliance Industries Ltd's total borrowings fell the most "
                          "over 3 years, FY23 to FY26, by ₹70,000 Cr, from ₹320,000 Cr (FY23) to ₹250,000 Cr (FY26). "
                          "[FinLit company reports, balance sheets to 31 Mar 2026]")


def test_lenders_missing_years_changed_year_ends_and_one_year_lines_are_named_never_ranked():
    p = _parts()
    pts = p.lead_points
    assert ("Left out: HDFC Bank Ltd, Bajaj Finance Ltd, SBI Life Insurance Company Ltd (banks, NBFCs and insurers: borrowing is the raw material "
            "of their business, so their debt is not compared this way).") in pts
    assert "Not compared, a year not held: Tata Motors Ltd (FY23 not held)." in pts
    assert "Not compared, the year end changed: Nestle India Ltd (year end moved from Dec to Mar)." in pts
    assert "Not ranked: Tata Consultancy Services Ltd lists no borrowings for FY26 (₹500 Cr in FY23)." in pts
    assert "No borrowings in either year: Asian Paints Ltd (counted as compared)." in pts
    rows = [l for l in p.table if l.startswith("| ") and not l.startswith("| #")]
    named = " ".join(rows)
    for out in ("HDFC Bank", "Tata Motors Ltd", "Nestle", "Tata Consultancy", "Asian Paints"):
        assert out not in named, out


def test_the_table_holds_only_real_falls_with_the_split_marked_and_the_other_way_said():
    p = _parts()
    assert p.table[0] == "The 5 whose total borrowings fell the most in rupees (only 5 fell):"
    assert p.table[1] == "| # | Company | Borrowings FY23 | Borrowings FY26 | Change | Change (%) | Net debt, start → finish | Year end |"
    rows = p.table[3:8]
    assert rows[0].startswith("| 1 | Tata Motors Passenger Vehicles Ltd † | ₹140,000 Cr | ₹12,000 Cr | −₹128,000 Cr | −91.4% |")
    assert rows[1].startswith("| 2 | Reliance Industries Ltd | ₹320,000 Cr | ₹250,000 Cr | −₹70,000 Cr | −21.9% | ₹250,000 Cr → ₹160,000 Cr |")
    assert any(r.startswith("| 4 | Maruti Suzuki India Ltd |") and r.endswith(" 31 Dec |") for r in rows)     # its own year end, printed
    assert "Larsen" not in " ".join(rows)                                     # a rise is never in the "fell" table
    assert "lease liabilities are not included" in p.table[8]
    assert p.table[9].startswith("† A change above 90%, or total assets that moved by more than half: check the filing: a demerger or a changed basis")
    assert "Rose the most: Larsen & Toubro Ltd's total borrowings, by ₹10,000 Cr, from ₹120,000 Cr (FY23) to ₹130,000 Cr (FY26)." in " ".join(p.lead_points)
    assert " cut " not in A.render(p) and "raised" not in A.render(p).lower()          # "fell" and "rose": the card holds no cause


def test_what_it_means_names_no_cause_and_quotes_the_glossary_net_debt_and_no_judgement():
    p = _parts()
    assert p.meaning[0].startswith("A fall in borrowings can come from repaying loans, or from a demerger") and "does not hold the cause" in p.meaning[0]
    assert p.meaning[1] == "Net debt: Total debt minus cash and equivalents. A negative figure means net cash. [FinLit Glossary: Net debt]"
    text = A.render(p).lower()
    for w in ("better", "safer", "stronger", "comfortable", "should", "lease accounting"):
        assert w not in text, w
    assert A.problems(A.render(p), p.followups, Q15) == []


def test_the_opposite_question_and_none_moved():
    p = _parts(way="rose")
    assert p.lead.startswith("Of the 50 companies in the NIFTY 50 today, FinLit compared 7: Larsen & Toubro Ltd's total borrowings rose the most")
    assert p.table[0] == "The 1 whose total borrowings rose the most in rupees (only 1 rose):"
    assert any(x.startswith("Fell the most: Tata Motors Passenger Vehicles Ltd's total borrowings") for x in p.lead_points)
    flat = [co("A", "A Ltd", [0, 0, 5.0, 0, 0, 5.0])]
    q = D.card_parts("NIFTY 50", 50, 3, "fell", D.compare(flat, 3))
    assert q.lead.startswith("Of the 50 companies in the NIFTY 50 today, FinLit compared 1: no company's total borrowings fell over 3 years") and not q.table


def test_more_than_fifteen_lenders_are_counted_with_the_rule():
    many = ROWS + [co(f"B{i}", f"Bank {i} Ltd", [0, 0, 1.0, 0, 0, 2.0], industry="Banks") for i in range(20)]
    p = _parts(rows=many)
    assert "Left out: 23 banks, NBFCs and insurers (borrowing is the raw material of their business, so their debt is not compared this way)." in p.lead_points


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
        self.sql.append(sql)
        if self.fail:
            raise self.fail
        return self.rows


async def test_one_query_under_a_time_limit_and_the_honest_line_when_it_runs_over():
    import json
    rows = [dict(r, bs=json.dumps(r["bs"])) for r in ROWS]
    conn = Conn(rows)
    c = await D.debt_card(conn, Q15)
    assert conn.sql[0] == "SET LOCAL statement_timeout = 4000" and conn.sql[1] == D.SQL and len(conn.sql) == 2
    assert c["kind"] == "debtchange" and c["text"].startswith("Of the 13 companies in the NIFTY 50 today, FinLit compared 7:")
    import asyncio
    slow = await D.debt_card(Conn(fail=asyncio.TimeoutError()), Q15)
    assert slow["text"].startswith("FinLit could not compare the borrowings of the NIFTY 50's companies just now (the read did not finish in time); "
                                   "nothing is guessed.")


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
    import json
    from test_ask import FakeGateway
    monkeypatch.setenv("ASK_CARDS", "on")
    monkeypatch.setenv("ASK_EXPLAIN", explain)

    class S:
        redis, pool = _Redis(), _Pool(Conn([dict(r, bs=json.dumps(r["bs"])) for r in ROWS]))
    got = await cards.card_for(S(), FakeGateway({"/api/stocks/search-index": {"rows": [["ITC", "ITC Ltd"]]}}), q, ["free"])
    assert got is not None and got["kind"] == "debtchange", q


def test_a_member_with_no_industry_held_is_never_ranked():
    rows = ROWS + [co("NOIND", "Unclassified Finance Ltd", [0, 0, 1000.0, 0, 0, 900000.0], industry=None)]
    p = _parts(rows=rows, way="rose")
    assert "Not compared, industry not held (so a lender cannot be told apart): Unclassified Finance Ltd." in p.lead_points
    assert "Unclassified" not in p.lead and not any("Unclassified" in l for l in p.table)


@pytest.mark.parametrize("q", ["Which Nifty 500 banks' loans grew the most in the last 3 years?", "Which Nifty 50 NBFCs grew their loan book the most?",
                               "Which Nifty 500 lenders' advances rose the most?", "Which Nifty 100 companies' gold loans increased the most?",
                               "Which Nifty 500 housing finance companies' loans grew the most?"])
def test_a_lenders_loan_book_is_not_this_card(q):
    assert D.asks_debt_change(q) is None


@pytest.mark.parametrize("q", ["Which Nifty Bank companies cut debt the most?", "Which Nifty 500 companies reduced their loans the most?"])
def test_an_index_named_bank_or_plain_loans_still_reads(q):
    assert D.asks_debt_change(q) is not None


@pytest.mark.parametrize("years, second", [(1, "in the last 5 years?"), (3, "in the last 5 years?"), (5, "in the last 1 year?")])
def test_the_follow_ups_plural_follows_its_own_number(years, second):
    p = _parts(years=years)
    assert p.followups[0].endswith(f"in the last {years} year{'s' if years != 1 else ''}?")
    assert p.followups[1].endswith(second)


def test_year_ends_must_be_n_years_apart_not_only_the_same_month():
    relabelled = co("RELAB", "Relabelled Ltd", [0, 0, 500.0, 0, 0, 100.0],
                    ends=["2021-03-31", "2022-03-31", "2024-03-31", "2024-03-31", "2025-03-31", "2026-03-31"])
    got = D.compare(ROWS + [relabelled], 3)
    assert "Relabelled Ltd (year end 31 Mar 2024 to 31 Mar 2026 is not 3 years)" in got["changed_end"]
    assert not any(m["name"] == "Relabelled Ltd" for m in got["moved"])


# The whole-phrase probe (26 Dec 2026): two indices, another measure (net debt, debt to equity, working capital, costs), the member's own and
# another country are not this card; nor is a question about one company ("Did Reliance cut debt the most?").
@pytest.mark.parametrize("q", ["Which Nifty 50 and Nifty Next 50 companies cut debt the most?", "Which Nifty 50 companies cut net debt the most?",
                               "Which Nifty 50 companies cut working capital debt the most?", "Which Nifty 50 companies cut their debt to equity the most?",
                               "Which Nifty 50 companies cut costs the most in 3 years?", "Which of my stocks cut debt the most in the last 3 years?",
                               "Which S&P 500 companies cut debt the most?", "Which Nifty 50 companies' credit ratings rose the most?"])
def test_the_probes_near_misses_are_declined(q):
    assert D.asks_debt_change(q) is None


async def test_one_company_named_is_not_this_card():
    import json
    from finlit.ask import companies as C
    from test_ask import FakeGateway
    C._cache.update(at=0.0, names=[], symbols=set())
    gw = FakeGateway({"/api/stocks/search-index": {"rows": [["RELIANCE", "Reliance Industries Ltd"]]}})
    q = "Did Reliance Industries cut debt the most among Nifty 50 companies in the last 3 years?"
    assert D.asks_debt_change(q) is not None
    assert await D.debt_card(Conn([dict(r, bs=json.dumps(r["bs"])) for r in ROWS]), q, gw) is None
    C._cache.update(at=0.0, names=[], symbols=set())


# The coordinator's read (26 Dec 2026): a period other than 1 to 5 full years is never answered with three; bad debts, debt news and debt funds
# are not borrowings; a price move after news is a price question; a negation is not this card. With no period, line 1 says the three years.
@pytest.mark.parametrize("q", ["Which Nifty 50 companies cut debt the most this year?", "Which Nifty 50 companies cut debt the most in 10 years?",
                               "Which Nifty 50 companies cut debt the most since 2020?", "Which Nifty 50 companies cut bad debts the most?",
                               "Which Nifty 50 stocks fell most after debt news?", "Which Nifty 50 companies did not cut debt?",
                               "Which Nifty 50 debt funds cut the most?", "Which Nifty 50 companies cut debt the most in the last 6 months?"])
def test_the_second_reads_near_misses_are_declined(q):
    assert D.asks_debt_change(q) is None


def test_with_no_period_line_one_says_the_three_years():
    assert D.asks_debt_change("Which Nifty 50 companies cut debt the most?")[2] == 3
    assert "over 3 years, FY23 to FY26" in _parts().lead


# The coordinator's probe (26 Dec 2026): "Which Nifty 50 companies cut debt the least?" was taken and would have shown those that cut it the
# MOST, a false answer. A reversed ranking (least, smallest, slowest, barely, lowest, "sabse kam" before a noun) and "how is it calculated" are
# not this card; the same questions without the reversal, and "sabse ... kam kiya" (reduced the most), still read
@pytest.mark.parametrize("q", ["Which Nifty 50 companies cut debt the least?", "Which Nifty 50 companies cut debt the least in the last three years?",
                               "Which Nifty 500 companies had the smallest cut in debt?", "Which Nifty 50 companies were slowest to cut debt?",
                               "Which Nifty 50 companies barely cut debt?", "Which Nifty 50 companies' debt fell the least in 3 years?",
                               "Which Nifty 50 companies' debt rose the lowest?", "Which Nifty 50 companies cut debt by at least 20%?",
                               "Which Nifty 50 companies hardly reduced borrowings?", "Nifty 50 me kis company ka sabse kam debt kam hua?",
                               "How is the debt cut of Nifty 50 companies calculated?", "Which Nifty 50 companies cut debt the most, and how is it worked out?"])
def test_a_reversed_ranking_or_a_calculation_is_not_this_card(q):
    assert D.asks_debt_change(q) is None


@pytest.mark.parametrize("q, way", [("Which Nifty 50 companies cut debt the most?", "fell"), ("Which Nifty 50 companies' debt rose the most?", "rose"),
                                    ("Nifty 50 me kis company ne debt sabse kam kiya?", "fell")])
def test_the_same_questions_without_the_reversal_still_read(q, way):
    assert D.asks_debt_change(q)[3] == way
