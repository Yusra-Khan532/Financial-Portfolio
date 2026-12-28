"""Task #933: the screener's list and counts go by the same rule for old symbols as the pages (finlit/renames.py, task #932). Measured on the live list of
26 Dec 2026: the ISIN and the newest score alone kept TAJGVK, LAL and ROML after their renames, counted SURANI twice (no ISIN on its old row), and
took GATECH for GATECHDVR's twin, so GATECH was in no count. The companies here are made up."""
import json

import pytest

from finlit import isin, renames
from finlit.api import _universe_head
from finlit.screener import data
from finlit.screener.data import Table, dedupe, twins
from test_double_listings_789 import _row

A, B = "INE111A01011", "INE111A01029"


def kept(rows, moves=None):
    return [r["symbol"] for r in dedupe(rows, None, moves)]


def test_the_current_symbol_is_kept_though_the_old_row_has_the_newer_score():
    rows = [_row("OLDCO", "Before Ltd", 900, A), _row("NEWCO", "After Ltd", 910, A, age_days=9)]
    assert kept(rows) == ["OLDCO"]                                    # what the ISIN rule alone did
    assert kept(rows, {"OLDCO": "NEWCO"}) == ["NEWCO"]


def test_an_old_row_without_an_isin_counts_once():
    rows = [_row("OLDCO", "Before Ltd", 900), _row("NEWCO", "After Ltd", 910, A)]
    assert kept(rows) == ["OLDCO", "NEWCO"] and kept(rows, {"OLDCO": "NEWCO"}) == ["NEWCO"]


def test_two_shares_of_one_company_both_count():
    assert kept([_row("SHARE", "Made Up Ltd", 900, A), _row("SHAREDVR", "Made Up Ltd", 90, B)], {}) == ["SHARE", "SHAREDVR"]


def test_an_old_row_stays_when_the_current_one_is_not_in_the_list_and_without_moves_the_older_rules_hold():
    assert kept([_row("OLDCO", "Before Ltd", 900, A)], {"OLDCO": "NEWCO"}) == ["OLDCO"]
    rows = [_row("599999", "Made Up Ltd", 900), _row("NEWCO", "Made Up Ltd", 900)]
    assert kept(rows) == kept(rows, {}) == ["NEWCO"]
    rows = [_row("599999", "Made Up Ltd", 900), _row("NEWCO", "Made Up Ltd", 900), _row("OTHER", "Made Up Limited", 900)]
    assert twins(rows, None, {"599999": "OTHER"}) == {id(rows[0]): "OTHER"}      # the one rule first, the name after it


def test_the_universe_list_and_the_table_take_the_same_choice():
    rows = [_row("OLDCO", "Before Ltd", 900, A), _row("NEWCO", "After Ltd", 910, A, age_days=9), _row("SHARE", "Third Ltd", 5, B)]
    _, _, out, listed = _universe_head(rows, [], {}, {"OLDCO": "NEWCO"})
    assert listed == 2 and {r["symbol"]: r.get("twin_of") for r in out} == {"OLDCO": "NEWCO", "NEWCO": None, "SHARE": None}
    t = Table(rows, {}, {}, moves={"OLDCO": "NEWCO"})
    assert t.n == 2 and "OLDCO" not in t.pos and "NEWCO" in t.pos


from test_integration import _ingest, api, ingested, store  # noqa: E402,F401


@pytest.mark.integration
async def test_a_second_share_has_its_own_isin_and_the_screener_counts_both(api, ingested):  # noqa: F811
    async with ingested.pool.acquire() as conn:
        await conn.execute("DELETE FROM dhan_instruments")
        # the provider gives the second share the first one's NSE code; the exchange gives each its own ISIN
        await conn.executemany("INSERT INTO companies (symbol, name, nse_code) VALUES ($1, 'Made Up Ltd', 'ZZSHARE')", [("ZZSHARE",), ("ZZSHAREDVR",)])
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series) VALUES ('NSE', $1, $2, $3, 'EQ')",
                               [("91", "ZZSHARE", "INE224E01028"), ("92", "ZZSHAREDVR", "INE224E01036"), ("93", "RELIANCE", "INE002A01018")])
        await conn.execute("INSERT INTO companies (symbol, name, bse_code) VALUES ('OLDREL', 'Reliance Industries Ltd', '500325')")
        await conn.execute("UPDATE companies SET bse_code = '500325' WHERE symbol = 'RELIANCE'")
        await conn.execute("INSERT INTO world_meta (key, value) VALUES ('nse_symbol_changes', $1) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value",
                           json.dumps([{"old": "OLDREL", "new": "RELIANCE", "date": "2024-05-06"}]))
    app = api._transport.app
    app.state.symbol_isins = app.state.renames = None
    got = await isin.symbol_isins(app)
    assert (got["ZZSHARE"], got["ZZSHAREDVR"]) == ("INE224E01028", "INE224E01036")
    assert {o: m.now for o, m in (await renames.held(app)).items()} == {"OLDREL": "RELIANCE"}
    rows = {r["symbol"]: r for r in (await api.get("/api/screener/universe")).json()["rows"]}
    assert rows["OLDREL"]["twin_of"] == "RELIANCE" and not any(rows[s].get("twin_of") for s in ("ZZSHARE", "ZZSHAREDVR", "RELIANCE"))
    t = await data._load(ingested)
    assert "OLDREL" not in t.pos and {"RELIANCE", "ZZSHARE", "ZZSHAREDVR"} <= set(t.pos)
    index = json.loads((await ingested._build_search_index())[0])
    at = {r[0]: i for i, r in enumerate(index["rows"])}
    assert index["isin"][at["ZZSHAREDVR"]] == "INE224E01036"
