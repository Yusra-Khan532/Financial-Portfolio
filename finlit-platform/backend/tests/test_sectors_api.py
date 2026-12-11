"""Sector pages over HTTP: plan gating on the server, slug and symbol validation, the 'not loaded yet' answers, caching, the status route."""
import json
import os

import pytest

import sector_fakes as fakes
from finlit import sector_data as sd
from finlit.auth.entitlements import redact_sector_board, redact_sector_industry, redact_sector_stock, sector_plan
from test_auth import anon, app, new_client, signed_in  # noqa: F401  (fixtures and helpers)
from test_earnings_api import admin_client  # noqa: F401
from test_integration import ingested, store  # noqa: F401  (fixtures)

pytestmark = pytest.mark.integration
BOARD = json.loads((fakes.FIX / "sectors" / "_board.json").read_text())
FERROUS = json.loads((fakes.FIX / "sectors" / "ferrous-metals.json").read_text())
SAMBHV = json.loads((fakes.FIX / "SAMBHV.json").read_text())["sector"]


@pytest.fixture
def out(tmp_path, monkeypatch):
    """A live release (as the nightly job leaves it) under SECTOR_OUT_DIR."""
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("SECTORS_ENABLED", "1")
    sd.clear_cache()
    root = tmp_path / "out"
    b = sd.building_dir(root, "20261029-1934")
    fakes.make_release(b)
    sd.publish(b, root, "20261029-1934")
    yield root
    sd.clear_cache()


@pytest.fixture
async def gold(app):  # noqa: F811
    """A signed-in Gold member: since 5 Dec 2026 only the Gold and Platinum plans (and administrators) read the sector routes."""
    c = await signed_in(app, "gold-reader@example.com", plan="gold")
    yield c
    await c.aclose()


# ------------------------------------------------------------------------------------------------ the pure redaction rules
def test_basic_loses_flags_stock_tables_and_peer_labels_but_keeps_states_and_breadth():
    b = redact_sector_board(BOARD, "basic")
    assert all(r["leader_flags"] is None for r in b["rows"]) and b["leader_flags"] is None and b["locked"] == {"leader_flags": "silver"}
    assert [r["state"] for r in b["rows"]] == [r["state"] for r in BOARD["rows"]] and b["rows"][0]["breadth"] == BOARD["rows"][0]["breadth"]
    page = redact_sector_industry(FERROUS, "basic")
    assert page["stocks"] is None and page["not_counted"] is None and page["leader_flags"] is None
    assert page["history"] == FERROUS["history"] and page["breadth"] == FERROUS["breadth"] and page["summary"] == FERROUS["summary"] and page["study"] == FERROUS["study"]
    assert set(page["locked"]) == {"stocks", "not_counted", "leader_flags"}
    assert "peer_label" in FERROUS["stocks"][0]                      # the input was not changed
    assert redact_sector_stock(SAMBHV, "SAMBHV", "basic")["locked"] == {"stock": "gold"}


def test_silver_adds_tables_and_flags_but_not_peer_labels_gold_adds_both():
    page = redact_sector_industry(FERROUS, "silver")
    assert len(page["stocks"]) == len(FERROUS["stocks"]) and all(s["peer_label"] is None for s in page["stocks"]) and page["not_counted"] == FERROUS["not_counted"]
    assert page["locked"] == {"peer_label": "gold"} and page["stocks"][0]["rank_6m"] == 1
    assert redact_sector_board(BOARD, "silver")["rows"][0]["leader_flags"] == BOARD["rows"][0]["leader_flags"] and redact_sector_board(BOARD, "silver")["leader_flags"] == BOARD["leader_flags"]
    gold = redact_sector_industry(FERROUS, "gold")
    assert gold["stocks"][0]["peer_label"] == "In line" and gold["locked"] == {}
    assert redact_sector_stock(SAMBHV, "SAMBHV", "silver")["locked"] == {"stock": "gold"}
    full = redact_sector_stock(SAMBHV, "SAMBHV", "gold")
    assert full["rank_6m"] == SAMBHV["rank_6m"] and full["locked"] == {}


def test_a_locked_stock_answer_carries_no_value_above_the_plan():
    t = redact_sector_stock(SAMBHV, "SAMBHV", "basic")
    flat = json.dumps(t)
    for secret in ("rank_6m", "return_6m_pct", "quarter_name", "leader_flag_text", "above_9", "last_thrust", "summary", "peer_label"):
        assert secret not in flat, secret
    assert t["group"]["state"] == "Washout" and t["group"]["slug"] == "industrial-products" and t["name"]


def test_plan_resolution_admin_is_gold_unknown_is_basic():
    assert sector_plan("basic", "admin") == "gold" and sector_plan("silver") == "silver" and sector_plan("weird") == "basic" and sector_plan("basic", "visitor") == "basic"


# ------------------------------------------------------------------------------------------------ not loaded
async def test_nothing_loaded_says_why_never_a_bare_error(gold, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "empty"))
    monkeypatch.delenv("SECTORS_ENABLED", raising=False)
    sd.clear_cache()
    for url in ("/api/sectors", "/api/sectors/ferrous-metals", "/api/technicals/SAMBHV/sector"):
        r = await gold.get(url)
        b = r.json()
        assert r.status_code == 503 and b["available"] is False and b["reason"].startswith("Sector data is not loaded yet:") and "switched off" in b["reason"], (url, r.text)
        assert r.headers["cache-control"] == "no-store"
    monkeypatch.setenv("SECTORS_ENABLED", "1")
    assert "first nightly run has not finished" in (await gold.get("/api/sectors")).json()["reason"]
    sd.write_last_run(tmp_path / "empty", {"status": "error", "reason": "Cannot run: the NSE data folder /data/nse does not exist"})
    why = (await gold.get("/api/sectors")).json()["reason"]
    assert why.startswith("Sector data is not loaded yet:") and "NSE data folder" in why
    s = (await gold.get("/api/sectors/status")).json()
    assert s["loaded"] is False and s["enabled"] is True and s["lastRun"]["status"] == "error" and s["reason"] == why


async def test_a_board_slug_with_no_page_file_is_a_503_that_says_so(gold, out):  # noqa: F811
    (out / "current").resolve().joinpath("sectors", "banks.json").unlink()
    sd.clear_cache()
    r = await gold.get("/api/sectors/banks")
    assert r.status_code == 503 and "missing from the current data set" in r.json()["reason"]


async def _no_record(app) -> None:
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM peer_label_week")
        await conn.execute("DELETE FROM peer_label_run")


# ------------------------------------------------------------------------------------------------ plans over HTTP
GATED = ("/api/sectors", "/api/sectors/ferrous-metals", "/api/sectors/ferrous-metals/year", "/api/sectors/small/diversified", "/api/technicals/SAMBHV/sector",
         "/api/sector-history", "/api/sector-map", "/api/sector-next", "/api/sector-playback", "/api/rotation", "/api/rotation/banks", "/api/sectors?show=sectors")


async def test_visitors_free_and_one_area_plans_get_plan_required_on_every_sector_reading(app, anon, rot_out):  # noqa: F811
    """5 Dec 2026 (owner): the sector feature is for the Gold and Platinum plans only. Below Gold every reading is a 403 that names the plan, and nothing leaks."""
    readers = [("visitor", anon)]
    for key in ("free", "mfetf", "equity", "combined"):
        readers.append((key, await signed_in(app, f"{key}-sec@example.com", plan=key)))
    for who, c in readers:
        for url in GATED:
            r = await c.get(url)
            assert r.status_code == 403, (who, url, r.status_code, r.text[:200])
            b = r.json()
            assert b["status"] == "plan_required" and b["plan"] == "gold" and "Gold and Platinum" in b["detail"], (who, url)
            assert r.headers["cache-control"] == "no-store" and "KIRLFER" not in r.text and "disclaimer" not in r.text, (who, url)
        assert (await c.get("/api/sectors/status")).status_code == 200                            # how the data stands stays open
        assert (await c.get("/api/sectors/membership?symbols=HDFCBANK")).status_code == 200       # which named group a share is in stays open
        if who != "visitor":
            await c.aclose()


async def test_gold_and_platinum_read_every_sector_page_in_full(app, rot_out):  # noqa: F811
    await _no_record(app)    # task #409: these check the sector build's own label (the record's is in test_peerlabels_409)
    for key in ("gold", "platinum"):
        c = await signed_in(app, f"{key}-full@example.com", plan=key)
        b = await c.get("/api/sectors")
        assert b.status_code == 200 and b.json()["plan"] == "gold" and b.json()["leader_flags"] and b.json()["locked"] == {}, key
        p = (await c.get("/api/sectors/ferrous-metals")).json()
        assert p["plan"] == "gold" and p["stocks"][0]["symbol"] == "KIRLFER" and p["stocks"][0]["peer_label"] == "In line" and p["not_counted"] and p["locked"] == {}, key
        s = (await c.get("/api/technicals/SAMBHV/sector")).json()
        assert s["rank_6m"] == 20 and s["ranked_6m"] == 105 and s["group"]["slug"] == "industrial-products" and s["leader_flag_text"] and s["locked"] == {}, key
        assert (await c.get("/api/rotation")).status_code == 200 and (await c.get("/api/sector-history")).status_code == 200, key
        await c.aclose()


async def test_an_administrator_below_gold_still_sees_everything(app, out):  # noqa: F811
    await _no_record(app)    # task #409: these check the sector build's own label (the record's is in test_peerlabels_409)
    admin = await admin_client(app, "boss@example.com")
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE users SET plan = 'basic' WHERE lower(email) = 'boss@example.com'")
    from finlit.auth.service import forget_cached
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id::text FROM users WHERE lower(email) = 'boss@example.com'")
    await forget_cached(app, uid)
    r = await admin.post("/api/auth/login", json={"email": "boss@example.com", "password": "a-long-unusual-phrase-42"})
    admin.headers.update({"X-CSRF-Token": r.json()["csrf"]})
    p = (await admin.get("/api/sectors/ferrous-metals")).json()
    assert p["plan"] == "gold" and p["stocks"][0]["peer_label"] == "In line"
    await admin.aclose()


# ------------------------------------------------------------------------------------------------ validation
@pytest.mark.parametrize("slug", ["nope", "FERROUS-METALS", "ferrous-metals.json", "..", "%2e%2e", "ferrous-metals%2f..%2f_board", "a" * 200, "_board", "-x", "ferrous_metals"])
async def test_only_a_slug_the_board_lists_is_served(gold, out, slug):  # noqa: F811
    r = await gold.get(f"/api/sectors/{slug}")
    assert r.status_code in (404, 422) or r.json().get("status") == "not_found"
    assert "disclaimer" not in r.text or r.status_code == 404
    assert r.status_code != 200


@pytest.mark.parametrize("symbol", ["..", ".hidden", "A%2FB", "SAMBHV.json", "-X", "X" * 40, "NOPE", "_summary", "%2e%2e%2f_summary"])
async def test_a_symbol_that_is_not_a_stock_file_is_a_clean_404(gold, out, symbol):  # noqa: F811
    r = await gold.get(f"/api/technicals/{symbol}/sector")
    assert r.status_code == 404 and "disclaimer" not in r.text


async def test_a_symbol_is_case_insensitive_and_the_status_route_is_not_taken_by_the_slug_route(gold, out):  # noqa: F811
    assert (await gold.get("/api/technicals/sambhv/sector")).status_code == 200
    st = await gold.get("/api/sectors/status")
    assert st.status_code == 200 and st.json()["loaded"] is True and st.json()["dataDate"] == "2026-10-29" and "groups" in st.json()


# ------------------------------------------------------------------------------------------------ caching and the swap
async def test_etag_gives_304_and_the_answer_is_private_because_it_depends_on_the_plan(gold, out):  # noqa: F811
    r = await gold.get("/api/sectors")
    assert r.headers["cache-control"].startswith("private") and "Cookie" in r.headers["vary"] and r.headers["etag"]
    again = await gold.get("/api/sectors", headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304 and again.content == b""


async def test_a_swap_changes_what_is_served_at_once_and_the_old_release_is_kept_for_readers(gold, out):  # noqa: F811
    assert (await gold.get("/api/sectors")).json()["date"] == "2026-10-29"
    first = (out / "current").resolve()
    b = sd.building_dir(out, "20261030-1934")
    fakes.make_release(b, date="2026-10-30")
    assert (await gold.get("/api/sectors")).json()["date"] == "2026-10-29"       # a half-built folder is never served
    sd.publish(b, out, "20261030-1934")
    assert (await gold.get("/api/sectors")).json()["date"] == "2026-10-30" and first.is_dir()
    assert os.path.islink(out / "current")


# ------------------------------------------------------------------------------------------------ Sector Rotation
@pytest.fixture
def rot_out(tmp_path, monkeypatch):
    """A live release that also holds the rotation files (the real output of 29 Oct 2026, three groups)."""
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("SECTORS_ENABLED", "1")
    sd.clear_cache()
    root = tmp_path / "out"
    b = sd.building_dir(root, "20261029-1934")
    fakes.make_release(b, rotation=True)
    sd.publish(b, root, "20261029-1934")
    yield root
    sd.clear_cache()


async def test_rotation_map_and_cards_give_a_gold_reader_every_corner_and_the_leader_flag_count(gold, app, rot_out):  # noqa: F811
    r = await gold.get("/api/rotation")
    m = r.json()
    assert r.status_code == 200 and m["plan"] == "gold" and len(m["rows"]) == 3 and m["disclaimer"] and "study" not in m and "params" not in m and "method" not in m
    assert all(x["corner"] and x["rank"] and x["tail"] for x in m["rows"]) and m["locked"] == {}
    assert set(m["insights"]) == {"ahead", "ranks"} and all(set(i) == {"kind", "title", "text"} for v in m["insights"].values() for i in v)   # the insight cards under the two Rotation charts, worked out on the server
    assert r.headers["cache-control"].startswith("private") and r.headers["etag"]
    card = await gold.get("/api/rotation/banks")
    c = card.json()
    assert card.status_code == 200 and c.get("reading") is not False and c["name"] == "Banks" and c["summary"] and "study" not in c


async def test_rotation_says_why_when_it_is_missing_and_serves_only_listed_slugs(gold, rot_out, tmp_path, monkeypatch):  # noqa: F811
    for slug in ("nope", "..", "_map", "BANKS", "banks.json", "a" * 200):
        r = await gold.get(f"/api/rotation/{slug}")
        assert r.status_code in (404, 422) and "disclaimer" not in r.text, slug
    (rot_out / "current").resolve().joinpath("rotation", "banks.json").unlink()
    sd.clear_cache()
    r = await gold.get("/api/rotation/banks")
    assert r.status_code == 503 and "rotation card is missing" in r.json()["reason"]
    # a release with no rotation folder (built before rotation existed)
    older = tmp_path / "older"
    b = sd.building_dir(older, "20261028-1934")
    fakes.make_release(b)
    sd.publish(b, older, "20261028-1934")
    monkeypatch.setenv("SECTOR_OUT_DIR", str(older))
    sd.clear_cache()
    r = await gold.get("/api/rotation")
    assert r.status_code == 503 and r.json()["reason"].startswith("Rotation data is not loaded yet:") and r.headers["cache-control"] == "no-store"
    assert (await gold.get("/api/sectors")).status_code == 200 and (await gold.get("/api/sectors/status")).json()["rotationLoaded"] is False


async def test_nothing_loaded_rotation_gives_the_sector_reason(gold, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "empty"))
    monkeypatch.setenv("SECTORS_ENABLED", "1")
    sd.clear_cache()
    for url in ("/api/rotation", "/api/rotation/banks"):
        r = await gold.get(url)
        assert r.status_code == 503 and r.json()["reason"].startswith("Sector data is not loaded yet:")


async def test_the_old_capital_goods_address_answers_with_the_renamed_group(gold, rot_out, monkeypatch):  # noqa: F811
    assert sd.resolve_slug("capital-goods") == "agricultural-commercial-construction-vehicles" and sd.resolve_slug("banks") == "banks"
    monkeypatch.setattr(sd, "SLUG_ALIASES", {"capital-goods": "banks"})                     # the fixture holds no vehicles group: alias a group it does hold
    a, b = await gold.get("/api/sectors/capital-goods"), await gold.get("/api/sectors/banks")
    assert a.status_code == 200 and a.json()["slug"] == b.json()["slug"] == "banks"
    assert (await gold.get("/api/rotation/capital-goods")).json()["slug"] == "banks"


async def test_a_basic_stock_teaser_carries_the_industrys_rotation_line(gold, rot_out):  # noqa: F811
    doc = json.loads((fakes.FIX / "SAMBHV.json").read_text())["sector"]
    doc["rotation"] = {"corner": "ahead_slowing", "corner_name": "Ahead but slowing", "rank": 7, "ranked": 37}
    t = redact_sector_stock(doc, "SAMBHV", "basic")
    assert t["rotation"]["rank"] == 7 and t["locked"] == {"stock": "gold"} and "rank_6m" not in json.dumps(t)


async def test_the_state_history_carries_no_stock_or_rule(gold, out):  # noqa: F811
    r = await gold.get("/api/sector-history")
    d = r.json()
    assert r.status_code == 200 and d["dates"] and len(d["groups"]) == 3 and set(d["insights"]) == {"mood", "strip"} and d["words"]["sold_off"] == "Below trend"
    assert all(set(g) == {"name", "slug", "kind", "states", "rising"} and len(g["states"]) == len(d["dates"]) for g in d["groups"])
    assert "KIRLFER" not in r.text and "MANAKSTEEL" not in r.text and "washout" not in r.text.lower() and "thrust" not in r.text.lower()
    assert r.headers["cache-control"].startswith("private")


async def test_a_small_group_opens_to_its_stocks_best_six_months_first(app, gold, out, monkeypatch):  # noqa: F811
    from types import SimpleNamespace
    from finlit.screener import data as scr
    nan = float("nan")
    syms = ["AAA", "BBB", "CCC", "DDD"]
    fake = SimpleNamespace(symbols=syms, name=["Alpha", "Beta", "Gamma", "Delta"], industry=["Diversified", "Diversified", "Diversified", "Cement"], sector_label=[None] * 4,
                           cap=["Small", "Mid", "Small", "Large"],
                           cols={"market_cap": [900.0, 20000.0, 500.0, 90000.0], "ret_6m": [5.0, 12.5, nan, 3.0], "pct_from_high": [10.0, 2.0, 30.0, 1.0], "ret_1y": [8.0, 20.0, -4.0, 9.0]})
    async def table(store_):
        return fake
    monkeypatch.setattr(scr, "get_table", table)
    r = await gold.get("/api/sectors/small/diversified")
    assert r.status_code == 200 and r.json()["counted"] == 5
    d = r.json()
    assert d["listed"] == 3 and [s["symbol"] for s in d["stocks"]] == ["BBB", "AAA", "CCC"]                # best 6 months first, no figure last, only this group
    assert d["stocks"][2]["ret_6m"] is None and d["stocks"][0]["pct_from_high"] == 2.0 and d["stocks"][0]["size"] == "Mid" and d["note"] is None
    assert (await gold.get("/api/sectors/small/not-a-group")).status_code == 404


async def test_the_industry_map_and_a_year_of_an_industry_say_no_cut_off(gold, out):  # noqa: F811
    m = await gold.get("/api/sector-map")
    if m.status_code == 200:
        d = m.json()
        assert d["rows"] and {"name", "rising", "below_high", "state_word"} <= set(d["rows"][0]) and len(d["insights"]) == 3
        assert not any(ch in " ".join(i["text"] for i in d["insights"]) for ch in ("70", "30%", "above_20"))         # words, never the cut-offs
    else:
        assert m.status_code == 503 and "not loaded" in m.json()["detail"]
    y = await gold.get("/api/sectors/ferrous-metals/year")
    assert y.status_code in (200, 503)
    if y.status_code == 200:
        d = y.json()
        assert len(d["dates"]) == len(d["rising"]) == len(d["states"]) and d["moments"] and d["moments"][-1]["text"].split(". ")[1].startswith("Latest close") and len(d["insights"]) == 2
    assert (await gold.get("/api/sectors/not-a-slug/year")).status_code == 404


def test_industry_map_and_year_insights_from_plain_rows():
    from finlit.sector_extra import industry_map, industry_year
    rows = [{"name": f"I{i}", "slug": f"i{i}", "state_code": c, "breadth": {"above_20": b}, "index_vs_52w_high": h} for i, (c, b, h) in enumerate(
        [("confirmed", 80, -5), ("washout", 60, -30), ("fading", 55, -25), ("neutral", 20, -40)])]
    m = industry_map({"date": "2026-11-06", "rows": rows})
    assert m["insights"][0]["text"].endswith("I0.") and "I2" in m["insights"][1]["text"] and "I1" in m["insights"][2]["text"]
    dates = [f"2026-{1 + i // 28:02d}-{1 + i % 28:02d}" for i in range(60)]
    codes = ["washout"] * 20 + ["thrust_c"] * 10 + ["fading"] * 20 + ["thrust_cap"] * 10
    rising = [10 + i % 20 for i in range(20)] + [60 + i for i in range(10)] + [40] * 20 + [50 + i for i in range(10)]
    y = industry_year({"name": "Alpha", "slug": "alpha", "history": {"dates": dates, "above_20": rising, "state_code": codes}})
    assert y["insights"][0]["text"] == "Alpha was below trend on 20 of the last 60 trading days." and y["insights"][1]["text"] == "The earlier bounce lasted 10 trading days."
    assert [x["n"] for x in y["moments"]] == list(range(1, len(y["moments"]) + 1)) and "after a deep fall" in y["moments"][-2]["text"]


# ------------------------------------------------------------------------------------------------ the final pages pack (13 Nov 2026)
async def test_membership_names_the_group_of_each_share_for_every_plan(anon, out):  # noqa: F811
    r = await anon.get("/api/sectors/membership?symbols=ankitmetal,HDFCBANK,BHARTIARTL,NOTASTOCK,../x")
    assert r.status_code == 200
    g = r.json()["groups"]
    assert g["ANKITMETAL"] == {"slug": "ferrous-metals", "name": "Ferrous Metals"} and g["HDFCBANK"]["slug"] == "banks"
    assert "BHARTIARTL" not in g                                              # its group has no reading in this data set: left out, never guessed
    assert "NOTASTOCK" not in g and "../X" not in g and len(g) == 2
    assert (await anon.get("/api/sectors/membership")).json()["groups"] == {}


async def test_the_state_history_carries_the_daily_share_of_stocks_rising_for_each_group(gold, out):  # noqa: F811
    d = (await gold.get("/api/sector-history")).json()
    for g in d["groups"]:
        assert len(g["rising"]) == len(d["dates"]) == len(g["states"])
        assert all(v is None or 0 <= v <= 100 for v in g["rising"])
    assert any(v is not None for g in d["groups"] for v in g["rising"])


# ------------------------------------------------------------------------------------------------ the Sectors view (?show=sectors, task #192)
def _add_sectors_view(out):
    """by-sector/ as the job writes it: the same files, groups named after NSE sectors."""
    lvl = fakes.make_release((out / "current").resolve() / sd.LEVELS_DIR, rotation=True)
    b = json.loads((lvl / "sectors" / "_board.json").read_text())
    for r in b["rows"]:
        r["kind"], r["sector"] = "sector", "Metals & Mining"
    b["industries"] = 0
    (lvl / "sectors" / "_board.json").write_text(json.dumps(b))
    sd.clear_cache()
    return lvl


async def test_the_sectors_view_says_why_until_it_is_added_and_the_industries_view_is_untouched(gold, out):  # noqa: F811
    for url in ("/api/sectors?show=sectors", "/api/sectors/ferrous-metals?show=sectors", "/api/rotation?show=sectors", "/api/sector-history?show=sectors",
                "/api/sector-map?show=sectors", "/api/sectors/membership?symbols=TATASTEEL&show=sectors"):
        r = await gold.get(url)
        assert r.status_code == 503 and r.json()["reason"].startswith("The Sectors view is not loaded yet:") and r.headers["cache-control"] == "no-store", url
    ind = await gold.get("/api/sectors")
    assert ind.status_code == 200 and ind.json()["show"] == "industries" and len(ind.json()["rows"]) == 3
    assert (await gold.get("/api/sectors/status")).json()["sectorsViewLoaded"] is False


async def test_the_sectors_view_reads_by_sector_with_the_same_plan_rules(gold, out):  # noqa: F811
    _add_sectors_view(out)
    b = (await gold.get("/api/sectors?show=sectors")).json()
    assert b["show"] == "sectors" and b["industries"] == 0 and all(r["kind"] == "sector" for r in b["rows"]) and b["plan"] == "gold"
    assert all(r["kind"] != "sector" or r["sector"] != "Metals & Mining" for r in (await gold.get("/api/sectors")).json()["rows"])   # the default view is the industries' board
    p = (await gold.get("/api/sectors/ferrous-metals?show=sectors")).json()
    assert p["stocks"] and p["locked"] == {}                                                # Gold: the same full page as the industry pages
    rot = await gold.get("/api/rotation?show=sectors")
    assert rot.status_code == 200 and rot.json()["show"] == "sectors"
    assert (await gold.get("/api/sectors/status")).json()["sectorsViewLoaded"] is True
    m = (await gold.get("/api/sectors/membership?symbols=TATASTEEL&show=sectors")).json()
    assert m["groups"] == {} or all(g["slug"] in {r["slug"] for r in b["rows"]} for g in m["groups"].values())


async def test_any_other_show_value_is_the_industries_view_and_never_a_path(gold, out):  # noqa: F811
    _add_sectors_view(out)
    for v in ("../..", "by-sector", "SECTORS", "%2e%2e"):
        r = await gold.get(f"/api/sectors?show={v}")
        assert r.status_code == 200 and r.json()["show"] == "industries", v
