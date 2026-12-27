"""Rules every answer document keeps, whichever company it is about: read off the documents, not off one sentence."""
import copy
import datetime as dt
import re

import pytest
from test_answer_about import NAMES as ABOUT
from test_answer_about import TODAY, who
from test_answer_compare import NAMES as SIDES
from test_answer_compare import compare
from test_answer_fill import FIVE, block

from finlit.ask import answerabout as A
from finlit.ask import answeradvice as V
from finlit.ask import answerdoc as D
from finlit.ask import answerfill as F
from finlit.ask import answerseries as S
from finlit.ask import companywords as W

ALL = ("free", "paid")


def told(sym):
    return {**who(sym), "words": W.company_words(sym, ALL)}


@pytest.mark.parametrize("sym", ABOUT)
def test_a_gain_is_said_not_to_come_again_only_where_a_report_names_one(sym):
    w = told(sym)
    said = D.to_text(V.advice(w, "Should I buy it now?"))
    named = bool(A._Base(w).s.x.gain("now"))
    assert named or "need not come again" not in said


@pytest.mark.parametrize("sym", [s for s in SIDES])
def test_a_loss_is_never_called_the_lowest(sym):
    d = F.results(sym, SIDES[sym][0], FIVE[sym], lender=SIDES[sym][1])
    for line in D.to_text(d).split("\n"):
        assert not (re.search(r"\bloss\b", line) and re.search(r"\bthe (?:lowest|highest) in \w+ quarters", line)), line


def test_borrowings_that_leapt_carry_the_same_caution_in_every_answer():
    leapt = [w for w in map(told, ABOUT) if A._Years(w).unsure()]
    assert "TITAN" in [w["symbol"] for w in leapt]
    for doc in [make(w) for w in leapt for make in (A.overview, A.change, lambda w: V.advice(w, "Should I buy it now?"))]:
        said = D.to_text(doc)
        assert "whether what is counted changed" in said and "Borrowings grew faster" not in said


@pytest.mark.parametrize("syms", [("MARUTI", "TMPV"), ("RELIANCE", "ITC", "IDEA"), ("HDFCBANK", "BAJFINANCE"), ("HDFCBANK", "ITC")])
def test_every_company_compared_has_its_reason_or_is_named_without_one(syms):
    from finlit.ask import answercompare as C
    from test_answer_compare import who as side
    doc = C.compare([{**side(s), "words": W.company_words(s, ALL)} for s in syms])
    assert D.validate(doc) == []
    under = next(b for b in doc["blocks"] if b.get("title") == "What lies behind the quarter")
    said = D.said(" ".join(f"{i['claim']} {i.get('meaning', '')}" for i in under["items"]), doc["cells"])
    for s in syms:
        assert SIDES[s][0].split()[0] in said


def test_a_company_that_owes_more_than_it_owns_has_no_ratio_and_the_reason_is_told():
    from finlit.ask import answercompare as C
    from test_answer_compare import table
    from test_answer_compare import who as side
    row = table(C.compare([side("RELIANCE"), side("ITC"), side("IDEA", fin={**FIVE["IDEA"], "yearly": {"bs": {"rows": {"total_equity": [-35758.0]}}}})]))["Debt against equity"]
    assert "below zero" in row["c"] and "the owners' money is below zero" in row["means"]


@pytest.mark.parametrize("sym", list(SIDES))
def test_a_results_chart_names_only_bars_that_carry_a_figure(sym):
    fin = copy.deepcopy(FIVE[sym])
    for cutoff in (None, 3):
        if cutoff:
            q = fin["quarterly"]["pl"]
            q["periods"], q["periodEnds"], q["rows"] = q["periods"][-cutoff:], q["periodEnds"][-cutoff:], {k: v[-cutoff:] for k, v in q["rows"].items()}
        doc = F.results(sym, SIDES[sym][0], fin, lender=SIDES[sym][1])
        ch = next((b for b in doc["blocks"] if b["kind"] == "chart"), None)
        if ch:
            marked = {ch["series"][0]["values"][i] for i in ch["marks"]}
            assert all(doc["cells"][c]["value"] in marked for c in D.refs(ch["title"])), ch["title"]


@pytest.mark.parametrize("sym", ABOUT)
def test_what_happened_lately_names_its_company_in_line_one_and_lists_the_filing_it_quotes(sym):
    doc = A.lately(told(sym), TODAY)
    first = doc["blocks"][0]
    assert who(sym)["name"].split()[0] in D.said(first["text"], doc["cells"])
    if "\u201c" in first["text"]:
        listed = {s["id"]: s for s in block(doc, "sources")["items"]}
        assert any("filed with the exchange" in listed[i]["name"] for i in first["sources"])


@pytest.mark.parametrize("sym", ABOUT)
def test_an_overview_has_a_picture_whose_title_is_a_finding(sym):
    doc = A.overview(told(sym))
    ch = block(doc, "chart")
    assert D.validate(doc) == [] and (re.search(r"\b(?:rose|fell|went|ended|highest|lowest|against)\b", ch["title"]) or "sold or separated" in ch.get("note", ""))


@pytest.mark.parametrize("sym", ABOUT)
def test_one_box_has_bold_openings_on_all_of_its_points_or_on_none(sym):
    for doc in (A.overview(told(sym)), A.change(told(sym))):
        b = block(D.with_sources(doc), "twosides")
        if b is None:                                      # a company with nothing on either side has no box
            continue
        short = [D._opens(D.said(p, doc["cells"])) for side in ("left", "right") for p in b[side]["points"]]
        assert b["claims"] is all(short)


@pytest.mark.parametrize("now, was, says", [(-752.0, -1119.0, "\u20b9367 crore less went out"), (-1119.0, -752.0, "\u20b9367 crore more went out"),
                                           (500.0, -752.0, "cash was left, after a year when more went out"), (-500.0, 752.0, "more went out than came in, after a year with cash left")])
def test_cash_below_zero_is_told_in_words(now, was, says):
    w = who("ETERNAL")
    w["fin"] = copy.deepcopy(w["fin"])
    y = A._Years(w)
    rows, i, j = y.x.q["rows"]["free_cash_flow"], y.x.q["i"], y.x.q["j"]
    rows[i], rows[j] = now, was
    got = A._cash(y)["text"]
    assert D.said(got.replace("{y.", "{"), y.own.cells) == says


def test_a_reading_a_year_ago_is_inside_the_year_it_is_compared_over():
    s = S._Series({"key": "usdinr"}, dt.date(2026, 12, 27))
    day = dt.date(2025, 12, 24)
    rows = [{"date": str(day + dt.timedelta(days=n)), "value": 91.89 + n / 100} for n in range(366)]
    s.src = s.doc.source("made up", link="/macro")
    pts = [(day + dt.timedelta(days=n), r["value"]) for n, r in enumerate(rows)]
    doc = S._daily(s, pts, "inr", "x", "On {day} {{now}}, {was}.", "s", "c", "A US dollar", [("a.", "b."), ("c.", "d.")], ("q",), costs="a dollar costs")
    assert doc["cells"]["lo"]["value"] == 91.89 <= doc["cells"]["year"]["value"]


def test_a_valuation_shows_its_peers_as_bars_with_its_own_and_the_middle_marked():
    from finlit.ask import answervalue as P
    from test_answer_value import who as made_up
    doc = P.value(made_up())
    ch = block(doc, "chart")
    assert D.validate(doc) == [] and ch["form"] == "bar" and {ch["x"][i] for i in ch["marks"]} == {"Alpha Paints", "Middle of the peers"}
    assert ch["series"][0]["values"] == sorted(ch["series"][0]["values"], reverse=True)


def test_a_sector_opens_with_its_companies_and_two_sentences():
    from finlit.ask import answersector as X
    doc = X.sector("Explain the defence sector in India", ALL)
    kinds = [b["kind"] for b in doc["blocks"]]
    what = block(doc, "definition")
    assert kinds.index("table") < kinds.index("definition") and len(W._split(what["text"])) <= 2 and what["detail"] in D.to_text(doc)


@pytest.mark.parametrize("syms", [("MARUTI", "TMPV"), ("RELIANCE", "ITC", "IDEA")])
def test_every_row_can_carry_its_period_when_it_stands_alone_under_a_heading(syms):
    for r in block(compare(*syms), "table")["rows"]:
        if ", " in r["group"]:
            assert r["when"] == r["group"].split(", ", 1)[1]


@pytest.mark.parametrize("sym", ABOUT)
def test_debt_that_rounds_to_nought_is_told_in_words(sym):
    w = told(sym)
    for doc in (A.overview(w), V.advice(w, "Should I buy it now?")):
        assert D.validate(doc) == [] and not re.search(r"(?<![\d.])0\.0 times", D.to_text(doc))


# ------------------------------------------------------------------------------------------------ the second round of 27 Dec 2026: sums and series
async def _series_doc(q, **changed):
    import test_answer_series as T
    ask = T.A.asked(T.BANK.get(q, q))
    got = {**T.ANSWERS, **changed}
    return T.A.document(ask, {n: got.get(path) for n, path, _ in T.A.reads(ask, T.TODAY)}, T.TODAY)


def _chart(doc):
    return next(b for b in doc["blocks"] if b["kind"] == "chart")


@pytest.mark.parametrize("q", ["CBK-01", "ECO-07", "ECO-01", "ECO-05", "CUR-07", "CUR-01", "CMD-08", "MKT-02"])
async def test_a_series_picture_ends_at_the_figure_line_one_gives(q):
    doc = await _series_doc(q)
    assert _chart(doc)["series"][0]["values"][-1] == pytest.approx(doc["cells"]["now"]["value"], abs=0.005)


async def test_the_repo_rate_is_drawn_from_its_changes_and_flat_between_them():
    doc = await _series_doc("CBK-01")
    c = _chart(doc)
    at = dict(zip(c["x"], c["series"][0]["values"], strict=True))
    assert (at["Sep 2026"], at["Oct 2026"], at["Nov 2026"], at["Dec 2026"]) == (5.25, 5.5, 5.5, 6.0) and at["Dec 2025"] == at["Aug 2026"] == 5.25


async def test_the_indices_picture_and_table_count_from_the_same_day():
    doc = await _series_doc("MKT-01")
    for n, line in enumerate(_chart(doc)["series"]):
        assert line["values"][0] == 100 and line["values"][-1] - 100 == pytest.approx(doc["cells"][f"yr{n}"]["value"], abs=0.01)


async def test_a_latest_reading_that_is_the_highest_has_no_second_row():
    doc = await _series_doc("CUR-01")
    names = [r["cells"]["c0"]["text"] for b in doc["blocks"] if b["kind"] == "table" for r in b["rows"]]
    assert "Highest in a year" not in names and "Lowest in a year" in names
    assert D.said(_chart(doc)["title"], doc["cells"]).startswith("The rupee weakened from \u20b989.33 to \u20b994.50 a dollar")


@pytest.mark.parametrize("q,title", [("What is the EMI on a \u20b950 lakh loan at 8.5% for 20 years?", "From year 13, more of each payment repays the loan than pays interest"),
                                     ("What is the EMI on a \u20b95 lakh loan at 9% for 5 years?", "More of each payment repays the loan than pays interest from the start")])
def test_the_loan_s_picture_names_the_year_in_which_more_is_repaid(q, title):
    from finlit.ask import answercalc
    doc = answercalc.document(q)
    c = _chart(doc)
    assert D.validate(doc) == [] and D.said(c["title"], doc["cells"]) == title
    turn = next(n for n, (a, b) in enumerate(zip(*(s["values"] for s in c["series"]), strict=True), 1) if b > a)
    assert doc["cells"].get("turn", {"value": 1})["value"] == turn


def test_no_answer_says_nought():
    from pathlib import Path
    ask = Path(D.__file__).parent
    assert not [p.name for p in ask.glob("answer*.py") if re.search(r"\bnought\b", re.sub(r'"""Debt that rounds.*', "", p.read_text()))]


@pytest.mark.parametrize("q", ["How do commodity futures on MCX work, and what are the margins?", "How do aluminium prices on the LME feed through to Hindalco's margins?"])
def test_a_market_question_never_gets_the_named_company_s_margin(q):
    from finlit.ask import answerplan
    assert answerplan.plan(q, ["company"], named=1) is None
    assert answerplan.plan("How has Hindalco's operating margin moved?", ["company"], named=1)["type"] == "measure"


class _Listed:
    async def json(self, path, params=None, **k):
        if path.endswith("search-index"):
            return {"rows": [["HINDUNILVR", "Hindustan Unilever Limited", None, True], ["ITC", "ITC Limited", None, True]]}
        raise RuntimeError(path)                           # nothing of the company's own is read for a made-up sum


@pytest.mark.parametrize("q,name,worth", [("Build a simple DCF for Hindustan Unilever with stated assumptions.", "Hindustan Unilever", 750), ("What is the sum-of-the-parts value of a conglomerate like ITC?", "ITC", 140)])
async def test_a_value_asked_for_a_company_gets_the_sum_on_made_up_figures_and_no_value_for_it(q, name, worth):
    from finlit.ask import answersend
    answersend.companies._cache.update(at=0.0, names=[], symbols=set())
    doc = await answersend.build(_Listed(), q)
    answersend.companies._cache.update(at=0.0, names=[], symbols=set())
    text = D.to_text(doc)
    assert D.validate(doc) == [] and doc["type"] == "howto" and doc["cells"]["v"]["value"] == worth and {c["period"] for c in doc["cells"].values()} == {"a made-up example"}
    assert "made-up example" in text.split("\n")[0] and name not in text.split("\n")[0]
    assert f"They are not {name}'s" in text and f"FinLit doesn't give a value of its own for {name}." in text


def test_the_made_up_dcf_adds_up_year_by_year():
    from finlit.ask import answercalc
    years = [30 * 1.12 ** t / 1.12 ** t for t in range(1, 11)]
    assert round(sum(years) + 30 * 1.12 ** 10 * 1.05 / 0.07 / 1.12 ** 10) == 750 == round(answercalc.dcf_value(30, 12, 12, 5))
    assert not answercalc.valued("What is a DCF?") and not answercalc.valued("Do a reverse DCF for ITC") and not answercalc.valued("Build a DCF for ITC with 12% growth")
