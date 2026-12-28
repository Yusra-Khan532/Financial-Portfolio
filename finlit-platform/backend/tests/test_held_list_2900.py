"""The coordinator's #2900 list (28 Dec 2026, the second #2873 review), each point against the real Learn pack and Glossary, with the
coordinator's wording and wordings of our own."""
import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answergeneral as G
from finlit.ask import ladder
from finlit.ask.asksubject import head_noun


@pytest.fixture(autouse=True)
def _explained(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")         # #2900's rules run with the explained answers on only (the coordinator's ruling, 28 Dec 2026)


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
    ("How fast is India's economy growing?", "How fast did India grow in Jul–Sep 2026?", "7.9%"),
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
