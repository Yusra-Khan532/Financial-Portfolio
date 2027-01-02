"""Task #961, fix 2: FinLit AI never says a figure is missing from a document that prints it.

Found on 1 January 2027: "What is HDFC Bank's net interest margin?" was answered "Not printed in the investor presentation of 17 Oct 2026". That
filing is a one-page covering letter; the margin is on page 19 of the results filing of the same day (3.16% on total assets, 3.32% on interest
earning assets). Before FinLit says it could not find a figure, every kept document of the quarter is now searched once more by every name the
measure is printed under (ask/secondread.py), and the only two endings are the figure with its page, or the exact line with what was read.

The 30 questions are in fixtures/second_read_961.json: ten on banks, ten on other companies, five whose figure is a table's row, five whose
figure no document of the company prints. Every expected figure was read by eye on the page named."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from finlit.ask import figcheck, kpicards as KC, ontopic, secondread as SR
from finlit.kpireg import bank_deck as BD, registry as R, service as KS
from test_ask import pg  # noqa: F401
from test_integration import store  # noqa: F401

FX = json.loads((Path(__file__).parent / "fixtures" / "second_read_961.json").read_text())
OLD_WORDS = ("not printed", "does not disclose", "not disclosed", "does not mention", "does not report")


def _docs(sym):
    c = FX["companies"][sym]
    return [{"link": d["link"], "kind": d["kind"], "title": d["title"], "filed": date.fromisoformat(d["filed"]), "company": c["name"],
             "pages": [d["pages"].get(str(n), "") for n in range(1, d["count"] + 1)]} for d in c["documents"]]


def test_the_set_is_the_brief_s():
    n = {g: sum(1 for q in FX["questions"] if q["group"] == g) for g in ("bank", "other", "table", "missing")}
    assert n == {"bank": 10, "other": 10, "table": 5, "missing": 5}
    assert len({q["symbol"] for q in FX["questions"] if q["group"] == "bank"}) == 10


@pytest.mark.parametrize("q", FX["questions"], ids=lambda q: q["q"])
def test_the_thirty_questions(q):
    docs = _docs(q["symbol"])
    m = SR.measures_asked(q["q"])[0]
    hits = SR.search(docs, m, KC.period_asked(q["q"]))
    if q["figures"] is None:
        assert hits == []
        text, links = SR.not_found(docs, [m])
        assert text.startswith(SR.NOT_FOUND + "\nDocuments read:") and text.count("\n- ") == len(docs) == len(links)
        for d in docs:
            assert SR.doc_name(d) in text and f"filed {d['filed'].day} " in text
    else:
        h = hits[0]
        assert [f.text for f in h.figures] == q["figures"]
        assert (h.doc["kind"], h.page) == (q["document"], q["page"])
        text = SR.found_line(m.name, h)
        assert all(f in text for f in q["figures"]) and f"p.{q['page']}" in text and SR.doc_name(h.doc) in text
        number = q["figures"][0].split("%")[0].split()[-1] if "%" in q["figures"][0] else None
        link = SR.hit_links([h])[0]["to"]
        assert link.startswith(f"/filing/{figcheck.filing_id(h.doc['link'])}/{q['page']}?f=") and (number is None or number in link)
    assert not any(w in text.lower() for w in OLD_WORDS)


def test_hdfc_bank_s_margin_names_the_basis_and_both_bases():
    h = SR.search(_docs("HDFCBANK"), SR.measures_asked("What is HDFC Bank's net interest margin?")[0])[0]
    assert [(f.text, f.base) for f in h.figures] == [("3.16%", "on total assets"), ("3.32%", "based on interest earning assets")]
    assert h.basis == "standalone" and h.period == "Q2 FY27"


def test_the_two_documents_that_differ_are_both_shown_with_their_dates():
    a = {"link": "https://x/a.pdf", "kind": R.RESULTS, "title": "r", "filed": date(2026, 10, 17), "pages": ["Net interest margin was 3.40% in Q2 FY27."]}
    b = {"link": "https://x/b.pdf", "kind": R.DECK, "title": "d", "filed": date(2026, 10, 20), "pages": ["Net interest margin was 3.10% in Q2 FY27."]}
    hits = SR.search([b, a], SR.measures_asked("NIM?")[0])
    assert [h.figures[0].text for h in hits] == ["3.40%", "3.10%"] and "each figure is shown with its own date" in SR.both_line(hits)
    assert SR.both_line(hits[:1]) == ""
    b["pages"] = ["Net interest margin was 3.4% in Q2 FY27."]                       # the same figure rounded is no difference
    assert len(SR.search([a, b], SR.measures_asked("NIM?")[0])) == 1


@pytest.mark.parametrize("page", [
    "We expect net interest margin of 3.4% by FY28.",                               # guidance, never a reported figure
    "Net interest margin improved by 12 bps in Q2 FY27.",                           # a change
    "Domestic net interest margin was 3.9% in Q2 FY27.",                            # one part of the bank
    "Net interest margin 5\nAsset quality 9",                                       # a contents list
    "CAR and net interest margin stood at 16.27% and 14.61% respectively.",         # which is whose
    "Regional Rural Banks sponsored by the bank\nParticulars Q2 FY26 Q1 FY27 Q2 FY27\nNIM (%) 4.1 4.0 4.2"])   # another company's slide
def test_what_is_never_taken_as_the_figure(page):
    d = {"link": "https://x/a.pdf", "kind": R.DECK, "title": "d", "filed": date(2026, 10, 17), "pages": [page]}
    assert SR.search([d], SR.measures_asked("What is its net interest margin?")[0]) == []


def test_a_segment_or_a_group_company_is_never_the_company():
    lt = SR.measures_asked("What is the EBITDA margin?")[0]
    assert SR.search(_docs("LT"), lt) == []                                         # p.5 and p.6 give each segment's margin only
    for name in ("return on assets", "employee headcount"):                         # p.17 is Bajaj Housing Finance's
        pages = [str(p) for p in next(d for d in _docs("BAJFINANCE") if d["kind"] == R.DECK)["pages"]]
        pages[14] = "Q2 FY27 Executive summary – BHFL Overall, it was a strong quarter."
        pages[15] = "Balance sheet and geography 1. AUM was up 25%. 9. Opex was steady."
        d = {"link": "https://x/b.pdf", "kind": R.DECK, "title": "d", "filed": date(2026, 10, 19), "pages": pages, "company": "Bajaj Finance"}
        assert SR.search([d], SR.measures_asked(name)[0]) == []


def test_a_half_year_figure_is_not_given_as_the_quarter_s():
    p = "Highlights of H1FY27 consolidated financials • EBITDA margin was 29.1%. • Sales rose."
    d = {"link": "https://x/a.pdf", "kind": R.RESULTS, "title": "d", "filed": date(2026, 10, 30), "pages": [p]}
    assert SR.search([d], SR.measures_asked("EBITDA margin?")[0]) == []


def test_one_document_whose_pages_disagree_gives_no_figure():
    d = {"link": "https://x/a.pdf", "kind": R.DECK, "title": "d", "filed": date(2026, 10, 19), "pages": ["ROE was 12.7% in Q2 FY27.", "ROE was 11.6% in Q2 FY27."]}
    m = SR.measures_asked("What is its return on equity?")[0]
    assert SR.search([d], m) == []
    assert "the name is on pages 1, 2" in SR.not_found([d], [m])[0]                 # and the reader is told where to look


# ------------------------------------------------------------------------------------------------ the written answer
DOC = [{"link": "https://x/a.pdf", "kind": R.RESULTS, "title": "r", "filed": date(2026, 10, 17), "pages": ["a", "b"]}]


@pytest.mark.parametrize("said", [
    "HDFC Bank's net interest margin is not printed in the investor presentation.", "The company does not disclose attrition.",
    "The filing does not mention capex.", "The results don't report the order book.", "| NIM | not disclosed |"])
def test_an_answer_never_denies_a_document(said):
    assert SR.denies(said)
    text, n = SR.settle(said, DOC)
    assert n == 1 and not SR.denies(text) and not any(w in text.lower() for w in OLD_WORDS)


def test_a_sentence_with_a_figure_keeps_it_and_other_sentences_stay():
    text, _ = SR.settle("Net NPA was 0.37%, but the filing does not report the coverage ratio. Profit was ₹195.1 billion.", DOC)
    assert text.startswith("Net NPA was 0.37%. Coverage ratio: " + SR.NOT_FOUND + " Profit was ₹195.1 billion.")
    assert "Results filing, filed 17 Oct 2026" in text
    for plain in ("FinLit does not give advice.", "Sales rose 5% and were not affected.", "Profit was ₹500 crore."):
        assert not SR.denies(plain) and SR.settle(plain, DOC) == (plain, 0)


def test_a_figure_with_no_source_goes_and_a_worked_out_one_stays():
    reads = [("read_company_document", {"symbol": "X"}, "Net interest income ₹346.2 billion, last year ₹315.5 billion")]
    text = "Net interest income.\n- It was ₹346.2 billion, up 9.7% from ₹315.5 billion.\n- Attrition was 17.3%."
    assert figcheck.unsourced_lines(text, reads) == [2]


def test_an_honest_not_found_is_never_graded_as_an_answer():
    assert ontopic.honest_gap("Net interest margin: " + SR.NOT_FOUND + "\n\nDocuments read:\n- Results filing")
    assert not ontopic.honest_gap("Net interest margin was 3.16%. Attrition: " + SR.NOT_FOUND)


# ------------------------------------------------------------------------------------------------ the registry and the card
def test_the_wrong_live_bank_figures_are_withdrawn():
    for sym, kpi, end, v in (("SBIN", "nim", date(2026, 9, 30), 4.2), ("SBIN", "pcr", date(2026, 9, 30), 87.07), ("SBIN", "pcr", date(2026, 6, 30), 87.07),
                             ("AXISBANK", "nim", date(2026, 9, 30), 5.0), ("AXISBANK", "nim", date(2026, 3, 31), 5.0)):
        assert KS._figure_withdrawn({"symbol": sym, "kpi": kpi, "period_end": end, "value": v})
    assert not KS._figure_withdrawn({"symbol": "SBIN", "kpi": "nim", "period_end": date(2026, 9, 30), "value": 2.94})


def test_the_bank_reader_leaves_another_bank_s_slide_and_a_slide_number():
    filed = date(2026, 11, 3)
    rrb = next(d for d in _docs("SBIN") if d["kind"] == R.DECK)["pages"][43]
    assert "Regional Rural Banks" in rrb
    assert not [v for v in BD.read([rrb], filed)[0] if v["kpi"] in ("nim", "pcr")]
    axis = next(d for d in _docs("AXISBANK") if d["kind"] == R.DECK)["pages"][11]
    assert not [v for v in BD.read([axis], date(2026, 10, 17))[0] if v["kpi"] == "nim"]


SYM = "ZZSECOND"


@pg
async def test_the_card_gives_hdfc_bank_s_figure_and_its_page_instead_of_not_printed(store):  # noqa: F811
    docs = _docs("HDFCBANK")
    async with store.pool.acquire() as c:
        try:
            await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, 'ZZ Second Bank Ltd') ON CONFLICT (symbol) DO NOTHING", SYM)
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) VALUES "
                            "($1, 'Financial Services', 'Financial Services', 'Banks', 'Private Sector Bank', 'test', 1) ON CONFLICT (symbol) DO NOTHING", SYM)
            for d in docs:
                await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, $4, $5, $6::jsonb)",
                                "https://x/second/" + d["link"][-20:], SYM, d["kind"], d["title"], d["filed"], json.dumps(d["pages"]))
                await c.execute("INSERT INTO kpi_rule_reads (link, symbol, reader, status) VALUES ($1, $2, $3, 'none') ON CONFLICT DO NOTHING",
                                "https://x/second/" + d["link"][-20:], SYM, BD.READER)
            block = await KS.company_table(c, SYM, date(2027, 1, 1))
            cell = next(x for x in block["company"]["kpis"]["nim"] if x["quarter"] == "Q2 FY27")
            assert cell["status"] != "filed" and "Not printed" not in cell["why"]
            got = await KC.second_reads(c, SYM, block, ["nim"], "Q2 FY27")
            card = KC.card(block, ["nim"], got)
            assert "3.16% on total assets and 3.32% based on interest earning assets (standalone)" in card["text"] and "p.19" in card["text"]
            assert any(p["to"].startswith("/filing/") and "/19?f=3.16" in p["to"] for p in card["pages"])
            got = await KC.second_reads(c, SYM, block, ["rwa_density"] if "rwa_density" in {k["id"] for k in block["kpis"]} else ["roe"], "Q2 FY27")
            kpi = next(iter(got))
            text = KC.card(block, [kpi], got)["text"]
            assert SR.NOT_FOUND in text and "Documents read:" in text and "a covering letter only" in text
        finally:
            for t in ("document_pages", "kpi_rule_reads", "company_classification", "companies"):
                await c.execute(f"DELETE FROM {t} WHERE symbol = $1", SYM)   # nosec B608 - fixed names


def test_ltd_is_dropped_from_the_end_of_a_name_only_and_a_name_of_blanks_is_quick():
    from finlit.ask.secondread import no_ltd
    assert [no_ltd(n) for n in ("HDFC Bank Ltd", "Trent Limited", "Bosch LTD.", "Limited Brands", "Ltd", "")] == ["HDFC Bank", "Trent", "Bosch", "Limited Brands", "Ltd", ""]
    assert no_ltd("A" + "\t" * 200_000 + "B") == "A B"       # the pattern it took the place of needed minutes for this one
