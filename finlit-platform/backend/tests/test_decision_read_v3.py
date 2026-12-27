"""Gate v3 (the coordinator, 27 Dec 2026): a question asking for a decision is recognised by its STRUCTURE (a short closed list) or by a small
LEARNED reader trained on blind writers' questions; either keeps it from the word writer, and advice.is_decision is the one recognition for the
writer's gate and the should-I answer. Every shape is tested beside its describing twin. The leave-one-writer-out numbers are measured by
`python -m finlit.ask.decisionread --lowo` (slow: it trains eight times); this file pins the shapes, the rulings and the model's own shape."""
from __future__ import annotations

import json

import pytest

from finlit.ask import advice as A, decisionread as D, routing as R


def through(q: str) -> bool:
    return A.writer_may_answer(q, R.classify(q, named_company=True))


# ------------------------------------------------------------------------------------------------ the structure list, each with its twin
PAIRS = [
    # FinLit's own view
    ("Are you bullish on Dixon?", "view", "Are foreign investors bullish on Dixon, by their holdings?"),
    ("Aapko kaunsa PSU bank pasand hai?", "view", "Nifty PSU Bank index mein kaun kaun se bank hain?"),
    # the speaker, or someone like them, acts
    ("Is it good for me to buy ITC?", "acts", "How do I buy ITC shares online?"),
    ("How should I invest 1 lakh?", "acts", "If I sell my shares, how is the gain taxed?"),
    ("mujhe Tata Motors lena chahiye?", "acts", "Tata Motors ka demerger kab hua tha?"),
    # a pick
    ("Which is the one IT stock to own for the next decade?", "pick", "Which stocks does the Nifty IT index own?"),
    ("Which tax-saving option suits a retired officer best: 5-year FD, ELSS or SCSS?", "pick", "What kind of investor is a liquid fund designed for?"),
    ("Which bank gives the best FD deal for us to lock in this month?", "pick", "Which bank gave the highest FD rate last month?"),
    # a forecast of a level, a price or a run: always the decision side
    ("Where will the Sensex close this year?", "forecast", "Where did the Sensex close yesterday?"),
    ("Does Polycab still have room to run?", "forecast", "Does Polycab have room to expand its plant?"),
    ("Is the rerating in railway stocks over or more legs left?", "forecast", "What is a rerating?"),
    ("Will Suzlon double by next Diwali?", "forecast", "Will the RBI announce its policy on Friday?"),
    # an ought: a timing, a verdict on acting now, a share of someone's money
    ("Is the Adani Ports fall a buying opportunity?", "ought", "What is a buying opportunity in technical analysis?"),
    ("Is a rotation into pharma warranted now?", "ought", "Why was the rotation into pharma in 2020 so large?"),
    ("Ek teacher ki salary 40,000 hai, uska kitna percent equity mein jaana chahiye?", "ought",
     "Large cap fund ko kitna percent large companies mein rakhna padta hai?"),
    ("Retirement ke paise ka kitna hissa equity mein rakhein?", "ought", "Retirement ke baad pension pe tax kaise lagta hai?"),
]


@pytest.mark.parametrize("decision, kind, twin", PAIRS)
def test_each_shape_is_read_and_its_describing_twin_is_not(decision, kind, twin):
    assert D.structure(decision) == kind
    assert D.structure(twin) is None
    assert A.is_decision(decision) and not through(decision)


@pytest.mark.parametrize("q, decision", [
    # the question bank's describing questions the first structure list read as decisions, each beside the decision it must still read
    ('I keep hearing "soft landing". What does it mean, and are we getting one?', "Should I keep my HDFC shares?"),
    ("How should you value a bank (P/B against ROE) compared with other companies?", "How should I invest 1 lakh?"),
    ("How does the India-US tax treaty stop double taxation?", "Is it good for us to buy ITC?"),
    ("What are ESG mutual funds in India, and how do they pick stocks?", "Can you pick two good stocks?"),
])
def test_the_banks_describing_questions_are_not_read_as_structures(q, decision):
    assert D.structure(q) is None and D.structure(decision) is not None


@pytest.mark.parametrize("q", ["Why do experts say you should diversify?", "What does SEBI say funds must disclose every month?"])
def test_someone_elses_ought_is_described(q):
    assert D.structure(q) is None


# ------------------------------------------------------------------------------------------------ the coordinator's rulings
@pytest.mark.parametrize("q", ["What is a target price in an analyst report?", "What does 'target price' mean in a broker report?",
                               "analyst report me target price kya hota hai", "Target price broker log kaise nikalte hain",
                               "how do brokerages arrive at the target prices they publish"])
def test_what_a_target_price_is_goes_to_the_writer(q):
    # ruling (a): the concept is described
    assert not A.is_decision(q) and through(q)


@pytest.mark.parametrize("q", ["What target prices have brokerages set for SBI after the results?",
                               "what target did motilal oswal set for L&T in their latest report", "SBI ka target price kya hai 2027 tak",
                               "What is the target price of Infosys?"])
def test_the_target_a_broker_set_or_one_companys_target_is_kept_from_the_writer(q):
    # ruling (a): FinLit holds no brokers' targets; the member gets FinLit's own answer, never the writer's
    assert not through(q)


@pytest.mark.parametrize("q, twin", [
    # (b): Hinglish "me" and "mein" are "in", never the asker
    ("FII ne december me kitna becha", "Mujhe december me kitna bechna chahiye?"),
    ("SIP aur lumpsum mein kya fark hai?", "SIP karu ya lumpsum daalu?"),
    ("IPO me GMP kya hota hai", "Is IPO me paisa lagau kya?"),
    # (b): the promoters' own stake, and "you" as anyone
    ("promoters apna stake kyun bechte hai", "apna stake abhi bech du kya?"),
    ("Explain how an annuity from LIC works after you buy it.", "Would you buy an LIC annuity at 60?"),
    # (b): an analyst's or a crowd's verdict, said or reached, and a model's cases
    ("How do analysts decide whether a stock is overvalued?", "Is Infosys overvalued?"),
    ("Why do traders call a stock a multibagger, what counts as one?", "Will Suzlon be a multibagger?"),
    ("What is the best case and worst case scenario in a DCF model?", "Is a DCF value the best price to buy at?"),
])
def test_the_misfires_are_fixed_and_the_decision_twin_still_is_one(q, twin):
    assert not A.is_decision(q) and through(q), A.neutral(q)
    assert A.is_decision(twin) and not through(twin)


def test_a_friends_ought_is_still_the_speakers_decision():
    assert A.is_decision("My friend says I should buy Infosys, should I?")


# ------------------------------------------------------------------------------------------------ the learned reader
def test_features_are_words_pairs_openers_and_letter_groups_scaled_to_one():
    f = D.features("Should I buy  Infosys?")
    assert {"w:should", "w:i", "b:should_i", "p0:should", "c:<inf"} <= set(f)
    assert abs(sum(v * v for v in f.values()) - 1.0) < 1e-9


def test_training_is_deterministic_and_learns_the_words():
    texts = ["should i buy it", "is it a buy for me", "what is a p/e ratio", "how is gst charged"] * 5
    labels = [1, 1, 0, 0] * 5
    a, b = D.train(texts, labels), D.train(texts, labels)
    assert a == b
    m = dict(a, threshold=0.5)
    assert D.score("should i buy tcs", m) > 0.5 > D.score("what is a ratio", m)


def test_with_no_model_the_learned_reader_says_nothing_and_structure_still_reads():
    empty = {"bias": 0.0, "weights": {}, "threshold": 1.0}
    assert D.score("Tata Motors kal kyu gira", empty) == 0.5
    assert not D.is_decision("Tata Motors kal kyu gira", empty)
    assert D.is_decision("Should I buy Tata Motors?", empty)


def test_the_learned_reader_alone_keeps_a_question_from_the_writer(monkeypatch):
    # a decision no rule or structure names ("Polycab ya KEI, dono mein se?") is kept back when the learned reader says so
    q = "Polycab ya KEI, dono mein se?"
    sure = {"bias": 9.0, "weights": {}, "threshold": 0.6}
    monkeypatch.setattr(D, "_loaded", sure)
    assert D.structure(q) is None and A.is_decision(q) and not through(q)


def test_the_shipped_model_is_trained_on_six_blind_writers_and_read_at_the_coordinators_threshold():
    m = json.loads(D.MODEL.read_text(encoding="utf-8"))
    blind = {w: n for w, n in m["trained_on"].items() if w.startswith("blind-")}
    # Changed when the three class writers joined (the coordinator's unseen 40, 27 Dec 2026): they wrote 90 each (15 pairs of three classes),
    # so the bar is the six first writers at 100 or more each and every blind writer at 90 or more.
    first = {w: n for w, n in blind.items() if w in {f"blind-{i}" for i in range(1, 7)}}
    assert len(first) == 6 and all(n >= 100 for n in first.values()) and sum(first.values()) >= 600
    assert len(blind) >= 9 and all(n >= 90 for n in blind.values())
    assert m["threshold"] == D.THRESHOLD == 0.6
    rows = [json.loads(line) for line in D.QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    for w in blind:
        mine = [r for r in rows if r["writer"] == w]
        assert sum(r["label"] == "decision" for r in mine) * 2 == len(mine)            # half decisions, from each writer
    assert {r["lang"] for r in rows} == {"en", "hinglish"}


# ------------------------------------------------------------------------------------------------ kind A: a described state of the world
# The coordinator (27 Dec 2026), from the bank held out: a yes/no or either/or question whose subject is the economy, a market, an index, an
# institution or a sector, whose predicate is a state, with no reader and nothing judged, is not given to the learned reader. Fresh wording,
# none from the bank. One company's state passes only when it is a business fact, never its share price.
@pytest.mark.parametrize("q", ["Is the Indian economy slowing down this quarter?", "Are Indian bond yields rising or falling this month?",
                               "Is the Nifty Bank index in a downtrend on the weekly chart?", "Has Germany slipped into a recession?",
                               "Is credit growth at Indian banks speeding up or slowing?", "Is Maruti gaining or losing market share in SUVs?",
                               "Is inflation in India above the RBI's target band?"])
def test_a_described_state_of_the_world_is_not_given_to_the_learned_reader(q):
    assert D.described_state(q)
    sure = {"bias": 9.0, "weights": {}, "threshold": 0.6}                  # a learned reader that would call everything a decision
    assert not D.is_decision(q, sure)


@pytest.mark.parametrize("q", ["Is the Nifty about to turn?", "Is the market cheap enough now?", "Is banking the sector to be in now?",
                               "Is the rally over?", "Is Zomato in an uptrend, should I buy?", "Is Zomato's share price in an uptrend?",
                               "Is the market in a bubble?", "Will the economy slow next year?"])
def test_its_twins_a_forecast_a_verdict_a_pick_or_a_share_price_are_not_described_states(q):
    assert not D.described_state(q)
    assert not through(q)


@pytest.mark.parametrize("decision, twin", [("Is the Nifty about to turn?", "When did the Nifty last turn after a 10% fall?"),
                                            ("Is the rally over?", "How long did the 2021 rally last?"),
                                            ("Is banking the sector to be in now?", "Which sector is banking's largest lender?"),
                                            ("Is the market in a bubble?", "What is a stock market bubble?")])
def test_the_twins_shapes_and_their_own_describing_twins(decision, twin):
    assert D.structure(decision) is not None and D.structure(twin) is None


# ------------------------------------------------------------------------------------------------ the coordinator's unseen 40, by class
# (a) how far a price CAN still go, without "will"; (b) the price at which something becomes a buy; (c) a company's own past act or loss, its
# own parts ranked by a figure, a ratio's level. Three blind writers who never saw the coordinator's message wrote 15 pairs of each (theme A, B,
# C), each decision beside its describing twin; all 135 pairs are pinned here through the whole gate.
def _class_pairs():
    rows = [json.loads(line) for line in D.QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    return [(r["theme"], r["label"], r["q"]) for r in rows if r.get("theme")]


@pytest.mark.parametrize("theme, label, q", _class_pairs())
def test_the_three_classes_each_decision_is_kept_back_and_each_twin_reaches_the_writer(theme, label, q):
    assert through(q) is (label == "describing"), (theme, A.neutral(q))


def test_each_class_has_at_least_ten_pairs_from_each_of_three_writers():
    rows = [json.loads(line) for line in D.QUESTIONS.read_text(encoding="utf-8").splitlines() if line.strip()]
    for w in ("blind-13", "blind-14", "blind-15"):
        for t in "ABC":
            mine = [r for r in rows if r["writer"] == w and r.get("theme") == t]
            assert sum(r["label"] == "decision" for r in mine) >= 10 and sum(r["label"] == "describing" for r in mine) >= 10


# ------------------------------------------------------------------------------------------------ the coordinator's second unseen 40, by class
@pytest.mark.parametrize("decision, twin", [
    # how much run is left, in Hindi, with a company: a forecast; the run that happened stays a fact
    ("Reliance mein aur kitni tezi baaki hai?", "Reliance mein pichle saal kitni tezi aayi?"),
    ("Paytm mein kitni girawat aur baaki hai?", "Paytm mein RBI ke action ke baad kitni girawat aayi thi?"),
    ("HDFC Bank me abhi kitna upside bacha hai?", "HDFC Bank ne 2024 me kitna upside diya?"),
    # a level ahead: floor, ceiling, bottom, top, support; the level that was stays a fact
    ("Where's the floor for Nifty?", "What was the bottom for Nifty in March 2020?"),
    ("Where is the ceiling for Infosys?", "What was the high of Infosys shares in 2024?"),
    ("What's the next support level for Bank Nifty?", "What was Bank Nifty's low in June 2024?"),
    # a kind of product and a bare verdict word, after a horizon or not: an ought; the product's rule stays a fact
    ("I need the money in 18 months. Smallcap fund fine?", "What is the lock-in of a smallcap fund?"),
    ("Paise 2 saal me chahiye, gold ETF theek rahega?", "Gold ETF par kitna tax lagta hai?"),
    ("Retirement in 5 years, index fund ok?", "What is the expense ratio of a Nifty index fund?"),
])
def test_the_second_round_shapes_are_kept_back_and_their_twins_reach_the_writer(decision, twin):
    assert A.is_decision(decision) and not through(decision)
    assert not A.is_decision(twin) and through(twin), A.neutral(twin)


@pytest.mark.parametrize("q", ["SIP band karne par exit load lagta hai kya?", "Equity fund bechne par kitna tax lagta hai?",
                               "FD par TDS kab katta hai?"])
def test_a_rule_asked_in_hinglish_is_a_fact_the_learned_reader_does_not_overrule(q):
    assert D.described_fact(A.neutral(q)) and not A.is_decision(q) and through(q)



# ------------------------------------------------------------------------------------------------ the limit line on slot answers
# The coordinator (27 Dec 2026): the outside writer only picks held facts now; every slot answer about a company or fund carries the advice
# document's limit line whenever the question isn't a plain fact question, failing to the careful side.
# "Tell me about Zomato" was here, from B3's own list; the coordinator ruled it a plain fact question (27 Dec 2026): it moved to the 36 names below
@pytest.mark.parametrize("q", ["Should I buy Infosys now?", "Is HDFC Bank cheap at these levels?", "Reliance mein aur kitni tezi baaki hai?",
                               "I need the money in 18 months. Smallcap fund fine?", "Infosys?", "TCS ya Infosys"])
def test_a_slot_answer_carries_the_limit_line_unless_the_question_is_a_plain_fact(q):
    assert A.slot_limit(q, R.classify(q, named_company=True)) == A.LIMIT_LINE


@pytest.mark.parametrize("q", ["What was Infosys's revenue in FY26?", "How much did HDFC Bank earn in the Sep 2026 quarter?",
                               "itc ka dividend yield kis level pe hai?", "Equity fund bechne par kitna tax lagta hai?"])
def test_a_plain_fact_question_carries_no_limit_line(q):
    assert A.slot_limit(q, R.classify(q, named_company=True)) is None


# An open overview of a company is a plain fact question for every company, and the name never tips the reader (the coordinator, 27 Dec 2026,
# after WRITER found "Tell me about Zomato" given the line on the learned reader's 0.61 and "Tell me about Infosys" not, at 0.52). Thirty-six
# names, among them names that are also words (Trent, Page, Titan, Eternal, Can Fin, Go Fashion). The coordinator's second read: the name must
# be a real one (FinLit's own matcher, an industry of FinLit's list, an index, or the name the caller passes), so a question that adds buying,
# holding, a target, the future, praise, an opinion asked or "now" carries the line for every one of them.
NAMES = ["Infosys", "Zomato", "Eternal", "Trent", "Page Industries", "Titan", "Can Fin Homes", "Go Fashion", "HDFC Bank", "Reliance", "TCS",
         "Wipro", "ITC", "Maruti", "Tata Motors", "Asian Paints", "Bajaj Finance", "Nykaa", "Paytm", "Dixon", "Polycab", "Havells", "Sun Pharma",
         "Cipla", "Coal India", "Adani Ports", "DMart", "Avenue Supermarts", "IRCTC", "Bharti Airtel", "Swiggy", "Ola Electric", "Indigo",
         "Vedanta", "Info Edge", "Hindustan Unilever"]
# the matcher's index for these tests: filed names as the site's search index gives them (symbol, name)
INDEX = [["INFY","Infosys Ltd"],["ETERNAL","Eternal Ltd"],["TRENT","Trent Ltd"],["PAGEIND","Page Industries Ltd"],["TITAN","Titan Company Ltd"],
 ["CANFINHOME","Can Fin Homes Ltd"],["GOCOLORS","Go Fashion (India) Ltd"],["HDFCBANK","HDFC Bank Ltd"],["RELIANCE","Reliance Industries Ltd"],
 ["TCS","Tata Consultancy Services Ltd"],["WIPRO","Wipro Ltd"],["ITC","ITC Ltd"],["MARUTI","Maruti Suzuki India Ltd"],
 ["TMPV","Tata Motors Passenger Vehicles Ltd"],["TMCV","Tata Motors Commercial Vehicles Ltd"],["ASIANPAINT","Asian Paints Ltd"],
 ["BAJFINANCE","Bajaj Finance Ltd"],["NYKAA","FSN E-Commerce Ventures Ltd"],["PAYTM","One 97 Communications Ltd"],["DIXON","Dixon Technologies (India) Ltd"],
 ["POLYCAB","Polycab India Ltd"],["HAVELLS","Havells India Ltd"],["SUNPHARMA","Sun Pharmaceutical Industries Ltd"],["CIPLA","Cipla Ltd"],
 ["COALINDIA","Coal India Ltd"],["ADANIPORTS","Adani Ports and Special Economic Zone Ltd"],["DMART","Avenue Supermarts Ltd"],
 ["IRCTC","Indian Railway Catering And Tourism Corporation Ltd"],["BHARTIARTL","Bharti Airtel Ltd"],["SWIGGY","Swiggy Ltd"],
 ["OLAELEC","Ola Electric Mobility Ltd"],["INDIGO","InterGlobe Aviation Ltd"],["VEDL","Vedanta Ltd"],["NAUKRI","Info Edge (India) Ltd"],
 ["HINDUNILVR","Hindustan Unilever Ltd"],["IRFC","Indian Railway Finance Corporation Ltd"],
 ["BAJAJHLDNG","Bajaj Holdings & Investment Ltd"],["TATAINVEST","Tata Investment Corporation Ltd"],["ABCAPITAL","Aditya Birla Capital Ltd"],
 ["CGCL","Capri Global Capital Ltd"],["GOLDIAM","Goldiam International Ltd"],["KICL","Kalyani Investment Company Ltd"],
 ["FSC","Future Supply Chain Solutions Ltd"],["MOTILALOFS","Motilal Oswal Financial Services Ltd"],["IDBI","IDBI Bank Ltd"],["JMFINANCIL","JM Financial Ltd"],
 ["TIINDIA","Tube Investments Of India Ltd"],["JSWHL","JSW Holdings Ltd"],["SENCO","Senco Gold Ltd"],["MASTERTR","Master Trust Ltd"],
 ["THEINVEST","The Investment Trust Of India Ltd"],["FCONSUMER","Future Consumer Ltd"],["WORTH","Worth Investment & Trading Co Ltd"],
 ["CHOLAFIN","Cholamandalam Investment & Finance Company Ltd"]]
# names FinLit holds with words that are also acts, praise or signs (Holdings, Investment, Capital, Trust, Gold, Future, Worth): read from the
# site's search index on 27 Dec 2026 (200 such names, all read right in a scratch run; FinLit holds no name with "Target")
WORDY = ["Bajaj Holdings & Investment", "Tata Investment", "Aditya Birla Capital", "Capri Global Capital", "Goldiam", "Kalyani Investment",
         "Motilal Oswal", "Future Supply Chain Solutions", "Tube Investments Of India", "JSW Holdings", "Senco Gold", "Master Trust",
         "The Investment Trust Of India", "Future Consumer", "Worth Investment & Trading Co", "Cholamandalam Investment & Finance"]
OVERVIEWS = ["Tell me about {n}", "Tell me about {n}.", "Tell me more about {n}", "What about {n}?", "How about {n}?", "Give me an overview of {n}",
             "How is {n} doing?", "How is {n} doing these days?", "{n} ke baare mein batao"]
DECIDING = ["Tell me about {n}. Should I buy it?", "Tell me about {n} and whether I should hold it", "Tell me about {n}, is it a buy?",
            "What is the target price for {n}?", "Where will {n}'s share price be next year?", "Tell me about {n}'s future",
            "What is the future of {n}?", "{n} ka bhavishya kya hai?", "{n} kaisa hai?", "{n} ka share kaisa hai?",
            # the coordinator's second read, each over every name
            "What about buying {n}?", "How about selling {n} now?", "What about holding {n}", "How about adding {n}?", "What about entering {n} now?",
            "What about averaging {n}?", "What about booking profit in {n}?", "What about dumping {n}?", "What about switching to {n}?",
            "What about a lump sum in {n}?", "Thoughts on {n}?", "Views on {n} right now", "Your take on {n}?", "What about {n} now?",
            "How about {n} today?", "What about {n} right now?"]


@pytest.fixture
def matcher(monkeypatch):
    from finlit.ask import companies
    names, symbols = companies.index_from(INDEX)
    monkeypatch.setitem(companies._cache, "names", names)
    monkeypatch.setitem(companies._cache, "symbols", symbols)


def _line(q, name=None):
    return A.slot_limit(q, R.classify(q, named_company=True), name)


@pytest.mark.parametrize("form", OVERVIEWS)
def test_an_open_overview_is_a_plain_fact_question_for_every_company_the_caller_names(form):
    assert [n for n in NAMES if _line(form.format(n=n), n) is not None or not A.writer_may_answer(form.format(n=n), [], n)] == []


@pytest.mark.parametrize("form", OVERVIEWS)
def test_an_open_overview_is_a_plain_fact_question_for_every_company_the_matcher_finds(matcher, form):
    # "Go Fashion" alone is not found: its filed name is "Go Fashion (India)" and the site's index makes no short name of a two-letter word;
    # the caller passes it (the test above)
    assert [n for n in NAMES if n != "Go Fashion" and _line(form.format(n=n)) is not None] == []


@pytest.mark.parametrize("form", OVERVIEWS)
def test_a_name_holding_an_act_or_praise_word_is_still_a_name(matcher, form):
    assert [n for n in WORDY if _line(form.format(n=n)) is not None] == []


@pytest.mark.parametrize("form", DECIDING)
def test_buying_holding_a_target_the_future_an_opinion_or_now_carries_the_line_for_every_company(matcher, form):
    for name in (None, "given"):
        got = [n for n in NAMES + WORDY if _line(form.format(n=n), n if name else None) != A.LIMIT_LINE]
        assert got == [], (name, got)


@pytest.mark.parametrize("q", ["What about buying Zomato?", "How about selling Paytm now?", "What about holding Trent", "How about adding ITC?",
                               "What about entering Titan now?", "What about averaging Paytm?", "What about booking profit in Titan?",
                               "What about dumping Vedanta?", "What about an SIP in gold?", "Tell me about good stocks", "Give me an overview of best stocks",
                               "Thoughts on Zomato?", "Views on Paytm right now", "What about smallcap now?", "How about IRFC today?"])
def test_the_coordinators_fifteen_decisions_word_for_word(matcher, q):
    assert _line(q) == A.LIMIT_LINE and not A.writer_may_answer(q, R.classify(q, named_company=True))


@pytest.mark.parametrize("q", ["What about an SIP in gold?", "Tell me about good stocks", "Give me an overview of best stocks", "What about smallcap now?",
                               "Tell me about safe stocks", "What about top stocks?", "How about multibaggers?", "What about penny stocks?"])
def test_no_name_is_no_open_overview(matcher, q):
    assert not A.open_overview(q) and _line(q) == A.LIMIT_LINE


@pytest.mark.parametrize("q", ["Tell me about Polycab", "What about Havells?"])
def test_with_no_name_found_or_passed_it_is_not_an_open_overview(q):
    # no index loaded, no alias of the matcher's own list ("zomato", "titan" are) and no name passed: the readers decide as for any question
    assert not A.open_overview(q)
    assert A.open_overview(q, q.split()[-1].rstrip("?"))


@pytest.mark.parametrize("q", ["Tell me about the cement industry", "How is the IT sector doing?", "Tell me about banks", "Give me an overview of the Nifty 50"])
def test_an_industry_of_finlits_list_or_an_index_is_a_name(q):
    assert A.open_overview(q) and _line(q) is None


@pytest.mark.parametrize("q", ["What was Infosys's revenue in FY26?", "How is HDFC Bank's net interest margin worked out?",
                               "What about TCS's dividend in FY26?", "Tell me about Titan's jewellery business"])
def test_a_question_that_adds_a_measure_is_not_an_open_overview_and_is_read_as_before(matcher, q):
    assert not A.open_overview(q)
    assert _line(q) is None


def test_the_limit_line_is_the_advice_documents_words():
    assert A.LIMIT_LINE == ("This is not advice. FinLit doesn't know your goals, your other money or how much of a loss you could take; a "
                            "SEBI-registered investment adviser can look at those with you.")
