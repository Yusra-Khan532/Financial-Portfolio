"""Global Desk Part 5 (docs/WORLD.md, task #579; D37 to D40): GDELT coverage and tone.

What must hold: GDELT's 15-minute GKG files are read as streams (low memory) from the manifest's pace, each file counted once; every article is
linked to Part 2's entities and drivers by rules that keep out the false hits seen in real files of 7 Dec 2026 ("Brent Venables", "Gold Cup",
Italian "ai"); per entity, driver and IST day the store keeps articles, outlets and tone with an exact average and spread; the DOC API port keeps
GDELT's spacing (at least 5 s) and backs off on 429; the day's India-story organisation names reach Part 2's job without a second download; the
public route is cached and describes, never advises. No real network: every answer is recorded (tests/fixtures/world/gdelt_gkg_*_sample.tsv.gz
are trimmed copies of the 7 Dec 2026 03:00 UTC English file and the 6 Dec 12:00 UTC translingual file)."""
import gzip
import io
import json
import math
import statistics
import tracemalloc
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest

from finlit import wording
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import coverage as C
from finlit.world import entities as E
from finlit.world import entities_job as J
from finlit.world import entity_data as D
from finlit.world import gdelt as G
from finlit.world import matcher as M
from finlit.world import register
from finlit.world.adapters.http import Http
from test_auth import anon, app, new_client  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures"
WORLD = FIX / "world"
EN = gzip.open(WORLD / "gdelt_gkg_en_sample.tsv.gz", "rt", encoding="utf-8").read()
TL = gzip.open(WORLD / "gdelt_gkg_tl_sample.tsv.gz", "rt", encoding="utf-8").read()
UNIVERSE = json.loads(gzip.open(FIX / "finedge" / "stock_symbols.json.gz").read())
DOCS = Path(__file__).resolve().parents[2] / "docs"

# a fixed moment, far from the day the suite runs, so nothing here meets another test's rows or Part 2's real "yesterday"
NOW = datetime(2026, 3, 2, 9, 7, tzinfo=timezone.utc)          # 14:37 IST on 2 March 2026
NEWEST = datetime(2026, 3, 2, 9, 0, tzinfo=timezone.utc)


def _zip(text, name="x.gkg.csv"):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(name, text)
    return buf.getvalue()


def _restamp(text, at):
    """The fixture's rows, dated as the file of slice `at` (column 1 is the file's time)."""
    s = G.stamp(at)
    out = []
    for line in text.splitlines():
        cols = line.split("\t")
        if len(cols) > 1:
            cols[1] = s
        out.append("\t".join(cols))
    return "\n".join(out) + "\n"


@pytest.fixture(scope="module")
def linker():
    b = E.build(UNIVERSE)
    d = M.Dictionary(b.aliases, b.entities)
    ed = {}
    for x in D.DRIVERS:
        for e in x["entities"]:
            ed.setdefault(e, set()).add(x["code"])
    return C.Linker(d, [{"code": x["code"]} for x in D.DRIVERS], ed)


def row(title="", lang="en", where=(), countries=None, themes=None, orgs=(), tone=-1.5, domain="example.com"):
    return G.Row(at=NEWEST, domain=domain, url="https://example.com/a", title=title, lang=lang, tone=tone, themes=Counter(themes or {}),
                 countries=Counter(countries or {}), where=frozenset(where), orgs=tuple(orgs))


# ------------------------------------------------------------------------------------------------ the rules cover every driver
def test_every_driver_has_a_rule_and_a_doc_search():
    codes = {x["code"] for x in D.DRIVERS}
    assert set(C.DRIVER_RULES) == codes and set(C.DOC_QUERIES) == codes
    for code, r in C.DRIVER_RULES.items():
        assert set(r) <= {"themes", "phrases", "where", "strict"}, code
        assert r["phrases"] or r["themes"], code
        assert all(t == t.upper() and " " not in t for t in r["themes"]), code
        assert all(E.norm(p) for p in r["phrases"]), code
        assert all(len(f) == 2 and f.isupper() for f in r.get("where") or ()), code
    assert all(len(f) == 2 and f.isupper() for f in C.FIPS_ISO) and len(set(C.FIPS_ISO.values())) == len(C.FIPS_ISO)
    assert C.FIPS_ISO["IN"] == "IN" and C.FIPS_ISO["CH"] == "CN" and C.FIPS_ISO["SZ"] == "CH" and C.FIPS_ISO["UK"] == "GB"


# ------------------------------------------------------------------------------------------------ the manifest and GDELT's pace
def test_the_manifest_names_the_newest_file_and_is_asked_over_https():
    en = ("41382 38bc http://data.gdeltproject.org/gdeltv2/20261207030000.export.CSV.zip\n"
          "47713 001f http://data.gdeltproject.org/gdeltv2/20261207030000.mentions.CSV.zip\n"
          "2490100 c020 http://data.gdeltproject.org/gdeltv2/20261207030000.gkg.csv.zip\n")
    tl = "4240989 e036 http://data.gdeltproject.org/gdeltv2/20261207024500.translation.gkg.csv.zip\n"
    a = G.parse_manifest(en, "en")
    assert a.at == datetime(2026, 12, 7, 3, 0, tzinfo=timezone.utc) and a.size == 2490100
    assert httpx.URL(a.url).scheme == "https" and httpx.URL(a.url).host == "data.gdeltproject.org"
    assert httpx.URL(a.url).path == "/gdeltv2/20261207030000.gkg.csv.zip"
    b = G.parse_manifest(tl, "tl")
    assert b.at == datetime(2026, 12, 7, 2, 45, tzinfo=timezone.utc) and httpx.URL(b.url).path.endswith(".translation.gkg.csv.zip")
    assert G.parse_manifest(tl, "en") is None and G.parse_manifest("", "en") is None      # an empty manifest (seen on 6 Dec 2026) names nothing
    assert G.parse_manifest("1 a http://data.gdeltproject.org/gdeltv2/x.gkg.csv.zip\n", "en") is None


def test_pending_files_newest_first_never_ahead_of_the_manifest():
    done = [NEWEST - timedelta(minutes=30)]
    p = G.pending(NEWEST, done, 2, NOW)
    assert p[0] == NEWEST and NEWEST - timedelta(minutes=30) not in p
    assert all(b < a for a, b in zip(p, p[1:]))                 # newest first
    assert len(p) == 7 and min(p) > NOW - timedelta(hours=2)    # 8 slots in two hours, one already counted
    assert all(t <= NEWEST for t in G.pending(NEWEST, [], 12, NOW + timedelta(hours=1)))   # never later than GDELT's manifest names
    assert G.ist_day(datetime(2026, 3, 1, 18, 30, tzinfo=timezone.utc)) == date(2026, 3, 2)   # IST midnight is a slice boundary
    assert G.ist_day(datetime(2026, 3, 1, 18, 15, tzinfo=timezone.utc)) == date(2026, 3, 1)


# ------------------------------------------------------------------------------------------------ streaming: low memory
def test_rows_stream_from_the_zip_with_titles_tone_places_and_language():
    rows = list(G.rows(io.BytesIO(_zip(EN))))
    assert len(rows) == len(EN.strip().splitlines())
    assert all(r.tone is not None and -100 <= r.tone <= 100 for r in rows)
    assert sum(1 for r in rows if r.title) >= len(rows) - 3 and all(r.lang == "en" for r in rows)
    assert any("IN" in r.where for r in rows) and all(r.url.startswith("http") for r in rows)
    tl = list(G.rows(io.BytesIO(_zip(TL))))
    assert {r.lang for r in tl} - {"en"} and any(r.lang == "kan" for r in tl)
    assert any("ಕರ್ನಾಟಕ" in r.title for r in tl)                 # HTML character references in translingual titles come out as text
    assert G.parse_row("too\tfew\tcolumns") is None


def test_reading_a_big_file_holds_one_line_at_a_time():
    big = _zip(EN * 20)                                         # about 6.7 MB of text, 2,900 articles
    lines_ = EN.count("\n") * 20
    tracemalloc.start()
    n = 0
    for _r in G.rows(io.BytesIO(big)):
        n += 1
    _cur, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert n == lines_
    assert peak < 1_500_000, peak                               # far below the 6.7 MB the text would need held whole


# ------------------------------------------------------------------------------------------------ linking (D38)
def test_the_linker_finds_entities_and_drivers(linker):
    ents, drs = linker.link(row("Reserve Bank of India keeps repo rate unchanged", where=("IN",), countries={"IN": 4}))
    assert "cb:rbi" in ents and "cty:IN" in ents and "rbi-policy" in drs
    ents, drs = linker.link(row("Brent crude jumps as Houthi attacks hit Red Sea shipping", where=("YM", "US"), countries={"YM": 2}))
    assert {"crude-oil", "shipping-chokepoints"} <= drs and "cty:YE" in ents
    ents, drs = linker.link(row("Federal Reserve signals a rate cut in March", where=("US",), countries={"US": 3}))
    assert "us-fed" in drs and "rbi-policy" not in drs           # "rate cut" is the Fed's here: the article is placed in the US


def test_the_false_hits_seen_in_real_files_stay_out(linker):
    _e, drs = linker.link(row("Brent Venables previews Oklahoma-Wisconsin Citrus Bowl", where=("US",), countries={"US": 5}))
    assert "crude-oil" not in drs                                # a person called Brent
    _e, drs = linker.link(row("Canada last to first in SSL Gold Cup Rio Group C", where=("CA",), countries={"CA": 2}))
    assert "gold" not in drs                                     # a commodity word in a title carries no driver
    _e, drs = linker.link(row("No. 10 Kansas pulls away to rout Missouri in latest edition of the Border War", where=("US",)))
    assert "geopolitical-shock" not in drs
    ents, drs = linker.link(row("Sara Curtis nei 50 sl doppio bronzo ai mondiali", lang="ita", where=("IT",), countries={"IT": 2}))
    assert "ai-capex" not in drs and ents == {"cty:IT"}           # Italian "ai" is "to the": other languages' titles are not matched
    _e, drs = linker.link(row("Quarterly earnings beat estimates", where=("US",), countries={"US": 1}))
    assert "earnings-season" not in drs                          # strict: an Indian earnings season needs an Indian place
    _e, drs = linker.link(row("A new office opens in Sydney", where=("AS",), orgs=("microsoft",)))
    assert "ai-capex" not in drs                                  # a company in GDELT's list of every mention carries no driver; in the title it would


def test_themes_count_only_when_mentioned_often_and_in_place(linker):
    _e, drs = linker.link(row("Weekly market wrap", where=("IN",), themes={"ECON_INFLATION": 3}))
    assert "india-cpi" in drs
    _e, drs = linker.link(row("Weekly market wrap", where=("IN",), themes={"ECON_INFLATION": 2}))
    assert "india-cpi" not in drs                                # a passing mention
    _e, drs = linker.link(row("Weekly market wrap", where=("BR",), themes={"ECON_INFLATION": 5}))
    assert "india-cpi" not in drs                                # not an Indian story
    _e, drs = linker.link(row("美联储加息概率高达95%", lang="zho", where=("US", "CH"), themes={"ECON_CENTRALBANK": 4}))
    assert "us-fed" in drs                                       # a translated article still links through its themes


def test_organisation_names_link_only_when_they_are_one_entitys_and_need_no_context(linker):
    assert linker.org("reserve bank of india") == "cb:rbi"
    assert linker.org("titan") is None                           # needs a context word (D17)
    assert linker.org("department bangalore") is None
    assert linker.org("ltd") is None


def test_the_sample_files_link_without_the_noise(linker):
    found = Counter()
    for text in (EN, TL):
        for r in G.rows(io.BytesIO(_zip(text))):
            _e, drs = linker.link(r)
            found.update(drs)
    assert found["ai-capex"] >= 5 and found["shipping-chokepoints"] >= 3 and found["us-fed"] >= 3
    assert found["geopolitical-shock"] < 20 and found["gas-lng"] == 0


# ------------------------------------------------------------------------------------------------ the sums are exact
def test_a_tally_keeps_exact_sums_for_the_average_and_the_spread(linker):
    tones = [-4.0, -1.0, 2.5, 0.5]
    t = C.Tally()
    for i, x in enumerate(tones):
        r = row("Reserve Bank of India keeps repo rate unchanged", where=("IN",), countries={"IN": 2}, tone=x, domain=f"site{i % 3}.in")
        e, d = linker.link(r)
        t.add(r, e, d, "en" if i < 3 else "tl")
    s = t.sums[("driver", "rbi-policy")]
    assert s[0] == 4 and s[1] == 1 and math.isclose(s[2] / s[0], statistics.mean(tones))
    assert math.isclose(math.sqrt(s[3] / s[0] - (s[2] / s[0]) ** 2), statistics.pstdev(tones))
    assert t.domains[("driver", "rbi-policy")] == {"site0.in", "site1.in", "site2.in"}
    assert t.rows == 4 and t.linked == 4


# ------------------------------------------------------------------------------------------------ the DOC API port (D39)
class FakeClock:
    def __init__(self):
        self.t = 1000.0
        self.slept = []

    def __call__(self):
        return self.t

    async def sleep(self, s):
        self.slept.append(s)
        self.t += s


def _doc_body(mode, days=40, start=date(2026, 1, 20)):
    data = []
    for i in range(days):
        d = start + timedelta(days=i)
        v = (-2.0 + i * 0.01) if mode == "timelinetone" else 100 + i
        data.append({"date": d.strftime("%Y%m%dT000000Z"), "value": v})
    return {"timeline": [{"series": "x", "data": data}]}


def test_the_pacer_keeps_gdelts_spacing_and_backs_off_after_a_429():
    assert C.PACE >= 5.0 and C.BACKOFF >= C.PACE
    clock = FakeClock()
    answers = iter([httpx.Response(200, json=_doc_body("timelinetone")), httpx.Response(429, text="Please limit requests"),
                    httpx.Response(200, json=_doc_body("timelinevolraw")), httpx.Response(429, text="x"), httpx.Response(429, text="x")])
    seen = []

    def handle(req):
        seen.append(req)
        clock.t += 0.4                                         # the answer takes a moment
        return next(answers)

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as c:
            p = C.Pacer(c, sleep=clock.sleep, clock=clock)
            a = await p.ask("oil", {"mode": "timelinetone", "timespan": "3m"})
            b = await p.ask("oil", {"mode": "timelinevolraw", "timespan": "3m"})
            z = await p.ask("oil", {"mode": "timelinevolraw", "timespan": "3m"})
            return p, a, b, z
    import asyncio
    p, a, b, z = asyncio.run(go())
    assert a[1] is None and b[1] is None and "429" in z[1]
    assert all(q.url.host == "api.gdeltproject.org" and q.url.params["format"] == "json" for q in seen)
    assert clock.slept[0] >= C.PACE - 0.5 and C.BACKOFF in clock.slept       # the spacing before the second call, then the pause after the 429
    assert all(s >= 5.0 for s in clock.slept)                                  # never closer than GDELT's 5 s
    assert p.calls == 5 and p.refused == 3


def test_doc_timelines_join_by_day():
    days = C.join_days(_doc_body("timelinetone", 3), _doc_body("timelinevolraw", 3))
    assert days[0] == (date(2026, 1, 20), 100, -2.0) and len(days) == 3
    assert C.parse_json("Please limit requests to one every 5 seconds") is None
    assert C.percentile(2.0, [1.0, 2.0, 3.0, 4.0]) == 38 and C.percentile(None, [1.0]) is None


# ------------------------------------------------------------------------------------------------ the figures shown
def _rows(days, base=100, today=date(2026, 3, 2)):
    out = []
    for i in range(1, days + 1):
        d = today - timedelta(days=i)
        out.append({"day": d, "articles": base, "articles_tl": 10, "sources": 40, "tone_avg": -1.0 - i * 0.01, "tone_sd": 2.0})
    out[0]["articles"] = base * 4                               # yesterday: four times its usual day
    return out


def test_the_latest_complete_day_is_compared_with_its_last_30():
    today = date(2026, 3, 2)
    rows = _rows(40) + [{"day": today, "articles": 50, "articles_tl": 5, "sources": 20, "tone_avg": -0.5, "tone_sd": 1.5}]
    files = {today - timedelta(days=i): 96 for i in range(1, 41)} | {today: 38}
    v = C.series_view(rows, files, today)
    assert v["basis"] == "files" and v["latest"]["day"] == "2026-03-01" and v["latest"]["articles"] == 400
    assert v["avg30"] == 100.0 and v["ratio"] == 4.0 and v["historyDays"] == 30
    assert v["today"]["articles"] == 50 and v["today"]["tone"] == -0.5 and v["today"]["spread"] == 1.5
    assert len(v["spark"]) == 30 and v["spark"][-1][0] == "2026-03-01"
    assert v["tonePct"] is not None and 0 <= v["tonePct"] <= 100
    # a day with too few of its 96 files is not complete: it is neither compared nor the latest
    files[today - timedelta(days=1)] = 60
    v = C.series_view(rows, files, today)
    assert v["latest"]["day"] == "2026-02-28" and v["ratio"] == 1.0


def test_too_little_history_uses_the_doc_api_and_says_so_or_makes_no_comparison():
    today = date(2026, 3, 2)
    rows = _rows(3)
    files = {today - timedelta(days=i): 96 for i in range(1, 4)}
    v = C.series_view(rows, files, today)
    assert v["basis"] is None and v["ratio"] is None and v["historyDays"] == 2 and v["spark"]
    doc = [{"day": today - timedelta(days=i), "articles": 200 if i == 1 else 100, "tone": -1.5} for i in range(1, 60)]
    v = C.series_view(rows, files, today, doc)
    assert v["basis"] == "doc" and v["ratio"] == 2.0 and v["doc"]["articles"] == 200 and v["latest"]["articles"] == 400
    empty = C.series_view([], {}, today)
    assert empty["latest"] is None and empty["today"]["articles"] == 0 and empty["spark"] == []


def test_the_words_describe_and_never_advise():
    for text in (C.ABOUT, C.DISCLAIMER, C.CREDIT, C.DOC_CREDIT):
        assert wording.problems(text) == [], text
    for s in register.seed():
        if s["group"] == "coverage-gdelt":
            assert wording.problems(s["note"] + " " + s["limits"]) == [], s["id"]


# ------------------------------------------------------------------------------------------------ the register, the job's declaration, the docs
def test_the_register_serves_coverage_from_the_files_first():
    rows = {s["id"]: s for s in register.seed()}
    assert register.validate(register.seed()) == []
    chain = sorted((s["priority"], s["id"]) for s in rows.values() if s["group"] == "coverage-gdelt")
    assert [i for _p, i in chain] == ["gdelt-gkg-en", "gdelt-gkg-translingual", "gdelt-doc-api", "gdelt-bigquery"]
    assert all(rows[i]["status"] == "active" and rows[i]["part"] == 5 for i in ("gdelt-gkg-en", "gdelt-gkg-translingual", "gdelt-doc-api"))
    assert G.SOURCE_ID == {"en": "gdelt-gkg-en", "tl": "gdelt-gkg-translingual"}


def test_the_world_gdelt_job_is_declared():
    job = {j.name: j for j in build_jobs()}["world-gdelt"]
    assert job.args == ("refresh-world-gdelt", "--max-minutes", "5") and job.cls == "light" and job.interval_min == 15
    assert job.sla.kind == "hours" and job.max_runtime_min > 5 and job.weight_mb == 200   # #899: declared at the gate's measured figure (tests/fixtures/jobs_weights_899.json)
    assert "world-gdelt" in LIMIT_POLICY and "429" in LIMIT_POLICY["world-gdelt"]
    jobs_md = (DOCS / "JOBS.md").read_text(encoding="utf-8")
    assert "| world-gdelt (`refresh-world-gdelt --max-minutes 5`" in jobs_md
    worker = (Path(__file__).resolve().parents[1] / "finlit" / "worker.py").read_text(encoding="utf-8")
    assert '"refresh-world-gdelt"' in worker


# ------------------------------------------------------------------------------------------------ the store and the job (database)
async def _clean(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM world_gdelt_slices WHERE day BETWEEN '2026-01-01' AND '2026-03-31'")
        await conn.execute("DELETE FROM world_coverage_daily WHERE day BETWEEN '2026-01-01' AND '2026-03-31'")
        await conn.execute("DELETE FROM world_coverage_domains WHERE day BETWEEN '2026-01-01' AND '2026-03-31'")
        await conn.execute("DELETE FROM world_tone_doc WHERE day BETWEEN '2025-11-01' AND '2026-03-31'")
        await conn.execute("UPDATE world_sources SET last_success_at = NULL, last_error_at = NULL, last_error = NULL, last_attempt_at = NULL, "
                           "newest_item_at = NULL, items_last = NULL, fail_count = 0, retry_at = NULL "
                           "WHERE id IN ('gdelt-gkg-en', 'gdelt-gkg-translingual', 'gdelt-doc-api')")
        await conn.execute("DELETE FROM world_groups WHERE grp = $1", C.GROUP)


def _gdelt_http(seen, files, not_yet=(), manifests=None):
    """GDELT's file host: the two manifests naming NEWEST, a file per slice in `files` (lane, slice) -> text; 404 for the rest and `not_yet`."""
    zipped = {k: _zip(v) for k, v in files.items()}

    def handle(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        if req.url.host != "data.gdeltproject.org":
            return httpx.Response(404)
        name = req.url.path.rsplit("/", 1)[-1]
        if name == "lastupdate.txt":
            return httpx.Response(200, text=(manifests or {}).get("en", f"2490100 c0 http://data.gdeltproject.org/gdeltv2/{G.stamp(NEWEST)}.gkg.csv.zip\n"))
        if name == "lastupdate-translation.txt":
            return httpx.Response(200, text=(manifests or {}).get("tl", f"4240989 e0 http://data.gdeltproject.org/gdeltv2/{G.stamp(NEWEST)}.translation.gkg.csv.zip\n"))
        lane = "tl" if name.endswith(".translation.gkg.csv.zip") else "en"
        at = G.parse_stamp(name)
        if (lane, at) in not_yet or (lane, at) not in zipped:
            return httpx.Response(404, text="Not Found")
        return httpx.Response(200, content=zipped[(lane, at)])
    return Http(client=httpx.AsyncClient(transport=httpx.MockTransport(handle)), gap_s=0, per_run=50)


@pytest.mark.asyncio
async def test_a_file_is_counted_once_and_the_store_gives_the_exact_average_and_spread(store, linker):  # noqa: F811
    await _clean(store)
    try:
        t = C.count_file(io.BytesIO(_zip(_restamp(EN, NEWEST))), linker, "en")
        assert t.rows == 146 and t.linked > 50
        assert await C.store_file(store.pool, "en", NEWEST, t, 1000, 5) is True
        assert await C.store_file(store.pool, "en", NEWEST, t, 1000, 5) is False        # the same file again: nothing added
        t2 = C.count_file(io.BytesIO(_zip(_restamp(EN, NEWEST - G.STEP))), linker, "en")
        assert await C.store_file(store.pool, "en", NEWEST - G.STEP, t2, 1000, 5) is True
        day = G.ist_day(NEWEST)
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT * FROM world_coverage_daily WHERE kind = 'entity' AND key = 'cty:US' AND day = $1", day)
            files = await conn.fetchval("SELECT count(*) FROM world_gdelt_slices WHERE day = $1", day)
        s = t.sums[("entity", "cty:US")]
        assert r["articles"] == 2 * s[0] and files == 2
        assert math.isclose(r["tone_avg"], s[2] / s[0], rel_tol=1e-9)
        assert math.isclose(r["tone_sd"], math.sqrt(max(s[3] / s[0] - (s[2] / s[0]) ** 2, 0)), rel_tol=1e-6)
        assert r["sources"] == len(t.domains[("entity", "cty:US")])                     # the same outlets twice count once
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_the_job_reads_both_lanes_once_waits_for_a_late_file_and_feeds_part_2(store):  # noqa: F811
    await _clean(store)
    await register.sync(store.pool)
    prev = NEWEST - G.STEP
    files = {("en", NEWEST): _restamp(EN, NEWEST), ("en", prev): _restamp(EN, prev), ("tl", prev): _restamp(TL, prev)}
    seen = []
    try:
        async with _gdelt_http(seen, files) as http:
            r = await C.run(store, max_minutes=5, http=http, now=NOW, doc=False)
        assert r["status"] == "ok", r
        en, tl = r["lanes"]["en"], r["lanes"]["tl"]
        assert en["files"] == 2 and tl["files"] == 1 and tl["notYet"] >= 1           # the newest translingual file is not up yet: asked next run
        assert en["rows"] == 2 * 146 and en["linked"] > 100
        assert {q.url.host for q in seen} == {"data.gdeltproject.org"} and all(q.url.scheme == "https" for q in seen)
        asked = [q.url.path for q in seen if q.url.path.endswith(".zip")]
        assert len(asked) == 2 * C.PER_LANE                                           # at most PER_LANE files a lane a run, newest first
        assert asked[0].endswith(G.stamp(NEWEST) + ".gkg.csv.zip")
        async with store.pool.acquire() as conn:
            h = {x["id"]: dict(x) for x in await conn.fetch("SELECT * FROM world_sources WHERE id IN ('gdelt-gkg-en', 'gdelt-gkg-translingual')")}
            n = await conn.fetchval("SELECT articles FROM world_coverage_daily WHERE kind = 'entity' AND key = 'cty:US' AND day = $1", G.ist_day(NOW))
        assert h["gdelt-gkg-en"]["newest_item_at"] == NEWEST and h["gdelt-gkg-translingual"]["newest_item_at"] == prev and n > 50
        async with store.pool.acquire() as conn:
            g = await conn.fetchrow("SELECT * FROM world_groups WHERE grp = 'coverage-gdelt'")
        assert r["serving"] == "gdelt-gkg-en" and g["serving"] == "gdelt-gkg-en" and g["newest_at"] == NEWEST   # the Sources page names it
        assert g["note"].startswith("served by GDELT") and g["checked_at"] == NOW
        # a second run counts nothing twice; the late file, once up, is counted
        seen.clear()
        files[("tl", NEWEST)] = _restamp(TL, NEWEST)
        files[("en", prev - G.STEP)] = _restamp(EN, prev - G.STEP)                    # an older gap filled late
        async with _gdelt_http(seen, files) as http:
            r = await C.run(store, max_minutes=5, http=http, now=NOW, doc=False)
        assert r["lanes"]["en"]["files"] == 1 and r["lanes"]["tl"]["files"] == 1
        async with store.pool.acquire() as conn:
            h = {x["id"]: x["newest_item_at"] for x in await conn.fetch("SELECT id, newest_item_at FROM world_sources WHERE id LIKE 'gdelt-gkg-%'")}
        assert h == {"gdelt-gkg-en": NEWEST, "gdelt-gkg-translingual": NEWEST}         # filling a gap never makes a source look behind
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT articles FROM world_coverage_daily WHERE kind = 'entity' AND key = 'cty:US' AND day = $1", G.ist_day(NOW)) > n
        # Part 2 reads the day's India-story organisation names once, the next day, without fetching a file
        assert await C.take_day_orgs(store.redis, NOW) is None                         # today's day is still open
        nxt = NOW + timedelta(days=1)
        kept = await C.take_day_orgs(store.redis, nxt)
        assert kept["day"] == "2026-03-02" and kept["files"] == 5 and kept["counts"]
        assert await C.take_day_orgs(store.redis, nxt) is None                         # never twice
    finally:
        await _clean(store)
        await store.redis.delete(*[C.ORGS_KEY + "2026-03-02" + s for s in ("", ":ex", ":files", ":read")])


@pytest.mark.asyncio
async def test_part_2_reads_the_kept_names_instead_of_downloading(store, monkeypatch):  # noqa: F811
    key = C.ORGS_KEY + (G.ist_day(datetime.now(timezone.utc)) - timedelta(days=1)).isoformat()
    await store.redis.delete(key, key + ":ex", key + ":files", key + ":read")
    await C.add_day_orgs(store.redis, date.fromisoformat(key.rsplit(":", 1)[1]), {"oil and natural gas corporation": [5, "https://example.com/1"],
                                                                                  "brand new widgets pvt": [3, "https://example.com/2"]})
    seen = []
    try:
        async with _gdelt_http(seen, {}) as http:
            mentions, read_from = await J.gdelt_mentions(store, http)
        assert not seen and "world-gdelt job" in read_from
        assert [m.text for m in mentions] == ["oil and natural gas corporation", "brand new widgets pvt"] and mentions[0].weight == 5
        # nothing kept (the coverage job did not run): the newest file is read through the shared reader
        async with _gdelt_http(seen, {("en", NEWEST): EN}) as http:
            mentions, read_from = await J.gdelt_mentions(store, http)
        assert "newest file" in read_from and mentions and {q.url.host for q in seen} == {"data.gdeltproject.org"}
    finally:
        await store.redis.delete(key, key + ":ex", key + ":files", key + ":read")


@pytest.mark.asyncio
async def test_a_manifest_gdelt_leaves_empty_makes_the_run_partial_never_failed(store):  # noqa: F811
    await _clean(store)
    await register.sync(store.pool)
    seen = []
    try:
        async with _gdelt_http(seen, {}, manifests={"en": "", "tl": ""}) as http:
            r = await C.run(store, max_minutes=5, http=http, now=NOW, doc=False)
        assert r["status"] == "partial" and r["lanes"]["en"]["status"] == "failed" and "empty" in r["lanes"]["en"]["error"]
        assert r["serving"] is None
        async with store.pool.acquire() as conn:
            assert "names no GKG file" in await conn.fetchval("SELECT last_error FROM world_sources WHERE id = 'gdelt-gkg-en'")
            g = await conn.fetchrow("SELECT * FROM world_groups WHERE grp = 'coverage-gdelt'")
        assert g["serving"] is None and g["note"] == "no source has answered yet"
        # past the deadline no file is asked
        seen.clear()
        ticks = iter([0.0] + [10_000.0] * 50)
        async with _gdelt_http(seen, {("en", NEWEST): EN}) as http:
            r = await C.run(store, max_minutes=1, http=http, now=NOW, doc=False, clock=lambda: next(ticks))
        assert r["lanes"]["en"]["status"] == "not reached" and not seen
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_the_doc_api_gives_each_driver_its_90_days_once_a_day(store):  # noqa: F811
    await _clean(store)
    await register.sync(store.pool)
    clock = FakeClock()
    calls = []

    def handle(req):
        calls.append(req)
        if len(calls) == 5:
            return httpx.Response(429, text="Please limit requests")
        return httpx.Response(200, json=_doc_body(req.url.params["mode"], 40, date(2026, 1, 20)))
    try:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as c:
            out = await C.doc_refresh(store, C.Pacer(c, sleep=clock.sleep, clock=clock), NOW)
            assert len(out["drivers"]) == C.DOC_PER_RUN and out["calls"] == 4
            async with store.pool.acquire() as conn:
                n = await conn.fetchval("SELECT count(*) FROM world_tone_doc WHERE driver = $1", out["drivers"][0])
            assert n == 40
            again = await C.doc_refresh(store, C.Pacer(c, sleep=clock.sleep, clock=clock), NOW)
            assert set(again["drivers"]).isdisjoint(out["drivers"])                     # read once a UTC day: the next drivers go
            assert "429" in again.get("why", "") or len(again["drivers"]) <= C.DOC_PER_RUN
        assert all(s >= 5.0 for s in clock.slept)
        async with store.pool.acquire() as conn:
            assert await conn.fetchval("SELECT last_success_at FROM world_sources WHERE id = 'gdelt-doc-api'") is not None
    finally:
        await _clean(store)


@pytest.mark.asyncio
async def test_the_public_route_lists_every_driver_and_one_entity(anon, app, monkeypatch):  # noqa: F811
    store = app.state.store
    await _clean(store)
    monkeypatch.setattr(C, "_now", lambda: NOW)
    today = G.ist_day(NOW)
    try:
        async with store.pool.acquire() as conn:
            await conn.executemany("INSERT INTO world_gdelt_slices (lane, slice_at, day, rows, linked, keys, bytes, ms) VALUES ('en', $1, $2, 500, 100, 50, 1, 1)",
                                   [(datetime(2026, 2, 1, tzinfo=timezone.utc) + timedelta(minutes=15 * i), (datetime(2026, 2, 1, tzinfo=timezone.utc) + timedelta(minutes=15 * i)).astimezone(G.IST).date())
                                    for i in range(96 * 30)])
            await conn.executemany("INSERT INTO world_coverage_daily (kind, key, day, articles, articles_tl, sources, tone_sum, tone_sq) VALUES ($1, $2, $3, $4, 0, 9, $5, $6)",
                                   [(k, key, today - timedelta(days=i), 40 if i == 1 else 10, -20.0 if i == 1 else -5.0, 30.0 if i == 1 else 5.0)
                                    for i in range(1, 30) for k, key in (("driver", "crude-oil"), ("entity", "cb:rbi"))])
        r = await anon.get("/api/world/tone")
        assert r.status_code == 200 and "public" in r.headers["cache-control"]
        body = r.json()
        assert len(body["drivers"]) == len(D.DRIVERS) and body["credit"].startswith("Computed by FinLit from the GDELT Project")
        oil = next(d for d in body["drivers"] if d["code"] == "crude-oil")
        assert oil["basis"] == "files" and oil["latest"]["articles"] == 40 and oil["ratio"] == 4.0 and oil["latest"]["tone"] == -0.5
        assert oil["latest"]["spread"] == round(math.sqrt(30 / 40 - 0.25), 2) and oil["latest"]["sources"] == 9
        assert wording.problems(body["about"]) == [] and "not investment advice" in body["disclaimer"]
        e = (await anon.get("/api/world/tone", params={"entity": "cb:rbi"})).json()
        assert e["entity"]["name"] and e["entity"]["ratio"] == 4.0
        assert (await anon.get("/api/world/tone", params={"entity": "nope"})).status_code == 400
        assert (await anon.get("/api/world/tone", params={"entity": "co:NOSUCHCO"})).status_code == 404
        # cached: a second read is the same answer even after the rows change, until the job clears it
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE world_coverage_daily SET articles = 1 WHERE kind = 'driver' AND key = 'crude-oil' AND day = $1", today - timedelta(days=1))
        again = next(d for d in (await anon.get("/api/world/tone")).json()["drivers"] if d["code"] == "crude-oil")
        assert again["latest"]["articles"] == 40
    finally:
        await _clean(store)
        await store.redis.delete(C.CACHE_KEY + ":drivers", C.CACHE_KEY + ":e:cb:rbi")
