"""Task #659, the owner's decision of 18 Dec 2026: Top gainers stops a company's gain on the day it left its list, shows the gain up to that close, and
marks the date it left; a company still on the list runs on to tonight's close."""
import json
from datetime import date
from types import SimpleNamespace

import pytest

from finlit.presets import history
from finlit.presets.registry import BY_ID
from test_integration import store  # noqa: F401  (fixture)

D0, D1, D2, D3 = date(2026, 12, 14), date(2026, 12, 15), date(2026, 12, 16), date(2026, 12, 17)
PID = "strong-results"


def _fr(prices):
    syms = list(prices)
    t = SimpleNamespace(pos={s: i for i, s in enumerate(syms)}, name=[s.title() for s in syms], sector_label=["S"] * len(syms))
    return SimpleNamespace(as_of=D3, symbols=syms, t=t, market=None, get=lambda i, k: prices[syms[i]] if k == "price" else 5000.0)


def test_the_how_it_works_says_the_gain_stops():
    for pid in ("gainers-day", "gainers-week", "gainers-month"):
        assert any("up to the close of the day it left" in h for h in BY_ID[pid].how_it_works), pid


@pytest.mark.integration
async def test_a_company_that_left_counts_to_the_close_it_left(store):  # noqa: F811
    pool = store.pool
    syms = ["STAYS", "GONE", "BACKUP"]
    await pool.execute("DELETE FROM screen_spells WHERE symbol = ANY($1::text[])", syms)
    await pool.execute("DELETE FROM screen_runs WHERE preset_id = $1 AND session = ANY($2::date[])", PID, [D0, D1, D2, D3])
    await pool.execute("DELETE FROM gainers WHERE session = $1", D3)
    for d in (D0, D1, D2, D3):
        await pool.execute("INSERT INTO screen_runs (preset_id, chips, session, registry, n, list_hash) VALUES ($1, '-', $2, 1, 2, 'x') ON CONFLICT DO NOTHING", PID, d)
    ins = "INSERT INTO screen_spells (preset_id, chips, symbol, added_on, close_added, left_on, close_left, registry_added) VALUES ($1, '-', $2, $3, $4, $5, $6, 1)"
    await pool.execute(ins, PID, "STAYS", D1, 100.0, None, None)
    await pool.execute(ins, PID, "GONE", D1, 100.0, D2, 110.0)              # left on 16 Dec at 110, now 150: counts +10%, not +50%
    await pool.execute(ins, PID, "BACKUP", D1, 100.0, D2, 105.0)            # left, then back on: runs on to tonight
    await pool.execute(ins, PID, "BACKUP", D3, 130.0, None, None)
    await history.gainers(store, _fr({"STAYS": 120.0, "GONE": 150.0, "BACKUP": 140.0}), {D1.isoformat(): 1000.0, D2.isoformat(): 1010.0, D3.isoformat(): 1020.0})
    rows = {json.loads(r["row"])["symbol"]: json.loads(r["row"]) for r in await pool.fetch("SELECT row FROM gainers WHERE page='advanced' AND win='week' AND session=$1", D3)}
    assert rows["STAYS"]["since"] == 20.0 and rows["STAYS"]["stopped"] is False and rows["STAYS"]["gainTo"] == D3.isoformat()
    assert rows["GONE"]["since"] == 10.0 and rows["GONE"]["stopped"] is True and rows["GONE"]["gainTo"] == D2.isoformat() and rows["GONE"]["leftOn"] == D2.isoformat()
    assert rows["GONE"]["bench"] == 1.0                                       # the index to the same close
    assert rows["BACKUP"]["since"] == 40.0 and rows["BACKUP"]["stopped"] is False
    await pool.execute("DELETE FROM screen_spells WHERE symbol = ANY($1::text[])", syms)
    await pool.execute("DELETE FROM screen_runs WHERE preset_id = $1 AND session = ANY($2::date[])", PID, [D0, D1, D2, D3])
    await pool.execute("DELETE FROM gainers WHERE session = $1", D3)
