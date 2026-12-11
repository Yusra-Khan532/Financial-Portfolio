"""Global Desk Part 14b (docs/WORLD.md D85-D88, task #639): analogs and event studies. Planted episodes and planted abnormal returns are
recovered exactly; the look-ahead rule holds for the series, the sessions after an episode and the events; episodes never overlap and keep the
cooling-off; "N too small" keeps N and the sample but gives no figure; the placebo draws are reproducible; the same inputs give the same snapshot
id; validation refuses bad payloads; the export reads FinLit's own stores (sessions, sectors, the Nifty 500 from the index store, the events
logged from the stored items); the impact-stats job sends the task on weekday nights and falls back on the server; the read routes follow the
world_desk switch and give every figure its N, sample and method, with no causal or advice wording."""
import gzip
import json
import random
import time
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit.auth import crypto
from finlit.jobs.registry import LIMIT_POLICY, WEEKDAY_NIGHTS, build_jobs
from finlit.wording import problems as wording
from finlit.world import analogs_api as AA
from finlit.world import api as wapi
from finlit.world import register, wire
from finlit.world.offload import analog_tasks as AT
from finlit.world.offload import analogs as A
from finlit.world.offload import dispatch, ledger, tasks
from finlit.world.offload.tasks import Rejected
from finlit.world.wording import STATS_CAUSAL
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

CAUSAL = STATS_CAUSAL   # Part 16 (D105): the list lives in finlit/world/wording.py with every other wording rule, word for word
XS = [-2.5, -1.5, -0.5, 0.5, 1.5, 2.5, 3.5, 4.5, 5.5]        # the planted excess returns (per cent), one per episode


def weekdays(n, start=date(2012, 1, 2)):
    out, d = [], start
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def analog_export(n_eps=9, n_days=420, pub_lag=0, first=30, gap=40, xs=XS):
    """Brent flat at 80 with a 6% step up on a Monday every `gap` sessions: each step makes one episode, Monday to Friday (the 7-day move passes
    5% from Monday to Friday and is 0 again the next Monday). After each episode's Friday (t0) one sector earns xs[k] per cent on t0+1 and nothing
    else, the Nifty 500 is flat on t0+1 and rises 1% on t0+2; a 50% move is planted on t0 itself (the end-date session, never counted)."""
    days = weekdays(n_days)
    jumps = [first + gap * k for k in range(n_eps)]
    lvl, pts = 80.0, []
    for i, d in enumerate(days):
        if i in jumps:
            lvl *= 1.06
        pts.append([d.isoformat(), round(lvl, 6)])
    ret, bump = [0.0] * n_days, set()
    for k, j in enumerate(jumps):
        t0 = j + 4
        ret[t0] = 0.5
        if t0 + 1 < n_days:
            ret[t0 + 1] = xs[k % len(xs)] / 100.0
        bump.add(t0 + 2)
    closes, b = [], 1000.0
    for i in range(n_days):
        if i in bump:
            b *= 1.01
        closes.append(round(b, 6))
    return {"task": A.TASK, "version": A.VERSION, "scope": "full", "asOf": days[-1].isoformat(), "days": [d.isoformat() for d in days],
            "factors": {"brent": {"kind": "logret", "lag": 0, "pubLag": pub_lag, "source": "test-brent", "points": pts}},
            "sectors": {"zz_x": {"label": "Test X", "members": 6, "ret": ret}},
            "bench": {"source": "test-bench", "closes": closes, "first": days[0].isoformat(), "last": days[-1].isoformat()},
            "events": [], "closes": {}, "placeboDraws": A.PLACEBO_DRAWS}, days, jumps


def stat(out, trigger, entity, h):
    for r in out["rows"]:
        d = dict(zip(A.STAT_COLUMNS, r))
        if d["trigger"] == trigger and d["entity"] == entity and d["horizon"] == h:
            return d
    raise KeyError((trigger, entity, h))


def eps_of(out, trigger):
    return [dict(zip(A.TRIGGER_COLUMNS, r)) for r in out["triggers"] if r[0] == trigger]


# ------------------------------------------------------------------------------------------------ analogs: the arithmetic
def test_planted_episodes_and_responses_are_recovered_exactly():
    e, days, jumps = analog_export()
    out = A.compute(e)
    eps = eps_of(out, "brent_up_5pct_week")
    assert [x["start"] for x in eps] == [days[j].isoformat() for j in jumps]                  # Monday: the new crossing
    assert [x["end"] for x in eps] == [days[j + 4].isoformat() for j in jumps]                # Friday: the last observation of the run
    assert all(x["status"] == "closed" and x["size"] == pytest.approx(6.0, abs=1e-3) and x["base"] < x["start"] for x in eps)
    assert all(x["cool_until"] == max((date.fromisoformat(x["end"]) + timedelta(days=30)).isoformat(),
                                      days[jumps[k] + 4 + 20].isoformat()) for k, x in enumerate(eps))
    assert eps_of(out, "brent_down_5pct_week") == [] and eps_of(out, "us10y_up_25bp_week") == []
    r1 = stat(out, "brent_up_5pct_week", "zz_x", 1)
    assert r1["status"] == "ok" and r1["n"] == 9 and r1["measure"] == "excess"
    assert (r1["median"], r1["q1"], r1["q3"], r1["mean"]) == pytest.approx((1.5, -0.5, 3.5, 1.5), abs=1e-4)
    assert r1["hit_rate"] == pytest.approx(6 / 9, abs=1e-4)
    assert (r1["sample_start"], r1["sample_end"]) == (eps[0]["end"], eps[-1]["end"])
    r5 = stat(out, "brent_up_5pct_week", "zz_x", 5)                                         # the Nifty 500's 1% on t0+2 comes off
    assert (r5["median"], r5["q1"], r5["q3"]) == pytest.approx((0.5, -1.5, 2.5), abs=1e-4) and r5["hit_rate"] == pytest.approx(5 / 9, abs=1e-4)
    i1, i5 = stat(out, "brent_up_5pct_week", "nifty500", 1), stat(out, "brent_up_5pct_week", "nifty500", 5)
    assert i1["measure"] == "return" and i1["median"] == pytest.approx(0.0, abs=1e-6) and i1["hit_rate"] == 0
    assert i5["median"] == pytest.approx(1.0, abs=1e-4) and i5["hit_rate"] == 1.0
    empty = stat(out, "us10y_up_25bp_week", "zz_x", 5)                                       # no series: no episode, no figure
    assert empty["status"] == "n_too_small" and empty["n"] == 0 and empty["median"] is None and empty["sample_start"] is None


def test_the_end_date_session_is_never_counted():
    e, _, jumps = analog_export()
    base = A.compute(e)
    e2 = json.loads(json.dumps(e))
    for j in jumps:
        e2["sectors"]["zz_x"]["ret"][j + 4] = -0.4                                           # a different move on the end date itself
    assert [r for r in A.compute(e2)["rows"]] == base["rows"]


def test_look_ahead_a_series_counts_only_from_its_publication_and_horizons_wait_for_their_sessions():
    e0, days, jumps = analog_export(n_days=360)                                           # the last step on index 350, the end on Friday 354
    out0 = A.compute(e0)
    assert eps_of(out0, "brent_up_5pct_week")[-1]["status"] == "closed" and eps_of(out0, "brent_up_5pct_week")[-1]["cool_until"] is None
    assert [stat(out0, "brent_up_5pct_week", "zz_x", h)["n"] for h in (1, 5, 20)] == [9, 9, 8]   # t+20 of the last one is not held yet
    e12, _, _ = analog_export(n_days=360, pub_lag=12)                                       # Brent's 12-day publication lag
    out12 = A.compute(e12)
    eps = eps_of(out12, "brent_up_5pct_week")
    cut = (days[-1] - timedelta(days=12)).isoformat()
    assert len(eps) == 8 and all(x["end"] <= cut for x in eps)                               # the last step was not published yet
    assert out12["factors"]["brent"]["last"] <= cut and out12["factors"]["brent"]["pubLag"] == 12
    e10, _, _ = analog_export(n_days=360, pub_lag=10)                                       # published up to the step's Tuesday: mid-run
    out10 = A.compute(e10)
    last = eps_of(out10, "brent_up_5pct_week")[-1]
    assert last["start"] == days[jumps[-1]].isoformat() and last["status"] == "open" and last["cool_until"] is None
    assert [stat(out10, "brent_up_5pct_week", "zz_x", h)["n"] for h in (1, 5, 20)] == [8, 8, 8]  # an open episode is never used


def test_cooling_off_and_no_overlap():
    t = A.TRIGGERS["brent_up_5pct_week"]
    days = weekdays(200)
    ds = [d.isoformat() for d in days]

    def series(steps):
        lvl, out = 80.0, []
        for i, d in enumerate(ds):
            lvl *= steps.get(i, 1.0)
            out.append([d, lvl])
        return out
    # a second step 10 sessions after the first episode ends lies inside the cooling-off: not an episode; the one after it is
    got = A.episodes(series({20: 1.06, 34: 1.06, 80: 1.06}), t, ds)
    assert [x["start"] for x in got] == [ds[20], ds[80]]
    assert got[0]["cool_until"] >= ds[24 + 20] and ds[34] <= got[0]["cool_until"] < ds[80]
    # a run that began inside the cooling-off is skipped whole, even where it lasts past the cooling-off's end
    rise = {i: 1.02 for i in range(40, 70)}
    got = A.episodes(series({20: 1.06, **rise, 120: 1.06}), t, ds)
    assert [x["start"] for x in got] == [ds[20], ds[120]]
    # an episode still running on the last observation is open, with no cooling-off end, and nothing follows it
    got = A.episodes(series({20: 1.06})[:23], t, ds)
    assert got[-1]["status"] == "open" and got[-1]["cool_until"] is None
    # the cooling-off's 20th session is beyond the sessions held: no later episode starts
    got = A.episodes(series({20: 1.06, 60: 1.06}), t, ds[:40])
    assert len(got) == 1 and got[0]["cool_until"] is None
    # a gap in the series longer than the span plus the grace days is never read as one move
    pts = [p for p in series({100: 1.2}) if not ds[80] <= p[0] < ds[100]]
    assert A.episodes(pts, t, ds) == []
    # a fall mirrors a rise: its own trigger
    got = A.episodes(series({20: 0.94}), A.TRIGGERS["brent_down_5pct_week"], ds)
    assert len(got) == 1 and got[0]["size"] == pytest.approx(-6.0, abs=1e-3)
    assert A.episodes(series({20: 0.94}), t, ds) == []


def test_basis_points_and_month_triggers():
    days = weekdays(120)
    ds = [d.isoformat() for d in days]
    y = [[d, 4.0 + (0.30 if i >= 50 else 0.0)] for i, d in enumerate(ds)]
    got = A.episodes(y, A.TRIGGERS["us10y_up_25bp_week"], ds)
    assert len(got) == 1 and got[0]["size"] == pytest.approx(30.0, abs=1e-6) and got[0]["start"] == ds[50]
    fx = [[d, 80.0 * (1 + 0.001 * i)] for i, d in enumerate(ds)]                     # 0.1% a session: about 2.2% over 30 days
    got = A.episodes(fx, A.TRIGGERS["rupee_down_2pct_month"], ds)
    assert got and got[0]["start_move"] >= 2.0 and A.episodes(fx, A.TRIGGERS["rupee_up_2pct_month"], ds) == []


def test_n_too_small_below_eight_keeps_n_and_the_sample_but_no_figure():
    out7 = A.compute(analog_export(n_eps=7)[0])
    r = stat(out7, "brent_up_5pct_week", "zz_x", 5)
    assert r["status"] == "n_too_small" and r["n"] == 7 and r["sample_start"] and r["sample_end"]
    assert all(r[k] is None for k in ("median", "q1", "q3", "hit_rate", "mean"))
    out8 = A.compute(analog_export(n_eps=8)[0])
    assert stat(out8, "brent_up_5pct_week", "zz_x", 5)["status"] == "ok"


# ------------------------------------------------------------------------------------------------ event studies: the arithmetic
EV_DAYS = weekdays(1240)
EV_J = [140 + 135 * k for k in range(9)]            # 135 sessions apart: no planted move falls inside another event's estimation window
AR = {-1: 0.005, 0: 0.02, 1: 0.01}                   # the planted abnormal returns: CAR [0,+1] 3.0%, [0,+5] 3.0%, [-1,+5] 3.5%


def event_export(extra=()):
    rnd = random.Random(5)
    m = [0.0] + [rnd.gauss(0, 0.01) for _ in range(len(EV_DAYS) - 1)]
    planted = {j + k: v for j in EV_J for k, v in AR.items()}
    bench, stock, b, s = [], [], 1000.0, 100.0
    sec = [None]
    for i in range(len(EV_DAYS)):
        if i:
            b *= 1 + m[i]
            s *= 1 + 1.3 * m[i] + planted.get(i, 0.0)
            sec.append(0.8 * m[i] + planted.get(i, 0.0))
        bench.append(b)
        stock.append(s)
    evs = [{"kind": "usfda", "entityType": "stock", "entity": "ZRP", "sector": "zz_pharma", "at": EV_DAYS[j].isoformat(), "precision": "day",
            "source": "et-markets", "item": 1000 + k} for k, j in enumerate(EV_J)]
    evs.append({**evs[0], "at": EV_DAYS[EV_J[0] + 3].isoformat(), "item": 2000})                       # the same letter again 3 sessions later
    evs.append({**evs[0], "at": (EV_DAYS[-1] + timedelta(days=3)).isoformat(), "item": 3000})          # after the as-of date
    evs.append({**evs[0], "at": (EV_DAYS[0] - timedelta(days=30)).isoformat(), "item": 3001})          # before the first session held
    evs.append({"kind": "tariff", "entityType": "market", "entity": "market", "sector": None, "at": f"{EV_DAYS[700].isoformat()}T16:00:00+05:30",
                "precision": "minute", "source": "ustr-press", "item": 4000})
    evs.append({"kind": "peer_guidance_cut", "entityType": "sector", "entity": "zz_pharma", "sector": "zz_pharma",
                "at": f"{EV_DAYS[800].isoformat()}T10:00:00+05:30", "precision": "minute", "source": "et-markets", "item": 5000})
    evs += list(extra)
    return {"task": A.TASK, "version": A.VERSION, "scope": "full", "asOf": EV_DAYS[-1].isoformat(), "days": [d.isoformat() for d in EV_DAYS],
            "factors": {}, "sectors": {"zz_pharma": {"label": "Test pharma", "members": 6, "ret": sec}},
            "bench": {"source": "test-bench", "closes": bench}, "events": evs, "closes": {"ZRP": stock}, "placeboDraws": A.PLACEBO_DRAWS}


def ev_stat(out, kind, entity, w):
    for r in out["eventStats"]:
        d = dict(zip(A.EVENT_STAT_COLUMNS, r))
        if d["kind"] == kind and d["entity"] == entity and d["window"] == w:
            return d
    raise KeyError((kind, entity, w))


def test_planted_abnormal_returns_are_recovered_with_the_sign_test_and_placebo():
    out = A.compute(event_export())
    for ent in ("named", "zz_pharma"):
        for w, want in (("0_1", 3.0), ("0_5", 3.0), ("m1_5", 3.5)):
            r = ev_stat(out, "usfda", ent, w)
            assert r["status"] == "ok" and r["n"] == 9 and r["mean"] == pytest.approx(want, abs=1e-4) and r["median"] == pytest.approx(want, abs=1e-4)
            assert r["pos_share"] == 1.0 and r["sign_p"] == pytest.approx(2 / 2 ** 9, abs=1e-6)
            assert r["placebo_draws"] == A.PLACEBO_DRAWS and r["placebo_p"] == pytest.approx(1 / (A.PLACEBO_DRAWS + 1), abs=1e-6)
            assert r["sample_start"] == EV_DAYS[EV_J[0]].isoformat() and r["sample_end"] == EV_DAYS[EV_J[-1]].isoformat()
    assert ev_stat(out, "usfda", "named", "0_5")["beta_median"] == pytest.approx(1.3, abs=1e-6)
    assert ev_stat(out, "usfda", "zz_pharma", "0_5")["beta_median"] == pytest.approx(0.8, abs=1e-6)
    evs = [dict(zip(A.EVENT_COLUMNS, r)) for r in out["events"]]
    fda = [x for x in evs if x["kind"] == "usfda"]
    assert len(fda) == 9 and fda[0]["merged"] == 1 and all(x["status"] == "used" for x in fda)            # the repeat counts once
    assert all(x["day0"] <= out["asOf"] for x in evs) and 3000 not in [x["item"] for x in evs] and 3001 not in [x["item"] for x in evs]
    assert out["notes"]["beforeSessions"] == 1
    assert fda[0]["car_0_1"] == pytest.approx(3.0, abs=1e-4) and fda[0]["car_m1_5"] == pytest.approx(3.5, abs=1e-4) and fda[0]["est_n"] == 120
    tariff = next(x for x in evs if x["kind"] == "tariff")
    assert tariff["day0"] == EV_DAYS[701].isoformat() and tariff["entity"] == "market"                     # 16:00 IST: after the close
    t = ev_stat(out, "tariff", "zz_pharma", "0_5")
    assert t["status"] == "n_too_small" and t["n"] == 1 and t["mean"] is None and t["placebo_seed"] is None and t["sample_start"]
    peer = next(x for x in evs if x["kind"] == "peer_guidance_cut")
    assert peer["day0"] == EV_DAYS[800].isoformat() and peer["status"] == "used"                            # 10:00 IST: before the close


def test_no_placebo_share_when_events_leave_too_few_sessions_away_from_them():
    dense = [{"kind": "tariff", "entityType": "market", "entity": "market", "sector": None, "at": EV_DAYS[j].isoformat(), "precision": "day",
              "source": "ustr-press", "item": 6000 + j} for j in range(140, 1230, 6)]        # one every 6 sessions: windows touch, never overlap
    out = A.compute(event_export(dense))
    r = ev_stat(out, "tariff", "zz_pharma", "0_5")
    assert r["status"] == "ok" and r["n"] > 100 and r["placebo_p"] is None and r["placebo_draws"] is None and r["placebo_seed"] is None
    assert r["sign_p"] is not None and out["notes"]["noPlacebo"] == 3
    assert len(A._eligible(len(EV_DAYS), list(range(140, 1230, 6)))) < A.PLACEBO_MIN_POOL <= len(A._eligible(len(EV_DAYS), EV_J))
    AT.validate_analog_stats(payload(out), None)
    d = {**r, "event_kind": "tariff", "win": "0_5", "mean_car": r["mean"], "median_car": r["median"],
         "sample_start": date.fromisoformat(r["sample_start"]), "sample_end": date.fromisoformat(r["sample_end"])}
    line = AA.event_line(d, "Test pharma")
    assert line.endswith(f"no placebo share: fewer than {A.PLACEBO_MIN_POOL} sessions lie away from these events.") and not wording(line)
    usfda = ev_stat(out, "usfda", "named", "0_5")
    assert usfda["placebo_p"] == pytest.approx(1 / (A.PLACEBO_DRAWS + 1), abs=1e-6)                    # its own series still has room


def test_day0_follows_the_indian_close():
    ds = [d.isoformat() for d in weekdays(10, date(2012, 1, 2))]                   # Mon 2 Jan 2012 ..
    assert A.day0_index(ds, "2012-01-03T14:00:00+05:30", "minute") == 1
    assert A.day0_index(ds, "2012-01-03T15:30:00+05:30", "minute") == 2           # at the close: the next session
    assert A.day0_index(ds, "2012-01-03T16:00:00+05:30", "minute") == 2
    assert A.day0_index(ds, "2012-01-03T09:00:00+00:00", "minute") == 1           # 14:30 IST
    assert A.day0_index(ds, "2012-01-03T10:30:00+00:00", "minute") == 2           # 16:00 IST
    assert A.day0_index(ds, "2012-01-07", "day") == 5                              # a Saturday: the Monday after
    assert A.day0_index(ds, "2012-01-06T20:00:00+05:30", "minute") == 5           # Friday evening: Monday
    assert A.day0_index(ds, "2012-01-20", "day") == len(ds)                        # not held yet: pending


def test_placebo_draws_are_reproducible_from_their_seed():
    out1, out2 = A.compute(event_export()), A.compute(event_export())
    assert out1["eventStats"] == out2["eventStats"] and out1["snapshotId"] == out2["snapshotId"]
    r = ev_stat(out1, "usfda", "named", "0_5")
    assert r["placebo_seed"] == A.placebo_seed(out1["inputsHash"], "usfda", "stocks", "named")
    rnd = random.Random(3)
    m = [None] + [rnd.gauss(0, 0.01) for _ in range(599)]
    y = [None] + [1.1 * x + rnd.gauss(0, 0.01) for x in m[1:]]
    s = A.Series(y, m)
    a, b, c = A.placebo([(s, [300])] * 5, 50, 42), A.placebo([(s, [300])] * 5, 50, 42), A.placebo([(s, [300])] * 5, 50, 43)
    assert a == b and a != c and len(a["0_5"]) == 50
    assert A.sign_p(9, 9) == pytest.approx(0.00390625) and A.sign_p(4, 8) == 1.0 and A.sign_p(0, 0) is None


# ------------------------------------------------------------------------------------------------ the snapshot
def test_the_same_inputs_give_the_same_snapshot_id():
    e = event_export()
    a = A.compute(e)
    shuffled = json.loads(json.dumps(e))
    random.Random(1).shuffle(shuffled["events"])
    assert A.inputs_hash(shuffled) == a["inputsHash"] and A.compute(shuffled)["snapshotId"] == a["snapshotId"]
    assert a["snapshotId"] == f"an-{EV_DAYS[-1].strftime('%Y%m%d')}-{a['inputsHash'][:12]}"
    changed = json.loads(json.dumps(e))
    changed["bench"]["closes"][500] *= 1.0001
    assert A.inputs_hash(changed) != a["inputsHash"]
    fewer = {**e, "placeboDraws": 100}
    assert A.inputs_hash(fewer) != a["inputsHash"]


def payload(out, run="manual-an-0001"):
    return json.loads(json.dumps({**out, "runId": run, "runner": "manual", "status": "ok"}))


def combined_out():
    e, _, _ = analog_export(n_days=1240)
    ev = event_export()
    e.update(days=ev["days"], asOf=ev["asOf"], events=ev["events"], closes=ev["closes"], bench=ev["bench"],
             sectors={**ev["sectors"], "zz_x": e["sectors"]["zz_x"]})
    return A.compute(e)


def test_validation_accepts_the_computed_payload_and_refuses_bad_ones():
    out = combined_out()
    snap, as_of, scope = AT.validate_analog_stats(payload(out), None)
    assert as_of.isoformat() == out["asOf"] and scope == "full" and snap.snapshot_id == out["snapshotId"] and snap.triggers and snap.events

    def refused(change, match):
        p = payload(out)
        change(p)
        with pytest.raises(Rejected, match=match):
            AT.validate_analog_stats(p, None)

    def row(p, status="ok"):
        return next(r for r in p["rows"] if r[5] == status)

    refused(lambda p: p.update(snapshotId="an-20160101-000000000000"), "snapshotId")
    refused(lambda p: p.update(task="factor-betas"), "task or version")
    refused(lambda p: p.update(asOf="2099-01-01"), "future")
    refused(lambda p: row(p, "n_too_small").__setitem__(7, 1.0), "carries no figure")
    refused(lambda p: row(p).__setitem__(6, 7), "n below 8")
    refused(lambda p: row(p).__setitem__(8, 99.0), "q1 <= median <= q3")
    refused(lambda p: row(p).__setitem__(0, "gold_up"), "unknown trigger")
    refused(lambda p: row(p).__setitem__(3, 10), "unknown horizon")
    refused(lambda p: p["rows"].append(list(p["rows"][0])), "duplicate")
    refused(lambda p: p.update(columns=["trigger"]), "columns must be")
    refused(lambda p: p["triggers"][1].__setitem__(3, p["triggers"][0][3]), "episode's dates|overlap")   # an episode moved back into the one before
    refused(lambda p: p["triggers"][0].__setitem__(9, None), "overlap or break the cooling-off")
    refused(lambda p: p["triggers"][0].__setitem__(8, 1.0), "threshold")
    refused(lambda p: p["triggers"][0].__setitem__(4, "2099-01-01"), "episode's dates")
    refused(lambda p: next(r for r in p["eventStats"] if r[4] == "n_too_small").__setitem__(6, 1.0), "carries no figure")
    refused(lambda p: next(r for r in p["eventStats"] if r[4] == "ok").__setitem__(5, 3), "n below 8")
    refused(lambda p: p["events"][0].__setitem__(3, "2099-01-01"), "on or before asOf")
    refused(lambda p: p["events"][0].__setitem__(2, "2000-01-03"), "on or before asOf")                 # day 0 before it was published
    refused(lambda p: p["events"][0].__setitem__(5, "not a symbol!"), "bad entity")
    refused(lambda p: p["events"][0].__setitem__(9, "pending"), "bad status")


# ------------------------------------------------------------------------------------------------ the event rules
def test_the_event_rules_read_headlines_by_their_words():
    assert AT.is_fda_alert("US FDA issues warning letter to Zed Pharma's Goa unit")
    assert AT.is_fda_alert("Zed Pharma plant placed under USFDA import alert")
    assert not AT.is_fda_alert("USFDA lifts import alert on Zed Pharma's Goa plant")
    assert not AT.is_fda_alert("Zed Pharma gets warning letter close out from US FDA")
    assert not AT.is_fda_alert("Zed Pharma gets USFDA nod for generic drug")
    assert AT.is_tariff("USTR announces Section 301 action on imports from China", "ustr-press", None)
    assert AT.is_tariff("Adjusting Imports of Steel Into the United States: tariffs", "fedreg-documents", "The White House")
    assert not AT.is_tariff("Certain Steel Nails: Antidumping duty order", "fedreg-documents", "US Commerce (ITA)")
    assert not AT.is_tariff("New tariffs on steel", "fedreg-documents", "US Commerce (ITA)")          # Federal Register: not the White House or USTR
    assert not AT.is_tariff("Anti dumping duty on tariff item 7208", "pib-rss", None)
    assert not AT.is_tariff("Sanctions update: tariff list", "ofac-recent", None)
    assert AT.is_guidance_cut("Accenture cuts its annual revenue forecast")
    assert AT.is_guidance_cut("Nestle lowers full-year sales outlook")
    assert AT.is_guidance_cut("Bosch guidance cut on weak demand")
    assert not AT.is_guidance_cut("Accenture raises annual revenue forecast")
    assert not AT.is_guidance_cut("Toyota cuts prices in China; outlook later this year to be shared at an investor day")


def test_no_causal_or_advice_wording_anywhere_finlit_writes():
    out = combined_out()
    spec = tasks.TASKS["analog-stats"]
    texts = [A.NOTE, AA.CAPTION, AA.ANALOG_DISCLAIMER, AA.EVENT_DISCLAIMER, *AA.ANALOG_METHOD, *AA.EVENT_METHOD, *AA.WINDOW_TEXT.values(),
             AA.UNVERIFIED, spec.what, spec.title, spec.when, spec.fallback_text, LIMIT_POLICY["impact-stats"],
             *[t.label + " " + t.phrase for t in A.TRIGGERS.values()], *[k.label + " " + k.what + " " + k.targets for k in A.EVENT_KINDS.values()]]
    day = lambda x: date.fromisoformat(x) if x else None     # noqa: E731
    for r in out["rows"]:
        d = dict(zip(A.STAT_COLUMNS, r))
        d.update(sample_start=day(d["sample_start"]), sample_end=day(d["sample_end"]))
        line = AA.analog_line(d, "Test X")
        if d["n"]:
            assert " to " in line and (" from " in line or "N too small" in line)     # every figure carries N and its sample period
        texts.append(line)
    for r in out["eventStats"]:
        d = dict(zip(A.EVENT_STAT_COLUMNS, r))
        d.update(event_kind=d["kind"], win=d["window"], mean_car=d["mean"], median_car=d["median"], sample_start=day(d["sample_start"]),
                 sample_end=day(d["sample_end"]))
        line = AA.event_line(d, "the named companies" if d["entity_type"] == "stocks" else "Test pharma")
        assert f"{d['n']} " in line or line.startswith("N too small: no")
        texts.append(line)
    assert any(t.startswith("In 9 episodes from ") for t in texts) and any(t.startswith("Over 9 US FDA") for t in texts)
    assert any(t.startswith("N too small: 1 tariff announcements") for t in texts)
    assert AA._own("Automobiles") == "Automobiles'" and AA._own("Test X") == "Test X's" and any("the named companies' return" in t for t in texts)
    for t in texts:
        assert not wording(t), t
        low = t.lower().replace("impact-stats", "")
        assert not [w for w in CAUSAL if w in low], t


def test_the_task_is_declared_on_the_impact_stats_job():
    spec = tasks.TASKS["analog-stats"]
    assert spec.job == "impact-stats" and spec.workflow == "offload-analog-stats.yml" and spec.needs_store and spec.weekday_age
    assert spec.sla_kind == "session" and spec.export is AT.export_analog_stats and spec.compute is A.compute and spec.part == 14
    job = next(j for j in build_jobs({}) if j.name == "impact-stats")
    assert job.time_rule is WEEKDAY_NIGHTS and "analog" in LIMIT_POLICY["impact-stats"]
    from finlit.world.offload import client
    assert client.COMPUTE["analog-stats"] is A.compute


# ------------------------------------------------------------------------------------------------ the database side
DB_DAYS = weekdays(330, date(2010, 1, 4))        # 2010-2011: far from every other test's dates
AS_DB = DB_DAYS[-1]
GAMMA = ("ZRA", "ZRB", "ZRC", "ZRD", "ZRE", "ZRF")
PHARMA = "ZRP"
SYMS = GAMMA + (PHARMA,)
BENCH_KEY = "test:t639:idx:NIF500"
OLD = date(2013, 12, 31)


def _ist(d, hh=10, mm=0):
    return datetime(d.year, d.month, d.day, hh, mm, tzinfo=A.IST)


NEWS = [   # (key, session index, source, kind, title, entity, agency)
    ("fda", 260, "et-markets", "media", "US FDA issues warning letter to Zed Pharma unit", f"co:{PHARMA}", None),
    ("lifted", 270, "et-markets", "media", "USFDA lifts import alert on Zed Pharma plant", f"co:{PHARMA}", None),
    ("tariff", 280, "ustr-press", "official", "USTR announces Section 301 tariff action on imports", None, None),
    ("adcvd", 285, "fedreg-documents", "official", "Certain steel nails: antidumping duty order and tariff classification", None, "US Commerce (ITA)"),
    ("peer", 300, "et-markets", "media", "Zed Peer cuts annual revenue forecast on weak demand", "xco:zz-peer", None),
]


async def seed(store, monkeypatch):  # noqa: F811
    """330 sessions from January 2010, six companies in sector zz_gamma and one in zz_pharma, Brent with two 6% steps, the Nifty 500 in a test
    key of the index store, and stored items: a US FDA warning letter, a lifted import alert, a USTR tariff action, a routine anti-dumping notice,
    a peer's forecast cut, and one more warning letter published after the as-of date."""
    monkeypatch.setattr(AT, "BENCH_KEYS", (BENCH_KEY,))
    monkeypatch.setattr(AT, "PHARMA_SECTORS", ("zz_pharma",))
    monkeypatch.setitem(A.PEER_SECTORS, "xco:zz-peer", ("zz_gamma",))

    async def no_copy(_store):
        return False
    monkeypatch.setattr(AT, "_ensure_bench", no_copy)
    rnd = random.Random(21)
    m = [0.0] + [rnd.gauss(0, 0.01) for _ in range(len(DB_DAYS) - 1)]
    bench, b = [], 5000.0
    for i in range(len(DB_DAYS)):
        b *= 1 + m[i]
        bench.append(round(b, 2))
    closes = {}
    for k, s in enumerate(SYMS):
        c, cs = 100.0, []
        for i in range(len(DB_DAYS)):
            c *= 1 + (0.8 + 0.1 * k) * m[i] + rnd.gauss(0, 0.004)
            cs.append(round(c, 4))
        closes[s] = cs
    lvl, brent = 80.0, []
    for i, d in enumerate(DB_DAYS):
        if i in (100, 160):
            lvl *= 1.06
        brent.append(("glob.dcoilbrenteu", d, lvl))
    await register.sync(store.pool)
    await store.redis.set(BENCH_KEY, json.dumps({"t": time.time(), "v": {"rows": [{"quote_date": d.isoformat(), "close_price": v}
                                                                                  for d, v in zip(DB_DAYS, bench)]}}))
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM analog_snapshots")
        await conn.execute("DELETE FROM offload_runs WHERE task = 'analog-stats'")
        await conn.execute("DELETE FROM daily_candles WHERE day <= $1 OR symbol = ANY($2)", OLD, list(SYMS))
        await conn.execute("DELETE FROM world_quotes_daily WHERE date <= $1", OLD)
        await conn.execute("DELETE FROM macro_points WHERE d <= $1", OLD)
        await conn.execute("DELETE FROM world_gauges WHERE date <= $1", OLD)
        await conn.execute("DELETE FROM company_sector_mapping WHERE symbol = ANY($1)", list(SYMS))
        await conn.execute("DELETE FROM listing_quotes WHERE symbol = ANY($1)", list(SYMS))
        await conn.execute("DELETE FROM news_items WHERE url LIKE 'https://example.org/t639-%'")
        await conn.execute("DELETE FROM world_event_log WHERE published_at <= $1 OR url LIKE 'https://example.org/t639-%'", _ist(OLD))
        for s in SYMS:
            await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT DO NOTHING", s)
        await conn.copy_records_to_table("daily_candles", columns=["symbol", "day", "close", "exch"],
                                         records=[(s, d, c, "NSE") for s, cs in closes.items() for d, c in zip(DB_DAYS, cs)])
        await conn.copy_records_to_table("macro_points", columns=["series", "d", "v"], records=brent)
        for i, s in enumerate(SYMS):
            await conn.execute("INSERT INTO listing_quotes (symbol, market_cap) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET market_cap = $2",
                               s, 9.5e12 - i * 1e9)
        for code, name in (("zz_gamma", "Test gamma"), ("zz_pharma", "Test pharma")):
            await conn.execute("INSERT INTO sector_master (sector_code, name) VALUES ($1, $2) ON CONFLICT (sector_code) DO NOTHING", code, name)
        for s in SYMS:
            await conn.execute("INSERT INTO company_sector_mapping (symbol, sector_id, is_primary) SELECT $1, id, true FROM sector_master WHERE sector_code = $2",
                               s, "zz_pharma" if s == PHARMA else "zz_gamma")
        await conn.executemany("INSERT INTO entities (id, kind, name, source) VALUES ($1, 'company', $2, 'test') ON CONFLICT (id) DO NOTHING",
                               [(f"co:{PHARMA}", "Zed Pharma"), ("xco:zz-peer", "Zed Peer")])
        later = [("late", None, "et-markets", "media", "US FDA warning letter to Zed Pharma's second plant", f"co:{PHARMA}", None)]
        for key, idx, src, kind, title, ent, agency in NEWS + later:
            at = _ist(DB_DAYS[idx]) if idx is not None else _ist(AS_DB + timedelta(days=2))
            url = f"https://example.org/t639-{key}"
            iid = await conn.fetchval(
                "INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind, "
                "tip_flag, outlet, country, extra) VALUES ($1, $2, $3, $3, $4, $5, $6, $6, 'en', $7, false, NULL, NULL, $8::jsonb) RETURNING id",
                src, wire.digest(url), url, title, wire.simhash(title), at, kind, json.dumps({"agency": agency} if agency else {}))
            if ent:
                await conn.execute("INSERT INTO news_item_entities (item_id, entity_id, method, confidence) VALUES ($1, $2, 'exact', 1)", iid, ent)
    return closes, bench


async def export(store, **kw):  # noqa: F811
    async with store.pool.acquire() as conn:
        raw, meta = await AT.export_analog_stats(conn, as_of=kw.pop("as_of", AS_DB), store=store, **kw)
    return json.loads(gzip.decompress(raw)), meta


@pytest.mark.asyncio
async def test_the_export_reads_sessions_sectors_the_nifty_500_and_the_logged_events(store, monkeypatch):  # noqa: F811
    closes, bench = await seed(store, monkeypatch)
    e, meta = await export(store)
    assert e["task"] == "analog-stats" and e["asOf"] == AS_DB.isoformat() and e["days"] == [d.isoformat() for d in DB_DAYS]
    assert e["scope"] == "full" and e["placeboDraws"] == A.PLACEBO_DRAWS and meta["days"] == len(DB_DAYS) and meta["sectors"] == len(e["sectors"])
    g = e["sectors"]["zz_gamma"]
    assert g["members"] == 6 and g["ret"][5] == pytest.approx(sum(closes[s][5] / closes[s][4] - 1 for s in GAMMA) / 6, abs=1e-6)
    assert e["bench"]["closes"] == bench and BENCH_KEY in e["bench"]["source"] and e["bench"]["last"] == AS_DB.isoformat()
    assert set(e["factors"]) == set(A.TRIGGER_FACTORS) and e["factors"]["brent"]["points"][-1][0] <= (AS_DB - timedelta(days=12)).isoformat()
    kinds = sorted((x["kind"], x["entity"]) for x in e["events"])
    assert kinds == [("peer_guidance_cut", "zz_gamma"), ("tariff", "market"), ("usfda", PHARMA)]           # not the lifted alert, the routine notice or the later letter
    fda = next(x for x in e["events"] if x["kind"] == "usfda")
    assert fda["sector"] == "zz_pharma" and fda["precision"] == "minute" and fda["at"].startswith(DB_DAYS[260].isoformat())
    assert e["closes"][PHARMA] == closes[PHARMA] and meta["stocks"] == 1 and meta["events"] == 3
    async with store.pool.acquire() as conn:
        logged = await conn.fetch("SELECT event_kind, url FROM world_event_log WHERE url LIKE 'https://example.org/t639-%' ORDER BY url")
    assert [r["url"].rsplit("-", 1)[1] for r in logged] == ["fda", "late", "peer", "tariff"]                # the later item is logged, not read
    red, rmeta = await export(store, limit=35)
    assert red["scope"] == "reduced" and red["closes"] == {} and red["placeboDraws"] == AT.REDUCED_DRAWS and rmeta["sectors"] == meta["sectors"]
    out = A.compute(e)
    eps = eps_of(out, "brent_up_5pct_week")
    assert [x["start"] for x in eps] == [DB_DAYS[100].isoformat(), DB_DAYS[160].isoformat()]
    used = [dict(zip(A.EVENT_COLUMNS, r)) for r in out["events"]]
    assert {x["kind"]: x["status"] for x in used} == {"usfda": "used", "tariff": "used", "peer_guidance_cut": "used"}


@pytest.mark.asyncio
async def test_look_ahead_later_data_does_not_change_a_past_snapshot(store, monkeypatch):  # noqa: F811
    await seed(store, monkeypatch)
    before, _ = await export(store)
    async with store.pool.acquire() as conn:     # the next days arrive: sessions, a late Brent figure for an old date, a new stored item
        nxt = [AS_DB + timedelta(days=k) for k in (3, 4, 5)]
        await conn.copy_records_to_table("daily_candles", columns=["symbol", "day", "close", "exch"], records=[(s, d, 100.0, "NSE") for s in SYMS for d in nxt])
        await conn.execute("INSERT INTO macro_points (series, d, v) VALUES ('glob.dcoilbrenteu', $1, 120) ON CONFLICT DO NOTHING", AS_DB - timedelta(days=2))
        url = "https://example.org/t639-later2"
        await conn.execute("INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, fetched_at, language, kind) "
                           "VALUES ('ustr-press', $1, $2, $2, 'USTR tariff action', $3, $4, $4, 'en', 'official')",
                           wire.digest(url), url, wire.simhash("USTR tariff action"), _ist(AS_DB + timedelta(days=4)))
    after, _ = await export(store)
    assert A.inputs_hash(after) == A.inputs_hash(before) and A.compute(after)["snapshotId"] == A.compute(before)["snapshotId"]
    later, _ = await export(store, as_of=AS_DB + timedelta(days=5))
    assert A.inputs_hash(later) != A.inputs_hash(before) and len(later["events"]) == 5


@pytest.mark.asyncio
async def test_results_make_an_immutable_snapshot_and_the_same_inputs_make_the_same_one(store, monkeypatch):  # noqa: F811
    await seed(store, monkeypatch)
    e, meta = await export(store)
    out = A.compute(e)
    spec = tasks.TASKS["analog-stats"]
    async with store.pool.acquire() as conn:
        await ledger.record_export(conn, spec, "manual-an-0001", meta["symbols"])
        code, ans = await ledger.apply(conn, spec, "manual-an-0001", payload(out))
        assert code == 200 and ans["status"] == "stored" and ans["rows"] == len(out["rows"]) + len(out["eventStats"])
        snap = await conn.fetchrow("SELECT * FROM analog_snapshots")
        assert snap["snapshot_id"] == out["snapshotId"] and snap["status"] == "complete" and snap["scope"] == "full" and snap["episodes"] == 2
        assert snap["events"] == 3 and json.loads(snap["meta"])["benchmark"]["source"].endswith(f"[{BENCH_KEY}]")
        assert await conn.fetchval("SELECT count(*) FROM analog_triggers WHERE snapshot_id = $1", out["snapshotId"]) == 2
        r = await conn.fetchrow("SELECT * FROM analog_stats WHERE trigger = 'brent_up_5pct_week' AND entity = 'zz_gamma' AND horizon = 5")
        assert r["status"] == "n_too_small" and r["n"] == 2 and r["median"] is None and r["sample_end"] <= AS_DB and r["as_of"] == AS_DB
        ev = await conn.fetchrow("SELECT * FROM event_study_events WHERE event_kind = 'usfda'")
        assert ev["entity"] == PHARMA and ev["status"] == "used" and ev["day0"] == DB_DAYS[260] and ev["source_id"] == "et-markets"
        for sql in ("UPDATE analog_stats SET n = 9", "UPDATE analog_triggers SET size = 0", "UPDATE event_study_stats SET n = 9",
                    "UPDATE event_study_events SET beta = 0", "UPDATE analog_snapshots SET as_of = as_of - 1"):
            with pytest.raises(Exception, match="immutable"):
                await conn.execute(sql)
        code, ans = await ledger.apply(conn, spec, "manual-an-0002", payload(out, "manual-an-0002"))
        assert code == 200 and ans["status"] == "stored" and await conn.fetchval("SELECT count(*) FROM analog_snapshots") == 1
        bad = payload(out, "manual-an-0003")
        next(x for x in bad["rows"] if x[5] == "n_too_small")[7] = 1.0
        code, ans = await ledger.apply(conn, spec, "manual-an-0003", bad)
        assert code == 422 and "carries no figure" in ans["detail"]
        bad2 = {**payload(out, "manual-an-0004"), "snapshotId": "an-20100101-000000000000"}
        assert (await ledger.apply(conn, spec, "manual-an-0004", bad2))[0] == 422
        assert await conn.fetchval("SELECT count(*) FROM analog_stats") == len(out["rows"])
        summary = await AT.summary_analog_stats(conn)
    assert summary["asOf"] == AS_DB.isoformat() and summary["snapshotId"] == out["snapshotId"] and summary["rows"] == ans.get("rows", summary["rows"])
    brent = next(t for t in summary["analogs"]["triggers"] if t["key"] == "brent_up_5pct_week")
    assert brent["episodes"] == 2 and brent["figures"] == 0 and summary["analogs"]["eventCount"] == 3
    peer = next(k for k in summary["analogs"]["events"] if k["key"] == "peer_guidance_cut")
    assert peer["identification"] == "unverified" and peer["events"] == 1 and "N too" in summary["note"]


@pytest.mark.asyncio
async def test_old_snapshots_are_removed_whole_but_the_newest_full_one_stays(store, monkeypatch):  # noqa: F811
    await seed(store, monkeypatch)
    e, _ = await export(store)
    spec = tasks.TASKS["analog-stats"]
    full = payload(A.compute(e), "manual-an-full")
    async with store.pool.acquire() as conn:
        assert (await ledger.apply(conn, spec, "manual-an-full", full))[1]["status"] == "stored"
        for k in range(AT.KEEP_SNAPSHOTS + 2):
            ek = json.loads(json.dumps(e))
            ek.update(scope="reduced", closes={}, placeboDraws=AT.REDUCED_DRAWS)
            ek["bench"]["closes"][-1] *= 1 + 0.001 * (k + 1)
            p = payload(A.compute(ek), f"manual-an-red{k:02d}")
            assert (await ledger.apply(conn, spec, p["runId"], p))[1]["status"] == "stored"
        assert await conn.fetchval("SELECT count(*) FROM analog_snapshots") == AT.KEEP_SNAPSHOTS + 1
        assert await conn.fetchval("SELECT count(*) FROM analog_snapshots WHERE snapshot_id = $1", full["snapshotId"]) == 1
        assert await conn.fetchval("SELECT count(*) FROM analog_stats s WHERE NOT EXISTS (SELECT 1 FROM analog_snapshots a WHERE a.snapshot_id = s.snapshot_id)") == 0


@pytest.mark.asyncio
async def test_the_impact_stats_job_sends_analog_stats_and_falls_back_on_the_server(store, monkeypatch):  # noqa: F811
    await seed(store, monkeypatch)
    monkeypatch.setattr(tasks, "ist_today", lambda now=None: AS_DB)
    night = datetime(2026, 12, 8, 18, 0, tzinfo=timezone.utc)       # Tuesday 23:30 IST
    res = await dispatch.run(store, now=night, env={"OFFLOAD_SECRET": "k" * 40}, job="offload-dispatch")
    assert "analog-stats" not in res["tasks"]
    res = await dispatch.run(store, now=night, env={"OFFLOAD_SECRET": "k" * 40}, job="impact-stats", only="analog-stats")
    t = res["tasks"]["analog-stats"]
    assert res["status"] == "partial" and t["sent"] is False and t["why"].startswith("no-key") and t["fallback"]["status"] == "stored"
    assert "the 35 sectors' analogs and event studies" in res["error"]
    async with store.pool.acquire() as conn:
        snap = await conn.fetchrow("SELECT * FROM analog_snapshots")
        assert snap["scope"] == "reduced" and snap["as_of"] == AS_DB and json.loads(snap["meta"])["placeboDraws"] == AT.REDUCED_DRAWS
        assert await conn.fetchval("SELECT count(*) FROM event_study_events WHERE event_kind = 'usfda' AND status = 'no_prices'") == 1  # no single companies
        f = await ledger.facts(conn, tasks.TASKS["analog-stats"])
    row = ledger.job_row(tasks.TASKS["analog-stats"], f, night + timedelta(minutes=5))
    assert row["state"] == "degraded" and row["slaKind"] == "session"
    sat = datetime(2026, 12, 12, 18, 0, tzinfo=timezone.utc)        # Saturday night: the sector job's; impact-stats does not start
    assert not WEEKDAY_NIGHTS.ok(sat.astimezone(A.IST))


async def _mfa_admin(app, email):  # noqa: F811
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


async def _desk(app, on):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    wapi._flag["at"] = 0.0


@pytest.mark.asyncio
async def test_the_read_routes_follow_the_desk_switch_and_give_each_figure_n_sample_and_method(app, anon, monkeypatch):  # noqa: F811
    store = app.state.store  # noqa: F811
    await seed(store, monkeypatch)
    e, _ = await export(store)
    out = A.compute(e)
    async with store.pool.acquire() as conn:
        assert (await ledger.apply(conn, tasks.TASKS["analog-stats"], "manual-an-read", payload(out, "manual-an-read")))[1]["status"] == "stored"
    await _desk(app, False)
    try:
        for path in ("/api/world/analogs", "/api/world/analogs?trigger=brent_up_5pct_week", "/api/world/events", "/api/world/events?kind=usfda"):
            r = await anon.get(path)
            assert r.status_code == 403 and r.json()["detail"]["status"] == "desk_closed", path
        member = await signed_in(app, "analogs-member@example.com", plan="platinum")
        assert (await member.get("/api/world/analogs")).json()["detail"]["status"] == "desk_closed"
        assert (await member.get("/api/world/events")).json()["detail"]["status"] == "desk_closed"
        admin = await _mfa_admin(app, "analogs-admin@example.com")
        r = await admin.get("/api/world/analogs")
        assert r.status_code == 200 and "private" in r.headers["cache-control"]
        body = r.json()
        assert body["caption"].startswith("Past co-movement, not a forecast") and body["minN"] == 8 and body["rows"] == []
        assert body["snapshot"]["snapshotId"] == out["snapshotId"] and body["snapshot"]["asOf"] == AS_DB.isoformat() and body["method"]
        brent = next(t for t in body["triggers"] if t["key"] == "brent_up_5pct_week")
        assert brent["closed"] == 2 and brent["publicationLagDays"] == 12 and brent["episodes"][0]["start"] == DB_DAYS[100].isoformat()
        assert body["coolingOff"] == {"days": 30, "sessions": 20}
        rows = (await admin.get("/api/world/analogs?trigger=brent_up_5pct_week&sector=zz_gamma")).json()["rows"]
        assert {(x["entity"], x["horizon"]) for x in rows} == {(s, h) for s in ("zz_gamma", "nifty500") for h in (1, 5, 20)}
        g5 = next(x for x in rows if x["entity"] == "zz_gamma" and x["horizon"] == 5)
        assert g5["status"] == "n_too_small" and g5["n"] == 2 and g5["median"] is None and g5["sampleStart"] and g5["nNeeded"] == 8
        assert g5["line"].startswith("N too small: 2 episodes from ") and g5["name"] == "Test gamma" and g5["asOf"] == AS_DB.isoformat()
        one = (await admin.get("/api/world/analogs?sector=zz_gamma&horizon=1")).json()["rows"]
        assert one and {x["horizon"] for x in one} == {1}
        for bad in ("/api/world/analogs?trigger=gold", "/api/world/analogs?sector=Bad-Code", "/api/world/analogs?horizon=3",
                    "/api/world/events?kind=war", "/api/world/events?kind=usfda&sector=Bad-Code"):
            assert (await admin.get(bad)).status_code == 400, bad
        ev = (await admin.get("/api/world/events")).json()
        assert ev["snapshot"]["snapshotId"] == out["snapshotId"] and ev["rows"] == [] and ev["estimation"] == {"sessions": 120, "gap": 10, "min": 60}
        kinds = {k["key"]: k for k in ev["kinds"]}
        assert kinds["usfda"]["found"] == 1 and kinds["usfda"]["identification"] == "checked" and kinds["usfda"]["note"] is None
        assert kinds["peer_guidance_cut"]["identification"] == "unverified" and kinds["peer_guidance_cut"]["note"] == AA.UNVERIFIED
        fda = (await admin.get("/api/world/events?kind=usfda")).json()
        named = [x for x in fda["rows"] if x["entityType"] == "stocks"]
        assert [x["window"] for x in named] == ["0_1", "0_5", "m1_5"] and all(x["status"] == "n_too_small" and x["n"] == 1 for x in named)
        assert all(x["line"].startswith("N too small: 1 US FDA") and x["meanCar"] is None for x in named)
        item = fda["events"][0]
        assert item["title"] == NEWS[0][4] and item["url"] == "https://example.org/t639-fda" and item["day0"] == DB_DAYS[260].isoformat()
        assert item["source"] == "et-markets" and item["sourceName"] and item["entity"] == PHARMA
        peer = (await admin.get("/api/world/events?kind=peer_guidance_cut")).json()
        assert peer["rows"] and all(x["note"] == AA.UNVERIFIED for x in peer["rows"])
        for x in rows + fda["rows"] + peer["rows"]:
            assert not wording(x["line"]) and not [w for w in CAUSAL if w in x["line"].lower()]
        await _desk(app, True)
        assert (await member.get("/api/world/analogs?trigger=brent_up_5pct_week")).status_code == 200
        assert (await member.get("/api/world/events?kind=tariff")).status_code == 200
        # Part 16 (D106): the company rows wait for the world_company_stats switch; the sector rows and the events' dates and sources do not
        await _company_stats(app, False)
        off = (await member.get("/api/world/events?kind=usfda")).json()
        assert off["companyStats"]["shown"] is False and off["rows"] and not [x for x in off["rows"] if x["entityType"] == "stocks"]
        held = [x for x in off["events"] if x["entityType"] == "stock"]
        assert held and all(x["beta"] is None and x["car"] == {"0_1": None, "0_5": None, "m1_5": None} and x["held"] and x["day0"] for x in held)
        assert [x for x in fda["rows"] if x["entityType"] == "sector"] == [x for x in off["rows"] if x["entityType"] == "sector"]
        await _company_stats(app, True)
        on = (await member.get("/api/world/events?kind=usfda")).json()
        assert "companyStats" not in on and [x for x in on["rows"] if x["entityType"] == "stocks"] == named
        assert [x for x in on["events"] if x["entityType"] == "stock"] == [x for x in fda["events"] if x["entityType"] == "stock"]
    finally:
        await _desk(app, False)
        await _company_stats(app, False)


async def _company_stats(app, on):
    from finlit.world import flags
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("INSERT INTO feature_flags (name, enabled) VALUES ('world_company_stats', $1) ON CONFLICT (name) DO UPDATE SET enabled = $1", on)
    flags.reset()
