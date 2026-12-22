"""Task #867 (the owner's signed-in check of 21 Dec 2026): "What changed for Tata Motors this quarter?" was answered for Tata Motors Commercial
Vehicles alone, without saying so: the short name "tata motors" pointed at TMCV only. Since the demerger it reads both listed companies (TMPV and
TMCV), and the question's note asks the answer to say which company each figure is for, or to cover both. A question that names one of them
reads that one and gets no note."""
import inspect

from finlit.ask import api, cards, companies as C

NAMES = [("tata motors passenger vehicles", "TMPV", False), ("tata motors commercial vehicles", "TMCV", False), ("tata steel", "TATASTEEL", False)]
SYMS = {"TMPV", "TMCV", "TATASTEEL"}


def test_tata_motors_reads_both_companies_and_the_note_asks_which():
    q = "What changed for Tata Motors this quarter?"
    assert C.find(q, NAMES, SYMS) == ["TMPV", "TMCV"]
    note = C.demerger_note(q)
    assert "TMPV" in note and "TMCV" in note and "Jaguar Land Rover" in note and "Cover both" in note and "name the company beside every figure" in note


def test_a_question_that_names_one_company_reads_it_and_gets_no_note():
    for q, want in (("Tata Motors commercial vehicles margins", ["TMCV"]), ("Tata Motors passenger vehicles EV plans", ["TMPV"]),
                    ("JLR guidance this year", ["TMPV"])):
        assert C.find(q, NAMES, SYMS) == want, q
        assert C.demerger_note(q) == "", q
    assert C.demerger_note("How did Tata Steel do?") == "" and C.demerger_note("") == ""


def test_every_alias_value_is_one_symbol_or_a_tuple_and_cards_read_both_forms():
    assert all(isinstance(v, str) or (isinstance(v, tuple) and len(v) >= 2) for v in C.ALIASES.values())
    assert C.alias_symbols("TCS") == ("TCS",) and C.alias_symbols(("TMPV", "TMCV")) == ("TMPV", "TMCV")
    src = inspect.getsource(cards)
    assert "C.alias_symbols(s_)" in src and "C.alias_symbols(syms)" in src


def test_the_note_goes_with_every_question():
    src = inspect.getsource(api)
    assert "companies.demerger_note(question)" in src
