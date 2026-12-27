"""27 Dec 2026: three fund houses changed their sites and the Console said "November 2026 not loaded" for them. Each page below has the shape of the
house's real page that day.

- 360 ONE moved its files from its S3 bucket to x-docket.360.one: the lister found no file.
- Jio BlackRock's new build names its scripts by hash alone: the id of the page's file list was not found.
- The Wealth Company's uploadDate became the day of the upload: November's files (uploaded 8 Dec) were filed under December and skipped.
"""

from __future__ import annotations

import json
from datetime import date

import httpx
import pytest

from finlit import portfolios  # noqa: F401  (loads the adapters in the order the job does)
from finlit.disclosure_parsers.houses_c import list_jio, list_oneamc, list_wealthco

pytestmark = pytest.mark.asyncio
MONTHS = [date(2026, 11, 30), date(2026, 10, 31), date(2026, 9, 30)]


def client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True)


async def test_360_one_files_on_the_new_host_and_the_old_one():
    page = ('{"fileName":"November","fileUrl":"https://x-docket.360.one/IN_MF_MONTHLY_PORTFOLIO_Nov2026_Final_5f472efaad.xls"},'
            '{"fileName":"October","fileUrl":"https://x-docket.360.one/IN_MF_MONTHLY_PORTFOLIO_Oct2026_Final_fd3f005584.xlsx"},'
            '{"fileName":"September","fileUrl":"https://s3.ap-south-1.amazonaws.com/x-web-s3.360.one/IN_MF_MONTHLY_PORTFOLIO_Sep2026_x.xls"},'
            '{"fileName":"October","fileUrl":"https://x-docket.360.one/360_ONE_AMC_Mutual_Fund_Dashboard_October_2026_1.xls"},'
            '{"fileName":"November","fileUrl":"https://x-docket.360.one/IN_MF_MONTHLY_PORTFOLIO_Nov2025_d8f562a8ea.xls"}')
    async with client(lambda r: httpx.Response(200, text=page)) as c:
        got = await list_oneamc(c, MONTHS)
    assert sorted((r.month_end, r.url.split("/")[2]) for r in got) == [
        (date(2026, 9, 30), "s3.ap-south-1.amazonaws.com"), (date(2026, 10, 31), "x-docket.360.one"), (date(2026, 11, 30), "x-docket.360.one")]


ACTION = 'let i=(0,a.createServerReference)("70e53aaee0db776f65ba92e3fa1576f3320d8c6a01",a.callServer,void 0,a.findSourceMapURL,"getDisclosureL3Data");'


@pytest.mark.parametrize("script", ["/_next/static/chunks/1uy2r3ertkvi0.js", "/_next/static/chunks/app/(main)/[l2Id]/page-0a1b2c.js"])
async def test_jio_finds_its_file_list_in_either_build_of_the_site(script):
    asked = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "POST":
            assert req.headers["next-action"] == "70e53aaee0db776f65ba92e3fa1576f3320d8c6a01"
            month = json.loads(req.content)[1]["month"]
            if month != "November":
                return httpx.Response(200, text='0:{"a":1}\n1:{"data":[]}')
            row = {"title": "JioBlackRock Flexi Cap Fund-Monthly-Portfolio-30-11-2026", "file": {"url": "https://x.azurefd.net/brcms/a.xlsx"}}
            return httpx.Response(200, text="0:{}\n1:" + json.dumps({"data": [row]}))
        if req.url.path.endswith(".js"):
            asked.append(req.url.path)
            return httpx.Response(200, text=ACTION if "/chunks/04" not in req.url.path else "other code")
        return httpx.Response(200, text=f'<script src="/_next/static/chunks/04a1rtz8ksegb.js"></script><script>self.x.push([1,"{script}\\"])</script>')

    async with client(handler) as c:
        got = await list_jio(c, MONTHS)
    assert [(r.month_end, r.name_hint) for r in got] == [(date(2026, 11, 30), "JioBlackRock Flexi Cap Fund")]
    if "page-" in script:
        assert len(asked) == 1                          # the page's own script is looked at first


def wealth_row(name: str, uploaded: str, url: str) -> str:
    return (f'{{\\"uploadDate\\":\\"{uploaded}\\",\\"createdAt\\":\\"{uploaded}T05:55:25.855Z\\",\\"id\\":3624,\\"name\\":\\"Monthly - {name}\\\\n\\",'
            f'\\"email_trigger\\":true,\\"attachment\\":{{\\"id\\":1,\\"url\\":\\"/uploads/{url}\\"}}}},')


async def test_wealth_company_month_comes_from_the_name_never_the_upload_day():
    page = "".join([wealth_row("The Wealth Company Arbitrage Fund - Nov 30, 2026", "2026-12-08", "nov.xlsx"),
                    wealth_row("The Wealth Company Large \\\\u0026 Mid Cap Fund - Oct 31, 2026", "2026-11-09", "oct.xlsx"),
                    wealth_row("The Wealth Company Liquid Fund - Sep 30, 2026", "2026-09-30", "sep.xlsx"),
                    wealth_row("The Wealth Company Liquid Fund - Aug 31, 2026", "2026-09-08", "aug.xlsx")])
    async with client(lambda r: httpx.Response(200, text=page)) as c:
        got = await list_wealthco(c, MONTHS)
    assert [(r.month_end, r.name_hint, r.url.rsplit("/", 1)[-1]) for r in got] == [
        (date(2026, 11, 30), "The Wealth Company Arbitrage Fund", "nov.xlsx"),
        (date(2026, 10, 31), "The Wealth Company Large & Mid Cap Fund", "oct.xlsx"),
        (date(2026, 9, 30), "The Wealth Company Liquid Fund", "sep.xlsx")]
