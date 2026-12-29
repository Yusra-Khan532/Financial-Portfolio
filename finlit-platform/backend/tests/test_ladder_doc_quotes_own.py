"""OWN-AI B14 (the coordinator's queue, 23 Dec 2026): with no model, what one company said or disclosed on a topic (demand, guidance, capex, order
book, margins, debt reduction, BRSR: COM-29, COM-17, EST-16, ESG-02) is found in its own kept documents by FinLit's own search (no outside key,
no reranker), narrowed to that company, and quoted as filed with document, date and page. Nothing added, summed up or judged."""
from __future__ import annotations

import pytest

from finlit.ask import docstore, ladder, passages
from test_ask import ask, pg
from test_auth import app, signed_in  # noqa: F401  (fixtures and the sign-in helper)
from test_integration import ingested, store  # noqa: F401  (fixtures)

DEMAND = "What did management say about demand on the last earnings call?"


def page(sym, text, n=4, kind="Call transcript", title="Q2 FY27 earnings call transcript", filed="2026-10-20", link="https://www.nseindia.com/x.pdf"):
    return {"symbol": sym, "document": kind, "title": title, "filed": filed, "page": n, "link": link, "text": text}


@pytest.mark.parametrize("q, who, want", [
    (DEMAND, ["ULTRACEMCO"], {"symbol": "ULTRACEMCO", "label": "demand", "words": ["demand"]}),
    ("What is the company's capex plan for the next three years, and how will it be funded?", ["tatasteel"],
     {"symbol": "TATASTEEL", "label": "capex", "words": ["capex", "capital expenditure", "expansion", "capacity"]}),
    ("What guidance did management give for revenue and margins?", ["TCS"],
     {"symbol": "TCS", "label": "guidance and outlook", "words": ["guidance", "guide", "outlook", "expect", "target"]}),
    ("What does the company's BRSR report disclose on water, waste and employees?", ["ITC"],
     {"symbol": "ITC", "label": "its BRSR disclosures", "words": ["water", "waste", "emission", "employee", "brsr"]}),
])
def test_what_one_company_said_on_a_topic_is_read_from_its_own_documents(q, who, want):
    assert ladder.doc_ask(q, who) == want


@pytest.mark.parametrize("q, who", [("Are there any accounting red flags in the latest annual report?", ["X"]),            # COM-44: a verdict
                                    ("How does the company's guidance compare with what analysts expect?", ["X"]),         # EST-19: analysts
                                    ("Summarise the key points from Nvidia's earnings call.", []), (DEMAND, []), (DEMAND, ["A", "B"]),
                                    ("What is the demand outlook for cement?", []), ("Should I buy given the capex plan?", ["X"]),
                                    ("What is the share price?", ["X"]),
                                    ("What do high-frequency indicators (GST, e-way bills, power, fuel) say about demand?", ["PAGECO"]),   # ECO-17
                                    ("What do South Korea's first-20-days exports say about global demand?", ["PAGECO"]),               # XIM-04
                                    ("What does TSMC's monthly revenue say about AI demand?", ["PAGECO"])])                             # CTY-TW-03
def test_no_company_or_two_a_verdict_analysts_advice_or_no_topic_does_not(q, who):
    assert ladder.doc_ask(q, who) is None


def test_the_quote_starts_at_its_sentence_is_one_line_and_never_markup():
    t = "x " * 200 + "Volumes grew. Management said demand stayed <b>strong</b> in rural\nmarkets and `urban` held. " + "y " * 300
    q = ladder._quote(t, ["demand"])
    assert q.startswith("Management said demand stayed strong in rural markets and urban held.") and q.endswith("…")
    assert "<" not in q and "`" not in q and "\n" not in q and len(q) <= ladder.DOC_EXCERPT + 20
    assert ladder._quote("Demand was firm.", ["demand"]) == "Demand was firm." and ladder._quote("nothing here", ["demand"]) == ""


def test_lines_quote_this_company_only_with_document_date_and_page_say_a_widened_search_and_never_guess():
    ask_ = ladder.doc_ask(DEMAND, ["RELIANCE"])
    got = {"pages": [page("RELIANCE", "Retail grew. Demand in rural India stayed firm through the quarter, management said."),
                     page("TCS", "Demand for deals was strong.", n=2),                                  # another company: never quoted
                     page("RELIANCE", "Jio added users. Tariffs were unchanged.", n=7),                  # no topic word: not quoted
                     page("RELIANCE", "We expect demand to recover in the second half.", n=9, link="javascript:alert(1)")]}
    lines = ladder.doc_lines(ask_, got, {"widened": ["period"]})
    assert lines[0].startswith("- What RELIANCE itself said on demand, quoted as filed from its own documents (found by FinLit's own search; nothing added")
    assert lines[1] == "- Nothing matched within the period asked, so these passages come from other documents of RELIANCE, each with its own date."
    assert lines[2] == ("- \"Demand in rural India stayed firm through the quarter, management said.\" (Q2 FY27 earnings call transcript, filed "
                        "2026-10-20, p.4; https://www.nseindia.com/x.pdf).")
    assert lines[3] == "- \"We expect demand to recover in the second half.\" (Q2 FY27 earnings call transcript, filed 2026-10-20, p.9)."   # no unsafe link
    assert len(lines) == 4 and "TCS" not in " ".join(lines) and "Jio" not in " ".join(lines)
    none = ladder.doc_lines(ask_, {"pages": [got["pages"][1]]})
    assert none == ["- FinLit's kept documents of RELIANCE hold no passage on demand; nothing is guessed (finlitventures.com/documents)."]
    failed = ladder.doc_lines(ask_, None)
    assert all(ladder._NOT_HELD_LINE.match(x) for x in none + failed)                                   # the uncounted honest reply


async def test_the_read_uses_no_outside_key_and_no_reranker_and_a_failed_search_is_said(monkeypatch):
    seen = {}

    async def fake(store, query, given, **kw):
        seen.update(kw, given=given)
        return {"pages": [page("RELIANCE", "Demand held up.")]}, {"widened": []}
    monkeypatch.setattr(passages, "funnel_search", fake)
    monkeypatch.setattr(docstore, "store_of", lambda gw: object())
    lines = await ladder.doc_read(object(), ladder.doc_ask(DEMAND, ["RELIANCE"]), DEMAND)
    assert seen["key"] == "" and seen["rerank_key"] == "" and seen["given"] == {"symbol": "RELIANCE"} and lines[-1].startswith("- \"Demand held up.\"")

    async def broken(*a, **kw):
        raise RuntimeError("down")
    monkeypatch.setattr(passages, "funnel_search", broken)
    assert (await ladder.doc_read(object(), ladder.doc_ask(DEMAND, ["RELIANCE"]), DEMAND))[0].startswith("- FinLit could not read its kept documents")


# ------------------------------------------------------------------------------------------------ the whole route, as a member
@pg
async def test_a_member_on_a_company_page_gets_its_own_words_on_demand_quoted_from_its_transcript(app, ingested):  # noqa: F811
    st = app.state.store
    assert await docstore.put_pages(st, "https://www.nseindia.com/rel-q2.pdf", "RELIANCE", "Call transcript", "Q2 FY27 earnings call transcript",
                                    "2026-10-20", ["Opening remarks by the chairman.",
                                                   "Retail grew 18%. Demand in rural India stayed firm through the quarter, the CFO said."])
    assert await docstore.put_pages(st, "https://www.nseindia.com/tcs-q2.pdf", "TCS", "Call transcript", "TCS Q2 FY27 call", "2026-10-10",
                                    ["Demand for large deals was strong this quarter."])
    m = await signed_in(app, "docs-gold@example.com", plan="gold")
    r, ev = await ask(m, DEMAND, symbol="RELIANCE")
    text = "".join(d["text"] for e, d in ev if e == "text")
    assert r.status_code == 200 and ev[-1][1]["fallback"] == "data", text[:1500]
    assert "\"Demand in rural India stayed firm through the quarter, the CFO said.\" (Q2 FY27 earnings call transcript, filed 2026-10-20, p.2" in text, text[:2000]
    assert "large deals" not in text                                                                   # never another company's words
