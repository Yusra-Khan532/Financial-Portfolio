"""Task #867 (the owner's signed-in check of 22 Dec 2026, point 5): "What was HDFC Bank's latest net profit?" said the CEO cited a quarterly profit
of "₹19.5 billion" and, in the same answer, "₹195.1 billion": one amount at two scales, ten times apart (a call's "19.5 thousand crore" read as
billions). A money figure not found in what the answer read, while the same answer states a found figure a power of ten away from it, is that
figure at the wrong scale and is replaced by it (ask/figcheck.py scale_slips, run in ask/api.py figure_check before the figures are counted)."""
import asyncio
import inspect
import json

from finlit.ask import api, figcheck

RESULTS = [("get_quarter_results", {"symbol": "HDFCBANK"},
            json.dumps({"data": {"unit": "Rs crore", "statementBasis": "standalone",
                                 "quarters": [{"quarter": "Sep 2026", "netProfit": 19510.4, "revenue": 87460.2}]}}))]
ANSWER = ("HDFC Bank's latest quarterly net profit was ₹195.1 billion (standalone, quarter to Sep 2026).\n"
          "- The CEO cited quarterly PAT of ₹19.5 billion, up about 12.7% if trading gains are excluded\n"
          "- Revenue ₹87,460 Cr in the quarter")


def test_the_owners_answer_states_one_amount_at_one_scale():
    text, slips = figcheck.scale_slips(ANSWER, RESULTS)
    assert slips == [{"was": "₹19.5 billion", "now": "₹195.1 billion"}]
    assert "₹19.5 billion" not in text and text.count("₹195.1 billion") == 2
    assert "12.7%" in text and "₹87,460 Cr" in text                          # nothing else is touched
    assert text.split("\n")[0] == ANSWER.split("\n")[0]


def test_a_slip_across_units_and_both_directions_is_mended():
    # crore against billion: 19,510 Cr is ₹195.1 billion, so "₹1,951 Cr" (a tenth) and "₹1.95 lakh crore" (ten times) are slips of it
    for wrong in ("₹1,951 Cr", "₹1.95 lakh crore", "Rs 1,95,100 crore"):
        text, slips = figcheck.scale_slips(f"Net profit ₹19,510 Cr.\n- Profit {wrong} this quarter", RESULTS)
        assert slips and slips[0]["was"] == wrong and slips[0]["now"] == "₹19,510 Cr", wrong


def test_figures_found_in_the_reads_unrelated_amounts_and_short_figures_are_left_alone():
    same = [
        "Net profit ₹19,510 Cr and revenue ₹87,460 Cr.\n- Both read from the results",          # both found
        "Net profit ₹19,510 Cr.\n- A dividend of ₹2,476 Cr was paid",                         # not found, but no power of ten of a found figure
        "Net profit ₹19,510 Cr.\n- About ₹20 billion of it from fees",                         # two significant digits: never matched by chance
        "Net profit ₹19,510 Cr.\n- 19.5% of it from fees",                                    # a percent is not an amount
        "Net profit ₹19.5 billion.\n- That is the figure",                                    # no found figure to mend it from
    ]
    for t in same:
        assert figcheck.scale_slips(t, RESULTS) == (t, []), t
    assert figcheck.scale_slips(ANSWER, []) == (ANSWER, [])


def test_the_answer_route_mends_the_slip_before_the_figures_are_counted():
    result = {"text": ANSWER, "stop": "end_turn"}
    messages = [{"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": RESULTS[0][0], "input": RESULTS[0][1]}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": RESULTS[0][2]}]}]
    fc = asyncio.run(api.figure_check(None, result, {"messages": messages, "cards": []}, checking=True))
    assert "₹19.5 billion" not in result["text"] and fc["replaced"] is True and fc["slips"] == 1
    got = {i["text"]: i["found"] for i in fc["items"]}
    assert got["₹195.1 billion"] is True and "₹19.5 billion" not in got
    assert "₹195.1 billion (standalone)" in result["text"].split("\n")[1] and fc["labelled"] == 1
    src = inspect.getsource(api.figure_check)
    assert "figcheck.scale_slips(result[\"text\"], reads)" in src and "figcheck.profit_basis(result[\"text\"], reads)" in src
    assert "figcheck.basis_line(result[\"text\"], gaps, reads, switch_on)" in src


BOTH = [("get_financials", {"symbol": "HDFCBANK", "period": "quarterly"},
         json.dumps({"data": {"statementBasis": "standalone", "profitAndLoss": {"netProfit": [17830.6, 19510.4]},
                              "otherBasis": {"statementBasis": "consolidated", "profitAndLoss": {"netProfit": [18627.1, 20402.9]}}}}))]


def test_an_unlabelled_profit_figure_names_the_basis_of_the_read_it_is_found_in():
    text, n = figcheck.profit_basis("HDFC Bank's latest quarterly net profit was ₹19,510 Cr.\n- The group's profit was ₹20,403 Cr", BOTH)
    assert n == 2 and "₹19,510 Cr (standalone)" in text and "₹20,403 Cr (consolidated)" in text
    # the owner's answer, once its slip is mended: the CEO's figure is the standalone one FinLit holds
    slipped, _ = figcheck.scale_slips(ANSWER, RESULTS)
    text, n = figcheck.profit_basis(slipped, RESULTS)
    assert n == 1 and "The CEO cited quarterly PAT of ₹195.1 billion (standalone)" in text


def test_a_labelled_line_a_figure_not_in_a_read_with_a_basis_and_other_figures_are_left_alone():
    same = [
        "Standalone net profit ₹19,510 Cr; consolidated ₹20,403 Cr.",                     # already named
        "Net profit was ₹19,620 Cr, the CEO said on the call.",                           # not in the results read: its basis is not known
        "Revenue ₹87,460 Cr in the quarter.",                                             # not a profit line
        "Net profit grew 9.4% on the year.",                                              # not an amount
    ]
    for t in same:
        assert figcheck.profit_basis(t, BOTH) == (t, 0), t
    assert figcheck.profit_basis("Net profit ₹19,510 Cr.", [("x", {}, "19510.4")]) == ("Net profit ₹19,510 Cr.", 0)   # a read naming no basis


FIN = [("get_financials", {"symbol": "HDFCBANK", "period": "quarterly"},
        json.dumps({"data": {"statementBasis": "standalone",
                             "profitAndLoss": {"periods": ["Jun 2026", "Sep 2026"], "rows": {"netProfit": [17830.6, 19510.4]}},
                             "otherBasis": {"statementBasis": "consolidated",
                                            "profitAndLoss": {"periods": ["Jun 2026", "Sep 2026"], "rows": {"netProfit": [18627.1, 20402.9]}}}}}))]


def test_the_other_basis_is_given_from_the_read_when_the_company_files_both():
    # task #867 5(c): the owner's check asks for both bases when both are filed; the answer gave one
    ans = "HDFC Bank's latest quarterly net profit was ₹19,510 Cr (standalone).\n- Up 9.4% on the year"
    text, line = figcheck.both_bases(ans, FIN)
    assert line == "- Consolidated net profit, Sep 2026: ₹20,403 Cr (FinLit's results)"
    assert text.split("\n") == [ans.split("\n")[0], line, "- Up 9.4% on the year"]
    # the owner's answer, mended and labelled first, then given both bases
    slipped, _ = figcheck.scale_slips("Net profit was ₹195.1 billion.\n- The CEO cited PAT of ₹19.5 billion", FIN)
    based, _ = figcheck.profit_basis(slipped, FIN)
    text, line = figcheck.both_bases(based, FIN)
    assert line and "₹195.1 billion (standalone)" in text and "Consolidated net profit, Sep 2026: ₹20,403 Cr" in text


def test_no_other_basis_line_when_named_not_held_or_not_matched():
    named = "Standalone net profit ₹19,510 Cr; consolidated ₹20,403 Cr."
    assert figcheck.both_bases(named, FIN) == (named, None)                                   # both named already
    assert figcheck.both_bases("Net profit ₹19,510 Cr.", BOTH[:0] + RESULTS) == ("Net profit ₹19,510 Cr.", None)   # no otherBasis held
    assert figcheck.both_bases("Net profit ₹21,000 Cr.", FIN) == ("Net profit ₹21,000 Cr.", None)                  # not a figure of the read
    assert figcheck.both_bases("Revenue ₹87,460 Cr.", FIN) == ("Revenue ₹87,460 Cr.", None)                         # not a profit line
    assert figcheck._indian(195104.4) == "1,95,104" and figcheck._indian(20402.9) == "20,403" and figcheck._indian(812.25) == "812.2"


def test_one_place_decides_the_basis_line():
    # with both bases read: the other basis's figure, whatever the switch; with one basis read: B7's line, only with the switch on
    ans = "HDFC Bank's latest quarterly net profit was ₹19,510 Cr (standalone)."
    gaps = figcheck.basis_gaps(ans)
    text, said = figcheck.basis_line(ans, gaps, FIN, switch_on=False)
    assert said == "both" and "Consolidated net profit, Sep 2026: ₹20,403 Cr" in text
    bare = "HDFC Bank's net profit was ₹19,510 Cr."
    one = figcheck.basis_line(bare, figcheck.basis_gaps(bare), BOTH[:0] + RESULTS, switch_on=True)
    assert one[1] == "one" and one[0].endswith(figcheck.BASIS_SAID.format(basis="standalone"))
    assert figcheck.basis_line(bare, figcheck.basis_gaps(bare), RESULTS, switch_on=False) == (bare, None)
