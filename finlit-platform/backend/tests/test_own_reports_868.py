"""Task #868 (FinLit AI, B3): answers use FinLit's own deep reports and KPI facts first.

The owner's member run of 20 Dec 2026 (M6) asked these and FinLit AI did not reach its own figures: the combined profit of banks (Q7: "no combined
figure exists", while the Banks report states ₹1,22,534 Cr for the 24 largest banks, Jul-Sep 2026), CASA of the top private banks (Q5), PSU bank
NPAs (Q6), TCS and HCLTech revenue by geography (Q11), passenger-vehicle market shares (Q16), the fastest-growing IT companies (Q10).
  1. Which questions are about one deep-report industry, and which ask its combined figure, a peer table or a KPI (and which must not).
  2. The card of a combined figure: the Key highlights bullets of the measure asked, the report's own sentences, with the section and its date.
  3. Through POST /api/ask: an industry KPI question reads the industry's Learn doc before the model, with the note to use it before the web;
     a question about no industry reads nothing more.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

import pytest

from finlit.ask import cards, ownreports as O
from test_ask import FakeClient, ask, enable, pg
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"
BANKS = "A-I-financial-services--banks"
IT = "A-I-information-technology--it-software"
AUTOS = "A-I-automobile-and-auto-components--automobiles"


# ------------------------------------------------------------------------------------------------ 1. which questions
@pytest.mark.parametrize("q,doc", [
    ("What was the combined net profit of Indian banks last quarter?", BANKS),                          # M6 Q7
    ("How did CASA ratios of the top private banks move over the last four quarters?", BANKS),           # M6 Q5
    ("What are the GNPA and NNPA of PSU banks over the last 4 quarters?", BANKS),                        # M6 Q6
    ("Which carmakers gained market share in passenger vehicles this year?", AUTOS),                     # M6 Q16
    ("Which IT companies grew revenue fastest in FY26?", IT),                                            # M6 Q10
    ("What is the total market value of cement companies?", "A-I-construction-materials--cement-cement-products"),
])
def test_industry_questions_read_their_report_first(q, doc):
    got = O.wants_report(q)
    assert got is not None and got[0] == doc, q


def test_named_companies_of_one_report_count_for_a_kpi_question():
    q = "What share of TCS and HCLTech revenue comes from North America and BFSI?"                      # M6 Q11
    assert O.wants_report(q) is None                                                                    # no industry word
    assert O.wants_report(q, ["TCS", "HCLTECH"])[0] == IT                                               # both in the IT report
    assert O.wants_report("How is TCS doing?", ["TCS"]) is None                                         # no KPI asked
    assert O.wants_report("Compare TCS and HDFC Bank margins", ["TCS", "HDFCBANK"]) is None              # two industries: no one report


@pytest.mark.parametrize("q", ["What is a bank?", "How is HDFC Bank doing?", "What are the key risks for cement?", "What is P/E?",
                               "Compare banks and IT companies on profit growth", "Is it a good time to invest?"])
def test_other_questions_read_nothing_more(q):
    assert O.wants_report(q) is None


def test_a_combined_figure_is_asked_only_with_an_industry_a_sum_word_and_a_measure():
    assert O.asks_sum("What was the combined net profit of Indian banks last quarter?")[2] == ["profit"]
    assert O.asks_sum("What is the total revenue of IT services companies in Q2 FY27?")[:2] == (IT, "IT - Software")
    assert O.asks_sum("What is the net profit of banks?") is None                                       # no combined figure asked
    assert O.asks_sum("What is the combined profit of TCS Ltd?") is None                                # one company
    assert O.asks_sum("What is the combined strategy of banks?") is None                                # no measure the highlights state


# ------------------------------------------------------------------------------------------------ 2. the card
def _day(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d.day} {d.strftime('%b %Y')}"


def _key_section(doc_id: str):
    d = json.loads((DEEP / f"{doc_id}.json").read_text(encoding="utf-8"))
    return d, next(s for s in d["sections"] if s["key"] == "key")


def test_the_bullets_are_the_reports_own_sentences_by_their_label():
    _, k = _key_section(BANKS)
    rows = O.bullets(k["body_html"])
    labels = [r[0] for r in rows]
    assert labels[:3] == ["size", "profit", "income"] and "state banks" in labels
    profit = O.pick(rows, ["profit"])
    assert len(profit) == 1 and re.search(r"₹[\d,]+ Cr of net profit attributable to shareholders in \w{3}–\w{3} 20\d\d", profit[0])
    assert O.pick(rows, ["npa"])[0].startswith("State banks.") and re.search(r"gross NPA at [\d.]+%", O.pick(rows, ["npa"])[0])


class FakeConn:
    def __init__(self, row):
        self.row, self.args = row, None

    async def fetchrow(self, sql, *args):
        self.args = args
        return self.row


async def test_the_card_of_a_combined_figure_cites_the_section_and_its_date():
    d, k = _key_section(BANKS)
    conn = FakeConn({"title": k["title"], "as_of": d["as_of"], "answer_line": k.get("lead") or "", "body_html": k["body_html"], "access": "free",
                     "slug": d["path"], "name": "Banks"})
    c = await O.sums_card(conn, "What was the combined net profit of Indian banks last quarter?", ["free"])
    assert conn.args == (BANKS, ["free"])
    assert c["kind"] == "sums" and c["pages"] == [{"to": "/learn/sectors/financial-services/banks?view=full#key", "label": "Learn: Banks"}]
    lines = c["text"].splitlines()
    assert lines[0] == "Key highlights: Banks (FinLit Learn, Full report)"
    assert any(x.startswith("- Profit. ") and O.FIGURE.search(x) and x.endswith(f"[FinLit Learn: Banks › Key highlights · {_day(d['as_of'])}]") for x in lines)
    assert not any("Income." in x for x in lines)                                                      # only the measure asked
    assert cards.passes_guard(c) is not None
    # nothing to say: no card
    assert await O.sums_card(FakeConn(None), "What was the combined net profit of Indian banks last quarter?", ["free"]) is None
    assert await O.sums_card(conn, "What is the net profit of banks?", ["free"]) is None


async def test_library_card_gives_the_sums_card_first(monkeypatch):
    async def fake(conn, q, levels):
        return {"kind": "sums", "text": "Key highlights: Banks (FinLit Learn, Full report)\n- Profit. ... [FinLit Learn: Banks › Key highlights]",
                "pages": [], "sources": [], "shared": True}
    monkeypatch.setattr(O, "sums_card", fake)
    got = await cards.library_card(object(), "What was the combined net profit of Indian banks last quarter?", ["free"])
    assert got["kind"] == "sums"


# ------------------------------------------------------------------------------------------------ 3. through POST /api/ask
def _sent(client) -> str:
    return json.dumps(client.calls[0]["messages"], ensure_ascii=False)


@pg
async def test_an_industry_kpi_question_reads_its_learn_doc_before_the_model(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "off")
    client = FakeClient([{"text": ["From FinLit's Banks report."]}])
    enable(app, client)
    m = await signed_in(app, "own868@example.com", plan="gold")
    r, ev = await ask(m, "How did CASA ratios of the top private banks move over the last four quarters?")
    assert r.status_code == 200 and ev[-1][0] == "done"
    sent = _sent(client)
    assert '"page": "learn_docs"' in sent and "/learn/sectors/financial-services/banks" in sent       # read before the model
    assert "FinLit's own report first (task #868): the question is about Banks." in sent                # and the note with the question
    assert any(e == "status" and d.get("text") == "Reading FinLit's own industry report" for e, d in ev)


@pg
async def test_a_question_about_no_industry_reads_no_report(app, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_CARDS", "off")
    client = FakeClient([{"text": ["P/E is price over earnings."]}])
    enable(app, client)
    m = await signed_in(app, "own868b@example.com", plan="gold")
    r, _ = await ask(m, "What is P/E?")
    assert r.status_code == 200 and "task #868" not in _sent(client) and '"page": "learn_docs"' not in _sent(client)


# The reports are written again as their data moves (the figures change), so these check what a bullet states, not its figures.
@pytest.mark.parametrize("doc,measure,start,word", [
    (IT, "income", "The quarter in rupees.", "revenue"),
    (IT, "size", "A concentrated group.", "worth"),
    ("A-I-construction-materials--cement-cement-products", "profit", "Profit down, mostly on one-offs.", "net profit"),
    ("A-I-healthcare--pharmaceuticals-biotechnology", "income", "Sales up, profit down.", "sold"),
    (AUTOS, "profit", "Profit, as reported.", "net profit"),
])
def test_each_report_names_its_bullets_in_its_own_words_and_the_text_decides(doc, measure, start, word):
    _, k = _key_section(doc)
    got = O.pick(O.bullets(k["body_html"]), [measure])
    assert len(got) == 1 and got[0].startswith(start + " ") and word in got[0] and O.FIGURE.search(got[0])


def test_plain_text_closes_up_the_spaces_round_a_live_value():
    html = '<li><b>Size.</b><span class="lv" data-lv="a:x"> ₹ 6,80,330 </span>Cr together ( <span>17 Dec 2026</span> ) ;</li>'
    assert O.bullets(html) == [("size", "Size. ₹6,80,330 Cr together (17 Dec 2026);")]


# ------------------------------------------------------------------------------------------------ 21 Dec 2026: every industry with a Learn doc
@pytest.mark.parametrize("q,doc", [("Why did textile profits jump?", "A-I-textiles--textiles-apparels"),
                                   ("Which textile companies grew fastest?", "A-I-textiles--textiles-apparels"),
                                   ("How is the steel sector doing?", "A-I-metals-mining--ferrous-metals"),
                                   ("Why did bank profits jump?", "A-I-financial-services--banks"),
                                   ("Why are hospital chains doing well?", "A-I-healthcare--healthcare-services")])
def test_a_sector_question_with_no_company_reads_its_learn_doc_first(q, doc):
    assert O.wants_report(q)[0] == doc


@pytest.mark.parametrize("q,named", [("How is Tata Steel doing?", ()), ("Why did Arvind's textile profits jump?", ("ARVIND",)),
                                     ("What is denim?", ()), ("Why did steel and cement prices rise?", ())])
def test_a_company_a_definition_or_two_industries_reads_no_industry_doc(q, named):
    assert O.wants_report(q, named) is None


def test_every_wide_industry_has_its_learn_doc_and_the_note_puts_filings_before_press():
    from finlit.learn import tree
    slugs = O.slugs_of(tree.by_slug())
    assert all(d in slugs for d, _, _ in O.WIDE)
    assert "filings and FinLit's results data come before press reports" in O.NOTE and "first person" in O.NOTE
