"""OWN-AI (run 6 of the answer check, 23 Dec 2026, the coordinator's B9): with no model, "Which companies raised money through QIPs and block
deals this quarter?" (DEA-17) is answered from FinLit's NSE deals data and the exchange filings it stores: block deals labelled as trades
between holders, never money a company raised; QIPs in the company's own filing words; either store empty said so by name; a term question
or one with no period never read."""
from __future__ import annotations

from datetime import date

from finlit.ask import ladder
from test_ask_563 import Gw

DEA_17 = "Which companies raised money through QIPs and block deals this quarter?"
DAY = date(2026, 12, 23)
DEAL = {"day": "2026-11-18", "kind": "block", "symbol": "ABCL", "name": "ABC Ltd", "client": "XYZ Fund", "side": "BUY", "qty": 2500000,
        "price": 412.5, "valueCr": 103.13, "pctEquity": 1.2}
QIP = {"date": "2026-11-02T18:20:00+05:30", "symbol": "DEFL", "company": "DEF Ltd", "category": "Qualified Institutional Placement",
       "title": "DEF Ltd closes QIP issue of Rs 1,500 crore", "link": "https://nsearchives.example/def.pdf", "kind": "news"}
OLD_QIP = dict(QIP, date="2026-08-14T10:00:00+05:30", title="DEF Ltd opens QIP")
OTHER = dict(QIP, category="Board Meeting", title="DEF Ltd board meeting on dividend")


def test_what_is_asked_and_what_is_not():
    assert ladder.deals_ask(DEA_17, DAY) == {"qip": True, "deals": "block", "since": date(2026, 10, 1), "days": 84,
                                            "period": "this quarter (since 1 Oct 2026)"}
    for q in ("What is a QIP, and why do companies use it instead of a rights issue?",
              "How are PE funds exiting Indian investments: IPOs, block deals or sales to strategics?"):
        assert ladder.deals_ask(q, DAY) is None, q


def test_block_deals_are_trades_between_holders_and_qips_are_the_companys_own_words():
    ask = ladder.deals_ask(DEA_17, DAY)
    lines = ladder.deals_lines(ask, {"deals": [DEAL]}, {"items": [QIP, OLD_QIP, OTHER]})
    assert lines[0].endswith("These are trades of existing shares between holders, not money the company raised:")
    assert lines[1] == "- 2026-11-18: ABC Ltd (ABCL), XYZ Fund buy 2,500,000 shares at ₹412.5, ₹103 Cr, 1.2% of its equity."
    assert lines[2].startswith("- Exchange filings about a QIP this quarter (since 1 Oct 2026), from FinLit's News & filings")
    assert lines[3:] == ['- 2026-11-02: DEF Ltd (DEFL): "DEF Ltd closes QIP issue of Rs 1,500 crore" (https://nsearchives.example/def.pdf).']


def test_each_empty_store_is_said_by_name_and_an_unread_one_as_not_read_right_now():
    ask = ladder.deals_ask(DEA_17, DAY)
    assert ladder.deals_lines(ask, {"deals": []}, {"items": [OLD_QIP]}) == [
        "- FinLit's deals data holds no block deals this quarter (since 1 Oct 2026); nothing is guessed (finlitventures.com/markets/block-bulk-deals).",
        "- FinLit's News & filings holds no exchange filing about a QIP this quarter (since 1 Oct 2026); nothing is guessed (finlitventures.com/news)."]
    assert ladder.deals_lines(ask, None, None) == [
        "- FinLit could not read its deals data right now, so no deal is listed; nothing is guessed. Ask again in a few minutes.",
        "- FinLit could not read its News & filings right now, so no QIP filing is listed; nothing is guessed. Ask again in a few minutes."]


async def test_with_no_model_dea_17_is_answered_from_the_deals_and_the_filings_first():
    today = date.today()                                       # the deal and the filing are of this quarter, whichever day the test runs
    since = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
    deal, qip = dict(DEAL, day=since.isoformat()), dict(QIP, date=f"{since.isoformat()}T18:20:00+05:30")
    gw = Gw({"/api/deals": {"rows": [deal], "coverage": {"first_day": "2024-01-01", "last_day": today.isoformat()}}, "/api/feed": {"items": [qip]},
             "/api/learn/pieces": {"pieces": []}})
    got = await ladder.no_model(gw, DEA_17, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"]
    assert "ABC Ltd (ABCL), XYZ Fund buy 2,500,000 shares" in got["text"] and "DEF Ltd closes QIP issue" in got["text"]
    assert ("/api/deals", {"days": (today - since).days + 1, "kind": "block",
            "sort": "value", "size": 8}) in gw.calls
