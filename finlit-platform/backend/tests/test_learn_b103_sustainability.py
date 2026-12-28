"""B103, sustainability reporting (the coordinator's queue of questions with nothing held, page 1, 27 Dec 2026): what a BRSR discloses, who
must have the BRSR Core checked, the ISSB's climate standard, net-zero targets and the EU's carbon price. The figures are pinned to the held
primary text they come from (SEBI's LODR Master Circular of 30 Jan 2026 and the LODR Regulations, IFRS S2, the ISSB's list of 13 Nov 2026, the
European Commission's CBAM pages, the Ministry of Steel's reply of 17 Dec 2024), and the coordinator's four points on the text are checked.
Pure over the data file."""
import html
import json
import re
from pathlib import Path

from finlit.learn import answers

DOC = json.loads((Path(__file__).resolve().parents[1] / "finlit/learn/data/concepts/B103.json").read_text(encoding="utf-8"))
TEXT = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", " ".join(s["body_html"] for s in DOC["sections"]))))
FAQ = answers.faq_answers(DOC)


def _plain(q):
    return " ".join(answers.plain(FAQ[q]))


def test_every_question_has_a_whole_short_answer_from_the_page():
    assert DOC["questions"] == [a["q"] for a in DOC["ai_answers"]] == list(FAQ)
    for a in DOC["ai_answers"]:
        assert answers.faults(a["a"], a["q"]) == [], a
        assert _plain(a["q"]).startswith(a["a"]), a["q"]


def test_who_files_a_brsr_is_said_by_the_circulars_measure_and_the_glide_path_is_a_table_by_year():
    # the coordinator: "largest 1,000" by what measure and as of when, in the regulation's words; the glide path 150 to 1,000 as a table
    assert "average market value from 1 July to 31 December" in TEXT and "regulation 3(2)" in TEXT
    core = next(s["body_html"] for s in DOC["sections"] if s["key"] == "core")
    rows = re.findall(r"<tr><td>(20\d\d-\d\d)</td><td>(Largest [\d,]+)</td></tr>", core)
    assert rows == [("2023-24", "Largest 150"), ("2024-25", "Largest 250"), ("2025-26", "Largest 500"), ("2026-27", "Largest 1,000")]


def test_india_and_the_issb_list_are_said_with_the_lists_date_and_what_it_counts():
    a = _plain("What are the ISSB climate disclosure standards, and who must follow them?")
    assert "13 Nov 2026" in a and "India is not on that list" in a and "not decisions against" in a
    assert "12 jurisdictions are adopting or otherwise using its standards from 2025" in a and "report under its standards" not in a   # #2838 review
    assert "decided by its country's regulator or exchange, not by the ISSB" in a
    short = next(x["a"] for x in DOC["ai_answers"] if x["q"].startswith("What are the ISSB"))
    assert "India is not on that list" in short and "13 Nov 2026" in short


def test_the_carbon_price_is_named_as_the_quarterly_cbam_price_and_not_a_market_price_today():
    a = _plain("What is the EU carbon price now, and what drives it?")
    first = answers.sentences(a)[0]
    # the coordinator's review of #2838: the answer opens with the figure; of 28 Dec 2026: line one says what the figure is (the CBAM
    # certificate price for a quarter, set from the average of the EU's allowance auctions), its date, and that no daily price is held
    assert first.startswith("The figure FinLit holds is the price of CBAM certificates for the third quarter of 2026, €82.32 per tonne")
    assert "5 Oct 2026" in first and "average price of its carbon allowance auctions" in first and "FinLit holds no daily carbon price." in first
    assert "today" not in first.lower()
    carbon = next(s["body_html"] for s in DOC["sections"] if s["key"] == "carbon")
    assert re.findall(r"<tr><td>(\w+ quarter of 2026)</td><td>([^<]+)</td><td>([^<]+)</td></tr>", carbon) == [
        ("First quarter of 2026", "€75.36", "7 Apr 2026"), ("Second quarter of 2026", "€75.28", "6 Jul 2026"),
        ("Third quarter of 2026", "€82.32", "5 Oct 2026"), ("Fourth quarter of 2026", "Not yet published", "Due 4 Jan 2027")]


def test_the_sectors_are_the_ones_the_eus_rules_name_and_no_indian_export_figure_is_given():
    a = _plain("Which sectors face the most transition risk from climate policy?")
    # the coordinator's review of #2838: the answer opens with the sectors; the missing ranking comes after. The steel export figure was
    # removed: its only source was a PIB page read after PIB had refused FinLit's requests
    assert a.startswith("The sectors that carbon pricing reaches directly, by the EU's rules, are power and heat generation")
    assert "cement, iron and steel, aluminium, fertilisers, electricity and hydrogen" in a
    assert "There is no official ranking of sectors by transition risk in what FinLit holds." in a
    assert "crore" not in a and "pib.gov.in" not in json.dumps(DOC)


def test_the_net_zero_answer_ends_on_what_a_reader_checks_and_gives_no_verdict():
    q = "How can I tell whether a company's net-zero target has been checked by an outside body?"
    a = _plain(q)
    first = answers.sentences(a)[0]
    assert all(x in first for x in ("validated by a third party", "base year", "which emissions it covers", "offsets"))
    assert "paras 34(a) and 36" in a and a.endswith("FinLit gives no view on any company's target.")


def test_no_advice_words():
    # "may not sell products or non-audit services" is SEBI's rule on the BRSR Core checker, not a word to an investor
    text = TEXT.replace("may not sell products or non-audit services", "")
    assert not re.search(r"\b(buy|sell|hold|target price|best|multibagger|should invest|recommend)\b", text, re.I)


def test_the_brsr_table_says_scope_3_is_a_leadership_indicator():
    # the coordinator's review of #2838; LODR Master Circular, Annexure 16, Principle 6: Scope 1 and 2 emissions are essential indicator 7,
    # Scope 3 is leadership indicator 2, and leadership indicators are reported "on a voluntary basis"
    what = re.sub(r"<[^>]+>", " ", next(s["body_html"] for s in DOC["sections"] if s["key"] == "what"))
    assert "Scope 1 and 2 as essential (required) indicators, Scope 3 as a leadership (voluntary) one" in re.sub(r"\s+", " ", what)
