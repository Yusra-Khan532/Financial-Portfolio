"""27 Dec 2026 (the coordinator, D16's survey of the houses without a November portfolio): two readers said "ok" while finding nothing newer.

- 360 ONE moved its monthly files from s3.ap-south-1.amazonaws.com/x-web-s3.360.one to x-docket.360.one in October 2026; the lister matched the old host
  only, so September stayed its newest month.
- The Wealth Company's November files carry uploadDate 2026-12-08; the lister took the month from uploadDate, so November's files were read as
  December's and skipped. The month is now the one in the file's name ('... - Nov 30, 2026').
- A house whose newest stored month is older than most houses' is marked "nothing newer found", never "ok" (portfolios.mark_behind).
Fixtures: small extracts of the two houses' public pages as read on 27 Dec 2026."""
from __future__ import annotations

import asyncio
from datetime import date
from pathlib import Path

import httpx

from finlit import portfolios
from finlit.disclosure_parsers import houses_c

FX = Path(__file__).parent / "fixtures" / "disclosure"
MONTHS = [date(2026, 9, 30), date(2026, 10, 31), date(2026, 11, 30)]


def _client(body: str) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=body if "page=" not in str(req.url) else "")))


def _run(lister, body):
    async def go():
        async with _client(body) as c:
            return await lister(c, MONTHS)
    return asyncio.run(go())


def test_360_one_files_on_the_new_host_are_found_with_their_month_from_the_name():
    refs = _run(houses_c.list_oneamc, (FX / "oneamc_downloads_2026_11.html").read_text())
    by = {r.month_end: r.url for r in refs}
    assert by[date(2026, 11, 30)] == "https://x-docket.360.one/IN_MF_MONTHLY_PORTFOLIO_Nov2026_Final_5f472efaad.xls"
    assert date(2026, 10, 31) in by and date(2026, 9, 30) in by


def test_the_old_360_one_host_is_still_read():
    old = 'fileUrl":"https://s3.ap-south-1.amazonaws.com/x-web-s3.360.one/IN_MF_MONTHLY_PORTFOLIO_Sep2026_Final.xlsx"'
    assert [r.month_end for r in _run(houses_c.list_oneamc, old)] == [date(2026, 9, 30)]


def test_the_wealth_company_month_comes_from_the_file_name_not_the_upload_date():
    refs = _run(houses_c.list_wealthco, (FX / "wealthco_monthly_2026_11.html").read_text())
    months = sorted({r.month_end for r in refs})
    assert date(2026, 11, 30) in months                                    # uploaded 8 Dec, named Nov 30: November
    assert date(2026, 12, 31) not in months
    nov = [r for r in refs if r.month_end == date(2026, 11, 30)]
    assert len(nov) == 3 and all(r.url.startswith("https://www.wealthcompanyamc.in/uploads/") for r in nov)


def test_a_house_behind_most_houses_is_nothing_newer_found_never_ok():
    amc = {"sbi": {"status": "ok"}, "dsp": {"status": "ok"}, "uti": {"status": "ok"}, "oneamc": {"status": "ok"}, "wealthco": {"status": "ok"},
           "jio": {"status": "error", "why": "page changed"}, "new": {"status": "ok"}}
    latest = {"sbi": date(2026, 11, 30), "dsp": date(2026, 11, 30), "uti": date(2026, 11, 30), "oneamc": date(2026, 9, 30),
              "wealthco": date(2026, 10, 31), "jio": date(2026, 10, 31), "new": None}
    assert sorted(portfolios.mark_behind(amc, latest)) == ["new", "oneamc", "wealthco"]
    assert amc["oneamc"] == {"status": "nothing newer found", "why": "newest month stored Sep 2026; most fund houses have Nov 2026"}
    assert amc["new"]["why"] == "no month stored; most fund houses have Nov 2026"
    assert amc["jio"]["status"] == "error" and amc["sbi"]["status"] == "ok"         # an error stays an error; a house up to date stays ok
    assert portfolios.mark_behind({"x": {"status": "ok"}}, {"x": None}) == []        # nothing stored anywhere: no month to compare with


# ---------------------------------------------------------------------------------------- Jio BlackRock: the site's new build (27 Dec 2026)
def test_jio_finds_its_action_in_the_new_script_names_and_lists_november():
    page, chunk = (FX / "jio_page_2026_12.html").read_text(), (FX / "jio_chunk_2026_12.js").read_text()
    answer = (FX / "jio_action_answer_2026_11.txt").read_text()
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, req.url.path, req.headers.get("Next-Action")))
        if req.method == "POST":
            body = req.content.decode()
            return httpx.Response(200, text=answer if '"November"' in body else '0:{"data":[]}')
        if req.url.path.endswith("1uy2r3ertkvi0.js"):
            return httpx.Response(200, text=chunk)
        if req.url.path.endswith(".js"):
            return httpx.Response(200, text="console.log(1)")
        return httpx.Response(200, text=page)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as c:
            return await houses_c.list_jio(c, [date(2026, 11, 30)])
    refs = asyncio.run(go())
    assert len(refs) == 17 and {r.month_end for r in refs} == {date(2026, 11, 30)}   # 18 listed; the house-wide "JioBlackRock Mutual Fund" file is skipped, as before
    assert "JioBlackRock Flexi Cap Fund" in {r.name_hint for r in refs}
    assert ("POST", "/statutory-disclosure/disclosures/monthly-portfolio-disclosure", "70e53aaee0db776f65ba92e3fa1576f3320d8c6a01") in seen


# ---------------------------------------------------------------------------------------- HDFC factsheet: one page at a time (27 Dec 2026)
def test_the_factsheet_is_read_one_page_at_a_time_and_gives_the_same_portfolios(monkeypatch):
    """A real 13 MB, 375-page factsheet peaked at 2,982 MB read whole and at 105 MB page by page (measured 27 Dec 2026). Each page is closed once read,
    and the stored HDFC September fixture still gives the same portfolios."""
    import gzip
    import json
    import sys
    import types
    from finlit.disclosure_parsers import houses_e
    from test_fund_files_281r7 import _Page

    with gzip.open(FX / "hdfc_flexicap_factsheet_2026_09.json.gz", "rt", encoding="utf-8") as fh:
        raw = json.load(fh)
    closed = []

    class P(_Page):
        def close(self):
            closed.append(id(self))

    class Pdf:
        def __init__(self):
            self.pages = [P(d) for d in raw]

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setitem(sys.modules, "pdfplumber", types.SimpleNamespace(open=lambda path: Pdf()))
    got = houses_e.factsheet_portfolios("x.pdf", date(2026, 9, 30), "HDFC Mutual Fund, monthly factsheet", "https://files.hdfcfund.com/x.pdf")
    want = houses_e.read_pages([_Page(d) for d in raw], date(2026, 9, 30), "HDFC Mutual Fund, monthly factsheet", "https://files.hdfcfund.com/x.pdf")
    assert len(closed) == len(raw) > 0                                              # every page closed once read
    assert [(p.scheme_name, len(p.holdings), round(sum(h.pct_nav for h in p.holdings), 2)) for p in got] == \
           [(p.scheme_name, len(p.holdings), round(sum(h.pct_nav for h in p.holdings), 2)) for p in want] and got
