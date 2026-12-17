"""Task #659, the owner's decision of 18 Dec 2026: one "Uptrend on both views" screen with a size filter (Large, Mid, Small, Micro); the old addresses open
it; both lists' stored history is kept (the four sizes continue the old All caps list; the old Prism views id still reads its own)."""
import json
from datetime import date

from finlit.presets import api as papi, engine, service
from finlit.presets.registry import BY_ID, MERGED_INTO, SIZE_IDS
from finlit.screener.data import Table
from test_presets_659 import _pz

DAY = date(2026, 12, 17)


def _row(sym, cap):
    return {"symbol": sym, "name": sym.title(), "sector": "S", "industry": "I", "band": "mixed", "metrics": json.dumps({"market_cap": 5000})}


def _frame():
    caps = {"L": "Large", "M": "Mid", "S": "Small", "X": "Micro"}
    rows = [_row(s, c) for s, c in caps.items()]
    fr = engine.Frame(Table(rows, {}, {}, None), {s: _pz(70) for s in caps}, DAY)
    fr.t.cap = [caps[s] for s in fr.symbols]
    return fr


def _syms(body):
    return sorted(r["symbol"] for r in body.get("exportRows") or body["rows"])


def test_one_screen_with_four_size_chips_and_the_old_one_gone():
    p = BY_ID["both-views-positive"]
    assert p.name == "Uptrend on both views" and [c.id for c in p.chips] == list(SIZE_IDS) and [c.label for c in p.chips] == ["Large", "Mid", "Small", "Micro"]
    assert "bothtech" not in BY_ID and MERGED_INTO["bothtech"] == ("both-views-positive", SIZE_IDS)


def test_sizes_are_any_of_and_none_is_large_and_mid():
    fr, p = _frame(), BY_ID["both-views-positive"]
    assert _syms(engine.run(fr, p, [])) == ["L", "M"]
    assert _syms(engine.run(fr, p, ["size-small"])) == ["S"]
    assert _syms(engine.run(fr, p, ["size-large", "size-micro"])) == ["L", "X"]
    assert _syms(engine.run(fr, p, list(SIZE_IDS))) == ["L", "M", "S", "X"]


def test_history_keys_are_kept():
    assert engine.chip_key([]) == engine.NO_CHIPS                   # large and mid: the list's own history, as before
    assert engine.chip_key(list(SIZE_IDS)) == "all-caps"            # the four sizes: the old All caps list's history
    assert engine.chip_key(["size-small"]) == "size-small"
    assert engine.resolve_chips(BY_ID["both-views-positive"], ["all-caps"]) == list(SIZE_IDS)     # an old All caps link
    assert papi._stored_as("bothtech", BY_ID["both-views-positive"], list(SIZE_IDS)) == ("bothtech", engine.NO_CHIPS)
    assert papi._stored_as("both-views-positive", BY_ID["both-views-positive"], ["size-mid"]) == ("both-views-positive", "size-mid")


def test_the_four_sizes_are_built_every_night():
    combos = service.nightly_combos(BY_ID["both-views-positive"])
    assert [] in combos and sorted(SIZE_IDS) in combos and ["size-large"] in combos
