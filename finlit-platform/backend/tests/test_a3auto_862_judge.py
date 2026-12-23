"""For #862 (A3-auto, 23 Dec 2026): the writer's judgement check also holds evaluative words. The CPU dry run of the deep writer (the pinned
local model, A-M-financial-services) wrote "a relatively stable valuation", "generating reasonable returns" and "robust": verdicts, not
figures. STANDARD.md: describe, never advise, no rating words; write "trades at 40.9 times earnings, above the industry median of 27.9", never
"looks expensive". Words the standard itself uses to describe (a quarter that is usually strong or weak, a stable share) stay allowed.
Measured on the dry run's 17 written slots: 2 would be held (the runner retries them once with the reason)."""
from __future__ import annotations

import pytest

from finlit.learn.autowrite import handles
from finlit.world.offload import deep_writer as D

SLOT = {"id": "val.read", "words": [5, 200], "handles": [{"id": "g.median_pe", "text": "30.5×", "means": "median P/E"}]}
HELD = ["The sector's returns look reasonable.", "Margins stayed healthy.", "It posted robust growth.", "A solid quarter.",
        "An impressive rise.", "The results were encouraging.", "A disappointing quarter.", "The outlook is promising.",
        "Conditions were favourable.", "A remarkable year.", "An excellent result.", "A worrying trend.", "Reasonably priced."]
KEPT = ["The quarters that are usually strong or weak.", "Its share of value was stable.", "A weak monsoon season slowed freight.",
        "The median P/E was {{g.median_pe}}."]


@pytest.mark.parametrize("text", HELD)
def test_an_evaluative_word_is_held_by_the_runner_and_the_server(text):
    assert any("judgement word" in w for w in D.check(text, SLOT))
    assert handles.JUDGE.search(text)


@pytest.mark.parametrize("text", KEPT)
def test_a_descriptive_word_the_standard_uses_is_not_held(text):
    assert not any("judgement word" in w for w in D.check(text, SLOT))
    assert not handles.JUDGE.search(text)


def test_the_runner_and_the_server_hold_the_same_words():
    assert D.JUDGE.pattern == handles.JUDGE.pattern and D.JUDGE.flags == handles.JUDGE.flags


def test_the_words_held_before_are_still_held():
    for text in ("It looks cheap.", "An attractive valuation.", "Undervalued shares.", "A top pick.", "Analysts recommend it."):
        assert D.JUDGE.search(text) and handles.JUDGE.search(text)
