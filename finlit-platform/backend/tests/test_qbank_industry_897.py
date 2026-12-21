"""Task #897: plain industry questions are routed to the right bucket of the team's question bank (ask/qbank.py).

A3-odd measured that qbank.classify sent 57 of the 110 industry questions of the Learn aspects (learn/aspect_meta.py META, kept here as
tests/fixtures/qbank/industry_questions_897.json) to a bucket outside the intended ones, 19 of them to Mutual funds: the bank is written about one
company or one fund, so "this industry" had no close neighbour and the rare word "industry" pulled the question to MFD-27 ("How big is the Indian
mutual fund industry"). Measured after the fix: 10 of 110 outside the intended buckets, none in Mutual funds, and the bank's own questions classify
as well as before or better (leave-one-out, 327 -> 329 of 596 main buckets right, none lost).

21 Dec 2026: the set is read from learn/aspect_meta.py META itself now that it is on main (A3-odd's #1953, task #871), so the labels never drift;
the copy in tests/fixtures/qbank/ is gone. META carries the two labels agreed with A3-odd (taxes also XIM, world also COM): 8 of 110 outside.
"""
from __future__ import annotations

import pytest

from finlit.ask import qbank
from finlit.learn.aspect_meta import META

SET = [{"aspect": key, "question": q, "buckets": list(buckets)} for key, (_, questions, buckets, _) in META.items() for q in questions]


def test_the_set_is_the_110_questions_of_the_55_aspects():
    assert len(SET) == 110 and len({r["aspect"] for r in SET}) == 55


def test_industry_questions_go_to_their_buckets_and_never_to_mutual_funds():
    got = [(r["question"], r["buckets"], qbank.classify(r["question"]).bucket) for r in SET]
    wrong = [g for g in got if g[2] not in g[1]]
    assert not [g for g in got if g[2] == "MFD" and "MFD" not in g[1]], "no industry question goes to Mutual funds"
    assert len(wrong) <= 8, wrong                       # 57 before task #897, 10 after it; 8 with META's agreed labels (taxes XIM, world COM)


@pytest.mark.parametrize("q,bucket", [
    ("What is the industry's P/E?", "COM"),
    ("How much debt does this industry carry?", "COM"),
    ("What is the industry's net margin?", "COM"),
    ("Who are the biggest companies in this industry?", "COM"),
    ("What did the industry return over a year?", "MKT"),
    ("How much PLI money went to this industry?", "FIS"),
    ("How do interest rates affect this industry?", "CBK"),
    ("What rules affect this industry?", "REG"),
    ("Were there mergers or demergers in this industry?", "DEA"),
])
def test_the_examples_the_task_names(q, bucket):
    assert qbank.classify(q).bucket == bucket


@pytest.mark.parametrize("q,bucket", [
    ("How big is the Indian mutual fund industry, and how fast is it growing?", "MFD"),     # MFD-27 itself stays a fund question
    ("Which mutual funds invest most in the banking sector?", "MFD"),
    ("What are the current interest rates on PPF, SCSS and Sukanya Samriddhi?", "PFT"),     # "interest rates" alone is not the RBI's
])
def test_funds_and_other_buckets_keep_their_questions(q, bucket):
    assert qbank.classify(q).bucket == bucket


def test_the_frame_is_an_industry_or_its_companies_not_funds():
    assert qbank.industry_frame("What is the industry's P/E?") and qbank.industry_frame("Which companies have the most debt?")
    assert qbank.industry_frame("Is this a cyclical industry?")
    assert not qbank.industry_frame("How big is the mutual fund industry?") and not qbank.industry_frame("What is TCS's P/E?")
    assert not qbank.industry_frame("How is the market today?")


def test_the_banks_own_questions_classify_no_worse():
    b = qbank.bank()["questions"]
    right = sum(1 for x in b if qbank.classify(x["question"], exclude=x["id"]).bucket == x["bucket"])
    assert right >= 329, right                         # 327 of 596 before task #897
