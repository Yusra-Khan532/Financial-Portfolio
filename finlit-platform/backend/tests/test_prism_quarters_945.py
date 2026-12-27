"""Task #945: the look-only measure of the FinLit Prism ratings that read a quarter of the second source. Every company here is made up."""
import contextlib
import json

from finlit import prism_quarters as PQ

NOTE = ("Upstox quarterly (consolidated, crore): recovered periods {}. Annual/quarterly labels are provider reported; publication dates are unavailable.")
PERIODS = [f"{2023 + (m + 5) // 12}-{(m + 5) % 12 + 1:02d}" for m in range(0, 42, 3)]


def history(sales=None):
    n = len(PERIODS)
    sales = sales or [100 * 1.03 ** i for i in range(n)]
    return {"quarterly": [{"period": p, "sales": s, "profit": 0.1 * s, "ebitda": 0.2 * s, "eps": 1.0 + i / 10} for i, (p, s) in enumerate(zip(PERIODS, sales))],
            "annual": [{"period": str(2021 + i), "sales": 300 + 60 * i, "profit": 30 + 6 * i} for i in range(6)]}


def report(sym, h, notes, shift=0.0):
    r = PQ.engine().score_company(PQ.inputs_of(h), "MFG")
    return {"symbol": sym, "statement": "consolidated", "final": 60.0, "history": h, "notes": notes,
            "rating": {"group": "MFG", "parts": {**r["parts"], "fundamental": r["parts"]["fundamental"] + shift}, "partWeights": r["partWeights"]}}


def test_only_quarters_whose_sales_were_recovered_are_named():
    notes = ["Calculated FinEdge quarterly x", NOTE.format("2026-06-30, 2026-09-30 [profitLossForPeriod], 2025-12-31 [profitLossForPeriod, revenueFromOperations]"),
             "Upstox annual (consolidated, crore): recovered periods 2024-03-31. Annual/quarterly labels", None]
    assert PQ.quarters_with_sales(notes) == ["2025-12", "2026-06"] and PQ.quarters_with_sales(None) == []


async def test_each_report_is_scored_unchanged_first_and_only_a_comparable_one_is_measured():
    last = PERIODS[-1]
    h = history()
    rows = [report("ZZMOVES", h, [NOTE.format(f"{last}-30")]), report("ZZOLD", h, [NOTE.format(f"{last}-30")], shift=5.0),
            report("ZZUNUSED", h, [NOTE.format("2019-03-31")]), report("ZZALL", h, [NOTE.format(", ".join(f"{p}-30" for p in PERIODS))])]
    store = _store(rows)
    got = await PQ.run(store)
    assert (got["reportsWithSuchANote"], got["salesNotUsed"], got["notComparable"], got["ratingsConcerned"]) == (4, 1, 1, 2)
    assert got["ofThemEveryQuarterFromTheSecondSource"] == 1 and got["moves"]["largest"] > 0 and got["largestMovers"] and "stoppedEarly" not in got
    assert h["quarterly"][-1]["sales"] is not None, "the report's own tables are not touched"


def _store(rows):
    """A table that answers the query as Postgres does: the rows after the key asked for, in order."""
    class Conn:
        async def fetch(self, sql, symbol, statement, size):
            assert sql.startswith("SELECT ") and "OFFSET" not in sql and "(symbol, statement) > ($1, $2)" in sql
            store.asked.append((symbol, statement))
            got = [r for r in sorted(rows, key=lambda r: (r["symbol"], r["statement"])) if (r["symbol"], r["statement"]) > (symbol, statement)][:size]
            store.given += [(r["symbol"], r["statement"]) for r in got]
            return got

    class store:
        asked, given = [], []

        class pool:
            @staticmethod
            @contextlib.asynccontextmanager
            async def acquire():
                yield Conn()
    return store


def _many():
    note = [NOTE.format(f"{PERIODS[-1]}-30")]
    one = report("X", history(), note)
    return [{**one, "symbol": f"ZZ{i // 2:03d}", "statement": ("consolidated", "standalone")[i % 2]} for i in range(45)]


async def test_every_report_is_read_once_on_from_the_last_key(monkeypatch):
    monkeypatch.setattr(PQ, "PAUSE_S", 0)
    rows = _many()
    store = _store(rows)
    got = await PQ.run(store)
    assert got["reportsWithSuchANote"] == 45 and store.given == [(r["symbol"], r["statement"]) for r in rows], "none twice, none missed"
    assert store.asked == [("", ""), ("ZZ009", "standalone"), ("ZZ019", "standalone"), ("ZZ022", "consolidated")]
    assert len(got["largestMovers"]) == 25 and len(json.dumps(got, indent=1).splitlines()) < 60


async def test_a_long_run_stops_and_says_how_far_it_came(monkeypatch):
    now = iter([0.0, 1.0, 2.0, PQ.LIMIT_S + 1])
    monkeypatch.setattr(PQ, "PAUSE_S", 0)
    monkeypatch.setattr(PQ, "clock", lambda: next(now))
    got = await PQ.run(_store(_many()))
    assert got["stoppedEarly"] == "stopped early, 40 read" and got["ratingsConcerned"] == 40
