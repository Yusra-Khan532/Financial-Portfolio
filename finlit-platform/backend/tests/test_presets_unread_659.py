"""Task #659, point 1 of 29 Dec 2026: on 28 Dec one read of the daily prices failed, every company's averages were blank, and five lists were saved with 0
companies ("No company meets every rule today") and every company written down as having left. A list whose daily prices could not be read is not saved."""
import json
from datetime import date

import pytest

from finlit.presets import engine, listday, modellists, service
from finlit.presets.registry import BY_ID
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401  (fixtures)
from test_presets_api import fake_table, wipe  # noqa: F401  (fixture and helper)

FIVE = {"combined-quality-momentum", "combined-growth-fair-price", "combined-low-risk-leaders", "combined-strong-results-setup", "setup-ema9-consolidation"}


def test_the_lists_that_read_a_year_of_prices_are_known_from_their_own_rules():
    got = {p.id for p in service.live_presets() if engine.reads_year(p)}
    assert FIVE <= got and got - FIVE == {"sector-strong-healthy", "sector-rebound-leaders"}


def test_a_read_that_brought_figures_for_few_companies_is_a_failed_read():
    due = {f"S{i}" for i in range(1242)}
    assert service.thin("a year of daily prices", {f"S{i}" for i in range(13)}, due) == "a year of daily prices read for only 13 of 1242 companies"      # 28 Dec 2026
    assert service.thin("x", {f"S{i}" for i in range(1200)}, due) is None and service.thin("x", set(), set()) is None


def test_the_kept_list_says_its_date():
    assert service.kept_text({"asOf": "2026-12-24"}).startswith("Kept from the 24 Dec close: the daily prices this list reads could not be read")


async def _seed(st, pids):
    """Last good lists of 24 Dec, with one member each, in the store and in the history."""
    day = date(2026, 12, 24)
    async with st.pool.acquire() as conn:
        await conn.execute("TRUNCATE screen_spells, screen_runs, screen_snapshots")
    for pid in pids:
        p = BY_ID[pid]
        for combo in service.nightly_combos(p):
            await service.store_result(st, p, {"id": pid, "chips": combo or [engine.NO_CHIPS], "asOf": day.isoformat(), "count": 1, "rows": [{"symbol": "S01"}], "exportRows": [{"symbol": "S01"}]})
        async with st.pool.acquire() as conn:
            await conn.execute("INSERT INTO screen_spells (preset_id, chips, symbol, added_on, close_added, registry_added) VALUES ($1,$2,'S01',$3,100,1)",
                               pid, engine.chip_key(service.nightly_combos(p)[0] or [engine.NO_CHIPS]), day)


@pytest.mark.integration
async def test_the_night_keeps_the_last_good_lists_and_says_why(store, monkeypatch, caplog):  # noqa: F811
    await wipe(store)
    await _seed(store, FIVE)

    async def broken(*a, **k):
        raise TimeoutError("canceling statement due to statement timeout")
    real = modellists.read_candles
    monkeypatch.setattr(modellists, "read_candles", broken)
    from finlit.presets import freshfields
    async def fine(st, symbols, as_of, why=None):
        return None if why is None else {s: freshfields.blank() for s in symbols}
    monkeypatch.setattr(freshfields, "load", fine)
    monkeypatch.setattr(engine, "SCORED", ("RATED", "PROVISIONAL", None))         # every company of the test table counts, rated or not
    out = await service.refresh_presets(store)
    assert "TimeoutError" in out["pricesNotRead"] and FIVE <= set(out["keptForPrices"]) and any("prices not read" in f for f in out["failed"])
    assert "daily prices of" in caplog.text and "canceling statement due to statement timeout" in caplog.text          # the reason is in the job's log
    async with store.pool.acquire() as conn:
        for pid in FIVE:
            p = BY_ID[pid]
            body = await service.read_cached(store, pid, engine.chip_key(service.nightly_combos(p)[0] or [engine.NO_CHIPS]))
            assert body["asOf"] == "2026-12-24" and body["count"] == 1 and body["waiting"].startswith("Kept from the 24 Dec close"), pid
        assert await conn.fetchval("SELECT count(*) FROM screen_spells WHERE preset_id = ANY($1::text[]) AND left_on IS NOT NULL", list(FIVE)) == 0
        assert await conn.fetchval("SELECT count(*) FROM screen_runs WHERE preset_id = ANY($1::text[])", list(FIVE)) == 0
        assert await conn.fetchval("SELECT count(*) FROM screen_runs WHERE preset_id = 'emerging-tech'") > 0          # a list that does not read them is published
        last = json.loads(await conn.fetchval("SELECT value::text FROM preset_meta WHERE key='last_run'"))
    assert last["pricesNotRead"] == out["pricesNotRead"]
    monkeypatch.setattr(modellists, "read_candles", real)
    again = await service.refresh_presets(store)                                    # the next run reads them: the lists move again and the line is gone
    assert again["pricesNotRead"] is None and again["keptForPrices"] == []
    body = await service.read_cached(store, "combined-growth-fair-price", engine.chip_key(service.nightly_combos(BY_ID["combined-growth-fair-price"])[0] or [engine.NO_CHIPS]))
    assert body["asOf"] != "2026-12-24" and "Kept from" not in str(body.get("waiting"))


@pytest.mark.integration
async def test_a_list_opened_while_the_prices_cannot_be_read_is_not_saved(app, store, monkeypatch):  # noqa: F811
    await wipe(store)
    async with store.pool.acquire() as conn:
        await conn.execute("TRUNCATE screen_spells, screen_runs, screen_snapshots")
    service.reset_frame()

    async def failed(*a, **k):
        return listday.Market(failed="TimeoutError")
    monkeypatch.setattr(listday, "load", failed)
    p = BY_ID["emerging-tech"]
    active = [c.id for c in p.chips if c.default]
    body = await service.get_result(store, p, active)
    assert body["count"] == 0 and body["rows"] == [] and body["emptyText"] == service.NOT_READ_TEXT
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM preset_results") == 0 and await conn.fetchval("SELECT count(*) FROM screen_runs") == 0
    monkeypatch.undo()
    good = await service.get_result(store, p, active)                                # read again at the next request, and saved
    assert good["count"] == 30 and "waiting" not in good
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM preset_results") == 1
    service.reset_frame()
