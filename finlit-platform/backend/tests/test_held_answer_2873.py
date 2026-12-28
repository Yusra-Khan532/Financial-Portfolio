"""The coordinator's #2873 review (28 Dec 2026), points 2 to 5, on the REAL Learn pack (finlit/learn/data), never on made-up pieces.

Point 2: a reply whose own lines hold the asked subject with a figure, a date or its explanation is never replaced by "not held"
(held_answer, pack_answer, clause_answers, answergeneral.general); "doesn't hold X" only for a whole phrase, a question's "my" never comes back.
Point 3: a neighbour that lacks the asked verb or measure (earns, the price, owns the most) never leads (measure_lead, answergeneral).
Point 4: heading pieces and list numbers are dropped whole, never shuffled in front (answering_sentence_leads).
Point 5: "times", never "×"; the index valuation names P/B and Nifty IT; "that day's" for a past day; "could not read it just now" only
when a read failed."""
from __future__ import annotations

import datetime as dt
import functools
import json
import re
from pathlib import Path

import pytest

from finlit.ask import answergeneral as G
from finlit.ask import explain, ladder

DATA = Path(ladder.__file__).resolve().parents[1] / "learn" / "data"


@functools.lru_cache(maxsize=1)
def _pack():
    """(title, path, section key, plain text) of every section of the Learn pack: its quick views and its concept docs."""
    from finlit.learn import pack
    out = []

    def add(d):
        for s in d.get("sections") or []:
            text = " ".join(re.sub(r"<[^>]{0,300}>", " ", str(s.get("lead") or "") + " " + str(s.get("body_html") or "")).split())
            out.append((str(d.get("title") or ""), str(d.get("path") or ""), str(s.get("key") or ""), text))
    for doc_id, view in pack.keys():
        add(pack.doc(doc_id, view) or {})
    for f in sorted((DATA / "concepts").glob("*.json")):
        add(json.loads(f.read_text(encoding="utf-8")))
    return out


def _line(rx: str) -> str:
    """The Learn line the search gives for the pack's own sentence matching rx: the sentence, then its cite, as facts_of writes it."""
    for title, path, key, text in _pack():
        m = re.search(rx, text)
        if m:
            end = text.find(". ", m.end())                         # rx starts the sentence; the line runs to its end
            said = text[m.start():end + 1 if end >= 0 else len(text)].strip()
            return f"- {said} (FinLit Learn: {title} › {key} · 28 Dec 2026, finlitventures.com{path}#{key})"
    raise AssertionError(f"the Learn pack holds no sentence for {rx!r}")


def _faq(q: str) -> str:
    """The pack's own FAQ pair for a question, as an FAQ line."""
    for title, path, as_of, asked, answer in ladder._pack_faqs():
        if asked == q:
            return f"- **{asked}** {answer} (FinLit Learn: {title} › Questions people ask › {asked} · 28 Dec 2026, finlitventures.com{path}#faq)"
    raise AssertionError(f"the Learn pack holds no FAQ {q!r}")


def _faq_with(rx: str) -> str:
    """The pack's own FAQ pair whose answer matches rx, as the search gives it: the answer, then its cite naming the FAQ's question."""
    for title, path, as_of, asked, answer in ladder._pack_faqs():
        if re.search(rx, answer):
            return f"- {answer} (FinLit Learn: {title} › Questions people ask › {asked} · 28 Dec 2026, finlitventures.com{path}#faq)"
    raise AssertionError(f"the Learn pack holds no FAQ answer for {rx!r}")


OFF = "- On FinLit's fund compare, two funds of one category can be set side by side over ten years. (FinLit Learn: Fund compare › x · 28 Dec 2026, finlitventures.com/learn/tools/fund-compare#x)"


# ---- point 2: a held answer is never replaced by "not held" (one test per item, the real pack)

def test_a_forex_reserves_how_large_leads_with_the_held_figure():
    q = "How large are India's foreign exchange reserves?"
    got = ladder.held_answer(["From FinLit Learn:", OFF, _faq("How big are world foreign exchange reserves?")], q)
    assert got and "$698.59 billion on 4 Dec 2026" in got[1]
    pieces = [{"role": "lead", "kind": "faq", "text": got[1][2:ladder._cite_at(got[1])], "source": "FinLit Learn: The dollar's share › Questions people ask"},
              {"role": "meaning", "kind": "definition", "text": "Foreign exchange reserves: The foreign currency assets held by the RBI.",
               "source": "FinLit Glossary: Foreign exchange reserves"}]
    doc = G.general(q, pieces, [])
    assert doc is None or not G._says_not_held(doc)               # never "doesn't hold how large ..." over $698.59 billion


def test_b_repo_rate_now_and_the_next_meeting_both_answered():
    q = "What is the repo rate now and when is the next RBI meeting?"
    meet = _line(r"FOMC decision on 27 Jan 2027, ECB on 4 Feb and RBI on 5 Feb")
    got = ladder.clause_answers(["From FinLit Learn:", meet], q)
    text = "\n".join(got)
    assert "6.00%, from 4 Dec 2026" in text and "RBI on 5 Feb" in text
    assert text.index("6.00%") < text.index("RBI on 5 Feb")      # the first clause's answer first
    pair = {"q": "When is the next RBI MPC, FOMC and ECB meeting?", "a": "The RBI's MPC meets on 3–5 Feb 2027 and announces on 5 Feb."}
    assert ladder.answers_a_clause(q, pair)                        # the meeting's own FAQ answers its clause: never taken out


def test_c_the_expense_ratio_cap_is_held_with_its_figures():
    q = "What is the expense ratio cap set by SEBI for mutual funds?"
    cap = _line(r"Under the SEBI \(Mutual Funds\) Regulations, 2026 a fund works out its NAV")
    pms = _line(r"A portfolio management service \(PMS\) needs at least ₹50 lakh")
    got = ladder.held_answer(["From FinLit Learn:", pms, cap], q)
    assert got and "2.10%" in got[1] and "0.95%" in got[1]        # the cap's own figures lead, never the PMS minimum


def test_d_the_elss_lock_in_is_held():
    got = ladder.held_answer(["From FinLit Learn:", OFF, _faq_with(r"units are locked in for three years")], "What is the lock-in period for ELSS funds?")
    assert got and "locked in for three years" in got[1]


def test_e_stt_on_futures_and_options_is_read_from_the_pack():
    got = ladder.pack_answer("What is the STT on futures and options?")       # #2905's row of this very question: "on the option premium"
    assert got and "0.05% on futures" in got[1] and "0.15% on the option premium" in got[1] and "1 Apr 2026" in got[1]
    assert "› Questions people ask › What is the STT on futures and options?" in got[1]


def test_f_a_credit_rating_downgrade_is_explained_by_its_faq():
    faq = _faq("What does a credit rating downgrade from AA to A mean for a bond?")
    got = ladder.held_answer(["From FinLit Learn:", OFF, faq], "What is a credit rating downgrade?")
    assert got and "credit rating downgrade" in got[1]


def test_g_a_stock_buyback_and_why_is_held_never_a_treasury_buyback():
    q = "What is a stock buyback and why do companies do it?"
    got = ladder.held_answer(["From FinLit Learn:", OFF, _faq_with(r"A tender-offer buyback takes shares from all holders")], q)
    assert got and "tender-offer buyback" in got[1]
    assert "Treasury" not in "\n".join(ladder.pack_answer("What is a stock buyback?"))


def test_h_i_a_held_figure_answers_and_a_non_answer_stays_honest():
    got = ladder.held_answer(["From FinLit Learn:", OFF, _line(r"Price change ≈ − modified duration")], "What is a debt fund's modified duration?")
    assert got and "modified duration" in got[1]
    assert ladder.pack_answer("How are gold ETFs taxed?") == []    # the pack holds no tax on gold ETFs: the honest reply is right
    perpetual = _line(r"SEBI has mutual funds value them as if they mature 100 years after issue")
    assert ladder.held_answer(["From FinLit Learn:", perpetual], "What happens to my mutual fund if the fund house shuts down?") == []


def test_a_series_finlit_does_not_keep_is_never_answered_by_a_line_naming_its_words():
    assert ladder.not_kept("How have Red Sea disruptions changed shipping times and costs?")


@pytest.mark.parametrize("said, line", [
    ("FinLit doesn't hold the fund manager decide what.", "FinLit doesn't hold an answer to this question."),
    ("FinLit doesn't hold the expense ratio cap set.", "FinLit doesn't hold an answer to this question."),
    ("FinLit doesn't hold a stock buyback and why.", "FinLit doesn't hold an answer to this question."),
    ("FinLit doesn't hold which bank has the lowest NPA.", "FinLit doesn't hold a ranking of banks by NPA."),
    ("FinLit doesn't hold what happens to my mutual fund if the fund house shuts down.",
     "FinLit doesn't hold an answer on what happens to a mutual fund if its fund house shuts down."),
    ("FinLit doesn't hold how large India's foreign exchange reserves are.", "FinLit doesn't hold how large India's foreign exchange reserves are."),
    ("FinLit doesn't hold Nifty IT's valuation.", "FinLit doesn't hold Nifty IT's valuation."),
])
def test_point_4_doesnt_hold_says_only_a_whole_phrase(said, line):
    assert G.tidy_not_held(said) == line


def test_a_ranking_names_its_plural():
    assert G.ranking_line("Which bank has the lowest NPA?") == "FinLit doesn't hold a ranking of banks."


# ---- point 3: the asked verb or measure leads

UPI_IPO = _line(r"An individual can apply through UPI for up to ₹5 lakh")


def test_how_upi_makes_money_is_never_answered_by_ipo_applications():
    earns = _faq("How do fintechs make money if UPI is free?")
    got, gone = ladder.measure_lead(["From FinLit Learn:", UPI_IPO, earns], "How does UPI make money?")
    assert got[1] == earns and not gone
    pieces = [{"role": "lead", "kind": "fact", "text": UPI_IPO[2:ladder._cite_at(UPI_IPO)], "source": "FinLit Learn: Shareholder events › IPO"},
              {"role": "context", "kind": "faq", "text": earns[2:ladder._cite_at(earns)], "source": "FinLit Learn: Fintech › Questions people ask"}]
    led = G._measure_leads("How does UPI make money?", pieces)
    assert led[0]["role"] == "lead" and "earn" in led[0]["text"]


def test_a_price_or_the_most_owned_not_in_any_line_takes_the_neighbours_out():
    output = _line(r"Cement output grew 15\.4% in October 2026")
    got, gone = ladder.measure_lead(["From FinLit Learn:", output], "What drives cement prices?")
    assert gone == [output] and not any(x.startswith("- ") for x in got)
    cut = _faq("Which sector are foreign investors cutting most?")
    got, gone = ladder.measure_lead(["From FinLit Learn:", cut], "Which sectors do foreign investors own the most?")
    assert gone == [cut]
    assert ladder.measure_lead(["From FinLit Learn:", output], "What drives cement prices, and how fast did output grow?")[1] == []   # another clause


# ---- point 4: heading pieces dropped whole

def test_heading_pieces_and_a_list_number_never_lead_shuffled():
    risk = _line(r"Banks are required to keep part of their funds in government bonds")
    whole = "- Banks, Risks and who is most exposed: 5. Rising bond yields. " + risk[2:]
    got = ladder.answering_sentence_leads(["From FinLit Learn:", whole], "How do rising bond yields hurt banks?")
    assert got[1].startswith("- Banks are required") and "Risks and who is most exposed: 5." not in got[1].split("(FinLit Learn")[0]


# ---- point 5

def test_times_never_the_sign():
    assert explain._typeset("a P/E of 59.2× and 3.1 × book") == "a P/E of 59.2 times and 3.1 times book"


@pytest.mark.parametrize("q, code, measure", [("Is Nifty Bank's P/B high?", "NIFBAN", "pb"), ("What is Nifty IT's valuation?", "NIFIT", None),
                                               ("What is the Nifty's P/E now?", "NIF50", None)])
def test_the_index_valuation_is_read_for_the_index_named(q, code, measure):
    ask = ladder.value_ask(q)
    assert ask and ask["code"] == code and ask.get("measure") == measure


def test_a_past_days_reading_is_compared_with_that_day_never_today():
    past = {"rows": [{"d": "2026-10-16"}], "stats": {"pb": {"now": 3.2, "median": 3.5, "pctile": 20}}}
    line = ladder.value_lines(ladder.value_ask("Is Nifty Bank's P/B high?"), past)[0]
    assert "Nifty Bank's P/B was 3.20 on 16 Oct 2026" in line and "lower than that day's" in line and "today's" not in line
    today = {"rows": [{"d": dt.date.today().isoformat()}], "stats": {"pe": {"now": 20.0, "median": 21.0, "pctile": 40}}}
    assert "lower than today's" in ladder.value_lines(ladder.value_ask("What is the Nifty's P/E now?"), today)[0]


def test_could_not_read_is_said_only_when_a_read_failed():
    q = "What is the implied volatility of Vega Paints options before results?"
    firm, _ = ladder.have_text(q, [], written=False)
    failed, _ = ladder.have_text(q, [], written=False, read_failed=True)
    assert "could not read it just now" not in firm and "It may not be in the filings and data FinLit keeps. Nothing is guessed." in firm
    assert "It may not be in the filings and data FinLit keeps, or FinLit could not read it just now. Nothing is guessed." in failed


@pytest.mark.parametrize("q", ["What is the ELSS lock-in period?", "How long is the ELSS lock-in?", "What is the lock-in period of ELSS funds?",
                               "What is the lock-in for ELSS funds?"])
def test_the_elss_lock_in_reaches_its_row(q):
    # the coordinator (28 Dec 2026, #2905): "period" beside "lock-in" is no subject word of its own; B91 has the row
    got = ladder.pack_answer(q)
    assert got and "› Questions people ask › What is the lock-in for ELSS funds?" in got[1]


def test_a_period_word_is_read_off_only_beside_its_noun():
    assert ladder.period_plain("What is the ELSS lock-in period?") == "What is the ELSS lock-in?"
    assert ladder.period_plain("How long is the ELSS lock-in?") == "What is the ELSS lock-in?"
    assert ladder.period_plain("What is the period of a bond?") == "What is the period of a bond?"


def test_two_qualifiers_of_one_noun_are_answered_part_by_part():
    # M6-6 (#2905's rows moved the rare words): "gross and net NPA" is answered by a line on gross NPA; a line on neither is not
    from finlit.ask import answergeneral as G
    q = "Compare gross and net NPA of the five largest public sector banks over the last five quarters."
    assert G._says_the_subject(q, "Gross NPA at the public sector banks fell from 3.5% to 1.69% on 30 Sep 2026.")
    assert not G._says_the_subject(q, "Credit at the public sector banks grew 19.3% in the year to October 2026.")
