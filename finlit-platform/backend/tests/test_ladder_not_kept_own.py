"""OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's group D): what FinLit does not keep at all is said by name in place of the
general "does not hold a figure" line, never a generic line and never a guess. One pinned test per group (estimates, global indicators,
private deals, single facts), a question about what a term means never told a figure is not kept, and what FinLit DOES keep (F&O build-up,
bulk and block deals) never listed."""
from __future__ import annotations

import pytest

from finlit.ask import ladder

PINNED = {
    "estimates": ("How many analysts cover this stock, and how wide is the range of estimates?",
                  "FinLit does not keep analysts' estimates, consensus forecasts or target prices, so this is not answered from its data; nothing is guessed."),
    "global indicators": ("What does the Atlanta Fed GDPNow estimate say for this quarter?",
                          "FinLit does not keep outside nowcasts such as the Atlanta Fed's GDPNow, so this is not answered from its data; nothing is guessed."),
    "private deals": ("How many new unicorns were created this year, globally and in India?",
                      "FinLit does not keep startup and venture funding records (funding rounds, unicorn counts, exits), so this is not answered from its "
                      "data; nothing is guessed."),
    "single facts": ("How have Red Sea disruptions changed shipping times and costs?",
                     "FinLit does not keep freight-rate or shipping-time series, so this is not answered from its data; nothing is guessed."),
}


@pytest.mark.parametrize("group", sorted(PINNED))
def test_each_group_names_what_is_not_kept(group):
    question, line = PINNED[group]
    assert ladder.not_kept(question) == line
    text, _ = ladder.have_text(question, [], written=False)
    assert text.startswith(line + " The nearest figures FinLit has are on these pages:")
    assert ladder.HAVE_INTRO not in text                                   # never the general line as well


def test_m6_02_names_the_end_use_split_and_labels_the_makers_volumes_as_theirs():
    line = ladder.not_kept("What drives cement demand in India, by end use, and how big is the market?")
    assert "cement demand split by end use" in line and "India's total cement tonnage" in line
    assert "are those companies' volumes, not the market's" in line
    assert "a list of private equity deals" in ladder.not_kept("What were the largest PE deals in India this year?")


def test_a_term_question_and_what_finlit_does_keep_get_no_such_line():
    for q in ("What is private equity, and how is it different from venture capital?", "Should I trust a target price? What does it actually mean?",
              "Which stocks saw long build-up or short covering today?", "Which companies raised money through QIPs and block deals this quarter?",
              "What is the correlation between the Nifty IT index and USD/INR over the last year?", "Who are HDFC Bank's main competitors?"):
        assert ladder.not_kept(q) is None, q
    assert ladder.not_kept("What is the average target price, and the highest and lowest?")          # "what is the ..." asks a figure


class GW:
    async def json(self, path, params=None, **k):
        return {"pieces": [{"doc": "Shipping", "heading": "What about freight rates and the Red Sea?", "section": "Questions people ask",
                            "text": "Red Sea shipping detours lengthened routes and raised costs for Indian shipping companies in 2026.",
                            "cite": "FinLit Learn: Shipping", "link": "/learn/x"}]} if path == "/api/learn/pieces" else {"found": False}


async def test_a_data_answer_says_first_what_is_not_kept_then_the_nearest_facts():
    got = await ladder.no_model(GW(), PINNED["single facts"][0], intro=ladder.DATA_INTRO_NO_MODEL)
    if got["rung"] == "data":
        assert "FinLit does not keep freight-rate or shipping-time series, so this is not answered from its data; the nearest facts it have follow." \
            not in got["text"]
        assert "FinLit does not keep freight-rate or shipping-time series, so this is not answered from its data; the nearest facts it has follow." \
            in got["text"]
    else:
        assert got["text"].startswith("FinLit does not keep freight-rate or shipping-time series")


async def test_an_answer_the_on_topic_guard_hides_names_what_is_not_kept_once(monkeypatch):
    monkeypatch.setattr(ladder, "topic_score", lambda *a, **k: 0.0)          # every line read as off its subject: the honest reply instead
    monkeypatch.setattr(ladder, "relevant", lambda pieces, q: list(pieces))
    got = await ladder.no_model(GW(), PINNED["single facts"][0], intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and got["text"].count("FinLit does not keep freight-rate or shipping-time series") == 1, got["text"]


def test_not_kept_grows_linearly_on_a_long_question_that_never_matches():
    import time

    def took(q):
        t = time.perf_counter()
        ladder.not_kept(q)
        return time.perf_counter() - t
    for unit in ("analysts ", "cement ", "unicorns ", "freight "[:-1] + "x "):
        small, big = took(unit * 1500), took(unit * 6000)
        assert big < 0.02 or big < 10 * max(small, 1e-4), (unit, small, big)


def test_a_learn_faq_written_for_the_question_is_never_told_not_kept():
    # AI-CONTENT (23 Dec 2026, h2h ECO-03): the GDPNow concept doc's FAQ answers the question word for word, so the NOT_KEPT line is not said above it
    q = "What does the Atlanta Fed GDPNow estimate say for this quarter?"
    faq = ("- The Atlanta Fed's GDPNow estimate for this quarter, October–December 2026, is 0.8% ... (FinLit Learn: The Atlanta Fed's GDPNow › "
           "Questions people ask › What does the Atlanta Fed GDPNow estimate say for this quarter? · 23 Dec 2026, finlitventures.com/learn/economy/atlanta-fed-gdpnow#faq)")
    other = ("- GDPNow is a nowcast ... (FinLit Learn: The Atlanta Fed's GDPNow › Questions people ask › How accurate is GDPNow? · 23 Dec 2026, "
             "finlitventures.com/learn/economy/atlanta-fed-gdpnow#faq)")
    assert ladder.faq_answers(q, ["From FinLit Learn:", faq])
    assert ladder.faq_answers(q.lower().rstrip("?"), [faq])                     # case and the question mark aside
    assert not ladder.faq_answers(q, ["From FinLit Learn:", other])             # another question's FAQ is not this one's answer
    assert not ladder.faq_answers(q, []) and not ladder.faq_answers("", [faq])
    assert ladder.not_kept(q)                                                   # the line itself stays for the honest reply
    # B7's review (23 Dec 2026): a question with brackets is matched up to the cite's " · <date>", not cut at the "("
    qb = "What is the GDPNow (Atlanta Fed) estimate?"
    fb = ("- GDPNow is 0.8% ... (FinLit Learn: The Atlanta Fed's GDPNow › Questions people ask › What is the GDPNow (Atlanta Fed) estimate? · 23 Dec 2026, "
          "finlitventures.com/learn/economy/atlanta-fed-gdpnow#faq)")
    assert ladder.faq_answers(qb, [fb]) and not ladder.faq_answers("What is the GDPNow estimate?", [fb])
    # OWN-AI's review of #2522: the question is read up to 200 characters, so a long line with no dated cite ends quickly and matches nothing
    long_line = "- x (FinLit Learn: A › Questions people ask › " + "word · " * 5000 + "end)"
    assert not ladder.faq_answers(qb, [long_line])
    q200 = "What " + "a" * 190 + "?"                                              # a 196-character question still matches its own FAQ
    assert ladder.faq_answers(q200, [f"- y (FinLit Learn: B › Questions people ask › {q200} · 24 Dec 2026, finlitventures.com/learn/x#faq)"])
