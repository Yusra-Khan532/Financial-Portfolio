"""Task #621, pack 03 (Seasonality and cycles): the month maths from daily index closes, and the three public endpoints.

    month move = the month's last close / the month before's last close - 1; the month of the latest close is "so far" and kept apart;
    averages and "higher in N of M" use the full calendar years only; gap = sector move - NIFTY 500 move; rel12 = the sector's 12-month move
    minus the NIFTY 500's; the rankings leave out the broad market and the BSE copies of NSE themes, and need every full year.
"""
from pathlib import Path

import httpx
import orjson
import pytest

from finlit import seasonality as S

MIGRATIONS = Path(__file__).resolve().parents[1] / "finlit" / "migrations"


def _month_seq(first=(2021, 12), last=(2025, 3)):
    y, m = first
    while (y, m) <= last:
        yield y, m
        y, m = (y, m + 1) if m < 12 else (y + 1, 1)


def daily(move, first=(2021, 12), last=(2025, 3), last_day=14, base=1000.0):
    """Three closes a month (the 5th, the 15th and the 28th); the 28th closes the month at `move(y, m)` % over the month before's close."""
    rows, level = [], base
    for y, m in _month_seq(first, last):
        prev = level
        if (y, m) != first:
            level = prev * (1 + move(y, m) / 100)
        days = [5, 15, 28] if (y, m) != last else [5, last_day]
        mid = prev + (level - prev) / 2
        for d in days[:-1]:
            rows.append({"d": f"{y}-{m:02d}-{d:02d}", "c": round(mid, 6)})
        rows.append({"d": f"{y}-{m:02d}-{days[-1]:02d}", "c": round(level, 6)})
    return rows


def bench_move(y, m):
    return -10.0 if (y, m) == (2025, 1) else 1.0          # 2025 January is not a full year: it must not reach the January average


def it_move(y, m):
    return 3.0 if m == 1 else 1.0                          # 2 points ahead of the NIFTY 500 every January


def bank_move(y, m):
    return -1.0 if m == 1 else 1.0                         # 2 points behind every January


HIST = {
    "NIF500": daily(bench_move),
    "NIF50": daily(bench_move),                            # broad market: shown, never ranked
    "NIFIT": daily(it_move),
    "NIFBAN": daily(bank_move),
    "SNSXCPSE": daily(it_move),                            # a BSE copy of an NSE theme: shown, never ranked
    "NIFPHA": daily(lambda y, m: 5.0, first=(2023, 5)),    # history from mid 2023: not every full year, so not ranked
}


@pytest.fixture(scope="module")
def data():
    return S.build(HIST)


# ------------------------------------------------------------------------------------------------ the month maths
def test_a_month_move_is_its_last_close_over_the_month_befores_last_close():
    rows = [{"d": "2024-01-10", "c": 90}, {"d": "2024-01-31", "c": 100}, {"d": "2024-02-12", "c": 130}, {"d": "2024-02-29", "c": 110},
            {"d": "2024-03-28", "c": 99}, {"d": "2024-04-05", "c": 104.95}]
    out = S.month_moves(rows, "2024-04-05")
    assert out["months"] == [{"y": 2024, "m": 2, "pct": 10.0}, {"y": 2024, "m": 3, "pct": -10.0}]   # January has no month before: no move
    assert out["so_far"] == {"y": 2024, "m": 4, "pct": 6.01, "to": "2024-04-05"}                    # the month of the latest close, kept apart


def test_a_missing_or_bad_close_is_skipped_and_a_gap_month_has_no_move():
    rows = [{"d": "2024-01-31", "c": 100}, {"d": "2024-02-29", "c": None}, {"d": "2024-03-28", "c": 0}, {"d": "2024-04-30", "c": 120},
            {"d": "2024-05-31", "c": 132}]
    out = S.month_moves(rows, "2024-06-03")
    assert out["months"] == [{"y": 2024, "m": 5, "pct": 10.0}] and out["so_far"] is None


def test_full_years_are_the_calendar_years_with_all_twelve_moves(data):
    assert data["years"] == [2022, 2023, 2024] and data["as_of"] == "2025-03-14"
    assert S.full_years(data["series"]["NIFPHA"]["months"]) == [2024]


def test_averages_and_higher_counts_use_the_full_years_only(data):
    g = S.grid(data["series"]["NIF500"]["months"])
    assert g[(2025, 1)] == -10.0                                                # the move is there (shown greyed in the year table)
    jan = S.month_stats(g, data["years"])[0]
    assert jan == {"m": 1, "avg": 1.0, "up": 3, "n": 3, "min": 1.0, "max": 1.0}   # ... but not in the average, the count or the range
    pha = S.month_stats(S.grid(data["series"]["NIFPHA"]["months"]), data["years"])
    assert pha[0]["n"] == 1 and pha[5]["n"] == 2                                # a later start counts only the years it has


def test_a_year_move_compounds_twelve_months_and_the_current_year_includes_the_month_so_far(data):
    s = data["series"]["NIF500"]
    g = S.grid(s["months"])
    assert S.year_move(g, 2022) == round((1.01 ** 12 - 1) * 100, 2)
    assert S.year_move(g, 2025) is None                                         # not a full year, and no month so far given
    assert s["so_far"]["y"] == 2025 and s["so_far"]["m"] == 3 and s["so_far"]["to"] == "2025-03-14"
    assert S.year_move(g, 2025, s["so_far"]) == round(((0.9) * 1.01 * (1 + s["so_far"]["pct"] / 100) - 1) * 100, 2)


def test_the_gap_is_the_sector_move_minus_the_nifty_500_and_the_rankings_leave_out_broad_and_bse_copies(data):
    r = S.rank_month(data, 1)
    codes = [x["code"] for x in r["rows"]]
    assert codes == ["NIFIT", "NIFBAN"]                                         # sorted by the gap, biggest first
    assert "NIF50" not in codes and "NIF500" not in codes                       # the broad market is the yardstick, not a sector
    assert "SNSXCPSE" not in codes                                              # BSE copies of NSE themes are left out
    assert "NIFPHA" not in codes                                                # every full year is needed
    it, bank = r["rows"]
    assert it["gap_vs_nifty500"] == 2.0 and it["years_ahead"] == 3 and it["years"] == 3 and it["avg"] == 3.0
    assert bank["gap_vs_nifty500"] == -2.0 and bank["years_ahead"] == 0
    assert r["nifty500_avg"] == 1.0 and r["years"] == [2022, 2023, 2024] and r["source"] and r["as_of"] == "2025-03-14"
    cal = {x["code"]: x["gaps"] for x in r["calendar"]}
    assert set(cal) == {"NIFIT", "NIFBAN"} and cal["NIFIT"][0] == 2.0 and cal["NIFIT"][1:] == [0.0] * 11
    assert [x["name"] for x in r["calendar"]] == sorted(x["name"] for x in r["calendar"])


def test_rel12_is_the_twelve_month_move_minus_the_nifty_500s(data):
    g, b = S.grid(data["series"]["NIFIT"]["months"]), S.grid(data["series"]["NIF500"]["months"])
    rel = S.rel12(g, b)
    assert rel[0]["month"] == "2022-12"                                         # the first month with twelve months behind it
    one = 1.03 * 1.01 ** 11 - 1.01 ** 12
    assert rel[0]["pts"] == round(one * 100, 2)
    last = rel[-1]                                                              # Mar 2024 .. Feb 2025: January 2025 is 3% vs -10%
    assert last["month"] == "2025-02"
    assert last["pts"] == round((1.03 * 1.01 ** 11 - 0.90 * 1.01 ** 11) * 100, 2)


def test_cycles_rank_each_year_and_the_current_year_so_far(data):
    c = S.cycles(data)
    assert c["years"] == ["2022", "2023", "2024", "2025"] and c["current"] == "2025"
    assert [r["code"] for r in c["rows"]] == ["NIFIT", "NIFBAN"]
    it = c["rows"][0]
    assert it["year_ranks"]["2022"] == {"rank": 1, "pct": S.year_move(S.grid(data["series"]["NIFIT"]["months"]), 2022), "of": 2}
    assert it["year_ranks"]["2025"]["rank"] == 1 and it["year_ranks"]["2025"]["of"] == 2
    assert c["nifty500"]["2022"] == round((1.01 ** 12 - 1) * 100, 2) and c["nifty500"]["2025"] is not None
    assert it["rel12"] and set(it) == {"code", "name", "group", "year_ranks", "rel12"}


def test_build_needs_the_nifty_500_and_skips_an_index_without_months():
    with pytest.raises(ValueError):
        S.build({"NIFIT": HIST["NIFIT"]})
    out = S.build({"NIF500": HIST["NIF500"], "NIFIT": [], "NIFBAN": [{"d": "2025-03-05", "c": 10}]})
    assert set(out["series"]) == {"NIF500"}


def test_the_catalog_is_the_packs_68_indices_with_one_group_each():
    codes = [c for c, _n, _g in S.CATALOG]
    assert len(codes) == 68 and len(set(codes)) == 68
    assert {g for _c, _n, g in S.CATALOG} == {"B", "S", "T"}
    assert S.BENCH in codes and S.BY_CODE["NIF500"][1] == "B"
    assert all(not S.ranked(c, g) for c, _n, g in S.CATALOG if c.startswith("SNSX"))


def test_the_migration_turns_the_switch_on_unless_an_administrator_set_it():
    sql = (MIGRATIONS / "210_p1_season_on.sql").read_text()
    assert "name = 'p1_season'" in sql and "updated_by IS NULL" in sql and "enabled = true" in sql
    assert len({p.name[:3] for p in MIGRATIONS.glob("*.sql")}) == len(list(MIGRATIONS.glob("*.sql")))


def test_the_page_never_names_the_price_provider():
    assert "finedge" not in S.SOURCE.lower() and "FinEdge" not in S.SOURCE


# ------------------------------------------------------------------------------------------------ the endpoints (local Postgres and Redis)
from test_integration import make_settings, store  # noqa: F401,E402


@pytest.fixture
async def api(store, monkeypatch):  # noqa: F811
    from finlit.api import create_app
    calls = []

    async def hist(_app, code):
        calls.append(code)
        return HIST.get(code, [])
    monkeypatch.setattr(S, "_history", hist)
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
            c.calls = calls
            yield c


@pytest.mark.integration
async def test_the_three_endpoints_are_public_cached_and_answer_from_one_saved_build(api, store):
    r = await api.get("/api/markets/seasonality", params={"codes": "nifit,NIF500"})
    assert r.status_code == 200 and "public" in r.headers["cache-control"]
    body = orjson.loads(r.content)
    assert [x["code"] for x in body["indices"]] == ["NIFIT", "NIF500"]
    it = body["indices"][0]
    assert it["stats"][0]["avg"] == 3.0 and it["stats"][0]["n"] == 3 and it["so_far"]["to"] == "2025-03-14"
    assert it["year_moves"]["2025"] is not None and it["year_moves"]["2022"] is not None and "2021" not in it["year_moves"]
    assert {x["code"] for x in body["list"]} == set(HIST) and body["years"] == [2022, 2023, 2024] and body["groups"]["S"] == "Sectors"
    assert "finedge" not in r.text.lower()
    n = len(api.calls)
    assert n == len(S.CATALOG)                                                  # every index read once ...
    assert await store.redis.get(S.KEY)                                         # ... and the build saved for everyone
    r2 = await api.get("/api/markets/seasonality/rank", params={"month": 1})
    assert r2.status_code == 200 and [x["code"] for x in orjson.loads(r2.content)["rows"]] == ["NIFIT", "NIFBAN"]
    r3 = await api.get("/api/markets/cycles")
    assert r3.status_code == 200 and orjson.loads(r3.content)["current"] == "2025"
    assert len(api.calls) == n                                                  # the second and third answers came from the saved build


@pytest.mark.integration
async def test_bad_input_is_refused(api):
    assert (await api.get("/api/markets/seasonality", params={"codes": "NIFIT,NOPE"})).status_code == 400
    assert (await api.get("/api/markets/seasonality/rank", params={"month": 13})).status_code == 422
    assert (await api.get("/api/markets/seasonality/rank", params={"month": 0})).status_code == 422
    assert (await api.get("/api/markets/seasonality/rank")).status_code == 422


@pytest.mark.integration
async def test_without_the_nifty_500_the_answer_says_it_is_being_prepared(api, monkeypatch):
    async def none(_app, code):
        return []
    monkeypatch.setattr(S, "_history", none)
    r = await api.get("/api/markets/cycles")
    assert r.status_code == 503 and "being prepared" in r.text
