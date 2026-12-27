"""Why a share moved (ask/answermove.py): the move, the market beside it, what was filed, and never a cause."""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answermove as M
from finlit.ask import answerplan as P

DEMO = Path(__file__).parents[2] / "frontend" / "public" / "demo" / "RELIANCE"
PRICES, EVENTS = (json.loads((DEMO / f"{n}.json").read_text()) for n in ("price-1Y", "events"))
S = PRICES["series"]
NIFTY = {"rows": [{"d": t, "c": 24000 + 5 * i} for i, t in enumerate(S["t"])]}                    # made up: a market that only rises
FILED = {"actions": [], "announcements": [
    {"date": "2026-09-23", "time": "19:05", "category": "Outcome of Board Meeting", "description": "x", "link": "https://example.com/a.pdf"},
    {"date": "2026-09-14", "time": "11:00", "category": "Acquisition", "description": "x", "link": "https://example.com/b.pdf"},
    {"date": "2026-09-10", "time": "11:00", "category": "Trading Window", "description": "x", "link": "https://example.com/c.pdf"},
    {"date": "2026-05-10", "time": "11:00", "category": "Credit Rating", "description": "x", "link": "https://example.com/d.pdf"}]}


def move(question="Why did Reliance fall last month?", index=NIFTY, events=FILED, prices=PRICES):
    return M.move("RELIANCE", "Reliance Industries", prices, index, events, question)


def said(doc, kind):
    return D.said(block(doc, kind)["text"], doc["cells"])


def test_the_move_is_measured_between_two_final_closes_with_the_market_beside_it():
    doc = move()
    assert D.validate(doc) == [] and [b["kind"] for b in doc["blocks"]] == ["verdict", "scope", "keyfigures", "chart", "timeline", "points", "nothold", "sources", "followups"]
    now, then = doc["cells"]["px.now"], doc["cells"]["px.then"]
    assert (now["value"], now["period"]) == (1198.5, "28 Sep 2026")                              # 29 Sep's trading was not final when saved
    assert (then["value"], then["period"]) == (1287.0, "28 Aug 2026") and doc["cells"]["px.chg"]["value"] == pytest.approx(-6.9)
    assert said(doc, "verdict").startswith("Reliance Industries' share price fell 6.9% in the month to 28 Sep 2026, while the Nifty 50 rose")
    assert [s["values"][0] for s in block(doc, "chart")["series"]] == [100.0, 100.0]
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.Draft202012Validator(D.schema()).validate(json.loads(json.dumps(doc)))


def test_a_filing_stands_beside_its_first_session_and_is_never_called_the_cause():
    items = block(move(), "timeline")["items"]
    assert [(i["date"], i["what"]) for i in items] == [("2026-09-14", "Acquisition"), ("2026-09-23", "Outcome of Board Meeting")]       # neither routine nor older
    assert "on 24 Sep 2026, the first session after it was filed" in items[1]["why"]              # filed after the close
    assert "on 15 Sep 2026" in items[0]["why"]                                                    # no trading on the 14th
    text = D.to_text(move())
    assert not D.CAUSAL.search(text) and "does not make one the cause" in text and "No filing says why" in text


def test_a_question_with_the_direction_wrong_is_told_so():
    assert "share price did not rise in the month to 28 Sep 2026: it fell 6.9%" in said(move("Why has Reliance gone up?"), "verdict")


@pytest.mark.parametrize("question,start,end", [
    ("Why did Reliance fall today?", "28 Sep 2026", "29 Sep 2026"), ("Why did Reliance fall yesterday?", "25 Sep 2026", "28 Sep 2026"),
    ("Why did Reliance fall this week?", "21 Sep 2026", "28 Sep 2026"), ("Why did Reliance fall over the last three months?", None, "28 Sep 2026")])
def test_the_time_asked_is_the_time_answered(question, start, end):
    doc = move(question)
    assert D.validate(doc) == [] and doc["cells"]["px.now"]["period"] == end and (start is None or doc["cells"]["px.then"]["period"] == start)


def test_without_the_index_or_a_filing_it_says_what_is_not_held():
    doc = move(index=None, events=None)
    assert D.validate(doc) == [] and "the Nifty 50 for these sessions is not held" in said(doc, "scope") and "Nifty" not in said(doc, "verdict")
    assert "holds no filing from that time" in said(doc, "nothold") and block(doc, "timeline") is None


def test_no_document_across_a_split_or_without_the_prices():
    assert move(events={"actions": [{"date": "2026-09-10", "type": "bonus"}]}) is None
    assert move(prices=None) is None and move(prices={"series": {"t": S["t"][-10:], "c": S["c"][-10:]}}) is None
    old = (date.fromisoformat(S["t"][0]) - timedelta(days=5)).isoformat()
    assert move(events={"actions": [{"date": old, "type": "split"}]}) is not None


def test_why_a_margin_fell_is_a_question_about_results():
    assert P.plan("Why did Maruti Suzuki's operating margin fall over the year?", ["company"])["type"] == "results"
    assert P.plan("Why did HDFC Bank fall today?", ["company"])["type"] == "move"
    assert P.plan("Why did Infosys shares fall after its profit rose?", ["company"])["type"] == "move"


def test_prices_that_stopped_are_never_told_as_the_newest():
    last = date(2026, 9, 28)                                              # the last final close saved
    now = M.move("RELIANCE", "Reliance Industries", PRICES, NIFTY, FILED, "Why did Reliance fall last month?", last + timedelta(days=5))
    assert now["cells"]["px.now"]["period"] == now["cells"]["nx.now"]["period"] == "28 Sep 2026"          # the share and the market, to one day
    assert M.move("RELIANCE", "Reliance Industries", PRICES, NIFTY, FILED, "Why did Reliance fall last month?", last + timedelta(days=8)) is None


async def test_the_day_it_is_asked_reaches_the_filler(monkeypatch):
    from finlit.ask import answersend as A

    async def read(gw, path, *_):
        return PRICES if "price-1Y" in path else NIFTY if "indices" in path else FILED if "events" in path else {"name": "Reliance Industries"}
    monkeypatch.setattr(A, "_read", read)
    for day, there in ((date(2026, 10, 1), True), (date(2026, 12, 27), False)):
        monkeypatch.setattr(A, "_today", lambda d=day: d)
        assert (await A._moved(None, "RELIANCE", "Why did Reliance fall last month?") is not None) is there
