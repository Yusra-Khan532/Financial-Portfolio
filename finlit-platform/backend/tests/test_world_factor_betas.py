"""Global Desk Part 14a (docs/WORLD.md D65-D68, task #590): factor statistics. The arithmetic recovers known betas from synthetic series, its
Newey-West error matches the matrix formula, sign stability and "N too small" behave as stated, the session alignment and the look-ahead rule
hold, snapshots are reproducible (the same inputs give the same snapshot id and rows) and immutable, the export builds the sector series and the
company list from FinLit's own stores, the offload path (results route, the impact-stats job on weekday nights, the reduced fallback) works end to
end, and the read route answers behind the world_desk switch with every figure's sample period and no causal or advice wording."""
import gzip
import json
import math
import random
import time
from dataclasses import replace
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pytest

from finlit.auth import crypto
from finlit.jobs import due
from finlit.jobs.registry import LIMIT_POLICY, WEEKDAY_NIGHTS, build_jobs
from finlit.jobs.schedule import IST
from finlit.wording import problems as wording
from finlit.world import api as wapi
from finlit.world import betas_api as BA
from finlit.world.offload import dispatch, factors as F, ledger, tasks
from finlit.world.wording import STATS_CAUSAL
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

CAUSAL = STATS_CAUSAL   # Part 16 (D105): the list lives in finlit/world/wording.py with every other wording rule, word for word


def weekdays(n, start=date(2016, 1, 4)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def ar1(n, rho, sd, rnd):
    e, prev = [], 0.0
    for _ in range(n):
        prev = rho * prev + rnd.gauss(0, sd)
        e.append(prev)
    return e


def synthetic_export(n=760, betas=None, kind="logret", lag=0, rho=0.3, noise=0.8, seed=11, pub_lag=0):
    """One factor moving at random; each company's move (per cent) = beta x the factor's move (per cent or points) + AR(1) noise."""
    rnd = random.Random(seed)
    days = weekdays(n)
    betas = betas or {"AAA": 1.2, "BBB": -0.5, "CCC": 0.0, "DDD": 0.8}
    lvl, pts, moves = 100.0, [], []
    for _ in days:
        m = rnd.gauss(0, 1.0)
        moves.append(m)
        lvl = lvl * math.exp(m / 100) if kind == "logret" else lvl + m
        pts.append(lvl)
    closes = {}
    for s, b in betas.items():
        e = ar1(n, rho, noise, rnd)
        c = [100.0]
        for i in range(1, n):
            c.append(c[-1] * math.exp((b * moves[i] + e[i]) / 100))   # with lag 1 the factor's points are dated the day before (below)
        closes[s] = c
    if lag == 1:     # the factor is dated one day earlier than the session it is paired with
        fdays = [d - timedelta(days=1) for d in days]
    else:
        fdays = days
    return {"days": [d.isoformat() for d in days[-751:]], "asOf": days[-1].isoformat(), "windows": [250, 750], "scope": "full",
            "factors": {"sp500": {"label": "S&P 500", "kind": kind, "lag": lag, "pubLag": pub_lag, "points": [[d.isoformat(), v] for d, v in zip(fdays, pts)]}},
            "sectors": {}, "closes": {s: c[-751:] for s, c in closes.items()}}


def rows_of(out):
    return {(r[0], r[1], r[2], r[3]): dict(zip(F.COLUMNS, r)) for r in out["rows"]}


# ------------------------------------------------------------------------------------------------ the arithmetic
@pytest.mark.parametrize("kind,lag", [("logret", 0), ("logret", 1), ("diff", 0), ("diff", 1)])
def test_synthetic_series_with_known_betas_are_recovered_within_tolerance(kind, lag):
    out = F.compute(synthetic_export(kind=kind, lag=lag))
    got = rows_of(out)
    for sym, beta in {"AAA": 1.2, "BBB": -0.5, "CCC": 0.0, "DDD": 0.8}.items():
        for w in (250, 750):
            r = got[("stock", sym, "sp500", w)]
            assert r["status"] == "ok" and r["n"] == w
            assert abs(r["beta"] - beta) <= max(0.06, 4 * r["nw_se"]), (sym, w, r)
            assert r["nw_se"] > 0 and r["t"] == pytest.approx(r["beta"] / r["nw_se"], abs=2e-3)
            assert 0 <= r["r2"] <= 1 and r["nw_lag"] == F.nw_lag(w)
            assert r["sample_end"] == out["asOf"] and r["sample_start"] < r["sample_end"]
        big = got[("stock", sym, "sp500", 750)]
        assert abs(big["beta"] - beta) <= 0.05, big                 # 750 sessions pin it down
    assert got[("stock", "AAA", "sp500", 750)]["r2"] > 0.5 and got[("stock", "CCC", "sp500", 750)]["r2"] < 0.02


def test_a_wrong_alignment_would_not_recover_the_beta():
    """The proof the lag matters: a series dated the day before, read as same-day, gives nothing."""
    e = synthetic_export(lag=1)
    e["factors"]["sp500"]["lag"] = 0
    assert abs(rows_of(F.compute(e))[("stock", "AAA", "sp500", 750)]["beta"]) < 0.15


def test_newey_west_error_matches_the_matrix_formula():
    rnd = random.Random(5)
    x = ar1(400, 0.4, 1.0, rnd)
    y = [0.7 * a + b for a, b in zip(x, ar1(400, 0.5, 1.0, rnd))]
    got = F.ols_nw(x, y)
    X = np.column_stack([np.ones(400), np.array(x)])
    Y = np.array(y)
    b = np.linalg.solve(X.T @ X, X.T @ Y)
    e = Y - X @ b
    L = F.nw_lag(400)
    S = sum((X[i:i + 1].T * e[i]) @ (X[i:i + 1] * e[i]) for i in range(400))
    for k in range(1, L + 1):
        G = sum((X[i:i + 1].T * e[i]) @ (X[i - k:i - k + 1] * e[i - k]) for i in range(k, 400))
        S = S + (1 - k / (L + 1)) * (G + G.T)
    inv = np.linalg.inv(X.T @ X)
    V = inv @ S @ inv * 400 / 398
    assert got["beta"] == pytest.approx(b[1], rel=1e-9)
    assert got["se"] == pytest.approx(math.sqrt(V[1, 1]), rel=1e-9)
    ols_se = math.sqrt(sum(v * v for v in e) / 398 / sum((a - sum(x) / 400) ** 2 for a in x))
    assert got["se"] > ols_se          # positively autocorrelated x and errors: the plain error understates it


def test_sign_stability_counts_the_blocks_that_agree():
    rnd = random.Random(2)
    x = [rnd.gauss(0, 1) for _ in range(500)]
    steady = [0.9 * a + rnd.gauss(0, 0.3) for a in x]
    flip = [(0.9 if i < 300 else -0.9) * a + rnd.gauss(0, 0.3) for i, a in enumerate(x)]
    assert F.sign_stability(x, steady, F.ols_nw(x, steady)["beta"]) == (1.0, 5)
    stab, used = F.sign_stability(x, flip, F.ols_nw(x, flip)["beta"])
    assert used == 5 and stab == pytest.approx(0.6)
    assert F.sign_stability(x[:60], steady[:60], 1.0) == (None, 0)      # blocks of 12 are below SUB_MIN: no reading


def test_n_too_small_below_half_the_window_carries_n_and_sample_but_no_figure():
    e = synthetic_export(n=300)                                          # 299 steps: enough for 250, not for 750 (375 needed)
    got = rows_of(F.compute(e))
    ok, small = got[("stock", "AAA", "sp500", 250)], got[("stock", "AAA", "sp500", 750)]
    assert ok["status"] == "ok" and small["status"] == "n_too_small" and small["n"] == 299
    assert small["beta"] is None and small["nw_se"] is None and small["t"] is None and small["r2"] is None and small["sign_stability"] is None
    assert small["sample_start"] == e["days"][1] and small["sample_end"] == e["days"][-1]
    assert F.MIN_N == {250: 125, 750: 375}
    edge = synthetic_export(n=126)                                       # 125 steps: exactly the threshold for 250
    assert rows_of(F.compute(edge))[("stock", "AAA", "sp500", 250)]["status"] == "ok"
    under = synthetic_export(n=125)
    r = rows_of(F.compute(under))[("stock", "AAA", "sp500", 250)]
    assert r["status"] == "n_too_small" and r["n"] == 124
    line = BA.describe({**r, "win": 250, "sample_start": date.fromisoformat(r["sample_start"]), "sample_end": date.fromisoformat(r["sample_end"]),
                        "factor": "sp500"}, "AAA")
    assert line.startswith("N too small: 124 sessions from ") and "at least 125 needed for the 250-session window" in line


def test_a_holiday_is_left_out_not_counted_as_no_change_and_a_split_is_left_out():
    e = synthetic_export(n=400)
    pts = e["factors"]["sp500"]["points"]
    gone = pts.pop(200)[0]                                               # a holiday where the factor trades
    closes = e["closes"]["AAA"]
    j = len(closes) - 50
    e["closes"]["AAA"] = closes[:j] + [c / 2 for c in closes[j:]]        # a 2-for-1 split, 50 sessions before the end
    got = rows_of(F.compute(e))
    assert got[("stock", "AAA", "sp500", 250)]["n"] == 248               # 250 steps less the split day and the step without a factor move
    assert got[("stock", "BBB", "sp500", 250)]["n"] == 250 - (1 if gone in e["days"][-250:] else 0)
    assert abs(got[("stock", "AAA", "sp500", 250)]["beta"] - 1.2) < 0.2  # the split did not wreck the figure
    moves = F.stock_moves([100, 50, 51])
    assert moves[1] is None and moves[2] == pytest.approx(100 * math.log(51 / 50))


def test_the_move_kind_adds_up_the_moves_inside_one_indian_step():
    days = ["2026-01-05", "2026-01-06", "2026-01-08"]                  # an Indian holiday on 7 Jan
    spec = {"kind": "move", "lag": 1, "points": [["2026-01-04", 1.0], ["2026-01-05", 2.0], ["2026-01-06", 3.0], ["2026-01-07", 4.0]]}
    assert F.factor_moves(days, spec) == [None, 2.0, 7.0]               # 6 Jan pairs with 5 Jan's move; 8 Jan with 6 and 7 Jan's


def test_known_keeps_only_what_was_published_by_the_as_of_date():
    pts = [["2026-11-20", 1.0], ["2026-11-25", 2.0], ["2026-11-30", 3.0], ["2026-12-01", float("nan")], ["2026-12-02", None]]
    assert F.known(pts, date(2026, 12, 2), 0) == [["2026-11-20", 1.0], ["2026-11-25", 2.0], ["2026-11-30", 3.0]]
    assert F.known(pts, date(2026, 12, 2), 4) == [["2026-11-20", 1.0], ["2026-11-25", 2.0]]       # 30 Nov + 4 days is after 2 Dec
    assert F.known(pts, date(2026, 12, 2), 12) == [["2026-11-20", 1.0]]
    e = synthetic_export(n=400, pub_lag=12)
    got = rows_of(F.compute(e))[("stock", "AAA", "sp500", 250)]
    last_known = (date.fromisoformat(e["asOf"]) - timedelta(days=12)).isoformat()
    assert got["sample_end"] <= last_known                               # the last 12 days' figures were not published yet
    assert {f.pub_lag for f in F.FACTORS.values()} >= {0, 1, 4, 8, 12} and F.FACTORS["usdinr"].lag == 0 and F.FACTORS["sp500"].lag == 1


def test_snapshots_are_reproducible_same_input_same_output():
    e = synthetic_export()
    a, b = F.compute(json.loads(json.dumps(e))), F.compute(json.loads(json.dumps(e)))
    assert a == b and a["snapshotId"] == F.snapshot_id(e["asOf"], a["inputsHash"]) and a["snapshotId"].startswith("fb-" + e["asOf"].replace("-", ""))
    shuffled = dict(reversed(list(e["closes"].items())))
    assert F.compute({**e, "closes": shuffled}) == a                    # order of the input does not matter
    changed = json.loads(json.dumps(e))
    changed["closes"]["AAA"][-1] *= 1.01
    assert F.compute(changed)["snapshotId"] != a["snapshotId"]          # one changed close is a new snapshot


def test_no_causal_or_advice_wording_anywhere_finlit_writes():
    texts = [F.NOTE, BA.CAPTION, BA.DISCLAIMER, *BA.METHOD, tasks.TASKS["factor-betas"].what, tasks.TASKS["factor-betas"].title,
             tasks.TASKS["factor-betas"].when, tasks.TASKS["factor-betas"].fallback_text,
             *[f.label + " " + f.unit + " " + f.rhythm for f in F.FACTORS.values()]]
    e = synthetic_export(n=400)
    for r in F.compute(e)["rows"]:
        d = dict(zip(F.COLUMNS, r))
        d.update(win=d["window"], t_stat=d["t"], sample_start=date.fromisoformat(d["sample_start"]) if d["sample_start"] else None,
                 sample_end=date.fromisoformat(d["sample_end"]) if d["sample_end"] else None)
        line = BA.describe(d, "Automobiles")
        assert " from " in line and " sessions " in line              # every number carries its sample period
        texts.append(line)
    for t in texts:
        assert not wording(t), t
        low = t.lower().replace("impact-stats", "")      # the job's name, not a claim
        assert not [w for w in CAUSAL if w in low], t


def test_weekday_nights_only_and_the_job_is_declared():
    ok = lambda y, m, d, h, mi: WEEKDAY_NIGHTS.ok(datetime(y, m, d, h, mi, tzinfo=IST))   # noqa: E731
    assert ok(2026, 12, 7, 23, 0) and ok(2026, 12, 8, 3, 29) and not ok(2026, 12, 8, 3, 30)    # Monday night until 03:30 Tuesday
    assert ok(2026, 12, 11, 23, 30) and ok(2026, 12, 12, 2, 0)                                  # Friday night
    assert not ok(2026, 12, 12, 23, 30) and not ok(2026, 12, 13, 2, 0) and not ok(2026, 12, 13, 23, 30) and not ok(2026, 12, 14, 2, 0)   # the weekend nights
    assert not ok(2026, 12, 8, 4, 0) and not ok(2026, 12, 8, 12, 0) and not ok(2026, 12, 8, 22, 59)                                     # mornings and days
    assert WEEKDAY_NIGHTS.next_start(datetime(2026, 12, 12, 10, 0, tzinfo=IST)) == datetime(2026, 12, 14, 23, 0, tzinfo=IST)            # Saturday: Monday 23:00
    job = next(j for j in build_jobs({}) if j.name == "impact-stats")
    assert job.time_rule is WEEKDAY_NIGHTS and job.sla.kind == "session" and job.interval_min == 30 and job.args[0] == "impact-stats"
    assert LIMIT_POLICY["impact-stats"].startswith("deadline: ") and "measured" in LIMIT_POLICY["impact-stats"]
    assert job.weight_mb >= 164 and job.max_runtime_min == 8      # the measured peak of the reduced run (LIMIT_POLICY)
    spec = tasks.TASKS["factor-betas"]
    assert spec.job == "impact-stats" and spec.weekday_age and spec.sla_kind == "session" and spec.workflow == "offload-factor-betas.yml"
    assert tasks.TASKS["world-betas"].job == "offload-dispatch"
    sat = datetime(2026, 12, 12, 18, 0, tzinfo=timezone.utc)               # Saturday 23:30 IST: the sector job's night
    assert due.evaluate(job, due.JobState(job="impact-stats"), due.Ctx(now=sat, env={})).state == "idle"


# ------------------------------------------------------------------------------------------------ the database side
DAYS = weekdays(800)
AS_OF = DAYS[-1]
SYMS = {"ZQA": 1.0, "ZQB": 0.8, "ZQC": 1.2, "ZQD": 0.6, "ZQE": 1.4, "ZQF": 1.0, "ZQG": -0.3, "ZQH": 0.2}
ALPHA, BETA_SEC = ("ZQA", "ZQB", "ZQC", "ZQD", "ZQE", "ZQF"), ("ZQG", "ZQH")


async def seed(store, holiday=DAYS[400]):
    """800 Indian sessions from 2016 (far from every other test's dates), an Indian holiday (no candle), the S&P 500 (lag 1) and Brent in the stores,
    eight companies moving with the S&P 500 move of the night before, six of them in sector zz_alpha and two in zz_beta (too few for an index)."""
    rnd = random.Random(9)
    us = [d - timedelta(days=1) for d in DAYS]           # the US session before each Indian one
    sp, lvl = [], 2000.0
    for _ in us:
        lvl *= math.exp(rnd.gauss(0, 0.01))
        sp.append(lvl)
    closes = {}
    for s, b in SYMS.items():
        c = [100.0]
        for i in range(1, len(DAYS)):
            c.append(c[-1] * math.exp(b * math.log(sp[i] / sp[i - 1]) + rnd.gauss(0, 0.004)))
        closes[s] = c
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM factor_beta_snapshots")
        await conn.execute("DELETE FROM offload_runs WHERE task = 'factor-betas'")
        await conn.execute("DELETE FROM daily_candles WHERE day <= $1 OR symbol = ANY($2)", AS_OF + timedelta(days=60), list(SYMS))
        await conn.execute("DELETE FROM world_quotes_daily WHERE date <= $1", AS_OF + timedelta(days=60))
        await conn.execute("DELETE FROM macro_points WHERE d <= $1", AS_OF + timedelta(days=60))
        await conn.execute("DELETE FROM world_gauges WHERE date <= $1", AS_OF + timedelta(days=60))
        await conn.execute("DELETE FROM company_sector_mapping WHERE symbol = ANY($1)", list(SYMS))
        await conn.execute("DELETE FROM listing_quotes WHERE symbol = ANY($1)", list(SYMS))
        for s in SYMS:
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT DO NOTHING", s)
        await conn.copy_records_to_table("daily_candles", columns=["symbol", "day", "close", "exch"],
                                         records=[(s, d, round(c, 4), "NSE") for s, cs in closes.items() for d, c in zip(DAYS, cs) if d != holiday])
        await conn.copy_records_to_table("world_quotes_daily", columns=["symbol", "date", "close", "source", "class"],
                                         records=[("sp500", d, v, "fred-csv", "index") for d, v in zip(us, sp)])
        await conn.copy_records_to_table("macro_points", columns=["series", "d", "v"],
                                         records=[("glob.dcoilbrenteu", d, 80 + rnd.gauss(0, 1)) for d in us])
        for i, s in enumerate(SYMS):
            await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = $2",
                               s, 9e12 - i * 1e9)
        for code, name in (("zz_alpha", "Test alpha"), ("zz_beta", "Test beta")):
            await conn.execute("INSERT INTO sector_master (sector_code, name) VALUES ($1, $2) ON CONFLICT (sector_code) DO NOTHING", code, name)
        for s in SYMS:
            await conn.execute("INSERT INTO company_sector_mapping (symbol, sector_id, is_primary) SELECT $1, id, true FROM sector_master WHERE sector_code = $2",
                               s, "zz_alpha" if s in ALPHA else "zz_beta")
    return closes, dict(zip(us, sp))


async def export(store, **kw):
    async with store.pool.acquire() as conn:
        raw, meta = await tasks.export_factor_betas(conn, as_of=kw.pop("as_of", AS_OF), **kw)
    return json.loads(gzip.decompress(raw)), meta


@pytest.mark.asyncio
async def test_the_export_builds_sessions_sectors_companies_and_known_factors(store):  # noqa: F811
    closes, _ = await seed(store)
    e, meta = await export(store)
    assert e["task"] == "factor-betas" and len(e["days"]) == 751 and e["asOf"] == AS_OF.isoformat() and DAYS[400].isoformat() not in e["days"]
    assert list(e["closes"])[:8] == list(SYMS) and meta["stocks"] == 8 and meta["symbols"] == meta["stocks"] + meta["sectors"]
    alpha, beta = e["sectors"]["zz_alpha"], e["sectors"]["zz_beta"]
    assert alpha["members"] == 6 and beta["members"] == 2 and all(v is None for v in beta["ret"])      # 2 members: below the 6 a day needs
    i = e["days"].index(DAYS[-2].isoformat())
    want = sum(closes[s][-2] / closes[s][-3] - 1 for s in ALPHA) / 6
    assert alpha["ret"][i] == pytest.approx(want, abs=1e-6)                                          # the equal-weighted daily return
    j = e["days"].index(DAYS[401].isoformat())        # the session after the holiday: its step runs from the session before the holiday
    assert alpha["ret"][j] == pytest.approx(sum(closes[s][401] / closes[s][399] - 1 for s in ALPHA) / 6, abs=1e-6)
    sp = e["factors"]["sp500"]
    assert sp["source"] == "fred-csv" and sp["lag"] == 1 and sp["pubLag"] == 4
    assert sp["points"][-1][0] <= (AS_OF - timedelta(days=4)).isoformat()                            # published by the as-of date only
    assert e["factors"]["brent"]["points"][-1][0] <= (AS_OF - timedelta(days=12)).isoformat()
    assert e["factors"]["nikkei"]["points"] == [] and e["factors"]["nikkei"]["source"] == ""
    red, rmeta = await export(store, limit=3)
    assert list(red["closes"]) == ["ZQA", "ZQB", "ZQC"] and red["scope"] == "reduced" and rmeta["sectors"] == meta["sectors"]


@pytest.mark.asyncio
async def test_look_ahead_later_data_does_not_change_a_past_snapshot(store):  # noqa: F811
    await seed(store)
    before, _ = await export(store)
    async with store.pool.acquire() as conn:     # the next days arrive: new sessions, new world figures, a late figure for an old date
        nxt = [AS_OF + timedelta(days=k) for k in (3, 4, 5)]
        await conn.copy_records_to_table("daily_candles", columns=["symbol", "day", "close", "exch"], records=[(s, d, 100.0, "NSE") for s in SYMS for d in nxt])
        await conn.copy_records_to_table("world_quotes_daily", columns=["symbol", "date", "close", "source", "class"],
                                         records=[("sp500", d - timedelta(days=1), 2500.0, "fred-csv", "index") for d in nxt])
        await conn.execute("INSERT INTO macro_points (series, d, v) VALUES ('glob.dcoilbrenteu', $1, 99) ON CONFLICT DO NOTHING", AS_OF - timedelta(days=2))
    after, _ = await export(store)
    assert F.inputs_hash(after) == F.inputs_hash(before)
    assert F.compute(after)["rows"] == F.compute(before)["rows"]
    later, _ = await export(store, as_of=AS_OF + timedelta(days=5))
    assert F.inputs_hash(later) != F.inputs_hash(before)


@pytest.mark.asyncio
async def test_results_make_an_immutable_snapshot_and_the_same_inputs_make_the_same_one(store):  # noqa: F811
    await seed(store)
    e, meta = await export(store)
    payload = {**F.compute(e), "runId": "manual-fb-0001", "runner": "manual", "status": "ok", "computeSeconds": 1.2}
    spec = tasks.TASKS["factor-betas"]
    async with store.pool.acquire() as conn:
        await ledger.record_export(conn, spec, "manual-fb-0001", meta["symbols"])
        code, ans = await ledger.apply(conn, spec, "manual-fb-0001", payload)
        assert code == 200 and ans["status"] == "stored" and ans["rows"] == len(payload["rows"])
        snap = await conn.fetchrow("SELECT * FROM factor_beta_snapshots")
        assert snap["snapshot_id"] == payload["snapshotId"] and snap["status"] == "complete" and snap["stocks"] == 8 and snap["scope"] == "full"
        r = await conn.fetchrow("SELECT * FROM factor_betas WHERE entity = 'ZQE' AND factor = 'sp500' AND win = 750")
        assert r["status"] == "ok" and abs(r["beta"] - 1.4) < 0.05 and r["sample_start"] and r["sample_end"] <= AS_OF and r["as_of"] == AS_OF
        sec = await conn.fetchrow("SELECT * FROM factor_betas WHERE entity = 'zz_alpha' AND factor = 'sp500' AND win = 250")
        assert sec["status"] == "ok" and abs(sec["beta"] - 1.0) < 0.05                         # the sector index: the members' average beta
        assert (await conn.fetchrow("SELECT * FROM factor_betas WHERE entity = 'zz_beta' AND factor = 'sp500' AND win = 250"))["status"] == "n_too_small"
        with pytest.raises(Exception, match="immutable"):
            await conn.execute("UPDATE factor_betas SET beta = 0 WHERE entity = 'ZQE'")
        with pytest.raises(Exception, match="immutable"):
            await conn.execute("UPDATE factor_beta_snapshots SET as_of = as_of - 1")
        # the same inputs again, from another run: stored, the same snapshot, nothing new written
        again = {**F.compute(e), "runId": "manual-fb-0002", "runner": "manual", "status": "ok"}
        code, ans = await ledger.apply(conn, spec, "manual-fb-0002", again)
        assert code == 200 and ans["status"] == "stored" and await conn.fetchval("SELECT count(*) FROM factor_beta_snapshots") == 1
        # refused: a figure where N is too small, and a snapshot id that is not its inputs' hash
        bad = json.loads(json.dumps(again))
        bad["runId"] = "manual-fb-0003"
        k = next(i for i, x in enumerate(bad["rows"]) if x[4] == "n_too_small")
        bad["rows"][k][5] = 1.0
        code, ans = await ledger.apply(conn, spec, "manual-fb-0003", bad)
        assert code == 422 and "carries no figure" in ans["detail"]
        bad2 = {**again, "runId": "manual-fb-0004", "snapshotId": "fb-20190101-000000000000"}
        assert (await ledger.apply(conn, spec, "manual-fb-0004", bad2))[0] == 422
        assert await conn.fetchval("SELECT count(*) FROM factor_betas") == len(payload["rows"])


@pytest.mark.asyncio
async def test_the_impact_stats_job_dispatches_on_weekday_nights_and_falls_back_on_the_server(store, monkeypatch):  # noqa: F811
    await seed(store)
    monkeypatch.setattr(tasks, "ist_today", lambda now=None: AS_OF)
    night = datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc)       # Tuesday 23:30 IST
    # offload-dispatch leaves factor-betas to its own job
    res = await dispatch.run(store, now=night, env={"OFFLOAD_SECRET": "k" * 40}, job="offload-dispatch")
    assert "factor-betas" not in res["tasks"]
    # no GitHub key: not sent, the server computes the 35 sectors (here every active sector) and the 100 largest companies
    res = await dispatch.run(store, now=night, env={"OFFLOAD_SECRET": "k" * 40}, job="impact-stats")
    t = res["tasks"]["factor-betas"]
    assert res["status"] == "partial" and t["sent"] is False and t["why"].startswith("no-key") and t["fallback"]["status"] == "stored"
    async with store.pool.acquire() as conn:
        snap = await conn.fetchrow("SELECT * FROM factor_beta_snapshots")
        assert snap["scope"] == "reduced" and snap["stocks"] == 8
        f = await ledger.facts(conn, tasks.TASKS["factor-betas"])
    row = ledger.job_row(tasks.TASKS["factor-betas"], f, night + timedelta(minutes=5))
    assert row["state"] == "degraded" and row["slaKind"] == "session" and "the server computed the statistics of the 35 sectors" in row["reason"]
    # freshness counts weekday hours only: Friday night's results are still fresh on Monday evening
    fri = datetime(2026, 12, 11, 19, 0, tzinfo=timezone.utc)
    mon = datetime(2026, 12, 14, 16, 0, tzinfo=timezone.utc)
    ff = {"factor-betas": {"lastOk": {**f["lastOk"], "finished_at": fri, "scope": "full", "runner": "github"},
                           "lastFull": {**f["lastOk"], "finished_at": fri, "scope": "full", "created_at": fri}, "outcome": None}}
    ds = ledger.judge(ff, mon)[0]
    assert ds.key == "offload_factor_betas" and ds.status == "fresh" and ds.jobs == ["impact-stats"] and ds.lag < 30
    assert ledger.judge(ff, mon + timedelta(days=2))[0].status in ("late", "stale")


@pytest.mark.asyncio
async def test_old_snapshots_are_removed_whole_but_the_newest_full_one_stays(store):  # noqa: F811
    await seed(store)
    e, _ = await export(store)
    spec = tasks.TASKS["factor-betas"]
    full = {**F.compute(e), "runId": "manual-fb-full", "runner": "manual", "status": "ok"}
    async with store.pool.acquire() as conn:
        assert (await ledger.apply(conn, spec, "manual-fb-full", full))[1]["status"] == "stored"
        for k in range(tasks.KEEP_SNAPSHOTS + 2):
            ek = json.loads(json.dumps(e))
            ek["closes"] = {"ZQA": ek["closes"]["ZQA"][:-1] + [ek["closes"]["ZQA"][-1] * (1 + 0.001 * (k + 1))]}
            ek["scope"] = "reduced"
            p = {**F.compute(ek), "runId": f"manual-fb-red{k:02d}", "runner": "manual", "status": "ok"}
            assert (await ledger.apply(conn, spec, p["runId"], p))[1]["status"] == "stored"
        n = await conn.fetchval("SELECT count(*) FROM factor_beta_snapshots")
        assert n == tasks.KEEP_SNAPSHOTS + 1
        assert await conn.fetchval("SELECT count(*) FROM factor_beta_snapshots WHERE snapshot_id = $1", full["snapshotId"]) == 1


async def _mfa_admin(app, email):  # noqa: F811
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


async def _desk(app, on):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


@pytest.mark.asyncio
async def test_the_read_route_follows_the_desk_switch_and_gives_each_figure_its_sample(app, anon):  # noqa: F811
    store = app.state.store
    await seed(store)
    e, _ = await export(store)
    full = {**F.compute(e), "runId": "manual-fb-read", "runner": "manual", "status": "ok"}
    async with store.pool.acquire() as conn:
        assert (await ledger.apply(conn, tasks.TASKS["factor-betas"], "manual-fb-read", full))[1]["status"] == "stored"
    await _desk(app, False)
    try:
        for path in ("/api/world/betas", "/api/world/betas?entity=stock:ZQE"):
            r = await anon.get(path)
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed", path
        member = await signed_in(app, "betas-member@example.com", plan="platinum")
        assert (await member.get("/api/world/betas?entity=sector:zz_alpha")).json()["detail"]["status"] == "desk_closed"
        admin = await _mfa_admin(app, "betas-admin@example.com")
        r = await admin.get("/api/world/betas")
        assert r.status_code == 200 and "private" in r.headers["cache-control"]
        body = r.json()
        assert body["snapshot"]["snapshotId"] == full["snapshotId"] and body["snapshot"]["asOf"] == AS_OF.isoformat()
        assert {"code": "zz_alpha", "name": "Test alpha"} in body["sectorsHeld"] and body["caption"].startswith("Past co-movement, not a forecast")
        sp = next(f for f in body["snapshot"]["factors"] if f["key"] == "sp500")
        assert sp["source"] == "fred-csv" and sp["sessionLag"] == 1 and sp["publicationLagDays"] == 4
        r = await admin.get("/api/world/betas?entity=stock:ZQE&factor=sp500")
        rows = r.json()["rows"]
        assert [x["window"] for x in rows] == [250, 750] and all(x["sampleStart"] and x["sampleEnd"] and x["n"] for x in rows)
        assert abs(rows[1]["beta"] - 1.4) < 0.05 and rows[1]["unit"] == "% per 1% move in the S&P 500" and "Over " in rows[1]["line"]
        sec = (await admin.get("/api/world/betas?entity=sector:zz_beta&window=250")).json()
        assert sec["entity"]["name"] == "Test beta" and {x["status"] for x in sec["rows"]} == {"n_too_small"}
        assert all(x["line"].startswith("N too small") and x["beta"] is None for x in sec["rows"])
        none = (await admin.get("/api/world/betas?entity=stock:NOSUCH")).json()
        assert none["rows"] == [] and "500 largest companies" in none["why"]
        for bad in ("/api/world/betas?entity=RELIANCE", "/api/world/betas?entity=stock:ZQE&factor=x", "/api/world/betas?entity=stock:ZQE&window=60"):
            assert (await admin.get(bad)).status_code == 400, bad
        for x in rows + sec["rows"]:
            assert not wording(x["line"]) and not [w for w in CAUSAL if w in x["line"].lower()]
        await _desk(app, True)
        # Part 16 (D106): a company's figures wait for the world_company_stats switch too (administrators always see them, above)
        r = await member.get("/api/world/betas?entity=stock:ZQE")
        assert r.status_code == 200 and r.json()["rows"] == [] and r.json()["companyStats"]["shown"] is False
        await _company_stats(app, True)
        r = await member.get("/api/world/betas?entity=stock:ZQE")
        assert r.status_code == 200 and len(r.json()["rows"]) == 2 * len(F.FACTORS)
    finally:
        await _desk(app, False)
        await _company_stats(app, False)


async def _company_stats(app, on):
    from finlit.world import flags
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_company_stats', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    flags.reset()


def test_the_summary_keeps_the_console_shape():
    spec = tasks.TASKS["factor-betas"]
    assert replace(spec).summary is tasks.summary_factor_betas and spec.fallback_limit == 100 and spec.deadline_min == 150
