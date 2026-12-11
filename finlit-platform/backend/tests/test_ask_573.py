"""Task #573 (the founder's signed-in live test of 7 Dec 2026, prompt S2): asked "Build HDFC Bank's net interest margin bridge from Q2 FY26 to Q2 FY27 …",
FinLit AI showed "Reading the company page (530249)…" and linked "530249 company report": Bridge Securities Ltd, not HDFC Bank.

Cause (ask/companies.py, the task #255 rule): a distinctive first word only one listed company starts with is that company's one-word short name, so
the ordinary word "bridge" named Bridge Securities. With the live company list, 83 of the question bank's 702 questions read a company nobody asked
about this way ("Why is the market down today?" read Market Creators Ltd; "the current inflation rate" read Current Infraprojects).

What should happen: an ordinary word never names a company on its own; "margin bridge" reads only HDFC Bank. A question that really names Bridge
Securities still finds it."""
import pytest

from finlit.ask import companies as C

S2 = "Build HDFC Bank's net interest margin bridge from Q2 FY26 to Q2 FY27: show the change in yield on advances, cost of funds and any other drivers, in basis points."
ROWS = [["HDFCBANK", "HDFC Bank Ltd"], ["530249", "Bridge Securities Ltd"], ["526891", "Market Creators Ltd"], ["CURRENT", "Current Infraprojects Ltd"],
        ["DOLLAR", "Dollar Industries Ltd"], ["PERSISTENT", "Persistent Systems Ltd"], ["SANSERA", "Sansera Engineering Ltd"],
        ["ASIANPAINT", "Asian Paints Ltd"], ["CONCOR", "Container Corporation Of India Ltd"]]


@pytest.fixture
def f():
    names, syms = C.index_from(ROWS)
    return lambda q: C.find(q, names, syms, 3)


def test_the_margin_bridge_question_reads_hdfc_bank_only(f):
    assert f(S2) == ["HDFCBANK"]


@pytest.mark.parametrize("q", ["Why is the market down today?", "What is the current inflation rate in India?",
                               "Is the US dollar expected to weaken next year, and what would that mean for emerging markets?",
                               "Container and bulk freight rates", "persistent margin pressure in private banks", "Bridge the gap between NIM and yield"])
def test_ordinary_words_name_no_company(f, q):
    assert f(q) == []


def test_a_company_named_by_its_full_name_or_symbol_is_still_found(f):
    assert f("How did Bridge Securities do last quarter?") == ["530249"]
    assert f("Market Creators results") == ["526891"]
    assert f("DOLLAR share price") == ["DOLLAR"]                                    # the NSE symbol in capitals
    assert f("What is Asian Paints' market share?") == ["ASIANPAINT"]               # and no Market Creators beside it


def test_an_ordinary_word_written_as_a_name_inside_a_sentence_still_counts(f):
    assert f("How did Persistent do in Q2 FY27?") == ["PERSISTENT"]
    assert f("Compare Persistent and Sansera margins") == ["PERSISTENT", "SANSERA"]
    assert f("Persistent margins") == []                                            # the start of the question is not a name


def test_a_distinctive_first_word_that_is_not_an_ordinary_word_still_names_its_company(f):
    assert f("sansera order book") == ["SANSERA"]                                   # task #255, unchanged


def test_written_as_name():
    assert C.written_as_name("How did Persistent do?", "persistent")
    assert not C.written_as_name("persistent pressure", "persistent")
    assert not C.written_as_name("Persistent pressure", "persistent")
    assert not C.written_as_name("NIM fell. Persistent pressure stayed", "persistent")
