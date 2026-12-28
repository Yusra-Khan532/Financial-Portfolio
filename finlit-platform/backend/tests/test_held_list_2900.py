"""The coordinator's #2900 list (28 Dec 2026, the second #2873 review), each point against the real Learn pack and Glossary, with the
coordinator's wording and wordings of our own."""
import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answergeneral as G
from finlit.ask import ladder
from finlit.ask.asksubject import head_noun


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
