"""What a reader found wrong or missing in the company answers (the coordinator's 31 points, 28 Dec 2026), each with its near misses."""
import re

import pytest
from test_answer_about import first
from test_answer_compare import FIVE
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answerfill as F
from finlit.ask import answermeasure as M
from finlit.ask import companywords as W

ALL = ("free", "paid")


def results(sym, name, question, levels=ALL):
    return F.results(sym, name, FIVE[sym], question=question, lender="bank" if sym == "HDFCBANK" else False, words=W.company_words(sym, levels))


# ---------------------------------------------------------------------------------- 1. a reason stands only beside the line it can move
@pytest.mark.parametrize("text, margin, sales", [
    ("commodity costs linked to the West Asia conflict and losses on its investments", "commodity costs linked to the West Asia conflict", ""),
    ("higher fuel, freight and packaging costs", "higher fuel, freight and packaging costs", ""),                       # nothing dropped: the words as they stand
    ("weak demand and higher finance costs", "weak demand", "weak demand"),
    ("higher finance costs", "", ""), ("soda ash oversupply", "soda ash oversupply", "soda ash oversupply"),
    ("fewer orders, raw material costs and a one-time charge", "fewer orders and raw material costs", "fewer orders")])
def test_a_reason_is_told_only_for_what_it_can_move(text, margin, sales):
    assert (W.touching(text, "margin"), W.touching(text, "sales"), W.touching(text, "profit")) == (margin, sales, text)


def test_why_a_margin_fell_names_the_costs_and_never_the_investments():
    line = first(results("MARUTI", "Maruti Suzuki India", "Why did Maruti's margins fall this quarter?"))
    assert "operating margin fell to" in line and line.endswith("For the quarter, the company named commodity costs linked to the West Asia conflict.") and "investments" not in line


def test_why_profit_fell_keeps_both_reasons():
    assert "named commodity costs linked to the West Asia conflict and losses on its investments" in first(results("MARUTI", "Maruti Suzuki India", "Why did Maruti's profit fall this quarter?"))


def test_why_sales_moved_starts_with_the_sales_and_borrows_no_reason_from_the_profit():
    line = first(results("MARUTI", "Maruti Suzuki India", "Why did Maruti's sales rise this quarter?"))
    assert re.match(r"Maruti Suzuki India's revenue rose [\d.]+% to ₹[\d,]+ crore in the Sep 2026 quarter, from ₹[\d,]+ crore a year earlier\. FinLit's figures don't show why\.", line)
    assert "named" not in line and "Its net profit fell" in line


def test_a_report_that_mixes_the_two_is_told_with_them_apart():
    said = W.aside("Its operating margin fell from 12.0%; the company named commodity costs linked to the West Asia conflict and losses on its investments.")
    assert said.endswith("the company named commodity costs linked to the West Asia conflict, and losses on its investments, which are not part of that margin.")
    for same in ("Its operating margin fell; the company named commodity costs.", "Its profit fell; the company named commodity costs and losses on its investments.", "The company named lower demand."):
        assert W.aside(same) == same
    assert "which are not part of that margin" in D.to_text(results("MARUTI", "Maruti Suzuki India", "Why did Maruti's margins fall this quarter?"))


# ---------------------------------------------------------------------------------- 2. what lies behind: only what tells of the company
@pytest.mark.parametrize("text, key, told", [
    ("Money policy matters through the rupee and borrowing: heavy borrowers such as Adani Enterprises and Vedanta are exposed to the cost of debt.", "debt", False),
    ("Adani Enterprises' borrowings rose after it built an airport.", "debt", True), ("Vedanta carries the most debt; Adani Enterprises runs airports.", "debt", False),
    ("Vedanta's debt fell, while Adani Enterprises' borrowings rose.", "debt", True), ("Makers such as Adani Enterprises, whose margin narrowed, sit closest to prices.", "margin", True)])
def test_a_sentence_must_tell_of_the_company_itself(text, key, told):
    assert M._acts({"text": text, "section": "risk"}, ["Adani Enterprises"], key) is told


def test_the_borrowings_of_a_company_carry_no_general_sentence():
    behind = M._behind([{"symbol": "ADANIENT", "name": "Adani Enterprises", "words": W.company_words("ADANIENT", ALL)}], "debt", ["2026-09-30"], False)
    assert not any("dollar-priced" in s["text"] for s in behind)


# ---------------------------------------------------------------------------------- 4. words of a report have the report among the sources
def test_treasury_income_names_the_report_it_was_read_in():
    doc = D.with_sources(results("HDFCBANK", "HDFC Bank", "Explain HDFC Bank's latest results"))
    verdict = doc["blocks"][0]
    names = {s["id"]: s["name"] for s in block(doc, "sources")["items"]}
    assert "treasury income fell" in verdict["text"] and any("FinLit Learn" in names[i] for i in verdict["sources"])


# ---------------------------------------------------------------------------------- 5. one rule for "large": before tax against before tax
@pytest.mark.parametrize("exc, disc, want", [(218.0, 0, []), (300.0, 0, ["exceptional_items"]), (0, 190.0, ["discontinued_profit"]), (0, 180.0, []), (-1643.0, 0, ["exceptional_items"])])
def test_a_one_off_is_measured_against_the_profit_it_sits_in(exc, disc, want):
    rows = {"exceptional_items": [exc], "discontinued_profit": [disc], "profit_before_tax": [1955.0], "net_profit": [1257.0]}
    assert [k for k, _ in F.large(rows, 0)] == want
