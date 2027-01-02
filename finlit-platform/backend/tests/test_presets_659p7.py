"""Task #659, phase 7: the menu of screens is kept ready-made (fault 15), the Shakeout needs a low under the 20-day or 50-day average (fault 56), and the
wording faults 53, 54, 55, 57, 58 and 61 on the screens' own words."""
import asyncio
import json
from pathlib import Path

from finlit.presets import api, engine
from finlit.presets.registry import BY_ID


def test_menu_is_kept_and_served_stale_while_rebuilt(monkeypatch):
    calls = []

    async def build(store, tab, gold):
        calls.append((tab, gold))
        return {"n": len(calls)}
    monkeypatch.setattr(api, "_build_menu", build)
    api.forget_menu()
    store = object()

    async def run():
        a = await api._menu(store, "advanced", True)
        b = await api._menu(store, "advanced", True)          # within MENU_TTL: the kept copy, no second build
        assert a == b == {"n": 1} and len(calls) == 1
        key = (id(store), "advanced", True)
        api._MENU[key] = (api._MENU[key][0] - api.MENU_TTL - 1, api._MENU[key][1])
        c = await api._menu(store, "advanced", True)          # stale: served at once, rebuilt in the background
        assert c == {"n": 1}
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert (await api._menu(store, "advanced", True)) == {"n": 2}
        d = await api._menu(store, "advanced", False)         # a plan below Gold has its own copy
        assert d == {"n": 3}
    asyncio.run(run())
    api.forget_menu()


def test_wording_faults():
    assert engine.rank_order_note(BY_ID["highest-rated-large"]).startswith("Ordered by rank score, FinLit's screen score")      # 54
    plain = json.loads((Path(engine.__file__).parent / "plain.json").read_text())
    words = (Path(engine.__file__).parent / "screener_words.json").read_text()
    assert "Nifty 500" not in json.dumps(plain) and "Nifty 500" not in words                                                    # 61
    assert "recently" in plain["sector-early-leaders"]["text"]                                                                   # 55
    assert "20-day or 50-day" in plain["shakeout"]["text"]                                                                       # 56
    assert "Prism Fundamental score of 50" in plain["low-volatility"]["text"]                                                                # 57
    assert "300% in a year are left out" in plain["momentum-leaders"]["text"]                                                     # 58
    rules = json.dumps(BY_ID["sector-setups-behind"].derived, default=str)
    assert "11 Chart" not in rules and "12 Chart patterns" in rules                                                                                             # 52
    assert "daily" in api.GROUP_EXTRA["sectors"]["about"]["use"][2]                                                              # 53


def test_shakeout_needs_a_low_under_an_average():
    """Fault 56: a drop whose low stayed above both the 20-day and the 50-day average is not a shakeout; one under the 50-day still is."""
    import numpy as np
    from finlit import pattern_engine as pe
    from test_pattern_engine_325 import _series

    def run(dip):
        c = list(np.linspace(100, 200, 258))
        c += [c[-1] * (1 - dip), c[-1] * 1.005]
        return pe.shakeout(_series(c, vol=50_00_000, spread=0.01), 80)
    assert run(0.012) is None
    hit = run(0.06)
    assert hit and hit["facts"]["Went under"] == "50-day average"


async def test_the_menu_carries_the_day_of_the_trend_scores_of_its_newest_list(monkeypatch):
    """29 Dec 2026 (fault 8): the trend scores were of 23 Dec beside prices of 28 Dec; the header names their day from this field."""
    from finlit.presets import api, service
    from finlit.presets.registry import BY_ID
    lists = {"combined-quality-momentum": ("2026-12-24", "2026-12-22"), "momentum-leaders": ("2026-12-28", "2026-12-23")}

    async def cached(store, pid, ckey):
        return {"asOf": lists[pid][0], "count": 1, "rows": [], "dataDates": {"trend": lists[pid][1]}} if pid in lists else None

    async def none(*a, **k):
        return None
    monkeypatch.setattr(service, "read_cached", cached)
    monkeypatch.setattr(api, "_kept", none)
    monkeypatch.setattr(api, "_joined_counts", none)
    monkeypatch.setattr(api.history, "gainers_for", none)
    assert set(lists) <= set(BY_ID)
    m = await api._build_menu(object(), "advanced", True)
    assert (m["asOf"], m["trendAsOf"]) == ("2026-12-28", "2026-12-23")
    assert (await api._build_menu(object(), "advanced", False))["trendAsOf"] is None


def test_every_company_of_a_paged_list_with_very_low_bases_is_on_exactly_one_page():
    """29 Dec 2026 (point 5): Strong results showed 312 of 319 companies over 13 pages; the seven with a very low base (ranks 1 to 7) were on none."""
    from types import SimpleNamespace

    from starlette.datastructures import QueryParams

    from finlit.presets import api
    stored = [{"symbol": f"S{i}", "rank": i, "q_profit_yoy": 9000 - i if i <= 7 else 400 - i} for i in range(1, 61)]
    body = {"id": "strong-results", "pageSize": 25, "columns": [{"key": "q_profit_yoy"}], "rows": stored[:25], "exportRows": stored, "count": 60}
    pages = [api._page(SimpleNamespace(query_params=QueryParams({"offset": str(o)})), body)["rows"] for o in (0, 25, 50)]
    seen = [r["symbol"] for p in pages for r in p]
    assert seen == [f"S{i}" for i in range(8, 61)] + [f"S{i}" for i in range(1, 8)]
    assert [r["rank"] for p in pages for r in p] == list(range(1, 61))
    assert stored[0]["rank"] == 1 and stored[0]["symbol"] == "S1"      # the saved rows stay as they were
    top = [{**r, "top": i < 10} for i, r in enumerate(stored)]
    assert api.low_base_last(top, body["columns"]) is top and api.low_base_last(stored, [{"key": "price"}]) is stored
