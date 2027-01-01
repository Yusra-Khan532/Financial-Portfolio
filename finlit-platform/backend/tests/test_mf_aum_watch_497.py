"""Task #497: the mutual fund AUM watch. The rule of the team's brief (1 Dec 2026), on series shaped like its sample funds."""
import random
from datetime import date

from finlit import mfaum as A

MONTHS = A.months_between(date(2024, 5, 1), date(2026, 10, 1))      # the brief's window: May 2024 to Oct 2026 (30 months)


def series(start: float, monthly, seed: int):
    rnd, out, a = random.Random(seed), [], start
    for i, m in enumerate(MONTHS):
        if i:
            a *= 1 + monthly(m) + rnd.uniform(-0.004, 0.004)
        out.append((m, a))
    return out


def group(extra, n_peers=8, grp="1:1:4", name="Small Cap Fund"):
    rows = []
    for k in range(n_peers):
        rows += [(f"peer{k}", m, a, grp, name) for m, a in series(5000 + 900 * k, lambda m: 0.012, seed=k + 1)]
    for fkey, s in extra.items():
        rows += [(fkey, m, a, grp, name) for m, a in s]
    return rows


def verdict(rows, fkey):
    return next(v for v in A.detect(rows) if v.fkey == fkey)


def test_a_sudden_rise_is_flagged_with_since_how_much_similar_funds_and_still_moving():
    osprey = series(16000, lambda m: 0.012 + (0.07 if m >= date(2026, 5, 1) else 0), seed=99)
    v = verdict(group({"osprey": osprey}), "osprey")
    f = v.flag
    assert f and f["dir"] == "up" and f["sinceLabel"] == "Apr 2026" and f["months"] == 6 and f["status"] == "still moving"
    a0 = dict(osprey)[date(2026, 4, 1)]; a1 = dict(osprey)[date(2026, 10, 1)]
    assert abs(f["changeCrore"] - (a1 - a0)) < 0.01 and abs(f["changePct"] - (a1 / a0 - 1) * 100) < 0.01
    assert 5 < f["peerPct"] < 10 and f["band"] == 1.5 and f["group"] == "Small Cap Fund" and f["asOfLabel"] == "Oct 2026"
    assert f["text"].startswith(f"AUM rose ₹{A.crore(a1 - a0)} Cr (+") and "since Apr 2026 while similar funds (Small Cap Fund) moved +" in f["text"]
    assert f["text"].endswith("its usual month is within ±1.5%. Still moving.")


def test_a_fall_that_then_settles_reads_moved_then_held():
    thistle = series(11000, lambda m: 0.012 - (0.06 if date(2026, 6, 1) <= m <= date(2026, 8, 1) else 0), seed=7)
    f = verdict(group({"thistle": thistle}), "thistle").flag
    assert f and f["dir"] == "down" and f["sinceLabel"] == "May 2026" and f["status"] == "moved, then held"
    assert f["text"].startswith("AUM fell ₹") and f["changePct"] < 0


def test_a_fund_that_usually_outgrows_similar_funds_says_its_usual_pace():
    # task #497 check (11 Dec 2026): Parag Parikh Flexi Cap usually grows 1.8% a month faster than similar funds; flagged for only keeping pace with
    # them, its note read "+25.3% while similar funds moved +27.7%; its usual month is within ±2.0%" and looked in line. The usual pace is now said.
    fast = series(16000, lambda m: 0.012 + (0.025 if m < date(2026, 3, 1) else 0), seed=31)
    f = verdict(group({"fast": fast}), "fast").flag
    assert f and f["dir"] == "down" and f["sinceLabel"] == "Feb 2026" and 2.0 < f["usual"] < 2.5
    assert f["changePct"] > f["peerPct"] - 1                                  # in rupees it grew about as much as similar funds ...
    assert f"its usual month runs {f['usual']:.1f}% ahead of similar funds, give or take {f['band']:.1f}%." in f["text"]   # ... which is far below its usual pace


def test_a_move_given_back_reads_moved_then_reversed_not_held():
    # task #497 check (11 Dec 2026): an alert whose move was mostly given back read "Moved, then held" (JM Liquid: flagged up, now 51 points below)
    back = series(12000, lambda m: 0.012 + (0.12 if m == date(2026, 6, 1) else 0) - (0.022 if date(2026, 7, 1) <= m <= date(2026, 10, 1) else 0), seed=41)
    f = verdict(group({"back": back}), "back").flag
    assert f and f["dir"] == "up" and f["sinceLabel"] == "May 2026" and f["status"] == "moved, then reversed"
    assert f["text"].endswith("its usual month is within ±1.5%. Moved, then reversed.") and f["usual"] is not None and abs(f["usual"]) < 0.5


def test_smaller_moves_in_the_same_direction_that_keep_adding_up_are_flagged():
    aurelia = series(23000, lambda m: 0.012 - (0.022 if m >= date(2026, 3, 1) else 0), seed=3)     # about 2.2% a month behind similar funds, never one big month
    f = verdict(group({"aurelia": aurelia}), "aurelia").flag
    assert f and f["dir"] == "down"
    assert date(2026, 3, 1) <= date.fromisoformat(f["since"]) <= date(2026, 4, 1)


def test_funds_that_move_with_similar_funds_are_not_flagged_and_say_so():
    for v in A.detect(group({})):
        assert v.flag is None and v.why.startswith("In line: its AUM moved with similar funds (Small Cap Fund)")


def test_a_fund_is_not_judged_when_too_small_too_young_or_with_too_few_similar_funds():
    tiny = series(40, lambda m: 0.012 + (0.2 if m >= date(2026, 9, 1) else 0), seed=5)           # about Rs 80 Cr after its jumps
    assert verdict(group({"tiny": tiny}), "tiny").why == "Not judged: under ₹100 Cr, where one investor can move the fund."
    young = [(m, a) for m, a in series(4000, lambda m: 0.012, seed=6) if m >= date(2026, 1, 1)]
    assert verdict(group({"young": young}), "young").why == "Not judged yet: 9 of the 12 monthly changes it needs are on file; more months load each night."
    lonely = group({"solo": series(3000, lambda m: 0.01, seed=8)}, n_peers=2, grp="2:3:9", name="Floater Fund")
    assert verdict(lonely, "solo").why == "Not judged: fewer than 4 similar funds in Floater Fund."


def test_an_alert_stays_six_months_after_the_last_unusual_month_then_clears():
    old = series(9000, lambda m: 0.012 + (0.15 if m == date(2025, 9, 1) else 0), seed=11)       # one jump, 13 months before Oct 2026
    v = verdict(group({"old": old}), "old")
    assert v.flag is None and v.why == "In line now: its last unusual month was Sep 2025, more than 6 months ago."
    recent = series(9000, lambda m: 0.012 + (0.15 if m == date(2026, 6, 1) else 0), seed=11)      # 4 months before Oct 2026: still on
    f = verdict(group({"recent": recent}), "recent").flag
    assert f and f["sinceLabel"] == "May 2026" and f["status"] == "moved, then held"


def test_each_fund_is_held_to_its_own_history_and_never_tighter_than_1_5_percent():
    noisy = series(8000, lambda m: 0.012, seed=21)
    rnd = random.Random(4)
    noisy = [(m, a * (1 + rnd.uniform(-0.05, 0.05))) for m, a in noisy]                          # a fund that always swings about +/-5% a month
    v = verdict(group({"noisy": noisy}), "noisy")
    assert v.flag is None and "usual month is within ±" in v.why and float(v.why.split("±")[1].split("%")[0]) > 2


def test_rupee_crore_in_indian_grouping_and_month_helpers():
    assert A.crore(8903) == "8,903" and A.crore(147064) == "1,47,064" and A.crore(451.4) == "451"
    assert A.last_complete_month(date(2026, 12, 3)) == date(2026, 11, 1) and A.month_end(date(2024, 2, 1)) == date(2024, 2, 29)


# ------------------------------------------------------------------------------------------------------------------ the job step and the API (Postgres)
import json

import pytest

from finlit.disclosure_parsers import amfi
from test_auth import app, signed_in  # noqa: F401,E402
from test_integration import ingested, store  # noqa: F401,E402


class FakeIdx:
    def resolve(self, names):
        n = names[0]
        return (("fam-" + n.split(" ")[0].lower()), "") if n.startswith(("Alpha", "Beta", "Gamma", "Delta", "Eps", "Zeta", "Osprey")) else (None, "no match")


def fake_amfi(levels, fail_month=None):
    """AMFI's two endpoints: one sub-category (Small Cap Fund) under category 1; the fund-performance list for a day gives each fund's AUM that month."""
    asked = []

    async def get_json(client, url, method="GET", json=None):
        if url.endswith("getsubcategory"):
            return {"data": [{"id": 4, "name": "Small Cap Fund"}] if json["category"] == 1 else []}
        d = date(*[int(x) if i != 1 else ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"].index(x) + 1
                   for i, x in enumerate(json["reportDate"].split("-"))][::-1])
        asked.append(json["reportDate"])
        if json["maturityType"] != 1 or json["category"] != 1:                                 # one group only
            return {"validationStatus": "SUCCESS", "data": []}
        m = date(d.year, d.month, 1)
        if d.weekday() >= 5:                                                                     # as AMFI does: a weekend answers with part of the list
            return {"validationStatus": "SUCCESS", "data": [{"schemeName": "Alpha Small Cap Fund", "navDate": json["reportDate"], "dailyAUM": 1.0}]}
        if fail_month and m == fail_month:
            raise RuntimeError("AMFI timed out")
        rows = [{"schemeName": f"{n} Small Cap Fund", "navDate": d.strftime("%d-%b-%Y"), "dailyAUM": lv[m]} for n, lv in levels.items() if m in lv]
        rows.append({"schemeName": "Unknown House Small Cap Fund", "navDate": d.strftime("%d-%b-%Y"), "dailyAUM": 999})   # not in mf_schemes: left out
        return {"validationStatus": "SUCCESS", "data": rows}
    return get_json, asked


def levels_for(today):
    last = A.last_complete_month(today)
    ms = A.months_between(A.add_months(last, -16), last)
    out = {}
    for k, n in enumerate(["Alpha", "Beta", "Gamma", "Delta", "Eps", "Zeta"]):
        out[n] = {m: 4000 * (1 + 0.1 * k) * (1.012 ** i) * (1 + 0.003 * ((i * (k + 3)) % 3 - 1)) for i, m in enumerate(ms)}
    out["Osprey"] = {m: 16000 * (1.012 ** i) * (1.07 ** max(0, i - 12)) for i, m in enumerate(ms)}               # breaks away in the last 4 months
    return out


@pytest.mark.integration
async def test_the_aum_history_step_fills_months_newest_first_and_the_watch_flags_the_fund(app, monkeypatch):  # noqa: F811
    monkeypatch.setattr(A, "MIN_MONTH_FUNDS", 3)
    monkeypatch.setattr(A, "PROBE_MIN", 2)                                                     # the fake list is 7 funds; a weekend gives 1
    monkeypatch.setattr(A, "START", date(2025, 1, 1))
    today = date(2026, 12, 3)
    lv = levels_for(today)
    pool = app.state.store.pool
    async with pool.acquire() as c:
        await c.execute("TRUNCATE mf_aum_month, mf_aum_months, mf_aum_watch")                   # the shared test database keeps tables between runs
        for k, n in enumerate(["Alpha", "Beta", "Gamma", "Delta", "Eps", "Zeta", "Osprey"]):
            await c.execute("""INSERT INTO mf_schemes (code, name, isin, amc, scheme_type, category, plan, option_class, family, nav, nav_date)
                               VALUES ($1, $2, $3, 'Test AMC', 'Open Ended', 'Equity Scheme - Small Cap Fund', 'Direct', 'Growth', $4, 10, $5)
                               ON CONFLICT (code) DO UPDATE SET family = EXCLUDED.family""", 497000 + k, f"{n} Small Cap Fund - Direct Plan - Growth", f"INF497{k:06d}", "fam-" + n.lower(), today)
    get_json, asked = fake_amfi(lv, fail_month=date(2025, 9, 1))
    r1 = await A.step_aum_history(pool, None, FakeIdx(), today, get_json=get_json, url_perf="https://x/fundperformance", url_sub="https://x/getsubcategory",
                                  parse=amfi.parse_performance, per_run=6)
    assert r1["months"] == ["Nov 2026", "Oct 2026", "Sep 2026", "Aug 2026", "Jul 2026", "Jun 2026", "May 2026"] and r1["status"] == "ok"
    assert "30-Nov-2026" in asked and "29-Nov-2026" not in asked                                  # Mon 30 Nov answered at once: no step back
    assert "31-Oct-2026" not in asked and "30-Oct-2026" in asked                                # Sat 31 Oct is never asked: Fri 30 Oct used
    async with pool.acquire() as c:
        assert await c.fetchval("SELECT day FROM mf_aum_months WHERE month = '2026-10-01'") == date(2026, 10, 30)
    async with pool.acquire() as c:
        day = await c.fetchval("SELECT day FROM mf_aum_months WHERE month = '2026-11-01'")
        assert day == date(2026, 11, 30)                                                        # the last working day AMFI answers for
        assert await c.fetchval("SELECT count(*) FROM mf_aum_month WHERE month = '2026-11-01'") == 7     # the unknown house is left out
        assert await c.fetchval("SELECT why FROM mf_aum_watch WHERE fkey = 'fam-osprey'") == "Not judged yet: 6 of the 12 monthly changes it needs are on file; more months load each night."
    # 6 Dec 2026 (rework): a fund not judged yet reads "pending", never "clear", and its report already shows the brief's row of figures
    cp = await signed_in(app, "aumwatch-pending@example.com", plan="free")
    wp = (await cp.get("/api/mf/497001/aum-watch")).json()   # a fund the rest of this test does not read (the route keeps each answer for 15 minutes)
    assert wp["status"] == "pending" and wp["why"].startswith("Not judged yet: 6 of the 12") and wp["monthsLoaded"] == 7 and wp["monthsNeeded"] == 13
    assert wp["figures"]["monthLabel"] == "Nov 2026" and wp["figures"]["aumCrore"] == wp["series"][-1]["crore"] and wp["figures"]["unusualSince"] is None
    assert wp["figures"]["chg1"] == round((wp["series"][-1]["crore"] / wp["series"][-2]["crore"] - 1) * 100, 2) and wp["figures"]["chg12"] is None   # 12 months not on file yet
    await cp.aclose()
    r2 = await A.step_aum_history(pool, None, FakeIdx(), today, get_json=get_json, url_perf="https://x/fundperformance", url_sub="https://x/getsubcategory",
                                  parse=amfi.parse_performance, per_run=12)
    assert "Sep 2025: RuntimeError" in r2["failed"] and r2["status"] == "partial"             # one month failing never stops the others
    assert r2["flagged"] == 1
    async with pool.acquire() as c:
        flag = json.loads(await c.fetchval("SELECT flag FROM mf_aum_watch WHERE fkey = 'fam-osprey'"))
    assert flag["dir"] == "up" and flag["sinceLabel"] == "Jul 2026" and flag["status"] == "still moving" and flag["group"] == "Small Cap Fund"

    c = await signed_in(app, "aumwatch@example.com", plan="free")
    rows = (await c.get("/api/mf/rows?codes=497006,497000")).json()["items"]
    assert rows[0]["aumWatch"]["text"] == flag["text"] and rows[0]["aumWatch"]["status"] == "still moving"
    assert "aumWatch" not in rows[1]                                                            # a fund in line carries no dot
    w = (await c.get("/api/mf/497006/aum-watch")).json()
    assert w["status"] == "flag" and w["flag"]["sinceLabel"] == "Jul 2026" and w["source"].startswith("AMFI fund performance")
    assert w["series"][0]["index"] == 100.0 and w["series"][-1]["index"] > 140 and 115 < w["series"][-1]["peerIndex"] < 125
    f = w["figures"]
    assert f["unusualSince"] == "Jul 2026" and f["monthLabel"] == "Nov 2026" and f["chg12"] is not None and f["chg3"] > f["chg1"] > 0   # the brief's row: 1, 3, 12 months
    w0 = (await c.get("/api/mf/497000/aum-watch")).json()
    assert w0["status"] == "clear" and w0["why"].startswith("In line: its AUM moved with similar funds (Small Cap Fund)")
    assert w0["figures"]["unusualSince"] is None and w0["figures"]["aumCrore"] > 0
    assert (await c.get("/api/mf/1/aum-watch")).json() == {"status": "none", "why": "This scheme is not matched to a fund in AMFI's fund-performance list, so its AUM is not watched."}
    await c.aclose()


async def test_the_nightly_job_runs_the_aum_history_step(monkeypatch):
    """The worker runs refresh-portfolios with STEP_NAMES (plus the fund houses) as its list of steps. "aum-history" was missing from that list,
    so the step never ran at night and every fund read 'still being loaded'. Every step refresh() knows must be in the list."""
    from finlit import portfolios as P

    ran = []

    def fake(name):
        async def step(*a, **k):
            ran.append(name)
            return {"status": "ok"}
        return step

    class Idx:
        by_code = dict.fromkeys(range(2000))

    async def idx(pool):
        return Idx()

    class Client:
        async def aclose(self):
            pass

    class Store:
        pool = None

    monkeypatch.setattr(P, "load_index", idx)
    for n in ("step_isin", "step_performance", "step_loads", "step_managers", "step_ter"):
        monkeypatch.setattr(P, n, fake(n.removeprefix("step_")))
    monkeypatch.setattr(P.mfaum, "step_aum_history", fake("aum-history"))
    monkeypatch.setattr(P, "ADAPTERS", [])
    assert "aum-history" in P.STEP_NAMES
    out = await P.refresh(Store(), only=list(P.STEP_NAMES), client=Client(), today=date(2026, 12, 5))
    assert set(ran) == {"isin", "performance", "aum-history", "loads", "managers", "ter"} == set(out["steps"]) == set(P.STEP_NAMES)
    assert out["status"] == "ok"


def test_a_flag_stored_before_the_change_reads_with_one_start_month():
    """Task #961, fix 8: the live note of Parag Parikh Flexi Cap said both "since Apr 2026" and "since Mar 2026"."""
    old = {"dir": "down", "since": "2026-04-01", "sinceLabel": "Apr 2026", "fromMonth": "2026-03-01", "changeCrore": 32595.62, "changePct": 25.27, "peerPct": 29.77, "group": "Flexi Cap",
           "band": 2.0, "usual": 1.81, "status": "moved, then held", "text": "AUM rose since Apr 2026"}
    new = A.one_start(old)
    assert new["sinceLabel"] == "Mar 2026" and new["since"] == "2026-04-01" and old["sinceLabel"] == "Apr 2026"
    assert new["text"] == ("AUM rose ₹32,596 Cr (+25.3%) since Mar 2026 while similar funds (Flexi Cap) moved +29.8%; its usual month runs 1.8% ahead of similar funds, "
                           "give or take 2.0%. Moved, then held.")
    assert A.one_start(None) is None and A.one_start({"dir": "up"}) == {"dir": "up"}
