"""Task #887 (the coordinator, 26 Dec 2026, from the live bank count: 19 of 41 banks blank for Q2 FY27):
(1) a bank's presentation also gives gross and net NPA, capital adequacy, CET1 and return on assets, kept with its page, and shown only where the
    results filing gave none for that quarter: the results filing always wins;
(2) each reader takes its documents in the latest season first, largest company first (market value), then newest; the readers still take
    turns, so nobody is starved. The runs until the largest banks' filings are read, before and after, are measured below.
The lines and documents are made up; no bank's figures."""
from __future__ import annotations

from datetime import date, timedelta

from finlit.kpireg import bank_deck as BD
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

F = date(2026, 11, 3)
H = "Asset quality and capital (standalone)\nParticulars Q2 FY26 Q1 FY27 Q2 FY27\n"


def _kpis(text):
    vals, _ = BD.read([text], F)
    return {(v["kpi"], v["period"]): v["value"] for v in vals}


# ---------------------------------------------------------------------------------------------------- (1) the presentation as a fallback
def test_the_presentation_gives_npa_capital_and_roa_with_their_labels():
    got = _kpis(H + "Gross NPA (%) 2.4 2.2 2.1\nNet NPA (%) 0.6 0.55 0.5\nCRAR (%) 15.8 16.0 16.2\nCET1 (%) 12.9 13.0 13.1\n"
                    "ROA (%) 1.05 1.10 1.12\nROE (%) 15.0 15.5 16.2\n")
    assert {k: got[(k, "Q2 FY27")] for k in ("gnpa", "nnpa", "car", "cet1", "roa", "roe")} == {
        "gnpa": 2.1, "nnpa": 0.5, "car": 16.2, "cet1": 13.1, "roa": 1.12, "roe": 16.2}


def test_each_pair_is_kept_apart_in_the_presentation():
    got = _kpis(H + "Net NPA (%) 0.6 0.55 0.5\nROA (%) 1.05 1.10 1.12\nCET1 (%) 12.9 13.0 13.1\n")
    assert ("gnpa", "Q2 FY27") not in got and ("roe", "Q2 FY27") not in got and ("car", "Q2 FY27") not in got


def test_the_results_filing_always_wins_over_the_presentation_for_the_same_quarter():
    end = date(2026, 9, 30)

    def v(kind, value, link):
        return {"id": None, "symbol": "ZZBANK", "kpi": "gnpa", "period": "Q2 FY27", "period_end": end, "value": value, "unit": "%", "basis": None,
                "link": link, "kind": kind, "filed": F, "page": 4, "quote": "Gross NPA", "made_at": None, "source": "rules"}
    got = S.pick([v(R.DECK, 2.1, "https://x/deck.pdf"), v(R.RESULTS, 2.08, "https://x/results.pdf")])[("ZZBANK", "gnpa", end)]
    assert got["value"] == 2.08 and got["kind"] == R.RESULTS
    assert S.pick([v(R.DECK, 2.1, "https://x/deck.pdf")])[("ZZBANK", "gnpa", end)]["kind"] == R.DECK          # none in the results: the deck


def test_the_registry_lists_the_presentation_as_a_source_for_the_five_ratios():
    for kid in ("gnpa", "nnpa", "car", "cet1", "roa"):
        k = next(x for x in R.BANKS.kpis if x.id == kid)
        assert R.RESULTS in k.filed and R.DECK in k.filed and k.filed.index(R.RESULTS) < k.filed.index(R.DECK), kid
    assert BD.READER == "bank-deck-4"


# ---------------------------------------------------------------------------------------------------- (2) the order
TODAY = date(2026, 12, 26)


def _doc(link, filed, mcap):
    return {"link": link, "kind": R.RESULTS, "filed": filed, "market_cap": mcap}


def test_within_a_reader_the_latest_season_largest_company_first_then_older_filings_newest_first():
    todo = [(_doc("small-new", date(2026, 11, 20), 2e10), S.BR.READER, None), (_doc("big-older", date(2026, 10, 17), 1.4e13), S.BR.READER, None),
            (_doc("mid", date(2026, 10, 30), 5e12), S.BR.READER, None), (_doc("last-year", date(2026, 7, 20), 2e13), S.BR.READER, None),
            (_doc("no-price", date(2026, 11, 1), None), S.BR.READER, None)]
    assert [t[0]["link"] for t in S.order(todo, TODAY)] == ["big-older", "mid", "small-new", "no-price", "last-year"]


def _runs_until(read_first, todo_all, per_run):
    """Runs of `per_run` documents (a reader's share of a run) until every link in `read_first` is read, taking order() each run. Pure."""
    left, runs = list(todo_all), 0
    while any(t[0]["link"] in read_first for t in left):
        runs += 1
        took = S.order(left, TODAY)[:per_run]
        left = [t for t in left if t not in took]
    return runs


def test_the_largest_banks_are_read_in_the_first_run_instead_of_several():
    # 160 bank results filings in season: the four largest filed early (mid-October), the others later; a reader's share is about 6 a run
    big = [(_doc(s, date(2026, 10, 17) - timedelta(days=i), 1.0e13 - i * 1e12), S.BR.READER, None)
           for i, s in enumerate(("HDFCBANK", "ICICIBANK", "SBIN", "AXISBANK"))]
    rest = [(_doc(f"BANK{i}", date(2026, 11, 25) - timedelta(days=i % 40), 1e10 + i), S.BR.READER, None) for i in range(156)]
    want = {"HDFCBANK", "ICICIBANK", "SBIN", "AXISBANK"}
    after = _runs_until(want, big + rest, 6)

    def newest_first(todo, today=None):             # the order before: results first, newest first
        return sorted(todo, key=lambda x: (x[0]["kind"] != R.RESULTS, -(x[0]["filed"] or date.min).toordinal()))
    left, before = big + rest, 0
    while any(t[0]["link"] in want for t in left):
        before += 1
        took = newest_first(left)[:6]
        left = [t for t in left if t not in took]
    assert after == 1 and before >= 20, (before, after)                # measured: the largest banks first run vs about 27 runs before


def test_roa_is_read_from_its_own_line_only_and_roe_from_its_own_both_ways():
    # the layout that misled bank-deck-2 (a made-up page): both lines, one after the other, in either order
    for body in ("ROA (%) 1.17 1.11 1.19\nROE (%) 19.0 18.5 18.9\n", "ROE (%) 19.0 18.5 18.9\nROA (%) 1.17 1.11 1.19\n"):
        got = _kpis(H + body)
        assert got[("roa", "Q2 FY27")] == 1.19 and got[("roe", "Q2 FY27")] == 18.9, body
    assert ("roe", "Q2 FY27") not in _kpis(H + "ROA (%) 1.17 1.11 1.19\n")              # RoA alone: no RoE
    assert ("roa", "Q2 FY27") not in _kpis(H + "ROE (%) 19.0 18.5 18.9\n")              # RoE alone: no RoA
    roa = next(s.label for s in BD.SPECS if s.kpi == "roa")
    assert roa.search("RoAA 1.1%") and roa.search("Return on average assets 1.1%")
    assert not roa.search("RoAE 15.2%") and not roa.search("Return on average equity 15.2%") and not roa.search("ROE (%) 19.0")


def test_the_largest_companys_presentation_is_read_before_a_small_companys_results_and_its_own_results_first():
    def d(link, kind, filed, mcap):
        return ({"link": link, "kind": kind, "filed": filed, "market_cap": mcap}, "cement-deck-2", None)
    todo = [d("small-results", R.RESULTS, date(2026, 11, 10), 5e10), d("big-deck", R.DECK, date(2026, 10, 19), 3e12),
            d("big-results", R.RESULTS, date(2026, 10, 19), 3e12), d("big-call", R.CALL, date(2026, 10, 21), 3e12),
            d("old-results", R.RESULTS, date(2026, 7, 20), 3e12), d("old-deck", R.DECK, date(2026, 7, 25), 3e12)]
    assert [t[0]["link"] for t in S.order(todo, TODAY)] == ["big-results", "big-call", "big-deck", "small-results", "old-results", "old-deck"]
    assert "(d.kind = 'Results filing') DESC" in S.ORDER and S.ORDER.index("market_cap") < S.ORDER.index("d.kind")
