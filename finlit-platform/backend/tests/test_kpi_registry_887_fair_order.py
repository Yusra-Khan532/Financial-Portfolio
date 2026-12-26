"""Task #887 (23 Dec 2026, the live run of 22:42Z): the kpi-registry job reads at most `limit` documents a run across all its readers. Taking
them results-first and newest-first over every industry together let thirty-odd industries' newer results filings fill each run, so the banks'
October results filings (bank-results-3) were never reached: one bank filing read in two runs. Each reader now takes its turn: its own list in
the same order (results first, newest first), the readers one document each in turn, in READERS' order (the regulators' formats first)."""
from __future__ import annotations

from datetime import date, timedelta

from finlit.kpireg import registry as R
from finlit.kpireg import service as S


def _doc(link, kind=R.RESULTS, filed=date(2026, 11, 20)):
    return {"link": link, "kind": kind, "filed": filed}


def test_one_industrys_newer_filings_never_crowd_out_another_readers_older_ones():
    # 300 newer results filings of a deck reader's industry, and 40 bank results filings of mid-October
    newer = [(_doc(f"fmcg-{i}", filed=date(2026, 11, 20) - timedelta(days=i % 20)), "fmcg-deck-1", None) for i in range(300)]
    banks = [(_doc(f"bank-{i}", filed=date(2026, 10, 18) - timedelta(days=i)), S.BR.READER, None) for i in range(40)]
    got = S.order(newer + banks)[:200]
    readers = [r for _, r, _ in got]
    assert readers.count(S.BR.READER) == 40 and readers.count("fmcg-deck-1") == 160               # every bank filing within the run's 200
    assert got[0][1] == S.BR.READER                                                                # the regulators' formats first in each turn
    assert [t[0]["link"] for t in got if t[1] == S.BR.READER][:3] == ["bank-0", "bank-1", "bank-2"]   # each reader still newest first


def test_each_reader_keeps_results_first_and_newest_first_and_the_turns_follow_readers_order():
    todo = [(_doc("it-deck", R.DECK, date(2026, 11, 1)), S.DR.IT_READER, None),
            (_doc("it-res-old", R.RESULTS, date(2026, 7, 10)), S.DR.IT_READER, None),
            (_doc("it-res-new", R.RESULTS, date(2026, 10, 10)), S.DR.IT_READER, None),
            (_doc("nbfc-res", R.RESULTS, date(2026, 10, 20)), S.NR.READER, None),
            (_doc("bank-deck", R.DECK, date(2026, 11, 5)), S.BD.READER, None),
            (_doc("bank-res", R.RESULTS, date(2026, 10, 18)), S.BR.READER, None)]
    # 26 Dec (train 36): the latest season first (120 days), so IT's July results filing comes after its November presentation
    assert [t[0]["link"] for t in S.order(todo, date(2026, 12, 26))] == ["bank-res", "bank-deck", "nbfc-res", "it-res-new", "it-deck", "it-res-old"]


def test_a_reader_not_in_readers_takes_its_turn_after_them_and_nothing_is_lost():
    todo = [(_doc("x-1"), "unknown-1", None), (_doc("bank-1"), S.BR.READER, None), (_doc("x-2", filed=date(2026, 12, 1)), "unknown-1", None)]
    got = [t[0]["link"] for t in S.order(todo)]
    assert got == ["bank-1", "x-2", "x-1"] and sorted(got) == sorted(t[0]["link"] for t in todo)
    assert S.order([]) == []
