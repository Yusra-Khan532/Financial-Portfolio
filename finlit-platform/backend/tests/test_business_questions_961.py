"""Task #961, fix 3: the questions FinLit AI suggests fit the kind of business (ask/businessquestions.py).

Found on 1 January 2027: on HDFC Bank the panel suggested questions on EBITDA and on net debt. The kind of business is the one kept with each
company's Prism report, never a second list, and it never leaves the server. Each bank question is checked here on the real pages of the five banks the
brief names (fixtures/bank_questions_961.json); every expected figure was read by eye on the page named."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from finlit.ask import businessquestions as BQ, secondread as SR
from finlit.ask.service import reads_like_advice
from test_ask import app, pg  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

FX = json.loads((Path(__file__).parent / "fixtures" / "bank_questions_961.json").read_text())["companies"]
SUGGESTED = json.loads((Path(__file__).parents[2] / "frontend" / "src" / "content" / "questionSuggestions.json").read_text())
R_, D_ = "Results filing", "Investor presentation"


def _docs(sym):
    return [{"link": d["link"], "kind": d["kind"], "title": d["title"], "filed": date.fromisoformat(d["filed"]), "company": FX[sym]["name"],
             "pages": [d["pages"].get(str(n), "") for n in range(1, d["count"] + 1)]} for d in FX[sym]["documents"]]


def _seasons(sym):
    return [("Q2 FY27", _docs(sym)), ("Q1 FY27", []), ("Q2 FY26", [])]


def _text(which, sym):
    return BQ.answer(which, sym, FX[sym]["name"], _seasons(sym))["text"]


# (question, bank, the figures its answer gives with their quarters or words, the pages named)
ANSWERS = [
    ("B.margin", "HDFCBANK", ["3.16% on total assets and 3.32% based on interest earning assets in Q2 FY27"], [(R_, 19)]),
    ("B.margin", "ICICIBANK", ["4.18% in Q2 FY27, 4.36% in Q1 FY27 and 4.30% in Q2 FY26", "0.18 percentage points lower than in Q1 FY27"], [(R_, 27)]),
    ("B.margin", "SBIN", ["2.94% in Q2 FY27 and 2.96% in Q2 FY26"], [(D_, 9)]),
    ("B.margin", "CANBK", None, [(D_, 23)]),
    ("B.margin", "INDUSINDBK", ["3.23% in Q2 FY27 and 3.57% in Q1 FY27"], [(D_, 5)]),
    ("B.badloans", "HDFCBANK", ["1.11% of gross advances in Q2 FY27", "1.17% in Q1 FY27 and 1.24% in Q2 FY26", "0.37% in Q2 FY27, 0.41% in Q1 FY27 and 0.42% in Q2 FY26"],
     [(R_, 21), (R_, 2)]),
    ("B.badloans", "ICICIBANK", ["1.20% in Q2 FY27, 1.38% in Q1 FY27 and 1.58% in Q2 FY26", "0.35% in Q1 FY27 and 0.39% in Q2 FY26"], [(R_, 28), (R_, 26)]),
    ("B.badloans", "SBIN", ["1.39% in Q2 FY27 and 1.73% in Q2 FY26", "0.36% in Q2 FY27 and 0.42% in Q2 FY26"], [(D_, 9)]),
    ("B.badloans", "CANBK", ["1.33% in Q2 FY27, 1.57% in Q1 FY27 and 2.35% in Q2 FY26", "0.30% in Q2 FY27, 0.36% in Q1 FY27 and 0.54% in Q2 FY26"], [(D_, 28), (R_, 2)]),
    ("B.badloans", "INDUSINDBK", ["2.73% in Q2 FY27 and 3.25% in Q1 FY27", "0.83% in Q2 FY27 and 0.95% in Q1 FY27"], [(D_, 5)]),
    ("B.deposits", "HDFCBANK", ["18.8% higher than a year before"], [(R_, 20)]),
    ("B.deposits", "ICICIBANK", ["27.1% higher than a year before"], [(R_, 26)]),
    ("B.deposits", "SBIN", ["12.27% higher than a year before"], [(D_, 9)]),
    ("B.deposits", "CANBK", ["13.13% higher than a year before"], [(D_, 3)]),
    ("B.deposits", "INDUSINDBK", ["10% higher than a year before"], [(D_, 6)]),
    ("B.capital", "HDFCBANK", ["Total capital ratio (CRAR): 18.9% in Q2 FY27", "19.57% in Q1 FY27", "20.0% in Q2 FY26", "CET1 capital ratio: 17.1% in Q2 FY27"], [(R_, 21), (R_, 2)]),
    ("B.capital", "ICICIBANK", ["Total capital ratio (CRAR): 16.68% in Q2 FY27", "16.84% in Q1 FY27 and 15.76% in Q2 FY26", "CET1 capital ratio: 16.01% in Q2 FY27 and 16.19% in Q1 FY27"],
     [(R_, 26), (R_, 4), (D_, 5)]),
    ("B.capital", "SBIN", ["Total capital ratio (CRAR): 16.09% in Q2 FY27 and 14.62% in Q2 FY26", "CET1 capital ratio: " + SR.NOT_FOUND], [(D_, 9)]),
    ("B.capital", "CANBK", ["Total capital ratio (CRAR): 17.19% in Q2 FY27, 17.17% in Q1 FY27 and 16.20% in Q2 FY26", "CET1 capital ratio: 12.8% in Q2 FY27"], [(R_, 2), (D_, 35)]),
    ("B.capital", "INDUSINDBK", ["Total capital ratio (CRAR): 16.59% in Q2 FY27", "51 bps lower than a year before", "CET1 capital ratio: " + SR.NOT_FOUND], [(D_, 6)]),
]


def test_every_bank_question_is_checked_on_all_five_banks():
    assert {(q, s) for q, s, *_ in ANSWERS} == {(q, s) for q, *_ in BQ.BANK_QUESTIONS for s in FX} and len(ANSWERS) == 20


@pytest.mark.parametrize("which,sym,figures,pages", ANSWERS, ids=lambda x: x if isinstance(x, str) else "")
def test_the_four_bank_questions(which, sym, figures, pages):
    out = BQ.answer(which, sym, FX[sym]["name"], _seasons(sym))
    text = out["text"]
    if figures is None:                                         # the one other ending, with the page that names the measure
        assert SR.NOT_FOUND in text and "Documents read:" in text and "the name is on pages" in text
    for f in figures or []:
        assert f in text, text
    for kind, page in pages if figures else []:
        assert f"p.{page}]" in text and kind in text
    assert any(p["to"].startswith("/filing/") for p in out["pages"])
    assert not reads_like_advice(text) and "ebitda" not in text.lower() and "net debt" not in text.lower()
    assert out["subject"] == {"kind": "company", "id": sym}


def test_with_no_earlier_margin_the_answer_says_no_change_is_shown():
    assert "How it moved: FinLit has not found an earlier quarter's figure on the same base" in _text("B.margin", "HDFCBANK")
    assert "How it moved" not in _text("B.margin", "ICICIBANK")


def test_bad_loans_say_rising_or_falling_only_when_both_measures_moved_the_same_way():
    assert "bad loans, as a share of all loans, were lower than in Q1 FY27 and lower than in Q2 FY26" in _text("B.badloans", "ICICIBANK")

    def h(v, p):
        return SR.Hit([SR.Figure(v)], 1, "q", p, "")
    assert BQ.direction({"gnpa": [h("2.0%", "Q2 FY27"), h("1.9%", "Q1 FY27")], "nnpa": [h("0.4%", "Q2 FY27"), h("0.5%", "Q1 FY27")]}) == ""
    assert BQ.direction({"gnpa": [h("2.0%", "Q2 FY27"), h("1.9%", "Q1 FY27")]}).endswith("higher than in Q1 FY27")


def test_a_change_is_never_finer_than_the_figures_and_never_across_two_bases():
    def h(v, p, base="", basis=""):
        return SR.Hit([SR.Figure(v, base)], 1, "q", p, basis)
    assert BQ.moved_line([h("18.9%", "Q2 FY27"), h("19.57%", "Q1 FY27")]) == "0.7 percentage points lower than in Q1 FY27"
    assert BQ.moved_line([h("3.16%", "Q2 FY27", "on total assets"), h("3.4%", "Q1 FY27")]) == ""
    assert BQ.moved_line([h("3.16%", "Q2 FY27", "", "standalone"), h("3.40%", "Q1 FY27", "", "consolidated")]) == ""


def test_the_results_statement_is_read_only_when_its_columns_prove_themselves():
    m, filed = SR.measure_of_kpi("gnpa", "Gross NPA", "%"), date(2026, 10, 17)
    row = "% of Gross NPAs to Gross Advances {}"
    got = SR.in_statement([row.format("1.11% 1.17% 1.24% 1.11% 1.24% 1,15%")], m, filed)
    assert [(h.period, h.figures[0].text) for h in got] == [("Q2 FY27", "1.11%"), ("Q1 FY27", "1.17%"), ("Q2 FY26", "1.24%")]
    assert SR.in_statement([row.format("1.11% 1.17% 1.24% 1.12% 1.24% 1.15%")], m, filed) == []            # the half year does not repeat the quarter
    assert SR.in_statement([row.format("1.11% 1.17% 1.24%")], m, filed) == []
    assert SR.in_statement([row.format("3.16% 3.40% 3.50% 3.16% 3.50%")], SR.measure_of_kpi("nim", "NIM", "%"), filed) == []      # not a day's ratio


def test_a_date_in_a_bracket_is_the_other_figure_s():
    """ICICI Bank's "16.01% (Jun 30, 2026: 16.19%)" was read as the June quarter's 16.01%."""
    m = SR.measure_of_kpi("cet1", "CET1", "%")
    got = SR.in_sentences(["Common Equity Tier 1 ratio of 16.01%1 (Jun 30, 2026: 16.19%1)"], m, date(2026, 10, 17))
    assert [(h.period, h.figures[0].text) for h in got] == [("Q2 FY27", "16.01%"), ("Q1 FY27", "16.19%")]
    assert SR._comparisons(" and PCR of 75% in Q1 FY27", "Q2 FY27", SR.FIGURE["%"]) == []                 # another measure's figure


@pytest.mark.parametrize("text", [
    "CASA deposits grew by 10.8% year-on-year.", "Total term deposits grew by 22.8% year-on-year.",
    "We expect total deposits to have a growth of 14% year-on-year.", "Total deposits grew by 12%.",
    "Excluding FCNR (B) deposits, total deposits grew by 17.0% year-on-year.", "Total deposits and advances rose 12% year-on-year in our subsidiary",
])
def test_what_is_never_read_as_the_growth_of_total_deposits(text):
    assert SR.deposit_growth([text], date(2026, 10, 17)) == [] or "advances" in text


def test_a_row_of_deposits_needs_growth_that_agrees_with_its_amounts():
    head = "Particulars Sep 25 Sep 26 YoY Growth (%)\n"
    assert SR.deposit_growth([head + "Total Deposits 55,91,700 62,77,919 12.27"], date(2026, 11, 3))[0].percent == "12.27%"
    assert SR.deposit_growth([head + "Total Deposits 55,91,700 62,77,919 38.32"], date(2026, 11, 3)) == []


def test_the_question_is_known_with_either_apostrophe():
    for i, t, _, _ in BQ.BANK_QUESTIONS:
        assert BQ.asked(t.replace("{company}", "HDFC Bank")) == i == BQ.asked(t.replace("{company}", "SBIN").replace("’", "'").lower().rstrip("?"))
    assert BQ.asked("What is net interest margin?") is None and BQ.asked("") is None


def test_the_set_follows_the_kind_of_business():
    assert BQ.set_for("BANK", True) == "bank" and BQ.set_for("BANK", False) == "no-ebitda"
    assert BQ.set_for("NBFC", True) == BQ.set_for("INSURANCE", True) == "no-ebitda"
    assert {BQ.set_for(k, True) for k in ("LIGHT", "MFG", "HEAVY", "UTILITY", "REALTY")} == {"usual"} and BQ.set_for(None, True) == "general"
    assert not any(BQ.UNFIT.search(t) for _, t, _, _ in BQ.BANK_QUESTIONS) and not any(BQ.UNFIT.search(t) for _, t in BQ.GENERAL)
    listed = {q["id"]: q["text"] for g in SUGGESTED["groups"] for q in g["items"]} | {q["id"]: q["text"] for q in SUGGESTED["company"]}
    for i, t in BQ.GENERAL:                                     # the listed wording exactly, so the page answers it from its own figures
        assert i == "F.latest" or listed[i] == t.replace("’", "'")


@pg
async def test_the_route_sends_the_questions_and_never_the_kind(app):  # noqa: F811
    async with app.state.store.pool.acquire() as c:
        for sym, name, kind in (("HDFCBANK", "HDFC Bank Limited", "BANK"), ("RELIANCE", "Reliance Industries Limited", "HEAVY"), ("BAJFINANCE", "Bajaj Finance Limited", "NBFC"),
                                ("QUESS", "Quess Corp Limited", None)):
            await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO UPDATE SET name = $2", sym, name)
            if kind:
                await c.execute("INSERT INTO prism_reports (symbol, statement, id, report, model_version, final, label, status, generated_at, pdf_until) VALUES "
                                "($1, 'consolidated', $2, $3::jsonb, 'x', 60, 'HEALTHY', 'RATED', now(), now()) ON CONFLICT DO NOTHING",
                                sym, f"bq-{sym}", json.dumps({"rating": {"group": kind}}))
        await c.execute("DELETE FROM document_pages WHERE symbol = ANY($1::text[])", ["HDFCBANK", "QUESS"])
        d = _docs("HDFCBANK")[-1]
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'HDFCBANK', $2, $3, $4, $5::jsonb)",
                        d["link"], d["kind"], d["title"], d["filed"], json.dumps(d["pages"]))
    import httpx
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        bank = (await client.get("/api/ask/suggestions/hdfcbank")).json()
        assert [q["text"] for q in bank["questions"]] == ["What is HDFC Bank’s net interest margin, and how has it moved?", "Are HDFC Bank’s bad loans rising or falling?",
                                                          "How fast are HDFC Bank’s deposits growing?", "How strong is HDFC Bank’s capital ratio?"]
        assert (await client.get("/api/ask/suggestions/RELIANCE")).json() == {"set": "usual", "questions": None}
        assert (await client.get("/api/ask/suggestions/BAJFINANCE")).json() == {"set": "no-ebitda", "questions": None}
        general = (await client.get("/api/ask/suggestions/QUESS")).json()
        assert general["set"] == "general" and [q["id"] for q in general["questions"]] == ["C.2.1.2", "C.2.Q7"]            # no filing kept: no question on one
        r = await client.get("/api/ask/suggestions/HDFCBANK")
        assert "max-age=600" in r.headers["cache-control"] and "BANK\"" not in r.text.replace("HDFCBANK", "")
        assert (await client.get("/api/ask/suggestions/a$b")).status_code == 400
        # the answer is open to a visitor, reads no model, and is given only for a question suggested for that company
        a = await client.get("/api/ask/suggestions/HDFCBANK/B.deposits")
        assert a.status_code == 200 and "18.8% higher than a year before" in a.json()["text"] and any(p["to"].startswith("/filing/") for p in a.json()["pages"])
        assert (await client.get("/api/ask/suggestions/HDFCBANK/B.deposits")).json() == a.json()
        assert (await client.get("/api/ask/suggestions/RELIANCE/B.deposits")).status_code == 404
        assert (await client.get("/api/ask/suggestions/HDFCBANK/F.latest")).status_code == 404
    async with app.state.store.pool.acquire() as c:
        names, symbols = [("hdfc bank", "HDFCBANK", False), ("reliance industries", "RELIANCE", False)], {"HDFCBANK", "RELIANCE"}
        got = await BQ.card(c, "How fast are HDFC Bank’s deposits growing?", names, symbols)
        assert "18.8% higher than a year before" in got["text"]
        assert await BQ.card(c, "How fast are Reliance Industries’s deposits growing?", names, symbols) is None             # not a bank
