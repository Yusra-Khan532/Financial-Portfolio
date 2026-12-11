"""Task #616 (pack 06, Your funds this week): POST /api/me/funds-week, each of the member's funds' latest two weeks of Mutual Fund Score rank in its
category, the quarter of the category each sat in, and whether it slipped. Gold sees it (the Score's plan rule); Silver gets locked; visitors are refused;
fund manager changes are answered as not stored, never guessed."""
from datetime import date, timedelta

import pytest

from finlit.myinvest import fundsweek as fw
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

URL = "/api/me/funds-week"
TODAY = date(2026, 12, 11)
MON = date(2026, 12, 7)   # this ISO week's Monday


def test_quarter_of_the_category():
    assert fw.quarter(1, 40) == 1 and fw.quarter(10, 40) == 1 and fw.quarter(11, 40) == 2
    assert fw.quarter(20, 40) == 2 and fw.quarter(21, 40) == 3 and fw.quarter(40, 40) == 4
    assert fw.quarter(None, 40) is None and fw.quarter(1, 3) is None and fw.quarter(41, 40) is None and fw.quarter(0, 40) is None


def test_weeks_marks_a_fund_that_moved_down_a_quarter():
    rows = [{"code": 1, "week": MON, "run_date": TODAY, "rank": 12, "rank_of": 40},
            {"code": 1, "week": MON - timedelta(days=7), "run_date": TODAY - timedelta(days=7), "rank": 8, "rank_of": 40},
            {"code": 2, "week": MON, "run_date": TODAY, "rank": 5, "rank_of": 40},
            {"code": 2, "week": MON - timedelta(days=7), "run_date": TODAY - timedelta(days=7), "rank": 15, "rank_of": 40},   # climbed
            {"code": 3, "week": MON, "run_date": TODAY, "rank": 3, "rank_of": 40},                                            # one week only
            {"code": 4, "week": date(2026, 10, 5), "run_date": date(2026, 10, 9), "rank": 30, "rank_of": 40}]                  # stale
    w = fw.weeks(rows, TODAY)
    assert w[1]["slipped"] is True and w[1]["now"]["q"] == 2 and w[1]["was"]["q"] == 1 and w[1]["now"]["asOf"] == "2026-12-11"
    assert w[2]["slipped"] is False and w[3]["slipped"] is False and w[3]["was"] is None
    assert 4 not in w


@pytest.fixture
async def history(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(fw, "today_ist", lambda: TODAY)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_score_history WHERE code IN (9101, 9102)")
        for code, week, rank in ((9101, MON, 12), (9101, MON - timedelta(days=7), 8), (9102, MON, 2), (9102, MON - timedelta(days=7), 2)):
            await conn.execute("INSERT INTO mf_score_history (key, week, run_date, kind, code, plan, grp, sub, status, rank, rank_of) "
                               "VALUES ($1, $2, $3, 'mf', $4, 'Direct', 'EQ-LARGE', 'large-cap', 'RATED', $5, 40)", f"mf:{code}", week, week + timedelta(days=4), code, rank)
    yield
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM mf_score_history WHERE code IN (9101, 9102)")


async def test_visitors_are_refused(app):  # noqa: F811
    assert (await new_client(app).post(URL, json={"codes": [9101]})).status_code in (401, 403)


async def test_gold_gets_each_funds_two_weeks_and_managers_as_not_stored(app, history):  # noqa: F811
    c = await signed_in(app, "fw616g@example.com", plan="gold")
    r = await c.post(URL, json={"codes": [9101, 9102, 9103]})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["locked"] is False and b["today"] == "2026-12-11" and b["asOf"] == "2026-12-11"
    assert b["funds"]["9101"]["slipped"] is True and b["funds"]["9101"]["now"] == {"rank": 12, "of": 40, "q": 2, "asOf": "2026-12-11"}
    assert b["funds"]["9102"]["slipped"] is False and "9103" not in b["funds"]
    assert b["managers"]["available"] is False and "not stored" in b["managers"]["why"]
    assert r.headers["cache-control"].startswith("private")


async def test_silver_is_locked_and_reads_nothing(app, history):  # noqa: F811
    c = await signed_in(app, "fw616s@example.com", plan="silver")
    b = (await c.post(URL, json={"codes": [9101]})).json()
    assert b["locked"] is True and b["funds"] == {} and b["plan"] == "gold"


async def test_bad_bodies_are_refused(app):  # noqa: F811
    c = await signed_in(app, "fw616b@example.com", plan="gold")
    assert (await c.post(URL, json={"codes": ["x"]})).status_code == 422
    assert (await c.post(URL, json={"codes": [], "extra": 1})).status_code == 422
    assert (await c.post(URL, json={"codes": list(range(1, 302))})).status_code == 422
