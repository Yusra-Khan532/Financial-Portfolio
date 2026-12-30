"""A document is never dropped for a word too many in line one or the scope line (COM-37 went missing for its 46th word, 28 Dec 2026)."""
import asyncio
import logging

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answersend as S


def doc(verdict, scope="About Titan Company.", blocks=()):
    return {"v": D.VERSION, "type": "figure", "subject": {"kind": "company", "id": "TITAN", "name": "Titan Company"}, "private": False, "cells": {},
            "blocks": [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *blocks,
                       {"kind": "sources", "items": [{"id": "s1", "name": "Titan Company, filings", "link": "/stocks/TITAN"}]},
                       {"kind": "followups", "items": [{"text": "What does Titan do?"}, {"text": "How were its latest results?"}]}]}


FIRST = "FinLit has no date for the next results yet, and it found none in the notices of Titan Company to the exchange up to today."          # 24 words
SECOND = "No record date for the dividend is announced in its filings up to today either."                                                     # 15
THIRD = "Its last dividend was paid in the summer after the yearly meeting."                                                                   # 12
POINTS = {"kind": "points", "title": "What to know", "items": [{"claim": "The board sets the date itself."}, {"claim": "A notice comes days before the meeting."}]}


def words(d):
    return " ".join(D.to_text(d).split())


def test_a_line_within_its_length_is_left_as_it_is():
    d = doc(f"{FIRST} {SECOND}")
    assert D.fitted(d) is d and D.validate(d) == []


def test_the_sentence_that_does_not_fit_is_told_under_line_one_whole():
    d = doc(f"{FIRST} {SECOND} {THIRD}")
    assert any("verdict" in p for p in D.validate(d))
    f = D.fitted(d)
    assert D.validate(f) == [] and f["blocks"][0]["text"] == f"{FIRST} {SECOND}"
    assert THIRD in words(f) and [b["kind"] for b in f["blocks"]][:3] == ["verdict", "scope", "howtoread"]
    assert d["blocks"][0]["text"].endswith(THIRD)          # the document given is not changed


def test_it_stands_first_among_the_points_where_there_are_some():
    f = D.fitted(doc(f"{FIRST} {SECOND} {THIRD}", blocks=[POINTS]))
    assert D.validate(f) == [] and f["blocks"][2]["items"][0]["claim"] == THIRD and len(f["blocks"][2]["items"]) == 3
    full = {**POINTS, "items": [{"claim": f"The board sets date number {n} itself."} for n in ("one", "two", "three", "four", "five")]}
    f = D.fitted(doc(f"{FIRST} {SECOND} {THIRD}", blocks=[full]))
    assert D.validate(f) == [] and THIRD in words(f) and len(f["blocks"][3]["items"]) == 5          # no room among five: its own part


def test_one_long_sentence_is_parted_where_a_clause_begins_and_loses_no_word():
    long = FIRST.rstrip(".") + "; its last results came in October, and " + SECOND[0].lower() + SECOND[1:]
    f = D.fitted(doc(long))
    assert D.validate(f) == [] and D.words_in(f["blocks"][0]["text"], {}) <= 45
    for w in ("October", "record date", "notices"):
        assert w in words(f)


def test_a_long_scope_is_kept_too():
    f = D.fitted(doc(FIRST, scope=f"{SECOND} {SECOND} {THIRD} {THIRD}"))
    assert D.validate(f) == [] and words(f).count(THIRD) >= 1


@pytest.mark.parametrize("text", ["Larsen & Toubro Ltd. " + "holds a very long order book " * 12 + "today.", "word " * 60])
def test_what_cannot_be_parted_is_not_broken_mid_sentence(text):
    got = D.fitted(doc(text.strip()))
    assert got["blocks"][0]["text"] == text.strip()        # left whole: the check then says so in the log


def test_every_way_out_of_the_send_path_fits_first(caplog):
    with caplog.at_level(logging.WARNING):
        assert S._sent(doc(f"{FIRST} {SECOND} {THIRD}"), "facts document") is not None
    assert not caplog.records
    assert S._sent(None, "x") is None
    with caplog.at_level(logging.WARNING):
        assert S._sent({**doc(FIRST), "type": "no such type"}, "facts document") is None
    assert "the facts document is not sent" in caplog.text


def test_com37_without_a_notice_keeps_its_document():
    from test_answer_facts import EVENTS, _who
    from datetime import date

    from finlit.ask import answerfacts as AF
    who = _who(events=EVENTS, name="The Bombay Burmah Trading Corporation", short="The Bombay Burmah Trading Corporation")
    d = AF.dates(who, "When are the next results, and what is the record date for the dividend?", date(2026, 12, 28))
    f = S._sent(d, "facts document")
    assert f and "no date for the next results yet" in f["blocks"][0]["text"] and "record date" in f["blocks"][0]["text"] and "22" in D.to_text(f)


def test_a_point_made_long_by_a_name_is_parted_and_not_a_document_lost():
    claim = "Procter & Gamble Hygiene & Health Care's borrowings are more than one year's operating profit."
    d = doc(FIRST, blocks=[{**POINTS, "items": [{"claim": claim, "meaning": "It owed more than it earned."}, POINTS["items"][0]]}])
    assert any("characters" in p for p in D.validate(d))
    f = S._sent(d, "measure document")
    assert f and claim in words(f) and "It owed more than it earned." in words(f)


def test_nothing_else_checks_a_document_by_itself():
    """A builder that validates and drops by itself would lose a document for a word again."""
    import inspect
    assert inspect.getsource(S).count("answerdoc.validate(") == 1
    assert asyncio.iscoroutinefunction(S.build)
