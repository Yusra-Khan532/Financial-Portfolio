"""Task #887 (A14; the coordinator's approval of 21 Dec 2026): why only 43 annual reports were kept for the 500 largest companies, and the three
fixes: (A) a filing the stored feed keeps under its BSE scrip code is the company's own, mapped through companies.bse_code; (B) NSE's annual-report
listing: a structure-only probe every run, the full read only behind the `doc_history_nse_ar` switch, the first refusal stops it; (C) a notice
filed together with the annual report holds the report, while notice-only, dispatch and newspaper filings do not."""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

import pytest

from earnings_fakes import make_pdf
from finlit import dochistory as DH
from finlit.earnings import transcripts as TR
from test_doc_history_560 import FakeFetcher
from test_integration import ingested, store  # noqa: F401

LINK = "https://nsearchives.nseindia.com/annual/x.pdf"


# ------------------------------------------------------------------------------------------------ C. the titles
@pytest.mark.parametrize("cat,title", [
    ("Annual Report", "Annual Report for the financial year 2025-26"),
    ("Shareholders meeting", "Notice of AGM and Annual Report 2025-26"),
    ("AGM/EGM", "Please find the attached Notice along with Annual Report of the 32nd Annual General Meeting"),
    ("Others", "Notice of the 32nd Annual General Meeting together with the Annual Report for FY 2025-26"),
])
def test_a_filing_that_holds_the_annual_report_is_one(cat, title):
    assert DH.kind_of(cat, title, LINK) == "Annual report"


@pytest.mark.parametrize("cat,title", [
    ("Shareholders meeting", "Notice of AGM to be held on 30 September 2026"),
    ("Annual Report", "Notice of Annual General Meeting and book closure"),
    ("Company Update", "Newspaper clipping of dispatch of annual report along with Notice of 32nd AGM"),
    ("Annual Report", "Intimation of dispatch of Annual Report 2025-26"),
    ("Annual Report", "Web link of the Annual Report 2025-26"),
    ("Annual Report", "Annual Report: record date for the final dividend"),
])
def test_notice_only_dispatch_and_newspaper_filings_are_not(cat, title):
    assert DH.kind_of(cat, title, LINK) is None


# ------------------------------------------------------------------------------------------------ B. the listing's structure, no values
def test_the_probe_keeps_the_structure_only():
    payload = {"data": [{"companyName": "ZZ", "fromYr": "2025", "toYr": "2026", "fileName": "https://nsearchives.nseindia.com/a.pdf"}], "x": 1}
    st = DH.structure(payload)
    assert st == {"type": "dict", "topKeys": ["data", "x"], "rows": 1, "firstRowKeys": ["companyName", "fileName", "fromYr", "toYr"]}
    assert "nsearchives" not in str(st) and "ZZ" not in str(st)                      # no address, no value
    assert DH.structure([]) == {"type": "list", "topKeys": None, "rows": 0, "firstRowKeys": None}


# ------------------------------------------------------------------------------------------------ the database
SYMS = ["ZZAR1", "ZZAR2", "ZZAR3"]


async def _clean(st: Any) -> None:
    async with st.pool.acquire() as c:
        for t in ("doc_history", "document_pages", "feed_items"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[]) OR symbol = '599111'", SYMS)   # nosec B608 - constant tables
        await c.execute("UPDATE companies SET bse_code = NULL WHERE symbol = ANY($1::text[])", SYMS)
        await c.execute("DELETE FROM flows_meta WHERE key = ANY($1::text[])", [DH.META_LAST, DH.META_CURSOR, DH.META_REGISTRY_CURSOR, DH.META_NSE_AR])
        await c.execute("UPDATE feature_flags SET enabled = false WHERE name = $1", DH.NSE_AR_FLAG)


class ListingFetcher(FakeFetcher):
    """FakeFetcher with NSE's listing: a payload per symbol, or a refusal."""

    def __init__(self, files, listings, refuse_listing=None):
        super().__init__(files)
        self.listings, self.refuse_listing, self.listed = listings, refuse_listing, []

    async def nse_annual_reports(self, symbol):
        self.requests += 1
        self.listed.append(symbol)
        if self.refuse_listing and symbol in self.refuse_listing:
            raise TR.Blocked("www.nseindia.com refused the request (403)")
        return self.listings.get(symbol, {"data": []})


@pytest.mark.integration
async def test_a_feed_filing_kept_under_a_bse_code_is_found_for_its_nse_symbol(store):  # noqa: F811
    today = date.today()
    await _clean(store)
    try:
        async with store.pool.acquire() as c:
            await c.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", [(s,) for s in SYMS])
            await c.execute("UPDATE companies SET bse_code = '599111' WHERE symbol = 'ZZAR1'")
            await c.execute("INSERT INTO feed_items (kind, symbol, title, category, link, item_date, source) VALUES "
                            "('document', '599111', 'Annual Report for the Financial Year 2025-26.', 'Others', 'https://www.bseindia.com/zzar/ar.pdf', $1, 'bse')",
                            today - timedelta(days=30))
            rows = await DH.bse_rows(c, 0, 10**12, ["ZZAR1"], DH.HISTORY_DAYS)
            assert [(r["nse"], r["title"]) for r in rows] == [("ZZAR1", "Annual Report for the Financial Year 2025-26.")]
            assert await DH.bse_rows(c, 0, 10**12, ["ZZAR2"], DH.HISTORY_DAYS) == []               # another company: not mapped
        rep = await DH.index(store, ["ZZAR1"], today, __import__("time").monotonic() + 30)
        async with store.pool.acquire() as c:
            got = await c.fetch("SELECT symbol, kind, link FROM doc_history WHERE symbol = 'ZZAR1'")
        assert [(r["symbol"], r["kind"]) for r in got] == [("ZZAR1", "Annual report")] and rep["added"] >= 1
    finally:
        await _clean(store)


@pytest.mark.integration
async def test_the_listing_is_probed_every_run_and_read_only_with_the_switch_on_until_the_first_refusal(store, monkeypatch):  # noqa: F811
    today = date.today()
    await _clean(store)

    async def uni(conn, n):
        return list(SYMS)

    async def no_extras(conn, u):
        return []
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr(DH, "registry_extras", no_extras)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 50.0)
    y = TR.fiscal(today)[0] - 1
    lst = {s: {"data": [{"toYr": str(y - 1), "fileName": f"https://nsearchives.nseindia.com/annual_reports/{s}_old.pdf"},
                        {"toYr": str(y), "fileName": f"https://nsearchives.nseindia.com/annual_reports/{s}.pdf"},
                        {"toYr": str(y), "fileName": f"https://www.example.com/{s}.pdf"}]} for s in SYMS}
    files = {f"https://nsearchives.nseindia.com/annual_reports/{s}.pdf": make_pdf([["Annual report"], ["Installed capacity 12 MTPA"]]) for s in SYMS}
    try:
        f = ListingFetcher(files, lst)
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)                      # the switch off: the probe only
        ar = rep["nseAnnualReports"]
        assert f.listed == ["ZZAR1"] and ar["switch"] == "off" and ar["asked"] == 0
        assert ar["probe"]["symbol"] == "ZZAR1" and ar["probe"]["rows"] == 3 and ar["probe"]["firstRowKeys"] == ["fileName", "toYr"]
        async with store.pool.acquire() as c:
            assert await c.fetchval("SELECT count(*) FROM doc_history WHERE symbol = ANY($1::text[])", SYMS) == 0
            await c.execute("UPDATE feature_flags SET enabled = true WHERE name = $1", DH.NSE_AR_FLAG)
        f2 = ListingFetcher(files, lst, refuse_listing={"ZZAR3"})
        rep2 = await DH.run(store, fetcher=f2, max_minutes=5, gap_s=0)                     # on: largest first, the probe's answer reused
        ar2 = rep2["nseAnnualReports"]
        assert f2.listed == ["ZZAR1", "ZZAR2", "ZZAR3"] and ar2["asked"] == 2 and ar2["found"] == 2 and ar2["stopped"].startswith("www.nseindia.com refused")
        async with store.pool.acquire() as c:
            rows = await c.fetch("SELECT symbol, kind, link, fy, quarter, state FROM doc_history WHERE symbol = ANY($1::text[]) ORDER BY symbol", SYMS)
        assert [(r["symbol"], r["kind"], r["fy"], r["quarter"]) for r in rows] == [("ZZAR1", "Annual report", y, 0), ("ZZAR2", "Annual report", y, 0)]
        assert all(r["link"].startswith("https://nsearchives.nseindia.com/") and not r["link"].endswith("_old.pdf") for r in rows)   # newest, NSE only
        assert {r["state"] for r in rows} == {"kept"}                                       # read in the same run, within its budget
        f3 = ListingFetcher(files, lst)
        rep3 = await DH.run(store, fetcher=f3, max_minutes=5, gap_s=0)                     # asked within 30 days: not asked again
        assert f3.listed == ["ZZAR1", "ZZAR3"] and rep3["nseAnnualReports"]["asked"] == 1
        DH._status_cache.clear()
        st = await DH.status(store)
        assert st["nseAnnualReports"]["switch"] == "on" and st["nseAnnualReports"]["companiesAsked"] == 3 and "ZZAR" not in str(st["nseAnnualReports"]["probe"]).replace("ZZAR1", "")
    finally:
        DH._status_cache.clear()
        await _clean(store)
