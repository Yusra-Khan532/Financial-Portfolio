"""Task #923 (the coordinator, 27 Dec 2026): a lender's measures shown on one basis across the quarters, the capital ratio always standalone,
the other basis in the cell's note, and a move of more than 2 points in one quarter held for the eye on every path."""
import re
from datetime import date

from finlit.ask import kpicards as KC
from finlit.kpireg import nbfc_results as NR
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

# the member-text guard's pattern (a working name, a path, a module, a code identifier or a task number never reaches a page)
MEMBER_TEXT_WORKING = re.compile(r"RESULTS-READER|ANSWER-FORMAT|coordinator|\bsession\b|kpireg|\.py\b|#\d+|\btask\s*\d+|\b[a-z]+_[a-z0-9_]+\b")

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


FIN = R.for_classification("Finance", "Holding Company")
BI = next((k.applies[0] for k in FIN.kpis if k.id == "car" and k.applies), "Non Banking Financial Company (NBFC)")
TODAY = date(2026, 12, 20)


def _block(values):
    body = S.table(FIN, [{"symbol": "ZZL", "name": "ZZ Lender", "basic_industry": BI}], values, [], {}, TODAY, None)
    return {"symbol": "ZZL", "industry": FIN.name, "kpis": R.public(FIN)["kpis"], "company": body["companies"][0], "quarters": body["quarters"],
            "held": body.get("held", [])}


def test_the_hold_is_decided_in_the_table_from_the_whole_series_and_the_answer_leaves_the_quarter_out_saying_it_is_held():
    rows = [_v("car", Q[0], 21.0, "standalone"), _v("car", Q[1], 20.8, "standalone"), _v("car", Q[2], 20.6, "standalone"),
            _v("car", Q[3], 20.9, "standalone"), _v("car", Q[4], 9.0, "standalone")]
    keep, gone = S.withdraw(rows)
    assert gone == [] and len(keep) == 5                                    # withdraw holds nothing: the table does
    block = _block(keep)
    assert len(block["held"]) == 1 and block["held"][0]["points"] == 2.1    # 10% of 20.9 is larger than 2 points
    assert [q["periodEnd"] for q in block["quarters"]][0] == Q[4].isoformat()          # the held newest quarter stays in the window
    cells = {c["periodEnd"]: c for c in block["company"]["kpis"]["car"]}
    for end, side in ((Q[3], "after"), (Q[4], "before")):
        c = cells[end.isoformat()]
        assert c["value"] is None and c["reason"] == c["status"] == "held" and c["document"]["link"] == f"L{end.isoformat()}"
        assert c["why"] == (f"FinLit isn't showing this figure: it is more than 2.1 points apart from the quarter {side}, and FinLit couldn't "
                            "confirm the reason in the filing.")
        assert "not read" not in c["why"] and not MEMBER_TEXT_WORKING.search(c["why"])
    answer = KC.card(block, ["car"])                                        # the ask path reads the same block: the held quarters are not in it
    text = "\n".join(answer["lines"] if isinstance(answer, dict) and "lines" in answer else [str(answer)])
    assert "9%" not in text and "20.9" not in text and "20.6" in text


def test_the_capital_ratios_line_is_two_points_or_a_tenth_of_the_earlier_figure_whichever_is_larger():
    assert S.move_line("car", 17.0) == 2.0 and S.move_line("car", 80.0) == 8.0 and S.move_line("gnpa", 80.0) == 2.0
    mu = [{**_v("car", Q[3], 30.55, "standalone"), "symbol": "MUFIN"}, {**_v("car", Q[4], 27.73, "standalone"), "symbol": "MUFIN"}]
    fino = [{**_v("car", Q[3], 82.58, "standalone"), "symbol": "FINOPB"}, {**_v("car", Q[4], 79.89, "standalone"), "symbol": "FINOPB"}]
    assert S.move_holds(mu)[1] == [] and S.move_holds(fino)[1] == []        # 2.82 under 3.06; 2.69 under 8.26
    assert len(S.move_holds([_v("car", Q[3], 17.0, "standalone"), _v("car", Q[4], 14.9, "standalone")])[1]) == 1


def test_the_per_row_door_leaves_the_hold_to_the_whole_series():
    rows = [_v("car", Q[4], 9.0, "standalone")]                             # one quarter alone cannot be held or released
    assert S.shown(rows) == rows


def test_a_capital_ratio_move_passes_when_the_same_filings_net_worth_moves_the_same_way_by_15_percent():
    def worth(end, crore, link="F"):
        return {**_v(NR.NET_WORTH, end, crore, "standalone"), "unit": "crore", "link": link}
    car = [_v("car", Q[2], 20.40, "standalone"), _v("car", Q[3], 34.17, "standalone")]
    kept, holds = S.move_holds(car + [worth(Q[2], 65244.09), worth(Q[3], 108297.48)])        # Shriram Finance's capital raise
    assert holds == [] and {r["period_end"] for r in kept if r["kpi"] == "car"} == {Q[2], Q[3]}
    for w in ([worth(Q[2], 65244.09), worth(Q[3], 70000.0)],                                    # up 7%: not enough
              [worth(Q[2], 108297.48), worth(Q[3], 65244.09)],                                  # net worth falls while the ratio rises
              [worth(Q[2], 65244.09, "F1"), worth(Q[3], 108297.48, "F2")],                      # two filings, none printing both dates
              [worth(Q[2], 65244.09), worth(Q[3], 108297.48), worth(Q[2], 65244.09, "G"), worth(Q[3], 66000.0, "G")]):   # filings disagree
        assert len(S.move_holds(car + w)[1]) == 1, w
    kept, holds = S.move_holds([_v("gnpa", Q[2], 1.0, "standalone"), _v("gnpa", Q[3], 4.0, "standalone"), worth(Q[2], 1.0), worth(Q[3], 9.0)])
    assert len(holds) == 1                                                  # the release is the capital ratio's only


def test_only_figures_in_percent_are_compared():
    rows = [{**_v("gnpa", Q[2], 1000.0, "standalone"), "unit": "crore"}, {**_v("gnpa", Q[3], 3000.0, "standalone"), "unit": "crore"}]
    assert S.move_holds(rows)[1] == []


def test_a_bank_with_consolidated_in_three_quarters_and_standalone_in_five_shows_standalone():
    vals = [_v("gnpa", e, 2.0, "standalone", sym="ZZB") for e in Q] + [_v("gnpa", e, 2.1, "consolidated", sym="ZZB") for e in Q[2:]]
    assert {v["basis"] for v in S.one_basis(vals, Q)} == {"standalone"}


def test_gross_stage_3_carries_the_rbi_norms_figure_of_the_same_filing_as_a_sentence():
    st = [_v("gnpa", e, 3.25, "standalone") for e in Q]
    rbi = [{**_v(NR.RBI_GNPA, Q[4], 4.44, "standalone"), "link": f"L{Q[4].isoformat()}"}]
    block = _block(st + rbi)
    cell = next(c for c in block["company"]["kpis"]["gnpa"] if c["periodEnd"] == Q[4].isoformat())
    assert cell["basisNote"] == "Standalone. The company also prints 4.44% on RBI's norms."
    other = next(c for c in block["company"]["kpis"]["gnpa"] if c["periodEnd"] == Q[3].isoformat())
    assert other["basisNote"] == "Standalone."
    assert NR.RBI_GNPA not in {k.id for k in FIN.kpis} and NR.NET_WORTH not in {k.id for k in FIN.kpis}     # never a figure of their own


def test_each_quarter_is_compared_by_the_row_the_table_would_show():
    deck = {**_v("gnpa", Q[3], 9.0, "standalone"), "kind": "Investor presentation", "link": "deck"}      # pick() shows the filing's 1.3
    rows = [_v("gnpa", Q[2], 1.2, "standalone"), _v("gnpa", Q[3], 1.3, "standalone"), deck]
    assert S.move_holds(rows)[1] == []
    rows = [_v("gnpa", Q[2], 1.2, "standalone"), {**deck, "value": 1.25}, _v("gnpa", Q[3], 4.0, "standalone")]
    assert len(S.move_holds(rows)[1]) == 1                                  # the filing's 4.0 shows, not the deck's 1.25 listed first: held


def test_a_figure_read_right_by_eye_is_never_held_and_its_unchecked_neighbour_still_is():
    es = [{**_v("gnpa", Q[3], 5.40, "standalone"), "symbol": "ESAFSFB"}, {**_v("gnpa", Q[4], 2.84, "standalone"), "symbol": "ESAFSFB"}]
    kept, holds = S.move_holds(es)
    assert holds == [] and len(kept) == 2                                   # both in CHECKED
    one = [{**_v("gnpa", Q[2], 9.0, "standalone"), "symbol": "ESAFSFB"}, es[0]]
    kept, holds = S.move_holds(one)
    assert len(holds) == 1 and [r["value"] for r in kept] == [5.40]         # the checked one shows, the other is held
    assert S.checked("ESAFSFB", "gnpa", Q[4], 2.84) == {"document": "results filing of 29 Oct 2026", "page": 5, "read": "2026-12-27"}
    assert S.checked("ESAFSFB", "gnpa", Q[4].isoformat(), 2.840000001) and S.checked("ESAFSFB", "gnpa", Q[4], 2.85) is None
    assert all(set(v) == {"document", "page", "read"} for v in S.CHECKED.values())


def test_kept_helper_rows_never_touch_a_measures_coverage_and_the_note_holds_no_working_name():
    car = [_v("car", e, 20.0, "standalone") for e in Q]
    helpers = [{**_v(NR.NET_WORTH, e, 60000.0, "standalone"), "unit": "crore"} for e in Q] + [_v(NR.RBI_GNPA, e, 4.0, "standalone") for e in Q]
    plain, more = S.table(FIN, [{"symbol": "ZZL", "name": "Z", "basic_industry": BI}], car, [], {}, TODAY), \
        S.table(FIN, [{"symbol": "ZZL", "name": "Z", "basic_industry": BI}], car + helpers, [], {}, TODAY)
    assert plain["coverage"] == more["coverage"]
    note = S.basis_note({**_v("gnpa", Q[4], 3.25, "standalone"), "otherBasis": {"basis": "consolidated", "value": 3.1, "unit": "%"}}, 4.44)
    assert note == "Standalone. Consolidated: 3.1%. The company also prints 4.44% on RBI's norms." and not MEMBER_TEXT_WORKING.search(note)
