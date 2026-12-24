"""The Learn gap set (22 Dec 2026, the coordinator, from A3-odd-2's gap notes: Rajesh Power, the only company in Multi Utilities; 4 of the 5 Jute
companies; 9 of the 12 in Road Transport had no stored results): the companies of Learn's industry docs with no stored report, outside the top
set, are loaded by the nightly ingest and kept by prune.

Pinned here: the order (Full-report doc groups before the A3-extra groups, each by rank), the cap (LEARN_GAP_LIMIT), what is left out (the top set,
a company already stored, one refused within LEARN_GAP_RETRY_H), the share each run gives them (the first LEARN_GAP_PER_RUN places, the rest
after the top set), the "not held" list of BSE-only codes for the gap notes, and that prune's guard (#2024) keeps a loaded company of either kind.
No network: the provider is never asked."""
import json

import pytest

from finlit import worker
from finlit.learn import gapset, groups, nightfacts

from test_integration import store  # noqa: F401


def _cls_in(g):
    """A company_classification row inside doc group `g`."""
    c = {"macro_sector": "ZZ Macro", "sector": "ZZ Sector", "industry": "ZZ Industry", "basic_industry": "ZZ Basic"}
    if g["level"] == "sub":
        c.update(industry=g["industry"], basic_industry=g["value"])
    else:
        c[g["column"]] = g["value"]
    return c


def _jute_group():
    return next(groups.of(d) for d in gapset.extra_docs() if d["name"] == "Jute & Jute Products")


async def _company(conn, sym, mcap, cls, stored=False):
    await conn.execute("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", sym)
    await conn.execute("INSERT INTO scores (symbol, statement, model, name, market_cap, metrics, updated_at) VALUES ($1, 'consolidated', 'v1', $1, $2, '{}'::jsonb, now()) "
                       "ON CONFLICT (symbol, statement, model) DO UPDATE SET market_cap = EXCLUDED.market_cap", sym, mcap)
    if stored:
        await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'summary', $2, 'lg', now()) "
                           "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body", sym, json.dumps({"meta": {}}))
    await conn.execute("DELETE FROM company_classification WHERE symbol = $1", sym)
    await conn.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                       "VALUES ($1, $2, $3, $4, $5, 'test', 1)", sym, cls["macro_sector"], cls["sector"], cls["industry"], cls["basic_industry"])


async def _clean(conn):
    for t in ("ingest_runs", "snapshots", "scores", "company_classification", "companies", "finedge_plan"):
        await conn.execute(f"DELETE FROM {t} WHERE symbol LIKE 'ZZLG%' OR symbol LIKE '99999%'")  # nosec B608 - test table names


def _report_group():
    """The group of a sub-industry doc with a Full report."""
    return next(groups.of(d) for d in nightfacts.full_report_docs() if d["level"] == "sub" and not d.get("canonical"))


def test_a_company_is_judged_by_its_own_doc():
    # 24 Dec 2026: 278 Full reports (227 on 22 Dec); 51 of the 55 A3-extra docs have one now (A3-auto), and they stay "extra" by their own doc's
    # queue (build_map: an A3-extra doc is "extra" first), so the packaged map is unchanged
    assert len(gapset.extra_docs()) == 55 and len(nightfacts.full_report_docs()) == 278
    assert sum(1 for d in nightfacts.full_report_docs() if d["doc_id"] in {e["doc_id"] for e in gapset.extra_docs()}) == 51
    names = {d["name"] for d in gapset.extra_docs()}
    assert {"Jute & Jute Products", "Road Transport", "Multi Utilities", "Leisure Products", "Cycles"} <= names   # the coordinator's examples
    assert gapset.kind_of(_cls_in(_report_group())) == gapset.REPORT
    # a Jute company is also inside its macro and sector docs' groups, which have Full reports: its own doc decides, and that is an A3-extra
    assert gapset.kind_of(_cls_in(_jute_group())) == gapset.EXTRA
    assert gapset.kind_of({"macro_sector": "ZZ", "sector": "ZZ", "industry": "ZZ", "basic_industry": "ZZ"}) is None
    assert gapset.kind_of(None) is None
    m = gapset.packaged()
    assert len(m["sub"]) == 197 and len(m["industry"]) == 59


def test_the_packaged_map_is_the_doc_tree_and_the_ingest_side_never_loads_the_tree():
    """The ingest process judges companies by data/gap_groups.json (12 kB), not the doc tree (about 57 MB to load in a fresh process, which would
    lift the ingest job above its 200 MB weight). The map must say what the tree says; regenerate it with gapset.build_map() when the docs change."""
    assert gapset.packaged() == json.loads(json.dumps(gapset.build_map()))
    import subprocess
    import sys
    code = ("import sys; from finlit.learn import gapset; "
            "assert gapset.kind_of({'industry': 'Paper, Forest & Jute Products', 'basic_industry': 'Jute & Jute Products'}) == 'extra'; "
            "print(sorted(m for m in sys.modules if m.startswith('finlit.learn')))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert "finlit.learn.tree" not in out and "finlit.learn.groups" not in out, out


def test_each_result_goes_to_its_list_for_the_gap_notes():
    assert worker.learn_gap_outcome({"symbol": "ZZ", "status": "ok"}) == "ok"
    assert worker.learn_gap_outcome({"symbol": "ZZ", "status": "warnings"}) == "ok"
    assert worker.learn_gap_outcome({"symbol": "544291", "status": "rejected"}) == "notHeld"     # Rajesh Power's BSE code
    assert worker.learn_gap_outcome({"symbol": "544291", "status": "failed"}) == "notHeld"
    assert worker.learn_gap_outcome({"symbol": "ATLASCYCLE", "status": "failed"}) == "failed"   # an NSE symbol that failed: asked again later


async def test_the_gap_set_is_the_unstored_members_outside_the_top_set_report_groups_first_and_capped(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(gapset, "named", lambda: [])       # the doc-group order alone (the named companies: their own test below)
    in_report, in_jute = _cls_in(_report_group()), _cls_in(_jute_group())
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _company(conn, "ZZLG_TOP", 9.9e9, in_report)                    # rank 1: inside the top set (limit 1)
        await _company(conn, "ZZLG_JUTE1", 9.8e9, in_jute)                    # an A3-extra member, ranked above the report member below
        await _company(conn, "ZZLG_REP", 9.7e9, in_report)                    # a Full-report member: goes first all the same
        await _company(conn, "ZZLG_JUTE2", 9.6e9, in_jute)
        await _company(conn, "ZZLG_HELD", 9.5e9, in_jute, stored=True)        # already stored: not in the set
        await _company(conn, "ZZLG_REFUSED", 9.4e9, in_jute)                  # refused an hour ago: waits LEARN_GAP_RETRY_H
        await conn.execute("INSERT INTO ingest_runs (symbol, statement, status, started_at) VALUES ('ZZLG_REFUSED', 'consolidated', 'rejected', now() - interval '1 hour')")
        await _company(conn, "ZZLG_OUT", 9.3e9, {"macro_sector": "ZZ", "sector": "ZZ", "industry": "ZZ", "basic_industry": "ZZ"})   # in no doc group
    try:
        got = [(s, k) for s, k in await store.learn_gap_symbols("consolidated", limit=1) if s.startswith("ZZLG")]
        assert got == [("ZZLG_REP", "report"), ("ZZLG_JUTE1", "extra"), ("ZZLG_JUTE2", "extra")]
        assert await store.learn_gap_symbols("consolidated", limit=1, cap=1) == [("ZZLG_REP", "report")]
        assert await store.learn_gap_symbols("consolidated", limit=1, cap=0) == []
        assert store.LEARN_GAP_LIMIT == 300 and store.LEARN_GAP_RETRY_H == 72
        async with store.pool.acquire() as conn:                              # refused three days ago: asked again
            await conn.execute("UPDATE ingest_runs SET started_at = now() - interval '73 hours' WHERE symbol = 'ZZLG_REFUSED'")
        assert ("ZZLG_REFUSED", "extra") in await store.learn_gap_symbols("consolidated", limit=1)
    finally:
        async with store.pool.acquire() as conn:
            await _clean(conn)


async def test_prune_keeps_a_loaded_company_of_either_kind(store):  # noqa: F811
    """#2024's guard (iii) keeps every company of a Full-report doc's group; the macro and sector docs all have one, so a loaded A3-extra
    company (Jute) is kept too, by that same reason. A company in no doc's group is not kept by it."""
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _company(conn, "ZZLG_REP", 150.0, _cls_in(_report_group()), stored=True)
        await _company(conn, "ZZLG_JUTE1", 120.0, _cls_in(_jute_group()), stored=True)
        await _company(conn, "ZZLG_OUT", 100.0, {"macro_sector": "ZZ", "sector": "ZZ", "industry": "ZZ", "basic_industry": "ZZ"}, stored=True)
        # each one's statements are held by the FinEdge capture (#2206), so the copy rule keeps none of them and the doc reason alone decides
        for sym in ("ZZLG_REP", "ZZLG_JUTE1", "ZZLG_OUT"):
            await conn.execute("INSERT INTO finedge_plan (req_key, tier, endpoint, path, symbol, basis, state) VALUES ($1, 2, $2, '/x', $3, "
                               "'consolidated', 'ok')", f"zzlg|{sym}|pl", store.PRUNE_COPY_ENDPOINT, sym)
    try:
        async with store.pool.acquire() as conn:
            assert await store.prune_guard(conn, ["ZZLG_REP", "ZZLG_JUTE1", "ZZLG_OUT"]) == {"ZZLG_REP": "report", "ZZLG_JUTE1": "report"}
    finally:
        async with store.pool.acquire() as conn:
            await _clean(conn)


class _Store:
    def __init__(self, pending, gap):
        self.pending, self.gap = pending, gap

    async def pending_symbols(self, statement, hours, limit, keep=None, first=None):
        return list(self.pending)

    async def learn_gap_symbols(self, statement, limit):
        return list(self.gap)

    async def invalidate_search(self):
        return None


class _Client:
    calls = 0


@pytest.mark.asyncio
async def test_ingest_all_gives_the_gap_set_the_first_places_and_the_rest_after_the_top_set(monkeypatch, caplog):
    order = []

    async def fake_many(client, store, items, parallel=3, yield_to_readers=False, **kw):
        out = []
        for sym, _ in items:
            order.append(sym)
            status = "rejected" if sym == "544291" else "failed" if sym == "ZZLG_FAIL" else "ok"
            out.append({"symbol": sym, "status": status})
        return out

    monkeypatch.setattr(worker, "ingest_many", fake_many)
    monkeypatch.setattr(worker, "LEARN_GAP_PER_RUN", 2)
    gap = [("ZZLG_A", "report"), ("544291", "extra"), ("ZZLG_FAIL", "extra"), ("TOP2", "extra")]   # TOP2 is already pending: not twice
    out = await worker.ingest_all(_Client(), _Store(["TOP1", "TOP2", "TOP3"], gap), limit=500, chunk=2)
    assert order == ["ZZLG_A", "544291", "TOP1", "TOP2", "TOP3", "ZZLG_FAIL"]
    assert out["learnGap"] == {"queued": 3, "ok": 1, "notHeld": 1, "failed": 1, "notHeldSymbols": ["544291"]}
    assert "not held (the provider has no figures for these BSE-only companies): 544291" in caplog.text
    order.clear()
    out = await worker.ingest_all(_Client(), _Store(["TOP1"], gap), limit=None)       # no top-set limit (a one-off load): no gap set
    assert order == ["TOP1"] and "learnGap" not in out


def test_the_named_list_holds_every_company_a3_odd_2_named_and_icicipruli():
    names = gapset.named()
    assert len(names) == len(set(names)) == 31
    for s in ("CHEVIOT", "GLOSTERLTD", "526179", "532806", "544291", "539673", "544932", "ICICIPRULI"):   # first, last and the coordinator's
        assert s in names
    assert all(s == s.upper().strip() for s in names)


async def test_named_companies_go_first_at_any_rank_while_unstored(store, monkeypatch):  # noqa: F811
    in_report = _cls_in(_report_group())
    gapset.named.cache_clear()
    monkeypatch.setattr(gapset, "named", lambda: ["ZZLG_NAMEDTOP", "99999X", "ZZLG_NAMEDHELD", "ZZLG_NAMEDREF"])
    async with store.pool.acquire() as conn:
        await _clean(conn)
        await _company(conn, "ZZLG_NAMEDTOP", 9.9e9, in_report)                  # rank 1, inside the top set: named, so in the set all the same
        await _company(conn, "ZZLG_REP", 9.7e9, in_report)                       # an ordinary Full-report member: after the named ones
        await _company(conn, "ZZLG_NAMEDHELD", 9.6e9, in_report, stored=True)   # named but stored: not in the set
        await _company(conn, "ZZLG_NAMEDREF", 9.5e9, in_report)                  # named, refused an hour ago: waits LEARN_GAP_RETRY_H
        await conn.execute("INSERT INTO ingest_runs (symbol, statement, status, started_at) VALUES ('ZZLG_NAMEDREF', 'consolidated', 'failed', now() - interval '1 hour')")
    try:
        got = [(s, k) for s, k in await store.learn_gap_symbols("consolidated", limit=1) if s.startswith(("ZZLG", "99999"))]
        # "99999X" is in no table at all (a BSE code the companies list does not hold): still asked, and the run lists it as not held
        assert got == [("ZZLG_NAMEDTOP", "named"), ("99999X", "named"), ("ZZLG_REP", "report")]
        assert await store.learn_gap_symbols("consolidated", limit=1, cap=1) == [("ZZLG_NAMEDTOP", "named")]
    finally:
        async with store.pool.acquire() as conn:
            await _clean(conn)
