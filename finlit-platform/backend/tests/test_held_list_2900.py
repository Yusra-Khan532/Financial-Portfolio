"""The coordinator's #2900 list (28 Dec 2026, the second #2873 review), each point against the real Learn pack and Glossary, with the
coordinator's wording and wordings of our own."""
import datetime as real_dt
from datetime import date
from types import SimpleNamespace

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answergeneral as G
from finlit.ask import ladder
from finlit.ask.asksubject import head_noun


@pytest.fixture(autouse=True)
def _explained(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")         # #2900's rules run with the explained answers on only (the coordinator's ruling, 28 Dec 2026)


def _on(monkeypatch, day: date) -> None:
    """ladder's own "today" is `day`: a wording such as "last month" is read by the date, the held rows are about fixed months."""
    class Day(date):
        @classmethod
        def today(cls):
            return cls(day.year, day.month, day.day)
    monkeypatch.setattr(ladder, "_dt", SimpleNamespace(**{**vars(real_dt), "date": Day}))


# 1. "What is a good debt to equity ratio?" missed its own row (B78: "What should a company's debt-to-equity be, and how do CFOs decide?")
@pytest.mark.parametrize("q", ["What is a good debt to equity ratio?", "What is an ideal debt to equity ratio?",
                               "What is a healthy debt-to-equity ratio?"])
def test_a_judged_ratio_is_answered_by_its_own_faq(q):
    got = ladder.pack_answer(q)
    assert got and "What should a company's debt-to-equity be" in got[1] and "There is no single right debt-to-equity ratio" in got[1]


def test_debt_to_equity_is_one_thing_and_risks_to_the_economy_stay_risks():
    assert head_noun("What is a good debt to equity ratio?") == "debt-to-equity"
    assert head_noun("What is the price to book ratio?") == "price-to-book"
    assert head_noun("What are the biggest risks to the global economy right now?") == "risks"


# 2. Rights issue v bonus issue: both meanings side by side, in every wording
@pytest.mark.parametrize("q", ["What is the difference between a rights issue and a bonus issue?", "Rights issue vs bonus issue?",
                               "How is a rights issue different from a bonus issue?"])
def test_rights_and_bonus_issue_side_by_side(q):
    text = D.to_text(G.meanings_document(q))
    assert text.startswith("Rights issue: An offer to existing shareholders")
    assert "Bonus issue: Free extra shares given to existing shareholders in a fixed ratio, such as 1:1" in text
    assert "FinLit holds no text comparing them." in text


# 3. "the coupon of a bond": the Glossary's meaning, never another question's yield sum
@pytest.mark.parametrize("q", ["What is the coupon of a bond?", "What is the coupon on a bond?"])
def test_the_coupon_of_a_bond_is_the_coupon_rate_meaning(q):
    text = D.to_text(G.meanings_document(q))
    assert text.startswith("Coupon rate: The fixed annual interest rate a bond pays on its face value.")
    ytm = {"role": "lead", "kind": "formula", "text": "Yield to maturity is the yearly rate y at which the bond's remaining payments, "
           "discounted, equal its price. More follows.",
           "question": "What is the yield to maturity of a bond priced at 98 with a 7% coupon and 5 years left?"}
    assert G._lead_is_another_thing(q, [ytm])
    coupon = {**ytm, "text": "A coupon is the fixed interest a bond pays each year on its face value."}
    assert not G._lead_is_another_thing(q, [coupon])                  # a lead that names the coupon stands


# 4. After "could not read ... right now", no "12 terms used in this report" line, nor a line without the measure asked
FAILED = "- FinLit could not read the Nifty Bank's valuation right now, so no P/B is given; nothing is guessed. Ask again in a few minutes."
TERMS = ("- 12 terms used in this report, from net interest margin to expected credit loss. (FinLit Learn: Banks › The terms used here · "
         "28 Dec 2026, finlitventures.com/learn/sectors/financial-services/banks#terms)")
CREDIT = ("- Bank credit grew 19.3% in the year to 15 Nov 2026 and deposits 16.4%. (FinLit Learn: Banks › Credit · 28 Dec 2026, "
          "finlitventures.com/learn/sectors/financial-services/banks#credit)")
PB = ("- The Nifty Bank traded at a P/B of 2.4 at the end of November 2026. (FinLit Learn: Banks › Valuation · 28 Dec 2026, "
      "finlitventures.com/learn/sectors/financial-services/banks#val)")


def test_after_a_failed_read_only_lines_on_the_measure_stay():
    assert ladder.after_failed_read([FAILED, "", "From FinLit Learn:", TERMS, CREDIT]) == [FAILED, ""]
    assert ladder.after_failed_read([FAILED, "", "From FinLit Learn:", TERMS, PB]) == [FAILED, "", "From FinLit Learn:", PB]
    assert ladder.after_failed_read(["From FinLit Learn:", TERMS]) == ["From FinLit Learn:", TERMS]      # no failed read: as before


# 6. The promoter pledge limit: never one company's holdings, never "the limit" alone, never a page that only shares "limit"
OPALA = ("- Promoters held 66.51% on 30 Sep 2026, with none pledged. (FinLit Learn: Glass › Questions people ask › Who owns La Opala, "
         "and are promoter shares pledged? · 22 Dec 2026, finlitventures.com/learn/sectors/glass#faq)")


@pytest.mark.parametrize("q", ["What is the limit on promoter pledging?", "Is there a cap on promoter pledge?"])
def test_one_companys_faq_never_leads_a_general_question(q):
    assert ladder.subject_gate(["From FinLit Learn:", OPALA], q)[0] == []


def test_the_limit_keeps_what_it_is_on():
    assert ladder.asked_subject("What is the limit on promoter pledging?") == "the limit on promoter pledging"
    assert ladder.found_on_pages("What is the limit on promoter pledging?", "the limit") is None
    assert "Basket" not in D.to_text(G.honest("What is the limit on promoter pledging?"))


# 7. "Is the fund manager important?": no line on how many fund houses there are
SEBI = ("- SEBI counted 54 registered mutual funds at 31 Mar 2026. (FinLit Learn: Asset Management Company › The industry · 22 Dec 2026, "
        "finlitventures.com/learn/sectors/financial-services/asset-management#ind)")


@pytest.mark.parametrize("q", ["Is the fund manager important?", "Does the fund manager matter?", "How important is a fund manager?"])
def test_a_page_title_alone_never_leads(q):
    assert ladder.subject_gate(["From FinLit Learn:", SEBI], q)[0] == []


def test_a_learn_header_with_nothing_under_it_goes():
    no_fpi = "- FinLit holds no FPI figures by sector for the latest fortnight (finlitventures.com/fii-dii)."
    assert ladder.no_bare_header([no_fpi, "", "From FinLit Learn:"]) == [no_fpi]
    assert ladder.no_bare_header(["From FinLit Learn:", CREDIT]) == ["From FinLit Learn:", CREDIT]


def test_two_compared_take_the_meanings_unless_the_lead_names_both():
    q = "Rights issue vs bonus issue?"
    one_side = [{"role": "lead", "kind": "fact", "text": "An open offer is due at 25% of the voting rights, and a bonus issue comes only out of "
                 "reserves. A QIP and a Rights issue both raise new money."}]
    both = [{"role": "lead", "kind": "fact", "text": "A rights issue raises new money from shareholders; a bonus issue gives free shares."}]
    assert not G._lead_names_both(q, one_side) and G._lead_names_both(q, both)
    assert G.meanings_instead(q, one_side) is not None


# The coordinator's list of 28 Dec 2026 (16:05Z), a to i, with the explained answers on.
# a. A qualifier the found text does not carry (rural, Kerala) means no lead; "wholesale" is WPI; a plain question is the CPI one.
@pytest.mark.parametrize("q", ["What is rural inflation now?", "What is Kerala's inflation now?"])
def test_a_qualified_level_never_takes_another_measure_or_place(q):
    assert ladder.level_now_leads([], [], q) == []


@pytest.mark.parametrize("q", ["What is WPI inflation now?", "What is wholesale inflation now?"])
def test_wholesale_inflation_is_wpi_from_its_own_page(q):
    got = ladder.level_now_leads([], [], q)[1]
    assert "12.29% in October 2026" in got and "wpi-and-producer-prices" in got and "› Questions people ask ›" not in got


def test_how_much_is_india_s_inflation_today_leads_with_the_cpi_level():
    got = ladder.level_now_leads([], [], "How much is India's inflation today?")[1]
    assert got.startswith("- India's CPI inflation was ") and "› Questions people ask ›" not in got


def test_the_qualifiers_read():
    assert ladder.level_qualifiers("What is wholesale inflation now?", "inflation") == {"wpi"}
    assert ladder.level_qualifiers("What is the inflation rate in India right now?", "inflation") == set()


# b, d, e, f, g: a listed equal of a Learn FAQ leads with it, straight (never framed as another question)
@pytest.mark.parametrize("q, faq, said", [
    ("How fast is India's economy growing?", "How fast is India's economy growing?", "7.9%"),   # #2905: the row in these words
    ("What is the total AUM of Indian mutual funds?", "How big is the mutual fund industry?", "₹88.89 lakh Cr"),
    ("What is the rupee at against the dollar?", "What is the rupee rate?", "₹92.70"),
    ("What are India's biggest exports?", "Which are India's top 10 export products and destinations?", "mineral fuels"),
    ("How do I calculate CAGR?", "What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?", "14.72%")])
def test_a_listed_equal_leads_with_its_faq(q, faq, said):
    from finlit.ask.faqlead import straight
    got = ladder.equal_faq_leads(["From FinLit Learn:", "- India sales grew 12% to 18%. (FinLit Learn: Pharmaceuticals › x · 1 Dec 2026, y)"], q)
    assert f"**{faq}**" in got[1] and said in got[1] and got[2].startswith("- India sales")
    assert ladder.listed_equal(q, faq) and straight(q, faq)
    assert ladder.equal_faq_leads(["From FinLit Learn:"], "What is the GDP of Vegaland?") == ["From FinLit Learn:"]


def test_how_do_i_calculate_leads_with_the_glossary_formula():
    got = ladder.formula_leads([], "How do I calculate CAGR?")
    assert got[1].startswith("- CAGR (compound annual growth rate): CAGR = (Ending value ÷ Beginning value)^(1 ÷ years) − 1.")
    assert ladder.formula_leads(["x"], "What is CAGR?") == ["x"]


def test_the_cagr_subject_stops_before_its_condition():
    from finlit.ask.faqlead import subject_of
    assert subject_of("What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?") == "the CAGR"


# c. The meaning asked is the whole answer: no "beyond this meaning"
def test_only_the_meaning_asked():
    assert G._only_meaning("What is exit load?", "Exit load") and G._only_meaning("What is EBITDA, with an example?", "EBITDA")
    assert not G._only_meaning("What is the exit load on this fund?", "Exit load")
    assert not G._only_meaning("Is a P/E of 50 too high?", "Price-to-earnings ratio (P/E)")


# h. A note on other figures never stands as line one; another index's page goes
def test_a_note_never_leads_and_another_index_goes():
    note = ("- Weights at 30 Nov 2026. Source: Nifty 50 factsheet; Nifty 500 from its own factsheet. (FinLit Learn: Nifty 50 › Sector mix › "
            "Sector mix (part 2) · 28 Dec 2026, finlitventures.com/learn/indices/nifty-50#mix)")
    other = "- Financials 30%. (FinLit Learn: Nifty Next 50 › Sector mix · 28 Dec 2026, finlitventures.com/learn/indices/nifty-next-50#mix)"
    held = "- Financial services 36.5%. (FinLit Learn: Nifty 50 › Sector mix · 28 Dec 2026, finlitventures.com/learn/indices/nifty-50#mix)"
    q = "What are the Nifty 50 sector weights?"
    assert ladder.no_note_lead(["From FinLit Learn:", note, other], q) == []
    assert ladder.no_note_lead(["From FinLit Learn:", note, held], q) == ["From FinLit Learn:", held, note]


# i. "X in Y": the meaning of X where Y uses it; never another thing of the same name
def test_x_in_y():
    assert ladder.asked_x_on_y("What is the GST on gold?") == ("GST", "gold")
    assert ladder.asked_x_on_y("What is inflation in India?") is None
    assert ladder._term_in_context("NPA in banking")["term"] == "Non-performing asset (NPA)"
    assert ladder._term_in_context("lot size in futures") is None                         # the IPO's lot
    got = ladder.meaning_in_context_leads(["From FinLit Learn:", "- Gross NPA at public sector banks was 1.69%. (FinLit Learn: Banks · 1 Dec 2026, y)"],
                                          "What is NPA in banking?")
    assert got[1].startswith("- Non-performing asset (NPA): A loan") and got[2].startswith("- Gross NPA")
    gst = "- GST collections were ₹1.9 lakh crore in November 2026. (FinLit Learn: GST collections · 1 Dec 2026, y)"
    assert ladder.x_on_y_gate(["From FinLit Learn:", gst], "What is the GST on gold?") == []
    assert ladder.asked_subject("What is the GST on gold?") == "the GST on gold"
    assert ladder.asked_subject("What is the lot size in futures?") == "the lot size in futures"


def test_the_switch_off_reads_as_before(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    assert ladder.asked_subject("What is the GST on gold?") == "the GST"
    assert head_noun("What is a good debt to equity ratio?") == "good debt"


# The coordinator's approved forms (28 Dec 2026, points 4 and 8), with the explained answers on; off, main's own tests read main's forms
def test_ipo_sizes_in_crore_as_written():
    assert ladder._ipo_money(62.5) == "₹62.5 crore" and ladder._ipo_money(5200.0) == "₹5,200 crore" and ladder._ipo_money(None) == ""


def test_ipo_sizes_off_read_as_on_main(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    assert ladder._ipo_money(5200.0) == "₹5,200.00 Cr"


async def test_m6_01_very_concentrated_from_the_row_s_own_words():
    from test_ladder_sections_own import CEMENT, CEMENT_DOC, CEMENT_FAQ, GW, M6_01
    got = await ladder.no_model(GW({CEMENT: CEMENT_DOC}, pieces=CEMENT_FAQ), M6_01, intro=ladder.DATA_INTRO_NO_MODEL)
    lines = [x for x in got["text"].splitlines() if x.strip()]
    assert lines[0].startswith("Very concentrated: the 46 listed cement companies"), got["text"]
    assert any("new capacity, slower building" in x for x in lines[1:] if x.startswith("- "))


def test_a_sentence_that_points_back_mid_way_never_moves_first():
    line = ("- World prices of gold, silver and industrial metals set Indian metal prices. Indian prices follow them, adjusted for the rupee, "
            "import duty and GST. (FinLit Learn: Gold and metals › What it measures · 28 Dec 2026, finlitventures.com/learn/economy/gold-and-metals#what)")
    assert ladder.answering_sentence_leads(["From FinLit Learn:", line], "What is the GST on gold?")[1] == line


# j. A Glossary answer never loses the first sentence of its meaning, the one that says what the term is
def test_every_glossary_document_leads_with_the_first_sentence_of_its_meaning():
    import re

    from finlit.ask import answerconcept as C
    from finlit.ask import cards
    seen, missed = set(), []
    for t in cards.glossary_index().values():
        if t["id"] in seen or str(t["id"]) in C.READING:
            continue
        seen.add(t["id"])
        doc = C.term(t)
        if doc is None:                                    # no document of ours: the meaning is answered whole elsewhere
            continue
        first = C._first_meaning(t.get("meaning"))
        line = D.to_text(doc).split("\n")[0]
        if not first or re.sub(r"[^a-z0-9 ]", "", first.lower())[:60] not in re.sub(r"[^a-z0-9 ]", "", line.lower()):
            missed.append((t["term"], line[:80]))
    assert len(seen) > 1000 and missed == [], missed[:10]


@pytest.mark.parametrize("term, first", [
    ("Face value", "Face value: the nominal value of a share printed in the company's records."),
    ("Circuit limit", "Circuit limit: the maximum a stock's price may rise or fall in one day, set by the exchange."),
    ("Ex-dividend date", "Ex-dividend date: the cut-off: if you buy on or after this date you do not get the upcoming dividend.")])
def test_the_coordinator_s_three(term, first):
    from finlit.ask import answerconcept as C
    from finlit.ask.cards import term_of
    assert D.to_text(C.term(term_of(term))).startswith(first)


def test_an_example_without_a_figure_stays():
    from finlit.ask import answerconcept as C
    assert C._first_meaning("Raw materials traded in bulk, such as gold, silver, crude oil and copper.") == \
        "Raw materials traded in bulk, such as gold, silver, crude oil and copper."
    assert C._first_meaning("Any client's trades in one share that add up to more than 0.5% of the company's shares.") == ""


# k. a judged thing with no name asks which one; a general question on the same words does not
@pytest.mark.parametrize("q, asked", [("Is this fund good?", "this fund"), ("What does the management say about margins?", "management")])
def test_an_unnamed_thing_is_asked_back(q, asked):
    from finlit.ask import clarify
    assert asked in str(clarify.unanchored(q, [], None)).lower()


@pytest.mark.parametrize("q", ["Is the fund manager good?", "What is a good fund?"])
def test_a_general_question_is_not_asked_back(q):
    from finlit.ask import clarify
    assert clarify.unanchored(q, [], None) is None


# l, p, s. a state asked of a Learn page: that page's own first sentence, one page, one link
@pytest.mark.parametrize("q, page", [("How is the auto sector doing?", "Automobile and Auto Components"),
                                     ("How has gold done over the last year?", "Gold and metals"),
                                     ("What is the PMI now?", "PMI"),
                                     ("What is India's forex reserve?", "forex reserves"),
                                     ("What is India's GDP growth rate?", "GDP")])
def test_a_page_s_own_lead_answers_a_state(q, page):
    line = ladder.page_lead_line(q)
    assert line and page.lower() in line.lower() and line.count("finlitventures.com") == 1


@pytest.mark.parametrize("q", ["What is the repo rate now?", "How is the IT sector doing?", "What is a dividend yield?"])
def test_no_page_lead_where_no_page_is_named(q):
    line = ladder.page_lead_line(q)
    assert line is None or "BRSR" not in line


# m. flows asked of the market: the whole market's, dated; a sector's never
def test_foreign_investors_selling_is_the_market_s_flows():
    line = ladder.page_lead_line("How much have foreign investors sold this month?")
    assert line and "Foreign investors" in line and "Capital Goods" not in line


# n. never a page's count of its answers
def test_a_count_of_answers_never_shows():
    x = "- **How big are services in India's economy?** 7 answers: services produced ₹45.83 lakh crore of GVA. (FinLit Learn: Services › Q · 1 Dec 2026, z)"
    assert "7 answers" not in ladder._COUNT_WORD.sub(r"\1", x)
    assert ladder._COUNT_WORD.sub(r"\1", "- Services: 7 answers: services produced it.") == "- Services: services produced it."


# o. the next date leads; an item marked passed never reaches a member
NEXT = ("- Next: the minutes on 18 Dec 2026 (written before that date; it has now passed) and the next meeting on 3–5 Feb 2027, two days after "
        "the Union Budget. (FinLit Learn: RBI monetary policy › What to watch next · 28 Dec 2026, finlitventures.com/learn/economy/rbi-monetary-policy#next)")


def test_a_passed_item_is_taken_out():
    got = ladder.no_passed(NEXT)
    assert got.startswith("- Next: the next meeting on 3–5 Feb 2027") and "passed" not in got and "18 Dec" not in got
    assert ladder.no_passed("- Next: the minutes on 18 Dec 2026 (written before that date; it has now passed). (FinLit Learn: x › y · 1 Dec 2026, z)") == ""
    assert ladder.no_passed("- The RBI meets on 3 Feb 2027.") == "- The RBI meets on 3 Feb 2027."


def test_the_next_rbi_policy_leads_with_its_date():
    import datetime
    line = ladder.next_page_line("When is the next RBI policy?", datetime.date(2026, 12, 28))
    assert line and "3–5 Feb 2027" in line and "18 Dec 2026" not in line and "passed" not in line
    assert "18 Dec 2026" in ladder.next_page_line("When is the next RBI policy?", datetime.date(2026, 12, 10))
    assert ladder.next_page_line("What is the RBI policy?") is None


# p, q. a sentence leads, never a row of cells; a rate asked is a figure of that rate
def test_a_sentence_leads_before_cells():
    cells = "- Rupee · 11 Dec ₹92.70 a $ · Reserves $698.59 bn · Peak $785.71 bn (FinLit Learn: Rupee › Tiles · 1 Dec 2026, z)"
    said = "- Reserves were $698.59 bn on 4 Dec 2026. (FinLit Learn: Rupee › At a glance · 1 Dec 2026, z)"
    assert ladder.sentence_leads(["From FinLit Learn:", cells, said])[1] == said


def test_a_rate_asked_needs_that_rate():
    other = "- Life Insurance, Growth drivers: savings policies carry 22.3% margins. (FinLit Learn: Life Insurance › Growth drivers · 1 Dec 2026, z)"
    assert ladder.figure_needed(["From FinLit Learn:", other], "What is the savings rate in India?") == []
    gdp = "- India: 7.9% in real terms, up from 7.8% in Apr–Jun. (FinLit Learn: GDP and GVA › At a glance · 1 Dec 2026, z)"
    assert ladder.figure_needed(["From FinLit Learn:", gdp], "What is India's GDP growth rate?")[1] == gdp
    meaning = "- The cash reserve ratio is the share of deposits a bank keeps with the RBI. (FinLit Learn: x › y · 1 Dec 2026, z)"
    assert ladder.figure_needed(["From FinLit Learn:", meaning], "What is the cash reserve ratio?")[1] == meaning     # the meaning is asked


# q. a page's tiles run together after a sentence are left off
def test_a_heading_run_is_cut():
    x = ("- Profit at the 24 largest banks rose 22.0% in Jul–Sep 2026; the repo rate rose to 6.00% on 4 Dec 2026. Size. FinLit tracks 41 listed "
         "banks. Profit. (FinLit Learn: Banks › At a glance · 1 Dec 2026, z)")
    assert ladder.no_heading_run(x) == ("- Profit at the 24 largest banks rose 22.0% in Jul–Sep 2026; the repo rate rose to 6.00% on 4 Dec 2026. "
                                        "(FinLit Learn: Banks › At a glance · 1 Dec 2026, z)")


# q, o. the composer's answer: a date for "when", the thing itself for "how do I read"
def test_the_composer_takes_the_asked_line():
    from finlit.ask import explain
    bal = "- The balance sheet shows what the company owns and owes. (FinLit Learn: Statements › A · 1 Dec 2026, z)"
    cash = "- A cash flow statement shows 3 parts of cash. (FinLit Learn: Statements › B · 1 Dec 2026, z)"
    assert explain._read_answer("How do I read a balance sheet?", [cash, bal]) == bal
    nxt = "- Next: the next meeting on 3–5 Feb 2027. (FinLit Learn: RBI › Calendar · 1 Dec 2026, z)"
    assert explain._dated_answer("When is the next RBI policy?", [nxt]) == nxt
    assert explain._dated_answer("What is the RBI policy?", [nxt]) is None


# r. a meaning reads as every meaning now reads
def test_the_old_meaning_form_is_gone():
    gap = ladder.UNHELD_MEANING.format(term="Nifty 50 and Sensex", meaning="India's two headline indices.") + " The nearest facts FinLit has follow."
    shown = ladder._MEANING_SAID.sub(r"\1: \2", gap).replace(" The nearest facts FinLit has follow.", "")
    assert shown == "Nifty 50 and Sensex: India's two headline indices. [FinLit Glossary: Nifty 50 and Sensex]"


# n. a count asked is a count of that thing; a line on something else's listing never answers it
def test_a_count_asked_needs_that_count():
    q = "How many companies are listed on the NSE?"
    listing = "- NSE listed on 24 Sep 2026 and is 70.0% of the sub-industry's value. (FinLit Learn: x › y · 1 Dec 2026, z)"
    count = "- 2,370 companies are listed on the NSE's main board. (FinLit Learn: x › y · 1 Dec 2026, z)"
    assert ladder.count_needed(["From FinLit Learn:", listing], q) == []
    assert ladder.count_needed(["From FinLit Learn:", listing, count], q)[1] == count
    assert ladder.count_needed(["From FinLit Learn:", listing], "What is the NSE?") == ["From FinLit Learn:", listing]


# h1 (#2900): a table's source note is never an answer
def test_a_source_note_goes():
    note = ("- Weights at 30 Nov 2026. Source: Nifty 50 factsheet; Nifty 500 from its own factsheet. (FinLit Learn: Nifty 50 › Sector mix › "
            "Sector mix (part 2) · 28 Dec 2026, finlitventures.com/learn/indices/nifty-50#mix)")
    assert ladder.sentence_leads(["From FinLit Learn:", note]) == []
    said = "- Financial services are 36.5% of the Nifty 50. (FinLit Learn: Nifty 50 › Sector mix · 28 Dec 2026, z)"
    assert ladder.sentence_leads(["From FinLit Learn:", note, said]) == ["From FinLit Learn:", said]


def test_a_count_of_something_else_is_no_count():
    q = "How many companies are listed on the NSE?"
    other = "- NSE listed on 24 Sep 2026; the 18 companies with full results grew profit 38.5%. (FinLit Learn: x › y · 1 Dec 2026, z)"
    assert ladder.count_needed(["From FinLit Learn:", other], q) == []
    sector = "- 210 listed companies, worth ₹35.96 lakh Cr. (FinLit Learn: x › y · 1 Dec 2026, z)"
    assert ladder.count_needed(["From FinLit Learn:", sector], "How many companies are listed in the auto sector?")[1] == sector


# Kerala (the coordinator, 28 Dec 2026): a state or city in an economy question is a place, never a company
@pytest.mark.parametrize("q, names, place", [
    ("What is Kerala's inflation now?", ["kerala ayurveda"], True),
    ("What is the GDP of Maharashtra?", ["maharashtra seamless"], True),
    ("Kerala Ayurveda share price", ["kerala ayurveda"], False),              # near misses: the company
    ("How is Bombay Dyeing doing?", ["bombay dyeing"], False),
    ("What is Kerala Ayurveda's revenue growth?", ["kerala ayurveda"], False),
])
def test_a_place_in_an_economy_question_is_no_company(q, names, place):
    assert ladder.place_as_place(q, "X", names) is place


def test_a_place_is_a_company_with_the_switch_off(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    assert ladder.place_as_place("What is Kerala's inflation now?", "X", []) is False


def test_a_place_s_measure_is_not_held_and_india_s_follows():
    gap, lines = ladder.place_lines("What is Kerala's inflation now?", [])
    assert gap == "FinLit doesn't hold inflation for Kerala."
    assert lines[1].startswith("- India's CPI inflation was")
    gap, lines = ladder.place_lines("What is the GDP of Maharashtra?", [])
    assert gap == "FinLit doesn't hold GDP for Maharashtra." and "India" in lines[1]
    assert ladder.place_lines("What is India's GDP?", []) is None


# #2903 / #2905 rows: wordings that miss their own row reach it
@pytest.mark.parametrize("q, row", [
    ("Is a P/E of 50 too high?", "Is a high P/E bad?"),
    ("What happens when a fund manager changes?", "Is the fund manager important when choosing a fund?"),
    ("When do I need to buy a share to get the dividend?", "What is the record date, and what is the ex-date?"),
    ("What is the lot size in futures?", "What is a lot size in futures and options?"),
    ("What are the current lot sizes?", "What are the current F&O lot sizes and margin requirements?"),
    ("What is a good debt-to-equity ratio?", "What should a company's debt-to-equity be, and how do CFOs decide?"),
])
def test_a_wording_reaches_its_own_row(q, row):
    got = ladder.pack_answer(q)
    assert got and f"› Questions people ask › {row}" in got[1]


def test_a_difference_reaches_both_rows_side_by_side():
    got = ladder.pack_answer("What is the difference between T+0 and T+1?")
    assert len(got) == 3 and "› What is T+0 settlement?" in got[1] and "› What is T+1 settlement" in got[2]
    reply = ladder.own_row_reply("What is the difference between T+0 and T+1?")
    assert reply["rung"] == "data" and reply["text"].count("\n- ") == 1 and reply["text"].startswith("- ")   # two meanings, side by side


def test_a_fund_manager_change_is_the_row_s_own_sentence():
    got = ladder.pack_answer("What happens when a fund manager changes?")
    assert "When a fund manager changes, an active fund can change how it behaves" in got[1]


def test_rows_are_reached_with_the_switch_on_only(monkeypatch):
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    assert ladder.row_answer("Is a P/E of 50 too high?")                     # pure on the pack
    assert not ladder.pack_answer("Is a P/E of 50 too high?") or "Is a high P/E bad?" not in ladder.pack_answer("Is a P/E of 50 too high?")[1]


@pytest.mark.parametrize("q, said", [
    ("What is the savings rate in India?", "FinLit doesn't hold the savings rate."),          # an example's made-up figure is no rate
    ("How many companies are listed on the NSE?", "FinLit doesn't hold an answer to this question."),
    ("Which sector grew the fastest last quarter?", "FinLit doesn't hold which sector grew the fastest last quarter."),
    ("What is EBITDA, with an example?", "EBITDA: Earnings before interest, tax, depreciation and amortisation."),   # a meaning given stands
])
def test_no_other_row_replaces_an_honest_reply_or_a_meaning(q, said):
    assert ladder.own_row_reply(q, said) is None


def test_an_honest_reply_gives_way_to_the_question_s_own_row():
    got = ladder.own_row_reply("What is a good debt-to-equity ratio?", "FinLit doesn't hold an explanation of a good debt-to-equity ratio.")
    assert got["rung"] == "data" and "There is no single right debt-to-equity ratio" in got["text"]
    got = ladder.own_row_reply("Is a P/E of 50 too high?", "Price-to-earnings ratio (P/E): Share price divided by earnings per share.")
    assert "A high P/E (price-to-earnings ratio) is neither bad nor good by itself" in got["text"]


def test_an_honest_reply_with_a_meaning_under_it_still_gives_way():
    said = ("FinLit doesn't hold an explanation of a good debt-to-equity ratio.\n\n1. What it means\n- Debt-to-equity ratio (D/E): Total debt "
            "divided by shareholders' equity.")
    assert ladder.own_row_reply("What is a good debt-to-equity ratio?", said)["rung"] == "data"


# The coordinator's #2900 list after the 40 new questions (28 Dec 2026), on the real pack and Glossary.

@pytest.mark.parametrize("q", ["What is the current cash reserve ratio?", "What is the RBI's cash reserve ratio?", "What is the cash reserve ratio now?"])
def test_the_cash_reserve_ratio_wordings_reach_the_crr_row(monkeypatch, q):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder.faq_question_of(ladder.pack_answer(q)[1]) == "What is the CRR now?"


def test_a_glossary_term_s_full_name_reads_as_its_short_form_only_to_find_the_row():
    assert ladder.term_plain("What is the current cash reserve ratio?") == "What is the CRR?"
    assert ladder.term_plain("What is the CRR now?") == "What is the CRR now?"


@pytest.mark.parametrize("q,first,second", [
    ("What is the difference between T+0 and T+1?", "**What is T+0 settlement?**", "**What is T+1 settlement"),
    ("How is an NRE account different from an NRO account?", "NRE account:", "NRO account:"),
])
def test_a_difference_gives_both_meanings_side_by_side(monkeypatch, q, first, second):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    facts = [x for x in ladder.row_answer(q) if x.startswith("- ")]
    assert len(facts) == 2 and facts[0][2:].startswith(first) and facts[1][2:].startswith(second)


@pytest.mark.parametrize("q", ["How is EBITDA different from net profit?", "How are ETFs different from mutual funds?"])
def test_a_difference_a_row_of_its_own_answers_leads(monkeypatch, q):
    """The coordinator (30 Dec 2026): these two were two meanings side by side; a Learn row now asks this very difference (#2931), and a
    row of its own answering the difference is better than two meanings, so it leads. Pairs with no such row keep both meanings (above)."""
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    facts = [x for x in ladder.row_answer(q) if x.startswith("- ")]
    assert facts and ladder.faq_question_of(facts[0]) == q


def test_a_difference_never_takes_a_row_on_another_thing(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    facts = [x for x in ladder.row_answer("What is the difference between a stock and a share?") if x.startswith("- ")]
    assert not any("buyback" in x for x in facts)                  # "What is a stock buyback ...?" is another thing


@pytest.mark.parametrize("q,row", [
    ("How much did FIIs buy last month?", "Did foreign investors buy or sell in"),
    ("How do I know if a share is overvalued?", "Is a high P/E bad?"),
    ("Why did the rupee fall?", "Why does the rupee fall when crude oil prices rise?"),
    ("When is the next Budget?", "When is the next Budget?"),
    ("How much gold does the RBI hold?", "How much gold does the RBI hold?"),
])
def test_said_not_held_though_held_reaches_its_row(monkeypatch, q, row):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    _on(monkeypatch, date(2026, 12, 30))                            # "last month" is November 2026, the month the held row is about
    got = ladder.pack_answer(q) if "overvalued" not in q else [ladder.page_lead_line(q) or ""]
    if "overvalued" in q:
        assert ladder.listed_equal(q, row)
    else:
        assert (ladder.faq_question_of(got[1]) or "").startswith(row)


def test_last_month_with_no_row_of_that_month_is_never_another_months(monkeypatch):
    """1 Jan 2027: last month is December and the row held is November's. No row is given; the data tools answer."""
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    _on(monkeypatch, date(2027, 1, 1))
    assert ladder.faq_question_of((ladder.pack_answer("How much did FIIs buy last month?") + ["", ""])[1]) in (None, "")


def test_a_row_answer_without_its_subject_is_given_it():
    assert ladder.said_with_subject("How much gold does the RBI hold?", "Worth $95.93 bn on 4 Dec 2026.") == \
        "The RBI's gold was worth $95.93 bn on 4 Dec 2026."
    assert ladder.said_with_subject("When is the next Budget?", "Monday 1 Feb 2027.") == "The next Budget is on Monday 1 Feb 2027."
    assert ladder.said_with_subject("What is the repo rate now?", "6.00%, from 4 Dec 2026.") == "The repo rate is 6.00%, from 4 Dec 2026."
    assert ladder.said_with_subject("What is the fiscal deficit so far this year?", "₹9.54 lakh Cr to October 2026.") == \
        "The fiscal deficit was ₹9.54 lakh Cr to October 2026."
    assert ladder.said_with_subject("What is the repo rate now?", "It is 6.00%.") == "It is 6.00%."          # a subject already said


def test_a_low_or_high_ratio_judged_reaches_its_row_or_its_meaning(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder.row_answer("Is a low P/B ratio good?")[1].startswith("- Price-to-book ratio (P/B):")
    assert ladder.faq_question_of(ladder.row_answer("Is a high P/E bad?")[1]) == "Is a high P/E bad?"


def test_a_worked_example_never_answers_and_a_refund_is_the_money_unblocked(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    pledge = ladder.pack_answer("What does promoter pledging mean?")[1]
    assert "A promoter pledge is a promoter's shares put up as security" in pledge and "worked example" not in pledge
    assert "unallotted money is unblocked" in ladder.pack_answer("How long does an IPO refund take?")[1]
    assert ladder.pack_answer("What is the GST on gold?") == []            # "and GST" gives no rate: the honest line stands


def test_what_a_thing_is_is_answered_only_by_a_row_about_that_thing(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder.pack_answer("What is a small-cap fund?")[1].startswith("- Large cap, mid cap, small cap and micro cap:")
    assert not any("small finance bank" in x for x in ladder.pack_answer("What is a small-cap fund?"))
    assert ladder.pack_answer("What does a negative cash flow mean?") == []


def test_another_term_s_meaning_never_answers_a_meaning_asked():
    lines = ["From FinLit Learn:", "- XIRR is the yearly rate r that makes the dated cash flows add to zero. (x)", "- Demat account: An account. (y)"]
    assert ladder.other_term_off(lines, "What does a negative cash flow mean?") == ["From FinLit Learn:"]
    assert ladder.other_term_off(lines, "What is a demat account?") == ["From FinLit Learn:", lines[2]]
    assert ladder.other_term_off(lines, "Why did the rupee fall?") == lines


def test_a_sector_s_biggest_come_from_its_own_page():
    it = ("- 162 listed companies are worth x. (FinLit Learn: Computers - Software & Consulting › At a glance · 1 Dec 2026, "
          "finlitventures.com/learn/sectors/information-technology/it-services/computers#glance)")
    bhel = ("- **Who has the biggest backlog?** BHEL. (FinLit Learn: Heavy Electrical Equipment › Questions people ask › Who · 1 Dec 2026, "
            "finlitventures.com/learn/sectors/capital-goods/x#faq)")
    q = "Which are the biggest IT companies in India?"
    assert ladder.own_sector_only(["From FinLit Learn:", it, bhel], q) == ["From FinLit Learn:", it]
    assert ladder.own_sector_only(["From FinLit Learn:", bhel], q) == ["From FinLit Learn:"]
    assert ladder.own_sector_only(["From FinLit Learn:", bhel], "Who has the biggest backlog?") == ["From FinLit Learn:", bhel]


def test_a_part_s_figure_never_stands_for_the_whole_economy():
    lines = ["From FinLit Learn:", "- **How big are services?** Services produced ₹45 lakh crore of GVA. (x)", "- India's GDP was ₹82 lakh crore. (y)"]
    assert ladder.whole_needed(lines, "How big is India's economy?") == ["From FinLit Learn:", lines[2]]
    assert ladder.whole_needed(lines, "How big are services in India's economy?") == lines


def test_the_clause_asked_comes_first():
    line = ("- The rupee was at ₹92.70 a dollar on 11 Dec 2026; reserves were $698.59 bn on 4 Dec, below the $785.71 bn peak of September. "
            "(FinLit Learn: Rupee and forex reserves › At a glance · 13 Dec 2026, z)")
    got = ladder.asked_clause_first(["From FinLit Learn:", line], "What is India's forex reserve?")[1]
    assert got.startswith("- Reserves were $698.59 bn on 4 Dec, below the $785.71 bn peak of September; the rupee was at ₹92.70")
    assert ladder.asked_clause_first(["From FinLit Learn:", line], "What is the rupee rate?")[1] == line


def test_when_it_last_changed_is_answered_by_the_date_given(monkeypatch):
    pair = {"q": "What is the repo rate now?", "a": "6.00%, from 4 Dec 2026, after a 0.5-point rise."}
    q = "What is the repo rate now and when was it last changed?"
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder.part_not_held(q, pair) == ""
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert ladder.part_not_held(q, pair) == "when was it last changed?"      # switch off: main's reply


@pytest.mark.parametrize("q", ["How is EBITDA different from net profit?", "Is a low P/B ratio good?", "When is the next Budget?",
                               "What is the current cash reserve ratio?", "How much did FIIs buy last month?"])
def test_the_new_rows_are_switch_on_only(monkeypatch, q):
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert ladder.row_answer(q) == [] or ladder.pack_answer(q) == ladder._pack_answer(q)


def test_silver_s_price_asked_opens_with_silver_and_its_newest_held_move(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    gap, lines = ladder.silver_lines("How are silver prices doing?")
    facts = [x for x in lines if x.startswith("- ")]
    assert gap is None and "Silver fell about 17% in November 2026 from October" in facts[0]
    assert "Silver is both a precious metal and an industrial one" in facts[1]          # then what drives it
    assert ladder.silver_lines("How did Hindustan Zinc's silver sales do?") is None      # a company's silver: not this rule


def test_with_no_silver_move_held_the_price_is_said_not_held_then_what_drives_it(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    import re
    faqs = [(*f[:4], re.sub(r"In November 2026 gold fell[^.]*\.[^.]*\.[^.]*\.", "", f[4])) for f in ladder._pack_faqs()]
    assert not any("and silver about" in f[4] for f in faqs)
    monkeypatch.setattr(ladder, "_pack_faqs", lambda: faqs)
    gap, lines = ladder.silver_lines("What is the silver price?")
    assert gap == "FinLit doesn't hold a silver price."
    assert lines and "Silver is both a precious metal" in lines[1]


def test_a_difference_reply_puts_both_meanings_side_by_side_with_no_faq_question_between(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    lines = ladder.own_row_reply("What is the difference between T+0 and T+1?")["text"].split("\n")
    assert len(lines) == 2 and lines[0].startswith("- T+0 settlement, or same-day settlement") and lines[1].startswith("- T+1 settlement means")
    assert "**" not in "\n".join(lines)


# ---- the coordinator, 29 Dec 2026, 10:05 IST: points 1-6, switch on only, each with its near misses

def test_a_thing_when_a_cause_moves_reaches_its_row_and_rates_beside_a_bond_are_its_yields(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    for q in ("What happens to bonds when interest rates rise?", "What happens to bond prices when yields rise?"):
        assert ladder.faq_question_of(ladder.row_answer(q)[1]) == "Why do bond prices fall when yields rise?", q
    assert ladder.faq_question_of(ladder.row_answer("What happens to the rupee when oil prices rise?")[1]) == \
        "Why does the rupee fall when crude oil prices rise?"
    assert ladder.happens_row("bonds", "interest rates", "fall") == []             # the other way: no row says so
    assert ladder.happens_row("my SIP", "the market", "falls") == []
    assert ladder.faq_question_of(ladder.row_answer("What happens to emerging markets when US bond yields rise?")[1]) == \
        "What happens to emerging markets when US bond yields rise?"               # its own row, never the bond row


def test_a_central_bank_s_last_decision_is_its_policy_rate_s_row_with_its_subject(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    for q in ("What did the RBI decide in its last meeting?", "What did the RBI decide at its last policy meeting?", "What was the RBI's latest decision?"):
        got = ladder.row_answer(q)
        assert "The repo rate is 6.00%, from 4 Dec 2026" in got[1], q
    assert ladder.row_answer("When is the next RBI meeting?") == []               # the next one: its own rule
    assert ladder.faq_question_of(ladder.row_answer("Why did the RBI decide to raise rates?")[1]) == "Why did the RBI raise rates?"   # its own


def test_a_sector_s_largest_is_its_page_s_own_companies_lead(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    pharma = ladder.sector_largest_line("What are the largest pharma companies in India?")
    assert pharma.startswith("- Sun Pharmaceutical Industries is the largest at ₹4.63 lakh Cr") and "Pharmaceuticals & Biotechnology › Companies" in pharma
    assert ladder.sector_largest_line("Which are the biggest IT companies in India?").startswith("- Tata Consultancy Services is the largest")
    assert ladder.sector_largest_line("Which are the biggest cement companies?").startswith("- UltraTech Cement is the largest")
    assert ladder.sector_largest_line("Which are the biggest FMCG companies?").startswith("- Hindustan Unilever is the largest")
    assert ladder.sector_largest_line("What are the largest companies in India?") is None      # no sector asked
    assert ladder.sector_largest_line("How is the pharma sector doing?") is None


def test_how_a_sector_is_doing_opens_with_its_growth_then_its_size(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    auto = ladder.page_lead_line("How is the auto sector doing?")
    assert auto.startswith("- Revenue rose 29% in Jul–Sep 2026") and "210 listed companies" in auto
    assert ladder.page_lead_line("How is the banking sector doing?").startswith("- Combined profit rose 21%")     # Banks, never NBFCs or an economy page
    assert "Pharmaceuticals & Biotechnology › At a glance" in ladder.page_lead_line("How is the pharma sector doing?")
    it = ladder.page_lead_line("How is the IT sector doing?")
    assert "Information Technology › At a glance" in it and "<" not in it                                   # the term's marks gone
    assert ladder.growth_first("232 listed companies. Revenue rose 15%.") == "Revenue rose 15%. 232 listed companies."
    assert ladder.growth_first("Revenue rose 15%. 232 listed companies.") == "Revenue rose 15%. 232 listed companies."
    assert ladder.growth_first("232 listed companies, worth ₹31.45 lakh Cr.") == "232 listed companies, worth ₹31.45 lakh Cr."
    lines = ladder.page_leads([], "How is the auto sector doing?")
    assert lines[1].startswith("- Revenue rose 29%") and lines[2].startswith("- 210 listed companies")


def test_a_level_asked_with_a_country_or_now_leads_with_the_held_level(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    for q in ("What is India's fiscal deficit?", "What is the fiscal deficit now?"):
        assert "The fiscal deficit was ₹9.54 lakh Cr to October 2026" in ladder.level_row(q)[1], q
    assert ladder.level_row("What is a fiscal deficit?") == []                    # the meaning asked
    assert ladder.level_row("What is the fiscal deficit?") == []                   # no country, no time



def test_a_move_asked_is_never_why_it_moves(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    why = ("- **Why does the price of gold rise?** The price of gold rises when demand outpaces supply. "
           "(FinLit Learn: Gold and metals › Questions people ask › Why does the price of gold rise? · 13 Dec 2026, z)")
    gap, lines = ladder.moved_lines(["From FinLit Learn:", why], "How much did gold rise this year?")
    assert gap == "FinLit doesn't hold gold's price change this year." and why not in lines and "Gold and metals › At a glance" in lines[1]
    held = "- Gold rose 21.4% in the year to November 2026. (FinLit Learn: Gold and metals › At a glance · 13 Dec 2026, z)"
    assert ladder.moved_lines(["From FinLit Learn:", held], "How much did gold rise this year?") is None     # a move held stands
    assert ladder.moved_lines([], "How much did the Nifty rise?") is None                                  # no time asked
    assert ladder.moved_lines([], "Why does gold rise?") is None


def test_a_line_that_cannot_lead_moves_behind_one_that_can(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    c = " (FinLit Learn: X › Y · 1 Dec 2026, z)"
    chart, fact = "- A rising cumulative line means money came in." + c, "- Foreign investors sold ₹10,000 Cr in November." + c
    assert ladder.never_leads(["From FinLit Learn:", chart, fact], "How much did FIIs sell?")[0][1:] == [fact, chart]
    frag = "- What to compare: the yield against the repo rate." + c
    assert ladder.never_leads(["From FinLit Learn:", frag], "What is the bond yield?") == (["From FinLit Learn:"], [frag])
    corner = "- India is in the fast-growth, high-inflation corner." + c
    assert ladder.never_leads(["From FinLit Learn:", corner], "How does the RBI control inflation?") == (["From FinLit Learn:"], [corner])
    does = "- The RBI controls inflation by raising the repo rate." + c
    assert ladder.never_leads(["From FinLit Learn:", does], "How does the RBI control inflation?")[0][1] == does
    meaning = "- Fiscal deficit: The amount the government borrows." + c                    # a term's meaning is no fragment
    assert ladder.never_leads(["From FinLit Learn:", meaning], "What is a fiscal deficit?")[0][1] == meaning
    nxt = "- Next: the next meeting on 3–5 Feb 2027, two days after the Union Budget." + c
    assert ladder.never_leads(["From FinLit Learn:", nxt], "When is the next RBI meeting?")[0][1].startswith("- The next meeting is on 3–5 Feb 2027")


def test_two_parts_asked_name_the_second_when_no_line_answers_it(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    c = " (FinLit Learn: X › Y · 1 Dec 2026, z)"
    crr = ["From FinLit Learn:", "- The cash reserve ratio (CRR) was cut to 3.0%." + c]
    assert ladder.second_part(crr, "What is the CRR and why does the RBI use it?") == crr      # the composer's meaning carries its "why"
    odd = ladder.second_part(["From FinLit Learn:", "- A thing." + c], "What is a blorp and why does it matter?")
    assert "FinLit doesn't hold an answer to the other part asked." in odd[1]
    assert ladder.second_part(crr, "What is the CRR?") == crr


def test_the_asking_is_never_quoted_back_as_a_thing_not_held(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    plain = "FinLit doesn't hold an answer to this question."
    for line in ("FinLit doesn't hold what happens to bonds when interest rates rise.", "FinLit doesn't hold why share prices fall.",
                 "FinLit doesn't hold an answer on what happens to a SIP when the market falls.",
                 "FinLit doesn't hold an explanation of the minimum amount to invest in a mutual fund."):
        assert ladder.plain_unheld(line) == plain, line
    for line in ("FinLit doesn't hold GDP for Tamil Nadu.", "FinLit doesn't hold an explanation of beta.",
                 "FinLit doesn't hold which sector grew the fastest last quarter."):
        assert ladder.plain_unheld(line) == line, line
    from finlit.ask.answergeneral import tidy_not_held
    assert tidy_not_held("FinLit doesn't hold why share prices fall.") == plain
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert ladder.branch_rules() is False
    from finlit.ask.answergeneral import _asking_plain
    assert _asking_plain("FinLit doesn't hold why share prices fall.") == "FinLit doesn't hold why share prices fall."   # switch off: as it is


def test_a_state_s_economy_named_like_a_company_is_still_the_state(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    tnpl = "- Tamil Nadu Newsprint & Papers, owned by the Tamil Nadu government, makes newsprint. (FinLit Learn: Paper › Companies · 1 Dec 2026, z)"
    gap, lines = ladder.place_lines("What is Tamil Nadu's GDP growth?", ["From FinLit Learn:", tnpl])
    assert gap == "FinLit doesn't hold GDP for Tamil Nadu." and "India's real GDP grew" in lines[1]
    assert ladder._have_said("What is Tamil Nadu's GDP growth?").startswith("FinLit doesn't hold Tamil Nadu")


# ---- the coordinator, 29 Dec 2026, 12:15 IST: one table of everyday equal words, used only to find the row (switch on), with near misses

EQUAL_FOUND = (
    ("How do I start investing in shares?", "How do I buy my first share: demat, trading account and broker?"),
    ("Is the Nifty overvalued?", "Is the Nifty 50 expensive?"),
    ("What is the Nifty's P/E, and is it high against its own past?", "Is the Nifty 50 expensive?"),
    ("How many shares should a portfolio hold to be diversified?", "How many stocks do I need for diversification?"),
    ("Why does a share price change every second?", "What is the stock market, and how does a share price move?"),
    ("What happens to the price after a bonus issue or a split?", "What does the bonus issue or stock split mean for my holding?"),
    ("What happens to the share price after a stock split?", "What does the bonus issue or stock split mean for my holding?"),
    ("How do IPO shares get allotted?", "How do I apply for an IPO through UPI, and how is allotment decided?"),
    ("Why do bank shares matter in the Nifty?", "Why do bank shares matter so much in the Nifty 50?"),
    ("Why are banks important for the Nifty?", "Why do bank shares matter so much in the Nifty 50?"),
    ("Are domestic institutions buying or selling?", "Are DIIs net buyers or net sellers now?"),
    ("What is the best time of day to buy shares?", "Is there a better time of day to purchase shares?"),
    ("How long does selling a share take to reach the bank?", "What is T+1 settlement, and how does it affect when I get my money?"),
    ("When do I get money after selling shares?", "What is T+1 settlement, and how does it affect when I get my money?"),
    ("Does gold protect against inflation?", "Is gold a good hedge against inflation?"),
    ("How much money do I need to start a SIP?", "What is the minimum amount for a SIP?"),
    ("Why does the price drop when a dividend is paid?", "Why does a share price fall after a dividend?"),
    ("Can you lose everything in the stock market?", "Can I lose all my money in shares?"),
    ("Are my shares safe if my broker goes bankrupt?", "What happens to my shares if my broker shuts down?"),
    ("What is the tax on mutual fund returns?", "How are mutual funds taxed?"),
    ("Do share prices fall when interest rates rise?", "What does a rate rise do to share prices?"),
    ("Is India in a recession?", "What is a recession, and is India in one?"),
    ("Which sectors do well when interest rates fall?", "Which sectors gain when rates fall?"),
)


@pytest.mark.parametrize("q, row", EQUAL_FOUND)
def test_a_row_asked_under_everyday_equal_words_is_found(monkeypatch, q, row):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder.faq_question_of(ladder.equal_row(q)[1]) == row
    assert ladder.faq_question_of(ladder.row_answer(q)[1]) == row


@pytest.mark.parametrize("q", [
    "How do I start investing in mutual funds?",      # "start investing in" is "buy first" only for shares
    "Is the Sensex overvalued?",                      # no Sensex row
    "How many stocks should I own?",                  # no equal word bridges it
    "Which stock should I buy?",                      # advice: the first-share row is never its answer
    "How do I buy the best shares?",                  # "best time" is "better time"; "best shares" is not
    "What is market share?",                          # a market share is no share
    "What happens when a stock is sold?",             # "share of cars sold" is no share
    "Why did the stock fall 8% today?",               # "small-cap shares" narrows the row to a kind not asked
    "Why do share prices fall?",                      # "after a dividend" narrows the row to a case not asked
    "How is inflation moving?",                       # "change the amount needed for retirement": a row adding its own subject
    "Who are the largest companies?",                 # a sector page's row only for that sector
    "How have TCS's quarterly revenue and profit moved?",   # a row leaving out the company asked about
    "How much do I need to save each month to have ₹1 crore in 15 years at 12%?",   # the figures asked stand in the row
    "How big should my emergency fund be, and where should I keep it?",            # a word-for-word fit needs no table: as before
])
def test_near_misses_find_no_row_under_the_equal_words(monkeypatch, q):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder.equal_row(q) == []


def test_the_equal_words_find_and_never_say():
    assert ladder._row_words("Is the Nifty overvalued?") == ladder._row_words("Is the Nifty expensive?") == {"nifty", "expensive"}
    assert ladder._row_words("Is the Nifty overvalued?", equal=False) == {"nifty", "overvalu"}
    assert ladder._asked_row_words("How long does selling a share take to reach the bank?") == {"settlement", "money"}
    assert ladder._asked_row_words("Why are FIIs selling bank shares?") != {"settlement", "money"}     # no timing asked
    assert ladder._kind_narrowed("Why do small-cap shares fall more?", {"share", "fall"})
    assert not ladder._kind_narrowed("What does the bonus issue or stock split mean for my holding?", {"bonu", "issue", "split", "mean", "hold"})


def test_a_difference_asked_reaches_the_row_that_asks_it(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    for q in ("What is the difference between a fixed deposit and a debt fund?", "FD vs debt fund"):
        assert ladder.faq_question_of(ladder.diff_row(q)[1]) == "What is a fixed deposit, and how is it different from a debt fund?", q
        assert ladder.faq_question_of(ladder.row_answer(q)[1]) == "What is a fixed deposit, and how is it different from a debt fund?", q
    assert ladder.diff_row("What is the difference between a stock and a share?") == []        # one thing under two names
    assert ladder.diff_row("What is the difference between gold and silver?") == []
    from finlit.ask import answerconcept
    assert answerconcept.about("What is the difference between a fixed deposit and a debt fund?") is None    # the row answers, not the meanings
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert answerconcept.about("What is the difference between a fixed deposit and a debt fund?") is not None  # switch off: as on main


def test_a_row_asking_two_things_gives_the_sentence_on_the_part_asked(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert "The basis of allotment is approved by T+1" in ladder.equal_row("How do IPO shares get allotted?")[1]


# ---- the coordinator, 29 Dec 2026, 12:35 IST, B: faults the 40 member questions showed, by general rule (switch on only)

HZ = ("- **What P/E and dividend yield does Hindustan Zinc have?** It trades at 10.9× its profit. (FinLit Learn: Zinc › Questions people ask › "
      "What P/E and dividend yield does Hindustan Zinc have? · 21 Dec 2026, finlitventures.com/learn/sectors/metals-mining/zinc#faq)")


def test_b1_a_sector_page_s_row_on_one_company_never_answers_a_general_question(monkeypatch):
    assert ladder.names_other_company(HZ, "Does a high dividend yield mean a good stock?")
    assert not ladder.names_other_company(HZ, "What P/E and dividend yield does Hindustan Zinc have?")   # the company asked
    ok = ("- **Why did non-ferrous metal profits jump in Jul–Sep 2026?** Prices rose. (FinLit Learn: Zinc › Questions people ask › Why? · "
          "21 Dec 2026, finlitventures.com/learn/sectors/metals-mining/zinc#faq)")
    assert not ladder.names_other_company(ok, "Why did metal profits jump?")          # a month, no company
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder.pack_answer("Does a high dividend yield mean a good stock?") == []


def test_b2_a_headline_measure_asked_for_last_month_asks_its_newest_figure():
    assert ladder.latest_plain("What did inflation do last month?") == "What is inflation now?"
    assert ladder.latest_plain("What was inflation last month?") == "What is inflation now?"
    assert ladder.latest_plain("What was India's GDP growth lately?") == "What is India's GDP growth now?"
    for q in ("What did Reliance do last month?", "What did gold do last month?", "What is inflation?"):
        assert ladder.latest_plain(q) == q                                              # near misses: no headline measure


def test_b3_which_countries_needs_a_row_that_names_them():
    row = ("- **How much of India's oil does the country import?** Most of it. India imported 246.6 million tonnes. (FinLit Learn: Oil › "
           "Questions people ask › How much? · 18 Dec 2026, finlitventures.com/learn/sectors/oil#faq)")
    named = "- India buys crude from Iraq, Saudi Arabia, Russia and the UAE. (FinLit Learn: Oil › Imports · 18 Dec 2026, finlitventures.com/learn/x)"
    q = "Which countries does India import oil from?"
    assert ladder.which_kept(["From FinLit Learn:", row, named], q) == (["From FinLit Learn:", named], [row])
    assert ladder.which_kept([row], "How much oil does India import?") == ([row], [])       # near miss: no "which" asked
    assert ladder.no_fragment_lead("Most of it. India imported 246.6 million tonnes.") == "India imported 246.6 million tonnes."
    assert ladder.no_fragment_lead("No. SEBI bans naked short selling.") == "No. SEBI bans naked short selling."   # a yes/no answer stays


def test_b4_how_a_measure_is_calculated_opens_on_its_formula(monkeypatch):
    from finlit.ask import answerconcept, answerdoc
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert answerdoc.to_text(answerconcept.about("How is P/E calculated?")).startswith("Price-to-earnings ratio (P/E): P/E = Share price ÷ EPS.")
    assert answerdoc.to_text(answerconcept.about("How is ROE calculated?")).startswith("Return on equity (ROE): ROE % = ")
    assert not answerdoc.to_text(answerconcept.about("What is P/E?")).startswith("Price-to-earnings ratio (P/E): P/E =")   # a meaning asked
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert not answerdoc.to_text(answerconcept.about("How is P/E calculated?")).startswith("Price-to-earnings ratio (P/E): P/E =")


def test_b5_how_a_sector_has_performed_lately_is_how_it_is_doing():
    assert ladder.doing_plain("How has the cement sector performed lately?") == "How is the cement sector doing?"
    assert ladder.doing_plain("How has the auto sector fared recently?") == "How is the auto sector doing?"
    for q in ("How has Reliance performed lately?", "How has the Nifty performed this year?"):
        assert ladder.doing_plain(q) == q                                                 # near misses: a company, a named period


def test_b6_two_names_under_one_glossary_entry_reach_the_row_on_the_two(monkeypatch):
    from finlit.ask import answerconcept
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    for q in ("What is the difference between the Nifty 50 and the Sensex?", "Nifty 50 vs Sensex"):
        assert ladder.faq_question_of(ladder.diff_row(q)[1]) == "What are the Nifty 50 and the Sensex?", q
        assert answerconcept.about(q) is None
    assert answerconcept._after_colon("India's two headline indices.") == "India's two headline indices."
    assert answerconcept._after_colon("The yearly change in prices.") == "the yearly change in prices."
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert answerconcept._after_colon("India's two headline indices.") == "india's two headline indices."    # switch off: as on main


def test_b7_a_second_part_asking_back_about_the_first_is_judged_on_the_first():
    assert ladder.subject_part("What is short selling and is it allowed?") == "What is short selling?"
    assert ladder.subject_part("What is a SIP, and is it safe?") == "What is a SIP?"
    assert ladder.subject_part("What is the repo rate and why does it matter?") == "What is the repo rate and why does it matter?"


def test_b8_a_count_of_people_needs_a_line_on_people():
    limits = "- Indian mutual funds can invest up to US$7 billion overseas. (FinLit Learn: Investing abroad · 1 Dec 2026, finlitventures.com/learn/x)"
    folios = "- Indian mutual funds had 28.96 crore folios; folios do not count investors. (FinLit Learn: MF basics · 1 Dec 2026, finlitventures.com/learn/y)"
    q = "How many people invest in mutual funds?"
    assert ladder.people_needed(["From FinLit Learn:", limits], q) == []
    assert ladder.people_needed(["From FinLit Learn:", limits, folios], q) == ["From FinLit Learn:", folios]
    assert ladder.people_needed([limits], "How much can mutual funds invest overseas?") == [limits]    # near miss: no count of people
