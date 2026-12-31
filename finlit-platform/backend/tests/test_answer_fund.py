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
        if path == "/api/mf/search":                       # a name as the member writes it: the same words, "Fund" or not
            key = next((k for k in self.fx["search"] if set(F._tokens(k)) == set(F._tokens(p["q"]))), None)
            return copy.deepcopy(self.fx["search"][key]) if key else {"items": []}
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
    assert "It fell about 44% as much as the median. In the months the median flexi cap fund fell, over three years." in text   # its base named
    assert "In market falls: fell less than similar funds" in text and "Nothing in FinLit's figures" not in text            # one side only: plain points
    assert "On 30 Nov 2026, 11.5% of the fund was outside shares." in text
    kinds = [b["kind"] for b in doc["blocks"]]
    assert kinds[:4] == ["verdict", "scope", "table", "points"] and doc["blocks"][3]["title"] == "What stands out" and len(doc["blocks"][3]["items"]) <= 3
    charts = [b["title"] for b in doc["blocks"] if b["kind"] == "chart"]
    assert charts == ["What {k10} put in five years ago is worth now", "Its largest sectors, 30 Nov 2026"]          # the money mix is a sentence now
    sectors = next(b for b in doc["blocks"] if b["kind"] == "chart" and b["title"].startswith("Its largest sectors"))
    assert re.fullmatch(r"What its money is in: (\{mx\.\d\} [a-zA-Z ]+, )+\{mx\.\d\} [a-zA-Z ]+\.", sectors["note"]) and "{mx.0} Indian shares" in sectors["note"]
    assert D.said(sectors["note"], doc["cells"]).startswith("What its money is in: 79.1% Indian shares, 9.4% shares abroad")
    costs = next(b for b in doc["blocks"] if b["kind"] == "table" and b["title"].startswith("What costs take from"))
    other = next(b for b in doc["blocks"] if b["kind"] == "points" and b["title"] == "Other costs and its size")
    assert all(r.get("detail") for r in costs["rows"]) and all(i.get("detail") for i in other["items"])        # shown on Detailed only
    assert any(i["claim"].startswith("It costs {ter} a year") for i in doc["blocks"][3]["items"])               # the cost stays in "What stands out"
    growth = next(b for b in doc["blocks"] if b["kind"] == "chart")
    assert growth["x"][0] == "24 Dec 2021" and growth["x"][-1] == "24 Dec 2026"
    assert "102 holdings, 56 of them shares" in text and "Costs as of 8 Nov 2026" in text and "the largest of 40 flexi cap funds" in text
    assert "Why it trailed similar funds over the last year: FinLit doesn't hold the fund house's own explanation." in text
    assert "Benchmark: Nifty 500 TRI. Risk level Very High, by the fund house." in text and "best" not in text.lower()
    hold = next(b for b in doc["blocks"] if b["kind"] == "table" and b["title"].startswith("What it holds"))
    assert len(hold["rows"]) == 10 and [bool(r.get("detail")) for r in hold["rows"]] == [False] * 6 + [True] * 4
    src = next(b for b in doc["blocks"] if b["kind"] == "sources")["items"]
    assert any(s["link"].startswith("https://") and "PPFAS" in s["name"] for s in src)       # the holdings link to the disclosure itself


def test_an_index_fund_is_set_against_funds_on_the_same_index():
    doc, text = run("How has UTI Nifty 50 Index Fund done?")
    assert "median Nifty 50 index fund" in text and "not with every index fund" in text
    assert "of 306" not in text and "of 151" not in text                                       # never "29th of 306 index funds"
    assert "| 1 year | −2.5% | −2.5% | 18th of 32 |" in text
    assert "| HDFC Bank |" in text and "HDFC Bank Limited" not in text and "EQ - " not in text           # one name per company within FinLit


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
    assert text.startswith("Rajeev Thakkar and Raunak Onkar manage Parag Parikh Flexi Cap Fund, by the fund house's page.")
    _, text = run("Has the fund manager of Mirae Asset Large Cap Fund changed recently?")                   # as stored: read from Mirae's own page
    assert text.startswith("Gaurav Misra, Neelesh Surana and Gaurav Khandelwal manage Mirae Asset Large Cap Fund, by the fund house's page read on 25 Nov 2026.")
    assert "FinLit doesn't hold when they took over, so it can't say whether that changed" in text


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
            {"pct": 9.72, "as_of": "2026-11-30", "code": 120503, "name": "UTI - Large Cap Fund", "category": "Equity Scheme - Large Cap Fund"},
            {"pct": 8.59, "as_of": "2026-11-30", "code": 122639, "name": "Parag Parikh Flexi Cap Fund", "category": "Equity Scheme - Flexi Cap Fund"},
            {"pct": 1.19, "as_of": "2026-11-30", "code": 119574, "name": "SBI Arbitrage Fund", "category": "Hybrid Scheme - Arbitrage Fund"}]
    funds = [{"amc": "HDFC Mutual Fund", "aum": 900000, "asof": None}, {"amc": "SBI Mutual Fund", "aum": 1200000, "asof": "2026-11-30"},
             {"amc": "UTI Mutual Fund", "aum": 400000, "asof": "2026-11-30"}, {"amc": "Kotak Mahindra Mutual Fund", "aum": 600000, "asof": "2026-09-30"},
             {"amc": "PPFAS Mutual Fund", "aum": 160000, "asof": "2026-10-31"}]
    missing = F.houses_missing(funds)
    assert missing == ([("HDFC", 900000.0), ("Kotak Mahindra", 600000.0)], True, "November or October 2026")
    doc = D.with_sources(F.holders_from("HDFCBANK", "HDFC Bank", rows, 4, missing))
    assert D.validate(doc) == []
    text = D.to_text(doc)
    # the coordinator, 28 Dec 2026, point 22: the company comes first, so no answer starts with a digit; the count stays
    assert text.startswith("Among the funds whose portfolios FinLit holds, HDFC Bank is held by 4 funds in their latest portfolios. "
                           "UTI Nifty 50 Index Fund holds the most as a share of the fund's own money, 11.09%; FinLit doesn't hold the rupee amount each fund holds.")
    assert "| UTI Large Cap Fund | 9.72% |" in text and "HDFCBANK" not in text and "famil" not in text
    assert "doesn't hold for November or October 2026 are not counted, largest first: HDFC and Kotak Mahindra." in text
    assert "arbitrage fund buys a stock and sells its future" in text
    alone = F.holders_from("HDFCBANK", "HDFC Bank", rows, 4, ([], False, ""))
    assert D.to_text(alone).startswith("HDFC Bank is held by 4 funds")                          # no large house missing: no "Among ..."
    assert F.holders_from("HDFCBANK", "HDFC Bank", rows[:1], 1, missing) is None
    many = F.houses_missing([{"amc": f"House {i} Mutual Fund", "aum": 100 - i, "asof": None if i else "2026-11-30"} for i in range(10)])
    assert F.named_list([h for h, _ in many[0]]) == "House 1, House 2, House 3, House 4, House 5, House 6 and 3 more"


def test_etf_price_against_nav():
    """The price FinLit stores is the day's last trade on NSE, not the official close: the premium is worked out from it, as the ETF page does,
    and the scope says so (the coordinator, 27 Dec)."""
    _, text = run("Why is Nifty BeES trading at a premium to its NAV?")
    assert text.startswith("Nippon India ETF Nifty 50 BeES last traded at ₹288.53 on NSE on 24 Dec 2026, about at its NAV of ₹288.53 that day.")
    assert "FinLit holds the day's last trade, not NSE's official closing price, which is an average of the last half hour" in text
    doc, _ = run("Why is Nifty BeES trading at a premium to its NAV?")
    follow = [i["text"] for b in doc["blocks"] if b["kind"] == "followups" for i in b["items"]]
    assert follow == ["How liquid is Nippon India ETF Nifty 50 BeES?", "How has UTI Nifty 50 Index Fund done?"]     # never what was just answered
    fx = copy.deepcopy(FX)
    e = fx["etf"]["NIFTYBEES"]
    e["price"], e["nav"]["premium"], e["nav"]["date"] = 295.0, 2.24, "2026-12-23"
    _, text = run("Why is Nifty BeES trading at a premium to its NAV?", gw=GW(fx))
    assert text.startswith("Nippon India ETF Nifty 50 BeES last traded at ₹295.00 on NSE on 24 Dec 2026, 2.24% above its NAV of ₹288.53 "
                           "of 23 Dec 2026. The trade and the NAV are not of the same day.")
    _, text = run("Is Nifty BeES trading at a discount to its NAV?", gw=GW(fx))
    assert text.startswith("Nippon India ETF Nifty 50 BeES last traded at ₹295.00 on NSE on 24 Dec 2026, 2.24% above its NAV")
    e["nav"]["held"] = True
    _, text = run("Why is Nifty BeES trading at a premium to its NAV?", gw=GW(fx))
    assert "being checked before FinLit shows it" in text
    assert 'etf.get("close")' not in Path(F.__file__).read_text()                               # no field falls back in for the price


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
    assert asyncio.run(F.build(GW(), None, F.asked("Compare Parag Parikh Flexi Cap and HDFC Flexi Cap"), "")) is None     # one of the two not found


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


def test_falls_about_the_same_take_no_side():
    """Mirae fell 101% as much and −15.3% against −15.1%: about the same, on neither side (the coordinator, 3)."""
    doc, text = run("Tell me about Mirae Asset Large Cap Fund")
    assert "In market falls: about the same as similar funds" in text and "Fell more" not in text
    assert not any(b["kind"] == "twosides" for b in doc["blocks"])
    assert "In falls it fell" not in text                                                        # nothing stands out in falls
    assert "The Regular plan returns less, because it costs more: 1.68% a year." in text


def test_an_index_fund_in_line_with_its_median():
    _, text = run("How has UTI Nifty 50 Index Fund done?")
    assert text.split("\n\n")[0] == ("UTI Nifty 50 Index Fund returned 9.3% a year over five years and −2.5% over the last year, to 24 Dec 2026, "
                                      "in line with the median Nifty 50 index fund over one year and five.")
    assert "the largest of 371 index funds" in text and "doesn't hold the fund house's own explanation" not in text


def test_overlap_says_what_it_means():
    doc, text = run("How much do Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund overlap?")
    assert text.split("\n\n")[0].endswith("(30 Nov 2026 portfolios), so about two-fifths of each fund is the same stocks.")
    assert "never by name" not in next(b["text"] for b in doc["blocks"] if b["kind"] == "scope")
    assert [F.fraction(p) for p in (10, 22, 26, 34, 41, 52, 64, 90)] == ["a tenth", "a fifth", "a quarter", "a third", "two-fifths", "half", "two-thirds", "nine-tenths"]


def test_names_as_a_reader_writes_them():
    assert F.tidy("UTI - Large Cap Fund") == "UTI Large Cap Fund"
    assert F.tidy("ICICI Prudential Large Cap Fund (erstwhile Bluechip Fund)") == "ICICI Prudential Large Cap Fund"
    assert F.holding_name("EQ - HDFC BANK LIMITED") == "HDFC Bank" and F.holding_name("EQ - STATE BANK OF INDIA") == "State Bank of India"
    assert F.holding_name("Dixon Technologies (India) Ltd") == "Dixon Technologies" and F.holding_name("ITC Limited") == "ITC"


QUESTIONS = ["How has Parag Parikh Flexi Cap done?", "How has UTI Nifty 50 Index Fund done?", "Tell me about Mirae Asset Large Cap Fund",
             "What are UTI Nifty 50 Index Fund's 1, 3, 5 and 10-year returns?", "What is the expense ratio of Mirae Asset Large Cap Fund?",
             "How has Parag Parikh Flexi Cap done in market falls compared with its category?", "Has the fund manager of Parag Parikh Flexi Cap changed recently?",
             "Has the fund manager of Mirae Asset Large Cap Fund changed recently?",
             "How much do Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund overlap?", "Why is Nifty BeES trading at a premium to its NAV?",
             "How liquid is Nippon India ETF Nifty BeES?"]


@pytest.mark.parametrize("q", QUESTIONS)
def test_every_follow_up_is_answered(q):
    """A next question offered must come back with a document (the coordinator, 4): each is run through asked() and build()."""
    doc, _ = run(q)
    follow = [x["text"] for b in doc["blocks"] if b["kind"] == "followups" for x in b["items"]]
    assert len(follow) >= 2
    for t in follow:
        assert F.asked(t) is not None, t
        got = asyncio.run(F.build(GW(), None, F.asked(t), t))
        assert got is not None and D.validate(got) == [], t


def test_this_fund_on_its_page(monkeypatch):
    """body.page reaches the fund answer: "this fund" on /funds/122639 is Parag Parikh Flexi Cap (the coordinator, d)."""
    from finlit.ask import answersend

    async def none(*a, **k):
        return []
    monkeypatch.setattr(answersend.companies, "named_in", none)
    doc = asyncio.run(answersend.build(GW(), "How has this fund done in market falls?", page="/funds/122639"))
    assert doc["subject"]["id"] == "122639" and D.validate(doc) == []


OPEN = re.compile(r"^/api/mf(?:/search|/\d+(?:/portfolio|/facts)?)?$|^/api/etf/[A-Z0-9&-]+$")


@pytest.mark.parametrize("tier", ["basic", "gold", "platinum", "all"])
@pytest.mark.parametrize("q", QUESTIONS)
def test_every_plan_gets_the_same_fund_document(q, tier, monkeypatch):
    """The plan test, as the other types have it. Every figure a fund answer shows is open to every member on the fund and ETF pages today
    (/funds/<code> takes down capture from the fund list when the Gold score is locked); the only Gold part of those pages, the Mutual Fund
    Score, is never read. So a Free and a Platinum member get the same document, with no line on what the plan leaves out."""
    from finlit.ask import answersend

    async def none(*a, **k):
        return []
    monkeypatch.setattr(answersend.companies, "named_in", none)
    gw = GW()
    doc = asyncio.run(answersend.build(gw, q, tier=tier))
    free = asyncio.run(answersend.build(GW(), q, tier="basic"))
    assert doc == free and not any(b["kind"] == "plan" for b in doc["blocks"])
    assert all(OPEN.match(path) for path, _ in gw.reads), [p for p, _ in gw.reads if not OPEN.match(p)]
    assert not any(p.get("sort") == "score" or any(k.startswith("score") for k in p) for _, p in gw.reads)


def test_who_holds_a_named_company_off_its_page(monkeypatch):
    """COM-33 with the company named: "Which mutual funds hold the most of HDFC Bank?" is the who-holds answer for HDFC Bank, on any page."""
    from finlit.ask import answersend
    seen = []

    async def named(gw, q, most):
        return ["HDFCBANK"] if "HDFC Bank" in q else []

    async def holders(gw, pool, sym):
        seen.append(sym)
        return None
    monkeypatch.setattr(answersend.companies, "named_in", named)
    monkeypatch.setattr(answersend.answerfund, "holders_doc", holders)
    asyncio.run(answersend.build(GW(), "Which mutual funds hold the most of HDFC Bank?"))
    asyncio.run(answersend.build(GW(), "Which mutual funds hold the most of this stock?", page_symbol="TCS"))
    asyncio.run(answersend.build(GW(), "Which mutual funds hold the most of HDFC Bank?", page_symbol="TCS"))
    assert seen == ["HDFCBANK", "TCS", "HDFCBANK"]


# ------------------------------------------------------------------------------------------------ two funds compared (MFD-06)
def _found(fx=FX):
    fx = copy.deepcopy(fx)
    for nm, code, full in (("HDFC Flexi Cap", 118955, "HDFC Flexi Cap Fund"), ("ICICI Prudential Large Cap", 120586, "ICICI Prudential Large Cap Fund"),
                           ("HDFC Mid Cap", 118989, "HDFC Mid Cap Fund"), ("Mirae Asset Large Cap", 118825, "Mirae Asset Large Cap Fund")):
        fx["search"][nm] = {"items": [{"name": full, "amc": "HDFC Mutual Fund", "variants": [{"code": code, "plan": "Direct", "option": "Growth Option"}]}]}
    return GW(fx)


WINNER = re.compile(r"\b(?:better|best|winner|wins?|beats?|beaten|outperform\w*|superior|prefer\w*|choose|pick)\b", re.I)


def test_two_funds_of_one_category_side_by_side():
    doc, text = run("Compare Parag Parikh Flexi Cap and HDFC Flexi Cap on returns, risk and cost.", gw=_found())
    assert text.startswith("Parag Parikh Flexi Cap Fund and HDFC Flexi Cap Fund are both flexi cap funds. Over five years to 24 Dec 2026, "
                           "Parag Parikh Flexi Cap Fund returned 12.3% a year and HDFC Flexi Cap Fund 18.9%")
    assert "| Parag Parikh Flexi Cap Fund | 0.3% | 11.1% | 12.3% |" in text and "| HDFC Flexi Cap Fund | 7.0% | 14.8% | 18.9% |" in text
    assert "| Median flexi cap fund | 4.9% | 11.1% | 12.2% |" in text                         # one category: one median beside both
    assert "| Parag Parikh Flexi Cap Fund | −10.0% | 44% | 0.48 | 0.68% |" in text and "| Median flexi cap fund | −16.6% |" in text
    assert "How much the two overlap is not known: FinLit doesn't hold HDFC Flexi Cap Fund's monthly portfolio yet." in text
    assert not WINNER.search(text.replace("not which will do better", ""))
    assert {s["name"].rsplit(", ", 1)[-1] for b in doc["blocks"] if b["kind"] == "sources" for s in b["items"]} == {"Parag Parikh Flexi Cap Fund", "HDFC Flexi Cap Fund"}
    assert asyncio.run(F.build(_found(), None, F.asked("Compare Mirae Asset Large Cap and ICICI Prudential Large Cap"), "x"))["blocks"][0]["text"].startswith(
        "Mirae Asset Large Cap Fund and ICICI Prudential Large Cap Fund are both large cap funds.")


def test_two_funds_of_two_categories_each_against_its_own_median():
    doc, text = run("Compare Parag Parikh Flexi Cap and HDFC Mid Cap on returns, risk and cost.", gw=_found())
    assert text.startswith("Parag Parikh Flexi Cap Fund is a flexi cap fund and HDFC Mid Cap Fund a mid cap fund: unlike funds.")
    assert "Median" not in "".join(r for r in text.splitlines() if r.startswith("|"))     # no one median for unlike funds
    assert "- HDFC Mid Cap Fund: well ahead of the median mid cap fund over five years. The median's was 15.6% a year." in text
    assert not WINNER.search(text.replace("not which will do better", ""))


def test_two_funds_both_held_show_their_overlap_by_the_one_rule():
    doc, text = run("Compare Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund on returns, risk and cost.")
    ov = asyncio.run(F.build(GW(), None, F.asked("How much do Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund overlap?"), "x"))
    assert doc["cells"]["ov"]["value"] == ov["cells"]["ov"]["value"] == 41.1 and doc["cells"]["shared"]["value"] == ov["cells"]["shared"]["value"] == 28
    chart = next(b for b in doc["blocks"] if b["kind"] == "chart")
    named = {s["id"]: s["name"] for b in doc["blocks"] if b["kind"] == "sources" for s in b["items"]}
    assert [named[i].rsplit(", ", 1)[-1] for i in chart["sources"]] == ["Parag Parikh Flexi Cap Fund", "UTI Nifty 50 Index Fund"]    # both funds
    assert "an index fund: unlike funds" in text and "| UTI Nifty 50 Index Fund | −14.7% | not worked out for an index fund | 0.05 | 0.25% |" in text
    assert "How much do Parag Parikh Flexi Cap Fund and UTI Nifty 50 Index Fund overlap?" in [i["text"] for b in doc["blocks"] if b["kind"] == "followups" for i in b["items"]]


def test_a_comparison_needs_two_different_funds_found():
    assert asyncio.run(F.build(_found(), None, F.asked("Compare HDFC Flexi Cap and HDFC Flexi Cap Fund"), "x")) is None


def test_the_comparison_shows_every_overlap_figure_the_overlap_answer_knows():
    """The coordinator, 27 Dec: both answers read holdings from the same route, so whenever the overlap answer knows a figure, the comparison
    shows the same one; with a portfolio fed for Mirae and ICICI (the fixture holds neither) both pick it up."""
    fx = copy.deepcopy(FX)
    fx["portfolio"]["118825"] = copy.deepcopy(fx["portfolio"]["122639"])
    fx["portfolio"]["120586"] = copy.deepcopy(fx["portfolio"]["120716"])
    for pair in (("Parag Parikh Flexi Cap", "UTI Nifty 50 Index Fund"), ("Mirae Asset Large Cap", "ICICI Prudential Large Cap"),
                 ("Parag Parikh Flexi Cap", "HDFC Flexi Cap"), ("Mirae Asset Large Cap", "HDFC Mid Cap")):
        ov_q, cmp_q = f"How much do {pair[0]} and {pair[1]} overlap?", f"Compare {pair[0]} and {pair[1]} on returns, risk and cost."
        ov = asyncio.run(F.build(_found(fx), None, F.asked(ov_q), ov_q))
        cmp_ = asyncio.run(F.build(_found(fx), None, F.asked(cmp_q), cmp_q))
        assert ("ov" in ov["cells"]) == ("ov" in cmp_["cells"]), pair
        if "ov" in ov["cells"]:
            assert (ov["cells"]["ov"]["value"], ov["cells"]["shared"]["value"]) == (cmp_["cells"]["ov"]["value"], cmp_["cells"]["shared"]["value"]), pair


def test_a_portfolio_read_that_fails_says_nothing_about_overlap():
    class Fails(GW):
        async def json(self, path, params=None, subject=""):
            if path.endswith("/portfolio") and "118825" in path:
                raise RuntimeError("not read")
            return await super().json(path, params, subject)
    gw = _found()
    q = "Compare Mirae Asset Large Cap and ICICI Prudential Large Cap on returns, risk and cost."
    doc = asyncio.run(F.build(Fails(gw.fx), None, F.asked(q), q))
    assert D.validate(doc) == [] and "overlap" not in D.to_text(doc).split("In falls:")[0].lower()


BANK_ON_A_FUND_PAGE = {"MFD-06", "MFD-10", "MFD-11", "MFD-12", "MFD-14", "MFD-16", "MFD-17", "MFD-18"}
BANK_ON_AN_ETF_PAGE = {"MFD-06", "ETF-07", "ETF-09"}


def test_every_fund_question_of_the_bank():
    """The coordinator, 27 Dec: every fund question of the bank. Asked on a fund's page and on an ETF's page, the ones FinLit's data answers come
    back as a valid document; ideas, sums, rankings, other markets and funds in general are left to the other answers (none is routed here)."""
    from finlit.ask import qbank
    bank = [x for x in qbank.bank()["questions"] if x["id"][:3] in ("MFD", "ETF")]
    assert len(bank) == 46
    for page, want in (("/funds/122639", BANK_ON_A_FUND_PAGE), ("/etfs/NIFTYBEES", BANK_ON_AN_ETF_PAGE)):
        got = set()
        for x in bank:
            ask = F.asked(x["question"], page=page)
            doc = asyncio.run(F.build(_found(), None, ask, x["question"])) if ask else None
            if doc is not None:
                assert D.validate(doc) == [], x["id"]
                got.add(x["id"])
        assert got == want, (page, got ^ want)


def test_a_fund_page_question_without_this_fund():
    page = "/funds/122639"
    assert F.asked("Is there an exit load, and when does it end?", page=page)["what"] == "cost"
    assert F.asked("What are the Sharpe ratio, standard deviation and maximum drawdown?", page=page)["what"] == "risk"
    for q in ("What is an exit load?", "What does maximum drawdown mean?", "What is the difference between point-to-point and rolling returns?",
              "What are smart-beta or factor ETFs (momentum, low volatility, quality)?", "How can an Indian investor buy US ETFs directly (LRS), and what does it cost?",
              "What is in this sector or thematic ETF, and how concentrated is it?", "Which categories saw the largest inflows and outflows last month?"):
        assert F.asked(q, page=page) is None, q
    assert F.asked("Is there an exit load?") is None                                           # off a fund's page: no fund


def test_exit_load_leads_and_a_long_run_sum_is_said_not_worked_out():
    _, text = run("Is there an exit load, and when does it end?", page="/funds/122639")
    assert text.startswith("Parag Parikh Flexi Cap Fund charges an exit load of up to 2% if sold within 730 days. Its Direct plan costs 0.68% a year.")
    doc, text = run("What is this fund's expense ratio, and what does it cost me over 20 years?", page="/funds/122639")
    assert text.startswith("Parag Parikh Flexi Cap Fund's Direct plan costs 0.68% a year")
    assert "no rupee sum is worked out" in text
    assert F.asked("What does a fund costing 1% cost me over 20 years?") is None                 # a sum without a fund stays the calculator's



def test_the_compare_chart_names_the_finding_only_when_it_holds_for_every_period():
    doc = asyncio.run(F.build(_found(), None, F.asked(Q := "Compare Parag Parikh Flexi Cap and HDFC Flexi Cap on returns, risk and cost."), Q))
    chart = next(b for b in doc["blocks"] if b["kind"] == "chart")
    c = doc["cells"]
    gaps = [c[f"a.r{p}"]["value"] - c[f"b.r{p}"]["value"] for p in ("1y", "3y", "5y")]
    assert all(g < 0 for g in gaps) and chart["title"] == "HDFC Flexi Cap Fund returned more over all three periods"
    doc = asyncio.run(F.build(GW(), None, F.asked(Q := "Compare Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund on returns, risk and cost."), Q))
    chart = next(b for b in doc["blocks"] if b["kind"] == "chart")
    c = doc["cells"]
    gaps = [c[f"a.r{p}"]["value"] - c[f"b.r{p}"]["value"] for p in ("1y", "3y", "5y")]
    assert chart["title"] == ("Returns side by side" if not (all(g > 0 for g in gaps) or all(g < 0 for g in gaps)) else chart["title"])
    assert D.validate(doc) == []


def _said_twice(doc):
    """Cells named more than once in a document's words (tables, charts, key figures, sources and follow-ups not counted)."""
    seen = {}

    def walk(o, where):
        if isinstance(o, dict):
            for k, v in o.items():
                if isinstance(v, str) and k in ("text", "claim", "meaning", "note", "title", "detail"):
                    for cid in re.findall(r"\{([a-z][a-z0-9_.]*)\}", v):
                        seen.setdefault(cid, []).append(where)
                elif isinstance(v, (dict, list)):
                    walk(v, where)
        elif isinstance(o, list):
            for v in o:
                walk(v, where)
    for i, b in enumerate(doc["blocks"]):
        if b.get("kind") not in ("table", "chart", "keyfigures", "sources", "followups"):
            walk(b, i)
        elif b.get("kind") == "chart" and b.get("note"):
            walk({"note": b["note"]}, i)
    return {k: v for k, v in seen.items() if len(v) > 1}


@pytest.mark.parametrize("q, page", [(q, None) for q in QUESTIONS] + [
    ("Compare Parag Parikh Flexi Cap and HDFC Flexi Cap on returns, risk and cost.", None), ("Compare Parag Parikh Flexi Cap and UTI Nifty 50 Index Fund on returns, risk and cost.", None),
    ("Is there an exit load, and when does it end?", "/funds/122639"), ("What is this fund's expense ratio, and what does it cost me over 20 years?", "/funds/122639"),
    ("What are the Sharpe ratio, standard deviation and maximum drawdown?", "/funds/122639")])
def test_no_figure_is_said_twice_and_no_table_shows_more_than_six_rows_on_auto(q, page):
    """The coordinator, 27 Dec: a figure is said once in a fund document; a table shows at most six rows on Auto; two reading notes never share a title."""
    ask = F.asked(q, page=page)
    doc = asyncio.run(F.build(_found(), None, ask, q, page=page))
    assert _said_twice(doc) == {}, q
    assert all(sum(not r.get("detail") for r in b["rows"]) <= 6 for b in doc["blocks"] if b["kind"] == "table"), q
    titles = [b.get("title") or "How to read this" for b in doc["blocks"] if b["kind"] == "howtoread"]
    assert len(titles) == len(set(titles)), q


def test_a_source_is_named_without_its_web_address():
    from finlit.ask.answerfund import FACTS_SRC, _source_name
    for held, name in (("AMFI fund performance (amfiindia.com/otherdata/fund-performance)", "AMFI fund performance"),
                       ("Mirae Asset Mutual Fund website, fund pages (miraeassetmf.co.in)", "Mirae Asset Mutual Fund website, fund pages"),
                       ("AMFI fund performance (Daily AUM, month end)", "AMFI fund performance (Daily AUM, month end)"),
                       ("https://amc.ppfas.com/", FACTS_SRC), ("", FACTS_SRC), (None, FACTS_SRC)):
        assert _source_name({"source": held}, FACTS_SRC) == name
