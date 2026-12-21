"""Task #867 point 6 (20 Dec 2026): FinLit AI dated the RBI's rate rise 5 Dec 2026, the Banks report 4 Dec 2026. The MPC's resolution (2 to 4 Dec
2026) dates it 4 Dec; FinLit's macro data held the day the nightly job first saw the new rate on rbi.org.in (5 Dec). The decision is now recorded
with the RBI's own date, and a recorded decision replaces the detected one: one date per decision on every FinLit page and in FinLit AI."""
from datetime import date as D

import pytest

from finlit import macro, macro_sources as S
from finlit.ask import service
from test_macro import mstore  # noqa: F401  (fixture)

SEEN = {"date": "2026-12-05", "rate": 6.0, "bp": 50, "source": "rbi.org.in Current Rates, first seen 2026-12-05"}


def test_the_4_dec_2026_rise_is_recorded_with_the_rbis_date():
    last = macro.load_decisions()[-1]
    assert (last.date, last.rate, last.change_bp) == (D(2026, 12, 4), 6.0, 50) and "prid=64116" in last.source


def test_a_recorded_decision_replaces_the_one_first_seen_a_day_later():
    got = macro.with_live(macro.load_decisions(), [SEEN])
    dec = [d for d in got if d.date >= D(2026, 12, 1)]
    assert [(d.date, d.rate) for d in dec] == [(D(2026, 12, 4), 6.0)]


def test_a_change_not_yet_recorded_is_kept_as_first_seen():
    recorded = [S.Decision(D(2026, 10, 7), 5.5, 25, "x")]
    other_rate = {**SEEN, "rate": 5.75, "bp": 25}
    much_later = {**SEEN, "date": "2026-10-20", "rate": 5.5, "bp": 0}
    got = macro.with_live(recorded, [other_rate, much_later])
    assert [(d.date, d.rate) for d in got] == [(D(2026, 10, 7), 5.5), (D(2026, 12, 5), 5.75), (D(2026, 10, 20), 5.5)]


@pytest.mark.integration
async def test_the_page_and_its_last_decision_give_4_dec(mstore):  # noqa: F811
    async with mstore.pool.acquire() as conn:
        await macro.set_meta(conn, "repo_live", {"decisions": [SEEN]})
        await macro.set_meta(conn, "rbi_rates", {"rates": {"repo": 6.0}, "fx": {}, "seenOn": "2026-12-20"})
    body = await macro.build(mstore, D(2026, 12, 20))
    repo = {c["key"]: c for c in body["cards"]}["repo"]
    assert repo["lastDecision"]["date"] == "2026-12-04" and "prid=64116" in repo["lastDecision"]["url"] and repo["prevPeriod"] == "before 4 Dec 2026"
    assert [x["date"] for x in body["decisions"] if x["date"] >= "2026-12-01"] == ["2026-12-04"]


@pytest.mark.integration
async def test_a_run_the_day_after_the_decision_records_nothing_new(mstore, monkeypatch):  # noqa: F811
    monkeypatch.setattr(S, "parse_rbi_home", lambda _t: {"rates": {"repo": 6.0}, "fx": {}})

    class Src:
        async def get_text(self, _url):
            return "<html></html>"

    async with mstore.pool.acquire() as conn:
        out = await macro.step_rbi_home(Src(), conn, D(2026, 12, 5), False)
        live = await macro.get_meta(conn, "repo_live")
    assert out["repo"] == 6.0 and not (live or {}).get("decisions")


def test_the_instructions_ask_for_one_date_per_event():
    assert "One date per event, from one source" in service.SYSTEM and "never two dates for one event" in service.SYSTEM
