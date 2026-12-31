"""The coordinator (27 Dec 2026, WRITER's run of the composed answers): the answer's first line must speak of what was asked. When the question
names a particular subject (a country, a regulator, a scheme: particular()) and the line that would lead is an open-search Learn line that does
not name it, the Learn lines that do not name it are left out: one that names it leads, and with none the reply is the honest one with the
nearest page. The worst reply a member got: "How is the People's Bank of China easing policy?" led by Indian small-finance-bank rules. Learn
pieces and figures are invented."""
import pytest

from finlit.ask import explain, ladder
from test_ladder_learn_asked import GW, piece

SFB = piece("Other Bank", "Policy and regulation", "Udaan Small Finance Bank's licence rules changed on 3 Dec 2026 and its repo rate rose to 6.00%.",
            "finlitventures.com/learn/sectors/financial-services/banks/other-bank#policy")
STEEL = piece("Ferrous Metals", "Demand", "India used 99.4 Mt of finished steel in Apr–Oct 2026, 7.5% more than a year earlier.",
              "finlitventures.com/learn/sectors/metals-mining/ferrous-metals#demand")
EURO = piece("Euro area", "Projections", "The European Commission projects euro area growth of 1.2% in 2026 and 2027.",
             "finlitventures.com/learn/economy/euro-area#proj")
RBI = piece("Inflation", "RBI projections", "The RBI expects inflation of 6.1% in Oct–Mar and growth of 7.5% for the year.",
            "finlitventures.com/learn/economy/inflation#rbi")
GSEC = piece("Bonds", "Questions people ask", "State loans yield 0.4 points more than G-secs of the same maturity in Dec 2026.",
             "finlitventures.com/learn/economy/bonds#faq")


@pytest.fixture
def switch(monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")


@pytest.mark.parametrize("q,p", [
    ("How is the People's Bank of China easing policy, and what tools does it use?", SFB),
])
async def test_a_lead_that_does_not_name_the_subject_asked_about_gives_the_honest_reply(switch, q, p):
    got = await ladder.no_model(GW([p]), q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert p["text"] not in got["text"], got["text"]
    assert got["rung"] == "have" and pages_on_subject(got, q)                # the honest reply, its pages on the subject only


async def test_the_pack_s_own_faq_answers_where_the_search_line_is_off_the_subject(switch):
    # #2900 (the coordinator's H1 rule): the Learn pack holds an FAQ written for this very question, so it answers in place of the
    # off-subject search line; the invented line is never shown
    q = "How do Chinese steel exports affect Indian steel prices and companies?"
    got = await ladder.no_model(GW([STEEL]), q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert STEEL["text"] not in got["text"], got["text"]
    assert got["rung"] == "data" and got["text"].startswith("Cheap Chinese steel exports pull down world steel prices")
    assert "› Questions people ask › How do Chinese steel exports affect Indian steel prices and companies?" in got["text"]


async def test_a_line_naming_the_subject_leads_and_the_one_that_does_not_goes(switch):
    q = "What did the RBI project for growth and inflation in its latest policy?"
    got = await ladder.no_model(GW([EURO, RBI]), q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "The RBI expects inflation of 6.1%" in got["text"]
    assert "European Commission" not in got["text"]


def test_names_particular_keeps_a_hyphened_name_and_a_plural():
    q = "What are state development loans, and why do they yield more than G-secs?"
    line = "- " + GSEC["text"] + " (FinLit Learn: Bonds › Questions people ask · 18 Dec 2026, finlitventures.com/learn/economy/bonds#faq)"
    assert ladder.names_particular(q, line)
    assert ladder.names_particular("How does the RBI set rates?", "- The RBI's MPC meets six times a year.")
    assert not ladder.names_particular("How does the RBI set rates?", "- The Fed meets eight times a year. (FinLit Learn: RBI › x · 1 Dec 2026, y)")
    assert ladder.names_particular("How do interest rates work?", "- Anything at all.")          # no particular subject: no test


LEARN = " (FinLit Learn: Other Bank › Policy · 18 Dec 2026, finlitventures.com/learn/x#p)"


@pytest.mark.parametrize("lines, why", [
    (["From FinLit Learn:", "- China's central bank cut its rate to 3.0% in Dec 2026." + LEARN], "the lead names the subject"),
    (["- When China eases, steel makers tend to export less (driver library).", "From FinLit Learn:", "- Udaan Bank's rate rose to 6.0%." + LEARN],
     "another read names the subject"),
])
def test_a_lead_naming_the_subject_or_an_answer_whose_other_read_does_is_left_as_it_is(lines, why):
    q = "How is the People's Bank of China easing policy?"
    assert ladder.particular_lead(lines, [("search_documents", {"query": q})], q) == (lines, []), why


def test_no_open_search_an_industry_doc_or_the_switch_off_leaves_the_lines(monkeypatch):
    q = "How is the People's Bank of China easing policy?"
    lines = ["From FinLit Learn:", "- Udaan Bank's rate rose to 6.0%." + LEARN]
    assert ladder.particular_lead(lines, [("get_company_card", {"symbol": "X"})], q) == (lines, [])
    assert ladder.particular_lead(lines, [("search_documents", {"query": q, "industry_doc": "banks"})], q) == (lines, [])
    monkeypatch.setenv(ladder.ON_TOPIC_ENV, "off")
    assert ladder.particular_lead(lines, [("search_documents", {"query": q})], q) == (lines, [])
    monkeypatch.delenv(ladder.ON_TOPIC_ENV)
    kept, gone = ladder.particular_lead(lines, [("search_documents", {"query": q})], q)
    assert gone == [lines[1]] and not any(x.startswith("- ") for x in kept)


# The coordinator's second narrow rule (27 Dec 2026, MFD-23): an asked attribute of a closed list that no line read speaks of
TAXQ = "How are equity and debt mutual funds taxed now?"
FLOWS = piece("Mutual fund flows", "Questions people ask", "Equity funds took in a net ₹6,929 Cr in November 2026, down 79% from October.",
              "finlitventures.com/learn/economy/mf-flows#faq")
TAXED = piece("Fund taxation", "How funds are taxed", "Debt fund gains are taxed at the slab rate; equity fund gains held over a year are taxed "
              "at 12.5% above ₹1.25 lakh a year.",
              "finlitventures.com/learn/economy/fund-tax#tax")


@pytest.fixture
def no_tax_row(monkeypatch):
    """The Learn pack as it was before AI-CONTENT's batch 17 (#2912) added "How are mutual funds taxed?": these two tests read the lines
    given, with no row of the pack on the asked tax."""
    held = ladder._pack_faqs()
    monkeypatch.setattr(ladder, "_pack_faqs", lambda: tuple(f for f in held if f[3] != "How are mutual funds taxed?"))


async def test_an_asked_tax_that_no_line_speaks_of_gives_the_honest_reply(switch, no_tax_row):
    got = await ladder.no_model(GW([FLOWS]), TAXQ, intro=ladder.DATA_INTRO_NO_MODEL)
    assert FLOWS["text"] not in got["text"] and got["rung"] == "have" and pages_on_subject(got, TAXQ)


async def test_a_line_on_the_asked_tax_is_answered_as_before(switch, no_tax_row):
    got = await ladder.no_model(GW([TAXED]), TAXQ, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and "taxed at 12.5%" in got["text"]


async def test_with_the_pack_s_own_row_on_the_tax_that_row_answers(switch):
    got = await ladder.no_model(GW([FLOWS]), TAXQ, intro=ladder.DATA_INTRO_NO_MODEL)    # batch 17's "How are mutual funds taxed?" (#2912)
    assert FLOWS["text"] not in got["text"] and got["rung"] == "data" and "Mutual fund gains are taxed when units are redeemed" in got["text"]


@pytest.mark.parametrize("q, key", [
    ("How are equity and debt mutual funds taxed now?", "tax"), ("What is the minimum investment for PMS and AIFs in India?", "minimum investment"),
    ("What fees does a PMS charge?", "fee"), ("What is the lock-in for ELSS funds?", "lock-in"), ("What is the Nifty lot size now?", "lot size"),
    ("Who can open an NPS account, and is an NRI eligible?", "eligibility"), ("What penalty applies for a late ITR?", "penalty"),
    ("What tariff does the US charge on Indian textiles now?", None),                      # "charge" the verb asks no fee
    ("How do I switch from a regular plan to a direct plan, and is it taxed?", None),      # the tax is the later part of two asks
    ("How often should I rebalance, and what does it cost in tax?", None),
    ("What is the repo rate now?", None),
])
def test_the_closed_list_of_asked_attributes(q, key):
    assert ladder.asked_attribute(q) == key


@pytest.mark.parametrize("line", [
    "- The EU's carbon border charge on steel rises in 2027.",          # a tax said as a charge, levy, duty or tariff speaks of it
    "- Gains are taxed at the slab rate.", "- STCG applies under a year.",
])
def test_a_line_naming_the_tax_or_what_it_is_said_as_keeps_the_answer(line):
    q = "What does the EU's carbon border tax mean for steel exporters?"
    lines = ["From FinLit Learn:", line + " (FinLit Learn: Steel › Rules · 18 Dec 2026, finlitventures.com/learn/x#r)"]
    assert ladder.attribute_unheld(lines, [("search_documents", {"query": q})], q) == (lines, [])


def test_a_not_held_line_never_counts_as_speaking_of_the_attribute():
    q = "Compare a bank fixed deposit, a corporate bond and a debt fund after tax."
    lines = ["- Taxes and duties: FinLit's file holds no official figures on taxes.", "- 12 terms used in this report. (FinLit Learn: Banks › Terms · 18 Dec 2026, x)"]
    kept, gone = ladder.attribute_unheld(lines, [("search_documents", {"query": q})], q)
    assert gone == [lines[1]] and kept == [lines[0]]


# WRITER's cause A: a sector report's glossary block leads only a question that names its sector
HFC_TERMS = ("- 12 terms used in this report, in plain words. Housing finance company (HFC) A lender registered with the RBI. "
             "(FinLit Learn: Housing Finance Company › The terms used here · 18 Dec 2026, finlitventures.com/learn/sectors/hfc?view=full#gloss)")
RATES = ("- **How do repo cuts reach loan rates?** Loans linked to the repo rate reset at the next reset date, within three months. "
         "(FinLit Learn: RBI monetary policy › Questions people ask · 18 Dec 2026, finlitventures.com/learn/economy/rbi-policy#faq)")


def test_a_sector_glossary_block_never_leads_a_question_that_does_not_name_its_sector():
    q = "How quickly do repo rate cuts reach home-loan and deposit rates?"
    used = [("search_documents", {"query": q})]
    kept, gone = ladder.sector_terms_lead(["From FinLit Learn:", HFC_TERMS], used, q)
    assert gone == [HFC_TERMS] and not any(x.startswith("- ") for x in kept)          # the honest reply follows
    kept, gone = ladder.sector_terms_lead(["From FinLit Learn:", HFC_TERMS, RATES], used, q)
    assert gone == [HFC_TERMS] and kept[-1] == RATES                                   # the line on the point leads


def test_a_sector_glossary_block_leads_its_own_sectors_question_and_a_lead_on_the_point_is_left():
    used = [("search_documents", {"query": "x"})]
    q = "What terms should I know before reading a housing finance company's report?"
    assert ladder.sector_terms_lead(["From FinLit Learn:", HFC_TERMS], used, q) == (["From FinLit Learn:", HFC_TERMS], [])
    q2 = "How quickly do repo rate cuts reach home-loan rates?"
    assert ladder.sector_terms_lead(["From FinLit Learn:", RATES, HFC_TERMS], used, q2) == (["From FinLit Learn:", RATES, HFC_TERMS], [])


def test_a_question_naming_a_company_keeps_a_sector_glossary_block():
    q = "How quickly do repo rate cuts reach Udaan Housing Finance's loan rates?"
    lines = ["From FinLit Learn:", HFC_TERMS]
    assert ladder.sector_terms_lead(lines, [("search_documents", {"query": q})], q, named="UDAAN Udaan Housing") == (lines, [])


def pages_on_subject(got, question):
    """The honest reply's pages (the coordinator, 27 Dec 2026): with the explained answers on, only pages on the question's subject (a
    company's own page aside), never the bare Learn index; with them off, the nearest Learn page as before."""
    from finlit.ask import explain as _ex
    from finlit.ask.asksubject import speaks_of_question, subject
    pages = got.get("pages") or []
    if not _ex.on():
        return "/learn" in str(pages)
    subj = subject(question)
    return all(x["to"].startswith("/stocks/") or (subj and speaks_of_question(x["label"], question, subj)) for x in pages) and \
        not any(x["to"] == "/learn" for x in pages) and "could not read it just now" not in got["text"]
