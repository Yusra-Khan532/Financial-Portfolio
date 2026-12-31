"""Questions the seventy company questions left open (the coordinator, 28 Dec 2026): sending money abroad (PFT-24), commodity futures (CMD-21), what
is said of a market share and of the promise tracker before either was looked for, and companies whose symbol is no plain word."""
import re

import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answerfacts as AF
from finlit.ask import answerfill as F
from finlit.ask import answerpeers as P
from finlit.ask import answersend as S
from finlit.ask import answertopic as T
from finlit.ask import companies, nodata

LRS = "How much can a resident Indian send abroad each year under LRS, and what TCS applies?"
MCX = "How do commodity futures on MCX work, and what are the margins?"
DAYS = [("2026-12-23", 0.99), ("2026-12-24", 1.0)]
GOLD = {c: {"unit": u, "candles": [{"day": d, "close": f"{v * k:,.2f}"} for d, k in DAYS]} for c, u, v in
        (("gold", "\u20b9 per gram", 13512.0), ("silver", "\u20b9 per gram", 172.5), ("crude", "\u20b9 per barrel", 5310.0))}
PLANS = [(("free",), "basic"), (("free", "paid"), "gold"), (("free", "paid"), "all")]


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


# ------------------------------------------------------------------------------------------------ sending money abroad
def test_the_limit_comes_first_and_the_tax_rates_are_said_to_be_missing():
    doc = T.topic(LRS)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and first(doc).startswith("A resident individual may send up to US$250,000 abroad in each financial year") and first(doc).endswith("FinLit doesn't hold this year's rates of tax collected at source (TCS).")
    assert "within 180 days" in text and "last updated on 6 Apr 2023 and read on 22 Dec 2026" in text and "none is given here" in text and "Tata Consultancy" not in text and "%" not in text
    assert first(T.topic("TCS rate on LRS")).startswith("FinLit doesn't hold this year's rates of tax collected at source (TCS) on money sent abroad.")
    assert "TCS" not in first(T.topic("What is the LRS limit?"))          # the tax is spoken of first only where it is asked


def test_the_day_the_page_gives_the_rates_the_answer_that_says_they_are_missing_is_gone(monkeypatch):
    held = T.pack.doc

    def now(doc_id, view="quick"):
        d = held(doc_id, view)
        return {**d, "sections": [{**s, "body_html": s["body_html"].replace("they are not on this page yet", "5% above a set amount")} for s in d["sections"]]} if doc_id == T.ABROAD else d
    monkeypatch.setattr(T.pack, "doc", now)
    assert T.topic(LRS) is None


@pytest.mark.parametrize("q", ["What is TCS's revenue?", "How much cash does TCS send abroad?", "What are the results of TCS?", "How do I transfer shares to another demat account?", "Which companies send goods abroad?"])
def test_other_questions_are_not_about_sending_money_abroad(q):
    assert T.asked(q) is None


TAX = ["TCS on foreign remittance", "TCS rate on LRS", LRS, "How much TCS is charged on an overseas tour?", "What is the difference between TDS and TCS?", "Can I get a TCS refund?",
       "How much TCS will I pay if I send \u20b912 lakh abroad?", "What is TCS in income tax?", "Can I claim back TCS?", "What is the TCS on buying a car?", "Is TCS charged on a new car?", "Does TCS apply on foreign travel?",
       "Can I get my TCS back?", "What is tax collected at source (TCS)?", "TCS rates for FY27"]
COMPANY = ["TCS results", "TCS share price", "TCS margin", "What tax rate does TCS pay?", "How much does TCS earn from foreign clients?", "What is TCS's credit rating?", "Did TCS revenue on overseas work grow?",
           "What is the margin of TCS?", "Can I buy TCS shares under LRS from abroad?",
           "Does TCS apply for visas?", "How is TCS charged for AI work?", "How much did TCS collect in fees?", "TCS revenue from overseas", "TCS spending on travel", "TCS overseas sales growth", "Is TCS a good company?",
           "How much cash does TCS send abroad?", "How much income tax does TCS pay?", "What is the income tax notice to TCS about?", "How does TCS rate its employees?", "Did TCS get a tax refund?", "Is TCS good for overseas clients?", "How much TCS pays in dividends", "How much TCS stock should I hold?"]


@pytest.mark.parametrize("q,company", [*((q, False) for q in TAX), *((q, True) for q in COMPANY)])
async def test_the_tax_and_the_company_of_the_same_letters_are_told_apart(q, company):
    assert ("TCS" in await companies.named_in(GW(), q)) is company


@pytest.mark.parametrize("q", ["MCX share price", "MCX results"])          # "MCX's operating margin": the exchange rule's own words, #2900
async def test_the_exchange_s_own_shares_and_results_stay_the_company_s(q):
    assert "MCX" in await companies.named_in(GW(), q) and T.asked(q) is None


@pytest.mark.parametrize("q", ["How much did FIIs send abroad?", "How much do Indian IT companies send abroad?", "What is the rule for a company sending money abroad?", "How much do banks send overseas?", "How much money did Indians send abroad last year?",
                               "How much does India send abroad under LRS?", "How much was sent abroad under LRS in FY26?", "How much can an NRI send abroad?", "What is the limit for a mutual fund sending money overseas?", "How much has India remitted overseas?"])
def test_a_resident_individual_s_limit_is_no_answer_for_anybody_else_or_a_sum_sent(q):
    assert T.asked(q) is None


@pytest.mark.parametrize("q", [LRS, "What is the LRS limit?", "How much money can I send abroad in a year?", "How much can Indians send abroad each year?", "What is the RBI's limit on transferring funds overseas?", "How much does LRS allow?",
                               "How much TCS will I pay if I send \u20b912 lakh abroad?"])
def test_a_person_s_own_limit_is_still_answered(q):
    assert T.asked(q) == "abroad"


# ------------------------------------------------------------------------------------------------ commodity futures
def test_a_future_and_its_margin_are_explained_and_no_margin_rate_is_given():
    doc = T.topic(MCX, ("free",), GOLD)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "agreement on MCX to buy or sell" in first(doc) and "the margin, not the whole" in first(doc)
    assert re.search(r"\| Gold \| \u20b913,512(?:\.00)? \| per gram \| 24 Dec 2026 \|", text) and "Natural gas |" not in text and "MCX handled 99.1% of the commodity futures traded in India in FY26" in text
    assert "on made-up figures" in text and "FinLit doesn't hold those rates" in text and "Multi Commodity Exchange Of India" not in text
    none = T.topic(MCX)                                    # without a price the answer stands, with no price in it
    assert D.validate(none) == [] and "Near-month futures prices" not in D.to_text(none)
    other = T.topic(MCX, ("free",), {**GOLD, "gold": {"unit": "\u20b9 per 10 kg", "candles": [{"day": "2026-12-24", "close": "1,35,120"}]}})
    assert D.validate(other) == [] and "1,35,120" not in D.to_text(other) and "| Silver |" in D.to_text(other)          # a unit the sum doesn't know is not guessed at


def test_the_yearly_turnover_goes_when_the_report_no_longer_gives_it(monkeypatch):
    held = T.pack.doc
    monkeypatch.setattr(T.pack, "doc", lambda i, view="quick": None if i == T.EXCHANGES else held(i, view))
    doc = T.topic(MCX, ("free",), GOLD)
    assert D.validate(doc) == [] and "99.1%" not in D.to_text(doc) and "India's main exchange for this" in D.to_text(doc)


@pytest.mark.parametrize("q", ["What is MCX's operating margin?", "How were MCX's results?", "What is the MCX share price?", "How do Nifty futures work?", "What are the margins of commodity chemicals makers?",
                               "How is MCX's futures volume?", "How is the turnover of futures on MCX?", "What are MCX futures volumes?", "How are MCX's contracts doing?", "What are the results of MCX in futures?"])
def test_the_exchange_as_a_company_and_other_futures_are_left_alone(q):
    assert T.asked(q) is None


class GW:
    """The company list holds both names the questions are mistaken for."""
    app = None

    def __init__(self):
        self.asked = []

    async def json(self, path, params=None, **k):
        self.asked.append((path, params))
        if path.endswith("search-index"):
            return {"rows": [["TCS", "Tata Consultancy Services Ltd"], ["MCX", "Multi Commodity Exchange Of India Ltd"]]}
        if path == "/api/commodity-prices/history":
            assert params["range"] == "1M"
            return GOLD.get(params["code"])
        raise RuntimeError("not asked")


@pytest.mark.parametrize("levels,tier", PLANS)
@pytest.mark.parametrize("q,says", [(LRS, "A resident individual may send up to US$250,000"), (MCX, "A commodity future is an agreement on MCX")])
async def test_a_tax_and_an_exchange_are_not_taken_for_companies_on_any_plan(q, says, levels, tier):
    gw = GW()
    doc = await S.build(gw, q, None, None, levels, tier)
    assert first(doc).startswith(says) and doc["subject"]["kind"] == "market" and not any(p.startswith("/api/stocks") and not p.endswith("search-index") for p, _ in gw.asked)


# ------------------------------------------------------------------------------------------------ a market share, looked for first
CO = {"symbol": "AAPAINT", "name": "Aa Paints", "short": "Aa Paints", "main": {"held": False}}


def test_not_held_is_said_of_a_market_share_only_when_the_call_was_read_too():
    q = "What is Aa Paints' market share?"
    said = {k: D.to_text(AF.market_share({**CO, "share_said": k}, q)) for k in ("none", "call", "unread")}
    assert said["none"].startswith("FinLit doesn't hold Aa Paints' market share") and all(said[k].startswith("This answer doesn't have Aa Paints' market share") for k in ("call", "unread"))
    assert all("FinLit doesn't hold those counts" not in t and "this answer doesn't have one" in t for t in said.values())
    asks = AF.market_share({**CO, "share_said": "call"}, q)
    assert D.validate(asks) == [] and block(asks, "followups")["items"][0]["text"] == "What did Aa Paints' management say about market share?"


@pytest.mark.parametrize("held,says", [(None, "unread"), ({}, "none"), ({"call": None}, "none"), ({"call": {"pages": ["We grew well.", "Demand was firm."]}}, "none"),
                                        ({"call": {"pages": ["Our market share rose to 52% in the year."]}}, "call"), ({"call": {"pages": ["We hold 14.5% of the market, and our market share is steady."]}}, "call"),
                                        ({"call": {"pages": ["We want more market share. Sales grew 12%."]}}, "none")])
def test_what_the_newest_call_gives_of_a_market_share(held, says):
    assert S._share_said(held) == says


# ------------------------------------------------------------------------------------------------ the promise tracker
def test_the_fixed_reply_names_a_company_s_promises_only_where_they_are_held():
    held, not_held = nodata.reply_for("TCS", claims=True)["text"], nodata.reply_for("TCS")["text"]
    assert "- The company's own guidance from its earnings calls, each point quoted" in held
    assert "The company's own guidance from its earnings calls" not in not_held and "- Where FinLit has read guidance in a company's earnings calls" in not_held


async def test_an_unread_tracker_is_not_taken_for_a_held_promise(caplog):
    class Down:
        def acquire(self):
            raise RuntimeError("down")
    assert await nodata.has_claims(Down(), "TCS") is False and await nodata.has_claims(None, "TCS") is False and await nodata.has_claims(Down(), None) is False
    caplog.set_level("INFO", logger="finlit.ask")
    assert await nodata.has_claims(Down(), "X\nfaked line") is False
    assert "promises are not read (RuntimeError)" in caplog.text and "faked" not in caplog.text          # what the browser sent is never written to the log


# ------------------------------------------------------------------------------------------------ M&M, BAJAJ-AUTO, 360ONE
@pytest.mark.parametrize("sym,key", [("TCS", "tcs"), ("M&M", "m_m"), ("BAJAJ-AUTO", "bajaj_auto"), ("360ONE", "c360one")])
def test_every_symbol_makes_a_cell_s_name(sym, key):
    assert F.cell_key(sym) == key and D.CELL_ID.match(f"{key}.g")


@pytest.mark.parametrize("sym", ["MARUTI", "M&M", "360ONE"])
def test_peers_with_such_symbols_no_longer_cost_the_answer(sym):
    figs = {s: {"as_of": "2026-12-27", "sales_cagr": g, "market_cap": 1000.0 + g, "pe": 20.0 + g} for s, g in (("MARUTI", 12.0), ("M&M", 15.0), ("BAJAJ-AUTO", 9.0), ("360ONE", 7.0))}
    who = {"symbol": sym, "name": "The Company Ltd", "short": "The Company", "fin": {}, "peers": {"symbols": list(figs), "figures": figs}, "names": {"MARUTI": "Maruti Suzuki", "M&M": "Mahindra & Mahindra", "BAJAJ-AUTO": "Bajaj Auto", "360ONE": "One Wealth"}}
    doc = P.gaining(who)
    assert doc is not None and D.validate(doc) == []


# ------------------------------------------------------------------------------------------------ names with a digit: 360 One Wam, 3M India
LIST = {"360ONE": "360 One Wam Ltd", "3MINDIA": "3M India Ltd", "20MICRONS": "20 Microns Ltd", "MARUTI": "Maruti Suzuki India Ltd", "DIXON": "Dixon Technologies (India) Limited"}


@pytest.fixture
def listed():
    before = dict(D._DIGIT_NAMES)
    D.know_names(LIST)
    yield
    D._DIGIT_NAMES.clear()
    D._DIGIT_NAMES.update(before)


def _said(line, sym="3MINDIA", links=None, kind="company"):
    return {"v": 1, "type": "figure", "subject": {"kind": kind, "id": sym, "name": "x"}, "private": False, "cells": {}, **({"links": links} if links else {}),
            "blocks": [{"kind": "verdict", "text": line}, {"kind": "scope", "text": "As FinLit holds it."}]}


def _typed(doc):
    return [p for p in D.validate(doc) if "is typed" in p]


@pytest.mark.parametrize("doc", [_said("3M India makes tapes."), _said("3M India's sales grew."), _said("3M India Ltd makes tapes."), _said("360 One Wam manages money.", "360ONE"),
                                 _said("Maruti Suzuki is larger than 3M India.", "MARUTI", {"3M India": "/stocks/3MINDIA"}), _said("3M India and 360 One Wam differ.", "3MINDIA,360ONE", kind="companies")])
def test_a_company_in_the_document_may_be_named_in_full(listed, doc):
    assert _typed(doc) == []


@pytest.mark.parametrize("doc,fig", [(_said("It earned 360 crore.", "360ONE"), "360"), (_said("360 One Wam earned 360 crore.", "360ONE"), "360"), (_said("3M grew.", "MARUTI"), "3"), (_said("3M grew."), "3"),
                                     (_said("It has 3 plants in India."), "3"), (_said("3M India grew.", "MARUTI"), "3"), (_said("3M India grew 12%."), "12%"), (_said("20 Microns grew."), "20"),
                                     (_said("It sold 13M India units."), "13"), (_said("It sold 1.3M India units."), "1.3"), (_said("It had 3M Indian users."), "3"), (_said("3M India grew.", "3MINDIA", kind="market"), "3")])
def test_a_figure_beside_such_a_name_or_a_company_not_in_the_document_is_still_caught(listed, doc, fig):
    assert _typed(doc) == [f"verdict text: the figure {fig} is typed, not a cell"]


async def test_the_names_come_from_the_company_list_itself(listed, monkeypatch):
    class Rows:
        async def json(self, path, params=None, **k):
            return {"rows": [[s, n] for s, n in LIST.items()]}
    monkeypatch.setattr(companies, "_cache", {"at": 0.0, "names": [], "symbols": set(), "codes": {}})
    D._DIGIT_NAMES.clear()
    await companies.load(Rows())
    assert D._DIGIT_NAMES == {"360ONE": ("360 One Wam Ltd", "360 One Wam"), "3MINDIA": ("3M India Ltd", "3M India"), "20MICRONS": ("20 Microns Ltd", "20 Microns")}
    assert S._name(None, "3MINDIA", "3M India Ltd") == "3M India" and S._name(None, "DIXON", LIST["DIXON"]) == "Dixon Technologies"


def test_a_peers_answer_that_names_one_is_sent(listed):
    figs = {s: {"as_of": "2026-12-27", "sales_cagr": g, "market_cap": 1000.0 + g} for s, g in (("360ONE", 12.0), ("MARUTI", 15.0), ("3MINDIA", 9.0), ("DIXON", 7.0))}
    who = {"symbol": "360ONE", "name": "360 One Wam", "short": "360 One Wam", "fin": {}, "peers": {"symbols": list(figs), "figures": figs}, "names": {s: D.shown_name(LIST[s]) for s in figs}}
    doc = P.gaining(who)
    assert D.validate(doc) == [] and first(doc).startswith("360 One Wam's sales have grown")
    D.know_names({})
    assert D.validate(doc) != []


# ------------------------------------------------------------------------------------------------ on a real database
from test_integration import store  # noqa: E402,F401


@pytest.mark.integration
async def test_a_company_with_a_claim_is_told_apart_from_one_without(store):  # noqa: F811
    async with store.pool.acquire() as c:
        await c.execute("INSERT INTO promise_claims (symbol, link, filed, page, point, quote, section, verdict, rules) VALUES ('CLAIMTEST', 'https://example.test/c.pdf', '2026-10-20', 1, 'x', 'x', 'guidance', 'not measured', 'test')")
    try:
        assert await nodata.has_claims(store.pool, "CLAIMTEST") is True and await nodata.has_claims(store.pool, "NOSUCH") is False
    finally:
        async with store.pool.acquire() as c:
            await c.execute("DELETE FROM promise_claims WHERE symbol = 'CLAIMTEST'")
