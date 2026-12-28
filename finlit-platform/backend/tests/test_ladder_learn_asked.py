"""The coordinator (27 Dec 2026; since the ruling of 28 Dec 2026 with the explained answers on only): a Learn line of the open search goes out only when it
speaks of what was ASKED, not only of the subject the question names. Nothing on the point: the honest reply, with the nearest page. Three
questions from the owner's run and ten near misses whose right lines stay. Learn pieces are invented for the test."""
import pytest

from finlit.ask import explain, ladder


def piece(doc, heading, text, link):
    return {"doc": doc, "heading": heading, "section": heading, "as_of": "2026-12-18", "text": text,
            "cite": f"FinLit Learn: {doc} › {heading} · 18 Dec 2026", "link": link}


class GW:
    def __init__(self, pieces):
        self.pieces = pieces

    async def json(self, path, params=None, **k):
        if path == "/api/learn/pieces":
            return {"pieces": self.pieces}
        return {}


NIFTY_FALLS = piece("Nifty 50", "History", "The Nifty 50 fell 38% between January and March 2020 and recovered within the year.",
                    "/learn/indices/nifty-50#hist")
NIFTY_DEBT = piece("Nifty 50", "Balance sheets", "Debt of Nifty 50 companies outside banks fell to 0.4 times equity in FY26 from 0.6 times in FY23.",
                   "/learn/indices/nifty-50#debt")
BANK_EARNS = piece("Banks", "How a bank earns", "A bank earns the gap between the interest on its loans and the interest it pays on deposits.",
                   "/learn/sectors/financial-services/banks#earn")
BANK_HOLDERS = piece("Banks", "Who owns banks", "Mutual funds held 18% of listed private banks in September 2026 and foreign investors held 41%.",
                     "/learn/sectors/financial-services/banks#owners")
BEST_DAYS = piece("Investing", "Missing the market's best days", "Missing the ten best days of the market in a decade halves the return.",
                  "/learn/basics/investing#best")
SECTORS = piece("Sectors", "Sector weights", "Financial services, IT and energy are the three largest sectors of the Nifty 50 by weight.",
                "/learn/sectors#weights")

NIFTY_YEARS = piece("Nifty 50", "History", "Over the last three years the Nifty 50 fell more than 10% twice, and most of its companies recovered.",
                    "/learn/indices/nifty-50#hist")
BANK_YEAR = piece("Banks", "How a bank earns", "Indian banks earn mostly the gap between the rates on their loans and on deposits this year.",
                  "/learn/sectors/financial-services/banks#earn")
THREE = [("Which Nifty 50 companies have reduced their debt the most over the last three years?", NIFTY_YEARS),
         ("How are mutual funds and foreign investors positioned in Indian banks this year?", BANK_YEAR),
         ("Which sectors am I missing?", BEST_DAYS)]
TEN = [("How much debt do Nifty 50 companies carry against equity?", NIFTY_DEBT),
       ("How are mutual funds and foreign investors positioned in Indian banks this year?", BANK_HOLDERS),
       ("Which sectors carry the most weight in the Nifty 50?", SECTORS),
       ("How do banks earn money?", BANK_EARNS),
       ("How much did the Nifty 50 fall in 2020?", NIFTY_FALLS),
       ("How much does missing the market's best days cut the return?", BEST_DAYS),
       ("How much of the banks do foreign investors own?", BANK_HOLDERS),
       ("Has debt of Nifty 50 companies come down?", NIFTY_DEBT),
       ("What does a bank earn on its loans?", BANK_EARNS),
       ("Which are the largest sectors by weight?", SECTORS)]


@pytest.fixture(params=["off", "on"])
def switch(request, monkeypatch):
    if request.param == "on":
        monkeypatch.setenv(explain.ENV, "on")
    else:
        monkeypatch.delenv(explain.ENV, raising=False)


@pytest.mark.parametrize("q,p", THREE)
async def test_a_learn_line_only_on_the_subject_named_does_not_go_out(monkeypatch, q, p):
    monkeypatch.setenv(explain.ENV, "on")       # this branch's rule runs with the explained answers on only (the ruling, 28 Dec 2026)
    got = await ladder.no_model(GW([p]), q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert p["text"] not in got["text"], got["text"]
    assert got["rung"] == "have" and pages_on_subject(got, q)                # the honest reply, its pages on the subject only


@pytest.mark.parametrize("q,p", TEN)
async def test_a_learn_line_on_what_was_asked_goes_out(switch, q, p):
    got = await ladder.no_model(GW([p]), q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data" and p["text"].split(" ")[0] in got["text"], got["text"]


def test_what_a_question_asks_beside_its_subject():
    assert ladder.asked_words("Which Nifty 50 companies have reduced their debt the most over the last three years?") == {"debt"}
    assert ladder.asked_words("How are mutual funds and foreign investors positioned in Indian banks this year?") >= {"fii"}
    assert ladder.asked_words("Which sectors am I missing?") == {"sector"}


def test_a_mixed_answer_keeps_its_line_on_the_point_and_drops_the_other():
    lines = ["From FinLit Learn:", f"- {NIFTY_FALLS['text']} ({NIFTY_FALLS['cite']}, finlitventures.com{NIFTY_FALLS['link']})",
             f"- {NIFTY_DEBT['text']} ({NIFTY_DEBT['cite']}, finlitventures.com{NIFTY_DEBT['link']})"]
    kept, gone = ladder.asked_learn_lines(lines, [("search_documents", {"query": "x"})],
                                          "Which Nifty 50 companies have reduced their debt the most over the last three years?")
    assert kept == [lines[0], lines[2]] and gone == [lines[1]]


# the coordinator's conditions (27 Dec 2026): order, time and quantity words and an index name are never what is asked; a measure through the
# one measure vocabulary (ask/pages.SYNONYMS); two measures named, either keeps the piece (one may only be context)
@pytest.mark.parametrize("q,line,kept", [
    ("Which Nifty 50 companies have reduced their debt the most over the last three years?",
     "Borrowings of Nifty 50 companies outside banks fell to 0.4 times equity in FY26.", True),           # debt = borrowings
    ("Which Nifty 50 companies have reduced their debt the most over the last three years?",
     "Over the last three years the Nifty 50 fell more than 10% twice.", False),                         # over, last, three, years: never the ask
    ("Are bad loans rising at private banks?", "Gross NPA of private banks rose to 1.9% in September.", True),   # bad loans = NPA
    ("Are bad loans rising at private banks?", "Private banks grew deposits by 12% this year.", False),
    ("Why do banks with low NPA trade at a higher P/B?", "P/B rises with ROE when investors expect steady returns.", True),   # context measure
    ("Why do banks with low NPA trade at a higher P/B?", "A bank earns the gap between loan and deposit rates.", False),
    ("Which are the top five sectors by weight in the Sensex?", "Financial services and IT are the largest sectors of the Sensex.", True),
])
def test_the_measure_vocabulary_and_the_words_that_are_never_the_ask(q, line, kept):
    assert ladder.speaks_of_asked(q, f"- {line} (FinLit Learn: x › y · 18 Dec 2026, finlitventures.com/learn/x)") is kept, (q, ladder.asked_words(q))


# the coordinator (27 Dec 2026, COM-15): when the Learn lines go for a named company's figure, the company's own statements answer, never
# "FinLit does not hold"
VEGA_LEARN = piece("Automobiles", "Company snapshots", "Vega Motors makes cars and SUVs in two plants and sells in 20 countries.",
                   "/learn/sectors/automobiles#cos")


class CompanyGW(GW):
    async def json(self, path, params=None, **k):
        if path == "/api/stocks/search-index":
            return {"rows": [["VEGA", "Vega Motors Ltd"]]}
        if path == "/api/stocks/VEGA":
            return {"profile": {"name": "Vega Motors Ltd"}}
        if path == "/api/stocks/VEGA/financials":
            return {"meta": {"statement": "consolidated"},
                    "yearly": {"bs": {"periods": ["FY25", "FY26"], "rows": {"borrowings": [210.0, 220.0], "cash": [40.0, 60.0]}}}}
        if path == "/api/stocks/VEGA/ratios":
            return {"latest": {"interest_coverage": {"value": 6.2, "unit": "x", "period": "FY26"}}}
        return await super().json(path, params, **k)


async def test_a_named_company_s_figure_is_answered_from_its_statements_when_the_learn_lines_go(monkeypatch):
    from finlit.ask import companies as C
    monkeypatch.setenv(explain.ENV, "on")       # this branch's rule runs with the explained answers on only (the ruling, 28 Dec 2026)
    C._cache.update(at=0.0, names=[], symbols=set(), codes={})
    got = await ladder.no_model(CompanyGW([VEGA_LEARN]), "How much debt does Vega Motors have, and can it service it?", named=["VEGA"],
                                intro=ladder.DATA_INTRO_NO_MODEL)
    assert VEGA_LEARN["text"] not in got["text"] and "does not hold" not in got["text"], got["text"]
    assert "Borrowings" in got["text"] and "220" in got["text"], got["text"]
    C._cache.update(at=0.0, names=[], symbols=set(), codes={})


# the coordinator's rework (27 Dec 2026): a line naming the question's PARTICULAR subject stays (China, PLI, US generics), a broad one keeps
# nothing by itself (Nifty 50, banks, sectors, IT); a movement is no measure; leaders = the largest / highest; electric makers = EV; another
# country's exports to India = India's imports
@pytest.mark.parametrize("q,line,kept", [
    ("How exposed is the world economy to a slowdown in China?", "China's property investment fell 22.1% in Jan–Nov 2026.", True),
    ("How do production-linked incentive (PLI) schemes work, and which sectors benefit?",
     "The PLI scheme for pharmaceuticals pays for extra output made in India.", True),
    ("What share of Indian pharma companies' revenue comes from US generics, and how has it changed?",
     "The US tariff of 100% covers patented drugs and leaves generics out.", True),
    ("Which IT services companies grew revenue fastest in the latest quarter?", "TCS is worth ₹9,02,713 Cr at 17.5 times earnings.", False),
    ("How is the automobile industry doing in the latest quarter: revenue, margins and the leaders?",
     "Bajaj Auto earns the highest ROE of the large makers and Mahindra is the largest by value.", True),
    ("What is the electric vehicle share of two-wheeler sales in India?", "The electric-only makers still earn no profit.", True),
    ("How do Chinese steel exports affect Indian steel prices and companies?", "India's steel imports rose 28.9% to 4.90 Mt.", True),
    ("Which sectors am I missing?", "Missing the ten best days of the market halves the return.", False),
])
def test_the_particular_subject_movements_leaders_and_imports(q, line, kept):
    assert ladder.speaks_of_asked(q, f"- {line} (FinLit Learn: Notes › Facts · 18 Dec 2026, finlitventures.com/learn/x)") is kept, \
        (q, ladder.asked_words(q), ladder.particular(q))


def test_a_company_named_is_never_the_particular_subject():
    assert ladder.particular("How much debt does Vega Motors have?", "VEGA Vega Motors Ltd") == set()
    assert ladder.particular("Why did Japanese stocks rally, and what are the TSE reforms?") >= {"tse"}


def pages_on_subject(got, question):
    """The honest reply's pages (the coordinator, 27 Dec 2026): with the explained answers on, only pages on the question's subject (a
    company's own page aside), never the bare Learn index; with them off, the nearest Learn page as before."""
    from finlit.ask import explain as _ex
    from finlit.ask.asksubject import speaks_of_question, subject
    pages = got.get("pages") or []
    if not _ex.on():
        return "/learn" in str(pages)
    subj = subject(question)
    return all(x["to"].startswith("/stocks/") or (subj and speaks_of_question(x["label"], question, subj)) for x in pages) and \
        not any(x["to"] == "/learn" for x in pages) and "could not read it just now" not in got["text"]
