"""Global Desk Part 4 (docs/WORLD.md, task #587; D53, D54): the media lane and the advice filter.

What must hold: every publisher feed of the media groups reads with its own source (recorded on 7 Dec 2026 with FinLit's User-Agent), Google
News's search feeds name each item's outlet and are asked once per search with FinLit's User-Agent, Currents is asked only with its key (in a
header); addresses are made canonical and one article is one row however it was linked; items older than 72 hours are not stored; a tip or
brokerage-call headline is stored with its reason and never shown (a corpus of real headlines from the same feeds, and the news headlines the
filter must leave alone); a headline found through GDELT's machine translation is labelled; GDELT's rows reach the lane from Part 5's job
without a second download; the jobs are declared with their limits and freshness. No test reaches the network or the clock."""
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from finlit import jsonx
import pytest

from finlit import wording
from finlit.jobs import freshness
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import advice, coverage, media, register, resolver, wire, wire_view
from finlit.world import api as wapi
from finlit.world import gdelt as G
from finlit.world.adapters import NoAnswer, adapter_for
from finlit.world.adapters.http import UA
from finlit.world.adapters.media import CurrentsAdapter, GoogleNewsAdapter, parse_google, search_url
from finlit.world.media_data import OUTLETS, SEARCHES
from test_auth import anon, app  # noqa: F401  (fixtures)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)
from test_world_adapters import mock_http

WORLD = Path(__file__).parent / "fixtures" / "world"
SEED = {s["id"]: {**s, "grp": s["group"], "enabled": True} for s in register.seed()}
NOW = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)            # 11:30 IST on 7 Dec 2026: the feeds were recorded in the hour before
FEEDS = {"et-markets": ("media_et.xml", "economictimes.indiatimes.com"), "mint-markets": ("media_mint.xml", "www.livemint.com"),
         "hindu-economy": ("media_hindu.xml", "www.thehindu.com"), "businessline-markets": ("media_bl.xml", "www.thehindubusinessline.com"),
         "ndtv-profit": ("media_ndtv.xml", "feeds.feedburner.com"), "bbc-world": ("media_bbc.xml", "feeds.bbci.co.uk"),
         "ft-home": ("media_ft.xml", "www.ft.com"), "bloomberg-markets": ("media_bbg.xml", "www.bloomberg.com"),
         "scmp": ("media_scmp.xml", "www.scmp.com"), "aljazeera": ("media_alj.xml", "www.aljazeera.com")}
MEDIA_IDS = tuple(FEEDS) + ("google-news-rss", "currents-api")


def fx(name):
    return (WORLD / name).read_text(encoding="utf-8")


def host(url):
    return urlparse(url).hostname


# ------------------------------------------------------------------------------------------------ which sources the lane reads
def test_the_media_sources_in_use_each_have_an_adapter_and_leave_the_resolver():
    media_rows = {sid: s for sid, s in SEED.items() if register.is_media(s)}
    active = {sid for sid, s in media_rows.items() if s["status"] == "active"}
    assert active == set(MEDIA_IDS)
    assert all(adapter_for(media_rows[s]) is not None for s in active)
    assert type(adapter_for(SEED["google-news-rss"])) is GoogleNewsAdapter and type(adapter_for(SEED["currents-api"])) is CurrentsAdapter
    assert not register.is_media(SEED["rbi-press"]) and not register.is_media(SEED["gdelt-gkg-en"]) and not register.is_wire(SEED["et-markets"])
    assert register.validate(register.seed()) == []
    assert SEED["currents-api"]["key_env"] == "CURRENTS_API_KEY" and "{query}" in SEED["google-news-rss"]["endpoint"]


@pytest.mark.parametrize("sid", list(FEEDS))
def test_every_publisher_feed_reads_with_its_source(sid):
    items = adapter_for(SEED[sid]).normalise(fx(FEEDS[sid][0]), SEED[sid])
    assert len(items) >= 10
    assert all(i.source_id == sid and i.title and i.url.startswith("https://") and i.attribution == SEED[sid]["attribution"] for i in items)
    assert all(i.as_of.utcoffset() == timedelta(0) for i in items)


def test_google_news_search_feeds_name_each_outlet():
    rows = parse_google(fx("google_news_in.xml"), "IN")
    assert len(rows) >= 50 and all(host(r["url"]) == "news.google.com" for r in rows)
    assert all(r["outlet"] and not r["title"].endswith(" - " + r["outlet"]) for r in rows)
    outlets = {r["outlet"] for r in rows}
    assert {"The Times of India", "BusinessLine", "Reuters"} <= outlets and len(outlets) >= 15
    toi = next(r for r in rows if r["outlet"] == "The Times of India")
    assert host(toi["outlet_url"]) == "timesofindia.indiatimes.com"
    us = parse_google(fx("google_news_us.xml"), "US")
    assert len(us) >= 50 and [r["at"] for r in us] == sorted((r["at"] for r in us), reverse=True)


def test_the_search_address_carries_the_query_and_the_edition():
    india = next(s for s in SEARCHES if s[0] == "rbi")
    url = search_url(SEED["google-news-rss"]["endpoint"], india[2], india[3])
    p = urlparse(url)
    q = parse_qs(p.query)
    assert p.hostname == "news.google.com" and p.path == "/rss/search"
    assert q["q"] == ["RBI OR rupee dollar when:1d"] and q["hl"] == ["en-IN"] and q["gl"] == ["IN"] and q["ceid"] == ["IN:en"]
    assert {s[3][1] for s in SEARCHES} == {"IN", "US"} and len(SEARCHES) == 16 and len({s[0] for s in SEARCHES}) == 16


def google_hosts():
    def news(req):
        return (200, fx("google_news_us.xml")) if req.url.params.get("gl") == "US" else (200, fx("google_news_in.xml"))
    return {"news.google.com": news}


@pytest.mark.asyncio
async def test_google_news_is_asked_once_per_search_with_finlits_user_agent():
    seen = []
    async with mock_http(google_hosts(), seen) as http:
        items = await GoogleNewsAdapter().collect(http, SEED["google-news-rss"])
    assert len(seen) == len(SEARCHES) and all(r.headers["user-agent"] == UA and "Mozilla" not in UA for r in seen)
    assert all(host(str(r.url)) == "news.google.com" for r in seen)
    assert len(items) == len({i.url for i in items}) and len(items) >= 100           # the same article in two searches is one item
    assert all(i.extra["outlet"] and i.extra["edition"] in ("IN", "US") for i in items)


@pytest.mark.asyncio
async def test_currents_is_asked_only_with_its_key_and_in_a_header(monkeypatch):
    src = SEED["currents-api"]
    monkeypatch.delenv("CURRENTS_API_KEY", raising=False)
    assert wire.readable(src)[1] == "no-key"
    async with mock_http({"api.currentsapi.services": (200, fx("currents_latest.json"))}) as http:
        with pytest.raises(NoAnswer):
            await CurrentsAdapter().collect(http, src)
    monkeypatch.setenv("CURRENTS_API_KEY", "test-key")
    seen = []
    async with mock_http({"api.currentsapi.services": (200, fx("currents_latest.json"))}, seen) as http:
        items = await CurrentsAdapter().collect(http, src)
    assert len(items) == 3 and seen[0].headers["authorization"] == "test-key" and "test-key" not in str(seen[0].url)
    assert seen[0].headers["user-agent"] == UA
    assert items[0].as_of == datetime(2026, 12, 7, 4, 10, tzinfo=timezone.utc) and "description" not in items[0].extra


# ------------------------------------------------------------------------------------------------ addresses, outlets, languages
def test_canonical_addresses_one_article_however_it_was_linked():
    c = media.canonical
    assert c("https://www.bbc.co.uk/news/articles/c6z9d0gqe2pno?at_medium=RSS&at_campaign=rss") == "https://bbc.co.uk/news/articles/c6z9d0gqe2pno"
    assert c("https://www.ft.com/content/523d684d?syn-25a6b1a6=1") == "https://ft.com/content/523d684d"
    assert c("http://WWW.Reuters.com/x/?b=2&a=1&utm_source=feed#top") == "https://reuters.com/x?a=1&b=2"
    assert c("https://m.economictimes.com/markets/amp_articleshow/1.cms") == c("https://economictimes.com/markets/articleshow/1.cms")
    assert c("https://www.livemint.com/a/b/amp/") == c("https://livemint.com/a/b") == "https://livemint.com/a/b"
    assert c("https://news.google.com/rss/articles/CBMiabc?oc=5") == "https://news.google.com/rss/articles/CBMiabc"
    assert c("https://www.aljazeera.com/news/x?traffic_source=rss&fbclid=1") == "https://aljazeera.com/news/x"
    assert c("https://example.com/search?q=rbi") == "https://example.com/search?q=rbi"          # a real parameter stays


def test_outlets_are_counted_by_their_own_domain():
    reg = media.registrable
    assert reg("economictimes.indiatimes.com") == "economictimes.indiatimes.com"     # not the Times group's indiatimes.com
    assert reg("timesofindia.indiatimes.com") == "timesofindia.indiatimes.com" and reg("m.indiatimes.com") == "indiatimes.com"
    assert reg("www.bbc.co.uk") == "bbc.co.uk" and reg("news.example.co.uk") == "example.co.uk" and reg("a.b.example.com") == "example.com"
    # a publisher's own feed is the publisher; an aggregator's item is the outlet it names
    assert media.outlet_for(SEED["et-markets"], "https://economictimes.indiatimes.com/markets/x.cms")[:2] == ("The Economic Times", "economictimes.indiatimes.com")
    g = media.outlet_for(SEED["google-news-rss"], "https://news.google.com/rss/articles/CBMi", "Reuters", "https://www.reuters.com")
    assert g == ("Reuters", "reuters.com", "GB")
    assert media.outlet_for(SEED["currents-api"], "https://www.japantimes.co.jp/business/x")[:2] == ("The Japan Times", "japantimes.co.jp")
    assert media.region_of("GB") == "UK" and media.region_of("IN") == "IN"
    assert all(len(v) == 2 and v[0] and len(v[1]) == 2 and v[1].isupper() for v in OUTLETS.values()) and len(OUTLETS) >= 300
    assert all(k == k.lower() and "/" not in k and not k.startswith("www.") for k in OUTLETS)


def test_language_and_the_machine_translation_label():
    assert media.detect_language("भारतीय रिज़र्व बैंक ने रेपो दर") == "hi"
    assert media.detect_language("日本の輸出が増加", "jpn") == "ja" and media.detect_language("中国经济增长", "") == "zh"
    assert media.detect_language("RBI holds rates") == "en" and media.detect_language("Le Fed baisse ses taux", "fra") == "fr"
    assert media.detect_language("ಬೆಂಗಳೂರು", "kan") == "kn" and media.detect_language("x", "eng") == "en"
    label = media.mt_label("kn")
    assert label == "In Kannada, found through GDELT's machine translation" and not wording.problems(label)


# ------------------------------------------------------------------------------------------------ the advice filter (D54)
TIPS = [  # real headlines from the recorded feeds of 7 Dec 2026 (and Part 0's own examples), each with the rule that catches it
    ("Broker’s call: Milky Mist (Sell)", "desk-list"),
    ("Broker’s call: Vijaya Diagnostic (Buy)", "desk-list"),
    ("'Buy' These Six Cement Stocks For Up To 42% Upside, Says Systematix; Nuvoco Vistas Tops List; Details Inside", "desk-list"),
    ("Stock recommendations for 7 December from MarketSmith India", "desk-list"),
    ("Raja Venkatraman recommends three stocks for 7 December", "desk-list"),
    ("LG Electronics, Dr Lal PathLabs among 7 mid and small cap stocks Axis Securities is bullish on, with up to 31%", "desk-list"),
    ("Nomura retains reduce on Hindustan Unilever after the results", "desk-list"),
    ("Top stocks to buy: Kkunal Parar of Choice Broking recommends three shares for next week | Target, stop loss", "tip-list"),
    ("Best 3 stocks to buy under ₹100: Sagility, Websol Energy, Lloyds Engineering by Sumeet Bagadia", "tip-list"),
    ("Stocks To Buy: Three Top Stock Picks By Motilal Oswal's Chandan Taparia", "tip-list"),
    ("Home First Shares May Rally Up To 25% On Strong Growth Outlook, Says Motilal Oswal; Check Target Price", "tip-list"),
    ("Buy Syrma SGS Technology; target of Rs 2100: Motilal Oswal", "tip-list"),
    ("Microsoft And 2 Top Undervalued Stocks To Watch", "tip-list"),
    ("Book profits in banks; defence and infrastructure offer opportunities, says Dharmesh Kant", "tip-list"),
    ("Gold price prediction: How Fed rate hike will affect gold rates in India?", "wording"),
]
NEWS = [  # news the filter must leave alone (each seen in the feeds, or a near copy of one)
    "Walmart offers to buy Flipkart employees' stock in a $500 million buyback",
    "China says upgraded DF-17 missiles could reduce warning time for rivals",
    "FIIs unlikely to deepen underweight stance on India, says Jefferies' Chris Wood",
    "Here's what F&O traders should know before the expiry",
    "How to avoid an EU-China trade war",
    "RBI keeps repo rate unchanged at 5.25%, retains neutral stance",
    "RBI maintains hold on rates as inflation cools",
    "Nifty ends higher for a third day as banks gain",
    "Tata Motors to buy Iveco's defence unit for 1.7 billion euros",
    "Sell-off in Asian chip stocks deepens after export curbs",
]


@pytest.mark.parametrize("headline,rule", TIPS)
def test_tip_and_brokerage_call_headlines_are_held_back_with_their_reason(headline, rule):
    reason, got = advice.check(headline)
    assert reason and got == rule and len(reason) <= 120


@pytest.mark.parametrize("headline", NEWS)
def test_news_headlines_are_not_mistaken_for_calls(headline):
    assert advice.check(headline) == (None, None)


def test_the_recorded_feeds_hold_back_a_few_and_keep_the_rest():
    from finlit.world.adapters.feeds import parse
    rows = [r["title"] for f in sorted(WORLD.glob("media_*.xml")) for r in parse(f.read_text(encoding="utf-8"))]
    held = [t for t in rows if advice.reason(t)]
    assert 15 <= len(held) <= 40 and len(rows) >= 300 and len(held) / len(rows) < 0.1


# ------------------------------------------------------------------------------------------------ storing (DB)
async def _reset(store):
    await register.sync(store.pool)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM news_items WHERE kind = 'media'")
        await conn.execute("UPDATE world_sources SET enabled = true, last_success_at = NULL, last_error_at = NULL, last_error = NULL, newest_item_at = NULL, "
                           "fail_count = 0, retry_at = NULL, last_attempt_at = NULL, items_last = NULL WHERE id = ANY($1::text[])", list(MEDIA_IDS))
        await conn.execute("DELETE FROM world_groups WHERE grp = ANY($1::text[])", list(register.MEDIA_GROUPS))
    await store.redis.delete(media.PRUNE_KEY, wire.GEN_KEY)
    wapi._flag["at"] = 0.0


@pytest.mark.asyncio
async def test_one_article_is_one_row_old_items_are_left_and_tips_are_kept_but_flagged(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    row = SEED["mint-markets"]
    items = adapter_for(row).normalise(fx("media_mint.xml"), row)
    async with store.pool.acquire() as conn:
        a = await media.store_media(conn, row, items, NOW)
        b = await media.store_media(conn, row, items, NOW + timedelta(minutes=10))
        stored = await conn.fetch("SELECT * FROM news_items WHERE source_id = 'mint-markets'")
    fresh = [i for i in items if i.as_of >= NOW - timedelta(hours=media.MAX_AGE_H)]
    assert a["new"] == len(fresh) - a["duplicate"] and a["old"] == len(items) - len(fresh) and b["new"] == 0
    assert all(r["kind"] == "media" and r["outlet"] == "Mint" and r["outlet_domain"] == "livemint.com" and r["region"] == "IN" for r in stored)
    tips = [r for r in stored if r["tip_flag"]]
    assert len(tips) == a["tip"] >= 5
    assert all(r["tip_reason"] and jsonx.loads(r["extra"])["tip_rule"] in ("tip-list", "desk-list", "wording") for r in tips)
    # the same headline from the same outlet through Google News is the same article: not stored twice
    first = next(r for r in stored if not r["tip_flag"])
    from finlit.world.adapters.base import Item
    via_google = Item("google-news-rss", "story", "https://news.google.com/rss/articles/CBMiX1?oc=5", first["title"], first["published_at"], "intraday",
                      "Source: [outlet], found via Google News.", url="https://news.google.com/rss/articles/CBMiX1?oc=5",
                      extra={"outlet": "Mint", "outlet_url": "https://www.livemint.com"})
    async with store.pool.acquire() as conn:
        g = await media.store_media(conn, SEED["google-news-rss"], [via_google], NOW)
    assert g["duplicate"] == 1 and g["new"] == 0


def all_media_hosts():
    hosts = {h: (200, fx(f)) for f, h in FEEDS.values()}
    hosts.update(google_hosts())
    hosts["api.currentsapi.services"] = (200, fx("currents_latest.json"))
    return hosts


@pytest.mark.asyncio
async def test_the_job_reads_every_media_source_at_its_own_pace(app, monkeypatch):  # noqa: F811
    store = app.state.store
    await _reset(store)
    monkeypatch.setenv("CURRENTS_API_KEY", "test-key")
    seen = []
    async with mock_http(all_media_hosts(), seen) as http:
        out = await media.run(store, http=http, now=NOW)
    assert out["status"] == "ok" and out["read"] == 12 and not out["failed"] and out["new"] > 300 and out["heldBack"] >= 15
    assert all(r.headers["user-agent"] == UA for r in seen)
    async with store.pool.acquire() as conn:
        by = {r["source_id"]: r["n"] for r in await conn.fetch("SELECT source_id, count(*) AS n FROM news_items WHERE kind = 'media' GROUP BY 1")}
        outlets = await conn.fetchval("SELECT count(DISTINCT outlet_domain) FROM news_items WHERE kind = 'media'")
        groups = {r["grp"]: dict(r) for r in await conn.fetch("SELECT * FROM world_groups WHERE grp = ANY($1::text[])", list(register.MEDIA_GROUPS))}
        unlinked = await conn.fetchval("SELECT count(*) FROM news_items WHERE kind = 'media' AND linked_at IS NULL")
        google = await conn.fetchrow("SELECT outlet, outlet_domain, url FROM news_items WHERE source_id = 'google-news-rss' AND outlet = 'Reuters' LIMIT 1")
        old = await conn.fetchval("SELECT count(*) FROM news_items WHERE kind = 'media' AND published_at < $1", NOW - timedelta(hours=72))
    assert set(by) == set(MEDIA_IDS) and outlets >= 40 and old == 0
    assert out["linked"]["linked"] == min(out["new"], wire.LINK_PER_RUN) and unlinked == out["new"] - out["linked"]["linked"]
    assert google["outlet_domain"] == "reuters.com" and host(google["url"]) == "news.google.com"
    assert set(groups) == set(register.MEDIA_GROUPS) and all(g["note"].startswith("media lane:") for g in groups.values())
    assert {t["id"] for t in jsonx.loads(groups["news-india-media"]["tried"])} == {"et-markets", "mint-markets", "hindu-economy", "businessline-markets", "ndtv-profit"}
    # the official wire's route never lists a media item, whatever its filter
    alls = await wire_view.latest(store, kind="all", limit=50, now=NOW)
    assert not any(i["kind"] == "media" for i in alls["items"])
    # two minutes later nothing is due; ten minutes later the publisher feeds are, Google News (every 30) and Currents (every 6) on their own pace
    async with mock_http(all_media_hosts()) as http:
        soon = await media.run(store, http=http, now=NOW + timedelta(minutes=2))
    assert soon["read"] == 0
    async with mock_http(all_media_hosts()) as http:
        later = await media.run(store, http=http, now=NOW + timedelta(minutes=10))
    assert later["read"] == 11 and later["new"] == 0
    # the resolver no longer serves the media groups; the Console names world-news for them
    assert not [g for g in await resolver.due_groups(store, NOW, everything=True) if g in register.MEDIA_GROUPS]
    assert wapi._group_job("news-india-media") == "world-news" and wapi._group_job("wire-in-rbi") == "world-wire"


@pytest.mark.asyncio
async def test_a_failing_outlet_is_recorded_and_the_run_is_partial(app, monkeypatch):  # noqa: F811
    store = app.state.store
    await _reset(store)
    monkeypatch.delenv("CURRENTS_API_KEY", raising=False)
    hosts = all_media_hosts()
    hosts["www.ft.com"] = (503, "busy")
    async with mock_http(hosts) as http:
        out = await media.run(store, http=http, now=NOW)
    assert out["status"] == "partial" and out["failed"] == ["ft-home"] and out["notRead"] == {"currents-api": "no-key"}
    async with store.pool.acquire() as conn:
        ft = dict(await conn.fetchrow("SELECT * FROM world_sources WHERE id = 'ft-home'"))
    assert ft["fail_count"] == 1 and ft["retry_at"] > NOW and register.health(ft, NOW) == "failing"


@pytest.mark.asyncio
async def test_media_items_kept_30_days_unless_they_lead_or_anchor_a_story(app):  # noqa: F811
    store = app.state.store
    await _reset(store)
    old = NOW - timedelta(days=31)
    async with store.pool.acquire() as conn:
        ids = [await conn.fetchval("INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, kind) "
                                   "VALUES ('bbc-world', $1, $2, 'https://bbc.co.uk/old', 'Old report', 0, $3, 'media') RETURNING id",
                                   wire.digest(f"t587old{n}"), f"t587old{n}", old) for n in range(3)]
        sid = await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, lead_item) VALUES ('s', $1, $1, $2) RETURNING id", old, ids[0])
    try:
        assert await media.prune(store, NOW) == 2
        assert await media.prune(store, NOW) == 0                                     # once a day
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM news_stories WHERE id = $1", sid)
            await conn.execute("DELETE FROM news_items WHERE id = ANY($1::bigint[])", ids)


# ------------------------------------------------------------------------------------------------ GDELT rows from Part 5's job
class _Row:
    def __init__(self, url, title, at=NOW, lang="en", domain=""):
        self.url, self.title, self.at, self.lang, self.domain, self.tone = url, title, at, lang, domain, 1.0


def test_the_picker_keeps_known_outlets_named_things_and_its_cap():
    kinds = {"co:T587A": "company", "cty:IN": "country", "fac:inflation": "factor"}
    p = media.GkgPicker(kinds, "en", cap=2)
    p.offer(_Row("https://www.reuters.com/a", "Company A wins a large order from the railways"), {"co:T587A"}, set())
    p.offer(_Row("https://unknown-blog.example/a", "Company A wins a large order from the railways"), {"co:T587A"}, set())   # not a known outlet
    p.offer(_Row("https://www.reuters.com/b", "Short"), {"co:T587A"}, set())                                                     # no real title
    p.offer(_Row("https://www.reuters.com/c", "India's weather turns cold across the north"), {"cty:IN"}, set())               # a country only
    p.offer(_Row("https://www.livemint.com/d?utm_source=x", "Inflation eases in November as food prices fall"), {"fac:inflation", "cty:IN"}, {"in-cpi"})
    p.offer(_Row("https://livemint.com/d", "Inflation eases in November as food prices fall"), {"cty:IN"}, {"in-cpi"})           # the same article
    p.offer(_Row("https://www.ft.com/e", "Company A and its rival agree a merger worth billions"), {"co:T587A"}, set())
    got = [r.url for _, r, _, _ in p.picked()]
    assert len(got) == 2 and (urlparse(got[0]).hostname, urlparse(got[0]).path) == ("www.livemint.com", "/d")            # a driver counts most; the cap holds
    assert p.offered == 7


def _slice_text(text, at):
    s = G.stamp(at)
    out = []
    for line in text.splitlines():
        cols = line.split("\t")
        if len(cols) > 1:
            cols[1] = s
        out.append("\t".join(cols))
    return "\n".join(out)


GNOW = datetime(2031, 3, 10, 9, 7, tzinfo=timezone.utc)          # far from every other test's GDELT files
GNEWEST = datetime(2031, 3, 10, 9, 0, tzinfo=timezone.utc)


@pytest.mark.asyncio
async def test_gdelt_rows_reach_the_lane_from_world_gdelt_without_a_second_download(store):  # noqa: F811
    import gzip
    import zipfile
    import httpx
    from finlit.world.adapters.http import Http
    en = gzip.open(WORLD / "gdelt_gkg_en_sample.tsv.gz", "rt", encoding="utf-8").read()
    tl = gzip.open(WORLD / "gdelt_gkg_tl_sample.tsv.gz", "rt", encoding="utf-8").read()

    def z(text):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as f:
            f.writestr("x.gkg.csv", text)
        return buf.getvalue()
    files = {("en", GNEWEST): z(_slice_text(en, GNEWEST)), ("tl", GNEWEST): z(_slice_text(tl, GNEWEST))}
    seen = []

    def handle(req):
        seen.append(req)
        name = req.url.path.rsplit("/", 1)[-1]
        if name == "lastupdate.txt":
            return httpx.Response(200, text=f"1 a http://data.gdeltproject.org/gdeltv2/{G.stamp(GNEWEST)}.gkg.csv.zip\n")
        if name == "lastupdate-translation.txt":
            return httpx.Response(200, text=f"1 a http://data.gdeltproject.org/gdeltv2/{G.stamp(GNEWEST)}.translation.gkg.csv.zip\n")
        lane = "tl" if name.endswith(".translation.gkg.csv.zip") else "en"
        body = files.get((lane, G.parse_stamp(name)))
        return httpx.Response(200, content=body) if body else httpx.Response(404)

    async def clean():
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM world_gdelt_slices WHERE day BETWEEN '2031-03-01' AND '2031-03-31'")
            await conn.execute("DELETE FROM world_coverage_daily WHERE day BETWEEN '2031-03-01' AND '2031-03-31'")
            await conn.execute("DELETE FROM world_coverage_domains WHERE day BETWEEN '2031-03-01' AND '2031-03-31'")
            await conn.execute("DELETE FROM news_items WHERE kind = 'media' AND published_at BETWEEN '2031-03-01' AND '2031-03-31'")
    await register.sync(store.pool)
    await clean()
    try:
        async with Http(client=httpx.AsyncClient(transport=httpx.MockTransport(handle)), gap_s=0, per_run=50) as http:
            r = await coverage.run(store, max_minutes=5, http=http, now=GNOW, doc=False)
        assert r["status"] == "ok", r
        en_n, tl_n = r["lanes"]["en"].get("media", 0), r["lanes"]["tl"].get("media", 0)
        assert 5 <= en_n <= media.GKG_CAP["en"] and 1 <= tl_n <= media.GKG_CAP["tl"]
        zips = [q for q in seen if q.url.path.endswith(".zip")]
        assert len(zips) == len({str(q.url) for q in zips})                          # each file asked once, by the coverage job alone
        async with store.pool.acquire() as conn:
            rows = [dict(x) for x in await conn.fetch("SELECT * FROM news_items WHERE kind = 'media' AND published_at = $1", GNEWEST)]
            linked = await conn.fetchval("SELECT count(*) FROM news_item_entities e JOIN news_items i ON i.id = e.item_id WHERE i.kind = 'media' "
                                         "AND i.published_at = $1", GNEWEST)
        assert len(rows) == en_n + tl_n and linked >= len(rows)
        assert all(r["outlet_domain"] in OUTLETS and r["linked_at"] is not None and r["source_id"] in ("gdelt-gkg-en", "gdelt-gkg-translingual") for r in rows)
        tl_rows = [r for r in rows if r["source_id"] == "gdelt-gkg-translingual"]
        assert tl_rows and all(r["translated"] for r in tl_rows) and any(r["language"] != "en" for r in tl_rows)
        assert not any(r["translated"] for r in rows if r["source_id"] == "gdelt-gkg-en")
        # the next run counts no file twice, so it adds no media item either
        async with Http(client=httpx.AsyncClient(transport=httpx.MockTransport(handle)), gap_s=0, per_run=50) as http:
            r2 = await coverage.run(store, max_minutes=5, http=http, now=GNOW, doc=False)
        assert r2["files"] == 0 and not any(v.get("media") for v in r2["lanes"].values())
    finally:
        await clean()


# ------------------------------------------------------------------------------------------------ the jobs and freshness
def test_the_world_news_and_world_cluster_jobs():
    jobs = {j.name: j for j in build_jobs({})}
    news, clu = jobs["world-news"], jobs["world-cluster"]
    assert news.args == ("refresh-world-news", "--max-minutes", "3") and news.interval_min == 10 and news.max_runtime_min == 8 and news.weight_mb == 160   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert clu.args == ("refresh-world-cluster", "--max-minutes", "4") and clu.interval_min == 10 and clu.max_runtime_min == 9 and clu.weight_mb == 330   # 450 until 21 Dec (for #881: the measured p95 297 MB + 10%)
    for j in (news, clu):
        assert j.sla.kind == "hours" and j.sla.hours == 1 and LIMIT_POLICY[j.name].startswith("deadline: ") and not j.catchup
        assert j.gate is None or j.gate.disabled_reason({}) is None
    assert news.owns == ("world_news",) and clu.owns == ("world_stories",)
    assert "media lane" in LIMIT_POLICY["world-gdelt"]


def test_the_media_and_stories_freshness_datasets():
    assert freshness.judge_age("world_news", "x", ["world-news"], NOW - timedelta(minutes=30), NOW, 1.0, 3.0).status == "fresh"
    assert freshness.judge_age("world_stories", "x", ["world-cluster"], NOW - timedelta(hours=5), NOW, 1.0, 3.0).status == "stale"
    src = (Path(freshness.__file__)).read_text()
    assert '"world_news"' in src and '"world_stories"' in src


def test_the_lanes_own_words_describe_and_never_advise():
    from finlit.world import stories_view
    for line in (stories_view.NOTE, media.mt_label("hi"), stories_view.hidden_text(3), stories_view.facts_line(6, NOW, ["BASF"], "BSE notices"),
                 SEED["google-news-rss"]["note"], SEED["currents-api"]["note"]):
        assert not wording.problems(line), line
