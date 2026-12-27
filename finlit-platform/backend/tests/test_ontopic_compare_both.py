"""The comparisons follow-up (the coordinator, 27 Dec 2026, after #2741): a comparison is answered only by a reply where BOTH compared things
stand, on every comparison, not only on generic words. A line about one side is no answer. A side that is a period ("this year and last year")
or the peer group ("with its peers") is no second thing to name; a company may be named by a word of its name ("Maruti"). Every figure is
invented."""
import pytest

from finlit.ask import ontopic as O

# the coordinator's wrong replies that pass on main because a line about ONE side answers a comparison, and the three of #2741's first read
ONE_SIDE = [
    ("What is the difference between a bond and a debenture?", "Bond yields rose 10 basis points to 7.1% this week."),
    ("Standalone versus consolidated results: what is the difference?", "Vega Foods' consolidated revenue was ₹2,400 Cr in Jul–Sep 2026."),
    ("What is the difference between promoter holding and public holding?", "Promoter holding in Vega Foods was 52.9% at September 2026."),
    ("open-ended vs closed-ended funds", "The market ended lower after an open at 25,400."),
    ("What is the difference between a direct plan and a regular plan?", "Vega Foods plans to pay a regular dividend from next year."),
    ("What is the difference between book value and market value?", "The market value of all listed companies in India was ₹470 lakh Cr."),
    ("What is the difference between a fixed rate and a floating rate loan?", "The RBI's fixed rate repo window took ₹20,000 Cr."),
    ("What is the difference between total return and price return indices?", "Total returns filed for income tax rose 7%."),
    ("What is the difference between net profit and operating profit?", "Vega Foods' net profit rose 12% to ₹310 Cr."),
    ("Compare large cap and mid cap funds", "Market cap of BSE firms reached ₹470 lakh Cr."),
    ("Compare Sahyog Bank and Vega Finance on growth", "Sahyog Bank's loans grew 14% in FY26."),
]


@pytest.mark.parametrize("question, reply", ONE_SIDE)
def test_a_reply_about_one_side_of_a_comparison_does_not_answer_it(question, reply):
    assert O.comparison_unanswered(question, reply)
    assert O.on_topic(question, reply) == 0.0
    assert O.direct_of(question, reply) == 0.0


BOTH = [
    ("What is the difference between a bond and a debenture?", "A debenture is a bond backed only by the issuer's credit; a bond can be secured on assets."),
    ("What is the difference between promoter holding and public holding?",
     "Promoter holding is the founders' stake; public holding is what everyone else owns: 52.9% and 47.1% at Vega Foods."),
    ("What is the difference between a fixed rate and a floating rate loan?", "A fixed rate loan keeps one rate; a floating rate loan moves with the bank's benchmark."),
    ("What is the difference between book value and market value?", "Book value is the equity on the balance sheet; market value is what the shares trade for."),
    ("What is the difference between a direct plan and a regular plan?", "A direct plan has no distributor commission; a regular plan pays one, so its expense ratio is higher."),
    ("Compare Sahyog Bank and Vega Finance on growth", "Sahyog Bank's loans grew 14% and Vega Finance's 9% in FY26."),
    ("Compare Maruti Suzuki and Tata Motors on growth", "Maruti's revenue grew 12% and Tata Motors' 8% in FY26."),      # a company by a word of its name
    ("Should I choose a fixed rate vs floating rate loan?", "A fixed rate stays put; a floating rate follows the repo rate."),  # the span's own extra words
]


@pytest.mark.parametrize("question, reply", BOTH)
def test_a_reply_naming_both_things_is_read_as_before(question, reply):
    assert not O.comparison_unanswered(question, reply)
    assert O.on_topic(question, reply) > 0.0


@pytest.mark.parametrize("question, reply", [
    ("Compare Vega Foods' profit this year and last year", "Vega Foods' profit rose from ₹290 Cr in FY25 to ₹310 Cr in FY26."),
    ("Compare Sahyog Bank's NIM with its peers", "Sahyog Bank's NIM was 3.4%, against Udaan Bank's 4.3%."),
    ("Compare Vega Foods with the industry average", "Vega Foods' margin was 21% against 18% for the industry."),
])
def test_a_period_or_the_peer_group_is_no_second_thing_to_name(question, reply):
    assert not O.comparison_unanswered(question, reply)
    assert O.on_topic(question, reply) > 0.0


def test_a_question_that_compares_nothing_is_never_held_to_two_sides():
    assert not O.comparison_unanswered("What is Vega Foods' net profit?", "Vega Foods' net profit rose 12% to ₹310 Cr.")
    assert not O.comparison_unanswered("", "")
