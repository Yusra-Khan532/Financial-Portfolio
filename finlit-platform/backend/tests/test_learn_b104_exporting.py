"""B104: exporting from India (the coordinator's queue of questions with nothing held, 27 Dec 2026: XIM-07, XIM-08, XIM-26, XIM-27, XIM-28).
Figures are DGCI&S's for 2025-26 (tradestat, report of 27 Dec 2026); the IEC and RoDTEP rules are the DGFT's own pages. What FinLit could not
read (the DGFT's fee and processing time, the drawback schedule, the customs tariff) is said, never filled in."""
import html
import json
import re
from pathlib import Path

from finlit.learn import answers

DOC = json.loads((Path(__file__).resolve().parents[1] / "finlit/learn/data/concepts/B104.json").read_text())


def _text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))


def _sec(key):
    return next(s for s in DOC["sections"] if s["key"] == key)


def answers_first(a):
    return answers.sentences(a)[0]


WHOLE = _text(" ".join(s["body_html"] for s in DOC["sections"]))


def test_the_top_ten_products_and_destinations_are_dgciss_2025_26_figures_with_their_shares():
    body = _text(_sec("what")["body_html"])
    for row in ("Mineral fuels and oils (HS 27) US$55.87 bn 12.7% −16.7%", "Electrical machinery and equipment (HS 85) US$53.98 bn 12.2% +22.5%",
                "Iron and steel (HS 72) US$10.32 bn 2.3% +11.5%", "United States US$87.31 bn 19.8% +0.9%", "Hong Kong US$8.08 bn 1.8% +33.2%"):
        assert row in body, row
    assert "2025-26" in body and "report of 27 Dec 2026" in body


def test_smartphones_to_the_us_are_the_hs_851713_line_with_units_and_hs_8517_is_said_to_be_wider():
    body = _text(_sec("phones")["body_html"])
    assert "HS 8517 to the US US$10.86 bn US$20.01 bn +84.2%" in body
    assert "Smartphones (HS 851713) to the US US$10.56 bn US$19.68 bn +86.3%" in body and "23.74 million 47.09 million" in body
    # the coordinator, 27 Dec 2026: the share line was once left as an unfilled template; 19.68 / 29.36 = 67%, from the two held figures
    faq = _text(_sec("faq")["body_html"])
    assert "The US took 67% of India's smartphone exports, which were US$29.36 bn in all." in faq and "{" not in faq
    ans = next(x["a"] for x in DOC["ai_answers"] if x["q"].startswith("How much did India export of HS 8517"))
    assert "also covers other telephone apparatus" in ans and "smartphones alone (HS 851713)" in ans
    # the coordinator's review: the measure in line one, and "by value" beside the change, with the units of both years
    assert ans.startswith("India's merchandise exports of HS 8517 to the US were US$20.01 bn in 2025-26, up 84.2% by value")
    assert "47.09 million units, up 86.3% by value from US$10.56 bn and 23.74 million units" in ans
    top = next(x["a"] for x in DOC["ai_answers"] if x["q"].startswith("Which are India's top 10"))
    # one home per question (the coordinator, 28 Dec 2026): the row opens on the products and the buyers, the total after
    # batch 13 (the coordinator, 28 Dec 2026): "billion" in the row, as member text writes it; the page's tables keep "bn"
    assert top.startswith("India's largest goods exports in 2025-26 were mineral fuels and oils at US$55.87 billion (12.7%)") and "by DGCI&S's figures" in top
    assert "US$441.45" not in top and " bn" not in top and len(top.split()) <= 45          # the total comes after, in the row (batch 11's check)
    assert "US$55.87 billion (12.7%)" in top and "US$53.98 billion (12.2%)" in top and "US$87.31 billion, 19.8% of the total" in top


def test_the_iec_answer_is_the_dgfts_own_requirements_and_says_what_finlit_does_not_hold():
    assert "a PAN, a bank account and a valid address, all in the name of the firm, are mandatory" in WHOLE
    assert "FinLit does not have the DGFT's fee or processing time" in WHOLE
    assert not re.search(r"₹\s?\d|\b\d+ (working )?days\b", _text(_sec("start")["body_html"]))     # no fee or time without a held source


def test_rodtep_is_listed_by_tariff_item_and_drawback_and_duty_are_said_to_be_not_held():
    assert "Appendix 4R" in WHOLE and "Appendix 4RE" in WHOLE and "1 May 2026" in WHOLE
    # the coordinator's review: line one answers the question (how the rate is listed, and that FinLit lacks the drawback schedule);
    # line two dates it: 31 Mar 2026 is past, so it is the last extension held, and the notification setting the present end date has
    # not been found; no later date without a held text
    rod = next(x["a"] for x in DOC["ai_answers"] if x["q"].startswith("Which export incentives"))
    first, second = answers.sentences(rod)[:2]
    assert first.startswith("Under RoDTEP (Remission of Duties and Taxes on Exported Products) the rate for a product is listed against its tariff item")
    assert "Appendix 4R" in first and "Appendix 4RE" in first
    assert "duty drawback has its own schedule, which FinLit doesn't have" in first
    assert second.startswith("The last extension of RoDTEP that FinLit holds ran to 31 Mar 2026")
    assert "FinLit hasn't found the notification that sets the present end date" in second
    assert not re.search(r"\b20(2[7-9])\b|31 Mar(ch)? 2027", WHOLE)
    assert "FinLit does not have the tariff schedule or any product's duty rate" in WHOLE


def test_every_question_has_a_whole_short_answer_and_the_two_part_ones_answer_both_parts():
    a = {x["q"]: x["a"] for x in DOC["ai_answers"]}
    assert len(a) == 5
    assert "its largest buyers the United States" in a["Which are India's top 10 export products and destinations?"]
    assert "duty drawback" in a["Which export incentives (RoDTEP, duty drawback) apply to my product?"]
    assert all(v.endswith(".") and len(v.split()) >= 8 for v in a.values())


def test_no_advice_words():
    assert not re.search(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", WHOLE, re.I)
