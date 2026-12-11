"""Task #628 (the team's "FinLit AI Chatbot UI Issues" review of 8 Dec 2026): the server side of the fixes.

- Issue 6: "Explain options Greeks …" linked "DELTACORP company report" and the company footer, because Delta Corp's whole name is the one word
  "delta". Words of finance (the option Greeks, a fund's alpha and beta) never name a company on their own; other one-word whole names that are
  ordinary words count only when written as a name.
- Issue 5: "Tata Motors vs Maruti vs M&M" showed M&M "Not verified": only two companies named were read first, and a section read split its
  "symbol=M&M" query on the "&". Up to three companies are read first now, and the symbol is sent as a parameter.
- Issues 4 and 5: "The supplied excerpts substantiate …" reached members, and a Brief answer printed the same "Sources:" line twice.
- Issue 2: the question box cut questions at 300 characters; the server takes 1,000.
- Issue 3 and 4: the answer rules say what may be bold (one headline figure, inline labels, the stance), and a Brief comparison starts with its line."""
import pytest

from finlit.ask import api as A
from finlit.ask import companies as C
from finlit.ask import depth, service, shape, tools

ROWS = [["DELTACORP", "Delta Corp Ltd"], ["SYMPHONY", "Symphony Ltd"], ["TMCV", "Tata Motors Ltd"], ["MARUTI", "Maruti Suzuki India Ltd"],
        ["M&M", "Mahindra & Mahindra Ltd"], ["HDFCBANK", "HDFC Bank Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]


@pytest.fixture
def f():
    names, syms = C.index_from(ROWS)
    return lambda q, n=3: C.find(q, names, syms, n)


@pytest.mark.parametrize("q", ["Explain options Greeks", "Explain options Greeks: Delta, Gamma, Theta and Vega", "What is delta in options?",
                               "How do Delta and Gamma change near expiry?", "What do alpha and beta mean for a mutual fund?"])
def test_the_words_of_finance_name_no_company(f, q):
    assert f(q) == []


def test_delta_corp_is_still_found_by_its_name_or_symbol(f):
    assert f("How did Delta Corp do last quarter?") == ["DELTACORP"]
    assert f("delta corp ltd results") == ["DELTACORP"]
    assert f("DELTACORP share price") == ["DELTACORP"]


def test_a_one_word_whole_name_that_is_an_ordinary_word_counts_only_as_a_name(f):
    assert f("the symphony of rate cuts and inflation") == []
    assert f("How did Symphony do in Q2?") == ["SYMPHONY"]


def test_three_companies_named_are_all_found(f):
    assert f("Tata Motors vs Maruti vs M&M on valuation") == ["TMCV", "MARUTI", "M&M"]
    assert set(f("Compare TCS, HDFC Bank and M&M")) == {"TCS", "HDFCBANK", "M&M"}
    assert A.READ_FIRST == 3


class Gw:
    def __init__(self):
        self.calls = []

    async def json(self, path, params=None, **kw):
        self.calls.append((path, params))
        return {"points": [{"d": "2026-12-08", "v": 70}]}


async def test_a_section_read_keeps_the_ampersand_in_the_symbol():
    gw = Gw()
    await tools.get_company_section(gw, {"symbol": "M&M", "section": "prism_history"})
    await tools.get_company_section(gw, {"symbol": "M&M", "section": "peers"})
    assert gw.calls == [("/api/prism/history", {"symbol": "M&M"}), ("/api/stocks/M&M/peers", None)]


def test_inner_wording_is_replaced_and_a_repeated_sources_line_kept_once():
    text = ("Tata Motors is lower than Maruti on valuation.\n- The supplied excerpts substantiate a 20% rise [results filing, 17 Oct 2026].\n"
            "- In the provided data, ROCE is 24.7%.\n- The tool results do not give M&M's figures.\n"
            "Sources: FinLit company pages, 8 Dec 2026.\nSources: FinLit company pages, 8 Dec 2026")
    out = shape.plain_words(text)
    assert "supplied" not in out and "provided" not in out and "tool results" not in out
    assert "- FinLit's sources substantiate a 20% rise" in out and "- In FinLit's data, ROCE is 24.7%." in out
    assert "- FinLit's sources do not give M&M's figures." in out
    assert out.count("Sources:") == 1
    plain = "Revenue rose 7%.\nSources: Moneycontrol, 18 Nov 2026"
    assert shape.plain_words(plain) == plain                       # nothing else changes


def test_the_server_takes_a_question_of_1000_characters():
    assert A.AskIn(question="x" * 1000).question
    with pytest.raises(Exception):
        A.AskIn(question="x" * 1001)


def test_the_answer_rules_on_bold_sources_and_inner_wording():
    assert "Never bold a whole sentence" in service.SYSTEM and "the supplied excerpts" in service.SYSTEM
    assert "Never write the same \"Sources:\" line twice" in service.SYSTEM
    assert "the one-line answer comes first, then the table" in depth.note("brief")
