"""The fund answer (finlit/ask/answerfund.py), on real FinLit reads of 27 Dec 2026 (tests/fixtures/fund_answer_2026_12.json): what it takes as
a fund question, how it finds the fund, the 10-year figure and its 5-year check, and the documents for one fund, one thing asked, two funds'
overlap, the funds that hold a stock and an ETF's price against its NAV. Every document must pass answerdoc.validate()."""
import asyncio
import copy
import json
import re
from pathlib import Path

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answerfund as F
from finlit.mfportfolio import spread

FX = json.loads((Path(__file__).parent / "fixtures" / "fund_answer_2026_12.json").read_text())


class GW:
    """FinLit's reads, as the fixture holds them; a read it doesn't hold fails, as a failed read does."""

    def __init__(self, fx=FX):
        self.fx, self.reads = fx, []

    async def json(self, path, params=None, subject=""):
        self.reads.append((path, dict(params or {})))
        p = params or {}
        m = re.fullmatch(r"/api/mf/(\d+)(/portfolio|/facts)?", path)
        if m:
            src = {None: "detail", "/portfolio": "portfolio", "/facts": "facts"}[m.group(2)]
            got = self.fx[src].get(m.group(1))
            if got is None:
                if src == "portfolio":
                    return {"unavailable": "The fund house's monthly portfolio disclosure is not loaded yet."}
                raise RuntimeError("not read")
            return copy.deepcopy(got)
        if path == "/api/mf/search":
            return copy.deepcopy(self.fx["search"].get(p["q"], {"items": []}))
        if path == "/api/mf":
            if p.get("tags") == "i_nifty50":
                return {"items": copy.deepcopy(self.fx["nifty50"]), "peers": self.fx["peers"]}
            rows = self.fx["rows"] + self.fx["nifty50"]
            return {"items": copy.deepcopy(rows), "peers": self.fx["peers"], "excludedAmcs": self.fx["excluded"]}
        m = re.fullmatch(r"/api/etf/([A-Z0-9&-]+)", path)
        if m and m.group(1) in self.fx["etf"]:
            return copy.deepcopy(self.fx["etf"][m.group(1)])
        raise RuntimeError("not read")


def run(question, page_symbol=None, gw=None, page=None):
    ask = F.asked(question, page_symbol, page)
    assert ask is not None, question
    doc = asyncio.run(F.build(gw or GW(), None, ask, question, page_symbol, page=page))
    assert doc is not None, question
    assert D.validate(doc) == [], D.validate(doc)
    doc = D.with_sources(doc)
    assert D.validate(doc) == [], D.validate(doc)
    listed = {x["id"] for b in doc["blocks"] if b["kind"] == "sources" for x in b["items"]}
    assert listed == {i for b in doc["blocks"] for i in b.get("sources") or []}            # every source listed is one a block rests on
    return doc, D.to_text(doc)


# ------------------------------------------------------------------------------------------------ what is asked
@pytest.mark.parametrize("q,shape", [
    ("How has Parag Parikh Flexi Cap done?", "fund"),
    ("how has parag parikh flexi cap done", "fund"),
    ("What are UTI Nifty 50 Index Fund's 1, 3, 5 and 10-year returns?", "single"),
    ("What is the expense ratio of Mirae Asset Large Cap Fund?", "single"),
    ("Has the fund manager of SBI Small Cap Fund changed?", "single"),
    ("How did ICICI Prudential Value Fund do in market falls?", "single"),
    ("How much do Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund overlap?", "overlap"),
    ("Compare Parag Parikh Flexi Cap and HDFC Flexi Cap on returns, risk and cost.", "compare"),
    ("Why is Nifty BeES trading at a premium to its NAV?", "etf"),
    ("How liquid is Nippon India ETF Nifty BeES?", "etf"),
])
def test_fund_questions_are_taken(q, shape):
    assert F.asked(q)["shape"] == shape


@pytest.mark.parametrize("q", [
    "HDFC Bank results", "Tata Motors share price", "Is HDFC Bank in Nifty 50?", "SBI Life overview", "What does Kotak Mahindra Bank do",
    "ICICI Bank vs HDFC Bank", "Compare Tata Consumer and Nestle",
    "What is a mutual fund, and how is it different from buying stocks directly?", "What is NAV, and does a low NAV make a fund cheap?",
    "How much will a ₹10,000 monthly SIP grow to in 15 years at 12% a year?", "What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?",
    "Which mutual fund should I invest in?", "Which Nifty 50 ETF has the lowest tracking error and expense ratio?",
    "Which flexi-cap funds have beaten their benchmark over 5 years on rolling returns?", "What is the best HDFC fund?",
    "How much do these two funds' portfolios overlap?",
])
def test_other_questions_are_not_taken(q):
    """A company's question, an idea, a sum and a ranking are not the fund answer's; nor an overlap of funds it can't name."""
    assert F.asked(q) is None


def test_who_holds_needs_the_page_company():
    q = "Which mutual funds hold the most of this stock?"
    assert F.asked(q, "TCS") == {"shape": "holds", "symbol": "TCS"}
    assert F.asked(q) is None


def test_this_fund_on_a_fund_page_and_the_regular_plan():
    assert F.asked("How has this fund done?", page="/funds/122639")["page"] == "/funds/122639"
    assert F.asked("How has this fund done?") is None
    assert F.asked("How has Parag Parikh Flexi Cap Regular done?")["plan"] == "Regular"


# ------------------------------------------------------------------------------------------------ finding the fund
def test_a_like_name_is_asked_never_guessed():
    groups = [{"name": "Nippon India Large Cap Fund", "amc": "Nippon India Mutual Fund"}, {"name": "Nippon India Nifty Large Cap Index Fund", "amc": "Nippon India Mutual Fund"}]
    assert F.pick("Nippon Large Cap", groups)[0] == "one"                 # the name with nothing more is the one named
    two = [{"name": "Nippon India Large Cap Value Fund", "amc": "x"}, {"name": "Nippon India Large Cap Opportunities Fund", "amc": "x"}]
    assert F.pick("Nippon Large Cap", two)[0] == "which"
    assert F.pick("Nippon Small Cap", groups) == ("none", None)
    doc = F.which_doc(["Nippon India Large Cap Value Fund", "Nippon India Large Cap Opportunities Fund"])
    assert D.validate(doc) == []
    assert D.to_text(doc).startswith("Which fund do you mean: Nippon India Large Cap Value Fund or Nippon India Large Cap Opportunities Fund?")


def test_real_search_finds_one_fund_and_its_direct_growth_plan():
    kind, v = asyncio.run(F.find(GW(), "Parag Parikh Flexi Cap", "Direct"))
    assert kind == "one" and v["code"] == 122639 and v["fund"] == "Parag Parikh Flexi Cap Fund"
    kind, v = asyncio.run(F.find(GW(), "Parag Parikh Flexi Cap", "Regular"))
    assert v["code"] == 122640


# ------------------------------------------------------------------------------------------------ the 10-year figure
@pytest.mark.parametrize("code", ["122639", "120716", "118825"])
def test_five_years_from_the_series_equal_the_served_figure(code):
    """The coordinator's check: 20 of 20 funds read on 27 Dec 2026 gave the served 5-year figure; three are kept here."""
    d = FX["detail"][code]
    assert round(F.worked_return(d["series"], "5Y", 60)[0], 2) == d["returns"]["5y"]["value"]
    ten = F.ten_year(d)
    assert ten is not None and ten[1] <= "2016-12-24" and ten[2] == "2026-12-24"


def test_no_ten_years_when_the_check_fails_or_the_series_is_short():
    d = copy.deepcopy(FX["detail"]["122639"])
    d["returns"]["5y"]["value"] += 0.05
    assert F.ten_year(d) is None                                          # the 5-year check failed: no 10-year figure
    d = copy.deepcopy(FX["detail"]["122639"])
    d["series"]["10Y"]["t"][0] = "2017-01-05"                             # starts after the day ten years back
    assert F.ten_year(d) is None
    d["series"]["10Y"]["t"][0] = "2016-12-10"                             # more than MAX_STALE days before it
    assert F.ten_year(d) is None
    assert F.worked_return({"10Y": {"t": ["2016-12-23", "2026-12-24"], "v": [10.0, 20.0]}}, "10Y", 120)[0] == pytest.approx((2 ** (365 / 3653) - 1) * 100)


# ------------------------------------------------------------------------------------------------ documents
def test_one_fund():
    doc, text = run("How has Parag Parikh Flexi Cap done?")
    assert doc["type"] == F.DOC_TYPE and doc["subject"] == {"kind": F.SUBJECT, "id": "122639", "name": "Parag Parikh Flexi Cap Fund"}
    first = text.split("\n\n")[0]
    assert first == ("Parag Parikh Flexi Cap Fund returned 12.3% a year over five years to 24 Dec 2026, about level with the median flexi cap fund (12.2%), "
                     "and well behind it over the last year: 0.3% against 4.9%.")
    assert "| 10 years, a year | 18.0% | not worked out | no rank |" in text
    assert "The Regular plan returns less, because it costs more: 1.29% a year." in text
    assert "| Median flexi cap fund | 0.96% |" in text and "made-up 10% a year" in text           # the category's median cost, not a round 1%
    assert "this fund fell about 44% as much" in text                                         # down capture in plain words, its base named
    assert "Nifty 500 TRI" in text and "best" not in text.lower()
    hold = next(b for b in doc["blocks"] if b["kind"] == "table" and b["title"].startswith("What it holds"))
    assert len(hold["rows"]) == 10 and [bool(r.get("detail")) for r in hold["rows"]] == [False] * 6 + [True] * 4
    src = next(b for b in doc["blocks"] if b["kind"] == "sources")["items"]
    assert any(s["link"].startswith("https://") and "PPFAS" in s["name"] for s in src)       # the holdings link to the disclosure itself


def test_an_index_fund_is_set_against_funds_on_the_same_index():
    doc, text = run("How has UTI Nifty 50 Index Fund done?")
    assert "median Nifty 50 index fund" in text and "not with every index fund" in text
    assert "of 306" not in text and "of 151" not in text                                       # never "29th of 306 index funds"
    assert "| 1 year | −2.5% | −2.5% | 18th of 32 |" in text
    assert "HDFC Bank Limited" in text and "EQ - " not in text


def test_one_thing_asked_comes_first_and_alone():
    doc, text = run("What are UTI Nifty 50 Index Fund's 1, 3, 5 and 10-year returns?")
    assert text.startswith("UTI Nifty 50 Index Fund returned −2.5% over one year, 6.8% a year over three years and 9.3% a year over five years, to 24 Dec 2026. "
                           "Over ten years it returned 13.3% a year, worked out by FinLit from the fund's NAVs.")
    assert "What it holds" not in text and "What costs take" not in text
    assert any(s["name"] == F.TEN_SRC for b in doc["blocks"] if b["kind"] == "sources" for s in b["items"])


def test_cost_and_falls_and_managers():
    _, text = run("What is the expense ratio of Mirae Asset Large Cap Fund?")
    assert text.startswith("Mirae Asset Large Cap Fund's Direct plan costs 0.75% a year; the median large cap fund's Direct plan costs 1.05%.")
    assert "An exit load of up to 1% if sold within 365 days." in text
    _, text = run("How has Parag Parikh Flexi Cap done in market falls compared with its category?")
    assert text.startswith("When flexi cap funds fell, over three years, Parag Parikh Flexi Cap Fund fell about 44% as much as their median.")
    _, text = run("Has the fund manager of Parag Parikh Flexi Cap changed recently?")
    assert text.startswith("FinLit doesn't hold who manages Parag Parikh Flexi Cap Fund, so it can't say whether that changed.")


def test_managers_when_held_say_what_finlit_cannot():
    fx = copy.deepcopy(FX)
    fx["facts"]["122639"]["facts"]["managers"] = {"value": ["Rajeev Thakkar", "Raunak Onkar"], "source": "PPFAS scheme page", "sourceUrl": "https://amc.ppfas.com/"}
    _, text = run("Has the fund manager of Parag Parikh Flexi Cap changed recently?", gw=GW(fx))
    assert "is managed today by Rajeev Thakkar, Raunak Onkar" in text
    assert "not when each one started, so it can't say whether that changed" in text


def test_overlap_by_the_one_rule():
    doc, text = run("How much do Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund overlap?")
    a, b = FX["portfolio"]["122639"]["holdings"], FX["portfolio"]["120716"]["holdings"]
    pct, n = spread.pair_overlap(spread.shares_of(a, 122639), spread.shares_of(b, 120716))
    assert doc["cells"]["ov"]["value"] == round(pct, 1) and doc["cells"]["shared"]["value"] == n
    assert text.startswith(f"Parag Parikh Flexi Cap Fund and UTI Nifty 50 Index Fund share {n} stocks.")


def test_overlap_not_known_when_holdings_are_not_loaded():
    fx = copy.deepcopy(FX)
    fx["search"]["HDFC Flexi Cap"] = {"items": [{"name": "HDFC Flexi Cap Fund", "amc": "HDFC Mutual Fund", "variants": [{"code": 118955, "plan": "Direct", "option": "Growth Option"}]}]}
    doc, text = run("How much do Parag Parikh Flexi Cap and HDFC Flexi Cap overlap?", gw=GW(fx))
    assert text.startswith("Not known: FinLit can't say how much Parag Parikh Flexi Cap Fund and HDFC Flexi Cap Fund overlap.")
    assert "ov" not in doc["cells"]                                                           # never a 0% overlap


def test_overlap_not_known_when_a_fund_names_its_shares_without_isin():
    fx = copy.deepcopy(FX)
    for h in fx["portfolio"]["120716"]["holdings"][:5]:
        h["isin"] = ""
    doc, text = run("How much do Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund overlap?", gw=GW(fx))
    assert text.startswith("Not known:") and "without an ISIN" in text and "ov" not in doc["cells"]


def test_who_holds_a_stock():
    rows = [{"pct": 11.09, "as_of": "2026-11-30", "code": 120716, "name": "UTI Nifty 50 Index Fund", "category": "Other Scheme - Index Funds"},
            {"pct": 8.59, "as_of": "2026-11-30", "code": 122639, "name": "Parag Parikh Flexi Cap Fund", "category": "Equity Scheme - Flexi Cap Fund"},
            {"pct": 1.19, "as_of": "2026-11-30", "code": 119574, "name": "SBI Arbitrage Fund", "category": "Hybrid Scheme - Arbitrage Fund"}]
    doc = D.with_sources(F.holders_from("HDFCBANK", rows, 3, FX["excluded"]))
    assert D.validate(doc) == []
    text = D.to_text(doc)
    assert text.startswith("3 fund families hold HDFCBANK in their latest portfolios. UTI Nifty 50 Index Fund holds the most of its own fund, 11.09%.")
    assert "arbitrage fund buys a stock and sells its future" in text and "Zerodha" in text
    assert F.holders_from("HDFCBANK", rows[:1], 1, []) is None


def test_etf_price_against_nav():
    doc, text = run("Why is Nifty BeES trading at a premium to its NAV?")
    assert text.startswith("Nippon India ETF Nifty 50 BeES closed at ₹288.53, about at its NAV of ₹288.53, both of 24 Dec 2026.")
    fx = copy.deepcopy(FX)
    e = fx["etf"]["NIFTYBEES"]
    e["price"], e["nav"]["premium"], e["nav"]["date"] = 295.0, 2.24, "2026-12-23"
    _, text = run("Why is Nifty BeES trading at a premium to its NAV?", gw=GW(fx))
    assert "2.24% above its NAV" in text and "These are not of the same day: the close is of 24 Dec 2026, the NAV of 23 Dec 2026." in text
    e["nav"]["held"] = True
    _, text = run("Why is Nifty BeES trading at a premium to its NAV?", gw=GW(fx))
    assert "being checked before FinLit shows it" in text


def test_etf_liquidity():
    _, text = run("How liquid is Nippon India ETF Nifty BeES?")
    assert text.startswith("Nippon India ETF Nifty 50 BeES traded ₹190 crore a day on NSE on average over the twenty sessions to 24 Dec 2026.")
    assert "bid-ask spreads" in text


def test_no_document_when_a_read_fails_or_no_fund_is_found():
    fx = copy.deepcopy(FX)
    del fx["detail"]["122639"]
    ask = F.asked("How has Parag Parikh Flexi Cap done?")
    assert asyncio.run(F.build(GW(fx), None, ask, "How has Parag Parikh Flexi Cap done?")) is None
    ask = F.asked("How has Axis Bluechip Fund done?")
    assert asyncio.run(F.build(GW(), None, ask, "How has Axis Bluechip Fund done?")) is None
    assert asyncio.run(F.build(GW(), None, F.asked("Compare Parag Parikh Flexi Cap and HDFC Flexi Cap"), "")) is None


def test_overlap_rule_is_spreads_own():
    """#2795's rule is one function, imported: the fund answer holds no copy of it."""
    src = Path(F.__file__).read_text()
    assert "from ..mfportfolio.spread import" in src and "min(" not in src.split("def overlap_doc")[1].split("def holders_doc")[0].replace("min(sa[k], sb[k])", "")
    a = [{"assetClass": "equity", "isin": "INE397D01024", "pct": 3.0, "name": "Bharti Airtel"}, {"assetClass": "equity", "isin": "IN9397D01014", "pct": 1.0, "name": "Bharti Airtel PP"}]
    b = [{"assetClass": "equity", "isin": "INE397D01024", "pct": 2.0, "name": "Bharti Airtel"}]
    assert spread.shares_of(a, 1) == {"IN:397D": 4.0}
    assert spread.pair_overlap(spread.shares_of(a, 1), spread.shares_of(b, 2)) == (2.0, 1)


def test_the_answer_door_sends_the_fund_document_before_any_company_route(monkeypatch):
    """MFD-06's trap: "HDFC Flexi Cap" is read as HDFC Bank. A fund question gets the fund document, or none, never a company's."""
    from finlit.ask import answersend

    async def bank(*a, **k):
        return ["HDFCBANK"]
    monkeypatch.setattr(answersend.companies, "named_in", bank)
    doc = asyncio.run(answersend.build(GW(), "How has Parag Parikh Flexi Cap done?"))
    assert doc["subject"]["id"] == "122639" and D.validate(doc) == []
    assert asyncio.run(answersend.build(GW(), "Compare Parag Parikh Flexi Cap and HDFC Flexi Cap on returns, risk and cost.")) is None
