"""Task #767 (docs/finlit-ai/PLAN.md B3): answer cards without a model (finlit/ask/cards.py).

  1. Each shape is found only when the question asks for it and nothing else (define, terms, economy, figures, compare, faq, section), and the
     questions that must go to the written answer (advice, why, outlook, another country, a follow-up) never get a card.
  2. Every line of a card carries its source in square brackets with its date; every figure is the source's own.
  3. A Free member never gets a card built from paid text; the shared cache keeps the two tiers apart.
  4. Through POST /api/ask: no model call, no question of the month used, counted as "computed" and as a card; a follow-up, "Go deeper" and
     ASK_CARDS=off go to the written answer.
"""
from __future__ import annotations

import dataclasses
import json
from datetime import datetime, timezone
from typing import Any, Dict

import pytest

from finlit.ask import cards, companies as C, service
from finlit.mcp.gateway import ToolError
from test_ask import FakeClient, ask, events_of, pg
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401


@pytest.fixture(autouse=True)
def _explain_off(monkeypatch):
    """These tests pin today's unshaped card text: the explain switch is held off here, whatever the environment says (B7's finding, 24 Dec
    2026: with ASK_EXPLAIN=on set, 11 of them read the shaped text). The shaped forms are pinned in tests/test_shaped_cards.py."""
    monkeypatch.setenv("ASK_EXPLAIN", "off")

ROWS = [["TCS", "Tata Consultancy Services Ltd", "532540"], ["INFY", "Infosys Ltd", "500209"], ["HDFCBANK", "HDFC Bank Ltd", "500180"],
        ["ICICIBANK", "ICICI Bank Ltd", "532174"], ["ITC", "ITC Ltd", "500875"]]
NAMES, SYMBOLS = C.index_from(ROWS)


class FakeGateway:
    def __init__(self, answers: Dict[str, Any]):
        self.answers, self.paths = answers, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.paths.append(path)
        a = self.answers.get(path)
        if a is None:
            raise ToolError(f"{subject} was not found in FinLit's data.")
        return a


def ratios(**vals):
    out = {}
    for k, (v, unit, period) in vals.items():
        out[k] = {"value": v, "unit": unit, "period": period, "label": {"pe": "P/E", "roe": "ROE", "roce": "ROCE", "pb": "P/B"}.get(k, k)}
    return {"latest": out, "meta": {"generatedAt": "2026-12-17T05:21:44+00:00"}, "history": {}}


def stock(name, price=2501.9, mcap=905209.34):
    return {"profile": {"name": name}, "quote": {"price": price, "marketCapCr": mcap, "high52": 3336.7, "low52": 1976.0, "asOf": "2026-12-18T10:08:33+05:30"},
            "range52": {"high": 3336.7, "low": 1976.0}, "dataQuality": {"priceAsOf": "2026-12-17"}}


MACRO = {"updatedAt": "2026-12-18T00:40:43+00:00", "cards": [
    {"key": "repo", "label": "RBI repo rate", "value": 6.0, "unit": "%", "period": "In force today", "prev": 5.5, "prevPeriod": "before 5 Dec 2026",
     "yearAgo": 5.25, "source": "RBI", "what": "The policy rate: what banks pay to borrow from the RBI overnight."},
    {"key": "cpi", "label": "CPI inflation", "value": 6.17, "unit": "%", "period": "Nov 2026", "prev": 6.09, "prevPeriod": "Oct 2026", "yearAgo": 0.49,
     "source": "MoSPI", "what": "Retail prices: what households pay, year on year."}]}


# ------------------------------------------------------------------------------------------------ 1. the shapes
@pytest.mark.parametrize("q, term", [("What is ROE?", "Return on equity (ROE)"), ("what does EBITDA mean", "EBITDA"), ("define CAGR", None),
                                     ("What is the repo rate?", "Repo rate"), ("What is dividend yield, and why does it matter?", None),
                                     ("What is a mutual fund?", "Mutual fund"), ("ROE meaning", "Return on equity (ROE)")])
def test_a_definition_is_the_glossary_entry_by_its_exact_name(q, term):
    t = cards.define_term(q)
    assert t is not None and (term is None or t["term"] == term)


@pytest.mark.parametrize("q", ["What is the current repo rate?", "What is TCS's P/E?", "What is the outlook for banks?", "What is US inflation?",
                               "What is ROE of TCS and why did it fall?", "Should I buy TCS?", "What is the meaning of life?"])
def test_no_definition_unless_the_whole_question_is_a_glossary_term(q):
    assert cards.define_term(q) is None


def test_two_terms_side_by_side_and_one_entry_for_both():
    a, b = cards.two_terms("What is the difference between P/E and P/B?")
    assert (a["term"], b["term"]) == ("Price-to-earnings ratio (P/E)", "Price-to-book ratio (P/B)")
    c = cards.glossary_card("P/E vs P/B")
    assert c["kind"] == "terms" and "| What it is |" in c["text"] and sum(1 for x in c["text"].splitlines() if x.startswith("|---|")) == 1
    one = cards.glossary_card("difference between CPI and WPI")      # one Glossary entry explains both: one definition
    assert one["kind"] == "define" and one["text"].startswith("CPI and WPI")


@pytest.mark.parametrize("q, keys", [("What is the current repo rate?", ["repo"]), ("India's CPI inflation", ["cpi"]), ("usd inr", ["usdinr"]),
                                     ("What is India's GDP growth?", ["gdp"]), ("repo rate and inflation", ["repo", "cpi"]),
                                     ("What is US inflation?", []), ("Why is inflation rising?", []), ("Will the RBI cut the repo rate?", []),
                                     ("What is India's GDP?", []), ("inflation forecast", [])])
def test_economy_figures_only_for_india_and_only_the_figure(q, keys):
    assert cards.economy_ask(q) == keys


@pytest.mark.parametrize("q, syms, metrics, compare", [
    ("What is TCS's P/E?", ["TCS"], ["pe"], False),
    ("Infosys market cap", ["INFY"], ["market_cap"], False),
    ("ROE of HDFC Bank", ["HDFCBANK"], ["roe"], False),
    ("HDFC Bank ROCE and P/E", ["HDFCBANK"], ["roce", "pe"], False),          # in the order asked
    ("compare ITC and TCS", ["ITC", "TCS"], list(cards.COMPARE_SET), True),     # the companies in the order named
    ("HDFC Bank vs ICICI Bank P/E", ["HDFCBANK", "ICICIBANK"], ["pe"], True)])
def test_company_lookups_are_found_with_their_measures(q, syms, metrics, compare):
    a = cards.figures_ask(q, NAMES, SYMBOLS)
    assert a is not None and (a.symbols, a.metrics, a.compare) == (syms, metrics, compare)


@pytest.mark.parametrize("q", ["Should I buy TCS?", "Why did TCS fall today?", "How is HDFC Bank doing?", "Tell me about Infosys", "TCS P/E target",
                               "Is TCS's P/E high compared with its history?", "What is TCS's revenue in Q2 FY27?", "TCS and Infosys"])
def test_anything_beyond_a_figure_goes_to_the_written_answer(q):
    assert cards.figures_ask(q, NAMES, SYMBOLS) is None


LIB = cards.Library(docs={
    "D1": cards.Doc("D1", "Cement & Cement Products", "Cement & Cement Products", "/learn/cement", "industry", cards.doc_keys("Cement & Cement Products")),
    "D2": cards.Doc("D2", "Banks", "Banks", "/learn/banks", "industry", cards.doc_keys("Banks"))})
LIB.pairs = [cards.Pair(d, v, "faq", "Questions people ask", "free", datetime(2026, 12, 17, tzinfo=timezone.utc), q, a, frozenset(cards.content(q)))
             for d, v, q, a in (("D1", "full", "How concentrated is the cement industry?", "Very. The largest five make up 84.2% of the value (17 Dec 2026)."),
                                ("D2", "full", "Which banks are the largest?", "HDFC Bank (₹13,48,510 Cr) on 17 Dec 2026."),
                                ("D2", "quick", "Why are there no companies here?", "A test answer."))]


@pytest.mark.parametrize("q, want", [("How concentrated is the cement industry?", "How concentrated is the cement industry?"),
                                     ("how concentrated is cement", "How concentrated is the cement industry?"),
                                     ("Which banks are the largest?", "Which banks are the largest?"),
                                     ("Which banks are the smallest?", None),                  # a word the pair does not answer
                                     ("Why are there no companies here?", None),              # the doc's subject is not named
                                     ("How concentrated is the steel industry?", None),
                                     ("Which banks are the largest today?", None)])           # about now: the live answer
def test_a_documented_question_matches_only_itself(q, want):
    p = cards.faq_match(q, LIB, ["free"])
    assert (p.question if p else None) == want


def test_live_figures_inside_inline_tags_keep_their_units_together():
    html = ('<details><summary>How concentrated is it?</summary><div><p>Worth ₹<span class="lf" data-fig="m">9,20,843</span> Cr, '
            '<b>84.2</b>% of the value (<span data-fig="d">17 Dec 2026</span>).</p><p>Second line.</p></div></details>')
    assert cards.faq_pairs(html) == [("How concentrated is it?", "Worth ₹9,20,843 Cr, 84.2% of the value (17 Dec 2026). Second line.")]


def test_faq_pairs_are_read_from_the_sections_own_html():
    html = ('<details class="kd-dd" open=""><summary>Why are there no companies here?</summary><div><p>Indian Railways is a government '
            'department.</p></div></details><details><summary>Freight</summary><div>not a question</div></details>')
    assert cards.faq_pairs(html) == [("Why are there no companies here?", "Indian Railways is a government department.")]


@pytest.mark.parametrize("q, key", [("What are the key risks for the cement industry?", "risk"), ("explain the growth drivers of banks", "drivers"),
                                    ("How does the cement industry make money?", "money"), ("What are the risks for banks and cement?", None),
                                    ("What are the risks for steel?", None), ("Are risks rising for banks?", None)])
def test_a_section_is_asked_for_one_topic_of_one_doc(q, key):
    got = cards.section_ask(q, LIB)
    assert (got[0] if got else None) == key


# ------------------------------------------------------------------------------------------------ 2. sources and figures
def test_every_line_of_a_document_card_has_its_source_and_date():
    c = cards.faq_card(cards.faq_match("How concentrated is the cement industry?", LIB, ["free"]), LIB)
    assert c["text"].splitlines()[1].endswith("[FinLit Learn: Cement & Cement Products › Questions people ask › How concentrated is the cement industry? · 17 Dec 2026]")
    assert "84.2%" in c["text"] and c["pages"] == [{"to": "/learn/cement?view=full#faq", "label": "Learn: Cement & Cement Products"}]
    d = cards.glossary_card("What is ROE?")
    assert all(line.endswith("]") for line in d["text"].splitlines()) and d["pages"][0]["to"] == "/glossary#return-on-equity-roe"


async def test_figure_cards_show_the_reports_own_values_with_periods_and_dates():
    gw = FakeGateway({"/api/stocks/TCS": stock("Tata Consultancy Services Ltd"), "/api/stocks/TCS/ratios": ratios(pe=(17.99, "x", "As of 16 Dec 2026"))})
    rows = [await cards.company_figures(gw, "TCS", ["pe"])]
    c = cards.figures_card(rows, cards.Ask(["TCS"], ["pe"], False))
    lines = c["text"].splitlines()
    assert lines[0] == "Tata Consultancy Services Ltd (TCS), from its FinLit company report:"
    assert lines[1] == "- P/E: 17.99× (As of 16 Dec 2026) [FinLit company report, ratios · updated 17 Dec 2026]"
    assert lines[2].startswith("- What it measures: Share price divided by earnings per share") and c["pages"][0] == {"to": "/stocks/TCS", "label": "TCS company report"}
    q = await cards.company_figures(gw, "TCS", ["price", "market_cap"])
    assert q["figures"]["price"][1] == "₹2,501.90" and q["figures"]["market_cap"][1] == "₹9.05 L Cr" and q["figures"]["price"][3] == "FinLit quote · 18 Dec 2026, 10:08 am IST"


async def test_a_comparison_leaves_out_a_measure_one_company_lacks_and_says_so():
    gw = FakeGateway({"/api/stocks/TCS": stock("Tata Consultancy Services Ltd"), "/api/stocks/HDFCBANK": stock("HDFC Bank Ltd", 980.0, 1348510.0),
                      "/api/stocks/TCS/ratios": ratios(pe=(17.99, "x", "TTM"), pb=(7.8, "x", "TTM"), roe=(43.37, "%", "TTM"), roce=(52.94, "%", "TTM"),
                                                       net_margin=(17.92, "%", "TTM"), revenue_cagr_5y=(10.22, "%", "5Y"), profit_cagr_5y=(8.7, "%", "5Y"),
                                                       debt_to_equity=(0.0, "x", "TTM")),
                      "/api/stocks/HDFCBANK/ratios": ratios(pe=(16.81, "x", "TTM"), pb=(2.23, "x", "TTM"), roe=(13.27, "%", "TTM"),
                                                            net_margin=(15.82, "%", "TTM"), revenue_cagr_5y=(22.08, "%", "5Y"), profit_cagr_5y=(19.02, "%", "5Y"))})
    ask_ = cards.figures_ask("compare TCS and HDFC Bank", NAMES, SYMBOLS)
    rows = [await cards.company_figures(gw, s, ask_.metrics) for s in ask_.symbols]
    kept = cards.settle(ask_, rows)
    assert "roce" not in kept.metrics and "debt_to_equity" not in kept.metrics
    c = cards.figures_card(rows, kept)
    assert "| Measure | TCS | HDFCBANK | Period |" in c["text"] and "| ROE | 43.37% | 13.27% | TTM |" in c["text"]
    assert "Not shown: ROCE (FinLit's report has no figure for HDFCBANK); Debt / equity (FinLit's report has no figure for HDFCBANK)." in c["text"]
    named = cards.figures_ask("TCS vs HDFC Bank ROCE", NAMES, SYMBOLS)                           # a measure the member named must be there
    assert cards.settle(named, [await cards.company_figures(gw, s, named.metrics) for s in named.symbols]) is None


def test_economy_lines_carry_period_publisher_and_the_reading_before():
    lines = cards.economy_lines(MACRO, ["repo", "cpi"])
    assert lines[0] == "RBI repo rate: 6.00% (In force today); 5.50% before 5 Dec 2026; 5.25% a year earlier [RBI, via FinLit's India economy page · updated 18 Dec 2026]"
    assert lines[1].startswith("CPI inflation: 6.17% (Nov 2026); 6.09% in Oct 2026")
    assert cards.economy_lines(MACRO, ["gdp"]) is None                                            # not on the page: no card


def test_a_card_that_reads_like_advice_is_never_given():
    assert cards.passes_guard({"kind": "faq", "text": "You should buy TCS now."}) is None
    assert service.reads_like_advice("You should buy TCS now.")
    assert cards.passes_guard({"kind": "faq", "text": "TCS's P/E is 17.99×."}) is not None


# ------------------------------------------------------------------------------------------------ 3. the shared cache keeps tiers apart
class FakeRedis:
    def __init__(self):
        self.kv: Dict[str, str] = {}

    async def get(self, k):
        return self.kv.get(k)

    async def set(self, k, v, ex=None):
        self.kv[k] = v


def test_the_cache_key_is_the_questions_words_and_the_tier():
    assert cards.qkey("What is ROE?") == cards.qkey("what is roe") and cards.qhash("What is ROE?") != cards.qhash("What is ROCE?")
    assert cards.tier_of(["free"]) == "free" and cards.tier_of(["free", "paid"]) == "paid"


async def test_live_figures_are_never_kept_and_definitions_carry_todays_figure(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    st = type("S", (), {"redis": FakeRedis(), "pool": None})()
    gw = FakeGateway({"/api/macro": MACRO, "/api/stocks/search-index": {"rows": ROWS}, "/api/stocks/TCS": stock("Tata Consultancy Services Ltd"),
                      "/api/stocks/TCS/ratios": ratios(roe=(43.37, "%", "TTM"))})
    C._cache.update(at=0.0, names=[], symbols=set())
    c = await cards.card_for(st, gw, "What is the repo rate?", ["free"])
    assert c["kind"] == "define" and c["text"].splitlines()[-1].startswith("- Now: RBI repo rate: 6.00% (In force today)")
    kept = json.loads(st.redis.kv[cards.KEY.format(v=cards.VERSION, tier="free", h=cards.qhash("What is the repo rate?"))])
    assert "Now:" not in kept["text"], "today's figure is added on each ask, never kept"
    e = await cards.card_for(st, gw, "What is the current repo rate?", ["free"])
    assert e["kind"] == "economy" and len(st.redis.kv) == 1, "a live figure card is never kept"
    f = await cards.card_for(st, gw, "What is ROE?", ["free"], page_symbol="TCS")                # asked on TCS's page: TCS's own ROE too
    assert f["text"].splitlines()[-1] == "- Tata Consultancy Services Ltd (TCS): ROE 43.37% (TTM) [FinLit company report, ratios · updated 17 Dec 2026]"
    monkeypatch.setenv("ASK_CARDS", "off")
    assert await cards.card_for(st, gw, "What is the current repo rate?", ["free"]) is None


# ------------------------------------------------------------------------------------------------ 4. through POST /api/ask
async def _doc(app):
    now = datetime(2026, 12, 17, tzinfo=timezone.utc)
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_piece WHERE doc_id = 'T767'")
        await conn.execute("DELETE FROM doc_section WHERE doc_id = 'T767'")
        await conn.execute("INSERT INTO doc (doc_id, family, template, level, code, name, slug, title, status, phase) VALUES ('T767', 'A', 'T1-D', 'industry', "
                           "'X767', 'Zircon Mining', '/learn/test767', 'Zircon Mining', 'live', 1) ON CONFLICT (doc_id) DO UPDATE SET status = 'live'")
        await conn.execute(
            "INSERT INTO doc_section (doc_id, view, section_key, version, section_no, title, layer, access, answer_line, body_html, as_of) VALUES "
            "('T767', 'full', 'faq', 1, 1, 'Questions people ask', 'primer', 'free', '', $1, $2), "
            "('T767', 'full', 'risk', 1, 2, 'Risks, and who is most exposed', 'primer', 'paid', 'Zircon prices and power costs would show first.', '', $2)",
            '<details><summary>How big is the zircon mining industry?</summary><div><p>Three listed miners worth ₹1,234 Cr together (17 Dec 2026).</p>'
            '</div></details>', now)
        await conn.execute(
            "INSERT INTO ai_piece (piece_id, chunk_id, doc_id, view, section_key, piece_no, heading, access, as_of, text, table_rows, tokens_est, page_version, "
            "embed_sha, tsv) VALUES ('T767#risk~1', 'T767#risk', 'T767', 'full', 'risk', 1, 'Risks, and who is most exposed', 'paid', $1, "
            "'Zircon prices and power costs would show first.', ARRAY['Risk · Why', 'Zircon price · Margins', 'Power · Costs'], 10, 1, 'x', "
            "to_tsvector('english', 'zircon risk'))", now)
    cards._LIB.at = float("-inf")   # the next ask reads the library afresh (0.0 did not when the clock since boot is under LIBRARY_SECONDS)


async def _drop(app):
    """The test doc leaves nothing behind (the Learn loader's tests count every doc and piece)."""
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ai_piece WHERE doc_id = 'T767'")
        await conn.execute("DELETE FROM doc_section WHERE doc_id = 'T767'")
        await conn.execute("DELETE FROM doc WHERE doc_id = 'T767'")
    cards._LIB.at = float("-inf")


@pytest.fixture
async def zircon(app):  # noqa: F811
    await _doc(app)
    yield
    await _drop(app)


def model_said(app, text="A written answer."):
    client = FakeClient([{"text": [text]}] * 4)
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="sk-test")
    from finlit.ask import api as ask_api
    ask_api._clients["sk-test"] = client
    return client


@pg
async def test_a_card_answers_without_the_model_and_without_using_a_question(app, zircon, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    client = model_said(app)
    m = await signed_in(app, "card767@example.com", plan="gold")
    before = (await m.get("/api/ask/quota")).json()["used"]
    r, ev = await ask(m, "What is ROE?")
    text = "".join(d["text"] for e, d in ev if e == "text")
    done = next(d for e, d in ev if e == "done")
    assert r.status_code == 200 and text.startswith("Return on equity (ROE): ") and client.calls == []
    assert done["engine"] == "card" and done["card"] == "define" and done["label"] == cards.LABEL and done["level"] == "brief"
    assert done["pages"][0]["to"] == "/glossary#return-on-equity-roe" and "not investment advice" in done["disclaimer"]
    assert next(d for e, d in ev if e == "meta")["subject"] == {"kind": "concept", "id": "return-on-equity-roe"}
    # task #875 (22 Dec 2026, the coordinator for the owner): a delivered card is one of the month's questions on a plan that has them (it used none)
    assert done["counted"] is True and (await m.get("/api/ask/quota")).json()["used"] == before + 1
    day = datetime.now(service.IST).date().isoformat()
    served = await app.state.store.redis.hgetall(f"ask:served:{day}")
    got = {(k.decode() if isinstance(k, bytes) else k): int(v) for k, v in served.items()}
    assert got.get("computed", 0) >= 1 and got.get("card", 0) >= 1 and "card_ms" in got

    r, ev = await ask(m, "How big is the zircon mining industry?")                                 # the doc's own question
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert "₹1,234 Cr together (17 Dec 2026)" in text and "[FinLit Learn: Zircon Mining › Questions people ask" in text and client.calls == []
    r, ev = await ask(m, "What are the key risks for the zircon mining industry?")                 # Gold opens the paid section
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert text.startswith("Risks, and who is most exposed: Zircon Mining (FinLit Learn, Full report)") and "| Zircon price | Margins |" in text
    assert client.calls == []


@pg
async def test_paid_text_never_reaches_a_free_member_and_follow_ups_go_to_the_model(app, zircon, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "on")
    client = model_said(app)
    m = await signed_in(app, "free767@example.com", plan="combined")      # a paid plan with FinLit AI whose Learn tier is the free one
    r, ev = await ask(m, "What are the key risks for the zircon mining industry?")
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert r.status_code == 200 and "Zircon prices and power costs" not in text and len(client.calls) == 1, "no card from paid text: the written answer"
    hist = [{"role": "user", "content": "What is P/E?"}, {"role": "assistant", "content": "P/E is ..."}]
    r, ev = await ask(m, "What is ROE?", history=hist)
    assert len(client.calls) == 2, "a follow-up is a written answer"
    r, ev = await ask(m, "What is ROE?", depth="deep")
    assert len(client.calls) == 3, "Go deeper is a written answer"
    monkeypatch.setenv("ASK_CARDS", "off")
    r, ev = await ask(m, "What is ROCE?")
    assert len(client.calls) == 4, "switched off: the written answer, as before"


def test_the_scorecard_counts_cards_within_computed_and_times_them():
    from finlit.ask import scorecard as SC
    r = SC.cost_row(10, 0.5, 92.0, "d", {"fresh": 10, "computed": 6, "card": 5, "cached": 4}, 7)
    assert r["numbers"]["cards"] == 5 and r["numbers"]["cardPct"] == 25.0
    assert any(x.startswith("Answer cards (step B3): 5 of the 6 worked out from FinLit's data") for x in r["lines"])
    s = SC.speed_row([], [], 4, 2000)
    assert s["numbers"]["cardSeconds"] == 0.5 and "4 in the last 7 days, 0.5 s on average" in s["lines"][1]
    assert "none yet" in SC.speed_row([], [8.0])["lines"][2]


@pg
async def test_with_no_model_key_a_card_still_answers_and_anything_else_is_answered_from_finlits_data(app, monkeypatch):  # noqa: F811
    # Task #771 (on main) ended the 503 "not switched on" without a key: anything a card does not answer is answered from FinLit's own data.
    monkeypatch.setenv("ASK_CARDS", "on")
    app.state.settings = dataclasses.replace(app.state.settings, anthropic_api_key="", openai_api_key="", perplexity_api_key="")
    m = await signed_in(app, "nokey767@example.com", plan="gold")
    r, ev = await ask(m, "What is ROE?")
    assert r.status_code == 200 and next(d for e, d in ev if e == "done")["engine"] == "card", "docs/finlit-ai/NO-API.md: the card needs no key"
    r, ev = await ask(m, "Why did TCS fall today?")
    done = next(d for e, d in ev if e == "done")
    assert r.status_code == 200 and done["engine"] == "finlit-data" and done["reason"] == "no_key"
    r, ev = await ask(m, "What is ROE?", history=[{"role": "user", "content": "hi"}, {"role": "assistant", "content": "Hello."}])
    done = next(d for e, d in ev if e == "done")
    assert r.status_code == 200 and done["engine"] == "finlit-data", "a follow-up never gets a card"


@pg
async def test_the_free_plan_gets_the_card_before_the_data_answer(app, monkeypatch):  # noqa: F811
    # The B3 and #771 orders met here: card_lookup comes before the cap <= 0 data answer, or Free members would never get a card.
    monkeypatch.setenv("ASK_CARDS", "on")
    m = await signed_in(app, "free767@example.com")                                 # Free: no written answers this month
    r, ev = await ask(m, "What is ROE?")
    assert r.status_code == 200 and next(d for e, d in ev if e == "done")["engine"] == "card"
    r, ev = await ask(m, "Why did TCS fall today?")
    done = next(d for e, d in ev if e == "done")
    assert r.status_code == 200 and done["engine"] == "finlit-data" and done.get("upgrade") is True


def test_a_worked_example_reads_as_numbered_steps_not_a_list():
    # The Glossary keeps a Worked example as 3 to 5 steps (glossary_parts.py); the card printed the Python list ("['Net profit: ...', ...]").
    c = cards.glossary_card("What is basic EPS?")
    line = next(x for x in c["text"].splitlines() if x.startswith("- Example: "))
    assert line.startswith("- Example: Net profit: ₹500 Cr. Preference dividends: ₹20 Cr. Weighted average ordinary shares: 40 Cr.") and "**₹12**" in line
    assert "['" not in c["text"] and "']" not in c["text"]
    for t in cards.glossary_index().values():                                         # every kept example reads the same way
        if t.get("example"):
            assert "['" not in cards.define_card(t)["text"], t["id"]


# ---------------------------------------------- the subject rule (OWN-AI's measurement, 22 Dec 2026: 4 of 6 matches on unseen questions off-subject)
# On the member path no page context reaches faq_match, so a question that points at a page ("this industry", "here", "they"), or that shares
# only measure words with a pair ("grew", "fastest", "capacity"), answered from one industry's FAQ. Now the member's own question must name the
# doc's subject, and a question that points at a page never matches. The four near-misses below each matched before.
LIB2 = cards.Library(docs={
    "S1": cards.Doc("S1", "Specialty Chemicals", "Specialty Chemicals", "/learn/specialty-chemicals", "industry", cards.doc_keys("Specialty Chemicals")),
    "S2": cards.Doc("S2", "Power", "Power", "/learn/power", "industry", cards.doc_keys("Power")),
    "S3": cards.Doc("S3", "Leisure Services", "Leisure Services", "/learn/leisure", "industry", cards.doc_keys("Leisure Services")),
    "S4": cards.Doc("S4", "Healthcare", "Healthcare", "/learn/healthcare", "sector", cards.doc_keys("Healthcare"))})
LIB2.pairs = [cards.Pair(d, "full", "faq", "Questions people ask", "free", datetime(2026, 12, 17, tzinfo=timezone.utc), q, "A test answer.",
                         frozenset(cards.content(q)))
              for d, q in (("S1", "Which specialty chemical companies grew fastest last quarter?"), ("S2", "How much power capacity does India have?"),
                           ("S3", "Which big leisure companies are not listed?"), ("S4", "Which part of healthcare grew fastest?"))]


@pytest.mark.parametrize("q", ["How many companies grew last quarter?",                # S0105: matched specialty chemicals
                               "How much capacity does this industry have?",          # S0112: matched power
                               "Which big companies in this industry are not listed?",  # S0398: matched leisure
                               "Which sector grew fastest?"])                           # S0425: matched healthcare
def test_a_question_that_does_not_name_the_subject_matches_no_industrys_faq(q):
    assert cards.faq_match(q, LIB2, ["free"]) is None


@pytest.mark.parametrize("q, want", [("Which specialty chemical companies grew fastest last quarter?", "S1"),
                                     ("How much power capacity does India have?", "S2"),
                                     ("Which big leisure companies are not listed?", "S3"),
                                     ("Which part of healthcare grew fastest?", "S4"),
                                     ("How much power capacity does this industry have?", None)])   # names power, but points at a page
def test_the_same_questions_naming_their_subject_still_match(q, want):
    p = cards.faq_match(q, LIB2, ["free"])
    assert (p.doc_id if p else None) == want


def test_the_subject_rule_is_shared_and_pure():
    """OWN-AI's FAQ matcher (ask/faq.py) uses the same two rules, so the two never answer one question differently."""
    assert cards.points_at_page("How much capacity does this industry have?") and cards.points_at_page("Which of them are here?")
    assert cards.points_at_page("What are its main risks?")                               # OWN-AI's shared list: "its" points outside
    assert not cards.points_at_page("How concentrated is the cement industry?") and not cards.points_at_page("Is it taxed when sold?")
    keys = cards.doc_keys("Healthcare")
    assert cards.names_subject("Which part of healthcare grew fastest?", keys) and not cards.names_subject("Which sector grew fastest?", keys)
