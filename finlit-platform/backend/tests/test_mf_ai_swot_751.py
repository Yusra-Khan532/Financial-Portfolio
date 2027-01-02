"""Task #751 (A1): the mutual fund page's "AI summary - SWOT" (finlit/mf_ai_swot.py). The input, the fingerprint, the guard and the writer with a
stand-in model; then the job and the page's endpoint on the sample funds of test_mf.py (Postgres and Redis): written once, never on a page view,
written again only when the data changes."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import mf, mf_ai_swot as S
from finlit.jobs.registry import by_name
from tests.test_mf import amfi_client, loaded, needs_db, store  # noqa: F401  (fixtures)

ROW = {"code": 120503, "name": "Axis ELSS Tax Saver Fund - Direct Plan - Growth", "amc": "Axis Mutual Fund", "category": "Equity Scheme - ELSS",
       "plan": "Direct", "r1y": 4.123, "r3y": 15.678, "r5y": 14.2, "vol1y": 13.9, "vol3y": 12.5, "mdd": -18.4, "mdd3y_m": -11.25,
       "metrics_date": "2026-12-17", "aum_lakh": 3500000}
FACTS = {"code": 120503, "facts": {"aum": {"value": "₹35,000 crore", "asOf": "2026-11-30"}, "terDirect": {"value": "0.71%", "asOf": "2026-12-01"},
                                   "terRegular": {"value": "1.52%"}, "exitLoad": {"value": "Nil (3-year lock-in)"},
                                   "managers": {"value": "Shreyash Devalkar, Ashish Naik"}, "benchmark": {"value": "NIFTY 500 TRI"}}}
PORTFOLIO = {"asOf": "2026-11-30", "summary": {"count": 52, "top10Pct": 48.31, "sectors": [{"sector": "Financial Services", "pct": 31.2}, {"sector": "Information Technology", "pct": 12.4}]},
             "holdings": [{"name": "HDFC Bank Limited", "pct": 7.43, "assetClass": "equity"}, {"name": "ICICI Bank Limited", "pct": 5.79, "assetClass": "equity"},
                          {"name": "TREPS", "pct": 3.1, "assetClass": "cash"}]}
PEERS = {"r3y": 14.02, "r5y": 15.1, "ter": 0.69, "fall": -12.8, "n": 36}
GOOD = {"s": ["Three-year return of 15.68% a year, above the similar-fund median of 14.02%"],
        "w": ["Five-year return below the similar-fund median"],
        "o": ["Holdings spread over 52 companies"],
        "t": ["Financial Services makes up 31.2% of the portfolio", "Largest fall of 18.4% from a peak"]}

# no figure in it: fits any fund of the sample (a figure must be in that fund's own input, else the guard drops the line, as the first try showed)
PLAIN = {"s": ["Returns above zero over every period shown"], "w": ["Fund size not on file"], "o": ["A long record of NAVs"], "t": ["Returns vary with interest rates"]}


def data():
    return S.build_input(ROW, FACTS, PORTFOLIO, PEERS)


class Fake:
    """Stands in for anthropic.AsyncAnthropic: hands out the replies in order and counts the calls."""
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []
        self.messages = self

    async def create(self, **kw):
        self.calls.append(kw)
        r = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        text = r if isinstance(r, str) else json.dumps(r)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)], stop_reason="end_turn",
                               usage=SimpleNamespace(input_tokens=700, output_tokens=120, cache_read_input_tokens=0, cache_creation_input_tokens=0))


# ---------------------------------------------------------------------------------------------------- the input
def test_the_input_is_only_what_the_fund_page_shows_and_never_the_gold_score():
    d = data()
    assert d["category"] == "Equity Scheme - ELSS" and d["plan"] == "Direct" and d["fundHouse"] == "Axis Mutual Fund"
    assert d["returns"] == {"1 year": "4.12%", "3 years, a year": "15.68%", "5 years, a year": "14.20%", "asOf": "2026-12-17"}
    assert d["similarFundMedians"]["3 years, a year"] == "14.02%" and d["similarFundMedians"]["fundsCompared"] == 36
    assert d["risk"]["largest fall"] == "-18.40%" and d["cost"] == {"expense ratio, this plan": "0.71%", "exit load": "Nil (3-year lock-in)"}
    assert d["fundSize"] == "₹35,000 crore" and d["managers"] == "Shreyash Devalkar, Ashish Naik"
    assert d["holdings"]["largest"] == ["HDFC Bank Limited 7.43%", "ICICI Bank Limited 5.79%"]   # cash is not a holding
    text = json.dumps(d).lower()
    assert not any(x in text for x in ("score", "rank", "percentile", "benchmark"))   # Gold-only score left out; benchmark is not on A1.7's list


def test_a_missing_figure_is_left_out_not_guessed():
    d = S.build_input({**ROW, "r5y": None, "vol1y": None}, {"facts": {"managers": {"unavailable": "not published"}}}, None, None)
    assert "5 years, a year" not in d["returns"] and "managers" not in d and "holdings" not in d and "similarFundMedians" not in d
    assert S.enough(d) and not S.enough(S.build_input({**ROW, "r1y": None, "r3y": None, "r5y": None}, None, None, None))


def test_the_summary_is_written_again_only_when_the_data_refreshes_not_with_each_day_s_nav():
    fp = S.fingerprint(data(), "m")
    assert S.fingerprint(S.build_input({**ROW, "r1y": 4.5, "metrics_date": "2026-12-18"}, FACTS, PORTFOLIO, PEERS), "m") == fp   # the next NAV day
    assert S.fingerprint(S.build_input({**ROW, "metrics_date": "2027-01-02"}, FACTS, PORTFOLIO, PEERS), "m") != fp            # a new month
    assert S.fingerprint(S.build_input(ROW, FACTS, {**PORTFOLIO, "asOf": "2026-12-31"}, PEERS), "m") != fp                     # a new disclosure
    assert S.fingerprint(data(), "other-model") != fp
    now = datetime(2026, 12, 18, tzinfo=timezone.utc)
    assert S.due(None, fp, now) and not S.due({"fp": fp, "status": "ok", "tries": 1, "made_at": now}, fp, now)
    assert S.due({"fp": "old", "status": "ok", "tries": 1, "made_at": now}, fp, now)
    assert not S.due({"fp": fp, "status": "failed", "tries": 1, "made_at": now - timedelta(hours=3)}, fp, now)      # a day between tries
    assert S.due({"fp": fp, "status": "failed", "tries": 1, "made_at": now - timedelta(days=2)}, fp, now)
    assert not S.due({"fp": fp, "status": "failed", "tries": 3, "made_at": now - timedelta(days=9)}, fp, now)       # at most 3 tries for the same data


# ---------------------------------------------------------------------------------------------------- the guard
@pytest.mark.parametrize("line,why", [
    ("Investors should buy this fund for its low cost", "advice word"),
    ("Returns will likely stay above the median", "prediction word"),
    ("Three-year return of 19.2% a year", "figure not in the input"),
    ("Its expense ratio of 0.71% is close to the 0.69% median of similar funds in this category over time", "longer than"),
    ("The best performer in its category", "advice word"),
])
def test_a_line_with_advice_a_prediction_a_made_up_figure_or_too_long_is_dropped(line, why):
    assert any(why in p for p in S.check_line(line, __import__("finlit.swot.words", fromlist=["x"]).allowed_numbers(data())))


def test_the_good_lines_pass_and_each_block_keeps_at_most_two():
    kept, problems = S.guard({**GOOD, "o": GOOD["o"] * 3}, data())
    assert problems == [] and kept["t"] == GOOD["t"] and len(kept["o"]) == 2 and kept["s"][0].endswith("14.02%")


async def test_one_call_writes_a_fund_and_the_body_carries_the_dates():
    fake = Fake(GOOD)
    status, body, checks, micro = await S.write_one(fake, "claude-haiku-5-5", data())
    assert status == "ok" and len(fake.calls) == 1 and fake.calls[0]["model"] == "claude-haiku-5-5" and fake.calls[0]["max_tokens"] == S.MAX_TOKENS
    assert body["asOf"] == "2026-12-17" and body["holdingsAsOf"] == "2026-11-30" and body["s"] == GOOD["s"] and micro > 0
    assert "INPUT" in fake.calls[0]["messages"][0]["content"] and "15.68%" in fake.calls[0]["messages"][0]["content"]


async def test_a_block_that_loses_every_line_is_written_once_more_with_the_problems_then_given_up():
    bad = {**GOOD, "o": ["It will keep beating its peers"]}
    fake = Fake(bad, GOOD)
    status, body, checks, _ = await S.write_one(fake, "m", data())
    assert status == "ok" and len(fake.calls) == 2 and "prediction word" in fake.calls[1]["messages"][-1]["content"] and checks["tries"] == 2
    fake = Fake(bad, bad)
    status, body, checks, _ = await S.write_one(fake, "m", data())
    assert status == "failed" and body is None and "Opportunities" in checks["reason"] and len(fake.calls) == 2
    status, body, checks, _ = await S.write_one(Fake("not json at all"), "m", data())
    assert status == "failed" and checks["reason"] == "no usable reply"


def test_the_card_answer_hides_when_there_is_no_summary_and_names_the_footer():
    assert S.view(None) == {"unavailable": S.NOT_WRITTEN}
    assert S.view({"body": {**GOOD, "o": []}}) == {"unavailable": S.NOT_WRITTEN}
    v = S.view({"body": json.dumps({**GOOD, "asOf": "2026-12-17", "holdingsAsOf": None})})
    assert v["strengths"] == GOOD["s"] and v["threats"] == GOOD["t"] and v["footer"] == "AI-generated from fund data. Information only, not investment advice."


def test_the_job_runs_after_the_night_s_fund_loads_with_a_worker_command_and_the_cheapest_model():
    j = by_name()["mf-swot"]
    assert j.args[0] == "write-mf-swot" and set(j.prerequisites) == {"mf", "facts", "portfolios"} and j.resumable and j.group == "funds"
    assert 'add_parser("write-mf-swot"' in (Path(__file__).resolve().parents[1] / "finlit/worker.py").read_text()
    assert S.settings_of({})["model"] == "claude-haiku-5-5" and S.settings_of({"MF_SWOT_MODEL": "x"})["model"] == "x"
    from finlit.ask.engine import CLAUDE_MODELS
    assert S.MODEL_DEFAULT in CLAUDE_MODELS and CLAUDE_MODELS[S.MODEL_DEFAULT][0] == min(v[0] for v in CLAUDE_MODELS.values())


@pytest.fixture
def outside_on():
    """The AI modes read as: the global switch on and mf_swot in outside mode (the model writes)."""
    import time
    from finlit import ai_modes
    ai_modes._state.update(outside=True, modes={}, loaded=True, at=time.monotonic())
    yield
    ai_modes.reset()


# ---------------------------------------------------------------------------------------------------- the job and the endpoint
@needs_db
async def test_the_job_writes_each_fund_once_and_the_page_only_reads(loaded, outside_on):  # noqa: F811
    async with loaded.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_ai_swot")
        growth = {r["code"] for r in await conn.fetch("SELECT code FROM mf_schemes WHERE active AND option_class = 'Growth' AND nav IS NOT NULL AND r1y IS NOT NULL")}
    assert growth, "the sample has Growth funds with returns"
    fake = Fake(PLAIN)
    res = await S.run(loaded, "key", client=fake, env={})
    assert res["written"] >= len(growth) and res["failed"] == 0 and len(fake.calls) == res["written"]
    again = await S.run(loaded, "key", client=fake, env={})
    assert again["written"] == 0 and again["current"] == res["written"] and len(fake.calls) == res["written"]   # nothing new: no call
    nokey = await S.run(loaded, "", client=fake)       # no key: the rules' way, which keeps the model's card for the same data (OWN-AI, 24 Dec 2026)
    assert nokey["model"] == S.RULES and nokey["written"] == 0 and nokey["current"] == res["written"] and len(fake.calls) == res["written"]
    capped = await S.run(loaded, "key", client=fake, env={"MF_SWOT_PER_DAY": "0"})
    assert capped["written"] == 0

    app = FastAPI()
    app.include_router(S.router)
    app.state.store = loaded
    calls = len(fake.calls)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        code = sorted(growth)[0]
        r = await c.get(f"/api/mf/{code}/ai-swot")
        assert r.status_code == 200 and r.json()["strengths"] == PLAIN["s"] and "public" in r.headers["cache-control"]
        async with loaded.pool.acquire() as conn:
            payout = await conn.fetchval("SELECT s.code FROM mf_schemes s JOIN mf_schemes g ON g.family = s.family AND g.plan = s.plan AND g.option_class = 'Growth' "
                                         "WHERE s.option_class <> 'Growth' AND g.code = ANY($1::int[]) AND s.plan IN ('Direct', 'Regular') LIMIT 1", list(growth))
            none = await conn.fetchval("SELECT code FROM mf_schemes WHERE code <> ALL($1::int[]) AND option_class = 'Growth' LIMIT 1", list(growth))
        if payout:
            assert (await c.get(f"/api/mf/{payout}/ai-swot")).json()["threats"] == PLAIN["t"]   # an IDCW option shows its Growth option's
        if none:
            assert (await c.get(f"/api/mf/{none}/ai-swot")).json() == {"code": none, "unavailable": S.NOT_WRITTEN}
        assert (await c.get("/api/mf/99999999/ai-swot")).status_code == 404
    assert len(fake.calls) == calls   # a page view never calls the model
