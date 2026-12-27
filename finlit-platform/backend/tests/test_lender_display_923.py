"""Task #923 (the coordinator, 27 Dec 2026): a lender's measures shown on one basis across the quarters, the capital ratio always standalone,
the other basis in the cell's note, and a move of more than 2 points in one quarter held for the eye on every path."""
from datetime import date

from finlit.kpireg import service as S

Q = [date(2025, 9, 30), date(2025, 12, 31), date(2026, 3, 31), date(2026, 6, 30), date(2026, 9, 30)]


def _v(kpi, end, value, basis, sym="ZZL", link="L", quote="q"):
    return {"symbol": sym, "kpi": kpi, "period_end": end, "period": S.quarter_label(end), "value": value, "unit": "%", "basis": basis,
            "link": f"{link}{end.isoformat()}", "quote": quote, "source": "rules", "kind": "Results filing", "filed": date(2026, 10, 19),
            "page": 11, "id": 1, "made_at": None, "reader": "nbfc-results-9"}


def test_consolidated_only_when_every_quarter_has_it_else_standalone_with_the_other_basis_in_the_note():
    st = [_v("gnpa", e, 1.2 + i / 10, "standalone") for i, e in enumerate(Q)]
    some = [_v("gnpa", e, 1.0, "consolidated") for e in Q[2:]]
    got = S.one_basis(st + some, Q)
    assert {v["basis"] for v in got} == {"standalone"} and len(got) == 5
    by = {v["period_end"]: v for v in got}
    assert by[Q[4]]["otherBasis"] == {"basis": "consolidated", "value": 1.0, "unit": "%"} and "otherBasis" not in by[Q[0]]
    assert S.basis_note(by[Q[4]]) == "Standalone. Consolidated: 1%."
    full = [_v("gnpa", e, 1.0, "consolidated") for e in Q]
    got = S.one_basis(st + full, Q)
    assert {v["basis"] for v in got} == {"consolidated"} and all(v["otherBasis"]["basis"] == "standalone" for v in got)


def test_the_capital_ratio_is_always_standalone_and_says_so():
    vals = [_v("car", e, 20.0, "standalone") for e in Q] + [_v("car", e, 19.0, "consolidated") for e in Q]
    got = S.one_basis(vals, Q)
    assert {v["basis"] for v in got} == {"standalone"}
    assert S.basis_note(got[0]).startswith("Standalone (the capital ratio is the company's own).")


def test_other_measures_and_unnamed_bases_pass_as_they_are():
    vals = [_v("nim", Q[0], 4.0, "standalone"), _v("gnpa", Q[0], 1.0, None), _v("gnpa", Q[0], 1.1, "realisation less EBITDA")]
    assert S.one_basis(vals, Q) == vals


def test_a_move_of_more_than_two_points_in_one_quarter_holds_both_quarters_with_their_quotes():
    rows = [_v("gnpa", Q[0], 1.59, "standalone", quote="Gross 1.59%"), _v("gnpa", Q[1], 21.45, "standalone", quote="Gross 21.45%"),
            _v("gnpa", Q[3], 1.20, "standalone"), _v("gnpa", Q[4], 3.10, "standalone"), _v("nnpa", Q[0], 0.5, "standalone"),
            _v("gnpa", Q[1], 1.56, "consolidated")]
    kept, holds = S.move_holds(rows)
    assert {(r["kpi"], r["period_end"], r["basis"]) for r in kept} == {("gnpa", Q[3], "standalone"), ("gnpa", Q[4], "standalone"),
                                                                       ("nnpa", Q[0], "standalone"), ("gnpa", Q[1], "consolidated")}
    assert len(holds) == 1 and [q["quote"] for q in holds[0]["quarters"]] == ["Gross 1.59%", "Gross 21.45%"]
    assert holds[0]["why"] == "a move of more than 2 points in one quarter"


def test_quarters_not_next_to_each_other_are_not_compared():
    kept, holds = S.move_holds([_v("gnpa", Q[0], 1.0, "standalone"), _v("gnpa", Q[2], 4.0, "standalone")])
    assert holds == [] and len(kept) == 2


def test_a_held_value_is_left_out_on_every_path_and_its_document_reads_not_read_yet():
    rows = [_v("car", Q[3], 20.9, "standalone"), _v("car", Q[4], 9.0, "standalone")]
    assert S.shown(rows) == []
    held: list = []
    keep, gone = S.withdraw(rows, held)
    assert keep == [] and len(held) == 1 and sorted(gone) == sorted([("car", f"L{Q[3].isoformat()}"), ("car", f"L{Q[4].isoformat()}")])
