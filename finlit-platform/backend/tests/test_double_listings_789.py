"""Task #789 (18 Dec 2026), point 6: a company under two symbols counted twice. Measured live: 17 share ISINs sat under two symbols in the
screener universe (/api/screener/universe), Rs 37,057 Cr counted twice in every sum a page made from it. The old rule (task #64) dropped a BSE
code only when an NSE row had the very same name, and only in the screener's own table and count; the universe list itself kept both rows.
Several pairs are not BSE+NSE at all but an old symbol left after a rename (BAJAJNIV/MAHSCOOTER, EVONILE/NOVARTIND). Now rows that share an
ISIN are one company: the screener's table and count leave the twin out, and the universe list keeps the twin row (task #542: pages look a code up) marked `twin_of` the row kept, so a sum skips it."""

import json
from datetime import datetime, timedelta, timezone

from finlit.api import _universe_head
from finlit.screener.data import Table, dedupe


def _row(sym, name, cap=None, isin=None, scored=True, age_days=0):
    r = {"symbol": sym, "name": name, "sector": "Industrials", "macro_sector": "Industrials", "industry": "Automobiles", "band": "mixed",
         "metrics": json.dumps({"market_cap": cap}) if scored else None, "market_cap": cap,
         "updated_at": datetime(2026, 12, 18, tzinfo=timezone.utc) - timedelta(days=age_days)}
    if scored:
        r["overall"] = 60
    if isin:
        r["isin"] = isin
    return r


def test_rows_sharing_an_isin_are_one_company_whatever_their_names():
    rows = [_row("MAHSCOOTER", "Maharashtra Scooters Ltd", 18000, "INE288A01013", age_days=40),     # the old symbol, its score old
            _row("BAJAJNIV", "Bajaj Nivesh Ltd", 18200, "INE288A01013"),                            # the same share after the rename
            _row("543971", "Bondada Engineering Limited", 900, "INE0Q8P01029"),                     # a BSE code with another spelling
            _row("BONDADA", "Bondada Engineering Ltd", 900, "INE0Q8P01029"),
            _row("500001", "Only On BSE Ltd", 50, "INE000X01011")]
    assert [r["symbol"] for r in dedupe(rows)] == ["BAJAJNIV", "BONDADA", "500001"]   # the NSE row, then the newest score
    assert [r["symbol"] for r in dedupe([dict(r, isin=None) for r in rows], {r["symbol"]: r["isin"] for r in rows})] == ["BAJAJNIV", "BONDADA", "500001"]
    assert len(dedupe([dict(r, isin=None) for r in rows])) == 5      # without ISINs only the old name rule applies, and the names differ
    t = Table([dict(r, isin=None) for r in rows], {}, {}, isins={r["symbol"]: r["isin"] for r in rows})
    assert t.n == 3 and "MAHSCOOTER" not in t.pos and "543971" not in t.pos


def test_a_row_with_a_report_beats_a_light_listing_row_of_the_same_share():
    rows = [_row("OLDSYM", "Old Name Ltd", 500, "INE111A01011", scored=False), _row("NEWSYM", "New Name Ltd", 510, "INE111A01011", age_days=2)]
    assert [r["symbol"] for r in dedupe(rows)] == ["NEWSYM"]


def test_the_universe_list_names_each_twin_row_and_counts_each_company_once():
    rows = [_row("BAJAJNIV", "Bajaj Nivesh Ltd", 18200), _row("INDTONER", "Indian Toners & Developers Ltd.", 300)]
    light = [_row("MAHSCOOTER", "Maharashtra Scooters Ltd", 18000, scored=False), _row("523586", "Indian Toners and Developers Ltd", 300, scored=False)]
    isins = {"BAJAJNIV": "INE288A01013", "MAHSCOOTER": "INE288A01013", "INDTONER": "INE826B01026", "523586": "INE826B01026"}
    scored, as_of, out, listed = _universe_head(rows, light, isins)
    assert [r["symbol"] for r in out] == ["BAJAJNIV", "INDTONER", "MAHSCOOTER", "523586"]    # task #542: a page can still look a code up
    assert {r["symbol"]: r.get("twin_of") for r in out} == {"BAJAJNIV": None, "INDTONER": None, "MAHSCOOTER": "BAJAJNIV", "523586": "INDTONER"}
    assert listed == 2
    assert sum(r["market_cap"] for r in out if not r.get("twin_of")) == 18500                 # each company's value once
