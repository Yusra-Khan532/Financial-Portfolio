"""Why a share moved: the move FinLit holds with its time, no reason claimed, the filings beside it (ask/answerwhy.py; the coordinator, 29 Dec 2026).
Every company, figure and link is made up."""
import re
from datetime import date, timedelta

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answersend as S
from finlit.ask import answerwhy as W

TODAY = date(2026, 12, 29)
QUOTE = {"quote": {"price": 912.4, "changePct": -1.23, "asOf": "2026-12-29T08:35:00+00:00"}, "profile": {"name": "Alpha Paints Limited"}}
DAYS = [d for d in (date(2026, 10, 1) + timedelta(days=i) for i in range(89)) if d.weekday() < 5]
PRICES = {"series": {"t": [d.isoformat() for d in DAYS], "c": [1000.0 - i for i in range(len(DAYS))]}}


def note(day, cat, text="", link="https://example.invalid/a.pdf"):
    return {"date": day, "time": "12:00", "category": cat, "description": text or f"Alpha Paints Limited has informed the Exchange about {cat}", "link": link}


EVENTS = {"meta": {"generatedAt": "2026-12-29T01:00:00+00:00"}, "actions": [], "announcements": [
    note("2026-12-28", "Credit Rating"), note("2026-12-26", "Press Release"), note("2026-12-24", "Trading Window"), note("2026-12-23", "Analysts/Institutional Investor Meet"),
    note("2026-12-01", "Acquisition")]}


def make(q="Why did the stock fall 8% today?", stock=QUOTE, prices=PRICES, events=EVENTS, today=TODAY):
    doc = W.why("ALPHA", "Alpha Paints", stock, prices, events, q, today)
    assert D.validate(doc) == [], D.validate(doc)
    return doc, D.said(doc["blocks"][0]["text"], doc["cells"]), D.to_text(doc)


def quote(**kw):
    return {"quote": {**QUOTE["quote"], **kw}}


def test_line_one_is_the_held_move_with_its_time_and_no_reason():
    doc, line, text = make()
    assert line == "Alpha Paints' share price is down 1.2% today, at \u20b9912.40, as of 14:05, 29 Dec 2026. FinLit holds no reason for the move."
    assert "8%" not in text and "gold" not in text.lower()          # the reader's figure is not FinLit's
    filed = next(b for b in doc["blocks"] if b["kind"] == "timeline")
    assert [i["date"] for i in filed["items"]] == ["2026-12-28", "2026-12-26"]          # routine notices and older ones are left out
    links = {s["id"]: s["link"] for b in doc["blocks"] if b["kind"] == "sources" for s in b["items"]}
    assert all(links[i["source"]].startswith("https://") for i in filed["items"])
    assert "is not shown to be its cause" in text and doc["private"] is False


@pytest.mark.parametrize("q, kw, line", [
    ("Why did the stock fall 8% today?", {"changePct": 1.4}, "share price is up 1.4% today, not down, at"),
    ("Why did the stock jump today?", {}, "share price is down 1.2% today, not up, at"),
    ("Why did the stock fall today?", {"changePct": 0.0}, "is unchanged today, at \u20b9912.40, as of 14:05, 29 Dec 2026. FinLit holds no reason for a move in it."),
    ("Why did the stock fall today?", {"changePct": None}, "share price is \u20b9912.40, as of 14:05, 29 Dec 2026. FinLit doesn't hold its change for the day"),
    ("Why did the stock fall today?", {"asOf": "2026-12-24"}, "fell 1.2% on 24 Dec 2026, the newest trading day FinLit holds, and stood at \u20b9912.40.")])
def test_every_state_of_the_quote(q, kw, line):
    assert line in make(q, quote(**kw))[1]


@pytest.mark.parametrize("stock", [None, {}, {"profile": {}}, {"quote": {}}, {"quote": {"price": None, "asOf": None}}])
def test_no_quote_read_is_said_as_not_read(stock):
    _, line, text = make(stock=stock, prices=None)
    assert line.startswith("FinLit couldn't read Alpha Paints' share price just now") and "holds no reason" in line and "8%" not in text and "doesn't hold a price" not in text


def test_a_longer_time_is_told_from_the_closes():
    _, line, _ = make("Why did Alpha Paints fall last month?")
    assert re.match(r"Alpha Paints' share price fell 2\.\d% in the month to 28 Dec 2026, to \u20b9938\.00\. FinLit holds no reason for the move\.", line), line
    assert "did not rise in the month" in make("Why did Alpha Paints rise last month?")[1]
    split = {**EVENTS, "actions": [{"date": "2026-12-10", "type": "split"}]}
    assert "one figure for the move would mislead" in make("Why did Alpha Paints fall last month?", events=split)[1]
    assert "couldn't read Alpha Paints' share price for that time just now" in make("Why did Alpha Paints fall last month?", prices=None)[1]
    old = make("Why did Alpha Paints fall last month?", today=date(2027, 2, 1))          # closes that stopped are never the newest price
    assert "couldn't read" in old[1]


def test_with_no_time_named_the_day_leads_and_the_month_stands_beside_it():
    doc, line, _ = make("Why is Alpha Paints falling?")
    table = next(b for b in doc["blocks"] if b["kind"] == "table")
    assert line.startswith("Alpha Paints' share price is down 1.2% today") and [r["cells"]["t"]["text"] for r in table["rows"]] == ["Today", "27 Nov 2026 to 28 Dec 2026"]
    assert not any(b["kind"] == "table" for b in make()[0]["blocks"])          # asked about today: today


def test_filings_not_read_none_found_and_one():
    assert "couldn't read Alpha Paints' exchange filings just now" in make(events=None)[2]
    none = {**EVENTS, "announcements": []}
    assert "found no filing of note by Alpha Paints from 22 Dec 2026 to 29 Dec 2026" in make(events=none)[2]
    stale = {**none, "meta": {"generatedAt": "2026-12-25T01:00:00+00:00"}}          # known only up to the day the report was made
    assert "from 22 Dec 2026 to 25 Dec 2026" in make(events=stale)[2] and "to 29 Dec 2026" not in make(events=stale)[2]
    assert "28 Dec 2026: Notice headed \u201cCredit Rating\u201d." in make(events={**EVENTS, "announcements": [note("2026-12-28", "Credit Rating")]})[2]
    ex = {**none, "actions": [{"date": "2026-12-29", "type": "interim_dividend"}]}
    assert "The shares went ex-date for a dividend" in make(events=ex)[2]


@pytest.mark.parametrize("q, named, on", [
    ("Why did the stock fall 8% today?", False, True), ("Why did Titan fall last month?", True, True), ("Why is Titan falling?", True, True), ("What caused the stock to crash today?", False, True),
    ("Why did Titan's shares fall after results?", True, True),
    ("Why did Titan's profit fall?", True, False), ("Why did the company's margin fall?", False, False), ("Why has Titan's debt gone up?", True, False), ("Why is Titan's P/E down?", True, False),
    ("Why did promoters cut their stake in Titan shares?", True, False), ("Why did the stock market fall today?", False, False), ("Why did Nifty fall today?", False, False),
    ("Why have IT stocks fallen?", False, False), ("Why does the share price fall after a dividend?", False, False), ("How much did Titan fall today?", True, False), ("Should I buy the stock?", False, False)])
def test_which_questions_it_answers(q, named, on):
    assert W.asked(q, named) is on


class Gw:
    app = None

    def __init__(self, fail=()):
        self.fail, self.paths = fail, []

    async def json(self, path, params=None, **k):
        self.paths.append(path)
        if path.endswith("/search-index"):
            return {"rows": [["ALPHA", "Alpha Paints Limited"], ["BETA", "Beta Foods Limited"]]}
        if any(path.endswith(f) for f in self.fail):
            raise RuntimeError("down")
        return PRICES if path.endswith("/price-1Y") else EVENTS if path.endswith("/events") else QUOTE


@pytest.fixture
def quiet(monkeypatch):
    monkeypatch.setattr(S.companies, "_cache", {"at": 0.0, "names": [], "symbols": set(), "codes": {}})
    monkeypatch.setattr(S, "_today", lambda: TODAY)


@pytest.mark.parametrize("q, page, there", [
    ("Why did the stock fall 8% today?", "ALPHA", True), ("Why did the stock fall 8% today?", None, False), ("Why did the stock fall 8% today?", "NOSUCH", False),
    ("Why did Alpha Paints fall last month?", None, True), ("Why did Alpha Paints and Beta Foods fall today?", None, False), ("Why did Alpha Paints' profit fall?", None, False)])
async def test_the_way_out(quiet, q, page, there):
    doc = await S.why_moved(Gw(), q, page)
    assert (doc is not None) is there and (doc is None or (doc["subject"]["id"], D.validate(doc)) == ("ALPHA", []))


async def test_a_quote_whose_read_breaks(quiet):
    text = D.to_text(await S.why_moved(Gw(("/ALPHA", "/price-1Y")), "Why did the stock fall 8% today?", "ALPHA"))
    assert "couldn't read Alpha Paints' share price just now" in text
