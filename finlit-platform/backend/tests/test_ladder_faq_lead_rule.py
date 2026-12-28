"""The coordinator (27 Dec 2026): one FAQ-lead rule for the text answer and the answer document, WRITER's faqlead.faq_lead. On the data rung's
line that would lead, when it is a Learn FAQ: "straight" keeps it as it is; "closest_question" opens it with CLOSEST_QUESTION and that pair's
answer, words unchanged, cite kept, no other pair; "off" takes it out, so another line leads or the honest reply follows. Pages, questions and
figures are invented."""
import pytest

from finlit.ask import companies, explain, ladder
from finlit.ask.faqlead import CLOSEST_QUESTION
from test_ladder_learn_asked import GW, piece

CITE = " (FinLit Learn: Vega rates › Questions people ask › What is the Vega rate now? · 18 Dec 2026, finlitventures.com/learn/economy/vega#faq)"
FAQ = ("- **What is the Vega rate now?** 4.10%, from 3 Dec 2026, after a 0.25-point rise. Why did Vega prices lead the bank to raise it? Prices rose 5.2% "
       "in November 2026, above its 2–4% band." + CITE)
@pytest.fixture(autouse=True)
def prices_subject(monkeypatch):
    """The questions on Vega's prices have prices as their subject (the cited pair speaks of the rate, not of prices). The FAQ's second pair
    asks of prices in its own question (the coordinator, 27 Dec 2026: a closest pair whose own question names none of the subject was a wrong
    fixture; only its answer named prices before)."""
    from finlit.ask import asksubject as A
    real = A.subject
    monkeypatch.setattr(A, "subject", lambda q: A.Subject(("price",)) if "Vega prices" in (q or "") else real(q))


OTHER = "- Vega Central Bank meets next on 12 Feb 2027. (FinLit Learn: Vega rates › Meetings · 18 Dec 2026, finlitventures.com/learn/economy/vega#meet)"


def test_the_faq_asked_word_for_word_leads_with_only_its_own_pair():
    got, gone = ladder.faq_lead_lines(["From FinLit Learn:", FAQ], "What is the Vega rate now?")
    assert gone == [] and got[1] == "- **What is the Vega rate now?** 4.10%, from 3 Dec 2026, after a 0.25-point rise." + CITE


def test_a_later_pair_asked_leads_straight_under_its_own_question():
    got, _ = ladder.faq_lead_lines(["From FinLit Learn:", FAQ], "Why did Vega prices lead the bank to raise it?")
    assert got[1] == ("- **Why did Vega prices lead the bank to raise it?** Prices rose 5.2% in November 2026, above its 2–4% band." + CITE)


def test_another_question_on_the_subject_opens_with_the_closest_question_and_only_that_pair():
    got, gone = ladder.faq_lead_lines(["From FinLit Learn:", FAQ], "What were Vega prices in November 2026?")
    assert gone == []
    lead = got[1]
    assert lead.startswith("- Prices rose 5.2% in November 2026, above its 2–4% band. ")    # line one is the answer (the coordinator, 27 Dec)
    assert lead.endswith(" " + CLOSEST_QUESTION.format(ask="Why did Vega prices lead the bank to raise it?") + CITE)   # which question, after it
    assert "4.10%" not in lead                                                           # that pair's answer only, its cite kept


def test_an_faq_sharing_no_word_with_the_question_is_taken_out_and_the_next_line_leads():
    lines = ["From FinLit Learn:", FAQ, OTHER]
    got, gone = ladder.faq_lead_lines(lines, "Is the stock market open on this holiday?")
    assert gone == [FAQ] and got == ["From FinLit Learn:", OTHER]


@pytest.mark.parametrize("lines", [["From FinLit Learn:", OTHER], ["From FinLit Learn:"], []])
def test_a_lead_that_is_no_faq_is_left_as_it_is(lines):
    assert ladder.faq_lead_lines(lines, "Why did Vega Central Bank raise rates?") == (lines, [])


VEGA_FAQ = piece("Vega rates", "Questions people ask › What is the Vega rate now?",
                 "**What is the Vega rate now?** 4.10%, from 3 Dec 2026, after a 0.25-point rise. Why did Vega prices lead the bank to raise it? Prices rose "
                 "5.2% in November 2026, above its 2–4% band.", "finlitventures.com/learn/economy/vega#faq")


@pytest.fixture(params=["off", "on"])
def switch(request, monkeypatch):
    async def none_named(gw, question, limit=2, skip=None):
        return []
    monkeypatch.setattr(companies, "named_in", none_named)
    if request.param == "on":
        monkeypatch.setenv(explain.ENV, "on")
    else:
        monkeypatch.delenv(explain.ENV, raising=False)


async def test_the_data_rung_answers_another_question_with_the_closest_question_form(switch, monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")       # the closest-question form for a reached FAQ: with the explained answers on only (the ruling, 28 Dec 2026)
    got = await ladder.no_model(GW([VEGA_FAQ]), "What were Vega prices in November 2026?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert CLOSEST_QUESTION.format(ask="Why did Vega prices lead the bank to raise it?") in got["text"]
    assert "5.2%" in got["text"]


async def test_the_data_rung_answers_the_faq_asked_word_for_word_straight(switch):
    got = await ladder.no_model(GW([VEGA_FAQ]), "What is the Vega rate now?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert "The closest question" not in got["text"] and "FinLit answers this as" not in got["text"] and "4.10%" in got["text"]


# its second question asks of prices itself (the coordinator, 27 Dec 2026: only its answer named them before, a wrong fixture by the rule)
FAQ2 = ("- **When does Vega Central Bank meet next?** On 12 Feb 2027. Who watches Vega prices and sets the rate? Its six-member board. (FinLit Learn: Vega rates › "
        "Questions people ask › When does Vega Central Bank meet next? · 18 Dec 2026, finlitventures.com/learn/economy/vega#faq2)")
FACT = "- The Vega rate was 4.10% on 3 Dec 2026. (FinLit Learn: Vega rates › At a glance · 18 Dec 2026, finlitventures.com/learn/economy/vega#glance)"


def test_the_closest_question_is_said_once_by_the_faq_that_leads_and_a_later_faq_keeps_only_its_nearest_pair():
    got, _ = ladder.faq_lead_lines(["From FinLit Learn:", FAQ, FAQ2], "What were Vega prices in November 2026?")
    assert sum("FinLit answers this as" in x for x in got) == 1 and got[1].startswith("- Prices rose 5.2%") and "FinLit answers this as" in got[1]
    assert "FinLit answers this as" not in got[2] and got[2].startswith("- **") and got[2].count("?**") == 1    # one pair, under its own question


def test_an_faq_below_a_fact_line_never_opens_with_the_closest_question():
    got, _ = ladder.faq_lead_lines(["From FinLit Learn:", FACT, FAQ], "What were Vega prices in November 2026?")
    assert got[1] == FACT and not any("FinLit answers this as" in x or "The closest question" in x for x in got)
    assert got[2] == "- **Why did Vega prices lead the bank to raise it?** Prices rose 5.2% in November 2026, above its 2–4% band." + CITE


def test_a_header_line_above_does_not_count_as_a_fact():
    header = "- From FinLit's index prices (finlitventures.com/indices); they describe the latest levels, not where they go next:"
    got, _ = ladder.faq_lead_lines([header, FAQ], "What were Vega prices in November 2026?")
    assert got[1].startswith("- Prices rose 5.2%") and "FinLit answers this as" in got[1]


# ------------------------------------------------------------------------------------------------ the coordinator's read of the 107 (A, C)
from finlit.ask import asksubject  # noqa: E402

TWO = ("- **What is the Vega policy rate now?** 4.10%, from 3 Dec 2026, after a 0.25-point rise. Why did the VCB raise rates? Prices rose 5.2% "
       "in November 2026. (FinLit Learn: Vega rates › Questions people ask › What is the Vega policy rate now? · 18 Dec 2026, "
       "finlitventures.com/learn/economy/vega#faq)")


def test_the_closest_question_is_the_pair_the_line_cites_when_it_speaks_of_the_subject(monkeypatch):
    monkeypatch.setattr(asksubject, "subject", lambda q: asksubject.Subject(("polic",)))
    piece = {"kind": "faq", "text": TWO[2:TWO.rfind(" (FinLit")], "source": "FinLit Learn: Vega rates › Questions people ask › What is the Vega policy rate now?"}
    how, pair = ladder.closest_on_subject("What is the Vega policy rate, and when did it last change?", piece,   # "VCB" shared no word with the FAQ's question
                                          {"q": "Why did the VCB raise rates?", "a": "Prices rose 5.2% in November 2026."})
    assert how == "closest_question" and pair["q"] == "What is the Vega policy rate now?"


def test_a_closest_question_off_the_subject_is_never_offered(monkeypatch):
    monkeypatch.setattr(asksubject, "subject", lambda q: asksubject.Subject(("put-c", "ratio")))
    piece = {"kind": "faq", "text": "**Do factor funds cost more?** Usually, yes: a median expense ratio of 0.70%.",
             "source": "FinLit Learn: Vega funds › Questions people ask › Do factor funds cost more?"}
    assert ladder.closest_on_subject("What is the put-call ratio telling us?", piece, {"q": "Do factor funds cost more?", "a": "Usually."}) == ("off", None)


def test_no_subject_means_nothing_is_close(monkeypatch):
    monkeypatch.setattr(asksubject, "subject", lambda q: asksubject.Subject(()))
    piece = {"kind": "faq", "text": "**What happens if you miss the best days?** The return halves.", "source": "FinLit Learn: X › Questions people ask › What happens if you miss the best days?"}
    assert ladder.closest_on_subject("What happened this week, in five points?", piece, None) == ("off", None)


@pytest.mark.parametrize("q, defining", [
    ("What is inflation, and why does a little of it help the economy?", True),
    ("What are anti-dumping duties, and which products apply them?", True),
    ("What is the Vega policy rate now, and when did it last change?", False),       # a figure asked
    ("What is the fiscal deficit target for this year?", False),
    ("What are the rules on finfluencers and unregistered advice?", False),           # rules, not a term
    ("What is the difference between an adviser and an analyst?", False),
])
def test_a_question_asking_what_a_thing_is(q, defining):
    assert ladder.asks_what_it_is(q) is defining


def test_a_definition_question_takes_only_a_pair_that_says_what_the_thing_is(monkeypatch):
    monkeypatch.setattr(asksubject, "subject", lambda q: asksubject.Subject(("infla",)))
    piece = {"kind": "faq", "text": "**What is Vegaland's inflation now?** 3.7% in November 2026.", "source": "FinLit Learn: Vegaland › Questions people ask › What is Vegaland's inflation now?"}
    assert ladder.closest_on_subject("What is inflation, and why does it matter?", piece, {"q": "What is Vegaland's inflation now?", "a": "3.7% in November 2026."}) == ("off", None)


def test_after_an_off_subject_faq_only_lines_on_the_subject_stand(monkeypatch):
    monkeypatch.setattr(asksubject, "subject", lambda q: asksubject.Subject(("exit", "load")))
    on = "- An exit load of 1% applies within a year at Vega funds. (FinLit Learn: Vega funds › Fees · 18 Dec 2026, finlitventures.com/learn/x#fees)"
    off = "- Vega REITs face tenant exits. (FinLit Learn: Vega REITs › Risks · 18 Dec 2026, finlitventures.com/learn/y#risk)"
    assert ladder.on_subject_lines(["From FinLit Learn:", on, off], "Is there an exit load, and when does it end?") == (["From FinLit Learn:", on], [off])


def test_the_subject_is_the_glossary_term_or_the_rarest_word():
    assert asksubject.subject("Is there an exit load, and when does it end?").words == ("exit", "load")
    assert asksubject.speaks_of("Foreign investors bought a net ₹1,000 Cr.", asksubject.Subject(("fii",), False, asksubject.SAME_AS["fii"]))
    assert not asksubject.speaks_of("The median expense ratio was 0.70%.", asksubject.Subject(("put-c", "ratio")))


def test_two_of_the_three_rarest_must_stand_and_a_place_or_a_part_must_match():
    s = asksubject.Subject(("crude", "bill", "fisca"), True)
    assert not asksubject.speaks_of("Fiscal policy affects inflation through the deficit.", s)        # the thing asked about is crude
    assert asksubject.speaks_of("A rise in crude lifts the import bill.", s)
    assert asksubject.place_clash("How large are India's reserves?", "The world's reserves are 57% in dollars.")
    assert not asksubject.place_clash("What is India's fiscal deficit target?", "What is the fiscal deficit so far this year?")
    assert asksubject.a_part_for_the_whole("How did Vegaland's services exports grow?", "Are Vegaland's IT exports still growing?")
    assert not asksubject.a_part_for_the_whole("What is the VCB policy rate?", "What is the Vega policy rate now?")


def test_the_subject_reads_word_forms_and_the_clause_asked_first(monkeypatch):
    monkeypatch.setattr(asksubject, "_glossary_term", lambda q: ())
    monkeypatch.setattr(asksubject, "_frequency", lambda: {"band": 1, "targe": 3, "infla": 9, "duty": 2, "gold": 4, "impor": 6})
    assert asksubject.stem("duties") == asksubject.stem("duty")                                      # "duties" is "duty"
    s = asksubject.subject("What is inflation targeting, and what is the central bank's target band?")
    assert s.words[0] == "targe" and len(set(s.words)) == len(s.words)                              # asked first, one stem once
    assert asksubject.speaks_of("What is the central bank's inflation target? 4%, with 2% to 6% held acceptable.", s)
    g = asksubject.subject("How much gold did Vegaland import last year, and what are the import duties?")
    assert asksubject.speaks_of("What is the import duty on gold in Vegaland? 15%.", g)
    assert "accor" not in asksubject.subject("What share of Vegaland's traders lose money, according to its regulator?").words
    assert "Vega" in asksubject.words("Vega's rate") and "RBI" in asksubject.words("RBI's band")       # a possessive is the word
    assert not asksubject.a_part_for_the_whole("What are the rules on unregistered investment advice?",
                                               "Who may give stock tips or investment advice in Vegaland?")   # "or" is no modifier


def test_a_later_clause_is_asked_too_and_a_generic_verb_is_no_subject(monkeypatch):
    monkeypatch.setattr(asksubject, "_glossary_term", lambda q: ("cpi",) if "CPI" in q else ())
    monkeypatch.setattr(asksubject, "_frequency", lambda: {"cpi": 2, "food": 5, "infla": 30, "rupee": 3, "cut": 8})
    q = "What was Vegaland's CPI inflation last month, and what drove food inflation?"
    s = asksubject.subject(q)
    line = "Food and restaurants drove October's rise; housing stayed below 3%."
    assert not asksubject.speaks_of(line, s) and asksubject.speaks_of_question(line, q, s)          # the second part is answered
    assert not asksubject.speaks_of_question("Housing stayed below 3%.", q, s)
    f = asksubject.subject("How does a rate cut affect the rupee and stocks?")
    assert "affec" not in f.words and asksubject.speaks_of("Higher rates abroad can weaken the rupee.", f)


def test_two_of_three_plural_stems_and_doing_is_no_subject(monkeypatch):
    monkeypatch.setattr(asksubject, "_glossary_term", lambda q: ())
    monkeypatch.setattr(asksubject, "_frequency", lambda: {"gain": 1, "spend": 2, "infra": 3, "secto": 50, "highe": 40, "slab": 1, "budge": 4, "autom": 2})
    s = asksubject.subject("Which sectors gain most from higher infrastructure spending?")
    assert asksubject.speaks_of("Infrastructure spending: what it means for sectors", s)            # spend and infra stand, gain need not
    assert not asksubject.speaks_of("Sectors that gain from a weak currency", s)                       # one of three is not enough
    assert asksubject.stem("slabs") == asksubject.stem("slab") and asksubject.stem("class") == "class"
    d = asksubject.subject("How is the automobile industry doing in the latest quarter?")
    assert "doing" not in d.words


def test_a_faq_asking_a_part_of_the_question_is_straight_and_the_part_not_held_is_said():
    bond = {"q": "What is the 10-year bond yield in Vegaland?", "a": "7.34% on 4 Dec 2026."}
    assert ladder.part_not_held("What is Vegaland's 10-year government bond yield today?", bond) == ""        # the same, in other words
    grow = {"q": "How fast is Vegaland growing?", "a": "4.5% a year in Jul–Sep 2026."}
    assert ladder.part_not_held("How fast did Vegaland's economy grow, and how reliable are the figures?", grow) == "how reliable are the figures?"
    band = {"q": "What is the inflation target?", "a": "4%, with 2% to 6% treated as acceptable."}
    assert ladder.part_not_held("What is inflation targeting, and what is its target band?", band) == ""   # the band is its target: answered
    other = {"q": "How is Vegaland's economy doing now?", "a": "Industrial output grew 4.6%."}
    assert ladder.part_not_held("How exposed is the world economy to a slowdown in Vegaland?", other) is None   # another question
    line = ("- **How fast is Vegaland growing?** 4.5% a year in Jul–Sep 2026. Who measures it? Its statistics office. (FinLit Learn: Vegaland › "
            "Questions people ask › How fast is Vegaland growing? · 18 Dec 2026, finlitventures.com/learn/countries/vegaland#faq)")
    got, _ = ladder.faq_lead_lines(["From FinLit Learn:", line], "How fast did Vegaland's economy grow, and how reliable are the figures?")
    assert got[1].startswith("- **How fast is Vegaland growing?** 4.5% a year in Jul–Sep 2026.") and "FinLit answers this as" not in got[1]
    assert 'FinLit does not hold the other part asked ("How reliable are the figures?").' in got[1]


def test_a_frame_already_in_a_faq_answer_is_never_printed_twice():
    from finlit.ask.faqlead import unframed
    assert unframed('The closest question FinLit answers is: "Is this "viral" tip genuine?" Check it against the regulator\'s list.') == \
        "Check it against the regulator's list."


def test_the_honest_reply_names_its_subject_never_the_whole_question(monkeypatch):
    from finlit.ask import nearest
    monkeypatch.setattr(nearest, "glossary_term", lambda q: {"term": "Gross domestic product (GDP)"} if "GDP" in q else None)
    assert ladder.asked_subject("What is the global growth outlook for 2027?") == "the global growth outlook"
    assert ladder.asked_subject("What was GDP growth last quarter?") == "Gross domestic product (GDP)"
    assert ladder.asked_subject("What is Vegaland's government debt to GDP?") == ""            # GDP is what the debt is set against
    assert ladder.asked_subject("What is driving gas prices in Vegaland?") == ""                # no subject reads cleanly
    assert ladder.asked_subject("Is the stock market open on this holiday?") == ""
    monkeypatch.setenv(explain.ENV, "on")
    line = ladder._have_line("Is the stock market open on this holiday?")
    assert line == ladder.HAVE_INTRO + "." and "holiday" not in line       # never the question quoted back
    text, _ = ladder.have_text("Is the stock market open on this holiday?", [])
    assert "could not read it just now" not in text


def test_the_on_topic_guard_reads_a_closest_line_with_its_question_first():
    line = '- Vegaland\'s exports grew 44.8% in November 2026. FinLit answers this as: "How fast are Vegaland\'s exports growing?" (FinLit Learn: x)'
    assert ladder._framed_first(line) == ('- The closest question FinLit answers is: "How fast are Vegaland\'s exports growing?" '
                                          "Vegaland's exports grew 44.8% in November 2026. (FinLit Learn: x)")


def test_a_source_phrase_asks_no_other_thing_and_the_faq_is_reached():
    q = "What is Vegaland's unemployment rate in the latest labour force survey?"
    faq = {"doc": "Jobs", "heading": "What is Vegaland's unemployment rate?", "section": "Questions people ask", "text": "4.9% in October 2026."}
    assert ladder.part_not_held(q, {"q": faq["heading"], "a": faq["text"]}) == ""
    assert ladder.relevant([faq], q) == [faq]                                    # ECO-13: the page's own FAQ reaches the answer
    assert ladder.part_not_held("What is Vegaland's unemployment rate among women?", {"q": faq["heading"], "a": faq["text"]}) is None
    india = {"q": "What is India's unemployment rate?", "a": "4.9%."}
    assert ladder.part_not_held("What is India's unemployment rate in the US?", india) is None       # another country is another question


def test_a_learn_line_with_no_word_of_the_subject_never_leads_and_a_source_list_names_no_subject():
    q = "How does a cut in the cash reserve ratio (CRR) affect Vegaland's banks?"
    off = "- What the banks have said about it: no bank's estimate of loss provisions is held. (FinLit Learn: Banks › x · 18 Dec 2026, finlitventures.com/learn/x)"
    on = "- A CRR cut frees cash banks must otherwise park with the central bank. (FinLit Learn: Vega › CRR · 18 Dec 2026, finlitventures.com/learn/v)"
    got, gone = ladder.subject_lead(["From FinLit Learn:", off, on], q)
    assert gone == [off] and got == ["From FinLit Learn:", on]
    piece = {"doc": "IT Enabled Services", "heading": "Services exports", "text": "Services exports were $37.5 bn in October; one firm grew 4.8% in "
             "constant currency. Sources: RBI, services trade for October 2026."}
    assert ladder.relevant([piece], "Does the RBI intervene in the currency market, and how can you tell?") == []   # CUR-08


def test_the_glossary_meaning_is_said_once():
    gap = "Vegaflation, as FinLit's Glossary defines it: The rate at which Vega prices rise. [FinLit Glossary: Vegaflation] The nearest facts FinLit has follow."
    lines = ["- Prices rose 5% in Vegaland.", "", "1. What it means", "- Vegaflation: The rate at which Vega prices rise. (FinLit Glossary: Vegaflation, x)",
             "", "2. Context", "- Food drove it."]
    assert ladder._meaning_once(gap, lines) == ["- Prices rose 5% in Vegaland.", "", "1. Context", "- Food drove it."]
    other = ["- Prices rose.", "", "1. What it means", "- A rise in food prices is most of it.", "", "2. Context", "- Food drove it."]
    assert ladder._meaning_once(gap, other) == other                              # a meaning of its own stays
    assert ladder._meaning_once(None, lines) == lines


def test_a_fund_s_own_term_asked_of_no_fund_is_asked_back_with_its_meaning():
    from finlit.ask import clarify
    assert clarify.unanchored("Is there an exit load, and when does it end?", [], None) == "exit load"
    assert clarify.unanchored("What is an exit load?", [], None) is None                     # what the term means: answered
    assert clarify.unanchored("Is there an exit load on liquid funds?", [], None) is None     # a kind of fund named
    assert clarify.unanchored("Is there an exit load, and when does it end?", [], "VEGAFUND") is None   # asked from the fund's page
    got = clarify.which_one("exit load")["text"]
    assert got.startswith("Which fund do you mean? Each fund sets its own exit load") and "Exit load:" in got


def test_a_faq_asking_a_part_of_the_question_is_written_for_it(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")      # this branch's rule runs with the explained answers on only (the coordinator's ruling, 28 Dec 2026)
    line = ("- **What is Vegaland's unemployment rate?** 4.9% in October 2026 for people 15 and above. (FinLit Learn: Jobs › Questions people ask › "
            "What is Vegaland's unemployment rate? · 27 Dec 2026, finlitventures.com/learn/economy/jobs#faq)")
    assert ladder.faq_answers("What is Vegaland's unemployment rate in the latest labour force survey?", ["From FinLit Learn:", line])
    assert not ladder.faq_answers("How exposed is Vegaland's economy to a slowdown abroad?", ["From FinLit Learn:", line])


def test_a_one_word_subject_s_closest_pair_asks_more_of_the_question_than_the_subject():
    piece = {"kind": "faq", "text": "**How fast is Vegaland growing?** 4.5% a year. Who else makes electrodes? Vega Graphite, which sells to Vegaland.",
             "source": "FinLit Learn: Global growth and Vegaland › Questions people ask › How fast is Vegaland growing?"}
    q = "How big is Vegaland's trade surplus, and with which countries?"
    assert ladder.closest_on_subject(q, piece, None) == ("off", None)          # its growth is not its trade surplus; electrodes ask nothing of it


def test_a_word_left_over_is_inside_the_faq_s_phrase_only_within_its_clause():
    q = "What is a cash flow statement, and why is cash different from profit?"
    assert ladder.part_not_held(q, {"q": "What is the difference between profit and cash flow?", "a": "Cash moves; profit is earned."}) is None
