"""Task #923 step 4: the quarters read from results filings kept (migration 333) and merged into the report build (docs/finlit-ai/RESULTS-READER.md)."""
import asyncio
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from finlit import finedge_end as FE
from finlit.resultsread import pl, proof
from finlit.resultsread import store as RS

FIX = Path(__file__).parent / "fixtures" / "results_reader_923"
CR = 1e7
MIG = Path(__file__).resolve().parents[1] / "finlit" / "migrations" / "333_filing_statements.sql"


def _lt_tables():
    return pl.read(json.loads((FIX / "lt_sep2026_pages.json").read_text(encoding="utf-8"))["pages"])


def _section(table, basis, edit=None, drop=()):
    ends = [e for e in sorted(table) if e not in drop]
    rows = {k: [table[e].get(k) for e in ends] for k in proof.KEYS}
    for (end, key), v in (edit or {}).items():
        rows[key][ends.index(end)] = v
    return {"meta": {"statement": basis}, "quarterly": {"pl": {"periodEnds": ends, "rows": rows, "blanked": []}}}


def _ours(tables, basis="consolidated"):
    return proof.our_table(pl.quarter_rows(tables)[basis])


# ------------------------------------------------------------------------------------------------ plan
def test_a_quarter_the_store_holds_with_the_same_figures_has_no_override():
    tabs = _lt_tables()
    rows, changes = RS.plan(tabs, {"consolidated": _section(_ours(tabs), "consolidated"), "standalone": None})
    assert changes == []
    cons = [r for r in rows if r["basis"] == "consolidated"]
    assert [(r["period_end"].isoformat(), r["role"]) for r in cons] == [("2026-09-30", "current"), ("2026-06-30", "comparative"),
                                                                       ("2025-09-30", "comparative")]
    assert all(r["overrides"] == [] for r in rows)
    assert {r["basis"] for r in rows} == {"consolidated", "standalone"}


def test_a_differing_figure_of_the_filings_own_quarter_is_an_override_and_a_change():
    tabs = _lt_tables()
    ours = _ours(tabs)
    sec = _section(ours, "consolidated", {("2026-09-30", "revenue"): ours["2026-09-30"]["revenue"] - 100.0,
                                          ("2026-09-30", "eps"): 30.0,                                  # EPS: never an override (task #896)
                                          ("2026-06-30", "net_profit"): ours["2026-06-30"]["net_profit"] + 50.0})   # a comparative: never
    rows, changes = RS.plan(tabs, {"consolidated": sec})
    sep = next(r for r in rows if r["basis"] == "consolidated" and r["period_end"] == date(2026, 9, 30))
    assert sep["overrides"] == ["revenueFromOperations"]
    assert [(c["field"], round(c["filing"], 2), round(c["stored"], 2)) for c in changes] == [
        ("revenueFromOperations", 78749.94, 78649.94)]
    jun = next(r for r in rows if r["basis"] == "consolidated" and r["period_end"] == date(2026, 6, 30))
    assert jun["overrides"] == []


# ------------------------------------------------------------------------------------------------ merge
def test_a_quarter_the_provider_lacks_is_filled_whole_and_a_held_one_changes_only_in_its_overrides():
    provider = [{"period_end": 20260630, "revenueFromOperations": 1.0, "profitBeforeTax": 2.0},
                {"period_end": "2026-03-31", "revenueFromOperations": 3.0}]
    filing = [{"period_end": date(2026, 9, 30), "row": {"revenueFromOperations": 10.0, "profitBeforeTax": 4.0}, "overrides": []},
              {"period_end": date(2026, 6, 30), "row": {"revenueFromOperations": 1.5, "profitBeforeTax": 9.0}, "overrides": ["revenueFromOperations"]},
              {"period_end": date(2026, 3, 31), "row": {"revenueFromOperations": 7.0}, "overrides": []}]
    out, done = RS.merge(provider, filing)
    by = {str(r["period_end"]).replace("-", ""): r for r in out}
    assert by["20260930"] == {"revenueFromOperations": 10.0, "profitBeforeTax": 4.0, "period_end": 20260930}
    assert by["20260630"] == {"period_end": 20260630, "revenueFromOperations": 1.5, "profitBeforeTax": 2.0}   # only the override
    assert by["20260331"]["revenueFromOperations"] == 3.0                                                       # no override: the provider's
    assert done == {"filled": ["2026-09-30"], "changed": ["2026-06-30: revenueFromOperations"]}
    assert provider[0]["revenueFromOperations"] == 1.0                                                          # the input is not changed


def test_a_filled_quarter_goes_through_the_sites_own_normalisation():
    tabs = _lt_tables()
    rows, _ = RS.plan(tabs, {"consolidated": None})
    merged, done = RS.merge([], [r for r in rows if r["basis"] == "consolidated"])
    from finlit.normalize import statements
    t = statements.profit_and_loss(merged, period="quarterly", limit=8)
    assert t["periodEnds"] == ["2025-09-30", "2026-06-30", "2026-09-30"]
    assert t["rows"]["revenue"][-1] == pytest.approx(78749.94)
    assert done["filled"] == ["2026-09-30", "2026-06-30", "2025-09-30"]


# ------------------------------------------------------------------------------------------------ the store (a fake connection)
class _Conn:
    def __init__(self):
        self.rows, self.changes, self.reads = [], [], {}

    async def fetchrow(self, sql, symbol, basis, statement, end):
        for r in self.rows:
            if (r["symbol"], r["basis"], r["period_end"]) == (symbol, basis, end) and r["superseded_at"] is None:
                return r
        return None

    async def fetch(self, sql, *args):
        if "FROM filing_statement_rows" in sql:
            sym, basis, _st = args
            return [r for r in sorted(self.rows, key=lambda x: x["period_end"]) if r["symbol"] == sym and r["basis"] == basis
                    and r["superseded_at"] is None]
        raise AssertionError(sql)

    async def execute(self, sql, *a):
        if sql.startswith("UPDATE filing_statement_rows SET superseded_at"):
            next(r for r in self.rows if r["id"] == a[0])["superseded_at"] = "now"
        elif sql.startswith("INSERT INTO filing_statement_rows"):
            self.rows.append({"id": len(self.rows) + 1, "symbol": a[0], "basis": a[1], "period_end": a[3], "row": a[4], "overrides": a[5],
                              "role": a[6], "source_link": a[7], "filed": a[8], "superseded_at": None})
        elif sql.startswith("INSERT INTO filing_statement_changes"):
            if a not in self.changes:
                self.changes.append(a)
        else:
            raise AssertionError(sql)


def _r(end, row, role="current", overrides=()):
    return {"basis": "consolidated", "period_end": end, "row": row, "overrides": list(overrides), "role": role, "page": 1}


def test_keep_never_updates_in_place_and_a_current_reading_outranks_a_comparative():
    c = _Conn()
    d = date(2026, 9, 30)
    run = lambda *a: asyncio.run(RS.keep(c, "LT", *a))  # noqa: E731
    assert run("l1", date(2026, 10, 28), [_r(d, {"revenueFromOperations": 1.0})], []) == 1
    assert run("l1", date(2026, 10, 28), [_r(d, {"revenueFromOperations": 1.0})], []) == 0          # unchanged: nothing added
    assert run("l2", date(2027, 1, 28), [_r(d, {"revenueFromOperations": 1.1}, role="comparative")], []) == 0   # a comparative never wins
    assert run("l1", date(2026, 10, 28), [_r(d, {"revenueFromOperations": 1.2})], []) == 1          # a new reading supersedes
    live = [r for r in c.rows if r["superseded_at"] is None]
    assert len(c.rows) == 2 and len(live) == 1 and json.loads(live[0]["row"]) == {"revenueFromOperations": 1.2}


def test_overrides_of_an_unchanged_row_only_grow():
    c = _Conn()
    d = date(2026, 9, 30)
    asyncio.run(RS.keep(c, "LT", "l1", None, [_r(d, {"revenueFromOperations": 1.0}, overrides=["revenueFromOperations"])], []))
    # read again after the merge: the section now shows the filing's figure, so no difference is found there; the override stays
    assert asyncio.run(RS.keep(c, "LT", "l1", None, [_r(d, {"revenueFromOperations": 1.0})], [])) == 0
    assert [r["overrides"] for r in c.rows if r["superseded_at"] is None] == [["revenueFromOperations"]]


def test_each_change_is_logged_once():
    c = _Conn()
    ch = [{"basis": "consolidated", "period_end": date(2026, 9, 30), "field": "revenueFromOperations", "stored": 1.0, "filing": 2.0}]
    asyncio.run(RS.keep(c, "LT", "l1", None, [], ch))
    asyncio.run(RS.keep(c, "LT", "l1", None, [], ch))
    assert len(c.changes) == 1


class _Acq:
    def __init__(self, conn):
        self.conn = conn

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


class _Store:
    def __init__(self, conn):
        self.pool = type("P", (), {"acquire": lambda _s: _Acq(conn)})()


def test_supplement_merges_the_kept_quarters_into_a_bundle_and_never_raises():
    c = _Conn()
    asyncio.run(RS.keep(c, "LT", "l1", None, [_r(date(2026, 9, 30), {"revenueFromOperations": 5.0})], []))
    bundle = {"statement": "consolidated", "pl_quarterly": {"financials": [{"period_end": 20260630, "revenueFromOperations": 4.0}]},
              "errors": {}}
    asyncio.run(RS.supplement(_Store(c), "LT", bundle, today=date(2026, 12, 22)))
    assert [r["period_end"] for r in bundle["pl_quarterly"]["financials"]] == [20260630, 20260930]
    assert bundle["_filing"] == {"filled": ["2026-09-30"], "changed": []}
    broken = {"statement": "consolidated", "pl_quarterly": {"financials": []}}
    asyncio.run(RS.supplement(object(), "LT", broken))                  # no pool: logged, the bundle as it was
    assert broken == {"statement": "consolidated", "pl_quarterly": {"financials": []}}


def test_a_bundle_whose_provider_sent_no_quarters_gets_the_filings():
    c = _Conn()
    asyncio.run(RS.keep(c, "LT", "l1", None, [_r(date(2026, 9, 30), {"revenueFromOperations": 5.0})], []))
    bundle = {"statement": "consolidated", "errors": {"pl_quarterly": "404"}}
    asyncio.run(RS.supplement(_Store(c), "LT", bundle, today=date(2026, 12, 22)))
    assert bundle["pl_quarterly"]["financials"][0]["period_end"] == 20260930 and "pl_quarterly" not in bundle["errors"]


# ------------------------------------------------------------------------------------------------ the migration and the build hook
def test_the_migration_keeps_rows_append_only_with_their_source_and_document():
    sql = MIG.read_text(encoding="utf-8")
    for needle in ("CREATE TABLE IF NOT EXISTS filing_statement_rows", "source         text        NOT NULL DEFAULT 'filing' CHECK (source = 'filing')",
                   "source_link    text        NOT NULL", "filing_statement_rows_no_update", "CREATE TABLE IF NOT EXISTS filing_statement_reads",
                   "CREATE TABLE IF NOT EXISTS filing_statement_changes", "WHERE superseded_at IS NULL"):
        assert needle in sql, needle


def test_every_report_build_merges_the_filing_quarters():
    src = (Path(__file__).resolve().parents[1] / "finlit" / "worker.py").read_text(encoding="utf-8")
    body = src[src.index("async def _build_sections"):src.index("def refused_periods")]
    assert "await filing_rows.supplement(store, symbol, bundle)" in body
    assert body.index("filing_rows.supplement") < body.index("snapshot.build(bundle)")
    snap = (Path(__file__).resolve().parents[1] / "finlit" / "snapshot.py").read_text(encoding="utf-8")
    assert '"filingQuarters": bundle.get("_filing") or {}' in snap


# ------------------------------------------------------------------------------------------------ the job
class _JobConn(_Conn):
    def __init__(self, docs):
        super().__init__()
        self.docs = list(docs)

    async def fetch(self, sql, *args):
        if "FROM document_pages d LEFT JOIN filing_statement_reads" in sql:
            n = args[2]
            out, self.docs = self.docs[:n], self.docs[n:]
            return out
        return await super().fetch(sql, *args)

    async def fetchval(self, sql, *args):
        assert sql.startswith("SELECT pages FROM document_pages")
        return json.dumps(json.loads((FIX / "lt_sep2026_pages.json").read_text(encoding="utf-8"))["pages"])

    async def execute(self, sql, *a):
        if sql.startswith("INSERT INTO filing_statement_reads"):
            self.reads[a[0]] = {"status": a[3], "kept": a[4], "dropped": a[5]}
            return
        return await super().execute(sql, *a)

    def transaction(self):
        return _Acq(self)


class _JobStore(_Store):
    async def get_section(self, symbol, statement, section):
        return None


def test_the_job_reads_each_filing_once_keeps_its_quarters_and_records_the_read():
    c = _JobConn([{"link": "lt-sep-2026", "symbol": "LT", "filed": date(2026, 10, 28)}])
    res = asyncio.run(RS.run(_JobStore(c), max_minutes=2, limit=10, batch=5))
    assert res["status"] == "ok" and res["read"] == 1 and res["withRows"] == 1 and res["failed"] == 0
    assert res["rows"] == 6 and res["added"] == 6 and res["kept"] == 198 and res["dropped"] == 0
    assert c.reads == {"lt-sep-2026": {"status": "ok", "kept": 198, "dropped": 0}}
    assert {(r["basis"], r["role"]) for r in c.rows} == {("consolidated", "current"), ("consolidated", "comparative"),
                                                       ("standalone", "current"), ("standalone", "comparative")}
    assert res["peakMb"] > 0 and res["touched"] == ["LT"]


def test_the_job_is_registered_light_resumable_with_its_probe_and_command():
    from finlit.jobs.probes import build as build_probes
    from finlit.jobs.registry import by_name
    j = by_name({"FUND_LOADS_ENABLED": "1"})["results-reader"]
    assert j.cls == "light" and j.resumable and j.probe == "results-reader" and j.weight_mb <= 200 and j.max_runtime_min > 8
    assert j.args[0] == "results-reader" and "--max-minutes" in j.args and "--batch" in j.args
    assert "results-reader" in build_probes(None)
    src = (Path(__file__).resolve().parents[1] / "finlit" / "worker.py").read_text(encoding="utf-8")
    assert 'sub.add_parser("results-reader"' in src and 'args.cmd == "results-reader"' in src
    assert "results-reader" in (Path(__file__).resolve().parents[2] / "docs" / "JOBS.md").read_text(encoding="utf-8")


def test_a_quarter_the_store_shows_blank_as_a_copy_is_replaced_whole_by_the_filings_own_column():
    # the 7 copied periods (#907, e.g. TIMKEN's Mar 2026 quarter): the store blanks a quarter whose figures copy another's
    tabs = _lt_tables()
    sec = _section(_ours(tabs), "consolidated")
    sec["quarterly"]["pl"]["blanked"] = [{"periodEnd": "2026-09-30", "reason": "copies 2026-06-30"}]
    rows, changes = RS.plan(tabs, {"consolidated": sec})
    sep = next(r for r in rows if r["basis"] == "consolidated" and r["period_end"] == date(2026, 9, 30))
    assert sep["overrides"] == ["*"] and changes[0]["field"] == "*"
    copy = {"period_end": 20260930, "revenueFromOperations": 1.0, "costOfMaterialsConsumed": 9.0, "dilutedOutstandingShares": 5.0}
    out, done = RS.merge([copy], [sep])
    assert out[0] == dict(sep["row"], period_end=20260930) and "costOfMaterialsConsumed" not in out[0]
    assert done["changed"] == ["2026-09-30: the whole quarter (the copy replaced)"]


def test_after_the_provider_ends_its_quarters_are_marked_with_the_date_the_copy_stops():
    provider = [{"period_end": 20260630}, {"period_end": 20260930}, {"period_end": 20260331}]
    done = {"filled": ["2026-12-31"], "changed": ["2026-09-30: the whole quarter (the copy replaced)", "2026-06-30: revenueFromOperations"]}
    assert RS.provider_mark(provider, done, FE.LAST_DAY) == {}                              # the feed still runs on its last day
    assert RS.provider_mark(provider, done, date(2026, 12, 27)) == {}                       # 26 Dec was an earlier end (finedge_end.py): no mark after it
    mark = RS.provider_mark(provider, done, FE.LAST_DAY + timedelta(days=1))
    assert mark == {"providerAsOf": FE.LAST_DAY.isoformat(), "providerNote": f"provider figures as of {FE.LAST_DAY_TEXT}",
                    "providerQuarters": ["2026-03-31", "2026-06-30"]}                        # a partly overridden quarter is still the provider's


def test_the_end_date_is_finedge_ends_one_date():
    # one place says when FinEdge's access ends (finlit/finedge_end.py); the reader's mark reads it, so moving the end moves the mark too
    assert RS.PROVIDER_ENDED == FE.LAST_DAY and RS.PROVIDER_NOTE == f"provider figures as of {FE.LAST_DAY_TEXT}"


def test_a_company_with_no_filing_quarter_is_still_marked_after_the_end():
    c = _Conn()
    bundle = {"statement": "consolidated", "pl_quarterly": {"financials": [{"period_end": 20260930, "revenueFromOperations": 4.0}]}}
    asyncio.run(RS.supplement(_Store(c), "ITC", bundle, today=FE.LAST_DAY + timedelta(days=14)))
    assert bundle["_filing"]["providerQuarters"] == ["2026-09-30"] and bundle["_filing"]["providerNote"] == f"provider figures as of {FE.LAST_DAY_TEXT}"
    assert bundle["pl_quarterly"]["financials"] == [{"period_end": 20260930, "revenueFromOperations": 4.0}]
    early = {"statement": "consolidated", "pl_quarterly": {"financials": [{"period_end": 20260930}]}}
    asyncio.run(RS.supplement(_Store(c), "ITC", early, today=date(2026, 12, 22)))
    assert "_filing" not in early
