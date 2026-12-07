"""Global Desk Part 2 (docs/WORLD.md, task #569): the entity dictionary, its aliases, the world drivers and event types, the matcher, the
unresolved-mention log, the importers (NSE renames, Wikidata, GDELT), the world-entities job and the Console's World names routes.

The proof the spec asks for: a 300-headline fixture (tests/fixtures/world/headlines_300.txt) with hand-checked links, scored for precision and
recall, exact-match precision at least 0.95; the short names (ITC, L&T, Tata, Titan) link only with a context word."""
import gzip
import io
import json
import time
import zipfile
from pathlib import Path

import httpx
import pytest

from finlit.auth import crypto
from finlit.jobs.registry import LIMIT_POLICY, build_jobs
from finlit.world import entities as E
from finlit.world import entities_job as J
from finlit.world import entity_data as D
from finlit.world import matcher as M
from finlit.world import wikidata as W
from finlit.world.adapters.http import Http
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

FIX = Path(__file__).parent / "fixtures"
WORLD = FIX / "world"
UNIVERSE = json.loads(gzip.open(FIX / "finedge" / "stock_symbols.json.gz").read())
NAMES = (WORLD / "nse_namechange_sample.csv").read_text(encoding="utf-8")
SYMBOLS = (WORLD / "nse_symbolchange_sample.csv").read_text(encoding="utf-8")
GKG = (WORLD / "gdelt_gkg_sample.tsv").read_text(encoding="utf-8")
WD = json.loads((WORLD / "wikidata_sample.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def built():
    return E.build(UNIVERSE)


@pytest.fixture(scope="module")
def d(built):
    return M.Dictionary(built.aliases, built.entities)


def ids(d, text):
    return set(d.match(text).entity_ids)


def read_fixture(name):
    out = []
    for line in (WORLD / name).read_text(encoding="utf-8").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        h, _, exp = line.partition("|||")
        out.append((h.strip(), set(exp.split())))
    return out


def score(d, rows):
    by = {}
    tp = fp = fn = 0
    for h, exp in rows:
        got = {lk.entity_id: lk.method for lk in d.match(h).links}
        for e, m in got.items():
            s = by.setdefault(m, [0, 0])
            if e in exp:
                tp += 1
                s[0] += 1
            else:
                fp += 1
                s[1] += 1
        fn += len(exp - set(got))
    return {"tp": tp, "fp": fp, "fn": fn, "precision": tp / max(1, tp + fp), "recall": tp / max(1, tp + fn),
            "by": {m: a / max(1, a + b) for m, (a, b) in by.items()}, "n": {m: a + b for m, (a, b) in by.items()}}


# ------------------------------------------------------------------------------------------------ the curated data
def test_the_curated_file_is_sound_and_the_taxonomy_is_the_planned_size():
    assert E.validate() == []
    assert 20 <= len(D.DRIVERS) <= 30
    assert 40 <= len(D.EVENT_TYPES) <= 80
    fams = {t["family"] for t in D.EVENT_TYPES}
    assert {"corporate", "macro-data", "monetary", "conflict", "trade"} <= fams and any(t["cameo"] for t in D.EVENT_TYPES) and any(t["acled"] for t in D.EVENT_TYPES)
    assert set(D.ADRS) == {"INFY", "WIPRO", "HDFCBANK", "ICICIBANK", "DRREDDY"} and D.ADRS["WIPRO"][0] == "WIT"
    assert {"HAL", "BEL", "BDL"} <= set(D.PSU_ABBREVIATIONS)
    ctys = {e["id"]: e for e in D.COUNTRIES}
    for code in ("US", "CN", "TW", "KR", "JP", "EU", "IN", "EM"):          # FinLit AI's country table (ask/qbank.py) is reused
        assert ctys[f"cty:{code}"]["codes"]["ask"] == f"CTY-{code}"


def test_the_build_makes_one_entity_per_listed_company_with_its_codes(built):
    assert sum(1 for e in built.entities.values() if e["kind"] == "company" and e["id"].startswith("co:")) == len({r["symbol"] for r in UNIVERSE if r.get("symbol")})
    rel = built.entities["co:RELIANCE"]
    assert rel["country"] == "IN" and rel["codes"]["nse"]
    assert built.entities["co:INFY"]["codes"]["adr"] == {"ticker": "INFY", "exchange": "NYSE"}
    assert built.entities["co:SIEMENS"]["codes"]["parent"] == "xco:siemens-ag"
    kinds = {e["kind"] for e in built.entities.values()}
    assert {"company", "country", "currency", "commodity", "central_bank", "factor", "sector", "index", "person", "body", "place"} <= kinds
    assert "sec:IN0801" in built.entities and "cmd:gold" in built.entities and "idx:NIF50" in built.entities
    by = built.by_entity()
    assert not any(a.norm in D.NEVER_ALIASES for a in built.aliases if a.source == "companies")
    assert not [a.text for a in built.aliases if a.source == "companies" and a.norm.split()[-1] in ("of", "and", "the")]
    boi = E.company_aliases("BANKINDIA", "Bank of India Ltd", "BANKINDIA", E.generic_words(["Bank of India"] * 8))
    assert [a.text for a in boi] == ["Bank of India Ltd"]                     # never cut to "Bank of"
    assert {"ITC"} <= {a.text for a in by["co:ITC"]} and all(a.ctx for a in by["co:ITC"] if a.text == "ITC")


def test_normalising_text():
    assert E.norm("Larsen & Toubro Ltd.") == E.norm("larsen and toubro") == "larsen and toubro"
    assert E.norm("Dr. Reddy's Laboratories Limited") == "dr reddy laboratories"
    assert E.norm("Société Générale") == "societe generale"
    toks = E.tokens("भारतीय रिज़र्व बैंक ने रेपो दर घटाई")
    assert [t.core for t in toks][:3] == ["भारतीय", "रिज़र्व", "बैंक"]                 # Devanagari vowel signs stay inside the word
    assert E.core("HDFC Bank's") == "HDFC Bank"


# ------------------------------------------------------------------------------------------------ the matcher: short names need context words
@pytest.mark.parametrize("text, expect, ambiguous", [
    ("ITC shares rise after hotel demerger record date", {"co:ITC"}, False),
    ("ITC's cigarette volumes grow 6% in Q2", {"co:ITC"}, False),
    ("US ITC rules against Apple Watch imports in patent case", {"body:usitc", "cty:US", "xco:apple"}, False),
    ("ITC to rule on chip imports next week", set(), True),                                          # no word decides: nothing linked
    ("L&T bags mega order from NHAI for expressway project", {"co:LT"}, False),
    ("L&T Finance disbursements grow 20%", {"co:LTF"}, False),
    ("L&T group companies to shift headquarters", set(), True),
    ("Tata group plans semiconductor push", set(), True),
    ("Tata Steel to cut 2,500 jobs at Netherlands plant", {"co:TATASTEEL", "cty:NL"}, False),
    ("Titan Q2 profit rises 20% on strong jewellery demand", {"co:TITAN"}, False),
    ("Titan submersible inquiry blames OceanGate safety culture", set(), True),
    ("NASA's Dragonfly mission to Saturn's moon Titan on track", set(), True),
    ("IOC cuts jet fuel prices by 3%", {"co:IOC", "cmd:atf"}, False),
    ("IOC suspends Russian Olympic Committee", {"cty:RU"}, False),
    ("BSE shares hit record high on strong F&O volumes", {"co:BSE"}, False),
    ("Sensex closes 400 points higher on the BSE", {"idx:SNSXSENSEX"}, False),
    ("Siemens to cut 6,000 jobs in Germany", {"xco:siemens-ag", "cty:DE"}, False),
    ("Siemens shares rise 4% on NSE after order win", {"co:SIEMENS", "body:nse"}, False),
    # a two-word name with a group name links as written, with no market word (seen in the Console, 6 Dec 2026: it came back ambiguous)
    ("Tata Steel and JSW Steel sign pact with Odisha", {"co:TATASTEEL", "co:JSWSTEEL"}, False),
    ("Bajaj Finance raises home loan rates", {"co:BAJFINANCE"}, False),
    ("Indian Bank opens new branches in Kerala", set(), True),                     # two everyday words still need one
    # a name cut short to end in "of" is no alias: "Bank of India" had been cut to "Bank Of" (seen on a local copy, 6 Dec 2026)
    ("Bank Of Ireland Shares Fall After Results", {"cty:IE"}, False),
])
def test_short_names_link_only_with_a_context_word(d, text, expect, ambiguous):
    r = d.match(text)
    assert set(r.entity_ids) == expect
    if ambiguous and "Titan" not in text:
        assert r.ambiguous, "the name stays a logged ambiguity, never a guess"


def test_methods_and_confidence(d):
    r = d.match("Larsen and Toubro wins Rs 5,000 crore contract for hydro project")
    assert [(lk.entity_id, lk.method) for lk in r.links] == [("co:LT", "normalised")]
    r = d.match("Hindustan Unilver posts weak quarter")
    assert [(lk.entity_id, lk.method) for lk in r.links] == [("co:HINDUNILVR", "fuzzy")] and r.links[0].confidence < 0.8
    r = d.match("Infosys raises FY26 revenue guidance")
    assert r.links[0].method == "exact" and r.links[0].confidence == 1.0
    r = d.match("L&T bags mega order")
    assert r.links[0].context and r.links[0].confidence == pytest.approx(M.CONTEXT_FACTOR)


def test_all_capitals_headlines_and_unknown_names(d):
    r = d.match("OIL INDIA SIGNS PACT WITH ONGC")
    assert r.entity_ids == ["co:ONGC"] and r.ambiguous[0].reason == "written in capitals"      # not read as "oil" and "India"
    r = d.match("Acme Widgets Ltd raises Rs 200 crore in QIP")
    assert r.entity_ids == [] and "Acme Widgets Ltd" in r.unresolved
    assert ids(d, "Gujarat Gas volumes rise as industrial demand recovers") == set()               # "Gas" inside a name nothing knows
    assert ids(d, "Gold loan companies lead rally in financial stocks") == set()


def test_the_300_headline_fixture(d):
    rows = read_fixture("headlines_300.txt")
    assert len(rows) >= 300
    s = score(d, rows)
    assert s["by"]["exact"] >= 0.95 and s["n"]["exact"] >= 400            # the spec: exact-match precision at least 0.95
    assert s["precision"] >= 0.95 and s["recall"] >= 0.9
    assert sum(1 for _, exp in rows if not exp) >= 12                      # lines where nothing should link are part of the proof


def test_the_held_out_headlines(d):
    s = score(d, read_fixture("headlines_heldout.txt"))
    assert s["precision"] >= 0.95 and s["recall"] >= 0.9 and s["by"]["exact"] >= 0.95


def test_the_guardrail_keeps_only_ids_the_matcher_offered(d):
    r = d.match("ITC to rule on chip imports next week; Infosys gains")
    assert set(r.candidate_ids) == {"co:INFY", "co:ITC", "body:usitc"}
    keep, dropped = M.only_candidates(["co:ITC", "co:RELIANCE", "co:INFY", "co:ITC"], r)
    assert keep == ["co:ITC", "co:INFY"] and dropped == ["co:RELIANCE", "co:ITC"]
    ms = r.mentions(source_ref="https://example.com/a")
    assert [(m.text, m.reason) for m in ms] == [("ITC", "ambiguous")] and set(ms[0].candidates) == {"co:ITC", "body:usitc"}


def test_lookup_of_a_name_on_its_own(d):
    assert d.lookup("tata consultancy services").entity_id == "co:TCS"
    assert d.lookup("india meteorological department").entity_id == "body:imd"
    f = d.lookup("hindustan unilver")
    assert f.entity_id == "co:HINDUNILVR" and f.method == "fuzzy"
    assert d.lookup("trinamool congress") is None


# ------------------------------------------------------------------------------------------------ NSE renames
def test_nse_rename_files_keep_old_names_and_symbols():
    rn, sc = E.parse_name_changes(NAMES), E.parse_symbol_changes(SYMBOLS)
    assert {"symbol": "ETERNAL", "old": "Zomato Limited", "new": "ETERNAL LIMITED", "date": "2025-04-09"} in rn
    assert any(x["old"] == "TATAMOTORS" and x["new"] == "TMPV" for x in sc)
    with pytest.raises(ValueError):
        E.parse_name_changes("no,header\n1,2")
    b = E.build(UNIVERSE, renames=rn, symbol_changes=sc)
    d2 = M.Dictionary(b.aliases, b.entities)
    assert ids(d2, "Gujarat Gas volumes rise as industrial demand recovers") == {"co:GUJENERGY"}     # renamed Gujarat Energy, July 2026
    old = [a for a in b.by_entity()["co:TMPV"] if a.source == "exchange"]
    assert any(a.text == "TATAMOTORS" and a.case for a in old)
    assert score(d2, read_fixture("headlines_300.txt"))["by"]["exact"] >= 0.95


# ------------------------------------------------------------------------------------------------ GDELT
def test_gdelt_organisation_names_from_india_stories():
    ms = E.gdelt_org_mentions(GKG)
    names = {m.text for m in ms}
    assert "india meteorological department" in names and all(m.kind_hint == "organisation" and m.source_ref.startswith("http") for m in ms)
    assert ms == sorted(ms, key=lambda m: -m.weight)
    assert len(E.gdelt_org_mentions(GKG, about=("US",))) != len(ms)
    every = E.gdelt_org_mentions(GKG, about=())
    assert len(every) > len(ms)


# ------------------------------------------------------------------------------------------------ Wikidata
def test_wikidata_queries_and_answers():
    assert "wdt:P946" in W.qid_query("P946", ["INE002A01018"]) and '"INE002A01018"' in W.qid_query("P946", ["INE002A01018"])
    assert '"Red Sea"@en' in W.wiki_query(["Red Sea"]) and 'Say \\"hi\\"' in W.wiki_query(['Say "hi"'])
    assert W.parse_qids(WD["isin"]) == {"INE002A01018": "Q908931", "INE154A01025": "Q1655008"}     # Titan's and Infosys's ISINs found nothing
    assert W.parse_qids(WD["iso2"])["IN"] == "Q668"
    assert W.parse_qids({"results": {"bindings": [{"item": {"value": "http://www.wikidata.org/entity/Q1"}, "code": {"value": "X"}},
                                                  {"item": {"value": "http://www.wikidata.org/entity/Q2"}, "code": {"value": "X"}}]}}) == {}
    lk = W.lookups([{"id": "co:RELIANCE", "codes": {"isin": "INE002A01018"}}, {"id": "cty:IN", "codes": {"iso2": "IN"}, "wiki": "India"},
                    {"id": "cb:rbi", "codes": {}, "wiki": "Reserve Bank of India"}])
    assert lk == {"P946": {"INE002A01018": "co:RELIANCE"}, "P297": {"IN": "cty:IN"}, "wiki": {"Reserve Bank of India": "cb:rbi"}}
    titan = {"id": "co:TITAN", "codes": {"isin": "INE280A01028", "nse": "TITAN"}}
    assert W.choices(titan) == [("NSE", "TITAN"), ("P946", "INE280A01028")]           # the NSE symbol first, then the ISIN
    assert W.lookups([titan], 1) == {"P946": {"INE280A01028": "co:TITAN"}} and W.lookups([titan], 2) == {}
    q = W.ticker_query(["TITAN"])
    assert "ps:P414 wd:Q638740" in q and "pq:P249" in q and '"TITAN"' in q


def test_wikidata_names_become_aliases_or_candidates_by_rule():
    labels = W.parse_labels(WD["labels"])
    rel = {(a.text, a.lang): a.status for a in W.label_aliases("co:RELIANCE", "company", labels["Q908931"], {E.norm("Reliance Industries")}, {})}
    assert rel[("Reliance", "en")] == "candidate"                         # one English word: an editor decides
    assert ("Reliance Industries", "en") not in rel                       # already in the dictionary
    assert any(lang == "hi" and st == "active" for (_, lang), st in rel.items())
    us = {(a.text, a.lang): a.status for a in W.label_aliases("cty:US", "country", labels["Q30"], set(), {"usa": {"cty:US"}})}
    assert us.get(("States", "en")) == "candidate"                       # "the States": "the" dropped, one word, a candidate
    red = {(a.text, a.lang): a.status for a in W.label_aliases("place:red-sea", "place", labels["Q23406"], {"red sea"}, {})}
    assert red[("Arabian Gulf", "en")] == "candidate"                     # an "also known as" in Latin letters is never active on its own
    clash = W.label_aliases("cty:IN", "country", [("Hindustan", "en", True), ("हिंदुस्तान", "hi", True)], set(), {"हिंदुस्तान": {"co:HINDUNILVR"}})
    assert [a.status for a in clash] == ["candidate", "candidate"]


# ------------------------------------------------------------------------------------------------ the job in the registry
def test_the_world_entities_job_is_registered_with_a_deadline():
    job = next(j for j in build_jobs() if j.name == "world-entities")
    assert job.args[:1] == ("refresh-world-entities",) and "--max-minutes" in job.args
    mm = float(job.args[job.args.index("--max-minutes") + 1])
    assert job.max_runtime_min - mm >= 3 and LIMIT_POLICY["world-entities"].startswith("deadline:")
    assert any(w.window == "NIGHT" for w in job.windows)


# ------------------------------------------------------------------------------------------------ the database
async def _clean(pool):
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM unresolved_mentions")
        await conn.execute("DELETE FROM entity_aliases")
        await conn.execute("DELETE FROM entities")
        await conn.execute("DELETE FROM world_meta")
    M.forget()


@pytest.mark.asyncio
async def test_seed_sync_writes_the_curated_part_once(store):  # noqa: F811
    await _clean(store.pool)
    n = await E.sync_seed(store.pool)
    assert n > 400
    assert await E.sync_seed(store.pool) == 0          # nothing changed: the start does not write again
    async with store.pool.acquire() as conn:
        assert 20 <= await conn.fetchval("SELECT count(*) FROM world_drivers WHERE status = 'active'") <= 30
        assert 40 <= await conn.fetchval("SELECT count(*) FROM event_types WHERE status = 'active'") <= 80
        assert await conn.fetchval("SELECT count(*) FROM entities WHERE kind = 'company' AND id LIKE 'co:%'") == 0
        assert await conn.fetchval("SELECT name FROM entities WHERE id = 'cb:rbi'") == "Reserve Bank of India"
        assert (await conn.fetchval("SELECT value FROM world_meta WHERE key = 'seed_version'")).startswith(D.VERSION)


@pytest.mark.asyncio
async def test_refresh_rebuilds_from_tables_and_keeps_the_editors_choices(ingested):  # noqa: F811
    pool = ingested.pool
    await _clean(pool)
    first = await E.refresh(pool)
    assert first["companies"] > 5000 and first["entities"] > 5000
    async with pool.acquire() as conn:
        rel = await conn.fetchrow("SELECT * FROM entities WHERE id = 'co:RELIANCE'")
        assert rel["kind"] == "company" and json.loads(rel["codes"])["nse"]
        await conn.execute("INSERT INTO entity_aliases (entity_id, alias, norm, lang, source, status) VALUES ('co:RELIANCE', 'RIL Jio', 'ril jio', 'en', 'editor', 'active')")
        await conn.execute("INSERT INTO entity_aliases (entity_id, alias, norm, lang, source, status) VALUES ('co:RELIANCE', 'Reliance', 'reliance', 'hi', 'wikidata', 'candidate')")
        aid = await conn.fetchval("SELECT id FROM entity_aliases WHERE entity_id = 'co:INFY' AND norm = 'infosys' AND lang = 'en'")
        await conn.execute("UPDATE entity_aliases SET status = 'rejected', reviewed_at = now() WHERE id = $1", aid)
        await conn.execute("INSERT INTO entities (id, kind, name, source) VALUES ('co:GONEX', 'company', 'Gone Ltd', 'companies')")
    second = await E.refresh(pool)
    assert second["retired"] >= 1
    async with pool.acquire() as conn:
        assert await conn.fetchval("SELECT status FROM entity_aliases WHERE norm = 'ril jio'") == "active"
        assert await conn.fetchval("SELECT status FROM entity_aliases WHERE norm = 'reliance' AND lang = 'hi'") == "candidate"
        assert await conn.fetchval("SELECT status FROM entity_aliases WHERE id = $1", aid) == "rejected"
        assert await conn.fetchval("SELECT status FROM entities WHERE id = 'co:GONEX'") == "retired"
    d = await M.load(pool, force=True)
    assert set(d.match("RIL Jio adds users").entity_ids) == {"co:RELIANCE"}
    assert "co:INFY" not in d.match("Infosys raises guidance").entity_ids      # the rejected alias is not used
    await M.link_and_log(pool, "Acme Widgets Ltd raises Rs 200 crore in QIP", source_ref="https://example.com/x")
    res = await M.link_and_log(pool, "ITC to rule on chip imports next week", source_ref="https://example.com/y")
    async with pool.acquire() as conn:
        rows = {r["mention"]: dict(r) for r in await conn.fetch("SELECT * FROM unresolved_mentions")}
    assert rows["Acme Widgets Ltd"]["reason"] == "unmatched" and rows["ITC"]["reason"] == "ambiguous" and res.ambiguous


@pytest.mark.asyncio
async def test_the_unresolved_log_counts_and_merges_extractors(store):  # noqa: F811
    await _clean(store.pool)
    m = [E.Mention("Acme Widgets", example="Acme Widgets raises funds"), E.Mention("acme widgets", weight=3)]
    assert await E.log_mentions(store.pool, m, "matcher") == 1
    await E.log_mentions(store.pool, [E.Mention("Acme  Widgets", kind_hint="organisation")], "ner")
    async with store.pool.acquire() as conn:
        r = await conn.fetchrow("SELECT * FROM unresolved_mentions WHERE norm = 'acme widgets'")
    assert r["count"] == 5 and set(r["extractors"]) == {"matcher", "ner"} and r["kind_hint"] == "organisation"
    assert r["first_seen"] <= r["last_seen"] and r["example"] == "Acme Widgets raises funds"
    assert await E.log_mentions(store.pool, [E.Mention("x")], "matcher") == 0      # too short to be a name


def FROZEN():                       # noqa: N802  a clock that never reaches the deadline, so a slow machine runs every step
    return 0.0


def test_isins_come_from_the_exchange_and_must_check_out():
    assert E.valid_isin("INE002A01018") and E.valid_isin("INE154A01025") and E.valid_isin("US0378331005")
    assert not E.valid_isin("INE000000A01") and not E.valid_isin("INE002A01019") and not E.valid_isin(None) and not E.valid_isin("ine002a01018")
    exchange = [{"symbol": "RELIANCE", "isin": "INE002A01018"}, {"symbol": "RELIANCE", "isin": "INE002A08534"}, {"symbol": "ITC", "isin": "INE000000A01"}]
    classification = [{"symbol": "RELIANCE", "isin": "INE000000A01"},       # a made-up code another test left (CI shard 0, 7 Dec 2026)
                      {"symbol": "ITC", "isin": "INE154A01025"}, {"symbol": "TITAN", "isin": None}]
    assert E.pick_isins(exchange, classification) == {"RELIANCE": "INE002A01018", "ITC": "INE154A01025"}


def _zip(text):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("20261206233000.gkg.csv", text)
    return buf.getvalue()


def _job_http(seen, nse=200, wd=200):
    zipped = _zip(GKG)

    def handle(req: httpx.Request) -> httpx.Response:
        seen.append(req)
        host, url = req.url.host, str(req.url)
        if host == "nsearchives.nseindia.com":
            if nse != 200:
                return httpx.Response(nse, text="refused")
            return httpx.Response(200, text=NAMES if "namechange" in url else SYMBOLS)
        if host == "query.wikidata.org":
            if wd != 200:
                return httpx.Response(wd, text="busy")
            q = req.url.params.get("query", "")
            for key, part in (("wdt:P946", "isin"), ("wdt:P297", "iso2"), ("schema:about", "wiki"), ("rdfs:label", "labels")):
                if key in q:
                    return httpx.Response(200, json=WD[part])
            return httpx.Response(200, json={"results": {"bindings": []}})
        if host == "data.gdeltproject.org":
            if url.endswith("lastupdate.txt"):
                return httpx.Response(200, text="1 a http://data.gdeltproject.org/gdeltv2/20261206233000.export.CSV.zip\n2 b http://data.gdeltproject.org/gdeltv2/20261206233000.gkg.csv.zip\n")
            return httpx.Response(200, content=zipped)
        return httpx.Response(404, text="no route")
    return Http(client=httpx.AsyncClient(transport=httpx.MockTransport(handle)), gap_s=0, per_run=500)


@pytest.mark.asyncio
async def test_the_world_entities_job(ingested):  # noqa: F811
    store = ingested
    await _clean(store.pool)
    from finlit.world import register
    await register.sync(store.pool)
    async with store.pool.acquire() as conn:            # the ISINs come from Dhan's instrument file (and company_classification)
        await conn.execute("DELETE FROM dhan_instruments WHERE security_id LIKE 'wt-%'")
        await conn.executemany("INSERT INTO dhan_instruments (exch, security_id, symbol, isin, series) VALUES ('NSE', $1, $2, $3, 'EQ')",
                               [("wt-1", "RELIANCE", "INE002A01018"), ("wt-2", "ITC", "INE154A01025"), ("wt-3", "TITAN", "INE280A01028")])
    seen = []
    async with _job_http(seen) as http:
        r = await J.run(store, max_minutes=5, http=http, clock=FROZEN)
    assert r["status"] == "ok", r
    assert r["wikidata"]["qids"]["stopped"] == 0
    assert r["nse"]["names"] > 30 and r["refresh"]["entities"] > 5000
    assert r["wikidata"]["qids"]["found"] >= 6 and r["wikidata"]["labels"]["active"] > 20 and r["gdelt"]["logged"] > 20
    assert {q.url.host for q in seen} == {"nsearchives.nseindia.com", "query.wikidata.org", "data.gdeltproject.org"}
    assert all(q.url.scheme == "https" for q in seen)      # the manifest names http:// files; they are asked over https
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT qid FROM entities WHERE id = 'co:RELIANCE'") == "Q908931"
        assert await conn.fetchval("SELECT qid FROM entities WHERE id = 'cty:IN'") == "Q668"
        assert await conn.fetchval("SELECT qid FROM entities WHERE id = 'co:TITAN'") is None
        assert await conn.fetchval("SELECT qid_checked_at FROM entities WHERE id = 'co:TITAN'") is not None
        assert await conn.fetchval("SELECT status FROM entity_aliases WHERE entity_id = 'co:ITC' AND alias = 'Imperial Tobacco Company of India Limited'") == "candidate"
        assert await conn.fetchval("SELECT status FROM entity_aliases WHERE entity_id = 'co:RELIANCE' AND lang = 'hi' AND source = 'wikidata' LIMIT 1") == "active"
        assert await conn.fetchval("SELECT count(*) FROM entity_aliases WHERE entity_id = 'cb:rbi' AND source = 'wikidata' AND status = 'active'") >= 3
        assert await conn.fetchval("SELECT count(*) FROM entity_aliases WHERE entity_id = 'co:TMPV' AND source = 'exchange' AND alias = 'TATAMOTORS'") == 1
        h = {r["id"]: dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE id IN ('wikidata', 'nse-name-changes')")}
        assert h["wikidata"]["last_success_at"] and h["nse-name-changes"]["last_success_at"] and h["nse-name-changes"]["items_last"] > 30
        assert "india meteorological department" not in {r["norm"] for r in await conn.fetch("SELECT norm FROM unresolved_mentions")}   # known
        assert await conn.fetchval("SELECT 'gdelt' = ANY(extractors) FROM unresolved_mentions ORDER BY count DESC LIMIT 1")
    # a second night asks Wikidata nothing: every entity was looked up and read within 30 days
    seen.clear()
    async with _job_http(seen) as http:
        r = await J.run(store, max_minutes=5, http=http, clock=FROZEN)
    assert r["status"] == "ok" and not any(q.url.host == "query.wikidata.org" for q in seen) and r["wikidata"]["labels"]["entities"] == 0
    # NSE and Wikidata refusing: recorded on their rows; the refresh still runs; the stored rename files still give old names
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE entities SET wikidata_at = NULL WHERE qid IS NOT NULL")
    seen.clear()
    async with _job_http(seen, nse=403, wd=503) as http:
        r = await J.run(store, max_minutes=5, http=http, clock=FROZEN)
    assert r["status"] == "partial" and r["nse"]["status"] == "failed" and r["wikidata"]["status"] == "failed" and "error" not in r
    async with store.pool.acquire() as conn:
        h = {r["id"]: dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE id IN ('wikidata', 'nse-name-changes')")}
        assert "403" in h["nse-name-changes"]["last_error"] and "503" in h["wikidata"]["last_error"]
        assert await conn.fetchval("SELECT count(*) FROM entity_aliases WHERE entity_id = 'co:TMPV' AND source = 'exchange' AND alias = 'TATAMOTORS'") == 1
    # past the deadline nothing outside is asked after the refresh
    seen.clear()
    ticks = iter([0.0] + [10_000.0] * 50)
    async with _job_http(seen) as http:
        r = await J.run(store, max_minutes=1, http=http, clock=lambda: next(ticks))
    assert r["wikidata"]["status"] == "not reached" and r["gdelt"]["status"] == "not reached"
    assert {q.url.host for q in seen} == {"nsearchives.nseindia.com"}


# ------------------------------------------------------------------------------------------------ the Console routes
async def _mfa_admin(app, email):  # noqa: F811
    c = await make_admin(app, email)
    secret = (await c.post("/api/me/mfa/setup")).json()["secret"]
    assert (await c.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return c


@pytest.mark.asyncio
async def test_the_console_world_names_routes(app, anon):  # noqa: F811
    store = app.state.store
    await _clean(store.pool)
    await E.refresh(store.pool)
    await E.log_mentions(store.pool, [E.Mention("Acme Widgets Ltd", example="Acme Widgets Ltd raises Rs 200 crore", weight=4),
                                      E.Mention("Nalco Ltd", weight=2), E.Mention("ITC", reason="ambiguous", candidates=("co:ITC", "body:usitc"))], "matcher")
    member = await signed_in(app, "world-names-member@example.com")
    for c in (anon, member):
        assert (await c.get("/api/world/admin/entities")).status_code in (401, 403)
        assert (await c.post("/api/world/admin/entities/co:LT/aliases", json={"alias": "Larsen"})).status_code in (401, 403)
        assert (await c.get("/api/world/admin/mentions")).status_code in (401, 403)
    admin = await _mfa_admin(app, "world-names@example.com")

    v = (await admin.get("/api/world/admin/entities", params={"q": "Titan"})).json()
    assert v["counts"]["entities"] > 5000 and v["counts"]["drivers"] >= 20 and v["counts"]["mentions"]["open"] == 3
    assert v["entities"][0]["id"] == "co:TITAN" and any(a["alias"] == "Titan" and a["context"] for a in v["entities"][0]["aliases"])
    v = (await admin.get("/api/world/admin/entities", params={"q": "tanishq"})).json()
    assert [e["id"] for e in v["entities"]] == ["co:TITAN"]                     # found by an alias
    v = (await admin.get("/api/world/admin/entities", params={"kind": "central_bank"})).json()
    assert v["entities"] and all(e["kind"] == "central_bank" for e in v["entities"])

    r = await admin.post("/api/world/admin/entities/co:LT/aliases", json={"alias": "Larsen", "context": ["order", "contract"], "note": "short form"})
    assert r.status_code == 200 and r.json()["alias"]["source"] == "editor" and r.json()["alias"]["context"] == ["order", "contract"]
    assert (await admin.post("/api/world/admin/entities/co:NOPE/aliases", json={"alias": "Nope"})).status_code == 404
    assert (await admin.post("/api/world/admin/entities/co:LT/aliases", json={"alias": "&&"})).status_code == 400
    m = (await admin.post("/api/world/admin/entities/match", json={"text": "Larsen wins contract in Qatar"})).json()
    assert {x["entityId"] for x in m["links"]} == {"co:LT", "cty:QA"}

    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO entity_aliases (entity_id, alias, norm, lang, source, status) VALUES ('co:RELIANCE', 'Reliance', 'reliance', 'en', 'wikidata', 'candidate') "
                           "ON CONFLICT (entity_id, norm, lang) DO UPDATE SET status = 'candidate', source = 'wikidata'")
    q = (await admin.get("/api/world/admin/aliases", params={"status": "candidate"})).json()
    cand = next(a for a in q["aliases"] if a["entityId"] == "co:RELIANCE")
    assert cand["entityName"] and q["total"] >= 1
    r = await admin.put(f"/api/world/admin/aliases/{cand['id']}", json={"status": "rejected", "note": "too short on its own"})
    assert r.status_code == 200 and r.json()["alias"]["status"] == "rejected" and r.json()["alias"]["reviewedAt"]
    assert (await admin.put("/api/world/admin/aliases/999999999", json={"status": "active"})).status_code == 404
    assert (await admin.put(f"/api/world/admin/aliases/{cand['id']}", json={"status": "maybe"})).status_code == 422

    ms = (await admin.get("/api/world/admin/mentions")).json()
    assert [x["mention"] for x in ms["mentions"]][:2] == ["Acme Widgets Ltd", "Nalco Ltd"] and ms["total"] == 3
    acme, nalco = ms["mentions"][0], ms["mentions"][1]
    r = await admin.post(f"/api/world/admin/mentions/{acme['id']}/dismiss", json={"note": "not a listed company"})
    assert r.json()["mention"]["status"] == "dismissed"
    r = await admin.post(f"/api/world/admin/mentions/{nalco['id']}/link", json={"entityId": "co:NATIONALUM"})
    assert r.json()["mention"]["status"] == "linked" and r.json()["alias"]["entityId"] == "co:NATIONALUM" and r.json()["alias"]["status"] == "active"
    assert (await admin.post(f"/api/world/admin/mentions/{nalco['id']}/link", json={"entityId": "co:NOPE"})).status_code == 404
    m = (await admin.post("/api/world/admin/entities/match", json={"text": "Nalco Ltd raises output"})).json()
    assert [x["entityId"] for x in m["links"]] == ["co:NATIONALUM"]
    assert (await admin.get("/api/world/admin/mentions", params={"status": "linked"})).json()["total"] == 1

    t = (await admin.get("/api/world/admin/taxonomy")).json()
    assert len(t["drivers"]) == len(D.DRIVERS) and len(t["eventTypes"]) == len(D.EVENT_TYPES)

    async with store.pool.acquire() as conn:
        acts = {r["action"] for r in await conn.fetch("SELECT action FROM audit_events WHERE action LIKE 'world_alias%' OR action LIKE 'world_mention%'")}
    assert {"world_alias_add", "world_alias_review", "world_mention_dismiss", "world_mention_link"} <= acts
