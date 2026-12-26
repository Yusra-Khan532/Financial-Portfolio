"""The hand-off (the coordinator's ruling, 26 Dec 2026): a question naming one company is owned by the guard and advice rule, then a card that
matched the whole question, then the explainer, ALWAYS; what the ladder gathers never opens the reply. Behind ask_explain: off, nothing
changes. An unfiled registry line never opens a reply unless it is the measure asked. Invented companies only."""
import pytest

from finlit.ask import companies, explainswitch, ladder
from finlit.ask import companyexplain as X
from test_company_default import GW, ROUTES, three  # noqa: F401  (three: the fixture)


@pytest.mark.parametrize("q,owned", [
    ("Is Freshfield Power earning enough these days?", True),
    ("Freshfield Power dividend date", False),                    # the ladder's events read answers a date (the coordinator's 25)
    ("Freshfield Power P/E", True),                               # a one-figure ask no card answered: the explainer, not the price card
    ("who is the CEO of Freshfield Power?", False),               # people, news, documents, ratings, legal, holders, dates: the ladder's evidence
    ("any news on Freshfield Power today?", False),
    ("what did management say about demand on the last call at Freshfield Power?", False),
    ("what is Freshfield Power's credit rating?", False),
    ("is Freshfield Power in any court case?", False),
    ("which mutual funds hold Freshfield Power?", False),
    ("when is Freshfield Power's AGM?", False),
    ("is Freshfield Power in the Nifty 50?", False),
    ("Freshfield Power ka management kaisa hai?", False),
    ("Freshfield Power profit fell today?", True),                # a claim is still checked by the explainer
    ("How is Freshfield Power's credit cost moving?", True),      # a registry measure is not a rating
    ("How big is Freshfield Power's order book?", True),          # nor an order win
    ("mujhe Freshfield Power ke baare mein simple bhasha mein samjhao", True),
    ("Freshfield Power share price", False),                      # the price card is right for it
    ("Freshfield Power stock fell today, why?", True),            # a claim about the day's move: the claim check answers it with the session
    ("Freshfield Power share price today", False),
    ("I hold Freshfield Power shares, what now", False),          # the member's own holding
    ("Freshfield Power vs Freshfield Logistics", False),          # the comparison path
    ("What does EBITDA mean? Freshfield Power uses it a lot", False),   # a definition: the ladder's meaning-first
    ("should I buy Freshfield Power", False),                     # advice: answered before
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
    assert got.startswith("This answer doesn't include its number of employees for Dhruv Engineering Ltd") and got.endswith(card)
    led = X.face("did Dhruv Engineering's promoters sell?", "DHRUVENG", intro + "\n\n" + card, intro)
    assert not led.startswith(intro) and led.startswith("This answer doesn't include what its promoters did")
    found = intro + "\n\n" + card + "\n- 18 Nov 2026: Rakesh Mehta (Promoter) sold 2,50,000 shares [Form C, filed 20 Nov 2026]"
    got = X.face("did Dhruv Engineering's promoters sell?", "DHRUVENG", found, intro)
    assert got.startswith("**Dhruv") and "doesn't include" not in got          # evidence found: the lead-in only goes
    assert X.face("How is Dhruv Engineering doing?", "DHRUVENG", intro + "\n\n" + card, intro) == intro + "\n\n" + card
