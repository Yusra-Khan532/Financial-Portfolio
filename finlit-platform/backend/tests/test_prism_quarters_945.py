"""Task #945: the look-only measure of the FinLit Prism ratings that read a quarter of the second source. Every company here is made up."""
import contextlib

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
    asked = []

    class Store:
        class pool:
            @staticmethod
            @contextlib.asynccontextmanager
            async def acquire():
                class Conn:
                    async def fetch(self, sql, at, size):
                        assert sql.startswith("SELECT ")
                        asked.append(at)
                        return rows[at:at + size]
                yield Conn()
    got = await PQ.run(Store())
    assert (got["reportsWithSuchANote"], got["salesNotUsed"], got["notComparable"], got["ratingsConcerned"]) == (4, 1, 1, 2)
    assert got["ofThemEveryQuarterFromTheSecondSource"] == 1 and got["moves"]["largest"] > 0 and got["largestMovers"] and asked == [0, 4]
    assert h["quarterly"][-1]["sales"] is not None, "the report's own tables are not touched"
