"""A fund of a group, or a company of it: the company list, the question back, the page's company, the conversation and the fund document agree."""
import time

import pytest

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
         "scheme", "ETF", "SIP", "direct plan", "regular plan", "Nifty 50 Index Fund", "Nifty Next 50", "Digital India Fund", "Gold ETF")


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
    yield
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
    assert (await clarify.ask_back(GW(fails=True), None, "Tata Ethical returns", None))["kind"] == "company"          # the list unread: asked, as before


def test_the_house_alone_is_no_scheme():
    assert not fundnames.listed("Bajaj Finserv", {"items": [{"name": "Bajaj Finserv Flexi Cap Fund", "amc": "Bajaj Finserv Mutual Fund"}]})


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


def test_a_name_with_brackets_is_read_at_once():
    assert answerfund._tokens("HDFC Mid Cap Fund (erstwhile HDFC Mid-Cap Opportunities Fund)") == answerfund._tokens("HDFC Mid Cap Fund")
    began = time.monotonic()
    answerfund._tokens("(" * 100000)
    assert time.monotonic() - began < 1


def test_a_long_question_is_read_at_once():
    began = time.monotonic()
    for s in ("hdfc " + "digital india " * 5000, "hdfc " * 8000, "hdfc nifty 50 " * 3000, "hdfc" + " " * 20000):
        fundnames.spans(s), fundnames.maybe(s)
    assert time.monotonic() - began < 3
