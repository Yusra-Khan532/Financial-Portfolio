"""OWN-AI (the coordinator's C2, 27 Dec 2026; B7's go-ahead): the word gate (ladder.relevant) reads acronyms the question writes in capitals,
matched whole and counted as one word however many, and a closed list of word families; words saying when stay counted. Measured on the
623: ECO-01, ECO-02, CBK-15, FIS-07 and others reach their pages; none lost."""
import time
from finlit.ask import ladder

ECO_01 = "What was India's GDP growth last quarter, and what drove it?"
GDP_FAQ = {"doc": "GDP and GVA", "heading": "How fast did India grow in Jul–Sep 2026?", "text": "7.9% in real terms, up from 7.8% in Apr–Jun."}


def test_an_acronym_and_a_family_reach_the_page_that_answers(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    assert ladder.relevant([GDP_FAQ], ECO_01) == [GDP_FAQ]          # gdp, grow, quarter (Jul–Sep): 3 of 5
    junk = {"doc": "Footwear", "heading": "Demand", "text": "Footwear demand grew last year."}
    assert ladder.relevant([junk], ECO_01) == []                      # grow and last only


def test_acronyms_match_whole_and_count_once(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    w = ladder.gate_words("Compare PPF, EPF, NPS and ELSS on return, lock-in and tax.")
    assert set(w) == {"compare", "return", "lock-in", "PPF", "EPF", "NPS", "ELSS"} and ladder.gate_need(w) == 2   # the schemes: one word
    gva = {"doc": "GDP and GVA", "heading": "What is the difference?", "text": "GVA is output by sector; GDP adds product taxes."}
    assert ladder.relevant([gva], "Why do GDP and GVA diverge?") == [gva]                                         # each acronym a hit
    elss = {"doc": "Mutual funds", "heading": "How much tax can ELSS save?", "text": "ELSS has a three-year lock-in and returns that vary."}
    assert ladder.relevant([elss], "Compare PPF, EPF, NPS and ELSS on return, lock-in and tax.") == [elss]
    assert ladder.relevant([{"doc": "x", "heading": "Gdpr rules", "text": "gdpr"}], "What is GDP?") == []     # whole: GDPR is not GDP
    assert set(ladder.gate_words("Can I buy US ETFs (LRS)?")) == {"ETF", "LRS"}                                    # "ETFs" once


def test_words_saying_when_stay_counted_and_families_are_closed():
    assert "next" in ladder.gate_words("How many cuts do markets price for the Fed over the next 12 months?")
    assert ladder.gate_words("What happened this month?")["month"] == "month"           # no general cut


def test_the_gate_patterns_are_linear():
    for q in (ECO_01 * 20, "A" * 3 + " " + "GDP " * 400, "Jul–" * 2000):
        rx = list(ladder.gate_words(q).values())
        t = time.perf_counter()
        ladder.relevant([{"doc": "jul " * 3000, "text": "apr- " * 3000}], q)
        assert time.perf_counter() - t < 1.0, (q[:30], rx[:3])
