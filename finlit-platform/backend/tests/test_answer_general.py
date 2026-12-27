"""The general answer document (ask/answergeneral.py): the composer's pieces as an answer document, with no writer and no words of its own."""
import re

from finlit.ask import answerdoc as D
from finlit.ask import answergeneral as G

Q = "If yields fall 1%, how much does a bond with a duration of 7 years gain?"
PAGE = "FinLit Learn: Bond arithmetic"


def _p(role, kind, text, heading, anchor, **kw):
    return {"role": role, "kind": kind, "text": text, "source": f"{PAGE} > {heading}", "link": f"finlitventures.com/learn/bond-arithmetic#{anchor}",
            "date": "18 Dec 2026", **kw}


LEAD = _p("lead", "faq", "If yields fall 1%, a bond with a duration of 7 years gains about 7%. Duration measures how much a bond's price moves "
          "when yields move by one percentage point.", "Questions people ask > " + Q, "q-duration")
FORMULA = _p("meaning", "formula", "Modified duration is Macaulay duration divided by one plus the yield. Price change = minus modified duration "
             "× change in yield.", "The formulas", "formulas")
GLANCE = _p("context", "fact", "Longer bonds move more. Higher coupons move less. Target maturity funds shed duration each year.", "At a glance", "glance")
ASKS = ["What is yield to maturity?", "What are target maturity funds?"]


def _kinds(doc):
    return [b["kind"] for b in doc["blocks"]]


def test_line_one_is_the_faq_s_own_answer_then_its_meaning_the_formula_and_the_page_s_points_each_with_its_page():
    doc = G.general(Q, [LEAD, FORMULA, GLANCE], ASKS)
    assert doc is not None and D.validate(doc) == []
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "If yields fall 1%, a bond with a duration of 7 years gains about 7%."
    assert _kinds(doc) == ["verdict", "scope", "howtoread", "definition", "points", "sources", "followups"]
    d = next(b for b in doc["blocks"] if b["kind"] == "definition")
    assert d["formula"].startswith("Price change = ") and "divided by" in d["text"]
    assert [x["link"] for x in doc["blocks"][-2]["items"]] == ["/learn/bond-arithmetic#q-duration", "/learn/bond-arithmetic#formulas",
                                                               "/learn/bond-arithmetic#glance"]
    assert all(c["unit"] == "text" and c["source"] == "s1" and c["period"] == "as of 18 Dec 2026" for c in doc["cells"].values())


def test_no_word_is_added_beyond_headings_and_the_scope():
    doc = G.general(Q, [LEAD, FORMULA, GLANCE], ASKS)
    held = " ".join(p["text"] for p in (LEAD, FORMULA, GLANCE))
    for b in doc["blocks"]:
        for f in ("text", "formula"):
            if b["kind"] in ("verdict", "howtoread", "definition") and b.get(f):
                assert D.said(b[f], doc["cells"]) in held, (b["kind"], f)
        for x in b.get("items") or [] if b["kind"] == "points" else []:
            assert D.said(x["claim"], doc["cells"]) in held


def test_one_held_sentence_is_a_short_answer_and_its_page_nothing_made_to_look_bigger():
    one = _p("lead", "faq", "A target maturity fund holds bonds that mature in one year and returns the money then.", "Questions people ask > "
             "What are target maturity funds?", "q-tmf")
    doc = G.general("What are target maturity funds?", [one], ["What is yield to maturity?", "How are debt funds taxed?"])
    assert _kinds(doc) == ["verdict", "sources", "followups"] and D.validate(doc) == []


def test_a_table_the_section_holds_is_the_one_thing_to_look_at():
    table = _p("context", "table", "How much a 1% fall in yields adds.", "Duration in practice", "practice",
               rows=[["Duration", "Gain if yields fall 1%"], ["2 years", "about 2%"], ["7 years", "about 7%"], ["15 years", "about 15%"]])
    doc = G.general(Q, [LEAD, table, GLANCE], ASKS)
    t = next(b for b in doc["blocks"] if b["kind"] == "table")
    assert [c["label"] for c in t["columns"]] == ["Duration", "Gain if yields fall 1%"] and len(t["rows"]) == 3
    assert D.validate(doc) == [] and not any(D.typed_figure(c["text"]) for r in t["rows"] for c in r["cells"].values())


def test_no_figure_stands_typed_anywhere():
    doc = G.general(Q, [LEAD, FORMULA, GLANCE], ASKS)
    for b in doc["blocks"]:
        for where, text in D._texts(b):
            assert not D.typed_figure(text), (b["kind"], where, text)


def test_what_cannot_be_made_into_a_document_keeps_the_composed_answer():
    long_lead = dict(LEAD, text="Duration " + "is a measure of sensitivity " * 12 + "to yields.")
    assert G.general(Q, [long_lead, GLANCE], ASKS) is None                       # no sentence that answers within 45 words
    assert G.general(Q, [GLANCE, FORMULA], ASKS) is None                         # no lead
    assert G.general(Q, [dict(LEAD, link="finlitventures.com/learn")], ASKS) is None   # a page with no place of its own


def test_follow_ups_are_the_composer_s_and_never_the_question_itself():
    doc = G.general(Q, [LEAD, GLANCE], [Q, *ASKS, "How are bonds taxed?"])
    assert [x["text"] for x in doc["blocks"][-1]["items"]] == [*ASKS, "How are bonds taxed?"]
    assert G.general(Q, [LEAD, GLANCE], ASKS[:1])["blocks"][-1]["kind"] == "sources"   # fewer than two: no follow-up block
    assert re.fullmatch(r"[a-z0-9-]+", G.general(Q, [LEAD, GLANCE], ASKS)["subject"]["id"])


def test_line_one_answers_the_question_asked_and_a_near_miss_keeps_the_plain_answer():
    assert G.general(Q, [LEAD, GLANCE], ASKS) is not None
    for near in ("If yields rise 1%, how much does a bond with a duration of 7 years lose?",       # the other direction
                 "If yields fall 2%, how much does a bond with a duration of 7 years gain?",       # another condition
                 "If yields fall 1%, how much does a bond with a duration of 3 years gain?",
                 "How much does a gold ETF gain when the rupee falls 1%?"):                        # another subject
        got = G.general(near, [LEAD, GLANCE], ASKS)                   # never the FAQ as its answer: plain, or shown as the closest question
        assert got is None or D.said(got["blocks"][0]["text"], got["cells"]) == G.CLOSEST_QUESTION.format(ask=Q), near
    assert G.general("If yields fall 1%, how much would a bond with a 7 years duration gain?", [LEAD, GLANCE], ASKS) is not None   # reworded


def test_a_lead_that_is_no_answer_to_the_question_keeps_the_plain_answer():
    fact = dict(GLANCE, role="lead")
    assert G.general(Q, [fact], ASKS) is None                                                # a page's fact list answers no question
    doc = G.general(Q, [fact, LEAD], ASKS)                       # the coordinator (27 Dec 2026): the FAQ that answers what was asked leads
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "If yields fall 1%, a bond with a duration of 7 years gains about 7%."
    terms = _p("lead", "definition", "Duration is a bond's sensitivity to yields.", "The terms used here", "terms")
    assert G.general("What is duration?", [terms], ASKS) is None                              # "The terms used here" names no term
    term = _p("lead", "definition", "Duration is a bond's sensitivity to yields.", "Duration", "duration")
    assert G.general("What is duration?", [term], ASKS) is not None


def test_the_scope_says_where_and_when():
    doc = G.general(Q, [LEAD, GLANCE], ASKS)
    assert next(b for b in doc["blocks"] if b["kind"] == "scope")["text"] == "From FinLit's Learn pages, as of 18 Dec 2026."
    later = dict(GLANCE, date="3 Jan 2027")
    doc = G.general(Q, [LEAD, later], ASKS)
    assert next(b for b in doc["blocks"] if b["kind"] == "scope")["text"] == "From FinLit's Learn pages, dated 18 Dec 2026 to 3 Jan 2027."


def test_two_pieces_that_say_the_same_thing_stand_once_and_nothing_repeats_line_one():
    echo = _p("context", "fact", "If yields fall 1%, a bond with a duration of 7 years gains about 7%. Longer bonds move more. Shorter bonds "
              "move less.", "Duration in practice", "practice")
    doc = G.general(Q, [LEAD, GLANCE, echo], ASKS)
    text = D.to_text(doc)
    assert text.count("gains about 7%") == 1 and text.count("Longer bonds move more") == 1 and "Shorter bonds move less" in text


def _rows(n):
    return [["Duration", "Gain if yields fall 1%"], *[[f"{k} years", f"about {k}%"] for k in range(1, n + 1)]]


def test_a_table_shows_at_most_six_rows_and_says_how_many_more_the_page_holds():
    t = _p("context", "table", "Duration in practice", "Duration in practice", "practice", rows=_rows(9))
    doc = G.general(Q, [LEAD, t], ASKS)
    tb = next(b for b in doc["blocks"] if b["kind"] == "table")
    assert len(tb["rows"]) == 6 and D.said(tb["note"], doc["cells"]) == "3 more rows on the page"


def test_a_table_without_its_date_or_about_something_else_is_left_out():
    undated = _p("context", "table", "Duration in practice", "Duration in practice", "practice", rows=_rows(3), date="")
    other = _p("context", "table", "Index weights", "Sector weights", "weights", rows=[["Sector", "Weight"], ["Banks", "33%"], ["IT", "12%"]])
    for t in (undated, other):
        doc = G.general(Q, [LEAD, t, GLANCE], ASKS)
        assert "table" not in _kinds(doc) and "Banks" not in D.to_text(doc)


def test_the_page_s_own_question_in_front_of_its_answer_is_its_heading_not_line_one():
    bold = dict(LEAD, text="**" + Q + "** " + LEAD["text"])
    doc = G.general(Q, [bold, GLANCE], ASKS)
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "If yields fall 1%, a bond with a duration of 7 years gains about 7%."
    assert "**" not in D.to_text(doc)


def test_a_page_s_citation_line_is_its_source_not_a_sentence_of_the_answer():
    cited = dict(GLANCE, text="Longer bonds move more. Sources: RBI and SEBI. Reserve Bank of India, Handbook of Statistics, 2026. Higher coupons "
                 "move less.")
    text = D.to_text(G.general(Q, [LEAD, cited], ASKS))
    assert "Sources: RBI" not in text and "Handbook of Statistics" not in text and "Higher coupons move less" in text


def test_a_section_s_table_comes_first_and_its_words_follow_under_the_same_heading():
    table = _p("context", "table", "Duration in practice", "Duration in practice", "practice", rows=_rows(3))
    words = _p("context", "fact", "Each row is a bond priced at par. A longer duration means a larger move.", "Duration in practice", "practice")
    doc = G.general(Q, [LEAD, table, words], ASKS)
    i = _kinds(doc).index("table")
    assert doc["blocks"][i + 1]["kind"] in ("points", "howtoread") and doc["blocks"][i + 1].get("title") in (None, "Duration in practice")


def test_a_raw_date_is_printed_as_the_pages_print_it():
    doc = G.general(Q, [dict(LEAD, date="2026-12-08"), GLANCE], ASKS)
    assert next(b for b in doc["blocks"] if b["kind"] == "scope")["text"] == "From FinLit's Learn pages, dated 8 Dec 2026 to 18 Dec 2026."


def test_an_faq_of_several_pairs_answers_by_the_pair_asked_and_only_that_one():
    glued = dict(LEAD, text="The IMF expects 3.1% in 2026 and 3.4% in 2027. How fast is China growing? 4.5% a year in Jul–Sep 2026.",
                 qa=[{"q": "How fast is the world growing?", "a": "The IMF expects 3.1% in 2026 and 3.4% in 2027."},
                     {"q": "How fast is China growing?", "a": "4.5% a year in Jul–Sep 2026."}])
    doc = G.general("How fast is China growing?", [glued, GLANCE], ASKS)
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "4.5% a year in Jul–Sep 2026." and "IMF expects" not in D.to_text(doc)
    other = G.general("How fast is India growing?", [glued, GLANCE], ASKS)            # no pair asks it: shown as the closest question
    assert D.said(other["blocks"][0]["text"], other["cells"]).startswith('The closest question FinLit answers is: "How fast is ')


def _imf(**kw):
    return {"role": "context", "kind": "table", "text": "IMF forecasts by economy", "source": "FinLit Learn: Global growth and China > IMF forecasts by economy",
            "link": "finlitventures.com/learn/economy/global-growth-and-china#brk", "date": "24 Dec 2026",
            "rows": [["Economy", "2025", "2026"], ["World", "3.5%", "3.1%"], ["China", "5.0%", "4.5%"], ["India (fiscal year)", "7.8%", "7.0%"]], **kw}


OFF = {"role": "lead", "kind": "faq", "text": "China's industrial output grew 4.6% in the year to November 2026.",
       "source": "FinLit Learn: China: prices, property and the economy > Questions people ask > How is China's economy doing now?",
       "link": "finlitventures.com/learn/economy/china-prices-property-and-the-economy#faq", "date": "24 Dec 2026"}


def test_no_answer_but_a_table_naming_the_subject_says_so_and_shows_only_that_table():
    doc = G.general("How did the IMF change its growth forecasts in the latest World Economic Outlook?", [OFF, _imf()], [])
    assert D.validate(doc) == [] and _kinds(doc) == ["verdict", "scope", "table", "sources"]
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == ("FinLit doesn't hold a direct answer to this. The closest it holds is IMF forecasts "
                                                               "by economy, as of 24 Dec 2026.")
    assert "industrial output" not in D.to_text(doc)                       # the FAQ that answers another question is not printed


def test_a_table_sharing_only_general_words_is_no_closest_answer():
    for q in ("Is the world economy growing faster than markets expect?",        # growth, world, market only
              "How exposed is the world economy to a slowdown in China?"):       # one word of three
        got = G.general(q, [OFF, _imf()], [])                                    # plain, or the FAQ as the closest question: never the table
        assert got is None or D.said(got["blocks"][0]["text"], got["cells"]) == G.CLOSEST_QUESTION.format(ask="How is China's economy doing now?"), q
    bank = {**_imf(), "text": "Policy and regulation", "source": "FinLit Learn: Other Bank > Policy and regulation",
            "rows": [["Measure", "Date"], ["Repo rate raised", "4 Dec 2026"], ["Licence rules", "28 Nov 2025"]]}
    got = G.general("How is the People's Bank of China easing policy, and what tools does it use?", [OFF, bank], [])
    assert got is None or ("Other Bank" not in D.to_text(got) and "doesn't hold" not in D.to_text(got))   # never the other bank's table


def test_a_table_says_whose_it_is():
    cal = {**_imf(), "text": "Meeting calendar", "source": "FinLit Learn: Central bank meetings and the neutral rate > Meeting calendar",
           "rows": [["Meeting", "New economic projections"], ["26–27 Jan", "No"], ["16–17 Mar", "Yes"]]}
    assert G._whose(cal) == "Central bank meetings and the neutral rate: meeting calendar"
    assert G._whose(_imf()) == "IMF forecasts by economy"                   # it names whose already


WORLD = {"role": "lead", "kind": "faq", "text": "The IMF expects 3.1% in 2026 and 3.4% in 2027. How fast is China growing? 4.5% a year in Jul–Sep 2026.",
         "source": "FinLit Learn: Global growth and China > Questions people ask > How fast is the world growing?",
         "link": "finlitventures.com/learn/economy/global-growth-and-china#faq", "date": "24 Dec 2026"}


def test_an_faq_of_another_question_opens_by_naming_the_closest_question_finlit_answers_then_its_answer():
    doc = G.general("How fast did China's economy grow, and how reliable are the figures?", [WORLD], [])
    assert D.validate(doc) == [] and _kinds(doc) == ["verdict", "scope", "howtoread", "sources"]
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == 'The closest question FinLit answers is: "How fast is China growing?"'
    block = doc["blocks"][2]                                       # the nearest pair, made as B7 makes them, its answer's words unchanged
    assert D.said(block["text"], doc["cells"]) == "4.5% a year in Jul–Sep 2026." and "IMF expects" not in D.to_text(doc)
    assert "doesn't hold" not in D.to_text(doc)                    # no claim about what is not held: true for any label


def test_no_closest_question_for_an_faq_naming_what_the_member_did_not_or_a_lead_that_is_no_faq():
    opala = {**WORLD, "text": "Promoters held 66.51% on 30 Sep 2026, with none pledged.",
             "source": "FinLit Learn: Glass - Consumer > Questions people ask > Who owns La Opala, and are promoter shares pledged?"}
    assert G.general("What is the promoter holding, and how much of it is pledged?", [opala], [], other_company=True) is None   # B7's rule 1
    fact = {**WORLD, "kind": "fact"}
    assert G.general("How fast did China's economy grow, and how reliable are the figures?", [fact], []) is None


# The 40 that lead with the asked question's own FAQ (B7's rerun, the coordinator, 27 Dec 2026)

def _faq(q, text, **kw):
    return {"role": "lead", "kind": "faq", "text": text, "source": f"FinLit Learn: Central bank meetings > Questions people ask > {q}",
            "link": "finlitventures.com/learn/central-banks#q", "date": "24 Dec 2026", **kw}


LONG_CALENDAR = ("The US Federal Reserve's FOMC meets on 26–27 Jan 2027 and announces on 27 Jan; the ECB's Governing Council meets on 3–4 Feb 2027 "
                 "and announces on 4 Feb; the RBI's Monetary Policy Committee meets on 3–5 Feb 2027 and announces its decision on the last day, "
                 "with the minutes two weeks later.")


def test_a_first_sentence_over_45_words_is_cut_at_a_clause_and_the_rest_is_read_next_never_inside_a_clause():
    q = "When is the next RBI MPC, FOMC and ECB meeting?"
    doc = G.general(q, [_faq(q, LONG_CALENDAR)])
    assert doc is not None and D.validate(doc) == []
    line = D.said(doc["blocks"][0]["text"], doc["cells"])
    assert len(line.split()) <= G.LINE_ONE and line.endswith(".")
    assert line[:-1] in LONG_CALENDAR and LONG_CALENDAR.startswith(line[:-1])      # whole clauses from the start, cut at a semicolon
    rest = " ".join(D.said(x.get("text") or "", doc["cells"]) + " ".join(D.said(i["claim"], doc["cells"]) for i in x.get("items") or [])
                    for x in doc["blocks"][1:] if x["kind"] in ("howtoread", "points"))
    assert "the minutes two weeks later" in rest                                    # nothing of the answer is dropped


def test_a_cut_never_leaves_a_claim_without_its_condition():
    claim = ("Gains on listed shares are taxed at 12.5% above ₹1.25 lakh a year once held for over 12 months, and the rate applies to units of "
             "equity funds and business trusts too, as set in the July 2024 budget and kept since")
    cond = "except where the shares were bought before 31 Jan 2018, whose gains are measured from that day's price under the grandfathering rule."
    assert G._cut(claim + "; " + cond) == ("", "")          # the only cut would leave the claim without its "except": 64 words, no line one
    w, x, z = " ".join(["w"] * 30), " ".join(["x"] * 10), " ".join(["z"] * 20)
    assert G._cut(f"{w}; {x} if y; {z}.") == (f"{w}; {x} if y.", f"{z.capitalize()}.")    # a clause keeps its own "if"
    assert G._cut(f"{w}; but only {x}; {z}.")[0] != f"{w}."                               # never cut before "but only"


def test_with_no_clean_cut_a_sentence_stands_whole_up_to_60_words_else_no_line_one():
    s50 = " ".join(["word"] * 49) + " end."
    assert G._cut(s50) == (s50, "")
    assert G._cut(" ".join(["word"] * 70) + ".") == ("", "")


def test_a_one_word_first_sentence_is_read_with_the_next():
    q = "How concentrated is the cement industry?"
    doc = G.general(q, [_faq(q, "Very. The top five companies hold most of the listed capacity in FinLit's data of 17 Dec 2026. Smaller ones "
                                "sell in their own regions.")])
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("Very. The top five companies hold")


def test_a_formula_under_the_asked_question_s_own_heading_leads_and_an_escaped_source_reads_the_same():
    q = "How is the price-to-earnings ratio worked out?"
    f = {"role": "lead", "kind": "formula", "text": "The price-to-earnings ratio is the share price divided by the earnings per share.",
         "source": f"FinLit Learn: Valuation basics &gt; Questions people ask &gt; {q}", "link": "finlitventures.com/learn/valuation#q-pe",
         "date": "24 Dec 2026"}
    assert G._heading(f["source"]) == q and G._page(f) == "Valuation basics"
    doc = G.general(q, [f])
    assert doc is not None and D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("The price-to-earnings ratio is")


# The coordinator's seven rules after the ten documents (27 Dec 2026)

SIP = "FinLit Learn: Goal planning › Questions people ask › How much must I save each month for ₹50 lakh in 10 years?"


def test_a_calculation_asked_opens_with_the_result_and_the_formula_follows_under_how_it_is_worked_out():
    q = "How much must I save each month for ₹50 lakh in 10 years?"
    p = {"role": "lead", "kind": "formula", "source": SIP, "link": "finlitventures.com/learn/goal-planning#q", "date": "24 Dec 2026",
         "text": "Monthly saving = goal × i ÷ ((1 + i)^n − 1), with i the monthly return and n the months. About ₹20,217 a month at an assumed "
                 "12% a year, or ₹33,955 at 8%."}
    doc = G.general(q, [p])
    assert doc is not None and D.validate(doc) == []
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("About ₹20,217 a month")
    how = next(b for b in doc["blocks"] if b["kind"] == "definition")
    assert how["term"] == "How it's worked out" and "goal × i" in D.said(how["text"], doc["cells"])


def test_an_answer_opening_with_a_bare_figure_takes_its_subject_from_the_faq_s_own_question():
    assert G._with_subject("$19.2 bn, 2.0% of GDP, in Jul–Sep 2026.", "What is India's current account deficit?") == \
        "India's current account deficit is $19.2 bn, 2.0% of GDP, in Jul–Sep 2026."
    assert G._with_subject("6.00%, from 4 Dec 2026.", "What is the repo rate now?") == "The repo rate is 6.00%, from 4 Dec 2026."
    assert G._with_subject("No. It applies to tax at slab rates.", "Does the rebate cover share gains?") == "No. It applies to tax at slab rates."
    assert G._with_subject("4.5% a year.", "How fast is China growing?") == "4.5% a year."          # no plain "What is X?": as it stands


def test_another_question_s_pair_never_stands_as_a_block_and_no_definition_repeats_the_answer():
    q = "What is NAV, and does a low NAV make a fund cheap?"
    faq = {"role": "lead", "kind": "faq", "source": "FinLit Learn: Mutual funds › Questions people ask › " + q, "link": "finlitventures.com/learn/mf#q",
           "date": "24 Dec 2026", "text": "NAV is the value of one unit of a fund. A low NAV does not make a fund cheap. What is an exit load? A fee "
                                          "for leaving early."}
    gloss = {"role": "meaning", "kind": "definition", "source": "FinLit Glossary › NAV", "link": "finlitventures.com/glossary#nav",
             "date": "24 Dec 2026", "text": "NAV is the value of one unit of a mutual fund."}
    doc = G.general(q, [faq, gloss])
    text = D.to_text(doc)
    assert "A low NAV does not make a fund cheap." in text and "exit load" not in text     # every part asked; the other pair left out
    assert not any(b["kind"] == "definition" for b in doc["blocks"])                       # the Glossary's NAV says nothing new


def test_a_block_whose_figures_all_stand_above_is_left_out():
    assert G._new_figures(["Prices rose 0.6% and food fell 3.7%.", "Core prices rose 1.2%."], "CPI rose 0.6%; food −3.7%.") == ["Core prices rose 1.2%."]


def test_a_name_with_digits_is_one_cell_and_a_level_or_amount_beside_a_name_stays_a_figure():
    """The coordinator (27 Dec 2026), narrow: Nasdaq-100, Covid-19, an ISIN, an index of FinLit's list and an ordinal are one cell each,
    never a figure cut out of a name; a date is never cut; "Nifty 26,120", "Sensex 85,000", "Reliance 1,420 crore", "Titan 552" stay figures."""
    m = G._Made()
    t = m.named("Of the 369 ETFs on 22 Dec 2026, one tracks the Nasdaq-100: the Nasdaq 100 ETF (ISIN INF247L01AP3), after Covid-19, at the "
                "216th board meeting.", "s1", "24 Dec 2026")
    assert [c["value"] for c in m.cells.values()] == ["Nasdaq-100", "Nasdaq 100", "INF247L01AP3", "Covid-19", "216th", "369"]
    assert D.typed_figure(t) is None and "22 Dec 2026" in t
    m = G._Made()
    t = m.named("Nifty 26,120; Sensex 85,000; Reliance 1,420 crore; Titan 552; BSE 500 rose 2%.", "s1", "24 Dec 2026")
    assert [c["value"] for c in m.cells.values()] == ["BSE 500", "26,120", "85,000", "1,420 crore", "552", "2%"]
    assert D.typed_figure(t) is None
    m = G._Made()
    m.question = "What rank is India in the world?"
    m.named("India is 5th.", "s1", "")
    assert [c["value"] for c in m.cells.values()] == ["5th"]                             # the ordinal answering the question: whole


def test_a_cause_in_line_one_stands_only_as_the_page_s_own_sentence_quoted_from_the_page():
    """FIS-10, ESG-03, EDU-24: line one may say why when it is a whole sentence of the page with no figure (ANSWER-FORMAT's rule); the
    verdict quotes the page's passage, read from the piece, never from the line made from it."""
    q = "Why do bond prices fall when interest rates rise?"
    text = "Bond prices fall when rates rise because new bonds pay more. An older bond must get cheaper to match them."
    p = {"role": "lead", "kind": "faq", "text": text, "source": "FinLit Learn: Bond arithmetic › Questions people ask › " + q,
         "link": "finlitventures.com/learn/bond-arithmetic#q", "date": "24 Dec 2026"}
    doc = G.general(q, [p])
    assert doc is not None and D.validate(doc) == []
    assert doc["blocks"][0]["quoted"] == {"source": "s1", "text": text}
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "Bond prices fall when rates rise because new bonds pay more."
    figure = dict(p, text="Bond prices fell 2% because new bonds pay more.")
    assert G.general(q, [figure]) is None                                  # a cause beside a figure: the check refuses, the text answer stays


def test_trd_17_its_own_faq_asked_word_for_word_makes_a_document_and_its_source_reads_with_the_angle_quote():
    """B7's TRD-17 piece as held (27 Dec 2026): an escaped source, the question in bold in front of the answer."""
    q = "Why do option sellers lose money in a sudden spike in volatility?"
    a = ("An option seller collects a premium and owes the option's payoff, so the seller loses when the option's price rises. A spike hits both "
         "things that raise it: the market moves sharply toward or past the strike, and the volatility priced into options jumps. On 7 Apr 2025 "
         "India VIX rose 65.6%, from 13.76 to 22.79, as the Nifty 50 fell 3.24%.")
    p = {"role": "lead", "kind": "faq", "text": f"**{q}** {a}", "qa": [{"q": q, "a": a}], "date": "24 Dec 2026",
         "source": f"FinLit Learn: Volatility spikes and option sellers &gt; Questions people ask &gt; {q}",
         "link": "finlitventures.com/learn/economy/volatility-spikes-and-option-sellers#faq"}
    doc = G.general(q, [p])
    assert doc is not None and D.validate(doc) == []
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("An option seller collects a premium")
    src = doc["blocks"][-1]["items"][0]["name"]
    assert src == f"FinLit Learn: Volatility spikes and option sellers \u203a Questions people ask \u203a {q}" and "&" not in src


def test_a_fraction_and_a_range_are_one_figure():
    """CBK-10 (B7, 27 Dec 2026): "1¾–2¼%" left its "1" typed."""
    m = G._Made()
    t = m.named("ECB staff estimate 1¾–2¼% nominal; an RBI Bulletin article puts India's real rate at 1.4–1.9%.", "s1", "24 Dec 2026")
    assert D.typed_figure(t) is None and [c["value"] for c in m.cells.values()] == ["1¾–2¼%", "1.4–1.9%"]


def test_a_cell_the_page_leaves_blank_says_so_and_a_piece_cut_off_is_left_out():
    """TRD-17 (B7): the section table's own blank cell; ESG-03 and EDU-24: a non-lead piece cut with "…" fails no document."""
    q = "Why do option sellers lose money in a sudden spike in volatility?"
    a = "An option seller collects a premium and owes the option's payoff, so the seller loses when the option's price rises."
    lead = {"role": "lead", "kind": "faq", "text": a, "qa": [{"q": q, "a": a}], "date": "24 Dec 2026",
            "source": f"FinLit Learn: Volatility spikes and option sellers › Questions people ask › {q}", "link": "finlitventures.com/learn/v#faq"}
    table = {"role": "context", "kind": "table", "text": "Why sellers lose", "date": "24 Dec 2026", "link": "finlitventures.com/learn/v#why",
             "source": "FinLit Learn: Volatility spikes and option sellers › Why sellers lose",
             "rows": [["Put sold on 4 Apr 2025", "Points", "Times premium"], ["Premium on 4 Apr 2025", "358", "1.0"], ["Next close", "1,002", "2.8"],
                      ["Put price if volatility had not risen", "", "827"]]}
    cut = {"role": "context", "kind": "fact", "text": "India VIX spikes in five years… ESG ratings in FinLit Not", "date": "24 Dec 2026",
           "link": "finlitventures.com/learn/v#glance", "source": "FinLit Learn: Volatility spikes and option sellers › At a glance"}
    doc = G.general(q, [lead, table, cut])
    assert doc is not None and D.validate(doc) == []
    rows = next(b for b in doc["blocks"] if b["kind"] == "table")["rows"]
    assert rows[-1]["cells"]["a"] == {"blank": G.BLANK}
    assert "ESG ratings" not in D.to_text(doc)


def test_a_glossary_piece_whose_term_line_one_explains_or_the_answer_never_uses_is_left_out():
    """MFD-04 and PFT-14 (B7): the Glossary's NAV under a line one that says what NAV is; a Glossary term the answer never names."""
    q = "How is an EMI worked out?"
    a = "An EMI (equated monthly instalment) is the same payment each month that pays off a loan with its interest over the loan's term."
    lead = {"role": "lead", "kind": "faq", "text": a, "qa": [{"q": q, "a": a}], "date": "24 Dec 2026",
            "source": f"FinLit Learn: Loans › Questions people ask › {q}", "link": "finlitventures.com/learn/loans#faq"}
    emi = {"role": "meaning", "kind": "definition", "text": "An instalment of the same amount paid every month on a loan.", "date": "24 Dec 2026",
           "source": "FinLit Glossary › EMI (equated monthly instalment)", "link": "finlitventures.com/glossary#emi"}
    nav = {"role": "meaning", "kind": "definition", "text": "The value of one unit of a fund.", "date": "24 Dec 2026",
           "source": "FinLit Glossary › NAV", "link": "finlitventures.com/glossary#nav"}
    for extra in (emi, nav):
        doc = G.general(q, [lead, extra])
        assert doc is not None and not any(b["kind"] == "definition" for b in doc["blocks"])
    assert not G._explained("tenure", "", a) and G._explained("EMI", "equated monthly instalment", a)
