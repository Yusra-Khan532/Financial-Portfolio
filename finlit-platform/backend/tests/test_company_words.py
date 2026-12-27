"""What FinLit's own industry reports say of one company (ask/companywords.py): whole sentences, about that company, dated, at the member's level."""
import re

import pytest
from test_answer_about import first, who
from test_answer_compare import FIVE
from test_answer_fill import block

from finlit.ask import answerabout as A
from finlit.ask import answerdoc as D
from finlit.ask import answerfill as F
from finlit.ask import companywords as W

ALL = ("free", "paid")
SEEN = ("ITC", "DIXON", "TITAN", "MARUTI", "HDFCBANK", "RELIANCE", "TMPV", "ETERNAL", "INFY", "SBIN", "TATASTEEL", "SUNPHARMA")


@pytest.mark.parametrize("sym", SEEN)
def test_every_sentence_is_whole_dated_and_linked_and_holds_no_live_mark(sym):
    got = W.company_words(sym, ALL)
    assert got["said"]
    for w in got["said"] + ([got["does"]] if got["does"] else []):
        assert w["text"][0].isupper() or w["text"][0].isdigit()
        assert w["text"].endswith((".", "!", "?")) and "\u27e6" not in w["text"] and "<" not in w["text"]
        assert D.day(w["date"]) and w["link"].startswith("/learn/") and w["report"]


def test_paid_sections_stay_closed_to_a_free_member_and_to_no_plan():
    assert W.company_words("HDFCBANK") == {"does": None, "said": []} == W.company_words("HDFCBANK", ("free",))
    assert W.company_words("NOSUCHCO", ALL) == {"does": None, "said": []}


def test_what_a_company_does_is_said_in_words_with_no_figure_in_it():
    does = {s: (W.company_words(s, ALL)["does"] or {}).get("text", "") for s in ("DIXON", "MARUTI", "TITAN", "ITC", "HDFCBANK")}
    assert "smartphones" in does["DIXON"] and "cars" in does["MARUTI"] and "jewellery" in does["TITAN"] and "cigarettes" in does["ITC"] and "bank" in does["HDFCBANK"]
    assert not any(re.search(r"\d", t) for t in does.values())


def test_a_reason_is_only_ever_of_the_quarter_asked():
    itc = W.company_words("ITC", ALL)
    now = W.behind(itc, "2026-09-30")
    assert "excise" in now[0]["text"] and len(now) <= 2
    assert W.behind(itc, "2025-09-30") == [] == W.behind(itc, "") == W.behind(None, "2026-09-30")


def test_a_carried_sentence_has_every_figure_as_a_cell_with_the_report_as_its_source():
    d = F._Doc("DIXON")
    w = W.behind(W.company_words("DIXON", ALL), "2026-09-30")[0]
    line = W.carried(d, w, "b.")
    assert not D.typed_figure(line) and D.said(line, d.cells) == w["text"]
    assert {c["period"] for c in d.cells.values()} == {"Jul\u2013Sep 2026"} and {c["source"] for c in d.cells.values()} == {d.sources[0]["id"]}


def test_the_results_carry_the_reason_the_report_holds():
    doc = F.results("ITC", "ITC", FIVE["ITC"], words=W.company_words("ITC", ALL))
    assert D.validate(doc) == [] and "excise" in block(doc, "quote")["items"][0]["text"]
    assert "FinLit's report on" in block(doc, "quote")["items"][0]["speaker"]
    assert "what lies behind it is below" in D.to_text(doc)
    assert block(F.results("ITC", "ITC", FIVE["ITC"], words=W.company_words("ITC")), "quote") is None


@pytest.mark.parametrize("make", [A.overview, A.change])
@pytest.mark.parametrize("sym", ("ITC", "DIXON", "TITAN", "MARUTI", "HDFCBANK", "RELIANCE", "TMPV", "ETERNAL", "IDEA", "BAJFINANCE"))
def test_an_answer_with_the_reports_words_is_sound(sym, make):
    doc = make(who(sym, words=W.company_words(sym, ALL)))
    assert D.validate(doc) == []
    told = D.to_text(doc)
    assert "it keeps" not in first(doc).lower() and not re.search(r"\b\d{2,}\.\d times the FY", told) and "+800" not in told


def test_the_overview_opens_with_what_it_does_and_closes_line_one_with_the_quarter_and_its_largest_part():
    doc = A.overview(who("DIXON", words=W.company_words("DIXON", ALL)))
    assert first(doc).startswith("Dixon makes smartphones") and first(doc).endswith("fell 48.7% on a year earlier: lower other income took away \u20b9427 crore.")
    assert "hold the largest part" not in D.to_text(doc)
    risks = " ".join(D.said(p, doc["cells"]) for p in block(doc, "twosides")["right"]["points"])
    assert "Dixon's operating margin was 2.7%" in risks and "other income" not in risks


def test_a_change_shows_every_year_and_tells_a_borrowing_many_times_over_as_amounts():
    doc = A.change(who("TITAN", words=W.company_words("TITAN", ALL)))
    assert [r["cells"]["year"]["text"] for r in block(doc, "table")["rows"]] == ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]
    assert "\u20b9164 crore to \u20b911,378 crore" in first(doc)


@pytest.mark.parametrize("make", [A.overview, A.change])
def test_a_merger_inside_the_years_is_said_and_no_rise_across_it_is_called_growth(make):
    doc = make(who("HDFCBANK", words=W.company_words("HDFCBANK", ALL)))
    told = D.to_text(doc)
    assert "HDFC Ltd merged into the bank in July 2023" in told and "5.4 times" not in told and "+138.8%" not in told and "grew every year" not in told
    assert any("merger" in s["name"] for s in block(doc, "sources")["items"])


def test_a_low_first_year_is_said_only_when_sales_had_fallen_and_have_risen_since():
    assert "FY21 was itself a low year" in D.to_text(A.change(who("MARUTI"))) and "low year" not in D.to_text(A.change(who("TITAN")))
