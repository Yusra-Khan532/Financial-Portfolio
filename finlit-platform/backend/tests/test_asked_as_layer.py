"""The asked-as layer (the coordinator, 29 Dec 2026, 12:35 and 12:50 IST, A): ask/askedas.find reaches a concept FAQ row from another
everyday wording of it (learn/data/asked_as.json, #2915), and never from a question whose left-over words change what is asked."""
import asyncio
import json

import pytest

from finlit.ask import askedas

ROWS = askedas.DATA / "asked_as.json"


def test_every_wording_and_every_row_s_own_question_finds_its_row():
    data = json.loads(ROWS.read_text(encoding="utf-8"))
    missed = [(w, row, askedas.find(w)) for page, rows in data.items() for row, ws in rows.items() for w in [row, *ws]
              if askedas.find(w) != (page, row)]
    assert not missed, missed[:10]


@pytest.mark.parametrize("q, row", [
    ("Is short selling allowed in India?", "What is the short-selling and pledge-margin framework in India?"),
    ("Can retail investors short sell shares in India?", "What is the short-selling and pledge-margin framework in India?"),
    ("What is a share buyback?", "What is a stock buyback, and why do companies do it?"),
    ("How do circuit limits work?", "What are circuit limits (price bands) in stocks?"),
    ("Nifty vs Sensex", "What are the Nifty 50 and the Sensex?"),
    ("How many mutual fund folios are there?", "How many mutual fund folios are there in India?"),
])
def test_another_wording_reaches_its_row(q, row):
    assert askedas.find(q)[1] == row


@pytest.mark.parametrize("q", [
    "What is the difference between CAGR and absolute return?",    # never the XIRR row: CAGR is another measure
    "How much tax do I pay on short-term gains?",                  # the long-term row does not state the short-term rate
    "What is the 10-year bond yield now?",                         # India's: never the US row
    "How many fund houses are there?",                             # never the folio row
    "How many folios do I have?",                                  # one member's own: no row
    "Which stock should I buy?",                                   # advice: no row
])
def test_near_misses_find_no_row(q):
    assert askedas.find(q) is None


@pytest.mark.parametrize("q, row", [("What is the lock-in period in an IPO?", "How long are shares locked in after an IPO?"),   # never the
                                    ("Does a high dividend yield mean a good stock?",                                         # PE block sale
                                     "Does a high dividend yield make a share a sound purchase?")])                           # batch 18's row
def test_rows_written_since_reach_their_own_and_no_near_one(q, row):
    assert askedas.find(q)[1] == row


@pytest.mark.parametrize("q", ["What is a demat account?", "What is an ELSS fund?", "What is a rights issue?", "What is free cash flow?"])
def test_a_term_asked_alone_keeps_the_glossary_meaning(q):
    assert askedas.asked_as(q) == q


def test_the_row_s_own_question_is_what_goes_on():
    assert askedas.asked_as("Is short selling allowed in India?") == "What is the short-selling and pledge-margin framework in India?"
    assert askedas.asked_as("How do circuit limits work?") == "What are circuit limits (price bands) in stocks?"
    assert askedas.asked_as("How many fund houses are there?") == "How many fund houses are there?"


def test_left_over_words_that_change_the_meaning():
    assert askedas.stems("Is the Nifty overvalued?") == askedas.stems("Is the Nifty expensive?")          # the equal words find
    assert "10-year" in askedas.stems("What is the 10-year bond yield?")                                   # a figure kept whole
    assert askedas._caps("LODR full form") == {"lodr"} and askedas._caps("What is a SIP?") == {"sip"}
    assert askedas._meaning_words(frozenset({"short", "us", "not", "2026", "export", "lot"}), frozenset()) == {"short", "us", "not", "2026", "export"}


def test_two_rows_close_together_find_none(monkeypatch):
    monkeypatch.setattr(askedas, "scored", lambda q: [(0.8, "B1", "Row one?", "row one"), (0.7, "B2", "Row two?", "row two")])
    assert askedas.find("anything") is None                        # within MARGIN of the next row
    monkeypatch.setattr(askedas, "scored", lambda q: [(1.0, "B1", "Row one?", "row one"), (1.0, "B2", "Row two?", "row two")])
    assert askedas.find("anything") is None                        # two rows meet it word for word


@pytest.mark.parametrize("q", ["Should I buy gold now?", "Is this a cyclical industry?", "When is the next RBI meeting?",
                               "What is India's fiscal deficit?", "How big should my emergency fund be, and where should I keep it?"])
def test_advice_a_page_pointed_at_a_next_date_a_held_row_and_a_part_left_over_stay_as_today(q):
    assert askedas.asked_as(q) == q


def test_a_question_that_is_one_part_of_a_row_word_for_word_stays_for_the_part_rules():
    assert askedas.asked_as("How does an iron condor work?") == "How does an iron condor work?"


@pytest.mark.parametrize("q, row", [("Why was my order not executed?", "Why didn't my order get executed?"),
                                    ("What is the retail portion in an IPO?", "What is the retail quota in an IPO?"),
                                    ("What happens to my shares in a merger?", "What happens to shareholders in a merger?"),
                                    ("What is CPI inflation now?", "What is CPI inflation?"),
                                    ("What is a share split?", "What is Stock split?")])
def test_batch_19_routing_and_the_second_source_reach_their_rows(q, row):
    assert askedas.asked_as(q) == row


@pytest.mark.parametrize("q", ["What is tax?", "What is an offer?", "What is interest?", "What is the Nifty at?",
                               "Why is the stock market down today?", "Does it pay a dividend?", "What did the management say about demand?",
                               "What is the dividend yield of the Nifty 50?", "What are my contingent liabilities?"])
def test_the_second_source_never_meets_an_everyday_alias_a_page_s_own_question_or_a_question_pointed_at(q):
    assert askedas.asked_as(q) == q


def test_a_pack_row_stands_alone_only_when_whole_and_naming_its_page():
    assert askedas._stands_alone("How many banks are in Nifty Bank?")
    assert not askedas._stands_alone("Why so high?") and not askedas._stands_alone("What P/E do these companies trade at?")
    assert askedas._alias_kept("STT") and askedas._alias_kept("share split") and not askedas._alias_kept("tax")
    assert not askedas._whole("Simple interest") and askedas._whole("Goodwill")


@pytest.mark.parametrize("q, own", [("What happens to my shares in a merger?", None), ("How are my shares taxed?", None),
                                    ("How do my shares get split in a bonus issue?", None),
                                    ("How are my shares doing?", "portfolio"), ("What happened to my portfolio today?", "portfolio"),
                                    ("How much are my shares worth?", "portfolio"), ("How are my stocks performing?", "portfolio")])
def test_my_shares_in_a_general_question_is_any_holder_s_and_the_member_s_own_list_stays_own(q, own, monkeypatch):
    from finlit.ask import ladder
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    assert ladder.my_ask(q) == own


def test_switch_off_my_shares_stays_as_main(monkeypatch):
    from finlit.ask import ladder
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert ladder.my_ask("How are my shares taxed?") == "portfolio"


# ---------------------------------------------------------------- the coordinator, 29 Dec 2026, 16:27, 16:51 and 17:01 IST (explained answers on)
@pytest.fixture
def explain_on(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")


@pytest.mark.parametrize("q, asks", [("What is its dividend yield?", True), ("What is its P/E?", True), ("How much debt does it have?", True),
                                     ("Who are its promoters?", True), ("What is the P/E of the Nifty 50, and is it high?", False),
                                     ("Is it a good time to buy gold?", False), ("What does it mean?", False)])
def test_a_pronoun_with_no_company_asks_which_one(q, asks, explain_on):
    from finlit.ask import ladder
    assert ladder.pronoun_unnamed(q, []) is asks
    assert ladder.pronoun_unnamed(q, ["INFY"]) is False


@pytest.mark.parametrize("q, row, lead, unasked", [
    ("How long does an IPO refund take?", "How long are shares locked in after an IPO?", "After an IPO, SEBI's rules lock in ...", True),
    ("What happens to my SIP when the market falls?", "What happens if I miss a SIP instalment?", "A missed SIP instalment buys no units.", True),
    ("Why do share prices fall?", "Why do some good companies' shares fall after good results?", "Shares of a company can still fall.", True),
    ("What happens to bonds when interest rates rise?", "Why do bond prices fall when yields rise?", "Bond prices fall when rates rise.", False),
])
def test_a_nearest_row_of_another_verb_event_or_condition_is_not_the_answer(q, row, lead, unasked):
    assert askedas.event_unasked(q, row, lead) is unasked


def test_a_qualified_glossary_entry_is_not_the_bare_term_s_meaning(explain_on):
    from finlit.ask import cards
    assert cards.define_term("What is short selling?") is None
    assert askedas.asked_as("What is short selling?") == "What is the short-selling and pledge-margin framework in India?"
    assert cards.define_term("What is reported short selling?")["term"] == "Short selling (reported)"
    assert cards.define_term("What is accounts receivable?")["term"] == "Accounts receivable (debtors)"


def test_switch_off_the_qualified_entry_stays_as_main(monkeypatch):
    from finlit.ask import cards
    monkeypatch.setenv("ASK_EXPLAIN", "off")
    assert cards.define_term("What is short selling?")["term"] == "Short selling (reported)"


@pytest.mark.parametrize("q, row", [("What happens if my fund house closes?", "What happens to my mutual fund if the fund house shuts down?"),
                                    ("What happens if my broker goes out of business?", "What happens to my shares if my broker shuts down?")])
def test_close_shut_and_wind_up_are_one_word_for_a_fund_house_or_broker(q, row):
    assert askedas.asked_as(q) == row


def test_the_market_closing_is_never_a_shutdown():
    assert askedas.stems("What time does the market close?") == askedas.stems("What time does the market close?")
    assert "shut" not in " ".join(askedas.stems("What time does the market close?"))


def test_small_company_shares_are_small_caps_and_depend_on_is_drivers(explain_on):
    from finlit.ask import answertopic, ladder
    assert answertopic.asked("What are the risks of buying small company shares?") == "small"
    assert ladder.depends_plain("What does the auto sector depend on?") == "What drives the auto sector?"
    assert ladder.depends_plain("What does the RBI do?") == "What does the RBI do?"


def test_a_how_to_read_line_never_leads_its_figure_does():
    from finlit.ask import ladder
    t = ("GST rates and the GST Council, how to read it: Read monthly collections against a year earlier; November 2026 growth of 27.2% came "
         "against a weak base. (FinLit Learn: GST rates and the GST Council › How to read it · 13 Dec 2026)")
    assert ladder.read_line_figure(t).startswith("November 2026 growth of 27.2% came against a weak base. (FinLit Learn:")
    assert ladder.read_line_figure("X, how to read it: Read it against a year earlier. (FinLit Learn: X)").startswith("X, how to read it")


# ---------------------------------------------------------------- the meaning search's row (askedas.meaning_pick, the coordinator, point 1)
def test_a_meaning_row_needs_the_score_and_the_gap():
    row = ("asked_as", "B99", "What are the risks of small caps?")
    assert askedas.meaning_pick("what are the risks of small company shares", [(*row, 0.90), ("asked_as", "B93", "Another row?", 0.80)]) == row[1:]
    # Under 0.86 a row is taken only when every word asked is in it and the next other row is well behind (the coordinator, 30 Dec 2026,
    # 16:33 IST: small company shares are small caps; floor askedas.LOW_FLOOR set on the held-out and whole-row-left-out measures).
    assert askedas.meaning_pick("what are the risks of small company shares", [(*row, 0.84), ("asked_as", "B93", "Another row?", 0.70)]) == row[1:]
    below = round(askedas.LOW_FLOOR - 0.01, 2)
    assert askedas.meaning_pick("what are the risks of small company shares", [(*row, below), ("asked_as", "B93", "Another row?", 0.60)]) is None
    assert askedas.meaning_pick("what are the risks of small company shares in a crash",
                                [(*row, 0.84), ("asked_as", "B93", "Another row?", 0.70)]) is None          # "crash": a word the row lacks
    assert askedas.meaning_pick("what are the risks of small company shares",
                                [(*row, 0.84), ("asked_as", "B93", "What risks do small company shares carry?", 0.82)]) is None   # too close
    assert askedas.meaning_pick("what are the risks of small company shares", [(*row, 0.90), ("asked_as", "B93", "Another row?", 0.89)]) is None


def test_a_meaning_row_is_held_to_the_left_over_check():
    rows = [("asked_as", "B42", "What is the 10-year bond yield in India?", 0.93), ("asked_as", "B50", "Another?", 0.70)]
    assert askedas.meaning_pick("What is the US 10-year bond yield?", rows) is None             # a country left over


def test_a_glossary_row_counts_only_for_a_meaning_asked_and_never_a_qualified_entry(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    g = ("glossary", "exit-load", "What is Exit load?", 0.95)
    assert askedas.meaning_pick("What is exit load?", [g, ("asked_as", "B91", "Another?", 0.70)]) == ("glossary:exit-load", "What is Exit load?")
    assert askedas.meaning_pick("Why did my fund charge an exit load in 2025?", [g, ("asked_as", "B91", "Another?", 0.70)]) is None
    q = ("glossary", "short-selling-reported", "What is Short selling (reported)?", 0.95)
    assert askedas.meaning_pick("What is short selling?", [q, ("asked_as", "B93", "Another?", 0.70)]) is None


@pytest.mark.parametrize("q, row", [
    ("What is the repo rate and why does the RBI change it?", ("glossary", "repo-rate", "What is Repo rate?", 0.95)),     # two things asked
    ("What is India VIX now?", ("asked_as", "B88", "How often does India VIX spike?", 0.95)),                               # a level now
    ("How are my mutual funds performing?", ("asked_as", "B91", "How do I choose a mutual fund, and what should I compare?", 0.95)),  # mine
    ("Should beginners buy small caps?", ("asked_as", "B99", "Are small caps expensive?", 0.95)),                           # a judgement
    ("What is an offer?", ("glossary", "ask-price", "What is Ask price?", 0.95)),                                          # one everyday alias
    ("what is the pre-open session", ("glossary", "special-pre-open-session", "What is Special pre-open session?", 0.95)),  # not the whole name
    ("stablecoin kya hota hai", ("asked_as", "B95", "What is a penny stock, and why is it risky?", 0.95)),                 # words never used
])
def test_the_meaning_search_never_answers_these(q, row, explain_on):
    assert askedas.meaning_pick(q, [row, ("asked_as", "B1", "Another?", 0.60)]) is None


def test_a_row_that_itself_asks_should_is_reached_and_advice_still_is_not(explain_on):
    assert askedas.asked_as("How long should I keep my money in shares?") == "How long should money stay in shares?"   # batch 20 BHA-004
    assert askedas.asked_as("Which stock should I buy?") == "Which stock should I buy?"


def test_it_in_capitals_is_the_sector_never_a_pronoun(explain_on):
    from finlit.ask import ladder
    assert ladder.pronoun_unnamed("Why do IT company shares fall when the US economy slows?", []) is False   # batch 20 BHA-141
    assert ladder.pronoun_unnamed("What is its P/E?", []) is True


# ------------------------------------------------------------------ the coordinator, 29 Dec 2026, 19:35 IST (part 2), the explained answers on
@pytest.mark.parametrize("q, unnamed", [
    ("how long does it take to get money after selling shares", False),   # the dummy "it": a general question (the T+1 row)
    ("Is it safe to keep money in a bank?", False),
    ("How much debt does it have?", True),                                 # "it" as a company's subject
    ("What did SEBI change at its latest board meeting?", False),          # SEBI named before "its" (NEW-10)
    ("What is its dividend yield?", True),
])
def test_only_a_company_s_it_asks_which_company(q, unnamed):
    from finlit.ask import ladder
    assert ladder.pronoun_unnamed(q, []) is unnamed


def test_a_not_held_clause_naming_what_the_reply_explains_goes():
    from finlit.ask import ladder
    line = "Flexi Cap can hold any size; Multi Cap must keep at least 25% each in large, mid and small; FinLit doesn't hold a multicap fund."
    assert ladder.held_named_kept(line) == "Flexi Cap can hold any size; Multi Cap must keep at least 25% each in large, mid and small."
    assert ladder.held_named_kept("FinLit doesn't hold the risk.") == "FinLit doesn't hold the risk."      # nothing else said: it stays


def test_a_tool_page_s_own_text_never_answers_a_question_about_the_thing(monkeypatch):
    from finlit.ask import ladder
    shows = "- It lists 14,061 schemes. (FinLit Learn: Mutual funds & ETFs › What the tool shows · 29 Dec 2026, finlitventures.com/learn/tools/mutual-funds-etfs#shows)"
    faq = "- Units are locked in for three years. (FinLit Learn: Mutual funds & ETFs › Common questions › How long is ELSS locked? · 29 Dec 2026, finlitventures.com/learn/tools/mutual-funds-etfs#faq)"
    assert ladder.tool_text_unasked([shows, faq], "how are etfs different from mutual funds") == [faq]
    assert ladder.tool_text_unasked([shows], "What does the mutual fund tool show?") == [shows]


def test_a_not_held_subject_keeps_its_setting(monkeypatch):
    from finlit.ask import answergeneral, ladder
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    assert answergeneral._with_setting("what is the risk in futures trading", "the risk") == "the risk in futures trading"
    assert answergeneral._with_setting("what is the minimum money needed for an ipo", "the minimum money needed") == "the minimum money needed for an IPO"
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    assert answergeneral._with_setting("what is the risk in futures trading", "the risk") == "the risk"   # switch off: as on main


def test_no_glossary_meaning_under_the_honest_line_for_a_member_s_own_case(monkeypatch):
    from finlit.ask import explain, ladder
    monkeypatch.setattr(explain, "on", lambda: True)
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    assert ladder._have_opener("do i pay tax if i sell my mutual fund at a loss") is None


@pytest.mark.parametrize("q, row", [
    ("What is CPI inflation now?", "What is CPI inflation?"),          # the row is the question without "now": it stands
])
def test_now_asked_keeps_the_row_that_is_the_same_question(q, row):
    assert askedas.asked_as(q) == row


def test_a_period_or_a_count_the_row_is_not_about_is_left_over():
    assert askedas._TIME_ASKED.search("What did inflation do last month?")
    assert askedas._COUNTED.search("How many fund houses are there?").group(1).split()[-1] == "houses"


def test_a_rule_s_text_is_no_reason_for_a_member_s_own_why():
    from finlit.ask import ladder
    got = {"rung": "data", "pieces": [{"role": "lead", "kind": "formula", "text": "Under the SEBI (Mutual Funds) Regulations ...",
                                       "source": "FinLit Learn: Mutual fund basics › What SEBI's rules say"}]}
    assert ladder.nearest_unasked("why is my fund's nav lower than my friend's fund", got)
    assert not ladder.nearest_unasked("How is NAV worked out?", got)


@pytest.mark.parametrize("on", [False, True])
def test_a_pronoun_with_no_company_asks_which_one_with_either_switch(monkeypatch, on):
    import asyncio
    from finlit.ask import explain, ladder
    monkeypatch.setattr(explain, "on", lambda: on)
    token = ladder._RULES.set(on)
    try:
        got = asyncio.run(ladder._no_model(object(), "What is its dividend yield?"))
    finally:
        ladder._RULES.reset(token)
    assert got["rung"] == "clarify" and got["text"] == ladder.WHICH_COMPANY


def test_a_futures_risk_question_is_answered_from_the_f_and_o_academy_never_not_held():
    from finlit.ask import ladder
    got = ladder.academy_pointer("what is the risk in futures trading", "FinLit doesn't hold the risk in futures trading.\nAsk again.")
    assert got.startswith("F&O carries a high risk of loss") and "doesn't hold" not in got and ladder.ACADEMY in got
    got = ladder.academy_pointer("how is the margin on nifty options worked out", "FinLit doesn't hold an answer to this question.")
    assert got.startswith("FinLit doesn't hold an answer to this question.\nFinLit's F&O Academy")
    assert ladder.academy_pointer("what are my options for saving tax", "FinLit doesn't hold x.") == "FinLit doesn't hold x."


# ------------------------------------------------------------------ the coordinator, 29 Dec 2026 (A and B), the explained answers on
def test_the_meaning_search_judges_only_learn_rows_and_lines_it_holds():
    rows_held = {"what is the coupon of a bond?"}
    faq = {"kind": "faq", "source": "FinLit Learn: Bond arithmetic › Questions people ask › What is the coupon of a bond?", "text": "A coupon ..."}
    assert askedas.lead_judged(faq, rows_held) == ("row", "What is the coupon of a bond?")
    assert askedas.lead_judged({**faq, "source": faq["source"].replace("coupon", "yield")}, rows_held) == ("text", "What is the yield of a bond?")
                                                                                     # a row the index lacks: its own question, scored directly
    assert askedas.lead_judged({"kind": "fact", "source": "FinLit Learn: Emerging markets › Outlook", "doc": "x",
                                "text": "India's CPI inflation was 6.17% in November 2026."}, rows_held) is None   # a held figure
    assert askedas.lead_judged({**faq, "text": "Silver fell about 17% in November 2026 from October."}, rows_held) is None
    assert askedas.lead_judged({"kind": "series", "source": "FinLit: CPI", "text": "6.17%"}, rows_held) is None


def test_a_lead_far_from_the_question_by_meaning_scores_under_the_floor():
    rows = [("asked_as", "B1", "Can I buy a bond with small money?", 0.92), ("faq", "B2", "What is the coupon of a bond?", 0.70)]
    assert askedas.lead_score(("row", "What is the coupon of a bond?"), rows) < askedas.LEAD_FLOOR
    assert askedas.lead_score(("row", "Can I buy a bond with small money?"), rows) >= askedas.LEAD_FLOOR
    assert askedas.lead_score(("row", "Not among them?"), rows) < 0.70           # not in the list: under its last row
    assert askedas.lead_score(("page", "B1"), rows) == 0.92


@pytest.mark.parametrize("q, leads", [
    ("what is a circuit breaker in the stock market", "Circuit breaker: "),
    ("what is the face value of a share", "Face value: "),
    ("what is the exit load on a mutual fund", "Exit load: "),
    ("What is GMP in an IPO?", "Grey market premium (GMP): "),
    ("what is a sector fund and why is it riskier", "Sectoral and thematic funds: "),
])
def test_what_is_a_held_term_in_a_general_setting_leads_with_its_meaning(monkeypatch, q, leads):
    from finlit.ask import answergeneral, ladder
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    blocks = answergeneral.honest(q)["blocks"]
    assert blocks[0]["text"].startswith(leads)
    if "riskier" in q:
        assert any(b["text"] == "FinLit doesn't hold an answer on why a sector fund is riskier." for b in blocks if b["kind"] == "nothold")


@pytest.mark.parametrize("q", [
    "What is the ROE of the company?",               # one company's figure, never a meaning
    "What is the market cap of all listed companies?",
    "What is the current account deficit?",          # "Current account" is a bank account: never its meaning first
    "What are IRR, TVPI, DPI and PME?",              # a list
    "What is an ETF and how is it different from an index fund?",
    "how often does the rbi change the repo rate",   # how often is asked: never the definition first
])
def test_a_figure_a_list_a_comparison_or_how_often_never_leads_with_a_meaning(monkeypatch, q):
    from finlit.ask import answergeneral, ladder
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    first = answergeneral.honest(q)["blocks"][0]["text"]
    on = answergeneral.honest(q)
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    off = answergeneral.honest(q)
    if "how often" in q:
        assert first.startswith("FinLit doesn't hold")
    else:
        assert on["blocks"][0]["text"] == off["blocks"][0]["text"]        # as with the switch off


def test_the_honest_document_for_the_risk_in_futures_is_the_f_and_o_academy_s_line(monkeypatch):
    from finlit.ask import answergeneral, ladder
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    doc = answergeneral.honest("what is the risk in futures trading")
    assert doc["blocks"][0]["text"].startswith("F&O carries a high risk of loss")
    assert any(i["name"] == "FinLit F&O Academy" for b in doc["blocks"] if b["kind"] == "sources" for i in b["items"])
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    assert answergeneral.honest("what is the risk in futures trading")["blocks"][0]["text"].startswith("FinLit doesn't hold")


def test_an_industry_page_faq_is_judged_by_its_own_question_unless_the_question_names_that_page():
    lead = {"kind": "faq", "source": "FinLit Learn: Animal Feed › Questions people ask › Who owns these companies, and do foreign investors hold much?",
            "text": "At 30 Sep 2026 Godrej Agrovet's promoters held 67.72%."}
    assert askedas.lead_judged(lead, set()) == ("text", "Who owns these companies, and do foreign investors hold much?")
    assert not askedas.own_page_asked("how much of a company can foreigners own", lead)
    auto = {"kind": "faq", "source": "FinLit Learn: Automobile and Auto Components › Questions people ask › How did autos do?", "text": "..."}
    assert askedas.own_page_asked("How is the auto sector doing?", auto)


def test_near_tier_a_row_far_ahead_that_adds_one_word_is_taken_and_a_why_needs_a_why_row():
    def rows(*r):
        return list(r)
    crude = rows(("asked_as", "B80", "Why do crude oil prices matter for Indian companies?", 0.879),
                 ("asked_as", "B42", "How does a $10 rise in crude affect India's import bill?", 0.793))
    assert askedas.meaning_why("why is crude oil important for india", crude)[0] == ("B80", "Why do crude oil prices matter for Indian companies?")
    close = rows(crude[0], ("asked_as", "B87", "Why does the rupee fall when crude oil prices rise?", 0.85))
    assert askedas.meaning_why("why is crude oil important for india", close)[0] is None      # another row near: refused as before
    ipo = rows(("asked_as", "B93", "Can allotted IPO shares be sold on their first trading day?", 0.88), ("asked_as", "B9", "Other?", 0.70))
    assert askedas.meaning_why("why do ipo shares jump on the first day", ipo) == (None, "form")
    us = rows(("asked_as", "B42", "What is the US 10-year Treasury yield, and why has it moved this week?", 0.87), ("asked_as", "B9", "Other?", 0.70))
    assert askedas.meaning_why("What is the 10-year government bond yield in India?", us)[0] is None


def test_finlit_s_own_name_is_never_another_company_and_the_gate_s_readings_are_the_switch_on_s(monkeypatch):
    from finlit.ask import ladder
    q = "How does ITC's operating margin compare with its peers?"
    lines = ["From FinLit Learn:",
             "- The operating margin in the table is FinLit's trailing-year figure, not the quarter's: 23.3% for ITC and 21.7% for Hindustan "
             "Unilever. (FinLit Learn: Diversified FMCG › Scale and peers › Scale and peers (part 2) · 29 Dec 2026, finlitventures.com/learn/x#peers)"]
    for on in (True, False):
        monkeypatch.setattr(ladder, "branch_rules", lambda on=on: on)
        assert ladder.subject_gate(lines, q)[0] == lines


class _UnitModel:
    def embed(self, text):
        import numpy as np
        return np.ones(4, dtype=np.float32) / 2.0


def _pair_ready(monkeypatch):
    from finlit.ask import meaning
    monkeypatch.setattr(meaning, "available", lambda: True)
    monkeypatch.setattr(meaning, "_load", lambda d: (_UnitModel(), None))
    return meaning


def test_the_pair_score_cancelled_while_queued_releases_the_turn_and_the_next_question_is_scored(monkeypatch):
    import threading
    from finlit.ask import ladder
    meaning = _pair_ready(monkeypatch)
    hold = threading.Event()
    blocker = meaning._executor().submit(hold.wait, 10)                     # the one worker is busy: the pair score only queues

    async def run():
        q = asyncio.ensure_future(ladder._meaning_of_pair("why is crude oil important?", "Why does crude matter?"))
        await asyncio.sleep(0.05)
        assert not meaning._busy.acquire(blocking=False)                    # it holds the turn while queued
        q.cancel()
        with pytest.raises(asyncio.CancelledError):
            await q
        assert meaning._busy.acquire(blocking=False)                        # released at the cancel: its work never runs
        meaning._busy.release()
        hold.set()
        assert abs(await ladder._meaning_of_pair("why is crude oil important?", "Why does crude matter?") - 1.0) < 1e-6   # asked again: scored
    try:
        asyncio.run(run())
    finally:
        hold.set()
        blocker.result(10)


def test_the_pair_score_releases_the_turn_when_the_thread_cannot_start_or_the_work_fails(monkeypatch):
    from finlit.ask import ladder
    meaning = _pair_ready(monkeypatch)

    class Broken:
        def submit(self, *a, **k):
            raise RuntimeError("no thread")
    monkeypatch.setattr(meaning, "_executor", lambda: Broken())
    assert asyncio.run(ladder._meaning_of_pair("a?", "b?")) is None
    assert meaning._busy.acquire(blocking=False)
    meaning._busy.release()
    monkeypatch.undo()
    meaning = _pair_ready(monkeypatch)
    monkeypatch.setattr(meaning, "_load", lambda d: (_ for _ in ()).throw(ValueError("bad model")))
    assert asyncio.run(ladder._meaning_of_pair("a?", "b?")) is None
    assert meaning._busy.acquire(blocking=False)
    meaning._busy.release()


def test_a_company_question_runs_main_s_rules_and_none_of_this_branch_s_whichever_switch_is_on(monkeypatch):
    """The coordinator (29-30 Dec 2026): a company question is answered as #2921 answers it, with ask_explain_company or ask_explain; #2923's
    rules are for general questions only; one gate."""
    from finlit.ask import explainswitch, ladder

    async def enter(flag, company_flag, about):
        async def no(pool):
            return flag
        async def co(pool):
            return company_flag
        async def ab():
            return about
        monkeypatch.setattr(explainswitch, "flag_on", no)
        monkeypatch.setattr(explainswitch, "company_flag_on", co)
        await explainswitch.enter(None, ab)
        await explainswitch.note_company(ab)
        return explainswitch.on(), explainswitch.company_question(), ladder.main_rules(), ladder.branch_rules()
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    assert asyncio.run(enter(False, True, True)) == (True, True, True, False)      # company switch alone: main's rules, not the branch's
    assert asyncio.run(enter(True, False, True)) == (True, True, True, False)      # ask_explain on, a company question: the same
    assert asyncio.run(enter(True, True, True)) == (True, True, True, False)
    assert asyncio.run(enter(True, False, False)) == (True, False, True, True)     # ask_explain on, a general question: everything
    assert asyncio.run(enter(False, True, False)) == (False, False, False, False)  # a general question, company switch alone: off, as today
    assert asyncio.run(enter(False, False, True)) == (False, False, False, False)  # both off: off
    monkeypatch.setenv("ASK_EXPLAIN", "on")                                         # the environment behaves as the flag
    assert asyncio.run(enter(False, False, True))[1:] == (True, True, False)
    assert asyncio.run(enter(False, False, False))[1:] == (False, True, True)
    monkeypatch.delenv("ASK_EXPLAIN")

    async def asked_when(flag, company_flag):                                       # what a question is about: asked once, never with both off
        calls = []
        async def no(pool):
            return flag
        async def co(pool):
            return company_flag
        async def ab():
            calls.append(1)
            return True
        monkeypatch.setattr(explainswitch, "flag_on", no)
        monkeypatch.setattr(explainswitch, "company_flag_on", co)
        await explainswitch.enter(None, ab)
        await explainswitch.note_company(ab)
        return len(calls)
    assert [asyncio.run(asked_when(*s)) for s in ((False, False), (False, True), (True, False), (True, True))] == [0, 1, 1, 1]



def test_a_company_name_that_is_only_the_place_is_no_full_name_of_it(monkeypatch):
    """s218/s289 (30 Dec 2026): "Tamil Nadu" is a loose key of Tamil Nadu Newsprint; in an economy question it stays the state, so the question is
    a general one (#2923's gate), while the company's full name keeps the company."""
    from finlit.ask import ladder
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    names = ["tamil nadu", "tamil nadu newsprint", "tamil nadu newsprint & papers"]
    assert ladder.place_as_place("What is the inflation in Tamil Nadu?", "TNPL", names)
    assert ladder.place_as_place("What is Tamil Nadu's GDP growth?", "TNPL", names)
    assert not ladder.place_as_place("What is Tamil Nadu Newsprint's debt?", "TNPL", names)
    assert not ladder.place_as_place("What is the inflation in Tamil Nadu? And TNPL's?", "TNPL", names)
