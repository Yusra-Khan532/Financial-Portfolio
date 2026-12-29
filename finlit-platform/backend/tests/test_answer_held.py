"""One company, one held figure and what stands behind it (ask/answerheld.py), on figures made up for the test."""
import asyncio
import json
from pathlib import Path

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answerheld as H
from finlit.ask import answerplan as P
from finlit.ask import answersend as S

ENDS, NAMES = ["2024-03-31", "2025-03-31", "2026-03-31"], ["FY24", "FY25", "FY26"]


def fin(pl=None, bs=None, cf=None):
    part = lambda rows: {"periodEnds": ENDS, "periods": NAMES, "rows": rows}          # noqa: E731
    return {"meta": {"statement": "consolidated"}, "yearly": {
        "pl": part({"revenue": [1000.0, 1200.0, 1460.0], "operating_profit": [180.0, 220.0, 260.0], "net_profit": [100.0, 126.0, 146.0], **(pl or {})}),
        "bs": part({"total_equity": [500.0, 600.0, 730.0], "total_assets": [1000.0, 1200.0, 1825.0], "receivables": [100.0, 120.0, 200.0], "cash": [50.0, 60.0, 70.0],
                    "investments": [100.0, 140.0, 230.0], "borrowings": [90.0, 80.0, 400.0], **(bs or {})}),
        "cf": part({"operating": [110.0, 130.0, 150.0], "dividends_paid": [-20.0, -25.0, -30.0], "free_cash_flow": [80.0, 90.0, 130.0], **(cf or {})})}}


def who(lender=False, ratios=True, roe=None, **parts):
    latest = {"roe": {"value": 21.3, "period": "TTM"}, "cash_conversion_cycle": {"value": 84.0, "period": "TTM"}}
    return {"symbol": "CEDAR", "name": "Cedar", "fin": fin(**parts), "ratios": {"meta": {"statement": "consolidated"}, "latest": latest,
            "history": {"periods": ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"], "rows": {"roce": [30.0, None, 25.0, 20.0, 24.0, 26.0], "roe": roe or [15.0, 16.0, 17.0, 20.0, 21.0, 20.0]}}} if ratios else None, "lender": lender, "words": None}


def first(doc):
    return D.said(doc["blocks"][0]["text"], doc["cells"])


@pytest.mark.parametrize("question, kind", [
    ("What is Infosys's business model, and how does it make money?", "model"), ("How does Titan make its money?", "model"),
    ("What is Bajaj Finance's ROE, and what drives it?", "roe"), ("Why is Nestle's return on equity so high?", "roe"),
    ("How long does Pidilite take to collect cash from customers (working-capital days)?", "days"), ("What are Dixon's debtor days?", "days"),
    ("How much cash and investments does Infosys hold?", "cash"), ("How much cash does Infosys have?", "cash"),
    ("Does the company turn its profit into cash? Compare free cash flow with net profit.", "turned"), ("What is the company's ROCE trend over 10 years?", "returns"),
    ("What is TCS's ROE?", None), ("How much money did Infosys make last year?", None), ("How much cash did Titan generate?", None), ("What is Titan's free cash flow?", None),
    ("How did Dixon earn its money this quarter?", None), ("What went well in Infosys's latest results?", None)])
def test_what_is_asked(question, kind):
    assert H.asked(question) == kind


def test_roe_is_told_in_the_three_parts_that_make_it():
    doc = H.roe(who())
    text = D.to_text(D.with_sources(doc))
    assert D.validate(doc) == [], D.validate(doc)
    assert first(doc) == ("Cedar's return on equity (ROE) was 20.0% in FY26, down from 21.0% the year before. It kept 10.0% of its sales as profit, and had assets 2.5 times "
                          "its shareholders' money. Over the last 12 months it was 21.3%.")
    assert "| FY26 | 20.0% | 10.0% | 80.0% | 2.5 times |" in text and "consolidated" in text
    v = {k: doc["cells"][f"{k}.y2"]["value"] for k in ("roe", "kept", "turn", "lev")}
    assert v["kept"] * v["turn"] * v["lev"] / 100 == pytest.approx(v["roe"], abs=0.2)


def test_a_one_off_in_either_year_is_told_beside_its_roe():
    gain = H.roe(who(pl={"exceptional_items": [0.0, 0.0, 40.0]}))
    assert D.validate(gain) == []
    assert "FY26's profit held a one-off gain of \u20b940 crore before tax." in first(gain) and "FY26: not a usual year." in D.to_text(gain)
    assert "one-off" not in D.to_text(H.roe(who(pl={"exceptional_items": [0.0, 0.0, 10.0]})))          # too small to matter


def live(sym, name, **more):
    held = json.loads((Path(__file__).parent / "fixtures/answer_doc/held.json").read_text(encoding="utf-8"))[sym]
    return {"symbol": sym, "name": name, "lender": False, "words": None, **held, **more}


@pytest.mark.parametrize("sym, name, starts, sold", [
    ("HINDUNILVR", "Hindustan Unilever", "Hindustan Unilever's return on equity (ROE) was 21.8% in FY26, up from 21.6% the year before.", "In FY26 it added \u20b94,407 crore."),
    ("ITC", "ITC", "ITC's return on equity (ROE) was 28.5% in FY26, up from 28.2% the year before.", "In FY25 it added \u20b915,016 crore."),
    ("DMART", "Avenue Supermarts", "Avenue Supermarts' return on equity (ROE) was 12.1% in FY26, down from 12.6% the year before.", "")])
def test_roe_is_the_company_page_s_own_in_every_year(sym, name, starts, sold):
    w = live(sym, name)
    doc = H.roe(w)
    text = D.to_text(doc)
    page = dict(zip(w["ratios"]["history"]["periods"], w["ratios"]["history"]["rows"]["roe"], strict=True))
    mine = {c["period"]: c["value"] for k, c in doc["cells"].items() if k.startswith("roe.y")}
    assert D.validate(doc) == [] and first(doc).startswith(starts) and len(mine) == 6
    assert all(abs(v - page[p]) <= 0.1 for p, v in mine.items())
    assert (sold in text and "Profit here leaves out a business since sold or separated" in text) if sold else "since sold" not in text


def test_a_year_that_differs_from_the_company_page_is_blank_and_the_newest_one_ends_it():
    w = live("ITC", "ITC")
    roe = w["ratios"]["history"]["rows"]["roe"]
    w["ratios"]["history"]["rows"]["roe"] = [*roe[:-3], roe[-3] + 3, *roe[-2:]]
    doc = H.roe(w)
    assert D.validate(doc) == [] and "| FY24 | differs from the company page |" in D.to_text(doc) and "roe.y3" not in doc["cells"]
    w["ratios"]["history"]["rows"]["roe"] = [*roe[:-1], roe[-1] + 3]
    assert H.roe(w) is None and H.roe({**w, "ratios": None}) is None


def test_the_last_twelve_months_are_told_only_where_they_differ():
    assert "last 12 months" not in D.to_text(H.roe(live("HINDUNILVR", "Hindustan Unilever"))) and "Over the last 12 months it was 26.4%." in first(H.roe(live("ITC", "ITC")))


@pytest.mark.parametrize("cycle, says", [
    (-97.0, "Cedar's suppliers are paid about 97 days after customers have paid, so it runs on its suppliers' money. Its customers owed it 50 days"),
    (0.0, "Cedar's suppliers are paid at about the time its customers pay, so its cash cycle comes to 0 days. Its customers owed it 50 days"),
    (204.0, "Counting the stock it holds and the time it takes to pay suppliers, Cedar's cash is tied up for 204 days. Its customers owed it 50 days"),
    (None, "FinLit doesn't hold Cedar's whole cash cycle. Its customers owed it 50 days")])
def test_a_question_on_the_cycle_gets_the_cycle_first(cycle, says):
    w = who()
    w["ratios"]["latest"]["cash_conversion_cycle"] = {"value": cycle, "period": "TTM"}
    doc = H.days(w, "What is Cedar's cash conversion cycle?")
    assert D.validate(doc) == [] and first(doc).startswith(says) and "roughly" in D.to_text(doc)
    assert first(H.days(w, "How long does Cedar take to collect cash from customers (working-capital days)?")).startswith("Cedar's customers owed it 50 days")


def test_a_missing_year_ends_the_run():
    assert "years FY25 to FY26" not in D.to_text(H.cash(who())) and H.cash(who(bs={"cash": [50.0, None, 70.0]})) is None
    w = live("DMART", "Avenue Supermarts")
    w["fin"]["yearly"]["cf"]["rows"]["free_cash_flow"][-4] = None
    assert "Over the three years from FY24 to FY26" in first(H.turned(w))


def test_profit_beside_cash_leaves_out_the_business_that_was_sold():
    doc = H.turned(live("HINDUNILVR", "Hindustan Unilever"))
    assert D.validate(doc) == [] and first(doc).startswith("More cash than profit came in.") and "leaves out a business since sold or separated (FY26)" in D.to_text(doc)


def test_the_business_model_never_leaves_a_bent_profit_unnamed():
    paid = ("free", "paid")
    doc = H.model(live("HINDUNILVR", "Hindustan Unilever", words=H.W.company_words("HINDUNILVR", paid)), paid)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "left as net profit" not in first(doc) and "FY26's net profit held a gain of \u20b94,407 crore from a business it has since sold or separated." in text and "| Share of sales |" in text


def test_a_year_of_loss_or_without_a_balance_sheet_has_no_roe():
    assert H.roe(who(pl={"net_profit": [100.0, 126.0, -5.0]})) is None
    assert H.roe(who(bs={"total_equity": [500.0, 600.0, None]})) is None
    assert H.roe({**who(), "fin": None}) is None


def test_the_days_customers_take_to_pay_and_the_whole_cycle_are_two_figures():
    doc = H.days(who())
    assert D.validate(doc) == [], D.validate(doc)
    assert first(doc) == ("Cedar's customers owed it 50 days of sales at the end of FY26, up from 36 days a year earlier. Counting the stock it holds and the time it takes to pay "
                          "suppliers, its cash is tied up for 84 days.")
    alone = H.days(who(ratios=False))
    assert D.validate(alone) == [] and "tied up" not in D.to_text(alone)
    same = H.days(who(bs={"receivables": [100.0, 164.4, 200.0]}))
    assert "50 days of sales at the end of FY26, the same as a year earlier." in first(same)
    assert H.days(who(lender="bank")) is None


def test_cash_and_investments_add_up_and_stand_beside_the_borrowings():
    doc = H.cash(who())
    text = D.to_text(doc)
    assert D.validate(doc) == [], D.validate(doc)
    assert first(doc) == ("Cedar held \u20b9300 crore of cash and investments at the end of FY26: \u20b970 crore of cash and \u20b9230 crore of investments. That is up from \u20b9200 crore a year earlier.")
    assert "It holds less than it owes to lenders. Borrowings were \u20b9400 crore at the end of FY26." in text and "It paid \u20b930 crore as dividends." in text
    assert "no borrowings at the end of FY26" in D.to_text(H.cash(who(bs={"borrowings": [90.0, 80.0, 0.0]})))
    assert "borrowings" not in D.to_text(H.cash(who(bs={"borrowings": [90.0, 80.0, None]}))).split("How to read it")[1].lower()          # not held is never "none"
    assert H.cash(who(bs={"investments": [100.0, 140.0, None]})) is None and H.cash(who(lender="nbfc")) is None


def infosys(levels):
    return {**who(), "symbol": "INFY", "name": "Infosys", "words": H.W.company_words("INFY", levels)}


def test_the_business_model_says_what_it_does_and_how_its_industry_is_paid():
    doc = H.model(infosys(("free", "paid")), ("free", "paid"))
    text = D.to_text(D.with_sources(doc))
    assert D.validate(doc) == [], D.validate(doc)
    assert first(doc).startswith("Infosys is ") and first(doc).endswith("In FY26 it had sales of \u20b91,460 crore, and 10.0% of that was left as net profit.")
    assert "How this industry earns: " in text and "the client pays for the hours" in text and "| Operating profit | \u20b9260 crore | 17.8% |" in text


def test_a_paid_part_is_never_told_to_a_free_member():
    free = H.paid("INFY", ("free",))
    assert all(x["section"] == "overview" for x in free) and "the client pays for the hours the team works" not in " ".join(x["text"] for x in free)
    doc = H.model(infosys(("free",)), ("free",))
    assert doc is None or D.validate(doc) == []


def test_nothing_is_guessed_where_the_report_tells_of_several_kinds_of_company():
    assert H.paid("DIXON", ("free", "paid")) == [] or "different ways" not in H.paid("DIXON", ("free", "paid"))[0]["text"]
    assert H.paid("NOSUCH", ("free", "paid")) == [] and H.model({**who(), "words": None}) is None


def test_the_member_s_own_holding_and_an_earlier_answer_are_not_this():
    assert P.elsewhere("I hold Infosys. How much cash does it have?") and not P.elsewhere("How much cash does Infosys have?")


@pytest.mark.parametrize("question, starts", [("How much cash and investments does Cedar hold?", "Cedar held"), ("What is Cedar's ROE, and what drives it?", "Cedar's return on equity"),
                                              ("How long does Cedar take to collect cash from customers (working-capital days)?", "Cedar's customers owed it")])
def test_the_send_path_answers_it(monkeypatch, question, starts):
    async def named(*_):
        return ["CEDAR"]

    async def company(*_, **__):
        return who()
    monkeypatch.setattr(S.companies, "named_in", named)
    monkeypatch.setattr(S, "_company", company)
    doc = asyncio.run(S.build(None, question))
    assert first(doc).startswith(starts) and doc["type"] == "measure"
    assert asyncio.run(S.build(None, "What is Cedar's ROE?")) is None          # one figure keeps its one line


def test_profit_beside_its_cash_is_added_up_over_the_years():
    doc = H.turned(who())
    text = D.to_text(doc)
    assert D.validate(doc) == [], D.validate(doc)
    assert first(doc) == ("Most of its profit arrived as cash. Over the three years from FY24 to FY26, Cedar made \u20b9372 crore of net profit and \u20b9300 crore of free cash flow, 80.6% of it.")
    assert "| FY26 | \u20b9146 crore | \u20b9150 crore | \u20b9130 crore | 89.0% |" in text and "In FY26 the business brought in more cash than its net profit." in text
    out = H.turned(who(cf={"free_cash_flow": [-80.0, -90.0, -30.0], "operating": [10.0, 5.0, -8.0]}))
    assert D.validate(out) == [] and "but \u20b9200 crore more cash went out than came in, after capital spending." in first(out) and "used cash beside its net profit" in D.to_text(out)
    lost = H.turned(who(pl={"net_profit": [100.0, 126.0, -20.0]}))
    assert D.validate(lost) == [] and "| a loss |" in D.to_text(lost) and "Its result was a loss of \u20b920 crore." in D.to_text(lost)
    assert H.turned(who(lender="bank")) is None and H.turned(who(pl={"net_profit": [-100.0, -126.0, 20.0]})) is None


def test_roce_by_year_is_the_run_of_years_held_and_says_how_many():
    doc = H.returns(who(), "What is the company's ROCE trend over 10 years?")
    assert D.validate(doc) == [], D.validate(doc)
    # the coordinator, 28 Dec 2026, point 11: that fewer years are held than were asked is said in line one, once
    assert first(doc) == ("FinLit holds four years of this, not ten. Cedar's return on capital employed (ROCE) was 26.0% in FY26, up from 25.0% in FY23. Its highest year was FY26, at 26.0%, and its lowest FY24, at 20.0%.")          # FY21 stands before a gap
    assert D.to_text(doc).count("not ten") == 1 and "FY21" not in D.to_text(doc) and "FY22" not in D.to_text(doc)          # and no figure stands for a year that is not held
    assert {str(c["period"]) for c in doc["cells"].values() if str(c["period"]).startswith("FY")} == {"FY23", "FY24", "FY25", "FY26"}
    assert first(H.returns(who(), "How has Cedar's ROE changed over five years?")).startswith("Cedar's return on equity (ROE) was 20.0% in FY26, up from 15.0% in FY21.")
    assert H.returns(who(lender="bank"), "ROCE trend") is None and H.returns(who(ratios=False), "ROCE trend") is None


@pytest.mark.parametrize("question, held", [
    ("What is the implied volatility of Infosys options before results?", False), ("Did Reliance beat or miss estimates this quarter?", False), ("What is the earnings surprise history for this stock over 8 quarters?", False),
    ("What went well in Infosys's latest results?", True), ("What is Titan's debt?", True), ("Give me an analysis of Titan", True)])
def test_what_finlit_does_not_hold_keeps_its_plain_answer(question, held):
    assert P.not_held(question) is not held


def test_a_question_beside_a_topic_is_not_answered_by_its_page():
    from finlit.ask import answertopic as T
    assert T.asked("What are REITs and InvITs, and how do they pay investors?") == "reit" and T.asked("What are small and medium REITs and fractional ownership platforms, and how do they differ?") is None
    assert T.asked("How does a $10 rise in crude affect India's import bill, inflation and fiscal deficit?") is None
    assert T.asked("What is happening with crude oil prices, and which Indian sectors does it affect?") == "crude"


def test_market_share_is_the_share_and_not_five_years_of_accounts():
    assert P.plan("What is Asian Paints' market share, and how has it changed?", ["company"], named=1)["type"] == "report"
    assert P.plan("How has Asian Paints changed over the last five years?", ["company"], named=1)["type"] == "change"


def test_why_did_its_margin_fall_opens_with_the_margin():
    from test_answer_fill import FIVE

    from finlit.ask import answerfill as F
    ask = "Why did its margins change this quarter?"
    doc = F.results("MARUTI", "Maruti", FIVE["MARUTI"], None, ask)
    assert D.validate(doc) == [] and first(doc).startswith("Maruti's operating margin ") and "operating profit" in first(doc)
    assert first(F.results("MARUTI", "Maruti", FIVE["MARUTI"], None, "How were its results?")).startswith("Maruti's net profit")


def test_a_heading_from_the_exchange_is_told_as_a_person_would():
    from finlit.ask import answerabout as A
    assert A._heading("Change in Director(s)", "2026-12-15") == "a change of director (15 Dec 2026)" and A._heading("Change in Management", "2026-12-14") == "a change in senior management (14 Dec 2026)"
    assert A._heading("News Verification", "2026-12-14") == "a notice headed \u201cNews Verification\u201d (14 Dec 2026)"


def test_the_last_month_and_the_results_tell_one_story():
    held = Path(__file__).resolve().parents[2] / "docs/finlit-ai/answer-doc"
    month, quarter = (json.loads((held / f"{k}-hdfcbank.json").read_text(encoding="utf-8")) for k in ("lately", "results"))
    text = [D.to_text(d.get("doc", d)) for d in (month, quarter)]
    assert all("Costs outran income." in t for t in text) and text[0].count("a change of director") == 1 and "Also filed" not in text[0]


@pytest.mark.parametrize("sym, name", [("HINDUNILVR", "Hindustan Unilever"), ("ITC", "ITC"), ("DMART", "Avenue Supermarts")])
def test_a_reader_who_multiplies_the_three_parts_shown_gets_the_roe_shown(sym, name):
    doc = H.roe(live(sym, name))
    shown = lambda cid: float(doc["cells"][cid]["display"].split()[0].rstrip("%"))          # noqa: E731
    for cid in [c for c in doc["cells"] if c.startswith("roe.y")]:
        n = cid[4:]
        assert shown(f"kept.{n}") * shown(f"turn.{n}") / 100 * shown(f"lev.{n}") == pytest.approx(shown(cid), abs=0.3 if "rounded here" in D.to_text(doc) else 0.1), n
    assert ("rounded here" in D.to_text(doc)) is (sym != "HINDUNILVR")          # DMart keeps 4.7% of sales: the rounding alone moves the product by one part in a hundred


def test_a_few_days_are_told_with_a_decimal_so_a_change_can_be_seen():
    assert [D.show(v, "days") for v in (0.72, 1.0, 1, 9.96, 10.4, 84)] == ["0.7 days", "1 day", "1 day", "10 days", "10 days", "84 days"]
    doc = H.days(live("DMART", "Avenue Supermarts"))
    held = [c["display"] for k, c in doc["cells"].items() if k.startswith("days.y")]
    assert D.validate(doc) == [] and len(set(held)) > 2 and "1 day" not in held
