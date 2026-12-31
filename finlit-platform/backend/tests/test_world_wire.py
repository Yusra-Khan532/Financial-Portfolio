"""Global Desk Part 3 (docs/WORLD.md, task #578): the official wire and the news core tables.

The proof the spec asks for: parser fixtures (RSS and Atom variants, the Federal Register's JSON, SEC 8-Ks, NSE's own date format, PIB's undated
feed with its release pages, OFAC's and the PBoC's pages, the RBI's burst), the de-duplication test, the health test, and the job end to end
against a fake network, with items from at least ten sources; plus robots.txt (D34), the summaries through the AI router (D36), the public route
behind the world_desk switch, retention, the job's declaration and its freshness dataset. No test reaches the network or the clock."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlparse

from finlit import jsonx
import pytest

from finlit import wording
from finlit.jobs import freshness
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import api as wapi
from finlit.world import register, resolver, wire, wire_view
from finlit.world.adapters import BadAnswer, adapter_for, robots
from finlit.world.adapters import official as O
from finlit.world.adapters.base import Item
from finlit.world.adapters.http import UA
from finlit.world.adapters.feeds import date_only, parse, when
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_adapters import FakeRedis, mock_http

WORLD = Path(__file__).parent / "fixtures" / "world"
SEED = {s["id"]: {**s, "grp": s["group"], "enabled": True} for s in register.seed()}
NOW = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)            # Monday 7 Dec 2026, 11:30 IST: every fixture was recorded the hours before


def fx(name):
    return (WORLD / name).read_text(encoding="utf-8")


def read(sid, name):
    return adapter_for(SEED[sid]).normalise(fx(name), SEED[sid])


# ------------------------------------------------------------------------------------------------ which sources the wire reads
def test_every_official_source_of_the_brief_is_in_use_with_an_adapter():
    wired = {sid: s for sid, s in SEED.items() if register.is_wire(s)}
    active = {sid for sid, s in wired.items() if s["status"] == "active"}
    # the RBI, SEBI, NSE/BSE, the Fed, US trade and sanctions, the SEC, EIA, the ECB/EU, the BoE/UK, the BoJ, the WTO (and PR Newswire);
    # PIB is retired since 21 Dec 2026 because it refuses FinLit's reader (HTTP 403), and a refusal is not asked again
    assert SEED["pib-rss"]["status"] == "retired" and "403" in SEED["pib-rss"]["note"]
    assert active == {"rbi-press", "sebi-rss", "nse-announcements", "nse-circulars", "bse-notices", "fed-press", "fedreg-public-inspection",
                      "fedreg-documents", "ustr-press", "ofac-recent", "sec-8k", "eia-today-in-energy", "ecb-press", "eu-presscorner", "boe-news",
                      "govuk-news", "boj-whatsnew", "wto-news", "prnewswire"}
    assert all(adapter_for(wired[s]) is not None for s in active)
    # waiting, each with its reason in the register: the PBoC (robots.txt, D34), the IMF (no route answers), the search feed (Part 13), two wires
    assert {sid for sid, s in wired.items() if s["status"] == "planned"} == {"pboc-news", "imf-news", "sec-edgar-fts", "globenewswire", "businesswire"}
    assert "robots.txt" in SEED["pboc-news"]["limits"] and "relay" in SEED["imf-news"]["limits"]
    assert register.validate(register.seed()) == []
    assert not register.is_wire(SEED["fed-h15"]) and not register.is_wire(SEED["gdelt-gkg-en"])


def test_the_wire_groups_leave_the_resolver():
    """D33: a wire group lists publishers side by side, so the wire job reads each; the resolver no longer serves those groups."""
    assert all(register.is_wire(s) for s in SEED.values() if s["group"].startswith("wire-") and "wire" in s["uses"])


# ------------------------------------------------------------------------------------------------ parsers: dates and precision
def test_dates_nse_writes_its_own_way_and_date_only_items():
    assert when("07-Dec-2026 07:07:36", "IN") == datetime(2026, 12, 7, 1, 37, 36, tzinfo=timezone.utc)
    assert date_only("04 Dec, 2026 +0530", "IN") and date_only("Fri, 4 Dec 2026 00:00:00 +0530", "IN") and date_only("Mon, 30 Nov 2026 00:00:00 GMT")
    assert not date_only("Fri, 04 Dec 2026 19:20:00", "IN") and not date_only("2026-12-06T23:01:45Z")
    sebi = parse(fx("sebi_rss.xml"), "IN")
    assert sebi and all(r["day"] for r in sebi)                      # SEBI gives dates only: the page never prints a made-up time
    assert not any(r["day"] for r in parse(fx("rbi_press.xml"), "IN"))


@pytest.mark.parametrize("sid,name,count", [("fed-press", "fed_press.xml", 20), ("ustr-press", "ustr_press.xml", 10),
                                            ("eia-today-in-energy", "eia_today_in_energy.xml", 15), ("ecb-press", "ecb_press.xml", 15),
                                            ("eu-presscorner", "eu_presscorner.xml", 10), ("boe-news", "boe_news.xml", 50),
                                            ("govuk-news", "govuk_treasury_trade.atom", 20), ("boj-whatsnew", "boj_whatsnew.xml", 44),
                                            ("wto-news", "wto_news.xml", 10), ("rbi-press", "rbi_press.xml", 10), ("sebi-rss", "sebi_rss.xml", 30),
                                            ("prnewswire", "prnewswire.rss", 20), ("nse-circulars", "nse_circulars.xml", 24)])
def test_every_recorded_feed_reads_with_its_source(sid, name, count):
    items = read(sid, name)
    assert len(items) == count
    assert all(i.source_id == sid and i.title and i.url.startswith("http") and i.attribution == SEED[sid]["attribution"] for i in items)
    assert all(i.as_of.utcoffset() == timedelta(0) for i in items)


def test_federal_register_trade_agencies_only_one_key_for_both_lists():
    pi = read("fedreg-public-inspection", "fedreg_public_inspection.json")
    assert len(pi) == 6 and all(i.key.startswith("fr:") for i in pi)          # 4 of the 10 recorded documents are other agencies' and are left out
    assert all(i.title.split(":")[0] in O.TRADE_AGENCIES.values() for i in pi)
    top = next(i for i in pi if i.key == "fr:2026-24712")
    assert top.title.startswith("US Commerce (BIS): Clarifications to the Harmonized Tariff Schedule")
    assert top.as_of == datetime(2026, 12, 2, 22, 10, tzinfo=timezone.utc) and top.extra["early"] and "day" not in top.extra   # filed 17:10 ET
    docs = read("fedreg-documents", "fedreg_documents.json")
    assert len(docs) == 12 and all(i.extra.get("day") for i in docs)          # published documents carry a date only
    assert docs[0].as_of == datetime(2026, 12, 7, 5, 0, tzinfo=timezone.utc)   # 7 Dec 2026 in New York
    with pytest.raises(BadAnswer):
        O.FedRegisterAdapter().normalise("<html>maintenance</html>", SEED["fedreg-documents"])


@pytest.mark.asyncio
async def test_federal_register_documents_are_asked_for_the_trade_agencies():
    seen = []
    async with mock_http({"www.federalregister.gov": (200, fx("fedreg_documents.json"))}, seen) as http:
        items = await O.FedRegisterAdapter().collect(http, SEED["fedreg-documents"])
    assert items and "conditions%5Bagencies%5D%5B%5D=foreign-assets-control-office" in str(seen[0].url)
    assert urlparse(str(seen[0].url)).hostname == "www.federalregister.gov"


def test_sec_8ks_routine_filings_left_out_and_the_headline_says_what_was_filed():
    items = read("sec-8k", "sec_8k.atom")
    raw = fx("sec_8k.atom")
    assert 0 < len(items) < raw.count("<entry>")                               # the routine ones (only 3.02, 5.07, 9.01 ...) are not kept
    assert all(" files 8-K" in i.title and not set(i.extra["items"]) & O.ROUTINE_ITEMS for i in items)
    assert any(i.title.endswith("Regulation FD disclosure") for i in items)
    assert all(urlparse(i.url).hostname == "www.sec.gov" for i in items)


@pytest.mark.asyncio
async def test_sec_is_asked_with_a_contact_mailbox(monkeypatch):
    monkeypatch.setenv("SEC_CONTACT_EMAIL", "desk@example.com")
    seen = []
    async with mock_http({"www.sec.gov": (200, fx("sec_8k.atom"))}, seen) as http:
        await O.SecFilingsAdapter().collect(http, SEED["sec-8k"])
    assert seen[0].headers["user-agent"] == f"{UA} desk@example.com"


def test_nse_announcements_carry_the_subject():
    items = read("nse-announcements", "nse_announcements.xml")
    assert [i.title for i in items] == ["Angel One Limited: Monthly Business Updates", "IDFC First Bank Limited: General Updates"]
    assert items[0].as_of == datetime(2026, 12, 7, 1, 37, 36, tzinfo=timezone.utc) and not items[0].extra


def test_bse_notices_read_rss_shaped_xml():
    text = ("<rss version=\"2.0\"><channel><item><title>Trading in units of a new fund</title><link>https://www.bseindia.com/markets/MarketInfo/"
            "DispNewNoticesCirculars.aspx?page=20261204-1</link><pubDate>Fri, 04 Dec 2026 17:31:00 GMT</pubDate></item></channel></rss>")
    (i,) = O.BseNoticesAdapter().normalise(text, SEED["bse-notices"])
    assert i.title == "Trading in units of a new fund" and i.as_of == datetime(2026, 12, 4, 17, 31, tzinfo=timezone.utc)
    assert SEED["bse-notices"]["relay"] is True


def test_ofac_recent_actions_page():
    items = read("ofac-recent", "ofac_recent_actions.html")
    assert len(items) == 10 and items[0].title == "Iran-related Designation" and items[0].url == "https://ofac.treasury.gov/recent-actions/20261202"
    assert items[0].as_of == datetime(2026, 12, 2, 5, 0, tzinfo=timezone.utc) and items[0].extra == {"day": True}


def test_pboc_list_and_time_from_the_address():
    assert O.pboc_year_page(fx("pboc_index.html")) == "/en/3688110/3688172/2026/index.html"
    items = O.PbocAdapter().normalise(fx("pboc_2026.html"), SEED["pboc-news"])
    assert len(items) == 10 and items[0].as_of == datetime(2026, 12, 3, 9, 10, 59, tzinfo=timezone.utc)      # 17:10:59 Beijing
    assert items[0].url.startswith("https://www.pbc.gov.cn/en/3688110/3688172/2026/2026120317105922742/")


# ------------------------------------------------------------------------------------------------ robots.txt (D34)
@pytest.mark.asyncio
async def test_robots_txt_is_asked_once_and_honoured_for_pages():
    seen = []
    redis = FakeRedis()
    answers = {"www.pbc.gov.cn": lambda r: (200, "User-agent: Baiduspider\nAllow: /\nUser-agent: *\nDisallow: /") if r.url.path == "/robots.txt"
               else (200, fx("pboc_index.html"))}
    async with mock_http(answers, seen, redis=redis) as http:
        with pytest.raises(BadAnswer, match="robots.txt on www.pbc.gov.cn asks automated readers to stay off"):
            await O.PbocAdapter().collect(http, SEED["pboc-news"])
        with pytest.raises(BadAnswer):
            await O.PbocAdapter().collect(http, SEED["pboc-news"])
    assert [r.url.path for r in seen] == ["/robots.txt"]                       # kept a day: never the page, robots.txt once
    assert robots.allows("User-agent: *\nDisallow: /rss", "https://www.eia.gov/rss/todayinenergy.xml") is False
    assert robots.allows("", "https://x.example/a") and robots.allows("User-agent: *\nAllow: /", "https://x.example/a")


@pytest.mark.asyncio
async def test_robots_missing_reads_and_robots_down_does_not():
    async with mock_http({"ofac.treasury.gov": lambda r: (404, "") if r.url.path == "/robots.txt" else (200, fx("ofac_recent_actions.html"))},
                         redis=FakeRedis()) as http:
        assert len(await O.OfacActionsAdapter().collect(http, SEED["ofac-recent"])) == 10
    async with mock_http({"ofac.treasury.gov": lambda r: (503, "") if r.url.path == "/robots.txt" else (200, fx("ofac_recent_actions.html"))},
                         redis=FakeRedis()) as http:
        with pytest.raises(BadAnswer, match="could not be read"):
            await O.OfacActionsAdapter().collect(http, SEED["ofac-recent"])


# ------------------------------------------------------------------------------------------------ PIB: no dates in the feed
@pytest.mark.asyncio
async def test_pib_reads_each_new_release_once_for_its_time(monkeypatch):
    monkeypatch.setattr(O, "PIB_PAGES_PER_RUN", 3)
    pages = []

    def pib(req):
        if req.url.path == "/robots.txt":
            return (404, "")
        if req.url.params.get("PRID"):
            pages.append(req.url.params["PRID"])
            return (200, fx("pib_release.html"))
        return (200, fx("pib_rss.xml"))
    redis = FakeRedis()
    async with mock_http({"www.pib.gov.in": pib, "pib.gov.in": pib}, redis=redis) as http:
        first = await O.PibAdapter().collect(http, SEED["pib-rss"])
    assert len(first) == 3 and len(pages) == 3                                 # three dated this run; the rest wait (never a guessed time)
    assert first[0].key == "pib:2346368" or first[0].key.startswith("pib:") and first[0].as_of == datetime(2026, 12, 6, 14, 22, tzinfo=timezone.utc)
    assert all(urlparse(i.url).hostname == "pib.gov.in" for i in first)
    async with mock_http({"www.pib.gov.in": pib, "pib.gov.in": pib}, redis=redis) as http:
        second = await O.PibAdapter().collect(http, SEED["pib-rss"])
    assert len(second) == 6 and len(pages) == 6 and len(set(pages)) == 6       # the first three are not asked again (kept 30 days)
    assert O.pib_posted("no time here") is None
    assert O.pib_posted("Posted On: 06 DEC 2026 12:05AM by PIB Delhi") == datetime(2026, 12, 5, 18, 35, tzinfo=timezone.utc)


# ------------------------------------------------------------------------------------------------ keys, de-duplication and SimHash
def test_canonical_addresses_and_keys():
    a = wire.canonical("HTTPS://RBI.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=61234&utm_source=x#top")
    assert a == "https://rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx?prid=61234"
    assert wire.item_key(Item("x", "story", "fr:2026-24712", "t", NOW, "release", "c")) == "fr:2026-24712"
    assert len(wire.digest("fr:2026-24712")) == 64


def test_simhash_near_titles_are_close():
    a = wire.simhash("RBI keeps the repo rate at 5.25% and its stance neutral")
    b = wire.simhash("RBI keeps repo rate at 5.25%, stance neutral")
    c = wire.simhash("Bank of Japan releases monetary base for November")
    assert -(1 << 63) <= a < (1 << 63)
    assert wire.hamming(a, b) < wire.hamming(a, c) and wire.hamming(a, a) == 0


async def _reset(store):
    await register.sync(store.pool)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM news_items")
        await conn.execute("DELETE FROM news_stories")
        await conn.execute("UPDATE world_sources SET enabled = true, last_success_at = NULL, last_error_at = NULL, last_error = NULL, newest_item_at = NULL, "
                           "fail_count = 0, retry_at = NULL, last_attempt_at = NULL, items_last = NULL")
        await conn.execute("DELETE FROM world_groups")
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'world_desk'")
    await store.redis.delete(wire.PRUNE_KEY, wire.GEN_KEY)
    wapi._flag["at"] = 0.0


async def _count(store, sql="SELECT count(*) FROM news_items", *args):
    async with store.pool.acquire() as conn:
        return await conn.fetchval(sql, *args)


@pytest.mark.asyncio
async def test_an_rbi_burst_read_twice_gives_each_release_once(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    items = read("rbi-press", "rbi_press.xml")                                # ten releases in 2.3 hours (6 Dec 2026)
    row = {**SEED["rbi-press"]}
    async with store.pool.acquire() as conn:
        a = await wire.store_items(conn, row, items[4:], NOW)                  # the first poll saw the six older ones
        b = await wire.store_items(conn, row, items, NOW + timedelta(minutes=5))   # the next sees all ten
        c = await wire.store_items(conn, row, items, NOW + timedelta(minutes=10))
    assert (a["new"], b["new"], c["new"]) == (6, 4, 0)
    assert await _count(store) == 10 == await _count(store, "SELECT count(DISTINCT dedup_hash) FROM news_items")
    # the same document from the Federal Register's two lists is one item
    pi = [i for i in read("fedreg-public-inspection", "fedreg_public_inspection.json") if i.key == "fr:2026-24712"]
    doc = Item("fedreg-documents", "story", "fr:2026-24712", "US Commerce (BIS): same document, published", NOW, "release", "c", url="https://www.federalregister.gov/d/2026-24712")
    async with store.pool.acquire() as conn:
        await wire.store_items(conn, SEED["fedreg-public-inspection"], pi, NOW)
        got = await wire.store_items(conn, SEED["fedreg-documents"], [doc], NOW)
    assert got == {"new": 0, "retitled": 0, "narrowed": {}} and await _count(store, "SELECT count(*) FROM news_items WHERE dedup_key = 'fr:2026-24712'") == 1
    # a feed that corrects a headline: the item keeps its row and takes the new title (and is linked again)
    fixed = Item("rbi-press", "story", items[0].key, items[0].title + " (corrected)", items[0].as_of, "release", "c", url=items[0].url)
    async with store.pool.acquire() as conn:
        assert (await wire.store_items(conn, row, [fixed], NOW))["retitled"] == 1
        assert await conn.fetchval("SELECT title FROM news_items WHERE dedup_key = $1", wire.item_key(items[0])) == fixed.title
    # a time in the future is stored as the time FinLit read it
    late = Item("rbi-press", "story", "https://rbi.org.in/x?prid=1", "Future-dated release", NOW + timedelta(days=2), "release", "c", url="https://rbi.org.in/x?prid=1")
    async with store.pool.acquire() as conn:
        await wire.store_items(conn, row, [late], NOW)
        assert await conn.fetchval("SELECT published_at FROM news_items WHERE title = 'Future-dated release'") == NOW


# ------------------------------------------------------------------------------------------------ the job end to end
def all_hosts():
    def pib(req):
        if req.url.path == "/robots.txt":
            return (404, "")
        return (200, fx("pib_release.html")) if req.url.params.get("PRID") else (200, fx("pib_rss.xml"))

    def ofac(req):
        return (404, "") if req.url.path == "/robots.txt" else (200, fx("ofac_recent_actions.html"))

    def fedreg(req):
        return (200, fx("fedreg_documents.json")) if req.url.path.endswith("/documents.json") else (200, fx("fedreg_public_inspection.json"))

    def nse(req):
        return (200, fx("nse_circulars.xml")) if "Circulars" in req.url.path else (200, fx("nse_announcements.xml"))
    bse = ("<rss version=\"2.0\"><channel><item><title>Notice on trading holidays</title><link>https://www.bseindia.com/n/1</link>"
           "<pubDate>Fri, 04 Dec 2026 17:31:00 GMT</pubDate></item></channel></rss>")
    return {"www.federalreserve.gov": (200, fx("fed_press.xml")), "www.federalregister.gov": fedreg, "ustr.gov": (200, fx("ustr_press.xml")),
            "ofac.treasury.gov": ofac, "www.sec.gov": (200, fx("sec_8k.atom")), "www.eia.gov": (200, fx("eia_today_in_energy.xml")),
            "www.ecb.europa.eu": (200, fx("ecb_press.xml")), "ec.europa.eu": (200, fx("eu_presscorner.xml")),
            "www.bankofengland.co.uk": (200, fx("boe_news.xml")), "www.gov.uk": (200, fx("govuk_treasury_trade.atom")),
            "www.boj.or.jp": (200, fx("boj_whatsnew.xml")), "www.wto.org": (200, fx("wto_news.xml")), "rbi.org.in": (200, fx("rbi_press.xml")),
            "www.sebi.gov.in": (200, fx("sebi_rss.xml")), "www.pib.gov.in": pib, "pib.gov.in": pib, "nsearchives.nseindia.com": nse,
            "www.bseindia.com": (200, bse), "www.prnewswire.com": (200, fx("prnewswire.rss"))}


@pytest.mark.asyncio
async def test_the_job_reads_every_official_source_at_its_own_pace(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    # PIB is retired since 21 Dec 2026 (it refuses FinLit's reader: tests/test_world_refused_source.py proves it is not asked); here it is set
    # back to active in the test database only, as on the day PIB lets the reader in again, so its reading path stays proven end to end
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE world_sources SET status = 'active' WHERE id = 'pib-rss'")
    seen = []
    async with mock_http(all_hosts(), seen) as http:
        out = await wire.run(store, http=http, now=NOW, summaries=False)
    # task #646 (D110): the catch-all sources keep only their market kinds: none of the fixtures' ten Commission releases (space, aid, awards),
    # seven 8-Ks (no mapped global peer files one) or eighteen of the twenty PR Newswire releases are stored
    assert out["status"] == "ok" and out["read"] == 20 and not out["failed"] and out["new"] > 260 and out["narrowed"] == 35
    assert out["sourcesWithItems24h"] >= 10                                     # the live proof's bar: items from at least ten sources
    async with store.pool.acquire() as conn:
        by = {r["source_id"]: r["n"] for r in await conn.fetch("SELECT source_id, count(*) AS n FROM news_items GROUP BY 1")}
        kinds = {r["kind"] for r in await conn.fetch("SELECT DISTINCT kind FROM news_items")}
        rbi = dict(await conn.fetchrow("SELECT * FROM world_sources WHERE id = 'rbi-press'"))
        grp = await conn.fetchrow("SELECT * FROM world_groups WHERE grp = 'wire-us-trade'")
        publisher = await conn.fetchval("SELECT count(*) FROM news_item_entities e JOIN news_items i ON i.id = e.item_id "
                                        "WHERE i.source_id = 'rbi-press' AND e.entity_id = 'cb:rbi' AND e.method = 'publisher'")
        unlinked = await conn.fetchval("SELECT count(*) FROM news_items WHERE linked_at IS NULL")
        day_items = await conn.fetchval("SELECT count(*) FROM news_items WHERE source_id = 'sebi-rss' AND time_precision = 'day'")
    assert len(by) == 18 and by["rbi-press"] == 10 and by["pib-rss"] == 8         # PIB: the eight newest releases dated in the first run
    assert "sec-8k" not in by and "eu-presscorner" not in by and by["prnewswire"] == 2
    assert kinds == {"official", "press-release"} and day_items == 30
    assert rbi["items_last"] == 10 and rbi["last_success_at"] == NOW and register.health(rbi, NOW) == "ok"
    assert publisher == 10 and unlinked == 0                                    # every RBI release names the RBI
    tried = jsonx.loads(grp["tried"])
    assert {t["id"] for t in tried} == {"fedreg-public-inspection", "fedreg-documents", "ustr-press", "ofac-recent"}   # every publisher, not the first
    assert grp["serving"] == "fedreg-public-inspection" and len(jsonx.loads(grp["items"])) > 10
    assert max(sum(1 for r in seen if r.url.host == h) for h in {r.url.host for r in seen}) <= 20     # the per-host cap
    # two minutes later nothing is due; five minutes later only the sources read every five minutes are
    async with mock_http(all_hosts()) as http:
        soon = await wire.run(store, http=http, now=NOW + timedelta(minutes=2), summaries=False)
    assert soon["read"] == 0 and soon["new"] == 0
    async with mock_http(all_hosts()) as http:
        later = await wire.run(store, http=http, now=NOW + timedelta(minutes=5), summaries=False)
    assert later["read"] == 9 and later["new"] == 8                             # the nine 5-minute sources; PIB dates its next eight releases
    # the resolver no longer serves the wire groups
    assert not [g for g in await resolver.due_groups(store, NOW, everything=True) if g.startswith("wire-")]


def test_the_pace_each_source_allows_and_the_night():
    rbi, fedreg = SEED["rbi-press"], SEED["fedreg-documents"]
    day, night = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc), datetime(2026, 12, 6, 20, 0, tzinfo=timezone.utc)   # 11:30 and 01:30 IST
    assert wire.interval_s(rbi, day) == 300 and wire.interval_s(rbi, night) == 900 and wire.interval_s(fedreg, day) == 3600
    assert wire.due({**rbi, "last_attempt_at": day - timedelta(minutes=5)}, day)
    assert not wire.due({**rbi, "last_attempt_at": night - timedelta(minutes=5)}, night)
    assert not wire.due({**rbi, "last_attempt_at": None, "retry_at": day + timedelta(minutes=1)}, day)


@pytest.mark.asyncio
async def test_a_failing_source_is_recorded_and_rests_and_the_run_is_partial(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    hosts = {**all_hosts(), "rbi.org.in": (503, "busy"), "www.sebi.gov.in": (200, "<html>maintenance</html>")}
    async with mock_http(hosts) as http:
        out = await wire.run(store, http=http, now=NOW, summaries=False)
    assert out["status"] == "partial" and set(out["failed"]) == {"rbi-press", "sebi-rss"}
    async with store.pool.acquire() as conn:
        rbi = dict(await conn.fetchrow("SELECT * FROM world_sources WHERE id = 'rbi-press'"))
        sebi = await conn.fetchval("SELECT last_error FROM world_sources WHERE id = 'sebi-rss'")
        await conn.execute("UPDATE world_sources SET enabled = false WHERE id = 'fed-press'")
    assert rbi["last_error"] == "answered HTTP 503" and rbi["fail_count"] == 1 and rbi["retry_at"] == NOW + timedelta(minutes=15)
    assert register.health(rbi, NOW) == "failing" and sebi.startswith("answered, but not with an RSS or Atom feed")
    seen = []
    async with mock_http(all_hosts(), seen) as http:
        out = await wire.run(store, http=http, now=NOW + timedelta(minutes=5), summaries=False)
    assert "rbi.org.in" not in {r.url.host for r in seen}                        # resting until NOW + 15 min (D14)
    assert "www.federalreserve.gov" not in {r.url.host for r in seen} and out["notRead"]["fed-press"] == "off"
    async with mock_http(all_hosts()) as http:
        await wire.run(store, http=http, now=NOW + timedelta(minutes=15), summaries=False)
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT fail_count FROM world_sources WHERE id = 'rbi-press'") == 0
        await conn.execute("UPDATE world_sources SET enabled = true WHERE id = 'fed-press'")


# ------------------------------------------------------------------------------------------------ summaries through the AI router (D36)
class FakeRouter:
    def __init__(self, answer):
        self.answer, self.calls = answer, []
        self.store = None

    def now(self):
        return NOW

    async def call(self, task, prompt, spec=None, member_data=False, facts=None):
        from finlit.ai import validators
        from finlit.ai.router import AI_LABEL, Result, facts_only
        self.calls.append((task, prompt))
        checked = validators.check(self.answer, spec)
        if checked.problems:
            return facts_only(task, facts, [{"provider": "fake", "outcome": "invalid", "detail": "; ".join(checked.problems)}], checked.problems)
        return Result(task=task, ok=True, facts_only=False, label=AI_LABEL, data=checked.data, text=self.answer, provider="fake", facts=dict(facts or {}))

    async def close(self):
        pass


@pytest.mark.asyncio
async def test_a_summary_only_where_the_router_gives_one(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_cards WHERE story_id LIKE 'wire:%'")
    async with mock_http({"rbi.org.in": (200, fx("rbi_press.xml"))}) as http:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE world_sources SET enabled = false WHERE grp LIKE 'wire-%' AND id <> 'rbi-press'")
        try:
            await wire.run(store, http=http, now=NOW, summaries=False)
        finally:
            async with store.pool.acquire() as conn:
                await conn.execute("UPDATE world_sources SET enabled = true WHERE grp LIKE 'wire-%'")
    # no provider ready (no key in tests): nothing is asked and nothing is written
    assert (await wire.summarise(store, NOW))["asked"] == 0
    good = FakeRouter('{"summary": "The Reserve Bank of India asked for public comments on a draft framework for bonds issued by banks.", "entities": ["cb:rbi"]}')
    good.store = store
    then = datetime(2026, 12, 5, 6, 0, tzinfo=timezone.utc)                     # within a day of the releases (summaries are for the last day)
    assert (await wire.summarise(store, NOW, limit=2, router=good))["asked"] == 0
    out = await wire.summarise(store, then, limit=2, router=good)
    assert out == {"asked": 2, "written": 2} and good.calls[0][0] == "card"
    advice = FakeRouter('{"summary": "Investors should buy bank stocks after the Reserve Bank of India draft framework."}')
    advice.store = store
    out = await wire.summarise(store, then, limit=2, router=advice)
    assert out["written"] == 0                                                   # the wording check refuses it: the facts-only line stays
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT summary, summary_label, summary_by, summary_tries FROM news_items WHERE source_id = 'rbi-press' ORDER BY published_at DESC")
        cards = await conn.fetchval("SELECT count(*) FROM ai_cards WHERE story_id LIKE 'wire:%'")
    assert [r["summary_label"] for r in rows[:2]] == ["AI-assisted · not reviewed"] * 2 and rows[0]["summary_by"] == "fake"
    assert all(r["summary"] is None for r in rows[2:4]) and all(r["summary_tries"] == 1 for r in rows[2:4]) and cards == 4


# ------------------------------------------------------------------------------------------------ the public route
@pytest.mark.asyncio
async def test_the_public_route_behind_the_desk_switch(app, anon):  # noqa: F811
    store = app.state.store
    await _reset(store)
    async with mock_http(all_hosts()) as http:
        await wire.run(store, http=http, now=NOW, summaries=False)
    async with store.pool.acquire() as conn:
        rid = await conn.fetchval("SELECT id FROM news_items WHERE source_id = 'rbi-press' ORDER BY published_at DESC LIMIT 1")
        await conn.execute("UPDATE news_items SET summary = 'The Reserve Bank of India asked for comments on a draft framework for bank bonds.', "
                           "summary_label = 'AI-assisted · Not reviewed' WHERE id = $1", rid)
        # The route lists the last 30 days by the real clock: the recorded items are moved by whole days to end today, so the test does not go red once
        # the fixtures of 7 Dec 2026 are 30 days old (it did on 31 Dec 2026, on every branch). The hours of a day stay as recorded.
        moved = timedelta(days=(datetime.now(timezone.utc) - NOW).days)
        await conn.execute("UPDATE news_items SET published_at = GREATEST(published_at, $1) + $2", NOW - timedelta(days=20), moved)
        await conn.execute("INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, kind, tip_flag, tip_reason) "
                           "VALUES ('prnewswire', $1, 'tip', 'https://www.prnewswire.com/t', 'Buy XYZ; target of Rs 2100', 0, $2, 'press-release', true, 'buy')",
                           wire.digest("tip"), NOW + moved)
    await wire.new_generation(store)
    closed = await anon.get("/api/world/wire")                               # the desk is closed to visitors (Part 6: 403 desk_closed, like Part 9)
    assert closed.status_code == 403 and closed.json()["detail"]["status"] == "desk_closed"
    admin = await make_admin(app, "wire-admin@example.com")
    r = await admin.get("/api/world/wire?limit=50")
    assert r.status_code == 200 and r.headers["cache-control"] == "private, no-store"
    b = r.json()
    assert b["filters"]["kind"] == "official" and all(i["kind"] == "official" for i in b["items"])
    per = {}
    for i in b["items"]:
        per[i["source"]["id"]] = per.get(i["source"]["id"], 0) + 1
    assert max(per.values()) <= 3 and len(per) >= 10                              # one bursty publisher never fills the list
    top = next(i for i in b["items"] if i["id"] == rid)
    assert top["summary"] == {"text": "The Reserve Bank of India asked for comments on a draft framework for bank bonds.", "label": "AI-assisted · not reviewed"}
    assert top["source"]["name"] == "RBI press releases" and top["source"]["credit"] == "Source: Reserve Bank of India." and top["url"].startswith("https://")
    other = next(i for i in b["items"] if i["summary"] is None)
    assert other["facts"].startswith("Official release from ") and other["when"]
    assert {"id": "cb:rbi", "name": "Reserve Bank of India", "kind": "central_bank"} in top["entities"]
    sebi = next(i for i in b["items"] if i["source"]["id"] == "sebi-rss")
    assert sebi["dateOnly"] and "IST" not in sebi["when"]                          # a date-only item prints the date alone
    assert b["sources"]["inUse"] >= 18
    india = (await admin.get("/api/world/wire?region=in&limit=50")).json()["items"]
    assert india and all(i["source"]["region"] == "IN" for i in india)
    one = (await admin.get("/api/world/wire?source=rbi-press&limit=50")).json()["items"]
    # task #646 (D109): only the items the market gate keeps; a routine notice of the RBI is left out and counted
    assert 1 <= len(one) < 10 and all(i["market"]["kept"] and (i["market"]["sectors"] or i["market"]["shares"]) for i in one)
    whole = (await admin.get("/api/world/wire?source=rbi-press&limit=50")).json()
    assert whole["gate"]["on"] and whole["gate"]["leftOut"] >= 1 and "left out" in whole["gate"]["text"]
    assert not wording.problems(whole["gate"]["text"]) and all(not wording.problems(i["market"]["reason"]) for i in one)
    alls = (await admin.get("/api/world/wire?kind=all&limit=50")).json()["items"]
    assert not any(i["title"].startswith("Buy XYZ") for i in alls)                 # a tip-worded headline is never listed
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'world_desk'")
    wapi._flag["at"] = 0.0
    try:
        r = await anon.get("/api/world/wire?region=bad&kind=bad&source=../x")
        assert r.status_code == 200 and r.headers["cache-control"] == "private, max-age=60"
        assert r.json()["filters"] == {"region": None, "kind": "official", "source": None, "limit": 20}
        gen = int(await store.redis.get(wire.GEN_KEY))
        assert await store.redis.get(f"world:wire:v2:{gen}:::20") is None and await store.redis.get(f"world:wire:v2:{gen}::official::20")
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'world_desk'")
        wapi._flag["at"] = 0.0
    # the Sources page marks every wire source that answered as in use, not only its group's first
    # task #749: "in use" also needs the source healthy, and healthy means its newest item is within the source's age limit of the real now; the
    # fixtures' items are dated (OFAC's newest is 23 Nov 2026, past its limit from 16 Dec), so their newest item is stamped now: what is checked
    # here is that every source that answered is marked in use, not how old the saved pages are
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE world_sources SET newest_item_at = now() WHERE id = ANY($1::text[])", ["ustr-press", "ofac-recent", "fedreg-public-inspection"])
    await store.redis.delete(wapi.CACHE_KEY)
    pub = {s["id"]: s for s in (await anon.get("/api/world/sources")).json()["sources"]}
    assert pub["ustr-press"]["inUse"] and pub["ofac-recent"]["inUse"] and pub["fedreg-public-inspection"]["inUse"]


def test_facts_line_and_times():
    assert wire_view.facts_line("RBI press releases", "official", ["Reserve Bank of India", "Indian rupee"]) == \
        "Official release from RBI press releases. Names: Reserve Bank of India, Indian rupee."
    assert wire_view.when_text(datetime(2026, 12, 4, 13, 50, tzinfo=timezone.utc), False) == "4 Dec 2026, 19:20 IST"
    assert wire_view.when_text(datetime(2026, 12, 4, tzinfo=timezone.utc), True) == "4 Dec 2026"


# ------------------------------------------------------------------------------------------------ retention, the Console's Check now
@pytest.mark.asyncio
async def test_items_kept_180_days_unless_they_lead_or_anchor_a_story(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    old = NOW - timedelta(days=181)
    async with store.pool.acquire() as conn:
        ids = []
        for n in range(3):
            ids.append(await conn.fetchval("INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, kind) "
                                           "VALUES ('rbi-press', $1, $2, 'https://rbi.org.in/old', 'Old release', 0, $3, 'official') RETURNING id",
                                           wire.digest(f"old{n}"), f"old{n}", old))
        await conn.execute("INSERT INTO news_stories (title, first_seen, last_seen, lead_item) VALUES ('s', $1, $1, $2)", old, ids[0])
    assert await wire.prune(store, NOW) == 2
    assert await _count(store) == 1
    assert await wire.prune(store, NOW) == 0                                       # once a day


@pytest.mark.asyncio
async def test_check_now_on_a_wire_group_reads_each_source(app, monkeypatch):  # noqa: F811
    store = app.state.store
    await _reset(store)
    admin = await make_admin(app, "wire-console@example.com")
    import time
    from finlit.auth import crypto
    secret = (await admin.post("/api/me/mfa/setup")).json()["secret"]
    assert (await admin.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    monkeypatch.setattr(wapi, "Http", lambda **kw: mock_http(all_hosts()))
    # The recorded feeds are of 7 Dec 2026, so the check runs at the fixtures' NOW, not the real clock: with the real clock the newest NSE item
    # (07-Dec-2026 07:07 IST) passed its 96-hour freshness on 11 Dec at 01:37 UTC and "serving" became None, failing every build after it.
    real_check = wire.check_group
    monkeypatch.setattr(wire, "check_group", lambda store, http, grp, now=None: real_check(store, http, grp, now=now or NOW))
    c = (await admin.post("/api/world/admin/groups/wire-in-exchange/check")).json()
    assert {t["id"] for t in c["tried"]} == {"nse-announcements", "bse-notices", "nse-circulars"} and c["answered"]
    v = (await admin.get("/api/world/admin/sources")).json()
    g = next(x for x in v["groups"] if x["group"] == "wire-in-exchange")
    assert g["byJob"] and g["itemCount"] > 20 and g["serving"] == "nse-announcements"


# ------------------------------------------------------------------------------------------------ the job's declaration and freshness
def test_the_world_wire_job():
    job = next(j for j in build_jobs({}) if j.name == "world-wire")
    assert job.args == ("refresh-world-wire", "--max-minutes", "3") and job.interval_min == 5 and job.max_runtime_min == 8
    assert job.sla.kind == "hours" and job.weight_mb == 150 and "world-wire" in LIMIT_POLICY and job.owns == ("world_wire",)
    assert job.gate is None or job.gate.disabled_reason({}) is None


def test_the_wire_freshness_dataset():
    ds = freshness.judge_age("world_wire", "Global Desk: official wire", ["world-wire"], NOW - timedelta(minutes=20), NOW, 1.0, 3.0)
    assert ds.status == "fresh"
    assert freshness.judge_age("world_wire", "x", ["world-wire"], NOW - timedelta(hours=4), NOW, 1.0, 3.0).status == "stale"
