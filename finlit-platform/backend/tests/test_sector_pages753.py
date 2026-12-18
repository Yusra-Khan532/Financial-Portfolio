"""Task #753: Sector Pulse and Sector Rotation as one data model (finlit/sector_pages.py, GET /api/sectors/pages and /api/sectors/pages/holdings).

The pages run the approved preview's own page code, which reads D1..D7 and META in the preview's shapes (pack reference/source/data*.json). These tests
build a small fake release (both views, rotation, pages with a Sunday session, a stray "CHEMICALS" sector) and check:
  * every key and tuple length equals the preview's sample (the shape the page code unpacks index by index);
  * D-01 one counted figure, D-02/D-03 the duplicate sector dropped and the ranks renumbered 1..N, D-06 Friday labels, D-11 names with commas,
    D-12 "of N"; company names (F-02); the root fix in finlit_technicals/industries.py;
  * the routes: Gold gate (403 for a free member), the model, the holdings answer.
"""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from finlit import sector_data as sd
from finlit import sector_pages as sp
from finlit.results import quarter_info
from finlit_technicals.industries import build_groups, canonical_names
from test_auth import anon, app, new_client, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)

SRC = Path(__file__).resolve().parents[1].parent / "docs" / "design" / "sector-pages-753" / "pack" / "reference" / "source"


def preview():
    """The preview's sample model, put together as its build.sh does (D5 = data5a + data5b, D6 = data6a + 6b + 6c)."""
    load = lambda n: json.loads((SRC / n).read_text(encoding="utf-8"))   # noqa: E731
    return {"D1": load("data1.json"), "D2": load("data2.json"), "D3": load("data3.json"), "D4": load("data4.json"),
            "D5": load("data5a.json") + load("data5b.json"), "D6": load("data6a.json") + load("data6b.json") + load("data6c.json"), "D7": load("data7.json")}


# ------------------------------------------------------------------------------------------------ a fake release
LAST = "2026-12-15"
SUNDAY = "2026-11-08"          # a special Sunday session: the week's last session, labelled Fri 6 Nov (D-06)


def sessions():
    d, out = date(2026, 4, 1), []
    while d.isoformat() <= LAST:
        if d.weekday() < 5 or d.isoformat() == SUNDAY:
            out.append(d.isoformat())
        d += timedelta(days=1)
    return out


DATES = sessions()


def history(code, above20=55.0):
    n = len(DATES)
    return {"dates": DATES, "above_9": [50.0] * n, "above_20": [above20] * n, "above_50": [45.0] * n, "state_code": [code] * n,
            "index_vs_52w_high": [-5.0] * n, "stocks_counted": [10] * n}


def stock(sym, name, industry, ret, rank, quarter, peer="In line", flag=None):
    return {"symbol": sym, "name": name, "industry": industry, "close": 100.0, "traded_today": True, "rank_6m": rank, "return_6m_pct": ret,
            "quarter": quarter, "quarter_name": "x", "leader_flag": flag, "amfi_category": "Small Cap", "peer_label": peer}


def stocks_of(prefix, industry, n, names=None):
    names = names or {}
    out = []
    for k in range(n):
        sym = f"{prefix}{k}"
        out.append(stock(sym, names.get(sym, f"{prefix.title()} Company {k} Limited"), industry, ret=round(60 - 7.5 * k, 1) if k != n - 1 else None,
                         rank=k + 1, quarter=min(4, 1 + 4 * k // n), peer=("Leader", "In line", "Laggard")[k % 3]))
    return out


# sectors with a reading (the Sectors view), in the board's order: state group, then the share above the longer trend
SECTORS = [
    # name, slug, state, counted, listed, industries, stocks
    ("Textiles", "textiles", "washout", 12, 40, ["Textiles & Apparels"],
     stocks_of("TEX", "Textiles & Apparels", 12, {"TEX0": "Kolte - Patil Developers Limited", "TEX1": "KDDL Limited"})),
    ("Oil Gas & Consumable Fuels", "oil-gas-consumable-fuels", "washout", 6, 9, ["Gas", "Petroleum Products"],
     stocks_of("OIL", "Petroleum Products", 4) + stocks_of("GAS", "Gas", 2)),
    ("Chemicals", "chemicals", "washout", 8, 20, ["Chemicals & Petrochemicals"], stocks_of("CHM", "Chemicals & Petrochemicals", 8)),
    ("Media Entertainment & Publication", "media-entertainment-publication", "fading", 5, 30, ["Entertainment"], stocks_of("MED", "Entertainment", 5)),
]
INDUSTRIES = [
    # name, slug, sector (as the release spells it), state, stocks
    ("Textiles & Apparels", "textiles-apparels", "Textiles", "thrust_cap", SECTORS[0][6]),
    ("Chemicals & Petrochemicals", "chemicals-petrochemicals", "CHEMICALS", "washout", SECTORS[2][6]),   # a sector spelt in capitals (the stray spelling)
    ("Oil Gas & Consumable Fuels", "oil-gas-consumable-fuels", "Oil Gas & Consumable Fuels", "fading", SECTORS[1][6]),
]
COUNTED = 31                  # universe.counted_in_groups_with_reading (the breadth figure)
STOCKS_COUNTED = 44           # the board's stocks_counted: also the groups too small for a reading (D-01: never shown)


def group_row(name, slug, code, counted, listed, industries, sector=None, kind="sector", rot=None):
    return {"name": name, "slug": slug, "kind": kind, "sector": sector or name, "industries": industries, "date": LAST, "state": code, "state_code": code,
            "breadth": {"above_9": 41.7, "above_20": 33.3, "above_50": 25.0}, "index_vs_52w_high": -7.7, "higher_low_share": 30.55,
            "last_thrust": {"type": "C", "date": "2025-04-15", "sessions_ago": 414}, "leader_flags": 1, "stocks_counted": counted,
            "members_not_traded_today": 0, "stocks_listed": listed, "stocks_traded_today": counted, "rotation": rot}


def rot_row(name, slug, rank, corner="ahead_gaining", prev="ahead_slowing", counted=10, s6=4.4, lm=3.6):
    tail_dates = ["2026-10-23", "2026-10-30", SUNDAY, "2026-11-13", "2026-11-20", "2026-11-27", "2026-12-04", "2026-12-11", LAST]
    return {"name": name, "slug": slug, "corner": corner, "corner_name": "x", "corner_since": "2026-11-27", "weeks_in_corner": 3, "previous_corner": prev,
            "strength_pts": s6, "change_pts": lm, "rank": rank, "ranked": 5, "rank_change_1w": 1, "rank_change_4w": -2, "rank_best_26w": 1,
            "rank_worst_26w": 9, "stocks_counted": counted, "tail": [{"date": d, "strength": 1.0 + k, "change": -0.5 + k / 10, "corner": corner} for k, d in enumerate(tail_dates)]}


MARKET = {"date": LAST, "nifty50": 25900.6, "nifty50_200d_average": 24313.74, "pct_vs_200d": 6.53, "above_200d": True}


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj), encoding="utf-8")


def make_release(rel: Path) -> Path:
    lvl = rel / sd.LEVELS_DIR
    # ---- the Sectors view, with the stray "CHEMICALS" in too small AND in the rotation ranks (a tie at 3, as live had two 15s)
    rots = [rot_row("Textiles", "textiles", 1), rot_row("Oil Gas & Consumable Fuels", "oil-gas-consumable-fuels", 2, corner="behind_slipping", s6=-2.0, lm=-1.5),
            rot_row("Chemicals", "chemicals", 3), rot_row("CHEMICALS", "chemicals-2", 3, counted=0), rot_row("Media Entertainment & Publication", "media-entertainment-publication", 5)]
    rows = [group_row(n, s, c, cnt, lst, inds, rot={"corner": "ahead_gaining", "rank": next(r["rank"] for r in rots if r["slug"] == s)}) for n, s, c, cnt, lst, inds, _ in SECTORS]
    write(lvl / "sectors" / "_board.json", {
        "date": LAST, "groups": 4, "stocks_counted": STOCKS_COUNTED, "market": MARKET, "rows": rows,
        "too_few_stocks": [{"name": "CHEMICALS", "slug": "chemicals-2", "kind": "sector", "stocks_counted": 0},
                           {"name": "Diversified", "slug": "diversified", "kind": "sector", "stocks_counted": 5}],
        "universe": {"counted_in_groups_with_reading": COUNTED},
        "leader_flags": [{"symbol": "TEX1", "group": "Textiles", "group_slug": "textiles", "tier_code": 1, "sessions_ago": 3},
                         {"symbol": "OIL0", "group": "Oil Gas & Consumable Fuels", "group_slug": "oil-gas-consumable-fuels", "tier_code": 2, "sessions_ago": 0}]})
    for (n, s, c, cnt, lst, inds, stk), row in zip(SECTORS, rows):
        write(lvl / "sectors" / f"{s}.json", {**row, "history": history(c), "stocks": stk,
                                              "not_counted": [{"symbol": f"NC{s[:3].upper()}", "name": "Not Counted Company Ltd."}]})
    write(lvl / "rotation" / "_map.json", {"date": LAST, "rows": rots})
    # ---- the Industries view
    irots = [rot_row(n, s, k + 1) for k, (n, s, *_rest) in enumerate(INDUSTRIES)]
    irows = [group_row(n, s, c, len(stk), len(stk) + 3, [n], sector=sec, kind="industry") for n, s, sec, c, stk in INDUSTRIES]
    write(rel / "sectors" / "_board.json", {
        "date": LAST, "groups": 3, "stocks_counted": STOCKS_COUNTED, "market": MARKET, "rows": irows,
        "too_few_stocks": [{"name": "Paper Forest & Jute Products", "slug": "paper-forest-jute-products", "kind": "industry", "stocks_counted": 2}],
        "universe": {"counted_in_groups_with_reading": COUNTED},
        "leader_flags": [{"symbol": "TEX1", "group": "Textiles & Apparels", "group_slug": "textiles-apparels", "tier_code": 1, "sessions_ago": 3}]})
    for (n, s, sec, c, stk), row in zip(INDUSTRIES, irows):
        write(rel / "sectors" / f"{s}.json", {**row, "history": history(c), "stocks": stk, "not_counted": []})
    write(rel / "rotation" / "_map.json", {"date": LAST, "rows": irots})
    write(rel / "_summary.json", {"meta": {}, "stocks": [{"symbol": "TEX0", "st": 11.4, "lt": -67.5, "peer_label": "Leader"}, {"symbol": "BAD", "error": "boom"}]})
    return rel


def breadth_payload():
    days = [{"d": d, "n": 31, "a20": 12, "a50": 10, "a200": 15, "n200": 30, "rose": 20, "fell": 11, "hi52": 2, "lo52": 1} for d in DATES[-260:]]
    for d in days:
        if d["d"] == "2026-11-13":
            d["a20"] = 24                                   # a month before the last close: 24 of 31 above their 20-day average
    sizes = [{"band": b, "n": 8, "a20": 3, "a50": 2, "a200": 4, "n200": 8, "rose": 5, "fell": 3, "hi52": 1, "lo52": 0, "a50_month_ago_pct": 10.0, "a50_3m_pct": [1.0]}
             for b in ("large", "mid", "small", "micro")]
    return {"as_of": LAST, "counted": COUNTED, "traded": 33, "days": days, "month_ago": "2026-11-13", "sizes": sizes, "unsized": 0}


def results_extra():
    mkt = {"medianRevenueYoY": 16.8, "medianProfitYoY": 10.8, "medianNpmChange": 0.1}
    return {"quarter": quarter_info(date(2026, 9, 30)),
            "industries": [{"name": "Oil Gas & Consumable Fuels", "companies": 60, "declared": 55, "withNumbers": 50, "medianRevenueYoY": 20.0,
                            "medianProfitYoY": 15.0, "vsMarket": "Ahead", "market": mkt},
                           {"name": "Textiles & Apparels", "companies": 40, "declared": 30, "withNumbers": 28, "medianRevenueYoY": 5.0, "medianProfitYoY": -3.0,
                            "vsMarket": "Behind", "market": mkt},
                           {"name": "Nothing Yet", "companies": 4, "declared": 0, "withNumbers": 0, "medianRevenueYoY": None, "medianProfitYoY": None,
                            "vsMarket": None, "market": mkt}]}


def extra():
    basic = {f"TEX{k}": ("Garments & Apparels" if k < 6 else "Other Textile Products" if k < 11 else None) for k in range(12)}
    return {"breadth": breadth_payload(), "results": results_extra(),
            "prism": {"TEX0": {"final": 54.4, "st": 5, "lt": 5}, "TEX1": {"final": None, "st": 20.5, "lt": -30.5}},
            "peer": {"TEX0": "Leader", "TEX1": "Laggard"}, "basic": basic, "mcap": {"TEX0": 80000.0, "TEX1": 30000.0, "TEX2": 12000.0, "TEX3": 900.0},
            "names": {}, "listed": {"Diversified": 18}}


@pytest.fixture
def rel(tmp_path):
    sd.clear_cache()
    yield make_release(tmp_path / "rel")
    sd.clear_cache()


@pytest.fixture
def model(rel):
    return sp.build(rel, extra())


# ------------------------------------------------------------------------------------------------ shapes: the preview's, key for key and tuple for tuple
def same(ours, theirs, what):
    """Every tuple of ours is as long as the preview's (and there is at least one to compare)."""
    assert ours and theirs, what
    assert {len(x) for x in ours} == {len(theirs[0])}, (what, {len(x) for x in ours}, len(theirs[0]))


def test_every_key_and_tuple_length_is_the_previews(model):
    P, M = preview(), model
    assert set(M) == {"v", "D1", "D2", "D3", "D4", "D5", "D6", "D7", "META"} and M["v"] == 1
    for k in ("D1", "D2", "D3", "D4"):
        assert set(M[k]) == set(P[k]), k
    assert set(M["D1"]["sectors"]) == set(P["D1"]["sectors"])
    same(M["D1"]["sectors"]["rows"], P["D1"]["sectors"]["rows"], "sector row")
    assert len(M["D1"]["sectors"]["rows"][0]) == 29 and len(M["D3"]["ind"]["rows"][0]) == 19
    same(M["D1"]["mood"], P["D1"]["mood"], "mood")
    same(M["D1"]["flags"], P["D1"]["flags"], "flags")
    same(M["D1"]["results"]["ind"], P["D1"]["results"]["ind"], "results")
    assert set(M["D1"]["results"]) == set(P["D1"]["results"]) and len(M["D1"]["results"]["mkt"]) == 2
    same(M["D1"]["sectors"]["tooFew"], P["D1"]["sectors"]["tooFew"], "tooFew")
    for i, rows in M["D2"]["top"].items():
        same(rows, P["D2"]["top"]["0"], "top")
        assert len(M["D4"]["topPeer"][int(i)]) == len(rows)
    for v in M["D3"]["sub"].values():
        assert len(v) == len(P["D3"]["sub"]["0"]) and all(len(x) == 2 for x in v[0])
    assert set(M["D3"]["ind"]) == set(P["D3"]["ind"]) and set(M["D3"]["breadth"]) == set(P["D3"]["breadth"])
    same(M["D3"]["ind"]["rows"], P["D3"]["ind"]["rows"], "industry row")
    same(M["D3"]["ind"]["tooFew"], P["D3"]["ind"]["tooFew"], "industry tooFew")
    same(M["D3"]["breadth"]["days"], P["D3"]["breadth"]["days"], "breadth day")
    same(M["D3"]["breadth"]["sizes"], P["D3"]["breadth"]["sizes"], "breadth size")
    for x in M["D5"]:
        assert set(x) == set(P["D5"][0])
        same(x["top"] + x["bot"], P["D5"][0]["top"], "D5 stock")
        if x["sub"]:
            same(x["sub"], P["D5"][0]["sub"], "D5 sub-industry")
        assert len(x["small"]) == 2
    assert len(M["D5"]) == len(M["D1"]["sectors"]["rows"])
    for x in M["D6"]:
        assert len(x) == len(P["D6"][0])
        same(x[4] + x[5], P["D6"][0][4], "D6 stock")
        for f in x[9]:
            assert len(f) == 3
    row = M["D1"]["sectors"]["rows"][0]
    assert len(row[14]) == len(row[15]) == len(M["D1"]["sectors"]["weeks"]) == sp.WEEKS == len(P["D1"]["sectors"]["weeks"])
    assert len(row[27]) == len(M["D1"]["sectors"]["tailDates"]) == len(P["D1"]["sectors"]["tailDates"]) == sp.TAIL and all(len(t) == 2 for t in row[27])
    assert isinstance(row[28], str) and isinstance(M["D3"]["ind"]["rows"][0][12], str)
    assert set(M["META"]) == {"last", "market", "tooFew", "quarter", "quarterMonths", "notRead"}   # notRead: send-back of 18 Dec 2026 (H-2)
    assert set(M["META"]["market"]) == {"nifty", "avg", "pct", "date", "monthAgoPct"} and all(len(x) == 3 for x in M["META"]["tooFew"])
    json.dumps(M, allow_nan=False)                       # what the route sends: no NaN anywhere


def test_the_members_own_holdings_are_left_empty_for_the_browser(model):
    assert model["D1"]["wl"] == [] and model["D2"]["pf"] == [] and model["D4"]["pfPeer"] == [] and model["D4"]["wlPeer"] == []


def test_sector_rows_mean_what_the_page_code_reads(model):
    rows = model["D1"]["sectors"]["rows"]
    tex = rows[0]
    assert tex[:6] == ["Textiles", "textiles", "Textiles", "B", 12, 40] and tex[6:10] == [41.7, 33.3, 25.0, -7.7]
    assert tex[10:14] == [414, "C", "2025-04-15", 30.6]          # D-04 stays as the data has it (an open team question): no hand fix
    assert tex[14] == "B" * 27 and tex[15] == [55] * 27
    assert tex[16:20] == ["AG", "AS", "2026-11-27", 3] and tex[21:27] == [1, -2, 1, 9, 4.4, 3.6] and tex[28] == "Textiles & Apparels"
    assert tex[27][-1] == [9.0, 0.3] and tex[27][0] == [2.0, -0.4]   # the last 8 weekly closes of the tail, oldest first
    assert rows[1][16] == "BS" and rows[3][3] == "L"


# ------------------------------------------------------------------------------------------------ the data fixes
def test_d01_one_counted_figure_everywhere(model):
    assert model["D1"]["sectors"]["counted"] == model["D3"]["breadth"]["counted"] == COUNTED != STOCKS_COUNTED
    assert model["D3"]["breadth"]["days"][-1][1] == COUNTED


def test_d02_d03_the_stray_capitals_sector_is_dropped_and_the_ranks_run_1_to_n(model):
    sec = model["D1"]["sectors"]
    names = [r[0] for r in sec["rows"]]
    assert "CHEMICALS" not in names and "Chemicals" in names
    assert [x[0] for x in sec["tooFew"]] == ["Diversified"] and [x[0] for x in model["META"]["tooFew"]] == ["Diversified"]   # never "too small"
    assert model["META"]["tooFew"] == [["Diversified", 5, 18]]
    assert sorted(r[20] for r in sec["rows"]) == [1, 2, 3, 4] and sec["ranked"] == 4          # D-12: "of 4", no tie at 3, no gap at 5
    by = {r[0]: r for r in sec["rows"]}
    assert by["Chemicals"][20] == 3 and by["Media, Entertainment & Publication"][20] == 4
    assert by["Media, Entertainment & Publication"][21:23] == [1, -2]                         # the rank changes stay as given
    assert all(sum(m[1:]) == 4 for m in model["D1"]["mood"])                                 # the mood counts the 4 kept sectors only


def test_duplicates_and_renumber_rules():
    assert sp.duplicates([("Chemicals", 89), ("CHEMICALS", 0), ("Power", 21)]) == {"CHEMICALS"}
    assert sp.duplicates([("Chemicals", 89), ("CHEMICALS", 3)]) == set()                 # a spelling with counted stocks is never dropped
    assert sp.duplicates([("Utilities", 0), ("UTILITIES", 0)]) == {"UTILITIES"}          # both empty: one spelling kept
    assert sp.duplicates([("Power", 0)]) == set()
    assert sp.renumber({"a": 1, "b": 15, "c": 17, "d": None, "e": 16}) == {"a": 1, "b": 2, "e": 3, "c": 4}


def test_an_industry_of_a_sector_spelt_in_capitals_points_at_the_kept_sector(model):
    by = {r[1]: r for r in model["D3"]["ind"]["rows"]}
    assert by["chemicals-petrochemicals"][2] == "Chemicals"
    secs = {r[0] for r in model["D1"]["sectors"]["rows"]}
    assert all(r[2] in secs for r in model["D3"]["ind"]["rows"])           # every industry finds its sector (engine: IND.secObj)


def test_d06_weekly_labels_are_the_friday_close():
    assert sp.friday("2026-11-08") == "2026-11-06" and sp.friday("2026-11-07") == "2026-11-06" and sp.friday("2026-12-15") == "2026-12-15"
    assert sp.friday("2026-12-11") == "2026-12-11" and sp.friday(None) is None and sp.friday("bad") is None


def test_d06_in_the_model(model):
    weeks, tail = model["D1"]["sectors"]["weeks"], model["D1"]["sectors"]["tailDates"]
    assert SUNDAY not in weeks and "2026-11-06" in weeks and weeks[-1] == LAST
    assert all(date.fromisoformat(d).weekday() < 5 for d in weeks + tail + [m[0] for m in model["D1"]["mood"]])
    assert tail == ["2026-10-30", "2026-11-06", "2026-11-13", "2026-11-20", "2026-11-27", "2026-12-04", "2026-12-11", LAST]
    assert all(date.fromisoformat(d[0]).weekday() < 5 for d in model["D3"]["breadth"]["days"])
    assert model["D3"]["breadth"]["days"][-1][0] == LAST


def test_d11_display_names_with_commas_everywhere(model):
    names = [r[0] for r in model["D1"]["sectors"]["rows"]]
    assert "Oil, Gas & Consumable Fuels" in names and "Media, Entertainment & Publication" in names
    assert "Oil Gas & Consumable Fuels" not in json.dumps(model)
    assert model["D3"]["ind"]["tooFew"] == [["Paper, Forest & Jute Products", 2]]
    assert {x[0] for x in model["D1"]["results"]["ind"]} == {"Oil, Gas & Consumable Fuels", "Textiles & Apparels"}
    by = {r[1]: r for r in model["D3"]["ind"]["rows"]}
    assert by["oil-gas-consumable-fuels"][0] == by["oil-gas-consumable-fuels"][2] == "Oil, Gas & Consumable Fuels"


def test_company_names_are_the_companies_own_never_tickers(model):
    assert sp.company_name("Kolte - Patil Developers Limited", "KOLTEPATIL") == "Kolte-Patil Developers"
    assert sp.company_name("KDDL Limited", "KDDL") == "KDDL" and sp.company_name("Dr. Lal Path Labs Ltd.", "LALPATHLAB") == "Dr. Lal Path Labs"
    assert sp.company_name("Ratnaveer Precision Engineering Limited", "RATNAVEER") == "Ratnaveer Precision Engineering"
    assert sp.company_name(None, "xyz") == "XYZ"
    top = model["D2"]["top"]["0"]
    assert top[0][0] == "Kolte-Patil Developers" and top[1][0] == "KDDL"
    assert model["D7"]["Kolte-Patil Developers"] == "TEX0" and model["D7"]["KDDL"] == "TEX1"
    named = {r[0] for rows in model["D2"]["top"].values() for r in rows} | {f[0] for f in model["D1"]["flags"]}
    named |= {r[0] for x in model["D5"] for r in x["top"] + x["bot"]} | {r[0] for x in model["D6"] for r in x[4] + x[5]}
    named |= {s[k] for x in model["D5"] for s in x["sub"] for k in (4, 6)}
    assert named <= set(model["D7"])                                             # D7: every company the model names -> its ticker
    assert not any(n.endswith((" Limited", " Ltd", " Ltd.")) for n in model["D7"])


def test_stock_tuples_top_panel_sub_industries(model):
    tex = model["D2"]["top"]["0"]
    assert [r[2] for r in tex][:3] == [60.0, 52.5, 45.0] and tex[-1][2] is None                # best first; no return goes last (D-08)
    assert tex[0][1] == 0 and tex[0][3] == "L"                                                # its industry in D3.sub; the release's own label
    assert tex[0][4:] == ["L", 54, 11, -68]                                                  # Large (above Rs 75,000 Cr); Prism; summary technicals (halves away)
    assert tex[1][4:] == ["M", None, 21, -31] and tex[2][4] == "S" and tex[3][4] == "X"       # not rated: Prism null; technicals from the stored report
    assert model["D4"]["topPeer"][0][:3] == "AGG"                                             # the weekly record first, then the release's label
    assert model["D3"]["sub"]["0"] == [[["Textiles & Apparels", 12]], 12, 28, None]
    p = model["D5"][0]
    assert p["n"] == 12 and len(p["top"]) == 10 and [r[0] for r in p["bot"]] == ["Tex Company 10", "Tex Company 11"]
    assert p["med"] == 22.5 and p["top"][0][3] == 1 and p["top"][0][4] == "A"
    assert [s[0] for s in p["sub"]] == ["Garments & Apparels", "Other Textile Products"] and p["sub"][0][1] == 6
    assert p["sub"][0][4:] == ["Kolte-Patil Developers", 60.0, "Tex Company 5", 22.5]
    assert p["small"] == [0, 0] and p["none"] == [["Tex Company 11", None]] and p["noneN"] == 1
    assert model["D5"][1]["sub"] == [] and model["D5"][1]["noneN"] == 6                       # no sub-industry known for these stocks


def test_flags_results_breadth_and_meta(model):
    assert model["D1"]["flags"] == [["Oil Company 0", 1, "F", 0], ["KDDL", 0, "E", 3]]                 # latest first; Full flag F, Early flag E
    r = model["D1"]["results"]
    assert r["q"] == "Jul to Sep 2026" and r["fq"] == "Q2 FY27" and r["mkt"] == [16.8, 10.8]
    assert ["Oil, Gas & Consumable Fuels", 50, 20.0, 15.0, "A"] in r["ind"] and ["Textiles & Apparels", 28, 5.0, -3.0, "B"] in r["ind"]
    meta = model["META"]
    assert meta["quarter"] == "Jul\u2013Sep 2026 (Q2 FY27)" and meta["quarterMonths"] == "Jul\u2013Sep 2026" and meta["last"] == LAST
    assert meta["market"] == {"nifty": 25900.6, "avg": 24313.74, "pct": 6.5, "date": LAST, "monthAgoPct": 77.4}
    b = model["D3"]["breadth"]
    assert b["asof"] == LAST and b["month_ago"] == "2026-11-13" and b["days"][-1] == [LAST, 31, 12, 10, 15, 30, 20, 11, 2, 1]
    assert b["sizes"][0] == ["large", 8, 3, 2, 4, 8, 5, 1, 0]
    d6 = {x[0]: x for x in model["D6"]}
    assert d6["textiles-apparels"][9] == [["KDDL", "E", 3]] and d6["textiles-apparels"][1] == "Textiles & Apparels" and d6["textiles-apparels"][2] == 12


def test_what_the_release_cannot_give_is_null_never_invented(rel):
    m = sp.build(rel, {})
    assert m["D1"]["results"] == {"q": None, "fq": None, "mkt": [None, None], "ind": []}
    assert m["META"]["quarter"] is None and m["META"]["quarterMonths"] is None and m["META"]["market"]["monthAgoPct"] is None
    assert m["META"]["tooFew"] == [["Diversified", 5, None]]
    top = m["D2"]["top"]["0"][0]
    assert top[4] is None and top[5] is None and top[6:] == [11, -68]                       # no market value, no stored Prism: null
    b = m["D3"]["breadth"]
    assert b["counted"] == COUNTED and b["month_ago"] is None and b["sizes"] == []
    assert b["days"] == [[LAST, COUNTED, 9, 7, None, None, None, None, None, None]]        # the latest close from the release's own groups
    assert m["D5"][0]["sub"] == [] and m["D5"][0]["none"] == []                             # sub-industries not read: nothing claimed


def test_no_sectors_view_no_model(tmp_path):
    rel = make_release(tmp_path / "r")
    (rel / sd.LEVELS_DIR / "sectors" / "_board.json").unlink()
    sd.clear_cache()
    assert sp.build(rel, {}) is None and sp.build(None) is None


def test_holdings_lookup(model, rel):
    look = sp.lookup(rel, model)
    classes = {"ZZZ": ("Power", "Power"), "DIV1": ("Diversified", "Diversified")}
    who = sp.who(["TEX1", "CHM2", "OIL0", "NCTEX", "ZZZ", "DIV1"], look, classes, {"ZZZ": "Zed Power Ltd"}, {"TEX1": "Laggard"})
    assert who["TEX1"] == ["KDDL", 0, "G"]
    assert who["CHM2"] == ["Chm Company 2", 2, "G"] and who["OIL0"] == ["Oil Company 0", 1, "A"]
    assert who["NCTEX"] == ["Not Counted Company", 0, "-"]                     # listed but not counted: still its company name and its sector
    assert who["ZZZ"] == ["Zed Power", None, "-"] and who["DIV1"][1] is None    # a sector with no reading (too small, or not on the board): null


# ------------------------------------------------------------------------------------------------ D-03 at the root: the sector job's grouping
def test_build_groups_reads_case_variants_of_one_sector_as_one_group():
    keys = [f"S{k}" for k in range(14)]
    cls = {k: ("Chemicals & Petrochemicals", "Chemicals") for k in keys[:10]}
    cls.update({"S10": ("Chemicals & Petrochemicals", "CHEMICALS"), "S11": ("Fertilizers", "CHEMICALS"), "S12": ("Power", "Power"), "S13": ("Power", "POWER ")})
    groups, meta = build_groups(keys, [True] * 14, cls, level="sector")
    assert set(groups) == {"Chemicals", "Power"} and len(groups["Chemicals"]) == 12 and meta["Chemicals"]["industries"] == ["Chemicals & Petrochemicals", "Fertilizers"]
    assert len(groups["Power"]) == 2                                            # a tie: the spelling not in capitals
    igroups, imeta = build_groups(keys, [True] * 14, cls, min_members=10)
    assert "CHEMICALS" not in igroups and all(m["sector"] != "CHEMICALS" for m in imeta.values()) and len(igroups["Chemicals & Petrochemicals"]) == 11
    assert canonical_names(["CHEMICALS", "Chemicals", "Chemicals"]) == {"CHEMICALS": "Chemicals", "Chemicals": "Chemicals"}
    assert canonical_names(["Metals & mining", "Metals & Mining"])["Metals & mining"] == "Metals & Mining"   # a tie, neither in capitals: the title-case one


def test_build_groups_unchanged_without_case_variants():
    keys = ["A", "B", "C"]
    cls = {"A": ("Banks", "Financial Services"), "B": ("Banks", "Financial Services"), "C": ("Power", "Power")}
    assert build_groups(keys, [True] * 3, cls, level="sector")[0] == {"Financial Services": [0, 1], "Power": [2]}
    assert build_groups(keys, [True] * 3, cls, min_members=1)[0] == {"Banks": [0, 1], "Power": [2]}


# ------------------------------------------------------------------------------------------------ over HTTP
@pytest.fixture
def live(tmp_path, monkeypatch):
    monkeypatch.setenv("SECTOR_OUT_DIR", str(tmp_path / "out"))
    monkeypatch.setenv("SECTORS_ENABLED", "1")
    sd.clear_cache()
    from finlit import sector_api
    sector_api._pages_memo.clear()
    root = tmp_path / "out"
    b = sd.building_dir(root, "20261215-0700")
    make_release(b)
    sd.publish(b, root, "20261215-0700")
    yield root
    sector_api._pages_memo.clear()
    sector_api._pages_bg.pop("misses", None)
    sd.clear_cache()


@pytest.mark.integration
async def test_routes_gold_gate_model_and_holdings(app, anon, live):  # noqa: F811
    free = await signed_in(app, "free-753@example.com", plan="free")
    gold = await signed_in(app, "gold-753@example.com", plan="gold")
    try:
        for c in (anon, free):
            for url in ("/api/sectors/pages", "/api/sectors/pages/holdings?symbols=TEX0"):
                r = await c.get(url)
                assert r.status_code == 403 and r.json()["status"] == "plan_required" and "D1" not in r.text, (url, r.text)
        r = await gold.get("/api/sectors/pages")
        assert r.status_code == 200, r.text
        m = r.json()
        assert m["v"] == 1 and [x[0] for x in m["D1"]["sectors"]["rows"]][:2] == ["Textiles", "Oil, Gas & Consumable Fuels"] and m["D1"]["sectors"]["ranked"] == 4
        assert m["D1"]["sectors"]["counted"] == COUNTED and m["META"]["last"] == LAST
        assert r.headers["cache-control"].startswith("private") and "Cookie" in r.headers["vary"] and r.headers["etag"]
        again = await gold.get("/api/sectors/pages", headers={"If-None-Match": r.headers["etag"]})
        assert again.status_code == 304
        h = await gold.get("/api/sectors/pages/holdings?symbols=tex1,OIL0,bad sym,../x," + ",".join(f"S{k}" for k in range(600)))
        assert h.status_code == 200 and h.headers["cache-control"].startswith("private")
        who = h.json()
        assert who["date"] == LAST and who["who"]["TEX1"] == ["KDDL", 0, "I"] and who["who"]["OIL0"][1] == 1
        assert "BAD SYM" not in who["who"] and "../X" not in who["who"] and len(who["who"]) <= 500
        assert (await gold.get("/api/sectors/textiles-apparels")).status_code in (200, 404, 503)   # the slug route still answers its own addresses
    finally:
        await free.aclose()
        await gold.aclose()


# ------------------------------------------------------------------------------------------------ send-back of 18 Dec 2026 (Pranjal Jain; CHECKLIST H)
def test_h1_the_model_sends_micro_caps_as_x(model):
    sizes = {r[0]: r[4] for rows in model["D2"]["top"].values() for r in rows}
    assert "X" in sizes.values() and set(sizes.values()) <= {"L", "M", "S", "X", None}      # TEX3 (Rs 900 Cr) is a Micro cap; the page names it


def test_h5_a_name_in_capitals_reads_in_title_case():
    assert sp.company_name("SKY GOLD AND DIAMONDS LIMITED", "SKYGOLD") == "Sky Gold and Diamonds"
    assert sp.company_name("HDFC BANK LTD", "HDFCBANK") == "HDFC Bank" and sp.company_name("3M INDIA", "3MINDIA") == "3M India"
    assert sp.company_name("Sky Gold And Diamonds Ltd", "SKYGOLD") == "Sky Gold and Diamonds"       # the company list's spelling
    assert sp.company_name("Bank Of Maharashtra Limited", "MAHABANK") == "Bank of Maharashtra"
    assert sp.company_name("The Federal Bank Limited", "FEDERALBNK") == "The Federal Bank"          # a first "The" stays
    assert sp.company_name("KDDL Limited", "KDDL") == "KDDL" and sp.company_name("IFCI Limited", "IFCI") == "IFCI"   # F-02 unchanged
    assert sp.company_name("JSW STEEL", "JSWSTEEL") == "JSW Steel" and sp.company_name("S.P. APPARELS", "SPAL") == "S.P. Apparels"


def test_h5_the_short_forms_are_the_site_helpers_word_for_word():
    import re
    ts = (Path(__file__).resolve().parents[2] / "frontend" / "src" / "lib" / "displayName.ts").read_text(encoding="utf-8")
    block = re.search(r"export const ABBREV = new Set\(\((.*?)\)\.split\(\" \"\)\);", ts, re.S).group(1)
    words = set(" ".join(re.findall(r'"([^"]*)"', block)).split())
    assert words == set(sp.ABBREV), (sorted(words - set(sp.ABBREV)), sorted(set(sp.ABBREV) - words))


def test_h2_meta_names_the_parts_that_were_not_read(rel):
    x = extra()
    x["prism"] = None
    x["notRead"] = ["prism"]
    m = sp.build(rel, x)
    assert m["META"]["notRead"] == ["prism"]
    assert all(r[5] is None for rows in m["D2"]["top"].values() for r in rows)
    assert sp.build(rel, extra())["META"]["notRead"] == []


class _Store:
    def __init__(self):
        self.redis = None


class _Req:
    def __init__(self):
        class S:  # noqa: D401
            pass
        self.app = S()
        self.app.state = S()
        self.app.state.store = _Store()


async def test_h2_a_model_with_a_part_not_read_is_read_again_and_the_kept_one_is_served_meanwhile(live, monkeypatch):
    import asyncio
    from finlit import sector_api
    calls = []

    async def fake_extra(store, rel):
        calls.append(1)
        x = extra()
        if len(calls) == 1:                       # the first read: the Prism scores were slow
            x["prism"] = None
            x["notRead"] = ["prism"]
        else:
            x["notRead"] = []
        return x
    monkeypatch.setattr(sector_api, "_pages_extra", fake_extra)
    monkeypatch.setattr(sector_api, "PAGES_RETRY_S", 0)
    sector_api._pages_memo.clear()
    req = _Req()
    m = await sector_api._pages_model(req)
    assert m and json.loads(m["body"])["META"]["notRead"] == ["prism"] and m["notRead"] == ["prism"]
    first = m["etag"]
    m2 = await sector_api._pages_model(req)        # due again: the kept model is served at once, a new read runs in the background
    assert m2["etag"] == first
    await sector_api._pages_bg["task"]
    assert len(calls) == 2 and sector_api._pages_memo["notRead"] == [] and sector_api._pages_memo["etag"] != first
    assert json.loads(sector_api._pages_memo["body"])["META"]["notRead"] == []
    await sector_api._pages_model(req)             # complete and current: nothing is read again
    await asyncio.sleep(0)
    assert len(calls) == 2


async def test_h2_a_part_missed_again_and_again_is_read_after_60_then_120_then_300_seconds(live, monkeypatch):
    """The RAM session's advice (18 Dec 2026): under a slow database a part that keeps timing out is not asked for every minute."""
    import time
    from finlit import sector_api

    async def slow_prism(store, rel):
        return {**extra(), "prism": None, "notRead": ["prism"]}
    monkeypatch.setattr(sector_api, "_pages_extra", slow_prism)
    sector_api._pages_memo.clear()
    sector_api._pages_bg.pop("misses", None)
    waits = []
    for _ in range(4):
        await sector_api._pages_build(object(), sector_api._pages_rel(), "k")
        waits.append(round(sector_api._pages_memo["retryAt"] - time.time()))
    assert waits == [60, 120, 300, 300]

    async def complete(store, rel):
        return {**extra(), "notRead": []}
    monkeypatch.setattr(sector_api, "_pages_extra", complete)
    await sector_api._pages_build(object(), sector_api._pages_rel(), "k")      # a complete read starts the count again
    assert sector_api._pages_memo["retryAt"] is None and sector_api._pages_bg["misses"] == 0
    monkeypatch.setattr(sector_api, "_pages_extra", slow_prism)
    await sector_api._pages_build(object(), sector_api._pages_rel(), "k")
    assert round(sector_api._pages_memo["retryAt"] - time.time()) == 60


async def test_h2_without_a_kept_model_a_complete_read_is_kept_for_the_hour(live, monkeypatch):
    from finlit import sector_api

    async def fake_extra(store, rel):
        return {**extra(), "notRead": []}
    monkeypatch.setattr(sector_api, "_pages_extra", fake_extra)
    sector_api._pages_memo.clear()
    m = await sector_api._pages_model(_Req())
    assert m["notRead"] == [] and m["retryAt"] is None and "value" not in m and m["last"] == LAST


async def test_h3_the_keeper_builds_the_model_before_a_visitor_asks(live, monkeypatch):
    import asyncio
    from finlit import sector_api
    built = asyncio.Event()

    async def fake_extra(store, rel):
        built.set()
        return {**extra(), "notRead": []}
    monkeypatch.setattr(sector_api, "_pages_extra", fake_extra)
    sector_api._pages_memo.clear()
    req = _Req()

    async def visitors(_redis):
        return True
    task = asyncio.create_task(sector_api.pages_keeper(req.app, first=0, every=3600, active=visitors))
    try:
        await asyncio.wait_for(built.wait(), 10)
        for _ in range(100):
            if sector_api._pages_memo.get("body"):
                break
            await asyncio.sleep(0.05)
        assert sector_api._pages_memo.get("body") and sector_api._pages_memo["last"] == LAST
    finally:
        task.cancel()

    async def quiet(_redis):
        return False
    sector_api._pages_memo.clear()
    built.clear()
    task = asyncio.create_task(sector_api.pages_keeper(req.app, first=0, every=3600, active=quiet))
    await asyncio.sleep(0.3)
    task.cancel()
    assert not built.is_set() and not sector_api._pages_memo        # nobody on the site: the database is not woken
