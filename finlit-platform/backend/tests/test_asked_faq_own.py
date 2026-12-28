"""OWN-AI (the coordinator, 27 Dec 2026, from WRITER's 252 not-held list): "an FAQ whose own question is the one asked must always win". A
member's question often joins two asks, and a Learn FAQ answers one of them: "Why is copper called a barometer of the economy, and what is it
signalling?" against the Copper doc's "Why is copper called a barometer of the economy?" (CMD-13). The industry the question names (Non-Ferrous
Metals) was read in its place, and FAQs answered in other words ("15% since 13 May 2026: ..." for the gold duty, CMD-12) failed the word gate.
ladder.faq_reached reads the question and the heading whole and by their clauses; such a FAQ leads, passes the word gate and is led by its own
question. The contents below are made up (no Learn page is needed), except where a pure rule is shown on a bank question's wording."""
import json
import time

from finlit.ask import ladder

COPPER_Q = "Why is copper called a barometer of the economy, and what is it signalling?"
GOLD_Q = "How much gold did India import last year, and what are the import duties?"
GOLD_H = "What is the import duty on gold, and how much gold does India import?"


def test_a_clause_of_the_question_that_is_the_faq_heading_makes_it_asked():
    assert ladder.faq_reached(COPPER_Q, "Why is copper called a barometer of the economy?")
    assert ladder.faq_reached(GOLD_Q, GOLD_H)                       # one clause of each, nearly alike (is_asked)
    assert ladder.faq_reached("Is my bank deposit insured, and up to how much?", "Is my bank deposit insured?")
    assert ladder.faq_reached(COPPER_Q, "  why is COPPER called a barometer of the economy ? ")      # case and spacing aside


def test_a_faq_on_other_words_or_a_shared_tail_is_not_asked():
    assert not ladder.faq_reached("Which free trade agreements does India have, and how much are they used?", "Which trade agreements are in force?")
    assert not ladder.faq_reached("What is the bank's CASA ratio, and why does it matter?", "Why does it matter?")       # a tail never stands alone
    assert not ladder.faq_reached("How many rate cuts do markets expect from the Fed next year?", "How many times will the Fed meet in 2027?")
    assert not ladder.faq_reached(COPPER_Q, "Why is copper called a barometer of the economy")        # a heading that is no question: a section
    assert not ladder.faq_reached("", "Why is copper called a barometer of the economy?") and not ladder.faq_reached(COPPER_Q, None)


def test_a_faq_on_another_subject_is_never_asked():
    # alike by three of five words, but another industry's FAQ (the covering run, test_ladder_industry_doc_866): a name or acronym the
    # question does not carry, or, for a question naming an industry, another industry's report
    q = "Which fertilizer companies grew fastest?"
    assert not ladder.faq_reached(q, "Which IT companies grew fastest?")
    assert not ladder.faq_reached(q, "Which cement companies grew fastest?", "/learn/sectors/construction-materials/cement?view=full#faq")
    assert ladder.faq_reached(q, "Which fertilizer companies grew fastest?", "/learn/sectors/chemicals/fertilizers-agrochemicals?view=full#faq")
    copper = "/learn/sectors/metals-mining/non-ferrous-metals/copper?view=full#faq"          # a sub-industry of the industry named
    assert ladder.faq_reached(COPPER_Q, "Why is copper called a barometer of the economy?", copper)
    assert ladder.faq_reached("Is my bank deposit insured, and up to how much?", "How much of my bank deposit is insured in India?",
                            "/learn/economy/bank-failures-and-safeguards#faq")              # an economy doc; India is never a subject
    fdi = "What are the FDI caps for insurance, defence and banking?"               # word for word: asked in any doc
    assert ladder.faq_reached(fdi, fdi, "/learn/sectors/financial-services/insurance/general-insurance?view=full#faq")
    assert ladder._heading_names("How fast are Taiwan's exports growing, and how much is driven by AI servers and chips?") == {"taiwan", "ai"}


def test_the_clauses_are_cut_at_joins_and_need_two_search_words():
    assert ladder.asked_parts(COPPER_Q) == [COPPER_Q.rstrip("?"), "Why is copper called a barometer of the economy"]
    assert ladder.asked_parts(GOLD_Q)[1:] == ["How much gold did India import last year", "what are the import duties"]
    assert ladder.asked_parts("How are PE funds exiting: IPOs or block deals?")[1:] == ["How are PE funds exiting", "IPOs or block deals"]
    assert ladder.asked_parts("What is the bank's CASA ratio, and why does it matter?")[1:] == ["What is the bank's CASA ratio"]
    assert ladder.asked_parts("") == [] and ladder.asked_parts(None) == []


def test_long_runs_of_joins_and_marks_are_cut_quickly():
    t = time.monotonic()
    ladder.asked_parts("word, and " * 20000)
    ladder.faq_reached("x\t?" * 20000 + " and what" * 5000, "y; z? " * 20000)
    assert time.monotonic() - t < 3.0


GOLD = {"doc": "Gems, Jewellery And Watches", "heading": GOLD_H, "section": "Questions people ask",
        "text": "15% since 13 May 2026: a 10% basic customs duty plus a 5% AIDC. Imports were $24.78 billion in Apr–Oct 2026.",
        "cite": "FinLit Learn: Gems, Jewellery And Watches › Questions people ask · 27 Dec 2026"}
OTHER = {"doc": "Retail", "heading": "Who grew fastest", "text": "Apparel retailers grew 12% in Jul–Sep 2026."}


def test_the_word_gate_keeps_a_faq_asked_by_one_clause(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    assert ladder.relevant([OTHER, GOLD], GOLD_Q) == [GOLD]
    assert ladder.relevant([OTHER], GOLD_Q) == []                  # nothing else is let through


def test_a_reached_faq_that_is_not_the_question_never_leads_as_if_it_were(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    # the coordinator, 27 Dec 2026: reached (a clause of the question, or nearly its words) is not asked; such a FAQ opens with its answer
    # and says which question it answers after it (faqlead's ANSWERED_AS, the scope position); only the question asked, word for word, is
    # led by its heading in bold
    from finlit.ask.faqlead import ANSWERED_AS
    assert ladder.piece_text(GOLD, GOLD_Q) == f"**{GOLD_H}** {GOLD['text']}"      # CMD-12's FAQ asks a part of it in other words (09:02, 1a)
    assert ladder.piece_text(GOLD, GOLD_H.upper()) == f"**{GOLD_H}** {GOLD['text']}"          # the question itself, case aside
    assert ladder.piece_text(GOLD, "What is the GST on gold jewellery?") == GOLD["text"]      # not reached: its own lead stays
    for q, h in (("Is my bank deposit insured, and up to how much?", "How much of my bank deposit is insured in India?"),          # BNK-16
                 ("What were Taiwan's export orders last month, and how much came from AI servers and chips?",                    # XIM-06
                  "How fast are Taiwan's exports growing, and how much is driven by AI servers and chips?"),
                 ("What were the highlights of Tata Motors' latest quarterly results?",
                  "What were the highlights of Tata Motors Passenger Vehicles' latest quarterly results?")):
        line = ladder.piece_text({"heading": h, "section": "Questions people ask", "text": "Up to ₹5 lakh per depositor per bank."}, q)
        assert line == f"Up to ₹5 lakh per depositor per bank. {ANSWERED_AS.format(ask=h)}" and "**" not in line, q
        assert not ladder.faq_is_the_question(q, h)
    assert ladder.CLOSEST_QUESTION == ANSWERED_AS == 'FinLit answers this as: "{ask}"'      # faqlead's words, one sentence for both


def test_the_question_asked_is_faqleads_straight_without_another_name():
    # from the 623: a stray letter or two words more are still the question (faqlead.straight); another company's name is not
    assert ladder.faq_is_the_question("Is Japan finally out of deflation? E", "Is Japan finally out of deflation?")
    assert ladder.faq_is_the_question("What does Titan do, and where does most of its revenue come from?",
                                      "What does Titan do, and where does its revenue come from?")
    assert not ladder.faq_is_the_question("What were the highlights of Tata Motors' latest quarterly results?",
                                          "What were the highlights of Tata Motors Passenger Vehicles' latest quarterly results?")


# the industry doc the question names is read first (task #866); an open-search FAQ asked by one of the question's clauses leads instead
Q = "Why are fertilizer subsidies called a lifeline for farmers, and what do they cost?"
FERT = [{"doc": "Fertilizers & Agrochemicals", "heading": "Key highlights", "text": "Fertilizer makers' revenue rose 12.0% in Jul–Sep 2026."}]
SUBSIDY = [{"doc": "Farm subsidies", "heading": "Why are fertilizer subsidies called a lifeline for farmers?", "section": "Questions people ask",
            "text": "They hold the farm price of urea far below its cost.", "cite": "FinLit Learn: Farm subsidies › Questions people ask · 27 Dec 2026"}]
NBFC = [{"doc": "Non Banking Financial Company (NBFC)", "heading": "Who grew fastest", "text": "Bajaj Finance grew loans 26%."}]


class GW:
    def __init__(self, by_id, open_):
        self.calls, self.by_id, self.open_ = [], by_id, open_

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        return {"pieces": self.by_id if (params or {}).get("id") else self.open_}


def _learn(reads):
    [(name, args, text)] = [r for r in reads if r[0] == "search_documents"]
    return [p["doc"] for p in json.loads(text)["data"]["learn"]], args


async def test_a_faq_asked_by_one_clause_comes_before_the_industry_doc_and_stays_guarded(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    assert ladder.industry_doc(Q)
    docs, args = _learn(await ladder._quick_reads(GW(FERT, SUBSIDY + NBFC), Q, [], until=time.monotonic() + 5))
    # the asked FAQ leads, the industry doc's own pieces follow (never dropped); the open read's other pieces stay out; all under the guard
    assert docs == ["Farm subsidies", "Fertilizers & Agrochemicals"] and not args.get("industry_doc")
    mate = [dict(SUBSIDY[0], heading="Who pays the subsidy", text="The Union government pays it to the makers.")]
    docs, args = _learn(await ladder._quick_reads(GW(FERT, SUBSIDY + NBFC + mate), Q, [], until=time.monotonic() + 5))
    assert docs == ["Farm subsidies", "Farm subsidies", "Fertilizers & Agrochemicals"]     # its own page-mate stays beside it
    docs, args = _learn(await ladder._quick_reads(GW(FERT, NBFC), Q, [], until=time.monotonic() + 5))
    assert docs == ["Fertilizers & Agrochemicals"] and args.get("industry_doc")              # with none, the industry doc as before
