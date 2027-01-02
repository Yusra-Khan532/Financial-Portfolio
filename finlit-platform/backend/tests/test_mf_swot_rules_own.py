"""OWN-AI (the coordinator, 24 Dec 2026): the mf-swot job's own AI mode ("mf_swot") and its no-model way. Since 22 Dec the global switch
ai_outside is off and the job ran under no feature of its own, so every fund's model call was refused at the network guard and counted as a
failed try: no new card, and each fund given up after MAX_TRIES. In local mode (or with no key) the rules write the four blocks from the same
input, through the same guard; off writes nothing; a model's card for the same data is never overwritten by the rules."""
from __future__ import annotations

import time

import pytest

from finlit import ai_modes, mf_ai_swot as S
from tests.test_mf import amfi_client, loaded, needs_db, store  # noqa: F401  (fixtures)
from tests.test_mf_ai_swot_751 import FACTS, PEERS, PLAIN, PORTFOLIO, ROW, Fake, data


@pytest.fixture(autouse=True)
def fresh_modes():
    ai_modes.reset()
    yield
    ai_modes.reset()


def _modes(outside: bool, **modes: str) -> None:
    ai_modes._state.update(outside=outside, modes=modes, loaded=True, at=time.monotonic())


def test_the_job_has_its_own_mode_and_follows_the_switch():
    assert "mf_swot" in ai_modes.FEATURES and S.run.__ai_feature__ == "mf_swot"
    assert ai_modes.mode_of("mf_swot") == "local"                     # the switch off (since 22 Dec 2026): the rules write
    _modes(True)
    assert ai_modes.mode_of("mf_swot") == "outside"
    _modes(True, mf_swot="off")
    assert ai_modes.mode_of("mf_swot") == "off"


def test_the_rules_write_the_four_blocks_from_the_page_s_own_figures():
    got = S.rule_lines(data())
    assert got == {"s": ["Three-year return 15.68% a year, above the 14.02% similar-fund median", "Largest 3-year month-end fall 11.25%, smaller than the similar-fund median"],
                   "w": ["Five-year return 14.20% a year, below the 15.10% similar-fund median", "Expense ratio 0.71%, above the 0.69% similar-fund median"],
                   "o": ["A record of returns over five years", "Holdings spread over 52 securities"],
                   "t": ["Financial Services makes up 31.20% of the portfolio", "Largest fall of 18.40% from a peak"]}
    kept, problems = S.guard(got, data())
    assert kept == got and problems == []                               # every line passes the model's own guard: no advice, no new figure


def test_a_cheaper_more_concentrated_fund_reads_the_other_way():
    peers = {**PEERS, "ter": 0.95, "r3y": 16.0}
    pf = {**PORTFOLIO, "summary": {**PORTFOLIO["summary"], "top10Pct": 61.5, "count": 18}}
    facts = {**FACTS, "facts": {**FACTS["facts"], "exitLoad": {"value": "1% if redeemed within 1 year"}}}
    got = S.rule_lines(S.build_input(ROW, facts, pf, peers))
    assert "Expense ratio 0.71%, below the 0.95% similar-fund median" in got["s"]
    assert got["o"] == ["A record of returns over five years", "A low cost: expense ratio 0.71% for this plan"]   # the cost last: Strengths states it too
    assert got["w"][0] == "Three-year return 15.68% a year, below the 16.00% similar-fund median"
    assert got["t"][0] == "Top 10 holdings make up 61.50% of the fund"
    assert all(len(v) <= S.PER_BLOCK for v in got.values()) and S.guard(got, S.build_input(ROW, facts, pf, peers))[1] == []


def test_with_too_few_figures_the_rules_write_no_card_and_say_why():
    bare = {k: ROW[k] for k in ("code", "name", "amc", "category", "plan", "metrics_date")}          # a new fund: its 1-year return alone
    status, body, checks, micro = S.write_by_rules(S.build_input({**bare, "r1y": -2.5}, None, None, None))
    assert status == "failed" and body is None and micro == 0 and checks["reason"] == "the figures fill no line in Strengths, Opportunities, Threats" and checks["by"] == S.RULES


def test_a_rules_card_says_how_it_was_written():
    status, body, checks, micro = S.write_by_rules(data())
    assert status == "ok" and micro == 0 and body["by"] == S.RULES and body["asOf"] == "2026-12-17"
    assert S.view({"body": body})["footer"] == S.RULES_FOOTER == "Written by FinLit's rules from fund data. Information only, not investment advice."
    assert S.view({"body": body})["title"] == "Fund summary - SWOT"            # no model wrote it: it is not called an AI summary
    by_model = S.view({"body": {**body, "by": None}})
    assert by_model["footer"] == S.FOOTER and by_model["title"] == "AI summary - SWOT"


@needs_db
async def test_the_job_keeps_running_in_local_mode_and_never_overwrites_the_model_s_card(loaded):  # noqa: F811
    async with loaded.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_ai_swot")
    fake = Fake(PLAIN)
    local = await S.run(loaded, "key", client=fake, env={})                     # the switch off: the rules, no model call, no cost
    assert local["mode"] == "local" and local["model"] == S.RULES and len(fake.calls) == 0 and local["costUsd"] == 0
    assert local["written"] + local["failed"] > 0 and local["written"] > 0, local.get("failedBecause")
    async with loaded.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM mf_ai_swot WHERE model <> $1", S.RULES) == 0
    again = await S.run(loaded, "key", client=fake, env={})
    assert again["written"] == again["failed"] == 0 and again["current"] == local["written"] + local["failed"]   # a failed fund waits a day

    _modes(True)                                                                # outside: the model writes over the rules' cards
    model = await S.run(loaded, "key", client=fake, env={})
    assert model["model"] == "claude-haiku-5-5" and model["written"] >= local["written"] and len(fake.calls) == model["written"]
    _modes(False)                                                               # back to local: the model's cards are current, kept
    kept = await S.run(loaded, "key", client=fake, env={})
    assert kept["written"] == 0 and len(fake.calls) == model["written"]

    _modes(True, mf_swot="off")
    off = await S.run(loaded, "key", client=fake, env={})
    assert off["status"] == "skipped" and off["written"] == 0 and len(fake.calls) == model["written"]


def test_with_no_similar_fund_median_the_figures_alone_fill_the_card():
    d = S.build_input(ROW, FACTS, PORTFOLIO, None)                    # a category with too few funds: no median on the page
    got = S.rule_lines(d)
    assert got["s"] == ["Five-year return of 14.20% a year", "A large fund: ₹35,000 crore under management"]
    assert got["w"] == ["Largest fall of 18.40% from a peak"] and "Largest fall of 18.40% from a peak" not in got["t"]
    assert all(got[k] for k in S.BLOCKS) and S.guard(got, d)[1] == []
    neg = S.build_input({**ROW, "r1y": -6.5}, {**FACTS, "facts": {**FACTS["facts"], "aum": {"value": "₹320 crore"}, "terDirect": {"value": "1.85%"}}}, PORTFOLIO, None)
    got = S.rule_lines(neg)
    assert got["w"] == ["Expense ratio of 1.85% for this plan", "One-year return of -6.50%"]
    assert "A small fund: ₹320 crore under management" in S.rule_lines({**neg, "risk": {}})["t"] and S.guard(got, neg)[1] == []


def test_figures_are_read_as_the_site_prints_them():
    """AMFI's expense ratio is stored as "0.68% a year" (seen live, 2 Jan 2027): with the unit read as part of the number no cost line was written."""
    assert [S._num(x) for x in ("0.68% a year", "-31.20%", "₹1,47,064 crore", 52, None, "", "Nil")] == [0.68, -31.2, 147064.0, 52.0, None, None, None]
    d = S.build_input(ROW, {**FACTS, "facts": {**FACTS["facts"], "terDirect": {"value": "0.68% a year"}}}, PORTFOLIO, PEERS)
    assert "Expense ratio 0.68% a year, below the 0.69% similar-fund median" in S.rule_lines(d)["s"]


@pytest.mark.parametrize("text, loaded_", [
    ("Nil", False), ("NIL-If units purchased or switched in from another scheme of the Fund", False), ("0%", False), ("0.00%", False),
    ("Entry: Nil; Exit: Nil", False), ("Please refer Scheme Information Document (SID)", False), ("Not Applicable", False), ("No exit load", False),
    ("Under Compulsory Lock-in: No exit load post lock-in period", False), ("Nil, if units are redeemed up to 12% of the original cost", False), (None, False),
    ("0.5% if redeemed within 30 days", True), ("0.0070% on day 1", True), ("1% - If redeemed/switched out within 180 days", True),
    ("Holding Period: < 12 months: 1% >= 12 months: Nil", True), ("If redeemed before child attains 18 years of age, Exit load is 1%.", True),
    ("10% of the units may be redeemed without any exit load. Any redemption in excess: 2.00 % on or before 365 days", True)])
def test_an_exit_load_is_stated_only_when_its_text_names_one(text, loaded_):
    """The texts are AMFI's, from live funds."""
    assert S.has_exit_load(text) is loaded_


def test_a_meaningless_figure_is_not_stated():
    def t(top10, fall="0.00"):
        pf = {**PORTFOLIO, "summary": {**PORTFOLIO["summary"], "top10Pct": top10}}
        return S.rule_lines(S.build_input({**ROW, "mdd": float(fall), "mdd3y_m": float(fall)}, FACTS, pf, PEERS))
    for top10 in (0.0, 109.51):                                            # a disclosure read short, a fund with borrowings
        assert not [x for v in t(top10).values() for x in v if "Top 10" in x]
    assert not [x for v in t(45).values() for x in v if "0.00%" in x]


def test_one_return_is_never_both_a_strength_and_a_weakness():
    peers = {**PEERS, "r3y": 30.0, "r5y": 30.0, "ter": 0.5, "fall": -1.0}   # below the median on every measure
    got = S.rule_lines(S.build_input(ROW, FACTS, PORTFOLIO, peers))
    assert got["w"] == ["Three-year return 15.68% a year, below the 30.00% similar-fund median", "Five-year return 14.20% a year, below the 30.00% similar-fund median"]
    assert got["s"] and not any("14.20%" in x or "15.68%" in x for x in got["s"])


@needs_db
async def test_a_fund_the_model_failed_on_is_written_by_the_rules_at_once(loaded):  # noqa: F811
    """1,167 funds stood as failed by 2 Jan 2027 (every call refused since outside AI went off), many at MAX_TRIES: the rules must not read those as
    current. And `limit` bounds the model's calls, not the rules."""
    class Refused:
        class messages:
            @staticmethod
            async def create(**_):
                raise ConnectionError("outside AI is off")
    async with loaded.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_ai_swot")
    _modes(True)
    lost = await S.run(loaded, "key", client=Refused(), env={})
    assert lost["failed"] > 1 and lost["written"] == 0
    async with loaded.pool.acquire() as conn:
        await conn.execute("UPDATE mf_ai_swot SET tries = $1", S.MAX_TRIES)
    _modes(False)
    got = await S.run(loaded, "key", limit=1, env={})
    assert got["current"] == 0 and got["written"] + got["failed"] == lost["failed"] and got["written"] > 1 and "stopped" not in got
