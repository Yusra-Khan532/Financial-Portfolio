"""The companies of an index that cut their borrowings the most (finlit/ask/answerdebt.py)."""
import pytest

from finlit.ask import answerdebt as X
from finlit.ask import answerdoc as D

Q = "Which Nifty 50 companies have reduced their debt the most over the last three years?"
ENDS = ["2023-03-31", "2024-03-31", "2025-03-31", "2026-03-31"]


def fin(*debt, ends=ENDS):
    return {"yearly": {"bs": {"periodEnds": ends, "periods": [f"FY{e[2:4]}" for e in ends], "rows": {"borrowings": list(debt)}}}}


WHO = [{"symbol": s, "name": s.title(), "lender": s == "BANK"} for s in ("ALPHA", "BANK", "BETA", "DECEMBER", "GAMMA", "NEWCO", "ZERO")]
HELD = {"ALPHA": fin(90000.0, 80000.0, 70000.0, 60000.0), "BETA": fin(10000.0, 8000.0, 5000.0, 2000.0), "GAMMA": fin(5000.0, 6000.0, 7000.0, 9000.0), "ZERO": fin(500.0, 400.0, 0.0, 0.0),
        "DECEMBER": fin(900.0, 800.0, 700.0, 100.0, ends=[e[:4] + "-12-31" for e in ENDS]), "NEWCO": fin(None, None, 4000.0, 1000.0)}


def test_the_largest_cuts_lead_with_both_years_and_what_is_left_out_is_named():
    doc = X.ranked(X.asked(Q), WHO, HELD)
    text = D.to_text(doc)
    assert D.validate(doc) == [], D.validate(doc)
    assert doc["blocks"][0]["kind"] == "verdict" and text.startswith("Alpha cut its borrowings the most of the Nifty 50 companies: by \u20b930,000 crore, from \u20b990,000 crore in FY23 to \u20b960,000 crore in FY26. Beta came next, with a cut of \u20b98,000 crore.")
    assert "| Beta | \u20b910,000 crore | \u20b92,000 crore | \u20b98,000 crore | \u221280.0% |" in text and "cut the largest part" not in text
    assert "3 of the 4 companies compared owe less than in FY23. Owing more: 1." in text
    assert "because borrowing is part of their business: Bank." in text and "for December and Newco." in text and "| Zero | \u20b9500 crore | nil |" in text and "Zero had no borrowings left at the end of FY26." in text and "Gamma |" not in text


def test_the_deepest_cut_is_named_when_none_is_down_to_nothing():
    assert "Beta cut the largest part of what it owed: 80.0%." in D.to_text(X.ranked(X.asked(Q), WHO[:-1], HELD))


def test_nothing_is_ranked_on_one_cut_or_on_figures_not_held():
    assert X.ranked(X.asked(Q), WHO, {"ALPHA": HELD["ALPHA"], "GAMMA": HELD["GAMMA"]}) is None and X.ranked(X.asked(Q), WHO, {}) is None


@pytest.mark.parametrize("q,want", [(Q, ("Nifty 50", 3, 5)), ("Top 10 Nifty 100 companies that cut their borrowings over the last five years", ("Nifty 100", 5, 10)), ("Which Nifty Next 50 stocks paid down debt?", ("Nifty Next 50", 3, 5)),
                                   ("Which Nifty 50 companies have the most debt?", None), ("Which Nifty 50 companies reduced their debt to equity?", None), ("Which companies cut debt?", None), ("Should I buy Nifty 50 companies that cut debt?", None)])
def test_which_questions_it_answers(q, want):
    got = X.asked(q)
    assert (got and (got["index"], got["years"], got["n"])) == want


async def test_the_one_door_reads_the_index_s_list_and_every_statement_in_one_call():
    from finlit.ask import answersend as S

    class Conn:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def fetch(self, sql, code):
            return [{"symbol": s, "name": n} for s, n in (("RELIANCE", "Reliance Industries Limited"), ("LT", "Larsen & Toubro Limited"), ("HDFCBANK", "HDFC Bank Limited"))]

    class Pool:
        def acquire(self):
            return Conn()

    class GW:
        asked = []

        async def json(self, path, params=None, **k):
            if path == "/api/batch/stocks/financials":
                self.asked.append(params["symbols"])
                return {"items": {"RELIANCE": HELD["ALPHA"], "LT": HELD["BETA"]}}
            return {"rows": []} if path.endswith("search-index") else None
    S.companies._cache.update(at=0.0, names=[], symbols=set())
    doc = await S.build(GW(), Q, pool=Pool())
    assert GW.asked == ["RELIANCE,LT"] and doc["type"] == "ranking" and "their business: HDFC Bank." in D.to_text(doc)
    assert await S.build(GW(), Q) is None


def test_a_company_split_in_the_years_compared_is_told_apart_and_never_ranked():
    who = [*WHO, {"symbol": "TMPV", "name": "Tata Motors Passenger Vehicles", "lender": False}]
    doc = X.ranked(X.asked(Q), who, {**HELD, "TMPV": fin(200000.0, 90000.0, 60000.0, 70000.0)})
    text = D.to_text(doc)
    assert D.validate(doc) == [] and text.startswith("Alpha cut") and "Tata Motors Passenger Vehicles is not ranked, because its earlier figures are of Tata Motors before the truck business was split off." in text
