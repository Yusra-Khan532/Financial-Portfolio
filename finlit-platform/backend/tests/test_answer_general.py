"""The general answer document (ask/answergeneral.py): the composer's pieces as an answer document, with no writer and no words of its own."""
import re

import pytest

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
        assert got is None or got["blocks"][1]["text"].startswith(G.ANSWERED_AS.format(ask=Q)), near  # the coordinator, 27 Dec 2026: line one is the answer, the frame is the scope line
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
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "China: 4.5% a year in Jul–Sep 2026." and "IMF expects" not in D.to_text(doc)   # its subject
    other = G.general("How fast is India growing?", [glued, GLANCE], ASKS)            # no pair asks it: shown as the closest question
    assert other["blocks"][1]["text"].startswith('FinLit answers this as: "How fast is ')  # the coordinator, 27 Dec 2026: line one is the answer, the frame is the scope line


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
    # the coordinator, 27 Dec 2026 (point B): never a denial over the answer the table holds; line one is made from the table's first row
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "IMF forecasts by economy: World 3.5% in 2025 and 3.1% in 2026."
    assert "industrial output" not in D.to_text(doc)                       # the FAQ that answers another question is not printed


def test_a_table_sharing_only_general_words_is_no_closest_answer():
    for q in ("Is the world economy growing faster than markets expect?",        # growth, world, market only
              "How exposed is the world economy to a slowdown in China?"):       # one word of three
        got = G.general(q, [OFF, _imf()], [])                                    # plain, or the FAQ as the closest question: never the table
        assert got is None or got["blocks"][1]["text"].startswith(G.ANSWERED_AS.format(ask="How is China's economy doing now?")), q  # the coordinator, 27 Dec 2026: line one is the answer, the frame is the scope line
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


def test_an_faq_asking_the_first_part_is_straight_and_the_part_not_held_is_said():
    doc = G.general("How fast did China's economy grow, and how reliable are the figures?", [WORLD], [])
    # the coordinator, 27 Dec 2026 (09:02, 1a): ECO-04's FAQ asks its first part in other words: line one is that pair's answer with its
    # subject, no "FinLit answers this as" line, and the next line says which part is not held
    assert D.validate(doc) == [] and _kinds(doc) == ["verdict", "scope", "nothold", "sources"]
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "China's economy: 4.5% a year in Jul–Sep 2026."   # what was asked, more fully
    assert doc["blocks"][1]["text"] == "From FinLit's Learn pages, as of 24 Dec 2026."
    assert doc["blocks"][2]["text"] == "FinLit doesn't hold an answer on how reliable the figures are."      # reported form, never the question quoted
    assert "IMF expects" not in D.to_text(doc) and "closest question" not in D.to_text(doc) and "answers this as" not in D.to_text(doc)


def test_an_faq_of_another_question_opens_with_its_answer_and_names_the_question_in_the_scope_line():
    doc = G.general("Is China's economy slowing?", [WORLD], [])   # another question on the subject: the frame only in the scope line
    assert D.validate(doc) == [] and D.said(doc["blocks"][0]["text"], doc["cells"]) == "China: 4.5% a year in Jul–Sep 2026."
    assert doc["blocks"][1]["text"] == 'FinLit answers this as: "How fast is China growing?", from its Learn pages, as of 24 Dec 2026.'
    assert "doesn't hold" not in D.to_text(doc) and "does not hold" not in D.to_text(doc)   # no claim about what is not held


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


def test_with_no_clean_cut_a_sentence_over_45_words_is_no_line_one():
    # the coordinator, 27 Dec 2026 (11:17): the 45-word cap stays (it used to stand whole up to 60); with no cut, the FAQ goes to AI-CONTENT
    s50 = " ".join(["word"] * 49) + " end."
    assert G._cut(s50) == ("", "")
    assert G._cut(" ".join(["word"] * 70) + ".") == ("", "")


def test_a_trailing_citation_moves_out_of_line_one_and_a_cut_keeps_every_part_asked():
    long = ("Japan's consumer prices excluding fresh food have been rising at around 2.5% a year recently, and the Bank of Japan judges "
            "underlying inflation to be generally consistent with its 2% target, with wages and prices rising in interaction and medium- to "
            "long-term inflation expectations at around 2% (BOJ statement, 18 Dec 2026).")
    line, rest = G._cut(long, "Is Japan finally out of deflation?")
    assert line.endswith("consistent with its 2% target.") and rest.startswith("With wages and prices rising in interaction")
    assert "(BOJ statement" not in line
    two = ("The ECB's November 2026 Financial Stability Review gives two reasons the gap appears: euro area markets hold less of their value in "
           "technology and AI-related firms, so they miss out on those firms' valuation gains, while US tech valuations rest on ambitious "
           "earnings expectations, though below their record.")
    assert G._cut(two, "Why are European stocks cheaper than US stocks?") == ("", "")     # "two reasons": both in line one, or no cut
    cited = " ".join(["w"] * 44) + " (provisional, read 23 Dec 2026)."
    assert G._cut(cited) == (" ".join(["w"] * 44) + ".", "The figures are provisional, read 23 Dec 2026.")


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


# ---- the coordinator, 27 Dec 2026, point B: when the table is the answer, line one is made from it, never "FinLit doesn't hold a direct answer"

def _tab(page, heading, rows, date="17 Dec 2026", slug="x"):
    return {"role": "context", "kind": "table", "text": heading, "source": f"FinLit Learn: {page} > {heading}",
            "link": f"finlitventures.com/learn/{slug}#t", "date": date, "rows": rows}


QUARTERS = [["Quarter", "Revenue", "Net profit", "Operating margin"], ["Jul–Sep 2025", "₹2,31,366 Cr", "₹90,192 Cr", "10.4%"],
            ["Oct–Dec 2025", "₹2,44,785 Cr", "₹12,471 Cr", "11.5%"], ["Jan–Mar 2026", "₹2,89,149 Cr", "₹22,518 Cr", "13.1%"],
            ["Apr–Jun 2026", "₹2,85,974 Cr", "₹17,546 Cr", "11.5%"], ["Jul–Sep 2026", "₹3,01,822 Cr", "₹10,768 Cr", "11.1%"]]
B_CASES = [
    ("How is the automobile industry doing in the latest quarter: revenue, margins and the leaders?",               # DEEP-autos: oldest first
     _tab("Automobiles", "The latest quarter in numbers", QUARTERS),
     "Automobiles in Jul–Sep 2026: revenue ₹3,01,822 crore, up from ₹2,31,366 crore in Jul–Sep 2025; net profit ₹10,768 crore; operating margin 11.1%."),
    ("How much GST did the government collect last month?",                                                         # FIS-11: newest first
     _tab("GST collections", "History", [["Period", "Gross GST", "Growth"], ["Nov 2026", "₹2.17 lakh Cr", "+27.2%"], ["Oct 2026", "≈₹2.31 lakh Cr", "+22.9%"],
                                         ["Apr–Nov 2026", "₹16.94 lakh Cr", "+14.8%"], ["Nov 2025", "₹1.70 lakh Cr", "+0.7%"]], "27 Dec 2026"),
     "GST collections in Nov 2026: gross GST ₹2.17 lakh crore, up from ₹1.70 lakh crore in Nov 2025; growth +27.2%."),
    ("What did the RBI project for growth and inflation in its latest policy?",                                     # CBK-08: a forecast, "for"
     _tab("RBI monetary policy", "RBI's forecasts", [["Quarter", "CPI inflation", "GDP growth"], ["2026-27 (full year)", "5.3%", "7.5%"],
                                                     ["Q3 (Oct–Dec 2026)", "6.3%", "7.5%"], ["Q4 (Jan–Mar 2027)", "6.1%", "7.1%"]], "27 Dec 2026"),
     "RBI's forecasts for 2026-27 (full year): CPI inflation 5.3%; GDP growth 7.5%."),
    ("How did the IMF change its growth forecasts in the latest World Economic Outlook?",                           # MAC-04: rows by name
     _tab("Global growth and China", "IMF forecasts by economy", [["Economy", "2025", "2026", "2027"], ["World", "3.5%", "3.1%", "3.4%"],
                                                                  ["Japan", "1.2%", "0.7%", "0.7%"]], "27 Dec 2026"),
     "IMF forecasts by economy: World 3.5% in 2025, 3.1% in 2026 and 3.4% in 2027."),
    ("What are the IMF growth forecasts for Japan?",                                                    # unseen: the row asked
     _tab("Global growth and China", "IMF forecasts by economy", [["Economy", "2025", "2026", "2027"], ["World", "3.5%", "3.1%", "3.4%"],
                                                                  ["Japan", "1.2%", "0.7%", "0.7%"]], "27 Dec 2026"),
     "IMF forecasts by economy: Japan 1.2% in 2025, 0.7% in 2026 and 0.7% in 2027."),
    ("How did cement companies do in the latest quarter?",                                                          # unseen: a fall in words
     _tab("Cement", "The latest quarter in numbers", [["Quarter", "Revenue", "Operating margin"], ["Jul–Sep 2025", "₹48,210 Cr", "14.2%"],
                                                      ["Apr–Jun 2026", "₹55,004 Cr", "18.9%"], ["Jul–Sep 2026", "₹46,880 Cr", "13.0%"]]),
     "Cement in Jul–Sep 2026: revenue ₹46,880 crore, down from ₹48,210 crore in Jul–Sep 2025; operating margin 13.0%."),
]


@pytest.mark.parametrize("question,table,line", B_CASES)
def test_a_table_that_answers_gives_line_one_in_its_own_cells(question, table, line):
    doc = G.general(question, [table], [])
    assert doc is not None and D.validate(doc) == [] and _kinds(doc) == ["verdict", "scope", "table", "sources"]
    said = D.said(doc["blocks"][0]["text"], doc["cells"])
    assert said == line and "doesn't hold" not in D.to_text(doc)
    shown = " ".join(" ".join(r) for r in table["rows"])
    assert not re.search(r"\bCr\b", said)                                       # "crore" in full in a line made from cells
    figs = [f.rstrip(",.") for f in re.findall(r"[₹+]?\d[\d,.]*%?", said)]
    assert all(f in shown for f in figs if not re.fullmatch(r"20\d\d", f))      # no figure the table lacks


@pytest.mark.parametrize("question,table", [
    ("What happens after an IPO closes when applying through UPI?",                                 # DEA-04's table: a timeline in words
     _tab("Shareholder events", "Applying for an IPO through UPI", [["Day", "What happens"], ["T (issue closes)", "Bids accepted until 5 pm"],
                                                                     ["T+1", "Basis of allotment approved by 9 pm"], ["T+3", "Shares listed"]], "27 Dec 2026")),
    ("What changed in income tax slabs and capital gains tax in the latest budget?",               # FIS-12: columns that are no periods
     _tab("Income tax and capital gains tax", "Tax on investment gains", [["Investment", "Held up to 12 months", "Held over 12 months"],
                                                                          ["Listed shares", "20%", "12.5% above ₹1.25 lakh a year"],
                                                                          ["Dividends", "Slab rate", "Slab rate"]], "27 Dec 2026")),
])
def test_a_table_with_no_sentence_to_make_gives_no_document_never_a_heading(question, table):
    """The coordinator's C (27 Dec 2026): "Here is what FinLit holds on ..." is no answer: a table with no claim of its own, and no part
    to name as not held, gives no document (it was a heading as line one before)."""
    assert G.general(question, [table], []) is None


# ---- point D: line one keeps the sentence that answers; the period comes from the FAQ's own question when the answer has none

def _faqp(page, q, a, date="27 Dec 2026"):
    return {"role": "lead", "kind": "faq", "text": a, "source": f"FinLit Learn: {page} > Questions people ask > {q}",
            "link": f"finlitventures.com/learn/economy/{re.sub(r'[^a-z]+', '-', page.lower())}#faq", "date": date}


def test_line_one_keeps_the_sentence_that_answers_the_question():
    q = "What happens to returns if you miss the 10 best days in the market?"                     # PRT-17
    doc = G.general(q, [_faqp("Missing the market's best days", q, "In the five years from 22 Dec 2021 to 22 Dec 2026, the Nifty 50 rose 50.2% over "
                                 "1,231 trading days. Leaving out its 10 best days, the rise was 11.3%; leaving out the 20 best, it fell 10.2%.")], [])
    line = D.said(doc["blocks"][0]["text"], doc["cells"])
    assert "50.2%" in line and "11.3%" in line and "10.2%" in line
    q2 = "How fast did India's GDP grow in the latest quarter?"                                     # unseen: the first sentence answers, the next stays below
    doc2 = G.general(q2, [_faqp("India's GDP", q2, "Real GDP grew 8.2% in Jul–Sep 2026, the fastest in six quarters. Nominal growth was 8.7%.")], [])
    assert D.said(doc2["blocks"][0]["text"], doc2["cells"]) == "Real GDP grew 8.2% in Jul–Sep 2026, the fastest in six quarters."


def test_an_answer_with_no_period_takes_the_faq_questions():
    doc = G.general("How much did foreign investors (FIIs) buy or sell this month?",                # MKT-17
                    [_faqp("FPI and DII flows", "Did foreign investors buy or sell in November 2026?", "They bought a net ₹1,35,912 Cr on the exchanges.")], [])
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "Foreign investors bought a net ₹1,35,912 crore on the exchanges in November 2026."   # its subject too
    q = "Did domestic institutions buy or sell in October 2026?"                                     # unseen: its own period stands, never twice
    doc2 = G.general(q, [_faqp("FPI and DII flows", q, "They bought a net ₹52,794 crore in October 2026.")], [])
    assert D.said(doc2["blocks"][0]["text"], doc2["cells"]) == "Domestic institutions bought a net ₹52,794 crore in October 2026."


# ---- point F: "What is X, explained with a simple example": the definition first, then the worked figure; result first only for a calculation

def test_what_is_with_an_example_puts_the_definition_first_and_a_calculation_its_result():
    q = "What is compounding, explained with a simple example?"                                     # EDU-01
    doc = G.general(q, [_faqp("Money arithmetic", q, "Compounding is earning a return on past returns as well as on the money first put in: value after "
                             "n years = amount × (1 + r)^n. As an illustration, at an assumed 10% a year ₹1,00,000 becomes ₹1,10,000 after one year, "
                             "₹1,21,000 after two and ₹2,59,374 after ten.")], [])
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("Compounding is earning a return on past returns")
    ex = next(b for b in doc["blocks"] if b["kind"] == "howtoread")
    assert ex["title"] == "An example" and "2,59,374" in D.said(ex["text"], doc["cells"])
    q2 = "What is CAGR, explained with an example?"                                                  # unseen
    doc2 = G.general(q2, [_faqp("Money arithmetic", q2, "CAGR is the steady yearly rate that takes a starting value to an ending value: "
                               "(end ÷ start)^(1/n) − 1. As an illustration, ₹1,00,000 growing to ₹2,00,000 in 6 years is a CAGR of about 12.2%.")], [])
    assert D.said(doc2["blocks"][0]["text"], doc2["cells"]).startswith("CAGR is the steady yearly rate")
    q3 = "How much should I save each month to reach ₹10 lakh in 5 years?"                           # a calculation asked: the result leads
    doc3 = G.general(q3, [_faqp("Money arithmetic", q3, "Monthly saving = goal × i ÷ ((1 + i)^n − 1). At an assumed 12% a year, about ₹12,250 a "
                               "month for 60 months reaches ₹10 lakh.")], [])
    assert D.said(doc3["blocks"][0]["text"], doc3["cells"]).startswith("At an assumed 12% a year, about ₹12,250 a month")
    assert _kinds(doc3)[2] == "definition"


def test_a_definition_whose_heading_asks_a_question_is_titled_as_the_pages_example():
    q = "Why do credit rating agencies care about a country's fiscal deficit?"                      # FIS-10 (B7, 27 Dec 2026)
    lead = _faqp("Why rating agencies watch a country's fiscal deficit", q, "Because a sovereign rating judges whether a government can and will "
                 "repay its debt on time, and the deficit is what it borrows each year.")
    worked = {"role": "context", "kind": "formula", "text": "With debt at 84.3% of GDP and nominal growth assumed at 10% a year, a deficit of about 7.7% "
              "of GDP leaves the ratio where it began. One that equals the debt ratio times nominal GDP growth, divided by one plus that growth.",
              "source": "FinLit Learn: Why rating agencies watch a country's fiscal deficit > How large a deficit keeps a country's debt from rising?",
              "link": "finlitventures.com/learn/economy/fiscal-deficit-ratings#deficit", "date": "27 Dec 2026"}
    doc = G.general(q, [lead, worked], [])
    d = next(b for b in doc["blocks"] if b["kind"] == "definition")
    assert D.said(d["term"], doc["cells"]) == "A worked example" and not d["term"].endswith("?")


# ---- point C on the document: a closest table shares the subject; with nothing on it, the Glossary's meaning, then what is not held

def test_a_table_on_another_subject_is_never_the_closest_answer():
    q = "How did India's services exports grow this year?"                                               # XIM-02: engineering exports' table
    eng = _tab("Engineering exports by market: where India's engineering goods go", "Fastest-growing markets",
               [["Market", "Apr–Oct 2026, US$ mn", "Apr–Oct 2025, US$ mn", "Change"], ["Oman", "1,099", "483", "+127.6%"],
                ["Malaysia", "1,684", "846", "+99.0%"], ["Sri Lanka", "1,601", "822", "+94.9%"]], "27 Dec 2026")
    assert G.closest(q, [eng]) is None
    svc = _tab("Services trade", "Services exports by year", [["Year", "Services exports", "Growth"], ["2025-26", "$387.5 bn", "+13.6%"],
                                                              ["2024-25", "$341.1 bn", "+12.5%"], ["2023-24", "$303.2 bn", "+4.9%"]], "27 Dec 2026")
    assert G.closest(q, [eng, svc]) is not None                                                           # the services table answers


def test_with_nothing_on_the_subject_line_one_says_what_is_not_held_then_the_meaning():
    # the coordinator, 27 Dec 2026 (10:30): line one says what isn't held by its subject, the definition below; the meaning leads only
    # when what the term is was asked (EDU-08, below)
    q = "What is the put-call ratio telling us about the Nifty?"                                          # MKT-23
    off = _faqp("Factor ETFs", "Do factor ETFs cost more than a Nifty 50 ETF?", "Yes: expense ratios of 0.3% to 0.5% against about 0.05%.")
    gloss = {"role": "meaning", "kind": "definition", "source": "FinLit Glossary › Put-call ratio (PCR)", "link": "finlitventures.com/glossary#pcr",
             "text": "The put-call ratio is the number of put options traded or open divided by the number of call options. A high ratio means "
                     "more puts than calls.", "date": "27 Dec 2026"}
    doc = G.general(q, [off, gloss], [])
    assert doc is not None and D.validate(doc) == []
    # the coordinator's A2 (27 Dec 2026, 12:33): a held term is never "not held"; its meaning is line one, then the part not held
    assert _kinds(doc)[0] == "verdict" and D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("Put-call ratio (PCR): ")
    assert _kinds(doc)[-2] == "nothold" and "factor" not in D.to_text(doc).lower()                     # nothing made of the other FAQ
    meaning = {**gloss, "source": "FinLit Glossary › Opportunity cost", "text": "The value of the best alternative you give up when you choose."}
    doc = G.general("What is opportunity cost, with an investing example?", [off, meaning], [])               # EDU-08: what it is, asked
    assert _kinds(doc) == ["verdict", "nothold", "sources"]
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("The value of the best alternative")
    assert G._asks_meaning("What is India's unemployment rate in the latest labour force survey?", ["Unemployment rate"]) is False
    assert G._asks_meaning("What is Bajaj Finance's ROE, and what drives it?", ["Return on equity", "ROE"]) is False
    assert G.general("Is the stock market open on this holiday?",                                         # NEW-14: no term, no document
                     [_faqp("Bonus issues", "What does the bonus issue or stock split mean for my holding?", "You get more shares.")], []) is None


def test_a_table_beside_another_question_is_left_out_of_the_answer():
    """E (the coordinator, 27 Dec 2026; COM-40, DEA-16): a table of IPOs and open offers is not shown beside a question on bonus shares."""
    q = "What is a bonus issue?"
    lead = _faqp("Corporate actions", q, "A bonus issue gives existing holders free shares out of the company's reserves, in a fixed ratio.")
    ipo = _tab("Corporate actions", "Recent IPOs and open offers", [["Company", "Event"], ["Alpha Ltd", "IPO, 12 Dec 2026"],
                                                                    ["Beta Ltd", "Open offer, 15 Dec 2026"], ["Gamma Ltd", "IPO, 18 Dec 2026"]], "27 Dec 2026")
    doc = G.general(q, [lead, ipo], [])
    assert doc is not None and "table" not in _kinds(doc) and "Alpha" not in D.to_text(doc)


def test_a_table_of_several_events_keeps_only_the_rows_the_question_names():
    """E (COM-40, DEA-16): SEBI's rules on IPOs, open offers and delisting are not shown beside a question on a bonus issue or a QIP."""
    rules = _tab("Shareholder events", "What SEBI's rules say", [["Event", "SEBI's rule"], ["IPO application", "Retail minimum ₹10,000 to ₹15,000"],
                                                                  ["Open offer", "At 25% of voting rights"], ["QIP", "Qualified institutional buyers only"],
                                                                  ["Bonus issue", "Out of free reserves; never in place of a dividend"]], "27 Dec 2026")
    q = "What is a QIP, and why do companies use it instead of a rights issue?"
    lead = _faqp("Shareholder events", q, "A QIP sells new shares only to qualified institutional buyers, after a special resolution of shareholders.")
    doc = G.general(q, [lead, rules], [])
    assert "table" not in _kinds(doc)                                                   # one row asked: said in words
    assert "QIP: Qualified institutional buyers only." in D.to_text(doc)
    assert "Open offer" not in D.to_text(doc) and "IPO application" not in D.to_text(doc)
    q2 = "What does the bonus issue or stock split mean for my holding?"
    lead2 = _faqp("Shareholder events", q2, "Both give you more shares at a lower price and leave the value of your holding unchanged.")
    doc2 = G.general(q2, [lead2, rules], [])
    assert "Bonus issue: Out of free reserves; never in place of a dividend." in D.to_text(doc2) and "Open offer" not in D.to_text(doc2)
    assert D.said(doc2["blocks"][0]["text"], doc2["cells"]).startswith("Both the bonus issue and stock split give you more shares")


def test_an_answering_second_sentence_never_makes_line_one_too_long():
    """COM-40: the FAQ's first sentence with its second would run past 45 words; the first stands alone, its subject from the question."""
    q = "What does the bonus issue or stock split mean for my holding?"
    a = ("Both give you more shares at a lower price and leave the value of your holding unchanged; no money comes in or goes out. A bonus "
         "issue turns the company's free reserves, securities premium or capital redemption reserve into new shares and cannot replace a "
         "dividend (ICDR regulation 294).")
    lead = {"role": "lead", "kind": "faq", "text": f"**{q}** {a}", "qa": [{"q": q, "a": a}],
            "source": f"FinLit Learn: Shareholder events › Questions people ask › {q}", "link": "finlitventures.com/learn/shareholder-events#q",
            "date": "27 Dec 2026"}
    doc = G.general(q, [lead], [])
    assert doc is not None and D.validate(doc) == []
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == ("Both the bonus issue and stock split give you more shares at a lower price and "
                                                               "leave the value of your holding unchanged; no money comes in or goes out.")


def test_a_pronoun_subject_reaches_past_against():
    q = "How has the rupee done against the dollar, euro and yuan over 10 years?"
    a = "It weakened against all three. From 16 Dec 2016 to 18 Dec 2026 a dollar went from ₹67.82 to ₹92.31 (+36.1%)."
    lead = {"role": "lead", "kind": "faq", "text": f"**{q}** {a}", "qa": [{"q": q, "a": a}],
            "source": f"FinLit Learn: The rupee › Questions people ask › {q}", "link": "finlitventures.com/learn/rupee#q", "date": "27 Dec 2026"}
    doc = G.general(q, [lead], [])
    assert doc is not None and D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("The rupee weakened against all three.")


# The honest document for what FinLit doesn't hold (the coordinator, 27 Dec 2026): line one says what is not held by its subject, the
# Glossary's meaning where it holds the term, the pages on the subject only, else none.
def _hon(q, links=()):
    doc = G.honest(q, list(links))
    assert doc is not None and D.validate(doc) == []
    return doc


def test_the_honest_document_names_what_is_not_held_by_its_subject_then_the_glossary_meaning():
    doc = _hon("What is the put-call ratio telling us about the Nifty?")                                        # MKT-23
    # the coordinator's A2 (27 Dec 2026, 12:33): the Glossary line leads, then one sentence names the part not held
    assert _kinds(doc)[0] == "verdict" and _kinds(doc)[-2:] == ["nothold", "sources"]
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("Put-call ratio (PCR): ")
    assert doc["blocks"][-2]["text"] == "Beyond this meaning, FinLit doesn't hold an answer to this question."
    assert doc["blocks"][-1]["items"][0]["link"].startswith("/glossary#")
    assert "Nifty" not in doc["blocks"][0]["text"]                                     # never the question quoted back


def test_the_honest_document_with_no_subject_and_no_page_is_one_line():
    doc = _hon("Is the market closed on Monday for a holiday?",                                                # NEW-14
               [{"to": "/learn", "label": "FinLit Learn (sector, industry and economy documents)"}])
    assert _kinds(doc) == ["verdict"] and doc["blocks"][0]["text"] == "FinLit doesn't hold an answer to this question."


def test_the_honest_document_keeps_the_pages_the_honest_reply_chose_and_never_a_bare_index():
    doc = _hon("What are the top exports of India?", [{"to": "/learn/economy/india-trade", "label": "India's trade"},
                                                      {"to": "/learn", "label": "FinLit Learn"}, {"to": "/glossary", "label": "Glossary"}])
    assert [x["link"] for x in doc["blocks"][-1]["items"]] == ["/learn/economy/india-trade"]
    assert doc["blocks"][0]["text"] == "FinLit doesn't hold the top exports of India."


def test_a_difference_asked_is_the_subject_and_each_term_it_names_has_its_meaning():
    doc = _hon("What is the difference between fiscal deficit, revenue deficit and primary deficit?")          # FIS-04
    # the coordinator (27 Dec 2026, 16:01): every side held, as the side-by-side card finds them: the meanings side by side lead
    assert doc["blocks"][0]["text"].startswith("Fiscal deficit: ")
    assert [b["term"] for b in doc["blocks"] if b["kind"] == "definition"] == ["Revenue deficit", "Primary deficit"]
    doc = _hon("What is the difference between GDP and GVA, and why do they diverge?")                          # ECO-02: never "on GDP"
    assert doc["blocks"][0]["text"] == "FinLit doesn't hold a text on the difference between GDP and GVA."


def test_several_terms_asked_have_no_one_term_as_subject():
    doc = _hon("What are IRR, TVPI, DPI and PME, and why can IRR mislead?")                                     # PEQ-12
    assert doc["blocks"][0]["text"] == "FinLit doesn't hold an answer to this question."
    assert len([b for b in doc["blocks"] if b["kind"] == "definition"]) == 3


def test_a_glossary_name_is_written_as_the_member_wrote_it_and_anti_dilution_is_not_dilution():
    doc = _hon("What are the Basel III capital rules in plain words?")                     # A2: never "FinLit doesn't hold Basel III."
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("Basel III: ") and "doesn't hold Basel III" not in D.to_text(doc)
    terms = [b["term"] for b in _hon("What do liquidation preference, anti-dilution and pro-rata rights mean in a term sheet?")["blocks"]
             if b["kind"] == "definition"]
    assert "Dilution" not in terms and terms[:2] == ["Liquidation preference", "Pro-rata rights"]


# The coordinator's read of the third run (27 Dec 2026, 10:30), by rule.
@pytest.mark.parametrize("question,unnamed", [
    ("Why did the stock fall 8% today?", True),                                            # COM-42
    ("How much capital does the bank hold above the minimum (CRAR, CET1)?", True),         # BNK-09
    ("What is the promoter holding, and how much of it is pledged?", True),                # COM-30
    ("What happens to my shares if the company delists?", False),                          # any company
    ("Why did the bank stocks fall?", False),
    ("What are the rules on promoter pledges in India?", False),
    ("How did Reliance Industries do last quarter?", False),
])
def test_point_3_a_question_about_one_company_that_names_none_gets_no_document(question, unnamed):
    assert G.one_company_unnamed(question) is unnamed
    if unnamed:
        assert G.general(question, [_p("lead", "fact", "Promoters held 66.51% on 30 Sep 2026.", "Who owns it", "own")], []) is None


def test_point_4_a_ranking_asked_says_it_is_not_held_first_and_the_meaning_follows():
    gl = {"role": "lead", "kind": "definition", "text": "Current-account and savings-account deposits as a share of a bank's total deposits.",
          "source": "FinLit Glossary › CASA ratio", "link": "finlitventures.com/glossary#casa-ratio", "date": "27 Dec 2026"}
    doc = G.not_held("Which private banks have the highest CASA ratio, and how has it changed over the year?", [gl])            # M6-5
    assert doc is not None and D.validate(doc) == [] and _kinds(doc) == ["verdict", "definition", "sources"]
    assert doc["blocks"][0]["text"] == "FinLit doesn't hold a ranking of private banks by CASA ratio."      # its subject, never "nothing is guessed"
    assert doc["blocks"][1]["term"] == "CASA ratio"
    assert G.ranking_line("Which flexi-cap funds have beaten their benchmark over 5 years on rolling returns?", "Rolling returns") == \
        "FinLit doesn't hold a ranking of flexi-cap funds by rolling returns."                                                       # MFD-07
    doc = G.not_held("What is the CASA ratio?", [gl])
    assert _kinds(doc)[:2] == ["verdict", "nothold"]                                       # what the term is asked: the meaning leads, as before


@pytest.mark.parametrize("line,page,heading,want", [
    ("Finance, policy and regulation: The RBI raised the repo rate to 6.00% on 4 Dec 2026.", "Finance", "Policy and regulation",
     "The RBI raised the repo rate to 6.00% on 4 Dec 2026."),
    ("Banks, Risks and who is most exposed: 5. Rising bond yields. Banks are required to keep part of their funds in government bonds.",
     "Banks", "5. Rising bond yields", "Banks are required to keep part of their funds in government bonds."),
    ("Private Sector Bank, Growth drivers: How banking is changing. The private banks' cash-machine network is shrinking.",
     "Private Sector Bank", "How banking is changing", "The private banks' cash-machine network is shrinking."),
    ("Cement & Cement Products, profitability and margins: Margins fell to 13%.", "Cement & Cement Products", "Profitability and margins",
     "In Cement & Cement Products, margins fell to 13%."),
    ("Growth drivers :: Exports rose 12%.", "Textiles", "Growth drivers", "In Textiles, exports rose 12%."),     # its subject named
    ("China, India and Japan: growth held up.", "Global growth", "Asia", "China, India and Japan: growth held up."),   # no heading
])
def test_point_5_a_page_heading_is_never_line_one(line, page, heading, want):
    assert G.no_heading(line, {"source": f"FinLit Learn: {page} › {heading}"}) == want


def test_point_6_a_line_to_the_member_names_what_is_theirs_in_the_question_s_words():
    assert G.yours("You still own them, but they no longer trade on that exchange.", "What happens to my shares if the company delists?") == \
        "You still own your shares, but they no longer trade on that exchange."                                                     # DEA-15
    assert G.yours("Neither is known in advance: it depends on how prices move after the money goes in.",
                   "SIP or lump sum: which works better when markets are high?") == \
        "Which works better, SIP or lump sum, isn't known in advance: it depends on how prices move after the money goes in."      # MFD-22
    assert G.yours("You pay tax on it.", "How are gold ETFs taxed?") == "You pay tax on it."                    # nothing of theirs named


def test_point_7_units_are_written_in_full():
    assert G.crore("India's current account deficit is $19.2 bn, 0.23 pts more; ₹5 Cr.") == \
        "India's current account deficit is $19.2 billion, 0.23 points more; ₹5 crore."


@pytest.mark.parametrize("question,line,page,heading,ok", [
    ("Is there an exit load, and when does it end?",                                                                              # MFD-17
     "From 1 Apr 2026 SEBI's base expense ratio replaced the all-in expense ratio. SEBI also cut the maximum exit load from 5% to 3%.",
     "Mutual fund costs", "Questions people ask", False),
    ("How exposed is the world economy to a slowdown in China?",                                                                  # MAC-08
     "China's industrial output grew 4.6% in the year to November 2026.", "China's economy", "Questions people ask", False),
    ("What are the largest ETFs in the world by assets?", "FinLit's list held 57 factor ETFs on 22 Dec 2026.", "Factor ETFs", "At a glance",
     False),                                                                                                                       # ETF-16
    ("How did the IMF change its growth forecasts in the latest World Economic Outlook?",                                        # MAC-04
     "Advanced economies grow about 2% in 2026; emerging economies slow to 3.7%.", "Global growth", "IMF forecasts", False),
    ("How did the IMF change its growth forecasts in the latest World Economic Outlook?",
     "The IMF raised its world growth forecast for 2026 to 3.1% from 2.9%.", "Global growth", "IMF forecasts", True),
    ("What are the three categories of AIFs, and what does each do?",                                                             # ALT-15
     "Commitments to India's alternative investment funds reached ₹17.53 lakh crore by June 2026.", "AIFs", "At a glance", False),
    ("What are the three categories of AIFs, and what does each do?",
     "SEBI sorts AIFs into three categories: Category I funds invest in start-ups and infrastructure.", "AIFs", "Categories", True),
    ("How big is the Indian mutual fund industry, and how fast is it growing?",                                                   # MFD-27
     "Mutual fund assets were ₹88.89 lakh crore in November 2026 (AMFI).", "Mutual funds", "At a glance", True),
])
def test_points_1_and_2_line_one_speaks_of_what_was_asked(question, line, page, heading, ok):
    assert G.answers_asked(question, line, {"source": f"FinLit Learn: {page} › {heading}"}) is ok


def test_mac_04_a_change_asked_and_no_change_said_is_refused():
    assert not G.answers_asked("How did the IMF change its growth forecasts?", "Advanced economies grow about 2% in 2026.",
                               {"source": "FinLit Learn: Global growth › IMF forecasts"})


def test_the_parts_a_question_lists_that_the_document_lacks_are_named():
    assert G.missing_parts("What are the FDI caps for insurance, defence and banking?",
                           "Foreign ownership of insurers of up to 100% is allowed.") == "defence and banking"                # REG-12
    assert G.missing_parts("What are the FDI caps for insurance, defence and banking?", "Nothing of them.") == ""          # none: not a part
    assert G.missing_parts("What is the repo rate?", "6.00%") == ""


def test_finlit_s_own_talk_about_reading_and_a_circular_s_file_number_are_never_said():
    lead = _p("lead", "faq", "SEBI's circular of 1 Oct 2024 (SEBI/HO/MRD/TPD-1/P/CIR/2024/132) set six measures for equity index derivatives. "
              "NPCI's own monthly page could not be read as text, so later months are not given here. "
              "Their sites refuse FinLit's reader, so FinLit does not quote them. The measures began on 20 Nov 2024.",
              "Questions people ask > What changed in SEBI's F&O rules for individual traders?", "fo")
    doc = G.general("What changed in SEBI's F&O rules for individual traders?", [lead], [])
    assert doc is not None and D.validate(doc) == []
    text = D.to_text(doc)
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("SEBI's circular of 1 Oct 2024 set six measures")
    assert "CIR/" not in text and "could not be read" not in text and "FinLit's reader" not in text


def test_a_difference_whose_terms_are_all_held_puts_both_meanings_side_by_side():
    doc = _hon("What is the difference between EBITDA and operating profit?")
    assert _kinds(doc) == ["verdict", "nothold", "sources"]
    assert doc["blocks"][0]["text"] == ("EBITDA is earnings before interest, tax, depreciation and amortisation; the operating profit is profit "
                                        "from the core business: revenue minus operating costs, before interest, depreciation, tax and other income.")
    assert doc["blocks"][1]["text"] == "FinLit holds no text comparing them."
    doc = _hon("What is the difference between fiscal deficit, revenue deficit and primary deficit?")     # all three held now (FIS-04)
    assert doc["blocks"][0]["text"].startswith("Fiscal deficit: ") and doc["blocks"][-2]["text"] == "FinLit holds no text comparing them."


def test_com_03_cmd_01_mfd_29():
    taiwan = {"source": "FinLit Learn: Taiwan › At a glance", "date": "27 Dec 2026"}
    assert not G.answers_asked("Who are TSMC's largest customers?",                                                              # COM-03
                               "TSMC alone was 42.6% of the Taiwan Stock Exchange's market value at the end of 2025.", taiwan)
    assert G.answers_asked("Who are TSMC's largest customers?", "Apple and Nvidia are TSMC's largest customers.", taiwan)
    oil = {"source": "FinLit Learn: Lubricants › Base oil and crude prices", "date": "27 Dec 2026"}
    assert not G.answers_asked("What is the Brent crude price today, and why did it move?",                                       # CMD-01
                               "Brent averaged USD 124.77 a barrel in October 2026 and the rupee 95.51 to the dollar.", oil)
    assert G.answers_asked("What is India's CPI inflation now?", "CPI inflation was 5.4% in November 2026.",                         # a month behind
                           {"source": "FinLit Learn: Inflation › Now", "date": "27 Dec 2026"})
    assert G.missing_count("How many SIP accounts are active, and what is the monthly SIP flow?",                                    # MFD-29
                           "SIP contributions reached ₹32,160 crore a month.") == "SIP accounts"
    assert G.missing_count("How many SIP accounts are active?", "There were 9.4 crore SIP accounts in November 2026.") == ""


def test_a_piece_cut_off_mid_sentence_keeps_its_whole_sentences():
    t = "Short options expiring that day carry an extra 2% margin. From 1 Feb 2025, an option\u2026."
    assert G._whole(t) == "Short options expiring that day carry an extra 2% margin."
    assert G._whole("A whole text.") == "A whole text."
    assert G._whole("Only a cut\u2026") == ""
    p = G._whole_qa({"qa": [{"q": "Q?", "a": "One. Two\u2026."}, {"q": "R?", "a": "Gone\u2026"}]})
    assert p["qa"] == [{"q": "Q?", "a": "One."}]


def test_trd_20_the_pair_that_holds_the_share_asked_leads_and_yes_is_dropped():
    q = "What share of individual F&O traders lose money, according to SEBI?"
    lead = {"role": "lead", "kind": "faq", "date": "27 Dec 2026", "link": "finlitventures.com/learn/economy/options-payoffs#faq",
            "source": "FinLit Learn: Options and SEBI's F&O rules › Questions people ask › What changed in SEBI's F&O rules?",
            "text": "**What changed in SEBI's F&O rules?** SEBI's circular of 1 Oct 2024 set six measures for equity index derivatives."}
    other = {"role": "context", "kind": "faq", "date": "27 Dec 2026", "link": "finlitventures.com/learn/economy/stockbroking#faq",
             "source": "FinLit Learn: Stockbroking › Questions people ask › Do most F&O traders lose money?",
             "text": "**Do most F&O traders lose money?** Yes. SEBI found that 87.7% of individual F&O traders lost money in FY26."}
    doc = G.general(q, [lead, other])
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "SEBI found that 87.7% of individual F&O traders lost money in FY26."
    assert not G.answers_asked(q, "SEBI's circular set six measures for equity index derivatives.", lead)     # what share: no figure, no answer


def test_xim_25_the_pages_blurb_is_dropped_and_it_takes_the_faqs_subject():
    p = {"text": "Revenue of the 22 companies rose 34.7% in Jul–Sep 2026; eight common questions on China, margins and exports, answered "
                 "with figures. FinLit's sources do not measure it: no official figure in them shows orders moving from China to India."}
    assert G._plain(p).startswith("FinLit's sources do not measure it:")
    held = 'Is the "China plus one" shift helping Indian specialty chemical makers?'
    assert G._its_subject("FinLit's sources do not measure it: no official figure shows it.", held) == \
        'FinLit\'s sources do not measure the "China plus one" shift: no official figure shows it.'


def test_a_context_facts_page_heading_is_dropped_from_its_block():
    q = "How many UPI transactions happened last month, and by value?"
    lead = {"role": "lead", "kind": "faq", "date": "27 Dec 2026", "link": "finlitventures.com/learn/fintech#faq",
            "source": f"FinLit Learn: Financial Technology (Fintech) › Questions people ask › {q}",
            "text": f"**{q}** The latest RBI figures FinLit read are for October 2026: 2,547 crore UPI transactions worth ₹31.53 lakh crore."}
    fact = {"role": "context", "kind": "fact", "date": "27 Dec 2026", "link": "finlitventures.com/learn/fintech#drivers",
            "source": "FinLit Learn: Financial Technology (Fintech) › Growth drivers",
            "text": "Financial Technology (Fintech), growth drivers: Paytm's distribution revenue rose 49% in Jul–Sep 2026."}
    doc = G.general(q, [lead, fact])
    texts = [D.said(str(b.get("text") or ""), doc["cells"]) for b in doc["blocks"]]
    assert not any("growth drivers:" in t for t in texts)
    assert any(t.startswith("Paytm's distribution revenue rose 49%") for t in texts)


def test_a_section_lead_answers_when_it_carries_every_word_of_the_subject():
    tax = {"role": "lead", "kind": "fact", "text": "Equity gains in Vegaland are taxed at 20% within 12 months, under the budget's new slab table.",
           "source": "FinLit Learn: Vega tax › Capital gains"}
    assert G._answers("What changed in income tax slabs and capital gains in the latest budget?", tax)
    fuel = {"role": "lead", "kind": "fact", "text": "Vega Cement's kiln fuel cost rose and its capacity use fell.", "source": "FinLit Learn: Cement › Risks"}
    assert not G._answers("How concentrated is the cement industry? What share of capacity do the top five companies hold?", fuel)


def test_a_part_not_held_is_said_in_reported_form_never_the_question_quoted():
    q = "How fast did China's economy grow, and how reliable are the figures?"
    assert G.later_part(q) == "how reliable are the figures"
    assert G.part_line(G.later_part(q), q) == "FinLit doesn't hold an answer on how reliable the figures are."
    q = "What is a QIP, and why do companies use it instead of a rights issue?"
    assert G.part_line(G.later_part(q), q) == "FinLit doesn't hold an answer on why companies use a QIP instead of a rights issue."
    q = "What are stablecoins, and how are they regulated in the US and India?"
    assert G.part_line(G.later_part(q), q) == "FinLit doesn't hold an answer on how stablecoins are regulated in the US and India."
    q = "What is NAV, and does a low NAV make a fund cheap?"                                  # a yes-or-no part is not turned
    assert G.part_line(G.later_part(q), q) == "FinLit doesn't hold an answer to the other part asked."
    assert G.later_part("What is the repo rate?") == ""
    said = 'China: 4.5% a year in Jul–Sep 2026. FinLit does not hold the other part asked ("How reliable are the figures?").'
    assert G._plain({"text": said}) == "China: 4.5% a year in Jul–Sep 2026."               # the upstream sentence never stands in line one


def test_a_sections_line_on_another_subject_never_leads():
    seafood = {"role": "lead", "kind": "fact", "source": "FinLit Learn: Seafood › Growth drivers › China, Europe and South-East Asia",
               "link": "finlitventures.com/learn/seafood#drivers", "date": "27 Dec 2026"}
    assert not G.answers_asked("What are container freight rates from Asia to Europe now?",                                     # XIM-22
                               "While the US bought less, other markets bought more.", seafood)
    nbfc = {**seafood, "source": "FinLit Learn: Finance › Policy and regulation"}
    assert not G.answers_asked("What are the RBI's scale-based rules for NBFCs?",                                                 # BNK-13
                               "The RBI raised the repo rate to 6.00% on 4 Dec 2026; NBFCs' borrowing costs follow with a lag, and its "
                               "scale-based rules set stricter tests.", nbfc)
    ferro = {**seafood, "source": "FinLit Learn: Ferro & Silica Manganese › Growth drivers › Global supply and the world market"}
    assert not G.answers_asked("Which countries gain from supply chains moving out of China?",                                   # MAC-28
                               "IBM names China, South Africa, India, Russia and Kazakhstan as the main producers.", ferro)
    itc = {**seafood, "source": "FinLit Learn: FMCG › Peers"}
    assert G.answers_asked("How does ITC's operating margin compare with its peers?",                                            # COM-12 stands
                           "The operating margin in the table is FinLit's trailing-year figure: 23.3% for ITC.", itc)
    imf = {**seafood, "kind": "series", "source": "FinLit Learn: Global growth and China › IMF forecasts by economy"}
    assert not G.answers_asked("How did the IMF change its growth forecasts in the latest World Economic Outlook?",               # MAC-04
                               "Advanced economies grow about 2% in 2026; emerging economies slow to 3.7% as the Middle East contracts.", imf)
    world = {**seafood, "kind": "faq"}
    assert G.answers_asked("Is China's economy slowing?", "China: 4.5% a year in Jul–Sep 2026.", world)        # "China's economy" is no thing owned


def test_the_honest_line_never_says_answers_this_directly_and_a_held_series_is_never_not_held():
    # the coordinator, 27 Dec 2026 (12:12): "FinLit doesn't hold <subject>."; a series a builder answers (ECO-13: #2732's unemployment
    # rate) is never said not held: its builder went first and failed, so FinLit couldn't read it just now
    for q in ("What is the put-call ratio telling us about the Nifty?", "What are the top exports of India?", "Is the market closed on Monday?"):
        assert "answers this directly" not in D.to_text(_hon(q)) and "nothing is guessed" not in D.to_text(_hon(q))
    doc = _hon("What is India's unemployment rate in the latest labour force survey?")
    assert doc["blocks"][0]["text"] == "FinLit couldn't read India's unemployment rate just now; ask again in a few minutes."
    assert "doesn't hold" not in D.to_text(doc)


def test_loans_credit_advances_beside_a_lender_and_projections_forecast_outlook_beside_the_central_bank_are_one_word():
    # the coordinator, 27 Dec 2026 (12:12, ruling 5): these two sets only, each with its near misses left out
    assert G._one_word("How fast are bank loans and deposits growing in India?", "Bank credit grew 19.3%.") == \
        "How fast are bank credit and deposits growing in India?"                                                  # BNK-01
    assert G._one_word("What is the interest rate on bank loans?", "Bank credit grew 19.3%.") == "What is the interest rate on bank loans?"
    assert G._one_word("What are the RBI's projections for growth?", "The RBI's forecast for growth is 7.5%.") == \
        "What are the RBI's forecast for growth?"                                                                  # CBK-08's words
    assert G._one_word("What do brokers forecast for the RBI's next move?", "The RBI's outlook is cautious.") == \
        "What do brokers forecast for the RBI's next move?"                                                        # a broker's forecast stays


def test_a_reason_asked_and_not_given_is_said_not_held_even_with_blocks_below():
    q = "What is a QIP, and why do companies use it instead of a rights issue?"                                    # DEA-16
    lead = {"role": "lead", "kind": "faq", "date": "27 Dec 2026", "link": "finlitventures.com/learn/deals#faq",
            "source": "FinLit Learn: Deals › Questions people ask › What is a QIP?",
            "text": "**What is a QIP?** A QIP sells new shares only to qualified institutional buyers such as mutual funds, insurers and banks."}
    fact = {"role": "context", "kind": "fact", "date": "27 Dec 2026", "link": "finlitventures.com/learn/deals#rules",
            "source": "FinLit Learn: Deals › What SEBI's rules say", "text": "An open offer is due at 25% of the voting rights."}
    doc = G.general(q, [lead, fact])
    assert "FinLit doesn't hold an answer on why companies use a QIP instead of a rights issue." in [b["text"] for b in doc["blocks"] if b["kind"] == "nothold"]


def test_a_forecast_asked_says_finlit_doesnt_forecast_with_dates_from_the_held_calendar():
    # the coordinator, 27 Dec 2026 (12:12, ruling 3): CBK-04 and MAC-17
    cal = _faq("When is the next RBI MPC, FOMC and ECB meeting?",
               "**When is the next RBI MPC, FOMC and ECB meeting?** The US Federal Reserve's FOMC meets on 26–27 Jan 2027 and announces on 27 Jan; "
               "the ECB's Governing Council meets on 3–4 Feb 2027 and announces on 4 Feb; the RBI's MPC meets on 3–5 Feb 2027 and announces on 5 Feb.")
    doc = G.general("Will the RBI cut rates at the next meeting?", [cal])
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == "FinLit doesn't forecast the RBI's next decision; the next meeting's outcome is due on 5 Feb 2027."
    doc = G.general("How many rate cuts or hikes do markets expect from the Fed, ECB and RBI next year?", [cal])
    assert D.said(doc["blocks"][0]["text"], doc["cells"]) == ("FinLit doesn't hold what markets expect from the Fed, the ECB and the RBI; the next "
                                                               "decisions are due on 27 Jan 2027 (Fed), 4 Feb 2027 (ECB) and 5 Feb 2027 (RBI).")
    assert G.forecast("When is the next RBI MPC meeting?", [cal]) is None                     # a date asked, no forecast: the FAQ answers it
    assert G.forecast("Will the RBI cut rates?", [_faq("Q?", "**Q?** Inflation was 5.4% in November 2026.")]) is None   # no date held, no line


def test_a_closest_questions_line_names_its_group_and_what_is_not_held():
    # the coordinator, 27 Dec 2026 (12:12, ruling 4): XIM-06 and M6-20
    exports = "Taiwan's exports grew 44.8% in November 2026 from a year earlier, to US$92.73 billion."
    assert G._neighbour_named(exports, "What were Taiwan's export orders last month, and how much came from AI servers and chips?",
                              "How fast are Taiwan's exports growing, and how much is driven by AI servers and chips?", exports, "Taiwan") == \
        "Taiwan's exports grew 44.8% in November 2026 from a year earlier, to US$92.73 billion; FinLit doesn't hold Taiwan's export orders."
    fmcg = "Weighted by value, foreign institutions owned 14.3% at 30 Sep 2026."
    assert G._neighbour_named(fmcg, "Which industries had the largest foreign institutional selling in the last quarter?",
                              "Who is selling and who is buying FMCG shares?", fmcg, "Fast Moving Consumer Goods") == \
        "In FMCG, weighted by value, foreign institutions owned 14.3% at 30 Sep 2026."
    target = "The fiscal deficit so far this year is ₹9.54 lakh crore, 56.3% of the full-year target."
    assert G._neighbour_named(target, "What is India's fiscal deficit target for this year, and is the government on track?",
                              "How is the fiscal deficit tracking?", target, "Fiscal deficit") == target           # the target is said: nothing added
    cpi = "From the January 2026 data, CPI uses 2024 as the base year."
    assert G._neighbour_named(cpi, "How has the CPI basket changed with the new base year?", "What changed in the CPI?", cpi, "Inflation") == cpi


def test_in_its_latest_policy_is_where_the_figure_comes_from():
    # the coordinator, 27 Dec 2026 (12:22): CBK-08's "in its latest policy" is a trailing source phrase; the word sets stay as they are
    text = "The RBI expects inflation above 6% in Oct–Mar and growth of 7.5% for the year; it raised both in December."
    assert G._says_the_subject("What did the RBI project for growth and inflation in its latest policy?", text)
    assert G._POLICY_TAIL.sub("?", "What is in the RBI's latest policy?") == "What is in the RBI's latest policy?"   # the policy is the subject


def test_line_one_names_the_group_together_and_the_later_part_not_held():
    # the coordinator, 27 Dec 2026 (12:12, ruling 4): M6-6 and FIS-14
    npa = "Gross NPA at public sector banks was 1.69% and net NPA 0.33% in Sep 2026."
    assert G._together(npa, "Compare gross and net NPA of the five largest public sector banks over the last five quarters.") == (
        "Gross NPA at public sector banks was 1.69% and net NPA 0.33% in Sep 2026; these are for the public sector banks together, and "
        "FinLit doesn't hold them bank by bank here.")
    assert G._together(npa, "How have public sector banks' NPAs changed?") == npa                          # the group asked: nothing added
    assert G._together("SBI's gross NPA was 1.6%.", "Compare NPA of the five largest public sector banks.") == "SBI's gross NPA was 1.6%."
    held = "Here is what FinLit holds on GST rates and the GST Council: rates on everyday items, as of 13 Dec 2026."
    assert G._and_not_held(held, "How does the GST council change rates, and what changed at the last meeting?", held + " Cement 28% 18%") == (
        "Here is what FinLit holds on GST rates and the GST Council: rates on everyday items, as of 13 Dec 2026; FinLit doesn't hold what "
        "changed at the last GST council meeting.")
    assert G._and_not_held(held, "What are the GST rates on everyday items?", held) == held                   # one part: nothing added


def test_a_held_term_leads_with_its_meaning_then_names_the_part_not_held():
    # the coordinator's A2 (27 Dec 2026, 12:33): EDU-12, EDU-05
    assert G.part_line("how do you estimate the cost of equity with CAPM?", "What is WACC, and how do you estimate the cost of equity with CAPM?") == \
        "FinLit doesn't hold an answer on how you estimate the cost of equity with CAPM."
    assert G.part_line("why does a little of it help the economy?", "What is inflation, and why does a little of it help the economy?") == \
        "FinLit doesn't hold an answer to the other part asked."                        # never "why does a little of inflation help" quoted back


def test_a_live_page_that_shows_what_is_asked_is_given_and_said():
    # the coordinator's A4 (27 Dec 2026, 12:33): MKT-04, MFD-28, NEW-13 are on live FinLit pages; point 5 (15:28): the line names what the
    # page shows, never "shows this"; MKT-22 is no page: the Trading lab's market mood is the tone of news headlines, not fear or greed
    for q, to, what in [("Which indices did best this month: large, mid or small caps?", "/premium/markets", "Every NSE index's returns"),
                        ("Which categories saw the largest inflows and outflows last month?", "/funds/insights", "Mutual fund inflows and outflows by category"),
                        ("Which Nifty companies report results this week?", "/results", "The days companies declare their quarterly results")]:
        doc = G.honest(q, [])
        line = D.said(doc["blocks"][0]["text"], doc["cells"])
        assert line.startswith(what) and line.endswith(f"finlitventures.com{to}.") and "shows this" not in line, q
        assert "doesn't hold" not in D.to_text(doc)
    assert "/lab" not in D.to_text(G.honest("Is market sentiment fearful or greedy right now?", []))
    for q in ("What was India's merchandise trade deficit last month?", "Which stocks crossed above their 200-day moving average today?",
              "What is the put-call ratio telling us about the Nifty?"):
        assert G.page_holding(q) is None, q                                    # not held on a page; a cue word near it is no page


def test_a_held_term_whose_meaning_cannot_be_shown_is_never_said_not_held(monkeypatch):
    import finlit.ask.nearest as N
    from finlit.ask import ladder
    term = {"term": "Moving average (50-day, 200-day)", "id": "moving-average", "meaning": "The average closing price over the last 50 or 200 days."}
    monkeypatch.setattr(N, "glossary_term", lambda q: term)
    monkeypatch.setattr(ladder, "asked_subject", lambda q: term["term"])
    doc = G.honest("Which stocks crossed above their 200-day moving average today?", [])                     # TRD-03
    assert doc["blocks"][0]["text"] == "FinLit doesn't hold an answer to this question."
