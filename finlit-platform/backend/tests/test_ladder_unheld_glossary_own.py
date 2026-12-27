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


def test_a_line_shown_that_already_gives_the_meaning_says_nothing_and_a_figure_line_does_not_answer_what_it_means():
    assert L.unheld("What is face value?", CARD + ["- Face value: The nominal value of a share printed in the company's records, such as ₹1"]) is None
    assert L.unheld("HDFC Bank face value", CARD + ["- Face value: ₹1 per share"]) is None             # a figure asked and shown
    got = L.unheld("What is a net interest margin?", ["- HDFC Bank's NIM was 3.4% in Jul-Sep 2026"])    # a figure is not what it means
    assert got.startswith("Net interest margin (NIM), as FinLit's Glossary defines it:")


def test_two_measures_missing_keep_the_plain_line():
    assert L.unheld("What is NIM and the CASA ratio?", CARD) == \
        "FinLit's data read for this holds nothing on net interest margin or CASA ratio; the nearest facts it has follow."


def test_the_glossary_not_read_gives_the_plain_line(monkeypatch):
    from finlit.ask import cards
    monkeypatch.setattr(cards, "term_of", lambda t: (_ for _ in ()).throw(RuntimeError("no file")))
    assert L.unheld("What is a net interest margin?", CARD).startswith("Net interest margin, as FinLit's KPI registry defines it:")
    monkeypatch.setattr(L, "registry_def", lambda term, kpis=None, industry=None: None)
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


# ------------------------------------------------------------------------------------------------ any term (B7's review of #2697)
# B7's 60-question bank: all 4 concept questions got the bare price card, their terms not being in SUBJECTS.
@pytest.mark.parametrize("q,lead", [
    ("What is a combined ratio? Raksha General Insurance reports it.", "Combined ratio, as FinLit's KPI registry defines it:"),
    ("What does ANDA mean? Dhanvantari Labs keeps filing them", "as FinLit's KPI registry defines it: Abbreviated new drug applications"),
    ("What is average selling price, as Rath Motors uses it?", "Average selling price, as FinLit's KPI registry defines it:"),
    ("What is working capital? I saw it in Yantra Engineering's report", "Working capital, as FinLit's Glossary defines it:"),
    ("What does operating leverage mean?", "Operating leverage, as FinLit's Glossary defines it:"),
])
def test_any_term_asked_in_a_definition_shape_leads_with_the_glossary_or_the_registry(q, lead):
    got = L.unheld(q, CARD)
    assert lead in got and "holds nothing" not in got and ("[FinLit Glossary: " in got or "[FinLit KPI registry: " in got)


@pytest.mark.parametrize("q,term", [("What is a combined ratio? X reports it.", "combined ratio"), ("What does ANDA mean?", "ANDA"),
                                    ("What is average selling price, as Rath Motors uses it?", "average selling price"),
                                    ("Define free float", "free float"), ("What is meant by book value?", "book value"),
                                    ("How did TCS do?", None), ("Why did HDFC Bank fall?", None)])
def test_the_term_of_a_definition_shaped_question(q, term):
    assert L.concept_term(q) == term


def test_a_term_no_source_holds_says_the_glossary_has_no_entry_only_when_it_names_no_company():
    q = "What is a widget yield? Rath Motors mentions it."
    assert L.unheld(q, CARD) is None                                                        # nothing looked up: nothing said about an entry
    assert L.unheld(q, CARD, None, {"none": True}) == ("FinLit's Glossary holds no entry for widget yield yet, so its meaning is not given here; "
                                                       "the nearest facts FinLit has follow.")


async def test_term_meaning_of_says_no_entry_only_with_a_company_named_and_never_for_a_company_name(monkeypatch):
    import time
    from finlit.ask import companies as C

    async def load(gw):
        return C.index_from([["HDFCBANK", "HDFC Bank Ltd"], ["RATH", "Rath Motors Ltd"]])
    monkeypatch.setattr(C, "load", load)
    t = time.monotonic() + 5
    assert await L.term_meaning_of(object(), "What is a widget yield? Rath Motors mentions it.", ["RATH"], t) == {"none": True}
    assert await L.term_meaning_of(object(), "What is HDFC Bank?", ["HDFCBANK"], t) is None                   # the "term" is a company
    assert await L.term_meaning_of(object(), "What is India VIX now, and what does a high reading mean?", [], t) is None   # bank MKT-21
    assert await L.term_meaning_of(object(), "What is the dollar-rupee rate today?", [], t) is None                       # bank CUR-01
    assert await L.term_meaning_of(object(), "What is working capital? Rath Motors", ["RATH"], t) is None     # the Glossary holds it
    assert await L.term_meaning_of(object(), "How did TCS do?", ["TCS"], t) is None                           # no definition shape


def test_a_lead_written_here_is_told_apart_from_a_holds_nothing_line():
    assert L._own_lead(L.unheld("What is working capital?", CARD)) and L._own_lead(L.unheld("HDFC Bank face value", CARD, FACE))
    assert L._own_lead(L.UNHELD_NO_ENTRY.format(term="x"))
    assert not L._own_lead(L.unheld("What is HDFC Bank's net interest margin?", CARD))


def test_with_two_splits_after_the_filing_the_new_face_value_comes_from_the_latest_that_has_happened():
    import datetime as dt
    two = dict(FACE, splits=[{"date": "2026-11-05", "type": "split", "ratio": "From Rs 10 to Rs 5"},
                             {"date": "2026-12-10", "type": "split", "ratio": "From Rs 5 to Rs 1"}])
    got = L.face_line(two, today=dt.date(2026, 12, 26))
    assert "dated 10 Dec 2026 (the latest of 2)" in got and "new face value as ₹1." in got and "₹5." not in got


def test_a_split_dated_after_today_is_recorded_not_happened():
    import datetime as dt
    ahead = dict(FACE, splits=[{"date": "2027-01-15", "type": "split", "ratio": "From Rs 2 to Rs 1"}])
    got = L.face_line(ahead, today=dt.date(2026, 12, 26))
    assert "A stock split is recorded for 15 Jan 2027, which has not happened yet; the figure is the one before it." in got
    assert "from before the split" not in got and "new face value" not in got


def test_one_split_past_and_one_to_come():
    import datetime as dt
    both = dict(FACE, splits=[{"date": "2026-12-10", "type": "split", "ratio": "From Rs 10 to Rs 5"},
                              {"date": "2027-02-01", "type": "split", "ratio": "From Rs 5 to Rs 1"}])
    got = L.face_line(both, today=dt.date(2026, 12, 26))
    assert "dated 10 Dec 2026, after that filing, so this figure is from before the split; the split's record gives the new face value as ₹5." in got
    assert "A stock split is recorded for 1 Feb 2027, which has not happened yet" in got and "₹1." not in got


# ------------------------------------------------------------------------------------------------ the registry, matched whole (coordinator)
@pytest.mark.parametrize("term", ["loan", "cost", "growth", "ratio", "premium", "book", "rate"])
def test_a_part_of_a_registry_name_gives_no_meaning(term):
    assert L.registry_def(term) is None


@pytest.mark.parametrize("term,name", [("combined ratio", "Combined ratio"), ("ANDA", "ANDAs filed"), ("average selling price", "Average selling price")])
def test_a_registry_name_matched_whole_by_its_name_bracket_or_trailing_word(term, name):
    got = L.registry_def(term)
    assert got and got["term"].startswith(name)


def test_several_industries_define_it_the_named_company_s_industry_wins():
    from types import SimpleNamespace as K
    kpis = [("banks", "Banks", K(name="Credit cost", definition="Bank's provisions over loans.")),
            ("finance", "Finance", K(name="Credit cost", definition="NBFC's provisions over assets."))]
    assert L.registry_def("credit cost", kpis, industry="finance") == {"term": "Credit cost", "meaning": "NBFC's provisions over assets."}
    assert L.registry_def("credit cost", kpis) == {"term": "Credit cost (for Banks)", "meaning": "Bank's provisions over loans."}


def test_company_industry_from_the_card_classification():
    import json
    reads = [("get_company_card", {"symbol": "HDFCBANK"}, json.dumps({"tool": "get_company_card", "data": {"symbol": "HDFCBANK",
             "classification": {"sector": "Private Sector Bank", "industry": "Banks"}}}))]
    assert L.company_industry(reads, ["HDFCBANK"]) == "banks"
    assert L.company_industry(reads, ["HDFCBANK", "TCS"]) is None and L.company_industry([], ["HDFCBANK"]) is None
