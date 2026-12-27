"""The hand-off (the coordinator's ruling, 26 Dec 2026): a question naming one company is owned by the guard and advice rule, then a card that
matched the whole question, then the explainer, ALWAYS; what the ladder gathers never opens the reply. Behind ask_explain: off, nothing
changes. An unfiled registry line never opens a reply unless it is the measure asked. Invented companies only."""
import pytest

from finlit.ask import companies, explainswitch, ladder
from finlit.ask import companyexplain as X
from test_company_default import GW, ROUTES, three  # noqa: F401  (three: the fixture)


# The coordinator (26 Dec 2026): decided by what is ASKED FOR, never by a word that is present. Their money questions and more of their kind:
# a figure, a money measure or how the company is doing is the explainer's whatever else it mentions.
COORD_MONEY = ["What net profit has Freshfield Power filed for Q2?", "How has Freshfield Power done recently?", "How much did Freshfield Power earn lately?",
               "Has Freshfield Power's margin improved recently?", "In case sales fall, can Freshfield Power pay its debt?",
               "Is Freshfield Power's cash management good?", "How well does Freshfield Power's management use shareholders' money?",
               "How much cash is stuck with Freshfield Power's customers?", "Why did Freshfield Power's profit fall after the acquisition?",
               "Did Freshfield Power's new plant raise its debt?", "Is Freshfield Power able to pay dividends from its cash?",
               "What does Freshfield Power's balance sheet say about debt?",
               "What revenue did Freshfield Power disclose this week?", "Did Freshfield Power's board approve a debt raise?",
               "How did Freshfield Power's earnings look today?", "Has Freshfield Power's management cut costs lately?",
               "What did Freshfield Power's results say about its margin?", "Is Freshfield Power's profit in line with its index peers?",
               "In case of a slowdown, how much cash does Freshfield Power have?", "How has the board's capex plan changed Freshfield Power's debt?",
               "What interest cost did Freshfield Power file recently?", "Has Freshfield Power's working capital improved after the merger?",
               "Did Freshfield Power's customers delay payments, raising receivables?"]
# B7's 25 (the people / news / document / date questions): the thing asked is one the explainer has no line for; the tax rate is a money ask
B7_25 = [("what did management say about demand on the last call at Freshfield Power?", False), ("why did Freshfield Power's auditor resign?", False),
         ("who is the CEO of Freshfield Power?", False), ("who are the independent directors of Freshfield Power?", False),
         ("any news on Freshfield Power today?", False), ("what did Freshfield Power announce this week?", False),
         ("has Freshfield Power won any big orders lately?", False), ("what is Freshfield Power's credit rating?", False),
         ("which subsidiaries does Freshfield Power have?", False), ("is Freshfield Power in any court case?", False),
         ("when is Freshfield Power's AGM?", False), ("what is Freshfield Power's guidance for next year?", False),
         ("has Freshfield Power issued a bonus before?", False), ("is Freshfield Power in the Nifty 50?", False),
         ("which mutual funds hold Freshfield Power?", False), ("did Freshfield Power's promoters sell?", False),
         ("how many employees does Freshfield Power have?", False), ("what are Freshfield Power's plants and capacity?", False),
         ("what does Freshfield Power's annual report say about risks?", False), ("who are Freshfield Power's customers?", False),
         ("Freshfield Power ka management kaisa hai?", False), ("summarise Freshfield Power's latest investor presentation", False),
         ("when was Freshfield Power listed?", False), ("what is Freshfield Power's ISIN?", False), ("why is Freshfield Power's tax rate so low?", True)]
# B7's 20 more money questions, each with one of the words that must never decide alone
B7_MONEY_20 = ["Freshfield Power profit today, as filed?", "How has Freshfield Power's revenue moved recently?", "Has Freshfield Power earned more lately?",
               "What sales did Freshfield Power report this week?", "What EPS has Freshfield Power filed?", "Does Freshfield Power's annual EPS say growth?",
               "What profit was disclosed by Freshfield Power?", "In case of losses, is Freshfield Power's equity enough?",
               "Is Freshfield Power's debt above the index average?", "Has Freshfield Power's management grown profit?",
               "Is the board's dividend covered by Freshfield Power's earnings?", "What margin did Freshfield Power post this quarter?",
               "Freshfield Power ka munafa recently kaisa raha?", "Is Freshfield Power's operating profit up this week's filing?",
               "How much debt did Freshfield Power add after the acquisition?", "Is Freshfield Power's cash enough to pay its customers' refunds?",
               "Did Freshfield Power's new plant lift its revenue?", "What does Freshfield Power's cash flow say about its profit?",
               "How has Freshfield Power performed lately?", "What was Freshfield Power's net income in the latest results?"]


# The coordinator (26 Dec 2026, on b7cc2904): 11 of 22 fresh people / news / filing questions were owned by mistake because a question the
# patterns did not know was owned. Turned round: owned only on a positive sign (own_sign). Their 11, then 11 more of the kind, none owned.
COORD_FRESH_LET_GO = ["Has Freshfield Power's rating been downgraded?", "Which agency rates Freshfield Power?", "Who is Freshfield Power's new CFO?",
                      "Did Freshfield Power's CEO quit?", "Has SEBI penalised Freshfield Power?", "When are Freshfield Power's results?",
                      "Who bought Freshfield Power shares recently, insiders?", "What did Freshfield Power file today?",
                      "Who are Freshfield Power's biggest shareholders?", "Freshfield Power ka malik kaun hai", "Freshfield Power ke baare mein koi khabar?",
                      "Is Freshfield Power's chairman stepping down?", "Who audits Freshfield Power?", "Did Freshfield Power get a GST notice?",
                      "Is there a strike at Freshfield Power?", "Has Freshfield Power changed its name?", "Where is Freshfield Power headquartered?",
                      "Is Freshfield Power in the F&O list?", "When did Freshfield Power last hold a board meeting?",
                      "Freshfield Power ka CEO kaun hai", "Did any director buy Freshfield Power shares?", "What did Freshfield Power tell the exchange?"]


@pytest.mark.parametrize("q", COORD_FRESH_LET_GO)
def test_no_positive_sign_no_ownership_the_ladder_answers(three, q):
    assert X.owns(q) is False, (q, X.own_sign(q), X.asked_no_line(q))


@pytest.mark.parametrize("q,owned", [
    ("What dividend did Freshfield Power pay?", False),          # the explainer's first line is not the last dividend with its date: let go
    ("Has Freshfield Power declared a dividend?", False),
    ("Freshfield Power dividend yield", True),                   # one figure: owned
    ("Is Freshfield Power able to pay dividends from its cash?", True),
    ("What does Freshfield Power do?", True), ("How is Freshfield Power doing?", True), ("Freshfield Power ke baare mein batao", True),
    ("Freshfield Power kya karti hai", True), ("Give me an overview of Freshfield Power", True), ("Freshfield Power's gross NPA", True),
    ("Is Freshfield Power's business under pressure?", True), ("How does Freshfield Power make money?", True),
])
def test_the_positive_signs(three, q, owned):
    assert X.owns(q) is owned, (q, X.own_sign(q), X.asked_no_line(q))


@pytest.mark.parametrize("q", COORD_MONEY + B7_MONEY_20)
def test_a_money_question_stays_the_explainers_whatever_else_it_mentions(three, q):
    assert X.owns(q) is True and X.asked_no_line(q) is None, (q, X.asked_no_line(q))


@pytest.mark.parametrize("q,owned", B7_25)
def test_the_25_go_to_the_ladder_when_the_thing_asked_has_no_explainer_line(three, q, owned):
    assert X.owns(q) is owned, (q, X.asked_no_line(q))


def test_the_lists_are_as_long_as_asked():
    assert len(COORD_MONEY) >= 20 and len(B7_25) == 25 and len(B7_MONEY_20) == 20 and len(COORD_FRESH_LET_GO) == 22


@pytest.mark.parametrize("q,owned", [
    ("Is Freshfield Power earning enough these days?", True),
    ("Freshfield Power dividend date", False),                    # a date asked: the ladder's events
    ("Freshfield Power P/E", True),                               # a one-figure ask no card answered: the explainer, not the price card
    ("mujhe Freshfield Power ke baare mein simple bhasha mein samjhao", True),
    ("Freshfield Power share price", False),                      # the price card is right for it
    ("Freshfield Power stock fell today, why?", True),            # a claim about the day's move: the claim check answers it with the session
    ("Freshfield Power share price today", False),
    ("I hold Freshfield Power shares, what now", False),          # the member's own holding
    ("Freshfield Power vs Freshfield Logistics", False),          # the comparison path
    ("What does EBITDA mean? Freshfield Power uses it a lot", False),   # a definition: the ladder's meaning-first
    ("should I buy Freshfield Power", False),                     # advice: answered before
    ("Freshfield Power profit fell today?", True),                # a claim is still checked by the explainer
    ("How is Freshfield Power's credit cost moving?", True),      # a registry measure is not a rating
    ("How big is Freshfield Power's order book?", True),          # nor an order win
    ("How many stores does Freshfield Power have?", True),        # stores, branches: registry measures of their industries, not a count
])
def test_who_owns_a_one_company_question(three, q, owned):
    assert X.owns(q) is owned, q


def test_with_the_switch_off_nothing_is_owned(three):
    explainswitch._request.set(False)
    assert X.owns("Is Freshfield Power earning enough these days?") is False


async def test_the_ladder_hands_the_question_over_before_it_gathers(three, monkeypatch):
    seen = []

    async def facts_spy(*a, **k):
        seen.append("gathered")
        return [], []
    monkeypatch.setattr(ladder, "facts_of", lambda reads, q: (seen.append("gathered") or ([], [])))
    got = await ladder.no_model(GW(ROUTES), "Is Freshfield Power earning enough these days?", named=["FRPOWER"], reads=[], read_more=False)
    assert got["rung"] == "data" and not seen and "Freshfield Power Ltd" in got["text"]
    assert not got["text"].startswith(("Here is what FinLit's own data shows", "**Freshfield"))


async def test_when_the_explainer_declines_the_ladder_answers_as_today(three, monkeypatch):
    # OWN-AI's ask: both orders tested. The explainer leads (above); here it declines, and the ladder gathers and answers as it does today
    async def declines(*a, **k):
        return None
    monkeypatch.setattr(X, "default_card", declines)
    seen = []
    real = ladder.facts_of
    monkeypatch.setattr(ladder, "facts_of", lambda reads, q: (seen.append("gathered"), real(reads, q))[1])
    got = await ladder.no_model(GW(ROUTES), "Is Freshfield Power earning enough these days?", named=["FRPOWER"], reads=[], read_more=False)
    assert seen == ["gathered"] and got["rung"] in ("data", "have") and got["text"]


async def test_switch_off_the_ladder_is_as_before(three, monkeypatch):
    explainswitch._request.set(False)
    calls = []
    monkeypatch.setattr(X, "default_card", lambda *a, **k: calls.append(a))
    await ladder.no_model(GW(ROUTES), "Is Freshfield Power earning enough these days?", named=["FRPOWER"], reads=[], read_more=False)
    assert calls == []


def test_an_unfiled_registry_line_opens_only_for_the_measure_asked():
    both = ("FinLit's KPI registry holds no filed Area sold for Nivas Realty Ltd yet. [FinLit KPI registry] FinLit's KPI registry holds no filed "
            "Pre-sales (bookings) for Nivas Realty Ltd: the results filing for Q2 FY27 prints it, and FinLit has not read the line from it yet "
            "[Results filing, filed 24 Oct 2026].\n\n- more")
    got = X._unfiled_never_opens("how much did Nivas Realty sell in new bookings this quarter?", {"text": both})["text"]
    assert got.startswith("FinLit's KPI registry holds no filed Pre-sales (bookings)") and "Area sold" not in got
    other = "FinLit's KPI registry holds no filed Material cost, % of revenue for Vega Motors Ltd yet. [FinLit KPI registry]\n\nIn the Sep 2026 quarter..."
    assert X._unfiled_never_opens("is now a good time to buy Vega Motors", {"text": other})["text"].startswith("In the Sep 2026 quarter")
    header = ("FinLit's KPI registry holds no filed Credit cost for Sahyadri Bank Ltd yet. [FinLit KPI registry]\n\n1. What it means\n- a\n\n2. Context\n"
              "- In the Sep 2026 quarter, Sahyadri Bank Ltd's net profit was ₹640 Cr. [cite]")
    assert not X._definition_shares("EBITDA margin", "Has Freshfield Power's working capital improved after the merger?")   # not "Worked out"
    cheap = "FinLit's KPI registry holds no filed CASA ratio for Sindhu Bank Ltd: the filing prints it [Results filing, filed 24 Oct 2026].\n- x"
    assert X._unfiled_never_opens("Is Sindhu Bank getting cheap deposits?", {"text": cheap}, measure_led=True)["text"] == cheap
    got = X._unfiled_never_opens("how does Sahyadri Bank stack up", {"text": header})["text"]
    assert got.startswith("In the Sep 2026 quarter, Sahyadri Bank Ltd's net profit was ₹640 Cr. [cite]\n\n1. What it means"), got
    only = "FinLit's KPI registry holds no filed Credit cost for Sahyadri Bank Ltd yet. [FinLit KPI registry]"
    assert X._unfiled_never_opens("how does Sahyadri Bank stack up", {"text": only}) is None
    assert X._unfiled_never_opens("x", {"text": "Plain lead.\n- y"}) == {"text": "Plain lead.\n- y"}
    meant = "FinLit's KPI registry holds no filed net interest margin for Sahyog Bank Ltd; its results filing prints it.\n- z"
    assert X._unfiled_never_opens("How has Sahyog Bank's profitability moved?", {"text": meant}, measure_led=True)["text"] == meant
    assert X._unfiled_never_opens("How has Sahyog Bank's profitability moved?", {"text": meant}) is None   # a bare point would open it
    weak = "FinLit's KPI registry holds no filed Material cost, % of revenue for Vega Motors Ltd yet. [FinLit KPI registry]\n\n- facts"
    assert X._unfiled_never_opens("VEGAMOT: the latest quarterly results, valuation and what to watch next", {"text": weak}, measure_led=True) is None


async def test_a_one_figure_ask_no_card_answered_is_owned_and_finds_its_company(three):
    card = await X.default_card(GW(ROUTES), "Freshfield Power P/E", "FRPOWER", own=True)
    assert card is not None and not card["text"].startswith("**")
    assert await X.default_card(GW(ROUTES), "Freshfield Power P/E", "FRPOWER") is None      # the old default is unchanged


def test_a_no_line_question_is_named_in_finlits_words_and_never_opened_by_the_lead_in_or_the_bare_card():
    from finlit.ask import ladder
    said = X.no_line_said("who is the CEO of Dhruv Engineering?", "Dhruv Engineering Ltd")
    assert said.startswith("This answer doesn't include who runs it") and "CEO" not in said and '"' not in said
    assert X.no_line_said("How is Dhruv Engineering doing?", "Dhruv Engineering Ltd") is None
    assert "the text of its reports" in X.no_line_said("what does Dhruv Engineering's annual report say about risks?", "Dhruv Engineering Ltd")
    assert X.no_line_said("Dhruv Engineering profit fell today?", "Dhruv Engineering Ltd") is None          # a claim is checked instead
    card = "**Dhruv Engineering Ltd** (DHRUVENG), Capital Goods\n- Price: ₹300 (-0.60% on the day)\n- 52-week range: ₹240 to ₹360"
    intro = ladder.DATA_INTRO_NO_MODEL
    got = X.face("how many employees does Dhruv Engineering have?", "DHRUVENG", card, intro)
    assert got.startswith("This answer doesn't include counts of its employees or plants for Dhruv Engineering Ltd") and got.endswith(card)
    led = X.face("did Dhruv Engineering's promoters sell?", "DHRUVENG", intro + "\n\n" + card, intro)
    assert not led.startswith(intro) and led.startswith("This answer doesn't include what its promoters and insiders traded")
    found = intro + "\n\n" + card + "\n- 18 Nov 2026: Rakesh Mehta (Promoter) sold 2,50,000 shares [Form C, filed 20 Nov 2026]"
    got = X.face("did Dhruv Engineering's promoters sell?", "DHRUVENG", found, intro)
    assert got.startswith("**Dhruv") and "doesn't include" not in got          # evidence found: the lead-in only goes
    assert X.face("How is Dhruv Engineering doing?", "DHRUVENG", intro + "\n\n" + card, intro) == intro + "\n\n" + card


def test_the_new_patterns_stay_linear_on_long_runs_of_tabs_and_brackets():
    # CodeQL (26 Dec 2026, #2714 based on main): no \s* before an anchored word or a bracket; no "(" inside a bracket's class
    import time
    t0 = time.monotonic()
    X.claim_of("x" + "\t" * 30000 + "rose")
    X._definition_shares("(" * 20000, "q")
    X._unfiled_never_opens("q", {"text": "FinLit's KPI registry holds no filed " + "(" * 20000 + " for X"})
    X.asked_no_line("who is " + "\t" * 20000 + "the ceo")
    assert time.monotonic() - t0 < 1.0


# The coordinator (26 Dec 2026, on 966a38ca): four misses, with near-misses beside them
@pytest.mark.parametrize("q,owned", [
    ("What is the outlook for Freshfield Power's margins?", True),        # margins asked: the held margin opens, then no outlook is read
    ("Freshfield Power ne is saal kitna kamaya", True),                   # kamaya: profit
    ("Freshfield Power pe karza kitna hai", True),                        # karza: debt
    ("Compare Freshfield Power's profit this quarter and last", True),    # the company's own periods
    ("Freshfield Power ne kitna dividend diya", False),                   # a dividend paid: the held rung
    ("Freshfield Power ne kitne log rakhe", False),                       # people hired: no money sign
    ("Compare Freshfield Power with its peers", False),                   # the comparison path
    ("What is Freshfield Power's guidance?", False),                      # guidance alone: what management said
    ("What is EBITDA?", False), ("What is meant by CASA?", False),        # definitions stay the ladder's meaning-first
])
def test_the_four_misses_and_their_near_misses(three, q, owned):
    assert X.owns(q) is owned, (q, X.own_sign(q), X.asked_no_line(q))


async def test_the_outlook_for_a_measure_opens_with_the_held_measure_then_says_no_outlook_was_read(three):
    card = await X.default_card(GW(ROUTES), "What is the outlook for Freshfield Power's margins?", "FRPOWER", own=True)
    first = card["text"].split("\n")[0]
    assert first.startswith("Freshfield Power Ltd's") and "operating margin was 24.4%" in first, first
    assert X.no_outlook() in first and "doesn't hold" not in first


def test_a_question_owners_held_kind_names_is_never_the_explainers(three, monkeypatch):
    # one table both sides import (OWN-AI's finlit/ask/owners.py, #2722): when it names a held kind, the held rung answers
    import sys
    import types
    fake = types.ModuleType("finlit.ask.owners")
    fake.held_kind = lambda q: "people" if "CFO" in q else None
    monkeypatch.setitem(sys.modules, "finlit.ask.owners", fake)
    assert X.owns("Has Freshfield Power's CFO cut costs to lift profit?") is False
    assert X.owns("Has Freshfield Power cut costs to lift profit?") is True


# The coordinator's leftovers (27 Dec 2026, on 79822dc4), each with a near miss
@pytest.mark.parametrize("q,owned", [
    ("What did the analysts ask Freshfield Power's management?", False),       # the call: what its management was asked and said
    ("What would an analyst check first at Freshfield Power?", True),          # a reader's first checks
    ("What is the record date for Freshfield Power's dividend?", False),       # a date: the held rung
    ("What dividend yield does Freshfield Power give?", True),                 # one figure
    ("What dividend payout ratio does Freshfield Power keep?", True),
    ("Compare Freshfield Power's margins before and after 2024", True),        # the company's own periods
    ("Compare Freshfield Power's profit between 2023 and 2025", True),
    ("Compare Freshfield Power's margins with its peers", False),              # the comparison path
])
def test_the_leftovers_and_their_near_misses(three, q, owned):
    assert X.owns(q) is owned, (q, X.own_sign(q), X.asked_no_line(q))


async def test_a_question_naming_no_company_never_reaches_the_explainer_end_to_end(three, monkeypatch):
    # owns() alone would own "How do I calculate a company's margin?" (a money word, no company); the ladder's one-company count keeps it out
    q = "How do I calculate a company's margin?"
    assert X.owns(q) is True
    calls = []

    async def spy(*a, **k):
        calls.append(a)
        return None
    monkeypatch.setattr(X, "default_card", spy)
    got = await ladder.no_model(GW(ROUTES), q, named=[], reads=[], read_more=False)
    assert calls == [] and got["text"]
