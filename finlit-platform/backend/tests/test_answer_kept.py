"""One company, one story (the coordinator, 29 Dec 2026): a plan line promises a figure only where FinLit holds it for that company; filings and prices
not read are said as not read, never as not held. Every figure is made up."""
import json
from datetime import date
from types import SimpleNamespace as NS

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answerfacts as AF
from finlit.ask import answergate as G
from finlit.ask import answersend as S
from finlit.ask import answervalue as V
from test_answer_asked_part import OWN, alpha
from test_answer_facts import PRISM, STATS, STOCK, _co

VOL = "How volatile is the stock (beta, 52-week range) compared with the market?"


def line(doc):
    return D.said(doc["blocks"][0]["text"], doc["cells"])


def plans(doc):
    return [b["text"] for b in doc["blocks"] if b["kind"] == "plan"]


class Store:
    def __init__(self, parts=None, fail=False):
        self.parts, self.fail, self.redis, self.pool = parts or {}, fail, None, None

    async def get_section(self, sym, st, name):
        if self.fail:
            raise OSError("down")
        return (json.dumps(self.parts[name]).encode(), "e") if name in self.parts else None


def gw(**kw):
    return NS(app=NS(state=NS(store=Store(**kw))))


PES = {"valuationHistory": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"pe": [40.0, 41.0, None, 43.0]}}}


@pytest.mark.parametrize("kw, known", [({"parts": {"ratios": PES}}, True), ({"parts": {"ratios": {"valuationHistory": {"periods": ["FY26"], "rows": {"pe": [43.0]}}}}}, False),
                                       ({}, None), ({"fail": True}, None)])
async def test_whether_past_years_are_held_is_looked_up(kw, known):
    who = alpha(shut=True)
    who["kept"], who["paid_years"] = await S._kept_ratios(gw(**kw), who)
    assert who["kept"]["pe"] is known
    promised = any("past year ends" in p for p in G.parts("valuation", [who]))
    assert promised is (known is True)
    first = line(V.value(who, OWN))
    assert ("doesn't hold its P/E of past years" in first) is (known is False) and ("can't set that beside" in first) is (known is not False)
    assert "41.0 times in" not in first and "43" not in first          # that it is there is told, never what it is


def test_a_free_member_and_a_gold_one_are_told_the_same_where_no_plan_holds_it():
    free, gold = V.value(alpha(shut=True, kept={"pe": False}), OWN), V.value(alpha(), OWN)
    assert D.to_text(free) == D.to_text(gold)


async def test_each_year_s_part_of_the_profit_is_promised_only_where_it_is_held():
    from finlit.ask import answerholders as H
    ev = {"dividendsByFY": {"periods": ["FY23", "FY24", "FY25", "FY26"], "dps": [2.0, 3.0, 4.0, 5.0], "partial": []}}
    who = {"symbol": "ALPHA", "name": "Alpha Paints", "short": "Alpha Paints", "events": ev, "ratios": {"meta": {"statement": "consolidated"}, "latest": {}}, "fin": None, "shut": True}
    whole = {"meta": {"statement": "consolidated"}, "latest": {}, "history": {"periods": ["FY23", "FY24", "FY25", "FY26"], "rows": {"dividend_payout": [None, 21.0, 22.0, 23.0]}}}
    for kw, years, kept in (({"parts": {"ratios": whole}}, {"FY24", "FY25", "FY26"}, True), ({"parts": {"ratios": {}}}, set(), False), ({}, None, None)):
        c = dict(who)
        c["kept"], c["paid_years"] = await S._kept_ratios(gw(**kw), c)
        assert c["kept"]["payout"] is kept and (None if c["paid_years"] is None else set(c["paid_years"])) == years
        assert bool(G.parts("holders", [c], dividends=True)) is (kept is True)
        assert "21" not in D.to_text(H.dividends(c))
    assert [H._blank({"shut": True, "paid_years": y}, "FY24", "FY26") for y in (frozenset({"FY24"}), frozenset(), None)] == ["Gold plan", "not held", "not shown"]


async def test_the_other_parts_are_looked_up_too(monkeypatch):
    assert await S._kept_rsi(gw(parts={"price-1Y": {"technical": {"rsi14": 61.0}}}), "ALPHA") is True
    assert await S._kept_rsi(gw(parts={"price-1Y": {"technical": {}}}), "ALPHA") is False and await S._kept_rsi(gw(), "ALPHA") is False
    assert await S._kept_stats(gw(parts={"stats": STATS}), "ALPHA") is True
    assert await S._kept_stats(gw(parts={"stats": {"available": False}}), "ALPHA") is False and await S._kept_stats(gw(), "ALPHA") is None
    from finlit import acc_checks, p2a_flags, prism
    seen = {"on": True, "row": {"report": "{}"}}

    async def on(store, name):
        return seen["on"]

    async def row(store, sym, st):
        if isinstance(seen["row"], Exception):
            raise seen["row"]
        return seen["row"]
    monkeypatch.setattr(p2a_flags, "public_now", on)
    monkeypatch.setattr(acc_checks, "from_sections", lambda parts: {"fy": "FY26", "f": {"score": 6}, "z": {"score": 3.1}, "m": None})
    monkeypatch.setattr(prism, "_stored", row)
    monkeypatch.setattr(prism, "hidden_model", lambda r: False)
    monkeypatch.setattr(prism, "_shape", lambda r, cached: PRISM)
    both = {"summary": {"a": 1}, "financials": {"a": 1}}
    assert await S._kept_checks(gw(parts=both), "ALPHA") is True and await S._kept_checks(gw(), "ALPHA") is None
    assert await S._kept_beta(gw(), "ALPHA") is True
    seen["on"], seen["row"] = False, None
    assert await S._kept_checks(gw(parts=both), "ALPHA") is False          # the page shows no checks to anyone
    assert await S._kept_beta(gw(), "ALPHA") is False
    seen["row"] = OSError("down")
    assert await S._kept_beta(gw(), "ALPHA") is None


@pytest.mark.parametrize("held, offered", [(True, True), (False, False), (None, False)])
def test_beta_statistics_and_checks_are_offered_only_where_held(held, offered):
    free = AF.volatility(_co(stock=STOCK, kept={"beta": held, "stats": held}), VOL, "basic")
    text = D.to_text(free)
    assert D.validate(free) == [] and ("Gold and Platinum" in text) is offered and ("every paid plan" in text) is offered and "\u20b9" in text
    assert ("FinLit holds no beta for Dixon." in text) is (held is False)
    beta = AF.volatility(_co(stock=STOCK, kept={"beta": held, "stats": held}), "What is the beta of Dixon?", "basic")
    assert line(beta).startswith({True: "FinLit's beta for Dixon is part of", False: "FinLit holds no beta for Dixon. Its share price", None: "This answer doesn't have a beta for Dixon. Its share price"}[held])
    flags = AF.redflags(_co(kept={"checks": held}), "Any accounting red flags?", "basic")
    assert bool(plans(flags)) is offered


@pytest.mark.parametrize("tier", ["basic", "silver", "gold"])
def test_a_range_not_read_is_said_as_not_read_and_the_rest_still_answers(tier):
    who = _co(stock={"profile": {"name": "Dixon"}}, stats=STATS if tier != "basic" else None, prism=PRISM if tier == "gold" else None)
    assert AF.volatility(who, VOL, tier) is None
    doc = AF.no_range(who, VOL, tier)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "couldn't read Dixon's share price and its 52-week range just now" in line(doc) and "doesn't hold" not in text
    assert ("24.6%" in text, "1.12" in text) == (tier != "basic", tier == "gold")
    new = AF.no_range({**who, "stock": {"quote": {"price": 100.0, "asOf": "2026-12-28"}}}, VOL, tier)          # quoted, and no year of prices: none held
    assert D.validate(new) == [] and "doesn't hold a 52-week range for Dixon" in line(new)


@pytest.mark.parametrize("became, said", [("broke", "FinLit couldn't read a beta for Dixon just now."), ("none", "FinLit holds no beta for Dixon.")])
def test_a_beta_a_gold_member_does_not_get_is_said(became, said):
    doc = AF.volatility(_co(stock=STOCK, stats=STATS, became={"beta": became}), VOL, "gold")
    assert D.validate(doc) == [] and said in D.to_text(doc) and "Gold and Platinum" not in D.to_text(doc)
    assert line(AF.volatility(_co(stock=STOCK, became={"beta": became}), "What is the beta of Dixon?", "gold")).startswith(said)


def test_the_filings_tell_one_story():
    q = "When are the next results, and what is the record date for the dividend?"
    unread = _co(feed="unread")
    dates = AF.dates(unread, q, date(2026, 12, 29))
    for doc in (AF.words(unread, "auditor", "Has the auditor resigned?"), AF.redflags(unread, "Any red flags?", "gold"), dates):
        assert D.validate(doc) == [], D.validate(doc)
        assert "couldn't read" in D.to_text(doc) and "holds none" not in D.to_text(doc)
    text = D.to_text(dates)
    assert "up to 29 Dec 2026" not in text and "is announced in its filings" not in text and "read on 29 Dec" not in text          # nothing was looked in
    paid = {"actions": [{"date": "2026-07-09", "type": "final_dividend", "title": "Final dividend", "amount": 15.0}]}
    both = AF.dates(_co(feed="unread", events=paid), q, date(2026, 12, 29))
    assert D.validate(both) == [] and "looked in" not in D.to_text(both) and "couldn't read Dixon's notices" in line(both)
    only = AF.dates(_co(feed="unread", events=paid), "What is the record date for the dividend?", date(2026, 12, 29))
    assert D.validate(only) == [] and "couldn't read" in line(only)
    assert "holds none of its exchange filings yet" in D.to_text(AF.words(_co(feed="none"), "auditor", "Has the auditor resigned?"))


@pytest.mark.parametrize("filed_to, events, feed", [(None, {"announcements": []}, "unread"), 
                                                    (date(2026, 12, 29), None, "unread"), (date(2026, 12, 29), {"announcements": []}, "none")])
async def test_none_held_is_said_only_when_both_places_were_read_and_have_none(monkeypatch, filed_to, events, feed):
    got = {}

    async def named(gw, q, limit=2):
        return ["DIXON"]

    async def one(*a, **k):
        return {**_co(), "shut": False}

    async def store(pool, sym, fact):
        return {"filings": [], "filings_since": None, "filed_to": filed_to}

    async def read(gw, path, subject, params=None):
        return events
    monkeypatch.setattr(S, "_facts_store", store)
    monkeypatch.setattr(S, "_read", read)
    monkeypatch.setattr(S.answerfacts, "answer", lambda who, *_: got.update(who))
    await S._facts(None, None, ["DIXON"], None, "Has the auditor resigned?", "auditor", ("free",), "gold", one)
    assert got["feed"] == feed


PAGE = {"meta": {"generatedAt": "2026-12-27T01:00:00+00:00"}, "actions": [{"date": "2026-07-09", "type": "final_dividend", "title": "Final dividend", "amount": 15.0}], "announcements": [
    {"date": "2026-12-21", "category": "General Updates", "description": "Dixon Technologies Limited has informed the Exchange about General Updates", "link": "https://example.invalid/1.pdf"},
    {"date": "2026-11-05", "category": "Change in Auditors", "description": "Dixon Technologies Limited has informed the Exchange regarding Change in Auditors of the company.", "link": "https://example.invalid/2.pdf"}]}


def test_the_notices_on_its_page_stand_in_for_a_feed_with_none():
    """Titan's page lists a change in auditors of 5 Nov 2026 while the answer said FinLit holds none of its filings (COM-28, COM-37)."""
    got = S._from_page(PAGE)
    assert (got["filings_since"], got["filed_to"], len(got["filings"])) == (date(2026, 11, 5), date(2026, 12, 27), 2)
    who = _co(events=PAGE, **got)
    audit = AF.words(who, "auditor", "Has the auditor resigned?")
    flags = AF.redflags(who, "Any red flags?", "gold")
    for doc in (audit, flags):
        text = D.to_text(doc)
        assert D.validate(doc) == [] and "Its exchange filing of 5 Nov 2026 records: change in Auditors of the company." in text and "holds none" not in text and "couldn't read" not in text
        assert "https://example.invalid/2.pdf" in [s["link"] for b in doc["blocks"] if b["kind"] == "sources" for s in b["items"]]
    dates = D.to_text(AF.dates(who, "When are the next results, and what is the record date for the dividend?", date(2026, 12, 29)))
    assert "It looked in the headings of Dixon's notices to the exchange up to 27 Dec 2026." in dates          # as far as the page was read, not to today
    calm = AF.words(_co(**S._from_page({**PAGE, "announcements": PAGE["announcements"][:1]})), "auditor", "Has the auditor resigned?")
    assert "No auditor's resignation or change is among its exchange filings since 21 Dec 2026." in line(calm)
    assert S._from_page(None) == S._from_page({"announcements": []}) == S._from_page({**PAGE, "meta": {}}) == {}


async def test_the_way_out_answers_without_a_range(monkeypatch):
    async def one(*a, **k):
        return {**_co(stock={"profile": {"name": "Dixon"}}), "shut": False}

    async def read(gw, path, subject, params=None):
        return PRISM if "prism" in path else STATS
    monkeypatch.setattr(S, "_read", read)
    doc = await S._facts(None, None, ["DIXON"], None, VOL, "volatility", ("free",), "gold", one)
    assert "couldn't read" in line(doc) and "1.12" in line(doc)


async def test_the_old_reply_that_names_nothing_gives_way_to_the_one_that_does():
    from finlit.ask import answernone as N
    assert N.said_so("FinLit doesn't hold an answer to this question. The nearest figures FinLit has are on these pages.")
    assert N.said_so("Written answers from FinLit AI are part of the paid plans.\n\nFinLit doesn't hold an answer to this question.")
    assert not N.said_so("Titan's sales rose. FinLit doesn't hold an answer to this question.")          # an answer that has something is not replaced


IV = """FinLit doesn't hold the implied volatility of Infosys options.

1. What it means
- Implied volatility (IV): The volatility that gives the option's current market price. (FinLit Glossary: Implied volatility (IV), finlitventures.com/glossary/implied-volatility-iv)

The nearest figures FinLit has are on these pages:
- INFY company report: finlitventures.com/stocks/INFY
Ask about one company, one figure or one period, and FinLit answers from the figures it holds."""


def test_a_reply_with_only_a_gap_gives_way_and_one_with_a_figure_never():
    from finlit.ask import answernone as N
    assert N.said_so(IV) and N.said_so("Written answers from FinLit AI are part of the paid plans.\n\n" + IV)
    for more in ("- Infosys: \u20b91,500 on 29 Dec 2026", "Infosys rose 2% today.", "FinLit doesn't hold its beta."):
        assert not N.said_so(IV + "\n" + more), more
    doc = N.nothing("INFY", "Infosys", "What is the implied volatility of Infosys options before results?", {})
    assert D.validate(doc) == [] and line(doc) == "This answer doesn't have the implied volatility of Infosys' options."
