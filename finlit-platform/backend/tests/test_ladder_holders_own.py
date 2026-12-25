"""OWN-AI single (the coordinator's queue, 23 Dec 2026): with no model, "What is the promoter holding, and how much of it is pledged?" (COM-30) on a
company's page is read from FinLit's ownership records (/api/stocks/<SYM>/ownership-insights): the latest quarter's shareholding by holder with
its change over a year, and the share of promoters' shares pledged from the filing's ownership structure; described, never judged."""
from __future__ import annotations

import pytest

from finlit import ownership_insights as oi
from finlit.ask import ladder
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)
from test_ownership_insights import own_body, premium_of

COM30 = "What is the promoter holding, and how much of it is pledged?"


@pytest.mark.parametrize("q, pledge", [(COM30, True), ("Who owns Titan?", False), ("What is the shareholding pattern now?", False),
                                       ("Has FII holding changed this year?", False), ("Are promoter shares pledged?", True)])
def test_who_owns_one_company_reads_its_ownership_records(q, pledge):
    assert ladder.holders_ask(q, ["TITAN"]) == {"symbol": "TITAN", "pledge": pledge}


@pytest.mark.parametrize("q, who", [
    (COM30, []), (COM30, ["TITAN", "TCS"]),                                                       # no company, or two
    ("What is the minimum public shareholding rule, and who is exempt?", ["TITAN"]),              # REG-08: the rule
    ("What is the short-selling and pledge-margin framework in India?", ["TITAN"]),               # TRD-22: the framework
    ("What is a pledge of shares?", ["TITAN"]), ("Why did promoters cut their stake?", ["TITAN"]),
    ("Should I worry about promoter pledging?", ["TITAN"]), ("Compare promoter holding with peers", ["TITAN"]),
    ("Nifty 50 stocks where promoter holding rose 2 pts", ["TITAN"]),                             # the index screen's
])
def test_no_company_two_the_rules_a_framework_a_meaning_a_reason_advice_a_comparison_or_a_screen_does_not(q, who):
    assert ladder.holders_ask(q, who) is None


def view(pledged=True):
    extra = oi.extra_from_premium("RELIANCE", own_body(), premium_of())
    v = oi.build_view("RELIANCE", own_body(), extra if pledged else None)
    return oi.finish(v, "ok" if pledged else "missing", None if pledged else oi.REASON_NONE, extra if pledged else None)


def test_lines_give_each_holder_with_its_change_over_a_year_and_the_pledge():
    got = ladder.holders_lines({"symbol": "RELIANCE", "pledge": True}, view())
    assert got[0] == ("- Who owns RELIANCE, from its shareholding filing for the quarter to Sep 2026 (FinLit's ownership records, "
                      "finlitventures.com/stocks/RELIANCE#ownership); changes are against Sep 2025:")
    assert got[1:6] == ["- Promoters: 50.44% of shares (+0.43 percentage points in a year).",
                        "- Domestic institutions: 21.72% of shares (+1.39 percentage points in a year).",
                        "- Foreign institutions: 16.67% of shares (-1.98 percentage points in a year).",
                        "- Retail & others: 11.07% of shares (+0.16 percentage points in a year).",
                        "- Government: 0.09% of shares (no change in a year)."]
    assert got[6].startswith("- Pledged: 0.00% of the promoters' shares are pledged as loan collateral, from the filing's ownership structure")


def test_no_pledge_on_file_says_why_and_no_records_is_the_uncounted_reply():
    got = ladder.holders_lines({"symbol": "RELIANCE", "pledge": True}, view(pledged=False))
    assert got[-1] == ("- Pledged: FinLit's ownership records hold no promoter pledge figure for RELIANCE (The data provider has no shareholder, "
                       "pledge, share-count or lock-in figures for this company); nothing is guessed.")
    assert not any("Pledged" in x for x in ladder.holders_lines({"symbol": "RELIANCE", "pledge": False}, view(pledged=False)))
    none = ladder.holders_lines({"symbol": "ZZNONE", "pledge": True}, None)
    assert none == ["- FinLit's ownership records hold no shareholding pattern for ZZNONE; nothing is guessed (finlitventures.com/stocks/ZZNONE#ownership)."]
    assert ladder._NOT_HELD_LINE.match(none[0])


# ------------------------------------------------------------------------------------------------ the whole route, as a member
@pg
async def test_a_member_on_a_company_page_asking_com30_gets_its_holders_and_pledge(app, ingested):  # noqa: F811
    st = app.state.store
    extra = oi.extra_from_premium("RELIANCE", own_body(), premium_of())
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM ownership_insights WHERE symbol = 'RELIANCE'")
        await oi.save_row(conn, "RELIANCE", "consolidated", oi.build_view("RELIANCE", own_body(), extra), extra, "ok", None, premium_ok=True, tried=True)
    m = await signed_in(app, "holders-gold@example.com", plan="gold")
    r, ev = await ask(m, COM30, symbol="RELIANCE")
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert r.status_code == 200 and ev[-1][1]["fallback"] == "data", text[:1500]
    assert "- Who owns RELIANCE, from its shareholding filing" in text and "- Promoters: " in text and "% of shares (" in text, text[:2000]
    assert "of the promoters' shares are pledged as loan collateral" in text, text[:2000]


@pytest.mark.parametrize("q, off", [
    (COM30, False), ("Are promoter shares pledged?", False), ("What is the shareholding pattern now?", False),   # the page company's figure
    ("What is the minimum public shareholding rule, and who is exempt?", True),                              # REG-08: the rule
    ("What is the short-selling and pledge-margin framework in India?", True), ("What is a pledge?", True),
    ("Which companies have the highest promoter holding?", True), ("Nifty 50 stocks where promoter holding rose 2 pts", True),
])
def test_a_companys_own_ownership_figure_keeps_the_page_company_a_rule_a_meaning_or_a_group_does_not(q, off):
    from finlit.ask import routing
    assert routing.off_company(q) is off
