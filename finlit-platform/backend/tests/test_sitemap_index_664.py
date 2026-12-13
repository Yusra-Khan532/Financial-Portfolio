"""Task #664 (search pipeline S4, part 3): /sitemap.xml is an index of one sitemap per page type (pages, stocks, funds, glossary), so Search Console
and Bing report indexing per type. The IndexNow job and the audit read through it. The companies and dates here are made up."""
import re
from datetime import date

import httpx
import pytest

from finlit import indexnow, seo
from test_seo import BASE

ROWS = seo.sitemap_rows(BASE, [("EXONE", date(2026, 11, 20)), ("EXTWO", None)], date(2026, 12, 13), ("e",),
                        funds=((119551, date(2026, 11, 6)), (119552, None)), ipos=((1913, date(2026, 12, 24)),), written={"glossary/book-value": date(2026, 11, 5)})


def _locs(xml):
    return re.findall(r"<loc>([^<]+)</loc>", xml)


def test_each_part_holds_its_own_kind_and_together_they_are_the_whole_sitemap():
    files = seo.sitemap_set(BASE, ROWS)
    assert set(files) == {"index", "pages", "stocks", "funds", "glossary"}
    assert all("/stocks/" in u for u in _locs(files["stocks"])) and all("/funds/" in u for u in _locs(files["funds"]))
    assert all("/glossary/" in u for u in _locs(files["glossary"]))
    assert not [u for u in _locs(files["pages"]) if re.search(r"/(stocks|funds|glossary)/", u)]
    assert f"{BASE}/glossary</loc>" in files["pages"] and f"{BASE}/ipo/1913</loc>" in files["pages"]   # the hubs stay with the pages
    together = sorted(u for k in seo.SITEMAP_PARTS for u in _locs(files[k]))
    assert together == sorted(_locs(seo.sitemap_xml(BASE, [("EXONE", date(2026, 11, 20)), ("EXTWO", None)], date(2026, 12, 13), ("e",),
                                                    funds=((119551, date(2026, 11, 6)), (119552, None)), ipos=((1913, date(2026, 12, 24)),),
                                                    written={"glossary/book-value": date(2026, 11, 5)})))
    assert len(together) == len(set(together))


def test_the_index_lists_each_part_with_its_latest_day():
    idx = seo.sitemap_set(BASE, ROWS)["index"]
    assert idx.startswith('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">')
    assert _locs(idx) == [f"{BASE}/sitemaps/{k}.xml" for k in ("pages", "stocks", "funds", "glossary")]
    assert f"<loc>{BASE}/sitemaps/stocks.xml</loc><lastmod>2026-11-20</lastmod>" in idx
    assert f"<loc>{BASE}/sitemaps/funds.xml</loc><lastmod>2026-11-06</lastmod>" in idx
    assert f"<loc>{BASE}/sitemaps/glossary.xml</loc><lastmod>2026-11-05</lastmod>" in idx
    only_pages = seo.sitemap_set(BASE, [r for r in ROWS if r[0] == "pages"])
    assert set(only_pages) == {"index", "pages"} and _locs(only_pages["index"]) == [f"{BASE}/sitemaps/pages.xml"]   # an empty part is not listed


SITE = "https://example-site.test"


def _site(parts, status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        u = str(request.url)
        if u == f"{SITE}/sitemap.xml":
            locs = "".join(f"<sitemap><loc>{SITE}/sitemaps/{k}.xml</loc></sitemap>" for k in parts) + "<sitemap><loc>https://elsewhere.test/sitemaps/x.xml</loc></sitemap>"
            return httpx.Response(200, text=f'<?xml version="1.0"?><sitemapindex>{locs}</sitemapindex>')
        for k, paths in parts.items():
            if u == f"{SITE}/sitemaps/{k}.xml":
                if status != 200:
                    return httpx.Response(status)
                return httpx.Response(200, text="<urlset>" + "".join(f"<url><loc>{SITE}{p}</loc></url>" for p in paths) + "</urlset>")
        raise AssertionError(f"not asked for: {u}")                              # never another host
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_indexnow_reads_every_part_and_never_sends_the_parts_themselves():
    async with _site({"pages": ["/", "/glossary"], "stocks": ["/stocks/EXONE", "/"]}) as c:
        got = await indexnow.listed_paths(c, SITE)
    assert got == ["/", "/glossary", "/stocks/EXONE"]                            # each once; no /sitemaps/... address


async def test_a_part_that_does_not_answer_stops_indexnow_so_nothing_is_sent_from_half_a_list():
    async with _site({"pages": ["/"], "stocks": ["/stocks/EXONE"]}, status=503) as c:
        with pytest.raises(RuntimeError, match="503"):
            await indexnow.listed_paths(c, SITE)


async def test_a_flat_sitemap_still_reads_as_before():
    flat = httpx.AsyncClient(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=f"<urlset><url><loc>{SITE}/a</loc></url></urlset>")))
    async with flat as c:
        assert await indexnow.listed_paths(c, SITE) == ["/a"]
