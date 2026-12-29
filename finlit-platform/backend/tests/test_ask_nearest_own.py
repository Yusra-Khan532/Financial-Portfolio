"""OWN-AI (the coordinator, 24 Dec 2026, from the owner's live test and B7's ten-point score of the 623 bank): 328 of 623 no-key answers were
have-replies opening "FinLit does not hold a figure…", which score 1-2 on directness. Behind ASK_EXPLAIN, a have-reply now opens with the
nearest fact FinLit holds on what was asked (the Glossary's own meaning of the term the question names, cited), then one short line naming
the gap; never a figure FinLit does not hold. With the switch off, the reply is unchanged."""
from __future__ import annotations

import re

import pytest

from finlit.ask import explain, ladder, nearest
from test_ladder_sections_own import GW

IV = "What is the implied volatility of Infosys options before results?"


@pytest.mark.parametrize("q, term", [
    (IV, "Implied volatility"),
    ("What are the \"2 and 20\" fees, hurdle rate and carried interest?", "Carried interest"),
    ("What is the Sharpe, Sortino and maximum drawdown of my portfolio?", "drawdown"),
    ("What growth is built into the current share price (a reverse DCF)?", "Reverse DCF"),
    ("What is the FPI framework, and what are the investment limits per investor?", "FPI"),
])
def test_the_term_a_question_names_is_found_most_specific_first(q, term):
    got = nearest.glossary_term(q)
    assert got and term.lower() in (got["term"] + " " + " ".join(got.get("aliases") or [])).lower(), got and got["term"]


@pytest.mark.parametrize("q", ["What is the gold price in rupees per 10 grams today?", "How does the power demand trend in India look this year?",
                               "Which emerging economies are most at risk from a strong dollar?", "Tell me something", ""])
def test_a_common_word_is_not_a_term(q):
    assert nearest.glossary_term(q) is None


def test_the_opener_is_the_glossarys_own_meaning_cited_and_adds_no_figure():
    line = nearest.have_opener(IV)
    t = nearest.glossary_term(IV)
    head = f"- {t['term']}: "
    assert t["term"].startswith("Implied volatility") and line.startswith(head)
    assert f"(FinLit Glossary: {t['term']}, finlitventures.com/glossary/{t['id']})" in line
    body = line[len(head):line.index(" (FinLit Glossary")]
    assert body.rstrip("…") in " ".join(t["meaning"].split())                  # its words, verbatim
    assert nearest.have_opener("Tell me something") is None


def test_an_opener_that_would_read_as_advice_is_not_given(monkeypatch):
    monkeypatch.setattr(nearest, "reads_like_advice", lambda text, *a, **k: True)
    assert nearest.have_opener(IV) is None


async def test_switch_off_the_have_reply_is_unchanged(monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)
    got = await ladder.no_model(GW({}, []), IV, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and got["text"].startswith(ladder.HAVE_LEAD)  # wording changed on the coordinator's ruling (27 Dec 2026)


@pytest.mark.parametrize("q", ["TCS P/E against its peers", "What is the P/E of TCS?", "What is P/E?"])
def test_p_e_is_the_price_to_earnings_ratio_never_a_term_that_only_contains_it(q):
    assert nearest.glossary_term(q)["term"] == "Price-to-earnings ratio (P/E)"          # not "Cyclically adjusted P/E (CAPE)"
    assert nearest.glossary_term("What is the Shiller P/E of the Nifty?")["term"] == "Cyclically adjusted P/E (CAPE)"


@pytest.mark.parametrize("q,leads", [
    ("What is a reverse DCF?", True), ("How does carried interest work?", True), ("Explain drawdown in plain words", True),
    ("What is T+1 settlement, and how does it affect when I get my money?", False),
    ("What is the implied volatility of Infosys options before results?", False),        # a figure of a named company
    ("What is the market cap to GDP ratio for India and the US?", False),
    ("What is Bajaj Finance's ROE, and what drives it?", False),                          # the term is not what is asked about
    ("Is Nestle India expensive compared with its own 10-year average P/E?", False), ("Tell me something", False),
    ("How does a discounted cash flow model work, step by step?", False),
    ("How does an ETF keep its price close to its NAV (creation and redemption)?", False),     # a mechanism the meaning does not give
    ("How are REIT distributions taxed (interest, dividend, repayment of capital)?", False),
    ("What is an ESOP pool, and how big should it be?", False), ("What is opportunity cost, with an investing example?", False),   # more asked
    ("What is the time value of money?", True), ("What are the Basel III capital rules in plain words?", True)])
def test_the_meaning_leads_only_when_the_question_asks_what_the_term_means(q, leads):
    assert nearest.opener_leads(q) is leads


async def test_switch_on_a_figure_question_keeps_the_gap_first_and_the_meaning_follows(monkeypatch):
    from finlit.ask.ontopic import honest_gap
    monkeypatch.setenv(explain.ENV, "on")
    got = await ladder.no_model(GW({}, []), IV, intro=ladder.DATA_INTRO_NO_MODEL)
    lines = [x for x in got["text"].split("\n") if x.strip()]
    assert got["rung"] == "have", got["text"][:500]
    assert lines[0] == "FinLit doesn't hold the implied volatility of Infosys options.", lines[:3]   # the gap names its subject, not the
    # (wording changed on the coordinator's ruling, 27 Dec 2026: never "does not hold a figure that answers this directly")
    assert IV not in lines[0]                                                          # whole question quoted back (the coordinator, 27 Dec 2026)
    assert lines[1] == explain.HEADINGS[0] and lines[2].startswith("- Implied volatility"), lines[:4]           # then what the term means
    assert honest_gap(got["text"])                                              # still an honest gap: the meaning is not passed off as the answer
    assert sum(1 for x in lines if ladder.HAVE_LEAD in x) <= 1                  # the gap is said once (wording changed on the coordinator's ruling)
    assert any(re.search(r"\bfinlitventures\.com/[a-z]", x) for x in lines[2:])     # the nearest pages still follow


async def test_switch_on_a_meaning_question_opens_with_the_held_meaning_then_one_gap_line(monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")
    q = "What is implied volatility?"
    got = await ladder.no_model(GW({}, []), q, intro=ladder.DATA_INTRO_NO_MODEL)
    lines = [x for x in got["text"].split("\n") if x.strip()]
    assert got["rung"] == "have", got["text"][:500]
    assert lines[0].startswith("Implied volatility"), lines[:3]  # the coordinator's ruling (27 Dec 2026, 19:18): no leading "- " in line one with explain on; the same line, without the dash
    assert lines[1].startswith(ladder.HAVE_INTRO) and lines[1].count(".") <= 2      # one gap line
    assert sum(1 for x in lines if ladder.HAVE_INTRO in x) <= 1


async def test_switch_on_with_no_term_the_have_reply_is_as_before(monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")
    q = "How big should my emergency fund be, and where should I keep it?"
    monkeypatch.setattr(nearest, "glossary_term", lambda q: None)
    got = await ladder.no_model(GW({}, []), q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["text"].startswith(ladder.HAVE_INTRO)


# ------------------------------------------------------------------------------------------------ Context and Watch from the answer's doc
import asyncio  # noqa: E402
import time  # noqa: E402

from test_ladder_sections_own import _doc  # noqa: E402

CEMENT = "/learn/sectors/construction-materials/cement-cement-products"
CEMENT_DOC = _doc("Cement & Cement Products", CEMENT,
                  ("key", "Key highlights", "41 listed cement companies are worth ₹4,21,000 Cr.", False),
                  ("drivers", "What moves the industry", "Housing and road building drive demand; coal and pet coke prices drive costs.", False),
                  ("watch", "What to watch next", "The core sector data on 31 Dec 2026 and the results season from mid-January.", True))
SHOWN = ["From FinLit Learn:", "- Cement, key highlights: 41 listed cement companies are worth ₹4,21,000 Cr. (FinLit Learn: Cement & Cement "
         f"Products › Key highlights · 18 Dec 2026, finlitventures.com{CEMENT}?view=full#key)"]


def test_the_doc_behind_the_answer_is_its_first_learn_lines_doc():
    assert nearest.doc_of(SHOWN) == CEMENT
    assert nearest.doc_of(["- Nifty 50: 25,526.00 on 23 Dec (finlitventures.com/indices)."]) is None
    assert nearest.doc_of([]) is None


def test_the_drivers_and_watch_leads_come_under_their_headers_cited_and_a_locked_one_says_so():
    got = [x for x in nearest.doc_blocks(CEMENT_DOC, "How is the cement industry doing?", SHOWN) if x]
    assert got[0] == nearest.MOVES_HEAD and "Housing and road building drive demand" in got[1] and "What moves the industry" in got[1]
    assert got[2] == nearest.WATCH_HEAD and "core sector data on 31 Dec 2026" in got[3] and got[3].endswith(f"{CEMENT}#watch)")
    assert ladder.LOCKED_NOTE.strip() in got[3]
    assert len(got) == 4


def test_a_doc_without_the_sections_or_a_lead_already_shown_adds_nothing():
    bare = _doc("Cement & Cement Products", CEMENT, ("key", "Key highlights", "41 listed cement companies are worth ₹4,21,000 Cr.", False))
    assert nearest.doc_blocks(bare, "How is the cement industry doing?", SHOWN) == []
    assert nearest.doc_blocks({"found": False}, "q", SHOWN) == []


class _Slow:
    async def json(self, path, params=None, **k):
        await asyncio.sleep(5)
        return CEMENT_DOC


class _Fails:
    async def json(self, path, params=None, **k):
        raise RuntimeError("down")


class _Reads:
    def __init__(self):
        self.calls = []

    async def json(self, path, params=None, **k):
        self.calls.append((path, dict(params or {})))
        return CEMENT_DOC


async def test_the_read_fails_closed_and_never_sends_the_question():
    t0 = time.monotonic()
    assert await nearest.read_blocks(_Slow(), SHOWN, "q", time.monotonic() + 0.3) == []
    assert time.monotonic() - t0 < 1.0                                         # never past `until`
    assert await nearest.read_blocks(_Fails(), SHOWN, "q", time.monotonic() + 5) == []
    assert await nearest.read_blocks(_Reads(), SHOWN, "q", time.monotonic() - 1) == []     # no time left: no read
    gw = _Reads()
    got = await nearest.read_blocks(gw, SHOWN, "How is the cement industry doing?", time.monotonic() + 5)
    assert got and gw.calls == [("/api/learn/ai", {"id": CEMENT, "q": ""})]



class _LearnGW:
    """The cement doc found by the open Learn search, then its read for the blocks."""
    def __init__(self):
        self.calls = []

    async def json(self, path, params=None, **k):
        self.calls.append(path)
        if path == "/api/learn/pieces":
            return {"pieces": [{"doc": "Cement & Cement Products", "heading": "Key highlights", "section": "Key highlights", "as_of": "2026-12-18",
                                "text": "41 listed cement companies are worth ₹4,21,000 Cr; cement demand grew 6% in the quarter.",
                                "cite": "FinLit Learn: Cement & Cement Products › Key highlights · 18 Dec 2026", "link": f"{CEMENT}?view=full#key"}]}
        if path == "/api/learn/ai":
            return CEMENT_DOC
        return {}


async def test_switch_on_the_shaped_answer_gets_the_docs_context_and_watch(monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")
    gw = _LearnGW()
    got = await ladder.no_model(gw, "How is cement demand doing?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "data", got["text"][:400]
    parts = got.get("parts") or {}
    assert any("Housing and road building drive demand" in x for x in parts.get("context", [])), parts     # B7's #2612: the drivers are Context
    assert not any("Housing and road building" in x for x in parts.get("meaning", []))
    assert any("core sector data on 31 Dec 2026" in x for x in parts.get("watch", [])), parts
    assert gw.calls.count("/api/learn/ai") == 2                                 # the section read, then the one read for the blocks


async def test_switch_off_no_doc_is_read_and_the_answer_is_as_before(monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)
    gw = _LearnGW()
    got = await ladder.no_model(gw, "How is cement demand doing?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert gw.calls.count("/api/learn/ai") == 1 and "Housing and road building" not in got["text"]      # only the section read, as today


# ------------------------------------------------------------------------------------------------ an advice question, answered with facts
from finlit.ask import advice as _advice  # noqa: E402
from finlit.ask import nodata as _nodata  # noqa: E402
from finlit.ask.service import reads_like_advice as _rla  # noqa: E402


@pytest.mark.parametrize("sym", ["INFY", "TCS", "HDFCBANK", "M&M"])
def test_the_describing_question_is_not_itself_advice_or_a_question_finlit_turns_away(sym):
    q = nearest.advice_facts_question(sym)
    assert _advice.advice_intent(q) is None and not _nodata.asks_estimates(q)
    assert sym in q and not _rla(q)


def test_the_not_advice_line_names_the_company_and_carries_no_advice_wording():
    line = nearest.not_advice_line("INFY")
    assert "INFY" in line and "does not advise" in line and not _rla(line)
    import re
    assert not re.search(r"\b(?:buy|sell|hold|target|best stock|accumulate|exit)\b", line, re.I)


def test_the_not_advice_line_goes_first_then_the_facts():
    # the coordinator's ruling (26 Dec 2026): line 1 is the rule; it used to follow the first figure
    line = nearest.not_advice_line("TCS")
    got = nearest.with_not_advice("Here is what FinLit has:\n\n**TCS**\n- Price: ₹4,124\n- P/E 29.4x", "TCS").split("\n")
    assert got[0] == line and got.count(line) == 1 and "- Price: ₹4,124" in got[1:]
    assert nearest.with_not_advice("No figure here.", "TCS").startswith(line)
    assert len(line.split()) <= 8


def test_the_term_the_question_asks_about_wins_over_a_longer_one_later():
    # the coordinator, 27 Dec 2026 (B7's trace of the owner's 35): "What is X" defines X; the others only if there is room
    q = "What is a REIT in India, and how have Embassy Office Parks REIT's payouts compared with a bank fixed deposit?"
    assert "REIT" in nearest.glossary_term(q)["term"]
    assert nearest.glossary_term("What is a fixed deposit, and how does it compare with a REIT?")["term"] == "Fixed deposit"
    assert nearest.glossary_term("How have REIT payouts compared with a bank fixed deposit?")["term"] == "Fixed deposit"   # nothing asked: longest
    assert "ROE" in nearest.glossary_term("What is Bajaj Finance's ROE?")["term"]


def test_an_acronym_is_matched_only_as_written():
    # B7's question: _index compiles an acronym without re.I, so a plain word in lower case never names it
    assert nearest.glossary_term("How are car and two-wheeler makers doing?") is None or "adequacy" not in nearest.glossary_term(
        "How are car and two-wheeler makers doing?")["term"].lower()
    assert nearest.glossary_term("Should I start a sip this month?") is None or "systematic" not in nearest.glossary_term(
        "Should I start a sip this month?")["term"].lower()


@pytest.mark.parametrize("q, want", [
    # the coordinator's review of #2769 (27 Dec 2026): the asked term ENDS its phrase
    ("What is IPO grey market premium?", "Grey market premium"),
    ("What are SEBI's fund categories: large cap, flexi cap, mid cap and so on?", "Large cap"),
    ("What is Bajaj Finance's ROE, and what drives it?", "ROE"),
    ("What is India's current account deficit as a share of GDP?", "Current account"),
    # a short or common name, an acronym alias, a hyphenated name, a lower-case acronym: when it IS the whole asked phrase
    ("What is beta?", "Beta"),
    ("What is book value per share?", "Book value per share"),
    ("What is net interest margin for a bank?", "Net interest margin"),
    ("What is an index fund?", "Index fund"),
    ("What is a fund of funds?", "Fund of funds"),
    ("What is GNPA and how does it differ from provision coverage ratio?", "Gross NPA"),
    ("What is debt to equity ratio?", "Debt-to-equity"),
    ("what is roce", "ROCE"),
])
def test_the_asked_term_ends_its_phrase(q, want):
    assert want in nearest.glossary_term(q)["term"]


@pytest.mark.parametrize("q", [
    # what is asked about is not held: a later term is never defined in its place
    "What is a velmorite in a mutual fund's expense ratio?",  # invented, so no Glossary entry can hold it (#2816 added Alpha, 27 Dec 2026)
    "What is a zorvane, and how does it differ from a fixed deposit?",     # a made-up term, so no Glossary entry can ever hold it
    "What is quantitative tightening, and how fast is the Fed shrinking its balance sheet?",
])
def test_an_unheld_asked_term_is_not_replaced_by_a_later_one(q):
    assert nearest.glossary_term(q) is None


def test_a_held_acronym_before_the_term_does_not_stop_its_meaning_leading():
    assert nearest.opener_leads("What is IPO grey market premium?")
    assert not nearest.opener_leads("What is Bajaj Finance's ROE?")          # a figure of a company: the gap leads, as before


@pytest.mark.parametrize("q", [
    # the coordinator, 27 Dec 2026: the asked phrase is taken whole; not held whole or by its last words, a term from the question's second
    # half is never its answer. Invented terms, so that no Glossary entry can ever hold them.
    "What is a copper kettle spread, and how does it compare to a fixed deposit?",
    "What is a velvet ladder bond, and how does it differ from a fixed deposit?",
    "What is the tangerine quarter effect, and why does it matter for the Nifty 50?",
])
def test_an_unheld_asked_phrase_of_any_length_is_not_answered_by_a_later_term(q):
    assert nearest.glossary_term(q) is None


def test_a_term_from_the_first_half_or_the_head_of_x_of_y_stays():
    assert nearest.glossary_term("What is the minimum public shareholding rule, and who is exempt?")["term"] == "Public float"
    assert nearest.glossary_term("What is the beta of a portfolio of 40% HDFC Bank and 60% Infosys against the Nifty 50?")["term"] == "Beta"
    assert "Carried interest" in nearest.glossary_term('What are the "2 and 20" fees, hurdle rate and carried interest?')["term"]


def test_the_joining_word_check_reads_words_and_is_quick_on_a_long_run_of_tabs():
    # CodeQL, train 39: the check after the asked phrase is read word by word, never by a pattern of space runs
    assert nearest._asks_on(", and how does it compare?") and nearest._asks_on("\n\twhat is it?") and nearest._asks_on(" and why?")
    assert not nearest._asks_on(" in India?") and not nearest._asks_on(", and") and not nearest._asks_on("")
    import time
    t = time.monotonic()
    assert not nearest._asks_on("\t" * 20000 + "x") and not nearest._asks_on(" " + "?" * 20000)
    assert time.monotonic() - t < 0.5


def test_x_of_y_is_read_by_words_and_is_quick_on_a_long_run_of_tabs():
    # CodeQL, train 40: "X of Y" is cut word by word, never by a pattern of space runs
    assert nearest._x_of("the beta of a portfolio") == "the beta" and nearest._x_of("beta") is None and nearest._x_of("of a portfolio") is None
    assert nearest._x_of("the beta of") is None
    import time
    t = time.monotonic()
    assert nearest._x_of("beta" + "\t" * 20000 + "x") is None and nearest._x_of("beta" + "\t" * 20000 + "of\tY") == "beta"
    assert time.monotonic() - t < 0.5
