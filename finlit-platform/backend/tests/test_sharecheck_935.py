"""Task #935, part A (26 Dec 2026): every company's market value against the newest share count held (finlit/sharecheck.py). It reports, never changes.

The shapes are those read on the live site on 26 Dec 2026, with made-up symbols (ZZ...) and round figures: a wrong count (Evonile's shape), a
preferential issue whose announced number adds up (Yatharth's), a bonus (Utssav's), an old quarter beside a newer year (Aayush Art's)."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import datachecks as DC
from finlit import sharecheck as SC
from test_integration import store  # noqa: F401  (fixture)

TODAY = date(2026, 12, 26)
SEP, MAR = date(2026, 9, 30), date(2026, 3, 31)
LINK, NOTE = "https://example.com/results.pdf", "https://example.com/allotment.pdf"


def held(cr, day=SEP, source="accounts", link=None):
    return {"cr": cr, "day": day, "source": source, "link": link}


# ------------------------------------------------------------------ pure

def test_the_newest_count_is_used_and_a_filing_wins_on_the_same_day():
    f = {"shares": "24700000", "period_end": SEP, "source_link": LINK}
    assert SC.held_count(f, (4.3, SEP), (2.4, MAR)) == held(2.47, SEP, "filing", LINK)
    assert SC.held_count({**f, "period_end": MAR}, (2.5, SEP), None) == held(2.5)
    assert SC.held_count(None, (1.24, date(2024, 3, 31)), (1.53, MAR)) == held(1.53, MAR)      # an old quarter never beats a newer year
    assert SC.held_count(None, None, None) is None and SC.held_count({"shares": "0", "period_end": SEP}, None, None) is None
    assert SC.newest_of([1.0, 2.0, None], ["2025-03-31", "2026-03-31", "2026-06-30"]) == (2.0, MAR)
    assert SC.newest_of("[2.5]", '["2026-09-30"]') == (2.5, SEP) and SC.newest_of(None, None) is None


def test_only_more_than_ten_percent_is_a_difference():
    assert SC.judge("ZZA", 100.0, 1090.0, held(10.0)) is None and SC.judge("ZZA", 100.0, 910.0, held(10.0)) is None
    assert round(SC.judge("ZZA", 100.0, 1750.0, held(10.0))["gap"], 4) == 0.75
    assert SC.judge("ZZA", 100.0, 800.0, held(10.0))["gap"] < 0
    for price, cap, h in ((0, 10.0, held(1.0)), (None, 10.0, held(1.0)), (1.0, None, held(1.0)), (1.0, 10.0, None)):
        assert SC.judge("ZZA", price, cap, h) is None


def test_the_number_of_shares_is_read_only_from_an_allotments_own_words():
    assert SC.allotted("informed the Exchange regarding allotment of 27341993 securities pursuant to Qualified Institution Placement") == [27341993]
    assert SC.allotted("Allotment of 1,30,26,516 Equity Shares and 1,89,47,664 Warrants on a Preferential basis") == [13026516]     # warrants are not shares yet
    assert SC.allotted("allotment of 24998000 equity shares pursuant to Bonus") == [24998000]
    for text in ("Issue of 27341993 equity shares proposed", "Allotment of equity shares worth Rs 27341993", "Allotment on 20261211", "", None):
        assert SC.allotted(text) == []


def test_an_announcement_explains_only_when_it_is_later_and_adds_up():
    a = {"date": "2026-12-11", "description": "Allotment of 1,30,26,516 Equity Shares on a Preferential basis", "link": NOTE}
    got = SC.explain(held(9.64), 10.94, [a, a])                      # filed twice: counted once
    assert got["addsUp"] and got["link"] == NOTE and "13,026,516 shares" in got["text"]
    assert SC.explain(held(9.64, date(2026, 12, 31)), 10.94, [a]) == {}         # before the count's own day: already in it
    assert not SC.explain(held(9.64), 14.0, [a])["addsUp"]                      # the number does not fit
    two = [{"date": "2026-10-23", "description": "allotment of 10000000 securities pursuant to Preferential Issue"},
           {"date": "2026-11-23", "description": "allotment of 5000000 securities pursuant to ESOP"}]
    assert "2 allotments" in SC.explain(held(10.0), 11.5, two)["text"]
    got = SC.explain(held(2.47), 4.32, [{"date": "2026-12-08", "description": "Basis of Allotment for Rights Issue", "link": NOTE}])
    assert got == {"addsUp": False, "text": "rights issue announced on 2026-12-08 may explain it; the number of shares is not confirmed", "link": NOTE}
    assert SC.explain(held(2.47), 4.32, [{"date": "2026-12-08", "description": "Investors call"}, "odd", None]) == {}


def test_a_finding_names_the_other_figures_and_stays_the_same_until_it_changes():
    d = SC.judge("ZZH", 1473.8, 6371.53, held(2.47, SEP, "filing", LINK))
    latest = {"pb": {"value": 4.76, "rule": "finedge"}, "ev_ebitda": {"value": 48.0, "rule": "fallback"}, "pe": {"value": None}}
    f = SC.row(d, {}, latest, TODAY)
    assert f["level"] == "amber" and f["diffPercent"] == 75.03 and f["links"] == [{"label": "results filing", "url": LINK}]
    for words in ("₹6,372 Cr at ₹1,473.80 needs 4.323 crore shares", "its results filing to 2026-09-30 says 2.470 crore (+75.0%)", "No announcement held explains it",
                  "size class, enterprise value, EV/EBITDA. The provider's own, perhaps on the same count: P/B", "Since 2026-12-26"):
        assert words in f["message"], words
    later = date(2026, 12, 30)
    moved = SC.judge("ZZH", 1500.0, 6371.53 * 1500 / 1473.8, d["held"])                     # only the price moved: the same finding
    assert SC.row(moved, {}, latest, later, f)["since"] == "2026-12-26"
    assert SC.row(SC.judge("ZZH", 1473.8, 5155.0, d["held"]), {}, latest, later, f)["since"] == "2026-12-30"
    assert SC.row(d, {}, latest, later, {**f, "heldAt": "2026-06-30"})["since"] == "2026-12-30"
    assert SC.row(d, {"addsUp": True, "text": "x", "link": "javascript:alert(1)"}, latest, TODAY)["links"] == [{"label": "results filing", "url": LINK}]


# ------------------------------------------------------------------ on the test database

async def _wipe(conn):
    await conn.execute("DELETE FROM mf_meta WHERE key = $1", DC.META_LAST)
    await conn.execute("DELETE FROM filing_statement_rows WHERE symbol LIKE 'ZZ%'")
    for t in ("snapshots", "listing_quotes", "companies"):
        await conn.execute(f"DELETE FROM {t} WHERE symbol LIKE 'ZZ%'")  # nosec B608 - fixed table names


async def _put(conn, sym, price, cap, quarter=None, year=None, filing=None, announcements=()):
    await conn.execute("INSERT INTO companies(symbol, name) VALUES ($1, $1)", sym)
    await conn.execute("INSERT INTO listing_quotes(symbol, price, market_cap) VALUES ($1, $2, $3)", sym, price, cap)
    fin = {"quarterly": {"pl": {"periodEnds": [SEP.isoformat()], "rows": {"diluted_shares_cr": [quarter]}}},
           "yearly": {"pl": {"periodEnds": [MAR.isoformat()], "rows": {"diluted_shares_cr": [year]}}}}
    for sec, body in (("financials", fin), ("events", {"announcements": list(announcements)}), ("ratios", {"latest": {"ps": {"value": 3.0, "rule": "fallback"}}})):
        await conn.execute("INSERT INTO snapshots(symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', $2, $3, 'x', $4)",
                           sym, sec, json.dumps(body), datetime(2026, 12, 25, tzinfo=timezone.utc))
    if filing:
        await conn.execute("INSERT INTO filing_statement_rows(symbol, basis, statement, period_end, row, role, source_link, reader) "
                           "VALUES ($1, 'standalone', 'pl_quarterly', $2, $3::jsonb, 'current', $4, 'test')", sym, SEP, json.dumps({"shares": filing}), LINK)


@pytest.mark.integration
async def test_every_company_is_compared_and_nothing_stored_changes(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(SC, "LIST_SQL", SC.LIST_SQL.replace("WHERE price > 0", "WHERE symbol LIKE 'ZZ%' AND price > 0"))
    async with store.pool.acquire() as conn:
        await _wipe(conn)
        try:
            await _put(conn, "ZZGOOD", 100.0, 9000.0, 90.0, 90.0)
            await _put(conn, "ZZHID", 100.0, 8000.0, 80.0, 80.0, filing=500000000)                 # the provider agrees with itself; the filing does not
            await _put(conn, "ZZPREF", 100.0, 1094.0, 9.64, 9.64, announcements=[{"date": "2026-12-11", "description": "Allotment of 1,30,26,516 Equity Shares", "link": NOTE}])
            await _put(conn, "ZZNONE", 100.0, 500.0)
            await _put(conn, "ZZSMALL", 10.0, 40.0, 2.0, 2.0)
            before = [tuple(r) for r in await conn.fetch("SELECT symbol, price, market_cap, updated_at FROM listing_quotes WHERE symbol LIKE 'ZZ%' ORDER BY 1")]
            monkeypatch.setattr(SC, "BATCH", 2)
            res = await SC.run(conn, TODAY, pause_s=0)
            assert [(f["symbol"], f["level"], f["source"]) for f in res["findings"]] == [("ZZHID", "amber", "filing"), ("ZZSMALL", "amber", "accounts"), ("ZZPREF", "green", "accounts")]
            assert (res["checked"], res["bad"], res["level"]) == (4, 2, "amber") and res["notChecked"][0].startswith("1 companies: no share count held")
            assert "(1 with a filing's own count), 2 more than 10% apart, 1 more explained" in res["message"]
            assert before == [tuple(r) for r in await conn.fetch("SELECT symbol, price, market_cap, updated_at FROM listing_quotes WHERE symbol LIKE 'ZZ%' ORDER BY 1")]

            # the next night: the same rows with their first day, even for a finding that was not shown
            stored = json.loads(json.dumps({**res, "findings": res["findings"][:1]}))
            again = await SC.run(conn, TODAY + timedelta(days=1), stored, pause_s=0)
            assert {f["symbol"]: f["since"] for f in again["findings"]} == {"ZZHID": "2026-12-26", "ZZSMALL": "2026-12-26", "ZZPREF": "2026-12-26"}

            # no time left: nothing is called fine, and what was known stands
            none = await SC.run(conn, TODAY + timedelta(days=2), json.loads(json.dumps(again)), budget_s=-1, pause_s=0)
            assert none["checked"] == 0 and none["level"] == "amber" and "5 companies: not reached" in none["notChecked"][0]
            assert [f["symbol"] for f in none["findings"]] == [f["symbol"] for f in again["findings"]] and none["known"] == again["known"]

            # a run that ends at its limit every night: the next one starts where it stopped, so every company gets its turn
            seen, prev, clock = [], None, iter(range(1000))
            judged = SC.judge
            monkeypatch.setattr(SC, "judge", lambda sym, *a: (seen.append(sym), judged(sym, *a))[1])
            monkeypatch.setattr(SC, "_clock", lambda: next(clock))
            for night in range(3):                                        # one batch of two companies fits in each run
                prev = json.loads(json.dumps(await SC.run(conn, TODAY + timedelta(days=night), prev, budget_s=1, pause_s=0)))
                assert prev["resumeAt"] is not None
            assert seen == ["ZZGOOD", "ZZHID", "ZZPREF", "ZZSMALL", "ZZGOOD"]      # ZZNONE holds no count: reached, nothing to judge
            assert {f["symbol"] for f in prev["findings"]} == {"ZZHID", "ZZPREF", "ZZSMALL"}
        finally:
            monkeypatch.undo()
            await _wipe(conn)


@pytest.mark.integration
async def test_a_failure_is_its_own_line_and_never_red(store, monkeypatch):  # noqa: F811
    async def broken(*a, **k):
        raise RuntimeError("no")
    monkeypatch.setattr(SC, "run", broken)
    c = await DC._share_counts(store, TODAY, 1.0)
    assert c["key"] == "shares" and c["level"] == "amber" and "could not run tonight (RuntimeError)" in c["message"] and c["findings"] == [] and c["notChecked"] == []
