"""Task #764 (docs/finlit-ai/PLAN.md A5, 18 Dec 2026): live numbers in the deep reports, and old section versions kept to the last few.

1. The marks (learn/figures.py): every price-moved figure of the five deep reports (market values, shares, P/E, P/B, dividend yields, returns, the
   group's sums, medians and counts, the date) is a mark the fill can read; filled with the fact file's own figures each one reads exactly as written,
   so the reports say today what they said when they were written; a figure the night does not hold keeps its written text and says so.
2. The flow: the nightly sync works out the figures from the stored scores (doc_figures), keeps the marks in doc_section (a price move never makes a
   new version), and writes FinLit AI's chunks and pieces with the filled figures; the page (api.stored_doc) fills from the same row.
3. The versions (learn/versions.py): old versions are measured every night; while the switch is on they are copied (gzip NDJSON, SHA-256 checked
   after reading the copy back) and only then removed; the newest five, one a quarter and the last 30 days stay; a batch can be written back.
"""

import gzip
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from finlit.learn import content, figures, loader, pack, sanitize, tree, versions
from finlit.learn import api as learn_api
from test_auth import anon, make_admin, new_client  # noqa: F401
from test_auth import app  # noqa: F401  (fixture)
from test_integration import ingested, store  # noqa: F401
from test_learn_640 import _seed

pg = pytest.mark.integration
ROOT = Path(__file__).resolve().parents[2]
BANKS = "A-I-financial-services--banks"
PILOT = ("A-I-financial-services--banks", "A-I-construction-materials--cement-cement-products", "A-I-information-technology--it-software",
         "A-I-healthcare--pharmaceuticals-biotechnology", "A-I-automobile-and-auto-components--automobiles")
FIGS = {"as_of": "2026-12-18", "group": {"median_pe": 10.04, "rose_1y": 25, "median_return_1y": -1.25},
        "companies": {"HDFCBANK": {"pe": 17.06, "market_cap": 1350000.4, "return_1y": 9.44, "share_of_value_pct": 21.9},
                      "SBIN": {"pe": None, "market_cap": 950000.0, "return_1y": -3.0}}}


def _report(doc_id):
    return json.loads((pack.DEEP / f"{doc_id}.json").read_text())


def _facts(doc_id):
    rep = _report(doc_id)
    return json.loads((ROOT / rep["facts"].split("finlit-platform/")[-1]).read_text())


def _facts_figs(doc_id):
    f = _facts(doc_id)
    return {"as_of": f["as_of"], "group": figures.group_of(f["companies"]), "companies": figures.companies_of(f["companies"])}


def _html_of(rep):
    for s in rep["sections"]:
        yield s["key"], (s.get("lead") or "") + "\n" + (s.get("body_html") or "")


# ---------------------------------------------------------------------------------------------------- 1. the marks
def test_a_figure_is_written_as_the_reports_write_it():
    w = figures.written
    assert w(1348510.4, "0g") == "13,48,510" and w(6161308, "0g") == "61,61,308" and w(999, "0g") == "999"
    assert w(16.84, "1") == "16.8" and w(-10.84, "1") == "10.8"                  # no sign: the words around it say which way
    assert w(9.44, "1s") == "+9.4" and w(-10.84, "1s") == "−10.8" and w(0.04, "1s") == "0.0"
    assert w(6261308, "2l") == "62.61" and w(1234.5, "2") == "1234.50"
    with pytest.raises(ValueError):
        figures.spec_of("x1")
    assert figures.day("2026-12-17") == "17 Dec 2026" and figures.day(None) == ""


def test_only_marks_the_fill_can_read_pass_the_key_check():
    good = ("c:HDFCBANK:pe:1", "c:M&M:market_cap:0g", "c:BAJAJ-AUTO:return_1y:1s", "a:median_pe:1", "a:total_value_cr:2l", "d",
            "w:c:HDFCBANK:return_1y:rose/fell", "w:a:median_return_1y:rise/fall")
    bad = ("c:HDFCBANK:roe:1", "c:HDFCBANK:pe", "a:median_roe:1", "a:median_pe:x", "w:c:HDFCBANK:return_1y:rose", "x:1", "c:HDFC BANK:pe:1",
           "c:HDFCBANK:pe:1\"><script>", "", "dd")
    assert all(figures.check_key(k) for k in good)
    assert not any(figures.check_key(k) for k in bad)


def test_the_fill_writes_the_nights_figure_and_keeps_the_written_one_it_does_not_hold():
    h = ('<p>HDFC Bank trades at <span class="lv" data-lv="c:HDFCBANK:pe:1">16.8</span>× and is worth ₹<span class="lv" data-lv="c:HDFCBANK:market_cap:0g">'
         '13,48,510</span> Cr; its shares <span class="lv" data-lv="w:c:HDFCBANK:return_1y:rose/fell">fell</span> '
         '<span class="lv" data-lv="c:HDFCBANK:return_1y:1">2.0</span>%. SBI at <span class="lv" data-lv="c:SBIN:pe:1">11.2</span>×, '
         'ICICI at <span class="lv" data-lv="c:ICICIBANK:pe:1">18.0</span>×; median <span class="lv" data-lv="a:median_pe:1">9.2</span>× on '
         '<span class="lv" data-lv="d">17 Dec 2026</span>.</p>')
    got = figures.fill(h, FIGS, "2026-12-17")
    plain = re.sub(r"<[^>]+>", "", got)
    assert plain == "HDFC Bank trades at 17.1× and is worth ₹13,50,000 Cr; its shares rose 9.4%. SBI at 11.2×, ICICI at 18.0×; median 10.0× on 18 Dec 2026."
    assert got.count('class="lv lv-old" title="As written on 17 Dec 2026"') == 2          # SBI's P/E is not held that night, ICICI is not in it
    assert got.count("FinLit data (the screener") == 6 and "18 Dec 2026" in got and "data-lv" not in got
    none = figures.fill(h, None, "2026-12-17")                                               # no figures at all: the text as written, every mark old
    assert re.sub(r"<[^>]+>", "", none) == re.sub(r"<[^>]+>", "", h) and none.count("lv-old") == 8
    assert figures.fill("<p>no marks</p>", FIGS) == "<p>no marks</p>"
    bad = '<span class="lv" data-lv="c:HDFCBANK:pe:z">16.8</span>'                            # a mark the fill cannot read keeps its text
    assert "16.8" in figures.fill(bad, FIGS) and "lv-old" in figures.fill(bad, FIGS)


def test_the_group_figures_are_the_fact_files_own():
    for doc_id in PILOT:
        f = _facts(doc_id)
        g = figures.group_of(f["companies"])
        for k, v in f["aggregate"].items():
            if k in figures.GROUP:
                assert g[k] == v, (doc_id, k, g[k], v)
        mine = figures.companies_of(f["companies"])
        assert all(mine[c["symbol"]]["share_of_value_pct"] == c["share_of_value_pct"] for c in f["companies"] if c["market_cap"] is not None), doc_id
        assert all(mine[c["symbol"]]["share_of_value_pct"] is None for c in f["companies"] if c["market_cap"] is None)   # unknown, never 0


@pytest.mark.parametrize("doc_id", PILOT)
def test_every_mark_of_a_deep_report_reads_as_written_with_its_fact_files_figures(doc_id):
    rep, figs = _report(doc_id), _facts_figs(doc_id)
    n = 0
    for key, h in _html_of(rep):
        for k, was in figures.marks(h):
            n += 1
            assert figures.check_key(k), (doc_id, key, k)
            assert figures.text_for(k, figs) == was, (doc_id, key, k, was, figures.text_for(k, figs))
        assert "lv-old" not in figures.fill(h, figs, rep.get("as_of")), (doc_id, key)
        assert 'data-lv="' not in figures.fill(h, figs), (doc_id, key)
    assert n >= 150, (doc_id, n)
    marked = {figures.key_parts(k)[0] for _, h in _html_of(rep) for k, _ in figures.marks(h)}
    assert marked >= {"c", "a", "d"}, (doc_id, marked)


@pytest.mark.parametrize("doc_id", PILOT)
def test_the_stored_deep_report_keeps_its_marks_and_the_published_one_holds_nothing(doc_id):
    doc = content.stored(doc_id, "full")
    assert figures.has_marks(doc)
    n = sum(len(figures.marks((s.get("lead") or "") + (s.get("body_html") or ""))) for s in doc["sections"])
    assert n == sum(len(figures.marks(h)) for _, h in _html_of(_report(doc_id)))
    got, issues = loader.checked(content.stored(doc_id, "full"))
    assert not [s["key"] for s in got["sections"] if s.get("held")] and not [i for i in issues if i.level == "error"]


def test_the_cleaner_keeps_a_figure_mark_and_drops_a_bad_one():
    assert 'data-lv="c:M&amp;M:pe:1"' in sanitize.clean('<span class="lv" data-lv="c:M&amp;M:pe:1">29.1</span>') \
        or 'data-lv="c:M&M:pe:1"' in sanitize.clean('<span class="lv" data-lv="c:M&amp;M:pe:1">29.1</span>')
    for evil in ('<span data-lv="x y">1</span>', '<span data-lv="&quot;onmouseover=alert(1)">1</span>', '<span data-lv="<b>">1</span>'):
        assert "data-lv" not in sanitize.clean(evil)
    assert "data-lv" not in sanitize.clean('<a href="/x" data-lv="d">x</a>')                 # a span's attribute only


# ---------------------------------------------------------------------------------------------------- 2. the flow, live
async def _scores(conn, rows):
    for sym, name, cap, pe, ret in rows:
        await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name", sym, name)
        await conn.execute("""INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version)
                              VALUES ($1, 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 'test', 1)
                              ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry""", sym)
        await conn.execute("""INSERT INTO scores (symbol, statement, model, name, market_cap, pe, pb, dividend_yield, return_1y, metrics, updated_at)
                              VALUES ($1, 'consolidated', 'v1', $2, $3, $4, 2.1, 1.1, $5, '{"ret_3m": 4.2, "ret_6m": -1.5, "pct_from_high": -8.0}'::jsonb,
                                      '2026-12-18 10:00+00')
                              ON CONFLICT (symbol, statement, model) DO UPDATE SET market_cap = EXCLUDED.market_cap, pe = EXCLUDED.pe,
                              return_1y = EXCLUDED.return_1y, updated_at = EXCLUDED.updated_at""", sym, name, cap, pe, ret)
        # task #766: the night's P/E is the market value over the last four quarters' profit attributable to shareholders, read from the stored
        # financials; the four quarters here add up to the profit that gives the stored P/E, so both read the same
        ttm = round(cap / pe, 2) if pe else None
        q = [20000.0, 20000.0, 20000.0, round(ttm - 60000.0, 2)] if ttm else []
        body = json.dumps({"quarterly": {"pl": {"periods": ["Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"], "rows": {"net_profit": q}}}})
        await conn.execute("""INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'financials', $2, 'e766', now())
                              ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body""", sym, body)


@pg
async def test_the_sync_keeps_the_marks_and_fills_finlit_ais_text_and_a_price_move_makes_no_new_version(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_figures")
        await conn.execute("DELETE FROM company_classification WHERE industry = 'Banks'")
        # the figures' date is the day these two companies' prices last traded (listing_quotes.traded_at, task #869): a quote another test left
        # for them (traded 2026-10-30 in a CI shard) dated the figures 30 Oct; this test sets its own, none, so the date is the scores' date
        await conn.execute("DELETE FROM listing_quotes WHERE symbol IN ('HDFCBANK', 'ICICIBANK')")
        await _scores(conn, [("HDFCBANK", "HDFC Bank Ltd", 1400000, 17.06, 12.3), ("ICICIBANK", "ICICI Bank Ltd", 900000, 18.4, -4.6)])
    got = await _seed(store)
    assert got["figures"] >= 1 and got["held"] == 0
    async with store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT industry, as_of, figures FROM doc_figures WHERE doc_id = $1", BANKS)
        figs = json.loads(row["figures"])
        assert row["industry"] == "Banks" and str(row["as_of"]) == "2026-12-18" and set(figs["companies"]) == {"HDFCBANK", "ICICIBANK"}
        assert figs["group"]["companies"] == 2 and figs["companies"]["HDFCBANK"]["pe"] == 17.06 and figs["companies"]["HDFCBANK"]["ret_3m"] == 4.2
        assert figs["companies"]["HDFCBANK"]["pe_ttm"] == 17.06 and figs["group"]["with_pe_ttm"] == 2      # task #766: the report's P/E basis
        assert figs["companies"]["HDFCBANK"]["share_of_value_pct"] == 60.9
        # the stored text keeps the marks with the written figures
        body = await conn.fetchval("SELECT body_html FROM doc_section WHERE doc_id = $1 AND view = 'full' AND section_key = 'val' AND is_current", BANKS)
        assert 'data-lv="c:HDFCBANK:pe_ttm:1">' in body
        before = await conn.fetchval("SELECT count(*) FROM doc_section WHERE doc_id = $1 AND view = 'full'", BANKS)
        # FinLit AI reads the filled text: the night's P/E, no marks, nothing of the written one where the night has a figure
        chunk = await conn.fetchval("SELECT string_agg(text, ' ') FROM ai_chunk WHERE doc_id = $1 AND view = 'full'", BANKS)
        piece = await conn.fetchval("SELECT string_agg(text, ' ') FROM ai_piece WHERE doc_id = $1 AND view = 'full'", BANKS)
        for t in (chunk, piece):
            assert "data-lv" not in t and "17.1" in t
        # prices move: the figures change, the sections do not
        await conn.execute("UPDATE scores SET pe = 19.94, market_cap = 1636342.2, updated_at = '2026-12-19 10:00+00' WHERE symbol = 'HDFCBANK'")
    await loader.sync(store.pool, force=True)
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT count(*) FROM doc_section WHERE doc_id = $1 AND view = 'full'", BANKS) == before
        figs = json.loads(await conn.fetchval("SELECT figures FROM doc_figures WHERE doc_id = $1", BANKS))
        assert figs["companies"]["HDFCBANK"]["pe"] == 19.94 and figs["companies"]["HDFCBANK"]["pe_ttm"] == 19.94 and figs["as_of"] == "2026-12-19"
        chunk = await conn.fetchval("SELECT string_agg(text, ' ') FROM ai_chunk WHERE doc_id = $1 AND view = 'full'", BANKS)
        assert "19.9" in chunk
        # an industry FinLit holds no scored company of: no row, the written figures stay
        assert await conn.fetchval("SELECT count(*) FROM doc_figures WHERE doc_id = 'A-I-information-technology--it-software'") == 0
        await conn.execute("DELETE FROM company_classification WHERE industry = 'Banks' AND symbol = 'ICICIBANK'")
        await conn.execute("DELETE FROM snapshots WHERE etag = 'e766'")


@pg
async def test_the_page_fills_the_marks_from_the_nights_figures(app):  # noqa: F811
    st = app.state.store
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_figures")
        await _scores(conn, [("HDFCBANK", "HDFC Bank Ltd", 1400000, 17.06, 12.3)])
    await _seed(st)
    slug = tree.by_id()[BANKS]["slug"]
    async with new_client(app) as out:
        r = await out.get("/api/learn/doc", params={"path": slug, "view": "full"})
        assert r.status_code == 200
        secs = {s["key"]: s for s in r.json()["sections"]}
        free = secs["overview"]["body_html"] + secs["overview"]["lead"]
        assert "data-lv" not in free and 'class="lv"' in free and "FinLit data (the screener" in free
        assert "lv-old" in free                         # the companies the night does not hold keep their written figures, dated
        assert "data-lv" not in json.dumps(r.json())    # no mark reaches a reader, locked or not
    async with st.pool.acquire() as conn:
        doc = await learn_api.stored_doc(conn, BANKS, "full")
        assert "17.1" in json.dumps(doc) and "data-lv" not in json.dumps(doc)
        await conn.execute("DELETE FROM doc_figures")                    # no row: every mark as written, nothing fails
        doc = await learn_api.stored_doc(conn, BANKS, "full")
        assert "data-lv" not in json.dumps(doc) and "As written on" in json.dumps(doc)
        await conn.execute("DELETE FROM snapshots WHERE etag = 'e766'")


# ---------------------------------------------------------------------------------------------------- 3. the versions
def _one_quarter(*days_ago: int) -> bool:
    """Are these days before now all in one calendar quarter (in the database's UTC)?"""
    days = [datetime.now(timezone.utc) - timedelta(days=d) for d in days_ago]
    return len({(d.year, (d.month - 1) // 3) for d in days}) == 1


async def _versions(conn, key, n, days_old):
    """n old versions of one test section, version 1 oldest; returns the current one's version."""
    await conn.execute("DELETE FROM doc_section WHERE doc_id = $1 AND view = 'full' AND section_key = $2", BANKS, key)
    now = datetime.now(timezone.utc)
    for v in range(1, n + 1):
        await conn.execute("""INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, answer_line, body_html,
                                                       blocks, as_of, is_current)
                              VALUES ($1, 'full', $2, $3, 99, 'T', 'primer', 'paid', 'lead', $4, '[{"id": "b"}]'::jsonb, $5, $6)""",
                           BANKS, key, v, f"<p>version {v} é ₹</p>", now - timedelta(days=days_old[v - 1]), v == n)
    return n


@pg
async def test_the_versions_are_measured_copied_checked_removed_and_restored(store):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_section_archive")
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'learn_version_trim'")
        # ten versions: 1 to 6 in one quarter over a year ago, 7 to 10 in the last days (10 is current)
        old = next(d for d in range(395, 402) if _one_quarter(d + 5, d))       # six days in a row never cross two quarters' ends
        await _versions(conn, "zz764", 10, [old + 5, old + 4, old + 3, old + 2, old + 1, old, 3, 2, 1, 0])
        keys = {r["version"] for r in await conn.fetch(versions.OLD_SQL, versions.KEEP_LAST, versions.KEEP_DAYS)
                if r["section_key"] == "zz764"}
        assert keys == {1, 2, 3, 4, 5}                  # 6..10 are the newest five; 6 is also the newest of its quarter
        # switched off: measured, nothing removed
        off = await versions.nightly(store.pool)
        assert off["switch"] is False and off["old_rows"] >= 5 and "trimmed" not in off
        assert await conn.fetchval("SELECT count(*) FROM doc_section WHERE section_key = 'zz764'") == 10
        assert json.loads(await conn.fetchval("SELECT body FROM flows_meta WHERE key = 'learn:versions'"))["old_rows"] == off["old_rows"]
        before = [dict(r) for r in await conn.fetch("SELECT * FROM doc_section WHERE section_key = 'zz764' AND version <= 5 ORDER BY version")]
        # switched on: copied, checked, removed
        await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'learn_version_trim'")
        on = await versions.nightly(store.pool)
        assert on["switch"] is True and on["trimmed"]["rows"] >= 5 and on["old_rows"] == 0
        left = [r["version"] for r in await conn.fetch("SELECT version FROM doc_section WHERE section_key = 'zz764' ORDER BY version")]
        assert left == [6, 7, 8, 9, 10]
        a = await conn.fetchrow("SELECT * FROM doc_section_archive WHERE keys @> $1::jsonb", json.dumps([[BANKS, "full", "zz764", 1]]))
        raw = gzip.decompress(bytes(a["body_gz"]))
        assert hashlib.sha256(raw).hexdigest() == a["sha256"] and a["raw_bytes"] == len(raw) and a["rows"] == raw.count(b"\n")
        lines = [json.loads(x) for x in raw.splitlines() if json.loads(x)["section_key"] == "zz764"]
        assert [x["body_html"] for x in lines] == [r["body_html"] for r in before] and lines[0]["blocks"] == [{"id": "b"}]
        # written back exactly
        back = await versions.restore(conn, a["id"])
        assert back["written"] == a["rows"]
        again = [dict(r) for r in await conn.fetch("SELECT * FROM doc_section WHERE section_key = 'zz764' AND version <= 5 ORDER BY version")]
        assert again == before
        assert await conn.fetchval("SELECT restored_at IS NOT NULL FROM doc_section_archive WHERE id = $1", a["id"])
        # a copy that does not match its checksum is never written back
        await conn.execute("UPDATE doc_section_archive SET sha256 = 'x' WHERE id = $1", a["id"])
        with pytest.raises(RuntimeError):
            await versions.restore(conn, a["id"])
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'learn_version_trim'")
        await conn.execute("DELETE FROM doc_section WHERE section_key = 'zz764'")
        await conn.execute("DELETE FROM doc_section_archive")


@pg
async def test_a_copy_that_reads_back_wrong_removes_nothing(store, monkeypatch):  # noqa: F811
    await _seed(store)
    async with store.pool.acquire() as conn:
        await _versions(conn, "zz765", 8, [400, 399, 398, 397, 396, 2, 1, 0])
        monkeypatch.setattr(versions.gzip, "decompress", lambda b: b"broken\n")
        with pytest.raises(RuntimeError):
            await versions.trim(conn)
        assert await conn.fetchval("SELECT count(*) FROM doc_section WHERE section_key = 'zz765'") == 8
        assert await conn.fetchval("SELECT count(*) FROM doc_section_archive WHERE keys @> $1::jsonb", json.dumps([[BANKS, "full", "zz765", 1]])) == 0
        monkeypatch.undo()
        await conn.execute("DELETE FROM doc_section WHERE section_key = 'zz765'")


@pg
async def test_the_admin_route_shows_the_counts_and_the_figures_and_no_one_else_sees_it(app, anon):  # noqa: F811
    import time
    from finlit.auth import crypto
    async with app.state.store.pool.acquire() as conn:
        await _scores(conn, [("HDFCBANK", "HDFC Bank Ltd", 1400000, 17.06, 12.3)])
    await _seed(app.state.store)
    assert (await anon.get("/api/admin/learn/versions")).status_code in (401, 403)
    a = await make_admin(app, "versions764@example.com")
    secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
    assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    r = await a.get("/api/admin/learn/versions")
    assert r.status_code == 200 and "no-store" in r.headers["cache-control"]
    body = r.json()
    assert body["switch"] is False and body["now"]["rows"] > 9000 and body["now"]["keep"] == {"last": 5, "per_quarter": 1, "days": 30}
    assert any(f["docId"] == BANKS and f["companies"] >= 1 and f["asOf"] for f in body["figures"])
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM snapshots WHERE etag = 'e766'")


@pg
async def test_the_figures_date_follows_the_groups_own_trades_not_another_listings_stale_quote(store):  # noqa: F811
    # task #869 follow-up: the figures are dated by the day their prices traded; a stale quote of a listing outside the group (a test's leftover
    # dated 30 Oct 2026 dated Banks 30 Oct) must not move the group's date, while the group's own last trade does
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM company_classification WHERE industry = 'Banks'")
        await _scores(conn, [("HDFCBANK", "HDFC Bank Ltd", 1400000, 17.06, 12.3), ("ICICIBANK", "ICICI Bank Ltd", 900000, 18.4, -4.6)])
        await conn.execute("DELETE FROM listing_quotes WHERE symbol IN ('HDFCBANK', 'ICICIBANK', 'ZZSTALE869')")
        try:
            await conn.execute("INSERT INTO listing_quotes (symbol, price, traded_at) VALUES ('ZZSTALE869', 10, '2026-10-30T10:00:00Z')")
            f = await figures.compute(conn, "Banks")
            assert f["as_of"] == "2026-12-18"                                            # the scores' day: no trade of the group's own
            await conn.execute("INSERT INTO listing_quotes (symbol, price, traded_at) VALUES ('HDFCBANK', 1500, '2026-12-17T10:00:00Z')")
            assert (await figures.compute(conn, "Banks"))["as_of"] == "2026-12-17"   # the group's own last trade, earlier than the scores' day
        finally:
            await conn.execute("DELETE FROM listing_quotes WHERE symbol IN ('HDFCBANK', 'ZZSTALE869')")
