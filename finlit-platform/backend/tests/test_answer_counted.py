"""Figures that count something they did not count before: a company's quarters before it split (ask/answersplit.py) and sales that hold a duty from
some day on (companywords.counted). No answer sets the two sides against each other: not in line one, a table, a chart, its title or its follow-ups
(the coordinator, 27 Dec 2026)."""
import copy
import json
from pathlib import Path

import pytest

from finlit.ask import answerabout, answeradvice, answercompare, answerdoc as D, answerfill, answermeasure, companywords as W

FIXTURES = Path(__file__).parent / "fixtures" / "answer_doc"
FIVE = json.loads((FIXTURES / "quarterly.json").read_text())
RATIOS = json.loads((FIXTURES / "ratios.json").read_text())
ALL = ("free", "paid")
SINCE = ("2026-02-01", "1 Feb 2026")


def part(doc, kind):
    return next((b for b in doc["blocks"] if b["kind"] == kind), None)


def told(doc):
    assert doc is not None and D.validate(doc) == [], doc and D.validate(doc)
    return D.to_text(doc)


def who(sym, name, industry, words=None, **k):
    return {"symbol": sym, "name": name, "lender": False, "fin": FIVE[sym], "ratios": RATIOS[sym], "industry": industry, "words": words, **k}


# ------------------------------------------------------------------------------------------------ the quarters before a split
def test_the_figures_need_not_name_their_company_for_the_split_to_be_seen():
    assert "symbol" not in FIVE["TMPV"]["meta"]
    q = answerfill.quarter_of(FIVE["TMPV"], None, "TMPV")
    assert q["ends"][0] == "2025-09-30" and len(q["ends"]) == 5 and all(len(v) == 5 for v in q["rows"].values() if isinstance(v, list))
    assert len(answerfill.quarter_of(FIVE["MARUTI"], None, "MARUTI")["ends"]) == len(FIVE["MARUTI"]["quarterly"]["pl"]["periodEnds"]) >= 8


def test_no_chart_draws_a_quarter_from_before_the_split():
    doc = answerfill.results("TMPV", "Tata Motors Passenger Vehicles", FIVE["TMPV"], words=W.company_words("TMPV", ALL))
    chart = part(doc, "chart")
    assert chart["x"] == ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
    text = told(doc)
    assert not any(v in text for v in ("Dec 2024", "Mar 2025", "Jun 2025", "13,081", "16,818", "10,224"))


@pytest.mark.parametrize("order", [1, -1])
def test_a_comparison_draws_both_from_the_split_on_and_says_so(order):
    sides = [who("MARUTI", "Maruti Suzuki", "Automobiles"), who("TMPV", "Tata Motors Passenger Vehicles", "Automobiles", short="Tata Motors PV")][::order]
    doc = answercompare.compare(sides)
    chart = part(doc, "chart")
    assert chart["x"][0] == "Sep 2025" and [len(s["values"]) for s in chart["series"]] == [5, 5] and "Dec 2024" not in told(doc)
    maruti = next(s for s in chart["series"] if s["name"] == "Maruti Suzuki")
    rows = FIVE["MARUTI"]["quarterly"]["pl"]["rows"]
    assert maruti["values"] == [round(100 * a / b, 1) for a, b in zip(rows["operating_profit"][-5:], rows["revenue"][-5:])]          # its own last five, not its first
    assert "The lines begin at Sep 2025, Tata Motors PV's first quarter without the business that was separated from it." in chart["note"]


def test_the_gain_of_the_year_ago_quarter_is_named_for_what_it_was():
    doc = answerfill.results("TMPV", "Tata Motors Passenger Vehicles", FIVE["TMPV"], words=W.company_words("TMPV", ALL))
    line = D.said(part(doc, "verdict")["text"], doc["cells"])
    assert line.endswith("a year earlier, which held a one-off gain of \u20b982,616 crore from separating its trucks business.")
    means = {r["cells"]["name"]["text"]: r["cells"]["means"]["text"] for r in part(doc, "table")["rows"]}
    assert means["Net loss without discontinued operations"] == "What the businesses that stay lost."


# ------------------------------------------------------------------------------------------------ a duty inside the sales
def test_the_day_is_read_only_where_both_halves_are_told():
    inside, since = "Its revenue includes the fuel cess.", "Fuel sales fell after the cess of 5 Mar 2026."
    assert W.told_since([inside, since]) == ("2026-03-05", "5 Mar 2026")
    assert W.told_since([inside]) == W.told_since([since]) == W.told_since([]) == ("", "")
    assert W.told_since([inside, since, "The excise began on 1 Feb 2026."]) == ("", "")          # two days: not guessed
    assert W.told_since(["Its revenue excludes the cess.", since]) == ("", "")


def test_the_reports_tell_it_of_the_cigarette_makers_and_of_nobody_else_here():
    assert W.counted("ITC") == W.counted("GODFRYPHLP") == SINCE
    assert all(W.counted(s) == ("", "") for s in ("", "RELIANCE", "HINDUNILVR", "VSTIND", "MARUTI", "DIXON", "HDFCBANK", "INDUSINDBK"))


@pytest.mark.parametrize("levels", [ALL, ("free",)])
def test_a_quarter_s_answer_says_it_on_every_plan_and_draws_no_lesson_from_the_margin(levels):
    doc = answerfill.results("ITC", "ITC", FIVE["ITC"], words=W.company_words("ITC", levels))
    text = told(doc)
    means = {r["cells"]["name"]["text"]: r["cells"]["means"]["text"] for r in part(doc, "table")["rows"]}
    assert "from 1 Feb 2026" in means["Revenue"] and means["Operating margin"].startswith("Not like for like: sales count a duty from 1 Feb 2026")
    assert "margin recovers" not in text and "Net revenue, after the duty" in part(doc, "watch")["items"][0]["measure"]
    assert "sales, up 43.9%, count a duty from 1 Feb 2026" in D.said(part(doc, "twosides")["right"]["points"][0], doc["cells"])


def any_company(monkeypatch, sym):
    """The rule for a company no code names: its reports are made to say that a duty is inside its sales."""
    real = W.counted
    monkeypatch.setattr(W, "counted", lambda s: SINCE if s == sym else real(s))


def test_a_comparison_never_calls_such_a_margin_the_one_that_moved_most(monkeypatch):
    def made():
        fell = copy.deepcopy(FIVE["MARUTI"])
        rows = fell["quarterly"]["pl"]["rows"]
        rows["operating_profit"] = [*rows["operating_profit"][:-2], *(v * 0.3 for v in rows["operating_profit"][-2:])]
        return answercompare.compare([{**who("MARUTI", "Maruti Suzuki", "Automobiles"), "fin": fell}, who("RELIANCE", "Reliance Industries", "Automobiles")])
    before = made()
    assert "the most" in part(before, "chart")["title"] and "keeps more of each rupee" in told(before) and any("margin fall" in i["text"] for i in part(before, "followups")["items"])
    any_company(monkeypatch, "MARUTI")
    doc = made()
    text, chart = told(doc), part(doc, "chart")
    assert "the most" not in chart["title"] and chart["note"].endswith("Maruti Suzuki's sales count a duty from 1 Feb 2026, so its margin is lower on paper and not like for like.")
    assert "keeps more of each rupee" not in text and "on operating margin" not in text and not any("margin fall" in i["text"] for i in part(doc, "followups")["items"])
    margin = [r for r in part(doc, "table")["rows"] if "argin" in r["cells"]["name"]["text"]]
    assert margin and all(r["good"] == "none" and not r.get("best") for r in margin)


def test_the_margin_the_years_and_the_advice_answers_keep_to_it(monkeypatch):
    about = json.loads((FIXTURES / "about.json").read_text())
    titan = {"symbol": "DIXON", "name": "Dixon Technologies", "lender": False, **about["DIXON"], "words": W.company_words("DIXON", ALL)}
    any_company(monkeypatch, "DIXON")
    doc = answermeasure.measure([titan], "Why has its profit margin been so low?")
    line = D.said(part(doc, "verdict")["text"], doc["cells"])
    assert "not like for like: its sales count a duty from 1 Feb 2026" in line and "went down" not in told(doc)
    years = answerabout.change(titan)
    assert "operating margin fell" not in told(years) and "well under its best year" not in told(years)
    assert "margin fell" not in told(answeradvice.advice(titan, "Should I buy it now?"))


# ------------------------------------------------------------------------------------------------ said as strongly as it is held
def test_what_a_company_said_of_itself_is_never_told_as_a_fact():
    about = json.loads((FIXTURES / "about.json").read_text())
    ril = {"symbol": "RELIANCE", "name": "Reliance Industries", "lender": False, **about["RELIANCE"], "words": W.company_words("RELIANCE", ALL)}
    for doc in (answerabout.lately(ril, "2026-12-27"), answerabout.lately({**ril, "filings": None}, "2026-12-27"), answerfill.results("RELIANCE", "Reliance Industries", FIVE["RELIANCE"], words=ril["words"])):
        lines = [s for s in D.said(part(doc, "verdict")["text"], doc["cells"]).split(". ") if "oil-to-chemicals" in s]
        assert all("said its oil-to-chemicals" in s for s in lines), lines


def test_dixon_s_margin_in_one_sentence():
    about = json.loads((FIXTURES / "about.json").read_text())
    doc = answermeasure.measure([{"symbol": "DIXON", "name": "Dixon Technologies", "lender": False, **about["DIXON"], "words": W.company_words("DIXON", ALL)}], "Why has its profit margin been so low?")
    told(doc)
    assert D.said(part(doc, "verdict")["text"], doc["cells"]) == (
        "Dixon's operating margin was 2.7% in the Sep 2026 quarter, against 3.8% a year earlier, after its phone incentive ended; margins are thin in this work: it makes smartphones, "
        "televisions, lighting and appliances for other brands, which leaves a few paise in the rupee.")


def test_sales_after_the_duty_stand_in_their_own_row_and_the_watch_line_gives_them():
    doc = answerfill.results("ITC", "ITC", FIVE["ITC"], words=W.company_words("ITC", ALL))
    text = told(doc)
    assert "| Net revenue, after the duty | \u20b920,454 crore | not given | +5.1% |" in text
    assert [r["cells"]["name"]["text"] for r in part(doc, "table")["rows"]][:2] == ["Revenue", "Net revenue, after the duty"]
    assert D.said(part(doc, "watch")["items"][0]["why"], doc["cells"]) == "It was \u20b920,454 crore this quarter, up 5.1% on a year earlier."
    names = {s["id"]: s["name"] for s in part(doc, "sources")["items"]}
    assert names[doc["cells"]["net.now"]["source"]].startswith("FinLit Learn: Fast Moving Consumer Goods")
    assert "30.4%" not in text                             # a year's margin from before the duty is not set beside this quarter's
    free = answerfill.results("ITC", "ITC", FIVE["ITC"], words=W.company_words("ITC", ("free",)))
    assert "20,454" not in told(free) and not part(free, "watch")["items"][0].get("why")          # told in a paid section
    earlier = answerfill.results("ITC", "ITC", FIVE["ITC"], question="ITC results for the June 2026 quarter", words=W.company_words("ITC", ALL))
    assert "20,454" not in told(earlier)


def test_a_change_given_only_roughly_is_not_shown_as_a_figure():
    size, change, _ = W.net_revenue(W.company_words("GODFRYPHLP", ALL), "2026-09-30")
    assert (size, change) == (1342.0, None) and W.net_revenue(W.company_words("ITC", ALL), "2026-06-30") is None and W.net_revenue(None, "2026-09-30") is None
