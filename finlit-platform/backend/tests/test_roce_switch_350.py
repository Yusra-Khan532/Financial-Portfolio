"""The switch of FinLit's own ROCE (migration 350, finlit/roce_switch.py; coordinator, 27 Dec 2026): the flag row only, off and safe to run
twice; the flip at read time for every report at once; a report without FinLit's figure blank with its reason, never the provider's; the score
rows moved with the switch in one transaction, their old value kept beside, so OFF is a full way back; the guard on the Console switch."""
import json
from pathlib import Path

import pytest

from finlit import roce_switch
from finlit.auth.entitlements import redact_section, strip_retired_score
from finlit.oneoff import UNPROVEN_LINE, period_items
from test_auth import app  # noqa: F401
from test_integration import ingested, store  # noqa: F401

MIGRATION = Path(roce_switch.__file__).parent / "migrations" / "350_roce_finlit_switch.sql"
MINE = {"value": 6.93, "period": "FY26", "label": "ROCE", "unit": "%", "better": "higher", "group": "returns", "rule": "finlit", "roceBasis": "B"}


@pytest.fixture(autouse=True)
def fresh():
    roce_switch.reset()
    roce_switch._cache["on"] = False
    yield
    roce_switch.reset()
    roce_switch._cache["on"] = False


def ratios(mine=True):
    v = {"latest": {"roe": {"value": 9.1}, "roce": {"value": 7.29, "period": "FY26", "label": "ROCE", "unit": "%", "rule": "finedge"}},
         "history": {"periods": ["FY25", "FY26"], "rows": {"roe": [9.0, 9.1], "roce": [9.0, 7.29]}},
         "groups": [{"id": "returns", "keys": ["roe", "roce"]}], "blanks": {}, "oneOff": {"pe": None, "roce": {"level": "unproven"}}}
    if mine:
        v["roceFinlit"] = {"latest": dict(MINE), "blank": None, "history": [8.8, 6.93]}
    return v


def summary(keep=True):
    s = {"keyMetrics": [{"key": "pe", "value": 20.0}, {"key": "roce", "value": 7.29, "period": "FY26"}, {"key": "roe", "value": 9.1}],
         "strengths": [{"key": "roce", "title": "High ROCE"}, {"key": "roe", "title": "ROE"}], "watchouts": []}
    if keep:
        s["roceKeep"] = {"served": "provider", "finlit": dict(MINE)}
    return s


def test_the_migration_only_adds_the_flag_row_off_and_is_safe_to_run_twice():
    sql = [ln for ln in MIGRATION.read_text().splitlines() if ln.strip() and not ln.startswith("--")]
    assert sql == ["INSERT INTO feature_flags (name, enabled) VALUES ('roce_finlit', false) ON CONFLICT (name) DO NOTHING;"]


def test_off_nothing_served_changes_and_the_kept_figures_never_leave():
    for plan in ("free", "gold"):
        r = redact_section("ratios", ratios(), plan)
        assert r["latest"].get("roce", {}).get("value") in (7.29, None) and "roceFinlit" not in r and "roceProvider" not in r
        s = redact_section("summary", summary(), plan)
        assert [m["value"] for m in s["keyMetrics"] if m["key"] == "roce"] == [7.29] and "roceKeep" not in s
    r = strip_retired_score("ratios", ratios())
    assert r["oneOff"]["roce"] == {"level": "unproven"} and r["history"]["rows"]["roce"] == [9.0, 7.29]


def test_on_the_stored_figure_is_swapped_in_at_read_time_for_every_plan():
    roce_switch._cache["on"] = True
    r = strip_retired_score("ratios", ratios())
    assert r["latest"]["roce"]["value"] == 6.93 and r["latest"]["roce"]["rule"] == "finlit"
    assert r["history"]["rows"]["roce"] == [8.8, 6.93] and "roce" not in r["blanks"]
    assert "roceFinlit" not in r and "roceProvider" not in r
    assert r["groups"][0]["keys"] == ["roe", "roce"]
    assert r["oneOff"]["roce"] == {"kind": None, "level": "unproven", "line": UNPROVEN_LINE}   # found on the provider's: not rated now
    s = strip_retired_score("summary", summary())
    assert s["keyMetrics"][1] == {"key": "roce", "value": 6.93, "unit": "%", "label": "ROCE", "period": "FY26"}   # in its place
    assert [n["key"] for n in s["strengths"]] == ["roe"] and "roceKeep" not in s       # the note on the provider's ROCE goes
    free = redact_section("ratios", ratios(), "free")
    assert free["latest"].get("roce", {}).get("value") in (6.93, None) and free.get("blanks", {}).get("roce") is None


def test_on_a_report_without_finlits_figure_is_blank_with_its_reason_never_the_providers():
    roce_switch._cache["on"] = True
    r = strip_retired_score("ratios", ratios(mine=False))
    assert "roce" not in r["latest"] and "roce" not in r["history"]["rows"] and r["blanks"]["roce"] == roce_switch.ROCE_PENDING
    assert r["groups"][0]["keys"] == ["roe"]
    s = strip_retired_score("summary", summary(keep=False))
    assert [m["key"] for m in s["keyMetrics"]] == ["pe", "roe"] and [n["key"] for n in s["strengths"]] == ["roe"]
    blank = ratios()
    blank["roceFinlit"] = {"latest": None, "blank": "ROCE is not shown for banks", "history": None}   # FinLit's own is a stated blank
    r = strip_retired_score("ratios", blank)
    assert "roce" not in r["latest"] and r["blanks"]["roce"] == "ROCE is not shown for banks"


def test_a_report_built_with_the_switch_on_is_served_as_stored_and_both_ways_agree():
    from finlit import snapshot
    from test_finlit_roce import SHEET, TODAY, tables, view
    pl, pl_q, bs = tables()
    built_on = view()
    snapshot.finlit_roce(built_on, pl, pl_q, bs, False, "TESTCO", TODAY, SHEET, serve=True)
    built_off = view()
    snapshot.finlit_roce(built_off, pl, pl_q, bs, False, "TESTCO", TODAY, SHEET, serve=False)
    roce_switch._cache["on"] = True
    a = strip_retired_score("ratios", json.loads(json.dumps(built_on)))
    b = strip_retired_score("ratios", json.loads(json.dumps(built_off)))
    assert a == b and a["latest"]["roce"]["rule"] == "finlit"                       # the read-time flip serves what a rebuild stores
    assert built_on["roceProvider"]["value"] == 7.29                                   # the provider's kept beside, for OFF


def test_the_summary_keeps_the_other_roce_for_the_change_over(reliance_sections):
    s, r = reliance_sections["summary"], reliance_sections["ratios"]
    assert s["roceKeep"] == {"served": "provider", "finlit": r["roceFinlit"]["latest"]}
    assert [m["value"] for m in s["keyMetrics"] if m["key"] == "roce"] == [7.29]


def test_the_guard_says_why_in_plain_words():
    got = {"share": 0.9, "cShare": 0.5, "out": 3, "needShare": 0.95, "needCShare": 0.8, "aboveCr": 1000}
    why = roce_switch.refusal(got, False)
    assert "90.0% of companies above ₹1,000 Cr; 95% are needed" in why and "50.0% of those" in why and "do not remember the basis" in why
    assert "(rule C)" not in why and "(alerts.basis)" not in why                                    # plain words only (coordinator)
    assert roce_switch.refusal({**got, "share": 0.95, "cShare": 0.8}, True) == ""


class Table:
    roce_share, roce_c_share, roce_out = 0.97, 0.85, 12


class Short:
    roce_share, roce_c_share, roce_out = 0.6, 0.1, 12


@pytest.mark.integration
async def test_the_console_switch_moves_the_page_and_the_score_rows_and_off_gives_everything_back(app, monkeypatch):  # noqa: F811
    from finlit.screener import data as sdata
    from test_auth import new_client, signed_in
    from test_crawlers_678 import admin_with_mfa
    pool = app.state.store.pool
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'roce_finlit'") is False         # migration 350, off
        await conn.execute(MIGRATION.read_text())                                                              # run twice: no change
        assert await conn.fetchval("SELECT count(*) FROM feature_flags WHERE name = 'roce_finlit' AND NOT enabled") == 1
        rel = await conn.fetchrow("SELECT statement, roce::float8 AS roce, metrics FROM scores WHERE symbol = 'RELIANCE' ORDER BY statement LIMIT 1")
        # three more rows: one with no FinLit figure, one built before FinLit's own existed, one rebuilt with the switch on
        for sym, roce, metrics in (("NOFIG", 12.5, {"roce_finlit": 1.0, "roce_provider": 12.5}), ("OLDROW", 30.0, {"pe": 10.0}),
                                   ("BUILTON", 8.0, {"roce_finlit": 1.0, "roce_finlit_value": 8.0, "roce_provider": 15.0, "roce_basis": "finlit-C"})):
            await conn.execute("INSERT INTO scores (symbol, statement, model, overall, band, roce, metrics) VALUES ($1, 'consolidated', 'v', 50, 'average', $2, $3::jsonb)", sym, roce, json.dumps(metrics))
    async with pool.acquire() as conn:
        before = {r["symbol"]: (r["roce"], json.loads(r["metrics"]) if isinstance(r["metrics"], str) else r["metrics"])
                  for r in await conn.fetch("SELECT symbol, roce::float8 AS roce, metrics FROM scores WHERE statement = 'consolidated'")}
    m = json.loads(rel["metrics"]) if isinstance(rel["metrics"], str) else rel["metrics"]
    assert rel["roce"] == 7.29 and m["roce_finlit_value"] == 6.93 and m["roce_provider"] == 7.29 and m["roce_c"] == 1.0

    gold = await signed_in(app, "rocegold@example.com", plan="gold")
    off_ratios = (await gold.get("/api/stocks/RELIANCE/ratios")).content
    off_summary = (await gold.get("/api/stocks/RELIANCE")).json()
    assert json.loads(off_ratios)["latest"]["roce"]["value"] == 7.29
    admin = await admin_with_mfa(app, "roce@example.com")
    try:
        # the rows are not ready (too few FinLit figures, no alerts.basis): refused with the reason, nothing moves
        async def short(store):
            return Short()
        monkeypatch.setattr(sdata, "get_table", short)
        r = await admin.put("/api/admin/features/roce_finlit", json={"enabled": True})
        assert r.status_code == 409 and "are needed" in r.json()["detail"] and "remember the basis" in r.json()["detail"]
        async with pool.acquire() as conn:
            assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'roce_finlit'") is False
            assert await conn.fetchval("SELECT roce::float8 FROM scores WHERE symbol = 'RELIANCE' AND statement = $1", rel["statement"]) == 7.29
        listed = (await admin.get("/api/admin/features")).json()
        assert "roceSwitch" in listed and listed["roceSwitch"]["on"] is False

        async def ready(store):
            return Table()
        monkeypatch.setattr(sdata, "get_table", ready)
        async with pool.acquire() as conn:
            await conn.execute("ALTER TABLE alerts ADD COLUMN IF NOT EXISTS basis text")      # the search group's #944 step, stood in for here
        try:
            r = await admin.put("/api/admin/features/roce_finlit", json={"enabled": True})
            assert r.status_code == 200 and r.json()["scoresChanged"] >= 3
            on = (await gold.get("/api/stocks/RELIANCE/ratios")).json()
            assert on["latest"]["roce"]["value"] == 6.93 and on["latest"]["roce"]["rule"] == "finlit" and "roceProvider" not in on
            assert [k["value"] for k in (await gold.get("/api/stocks/RELIANCE")).json()["keyMetrics"] if k["key"] == "roce"] == [6.93]
            async with new_client(app) as anon:
                free = (await anon.get("/api/stocks/RELIANCE/ratios")).json()
                assert free["latest"].get("roce", {}).get("value") in (6.93, None)
            async with pool.acquire() as conn:
                rows = {r["symbol"]: (r["roce"], json.loads(r["metrics"]) if isinstance(r["metrics"], str) else r["metrics"])
                        for r in await conn.fetch("SELECT symbol, roce::float8 AS roce, metrics FROM scores WHERE statement = 'consolidated'")}
            assert rows["RELIANCE"][0] == 6.93 and rows["RELIANCE"][1]["roce_kept"] == 7.29 and rows["RELIANCE"][1]["roce_basis"] == "finlit-C"   # its quarters end at Mar 2026: the 31 Mar sheet is current
            assert rows["NOFIG"][0] is None and rows["NOFIG"][1]["roce_kept"] == 12.5 and "roce_basis" not in rows["NOFIG"][1]   # blank, never the provider's
            assert rows["OLDROW"][0] is None and rows["OLDROW"][1]["roce_kept"] == 30.0
            assert rows["BUILTON"] == before["BUILTON"]                                         # already FinLit's: left alone
            async with pool.acquire() as conn:   # the job a second time changes nothing more
                async with conn.transaction():
                    assert await roce_switch.set_scores(conn, True) == 0
            status = await roce_switch.status(app.state.store)
            assert status["on"] is True
        finally:
            r = await admin.put("/api/admin/features/roce_finlit", json={"enabled": False})      # off needs no guard
            assert r.status_code == 200
            async with pool.acquire() as conn:
                await conn.execute("ALTER TABLE alerts DROP COLUMN IF EXISTS basis")
        async with pool.acquire() as conn:
            after = {r["symbol"]: (r["roce"], json.loads(r["metrics"]) if isinstance(r["metrics"], str) else r["metrics"])
                     for r in await conn.fetch("SELECT symbol, roce::float8 AS roce, metrics FROM scores WHERE statement = 'consolidated'")}
        for sym in ("RELIANCE", "NOFIG", "OLDROW"):
            assert after[sym] == before[sym]                                                     # OFF is a full way back
        assert after["BUILTON"][0] == 15.0 and "roce_basis" not in after["BUILTON"][1]           # rebuilt while on: the provider's kept figure
        assert (await gold.get("/api/stocks/RELIANCE/ratios")).content == off_ratios             # the page byte for byte as before
        assert (await gold.get("/api/stocks/RELIANCE")).json() == off_summary
    finally:
        await admin.aclose()
        await gold.aclose()


def test_high_return_on_equity_is_return_on_equity_alone_so_lenders_come_in_by_themselves():
    # coordinator, 27 Dec 2026: the screen's name promises return on equity; one range, no ROCE (which lenders don't have on FinLit's basis)
    from finlit.screener.ready import BY_ID
    r = BY_ID["roe"]
    assert r.label == "High return on equity" and r.says == "Return on equity above 15%." and r.rules == {"roe": {"min": 15, "max": None}}


def _idea_ratios():
    # Vodafone Idea's shape: the P/E made by a gain of Rs 59,718 Cr in the four quarters; the provider's ROCE (38.47, FY26) found "most" too
    from finlit import oneoff
    line = "One-off items are inside this figure: a gain of ₹59,718 crore in the four quarters to Sep 2026. Without it, profit before tax would have been a loss of ₹22,740 crore."
    roce_line = "One-off items are inside this figure: a gain of ₹57,491 crore in FY26. Without it, profit before tax would have been a loss of ₹2,000 crore."
    v = {"latest": {"pe": {"value": 3.15, "period": "TTM", "label": "P/E"}, "roe": {"value": 25.0, "period": "TTM", "label": "ROE"},
                    "roce": {"value": 38.47, "period": "FY26", "label": "ROCE", "rule": "finedge"}},
         "history": {"periods": ["FY26"], "rows": {"roce": [38.47]}}, "groups": [{"id": "returns", "keys": ["roe", "roce"]}], "blanks": {},
         "oneOff": {"pe": {"kind": "gain", "level": "most", "exceptionalCr": 59718.0, "period": "the four quarters to Sep 2026", "pbtWithoutCr": -22740.0, "line": line},
                    "roce": {"kind": "gain", "level": "most", "exceptionalCr": 57491.0, "period": "FY26", "pbtWithoutCr": -2000.0, "line": roce_line},
                    "peLeftOut": None, "ratios": {"roe": {"kind": "gain", "level": "most", "base": "net_profit", "exceptionalCr": 59718.0,
                                                          "period": "the four quarters to Sep 2026", "pbtWithoutCr": -22740.0, "line": line}}},
         "roceFinlit": {"latest": {"value": 12.4, "period": "TTM", "label": "ROCE", "unit": "%", "rule": "finlit", "roceBasis": "C"}, "blank": None, "history": [12.4]}}
    v["oneOff"]["items"] = oneoff.period_items(v["oneOff"], v["latest"])
    assert any("FY26" in i["text"] and "roce" in i["keys"] for i in v["oneOff"]["items"])        # stored: the provider's ROCE line
    return v, roce_line


@pytest.mark.parametrize("plan", ["gold", "free"])
def test_on_the_roce_one_off_found_on_the_providers_figure_is_not_rated_and_the_list_is_made_again(plan):
    roce_switch._cache["on"] = True
    v, roce_line = _idea_ratios()
    out = redact_section("ratios", v, plan)
    items = out["oneOff"]["items"]
    assert all(roce_line != i["text"] for i in items) and not any("FY26" in i["text"] for i in items)   # never the provider's ROCE line
    if "roce" in out["latest"]:
        assert out["latest"]["roce"]["value"] == 12.4
        assert out["oneOff"]["roce"] == {"kind": "gain", "level": "unproven", "line": UNPROVEN_LINE}     # not rated until the next rebuild
        assert {"keys": ["roce"], "label": "ROCE", "text": UNPROVEN_LINE} in items
    else:                                                                                              # a plan that doesn't see ROCE
        assert out["oneOff"]["roce"] is None and not any("roce" in i["keys"] for i in items)
    assert items[0]["keys"][0] == "pe"                                                                 # the P/E's gain stays first


def test_on_nothing_found_stays_plain_and_no_finlit_figure_takes_the_entry_away():
    roce_switch._cache["on"] = True
    v, _ = _idea_ratios()
    v["oneOff"]["roce"] = {"level": "unknown"}
    assert strip_retired_score("ratios", v)["oneOff"]["roce"] == {"level": "unknown"}
    v, _ = _idea_ratios()
    v["roceFinlit"] = None
    out = strip_retired_score("ratios", v)
    assert out["oneOff"]["roce"] is None and out["blanks"]["roce"] == roce_switch.ROCE_PENDING
    assert not any("roce" in i["keys"] for i in out["oneOff"]["items"])
