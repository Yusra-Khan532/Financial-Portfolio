"""What the annual report and the results filing say, for the page's company (B3, 22 Dec 2026, item 9 of B3's no-card list: COM-19 contingent
liabilities, COM-27 related-party transactions, COM-28 the auditor). The checked article's own section quoted word for word, each quote found
again on its cited page; the exchange filings of the kind (an auditor's change, the related-party disclosure) or plainly none; whether anything
is "material" or "worth knowing" is never judged."""
from __future__ import annotations

import json
from datetime import date

import pytest

from finlit.ask import pagecards as PG
from test_ask import FakeGateway


@pytest.mark.parametrize("q, sec", [("What are the contingent liabilities, and are any of them material?", "contingent"),
                                    ("Are there related-party transactions worth knowing about?", "related_parties"),
                                    ("Has the auditor resigned or qualified the accounts recently?", "auditor"),
                                    ("Did the auditor give a qualified opinion?", "auditor")])
def test_the_document_questions_are_read(q, sec):
    assert PG.asks_page(q) == "doc" and PG.doc_ask(q)[0] == sec


@pytest.mark.parametrize("q", ["What is a related party transaction?", "What are related-party transactions?", "What are SEBI's rules on related-party transactions?",
                               "Who is the auditor?", "Should I worry about its contingent liabilities?", "Why did the auditor resign?",
                               "Which companies had auditors resign this year?"])
def test_definitions_rules_views_and_lists_are_not_the_document_card(q):
    assert PG.asks_page(q) != "doc"


ART = {"sections": {"contingent": [{"point": "x", "page": 2, "quote": "claims against the company not acknowledged as debts of Rs 1,204 crore"},
                                   {"point": "y", "page": 2, "quote": "a quote that is on no page of the report"}],
                    "auditor": [{"point": "z", "page": 3, "quote": "the auditors have issued an unmodified opinion on the financial statements"}]}}
PAGES = ["Cover", "Note 34: Claims against the Company not acknowledged as debts of Rs 1,204 crore.",
         "Report: the auditors have issued an unmodified opinion on the financial statements."]


def test_the_section_quoted_and_checked_on_its_page_or_plainly_none():
    doc = {"kind": "Annual report", "filed": "2026-08-20", "article": ART, "pages": PAGES}
    assert PG.doc_quote_lines(doc, "contingent", "contingent liabilities") == [
        "- “claims against the company not acknowledged as debts of Rs 1,204 crore” (page 2) [Annual report filed 20 Aug 2026]"]
    assert PG.doc_quote_lines(doc, "related_parties", "related-party transactions") == [
        "- The latest annual report FinLit has read (filed 20 Aug 2026) has no point on related-party transactions checked on its page "
        "[FinLit's checked article of the annual report]"]


def test_the_exchange_filings_of_the_kind_or_plainly_none():
    rows = [{"item_date": date(2026, 9, 1), "title": "Resignation of Statutory Auditors"}]
    assert PG.filing_lines_of(rows, "auditor", 2) == ["- 1 Sep 2026: Resignation of Statutory Auditors [Exchange filing]"]
    assert PG.filing_lines_of([], "auditor", 2) == ["- Exchange filings on an auditor's change: none in the company's filings of the last 2 years FinLit holds "
                                                    "[Exchange filings]"]


class Conn:
    def __init__(self, docs, feed=()):
        self.docs, self.feed, self.calls = docs, list(feed), []

    async def fetchrow(self, sql, *a):
        self.calls.append((sql, a))
        return self.docs.get(a[1])

    async def fetch(self, sql, *a):
        self.calls.append((sql, a))
        return self.feed


class Store:
    def __init__(self, conn):
        self.conn, self.pool = conn, self

    def acquire(self):
        return self

    async def __aenter__(self):
        return self.conn

    async def __aexit__(self, *a):
        return False


def gw():
    return FakeGateway({"/api/stocks/search-index": {"rows": [["ZZCO", "ZZ Co Ltd"]]}, "/api/stocks/ZZCO": {"profile": {"name": "ZZ Co Ltd"}}})


async def test_the_auditor_card_reads_both_documents_and_the_filings(monkeypatch):
    from finlit import calendars
    from finlit.ask import companies
    companies._cache.update(at=0.0, names=[], symbols=set())
    monkeypatch.setattr(calendars, "today_ist", lambda: date(2026, 12, 22))
    ar = {"link": "l1", "filed": date(2026, 8, 20), "article": json.dumps(ART), "pages": json.dumps(PAGES)}
    conn = Conn({"Annual report": ar}, [])
    c = await PG.page_card(gw(), "Has the auditor resigned or qualified the accounts recently?", "ZZCO", Store(conn))
    lines = c["text"].splitlines()
    assert lines[0] == ("ZZ Co Ltd (ZZCO), the company of this page: what its latest results filing and annual report FinLit has read say on the auditor, "
                        "in their own words, each found on its page:")
    assert lines[1] == "- “the auditors have issued an unmodified opinion on the financial statements” (page 3) [Annual report filed 20 Aug 2026]"
    assert lines[2].startswith("- Exchange filings on an auditor's change: none")
    assert [a[1] for _, a in conn.calls[:2]] == ["Results filing", "Annual report"] and conn.calls[2][1][2] == date(2024, 12, 22)
    companies._cache.update(at=0.0, names=[], symbols=set())
    none = await PG.page_card(gw(), "What are the contingent liabilities, and are any of them material?", "ZZCO", Store(Conn({})))
    assert none["text"].splitlines()[1] == ("- FinLit has not read an annual report of this company yet, so there is nothing to quote on contingent "
                                            "liabilities [FinLit's checked articles of company documents]")
    assert "material" not in none["text"].split(":", 1)[1].replace("contingent liabilities", "")


from test_auth import app  # noqa: E402,F401  (fixture)
from test_integration import ingested, make_settings, store  # noqa: E402,F401  (fixtures)


async def test_the_document_and_filings_read_on_the_real_tables(app, monkeypatch):  # noqa: F811
    from finlit import calendars
    monkeypatch.setattr(calendars, "today_ist", lambda: date(2026, 12, 22))
    async with app.state.store.pool.acquire() as conn:
        for link, sym, kind, filed, status in (("https://example.com/pgd-ar-old.pdf", "PGDOC", "Annual report", date(2025, 8, 10), "ok"),
                                               ("https://example.com/pgd-ar.pdf", "PGDOC", "Annual report", date(2026, 8, 20), "ok"),
                                               ("https://example.com/pgd-ar-other.pdf", "PGOTHER", "Annual report", date(2026, 9, 1), "ok")):
            await conn.execute("INSERT INTO document_pages (link, symbol, kind, filed, pages) VALUES ($1, $2, $3, $4, $5::jsonb) "
                               "ON CONFLICT (link) DO UPDATE SET pages = EXCLUDED.pages", link, sym, kind, filed, json.dumps(PAGES))
            await conn.execute("INSERT INTO doc_articles (link, symbol, kind, filed, status, article) VALUES ($1, $2, $3, $4, $5, $6::jsonb) "
                               "ON CONFLICT (link) DO UPDATE SET article = EXCLUDED.article", link, sym, kind, filed, status, json.dumps(ART))
        for i, (sym, d, title, line) in enumerate((("PGDOC", date(2026, 9, 1), "Resignation of Statutory Auditors", "Auditor change"),
                                                   ("PGDOC", date(2023, 1, 5), "Change in Auditors", "Auditor change"),        # older than two years
                                                   ("PGOTHER", date(2026, 10, 1), "Resignation of Statutory Auditors", "Auditor change"))):
            await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, line, auto, dedupe) "
                               "VALUES ('news', $1, $2, $3, 'Exchange filing', $4, $5, 'Updates', $6, true, $7) ON CONFLICT (dedupe) DO NOTHING",
                               title, sym, sym.title() + " Ltd", f"https://example.com/pgdf{i}.pdf", d, line, f"pgdf-{i}")
    lines = await PG.doc_lines(app.state.store, "PGDOC", "auditor", ("Results filing", "Annual report"), "the auditor")
    assert lines == ["- “the auditors have issued an unmodified opinion on the financial statements” (page 3) [Annual report filed 20 Aug 2026]",
                     "- 1 Sep 2026: Resignation of Statutory Auditors [Exchange filing]"]
