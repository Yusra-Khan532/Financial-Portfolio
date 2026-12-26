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
    assert got == {"s": ["Three-year return 15.68% a year, above the 14.02% median", "Largest 3-year month-end fall 11.25%, smaller than the median"],
                   "w": ["Five-year return 14.20% a year, below the 15.10% median", "Expense ratio 0.71%, above the 0.69% median"],
                   "o": ["A record of returns over five years", "Holdings spread over 52 securities"],
                   "t": ["Financial Services makes up 31.20% of the portfolio", "Largest fall of 18.40% from a peak"]}
    kept, problems = S.guard(got, data())
    assert kept == got and problems == []                               # every line passes the model's own guard: no advice, no new figure


def test_a_cheaper_more_concentrated_fund_reads_the_other_way():
    peers = {**PEERS, "ter": 0.95, "r3y": 16.0}
    pf = {**PORTFOLIO, "summary": {**PORTFOLIO["summary"], "top10Pct": 61.5, "count": 18}}
    facts = {**FACTS, "facts": {**FACTS["facts"], "exitLoad": {"value": "1% if redeemed within 1 year"}}}
    got = S.rule_lines(S.build_input(ROW, facts, pf, peers))
    assert "Expense ratio 0.71%, below the 0.95% median" in got["s"] and got["o"][0] == "A low cost: expense ratio 0.71% for this plan"
    assert got["w"][0] == "Three-year return 15.68% a year, below the 16.00% median"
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
    assert S.view({"body": {**body, "by": None}})["footer"] == S.FOOTER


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
