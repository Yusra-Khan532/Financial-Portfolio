"""A fund of a group, or a company of it: the company list, the question back, the page's company, the conversation and the fund document agree."""
import asyncio
import json
import re
import time
from pathlib import Path

import pytest

from finlit import mf
from finlit.ask import answerfund, answersend, api, carryover, clarify, companies, fundnames
from finlit.mcp.gateway import ToolError

ROWS = [["HDFCBANK", "HDFC Bank Ltd"], ["HDFCLIFE", "HDFC Life Insurance Company Ltd"], ["HDFCAMC", "HDFC Asset Management Company Ltd"], ["SBIN", "State Bank of India"],
        ["SBILIFE", "SBI Life Insurance Company Ltd"], ["SBICARD", "SBI Cards and Payment Services Ltd"], ["ICICIBANK", "ICICI Bank Ltd"],
        ["ICICIPRULI", "ICICI Prudential Life Insurance Company Ltd"], ["ICICIGI", "ICICI Lombard General Insurance Company Ltd"], ["KOTAKBANK", "Kotak Mahindra Bank Ltd"],
        ["AXISBANK", "Axis Bank Ltd"], ["TCS", "Tata Consultancy Services Ltd"], ["TATASTEEL", "Tata Steel Ltd"], ["TATAPOWER", "Tata Power Company Ltd"],
        ["ABCAPITAL", "Aditya Birla Capital Ltd"], ["ABSLAMC", "Aditya Birla Sun Life AMC Ltd"], ["BAJFINANCE", "Bajaj Finance Ltd"], ["BAJAJFINSV", "Bajaj Finserv Ltd"],
        ["BAJAJ-AUTO", "Bajaj Auto Ltd"], ["M&M", "Mahindra & Mahindra Ltd"], ["M&MFIN", "Mahindra & Mahindra Financial Services Ltd"], ["TITAN", "Titan Company Ltd"]]
NAMES, SYMBOLS = companies.index_from(ROWS)
HOUSES = ("HDFC", "SBI", "ICICI", "ICICI Prudential", "Kotak", "Tata", "Aditya Birla", "Aditya Birla Sun Life", "Bajaj", "Bajaj Finserv", "Mahindra", "Mahindra Manulife", "Axis")
FUNDS = ("Flexi Cap", "Mid Cap", "Small Cap Fund", "Large Cap", "large & mid cap fund", "ELSS", "Liquid Fund", "Index Fund", "Balanced Advantage Fund", "mutual fund",
         "ETF", "direct plan", "regular plan", "Nifty 50 Index Fund", "Nifty Next 50", "Digital India Fund", "Gold ETF")


class GW:
    """The company list, and a fund search that knows the schemes given."""
    def __init__(self, *schemes, fails=False):
        self.schemes, self.fails, self.asked = schemes, fails, []

    async def json(self, path, params=None, subject=""):
        if path == "/api/stocks/search-index":
            return {"rows": ROWS}
        assert path == "/api/mf/search", path
        self.asked.append(params["q"])
        if self.fails:
            raise ToolError("Fund search is not there")
        return {"items": [{"name": n, "amc": n.split()[0] + " Mutual Fund", "variants": []} for n in self.schemes]}


@pytest.fixture(autouse=True)
def _list():
    companies._cache.update(at=time.monotonic(), names=NAMES, symbols=SYMBOLS)
    fundnames._said.clear()
    fundnames._unread.clear()
    yield
    fundnames._said.clear()
    fundnames._unread.clear()
    companies._cache.update(at=0.0, names=[], symbols=set(), codes={})


@pytest.mark.parametrize("house", HOUSES)
@pytest.mark.parametrize("fund", FUNDS)
def test_a_group_s_name_right_before_a_fund_s_words_is_a_fund(house, fund):
    for q in (f"{house} {fund}", f"What has {house} {fund} returned over five years?", f"{house.lower()} {fund.lower()} returns"):
        assert companies.find(q, NAMES, SYMBOLS, 3) == [] and companies.group_word(q, NAMES) is None, q
        assert len(fundnames.named(q)) == 1, q


@pytest.mark.parametrize("q,found", (
    ("HDFC results", ["HDFCBANK"]), ("Is HDFC a large cap?", ["HDFCBANK"]), ("Is HDFC large cap or mid cap?", ["HDFCBANK"]), ("HDFC AMC results", ["HDFCAMC"]),
    ("SBI fund raising plan", ["SBIN"]), ("How does SBI fund its loans?", ["SBIN"]), ("SBI funds raised this year", ["SBIN"]), ("SBI large cap stock", ["SBIN"]),
    ("HDFC gold loan growth", ["HDFCBANK"]), ("HDFC Nifty weight", ["HDFCBANK"]), ("Axis Bank mutual fund business", ["AXISBANK"]), ("Kotak results", ["KOTAKBANK"]),
    ("Bajaj Finserv results", ["BAJAJFINSV"]), ("Bajaj Finserv fund raising", ["BAJAJFINSV"]), ("Mahindra results", ["M&M"]), ("ICICI Prudential Life results", ["ICICIPRULI"]),
    ("Aditya Birla Capital results", ["ABCAPITAL"]), ("Tata Steel large cap", ["TATASTEEL"]), ("Compare HDFC Bank and HDFC Flexi Cap", ["HDFCBANK"])))
def test_the_company_stays_the_company(q, found):
    assert companies.find(q, NAMES, SYMBOLS, 3) == found


def test_two_companies_and_a_group_word_are_read_as_before():
    assert set(companies.find("How is HDFC doing against Kotak?", NAMES, SYMBOLS, 3)) == {"HDFCBANK", "KOTAKBANK"}
    for q in ("Tata share price", "Tata scheme of arrangement", "Is Tata a large cap?"):
        assert companies.find(q, NAMES, SYMBOLS, 3) == [] and companies.group_word(q, NAMES) == "tata", q


@pytest.mark.parametrize("q", ("Is HDFC a large cap?", "SBI fund raising plan", "How is HDFC doing against its large cap peers?", "SBI index weight", "SBI large cap stock",
                               "Is SBI a small cap?", "Tata scheme of arrangement", "How does SBI fund its loans?"))
def test_a_company_s_question_is_not_taken_by_the_fund_document(q):
    assert answerfund.names_in(q) == [] and answerfund.asked(q) is None


def test_the_fund_names_stay_whole():
    assert answerfund.names_in("Compare Parag Parikh Flexi Cap and HDFC Flexi Cap") == ["Parag Parikh Flexi Cap", "HDFC Flexi Cap"]
    assert fundnames.named("What is HDFC Flexi Cap's cost?") == ["HDFC Flexi Cap"] and fundnames.named("SBI Magnum Midcap returns") == ["SBI Magnum Midcap"]


async def test_no_question_back_for_a_fund_and_still_one_for_a_group():
    for q in ("Compare Parag Parikh Flexi Cap and HDFC Flexi Cap", "Tata Digital India Fund returns", "Bajaj Finserv Flexi Cap returns", "Aditya Birla Sun Life ELSS"):
        assert await clarify.ask_back(GW(), None, q, None) is None, q
    for q in ("Tata share price", "Tata results", "Is Tata a large cap?"):
        assert (await clarify.ask_back(GW(), None, q, None))["kind"] == "company", q


async def test_a_scheme_in_the_fund_list_settles_a_name_the_words_do_not():
    gw = GW("Tata Ethical Fund")
    assert await clarify.ask_back(gw, None, "Tata Ethical returns", None) is None and gw.asked
    assert (await clarify.ask_back(GW("Tata Ethical Fund"), None, "Tata overseas orders", None))["kind"] == "company"
    fundnames._said.clear()
    assert (await clarify.ask_back(GW(fails=True), None, "Tata Ethical returns", None))["kind"] == "company"          # the list unread: asked, as before


def test_the_house_alone_is_no_scheme():
    assert not fundnames._schemes("Bajaj Finserv", {"items": [{"name": "Bajaj Finserv Flexi Cap Fund", "amc": "Bajaj Finserv Mutual Fund"}]})


class Body:
    def __init__(self, symbol=None, history=()):
        self.symbol, self.history = symbol, [type("T", (), {"role": "user", "content": h})() for h in history]


async def test_a_fund_asked_from_a_company_s_page_is_not_about_that_company():
    until = time.monotonic() + 5
    for page in ("TCS", "HDFCBANK"):
        assert await api.subject_of(GW(), Body(page), "What has HDFC Flexi Cap returned?", "question", until) == ([], None), page
    assert await api.subject_of(GW(), Body("HDFCBANK"), "Is HDFC a large cap?", "question", until) == ([], "HDFCBANK")
    assert await api.subject_of(GW(), Body("TCS"), "SBI fund raising plan", "question", until) == (["SBIN"], None)


def test_a_follow_up_is_about_the_fund_never_the_group_s_bank():
    assert carryover.carry("And its cost?", ["What has HDFC Flexi Cap returned?"], NAMES, SYMBOLS)[0] == "And its cost? (about HDFC Flexi Cap)"
    assert "hdfc bank" in carryover.carry("And its margins?", ["HDFC results"], NAMES, SYMBOLS)[0].lower()
    q = "What about SBI Small Cap Fund?"                   # a fund of its own: nothing is borrowed
    assert carryover.carry(q, ["HDFC results"], NAMES, SYMBOLS) == (q, None)


async def test_the_fund_document_is_tried_with_no_company_named(monkeypatch):
    seen = []

    async def build(gw, pool, ask, question, page_symbol, levels, page=None):
        seen.append(ask["names"])
    monkeypatch.setattr(answersend.answerfund, "build", build)
    assert await answersend.build(GW(), "Compare Parag Parikh Flexi Cap and HDFC Flexi Cap") is None
    assert await answersend.build(GW(), "SBI Small Cap Fund returns", "TITAN") is None
    assert seen == [["Parag Parikh Flexi Cap", "HDFC Flexi Cap"], ["SBI Small Cap Fund"]]


# questions about a company, a lender's money, a broker's business or the government, with a fund's words right after a fund house's name: the ten the
# coordinator found (28 Dec 2026), then others of each cause (a verb, money, a business, a government's scheme, a size, an index, a pension fund)
COMPANY = (
    "How much did Tata fund for the EV plant?", "Did Kotak fund Paytm?", "SBI funds from deposits", "Angel One SIP registrations this quarter",
    "Angel One SIP book", "Angel One SIP count", "Angel One SIP market share", "Angel One SIP inflows", "India's Union scheme outlay",
    "Union healthcare scheme spending", "Union scheme spending this year", "Which is better, HDFC or ICICI large cap wise?", "SBI blue chip status",
    "HDFC contra asset", "Tata Technologies fund raise", "Will Tata fund the Air India losses?", "Can Bajaj fund its new plant without debt?",
    "How will Mahindra fund the EV business?", "Does Axis fund startups?", "Did HDFC fund the merger with shares?", "How much does ICICI fund through bonds?",
    "Is Tata going to fund the chip plant?", "SBI funds cost this quarter", "Kotak funds raised abroad", "SBI fund flows to agriculture",
    "HDFC funds mix of CASA and term deposits", "What is SBI's fund based income?", "Tata fund infusion in Tata Play", "ICICI fund crunch in 2008",
    "SBI scheme for farmers", "SBI gold loan scheme", "SBI senior citizen deposit scheme returns", "HDFC deposit scheme rates", "Tata EV incentive scheme",
    "Bajaj PLI scheme benefit", "Mahindra scrappage scheme", "SBI pension fund assets", "SBI staff provident fund", "Kotak venture fund",
    "ICICI private equity fund exits", "Axis alternate fund business", "HDFC mutual fund business", "Axis mutual fund market share", "ICICI mutual fund arm IPO",
    "SBI mutual fund stake sale", "Angel One SIP customers", "Shriram top 100 branches", "SBI top 100 borrowers", "HDFC arbitrage income", "SBI overnight lending",
    "Is Tata focused on EVs?", "HDFC focused strategy", "Kotak multi asset platform", "SBI small cap exposure", "ICICI mid cap lending", "Axis large cap clients",
    "HDFC tax saver FD", "SBI Nifty 50 weight", "Is Axis in the Nifty 50?", "HDFC Nifty 50 contribution", "Is Kotak Nifty 50 stock?",
    "Is SBI mid cap or large cap?", "Tata Power fund requirement", "HDFC Life fund performance", "Bajaj Finance fund cost", "SBI Cards fund raise",
    "Mahindra Logistics fund raising", "LIC fund size", "LIC scheme for women", "HDFC credit card scheme", "SBI return on funds",
    "SBI funds returns to shareholders", "HDFC index inclusion", "Tata growth plan", "HDFC direct selling agents", "SBI long term funds", "SBI short term funds",
    "Tata infrastructure spending", "Union Budget scheme outlay", "Union government infrastructure fund", "Can Tata fund both the EV and chip plants?",
    "Should HDFC fund more affordable homes?", "Has Axis funded any startup?", "How does Bajaj fund its gold loans?", "Did Mahindra fund the Meru deal in cash?",
    "Will SBI fund Adani's airport?", "Could ICICI fund a new insurance buyout?", "Must Tata fund Tata Digital's losses?", "Kotak fund based lending",
    "SBI funds from bulk deposits", "HDFC funds cost after the merger", "Axis funds deployed in retail loans", "Bajaj funds borrowed through NCDs",
    "Angel One SIP volume growth", "Angel One SIP accounts added last quarter", "Shriram scheme for truck owners", "SBI scheme for MSME borrowers",
    "LIC scheme sales in rural India", "Tata scheme for employees", "Mahindra scheme of amalgamation", "Union scheme for semiconductor makers",
    "Union infrastructure scheme and L&T", "Union pharma scheme and Sun Pharma", "Is ICICI large cap or mid cap?", "Is Bajaj focused on lending?",
    "HDFC large cap index inclusion", "Kotak mid cap clients", "SBI small cap loan book", "Axis blue chip customers", "Tata blue chip reputation",
    "Mahindra contra entry in the accounts", "SBI arbitrage between deposit and lending rates", "ICICI overnight borrowing from RBI", "HDFC multi asset lending",
    "SBI top 100 defaulters", "HDFC Nifty 50 share", "SBI Nifty contribution this year", "Axis tax saver deposit rate", "HDFC pension fund AUM",
    "SBI provident fund liability", "Kotak infrastructure fund raise", "Tata Steel fund raising", "HDFC Bank fund cost", "ICICI mutual fund business profit",
    "SBI mutual fund arm valuation", "Tata mutual fund stake in the group",
)


COMPANY += ("Kotak growth and value creation", "HDFC liquid assets ratio", "Kotak dynamic pricing", "HDFC PSU loans", "SBI green fund for solar projects",
            "Tata innovation fund for startups", "HDFC index weight in Sensex", "Is HDFC blue chip?", "Did Tata fund returns to shareholders?", "Union gold bond scheme")


@pytest.mark.parametrize("q", COMPANY)
def test_a_company_s_words_are_never_taken_for_a_fund(q):
    assert fundnames.named(q) == [] and answerfund.names_in(q) == [] and answerfund.asked(q) is None
    assert fundnames.without(q) == q                       # the company list reads every word


@pytest.mark.parametrize("q,found", (
    ("Did Kotak fund Paytm?", ["KOTAKBANK"]), ("SBI funds from deposits", ["SBIN"]), ("SBI blue chip status", ["SBIN"]), ("HDFC contra asset", ["HDFCBANK"]),
    ("Which is better, HDFC or ICICI large cap wise?", ["HDFCBANK", "ICICIBANK"]), ("Can Bajaj Finance fund its growth?", ["BAJFINANCE"]), ("Will Mahindra fund the EV business?", ["M&M"])))
def test_the_company_is_found_there(q, found):
    assert set(companies.find(q, NAMES, SYMBOLS, 3)) == set(found)


# every scheme name of these groups the repository holds (fund data, fixtures and code)
SCHEMES = json.loads((Path(__file__).parent / "fixtures" / "group_scheme_names.json").read_text())["names"]


@pytest.mark.parametrize("ask", ("{}", "How did {} do last year?", "What are the returns of {}?", "{} nav"))
def test_the_real_scheme_names_are_read_whole(ask):
    left = [n for n in SCHEMES if fundnames.named(ask.format(n)) != [n]]
    assert len(SCHEMES) > 160 and left == ["Kotak Manufacture in India Fund"]          # "in": the one the words do not settle


@pytest.mark.parametrize("q,name", (
    ("How did Aditya Birla Sun Life Frontline Equity Fund do?", "Aditya Birla Sun Life Frontline Equity Fund"), ("Union Flexi Cap", "Union Flexi Cap"),
    ("Union Small Cap Fund", "Union Small Cap Fund"), ("HDFC fund returns", "HDFC fund"), ("How do I invest in SBI fund?", "SBI fund"), ("Is SBI small cap good?", "SBI small cap"),
    ("How has HDFC Small Cap done over 5 years?", "HDFC Small Cap"), ("HDFC Mid Cap on returns and cost", "HDFC Mid Cap"), ("HDFC Nifty 50 Index returns", "HDFC Nifty 50 Index"),
    ("HDFC Defence Fund growth", "HDFC Defence Fund"), ("What is HDFC's Flexi Cap Fund's cost?", "HDFC's Flexi Cap Fund")))
def test_a_fund_asked_about_is_still_a_fund(q, name):
    assert fundnames.named(q) == [name]


@pytest.mark.parametrize("house", HOUSES)
def test_a_bare_fund_scheme_or_sip_is_a_fund_only_where_the_question_speaks_of_one(house):
    for word in ("fund", "funds", "scheme", "SIP"):
        assert fundnames.named(f"{house} {word} returns") == [f"{house} {word}"] and fundnames.named(f"{house} {word}") == [], word


@pytest.mark.parametrize("text", ("hdfc large ", "hdfc nifty 50 index ", "hdfc digital ", "hdfc a b c d e f g h ", "kotak ", "hdfc" + " " * 300, "aditya birla sun ", "union scheme ", "a-", "hdfc's "))
def test_a_question_s_length_costs_no_more_than_its_length(text):
    def cost(n):
        s, best = (text * (n // len(text) + 1))[:n], 9.0
        for _ in range(3):
            began = time.perf_counter()
            fundnames._tries(s), fundnames.spans(s), fundnames.about_company(s, 0, 20)
            best = min(best, time.perf_counter() - began)
        return best
    assert cost(1000) < 0.25                               # the longest question the box takes
    assert cost(32000) < 40 * cost(4000) + 0.5             # eight times the length, never sixty-four times the time


def test_a_name_with_brackets_is_read_at_once():
    assert answerfund._tokens("HDFC Mid Cap Fund (erstwhile HDFC Mid-Cap Opportunities Fund)") == answerfund._tokens("HDFC Mid Cap Fund")
    began = time.monotonic()
    answerfund._tokens("(" * 100000)
    assert time.monotonic() - began < 1


def test_a_long_question_is_read_at_once():
    began = time.monotonic()
    for s in ("hdfc " + "digital india " * 5000, "hdfc " * 8000, "hdfc nifty 50 " * 3000, "hdfc" + " " * 20000):
        fundnames.spans(s), fundnames._tries(s)
    assert time.monotonic() - began < 3


_HOUSE = re.compile(r"ICICI Prudential|ICICI Pru|Aditya Birla Sun Life|Bajaj Finserv|Mahindra Manulife|\w+")


class Listed(GW):
    index = mf.SearchIndex([(i, n, _HOUSE.match(n).group(0) + " Mutual Fund") for i, n in enumerate(SCHEMES)])

    async def json(self, path, params=None, subject=""):
        if path != "/api/mf/search" or self.fails:
            return await super().json(path, params, subject)
        assert 1 <= params["limit"] <= mf.SEARCH_FUNDS_MAX and 2 <= len(params["q"]) <= 80          # what the route takes
        self.asked.append(params["q"])
        return {"items": [{"name": SCHEMES[c], "amc": _HOUSE.match(SCHEMES[c]).group(0) + " Mutual Fund", "variants": []}
                          for c in (self.index.search(params["q"]) or [])[:params["limit"]]]}


def _short(name):
    return re.sub(r"\s+Fund$", "", name)


@pytest.mark.parametrize("write", (str, _short, lambda n: f"What are the returns of {n}?", lambda n: _short(n) + " returns", lambda n: _short(n).lower() + " nav"),
                         ids=("whole", "no fund", "asked", "returns", "lower"))
async def test_no_scheme_of_a_group_is_read_as_its_company(write):
    wrong = [write(n) for n in SCHEMES if await companies.named_in(Listed(), write(n), 3) or companies.group_word(write(n), NAMES)]
    assert len(SCHEMES) > 160 and wrong == []


@pytest.mark.parametrize("q,found", (
    ("SBI index weight", ["SBIN"]), ("HDFC Bank fund cost", ["HDFCBANK"]), ("Did Kotak fund Paytm?", ["KOTAKBANK"]), ("SBI funds from deposits", ["SBIN"]), ("HDFC Nifty weight", ["HDFCBANK"]), ("SBI weight in Nifty Bank ETF", ["SBIN"]), ("HDFC Bank", ["HDFCBANK"]), ("HDFC dividend returns", ["HDFCBANK"]),
    ("SBI five year returns", ["SBIN"]), ("What are SBI long term borrowings?", ["SBIN"]), ("HDFC housing loans", ["HDFCBANK"]), ("HDFC defence lending", ["HDFCBANK"]),
    ("Kotak pioneer branches", ["KOTAKBANK"]), ("ICICI Prudential Life", ["ICICIPRULI"]), ("Tata Power returns", ["TATAPOWER"]), ("Kotak results", ["KOTAKBANK"]),
    ("Is HDFC a large cap?", ["HDFCBANK"]), ("SBI fund raising plan", ["SBIN"]), ("Compare HDFC Bank with Kotak Emerging Equity", ["HDFCBANK"])))
async def test_with_the_fund_list_read_the_company_stays_the_company(q, found):
    assert await companies.named_in(Listed(), q, 3) == found


async def test_a_group_s_company_question_still_asks_back_with_the_list_read():
    for q in ("Tata Consumer", "Tata Consumer returns", "Tata share price"):
        assert (await clarify.ask_back(Listed(), None, q, None))["kind"] == "company", q


async def test_the_list_unread_or_slow_reads_as_before(monkeypatch):
    assert await companies.named_in(Listed(fails=True), "Kotak Emerging Equity", 3) == ["KOTAKBANK"] and not fundnames._said
    monkeypatch.setattr(fundnames, "SECONDS", 0.01)

    class Slow(Listed):
        async def json(self, path, params=None, subject=""):
            if path == "/api/mf/search":
                await asyncio.sleep(1)
            return await super().json(path, params, subject)
    assert await companies.named_in(Slow(), "Kotak Emerging Equity", 3) == ["KOTAKBANK"] and not fundnames._said


async def test_a_name_is_looked_up_once_and_only_where_a_company_would_be_read():
    gw = Listed()
    await companies.named_in(gw, "Kotak Emerging Equity", 3)
    n = len(gw.asked)
    await companies.named_in(gw, "What is Kotak Emerging Equity's cost?", 3)
    assert n and len(gw.asked) == n
    for q in ("HDFC Flexi Cap returns", "What is an expense ratio?", "HDFC results"):
        await companies.named_in(gw, q, 3)
    assert len(gw.asked) == n


async def test_a_settled_name_reaches_the_fund_document_and_the_conversation():
    await fundnames.settle(Listed(), "Kotak Emerging Equity returns")
    assert answerfund.names_in("Kotak Emerging Equity returns") == ["Kotak Emerging Equity"]
    assert carryover.carry("And its cost?", ["Kotak Emerging Equity returns"], NAMES, SYMBOLS)[0] == "And its cost? (about Kotak Emerging Equity)"


@pytest.mark.parametrize("q", COMPANY)
async def test_the_fund_list_never_takes_a_company_s_question(q):
    await fundnames.settle(Listed(), q)
    assert fundnames.named(q) == [] and answerfund.names_in(q) == []


def test_another_house_s_scheme_settles_nothing():
    found = {"items": [{"name": "Tata Ethical Fund", "amc": "Tata Mutual Fund"}]}
    assert fundnames._schemes("tata ethical", found) and not fundnames._schemes("kotak ethical", found) and not fundnames._schemes("tata mutual fund", found)


# ------------------------------------------------------------------- a company's measure that schemes are also called (the coordinator, 28 Dec 2026)
MEASURED = GW("HDFC Dividend Yield Fund", "LIC MF Dividend Yield Fund", "UTI Dividend Yield Fund", "ICICI Dividend Yield Fund", "HDFC Value Fund", "HDFC Equity Savings Fund", "SBI Equity Savings Fund",
              "HDFC Credit Risk Debt Fund", "HDFC Defence Fund", "Kotak Emerging Equity Fund")


@pytest.mark.parametrize("q", (
    "LIC dividend yield", "LIC dividend yield 2026", "UTI dividend yield", "HDFC dividend yield", "What is HDFC dividend yield?", "what's the hdfc dividend yield", "HDFC dividend yield now",
    "HDFC dividend yield vs ICICI dividend yield", "HDFC dividend yield FY26", "HDFC value", "HDFC equity savings", "SBI equity savings", "HDFC credit risk", "HDFC short term debt",
    "HDFC dividend yield and returns on equity", "HDFC dividend yield and promoter holdings"))
async def test_a_company_s_measure_is_the_company_s_with_the_list_read_or_not(q):
    for _ in range(2):                                     # the second time with what the list said kept
        await fundnames.settle(MEASURED, q)
        assert fundnames.named(q) == [] and fundnames.from_list(q) == [] and answerfund.names_in(q) == [], q
    if q.lower().find("hdfc") >= 0:
        assert "HDFCBANK" in await companies.named_in(MEASURED, q, 3)


@pytest.mark.parametrize("q", (
    "HDFC Dividend Yield Fund", "HDFC Dividend Yield returns", "HDFC Dividend Yield 5 year returns", "HDFC Dividend Yield NAV", "HDFC Dividend Yield expense ratio", "What is the NAV of HDFC Dividend Yield?",
    "What has HDFC Dividend Yield returned?", "SIP in HDFC Dividend Yield", "HDFC Equity Savings Fund", "HDFC Equity Savings returns", "SBI Equity Savings NAV", "HDFC Value returns",
    "HDFC Defence", "Kotak Emerging Equity"))
async def test_a_fund_s_own_word_makes_it_the_fund(q):
    assert await companies.named_in(MEASURED, q, 3) == [] and len(fundnames.named(q)) == 1, q
    assert len(answerfund.names_in(q)) == 1 and answerfund.names_in("LIC MF Dividend Yield") == ["LIC MF Dividend Yield"]          # "LIC MF" is only a fund house


async def test_a_list_that_fails_or_is_slow_is_waited_for_once(monkeypatch):
    class Slow(GW):
        async def json(self, path, params=None, subject=""):
            if path == "/api/mf/search":
                self.asked.append(params["q"])
                await asyncio.sleep(1)
            return await super().json(path, params, subject)
    monkeypatch.setattr(fundnames, "SECONDS", 0.01)
    for gw in (GW(fails=True), Slow("Kotak Emerging Equity Fund")):
        fundnames._unread.clear()
        for q in ("Kotak Emerging Equity", "Kotak Emerging Equity", "What is Kotak Emerging Equity's cost?", "HDFC Defence"):          # and no other name in the same seconds
            assert len(await companies.named_in(gw, q, 3)) == 1
        assert len(gw.asked) == 1
    now = time.monotonic()
    monkeypatch.setattr(fundnames.time, "monotonic", lambda: now + fundnames.REST + 1)
    gw = GW("Kotak Emerging Equity Fund", "HDFC Defence Fund")
    assert await companies.named_in(gw, "HDFC Defence", 3) == [] and await companies.named_in(gw, "Kotak Emerging Equity", 3) == ["KOTAKBANK"]          # another name after five seconds, that one after a minute
    monkeypatch.setattr(fundnames.time, "monotonic", lambda: now + fundnames.UNREAD + 1)
    assert await companies.named_in(gw, "Kotak Emerging Equity", 3) == []


async def test_a_caller_whose_own_time_runs_out_is_not_made_to_wait_again():
    class Never(GW):
        async def json(self, path, params=None, subject=""):
            if path == "/api/mf/search":
                self.asked.append(params["q"])
                await asyncio.sleep(9)
            return await super().json(path, params, subject)
    gw = Never()
    with pytest.raises(asyncio.TimeoutError):
        await asyncio.wait_for(fundnames.settle(gw, "Kotak Emerging Equity"), 0.01)
    await fundnames.settle(gw, "Kotak Emerging Equity")
    assert len(gw.asked) == 1
