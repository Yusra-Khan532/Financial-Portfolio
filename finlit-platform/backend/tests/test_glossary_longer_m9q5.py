"""M9 Q5 (the owner's 25 Dec member run; the coordinator's train-36 queue, item 1): "I am new to investing. What is a P/E ratio, and how should
I read it for an Indian bank versus an IT company?" No card answered it: the Glossary's definition patterns took neither the sentence that only
says who is asking nor the tail "how should I read it for ...". Now both are read; the definition card answers with the entry's meaning, how to
read it, the formula and the rupee example, and the part asked "for" (a bank against an IT company) is said plainly: the Glossary entry does not
say how the reading differs. Never answered from nothing."""
from __future__ import annotations

import pytest

from finlit.ask import cards

Q5 = "I am new to investing. What is a P/E ratio, and how should I read it for an Indian bank versus an IT company?"
WORDINGS = [Q5,
            "I'm a beginner. What is a P/E ratio and how should I read it for a bank versus an IT company?",
            "As a new investor, what is a P/E ratio, and how do I read it for banks and IT companies?",
            "What is P/E, and how should I interpret it?",
            "I am new to investing. What is the price to earnings ratio and how do I use it?",
            "What is a P/E ratio, and how should I read it for an Indian bank versus an IT company?"]


@pytest.mark.parametrize("q", WORDINGS)
def test_the_owners_wording_and_five_others_get_the_definition(q):
    t = cards.define_term(q)
    assert t is not None and t["term"] == "Price-to-earnings ratio (P/E)"


@pytest.mark.parametrize("q", ["I am new to investing. Should I buy Infosys?", "I am new to investing. What stocks should I buy?",
                               "I am new to investing.", "What is P/E of TCS and how should I read it?"])
def test_who_asks_never_makes_another_question_a_definition(q):
    assert cards.define_term(q) is None


def test_the_part_asked_for_is_answered_from_the_entries_held():
    c = cards.glossary_card(Q5)
    lines = c["text"].splitlines()
    assert lines[0].startswith("Price-to-earnings ratio (P/E): Share price divided by earnings per share")
    assert any(l.startswith("- Formula: P/E = Share price ÷ EPS") for l in lines) and any(l.startswith("- Example: Share price: ₹600.") for l in lines)
    fors = [l for l in lines if l.startswith("- For ")]
    assert fors[0].startswith("- For a bank, an insurer or an asset-heavy company: Price-to-book (P/B) is read beside the P/E: Most useful for banks, "
                              "insurers and asset-heavy companies") and fors[0].endswith("[FinLit Glossary: Price-to-book ratio (P/B)]")
    assert "- For an IT company: compare the P/E with its own history and its industry. [FinLit Glossary: Price-to-earnings ratio (P/E)]" in fors
    assert not any("usual" in l for l in lines)
    assert not any("the same way" in l or "does not cover" in l for l in fors)
    assert not any(l.startswith("- For ") for l in cards.glossary_card("What is P/E, and how should I interpret it?")["text"].splitlines())


@pytest.mark.parametrize("q, kind", [("What is a P/E ratio and how should I read it for an insurer?", "- For a bank, an insurer or an asset-heavy company:"),
                                     ("What is a P/E ratio and how should I read it for a fast-growing company?", "- For a fast-growing company: The PEG ratio:"),
                                     ("What is a P/E ratio and how should I read it for an NBFC?", "- For a bank, an insurer or an asset-heavy company:")])
def test_other_kinds_of_company_get_the_entry_that_covers_them(q, kind):
    assert any(l.startswith(kind) for l in cards.glossary_card(q)["text"].splitlines())


def test_a_kind_no_entry_covers_is_said_plainly():
    lines = cards.glossary_card("What is a P/E ratio and how should I read it for a holding company?")["text"].splitlines()
    assert "- For a holding company: FinLit's Glossary does not cover how the reading differs. [FinLit Glossary: Price-to-earnings ratio (P/E)]" in lines


def test_with_the_switch_on_the_answer_to_the_part_asked_stays(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    c = cards.glossary_card(Q5)
    assert "Price-to-book (P/B) is read beside the P/E" in c["text"] and "compare the P/E with its own history and its industry" in c["text"]


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Store:
    redis, pool = _Redis(), None


class _GW:
    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        from finlit.ask.tools import ToolError
        if path == "/api/stocks/search-index":
            return {"rows": [["INDIANB", "Indian Bank"], ["TCS", "Tata Consultancy Services Ltd"]]}
        raise ToolError("not held")


@pytest.mark.parametrize("explain", ["off", "on"])
async def test_the_card_chain_answers_q5_with_the_definition(monkeypatch, explain):
    from finlit.ask import companies as C
    monkeypatch.setenv("ASK_CARDS", "on")
    monkeypatch.setenv("ASK_EXPLAIN", explain)
    C._cache.update(at=0.0, names=[], symbols=set())
    got = await cards.card_for(_Store(), _GW(), Q5, ["free"])
    C._cache.update(at=0.0, names=[], symbols=set())
    assert got is not None and got["kind"] == "define"


@pytest.mark.parametrize("q, it", [("What is a P/E ratio and how should I read it for an IT company?", True),
                                   ("What is a P/E ratio and how should I read it for it services firms?", True),
                                   ("What is a P/E ratio and how should I read it for a software maker?", True),
                                   ("What is a P/E ratio and how should I read it for a company when it grows?", False),
                                   ("What is a P/E ratio and how should I read it for a company if it is small?", False)])
def test_the_it_line_only_for_an_it_company_never_the_word_it(q, it):
    lines = cards.glossary_card(q)["text"].splitlines()
    assert any(l.startswith("- For an IT company:") for l in lines) is it, q
