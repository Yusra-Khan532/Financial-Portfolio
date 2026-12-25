"""For #862 (A3-auto, 23 Dec 2026): the local CPU dry run of the deep writer (the pinned local model on four cores, A-M-financial-services from its
stored fact file) held 6 of its first 9 slots. Four were held for "digits typed outside a handle": the model wrote "the top 10 companies hold
{{g.top10}}", a label the handle itself names ("held by the ten largest"), not a figure of its own. Two were held because a figure it copied
was the value of two handles ('10.8%' was both HDFC Bank's share of the group and its one-year return), though the sentence said which.
bind() now writes such a label number as the word its handle uses, and picks between handles of one value by the words that set their
meanings apart. A number no handle names, or a figure the sentence does not settle, is still reported, as before."""
from __future__ import annotations

from finlit.world.offload import deep_writer as D

SLOT = {"id": "overview.intro", "words": [40, 120], "handles": [
    {"id": "g.top5", "text": "39.1%", "means": "share of the combined value held by the five largest"},
    {"id": "g.top10", "text": "54.1%", "means": "share of the combined value held by the ten largest"},
    {"id": "c.HDFCBANK.name", "text": "HDFC Bank", "means": "the company's name"},
    {"id": "c.HDFCBANK.share", "text": "10.8%", "means": "HDFC Bank's share of the group's value"},
    {"id": "c.HDFCBANK.ret_1y", "text": "10.8%", "means": "HDFC Bank's one-year share price return"},
    {"id": "s.2.label", "text": "Finance", "means": "a part of the group (the split's row)"},
    {"id": "s.2.share", "text": "23.4%", "means": "Finance's share of the group's value"},
    {"id": "q.op_margin_yago", "text": "23.4%", "means": "combined operating margin a year before"},
]}


def test_a_label_number_its_handle_names_is_written_as_the_handle_writes_it():
    text, bad = D.bind("The top 10 companies hold {{g.top10}} of the value, and the 5 largest hold {{g.top5}}.", SLOT)
    assert bad == []
    assert text == "The top ten companies hold {{g.top10}} of the value, and the five largest hold {{g.top5}}."
    assert not [w for w in D.check(text, SLOT) if "digits" in w]          # no digit left outside a handle


def test_a_number_no_handle_names_is_still_reported():
    text, _bad = D.bind("The top 20 companies hold most of the value.", SLOT)
    assert "top 20" in text and any("digits typed outside a handle" in w for w in D.check(text, SLOT))


def test_a_figure_two_handles_share_is_settled_by_the_words_of_its_meaning():
    text, bad = D.bind("HDFC Bank holds 10.8% of the group's value.", SLOT)
    assert bad == [] and text == "HDFC Bank holds {{c.HDFCBANK.share}} of the group's value."
    text, bad = D.bind("HDFC Bank's share price return over one year was 10.8%.", SLOT)
    assert bad == [] and text == "HDFC Bank's share price return over one year was {{c.HDFCBANK.ret_1y}}."
    text, bad = D.bind("The combined operating margin a year before was 23.4%.", SLOT)
    assert bad == [] and "{{q.op_margin_yago}}" in text


def test_a_figure_the_sentence_does_not_settle_is_still_reported():
    _text, bad = D.bind("HDFC Bank stands at 10.8%.", SLOT)
    assert bad and "could be any of" in bad[0]
