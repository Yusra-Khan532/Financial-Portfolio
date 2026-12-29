"""OWN-AI, the coordinator's decision of 22 Dec 2026 ("an off-topic excerpt is worse than an honest 'not held'"): with no model, a data answer
made only of FinLit Learn lines, none of which is on the question's subject and topic by B7's strict test (ask/ontopic.on_topic, the test the
head-to-head grades with), is not served. The member gets the honest not-held reply instead, naming the Learn pages the held-back answer read
as the nearest pages. Answer cards, our own writer, Learn FAQ answers and a named company's figures are built for their question and are never
held back. ASK_ONTOPIC=off stops the guard. Today's counts (tested, hidden; no question text) go to ask:ontopic:<day>."""
import json

from finlit.ask import ladder
from test_ask_771 import CARD


def _learn(*items, heading="Key highlights"):
    return ("search_documents", {"query": "q"}, json.dumps({"tool": "search_documents", "data": {"learn": [
        {"text": t, "doc": doc, "heading": heading, "cite": f"FinLit Learn: {doc} › {heading} · 22 Dec 2026", "link": link}
        for t, doc, link in items]}}))


# Off the question's subject, though its heading carries the question's words, so the relevance gate (#2164, the question's words anywhere in a
# piece) keeps it: what is left for this guard after that gate (an airline note for a rupee question, measured on the bank).
_FUEL = ("Two further things make airline accounts unusual. Fuel is one of the largest costs and its price is set monthly by the oil companies.",
         "Airlines", "/learn/sectors/services/airlines")
AIRLINES = _learn(_FUEL, heading="Rupee costs this month")
AIRLINES_PLEDGE = _learn(_FUEL, heading="Nifty 500 companies: promoter holdings in the latest quarter")
RUPEE = _learn(("The rupee weakened to ₹92.70 a dollar on 11 Dec 2026 as foreign investors sold Indian shares.", "Rupee and forex reserves",
                "/learn/economy/rupee-and-forex-reserves"))
OFF = "Why has the rupee weakened this month?"


async def test_an_answer_with_no_line_on_the_question_gives_the_honest_reply_with_its_learn_pages():
    got = await ladder.no_model(None, OFF, reads=[AIRLINES], read_more=False, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and got["offTopic"] < 0.1
    assert got["text"].startswith(ladder.HAVE_INTRO) and "airline accounts" not in got["text"]          # never the excerpt
    assert any(x["to"] == "/learn/sectors/services/airlines" for x in got["pages"])                     # its Learn page, as the nearest
    assert "finlitventures.com/learn/sectors/services/airlines" in got["text"]


async def test_an_answer_on_the_question_is_served_with_its_score():
    got = await ladder.no_model(None, OFF, reads=[RUPEE], read_more=False, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and got["onTopic"] >= 0.1 and "₹92.70 a dollar" in got["text"]


async def test_a_named_companys_figures_are_never_held_back():
    # "How has TCS performed?" scores 0 against TCS's own card (its lines do not repeat the question's words); a company's figures are read only
    # for a company the question names, so they are built for it
    got = await ladder.no_model(None, "How has TCS performed?", named=["TCS"], reads=[("get_company_card", {"symbol": "TCS"}, json.dumps(CARD))],
                                read_more=False)
    assert got["rung"] == "data" and "**Tata Consultancy Services**" in got["text"] and "offTopic" not in got and "onTopic" not in got


async def test_cards_are_never_held_back(monkeypatch):
    async def card(gw, question, symbol, reads):
        return {"text": "Fuel is set monthly by the oil companies.", "pages": []}
    monkeypatch.setattr(ladder, "card_hook", card)
    got = await ladder.no_model(None, OFF, reads=[AIRLINES], read_more=False)
    assert got["rung"] == "data" and got["text"] == "Fuel is set monthly by the oil companies."


async def test_what_finlit_holds_nothing_on_is_still_said():
    got = await ladder.no_model(None, "Which Nifty 500 companies saw promoter pledging rise in the latest quarter?", reads=[AIRLINES_PLEDGE],
                                read_more=False, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and "offTopic" in got
    first = got["text"].splitlines()[0]
    assert first.startswith("FinLit's data read for this holds nothing on") and "pledging" in first and "nearest facts" not in first
    assert got["text"].splitlines()[1].startswith(ladder.HAVE_INTRO)


async def test_the_switch(monkeypatch):
    monkeypatch.setenv(ladder.ON_TOPIC_ENV, "off")
    assert ladder.topic_score(OFF, "anything") is None
    got = await ladder.no_model(None, OFF, reads=[AIRLINES], read_more=False)
    assert got["rung"] == "data" and "offTopic" not in got


def test_the_learn_pages_are_read_from_the_cited_lines():
    lines = ["From FinLit Learn:", "- A. (FinLit Learn: Banks › Risks › 2. Bad loans · 22 Dec 2026, finlitventures.com/learn/sectors/banks?view=full#risk)",
             "- B. (FinLit Learn: Banks › Risks · 22 Dec 2026, finlitventures.com/learn/sectors/banks?view=full#risk)",
             "- C. (FinLit Learn: GDP and GVA › At a glance · 22 Dec 2026, finlitventures.com/learn/economy/gdp#glance)", "Source: x"]
    assert ladder.learn_pages(lines) == [{"to": "/learn/sectors/banks?view=full#risk", "label": "FinLit Learn: Banks"},
                                         {"to": "/learn/economy/gdp#glance", "label": "FinLit Learn: GDP and GVA"}]
    assert ladder.learn_pages([]) == []


def test_the_score_is_b7s_strict_test():
    from finlit.ask import ontopic
    t = "The rupee weakened to ₹92.70 a dollar on 11 Dec 2026."
    assert ladder.topic_score(OFF, t) == ontopic.on_topic(OFF, t) and ladder._on_topic_min() == ontopic.ON_TOPIC


class Redis:
    def __init__(self):
        self.h, self.ttl = {}, {}

    async def hincrby(self, k, f, n):
        self.h.setdefault(k, {}); self.h[k][f] = self.h[k].get(f, 0) + n

    async def expire(self, k, s):
        self.ttl[k] = s


async def test_today_counts_hold_no_question_text():
    r = Redis()
    await ladder.count_topic(r, {"rung": "data", "onTopic": 0.8})
    await ladder.count_topic(r, {"rung": "have", "offTopic": 0.0})
    await ladder.count_topic(r, {"rung": "data"})                                  # not tested (a card, a company): not counted
    await ladder.count_topic(r, {"rung": "have", "offTopic": 0.0}, checking=True)    # the Answer check never counts
    (key, fields), = r.h.items()
    assert key.startswith("ask:ontopic:") and fields == {"tested": 2, "hidden": 1} and r.ttl[key] == ladder.KEEP_DAYS * 86400
    await ladder.count_topic(None, {"offTopic": 0.0})                               # no store: nothing, never raises



class _Gw:
    """The Learn pieces route: the industry's own doc answers when asked by id (task #866); the open search answers otherwise."""
    def __init__(self, by_id, open_search):
        self.by_id, self.open, self.asked = by_id, open_search, []

    async def json(self, path, params):
        self.asked.append(dict(params))
        return {"pieces": self.by_id if params.get("id") else self.open}


# its heading carries the question's words (so the relevance gate keeps it); its lead does not (so the guard alone would hide it)
_FERT = [{"text": "Coromandel's revenue rose 21.4% in Jul–Sep 2026 and Chambal's fell 3.1%.", "doc": "Fertilizers & Agrochemicals",
          "heading": "Fertilizer companies that grew fastest",
          "cite": "FinLit Learn: Fertilizers & Agrochemicals › Fertilizer companies that grew fastest · 22 Dec 2026",
          "link": "/learn/sectors/chemicals/fertilizers-agrochemicals#key"}]


async def test_the_industry_doc_the_question_names_is_served_and_the_open_search_still_guarded():
    # train 18 (22 Dec 2026): the guard hid the Fertilizers doc's excerpt from "Which fertilizer companies grew fastest?". The one doc of the
    # industry the question names is read for that question, like a named company's figures; the open search's lines are still guarded.
    q = "Which fertilizer companies grew fastest?"
    gw = _Gw(_FERT, [])
    got = await ladder.no_model(gw, q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert gw.asked[0].get("id") == ladder.industry_doc(q) and got["rung"] == "data" and "offTopic" not in got and "onTopic" not in got
    assert "(FinLit Learn: Fertilizers & Agrochemicals ›" in got["text"]
    # the same thin line found by the open search (the industry doc had nothing): guarded as before, the honest reply
    gw = _Gw([], _FERT)
    got = await ladder.no_model(gw, q, intro=ladder.DATA_INTRO_NO_MODEL)
    pieces = [a for a in gw.asked if "limit" in a]              # the pieces route's reads (the sections' reads, #873 M6, carry no limit)
    assert len(pieces) == 2 and "id" not in pieces[1] and got["rung"] == "have" and "offTopic" in got


def test_a_trade_question_is_a_finance_question():
    # OWN-AI's CUR-18 (27 Dec 2026): "trade" is how the question asks of finance (carry trade, trade deficit), so the line naming the trade is
    # read as a finance line, not held to every word of the question
    from finlit.ask import ontopic
    q = "What is the carry trade, and why does it unwind suddenly?"
    line = "- A vega carry trade borrows cheap vegas to buy higher-yielding assets; when it unwinds, those assets are sold. (FinLit Learn: Vegaland › x)"
    assert ontopic.on_topic(q, line) >= ontopic.ON_TOPIC
    assert ontopic.on_topic("How did Vegaland's trade deficit change?", "- Apparel retailers grew 12% in Jul–Sep 2026. (FinLit Learn: Retail › x)") == 0.0
