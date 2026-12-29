"""The coordinator (27 Dec 2026, reading the 40 FAQ leads): a Learn FAQ whose own question names a company never leads a question that names no
company. "What is the promoter holding, and how much of it is pledged?" was answered with one company's promoters (COM-30), "What guidance did
management give?" with another company's loss (EST-16). Such a question is asked back: which company. A question that names the company, or
a FAQ that names none, is answered as before. Companies, pieces and figures are invented."""
import pytest

from finlit.ask import companies, explain, ladder
from test_ladder_learn_asked import GW, piece

COMPANIES = {"Vega Glass": "VEGAGLASS", "Udaan Waste": "UDAANW", "VCEM": "VCEM", "BLS": "BLS"}


async def fake_named_in(gw, question, limit=2, skip=None):
    return [s for n, s in COMPANIES.items() if n.lower() in (question or "").lower()][:limit]


async def fake_load(gw):
    return [(companies.name_key(n) or companies.norm(n), s, False) for n, s in COMPANIES.items()], set(COMPANIES.values())


VEGA_FAQ = piece("Glass - Consumer", "Questions people ask › Who owns Vega Glass, and are promoter shares pledged?",
                 "Promoters held 61.20% on 30 Sep 2026, with none pledged; domestic institutions held 14.1%.",
                 "finlitventures.com/learn/sectors/consumer/glass#faq")
UDAAN_FAQ = piece("Waste Management", "Questions people ask › Why did Udaan Waste lose money on 21.3% revenue growth?",
                  "Its operating profit was ₹31.4 Cr against ₹32.0 Cr a year earlier, as costs rose faster than revenue and margins narrowed.",
                  "finlitventures.com/learn/sectors/services/waste#faq")
PLEDGE_FAQ = piece("Shareholding", "Questions people ask › What does a promoter pledge mean?",
                   "Promoters pledge shares as security for a loan; if the share price falls, the lender can sell them.",
                   "finlitventures.com/learn/basics/shareholding#faq")


@pytest.fixture(params=["off", "on"])
def switch(request, monkeypatch):
    monkeypatch.setattr(companies, "named_in", fake_named_in)
    monkeypatch.setattr(companies, "load", fake_load)
    if request.param == "on":
        monkeypatch.setenv(explain.ENV, "on")
    else:
        monkeypatch.delenv(explain.ENV, raising=False)


@pytest.mark.parametrize("q,p", [
    ("What is the promoter holding, and how much of it is pledged?", VEGA_FAQ),
    ("What guidance did management give for revenue and margins?", UDAAN_FAQ),
])
async def test_a_companys_faq_never_leads_a_question_that_names_no_company(switch, q, p):
    got = await ladder.no_model(GW([p]), q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "clarify" and got["text"] == ladder.WHICH_COMPANY
    assert "Vega Glass" not in got["text"] and "61.20" not in got["text"] and "Udaan" not in got["text"]


def line_of(p):
    return "- " + p["text"] + " (" + p["cite"] + ", " + p["link"] + ")"


@pytest.mark.parametrize("q,expected", [
    ("Who owns Vega Glass, and are its promoter shares pledged?", False),      # the question names that company: not asked back
    ("Is the promoter holding of Udaan Waste pledged?", False),                 # it names a company: its own reads answer it
    ("What is the promoter holding, and how much of it is pledged?", True),
])
async def test_only_a_question_naming_no_company_is_asked_back(switch, q, expected):
    assert await ladder.company_faq_lead(GW([]), ["From FinLit Learn:", line_of(VEGA_FAQ)], q, 0.0) is expected


async def test_a_faq_naming_no_company_leads_as_before(switch):
    got = await ladder.no_model(GW([PLEDGE_FAQ]), "What does it mean when promoter shares are pledged?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] != "clarify" and "security for a loan" in got["text"]


async def test_an_unreadable_company_list_keeps_the_answer(monkeypatch):
    async def broken(gw, question, limit=2, skip=None):
        raise RuntimeError("no list")
    monkeypatch.setattr(companies, "named_in", broken)
    assert await ladder.company_faq_lead(GW([]), [line_of(VEGA_FAQ)], "What is the promoter holding?", 0.0) is False


@pytest.mark.parametrize("line,asked", [
    ("- Promoters held 61.20%. (FinLit Learn: Glass › Questions people ask › Who owns Vega Glass, and are promoter shares pledged? · 18 Dec 2026, "
     "finlitventures.com/learn/sectors/consumer/glass#faq)", "Who owns Vega Glass, and are promoter shares pledged?"),
    ("- Promoters held 61.20%. (FinLit Learn: Glass › Ownership · 18 Dec 2026, finlitventures.com/learn/sectors/consumer/glass#own)", None),
    ("From FinLit Learn:", None),
    ("", None),
])
def test_the_faqs_own_question_is_read_off_its_cite(line, asked):
    assert ladder.faq_question_of(line) == asked


async def test_a_company_s_line_never_leads_a_question_that_names_no_company(switch):
    line = "- Vega Glass runs four plants and is worth ₹3,048 Cr. (FinLit Learn: Glass › Company snapshots · 18 Dec 2026, finlitventures.com/learn/x#cos)"
    other = "- Glass makers' costs follow soda ash prices. (FinLit Learn: Glass › Costs · 18 Dec 2026, finlitventures.com/learn/x#cost)"
    got, gone = await ladder.company_line_lead(GW([]), ["From FinLit Learn:", line, other], "Is the glass market open on this holiday?", 0.0)
    assert gone == [line] and got == ["From FinLit Learn:", other]
    kept, none = await ladder.company_line_lead(GW([]), ["From FinLit Learn:", line], "How did Vega Glass do?", 0.0)
    assert none == [] and kept == ["From FinLit Learn:", line]                          # the question names that company: it stands


async def test_an_industry_line_naming_its_makers_or_an_agency_sharing_a_symbol_still_leads(switch):
    cement = ("- Cement & Cement Products, profitability and margins: the operating margin of 19 cement companies was 14.4% in Jul–Sep 2026, "
              "and VCEM's slid every quarter. (FinLit Learn: Cement › Margins · 18 Dec 2026, finlitventures.com/learn/c#m)")
    got, gone = await ladder.company_line_lead(GW([]), ["From FinLit Learn:", cement], "How did the cement industry do in the latest quarter?", 0.0)
    assert gone == [] and got == ["From FinLit Learn:", cement]
    agency = ("- Four sets of official Vegaland figures show how its economy is doing: output, and jobs and prices from the BLS. "
              "(FinLit Learn: Vegaland › Economy · 18 Dec 2026, finlitventures.com/learn/v#e)")
    got, gone = await ladder.company_line_lead(GW([]), ["From FinLit Learn:", agency], "Is the Vegaland economy slowing?", 0.0)
    assert gone == [] and got == ["From FinLit Learn:", agency]
    pair = ("- **Is the Vegaland economy slowing?** Jobs figures from the BLS slowed. (FinLit Learn: Vegaland › Questions people ask › "
            "Is the Vegaland economy slowing? · 18 Dec 2026, finlitventures.com/learn/v#faq)")
    got, gone = await ladder.company_line_lead(GW([]), ["From FinLit Learn:", pair], "Which data show the Vegaland jobs market?", 0.0)
    assert gone == []                                                                    # a FAQ pair is judged by closest_on_subject, not here


def test_without_names_takes_out_only_the_names():
    assert ladder.without_names("Vega Holidays runs four parks on holiday weekends", ["vega holidays"]) == "runs four parks on holiday weekends"
    assert ladder.without_names("The BLS counts jobs", ["BLS"]) == "the counts jobs"


async def test_a_question_asking_which_companies_keeps_their_lines(switch):
    line = "- Vega Glass is the largest of the listed glass makers by market value. (FinLit Learn: Glass › Peers · 18 Dec 2026, finlitventures.com/learn/x#p)"
    got, gone = await ladder.company_line_lead(GW([]), ["From FinLit Learn:", line], "Which glass companies gained market share?", 0.0)
    assert gone == [] and got == ["From FinLit Learn:", line]
