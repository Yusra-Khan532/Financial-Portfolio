"""OWN-AI F5b (docs/finlit-ai/NO-API.md): with no model, a member's question matched to a question in FinLit Learn's "Questions people ask"
(ask/faq.py) is answered with that FAQ's answer, quoted word for word with its cite and page. The member's question is matched to the FAQ's
QUESTION, never to answer text (B7's finding of 22 Dec 2026: answer-text matching picked Domino's sales for a bank-failure question).

Strict on purpose: each near miss below is a real one from the measurement (22 Dec 2026), kept as a test that it stays unmatched."""
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from finlit.ask import faq, ladder
from test_integration import store  # noqa: F401

pg = pytest.mark.integration
AS_OF = datetime(2026, 12, 4, tzinfo=timezone.utc)


def _p(q, a, title, slug="/learn/x", view="quick"):
    return {"q": q, "a": a, "title": title, "slug": slug, "view": view, "as_of": AS_OF}


PAIRS = [
    _p("What is the repo rate now?", "6.00%, from 4 Dec 2026, after a 0.5-point rise.", "RBI monetary policy", "/learn/economy/rbi-monetary-policy"),
    _p("What is the difference between GDP and GVA?", "GVA is output by sector; GDP adds product taxes and subtracts subsidies.", "GDP and GVA"),
    _p("How fast are bank loans growing?", "19.3% in the year to 15 Nov 2026, against deposits at 16.4%, the RBI says.", "Banks"),
    _p("How fast is Varun growing?", "Volumes +28.7% in Jul–Sep 2026; India +22.5%.", "Beverages"),
    _p("Which companies have the least debt?", "Maithan Alloys and Sandur Manganese carry the least relative to equity.", "Ferrous Metals"),
    _p("Who grew volume fastest?", "JSW Dulux: +21% in Jul–Sep 2026.", "Paints"),
    _p("Why did profit fall while revenue rose?", "Margins narrowed to 11.3% from 12.4%.", "Iron & Steel Products"),
    _p("How much debt do generators carry?", "The median company owes 1.1x its equity.", "Power Generation"),
    _p("Which screener should I use?", "This one to combine many rules on figures.", "Stock screener"),
    _p("Why is there a deficit?", "India imports more goods than it exports, mainly oil, gold and electronics.", "Trade"),
    _p("What is India's current account deficit?", "$19.2 bn, 2.0% of GDP, in Jul–Sep 2026.", "Current account and balance of payments"),
    _p("What is a REIT?", "A listed trust that owns rent-earning property and pays out most income.", "Real Estate Investment Trusts (REITs)"),
]


def _q(question):
    got = faq.best(question, PAIRS)
    return got[1]["q"] if got else None


def test_a_question_finds_the_faq_that_asks_it():
    assert _q("What is the RBI repo rate now, and when did it last change?") == "What is the repo rate now?"
    assert _q("What is the difference between GDP and GVA, and why do they diverge?") == "What is the difference between GDP and GVA?"
    assert _q("How fast are bank loans and deposits growing in India?") == "How fast are bank loans growing?"
    assert _q("What are REITs and InvITs, and how do they pay investors?") == "What is a REIT?"       # the first part; plural acronym
    # AI-CONTENT's recall fixture XIM-03: the member's extra words ("share", "GDP") are in the FAQ's own answer
    assert _q("What is India's current account deficit as a share of GDP?") == "What is India's current account deficit?"
    assert _q("What is India's current account deficit as a share of exports?") is None


@pytest.mark.parametrize("question", [
    "How fast is the market growing?",                     # the FAQ names Varun: a name on either side must be on the other
    "Which companies have the most debt?",                 # most is not least
    "Who grew fastest and who fell most?",                 # shared words only name a measure, not a subject
    "Why did profit fall while revenue rose?",             # the FAQ leans on its page (one industry), the member named none
    "How much debt does this industry carry?",             # the member points at a page FinLit cannot see
    "Which screener should I use?",                        # "should I": never matched
    "What was India's merchandise trade deficit last month?",   # a value question; the FAQ's answer gives no figure
    "Why did Maruti's margins fall this quarter?",
    "What is the 50/30/20 budgeting rule?",
    "",
])
def test_near_misses_stay_unmatched(question):
    assert faq.best(question, PAIRS) is None


def test_the_rules_one_by_one():
    assert faq.kind("How much GST was collected?") == faq.kind("How fast is it growing?") == "how-much"
    assert faq.kind("Which sector?") == faq.kind("What is CPI?") == "what" and faq.kind("Is it open?") == "yes-no"
    assert faq.acronyms("What are REITs and NBFCs?") == {"reit", "nbfc"} and faq.acronyms("What is GDP?") == {"gdp"}
    assert faq.names("Why did Pidilite's margin fall?") == {"pidilite"} and faq.names("Why did profit fall?") == set()
    assert faq.polar("Which grew fastest?") == {0, 2} and faq.polar("Which fell least?") == {1, 3}
    assert faq.parts("What is X, and when did it change?") == ["What is X?"]
    assert faq.parts("What is CPI?") == ["What is CPI?"]


def test_pairs_are_read_from_the_faq_html():
    body = ('<details class="kd-dd" open=""><summary>How fast is the world growing?</summary><div><p>The IMF expects 3.1% in 2026 &amp; 3.4% '
            'in 2027.</p></div></details><details class="kd-dd"><summary>A heading, not a question</summary><div><p>x</p></div></details>')
    assert faq.pairs_of(body) == [("How fast is the world growing?", "The IMF expects 3.1% in 2026 & 3.4% in 2027.")]
    assert faq.pairs_of("") == [] and faq.pairs_of(None) == []


def test_the_reply_quotes_the_faq_word_for_word_with_its_cite_and_page():
    q = "What is the RBI repo rate now?"
    part, p = faq.best(q, PAIRS)
    r = faq.reply(q, part, p)
    assert r["text"].splitlines() == [
        'From FinLit Learn\'s "Questions people ask" on RBI monetary policy:', "",
        "What is the repo rate now?", "6.00%, from 4 Dec 2026, after a 0.5-point rise.", "",
        "Source: FinLit Learn: RBI monetary policy › Questions people ask › What is the repo rate now? · 4 Dec 2026"]
    assert r["pages"] == [{"to": "/learn/economy/rbi-monetary-policy#faq", "label": "RBI monetary policy"}]
    two = "What is the RBI repo rate now, and when did it last change?"
    part, p = faq.best(two, PAIRS)
    assert faq.reply(two, part, p)["text"].startswith("This answers the first part of your question: What is the RBI repo rate now?\n\nFrom FinLit Learn")


def test_the_switch(monkeypatch):
    assert faq.serves()
    monkeypatch.setenv(faq.FAQ_ENV, "off")
    assert not faq.serves()


# ------------------------------------------------------------------------------------------------ through the no-model ladder
async def _seed(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_section WHERE doc_id IN ('TF7', 'TF7H')")
        for doc_id, status in (("TF7", "live"), ("TF7H", "draft")):
            await conn.execute("INSERT INTO doc (doc_id, family, template, level, code, name, slug, title, status, phase) VALUES ($1, 'B', 'T1-D', "
                               "'macro', $1, 'Zircon policy', $3, 'Zircon policy', $2, 1) "
                               "ON CONFLICT (doc_id) DO UPDATE SET status = $2", doc_id, status, f"/learn/economy/zircon-policy{'-draft' if status == 'draft' else ''}")
        html = ('<details class="kd-dd" open=""><summary>What is the zircon export duty now?</summary><div><p>12%, since 1 Dec 2026 (CBIC).</p>'
                '</div></details>')
        draft = '<details><summary>What is the zircon import duty now?</summary><div><p>7%, a draft.</p></div></details>'
        await conn.execute(
            "INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, answer_line, body_html, as_of) VALUES "
            "('TF7', 'quick', 'faq', 1, 1, 'Questions people ask', 'primer', 'free', '', $1, $3), "
            "('TF7H', 'quick', 'faq', 1, 1, 'Questions people ask', 'primer', 'free', '', $2, $3)", html, draft, AS_OF)
    faq._cache.update(at=0.0, pairs=[])


async def _unseed(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM doc_section WHERE doc_id IN ('TF7', 'TF7H')")
        await conn.execute("DELETE FROM doc WHERE doc_id IN ('TF7', 'TF7H')")
    faq._cache.update(at=0.0, pairs=[])


@pg
async def test_the_ladder_answers_from_a_live_faq_and_never_from_a_draft(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ladder, "card_hook", None)
    await _seed(store)
    try:
        gw = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=store)))
        got = await ladder.no_model(gw, "What is India's zircon export duty now?", read_more=False)
        assert got["rung"] == "data" and got.get("via") == "faq"
        assert "12%, since 1 Dec 2026 (CBIC)." in got["text"] and "Source: FinLit Learn: Zircon policy › Questions people ask" in got["text"]
        assert got["pages"] == [{"to": "/learn/economy/zircon-policy#faq", "label": "Zircon policy"}]
        draft = await ladder.no_model(gw, "What is India's zircon import duty now?", read_more=False)
        assert draft.get("via") != "faq" and "a draft" not in draft["text"]
        monkeypatch.setenv(faq.FAQ_ENV, "off")
        off = await ladder.no_model(gw, "What is India's zircon export duty now?", read_more=False)
        assert off.get("via") != "faq"
    finally:
        await _unseed(store)


# ------------------------------------------------------------------------------------------------ the ladder's FAQ piece lines (the coordinator, 22 Dec 2026)
@pytest.mark.parametrize("text, body", [
    ("3 short answers, each taken from a section above. Emergency services are run by governments and contractors.",
     "Emergency services are run by governments and contractors."),
    ("Short answers to what investors ask most about world growth and China. The IMF expects 3.1% in 2026.", "The IMF expects 3.1% in 2026."),
    ("4 answers: the sector's 9 listed companies are worth ₹1,234 Cr.", "The sector's 9 listed companies are worth ₹1,234 Cr."),
    ("Eight short answers: the largest four grew 12%.", "The largest four grew 12%."),
    ("8 short answers, each with a figure from this report. Revenue rose 9%.", "Revenue rose 9%."),
    ("Revenue of the 25 companies with results rose 12.7%.", "Revenue of the 25 companies with results rose 12.7%."),   # an answer first: unchanged
])
def test_an_faq_piece_starts_at_its_first_answer_never_the_section_lead(text, body):
    assert ladder.faq_body({"text": text, "link": "/learn/x#faq"}) == body


def test_only_faq_pieces_lose_a_lead():
    t = "3 short answers, each taken from a section above. A."
    assert ladder.faq_body({"text": t, "link": "/learn/x#overview"}) == t                       # not an FAQ piece
    assert ladder.faq_body({"text": t, "section": "Questions people ask"}) == "A."
    assert ladder.faq_body({"text": t, "piece": "B39#faq~1"}) == "A."
    line, = ladder.piece_lines([{"text": "Short answers to what investors ask most about world growth. The IMF expects 3.1% in 2026.",
                                 "cite": "FinLit Learn: Global growth › Questions people ask › How fast is the world growing? · 22 Dec 2026",
                                 "link": "/learn/economy/global-growth#faq"}], "How fast is the world growing?")
    assert line.startswith("- The IMF expects 3.1% in 2026. (FinLit Learn: Global growth") and "Short answers" not in line
