"""OWN-AI (B7's sealed set 4, items Q9 and Q10, 26 Dec 2026): the ladder's gap line and the Glossary.

Q9: "What is a net interest margin, X's report keeps using it?" was told "FinLit's data read for this holds nothing on net interest margin",
though FinLit's Glossary explains the term. A question about what one measure means asks no figure: the Glossary's meaning leads instead.
A company's figure that is not shown ("What is HDFC Bank's net interest margin?") keeps the honest "holds nothing" line, as before.
Q10: "X face value" got the bare price card with no word on face value. FinLit holds no face value; the line says so, where it is printed,
and the Glossary's meaning."""
from __future__ import annotations

import pytest

from finlit.ask import ladder as L

CARD = ["**HDFC Bank Ltd** (HDFCBANK), Private Sector Bank · Banks", "- Price: ₹861.2 (-0.32% on the day), as of 2026-12-24"]


@pytest.mark.parametrize("q", ["What is a net interest margin, HDFC Bank's report keeps using it?", "what is NIM?",
                               "What does net interest margin mean?", "Explain net interest margin", "What is face value?"])
def test_a_question_about_what_a_measure_means_leads_with_the_glossary_never_holds_nothing(q):
    got = L.unheld(q, CARD)
    assert got and "as FinLit's Glossary defines it:" in got and "holds nothing" not in got and "[FinLit Glossary: " in got


@pytest.mark.parametrize("q", ["What is HDFC Bank's net interest margin?", "How has HDFC Bank's NIM moved?"])
def test_a_company_s_figure_not_shown_keeps_the_honest_line(q):
    assert L.unheld(q, CARD) == "FinLit's data read for this holds nothing on net interest margin; the nearest facts it has follow."


@pytest.mark.parametrize("q", ["HDFC Bank face value", "What is the face value of TCS?", "TCS face value?"])
def test_face_value_not_held_says_where_it_is_printed_and_what_it_means(q):
    got = L.unheld(q, CARD)
    assert got.startswith("FinLit's data read for this holds nothing on face value (every quarterly results filing prints it beside the paid-up "
                          "equity share capital, as do the company's annual report and the stock exchange's company page)")
    assert "Face value, as FinLit's Glossary defines it: The nominal value of a share" in got


def test_a_line_shown_that_carries_the_measure_still_says_nothing():
    assert L.unheld("What is face value?", CARD + ["- Face value: ₹1 per share"]) is None
    assert L.unheld("What is a net interest margin?", ["- HDFC Bank's NIM was 3.4% in Jul-Sep 2026"]) is None


def test_two_measures_missing_keep_the_plain_line():
    assert L.unheld("What is NIM and the CASA ratio?", CARD) == \
        "FinLit's data read for this holds nothing on net interest margin or CASA ratio; the nearest facts it has follow."


def test_the_glossary_not_read_gives_the_plain_line(monkeypatch):
    from finlit.ask import cards
    monkeypatch.setattr(cards, "term_of", lambda t: (_ for _ in ()).throw(RuntimeError("no file")))
    assert L.unheld("What is a net interest margin?", CARD) == \
        "FinLit's data read for this holds nothing on net interest margin; the nearest facts it has follow."


# ------------------------------------------------------------------------------------------------ face value held (the coordinator, 26 Dec)
FACE = {"symbol": "HDFCBANK", "value": 1.0, "link": "https://nsearchives.nseindia.com/corporate/hdfc_q2.pdf", "filed": "2026-10-18",
        "page": 3, "periodEnd": "2026-09-30", "splits": []}


def test_face_value_held_is_answered_from_the_results_filing_then_the_glossary():
    got = L.unheld("HDFC Bank face value", CARD, FACE)
    assert got.startswith("HDFCBANK's shares have a face value of ₹1 each [results filing, 18 Oct 2026, page 3, "
                          "https://nsearchives.nseindia.com/corporate/hdfc_q2.pdf].")
    assert "Face value, as FinLit's Glossary defines it:" in got and "holds nothing" not in got
    assert "price" not in got.split("Face value, as FinLit's Glossary")[0].lower()      # the filing's line: nothing else about value or price


def test_a_split_after_the_filing_is_said_and_no_new_face_value_is_worked_out():
    split = dict(FACE, splits=[{"date": "2026-12-10", "type": "split", "title": "Stock split", "ratio": None}])
    got = L.unheld("HDFC Bank face value", CARD, split)
    assert "record a stock split dated 10 Dec 2026, after that filing, so this figure is from before the split." in got
    assert "new face value" not in got
    given = dict(FACE, splits=[{"date": "2026-12-10", "type": "split", "title": "Stock split · From Rs 10 to Rs 2", "ratio": "From Rs 10 to Rs 2"}])
    assert "the split's record gives the new face value as ₹2." in L.unheld("HDFC Bank face value", CARD, given)


def test_face_value_with_no_company_is_the_glossary_meaning():
    got = L.unheld("What is face value?", CARD, None)
    assert got.startswith("Face value, as FinLit's Glossary defines it:")


class _Conn:
    def __init__(self, row):
        self.row, self.sql = row, []

    async def fetchrow(self, sql, *a):
        self.sql.append((sql, a))
        return self.row


class _Pool:
    def __init__(self, conn):
        self.conn = conn

    def acquire(self):
        pool = self

        class _A:
            async def __aenter__(self):
                return pool.conn

            async def __aexit__(self, *e):
                return False
        return _A()


class _GW:
    def __init__(self, row, actions):
        from types import SimpleNamespace as NS
        self.conn = _Conn(row)
        self.app = NS(state=NS(store=NS(pool=_Pool(self.conn))))
        self.actions, self.paths = actions, []

    async def json(self, path, params=None, **k):
        self.paths.append(path)
        return {"actions": self.actions}


async def test_face_value_of_reads_the_newest_current_filing_row_and_later_splits_only():
    import datetime as dt
    import time
    row = {"fv": "1", "source_link": "https://x/q2.pdf", "filed": dt.date(2026, 10, 18), "page": 3, "period_end": dt.date(2026, 9, 30)}
    gw = _GW(row, [{"date": "2026-12-10", "type": "split", "title": "Stock split"}, {"date": "2025-06-01", "type": "split", "title": "old"},
                   {"date": "2026-11-01", "type": "final_dividend", "title": "Final dividend"}])
    got = await L.face_value_of(gw, ["HDFCBANK"], time.monotonic() + 5)
    assert got["value"] == 1.0 and got["filed"] == "2026-10-18" and [x["date"] for x in got["splits"]] == ["2026-12-10"]
    sql = gw.conn.sql[0][0]
    assert "superseded_at IS NULL" in sql and "ORDER BY period_end DESC" in sql and gw.paths == ["/api/stocks/HDFCBANK/events"]
    assert await L.face_value_of(_GW(None, []), ["HDFCBANK"], time.monotonic() + 5) is None          # no row holds it
    assert await L.face_value_of(gw, ["HDFCBANK", "TCS"], time.monotonic() + 5) is None              # not exactly one company
