"""M9 Q16 (the owner's 25 Dec member run): "What do promoter pledging and promoter selling tell an investor? Give recent Indian examples with
dates." got the "nothing held" fallback. The pledge card (ask/pledgecard.py), worded as the coordinator set it: the answer first, as description,
cited (what a pledge shows, and why a rising pledged share is widely watched; what a sale shows, with no reason read in); the definitions second;
then the latest promoter pledges, releases, invocations and sales from FinLit's insider filings, newest first, each with its date, the category as
filed (never a person's name), the holding before and after and the filing; sales without inter-se transfers, gifts or off-market moves; what is not
held said (the SAST encumbrance disclosures). The route's filter is applied in SQL before the limit. Made-up filings."""
from __future__ import annotations

import re

import pytest

from finlit.ask import answershape as A, cards, companies as C, pledgecard as P
from finlit.insider import api as IA, forms
from test_ask import FakeGateway

Q16 = "What do promoter pledging and promoter selling tell an investor? Give recent Indian examples with dates."
WORDINGS = [Q16, "What does it mean when promoters pledge their shares? Show some examples.",
            "Explain promoter pledging and promoter selling with examples from India",
            "Why do investors watch promoter pledges and promoter sales?",
            "Promoter share pledging aur promoter selling ka kya matlab hai? Examples do",
            "What does a promoter pledge tell you about a company, with cases?"]


def _r(i, sym, how, filed, mode=None, cat="promoter_group", person="A Person"):
    return {"id": i, "symbol": sym, "company": f"Company {i} Ltd", "person": person, "category": cat, "promoter": True, "direction": "disposed",
            "how": how, "mode": mode, "shares": 125000 * i, "beforePct": 12.5, "afterPct": 12.1, "filed": filed,
            "link": f"https://nsearchives.nseindia.com/corporate/{sym}_{i}.pdf"}


PLEDGES = [_r(1, "AAA", "pledge", "2026-12-21"), _r(2, "BBB", "invocation", "2026-12-18", cat="promoter"),
           _r(3, "CCC", "pledge_release", "2026-12-12"), _r(4, "DDD", "pledge", "2026-11-30"), _r(5, "EEE", "pledge", "2026-11-02")]
SALES = [_r(6, "FFF", "sale", "2026-12-20", "on market"), _r(7, "GGG", "sale", "2026-12-05", "on market"), _r(8, "HHH", "sale", "2026-10-01")]


class GW(FakeGateway):
    def __init__(self, pledges=PLEDGES, sales=SALES):
        super().__init__({"/api/stocks/search-index": {"rows": [["ITC", "ITC Ltd"], ["ADANIENT", "Adani Enterprises Ltd"]]}})
        self.pledges, self.sales, self.calls = pledges, sales, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        from finlit.ask.tools import ToolError
        if path == "/api/insider":
            self.calls.append(dict(params or {}))
            rows = self.sales if params.get("how") == "sale" else self.pledges
            if rows is None:
                raise ToolError("The insider filings could not be read just now.")
            return {"rows": rows[:int(params.get("limit", 50))]}
        return await super().json(path, params, method=method, body=body, subject=subject)


@pytest.fixture(autouse=True)
def _fresh():
    C._cache.update(at=0.0, names=[], symbols=set())
    yield
    C._cache.update(at=0.0, names=[], symbols=set())


@pytest.mark.parametrize("q", WORDINGS)
def test_the_owners_wording_and_five_others_are_read(q):
    assert P.asks_pledges(q)


@pytest.mark.parametrize("q", ["What is a promoter pledge?", "Which Nifty 50 stocks have the highest promoter pledge?",
                               "How much of the promoter holding is pledged?", "Should I sell stocks where promoters pledge shares?",
                               "Will promoter pledges rise next year?"])
def test_a_definition_a_screen_a_figure_advice_and_a_forecast_are_not_this_card(q):
    assert not P.asks_pledges(q)


def test_on_a_company_page_only_an_ask_for_cases_or_for_investors_is_this_card():
    assert not P.asks_pledges("What does the pledge show?", "ITC")
    assert P.asks_pledges("What do promoter pledges tell investors?", "ITC")


@pytest.mark.parametrize("q", WORDINGS)
async def test_the_answer_first_then_definitions_then_the_cases_each_dated(q):
    gw = GW()
    c = await P.pledge_card(gw, q)
    lines = c["text"].splitlines()
    assert lines[0].startswith("What a pledge shows: part of the promoters' holding is security for a loan, and a fall in price can lead lenders "
                               "to sell it, which can push the price down further [FinLit Glossary: Promoter holding and promoter pledge]. That is "
                               "why a rising pledged share is widely watched.")
    assert lines[1].startswith("- What a sale shows: who sold, how much and when, as filed with the exchange. The filing does not give the reason")
    assert lines[2].startswith("- Promoter holding is the share of the company the promoter group owns. A pledge is when promoters use their shares "
                               "as security for a loan.")
    assert any(l.startswith("- Promoter: The founders, family or parent company") for l in lines)
    head = next(i for i, l in enumerate(lines) if l.startswith("The latest 6 promoter pledges"))
    assert "newest first (filed 30 Nov 2026 to 21 Dec 2026):" in lines[head]
    assert lines[head + 1] == "| Filed | Company | Who (as filed) | What | Shares | Holding before → after | Filing |"
    rows = lines[head + 3:head + 9]
    assert rows[0] == "| 21 Dec 2026 | Company 1 Ltd (AAA) | Promoter group | Pledge | 125,000 | 12.50% → 12.10% | [filing](https://nsearchives.nseindia.com/corporate/AAA_1.pdf) |"
    assert any("| Promoter | Pledge invocation |" in r for r in rows) and any("| Pledge release |" in r for r in rows)
    assert any("| Sale (on market) |" in r for r in rows)
    assert "A Person" not in c["text"]                                  # the category as filed, never a person's name
    assert all(re.match(r"^\| \d{1,2} [A-Z][a-z]{2} \d{4} \|", r) for r in rows)
    src = lines[head + 9]
    assert src.startswith("Source: FinLit insider filings") and "inter-se transfers, gifts and off-market moves" in src
    assert "does not hold the separate SAST encumbrance disclosures (Regulation 31)" in src
    assert any(l.startswith("- Pledge invocation: ") and "[FinLit Glossary: Pledge re-invocation]" in l for l in lines)
    low = c["text"].lower()
    for w in ("recent", "classic warning", "deserves questions", "should", "red flag", "buy ", "safe"):
        assert w not in low, w
    assert gw.calls[0] == {"promoter": "true", "how": "pledge,pledge_release,invocation", "limit": "6"}
    assert gw.calls[1] == {"promoter": "true", "how": "sale", "not_mode": "off market,inter-se transfer,gift", "limit": "6"}
    assert c["kind"] == "pledges" and c["shared"] is False
    assert A.problems(c["text"], ["What is a pledge invocation?", "Which companies?"], q) == []


def test_six_with_both_kinds_four_of_one_at_most_while_the_other_has_more():
    got = P.pick(PLEDGES, SALES)
    assert len(got) == 6
    assert sum(r["how"] != "sale" for r in got) == 4 and sum(r["how"] == "sale" for r in got) == 2
    assert [r["filed"] for r in got] == sorted([r["filed"] for r in got], reverse=True)
    assert len(P.pick(PLEDGES, [])) == 5 and len(P.pick(PLEDGES[:1], SALES)) == 4
    assert sum(r["how"] == "sale" for r in P.pick(PLEDGES[:1], SALES + [_r(9, "III", "sale", "2026-09-01")] * 3)) == 5


async def test_fewer_than_six_held_say_so_with_their_dates():
    c = await P.pledge_card(GW(PLEDGES[:2], []), Q16)
    head = next(l for l in c["text"].splitlines() if l.startswith("The latest 2"))
    assert "(filed 18 Dec 2026 to 21 Dec 2026); only 2 are held:" in head


async def test_none_held_is_said_and_a_company_named_is_not_this_card():
    c = await P.pledge_card(GW([], []), Q16)
    assert "- No promoter pledge, pledge release, pledge invocation or sale is in FinLit's insider filings yet. [FinLit insider filings]" in c["text"]
    assert await P.pledge_card(GW(), "What does the promoter pledge at Adani Enterprises tell investors?") is None


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Store:
    redis, pool = _Redis(), None


@pytest.mark.parametrize("explain", ["off", "on"])
@pytest.mark.parametrize("q", WORDINGS)
async def test_the_card_chain_answers_each_wording_with_it(monkeypatch, q, explain):
    monkeypatch.setenv("ASK_CARDS", "on")
    monkeypatch.setenv("ASK_EXPLAIN", explain)
    got = await cards.card_for(_Store(), GW(), q, ["free"])
    assert got is not None and got["kind"] == "pledges", q


def test_the_route_filter_knows_its_values_and_refuses_others():
    assert IA._list("pledge,Pledge_Release, sale", forms.HOWS) == ["pledge", "pledge_release", "sale"]
    assert IA._list("off market,esop", forms.MODES) == ["off market", "ESOP"]
    assert IA._list("", forms.HOWS) is None and IA._list(None, forms.HOWS) is None
    with pytest.raises(ValueError):
        IA._list("pledge,drop table", forms.HOWS)
    assert "LIMIT $4" in IA.LATEST_SQL and IA.LATEST_SQL.index("WHERE") < IA.LATEST_SQL.index("LIMIT")   # filtered before the limit


async def test_a_failed_read_is_said_and_never_counted_as_none():
    c = await P.pledge_card(GW(PLEDGES, None), Q16)                 # the sales could not be read
    lines = c["text"].splitlines()
    assert ("- FinLit's insider filings could not be read just now for promoter sales, so they are not shown. [FinLit insider filings]") in lines
    head = next(l for l in lines if l.startswith("The latest "))
    assert head.startswith("The latest 5 promoter pledges, releases and invocations in FinLit's insider filings, newest first")
    assert "sale" not in head and "| Sale" not in c["text"]
    c = await P.pledge_card(GW(None, []), Q16)                      # the pledges could not be read, no sale held
    text = c["text"]
    assert "could not be read just now for promoter pledges, releases and invocations" in text
    assert "- No promoter sales are in FinLit's insider filings yet. [FinLit insider filings]" in text
    assert "No promoter pledge, pledge release, pledge invocation or sale" not in text          # "none" only when both were read
    assert await P.pledge_card(GW(None, None), Q16) is None


def test_a_sale_with_no_mode_stated_is_shown_as_such_and_the_source_line_says_so():
    p = P.card_parts([_r(8, "HHH", "sale", "2026-10-01")], cards.glossary_index())
    assert any("| Sale (mode not stated) |" in l for l in p.table)
    assert any("a sale whose filing states no mode is shown as such" in l for l in p.table)


def test_the_screen_follow_up_is_one_the_shareholding_screen_answers():
    from finlit import holdings_screen as H
    from finlit.ask import ladder as L
    got = L.ownership_ask(P.FOLLOW_SCREEN)
    assert got == {"index": "NIFTY500", "show": "pledge", "where": "pledge>5"}
    assert H.parse_where(got["where"]) == [{"holder": "pledge", "on": "change", "op": ">", "value": 5.0}]
    assert not P.asks_pledges(P.FOLLOW_SCREEN)                       # the follow-up goes to the screen, not back to this card


# The whole-phrase probe (26 Dec 2026): "promoter" is required; the member's own, a gold, margin or fund pledge, and another country are not
# this card.
@pytest.mark.parametrize("q", ["What does my pledge of shares for a loan tell the bank?", "What does pledging gold for a loan mean? Examples?",
                               "What does a mutual fund's pledge tell investors? Examples", "What does pledging shares for margin tell a broker? examples",
                               "What does promoter pledging tell investors in US companies?", "What does a pledge release tell investors? Examples",
                               "What does promoter pledging of gold tell investors? Examples"])
def test_the_probes_wrong_takes_are_declined(q):
    assert not P.asks_pledges(q)


def test_a_promoters_margin_pledge_is_still_this_card():
    assert P.asks_pledges("What does promoter pledging for a margin loan tell investors? Examples")


# The coordinator's probe (26 Dec 2026): "how is it calculated" is the Glossary's, never this card's cases; a reversed ranking is a list ask
@pytest.mark.parametrize("q", ["Explain how a promoter pledge is calculated", "Explain how promoter pledging is worked out for investors",
                               "What is the formula a promoter pledge tells investors about?", "Which promoters pledged the least, and what does it tell?",
                               "Explain the lowest promoter pledges"])
def test_a_calculation_or_a_reversed_ranking_is_not_this_card(q):
    assert not P.asks_pledges(q)


def test_the_unknown_values_are_named_from_the_query_itself_never_from_an_exception():
    # CodeQL (py/stack-trace-exposure): the 400 reply is built from the unknown values the visitor sent, not from an exception's text
    assert IA._unknown("pledge,drop table, Sale ,nonsense", forms.HOWS) == ["drop table", "nonsense"]
    assert IA._unknown(None, forms.HOWS) == [] and IA._unknown("off market,ESOP", forms.MODES) == []
    import inspect
    src = inspect.getsource(IA.latest)
    assert not re.search(r"^ +except\b", src, re.M) and "str(e)" not in src and "{e}" not in src     # no except clause feeds the reply


def test_the_400_reply_keeps_each_unknown_value_short_and_lists_a_few():
    # the coordinator (26 Dec 2026): only the values the visitor sent, each cut short in the reply
    long = "x" * 150
    assert IA._bad_text([long]) == "x" * IA.BAD_CUT + "…"
    assert IA._bad_text(["a", "b", "c", "d", "e", "f", "g"]) == "a, b, c, d, e and 2 more"
    assert IA._bad_text(["nonsense", "teleport"]) == "nonsense, teleport"
